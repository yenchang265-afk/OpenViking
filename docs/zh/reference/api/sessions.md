---
description: 會話生命週期、訊息寫入、上下文用量、兩階段提交歸檔、歷史檢索與外接工具結果的 HTTP API 與 SDK 參考。
---

# 會話 API

會話用於儲存對話訊息、統計上下文用量，並在提交歸檔後觸發後臺長期記憶提取。所有會話介面均按當前認證使用者隔離，使用規範 URI `viking://user/{user_id}/sessions/{session_id}`（基於 URI 的介面同樣接受個人目錄別名 `viking://~/sessions/{session_id}`）。

鑑權、SDK 初始化、標準響應格式和錯誤碼見 [HTTP API 與 SDK 約定](overview.md)；操作流程與 Working Memory 說明見 [記憶與會話指南](../../features/memory-and-sessions.md)。

## 端點總覽

| 方法 | 路徑 | 許可權 | 說明 |
|---|---|---|---|
| `POST` | `/api/v1/sessions` | `USER / ADMIN` | 建立會話 |
| `GET` | `/api/v1/sessions` | `USER / ADMIN` | 列出當前使用者全部會話 |
| `GET` | `/api/v1/sessions/{session_id}` | `USER / ADMIN` | 獲取會話後設資料與用量統計 |
| `PATCH` | `/api/v1/sessions/{session_id}/config` | `USER / ADMIN` | 部分更新會話可變配置 |
| `DELETE` | `/api/v1/sessions/{session_id}` | `USER / ADMIN` | 刪除會話及其歸檔 |
| `POST` | `/api/v1/sessions/{session_id}/messages` | `USER / ADMIN` | 新增單條訊息 |
| `POST` | `/api/v1/sessions/{session_id}/messages/batch` | `USER / ADMIN` | 批次新增 1–100 條訊息 |
| `POST` | `/api/v1/sessions/{session_id}/commit` | `USER / ADMIN` | 歸檔訊息並排隊後臺記憶提取 |
| `GET` | `/api/v1/sessions/{session_id}/context` | `USER / ADMIN` | 按 token 預算組裝上下文 |
| `GET` | `/api/v1/sessions/{session_id}/archives/{archive_id}` | `USER / ADMIN` | 讀取單個歸檔與 SHA-256 雜湊 |
| `POST` | `/api/v1/sessions/{session_id}/archives/{archive_id}/retry` | `USER / ADMIN` | 重試失敗或無持有者的 Phase 2 |
| `POST` | `/api/v1/sessions/history` | `USER / ADMIN` | 搜尋、讀取或概覽已儲存歷史 |
| `GET` | `/api/v1/sessions/{session_id}/tool-results` | `USER / ADMIN` | 列出外接工具結果 |
| `GET` | `/api/v1/sessions/{session_id}/tool-results/{tool_result_id}` | `USER / ADMIN` | 按 Unicode 字元範圍讀取外接工具結果 |
| `GET` | `/api/v1/sessions/{session_id}/tool-results/{tool_result_id}/search?q={q}` | `USER / ADMIN` | 在單個外接工具結果內搜尋 |

## 會話生命週期

### 建立會話

`POST /api/v1/sessions` · 許可權：`USER / ADMIN`

