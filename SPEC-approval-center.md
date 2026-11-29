# Spec: Embedded Approval Center

Status: **Approved** 2026-11-29 (Phase 1: Specify). Decisions accepted as recommended; pending TTL = 7 days.
Plan: [PLAN-approval-center.md](PLAN-approval-center.md)

## Objective

When an account enables approval, context uploaded by gated users is held in a private staging area. It becomes permanent only after an account ADMIN or ROOT approves it in the Web Studio Approval Center (or through the API, CLI or SDK). Permanent means it exists under `viking://resources` or `viking://agent/skills`, has summaries, is in the vector index, and can be retrieved. Rejected, withdrawn and expired submissions leave no trace in the permanent tree or the index.

## Assumptions

1. Approval is configured per account. It is off by default, and with it off every existing behaviour and test is unchanged.
2. "Context" means resources and skills. Session memories, compile outputs, and tag or ACL edits on content that is already permanent are not gated.
3. Gated users are those whose role is USER (not ADMIN or ROOT) and who are not in `exempt_users`.
4. A single approval step is enough. There are no chains, quorums or per-folder routing.
5. No new third-party dependencies. Storage reuses AGFS and the existing SQL runtimes (sqlite, mysql, postgres).
6. Deployment of record: one onepod container with MariaDB and SeaweedFS sidecars. Multi-pod deployments must still be correct (staging lives in AGFS, record changes use compare-and-set).

## Decisions

| # | Decision |
|---|---|
| D1 | Gated scope: `non_admin`. ADMIN and ROOT bypass the gate. |
| D2 | Approvers: ADMIN of the account, or ROOT. Self-approval is denied (`allow_self_approval: false`). |
| D3 | Gated kinds: `resource`, `skill`. |
| D4 | While approval is enabled, gated users get 403 `APPROVAL_REQUIRED` on direct writes into resources or skills: content write, batch-write, MCP `write`, mv/cp from outside, and WebDAV PUT/MOVE/COPY. |
| D5 | The first import of a Watch or Connector is gated. Later refreshes of an approved Watch commit without review (`watch_refresh: auto`). |
| D6 | Pending TTL is 7 days. After that the item is marked `expired` and its staging is purged. |

## Policy schema (account configuration section `approval`)

```yaml
approval:
  enabled: false
  scope: non_admin            # all | non_admin
  exempt_users: []            # user ids
  gated_kinds: [resource, skill]
  watch_refresh: auto         # auto | gate
  allow_self_approval: false
  ttl_days: 7                 # 1..90
  max_pending_bytes: 5368709120
```

Validation: unknown keys are rejected; `ttl_days` must be in 1..90; `max_pending_bytes` must be greater than 0; `exempt_users` holds at most 1000 entries. ADMIN may edit the section for their own account.

## Behaviour (acceptance criteria)

**Submit**
- AC1: With approval enabled, a gated user's `add_resource` (through any entry point: path, `temp_file_id`, signed temp upload, chunked upload, Studio, CLI, SDKs, MCP) returns HTTP 202 with `{"status": "pending_approval", "approval_id", "task_id"}`. Its task completes with that result.
- AC2: Until approval, nothing derived from the submission is visible through `ls`, `tree`, `read`, `find`, `search`, WebDAV, or the vector index.
- AC3: Parse failures are reported exactly as they are today, and no approval record is created.
- AC4: A submission that would push the account's pending bytes past `max_pending_bytes` gets 429 `APPROVAL_QUOTA_EXCEEDED`, and nothing is staged.
- AC5: With approval disabled, or for exempt users, ADMIN and ROOT, behaviour is identical to today.
- AC6: `add_skill` by a gated user follows AC1–AC4 with `kind: skill`.

**Decide**
- AC7: Approve runs the normal commit and post-process as the submitter's identity. The approver may override `to` and `tags`, and the override is validated against the submitter's context.
- AC8: If the target was taken while the item was pending, approval follows the existing unique-suffix rule and returns a warning.
- AC9: Approve, reject and withdraw are idempotent. A second conflicting decision gets 409 `APPROVAL_STATE_CONFLICT`.
- AC10: Self-approval gets 403. Users from another account get 404. A USER can view and withdraw only their own items.
- AC11: Reject, withdraw and expiry delete the staging directory and keep the record, with the decision, actor, time and note.
- AC12: A restart while an item is `approved` or `committing` resumes the commit, and it does not create duplicate content.
- AC13: Every decision emits an audit event.

**Studio**
- AC14: Admins see an Approval Center page with a pending-count badge, filters, a detail drawer (metadata, staged-tree preview, privacy flags, editable target and tags) and single or bulk approve/reject with a note.
- AC15: Gated users see "Pending approval" in the upload dialog and a "My submissions" view where they can withdraw.
- AC16: The Account configuration page edits the `approval` section.

**Bypass**
- AC17: With approval enabled, gated users get 403 `APPROVAL_REQUIRED` for every path in D4. `mkdir` is still allowed.

## API contract (`/api/v1/approvals`)

| Method | Path | Body / query | Result |
|---|---|---|---|
| GET | `/approvals` | `status, kind, submitter, cursor, limit≤200` | `{items, next_cursor}` |
| GET | `/approvals/summary` | | `{pending}` |
| GET | `/approvals/{id}` | | the record |
| GET | `/approvals/{id}/tree` | | the staged tree (names, sizes) |
| GET | `/approvals/{id}/content` | `path` | text preview, capped at 256 KiB |
| POST | `/approvals/{id}/approve` | `{note?, to?, tags?}` | the record (`approved`) |
| POST | `/approvals/{id}/reject` | `{note}` (required, ≤2000 chars) | the record (`rejected`) |
| POST | `/approvals/{id}/withdraw` | | the record (`withdrawn`) |
| POST | `/approvals/batch` | `{ids≤100, action, note?}` | per-id results |

The record contains `id, kind, origin, status, submitter_user_id, source_name, requested_target, byte_size, file_count, privacy_summary, created_at, expires_at, decided_by, decided_at, decision_note, result_root_uri, task_id`. It never contains staging paths, credentials, or `connector_auth_config`.

## Boundaries

- **Always**: compare-and-set on every status change; commit as the submitter; purge staging on every terminal state other than `committed`; keep the record's privacy summary to counts and field types only, never raw values.
- **Never**: index, summarise or expose staged content before approval; let an approver widen the submitter's access; store connector secrets in `params_json` (it holds secret-free credential refs only).

## Non-goals (v1)

Notifications, multi-step approval, content diffs for re-imports, per-folder approvers, and gating of session memories.
