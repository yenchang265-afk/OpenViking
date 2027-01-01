---
description: 健康檢查、系統狀態、後臺任務查詢與取消、執行觀測（Observer）與 Prometheus 指標的 HTTP API 參考。
---

# 系統狀態、任務與可觀測 API

本頁提供存活/就緒探針、系統狀態、一致性檢查、後臺任務、元件級 Observer 與 Prometheus 指標的 HTTP 介面契約。認證請求頭、SDK 初始化和標準響應格式見 [HTTP API 與 SDK 約定](overview.md)。

> **單次請求效能分析**：在 `ov.conf` 中開啟 `server.profile_enabled = true` 後，任意返回 JSON 的端點均支援中介軟體引數 `?profile=1`（`1`、`true`、`yes` 或 `on`），僅對當次響應追加 `profile` 欄位（`pstats` 行陣列）。

## 系統狀態

### 存活檢查

`GET /health` · 許可權：`可選`

基礎存活探針，返回服務端版本號、健康標誌與認證模式。攜帶憑據時會解析身份並返回 `account_id`、`user_id`、`role`（憑據無效返回 `401`）。`trusted` 模式下同時攜帶 `X-OpenViking-Account` 與 `X-OpenViking-User` 時須提供匹配的 root API Key（localhost 亦然），且 `root_api_key_required` 恆為 `true`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `profile` | Query | string | 否 | `—` | 傳 `1`、`true`、`yes` 或 `on` 時附加本次請求的 `cProfile` 輸出（需服務端開啟 `server.profile_enabled = true`） |

**請求示例**

```bash
curl "http://localhost:1933/health?profile=1"
```

**返回示例**

```json
{
  "status": "ok",
  "healthy": true,
  "version": "0.5.6",
  "auth_mode": "api_key"
}
```

**返回欄位**：`status`（`"ok"`）、`healthy`（`boolean`）、`version`（`string`）、`auth_mode`（`"dev"` / `"api_key"` / `"trusted"`）、可選 `root_api_key_required`（`trusted` 模式下為 `true`）、解析出的身份欄位（`account_id`、`user_id`、`role`）及可選 `profile`（`string[]`）。不使用 `result` 包裝。憑據無效時返回 `401 UNAUTHENTICATED`。
**SDK**：Python `client.health()` · TypeScript `client.health()` · Go `client.Health(ctx)`

### 就緒探針

`GET /ready` · 許可權：`無`

面向 Kubernetes 等編排環境的就緒探針，檢查 `agfs`、`vectordb`、`api_key_manager`、`embedding`（僅校驗啟動初始化，不請求上游）及 `ollama`（僅配置時檢查）。所有已配置子系統就緒返回 `200 OK`，初始化中或任意檢查未通過返回 `503 Service Unavailable`。

**請求引數**：無。

**請求示例**

```bash
curl http://localhost:1933/ready
```

**返回示例**

```json
{
  "status": "ready",
  "checks": {
    "agfs": {
      "status": "ok",
      "checks": {
        "filesystem": "ok"
      }
    },
    "vectordb": "ok",
    "api_key_manager": "ok",
    "embedding": "ok",
    "ollama": "not_configured"
  }
}
```

**返回欄位**：不使用標準響應格式中的 `result` 包裝。`status` 為 `"ready"`（`200`）或 `"not_ready"`（`503`）；啟動初始化階段返回 `503` 與 `{"status": "not_ready", "reason": "initializing"}`。檢查項值為 `"ok"`、`"not_configured"`、`"not_supported"` 視為通過；`"unhealthy"`、`"not_initialized"`、`"unreachable"`、`"error"` 視為失敗。
**SDK**：僅 HTTP。

### 查詢系統狀態

`GET /api/v1/system/status` · 許可權：`已認證使用者`

返回服務端初始化狀態與當前認證呼叫方的 `user_id`（來自 API Key 或身份請求頭），便於客戶端拼接多租戶路徑。公開 SDK 的 `get_status()` / `getStatus()` / `GetStatus()` 呼叫的是 `/api/v1/observer/system`，查詢本端點請使用 HTTP。

**請求引數**：無。

**請求示例**

```bash
curl http://localhost:1933/api/v1/system/status \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "initialized": true,
    "user": "alice"
  }
}
```

