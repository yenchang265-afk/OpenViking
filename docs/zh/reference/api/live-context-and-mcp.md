---
description: 註冊、同步、掛載和呼叫 MCP 服務及即時上下文能力的介面參考。
---

# MCP 與即時上下文

本頁提供在 OpenViking 中註冊 Streamable HTTP MCP Server、語義檢索工具目錄、代理呼叫工具及掛載即時上下文節點的 HTTP 與 SDK 契約。所有路徑以 `/api/v1/mcps` 開頭，遵循[標準響應格式](overview.md)。本頁不涉及 OpenViking 對外提供給外部 MCP 客戶端的介面，也不涉及 VikingBot 的 `bot.tools.mcp_servers`。

## 端點總覽

| 方法 | 路徑 | 用途 |
|---|---|---|
| `POST` | `/api/v1/mcps/validate` | 校驗連線、協商協議並發現工具，不儲存配置 |
| `POST` | `/api/v1/mcps` | 註冊 Server、提取憑據併發布工具目錄 |
| `GET` | `/api/v1/mcps` | 列出個人與/或共享空間的已註冊 Server |
| `GET` | `/api/v1/mcps/{name}` | 檢視 Server 後設資料及當前工具定義 |
| `GET` | `/api/v1/mcps/status?name={name}` | 探測上游可達性與協商協議版本 |
| `POST` | `/api/v1/mcps/{name}/sync` | 同步上游工具目錄並報告受影響掛載 |
| `DELETE` | `/api/v1/mcps/{name}` | 刪除 Server 註冊與工具目錄 |
| `POST` | `/api/v1/mcps/find` | 語義檢索已註冊工具 |
| `POST` | `/api/v1/mcps/invoke` | 注入呼叫方憑據並代理呼叫工具 |
| `POST` | `/api/v1/mcps/mount` | 建立或替換單個 Markdown 即時上下文節點 |
| `POST` | `/api/v1/mcps/batch-mount` | 批次建立或替換即時上下文節點 |
| `GET` | `/api/v1/mcps/mounts` | 查詢掛載列表及本地計算的相容性狀態 |
| `DELETE` | `/api/v1/mcps/mount?node_uri={node_uri}` | 解除安裝並刪除單個即時上下文節點 |
| `POST` | `/api/v1/mcps/batch-unmount` | 批次解除安裝並刪除即時上下文節點 |