建立新會話（自動生成或使用指定 ID），可選配置記憶策略、提取預設標籤與自動提交策略。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Body | string | 否 | 自動生成 | 自定義會話 ID |
| `memory_policy` | Body | object | 否 | `null` | `self`/`peer` 開關、`working_memory.enabled`（`false`）與 `memory_types`（`null` 允許所有已啟用 schema；含 `experiences` 會啟用 `cases` 和 `trajectories`，否則顯式傳入的 `cases`/`trajectories` 被忽略）。開關須為 JSON 布林值 |
| `auto_commit_policy` | Body | object | 否 | 繼承預設 | 合併到預設值並按範圍裁剪：`pending_token_threshold`（`150000`，`0`–`1000000`）、`message_count_threshold`（`100`，`0`–`1000`）、`idle_timeout_seconds`（`86400`，`0` 或 `300`–`604800`；另需服務端開啟 `memory.session_auto_commit.enabled`，觸發時歸檔全部積壓）、`keep_recent_count`（`0`，`0`–`500`）、`min_commit_interval_seconds`（`0`，`0`–`604800`）。省略時繼承服務端預設配置 |
| `memory_extraction_config` | Body | object | 否 | `null` | 預設記憶提取配置，如 `{"events": {"tags": ["team=search"]}}`（嚴格 `key=value` 字串） |
| `telemetry` | Body | bool \| object | 否 | `false` | 傳 `true` 或 `{"summary": true}` 時返回操作遙測摘要 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/sessions \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"session_id": "a1b2c3d4", "auto_commit_policy": {"message_count_threshold": 40, "keep_recent_count": 10}}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "uri": "viking://user/alice/sessions/a1b2c3d4",
    "user": {"account_id": "default", "user_id": "alice"},
    "auto_commit_policy": {"pending_token_threshold": 150000, "message_count_threshold": 40, "idle_timeout_seconds": 86400, "keep_recent_count": 10, "min_commit_interval_seconds": 0},
    "memory_extraction_config": {"events": {"tags": []}}
  }
}
```

**返回欄位**：`session_id`、規範 `uri`、`user`、生效的 `auto_commit_policy`（停用時為 `null`）、生效的 `memory_extraction_config` 及可選頂層 `telemetry`。常見錯誤：`400 INVALID_ARGUMENT`（未知策略鍵、`idle_timeout_seconds` 位於 `1`–`299`、未知 `memory_types` 或標籤格式非法）。
**SDK**：Python `client.create_session(session_id=..., options=...)` · TypeScript `client.createSession(options)` · Go `client.CreateSession(ctx, opts)`

### 列出會話

`GET /api/v1/sessions` · 許可權：`USER / ADMIN`

列出當前認證使用者擁有的全部會話。

**請求引數**：無。

**請求示例**

```bash
curl http://localhost:1933/api/v1/sessions -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": [
    {"session_id": "a1b2c3d4", "uri": "viking://user/alice/sessions/a1b2c3d4", "is_dir": true},
    {"session_id": "e5f6g7h8", "uri": "viking://user/alice/sessions/e5f6g7h8", "is_dir": true}
  ]
}
```

**返回欄位**：`result[]` 每項包含 `session_id`、規範 `uri` 與 `is_dir`。
**SDK**：Python `client.list_sessions()` · TypeScript `client.listSessions()` · Go `client.ListSessions(ctx)`

### 獲取會話詳情

`GET /api/v1/sessions/{session_id}` · 許可權：`USER / ADMIN`

獲取會話後設資料、當前與累計訊息數、token 用量、記憶提取計數及生效配置。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `auto_create` | Query | bool | 否 | `false` | 會話不存在時是否自動建立；為 `false` 時返回 `404 NOT_FOUND` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/sessions/a1b2c3d4?auto_create=false" -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "uri": "viking://user/alice/sessions/a1b2c3d4",
    "created_at": "2026-03-23T10:00:00+08:00",
    "updated_at": "2026-03-23T11:30:00+08:00",
    "message_count": 5,
    "total_message_count": 20,
    "commit_count": 3,
    "pending_tokens": 450,
    "memories_extracted": {"profile": 1, "preferences": 2, "events": 1, "total": 4},
    "last_commit_at": "2026-03-23T11:00:00+08:00",
    "llm_token_usage": {"prompt_tokens": 5200, "completion_tokens": 1800, "total_tokens": 7000, "cached_tokens": 1200, "reasoning_tokens": 800},
    "user": {"account_id": "default", "user_id": "alice"},
    "auto_commit_policy": null,
    "memory_extraction_config": {"events": {"tags": []}}
  }
}
```

**返回欄位**：`message_count`（當前未歸檔訊息數）、`total_message_count`（累計歸檔與活躍訊息數，舊會話可能省略）、`commit_count`、`pending_tokens`、`memories_extracted`、`llm_token_usage`、`auto_commit_policy`（停用時為 `null`）與 `memory_extraction_config`。常見錯誤：不存在且 `auto_create=false` 時返回 `404 NOT_FOUND`。
**SDK**：Python `client.get_session(session_id, auto_create=False)` · TypeScript `client.getSession(sessionId, autoCreate)` · Go `client.GetSession(ctx, sessionID, opts)`