**返回欄位**：`result.initialized`（`boolean`）與 `result.user`（`string`，當前認證呼叫方 `user_id`）。
**SDK**：僅 HTTP。

### 檢查資料一致性

`POST /api/v1/system/consistency` · 許可權：`已認證使用者`

校驗指定 Viking URI 子樹的檔案系統與向量索引一致性，返回彙總統計及最多 20 條缺失索引記錄。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | string | 是 | `—` | 待校驗的 Viking URI 子樹 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/system/consistency \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"uri": "viking://resources/my-project"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "ok": false,
    "expected_count": 3,
    "missing_record_count": 1,
    "missing_records_truncated": false,
    "missing_records": [
      {
        "uri": "viking://resources/my-project/README.md",
        "path": "README.md",
        "level": 2,
        "key": "README.md#level=2"
      }
    ]
  }
}
```

**返回欄位**：`result.ok`（`boolean`）、`expected_count`（`integer`）、`missing_record_count`（`integer`）、`missing_records_truncated`（`boolean`，缺失超過 20 條時為 `true`）及 `missing_records`（最多 20 條，含 `uri`、`path`、`level`、`key`）。
**SDK**：Python `client.check_consistency(uri)` · TypeScript `client.checkConsistency(uri)` · Go `client.CheckConsistency(ctx, uri)`

### 等待佇列處理完成

`POST /api/v1/system/wait` · 許可權：`已認證使用者`

等待後臺處理佇列排空。作用域按呼叫方角色自動隔離：`ROOT` 等待全域執行態佇列並返回原始佇列錯誤資訊；非 `ROOT` 呼叫方僅等待當前認證帳號未完成的非 `Inline` Work，並返回脫敏後的 `"Queue processing error"`。本介面不限定為最近一次請求，須檢查各佇列的 `error_count` 與 `errors`；確認單次匯入或提交請輪詢 `task_id`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `timeout` | Body | number | 否 | `null` | 已廢棄並忽略，請在 HTTP 客戶端側配置超時 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/system/wait \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "Embedding": {
      "processed": 10,
      "requeue_count": 0,
      "error_count": 0,
      "errors": []
    },
    "Semantic": {
      "processed": 10,
      "requeue_count": 0,
      "error_count": 0,
      "errors": []
    }
  }
}
```

**返回欄位**：按佇列名（`Embedding`、`Semantic`）索引的物件，含 `processed`、`requeue_count`、`error_count` 與 `errors`（`string[]`）。支援空請求體呼叫。
**SDK**：Python `client.wait_processed()` · TypeScript `client.waitProcessed()` · Go `client.WaitProcessed(ctx)`

## 後臺任務

非同步介面返回持久化於 AGFS 的 `task_id`。非終態為 `pending`、`running`、`cancelling`；終態為 `completed`、`failed`、`cancelled`。停止輪詢不會取消後臺任務。

### 提交任務

`POST /api/v1/tasks/emit` · 許可權：`使用者 / 管理員`（非 dev 模式下需租戶身份）

為當前認證使用者或當前帳號下全部活躍成員建立持久化的單次 `directory_expire` 任務。預設 `scope="user"` 只作用於呼叫者本人目錄；顯式傳入 `scope="account"` 時通過帳號儲存分頁遍歷當前帳號下非 `GLOBAL` 的活躍使用者（僅 `ADMIN` 可用，不允許指定其他帳號或單個他人使用者）。非 dev 模式下，ROOT API key 和不帶租戶身份的 trusted 請求會被拒絕。

各 `target` 的覆蓋範圍與清理規則如下：

| `target` | 覆蓋範圍 | 清理規則 |
|---|---|---|
| `events` | 目標使用者及其 peer 的事件 memory 日曆目錄（`YYYY/MM/DD`） | 只刪除日期完整早於 cutoff 日期的日期目錄，cutoff 當天整日保留 |
| `sessions` | 目標使用者的整會話目錄（包括 `history` 下的歸檔） | 以 best-effort 方式清理，且不持外層會話樹鎖 |
| `temp` | 目標使用者的 `viking://buckets/temp/{user_id}` 日桶 | 清理整日目錄，仍被活躍 OVPack 任務引用的日期保留；預設 TTL 為 2d，`older_than` 最小仍為 1d；每次 shared temp 上傳成功後，會通過使用者 temp 目錄下的標記檔案，每 UTC 日最多自動觸發一次當前使用者的 `temp` target 清理，避免日內重複掃描 |
| `memory_bucket` | 目標使用者的 `viking://buckets/user/{user_id}/memory` 日桶（多模態記憶圖片） | 僅清理日期完整早於 cutoff 日期的日目錄，不設定自動過期檢查，由本任務統一處理 |
| `all` | 當前已實現的全部 target | 展開為當前已實現的全部 target |