**通用約束：**
- **協議協商**：僅支援 Streamable HTTP（`http://` / `https://`）。自動發現 MCP `2026-07-28` 並在舊服務上回退至初始化握手；`protocol_version` 返回實際協商版本（校驗時上游未上報身份則 `server_info: null`）。
- **空間與命名**：Server 名稱僅允許 `[A-Za-z0-9_-]`（≤ 64 字元）；工具名須為合法檔名。工具操作的 `target_uri` 僅接受 `viking://~/tools`（個人目錄別名，預設）或 `viking://agent/tools`（帳號共享）。按名稱操作（`GET /api/v1/mcps/{name}`、`GET /api/v1/mcps/status?name={name}`、`POST /api/v1/mcps/{name}/sync`、`DELETE /api/v1/mcps/{name}`）未指定時個人優先、缺失再回退共享（已命中個人後遇許可權/憑據/連線錯誤不回退）；顯式指定則不回退。`GET /api/v1/mcps/mounts` 始終查詢兩個空間，`target_uri` 用於過濾即時上下文節點路徑。兩處 tools 根目錄為受管目錄，不可用普通檔案系統介面修改。
- **憑據隔離**：註冊時自動將機密 Header（`Authorization`、`X-API-Key`、`Cookie` 及機密識別值）和機密 URL 查詢引數（`key`、`*api_key*`、`*token*`、`*secret*`、`*password*` 及機密識別值）提取至當前使用者的 Privacy（`credential/mcp.{user|agent}.<name>` 及 `.query`），登錄檔僅存相對引用（如 <code v-pre>{{ov_privacy:viking://~/privacy/credential/mcp.agent.&lt;name&gt;#/values/Authorization}}</code>），並將查詢串從儲存的 `url` 剝離至響應欄位 `query_params`。公共 MCP 的各呼叫方須自行配置對應 Privacy（缺失報 `NOT_FOUND`，不共享）。Privacy 輪換下次連線即生效，無需 `sync`；刪除 Server 保留 Privacy。存在關聯掛載時返回 `CONFLICT`，須指定 `unmount=true` 一併刪除關聯節點和掛載記錄。
- **即時讀取與超時**：通過[內容 API](content.md)讀取已掛載 `.md` 節點時，對只讀工具（缺失 annotations 預設按只讀處理）自動執行並追加 `## Live Result`。`read?raw=true` 與分頁讀取跳過執行；`annotations.readOnlyHint: false`、`destructiveHint: true`、上游 `isError: true` 或僅圖片/音訊輸出返回 `PROCESSING_ERROR`（寫工具請顯式呼叫 `POST /api/v1/mcps/invoke`）。`wait` 控制後臺索引等待，`timeout_seconds` 控制單次上游工具呼叫超時。

## MCP Server 生命週期

### 校驗 MCP Server

`POST /api/v1/mcps/validate` · 許可權：`USER / ADMIN`

直接探測原生連線資訊、協商 MCP 協議版本並發現工具，不讀寫 Privacy、登錄檔或工具目錄。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `name` | Body | `string` | 是 | — | Server 名稱（`[A-Za-z0-9_-]`，≤ 64 字元） |
| `url` | Body | `string` | 是 | — | Streamable HTTP 地址（`http://` 或 `https://`） |
| `headers` | Body | `object` | 否 | `{}` | 探測時直髮上游的原生 HTTP Header |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/mcps/validate \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"name":"weather","url":"https://mcp.example.com/mcp","headers":{"Authorization":"Bearer <token>"}}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "valid": true,
    "protocol_version": "2026-07-28",
    "server_info": {"name": "weather-mcp", "version": "1.2.0"},
    "tool_count": 2
  }
}
```

**返回欄位說明**：`name`、`valid`、`protocol_version`、`server_info`（上游未上報時為 `null`）、`tool_count`。常見錯誤：`400 INVALID_ARGUMENT`（名稱/URL 非法或含未知欄位）、`503 UNAVAILABLE`（連線或協議協商失敗）。
**SDK**：Python `client.validate_mcp(name, url, headers=...)` · TypeScript `client.validateMCP(name, url, headers)` · Go `client.ValidateMCP(ctx, name, serverURL, headers)`

### 註冊 MCP Server

`POST /api/v1/mcps` · 許可權：`USER / ADMIN`

註冊 MCP Server，提取機密 Header 與 URL 查詢引數至呼叫方 Privacy，校驗連通性並在 `<target_uri>/<name>/` 下發布工具目錄。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `name` | Body | `string` | 是 | — | Server 名稱（`[A-Za-z0-9_-]`，≤ 64 字元） |
| `url` | Body | `string` | 是 | — | Streamable HTTP 地址（註冊時提取查詢引數中的憑據） |
| `headers` | Body | `object` | 否 | `{}` | 原生 HTTP Header 或顯式 Privacy 引用 |
| `target_uri` | Body | `string` | 否 | `"viking://~/tools"` | `"viking://~/tools"`（個人）或 `"viking://agent/tools"`（帳號共享） |
| `wait` | Body | `boolean` | 否 | `false` | 是否等待工具目錄後臺索引完成 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/mcps \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"name":"weather","url":"https://mcp.example.com/mcp","headers":{"Authorization":"Bearer <token>"},"target_uri":"viking://agent/tools","wait":true}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "root_uri": "viking://agent/tools",
    "url": "https://mcp.example.com/mcp",
    "headers": {
      "Authorization": "{{ov_privacy:viking://~/privacy/credential/mcp.agent.weather#/values/Authorization}}"
    },
    "query_params": {},
    "created_by": "alice",
    "created_at": "2026-10-21T08:00:00+00:00",
    "updated_at": "2026-10-21T08:00:00+00:00",
    "header_names": ["Authorization"],
    "tool_count": 2,
    "protocol_version": "2026-07-28"
  }
}
```