### 更新會話配置

`PATCH /api/v1/sessions/{session_id}/config` · 許可權：`USER / ADMIN`

部分更新會話的記憶提取預設配置或 `auto_commit_policy`（僅 `/config` 子路徑接受 `PATCH`）。儲存 `auto_commit_policy` 會立即檢查現有積壓，超閾值時在後臺觸發自動提交。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `memory_extraction_config` | Body | object | 否 | 省略 | 支援 `events.tags`（`key=value`，保留輸入大小寫，去空白並按精確鍵去重；`[]` 清空；省略保持不變） |
| `auto_commit_policy` | Body | object \| `null` | 否 | 省略 | 傳 object 僅合併傳入欄位並沿用建立邊界（子欄位不可為 `null`）；傳 `null` 停用自動提交；省略保持不變 |
| `telemetry` | Body | bool \| object | 否 | `false` | 是否返回操作遙測摘要 |

**請求示例**

```bash
curl -X PATCH http://localhost:1933/api/v1/sessions/a1b2c3d4/config \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"memory_extraction_config": {"events": {"tags": ["team=search"]}}, "auto_commit_policy": {"message_count_threshold": 25}}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "auto_commit_policy": {"pending_token_threshold": 150000, "message_count_threshold": 25, "idle_timeout_seconds": 86400, "keep_recent_count": 0, "min_commit_interval_seconds": 0},
    "memory_extraction_config": {"events": {"tags": ["team=search"]}}
  }
}
```

**返回欄位**：`session_id`、生效的 `auto_commit_policy`（停用時為 `null`）與 `memory_extraction_config`。空物件 `{}` 為合法無操作請求。常見錯誤：`404 NOT_FOUND`、`400 INVALID_ARGUMENT`（未知欄位或策略子欄位為 `null`）。
**SDK**：Python `client.update_session_config(session_id, options=...)` · TypeScript `client.updateSessionConfig(sessionId, options)` · Go `client.UpdateSessionConfig(ctx, sessionID, opts)`

### 刪除會話

`DELETE /api/v1/sessions/{session_id}` · 許可權：`USER / ADMIN`

永久刪除會話目錄、活躍訊息、歸檔歷史與會話審計記錄，無自動撤銷。已提取的長期記憶與會話級隱私配置（`category=session`、`target_key=session_id`）保留。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 要刪除的會話 ID |

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/sessions/a1b2c3d4 -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {"session_id": "a1b2c3d4"}
}
```

**返回欄位**：被刪除會話的 `session_id`。常見錯誤：會話不存在時返回 `404 NOT_FOUND`。
**SDK**：Python `client.delete_session(session_id)` · TypeScript `client.deleteSession(sessionId)` · Go `client.DeleteSession(ctx, sessionID)`

## 訊息寫入

### 新增單條訊息

`POST /api/v1/sessions/{session_id}/messages` · 許可權：`USER / ADMIN`

向會話追加單條訊息（會話不存在時自動建立），並在寫入後檢查自動提交閾值。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `role` | Body | string | 是 | — | `"user"` 或 `"assistant"` |
| `content` | Body | string | 條件必填 | `null` | 純文本訊息；與 `parts` 二選一，同時傳入時以 `parts` 為準 |
| `parts` | Body | object[] | 條件必填 | `null` | 結構化片段字典陣列（Python SDK 亦接受 `TextPart`/`ImagePart`/`ContextPart`/`ToolPart`）：`text`（`text`）、`image_url`（`image_url: {"url", "detail"}`，記憶提取時可由 VLM 描述）、`context`（`uri`、`context_type`：`resource`\|`memory`\|`skill`、`abstract`）、`tool`（`tool_id`、`tool_name`、`skill_uri`、`tool_input`、`tool_status`：`pending`\|`running`\|`completed`\|`error`、`tool_output`） |
| `peer_id` | Body | string | 否 | `null` | 穩定互動物件 ID |
| `interrupted` | Body | bool | 否 | `false` | 助手回覆中途中斷時設為 `true`（歷史讀取時保留） |
| `created_at` | Body | string | 否 | `null` | 可選 ISO 8601 時間戳 |
| `turn_id` | Body | string | 否 | `null` | 邏輯輪次 ID |
| `message_kind` | Body | string | 否 | `null` | `"user_query"`、`"assistant_step"`、`"tool_transport"` 或 `"checkpoint"` |
| `source_message_ids` | Body | string[] | 否 | `null` | 關聯的源訊息 ID 列表 |
| `telemetry` | Body | bool \| object | 否 | `false` | 是否返回操作遙測摘要 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/messages \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"role": "assistant", "parts": [{"type": "text", "text": "Use OAuth 2.0."}, {"type": "context", "uri": "viking://resources/docs/auth/", "context_type": "resource", "abstract": "Auth guide"}]}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {"session_id": "a1b2c3d4", "message_count": 2, "pending_tokens": 184}
}
```