`older_than` 僅接受正整數天（例如 `1d`）；提交時固化 cutoff，worker 重試不會重新計算。任務不維護 TTL 索引，也不依賴內建排程器。完成後通過 `result.targets.<target>` 彙總 `scanned`、`deleted`、`skipped`、`failed`（有失敗時包含最多 20 條 `errors`），`scope="account"` 還會返回 `result.users`（`scanned` / `failed`）。進度查詢和取消複用任務 API。CLI：`ov task emit --task-type directory_expire --args '{"target":"all","older_than":"1d"}'` 或管理員帳號級清理 `ov task emit --task-type directory_expire --args 'scope:account,older_than:30d'`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_type` | Body | string | 是 | — | 任務型別，當前支援 `directory_expire` |
| `args` | Body | object | 是 | — | 任務型別對應的引數物件 |

`directory_expire` 的 `args` 包含：

| 欄位 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|
| `scope` | string | 否 | `user` | 清理範圍：`user`（僅當前呼叫者）或 `account`（當前帳號下活躍非 `GLOBAL` 成員，僅 `ADMIN` 可用） |
| `target` | string | 否 | `all` | 清理目標：`events`、`sessions`、`temp`、`memory_bucket` 或 `all` |
| `older_than` | string | 是 | — | 正整數天，格式為 `Nd`，例如 `1d` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/tasks/emit \
  -H "X-API-Key: your-key" \
  -H "Content-Type: application/json" \
  -d '{"task_type":"directory_expire","args":{"target":"all","older_than":"1d"}}'

# 管理員清理當前帳號下全部活躍非 GLOBAL 成員
curl -X POST http://localhost:1933/api/v1/tasks/emit \
  -H "X-API-Key: your-admin-key" \
  -H "Content-Type: application/json" \
  -d '{"task_type":"directory_expire","args":{"scope":"account","target":"all","older_than":"30d"}}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "uuid-xxx",
    "task_type": "directory_expire",
    "status": "pending",
    "resource_id": "directory_task"
  }
}
```

**返回欄位**：HTTP `202`，返回任務記錄（`scope="account"` 時 `resource_id` 為 `directory_task:account`）；後續通過 `result.task_id` 查詢或取消。完成結果見“查詢單個任務”。請求體頂層及 `args` 中的未知欄位會被拒絕而不是靜默忽略。錯誤碼：非 dev 模式下 ROOT、trusted 請求缺少租戶身份或非 `ADMIN` 使用 `scope="account"` 返回 `403 PERMISSION_DENIED`；同範圍已有活躍清理任務返回 `409 CONFLICT`；`task_type` 不支援或任務引數非法返回 `400 INVALID_ARGUMENT`；畸形或未知欄位按標準校驗錯誤響應返回。

### 查詢單個任務

`GET /api/v1/tasks/{task_id}` · 許可權：`任務歸屬使用者 / ROOT`