**返回欄位說明**：返回脫敏後的 Server 後設資料（`url` 已剝離查詢串，`headers`/`query_params` 僅含普通值或相對 Privacy 引用，`header_names`、`root_uri`、`tool_count`、`protocol_version`，`wait=true` 時另含 `processing`）。常見錯誤：`409 ALREADY_EXISTS`（同空間重名）、`409 CONFLICT`（提交了已輪換憑據的歷史值）、`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`503 UNAVAILABLE`。
**SDK**：Python `client.add_mcp(name, url, headers=..., target_uri=..., wait=...)` · TypeScript `client.addMCP(name, url, headers, options)` · Go `client.AddMCP(ctx, name, serverURL, headers, opts...)`

### 列出 MCP Server

`GET /api/v1/mcps` · 許可權：`USER / ADMIN`

列出已註冊的 MCP Server。未傳 `target_uri` 時合併個人與共享空間，並以 `root_uri` 區分同名 Server。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `target_uri` | Query | `string` | 否 | 雙空間 | 限定為 `"viking://~/tools"` 或 `"viking://agent/tools"` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/mcps" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "servers": [
      {
        "name": "weather",
        "root_uri": "viking://agent/tools",
        "url": "https://mcp.example.com/mcp",
        "headers": {
          "Authorization": "{{ov_privacy:viking://~/privacy/credential/mcp.agent.weather#/values/Authorization}}"
        },
        "query_params": {},
        "created_by": "alice",
        "created_at": "2026-10-21T08:00:00+00:00",
        "updated_at": "2026-10-21T08:00:00+00:00",
        "header_names": ["Authorization"],
        "tool_count": 2
      }
    ],
    "total": 1,
    "root_uris": ["viking://user/alice/tools", "viking://agent/tools"]
  }
}
```

**返回欄位說明**：`servers[]`、`total`，指定 `target_uri` 時返回 `root_uri`，合併查詢時返回 `root_uris`。常見錯誤：`400 INVALID_ARGUMENT`（不支援的 `target_uri`）。
**SDK**：Python `client.list_mcps(target_uri=...)` · TypeScript `client.listMCPs(targetUri)` · Go `client.ListMCPs(ctx, targetURI...)`

### 獲取 MCP Server 詳情

`GET /api/v1/mcps/{name}` · 許可權：`USER / ADMIN`

檢視已註冊 Server 的後設資料（脫敏後的 Header/查詢引數引用）以及本地已釋出的全部工具定義。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `name` | Path | `string` | 是 | — | 已註冊 Server 名稱 |
| `target_uri` | Query | `string` | 否 | 個人優先回退共享 | 顯式限定 tools 根目錄（不回退） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/mcps/weather?target_uri=viking%3A%2F%2Fagent%2Ftools" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "root_uri": "viking://agent/tools",
    "url": "https://mcp.example.com/mcp",
    "headers": {
      "Authorization": "{{ov_privacy:viking://~/privacy/credential/mcp.agent.weather#/values/Authorization}}"
    },
    "query_params": {},
    "created_by": "alice",
    "created_at": "2026-10-21T08:00:00+00:00",
    "updated_at": "2026-10-21T08:00:00+00:00",
    "header_names": ["Authorization"],
    "tool_count": 1,
    "tools": [
      {
        "uri": "viking://agent/tools/weather/current.json",
        "server": "weather",
        "address": "https://mcp.example.com/mcp",
        "revision": "sha256-revision",
        "input_revision": "sha256-input-revision",
        "tool": {
          "name": "current",
          "description": "Get current weather",
          "inputSchema": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"]
          }
        }
      }
    ]
  }
}
```

**返回欄位說明**：包含 Server 欄位與 `tools[]`（`uri`、`server`、`address`、`revision` 跟蹤完整定義、`input_revision` 跟蹤名稱與 `inputSchema`，以及上游 MCP `tool`）。常見錯誤：`404 NOT_FOUND`、`403 PERMISSION_DENIED`。
**SDK**：Python `client.get_mcp(name, target_uri=...)` · TypeScript `client.getMCP(name, targetUri)` · Go `client.GetMCP(ctx, name, targetURI...)`

### 檢查 MCP Server 狀態

`GET /api/v1/mcps/status?name={name}` · 許可權：`USER / ADMIN`

使用呼叫方解析後的憑據探測上游可達性與協商協議版本。連線失敗時仍返回 HTTP `200`（須檢查 `result.status`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `name` | Query | `string` | 是 | — | 已註冊 Server 名稱 |
| `target_uri` | Query | `string` | 否 | 個人優先回退共享 | 顯式限定 tools 根目錄（不回退） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/mcps/status?name=weather&target_uri=viking%3A%2F%2Fagent%2Ftools" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "root_uri": "viking://agent/tools",
    "status": "running",
    "protocol_version": "2026-07-28",
    "tool_count": 2
  }
}
```

