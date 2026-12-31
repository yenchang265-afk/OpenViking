---
description: 上下文編譯（Compile）、Agent Runtime 執行協議與 VikingBot 代理的 HTTP API 參考。
---

# Agent Runtime 與 VikingBot API

本頁提供上下文編譯（`/api/v1/compile/*`）、已停用舊代理路由（`/bot/v1/compile*`）、外部 Agent Runtime 執行協議（`/runtime/v1/*`）以及 VikingBot 代理（`/bot/v1/*`）的 HTTP 介面契約。認證請求頭和標準響應格式見 [HTTP API 與 SDK 約定](overview.md)。

## 端點總覽

| 模組 | 路徑字首 | 端點 |
|---|---|---|
| [Compile API](#compile-api) | `/api/v1/compile/*` | [`POST` 建立配置](#建立-compile-配置) · [`POST` 觸發執行](#觸發-compile-執行) · [`GET` 查詢配置](#查詢-compile-配置) · [`POST` 更新配置](#更新-compile-配置) · [`GET` 列出配置](#列出-compile-配置) · [`GET` 執行記錄](#列出-compile-執行記錄) · [`GET` 單次執行](#查詢單次-compile-執行) · [`GET` 執行產物](#列出執行產物檔案) · [`GET` 可用性](#檢查-compile-可用性) · [`GET` 冪等鍵找回](#按冪等鍵找回任務) · [`POST` 路由向量](#生成-compile-路由向量) |
| [已停用 Compile 舊代理路由](#已停用-compile-舊代理路由) | `/bot/v1/compile*` | [`POST` 舊版建立](#已停用-舊版建立-compile) · [`GET` 舊版查詢](#已停用-舊版查詢-compile-任務) · [`POST` 舊版取消](#已停用-舊版取消-compile-任務) |
| [Agent Runtime 執行協議](#agent-runtime-執行協議) | `/runtime/v1/tasks/*` | [`POST` 建立任務](#建立-runtime-執行任務) · [`POST` 任務狀態](#查詢-runtime-任務狀態) · [`POST` 取消任務](#取消-runtime-任務) · [`POST` 歸檔任務](#歸檔-runtime-任務) |
| [VikingBot 代理 API](#vikingbot-代理-api) | `/bot/v1/*` | [`GET` 健康檢查](#bot-健康檢查) · [`POST` 傳送訊息](#傳送對話訊息) · [`POST` 流式對話](#流式對話-sse) · [`POST` 提交反饋](#提交回復反饋) · [`POST` 中斷會話](#中斷-bot-會話) · [`POST` 追加輸入](#向活躍會話追加輸入) |

## Compile API

OpenViking 負責 Compile 配置、快照、回滾恢復與任務生命週期管理；配置好的 Agent Runtime 負責執行解析後的計劃。

- **命名規則**：`compile_name` 僅允許漢字、ASCII 字母、數字、`_`、`-`（區分大小寫，同帳號同用戶內唯一，不可由 `-` 開頭，純 ASCII ≤ 64 字元 / 含漢字 ≤ 32 字元；空格轉 `_`；建立後不可改名）。受理後的執行返回帶 `cmp_` 字首的 `task_id`。
- **目錄約束**：普通 Compile 要求每個 `from`（1–100 個去重目錄）與 `to` 互不重疊且不互為祖先/後代，拒絕 `to` 的任何嚴格祖先或後代帶有 `compile_target=true`（`to` 自身可複用），且禁止將 `viking://user/{user_id}/memories/experiences` 及其子目錄作為 `to`。不傳 `from` 的 `skill="memory"` 就地整理模式不受上述約束。

### 建立 Compile 配置

`POST /api/v1/compile/create` · 許可權：`已認證使用者`

儲存命名 Compile 配置（含可選定時計劃）並在需要時建立 `to` 目錄，不啟動執行。同用戶重名返回衝突錯誤。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `compile_name` | Body | string | 是 | `—` | 唯一配置名（空格轉 `_`，建立後不可改名） |
| `from` | Body | string[] | 是 | `—` | 1–100 個去重可讀源目錄 URI |
| `to` | Body | string | 是 | `—` | 可寫且與 `from` 不重疊的輸出目錄 URI |
| `skill` | Body | string | 是 | `—` | 可讀 Skill 目錄或 `SKILL.md` URI |
| `instruction` | Body | string \| null | 否 | `null` | 補充提示指令（`null` 使用 Skill 預設行為） |
| `args` | Body | object | 否 | `null` | Runtime 引數；`owner_user_id` 僅 GLOBAL 可用（普通使用者報 `403`）；`auto_update` / `update_schedule`（`frequency`：`"daily"`\|`"weekly"`\|`"hourly"`，時間和星期均按 UTC 計算，`hourly` 必填 `interval_hours` 1–23，可選 `weekday` 1–7、`hour` 0–23、`minute` 0–59）需開啟 `compile_api.scheduler_enabled=true` 與 Redis CacheRuntime |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/compile/create \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "compile_name": "research-summary",
    "from": ["viking://resources/research"],
    "to": "viking://resources/research-wiki",
    "skill": "viking://agent/skills/llm-wiki",
    "instruction": "將證據整理為結構化知識庫。",
    "args": {
      "auto_update": true,
      "update_schedule": {"frequency": "daily", "hour": 10, "minute": 0}
    }
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "compile_name": "research-summary"
  }
}
```

**返回欄位**：返回 `200 OK` 及規範化後的 `result.compile_name`。排程欄位與 Runtime `args` 分開儲存。`daily` / `weekly` 僅傳 `frequency` 時，服務端會在 UTC `00:00`–`03:59` 內分配一個固定的觸發時間。`hourly` 通過 `interval_hours`（1–23）指定小時間隔，省略 `minute` 時服務端隨機分配一個固定分鐘（0–59）。
**SDK**：Python `client.create_compile_task(from_uris, to, skill, compile_name=..., options=...)` · TypeScript `client.createCompileTask(input)` · Go `client.CreateCompileTask(ctx, compileName, input)`

### 觸發 Compile 執行

`POST /api/v1/compile` · 許可權：`已認證使用者`

按已儲存的 `compile_name` 非同步入隊一次 Compile 執行（`202 Accepted`，推薦），或執行已棄用的一次性全量編譯（`from`、`to`、`skill` 及可選 `instruction`/`args`，返回 RFC 9745 `Deprecation` 與 `Link` 響應頭，不影響已有配置）。也支援不傳 `from` 的 `skill="memory"` 就地整理模式。提交後通過 `GET /api/v1/tasks/{task_id}` 輪詢狀態。

[規則編譯](rules.md)要求 `to` 為 `viking://~/memories/rules`，至少提供 `instruction` 或 `from` 中的一項，不傳 `skill`、`args` 和 `compile_name`。攜帶 `Idempotency-Key` 時返回 HTTP 400（`INVALID_ARGUMENT`），不建立任務。規則任務不支援通過 `/api/v1/compile/submissions/{key}` 找回。使用 `GET /api/v1/tasks/{task_id}` 查詢狀態，使用 `POST /api/v1/tasks/{task_id}/cancel` 申請取消。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `Idempotency-Key` | Header | string | 否 | `null` | 規則編譯不支援。其他模式使用 16–128 字元 `[A-Za-z0-9:._-]`，用於冪等重試及 `/submissions/{key}` 找回（引數不一致報 `409`） |
| `X-Request-Id` | Header | string | 否 | `null` | 請求鏈路 ID，透傳給 Runtime 的 `X-Tt-Logid` |
| `compile_name` | Body | string | 條件必填 | `null` | 已儲存配置名（僅可與可選 `args` 同傳） |
| `from` / `to` / `skill` / `instruction` | Body | array / string | 條件必填 | `null` | [規則編譯引數](rules.md)或已棄用的一次性全量輸入（不可與 `compile_name` 混用） |
| `args` | Body | object | 否 | `null` | 按名稱執行時支援 `is_full_mode`（僅布林值 `true` 強制本次全量編譯）、`session-id`（續接本地會話）、`loop_turn`（每個編譯 worker 的輪數上限 `max(150, loop_turn)`）及僅限 GLOBAL 角色使用的 `owner_user_id`。不支援排程欄位與服務端內部鍵（`mode`、`last_compile_time`、`changes`）。 |

`args.is_full_mode` 僅用於按名稱執行。傳入非布林值（包括 `null`）或在建立配置、更新配置、一次性編譯時傳入該欄位，均返回 `400 INVALID_ARGUMENT`。傳入 `false` 與省略該欄位等效。

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/compile \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -H "Idempotency-Key: studio-compile-001" \
  -d '{"compile_name": "research-summary"}'
```

**強制本次全量編譯**

```json
{
  "compile_name": "research-summary",
  "args": {
    "is_full_mode": true
  }
}
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "cmp_0123456789abcdef",
    "task_type": "compile",
    "status": "pending",
    "stage": "queued",
    "resource_id": "viking://resources/research-wiki"
  }
}
```

**返回欄位**：返回 `202 Accepted` 及 `TaskRecord`（`task_id` 以 `cmp_` 開頭）。缺失源目錄會在建任務前返回 `404 NOT_FOUND`（`details.type="compile source directory"`）。
**SDK**：Python `client.compile(from_uris=..., to=..., skill=..., compile_name=..., options=...)` · TypeScript `client.compile(input)` · Go `client.Compile(ctx, request)`

### 查詢 Compile 配置

`GET /api/v1/compile/config?compile_name={compile_name}` · 許可權：`已認證使用者`

查詢已儲存 Compile 配置的公開輸入、定時計劃及 Unix 秒級建立與執行時間戳（不返回私有 `args` 與執行憑據）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `compile_name` | Query | string | 是 | `—` | 已儲存的配置名 |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/compile/config?compile_name=research-summary" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "compile_name": "research-summary",
    "from": ["viking://resources/research"],
    "to": "viking://resources/research-wiki",
    "skill": "viking://agent/skills/llm-wiki",
    "instruction": "將證據整理為結構化知識庫。",
    "args": {},
    "auto_update": true,
    "update_schedule": {
      "frequency": "daily",
      "hour": 10,
      "minute": 0
    },
    "task_first_create_time": 1770000000.0,
    "last_run_time": 1770003600.0,
    "last_task_id": "cmp_0123456789abcdef",
    "last_task_status": "completed",
    "last_triggered_slot": null,
    "next_triggered_slot": "2026-08-02T10:00:00+00:00"
  }
}
```