查詢單個後臺任務的狀態、可空執行階段、結果、錯誤資訊及可選的執行事件歷史。普通使用者僅可查詢本人任務，`ROOT` 另可查詢系統任務。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | `—` | 非同步介面返回的後臺任務 ID |
| `include_events` | Query | boolean | 否 | `false` | 為 `true` 時附加 `result.execution_events`（單任務最多 64 條 / 32 KiB） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/tasks/uuid-xxx?include_events=true" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "uuid-xxx",
    "task_type": "add_resource",
    "status": "running",
    "resource_id": "viking://resources/guide",
    "stage": "processing_queue",
    "created_at": 1770000000.0,
    "updated_at": 1770000005.0,
    "result": null,
    "error": null,
    "execution_events": {
      "items": [
        {
          "seq": 1,
          "recorded_at": "2026-09-09T01:00:00.123456+00:00",
          "kind": "created",
          "status": "pending",
          "stage": null,
          "operation": null,
          "error": null
        }
      ],
      "dropped_count": 0,
      "started_mid_task": false
    }
  }
}
```

**返回欄位**：`status`（`pending` / `running` / `cancelling` / `completed` / `failed` / `cancelled`）；可空 `stage`（如 Git 匯入上報 `queued`、`fetching`、`parsing`、`finalizing`、`processing_queue`）。`session_commit` 終態結果包含本次 `memories_extracted` 及會話累計 `token_usage`（全 0 表示後設資料統計不可用，並非零消耗）。`execution_events`（僅 `include_events=true` 返回，舊任務為 `null`）記錄 `kind`：`created`、`status_changed`、`stage_changed`、`error_recorded`、`waiting_for_descendants`。不存在、已過期或屬他人返回 `404 NOT_FOUND`。
**SDK**：Python `client.get_task(task_id)` · TypeScript `client.getTask(taskId)` · Go `client.GetTask(ctx, taskID)`

### 取消後臺任務

`POST /api/v1/tasks/{task_id}/cancel` · 許可權：`任務歸屬使用者（ROOT 不可用）`

對 `add_resource`、`add_skill`、`compile`、`session_commit`、`admin_reindex`、`snapshot_restore_reindex` 或 `directory_expire` 發起協作式取消。立即結算待執行與 `Inline` 工作並阻止新建 QueueFS 訊息，不回滾已完成寫入；對 `cancelling` / `cancelled` 重複呼叫冪等。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | `—` | 待取消的後臺任務 ID |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/tasks/uuid-xxx/cancel \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "uuid-xxx",
    "task_type": "add_resource",
    "status": "cancelling",
    "resource_id": "viking://resources/guide",
    "stage": "processing_queue",
    "result": null,
    "error": null
  }
}
```

**返回欄位**：無剩餘工作時直接返回 `status: "cancelled"`；仍有佇列工作未收斂時返回 `"cancelling"`（遠端工作程序每 30 秒輪詢取消訊號，請繼續輪詢 `GET /api/v1/tasks/{task_id}`）。錯誤碼：`403 PERMISSION_DENIED`（`ROOT` 嘗試取消）、`404 NOT_FOUND`（不存在、已過期或越權）、`412 FAILED_PRECONDITION`（任務型別不支援或已處於 `completed`/`failed`）。
**SDK**：Python `client.cancel_task(task_id)` · TypeScript `client.cancelTask(taskId)` · Go `client.CancelTask(ctx, taskID)`

### 列出後臺任務

`GET /api/v1/tasks` · 許可權：`已認證使用者`

按建立時間倒序列出當前呼叫方可見的後臺任務，支援條件過濾與游標分頁。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_type` | Query | string | 否 | `null` | 按任務型別過濾（如 `session_commit`、`add_resource`、`compile`） |
| `status` | Query | string | 否 | `null` | 按狀態過濾（`pending`、`running`、`cancelling`、`completed`、`failed`、`cancelled`） |
| `resource_id` | Query | string | 否 | `null` | 按目標 URI 或會話 ID 過濾 |
| `include_internal` | Query | boolean | 否 | `false` | 包含 Connector（`add_resource`）和 Compile（`compile_target_tag`）內部任務 |
| `limit` | Query | integer | 否 | `50` | 每頁最大條數（`1`–`200`） |
| `pagination` | Query | string | 否 | `null` | 僅 HTTP；傳 `"cursor"` 返回 `{items, has_more, next_cursor}` 分頁物件 |
| `cursor` | Query | string | 否 | `null` | 僅 HTTP（≤ 2,048 字元）；上一頁返回的 `next_cursor`（翻頁須保持過濾條件與身份一致） |
| `q` | Query | string | 否 | `null` | 僅 HTTP（≤ 200 字元，游標模式生效）；不區分大小寫匹配 `task_id` 及 Compile `skill`/`to`/`from` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/tasks?task_type=session_commit&status=running&limit=20" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": [
    {
      "task_id": "uuid-xxx",
      "task_type": "session_commit",
      "status": "running",
      "resource_id": "a1b2c3d4",
      "created_at": 1770000000.0,
      "updated_at": 1770000005.0,
      "stage": null,
      "result": null,
      "error": null
    }
  ]
}
```