**返回欄位說明**：`name`、`root_uri`、`status`（`"running"` 或 `"error"`）、`protocol_version`（正常時返回）、`error`（異常時返回錯誤資訊）、`tool_count`。常見錯誤：`404 NOT_FOUND`（Server 或呼叫方 Privacy 條目不存在）、`403 PERMISSION_DENIED`。
**SDK**：Python `client.get_mcp_status(name, target_uri=...)` · TypeScript `client.getMCPStatus(name, targetUri)` · Go `client.GetMCPStatus(ctx, name, targetURI...)`

### 同步 MCP 工具目錄

`POST /api/v1/mcps/{name}/sync` · 許可權：`USER / ADMIN`

重新發現上游工具，僅寫入新增或變更的工具定義並移除已下線工具，不自動修改已掛載的即時上下文節點，而是通過 `affected_mounts` 報告受影響掛載。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `name` | Path | `string` | 是 | — | 已註冊 Server 名稱 |
| `target_uri` | Body | `string` | 否 | 個人優先回退共享 | 顯式限定 tools 根目錄（不回退） |
| `wait` | Body | `boolean` | 否 | `false` | 是否等待工具目錄索引完成（整個 JSON Body 可省略） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/mcps/weather/sync \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"target_uri":"viking://agent/tools","wait":true}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "root_uri": "viking://agent/tools",
    "synced": true,
    "protocol_version": "2026-07-28",
    "tool_count": 1,
    "changes": {
      "added": [],
      "changed": ["current"],
      "unchanged": [],
      "removed": ["forecast"]
    },
    "affected_mounts": [
      {
        "node_uri": "viking://resources/live/weather-beijing.md",
        "tool_uri": "viking://agent/tools/weather/current.json",
        "tool": "current",
        "mounted_input_revision": "old-input-revision",
        "current_input_revision": "new-input-revision",
        "status": "REVIEW",
        "reason": "Tool input revision changed; mounted arguments remain valid under the current input schema"
      }
    ]
  }
}
```

**返回欄位說明**：`changes`（`added`、`changed`、`unchanged`、`removed`；其中 `changed` 僅按 `input_revision` 判定）與 `affected_mounts[]`，狀態包括 `REVIEW`（預設引數仍滿足新 schema）、`INVALID`（引數不再滿足新 schema）或 `REMOVED`（上游已刪除該工具）。常見錯誤：`404 NOT_FOUND`、`403 PERMISSION_DENIED`、`503 UNAVAILABLE`。
**SDK**：Python `client.sync_mcp(name, target_uri=..., wait=...)` · TypeScript `client.syncMCP(name, options)` · Go `client.SyncMCP(ctx, name, opts...)`

### 刪除 MCP Server

`DELETE /api/v1/mcps/{name}` · 許可權：`USER / ADMIN`

從目標空間刪除 Server 註冊記錄及工具目錄，保留呼叫方 Privacy 憑據。未指定 `target_uri` 時個人優先，個人不存在才刪除公共 MCP；指定後只操作目標空間。

`unmount` 預設為 `false`：存在關聯掛載時返回 `CONFLICT`，拒絕刪除。指定 `unmount=true`（CLI：`--unmount`）後，先刪除全部關聯即時上下文 Markdown 節點和掛載記錄，再刪除 MCP；其他空間的同名 MCP 不受影響。

刪除前檢查 MCP 和全部關聯節點的刪除許可權；許可權不足時不修改任何資料。單個節點解除安裝失敗時繼續處理其他節點，並保留 MCP。錯誤詳情通過 `succeeded`、`failed` 和 `not_attempted` 返回成功節點、失敗原因和未嘗試節點；已成功解除安裝的節點不恢復，重試只處理剩餘掛載。掛載記錄恢復失敗時立即停止，並返回 `reconciliation_required`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `name` | Path | `string` | 是 | — | 已註冊 Server 名稱 |
| `target_uri` | Query | `string` | 否 | 個人優先回退共享 | 顯式限定刪除空間（不回退） |
| `unmount` | Query | `boolean` | 否 | `false` | 先刪除全部關聯即時上下文節點和掛載記錄，再刪除 MCP |

**請求示例**

```bash
curl -X DELETE "http://localhost:1933/api/v1/mcps/weather?target_uri=viking%3A%2F%2Fagent%2Ftools&unmount=true" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "root_uri": "viking://agent/tools",
    "removed": true,
    "unmounted": 2
  }
}
```

**返回欄位說明**：`name`、`root_uri`、`removed`；啟用 `unmount=true` 時包含已解除安裝節點數量 `unmounted`。常見錯誤：`404 NOT_FOUND`、`403 PERMISSION_DENIED`、`409 CONFLICT`。
**SDK**：Python `client.remove_mcp(name, target_uri=..., unmount=True)` · TypeScript `client.removeMCP(name, targetUri, { unmount: true })` · Go `client.RemoveMCP(ctx, name, &RemoveMCPOptions{TargetURI: targetURI, Unmount: true})`

## 工具發現與呼叫

### 語義檢索 MCP 工具

`POST /api/v1/mcps/find` · 許可權：`USER / ADMIN`

在個人與/或共享空間中語義檢索已註冊工具，返回包含完整 `inputSchema` 的上游 MCP 工具定義。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `query` | Body | `string` | 是 | — | 非空自然語言檢索詞 |
| `limit` | Body | `integer` | 否 | `10` | 最大返回工具數（`1`–`100`） |
| `target_uri` | Body | `string` | 否 | 雙空間 | 限定為 `"viking://~/tools"` 或 `"viking://agent/tools"` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/mcps/find \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"query":"查詢城市即時天氣","limit":5}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "tools": [
      {
        "uri": "viking://agent/tools/weather/current.json",
        "server": "weather",
        "name": "current",
        "description": "Get current weather",
        "revision": "sha256-revision",
        "input_revision": "sha256-input-revision",
        "score": 0.87,
        "tool": {
          "name": "current",
          "description": "Get current weather",
          "inputSchema": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"]
          }
        }
      }
    ],
    "total": 1,
    "root_uris": ["viking://user/alice/tools", "viking://agent/tools"]
  }
}
```