**返回欄位**：`task_first_create_time` 建立後不變；`last_run_time` 記錄最近一次受理執行時間；`last_task_id` 和 `last_task_status` 分別記錄最近一次受理的任務 ID 和執行狀態（取值為 `queued` / `running` / `committing` / `completed` / `failed` / `cancelled`，尚未執行或存量配置未記錄時，對應欄位返回 `null`）；`last_triggered_slot` / `next_triggered_slot` 分別表示上次和下次計劃觸發時間，均以 UTC 返回（停用時 `next_triggered_slot` 為 `null`）。配置不存在返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP。

### 更新 Compile 配置

`POST /api/v1/compile/config/update` · 許可權：`配置所屬使用者或已儲存執行者`

替換已有配置的可變欄位，不觸發執行，也不重置 `task_first_create_time`、`last_run_time`、`last_task_id` 和 `last_task_status`。`from`、`to`、`skill` 均未變時不重檢目錄許可權。

**增量基線**

- 編輯或切換 Skill、修改 `instruction` 或 `args.model_name` 均保留增量基線。
- 修改輸出目錄 `to` 會清空增量基線，下次執行全量編譯。新舊 `to` 不可互為祖先或後代。
- 如需按新配置重新處理全部來源，按名稱執行時傳入 `args.is_full_mode=true`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `compile_name` | Body | string | 是 | `—` | 已有配置名 |
| `from` | Body | string[] | 是 | `—` | 1–100 個去重源目錄 URI |
| `skill` | Body | string | 是 | `—` | Skill 目錄或 `SKILL.md` URI |
| `auto_update` | Body | boolean | 是 | `—` | 頂層定時自動更新開關 |
| `to` | Body | string \| null | 否 | 原 `to` | 新輸出目錄（省略或 `null` 保留原值） |
| `instruction` | Body | string \| null | 否 | `null` | 替換已儲存指令 |
| `args` | Body | object \| null | 否 | `null` | Runtime 引數（勿放 `auto_update`/`update_schedule`；子樹未變時保留已加密私有欄位） |
| `update_schedule` | Body | object \| null | 重新開啟自動更新時必填 | 原計劃 | 頂層定時計劃，按 UTC 計算（`frequency`，`hourly` 必填 `interval_hours`，可選 `weekday`、`hour`、`minute`） |
| `expected_revision` | Body | string \| null | 否 | `null` | 傳入配置的 `revision` 用於併發衝突校驗；若執行輸入或排程配置已變更則返回 `409` 且不修改原配置（省略則跳過校驗） |
| `updated_by` | Body | string \| null | 否 | 呼叫方 `user_id` | 變更操作人 ID（≤ 255 Unicode 字元） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/compile/config/update \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "compile_name": "research-summary",
    "from": ["viking://resources/research"],
    "skill": "viking://agent/skills/llm-wiki",
    "auto_update": false
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "compile_name": "research-summary",
    "from": ["viking://resources/research"],
    "to": "viking://resources/research-wiki",
    "skill": "viking://agent/skills/llm-wiki",
    "instruction": null,
    "args": {},
    "auto_update": false,
    "update_schedule": {
      "frequency": "daily",
      "hour": 10,
      "minute": 0
    },
    "task_first_create_time": 1770000000.0,
    "last_run_time": 1770003600.0,
    "last_task_id": "cmp_0123456789abcdef",
    "last_task_status": "completed",
    "last_triggered_slot": null,
    "next_triggered_slot": null
  }
}
```

**返回欄位**：更新後的公開配置物件。非所屬使用者且非已儲存執行者呼叫返回 `403 PERMISSION_DENIED`。
**SDK**：僅 HTTP。

### 列出 Compile 配置

`GET /api/v1/compile/configs` · 許可權：`已認證使用者（scope=account 需 ADMIN）`

分頁列出可見的 Compile 配置。分頁邊界按 `compile_name` 排序，每頁內按 `last_run_time` 降序排列（`null` 在後）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `scope` | Query | string | 否 | `"user"` | `"user"`（本人配置）或 `"account"`（全帳號配置，僅 `ADMIN`） |
| `compile_name` | Query | string | 否 | `null` | 按配置名精確過濾 |
| `limit` | Query | integer | 否 | `20` | 每頁最大條數（`1`–`100`） |
| `cursor` | Query | string | 否 | `null` | 上一頁返回的 `next_cursor` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/compile/configs?scope=user&limit=20" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "configs": [
      {
        "compile_name": "research-summary",
        "from": ["viking://resources/research"],
        "to": "viking://resources/research-wiki",
        "skill": "viking://agent/skills/llm-wiki",
        "instruction": null,
        "args": {},
        "auto_update": true,
        "update_schedule": {
          "frequency": "daily",
          "hour": 10,
          "minute": 0
        },
        "task_first_create_time": 1770000000.0,
        "last_run_time": 1770003600.0,
        "last_task_id": "cmp_0123456789abcdef",
        "last_task_status": "completed",
        "last_triggered_slot": null,
        "next_triggered_slot": "2026-08-02T10:00:00+00:00",
        "owner_user_id": "alice",
        "executor_user_id": "alice",
        "updated_by": "alice"
      }
    ],
    "next_cursor": null
  }
}
```