**返回欄位**：預設模式在 `result` 中返回任務陣列（不含 `execution_events`）；傳 `pagination=cursor` 時 `result` 為 `{"items": [...], "has_more": boolean, "next_cursor": string | null}`。
**SDK**：Python `client.list_tasks(task_type=..., status=..., resource_id=..., limit=...)` · TypeScript `client.listTasks(options)` · Go `client.ListTasks(ctx, opts)`

### 串流推送任務事件

**API 實作介紹**

以 [Server-Sent Events](https://html.spec.whatwg.org/multipage/server-sent-events.html) 推送後臺任務變更，取代輪詢 `list_tasks()`。可見任務的每次已提交變更都會即時推送，無論任務由哪個用戶端發起（Web Studio、CLI、SDK 或 MCP）。可見範圍與 `list_tasks()` 相同。

**介面與參數說明**

**參數**

| 參數 | 類型 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| task_type | str | 否 | None | 只推送此類型的任務，例如 `add_resource` |
| include_internal | bool | 否 | false | 包含 Connector 匯入建立的內部子任務 |

**事件**

| 事件 | 資料 | 含義 |
|------|------|------|
| `ready` | `{"complete": true}` | 已訂閱。此時讀取 `list_tasks()`，避免遺漏先前的變更。伺服器以多個 worker 執行時 `complete` 為 `false`：只會推送持有此連線的 worker 所做的變更，需保留輪詢作為備援。 |
| `task` | 任務記錄 | 任務已變更，格式與 `get_task()` 相同。 |
| `resync` | `{}` | 用戶端處理落後，部分變更已被丟棄，請重新讀取 `list_tasks()`。 |

閒置時每 15 秒傳送一次 `: keepalive` 註解。

**使用範例**

```bash
curl -N "http://localhost:1933/api/v1/tasks/events?task_type=add_resource" \
  -H "X-API-Key: your-key"
```

### 彙總任務結果

`GET /api/v1/tasks/summary` · 需要認證。 沿用任務列表的可見範圍並排除內部任務。僅統計近 24 小時內結束的成功或失敗嘗試，不受列表上限或分組影響。

**請求引數**:

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
| --- | --- | --- | --- | --- | --- |
| `task_type` | Query | string | No | — | 按任務型別篩選 |

```bash
curl -H "X-API-Key: $OPENVIKING_API_KEY" \
  "http://localhost:1933/api/v1/tasks/summary?task_type=session_commit"
```

返回視窗起止時間（`since`、`until`，Unix 秒）、`window_seconds`、`completed`、`failed`、`total` 及百分比 `success_rate`（無符合條件的任務時為 `null`）。

```json
{"status":"ok","result":{"window_seconds":86400,"since":1760000000,"until":1760086400,"completed":8,"failed":2,"total":10,"success_rate":80}}
```

## 執行觀測（Observer）

提供各元件的即時狀態快照。所有端點均支援 `format=table`（預設可讀文本）或 `format=json`（結構化物件）。`queue`、`lock`、`retrieval` 與 `system` 端點按呼叫方角色自動隔離：`ROOT` 檢視全域執行態，非 `ROOT` 呼叫方自動檢視當前認證帳號。Python 的 `client.observer.*` 為屬性訪問（不加括號），每次訪問發起一次 HTTP 請求。

### 觀測佇列狀態

`GET /api/v1/observer/queue` · 許可權：`已認證使用者`

返回 Embedding 與 Semantic 佇列的待處理、處理中、已處理、重試與錯誤計數。非 `ROOT` 呼叫方下 `pending`/`in_progress` 統計當前認證帳號全部使用者的未完成非 `Inline` Work，累計計數來自當前程序記憶體。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `format` | Query | string | 否 | `"table"` | `"table"`（文本表格）或 `"json"`（結構化物件） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/observer/queue?format=json" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "queue",
    "is_healthy": true,
    "has_errors": false,
    "status": {
      "queues": [
        {
          "queue": "Embedding",
          "pending": 0,
          "in_progress": 0,
          "processed": 10,
          "requeued": 0,
          "errors": 0,
          "total": 10
        },
        {
          "queue": "Semantic",
          "pending": 0,
          "in_progress": 0,
          "processed": 10,
          "requeued": 0,
          "errors": 0,
          "total": 10
        }
      ],
      "total": {
        "pending": 0,
        "in_progress": 0,
        "processed": 20,
        "requeued": 0,
        "errors": 0,
        "total": 20
      }
    }
  }
}
```

**返回欄位**：`result.name`、`is_healthy`、`has_errors` 與 `status`（`format=table` 為表格字串，`format=json` 為佇列統計物件）。
**SDK**：Python `client.observer.queue` / `client.queue_status(format=...)` · TypeScript `client.queueStatus(format)` · Go `client.QueueStatus(ctx, options...)`

### 觀測向量庫狀態

`GET /api/v1/observer/vikingdb` · 許可權：`已認證使用者`

返回當前認證帳號的向量庫狀態，包括向量條數、維度，以及已載入索引的距離度量與純 dense 分數尺度。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `format` | Query | string | 否 | `"table"` | `"table"` 或 `"json"` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/observer/vikingdb?format=json" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "vikingdb",
    "is_healthy": true,
    "has_errors": false,
    "status": {
      "backend": "local",
      "collection": "context",
      "index": "default",
      "dimension": 1024,
      "vector_count": 55,
      "distance_metric": "cosine",
      "pure_dense_score_scale": "cosine_affine_0_1"
    }
  }
}
```