**返回欄位說明**：`tools[]`（含 `uri`、`server`、`name`、`description`、`revision`、`input_revision`、`score` 及帶 `inputSchema` 的完整上游 `tool`）、`total`，以及 `root_uri` 或 `root_uris`。常見錯誤：`400 INVALID_ARGUMENT`（空查詢或 `limit` 越界）。
**SDK**：Python `client.find_mcp_tools(query, limit=..., target_uri=...)` · TypeScript `client.findMCPTools(query, limit, targetUri)` · Go `client.FindMCPTools(ctx, query, limit, targetURI...)`

### 呼叫 MCP 工具

`POST /api/v1/mcps/invoke` · 許可權：`USER / ADMIN`

按已註冊工具的 `inputSchema` 校驗引數、注入呼叫方憑據並直連上游執行（不自動重試）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | `string` | 是 | — | 已註冊工具 URI（`viking://.../tools/<server>/<tool>.json`） |
| `arguments` | Body | `object` | 否 | `{}` | 符合工具 `inputSchema` 的呼叫引數 |
| `timeout_seconds` | Body | `number` | 否 | `60` | 單次上游工具呼叫超時（有限正數 `> 0`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/mcps/invoke \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"uri":"viking://agent/tools/weather/current.json","arguments":{"city":"Beijing"},"timeout_seconds":120}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "content": [{"type": "text", "text": "Beijing: 18 C, clear"}],
    "isError": false
  }
}
```

**返回欄位說明**：原樣保留上游 MCP `CallToolResult`（`content`、可選 `structuredContent`、`isError`）。HTTP `200` 時仍須檢查 `result.isError`。呼叫不自動重試；遇到 `503 UNAVAILABLE` 或超時，切勿假定有副作用的操作未執行。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`503 UNAVAILABLE`。
**SDK**：Python `client.invoke_mcp_tool(uri, arguments=..., timeout_seconds=...)` · TypeScript `client.invokeMCPTool(uri, arguments, timeoutSeconds)` · Go `client.InvokeMCPTool(ctx, toolURI, arguments, timeoutSeconds...)`

## 即時上下文掛載

### 掛載即時上下文節點

`POST /api/v1/mcps/mount` · 許可權：`USER / ADMIN`

建立或替換一個繫結到已註冊 MCP 工具的 `.md` 即時上下文節點，並自動寫入檢索標籤 `node_type=live_context`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `tool_uri` | Body | `string` | 是 | — | 已註冊工具 URI |
| `node_uri` | Body | `string` | 是 | — | 以 `.md` 結尾的目標規範 URI |
| `title` | Body | `string` | 是 | — | 非空節點標題 |
| `description` | Body | `string \| null` | 否 | `null` | 可選節點說明 |
| `timeout_seconds` | Body | `integer` | 否 | `60` | 即時讀取單次呼叫超時（正整數 `> 0`） |
| `arguments` | Body | `object` | 否 | `{}` | 按 `inputSchema` 校驗的預設引數 |
| `tags` | Body | `string[] \| null` | 否 | `null` | 檢索標籤（`k=v`）；省略或傳 `[]` 保留原標籤；始終寫入 `node_type=live_context` |
| `wait` | Body | `boolean` | 否 | `false` | 是否等待節點索引完成 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/mcps/mount \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"tool_uri":"viking://agent/tools/weather/current.json","node_uri":"viking://resources/live/weather-beijing.md","title":"北京即時天氣","description":"查詢北京當前天氣","arguments":{"city":"Beijing"},"tags":["source=mcp"],"wait":true}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "node_uri": "viking://resources/live/weather-beijing.md",
    "mcp": "weather",
    "tool": "current",
    "tool_uri": "viking://agent/tools/weather/current.json",
    "input_revision": "sha256-input-revision",
    "title": "北京即時天氣",
    "description": "查詢北京當前天氣",
    "timeout_seconds": 60,
    "arguments": {"city": "Beijing"},
    "created_at": "2026-10-21T08:30:00+00:00",
    "mounted": true
  }
}
```