**返回欄位**：`result.configs`（每項額外含 `owner_user_id`、`executor_user_id`、`updated_by`）與 `result.next_cursor`（末頁為 `null`）。
**SDK**：僅 HTTP。

### 列出 Compile 執行記錄

`GET /api/v1/compile/runs?compile_name={compile_name}` · 許可權：`已認證使用者`

按 `created_at` 與 `task_id` 倒序列出當前使用者下指定配置的凍結執行記錄。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `compile_name` | Query | string | 是 | `—` | 已儲存的配置名 |
| `limit` | Query | integer | 否 | `20` | 每頁最大條數（`1`–`100`） |
| `cursor` | Query | string | 否 | `null` | 上一頁返回的 `next_cursor`（`task_id`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/compile/runs?compile_name=research-summary&limit=20" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "runs": [
      {
        "task_id": "cmp_0123456789abcdef",
        "actor": "alice",
        "status": "completed",
        "created_at": 1770003600.0,
        "started_at": 1770003602.0,
        "finished_at": 1770003660.0,
        "params": {
          "from": ["viking://resources/research"],
          "to": "viking://resources/research-wiki",
          "skill": "viking://agent/skills/llm-wiki"
        },
        "result": {
          "created": 4,
          "updated": 1,
          "deleted": 0
        },
        "error": null,
        "meta": {
          "trigger": "initial",
          "mode": "full",
          "base_snapshot": null,
          "start_snapshot": "snap_001",
          "finish_snapshot": "snap_002",
          "skill_snapshot_id": null,
          "model_id": "deepseek-v4-1-flash-261017",
          "token_usage": {
            "input_tokens": 12000,
            "output_tokens": 3000,
            "cache_read_input_tokens": 8000,
            "cache_creation_input_tokens": 2000
          }
        }
      }
    ],
    "next_cursor": null
  }
}
```

**返回欄位**：`result.runs`（凍結執行記錄陣列）與 `result.next_cursor`（末頁為 `null`）。尚無執行記錄時返回空陣列。
**SDK**：僅 HTTP。

### 查詢單次 Compile 執行

`GET /api/v1/compile/runs/{task_id}?compile_name={compile_name}` · 許可權：`已認證使用者`

查詢單條凍結的 Compile 執行記錄，不暴露執行憑據與內部檢查點。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | `—` | 匹配 `^cmp_[0-9a-f]+$` 的 Compile 任務 ID |
| `compile_name` | Query | string | 是 | `—` | 已儲存的配置名 |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/compile/runs/cmp_0123456789abcdef?compile_name=research-summary" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "cmp_0123456789abcdef",
    "actor": "alice",
    "status": "completed",
    "created_at": 1770003600.0,
    "started_at": 1770003602.0,
    "finished_at": 1770003660.0,
    "params": {
      "from": ["viking://resources/research"],
      "to": "viking://resources/research-wiki",
      "skill": "viking://agent/skills/llm-wiki"
    },
    "result": {
      "created": 0,
      "updated": 0,
      "deleted": 0,
      "completion_status": "noop"
    },
    "error": null,
    "meta": {
      "trigger": "scheduled",
      "mode": "incremental",
      "base_snapshot": "snap_002",
      "start_snapshot": "snap_002",
      "finish_snapshot": "snap_002",
      "skill_snapshot_id": null,
      "noop_reason": "no_changes"
    }
  }
}
```