**返回欄位**：local 後端的 `pure_dense_score_scale` 取值為 `"cosine_affine_0_1"`（`clamp((cosine_similarity + 1) / 2, 0, 1)`）、`"inner_product"` 或 `"one_minus_squared_l2"`；其他後端返回 `"backend_defined"`（後設資料未暴露時 `distance_metric` 為 `null`）。僅描述稀疏融合、時間衰減和 rerank 之前的純 dense 分數。
**SDK**：Python `client.observer.vikingdb` / `client.vikingdb_status(format=...)` · TypeScript `client.vikingDBStatus(format)` · Go `client.VikingDBStatus(ctx, options...)`

### 觀測模型狀態

`GET /api/v1/observer/models` · 許可權：`已認證使用者`

返回當前認證帳號解析後的 VLM、Embedding、Rerank 配置及程序內 token 用量。`is_healthy` 僅校驗配置解析，不探測上游模型服務連通性。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `format` | Query | string | 否 | `"table"` | `"table"` 或 `"json"` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/observer/models?format=json" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "models",
    "is_healthy": true,
    "has_errors": false,
    "status": {
      "vlm": [],
      "embedding": [],
      "rerank": []
    }
  }
}
```

**返回欄位**：`format=json` 下 `status` 包含 `vlm`、`embedding`、`rerank` 列表（`format=table` 下為用量文本表）。
**SDK**：Python `client.observer.models` / `client.models_status(format=...)` · TypeScript `client.modelsStatus(format)` · Go `client.ModelsStatus(ctx, options...)`

### 觀測分散式鎖

`GET /api/v1/observer/lock` · 許可權：`已認證使用者`

返回路徑鎖統計指標（`active_locks`、`waiting_locks`、`stale_locks_removed`、`conflict_count`）。帳號級統計記錄於本地程序記憶體。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `format` | Query | string | 否 | `"table"` | `"table"` 或 `"json"` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/observer/lock?format=json" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "lock",
    "is_healthy": true,
    "has_errors": false,
    "status": {
      "active_locks": 0,
      "waiting_locks": 0,
      "stale_locks_removed": 0,
      "conflict_count": 0
    }
  }
}
```

**返回欄位**：`result.name`（`"lock"`）、`is_healthy`、`has_errors` 及 `status` 鎖計數器。
**SDK**：僅 HTTP。

### 觀測檢索診斷

`GET /api/v1/observer/retrieval` · 許可權：`已認證使用者`