**返回欄位**：`session_id`、`message_count`（當前活躍訊息數）與 `pending_tokens`（寫入後未提交 token 數）。常見錯誤：`400 INVALID_ARGUMENT`（缺少 `content` 與 `parts`、片段結構或 URI 非法）。
**SDK**：Python `client.add_message(session_id, role, content=..., parts=..., peer_id=..., options=...)` · TypeScript `client.addMessage(sessionId, message)` · Go `client.AddMessage(ctx, sessionID, role, opts)`

### 批次新增訊息

`POST /api/v1/sessions/{session_id}/messages/batch` · 許可權：`USER / ADMIN`

在單次請求中批次追加 1–100 條訊息（會話不存在時自動建立），並在整批寫入完成後評估一次自動提交閾值。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `messages` | Body | object[] | 是 | — | 1–100 條訊息物件，欄位與「新增單條訊息」一致（`role`、`content`/`parts`、`peer_id`、`interrupted`、`created_at`、`turn_id`、`message_kind`、`source_message_ids`） |
| `telemetry` | Body | bool \| object | 否 | `false` | 是否返回操作遙測摘要 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/messages/batch \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"messages": [{"role": "user", "content": "How do I authenticate?"}, {"role": "assistant", "content": "Use X-API-Key or Bearer tokens."}]}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {"session_id": "a1b2c3d4", "message_count": 5, "added": 2, "pending_tokens": 420}
}
```

**返回欄位**：`session_id`、`message_count`（當前活躍訊息數）、`added`（本次寫入條數）與 `pending_tokens`。常見錯誤：`400 INVALID_ARGUMENT`（超過 100 條或單條訊息欄位非法）。
**SDK**：Python `client.batch_add_messages(session_id, messages, options=...)` · TypeScript `client.batchAddMessages(sessionId, messages, options)` · Go `client.BatchAddMessages(ctx, sessionID, messages, opts)`

## 提交、上下文與歸檔

### 提交會話

`POST /api/v1/sessions/{session_id}/commit` · 許可權：`USER / ADMIN`

執行兩階段提交：Phase 1 同步按保留策略歸檔訊息並返回 `task_id`；Phase 2 非同步執行長期記憶提取（寫入 `memory_diff.json`，見[記憶與 Agent 進化 API](memory.md)），僅在啟用 Working Memory 時生成摘要，同會話按歸檔序號序列執行（`archive_N+1` 等待 `archive_N/.done`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 要提交的會話 ID |
| `keep_recent_count` | Body | int | 否 | `0` | 提交後保留為活躍狀態的最近訊息數（`0`–`10000`；`0` 歸檔全部） |
| `enable_working_memory` | Body | bool \| `null` | 否 | `null` | 僅覆蓋本次 WM 開關；`null` 按 `.meta.json` → `settings/user_config.json` → 核心預設值（`false`）解析，拒絕非布林值 |
| `reset_context` | Body | bool | 否 | `false` | 僅 HTTP：歸檔全部訊息並追加 `context_reset` 空邊界 `.done`，阻斷後續摘要繼承重置前 overview；要求 `keep_recent_count=0` 且不設 `retention_mode` |
| `retention_mode` | Body | `"turn_budget"` | 否 | `null` | 啟用邏輯輪次保留；設定 `keep_recent_turn_count`、`retained_message_token_budget` 或 `min_raw_tail_steps` 時必填 |
| `keep_recent_turn_count` | Body | int | 否 | `null` | 最多保留的最新邏輯使用者輪次數（`0`–`10000`） |
| `retained_message_token_budget` | Body | int | 否 | `null` | 保留原文訊息與 checkpoint 的 token 預算（`>= 1`） |
| `min_raw_tail_steps` | Body | int | 否 | `null` | 至少原樣保留的最新原子助手步驟數（`0`–`10000`） |
| `session_window_context` | Body | int | 否 | `null` | 用於推導 WM 預算的模型上下文視窗（`>= 1`） |
| `summary_token_ratio` | Body | float | 否 | `null` | WM 摘要預算佔 `session_window_context` 的比例（`> 0`） |
| `retained_token_ratio` | Body | float | 否 | `null` | 保留原文預算佔 `session_window_context` 的比例（`> 0`） |
| `reasoning_effort` | Body | string | 否 | `null` | 透傳給 WM 生成的推理強度引數 |
| `extraction_metadata` | Body | object | 否 | `null` | `{"event": {"tags": ["key=value"]}}` 覆蓋會話預設事件標籤（`[]` 停用預設標籤注入） |
| `telemetry` | Body | bool \| object | 否 | `false` | 是否返回操作遙測摘要 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/commit \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"keep_recent_count": 0}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "status": "accepted",
    "task_id": "tsk_01j9x",
    "archive_uri": "viking://user/alice/sessions/a1b2c3d4/history/archive_001",
    "archived": true,
    "effective_enable_working_memory": false
  }
}
```