**返回欄位**：`meta.trigger`（`initial` / `manual` / `scheduled`）、`meta.mode`（`full` / `incremental`）、`base_snapshot`、`start_snapshot`、`finish_snapshot`、`skill_snapshot_id`（`null`，Compile 不對 Skill 建快照，歷史執行保留原值）及可選 `noop_reason`（`empty_sources` / `no_changes`，同時 `result.completion_status` 為 `"noop"`）。失敗或取消會將 `to` 回滾至 `start_snapshot` 且不推進基線。保留策略：按 `compile_name` 保留最近 15 天或最近 15 次完整成功執行（始終保留最新增量基線與進行中執行）；每 5 分鐘清理未被引用的 Compile 自動快照（一次性任務僅回收自身建立的快照；使用者手動快照永不刪除）。不存在或已清理返回 `404 NOT_FOUND`。

**模型標識** 執行結束時，核心將 Runtime 最近一次返回的非空模型 ID 或接入點 ID 儲存到 `meta.model_id`。失敗和取消的執行也可包含此欄位。未採集到標識的執行和歷史記錄省略該欄位，`params.args` 保留請求原值。

**Token 用量**：執行記錄的 `meta.token_usage` 為可選欄位，記錄本次執行累計的輸入 Token（`input_tokens`）、輸出 Token（`output_tokens`）、快取讀取 Token（`cache_read_input_tokens`）和快取建立 Token（`cache_creation_input_tokens`）。失敗或取消的執行也可能包含用量。歷史記錄或未採集到用量的執行可缺少該欄位，模型未返回的單項統計可能為 `0`。

**SDK**：僅 HTTP。

### 列出執行產物檔案

`GET /api/v1/compile/runs/{task_id}/outputs?compile_name={compile_name}` · 許可權：`已認證使用者`