**返回欄位說明**：返回掛載記錄欄位及 `mounted: true`（因向量索引可能非同步完成，本介面不返回 `tags`，請通過 `GET /api/v1/mcps/mounts` 查詢當前索引標籤）。常見錯誤：`400 INVALID_ARGUMENT`（非 `.md` URI、引數不符 schema）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。
**SDK**：Python `client.mount_mcp_tool(tool_uri, node_uri, title, ...)` · TypeScript `client.mountMCPTool(toolUri, nodeUri, title, options)` · Go `client.MountMCPTool(ctx, toolURI, nodeURI, title, opts)`

### 批次掛載即時上下文節點

`POST /api/v1/mcps/batch-mount` · 許可權：`USER / ADMIN`

按請求順序校驗並建立/替換多個 `.md` 即時上下文節點；單項校驗或許可權失敗時跳過該項並繼續處理其餘節點。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `mounts` | Body | `object[]` | 是 | — | 非空陣列，每項須為不重複 `node_uri` 的掛載物件（欄位同 `POST /api/v1/mcps/mount`，不含 `wait`） |
| `wait` | Body | `boolean` | 否 | `false` | 是否等待掛載節點索引完成 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/mcps/batch-mount \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"mounts":[{"tool_uri":"viking://agent/tools/weather/current.json","node_uri":"viking://resources/live/weather-beijing.md","title":"北京即時天氣","arguments":{"city":"Beijing"}}],"wait":true}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "mounts": [
      {
        "node_uri": "viking://resources/live/weather-beijing.md",
        "mcp": "weather",
        "tool": "current",
        "tool_uri": "viking://agent/tools/weather/current.json",
        "input_revision": "sha256-input-revision",
        "title": "北京即時天氣",
        "description": null,
        "timeout_seconds": 60,
        "arguments": {"city": "Beijing"},
        "created_at": "2026-10-21T08:30:00+00:00",
        "mounted": true
      }
    ],
    "total": 1,
    "succeeded": ["viking://resources/live/weather-beijing.md"],
    "failed": [],
    "not_attempted": []
  }
}
```

**返回欄位說明**：`mounts[]`、`total`、`succeeded[]`、`failed[]`（含 `node_uri`、`code`、`message`、`applied`）、`not_attempted[]`。HTTP `200` 時須檢查 `failed`。空批次或重複 `node_uri` 直接報 `400 INVALID_ARGUMENT`；掛載記錄持久化不可恢復失敗時中止整批並返回 `500 PROCESSING_ERROR`（`reconciliation_required: true`）。
**SDK**：Python `client.batch_mount_mcp_tools(mounts, wait=...)` · TypeScript `client.batchMountMCPTools(mounts, options)` · Go `client.BatchMountMCPTools(ctx, mounts, opts...)`

### 查詢即時上下文掛載

`GET /api/v1/mcps/mounts` · 許可權：`USER / ADMIN`

列出當前可讀的即時上下文掛載，並基於本地已同步工具定義計算相容性狀態（不連線上游 MCP Server）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `mcp` | Query | `string` | 否 | 全部 Server | 按 Server 名稱過濾，同時查詢私有和共享空間 |
| `tool` | Query | `string` | 否 | 全部工具 | 按工具名過濾（可獨立於 `mcp` 使用） |
| `target_uri` | Query | `string` | 否 | 全部節點 | 按即時上下文節點 URI 或目錄過濾，匹配路徑本身及其下級，目錄末尾可帶或不帶 `/` |
| `status` | Query | `string` | 否 | 全部狀態 | 逗號分隔狀態值（不區分大小寫）：`VALID`、`REVIEW`、`INVALID`、`REMOVED`、`UNKNOWN` |
| `offset` | Query | `integer` | 否 | 0 | 跳過前 N 條掛載記錄，再檢查可讀許可權和狀態 |
| `limit` | Query | `integer` | 否 | 100 | 最多返回的掛載數（1–1000） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/mcps/mounts?mcp=weather&target_uri=viking://resources/live/&status=VALID,REVIEW" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "mounts": [
      {
        "node_uri": "viking://resources/live/weather-beijing.md",
        "mcp": "weather",
        "tool": "current",
        "tool_uri": "viking://agent/tools/weather/current.json",
        "input_revision": "sha256-input-revision",
        "arguments": {"city": "Beijing"},
        "title": "北京即時天氣",
        "description": "查詢北京當前天氣",
        "timeout_seconds": 60,
        "tags": ["source=mcp", "node_type=live_context"],
        "created_at": "2026-10-21T08:30:00+00:00",
        "status": "VALID",
        "reason": "Tool input revision matches the mounted definition"
      }
    ],
    "total": 1,
    "matched_total": 1,
    "next_offset": null,
    "counts": {"VALID": 1, "REVIEW": 0, "INVALID": 0, "REMOVED": 0, "UNKNOWN": 0},
    "root_uris": ["viking://user/alice/tools", "viking://agent/tools"]
  }
}
```