返回檢索查詢次數、結果條數、分數分佈、Rerank 使用與延遲等診斷統計。空結果屬正常現象，不會導致 `is_healthy` 為 `false`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `format` | Query | string | 否 | `"table"` | `"table"` 或 `"json"` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/observer/retrieval?format=json" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "retrieval",
    "is_healthy": true,
    "has_errors": false,
    "status": {
      "total_queries": 12,
      "total_results": 36,
      "zero_result_queries": 1,
      "avg_score": 0.742,
      "rerank_used": 10,
      "rerank_fallback": 0,
      "avg_latency_ms": 48.5
    }
  }
}
```

**返回欄位**：`result.name`（`"retrieval"`）、`is_healthy`、`has_errors` 及程序記憶體中的檢索診斷指標。
**SDK**：僅 HTTP。

### 觀測檔案系統

`GET /api/v1/observer/filesystem` · 許可權：`已認證使用者`

返回程序級 AGFS/RAGFS 掛載與檔案系統操作指標。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `format` | Query | string | 否 | `"table"` | `"table"` 或 `"json"` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/observer/filesystem?format=json" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "filesystem",
    "is_healthy": true,
    "has_errors": false,
    "status": {
      "mounts": []
    }
  }
}
```

**返回欄位**：`result.name`（`"filesystem"`）、`is_healthy`、`has_errors` 及各掛載點操作統計。
**SDK**：僅 HTTP。

### 觀測系統彙總狀態

`GET /api/v1/observer/system` · 許可權：`已認證使用者`

彙總全部 6 個 Observer 元件（`queue`、`vikingdb`、`models`、`lock`、`retrieval`、`filesystem`）的健康狀態、錯誤列表與快照。非 `ROOT` 呼叫方下 `components` 仍保留 `filesystem`，但不計入頂層 `is_healthy` 與 `errors`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `format` | Query | string | 否 | `"table"` | 應用於所有元件快照的格式（`"table"` 或 `"json"`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/observer/system?format=json" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "is_healthy": true,
    "errors": [],
    "components": {
      "queue": {
        "name": "queue",
        "is_healthy": true,
        "has_errors": false,
        "status": {
          "queues": []
        }
      },
      "vikingdb": {
        "name": "vikingdb",
        "is_healthy": true,
        "has_errors": false,
        "status": {
          "backend": "local",
          "vector_count": 55
        }
      },
      "models": {
        "name": "models",
        "is_healthy": true,
        "has_errors": false,
        "status": {
          "vlm": [],
          "embedding": [],
          "rerank": []
        }
      },
      "lock": {
        "name": "lock",
        "is_healthy": true,
        "has_errors": false,
        "status": {
          "active_locks": 0,
          "waiting_locks": 0,
          "stale_locks_removed": 0,
          "conflict_count": 0
        }
      },
      "retrieval": {
        "name": "retrieval",
        "is_healthy": true,
        "has_errors": false,
        "status": {
          "total_queries": 0
        }
      },
      "filesystem": {
        "name": "filesystem",
        "is_healthy": true,
        "has_errors": false,
        "status": {
          "mounts": []
        }
      }
    }
  }
}
```

**返回欄位**：`result.is_healthy`（`boolean`）、`result.errors`（`string[]`）及包含 6 個 `ComponentStatus` 的 `result.components`。
**SDK**：Python `client.observer.system` / `client.get_status(format=...)` · TypeScript `client.getStatus(format)` · Go `client.GetStatus(ctx, options...)`

## Prometheus 指標

### 抓取 Prometheus 指標

`GET /metrics` · 許可權：`無`

以 Prometheus exposition 文本格式匯出程序級執行時指標及抓取時聚合的 VikingBot 反饋指標。服務端不鑑權（若經閘道器或反向代理保護，請在抓取端配置憑據）。不使用標準響應格式。

**請求引數**：無。

**請求示例**

```bash
curl http://localhost:1933/metrics
```

**返回示例**

```text
# HELP openviking_http_requests_total Total number of HTTP requests
# TYPE openviking_http_requests_total counter
openviking_http_requests_total{method="GET",route="/api/v1/system/status",status="200"} 12
# HELP openviking_http_inflight_requests Number of inflight HTTP requests
# TYPE openviking_http_inflight_requests gauge
openviking_http_inflight_requests{route="/api/v1/system/status"} 0
```

**返回欄位**：指標啟用時返回 `200 OK`（`Content-Type: text/plain; version=0.0.4; charset=utf-8`）；未啟用時返回 `404 Not Found`（`text/plain`）及正文 `Prometheus metrics are disabled.`。
**SDK**：僅 HTTP。

## 相關文件

- [HTTP API 與 SDK 約定](overview.md)
- [監控與可觀測](../../operate/observability/monitoring.md)
- [CLI 命令參考](../cli/ov.md)