基於本次執行的凍結快照（`start_snapshot` 與 `finish_snapshot`）推導呼叫方有許可權讀取的新增或修改產物檔案。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | `—` | 匹配 `^cmp_[0-9a-f]+$` 的 Compile 任務 ID |
| `compile_name` | Query | string | 是 | `—` | 已儲存的配置名 |
| `limit` | Query | integer | 否 | `20` | 每頁最大條數（`1`–`100`） |
| `cursor` | Query | string | 否 | `null` | 上一頁返回的 `next_cursor`（最後一條 `uri`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/compile/runs/cmp_0123456789abcdef/outputs?compile_name=research-summary&limit=20" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "outputs": [
      {
        "uri": "viking://resources/research-wiki/overview.md",
        "snapshot_id": "snap_002",
        "latest_snapshot_id": "snap_002",
        "change_type": "added"
      }
    ],
    "next_cursor": null
  }
}
```

**返回欄位**：每項含 `uri`、`snapshot_id`（本次 `finish_snapshot`）、`latest_snapshot_id`（查詢時刻該檔案最新提交，無歷史時為 `null`）與 `change_type`。執行記錄不存在返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP。

### 檢查 Compile 可用性

`GET /api/v1/compile/capabilities` · 許可權：`已認證使用者`

檢查當前認證上下文下 Compile Runtime 是否已配置且允許提交，不探測後端服務健康狀態。

**請求引數**：無。

**請求示例**

```bash
curl http://localhost:1933/api/v1/compile/capabilities \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "configured": true,
    "can_create": true,
    "reason_code": null
  }
}
```

**返回欄位**：`configured`（`boolean`）、`can_create`（`boolean`）與 `reason_code`（`null`、`"NOT_CONFIGURED"` 或 `"API_KEY_REQUIRED"`）。不可用時同樣返回 `200 OK`。
**SDK**：僅 HTTP。

### 按冪等鍵找回任務

`GET /api/v1/compile/submissions/{key}` · 許可權：`任務歸屬使用者`

使用此前提交 `POST /api/v1/compile` 時傳入的 `Idempotency-Key` 找回已受理的 `TaskRecord`，不會建立新任務。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `key` | Path | string | 是 | `—` | 冪等鍵（16–128 字元 `[A-Za-z0-9:._-]`） |

**請求示例**

```bash
curl http://localhost:1933/api/v1/compile/submissions/studio-compile-001 \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "cmp_0123456789abcdef",
    "task_type": "compile",
    "status": "running",
    "stage": "compile: agent",
    "resource_id": "viking://resources/research-wiki"
  }
}
```

**返回欄位**：返回歸屬當前使用者的 `TaskRecord`。不存在或屬他人返回 `404 NOT_FOUND`，格式非法返回 `400 INVALID_ARGUMENT` / `422`。
**SDK**：僅 HTTP。

### 生成 Compile 路由向量

`POST /api/v1/compile/embeddings` · 許可權：`已認證使用者`

使用當前帳號的 Embedding 模型為臨時 Compile 路由文本生成向量，不建立索引也不落盤。傳空 `texts` 時僅返回當前模型指紋。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `target_uri` | Body | string | 是 | `—` | 呼叫方可讀的資源或 Skill 名稱空間 URI（遵循常規 ACL 校驗） |
| `texts` | Body | string[] | 否 | `[]` | 最多 32 條非空文本（每條 1–1,024 字元） |
| `expected_model` | Body | string \| null | 否 | `null` | 期望模型指紋；非空且與當前模型不匹配時返回 `400 INVALID_ARGUMENT` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/compile/embeddings \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "target_uri": "viking://resources/research",
    "texts": ["分散式共識演算法概覽"]
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "model": "text-embedding-3-large:1024",
    "vectors": [
      [0.012, -0.034, 0.056]
    ]
  }
}
```

**返回欄位**：`result.model`（當前帳號生效的 Embedding 模型指紋）與 `result.vectors`（與輸入等長、順序一致的稠密浮點向量陣列）。
**SDK**：僅 HTTP。

## 已停用 Compile 舊代理路由

以下 3 條舊版 `/bot/v1/compile*` 路由僅保留用於返回 `400 Bad Request` 遷移提示，請改用 `/api/v1/compile` 與[後臺任務 API](system-and-ops.md)。

### 已停用：舊版建立 Compile

`POST /bot/v1/compile` · 許可權：`已認證使用者`

已停用舊路由，固定返回 `400 Bad Request` 並引導遷移至 `POST /api/v1/compile` 與 `GET /api/v1/tasks/{task_id}`。

**請求引數**：無。

**請求示例**

```bash
curl -X POST http://localhost:1933/bot/v1/compile \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "detail": "This endpoint is no longer supported. Use POST /api/v1/compile, then poll GET /api/v1/tasks/{task_id}."
}
```

**返回欄位**：固定返回 HTTP `400` 及 `detail` 提示文本。
**SDK**：已停用（請改用 `POST /api/v1/compile`）。

### 已停用：舊版查詢 Compile 任務

`GET /bot/v1/compile/{task_id}` · 許可權：`已認證使用者`

已停用舊路由，固定返回 `400 Bad Request` 並引導遷移至 `GET /api/v1/tasks/{task_id}`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | `—` | 舊版任務 ID |

**請求示例**