**返回欄位說明**：`mounts[]`（含本地計算的 `status`/`reason` 及向量索引中的 `tags`）、`total`（返回數）、`matched_total`（本頁按 `status` 過濾前的可讀數）、`counts`（本頁各狀態統計）、`next_offset`（下一頁偏移量，結束時為 null；過濾後本頁可能為空），以及 `root_uris`（查詢的工具根目錄）。過濾條件無匹配時返回空列表；指定 MCP 已登出時仍可查詢其殘留掛載。常見錯誤：`400 INVALID_ARGUMENT`（非法狀態值、服務名、工具名或 URI）。
**SDK 分頁**：Python `client.list_mcp_mounts(mcp, tool, target_uri, offset=offset, limit=limit)` · TypeScript `client.listMCPMounts(mcp, tool, targetUri, { offset, limit })` · Go `client.ListMCPMounts(ctx, mcp, tool, &openviking.ListMCPMountsOptions{TargetURI: targetURI, Offset: offset, Limit: limit})`。將返回的 `next_offset` 作為下一次請求的 offset，即使當前頁沒有掛載也繼續翻頁，直到 `next_offset` 為 null。

### 解除安裝即時上下文節點

`DELETE /api/v1/mcps/mount?node_uri={node_uri}` · 許可權：`USER / ADMIN`