**返回欄位**：產生歸檔時返回 `status: "accepted"`、`task_id`、`archive_uri`、`archived: true` 與 `effective_enable_working_memory`，須輪詢 `GET /api/v1/tasks/{task_id}`（[後臺任務 API](system-and-ops.md)）至 `completed` 並顯式處理 `failed`/`cancelled`。空會話或全部訊息處於保留視窗時返回 `status: "skipped"`、`task_id: null`、`archive_uri: null`、`archived: false` 與 `reason`。提取記憶中提及 `viking://resources/...` 時會保留為 Markdown 連結並記錄至 `MEMORY_FIELDS.resource_refs`。原獨立 `extract` 端點已移除。常見錯誤：若更早歸檔失敗且無 `.done` 返回 `412 FAILED_PRECONDITION`；引數組合衝突返回 `400 INVALID_ARGUMENT`。
**SDK**：Python `client.commit_session(session_id, keep_recent_count=..., options=...)` · TypeScript `client.commitSession(sessionId, options)` · Go `client.CommitSession(ctx, sessionID, opts)`

### 獲取會話上下文

`GET /api/v1/sessions/{session_id}/context` · 許可權：`USER / ADMIN`

按 `token_budget` 組裝可直接送入 LLM 的會話上下文：優先為未完成歸檔與活躍訊息分配預算，剩餘預算分配給 `latest_archive_overview`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `token_budget` | Query | int | 否 | `128000` | 非負總 token 預算（`>= 0`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/sessions/a1b2c3d4/context?token_budget=128000" -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "latest_archive_overview": "# Session Summary\n\nUser configured deployment and auth.",
    "pre_archive_abstracts": [],
    "messages": [
      {"id": "msg_live_1", "role": "user", "parts": [{"type": "text", "text": "Next step?"}], "created_at": "2026-03-24T09:10:11Z"}
    ],
    "estimatedTokens": 29,
    "stats": {"totalArchives": 2, "includedArchives": 0, "droppedArchives": 2, "failedArchives": 0, "activeTokens": 10, "archiveTokens": 19}
  }
}
```

**返回欄位**：`latest_archive_overview`（預算允許時的最新已完成歸檔概覽）、`pre_archive_abstracts`（相容欄位固定返回 `[]`，請直接檢查 `latest_archive_overview` 而非 `stats.includedArchives`）、`messages`（未完成歸檔與活躍訊息）、`estimatedTokens` 與 `stats`。常見錯誤：`400 INVALID_ARGUMENT`（`token_budget < 0`）、`404 NOT_FOUND`。
**SDK**：Python `client.get_session_context(session_id, token_budget=128000)` · TypeScript `client.getSessionContext(sessionId, tokenBudget)` · Go `client.GetSessionContext(ctx, sessionID, tokenBudget)`

### 讀取會話歸檔

`GET /api/v1/sessions/{session_id}/archives/{archive_id}` · 許可權：`USER / ADMIN`

讀取單個歸檔的狀態、摘要、原始訊息列表與 `messages_sha256`（失敗與待處理歸檔同樣返回原文供重試前檢查）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `archive_id` | Path | string | 是 | — | 歸檔 ID，如 `archive_002` |

**請求示例**

```bash
curl http://localhost:1933/api/v1/sessions/a1b2c3d4/archives/archive_002 -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "archive_id": "archive_002",
    "status": "completed",
    "abstract": "User discussed deployment and authentication setup.",
    "overview": "# Session Summary\n\nUser discussed deployment and auth setup.",
    "messages_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    "messages": [
      {"id": "msg_archive_1", "role": "user", "parts": [{"type": "text", "text": "How should I deploy this service?"}], "created_at": "2026-03-24T08:55:01Z"}
    ]
  }
}
```

**返回欄位**：`status`（`"completed"` \| `"failed"` \| `"pending"`）、`abstract` 與 `overview`（關閉 WM 的已完成歸檔為空串，讀取時不補生成）、`messages_sha256`（原樣傳給「重試會話歸檔」）、`messages[]` 及失敗歸檔附帶的 `failure`。常見錯誤：歸檔不存在、損壞或已完成歸檔缺少必需 overview 時返回 `404 NOT_FOUND`。
**SDK**：Python `client.get_session_archive(session_id, archive_id)` · TypeScript `client.getSessionArchive(sessionId, archiveId)` · Go `client.GetSessionArchive(ctx, sessionID, archiveID)`

### 重試會話歸檔

`POST /api/v1/sessions/{session_id}/archives/{archive_id}/retry` · 許可權：`USER / ADMIN`

通過 `messages.jsonl` 的 SHA-256 雜湊校驗，為失敗或無持有者的 Phase 1 就緒歸檔重新排隊 Phase 2。重試不會重建後續歸檔的 Working Memory，且舊訊息會基於當前記憶狀態重新合併（重試後請檢查 `memory_diff.json`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `archive_id` | Path | string | 是 | — | 歸檔 ID，須匹配 `^archive_[0-9]+$` |
| `expected_messages_sha256` | Body | string | 是 | — | 從「讀取會話歸檔」原樣複製的 64 位小寫十六進位制 `messages_sha256` |
| `allow_ownerless_ready` | Body | bool | 否 | `false` | 允許恢復無佇列或任務持有者的 Phase 1 就緒歸檔 |
| `allow_cancelled_failure` | Body | bool | 否 | `false` | 允許重試失敗原因為取消（cancelled）的歸檔 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/archives/archive_002/retry \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"expected_messages_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "status": "accepted",
    "task_id": "0b6c1234",
    "archive_uri": "viking://user/alice/sessions/a1b2c3d4/history/archive_002",
    "previous_task_id": "9f1e5678",
    "recovery_kind": "failed",
    "completed_memory_steps": {}
  }
}
```

