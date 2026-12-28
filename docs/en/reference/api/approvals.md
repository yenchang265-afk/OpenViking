---
description: Review, approve, reject and withdraw staged uploads through the Approval Center API.
---

# Approvals

When an account turns on upload approval, uploads from gated users are parsed but not kept. Each one waits in a private staging area until an account ADMIN or ROOT approves it; only then is it imported into `viking://resources`, summarized, and indexed for search. Rejected, withdrawn and expired uploads leave nothing in the resource tree or the search index.

Web Studio shows the same queue on the **Approvals** page, and the policy is edited under **Admin console → Configuration**.

## How approval works {#how-approval-works}

1. An administrator turns the policy on (see [Policy](#policy)).
2. A gated user calls `POST /api/v1/resources` as usual. The server parses the upload, stores it in staging, and answers **HTTP 202** with `status: "pending_approval"` and an `approval_id`. Asynchronous submissions (`wait: false`) answer with `approval_required: true` and a `task_id`; the task result carries the `approval_id` when parsing finishes.
3. An approver reviews the upload: its metadata, staged files and a text preview.
4. **Approve** imports the upload as the submitter, with the submitter's current permissions (never more than they had when they submitted). The import runs in the background; the record moves through `approved` → `committing` → `committed`.
5. **Reject**, **withdraw** (submitter only) and **expiry** delete the staged files and keep the record with its decision.

Who is gated:

| Caller | `scope: non_admin` (default) | `scope: all` |
|---|---|---|
| USER | Gated | Gated |
| ADMIN | Not gated | Gated |
| ROOT | Never gated | Never gated |
| User listed in `exempt_users` | Not gated | Not gated |

While approval is on, gated users also cannot write content into resource scopes any other way. The following return **403 `APPROVAL_REQUIRED`**: `POST /api/v1/content/write`, `POST /api/v1/content/batch-write`, the MCP `write` and `edit` tools, WebDAV `PUT`, `POST /api/v1/fs/cp` and `POST /api/v1/fs/mv` from outside a resource scope, and `POST /api/v1/pack/import` into a resource scope. Moving or copying within resources stays allowed, since that content was already approved. For now, gated users also get 403 when they create a Watch, a Connector import, or install or update a skill.

## Policy {#policy}

The policy is the `approval` section of the account configuration. ADMIN and ROOT change it with `PATCH /api/v1/admin/accounts/{account_id}/configuration`.

| Field | Type | Default | Description |
|---|---|---|---|
| `enabled` | boolean | `false` | Turn approval on for the account |
| `scope` | `non_admin` \| `all` | `non_admin` | Who is gated (see the table above) |
| `exempt_users` | string[] | `[]` | User IDs that skip approval (at most 1000) |
| `gated_kinds` | (`resource` \| `skill`)[] | both | Which uploads are gated |
| `watch_refresh` | `auto` \| `gate` | `auto` | Whether refreshes of an existing Watch need approval |
| `allow_self_approval` | boolean | `false` | Let approvers decide their own uploads |
| `ttl_days` | integer, 1–90 | `7` | Pending uploads expire after this many days |
| `max_pending_bytes` | integer > 0 | 5 GiB | Staged bytes allowed per account; past it, new uploads get 429 `APPROVAL_QUOTA_EXCEEDED` |

```bash
curl -X PATCH "$SERVER_URL/api/v1/admin/accounts/acme/configuration" \
  -H "X-API-Key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"settings": {"approval": {"enabled": true, "ttl_days": 7}}}'
```

## API Reference {#api-reference}

All endpoints act on the caller's account. ADMIN and ROOT see every record in the account; other users see only their own. A record from another account, or another user's record for a non-approver, returns 404.

A record looks like this. Source strings are stored in a safe display form: URLs lose credentials and query strings, inline text becomes a content hash label.

```json
{
  "id": "6f1c0e5b7a2d4c3e9b8a7f6e5d4c3b2a",
  "submitter_user_id": "alice",
  "kind": "resource",
  "origin": "api",
  "source_name": "q4-board-notes.md",
  "requested_target": "",
  "byte_size": 136,
  "file_count": 1,
  "status": "pending",
  "created_at": "2026-11-30T14:50:00+00:00",
  "expires_at": "2026-12-07T14:50:00+00:00",
  "decided_by": "",
  "decided_at": null,
  "decision_note": "",
  "result_root_uri": "",
  "error": "",
  "warnings": []
}
```

Statuses: `pending`, `approved`, `committing`, `committed`, `commit_failed`, `rejected`, `withdrawn`, `expired`.

### List and read {#list-and-read}

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/approvals` | List records, newest first. Query: `status`, `kind`, `submitter`, `cursor`, `limit` (1–200, default 50). Returns `{items, next_cursor}` |
| GET | `/api/v1/approvals/summary` | `{pending}`: pending count (the account for approvers, own items for others) |
| GET | `/api/v1/approvals/{approval_id}` | One record |
| GET | `/api/v1/approvals/{approval_id}/tree` | Staged files: `{entries: [{path, is_dir, size}], truncated}` (up to 2000 entries) |
| GET | `/api/v1/approvals/{approval_id}/content?path={path}` | Preview one staged file (`path` query, relative to the upload). Returns `{path, binary, truncated, content}`; text is capped at 256 KiB |

### Decide {#decide}

| Method | Path | Who | Body |
|---|---|---|---|
| POST | `/api/v1/approvals/{approval_id}/approve` | ADMIN, ROOT | `{note?, to?, tags?}`. `to` must be an exact resource URI the submitter can write to |
| POST | `/api/v1/approvals/{approval_id}/reject` | ADMIN, ROOT | `{note}` (required, up to 2000 characters) |
| POST | `/api/v1/approvals/{approval_id}/withdraw` | The submitter | none |
| POST | `/api/v1/approvals/{approval_id}/retry` | ADMIN, ROOT | none; re-runs a `commit_failed` import |
| POST | `/api/v1/approvals/batch` | ADMIN, ROOT | `{ids, action: "approve" \| "reject", note?}`, up to 100 ids; returns a result or error per id |

Approving only marks the record `approved` and starts the import in the background; poll `GET /api/v1/approvals/{approval_id}` until it reaches `committed` or `commit_failed`. A second decision on the same record returns 409 `APPROVAL_STATE_CONFLICT`. Approvers cannot decide their own uploads unless `allow_self_approval` is on.

```bash
curl -X POST "$SERVER_URL/api/v1/approvals/$APPROVAL_ID/approve" \
  -H "X-API-Key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"note": "Looks good"}'
```

## Clients {#clients}

**CLI**

```bash
ov approvals list --status pending
ov approvals show <approval-id>
ov approvals approve <approval-id> --note "Looks good"
ov approvals reject <approval-id> --note "Not for this account"
ov approvals withdraw <approval-id>
```

`ov add-resource` prints a note when the upload is held for approval.

**Python SDK**

```python
page = client.list_approvals(status="pending")
client.approve_upload(approval_id, note="Looks good")
client.reject_upload(approval_id, "Not for this account")
```

**TypeScript SDK**

```typescript
const page = await client.listApprovals({ status: "pending" });
await client.approveUpload(approvalId, { note: "Looks good" });
await client.rejectUpload(approvalId, "Not for this account");
```

**Go SDK**

```go
page, err := client.ListApprovals(ctx, &openviking.ListApprovalsOptions{Status: "pending"})
_, err = client.ApproveUpload(ctx, approvalID, &openviking.ApproveUploadOptions{Note: "Looks good"})
```

**MCP:** `add_resource` tells the agent when an upload was queued for approval, and the read-only `get_approval` tool lists held uploads or shows one by `approval_id`.

## Errors {#errors}

| Code | HTTP | When |
|---|---|---|
| `APPROVAL_REQUIRED` | 403 | A gated user writes into a resource scope directly, or uses an upload path that cannot be held yet |
| `APPROVAL_QUOTA_EXCEEDED` | 429 | Staging the upload would exceed `max_pending_bytes` |
| `APPROVAL_STATE_CONFLICT` | 409 | The record is no longer in a state that allows the action (for example, already decided or expired) |
| `PERMISSION_DENIED` | 403 | A non-approver decides, or an approver decides their own upload |
| `NOT_FOUND` | 404 | No such record in the caller's view |

## Operations {#operations}

- Staged uploads and records live in AGFS under each account's internal `_system/approvals/` directory, so no database migration is needed.
- Every server runs a sweep every 15 minutes: it expires overdue records, deletes staging that no decision still needs, and finishes imports left `approved` or `committing` by a restart.
- Each decision writes one `approval decision` log line with the action, record, actor and submitter.