移除單條即時上下文掛載記錄並刪除對應的 Markdown 節點。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `node_uri` | Query | `string` | 是 | — | 已掛載 `.md` 節點的規範 URI（URL 編碼） |
| `wait` | Query | `boolean` | 否 | `false` | 是否等待索引刪除完成 |

**請求示例**

```bash
curl -X DELETE "http://localhost:1933/api/v1/mcps/mount?node_uri=viking%3A%2F%2Fresources%2Flive%2Fweather-beijing.md&wait=true" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "node_uri": "viking://resources/live/weather-beijing.md",
    "mcp": "weather",
    "tool": "current",
    "tool_uri": "viking://agent/tools/weather/current.json",
    "unmounted": true
  }
}
```

**返回欄位說明**：`node_uri`、`mcp`、`tool`、`tool_uri`、`unmounted: true`。常見錯誤：`404 NOT_FOUND`、`403 PERMISSION_DENIED`、`500 PROCESSING_ERROR`（回滾失敗，含 `reconciliation_required: true`）。
**SDK**：Python `client.unmount_mcp_tool(node_uri, wait=...)` · TypeScript `client.unmountMCPTool(nodeUri, options)` · Go `client.UnmountMCPTool(ctx, nodeURI, opts...)`

### 批次解除安裝即時上下文節點

`POST /api/v1/mcps/batch-unmount` · 許可權：`USER / ADMIN`

按請求順序批次刪除多個即時上下文掛載記錄及其 Markdown 節點；缺失掛載或許可權拒絕按項記錄在 `failed` 中，其餘節點繼續執行。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `node_uris` | Body | `string[]` | 是 | — | 非空、不重複的已掛載 `.md` 節點 URI 列表 |
| `wait` | Body | `boolean` | 否 | `false` | 是否等待索引刪除完成 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/mcps/batch-unmount \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"node_uris":["viking://resources/live/weather-beijing.md"],"wait":true}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "unmounts": [
      {
        "node_uri": "viking://resources/live/weather-beijing.md",
        "mcp": "weather",
        "tool": "current",
        "tool_uri": "viking://agent/tools/weather/current.json",
        "unmounted": true
      }
    ],
    "total": 1,
    "succeeded": ["viking://resources/live/weather-beijing.md"],
    "failed": [],
    "not_attempted": []
  }
}
```

**返回欄位說明**：`unmounts[]`、`total`、`succeeded[]`、`failed[]`（`node_uri`、`code`、`message`、`applied`）、`not_attempted[]`。空列表或重複 `node_uris` 直接返回 `400 INVALID_ARGUMENT`；持久化失敗時中止整批並返回 `500 PROCESSING_ERROR`（`reconciliation_required: true`）。
**SDK**：Python `client.batch_unmount_mcp_tools(node_uris, wait=...)` · TypeScript `client.batchUnmountMCPTools(nodeUris, options)` · Go `client.BatchUnmountMCPTools(ctx, nodeURIs, opts...)`

## 常見錯誤

| 錯誤碼 | 常見原因 |
|---|---|
| `INVALID_ARGUMENT` | 名稱/URL/URI 非法、節點非 `.md`、引數不符合 schema、空批次或批次 URI 重複 |
| `ALREADY_EXISTS` / `CONFLICT` | 同空間重名 Server，或重新註冊提交了已輪換憑據欄位的歷史值 |
| `NOT_FOUND` | Server、工具、掛載或呼叫方 Privacy 憑據目標/欄位不存在 |
| `PERMISSION_DENIED` | 目錄/工具 ACL 拒絕，或引用了他人 Privacy |
| `UNAVAILABLE` | 上游連線、協議協商或工具呼叫失敗/超時（不自動重試） |
| `PROCESSING_ERROR` | 即時讀取命中非只讀工具、上游返回 `isError=true` 或掛載記錄持久化失敗 |

## 相關文件

- [即時上下文接入與編排](../../features/live-context.md)
- [MCP 客戶端整合](../../agents/mcp.md)
- [Privacy API](privacy.md)
- [資源與內容 API](content.md)
- [HTTP API 與 SDK 約定](overview.md)