```bash
curl http://localhost:1933/bot/v1/compile/cmp_0123456789abcdef \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "detail": "This endpoint is no longer supported. Poll GET /api/v1/tasks/{task_id} instead."
}
```

**返回欄位**：固定返回 HTTP `400` 及 `detail` 提示文本。
**SDK**：已停用（請改用 `GET /api/v1/tasks/{task_id}`）。

### 已停用：舊版取消 Compile 任務

`POST /bot/v1/compile/{task_id}/cancel` · 許可權：`已認證使用者`

已停用舊路由，固定返回 `400 Bad Request` 並引導遷移至 `POST /api/v1/tasks/{task_id}/cancel`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | `—` | 舊版任務 ID |

**請求示例**

```bash
curl -X POST http://localhost:1933/bot/v1/compile/cmp_0123456789abcdef/cancel \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "detail": "This endpoint is no longer supported. Use POST /api/v1/tasks/{task_id}/cancel instead."
}
```

**返回欄位**：固定返回 HTTP `400` 及 `detail` 提示文本。
**SDK**：已停用（請改用 `POST /api/v1/tasks/{task_id}/cancel`）。

## Agent Runtime 執行協議

由 `compile_api.base_url` 指向的外部 Agent Runtime 執行服務實現。OpenViking 呼叫下列端點時會透傳 `X-API-Key`、`X-OpenViking-Account`、`X-OpenViking-User`、可選 `X-OpenViking-Actor-Peer` / `X-Tt-Logid`，以及配置了 `compile_api.gateway_token` 時的 `X-Gateway-Token`。

建立成功返回 HTTP `202` 和非空 `session_id`。查詢、取消和歸檔成功返回 HTTP `200`。查詢返回 `200` 僅說明請求成功，任務結果由響應體的 `status` 決定。

建立或查詢超時、HTTP 狀態碼不符合約定、響應無效或查詢得到 `failed` 時，核心停止請求執行進度，按開始快照回滾目標目錄，不推進增量進度。Compile 任務失敗後，Task 和執行記錄在 `result.code` 中儲存錯誤碼。使用者停止任務時，核心只對已知會話嘗試一次取消，即使 Runtime 仍返回 `cancelling` 也繼續本地回滾。

### 建立 Runtime 執行任務

`POST /runtime/v1/tasks` · 許可權：`透傳 X-API-Key + 可選 X-Gateway-Token`

接收 OpenViking 解析後的 Compile 執行載荷並返回 `202 Accepted` 及 Runtime `session_id`。同用戶以相同 `Idempotency-Key` 重試必須冪等返回同一 `session_id`，不得重複執行。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `Idempotency-Key` | Header | string | 是 | `—` | OpenViking `task_id`（如 `cmp_0123456789abcdef`） |
| `task_type` | Body | string | 是 | `—` | 固定為 `"compile"` |
| `payload` | Body | object | 是 | `—` | 已解析的 `from`、`to`、`skill`、可選 `instruction`、Runtime `args` 與服務端執行計劃（不含 `compile_name` 或排程欄位） |

**請求示例**

```bash
curl -X POST "$COMPILE_API_BASE_URL/runtime/v1/tasks" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -H "Idempotency-Key: cmp_0123456789abcdef" \
  -d '{
    "task_type": "compile",
    "payload": {
      "from": ["viking://resources/research"],
      "to": "viking://resources/research-wiki",
      "skill": "viking://agent/skills/llm-wiki",
      "instruction": "將證據整理為結構化知識庫。"
    }
  }'
```

**返回示例**

```json
{
  "session_id": "session-123"
}
```

**返回欄位**：返回 `202 Accepted` 及 `session_id`（`string`）。不支援的 `task_type` 或非法 `payload` 應返回 `4xx` 且不建立任務。
**SDK**：服務端到 Runtime 內部協議（僅 HTTP）。

### 查詢 Runtime 任務狀態

`POST /runtime/v1/tasks/status` · 許可權：`透傳 X-API-Key + 可選 X-Gateway-Token`

供 OpenViking 輪詢指定 `session_id` 的執行狀態、階段、後設資料、錯誤或結果。Runtime 須校驗任務歸屬許可權。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Body | string | 是 | `—` | `POST /runtime/v1/tasks` 返回的執行標識 |

**請求示例**

```bash
curl -X POST "$COMPILE_API_BASE_URL/runtime/v1/tasks/status" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"session_id": "session-123"}'
```

**返回示例**

```json
{
  "status": "running",
  "stage": "compile: agent",
  "error": null,
  "meta": {},
  "result": null
}
```

