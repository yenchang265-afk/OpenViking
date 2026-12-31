---
description: 管理閘道器上游、上下文配置、閘道器金鑰、用量概覽與請求日誌的 HTTP API 參考。
---

# OpenViking 上下文 API 管理介面

本頁提供閘道器上游、上下文配置（`policies`）、閘道器金鑰、許可權、用量概覽與請求日誌的管理 HTTP 契約。所有路徑以 `/context/admin/` 開頭，嵌入 OpenViking 服務端時複用埠 `1933`，獨立部署時使用閘道器埠 `1935`，直接返回 JSON 物件或陣列（不使用 `{status, result}` 標準響應格式）。模型客戶端呼叫 `/context/v1/*`、`/context/api/v3/*` 或 `/context/api/compatible/v1/*`（見[接入客戶端](../../agents/gateway/connect-clients.md)）。

## 端點總覽

| 模組 | 路徑字首 | 端點 |
|---|---|---|
| [許可權、概覽與發現](#許可權、概覽與發現) | `/context/admin/access`、`/overview`、`/logs`、`/guides`、`/tools` | [`GET` 呼叫方許可權](#查詢呼叫方許可權) · [`GET` 用量概覽](#查詢用量概覽) · [`GET` 請求日誌](#查詢請求日誌) · [`GET` 客戶端接入地址](#查詢客戶端接入地址) · [`GET` 可用工具](#列出可用-openviking-工具) |
| [上游管理](#上游管理) | `/context/admin/upstreams` | [`GET` 列出](#列出上游) · [`GET` 查詢](#查詢單個上游) · [`PUT` 建立/替換](#建立或替換上游) · [`DELETE` 刪除](#刪除上游) · [`POST` 測試連線](#測試上游連線或模型) · [`POST` 拉取模型](#拉取上游模型列表) · [`POST` 匯入 VLM 配置](#匯入服務端-vlm-配置) |
| [上下文配置](#上下文配置) | `/context/admin/policies` | [`GET` 列出](#列出上下文配置) · [`GET` 查詢](#查詢單個上下文配置) · [`PUT` 建立/替換](#建立或替換上下文配置) · [`DELETE` 刪除](#刪除上下文配置) |
| [閘道器金鑰與對話儲存](#閘道器金鑰與對話儲存) | `/context/admin/keys` | [`GET` 列出](#列出閘道器金鑰) · [`GET` 查詢](#查詢單個閘道器金鑰) · [`POST` 簽發](#簽發閘道器金鑰) · [`DELETE` 吊銷](#吊銷閘道器金鑰) · [`POST` 重置儲存狀態](#重置對話儲存狀態) |
| [前置服務上游檢查](#host-upstream-checks) | `/context/host/upstreams` | `POST` 測試 · `POST` 拉取模型（僅開啟 `host_routing` 時） |
| [資料清理](#資料清理) | `/context/admin/users/{user_id}/data`、`/context/admin/account/data` | [`DELETE` 使用者資料](#刪除使用者閘道器資料) · [`DELETE` 帳號資料](#刪除帳號閘道器資料) |

## 認證與帳號範圍

在 `X-API-Key` 或 `Authorization: Bearer` 中攜帶 OpenViking API Key（其他 `Authorization` 方案不視為金鑰，兩個請求頭攜帶不同金鑰返回 `401 credential_conflict`；身份快取 ≤ 30 秒；本地 dev 模式固定為 root `default/default`；不支援 `trusted` 模式）。所有端點均接受可選 `?account_id=<id>`，僅 root 可跨帳號指定，admin 和 user 限於本帳號。

修改上游與上下文配置、測試上游、拉取模型列表及匯入 VLM 配置必須攜帶 `X-OpenViking-Gateway-Management-Key`，admin 和 root 亦然：未攜帶返回 `403 management_key_required`，金鑰錯誤返回 `401 management_key_invalid`。部署未設[管理金鑰](../../agents/gateway/operations.md#gateway-management-key)時，這些呼叫返回 `403 management_key_not_configured`；僅本地 dev 模式的 OpenViking 服務可免金鑰呼叫。管理金鑰可單獨呼叫 `/access` 與讀寫上游/上下文配置（`account_id` 預設 `default`）；簽發金鑰、讀取概覽與日誌始終需要 OpenViking 身份。

| 操作 | 可呼叫者 |
|---|---|
| 讀取上游與上下文配置 | 本帳號使用者，或單獨使用管理金鑰（任意帳號） |
| 寫/刪上游與配置；測試/拉取模型 | 管理金鑰 |
| 匯入服務端 VLM 配置 | 管理金鑰（僅嵌入部署） |
| 簽發/讀取/吊銷金鑰；重置儲存 | user 限本人 · admin 限本帳號 · root 限目標帳號 |
| 讀取概覽與請求日誌 | user 限本人 · admin/root 限本帳號 |
| 刪除使用者 / 帳號閘道器資料 | 使用者資料：admin 或 root · 帳號資料：root |

## 許可權、概覽與發現

### 查詢呼叫方許可權

`GET /context/admin/access` · 許可權：`OpenViking API Key 或管理金鑰`

返回呼叫方解析後的角色、帳號範圍、能力標誌與部署告警。管理介面和自動化指令碼應依據這些標誌控制可執行操作。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（僅 root 或獨立使用管理金鑰時可指定） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/access" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
{
  "managed": true,
  "can_write_objects": false,
  "can_import_vlm": false,
  "can_issue_for_others": true,
  "role": "admin",
  "account_id": "team",
  "user_id": "alice",
  "warnings": []
}
```

**返回欄位**：`managed`（是否配置管理金鑰）、能力布林值（`can_write_objects`、`can_import_vlm`、`can_issue_for_others`）、`role` / `account_id` / `user_id` 以及 `warnings`（未設管理金鑰且呼叫方無寫許可權時為 `["management_key_not_configured"]`，否則為空）。無效 OpenViking API Key 返回 `401 openviking_http_401`。
**SDK**：僅 HTTP。

### 查詢用量概覽

`GET /context/admin/overview` · 許可權：`OpenViking API Key`

彙總最多 `request_log_limit`（預設 `10,000`）條可見請求日誌，返回用量、提示詞快取命中率與告警、召回統計、儲存異常、OpenViking 狀態及按當前定價即時估算的費用。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `today_start` | Query | number | 否 | `null` | 檢視者本地零點的 Unix 秒時間戳；不早於最早載入記錄時 `cost.scope` 為 `"today"` |
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/overview?today_start=1796000400" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
{
  "requests": 12,
  "last_request_at": 1796003600.5,
  "output_tokens": 4200,
  "cache": {
    "first_call": {
      "requests": 8,
      "input_tokens": 24000,
      "cached_tokens": 12000,
      "cache_hit_ratio": 0.5
    },
    "continuation": {
      "requests": 4,
      "input_tokens": 16000,
      "cached_tokens": 14000,
      "cache_hit_ratio": 0.875
    }
  },
  "degradations": {},
  "recall_count": 18,
  "recall_requests": 8,
  "recall_ms": 42.5,
  "capture_issues": {
    "failed": 0
  },
  "cache_alerts": null,
  "sample_limit": 10000,
  "openviking": {
    "status": "ok"
  },
  "log_retention_days": 7,
  "cost": {
    "scope": "recent",
    "since": 1796000400,
    "request_count": 12,
    "totals": [
      {
        "currency": "USD",
        "amount": 0.24
      }
    ],
    "models": [
      {
        "model": "gpt-4o-mini",
        "currency": "USD",
        "amount": 0.24
      }
    ],
    "usage_reported": 8,
    "usage_eligible": 10
  }
}
```

**返回欄位**：無定價配置或無載入記錄時 `cost` 為 `null`；不同幣種分別彙總不做匯率換算。`cost.scope` 為 `"today"` 或 `"recent"`，`usage_eligible` 為 2xx API Key 主呼叫數，`usage_reported` 為返回了 token 計數的合格請求數。`capture_issues.failed` 統計最新結束輪次儲存失敗的會話數。
**SDK**：僅 HTTP。

### 查詢請求日誌

`GET /context/admin/logs` · 許可權：`OpenViking API Key`

按時間倒序返回當前呼叫方可見的最新模型路由後設資料日誌。日誌不包含訊息正文、憑據和原始錯誤文本。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `limit` | Query | integer | 否 | `200` | 返回條數上限（限制在 `1`–`1000`） |
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/logs?limit=50" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
[
  {
    "event": "request",
    "schema": 2,
    "time": 1796003600.5,
    "received_at": 1796003599.2,
    "request_id": "req_01abc",
    "method": "POST",
    "endpoint": "chat",
    "kind": "user",
    "model": "gpt-4o-mini",
    "stream": true,
    "status": 200,
    "upstream_attempted": true,
    "upstream_status": 200,
    "upstream_id": "openai",
    "credential_id": "3f9c01",
    "openviking_account": "team",
    "session": "sess_01",
    "protocol": "chat",
    "input_tokens": 1200,
    "output_tokens": 180,
    "cached_tokens": 600,
    "cache_write_tokens": 0,
    "duration_ms": 1240,
    "estimated_cost": {
      "totals": [
        {
          "currency": "USD",
          "amount": 0.012
        }
      ],
      "partial": false,
      "includes_summary": false
    }
  }
]
```

**返回欄位**：後設資料按分組涵蓋身份與路由（`request_id`、`endpoint`、`kind`、`model`、`stream`、`upstream_id`、`credential_id`、`session`、`protocol`、`peer`、`session_source`）、狀態/轉移/錯誤（`status`、客戶端中斷為 `499`、`error_reason`、`error_origin`、`error_class`、`upstream_error_code`、`stream_error`、`client_disconnected`、`failover[]`、`degradation`、`degradations`、`revocation_reason`、`bookkeeping_failed`）、記憶/工具/壓縮（`recall_reason`、`recall_count`、`recall_ms`、`replay_hits`、`context_skip_reason`（未注入上下文的原因）、`capture_status`、`capture_reason`、`capture_messages`、`openviking_session`、`tool_skip_reason`、`tool_stop_reason`、`tools[]`（每次閘道器工具呼叫一條：`round`、`name`、`outcome` 取 `done` / `failed` / `skipped` / `unknown`、`reason`、`duration_ms`、`result_bytes`）、`compaction_failed`、`context_tokens`、`context_window`）與用量/耗時（`input_tokens` 含快取讀寫、`output_tokens`、`first_upstream_*` / `hidden_upstream_*`、`upstream_calls[]`、`read_ms` / `auth_ms` / `route_ms` / `prepare_ms` / `added_ms` / `upstream_ttfb_ms` / `first_chunk_ms` / `total_ms` / `compaction_ms`）。`estimated_cost` 讀取時計算（無定價時省略，不可估時為 `null`）。另在 `snapshot_interval_seconds > 0` 時，各閘道器程序週期輸出 `{"event": "snapshot", "schema": 1}` 區間狀態行，不含租戶 ID。
**SDK**：僅 HTTP。

### 查詢客戶端接入地址

`GET /context/admin/guides` · 許可權：`OpenViking API Key`

返回模型客戶端應連線的閘道器 `base_url` 以及是否顯式配置了 `public_url`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/guides" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
{
  "base_url": "http://127.0.0.1:1933/context",
  "public_url_configured": false
}
```

**返回欄位**：`base_url`（`public_url` 拼 `/context`，未配置時取當前請求源拼 `/context`）與 `public_url_configured`（`boolean`）。
**SDK**：僅 HTTP。

### 列出可用 OpenViking 工具

`GET /context/admin/tools` · 許可權：`OpenViking API Key`

列出當前呼叫方帳號可用的 OpenViking MCP 工具。非 dev 模式的 `root` 會複用帳號內已簽發閘道器金鑰對應的憑據或回退至快取目錄（OpenViking 拒絕 `root` 訪問 `/mcp`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/tools" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
[
  {
    "name": "find",
    "description": "Search resources, memories, and skills by semantic query.",
    "annotations": {
      "readOnlyHint": true
    }
  }
]
```

**返回欄位**：工具描述物件陣列（`name`、`description` 與可選 `annotations`）。
**SDK**：僅 HTTP。

## 上游管理

### 列出上游

`GET /context/admin/upstreams` · 許可權：`OpenViking API Key 或管理金鑰`

列出目標帳號下的全部模型上游。只讀檢視省略 `api_key`、請求頭值與 `header_names`（保留 `has_api_key` 與 `auth_mode`）；可編輯檢視包含 `header_names`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（僅 root 或獨立管理金鑰） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/upstreams?account_id=team" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
[
  {
    "id": "openai",
    "revision": 1,
    "name": "OpenAI",
    "protocol": "chat",
    "base_url": "https://api.openai.com/v1",
    "append_endpoint_path": true,
    "models_url": null,
    "key_header": "authorization",
    "auth_mode": "managed",
    "models": ["gpt-4o-mini"],
    "aliases": {},
    "priority": 0,
    "enabled": true,
    "failover": false,
    "vendor": "openai",
    "allow_gateway_tools": true,
    "replay_reasoning": null,
    "coding_plan": false,
    "allow_coding_plan": false,
    "cache_min_tokens": 1024,
    "context_windows": {},
    "prices": {},
    "currency": "",
    "has_api_key": true
  }
]
```

**返回欄位**：公開上游物件陣列（永不返回 `api_key` 與請求頭值；僅具備寫許可權時返回 `header_names`）。
**SDK**：僅 HTTP。

### 查詢單個上游

`GET /context/admin/upstreams/{identifier}` · 許可權：`OpenViking API Key 或管理金鑰`

按呼叫方指定的識別符號查詢單個上游配置。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 上游識別符號 |
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（僅 root 或獨立管理金鑰） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/upstreams/openai?account_id=team" \
  -H "X-OpenViking-Gateway-Management-Key: $GATEWAY_MANAGEMENT_KEY"
```

**返回示例**

```json
{
  "id": "openai",
  "revision": 1,
  "name": "OpenAI",
  "protocol": "chat",
  "base_url": "https://api.openai.com/v1",
  "append_endpoint_path": true,
  "models_url": null,
  "key_header": "authorization",
  "auth_mode": "managed",
  "models": ["gpt-4o-mini"],
  "aliases": {},
  "priority": 0,
  "enabled": true,
  "failover": false,
  "vendor": "openai",
  "has_api_key": true,
  "header_names": []
}
```

**返回欄位**：公開上游物件（僅具寫許可權時包含 `header_names`）。不存在返回 `404 not_found`。
**SDK**：僅 HTTP。

### 建立或替換上游

`PUT /context/admin/upstreams/{identifier}` · 許可權：`管理金鑰（未設金鑰的本地 dev 模式除外）`

在 `{identifier}` 下建立或整包替換上游配置（未知欄位報 `422 invalid_configuration`）。省略 `priority` 時保留已存值（新建為 `0`）。`api_key` 與 `headers` 只寫不讀：`base_url` 不變時留空或省略均保留已存憑據（提交 `headers` 物件替換整組，空字串項沿用同名舊值）；**修改 `base_url` 會清空已存 `api_key` 及全部請求頭值**。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 呼叫方指定的上游 ID |
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（root 或管理金鑰） |
| `name` | Body | string | 是 | `—` | 顯示名稱 |
| `protocol` | Body | string | 是 | `—` | `"chat"`、`"anthropic"` 或 `"responses"` |
| `base_url` | Body | string | 是 | `—` | HTTP(S) 服務商地址（Anthropic 開啟 `append_endpoint_path` 時不可以 `/v1` 結尾） |
| `models_url` | Body | string | 否 | `null` | 模型列表的完整地址，用於列表不在 `base_url` 下的服務商；未設定時由 `base_url` 推導。設定新值與修改 `base_url` 一樣，會清除已存的 `api_key` 與 `headers`，須重新提交 |
| `api_key` | Body | string | 否 | `""` | 服務商 API Key（只寫） |
| `headers` | Body | object | 否 | `{}` | 附加請求頭（只寫） |
| `models` / `aliases` | Body | array / object | 否 | `[]` / `{}` | 模型列表與別名對映 |
| `priority` / `enabled` / `failover` | Body | integer / boolean / boolean | 否 | 已存值或 `0` / `true` / `false` | 路由優先順序、啟用開關與故障切出標誌（傳 `failover` 前須升級全部閘道器副本） |
| `accept_unlisted` | Body | boolean | 否 | `false` | 沒有上游列出所請求的模型時，也承接未列出的模型 |
| `prices` / `currency` | Body | object / string | 否 | `{}` / `""` | 按模型定價（`input`、`output`、`cache_read`、`cache_write`）與幣種；完整欄位見[閘道器配置參考](../config/gateway.md) |

**請求示例**

```bash
curl -X PUT "http://127.0.0.1:1933/context/admin/upstreams/openai?account_id=team" \
  -H "X-OpenViking-Gateway-Management-Key: $GATEWAY_MANAGEMENT_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "OpenAI", "protocol": "chat", "base_url": "https://api.openai.com/v1", "api_key": "<provider-key>"}'
```

**返回示例**

```json
{
  "id": "openai",
  "revision": 1,
  "name": "OpenAI",
  "protocol": "chat",
  "base_url": "https://api.openai.com/v1",
  "append_endpoint_path": true,
  "models_url": null,
  "key_header": "authorization",
  "auth_mode": "managed",
  "models": [],
  "aliases": {},
  "priority": 0,
  "enabled": true,
  "failover": false,
  "vendor": "generic",
  "has_api_key": true,
  "header_names": []
}
```

**返回欄位**：儲存後的可編輯上游檢視（含 `has_api_key`、`header_names`、`revision`）。常見錯誤：`403 management_key_required` 或 `management_key_not_configured`、`422 invalid_configuration`（絕不回顯提交的憑據）、`422 upstream_address_blocked`（[上游地址限制](../../agents/gateway/operations.md#upstream-egress)）。
**SDK**：僅 HTTP。

### 刪除上游

`DELETE /context/admin/upstreams/{identifier}` · 許可權：`管理金鑰（未設金鑰的本地 dev 模式除外）`

刪除未被閘道器金鑰引用的上游。若仍有金鑰引用，返回 `409 in_use`（含 `key_count`）；請先吊銷相關金鑰或設定 `enabled: false`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 上游識別符號 |
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（root 或管理金鑰） |

**請求示例**

```bash
curl -X DELETE "http://127.0.0.1:1933/context/admin/upstreams/openai?account_id=team" \
  -H "X-OpenViking-Gateway-Management-Key: $GATEWAY_MANAGEMENT_KEY"
```

**返回示例**

```json
{
  "deleted": true
}
```

**返回欄位**：`deleted`（`true`）。被金鑰引用時返回 `409 in_use` 與 `key_count`。
**SDK**：僅 HTTP。

### 測試上游連線或模型

`POST /context/admin/upstreams/{identifier}/test` · 許可權：`管理金鑰（未設金鑰的本地 dev 模式除外）`

執行連通性測試（`{}`，請求 `GET /v1/models`，設定了 `models_url` 時請求該地址）或輕量非流式生成測試（`{"model": "<名稱>"}`，解析別名並附加允許的 OpenViking 工具）。超時取 `min(upstream_timeout_seconds, 60s)`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 已儲存上游識別符號 |
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（root 或管理金鑰） |
| `model` | Body | string | 否 | `null` | 省略（`{}`）執行連線測試；傳入模型名/別名執行真實生成測試 |

**請求示例**

```bash
curl -X POST "http://127.0.0.1:1933/context/admin/upstreams/openai/test" \
  -H "X-OpenViking-Gateway-Management-Key: $GATEWAY_MANAGEMENT_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "gpt-4o-mini"}'
```

**返回示例**

```json
{
  "ok": true,
  "kind": "model",
  "status": 200,
  "reason": "passed",
  "url": "https://api.openai.com/v1/chat/completions"
}
```

**返回欄位**：`ok`、`kind`（`"connection"` / `"model"`）、可選 `status`、`reason`、`url`，失敗時附 `response`（`http_version`、`status`、`reason`、`headers`、上限 16 KiB 的 `body` 及可選 `truncated`）。連線測試 `reason`：`passed` / `models_unavailable` / `rate_limited`（`ok: true`），或 `exact_endpoint_untestable`、`upstream_key_missing`、`upstream_key_rejected`、`invalid_response`、`model_request_rejected`、`upstream_address_blocked`、`upstream_unavailable`（`ok: false`）。模型測試收到 1 MiB 以內、符合協議的回覆即通過，包括只有推理、工具呼叫或在 Token 上限處截斷的回覆。模型測試額外校驗 `coding_plan_blocked`，且 `rate_limited` 與 `404`/`405` 返回 `ok: false`。
**SDK**：僅 HTTP。

### 拉取上游模型列表

`POST /context/admin/upstreams/{identifier}/models` · 許可權：`管理金鑰（未設金鑰的本地 dev 模式除外）`

向已儲存上游發起單次不翻頁的模型列表 `GET`（Chat/Responses 追加 `/models`；Anthropic 追加 `/v1/models?limit=1000` 並預設附 `anthropic-version: 2023-06-01`；設定了 `models_url` 時原樣使用該地址；響應體上限 1 MiB，超時取 `min(upstream_timeout_seconds, 60s)`），不修改已存配置。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 已儲存上游識別符號 |
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（root 或管理金鑰） |

**請求示例**

```bash
curl -X POST "http://127.0.0.1:1933/context/admin/upstreams/openai/models" \
  -H "X-OpenViking-Gateway-Management-Key: $GATEWAY_MANAGEMENT_KEY"
```

**返回示例**

```json
{
  "ok": true,
  "reason": "passed",
  "url": "https://api.openai.com/v1/models",
  "kind": "models",
  "status": 200,
  "models": [
    "gpt-4o",
    "gpt-4o-mini"
  ]
}
```

**返回欄位**：`ok`、`reason`、`url`、`kind`（`"models"`）、去重後的 `models`（`string[]`）、可選 `status` 與 `truncated`（`has_more` 或超過 1 MiB 時為 `true`）。與連線測試不同，`models_unavailable` 和 `rate_limited` 均返回 `ok: false`；地址被 `upstream_egress: public` 拒絕時返回 `upstream_address_blocked`。上游不存在返回 `404 not_found`。
**SDK**：僅 HTTP。

### 匯入服務端 VLM 配置

`POST /context/admin/upstreams/import-vlm` · 許可權：`管理金鑰（未設金鑰的本地 dev 模式除外）`

將嵌入部署的 OpenViking 服務端 VLM 憑據匯入目標帳號，固定生成 ID `vlm-<credential id>`。重複匯入會重新整理服務端來源欄位（`base_url`、`api_key`、`headers`、`protocol`、`vendor`、`coding_plan`、`append_endpoint_path`、`key_header`），保留閘道器側編輯的欄位（`name`、`enabled`、`priority`、`models`、`aliases`、`context_windows`、`allow_coding_plan`、`failover`、`prices`、`currency`）。`models_url` 會重置為 `null`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（root 或管理金鑰） |

**請求示例**

```bash
curl -X POST "http://127.0.0.1:1933/context/admin/upstreams/import-vlm" \
  -H "X-OpenViking-Gateway-Management-Key: $GATEWAY_MANAGEMENT_KEY"
```

**返回示例**

```json
{
  "imported": [
    {
      "id": "vlm-default",
      "name": "default"
    }
  ],
  "needs_confirmation": [
    {
      "id": "vlm-coding",
      "name": "coding"
    }
  ],
  "skipped": [
    {
      "id": "vlm-codex",
      "reason": "openai_codex"
    }
  ]
}
```

**返回欄位**：`imported`、`needs_confirmation`（需顯式開啟 `allow_coding_plan: true` 的 Coding Plan 上游）與 `skipped`（`reason`：`"openai_codex"`、`"litellm_no_api_base"`、`"litellm_unsupported_route"`、`"upstream_address_blocked"` 或 `"invalid_configuration"`）。獨立閘道器返回 `404 vlm_import_unavailable`，無寫許可權返回 `403 management_key_required` 或 `management_key_not_configured`。
**SDK**：僅 HTTP。

## 上下文配置

### 列出上下文配置

`GET /context/admin/policies` · 許可權：`OpenViking API Key 或管理金鑰`

列出目標帳號下的全部上下文配置（`policies`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（僅 root 或獨立管理金鑰） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/policies?account_id=team" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
[
  {
    "id": "default",
    "revision": 1,
    "name": "Default",
    "recall": true,
    "profile": true,
    "soul": true,
    "capture": true,
    "context_types": ["memory", "resource", "skill"],
    "max_tokens": 1600,
    "score_threshold": 0.35,
    "compaction": true,
    "gateway_tools": true,
    "seal_secrets": false,
    "client_overrides": true
  }
]
```

**返回欄位**：含儲存 `id` 與 `revision` 的上下文配置物件陣列。完整欄位預設值與取值範圍見[閘道器配置參考](../config/gateway.md)。
**SDK**：僅 HTTP。

### 查詢單個上下文配置

`GET /context/admin/policies/{identifier}` · 許可權：`OpenViking API Key 或管理金鑰`

按識別符號查詢單個上下文配置。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 上下文配置識別符號 |
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（僅 root 或獨立管理金鑰） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/policies/default" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
{
  "id": "default",
  "revision": 1,
  "name": "Default",
  "recall": true,
  "profile": true,
  "soul": true,
  "capture": true,
  "context_types": ["memory", "resource", "skill"],
  "max_tokens": 1600,
  "score_threshold": 0.35,
  "compaction": true,
  "gateway_tools": true,
  "seal_secrets": false,
  "client_overrides": true
}
```

**返回欄位**：上下文配置物件。不存在返回 `404 not_found`。
**SDK**：僅 HTTP。

### 建立或替換上下文配置

`PUT /context/admin/policies/{identifier}` · 許可權：`管理金鑰（未設金鑰的本地 dev 模式除外）`

在 `{identifier}` 下建立或整包替換上下文配置（拒絕未知欄位並返回 `422 invalid_configuration`；回傳的儲存欄位 `id` 與 `revision` 會被自動忽略）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 呼叫方指定的配置 ID |
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（root 或管理金鑰） |
| `name` | Body | string | 否 | `"Default"` | 顯示名稱 |
| `recall` / `capture` / `compaction` | Body | boolean | 否 | `true` | 開啟記憶召回、對話儲存與上下文壓縮 |
| `gateway_tools` / `seal_secrets` | Body | boolean | 否 | `true` / `false` | 開啟 OpenViking MCP 工具與憑據封存（客戶端不可覆蓋 `seal_secrets`） |
| 其他策略欄位 | Body | mixed | 否 | 預設值 | `profile`、`soul`、`context_types`、`max_tokens`、`score_threshold`、`recall_peer_scope`、`client_overrides` 等（見[閘道器配置參考](../config/gateway.md)） |

**請求示例**

```bash
curl -X PUT "http://127.0.0.1:1933/context/admin/policies/strict?account_id=team" \
  -H "X-OpenViking-Gateway-Management-Key: $GATEWAY_MANAGEMENT_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Strict", "recall": true, "capture": true, "seal_secrets": true, "client_overrides": false}'
```

**返回示例**

```json
{
  "id": "strict",
  "revision": 1,
  "name": "Strict",
  "recall": true,
  "profile": true,
  "soul": true,
  "capture": true,
  "context_types": ["memory", "resource", "skill"],
  "max_tokens": 1600,
  "score_threshold": 0.35,
  "compaction": true,
  "gateway_tools": true,
  "seal_secrets": true,
  "client_overrides": false
}
```

**返回欄位**：儲存後的上下文配置及遞增後的 `revision`。常見錯誤：`403 management_key_required` 或 `management_key_not_configured`、`422 invalid_configuration`。
**SDK**：僅 HTTP。

### 刪除上下文配置

`DELETE /context/admin/policies/{identifier}` · 許可權：`管理金鑰（未設金鑰的本地 dev 模式除外）`

刪除未被閘道器金鑰引用的上下文配置。若仍被引用，返回 `409 in_use`（含 `key_count`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 上下文配置識別符號 |
| `account_id` | Query | string | 否 | 呼叫方帳號 / `"default"` | 目標帳號（root 或管理金鑰） |

**請求示例**

```bash
curl -X DELETE "http://127.0.0.1:1933/context/admin/policies/strict?account_id=team" \
  -H "X-OpenViking-Gateway-Management-Key: $GATEWAY_MANAGEMENT_KEY"
```

**返回示例**

```json
{
  "deleted": true
}
```

**返回欄位**：`deleted`（`true`）。被金鑰引用時返回 `409 in_use` 與 `key_count`。
**SDK**：僅 HTTP。

## 閘道器金鑰與對話儲存

### 列出閘道器金鑰

`GET /context/admin/keys` · 許可權：`OpenViking API Key`

列出當前呼叫方可見的閘道器金鑰（user 僅見本人金鑰；admin 與 root 可見目標帳號全部金鑰）。絕不返回金鑰明文與底層 OpenViking API Key。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/keys?account_id=team" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
[
  {
    "id": "3f9c01",
    "name": "Alice laptop",
    "user_id": "alice",
    "policy_id": "default",
    "upstream_ids": ["openai"],
    "models": [],
    "default_peer_id": null,
    "prefix": "ovgw_Xk2pQ7a",
    "created_at": 1760000000.0,
    "revision": 1
  }
]
```

**返回欄位**：不含 `key` 和 `openviking_key` 的金鑰後設資料陣列。
**SDK**：僅 HTTP。

### 查詢單個閘道器金鑰

`GET /context/admin/keys/{identifier}` · 許可權：`OpenViking API Key`

按 ID 查詢單個可見閘道器金鑰的後設資料（不含金鑰明文）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 閘道器金鑰 ID（`id`） |
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |

**請求示例**

```bash
curl "http://127.0.0.1:1933/context/admin/keys/3f9c01?account_id=team" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
{
  "id": "3f9c01",
  "name": "Alice laptop",
  "user_id": "alice",
  "policy_id": "default",
  "upstream_ids": ["openai"],
  "models": [],
  "default_peer_id": null,
  "prefix": "ovgw_Xk2pQ7a",
  "created_at": 1760000000.0,
  "revision": 1
}
```

**返回欄位**：不含 `key` 的金鑰後設資料物件。不存在或無權檢視返回 `404 not_found`。
**SDK**：僅 HTTP。

### 簽發閘道器金鑰

`POST /context/admin/keys` · 許可權：`OpenViking API Key`

簽發不可變的閘道器金鑰，繫結目標使用者的 OpenViking API Key、上下文配置與允許的上游（無 `PUT` 介面，變更需重籤並吊銷舊金鑰）。給自己簽發時複用呼叫方 OpenViking API Key；admin/root 為他人簽發時從 OpenViking 讀取該使用者金鑰（僅存雜湊時返回 `409 user_key_unreadable`，需傳 `openviking_key`）。除本地 dev 的 `default/default` 外，root API Key 不可繫結閘道器金鑰。繫結的使用者刪除或輪換 OpenViking API Key 後，閘道器金鑰自動失效刪除。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |
| `name` | Body | string | 是 | `—` | 顯示名稱 |
| `policy_id` | Body | string | 是 | `—` | 已存在的上下文配置 ID |
| `upstream_ids` | Body | string[] | 是 | `—` | 一個或多個已存在的上游 ID |
| `models` | Body | string[] | 否 | `[]` | 允許的模型名/別名（`[]` 表示不限） |
| `user_id` | Body | string | 否 | 呼叫方 `user_id` | 歸屬 OpenViking 使用者（root 須指定，或顯式提供 `openviking_key`） |
| `openviking_key` | Body | string | 否 | `""` | 服務端僅存雜湊時顯式傳入的目標使用者 OpenViking API Key |
| `default_peer_id` | Body | string | 否 | `null` | 請求未帶 `X-OpenViking-Actor-Peer` 時的預設 Peer |

**請求示例**

```bash
curl -X POST "http://127.0.0.1:1933/context/admin/keys?account_id=team" \
  -H "X-API-Key: $OPENVIKING_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice laptop", "user_id": "alice", "policy_id": "default", "upstream_ids": ["openai"]}'
```

**返回示例**

```json
{
  "id": "3f9c01",
  "name": "Alice laptop",
  "user_id": "alice",
  "policy_id": "default",
  "upstream_ids": ["openai"],
  "models": [],
  "default_peer_id": null,
  "prefix": "ovgw_Xk2pQ7a",
  "created_at": 1760000000.0,
  "revision": 1,
  "key": "ovgw_Xk2pQ7a_secret"
}
```

**返回欄位**：完整 `key` 明文**僅此一次**返回，請立即儲存。常見錯誤：`400 unknown_user` / `unknown_policy` / `unknown_upstream` / `user_required`，`403 forbidden` / `other_account` / `root_key_not_allowed`，`409 user_key_unreadable`。
**SDK**：僅 HTTP。

### 吊銷閘道器金鑰

`DELETE /context/admin/keys/{identifier}` · 許可權：`OpenViking API Key`

立即吊銷可見閘道器金鑰，同時保留使用者的對話狀態與日誌。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 閘道器金鑰 ID（`id`） |
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |

**請求示例**

```bash
curl -X DELETE "http://127.0.0.1:1933/context/admin/keys/3f9c01?account_id=team" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
{
  "deleted": true
}
```

**返回欄位**：`deleted`（`true`）。普通使用者嘗試吊銷他人金鑰返回 `404 not_found`。
**SDK**：僅 HTTP。

### 重置對話儲存狀態

`POST /context/admin/keys/{identifier}/capture/reset` · 許可權：`OpenViking API Key`

重置指定對話在閘道器側的儲存狀態，使下一輪結束時將完整歷史寫入一個新的 OpenViking 會話。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `identifier` | Path | string | 是 | `—` | 閘道器金鑰 ID（`id`） |
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |
| `session` | Body | string | 是 | `—` | 來自 `X-OpenViking-Session` 或請求日誌的會話 ID（1–128 字元） |
| `protocol` | Body | string | 是 | `—` | 對話協議：`"chat"`、`"anthropic"` 或 `"responses"` |

**請求示例**

```bash
curl -X POST "http://127.0.0.1:1933/context/admin/keys/3f9c01/capture/reset" \
  -H "X-API-Key: $OPENVIKING_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"session": "sess_01", "protocol": "chat"}'
```

**返回示例**

```json
{
  "status": "ready",
  "message": "Capture will resync from the next request history"
}
```

**返回欄位**：`status`（`"ready"`）與 `message`。金鑰或對話不存在返回 `404 not_found`。
**SDK**：僅 HTTP。

## 資料清理

### 刪除使用者閘道器資料

`DELETE /context/admin/users/{user_id}/data` · 許可權：`Admin / Root`

吊銷 `{user_id}` 的全部閘道器金鑰，並刪除其閘道器側對話狀態與請求日誌。已寫入 OpenViking 的會話和記憶不受影響。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `user_id` | Path | string | 是 | `—` | 目標帳號下的使用者 ID |
| `account_id` | Query | string | 否 | 呼叫方帳號 | 目標帳號（僅 root） |

**請求示例**

```bash
curl -X DELETE "http://127.0.0.1:1933/context/admin/users/alice/data?account_id=team" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
{
  "deleted": true
}
```

**返回欄位**：`deleted`（`true`）。普通使用者呼叫返回 `403 forbidden`。
**SDK**：僅 HTTP。

### 刪除帳號閘道器資料

`DELETE /context/admin/account/data` · 許可權：`Root`

刪除目標帳號下的全部閘道器上游、上下文配置、閘道器金鑰、對話狀態與請求日誌。已寫入 OpenViking 的會話和記憶不受影響。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | 呼叫方帳號 | 待清理的目標帳號 |

**請求示例**

```bash
curl -X DELETE "http://127.0.0.1:1933/context/admin/account/data?account_id=team" \
  -H "X-API-Key: $OPENVIKING_API_KEY"
```

**返回示例**

```json
{
  "deleted": true
}
```

**返回欄位**：`deleted`（`true`）。非 root 呼叫返回 `403 forbidden`。
**SDK**：僅 HTTP。

## 前置服務上游檢查 {#host-upstream-checks}

`POST /context/host/upstreams/test` · `POST /context/host/upstreams/models` · 許可權：`無需憑證（須用網路策略只放行前置服務）`

開啟 [`host_routing: true`](../../agents/gateway/operations.md#host-routing) 後，前置服務可檢查閘道器尚未儲存的上游。結果與[測試上游](#測試上游連線或模型)和[拉取模型](#拉取上游模型列表)相同，但不附加 OpenViking 工具，且 Claude 訂閱令牌以 `reason: "oauth_credential_unsupported"` 報告。檢查不寫入任何內容：不儲存上游、不寫請求記錄、不在日誌中記錄金鑰。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `upstream` | Body | object | 是 | `—` | 與 `X-OpenViking-Upstreams` 條目欄位相同（`id` 可選） |
| `model` | Body | string | 否 | `null` | 傳入時執行模型測試而非連線測試；`/models` 忽略此欄位 |

**請求示例**

```bash
curl -X POST "http://127.0.0.1:1935/context/host/upstreams/test" \
  -H "Content-Type: application/json" \
  -d '{"upstream": {"protocol": "chat", "base_url": "https://models.example.com/v1", "api_key": "<provider-key>"}, "model": "example-model"}'

curl -X POST "http://127.0.0.1:1935/context/host/upstreams/models" \
  -H "Content-Type: application/json" \
  -d '{"upstream": {"protocol": "chat", "base_url": "https://models.example.com/v1", "api_key": "<provider-key>"}}'
```

**返回示例**

```json
{
  "ok": true,
  "status": 200,
  "url": "https://models.example.com/v1/chat/completions",
  "kind": "model",
  "reason": "passed"
}
```

**返回欄位**：同上。請求體無效時返回 `422 invalid_configuration`，最多指出欄位名。
**SDK**：僅 HTTP。

## 錯誤碼（`reason`）

程式應按穩定的頂層 `reason` 欄位分支處理，勿依賴英文 `detail`。未歸類錯誤記為 `openviking_http_<status>` 或 `gateway_http_<status>`；閘道器未啟用時返回 `404`。

### 管理 API 錯誤

| HTTP | `reason` | 說明 |
|---|---|---|
| 400 | `unknown_user`、`unknown_policy`、`unknown_upstream`、`user_required` | 目標物件不存在，或 root 簽發金鑰未提供 `user_id` 與 `openviking_key` |
| 401 | `management_key_invalid`、`credential_conflict`、`openviking_http_401`、`openviking_identity_missing` | 管理金鑰錯誤、`X-API-Key` 與 `Authorization: Bearer` 金鑰衝突，或 OpenViking API Key 被拒絕/無對應身份 |
| 403 | `management_key_required`、`management_key_not_configured`、`trusted_mode_unsupported`、`other_account`、`forbidden`、`root_key_not_allowed` | 請求未攜帶或部署未設管理金鑰、許可權不足、越權跨帳號或認證模式不支援 |
| 404 | `not_found`、`vlm_import_unavailable` | 物件不存在/不可見，或獨立閘道器呼叫 VLM 匯入 |
| 409 | `in_use`（含 `key_count`）、`user_key_unreadable` | 物件仍被金鑰引用，或目標使用者金鑰僅存雜湊需傳 `openviking_key` |
| 422 | `invalid_configuration` | 請求體或 `base_url` 非法（絕不回顯憑據） |
| 422 | `upstream_address_blocked` | `upstream_egress: public` 下 `base_url` 或 `models_url` 不是 HTTPS 或為非公網 IP |
| 503 | `openviking_unavailable`、`openviking_unreachable`、`openviking_timeout`、`openviking_version_mismatch`（含 `required_version`） | OpenViking 不可達、超時，或版本低於獨立閘道器要求 |

### 模型路由錯誤 {#model-route-errors}

閘道器在 `/context/v1/*`、`/context/api/v3/*`、`/context/api/compatible/v1/*` 產生的錯誤體為 `{"reason": "...", "detail": "...", "request_id": "..."}`（服務商錯誤原樣透傳；Responses 路由上的 WebSocket 請求返回空 `426`，日誌記為 `websocket_unsupported`）。請求啟用[診斷資訊](../../agents/gateway/connect-clients.md#response-diagnostics)時，錯誤體還帶 `openviking_diagnostics`。

| 來源 | HTTP 與 `reason` |
|---|---|
| `openviking` | `401` `openviking_key_invalid`、`openviking_identity_missing`；`402` `openviking_not_ordered`；`403` `openviking_forbidden`、`root_key_not_allowed`、`trusted_mode_unsupported`；`429` `openviking_rate_limited`；`503` `openviking_unavailable`、`openviking_timeout`、`openviking_version_mismatch`、`secret_seal_failed`；`502` `secret_unseal_failed`；不定 `openviking_error` |
| `gateway` | `400` `model_missing`、`context_override_invalid`、`host_upstreams_invalid`、`host_profile_invalid`、`peer_invalid`、`session_prefix_invalid`、`secret_seal_invalid_request`；`401` `gateway_key_invalid`、`credential_conflict`、`upstream_key_missing`；`403` `oauth_credential_unsupported`、`model_not_allowed`、`context_override_not_allowed`、`policy_unavailable`、`upstream_url_not_allowed`、`upstream_address_blocked`、`response_upstream_disallowed`、`coding_plan_disabled`；`404` `no_matching_upstream`、`upstream_endpoint_mismatch`、`response_unknown`；`413` `body_too_large`；`415` `compressed_body_unsupported`；`500` `internal_error`；`502` `tool_loop_limit`；`503` `store_unavailable`、`gateway_overloaded`（附 `Retry-After: 1`）；`504` `tool_loop_timeout` |
| `upstream` | `502` `upstream_unreachable`、`upstream_disconnected`、`tool_upstream_invalid`、`tool_upstream_incomplete`、`tool_upstream_stream_error`、`tool_call_invalid`；`504` `upstream_timeout` |

## 相關文件

- [閘道器配置參考](../config/gateway.md)
- [閘道器概覽](../../agents/gateway/overview.md)
- [Studio 閘道器管理](../../agents/gateway/studio-management.md)
- [閘道器運維與排查](../../agents/gateway/operations.md)