**返回欄位**：輪詢 `GET /api/v1/tasks/{task_id}` 至 `completed`；`completed_memory_steps` 中已落盤的步驟不會重複應用。歸檔仍被持有時返回 `status: "skipped"`（`reason` 為 `already_covered`、`archive_owned`、`session_busy`）。常見錯誤：已完成、雜湊不匹配、未放行的取消類失敗或缺少持久進度的 `memory_diff.json` 返回 `412 FAILED_PRECONDITION`。
**SDK**：僅 HTTP（無 Python / TypeScript / Go 封裝）

## 會話歷史檢索

### 檢索會話歷史

`POST /api/v1/sessions/history` · 許可權：`USER / ADMIN`

對所有含 `messages.jsonl` 的歸檔與去重後的活躍尾部執行只讀線性掃描，自動展開外接工具輸出並應用讀取時隱私脫敏（不建立會話；與 MCP 工具 `session_history` 共用服務端實現）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `action` | Body | string | 是 | — | `"search"`、`"read"` 或 `"overview"` |
| `session` | Body | string | 是 | — | 逗號分隔會話 ID，從新到舊（最多使用前 10 個，最長 2,000 字元） |
| `query` | Body | string | 條件必填 | `""` | `search` 必填：不區分大小寫字面量搜尋（最長 500 字元；多詞無命中時回退至包含全部詞的條目） |
| `role` | Body | string | 否 | `""` | `search` 過濾：`"user"`、`"assistant"` 或 `"tool"`（僅含工具結果的 user 訊息計作 `"tool"`） |
| `from_id` | Body | string | 否 | `""` | `search` 閉區間起始條目 ID（最長 140 字元） |
| `to_id` | Body | string | 否 | `""` | `search` 閉區間結束條目 ID（最長 140 字元） |
| `id` | Body | string | 條件必填 | `""` | `read` 必填：條目 ID `<sha256前6位>#<序號>`（亦接受 `#<序號>` 或 `<序號>`；`turn_budget` 下活躍尾部帶 `~` 字首） |
| `before` | Body | int | 否 | `0` | `read` 向前附帶的相鄰條目數（`0`–`20`，每條約 400 token 上限） |
| `after` | Body | int | 否 | `0` | `read` 向後附帶的相鄰條目數（`0`–`20`，每條約 400 token 上限） |
| `offset` | Body | int | 否 | `0` | `read` 渲染文本起始字元偏移（可直接複用 `search` 的 `@offset`） |
| `limit` | Body | int | 否 | 依動作而定 | `search`：最大行數（`20`，上限 `50`）；`read`：最大字元數（`4000`，上限 `16000`）；`overview`：最大歸檔行數（`10`，上限 `30`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/sessions/history \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"action": "search", "session": "a1b2c3d4", "query": "ECONNREFUSED", "limit": 5}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "text": "Session a1b2c3d4 = 7dcf40: 3 items (7dcf40#1 to 7dcf40#3).\n[7dcf40#2 @150] assistant · 2026-11-01T10:00:10Z\n| Error: connect ECONNREFUSED 10.0.3.7:5432",
    "ids": ["7dcf40#2"],
    "has_more": false
  }
}
```

**返回欄位**：`text`（面向模型的渲染文本，單次掃描上限約 32 MB、返回上限約 4,000 token，<code v-pre>{{ov_privacy:…}}</code> 佔位符永不還原）、`ids[]` 與 `has_more`。缺少會話或引數非法時以 HTTP `200` 將診斷資訊寫入 `result.text`。
**SDK**：HTTP 與 MCP `session_history`（無 Python / TypeScript / Go 封裝）

## 外接工具結果

### 列出外接工具結果

`GET /api/v1/sessions/{session_id}/tool-results` · 許可權：`USER / ADMIN`

列出會話訊息中因體積過大而被外接儲存的工具結果清單。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `tool_name` | Query | string | 否 | `null` | 按工具名稱過濾 |
| `limit` | Query | int | 否 | `50` | 最大返回條數（`>= 1`） |

**請求示例**

```bash
curl --get http://localhost:1933/api/v1/sessions/a1b2c3d4/tool-results \
  -H "X-API-Key: your-key" --data-urlencode "tool_name=search" --data-urlencode "limit=50"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "tool_results": [
      {
        "tool_result_id": "tr_search_a1b2c3",
        "tool_name": "search",
        "original_chars": 48210,
        "preview_chars": 2000,
        "mime_type": "text/plain",
        "synopsis_kind": "text",
        "storage_uri": "viking://user/alice/sessions/a1b2c3d4/tool-results/tr_search_a1b2c3",
        "offset_unit": "unicode_code_point"
      }
    ]
  }
}
```

**返回欄位**：`tool_results[]` 包含 `tool_result_id`、`tool_name`、`original_chars`、`preview_chars`、`mime_type`、`synopsis_kind`、`storage_uri` 與 `offset_unit`。常見錯誤：會話不存在時返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP（無 Python / TypeScript / Go 封裝）

### 讀取外接工具結果

`GET /api/v1/sessions/{session_id}/tool-results/{tool_result_id}` · 許可權：`USER / ADMIN`

按 Unicode 碼位範圍分段讀取單個外接工具結果。返回文本中的敏感值可能以佔位符形式展示，如需還原請通過[內容 API](content.md)讀取對應檔案。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `tool_result_id` | Path | string | 是 | — | 外接工具結果 ID |
| `offset` | Query | int | 否 | `0` | 起始 Unicode 字元偏移（`>= 0`） |
| `limit` | Query | int | 否 | `20000` | 最大返回 Unicode 字元數（`>= 0`，傳 `-1` 讀至結尾） |
| `include_metadata` | Query | bool | 否 | `true` | 是否在響應中附帶 `metadata` |

**請求示例**

```bash
curl --get http://localhost:1933/api/v1/sessions/a1b2c3d4/tool-results/tr_search_a1b2c3 \
  -H "X-API-Key: your-key" --data-urlencode "offset=0" --data-urlencode "limit=20000"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "tool_result_id": "tr_search_a1b2c3",
    "content": "A chunk of the tool output...",
    "offset": 0,
    "limit": 20000,
    "offset_unit": "unicode_code_point",
    "total_chars": 48210,
    "has_more": true,
    "metadata": {"tool_name": "search", "mime_type": "text/plain", "sha256": "e3b0c44298fc1c149afbf4c8996fb924"}
  }
}
```

**返回欄位**：`content`、`offset`、`limit`、`offset_unit`（`"unicode_code_point"`）、`total_chars`、`has_more` 及可選 `metadata`（`include_metadata=false` 時省略）。繼續分頁時將 `offset` 增加當前 `content` 的 Unicode 字元數。常見錯誤：`400 INVALID_ARGUMENT`（`limit < -1`）、`404 NOT_FOUND`。
**SDK**：僅 HTTP（無 Python / TypeScript / Go 封裝）

### 搜尋外接工具結果

`GET /api/v1/sessions/{session_id}/tool-results/{tool_result_id}/search?q={q}` · 許可權：`USER / ADMIN`

在單個外接工具結果內搜尋關鍵詞，返回命中的 Unicode 偏移量及上下文片段。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | — | 會話 ID |
| `tool_result_id` | Path | string | 是 | — | 外接工具結果 ID |
| `q` | Query | string | 是 | — | 非空搜尋詞（`min_length=1`） |
| `limit` | Query | int | 否 | `20` | 最大命中條數（`>= 1`） |
| `context_chars` | Query | int | 否 | `300` | 每條命中前後附帶的上下文字元數（`>= 0`） |

**請求示例**

```bash
curl --get http://localhost:1933/api/v1/sessions/a1b2c3d4/tool-results/tr_search_a1b2c3/search \
  -H "X-API-Key: your-key" --data-urlencode "q=authentication" --data-urlencode "limit=20"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "tool_result_id": "tr_search_a1b2c3",
    "matches": [
      {"offset": 1284, "offset_unit": "unicode_code_point", "snippet": "...authentication failed..."}
    ]
  }
}
```

**返回欄位**：`tool_result_id` 與 `matches[]`（`offset`、`offset_unit`、`snippet`），可將 `offset` 直接傳給「讀取外接工具結果」檢視更多上下文。常見錯誤：`400 INVALID_ARGUMENT`（`q` 為空）、`404 NOT_FOUND`。
**SDK**：僅 HTTP（無 Python / TypeScript / Go 封裝）

## 相關文件

- [記憶與 Agent 進化 API](memory.md)
- [HTTP API 與 SDK 約定](overview.md)
- [系統狀態、任務與可觀測 API](system-and-ops.md)
- [內容 API](content.md)
- [記憶與會話指南](../../features/memory-and-sessions.md)
- [CLI 命令參考](../cli/ov.md)
