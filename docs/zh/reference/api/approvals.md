---
description: 透過審核中心 API 檢視、核准、拒絕和撤回待審上傳。
---

# 上傳審核

帳戶開啟上傳審核後，受審核使用者上傳的內容會先被解析，但不會保留。每筆上傳會先放在私有的暫存區，直到帳戶的 ADMIN 或 ROOT 核准；核准後才會匯入 `viking://resources`、產生摘要並建立搜尋索引。被退回、撤回或過期的上傳，不會在資源樹或搜尋索引中留下任何內容。

Web Studio 的 **審核** 頁面顯示同一份清單；政策可在 **管理主控台 → 設定** 中修改。

## 審核流程 {#how-approval-works}

1. 管理員開啟政策（見[政策](#policy)）。
2. 受審核使用者照常呼叫 `POST /api/v1/resources`。伺服器解析上傳內容並放入暫存區，回傳 **HTTP 202**，內容含 `status: "pending_approval"` 與 `approval_id`。非同步提交（`wait: false`）會回傳 `approval_required: true` 與 `task_id`；解析完成後，任務結果會帶有 `approval_id`。
3. 審核者檢視上傳內容：中繼資料、暫存檔案與文字預覽。
4. **核准** 會以提交者的身分匯入，並使用提交者目前的權限（不會超過提交時的權限）。匯入在背景執行，紀錄狀態會依序變為 `approved` → `committing` → `committed`。
5. **退回**、**撤回**（僅限提交者）與 **過期** 都會刪除暫存檔案，並保留紀錄與決定。

受審核的對象：

| 呼叫者 | `scope: non_admin`（預設） | `scope: all` |
|---|---|---|
| USER | 需審核 | 需審核 |
| ADMIN | 不需審核 | 需審核 |
| ROOT | 永不需審核 | 永不需審核 |
| 列於 `exempt_users` 的使用者 | 不需審核 | 不需審核 |

審核開啟期間，受審核使用者也無法以其他方式把內容寫入資源範圍。以下操作會回傳 **403 `APPROVAL_REQUIRED`**：`POST /api/v1/content/write`、`POST /api/v1/content/batch-write`、MCP 的 `write` 與 `edit` 工具、WebDAV `PUT`、從資源範圍外執行的 `POST /api/v1/fs/cp` 與 `POST /api/v1/fs/mv`，以及匯入到資源範圍的 `POST /api/v1/pack/import`。在資源範圍內移動或複製仍然允許，因為這些內容已經核准過。目前受審核使用者建立 Watch、Connector 匯入，或安裝、更新技能時，也會收到 403。

## 政策 {#policy}

政策位於帳戶設定的 `approval` 區段。ADMIN 與 ROOT 可透過 `PATCH /api/v1/admin/accounts/{account_id}/configuration` 修改。

| 欄位 | 型別 | 預設值 | 說明 |
|---|---|---|---|
| `enabled` | boolean | `false` | 為帳戶開啟審核 |
| `scope` | `non_admin` \| `all` | `non_admin` | 受審核的對象（見上表） |
| `exempt_users` | string[] | `[]` | 不需審核的使用者 ID（最多 1000 個） |
| `gated_kinds` | (`resource` \| `skill`)[] | 兩者 | 哪些上傳需要審核 |
| `watch_refresh` | `auto` \| `gate` | `auto` | 既有 Watch 的更新是否需要審核 |
| `allow_self_approval` | boolean | `false` | 允許審核者決定自己的上傳 |
| `ttl_days` | 整數，1–90 | `7` | 待審上傳在此天數後過期 |
| `max_pending_bytes` | 整數 > 0 | 5 GiB | 每個帳戶允許的暫存位元組數；超過後新上傳會收到 429 `APPROVAL_QUOTA_EXCEEDED` |

```bash
curl -X PATCH "$SERVER_URL/api/v1/admin/accounts/acme/configuration" \
  -H "X-API-Key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"settings": {"approval": {"enabled": true, "ttl_days": 7}}}'
```

## API 參考 {#api-reference}

所有端點都作用於呼叫者的帳戶。ADMIN 與 ROOT 可看到帳戶內所有紀錄；其他使用者只能看到自己的紀錄。其他帳戶的紀錄，或非審核者查詢他人的紀錄，都會回傳 404。

紀錄格式如下。來源字串以安全的顯示形式保存：URL 會移除帳密與查詢字串，內嵌文字會轉成內容雜湊標籤。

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

狀態：`pending`、`approved`、`committing`、`committed`、`commit_failed`、`rejected`、`withdrawn`、`expired`。

### 列出與讀取 {#list-and-read}

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/v1/approvals` | 列出紀錄，新的在前。查詢參數：`status`、`kind`、`submitter`、`cursor`、`limit`（1–200，預設 50）。回傳 `{items, next_cursor}` |
| GET | `/api/v1/approvals/summary` | `{pending}`：待審數量（審核者為整個帳戶，其他人為自己的項目） |
| GET | `/api/v1/approvals/{approval_id}` | 單筆紀錄 |
| GET | `/api/v1/approvals/{approval_id}/tree` | 暫存檔案：`{entries: [{path, is_dir, size}], truncated}`（最多 2000 筆） |
| GET | `/api/v1/approvals/{approval_id}/content?path={path}` | 預覽單一暫存檔案（`path` 查詢參數，相對於該上傳）。回傳 `{path, binary, truncated, content}`；文字上限 256 KiB |

### 審核決定 {#decide}

| 方法 | 路徑 | 誰可以呼叫 | 內容 |
|---|---|---|---|
| POST | `/api/v1/approvals/{approval_id}/approve` | ADMIN、ROOT | `{note?, to?, tags?}`。`to` 必須是提交者可寫入的精確資源 URI |
| POST | `/api/v1/approvals/{approval_id}/reject` | ADMIN、ROOT | `{note}`（必填，最多 2000 個字元） |
| POST | `/api/v1/approvals/{approval_id}/withdraw` | 提交者 | 無 |
| POST | `/api/v1/approvals/{approval_id}/retry` | ADMIN、ROOT | 無；重新執行 `commit_failed` 的匯入 |
| POST | `/api/v1/approvals/batch` | ADMIN、ROOT | `{ids, action: "approve" \| "reject", note?}`，最多 100 個 ID；逐一回傳結果或錯誤 |

核准只會把紀錄標記為 `approved`，並在背景開始匯入；請輪詢 `GET /api/v1/approvals/{approval_id}`，直到狀態變為 `committed` 或 `commit_failed`。對同一筆紀錄再次做決定會回傳 409 `APPROVAL_STATE_CONFLICT`。除非開啟 `allow_self_approval`，審核者無法決定自己的上傳。

```bash
curl -X POST "$SERVER_URL/api/v1/approvals/$APPROVAL_ID/approve" \
  -H "X-API-Key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"note": "Looks good"}'
```

## 用戶端 {#clients}

**CLI**

```bash
ov approvals list --status pending
ov approvals show <approval-id>
ov approvals approve <approval-id> --note "Looks good"
ov approvals reject <approval-id> --note "Not for this account"
ov approvals withdraw <approval-id>
```

上傳被暫存待審時，`ov add-resource` 會顯示提示。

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

**MCP：** `add_resource` 會告知代理程式上傳已進入待審，唯讀的 `get_approval` 工具可列出待審上傳，或依 `approval_id` 顯示單筆狀態。

## 錯誤 {#errors}

| 代碼 | HTTP | 發生時機 |
|---|---|---|
| `APPROVAL_REQUIRED` | 403 | 受審核使用者直接寫入資源範圍，或使用目前無法暫存的上傳方式 |
| `APPROVAL_QUOTA_EXCEEDED` | 429 | 暫存此上傳會超過 `max_pending_bytes` |
| `APPROVAL_STATE_CONFLICT` | 409 | 紀錄的狀態已不允許此操作（例如已決定或已過期） |
| `PERMISSION_DENIED` | 403 | 非審核者做決定，或審核者決定自己的上傳 |
| `NOT_FOUND` | 404 | 呼叫者可見範圍內沒有此紀錄 |

## 維運 {#operations}

- 暫存上傳與紀錄存放在 AGFS 中各帳戶內部的 `_system/approvals/` 目錄，不需要資料庫遷移。
- 每台伺服器每 15 分鐘執行一次清理：將逾期紀錄標記為過期、刪除已不需要的暫存，並完成因重新啟動而停在 `approved` 或 `committing` 的匯入。
- 每個決定會寫入一行 `approval decision` 日誌，包含動作、紀錄、執行者與提交者。