**返回欄位**：`status`（`pending` / `running` / `cancelling` / `completed` / `failed` / `cancelled`）、`stage`（`string`）、`error`（`null`、字串或 `{"code": "...", "message": "..."}`）、`meta`（`object`）與 `result`（`object | null`）。可選欄位 [`meta.token_usage`](#查詢單次-compile-執行) 表示累計 Token 用量。Runtime 可在 `meta.model_id` 中返回當前會話的模型 ID 或接入點 ID。
**SDK**：服務端到 Runtime 內部協議（僅 HTTP）。

### 取消 Runtime 任務

`POST /runtime/v1/tasks/cancel` · 許可權：`透傳 X-API-Key + 可選 X-Gateway-Token`

向 Runtime 發起協作式取消。清理未完成前可返回 `cancelling`，完成後返回 `cancelled`；對終態任務重複取消應冪等返回當前終態，且須校驗任務歸屬許可權。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Body | string | 是 | `—` | Runtime 執行標識 |

**請求示例**

```bash
curl -X POST "$COMPILE_API_BASE_URL/runtime/v1/tasks/cancel" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"session_id": "session-123"}'
```

**返回示例**

```json
{
  "status": "cancelling",
  "stage": "cancelling",
  "error": null,
  "meta": {},
  "result": null
}
```

**返回欄位**：與 `POST /runtime/v1/tasks/status` 相同的狀態物件結構。
**SDK**：服務端到 Runtime 內部協議（僅 HTTP）。

### 歸檔 Runtime 任務

`POST /runtime/v1/tasks/archive` · 許可權：`透傳 X-API-Key + 可選 X-Gateway-Token`

OpenViking 在本地提交或回滾前嘗試歸檔已知會話。歸檔失敗不改變任務終態。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Body | string | 是 | `—` | Runtime 執行標識 |
| `args` | Body | object | 否 | `null` | 原任務的 Runtime 引數 |

**請求示例**

```bash
curl -X POST "$COMPILE_API_BASE_URL/runtime/v1/tasks/archive" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"session_id": "session-123"}'
```

**返回示例**

```json
{}
```

**返回欄位**：返回 `200 OK` 與 `{}`，不修改或刪除原任務。
**SDK**：服務端到 Runtime 內部協議（僅 HTTP）。

## VikingBot 代理 API

OpenViking 服務端帶 `--with-bot` 啟動後在 `/bot/v1` 掛載（未啟用返回 `503 Service Unavailable`，本地 VikingBot Gateway 不可達返回 `502 Bad Gateway`）。響應直接透傳 VikingBot，不使用 `{status, result}` 標準響應格式；標準 Python/TypeScript/Go SDK 暫不封裝本組端點。

### Bot 健康檢查

`GET /bot/v1/health` · 許可權：`無`

檢查本地 VikingBot Gateway 是否已啟用並可連通。

**請求引數**：無。

**請求示例**

```bash
curl http://localhost:1933/bot/v1/health
```

**返回示例**

```json
{
  "status": "healthy",
  "version": "0.1.0",
  "timestamp": "2026-07-24T09:00:00"
}
```

**返回欄位**：`status`、`version` 與 `timestamp`。未啟用 `--with-bot` 返回 `503`，後端不可達返回 `502`。
**SDK**：僅 HTTP。

### 傳送對話訊息

`POST /bot/v1/chat` · 許可權：`已認證使用者（需可轉發 API Key）`

向 VikingBot 傳送文本和/或圖片並等待完整回覆（超時 300 秒）。服務端會剝離客戶端傳入的 `openviking_connection` 並注入已認證連線。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `message` | Body | string | 條件必填 | `""` | 使用者文本（`images` 為空時必填） |
| `images` | Body | array | 條件必填 | `[]` | 最多 4 個 OpenAI 風格 `{"type": "image_url", "image_url": {"url": "...", "detail"?: "auto"\|"low"\|"high"}}` 項（`message` 為空時必填）；支援 HTTPS URL 或內聯 Base64 JPEG/PNG/GIF/WebP ≤ 10 MiB（拒絕 SVG 與本地路徑） |
| `session_id` | Body | string | 否 | 自動生成 | 續接已有 Bot 會話的 ID |
| `context` | Body | array | 否 | `null` | 額外 `{role, content}` 上下文訊息 |
| `need_reply` | Body | boolean | 否 | `true` | 是否需要 Bot 生成回覆 |
| `disabled_tools` | Body | string[] | 否 | `[]` | 本次請求停用的工具名列表 |
| `channel_id` | Body | string | 否 | `null` | 多 Channel 路由標識 |

**請求示例**

```bash
curl -X POST http://localhost:1933/bot/v1/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"message": "總結當前專案進展", "session_id": "session-id"}'
```

**返回示例**

```json
{
  "session_id": "session-id",
  "response_id": "response-id",
  "message": "當前專案進展摘要如下。",
  "events": null,
  "relevant_memories": null,
  "token_usage": {
    "prompt_tokens": 120,
    "completion_tokens": 42,
    "total_tokens": 162
  },
  "timestamp": "2026-07-24T09:00:00"
}
```

**返回欄位**：`session_id`、`response_id`、`message`、可選 `events` / `relevant_memories`、`token_usage` 與 `timestamp`。缺少可轉發 API Key 返回 `401`，未啟用 Bot 返回 `503`。
**SDK**：僅 HTTP。

### 流式對話（SSE）

`POST /bot/v1/chat/stream` · 許可權：`已認證使用者（需可轉發 API Key）`

以 Server-Sent Events（`Content-Type: text/event-stream`）流式返回推理過程、工具呼叫與結果、增量正文及最終回覆。請求體欄位與 `POST /bot/v1/chat` 一致。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `message` | Body | string | 條件必填 | `""` | 使用者文本（`images` 為空時必填） |
| `images` | Body | array | 條件必填 | `[]` | 最多 4 個 OpenAI 風格 `image_url` 項（`message` 為空時必填） |
| `session_id` | Body | string | 否 | 自動生成 | 續接已有 Bot 會話的 ID |
| `context` / `need_reply` / `disabled_tools` / `channel_id` | Body | mixed | 否 | 同 `/chat` | 可選對話控制欄位 |

**請求示例**

```bash
curl -N -X POST http://localhost:1933/bot/v1/chat/stream \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"message": "分析當前知識庫"}'
```

**返回示例**

```text
data: {"event":"reasoning_delta","data":"正在檢查知識庫...","timestamp":"2026-07-24T09:00:00"}

data: {"event":"tool_call","tool_call_id":"call_1","data":"find(\"architecture\")","timestamp":"2026-07-24T09:00:01"}

data: {"event":"tool_result","tool_call_id":"call_1","data":"3 matches","timestamp":"2026-07-24T09:00:01"}

data: {"event":"content_delta","data":"當前知識庫包含","timestamp":"2026-07-24T09:00:02"}

data: {"event":"response","data":{"content":"當前知識庫包含 3 個模組。","response_id":"response-id"},"timestamp":"2026-07-24T09:00:03"}
```

**返回欄位**：返回 `200 OK`（`Content-Type: text/event-stream`，響應頭含 `X-VikingBot-Session-ID`）。每幀 `data: <json>` 的 `event` 取值為 `reasoning`、`reasoning_delta`、`tool_call`、`tool_result`、`content_delta`、`iteration`、`response` 或 `error`。`tool_call` 與 `tool_result` 包含可選頂層欄位 `tool_call_id`，用於在同一輪 `iteration` 內配對呼叫與結果（模型未返回 ID 而按工具下標回退時跨輪可能重複；`data` 仍為字串；`/bot/v1/chat/channel/stream` 同樣遵循此約定）。
**SDK**：僅 HTTP。

### 提交回復反饋

`POST /bot/v1/feedback` · 許可權：`已認證使用者（需可轉發 API Key）`

針對已有助手回覆 `response_id` 提交點贊、點踩或評分反饋。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Body | string | 是 | `—` | 包含目標回覆的會話 ID |
| `response_id` | Body | string | 是 | `—` | 目標助手回覆 ID |
| `feedback_type` | Body | string | 是 | `—` | `"thumb_up"`、`"thumb_down"` 或 `"rating"` |
| `feedback_score` | Body | number | 條件必填 | `null` | `feedback_type` 為 `"rating"` 時必填 |
| `feedback_reason` | Body | string | 否 | `null` | 結構化反饋原因標籤 |
| `feedback_text` | Body | string | 否 | `null` | 自由文本反饋 |
| `channel_id` | Body | string | 否 | `null` | 多 Channel 路由標識 |

**請求示例**

```bash
curl -X POST http://localhost:1933/bot/v1/feedback \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"session_id": "session-id", "response_id": "response-id", "feedback_type": "thumb_up"}'
```

**返回示例**

```json
{
  "accepted": true,
  "response_id": "response-id",
  "session_id": "session-id",
  "feedback_type": "thumb_up",
  "feedback_delay_sec": 8.42,
  "timestamp": "2026-07-24T09:00:08"
}
```

**返回欄位**：`accepted`、`response_id`、`session_id`、`feedback_type`、`feedback_delay_sec` 與 `timestamp`。目標回覆不存在返回 `404`，評分型別未傳 `feedback_score` 返回 `422`。
**SDK**：僅 HTTP。

### 中斷 Bot 會話

`POST /bot/v1/sessions/{session_id}/interrupt` · 許可權：`已認證使用者`

中斷活躍或排隊中的 VikingBot 會話，轉發呼叫方已認證的帳號、使用者、API Key 及可選 Actor Peer 請求頭。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | `—` | 目標 Bot 會話 ID |

**請求示例**

```bash
curl -X POST http://localhost:1933/bot/v1/sessions/session-id/interrupt \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "interrupted": true
}
```

**返回欄位**：直接透傳 VikingBot 響應（通常為 `{"interrupted": true}`）。
**SDK**：僅 HTTP。

### 向活躍會話追加輸入

`POST /bot/v1/sessions/{session_id}/steer` · 許可權：`已認證使用者（需可轉發 API Key）`

向正在流式輸出的 VikingBot 會話追加使用者輸入。服務端會剝離客戶端傳入的 `openviking_connection` 並注入已認證連線。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `session_id` | Path | string | 是 | `—` | 活躍流式 Bot 會話 ID |
| `message` | Body | string | 是 | `—` | 追加到當前會話的使用者輸入 |
| `openviking_connection` | Body | object | 否 | 服務端剝離 | 客戶端傳入時會被忽略並由服務端注入已認證連線 |

**請求示例**

```bash
curl -X POST http://localhost:1933/bot/v1/sessions/session-id/steer \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"message": "繼續下一步"}'
```

**返回示例**

```json
{
  "accepted": true
}
```

**返回欄位**：直接透傳 VikingBot 響應（通常為 `{"accepted": true}`）。
**SDK**：僅 HTTP。

## 相關文件

- [上下文編譯指南](../../features/context-compilation.md)
- [VikingBot 使用指南](../../agents/vikingbot.md)
- [系統狀態、任務與可觀測 API](system-and-ops.md)
- [Skill API](skills.md)
- [HTTP API 與 SDK 約定](overview.md)
