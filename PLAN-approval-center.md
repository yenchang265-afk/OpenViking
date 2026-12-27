# Plan: Embedded Approval Center (approve-before-persist ingestion)

Status: **Approved** 2026-11-29. All §9 decisions resolved (recommendations accepted; TTL = 7 days).
Spec: [SPEC-approval-center.md](SPEC-approval-center.md)

## 1. Goal

When an account turns approval on, no uploaded context becomes permanent until an approver accepts it. Permanent means it is in the `viking://resources` or `viking://agent/skills` tree, has L0/L1 summaries, sits in the vector index, and can be found by search. Submitters still upload the usual way (Studio, CLI, SDKs, MCP). The item waits in a staging area, an approver reviews it in a new **Approval Center** page in Web Studio, and only an approval commits it.

Out of scope for v1: multi-step approval chains, email or Slack notifications, content diffs for re-imports, and per-folder approver routing.

## 2. Where the gate goes (existing code)

Resource ingestion already runs in two steps: it parses into a scratch area, then commits.

`ResourceProcessor.process_resource` (`openviking/utils/resource_processor.py:804`):

| Phase | What happens | Permanent? |
|---|---|---|
| 1 Parse | `media_processor.process` writes the parsed tree into `viking://temp/<uuid>` (or onto the worker's local disk in local-artifact mode) | no |
| 3 Finalize | `tree_builder.finalize_from_temp` picks the candidate final URI | no |
| **3.5 Source commit** | `reserve_unique_candidate`/`acquire_resource_lock`, then `_commit_directory_artifact_with_plan` copies the tree to the final URI | **yes** |
| post-process | semantic queue (L0/L1) and embedding queue | yes |

**The gate goes between Phase 3 and Phase 3.5.** At that point the tree is parsed and can be previewed, but nothing has been written to the permanent tree or the index.

Every resource entry point reaches this function through `ResourceService._execute_resource_ingestion` (`openviking/service/resource_service.py:2126`):
- `POST /api/v1/resources` (`path` or `temp_file_id`), which calls `ingest_resource_request` in `server/resource_ingest.py:114`
- signed `POST /resources/temp_upload` (the MCP `add_resource` local-file flow), which calls `ingest_temp_upload` in `resource_ingest.py:224`
- chunked `/uploads/.../complete`, which returns a `temp_file_id` that then goes to `add_resource`
- the Studio upload dialog (`web-studio/.../use-resource-upload.tsx`), CLI, and Python/TS/Go SDKs
- Connector and Watch imports, plus `refresh_resource`

Skills take a separate path: `ResourceService.add_skill` (`resource_service.py:2538`) calls `SkillProcessor.process_skill` / `process_prepared_skill`. That path needs its own gate at the same "parsed but not written" point.

## 3. Design

### 3.1 Policy (account configuration)

The policy is a new `approval` section in the account runtime config. It is edited through the existing `PATCH /admin/accounts/{id}/configuration` (`server/routers/admin.py:844`) and the Studio *Account configuration* page.

```yaml
approval:
  enabled: false            # default off: no behaviour change
  scope: non_admin          # all | non_admin  (who is gated)
  exempt_users: []          # user_ids that bypass the gate
  gated_kinds: [resource, skill]
  watch_refresh: auto       # auto | gate (refreshes of an approved Watch)
  allow_self_approval: false
  ttl_days: 7               # pending items expire and are purged after this
  max_pending_bytes: 5GiB   # per-account staging quota; past it, new submissions get 429
```

`ApprovalPolicy.requires_approval(ctx, kind, origin)` is a pure function and gets full unit-test coverage.

### 3.2 Staging (durable, shared across pods)

When the gate fires, the parse artifact moves out of `viking://temp` into a durable internal area:
`/local/{account}/_system/approvals/{approval_id}/artifact/` (the account root's `_system` directory is already internal and never listed).

- **Local-artifact mode**: the artifact sits on one worker's disk. It must be uploaded to AGFS staging, because review is asynchronous and the approve call may land on another pod.
- **Encryption**: the temp tree is already encrypted (`persist_temp_tree` copies bytes as they are), so an AGFS `cp` keeps that. Previews go through VikingFS reads under the account key.
- Staged content never reaches the semantic or embedding queues, so it cannot show up in `find`/`search`.

### 3.3 Approval record (AGFS JSON, next to its staging)

> **Changed during P2 (2026-11-29):** the record is a JSON file in AGFS, not a SQL table. That means no migration, it works with every task-store provider (`file`/sqlite/mysql/postgres), and the record sits next to its staged upload. Status changes take an exact AGFS pathlock on `record.json`, which is shared across pods, and then re-read, check the transition table and write: compare-and-set without SQL. Listing reads one small file per record, which is fine at approval-queue volume. `ApprovalStore` is the seam if a SQL store is ever needed. Code: `openviking/approval/store.py`.

Layout: `/local/{account}/_system/approvals/{id}/record.json` plus `artifact/`. The fields are the same as the table below.

| column | notes |
|---|---|
| `id`, `account_id`, `submitter_user_id`, `task_id` | |
| `kind` | `resource` \| `skill` |
| `origin` | `studio` \| `cli` \| `sdk` \| `mcp` \| `connector` \| `watch` |
| `source_name`, `source_path`, `requested_target` | what the submitter asked for |
| `params_json` | the frozen ingestion parameters needed to finish later: `to`/`parent`/`tags`/`tag_mode`/`acl`/`processing_mode`/`build_index`/`summarize`/`create_parent`/`parse_mode`/`watch_*`, and the serialized `artifact_ref` |
| `staging_uri`, `byte_size`, `file_count`, `privacy_summary_json` | |
| `status` | `pending` → `approved` → `committing` → `committed`, or `pending` → `rejected` / `withdrawn` / `expired`, or `commit_failed` |
| `decided_by`, `decided_at`, `decision_note`, `result_root_uri`, `created_at`, `expires_at` | |

Each status change is a compare-and-set (`UPDATE … WHERE id=? AND status=?`). This makes approve/reject idempotent and safe when two admins act at the same time.

### 3.4 Flow

> **P2 implementation notes (2026-11-29):**
> - The gate decision is made at **submit** (`ResourceService._submit_resource_ingestion`), where `manage_watch` reliably separates a new add from a Watch refresh. It travels to the SOURCE worker as `AddResourceMsg.hold_for_approval`, and callers cannot pass it.
> - A held parse always lands in AGFS temp (local-artifact mode is skipped). `ApprovalHold.stage` measures it, checks the quota, raw-copies it to `_system/approvals/{id}/artifact` (the bytes stay encrypted and the submitter cannot change them), writes the record, and deletes the temp tree.
> - Internal tasks (rule-source imports) are gated too; otherwise they would be a bypass.
> - **Temporary P2 limit:** gated users get 403 `APPROVAL_REQUIRED` when they create a Watch or a Connector import. P3 lifts this by creating the Watch at commit time, as D5 intends. Refreshes of Watches that already exist still pass (`watch_refresh: auto`).
> - The reaper (`openviking/approval/reaper.py`) runs every 15 minutes on each pod.
> - Records hold display forms only (`openviking/approval/redaction.py`): URLs lose userinfo, query and fragment; inline text becomes a hash label; paths keep only the file name. Parser `meta` is reduced to scalars. The request freezes the caller's own `to`/`parent` (not the reserved name), so the P3 commit re-resolves with unique suffixes.
>
> **P3 implementation notes (2026-11-30):**
> - `ApprovalCommitter` (`openviking/approval/commit.py`) takes a per-record claim lock (`.commit`, taken without waiting), so only one pod commits a record at a time. It copies staging back into a fresh `viking://temp` root, rebuilds the `StagedParse`, and calls `_commit_staged_parse` as the submitter with post-processing inline.
> - For auto-named targets, the committer reserves the unique name itself and saves it as `result_root_uri` before writing. A retry or recovery reuses that exact name.
> - Approve only flips the record to `approved` and schedules the commit as a background task; clients poll the record. Startup recovery finishes `approved`/`committing` records.
> - `response_from_result` returns HTTP 202 for any `pending_approval` result.
> - Audit is one structured log line per decision (`approval decision action=...`); the record itself keeps `decided_by`/`decided_at`/`decision_note`.
> - Review fixes: the commit runs in two steps. The source commit uses deferred post-processing, so whether content is permanent and who owns the lease are both known. A post-processing failure after the source is live yields `committed` with a warning, never a rejectable `commit_failed`.
> - Retries re-reserve the saved name, so they never merge into a resource created there meanwhile.
> - The submitter is re-resolved from the account store at commit time and is never more privileged than at submit; a deleted submitter yields `commit_failed`.
> - Recovery also runs in the 15-minute sweep, for decisions older than 10 minutes, with an `allowed` status check under the claim lock. Commits are capped at 4 concurrent per pod; background commits are cancelled on shutdown.
> - New `POST /api/v1/approvals/{id}/retry`. Reject is refused for a `commit_failed` record that already has a saved target. Expired items cannot be approved. An approver's `to` must be an exact URI the submitter can write to.

> **P5 notes (2026-11-30):** Studio `/approvals` (`web-studio/src/features/workbench/approvals/`) calls the API through `ovClient.client` with no OpenAPI regeneration. The nav item is not a Studio feature toggle, so it is always visible, with a pending-count badge. The upload dialog maps a completed task whose result has `status: pending_approval` to "Waiting for approval". The policy form sits on Admin > Configuration. Verified in a real browser against a local branch server (API-key mode): queue, badge, preview, approve → committed, submitter view, policy form.

> **P6 notes (2026-11-30):** `openviking/approval/guard.py` blocks gated users with 403 `APPROVAL_REQUIRED` on content write and batch-write, MCP `write`/`edit`, WebDAV `PUT`, fs `cp`/`mv` from outside a resource scope, and pack import into one. Moves and copies within resources are allowed. The guard sits at the entry points, not in VikingFS, so the approval commit, compile outputs and other server-internal writes are unaffected. Docs: `docs/{en,zh}/reference/api/approvals.md`, overview tables, error codes and a note on the Resources page.

> **P4 notes (2026-12-01):**
> - MCP: `add_resource` reports "queued for approval" with the approval_id or task_id, and the signed-upload instructions mention the possible 202. There is a new read-only `get_approval` tool.
> - CLI: `ov approvals list|show|approve|reject|withdraw|retry`, and `ov add-resource` prints a held-upload note.
> - SDKs: Python, TypeScript and Go gained approval methods. Approval IDs are checked to be 32 hex characters on the client before they go into a URL path.
> - The Go SDK's existing `upload_session_test.go` does not compile on `main` (an `addLocalUpload` arity mismatch); it was left as is, since the Go SDK has no CI.

> **Deferred from the P2 review (handle in P3):**
> - The privacy summary (T7) is not computed yet; `privacy_summary` is `{}`.
> - Held direct-path uploads (raw text) have no `task_id`; give them a task so AC1 holds everywhere.
> - Add `committed` to the reaper's purge set once the P3 commit marks it only after content is persisted.
> - With `watch_refresh: gate`, each refresh round adds a full pending copy; replace the earlier pending record for the same Watch.
> - Check whether a default-parent submit (`create_parent`) leaves an empty parent directory when held.
> - `ApprovalStore.list` reads every record; add an archive area or index for terminal records if listing gets slow.

```
submit ─▶ parse (Phase 1+3) ─▶ policy? ──no──▶ Phase 3.5 commit ─▶ post-process   (unchanged)
                                  │yes
                                  ▼
              move artifact → _system/approvals/{id}; privacy scan; insert record (pending)
              task completes with result {status: "pending_approval", approval_id}
                                  │
        approve (CAS pending→approved) ─▶ enqueue commit job ─▶ Phase 3.5 + post-process
        reject / withdraw / expire      ─▶ delete staging, record decision
```

- **Identity on commit**: Phase 3.5 runs as the *submitter's* `RequestContext`, so their ACL limits still apply and the content is owned by them. The approver is recorded in the audit trail.
- **Target re-check**: the target is validated again at commit time. If it was taken in the meantime, the existing `reserve_unique_candidate` suffix behaviour applies and the response carries the usual warning. Approvers may change `to`/`tags` before approving; that change goes through `validate_content_target_uri`.
- **Crash recovery**: on startup, records stuck in `approved` or `committing` are put back on the queue. The commit job must be idempotent, using the existing resource lock and `context_update_plan` no-op detection.
- **Reaper**: a periodic sweep marks pending records past `expires_at` as expired, deletes their staging, and removes orphaned staging directories that have no record.
- **Privacy assist**: at staging time, run the existing `openviking/privacy/scan.py` over the staged tree and store a summary (counts and field types, never the values) so reviewers can see flagged PII.

### 3.5 Required refactor

`process_resource` is about 400 lines and does parse and commit in one call. Split it into:
- `parse_to_artifact(...) -> StagedParse` (Phases 1 and 3: `parse_result`, `context_tree`, `artifact_ref`, `candidate_uri`, `root_is_file`, `parse_failures`)
- `commit_artifact(staged, ctx, params, ...) -> result` (Phase 3.5 plus building `prepared` for post-process)

`process_resource` becomes `commit_artifact(parse_to_artifact(...))`, so behaviour does not change. The gate then sits between the two calls, and the approval commit job calls `commit_artifact` on a `StagedParse` rebuilt from the record. Do the same for `SkillProcessor`.

### 3.6 HTTP API (`server/routers/approvals.py`, prefix `/api/v1/approvals`)

| Method | Path | Who |
|---|---|---|
| GET | `/approvals?status=&kind=&submitter=&cursor=` | admins see the whole account; users see their own |
| GET | `/approvals/{id}` | submitter, approvers |
| GET | `/approvals/{id}/tree` and `/content?path=` | read-only preview with a size cap |
| POST | `/approvals/{id}/approve` `{note?, to?, tags?}` | ADMIN of the account, or ROOT; no self-approval unless policy allows |
| POST | `/approvals/{id}/reject` `{note}` | same as approve |
| POST | `/approvals/{id}/withdraw` | submitter |
| POST | `/approvals/batch` `{ids, action, note?}` | approvers |
| GET | `/approvals/summary` | pending count for the Studio nav badge |

A gated `add_resource` returns **HTTP 202** with `{status: "pending_approval", approval_id, task_id}` (mapped in `response_from_result`). Account isolation follows the existing `_check_account_access` pattern. Approvals need rate limiting and an audit event; reuse `task_events` / `usage_audit`.

### 3.7 Clients

- **MCP** `add_resource` / `add_skill` tools and the signed temp-upload response: return a clear "Queued for approval (id …), not yet searchable" message instead of reporting success.
- **Rust CLI** (`crates/`), the Python SDK, the TS SDK (`npm/`, `sdk/`) and the Go SDK: recognise `pending_approval`, print or return the approval id, and add an `ov approvals list|show|approve|reject` subcommand. Released CLIs older than this change must treat the unknown status as non-fatal; add a compatibility test the same way `1d481942b` did for CLI text errors.

### 3.8 Studio: Approval Center

- New route `web-studio/src/routes/approvals.tsx` and feature `web-studio/src/features/approvals/`:
  - a queue table filtered by status, kind and submitter, with a nav badge showing the pending count (polled from `/approvals/summary`)
  - a detail drawer: metadata, requested target, a staged-tree preview (reuse the filesystem viewer components), privacy flags, and editable target and tags
  - approve and reject with a note, plus bulk select
  - a "My submissions" tab for non-admin users, with withdraw
- The upload dialog (`use-resource-upload.tsx`, `upload-task-dialog.tsx`) gets a new `pending_approval` task state, with a link to the item.
- The *Account configuration* page gets an Approval policy section.

### 3.9 Bypass closure (needed before "only approved context" is actually true)

While `approval.enabled` is on, gated users must not be able to write permanent content any other way. Return 403 `APPROVAL_REQUIRED` for gated users on:
- `POST /content/write`, `/content/batch-write`, and the MCP `write` tool when the target is under resources or skills
- `fs mv` / `cp` into resources or skills from outside them, and `mkdir` stays allowed
- WebDAV `PUT` / `MOVE` / `COPY`
- `pack import` / `restore`: ADMIN or ROOT only, and logged in the audit trail

Not gated, by design (confirm in §9): session memory extraction (memories are derived from conversations, not uploaded), compile outputs, and tag or ACL edits on content that is already approved.

## 4. Phases and tasks

```
P0 spec ─▶ P1 split refactor ─▶ P2 store+policy+gate ─▶ P3 API+commit job ─┬─▶ P4 clients
                                                                            ├─▶ P5 Studio
                                                                            └─▶ P6 bypass closure + docs
```

| Phase | Tasks | Done when |
|---|---|---|
| **P0** Spec | `SPEC-approval-center.md`: settle the §9 decisions | spec approved |
| **P1** Refactor (no behaviour change) | T1 split `process_resource` into `parse_to_artifact` + `commit_artifact`; T2 same split for `SkillProcessor`; T3 `StagedParse` serialise/deserialise, including the local-artifact → AGFS upload | full existing test suite green; no API diff |
| **P2** Gate | T4 `ApprovalPolicy` + config schema; T5 AGFS record store with pathlock CAS (see §3.3); T6 gate in `_execute_resource_ingestion` and the skill path; T7 staging move + privacy summary; T8 quota + reaper | with policy on, `add_resource` leaves nothing under `viking://resources`, and `find` returns nothing |
| **P3** Decide | T9 approvals router + authz; T10 commit job (submitter ctx, target re-check, idempotent); T11 startup recovery; T12 audit events; T13 202 mapping | approve → content appears and is searchable; reject → staging is gone |
| **P4** Clients | T14 MCP tool messages; T15 Rust CLI status + `ov approvals`; T16 Python/TS/Go SDKs; T17 compatibility test against an older CLI | each client shows the pending id |
| **P5** Studio | T18 Approval Center page + nav badge; T19 detail drawer + preview + privacy flags; T20 upload-dialog state; T21 policy settings section; T22 Playwright E2E | a user's upload shows as pending, an admin approves it, and the user sees it committed |
| **P6** Close bypasses + docs | T23 403 guards from §3.9; T24 `docs/en/api/xx-approvals.md`, guide, and the zh version; T25 deploy note (no migration needed: records live in AGFS) | bypass tests all return 403 for gated users |

## 5. Tests (TDD, 80%+ on new logic)

- **Unit**: policy evaluation across role × scope × exempt list × kind × origin; CAS status transitions, including double-approve and approve-after-reject; params freeze/thaw round-trip; reaper selection.
- **Integration** (`tests/server/`, `tests/service/`): gated upload via each entry point (path, temp_file_id, signed temp_upload, chunked upload, skill); approve, reject, withdraw and expire; target taken before approve; restart in `committing`; quota 429; cross-account access denied; self-approval denied; staged content invisible to `ls`/`find`/`search`/WebDAV.
- **E2E**: Studio Playwright flow (see the dev-env login recipe); MCP signed-upload flow.
- **Regression**: with the policy off, the whole existing ingestion suite passes unchanged.

## 6. Risks

| Risk | Mitigation |
|---|---|
| The P1 split breaks subtle cleanup and lock paths in `process_resource` | pure refactor PR first; keep every `except BaseException` cleanup branch inside `commit_artifact`; run the full suite |
| Local-artifact mode leaves the artifact on one pod's disk | always upload to AGFS staging when gated (T3) |
| Watch refreshes flood the queue | `watch_refresh: auto` by default; gate only the first import of a Watch |
| Staging grows without bound | `max_pending_bytes` quota plus TTL reaper plus orphan sweep |
| Old clients misread a 202 or the new status as an error | compatibility test (T17); keep `task_id` in the payload |
| Bypass through direct-write paths | P6 guards; until P6 ships, the feature is labelled "upload gate", not a guarantee |
| The approver injects a target outside the submitter's scope | validate the override against the *submitter's* ctx |

## 7. Rollout

1. Ship P1 alone.
2. Ship P2–P3 with the policy off by default, plus the SQL migration. Per the local-topology memory, apply it to MariaDB before upgrading the `openviking` container.
3. Ship P4–P5, then P6. Enable on one account and test, then document.

## 8. Effort (rough)

P1 is about 2 days, P2 3, P3 2–3, P4 2, P5 3, P6 2. About 2.5 weeks in total, as six PRs.

## 9. Decisions (resolved 2026-11-29)

1. **Who is gated**: `non_admin`. ADMIN and ROOT uploads pass straight through.
2. **Who approves**: account ADMIN or ROOT. No self-approval.
3. **Scope of "context"**: resources and skills. Session memories are not gated.
4. **Direct writes for gated users**: blocked with 403 `APPROVAL_REQUIRED` (§3.9).
5. **Watch and Connector refreshes**: the first import is gated; later refreshes of an approved Watch pass automatically.
6. **Pending TTL**: 7 days.
