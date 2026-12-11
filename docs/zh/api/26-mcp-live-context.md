# MCP 與即時上下文 API

本模組用於註冊 Streamable HTTP MCP Server、同步和檢索工具目錄、通過 OpenViking 呼叫工具，以及把工具掛載為即時上下文節點。只讀掛載工具可通過 `read` 透明執行；顯式宣告為非只讀或破壞性的工具必須顯式呼叫。所有 REST 路徑都以 `/api/v1/mcps` 開頭，並使用[通用響應信封](01-overview.md#響應格式)。

> **適用範圍**
>
> 本文只描述 **OpenViking-registered MCP Servers**：在 OpenViking 註冊、用於工具發現、代理呼叫
> 和即時上下文掛載的 MCP 服務。本文不描述 OpenViking 對外提供給 MCP Client 的
> **OpenViking MCP Interface**，也不描述通過 `bot.tools.mcp_servers` 直接配置的
> **VikingBot-connected MCP Servers**。

## 使用前提與約束

- MCP Server 只支援 Streamable HTTP，地址支援 HTTP 和 HTTPS。
- 代理自動發現 MCP `2026-07-28` 支援，連線舊服務時回退到初始化握手。已有註冊配置無需修改。`protocol_version` 返回實際協商的協議版本；服務未提供身份時，校驗結果中的 `server_info` 為 `null`。
- Server 名稱只能包含字母、數字、`_` 和 `-`，最長 64 個字元。工具名必須能作為 OpenViking 檔名使用。
- 註冊時提交的機密 HTTP Header 和 URL 查詢引數值儲存至當前使用者 Privacy，登錄檔和 API 中只包含普通值和相對 Privacy 引用，不包含機密明文。
- 工具目錄可以位於使用者空間 `viking://~/tools/<server>/<tool>.json`，也可以位於帳號共享空間 `viking://agent/tools/<server>/<tool>.json`。呼叫和掛載引數會按工具的 `inputSchema` 校驗。
- `target_uri` 只接受 `viking://~/tools` 或 `viking://agent/tools`。註冊未指定時使用使用者空間；`show`、`status`、`sync`、`remove` 和指定 `mcp` 的 `mounts` 未指定時先找個人 MCP，個人不存在才找公共 MCP，同名時操作個人 MCP。顯式指定後只操作目標空間，未找到時不回退。列出和檢索未指定時合併兩個空間，同名 Server 均保留。
- 按名稱操作的響應通過 `root_uri` 標識實際命中的空間。已找到個人 MCP 後，許可權不足、憑證缺失或連線失敗不會回退到公共 MCP。
- 兩個 tools 目錄都是受管目錄，不能通過普通 `mkdir`、`rm`、`cp` 或 `mv` 修改，應使用 MCP 管理介面。
- 即時上下文節點 URI 必須是當前帳號可訪問的 Viking URI，並以 `.md` 結尾。
- `wait` 只控制目錄或節點寫入是否等待後臺處理完成，不是 MCP 工具呼叫超時。`timeout_seconds` 是每次即時工具呼叫的超時時間。

## 端點總覽

| 方法 | 路徑 | 用途 |
|------|------|------|
| POST | `/api/v1/mcps/validate` | 校驗連線並發現工具，不儲存配置 |
| POST | `/api/v1/mcps` | 註冊 Server 併發布工具目錄 |
| GET | `/api/v1/mcps` | 列出已註冊 Server |
| GET | `/api/v1/mcps/{name}` | 檢視 Server 和當前工具定義 |
| GET | `/api/v1/mcps/status` | 檢查 Server 是否可訪問 |
| POST | `/api/v1/mcps/{name}/sync` | 同步工具目錄並報告受影響掛載 |
| DELETE | `/api/v1/mcps/{name}` | 刪除 Server 和工具目錄 |
| POST | `/api/v1/mcps/find` | 語義檢索工具 |
| POST | `/api/v1/mcps/invoke` | 呼叫工具 |
| POST | `/api/v1/mcps/mount` | 建立或替換一個即時上下文節點 |
| POST | `/api/v1/mcps/batch-mount` | 批次建立或替換即時上下文節點 |
| DELETE | `/api/v1/mcps/mount` | 刪除一個掛載及其節點 |
| POST | `/api/v1/mcps/batch-unmount` | 批次刪除掛載及其節點 |
| GET | `/api/v1/mcps/mounts` | 查詢 Server 或工具的掛載 |

## MCP Server 生命週期

### 校驗和註冊

`POST /api/v1/mcps/validate` 僅接收原生連線資訊 `name`、`url`、`headers`，連線 Server、協商 MCP 版本並列出工具，不讀取或寫入 Privacy，也不寫入登錄檔或工具目錄。下表為 `POST /api/v1/mcps` 的註冊引數；註冊時解析或提取 Privacy 憑證，檢查連線併發布工具定義。預設釋出到 `viking://~/tools/<name>/`；通過 `target_uri` 可以選擇 `viking://agent/tools/<name>/`。同一空間內的同名 Server 已存在時註冊失敗。

**請求體**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `name` | string | 是 | - | Server 名稱 |
| `url` | string | 是 | - | Streamable HTTP 地址；可包含查詢引數，註冊時自動提取其中的憑證 |
| `headers` | object | 否 | `{}` | 原生 Header；自動將含機密資訊的 Header 值提取到當前使用者 Privacy |
| `target_uri` | string | 否 | `viking://~/tools` | 使用者或共享 tools 根目錄 |
| `wait` | boolean | 否 | `false` | 僅註冊介面使用；是否等待工具目錄處理完成 |

未知欄位會返回 `INVALID_ARGUMENT`。憑證應從環境變數或金鑰系統注入請求，不要寫入資原始檔或提交到程式碼倉庫。

### 自動提取憑證與公共 MCP

`ov mcps add` 沿用原生 `mcpServers` 配置，不需要額外憑證引數。認證 Header（如 `Authorization`、`X-API-Key`、`Cookie`）以及 Skills 同款規則識別出機密資訊的 Header，自動將完整值儲存至當前使用者的 Privacy。`Accept`、地域等普通 Header 保留在登錄檔中。

個人 MCP 預設位於 `viking://~/tools`，憑證目標為 `credential/mcp.user.<name>`。公共 MCP 釋出到 `viking://agent/tools`，憑證目標為每個使用者自己的 `credential/mcp.agent.<name>`。兩者的 Privacy 欄位名都是 Header 名；登錄檔僅儲存機密 Header 的相對引用，連線時使用呼叫者當前生效的 Privacy 版本。

例如，Alice 使用自己的 token 註冊公共 MCP：

```bash
ov mcps add -p viking://agent/tools --wait "{
  \"mcpServers\": {
    \"weather\": {
      \"url\": \"https://mcp.example.com/mcp\",
      \"headers\": {
        \"Authorization\": \"Bearer $WEATHER_MCP_TOKEN\",
        \"Accept\": \"application/json\"
      }
    }
  }
}"
```

Bob 使用此公共 MCP 前，只需以自己的身份配置對應憑證，無需重複註冊：

```bash
ov privacy upsert credential mcp.agent.weather \
  --field "Authorization=Bearer $WEATHER_MCP_TOKEN"
```

缺失目標或欄位時返回 `NOT_FOUND`，不會回退使用 Alice 的憑證。本版本不支援共享使用者憑證；公共工具的呼叫仍遵循工具 ACL。無認證 MCP 無需配置 Privacy。`sync` 和 `remove` 根據目錄 ACL 校驗寫許可權。

自動提取沿用 Skills 的 Privacy 寫入流程：保留已有其他欄位，相同值不產生新版本，拒絕用已輪換的歷史值覆蓋當前憑證。`headers` 也可以使用 Skills 同款 <code v-pre>{{ov_privacy:&lt;當前使用者&gt;:viking://~/privacy/&lt;category&gt;/&lt;target&gt;#/values/&lt;field&gt;}}</code> 引用，或在引用前加 `Bearer `；註冊時檢查引用所屬使用者，再轉換為相對引用。公共 MCP 的其他使用者仍需在自己的同名目標和欄位中配置憑證。

所有 Header 統一儲存在 `headers` 中，例如機密值替換為 <code v-pre>{{ov_privacy:viking://~/privacy/credential/mcp.agent.weather#/values/Authorization}}</code>，普通值保持原樣。`mcps show` 返回這些安全的 Header 值和引用，連線時才按呼叫者解析；引用前後的文本會保留。

歷史註冊且使用明文 `headers` 的公共 MCP 若需啟用按呼叫者的 Privacy 憑證隔離，應先移除再重新註冊。

URL 查詢引數也會自動提取憑證：非空的 `key`、名稱包含 `api_key`、`token`、`secret`、`password` 等認證欄位，或值被識別為機密的引數，儲存至 `credential/mcp.user.<name>.query`（個人 MCP）或 `credential/mcp.agent.<name>.query`（公共 MCP），欄位名為查詢引數名。註冊後的 `url` 不含查詢串，引數單獨儲存在 `query_params` 中，機密值使用相對 Privacy 引用，普通值保持原樣；連線時再解析並拼回 URL。`query_params` 是返回欄位，不是註冊請求引數，仍通過 `url` 傳入查詢引數。

例如註冊 URL 為 `https://mcp.example.com/mcp?key=<token>&region=cn` 的公共 MCP 後，其他使用者應在自己的 Privacy 中配置 `ov privacy upsert credential mcp.agent.weather.query --field "key=$WEATHER_MCP_TOKEN"`。查詢引數中的顯式 Privacy 引用同樣按當前使用者檢查和解析，憑證輪換與撤銷規則與 Header 一致。

Python、TypeScript、Go SDK 的 `add` 引數保持原樣，直接傳入 `headers`。CLI `add` 支援 `-p`，也可在 Server 配置中填寫 `target_uri`。`validate` 繼續直接使用原生 URL 和 headers 測試連線，不涉及 Privacy。

**輪換與撤銷**

更新或啟用自己的 Privacy 版本後，下一次連線即使用新值，無需 `mcps sync`。刪除自己的憑證目標或欄位後，後續呼叫失敗；已發出的請求不會被取消。

刪除 MCP 會保留 Privacy 及獨立的即時上下文節點，憑證是否刪除需通過 `ov privacy delete` 顯式管理。

呼叫時使用已註冊工具定義校驗引數，即時讀取也按該定義檢查只讀標記；解析當前呼叫者憑證後直接呼叫上游工具，不額外執行 `list_tools` 預檢。上游 MCP Server 負責最終許可權校驗。工具定義變化時通過 `mcps sync` 更新。

**Python SDK**

```python
import os
from openviking_sdk import SyncHTTPClient

client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")

headers = {"Authorization": f"Bearer {os.environ['WEATHER_MCP_TOKEN']}"}
client.validate_mcp("weather", "https://mcp.example.com/mcp", headers=headers)
result = client.add_mcp(
    "weather",
    "https://mcp.example.com/mcp",
    headers=headers,
    target_uri="viking://agent/tools",
    wait=True,
)
```

**TypeScript SDK**

```typescript
const headers = { Authorization: `Bearer ${process.env.WEATHER_MCP_TOKEN}` };
await client.validateMCP("weather", "https://mcp.example.com/mcp", headers);
const result = await client.addMCP(
  "weather",
  "https://mcp.example.com/mcp",
  headers,
  { wait: true, targetUri: "viking://agent/tools" },
);
```

**Go SDK**

```go
headers := map[string]string{
    "Authorization": "Bearer " + os.Getenv("WEATHER_MCP_TOKEN"),
}
_, err := client.ValidateMCP(ctx, "weather", "https://mcp.example.com/mcp", headers)
if err != nil {
    return err
}
result, err := client.AddMCP(
    ctx,
    "weather",
    "https://mcp.example.com/mcp",
    headers,
    &openviking.WaitOptions{Wait: true, TargetURI: "viking://agent/tools"},
)
```

**HTTP API**

```bash
curl -X POST http://localhost:1933/api/v1/mcps/validate \
  -H "X-API-Key: your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "weather",
    "url": "https://mcp.example.com/mcp",
    "headers": {"Authorization": "Bearer <token>"}
  }'

curl -X POST http://localhost:1933/api/v1/mcps \
  -H "X-API-Key: your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "weather",
    "url": "https://mcp.example.com/mcp",
    "headers": {"Authorization": "Bearer <token>"},
    "target_uri": "viking://agent/tools",
    "wait": true
  }'
```

**CLI**

```bash
ov mcps validate '{"mcpServers":{"weather":{"url":"https://mcp.example.com/mcp","headers":{"Authorization":"Bearer <token>"}}}}'
ov mcps add -p viking://agent/tools --wait '{"mcpServers":{"weather":{"url":"https://mcp.example.com/mcp","headers":{"Authorization":"Bearer <token>"}}}}'
```

**校驗響應**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "root_uri": "viking://agent/tools",
    "valid": true,
    "protocol_version": "2025-03-26",
    "server_info": {"name": "weather-server", "version": "1.0.0"},
    "tool_count": 1
  }
}
```

**註冊響應**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "url": "https://mcp.example.com/mcp",
    "created_at": "2026-10-21T08:00:00+00:00",
    "updated_at": "2026-10-21T08:00:00+00:00",
    "header_names": ["Authorization"],
    "tool_count": 1,
    "protocol_version": "2025-03-26"
  }
}
```

`wait=false` 時，註冊響應還可能包含底層目錄寫入返回的 `processing` 物件。

### 列出、檢視和檢查狀態

`GET /api/v1/mcps` 未指定 `target_uri` 時合併使用者空間和共享空間的 Server，每項用 `root_uri` 標識所屬空間。`GET /api/v1/mcps/{name}` 和 `GET /api/v1/mcps/status?name=...` 預設先找使用者空間，未找到才找共享空間；因此僅存在公共 MCP 時，`ov mcps show weather` 無需額外引數。同名時預設操作個人 MCP，指定 `target_uri=viking://agent/tools` 可操作公共 MCP。連線失敗仍是成功的 HTTP 響應，但 `result.status` 為 `error`。

**SDK 與 CLI**

```python
servers = client.list_mcps()
server = client.get_mcp("weather", target_uri="viking://agent/tools")
status = client.get_mcp_status("weather", target_uri="viking://agent/tools")
```

```typescript
const servers = await client.listMCPs();
const server = await client.getMCP("weather", "viking://agent/tools");
const status = await client.getMCPStatus("weather", "viking://agent/tools");
```

```bash
ov mcps list
ov mcps show -p viking://agent/tools weather
ov mcps status -p viking://agent/tools weather
```

**HTTP API**

```bash
curl -H "X-API-Key: your-key" http://localhost:1933/api/v1/mcps
curl -H "X-API-Key: your-key" \
  "http://localhost:1933/api/v1/mcps/weather?target_uri=viking%3A%2F%2Fagent%2Ftools"
curl -H "X-API-Key: your-key" \
  "http://localhost:1933/api/v1/mcps/status?name=weather&target_uri=viking%3A%2F%2Fagent%2Ftools"
```

**列表響應**

```json
{
  "status": "ok",
  "result": {
    "servers": [{
      "name": "weather",
      "root_uri": "viking://agent/tools",
      "url": "https://mcp.example.com/mcp",
      "created_at": "2026-10-21T08:00:00+00:00",
      "updated_at": "2026-10-21T08:00:00+00:00",
      "header_names": ["Authorization"],
      "tool_count": 1
    }],
    "total": 1
  }
}
```

檢視響應在同一 Server 物件中增加 `tools`。每項包含 `uri`、`server`、`address`、`revision`、`input_revision` 和上游 MCP `tool` 定義。`revision` 跟蹤完整 Tool 定義；`input_revision` 根據工具名稱和 `inputSchema` 跟蹤掛載相容性。

**狀態響應**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "status": "running",
    "protocol_version": "2025-03-26",
    "tool_count": 1
  }
}
```

連線失敗時，`result` 為 `{"name":"weather","status":"error","error":"...","tool_count":1}`。客戶端應同時檢查 HTTP 信封和這個業務狀態。

### 同步工具目錄

`POST /api/v1/mcps/{name}/sync` 重新發現上游工具，只重寫新增或 `revision` 變化的工具，並刪除目錄中上游已移除的工具。`changed` 和 `unchanged` 分類使用 `input_revision`，因此僅描述、annotations 或輸出 schema 變化時會重新整理目錄，但仍歸類為 `unchanged`。同步不會自動改寫或刪除已有即時上下文節點，而是在 `affected_mounts` 中報告：

| 狀態 | 含義 |
|------|------|
| `REVIEW` | 工具 input revision 已變化，現有預設引數仍符合新 schema，需要人工確認行為 |
| `INVALID` | 工具 input revision 已變化，現有預設引數不再符合新 schema |
| `REMOVED` | 上游不再提供該工具 |

**請求體**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `wait` | boolean | 否 | `false` | 是否等待工具目錄處理完成；也可以省略整個請求體 |
| `target_uri` | string | 否 | 個人優先，公共回退 | 指定後只操作該 tools 根目錄 |

**SDK、HTTP 與 CLI**

```python
result = client.sync_mcp("weather", target_uri="viking://agent/tools", wait=True)
```

```typescript
const result = await client.syncMCP("weather", {
  targetUri: "viking://agent/tools",
  wait: true,
});
```

```bash
curl -X POST http://localhost:1933/api/v1/mcps/weather/sync \
  -H "X-API-Key: your-key" \
  -H "Content-Type: application/json" \
  -d '{"target_uri":"viking://agent/tools","wait":true}'

ov mcps sync -p viking://agent/tools --wait weather
```

**響應契約**

```json
{
  "status": "ok",
  "result": {
    "name": "weather",
    "synced": true,
    "protocol_version": "2025-03-26",
    "tool_count": 1,
    "changes": {
      "added": [],
      "changed": ["current"],
      "unchanged": [],
      "removed": ["forecast"]
    },
    "affected_mounts": [{
      "node_uri": "viking://resources/weather/current.md",
      "tool_uri": "viking://agent/tools/weather/current.json",
      "tool": "current",
      "mounted_input_revision": "old-input-revision",
      "current_input_revision": "new-input-revision",
      "status": "REVIEW",
      "reason": "Tool input revision changed; mounted arguments remain valid under the current input schema"
    }]
  }
}
```

### 刪除 Server

`DELETE /api/v1/mcps/{name}` 刪除命中空間中的註冊資訊和工具目錄。未指定 `target_uri` 時個人優先，個人不存在才刪除公共 MCP；指定後只操作目標空間。它不刪除已掛載的即時上下文節點；這些節點之後無法執行，應先查詢並解除安裝掛載。

```python
result = client.remove_mcp("weather", target_uri="viking://agent/tools")
```

```bash
ov mcps mounts -p viking://agent/tools --mcp weather
ov mcps remove -p viking://agent/tools weather
```

```json
{
  "status": "ok",
  "result": {"name": "weather", "removed": true}
}
```

## 工具發現與呼叫

### 語義檢索工具

`POST /api/v1/mcps/find` 未指定 `target_uri` 時合併檢索使用者空間和共享空間；指定後只檢索對應 tools 根目錄。REST 和 SDK 響應包含完整 `tool` 定義，可據此只補充 `inputSchema` 要求的引數。

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `query` | string | 是 | - | 非空的自然語言查詢 |
| `limit` | integer | 否 | `10` | 返回上限，範圍 1-100 |
| `target_uri` | string | 否 | 合併兩個空間 | 限定使用者或共享 tools 根目錄 |

```python
result = client.find_mcp_tools("查詢城市當前天氣", limit=5)
```

```typescript
const result = await client.findMCPTools("current weather for a city", 5);
```

```bash
ov mcps find --limit 5 "查詢城市當前天氣"
```

```json
{
  "status": "ok",
  "result": {
    "tools": [{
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
    }],
    "total": 1
  }
}
```

### 呼叫工具

`POST /api/v1/mcps/invoke` 通過已註冊 Server 呼叫工具。OpenViking 注入儲存的上游 Header，不向呼叫方暴露憑證。當前呼叫不會自動重試；連線斷開或超時時，錯誤會說明執行結果可能未知。

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `uri` | string | 是 | - | `viking://agent/tools/<server>/<tool>.json` |
| `arguments` | object | 否 | `{}` | 符合工具 `inputSchema` 的引數 |
| `timeout_seconds` | number | 否 | `60` | 單次工具呼叫超時，必須為有限正數；與客戶端 HTTP 請求超時獨立 |

```python
result = client.invoke_mcp_tool(
    "viking://agent/tools/weather/current.json",
    {"city": "Beijing"},
    timeout_seconds=120,
)
```

```typescript
const result = await client.invokeMCPTool(
  "viking://agent/tools/weather/current.json",
  { city: "Beijing" },
  120,
);
```

```bash
ov mcps invoke viking://agent/tools/weather/current.json \
  --args '{"city":"Beijing"}' --timeout-seconds 120
```

```json
{
  "status": "ok",
  "result": {
    "content": [{"type": "text", "text": "Beijing: 18 C, clear"}],
    "isError": false
  }
}
```

`result` 保留 MCP `CallToolResult`，可能包含 `content`、`structuredContent` 和 `isError`。上游返回 `isError=true` 仍表示 HTTP 呼叫成功，呼叫方必須檢查該欄位。

## 即時上下文掛載

### 建立或替換掛載

`POST /api/v1/mcps/mount` 建立或替換一個 Markdown 即時上下文節點。`POST /api/v1/mcps/batch-mount` 逐項校驗引數和目標寫許可權，跳過不合格的節點，按請求順序寫入有效節點並立即儲存掛載記錄。空批次和重複 `node_uri` 會在任何修改前拒絕整批請求。

任何工具都可以掛載。為相容未提供 annotations 的工具，annotations 缺失或為空時預設按只讀處理。完整讀取會拒絕執行 `annotations.readOnlyHint: false` 或 `destructiveHint: true` 的工具；錯誤會返回當前整合執行顯式呼叫所需的 `tool_uri` 和已儲存引數。

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `tool_uri` | string | 是 | - | 已註冊工具 URI |
| `node_uri` | string | 是 | - | 以 `.md` 結尾的目標 URI |
| `title` | string | 是 | - | 非空節點標題 |
| `description` | string/null | 否 | `null` | 節點說明 |
| `timeout_seconds` | integer | 否 | `60` | 單次工具呼叫超時，必須大於 0 |
| `arguments` | object | 否 | `{}` | 固定注入並按工具 schema 校驗的引數 |
| `tags` | string[]/null | 否 | `null` | 節點檢索標籤；省略或傳 `[]` 均保留原標籤，清空標籤需呼叫 `set_tags` 的 clear 模式 |
| `wait` | boolean | 否 | `false` | 是否等待節點處理完成；批次介面位於最外層 |

單項和批次掛載會自動新增 `node_type=live_context` 檢索標籤，同名標籤以自動值為準。索引完成後，可只檢索即時上下文檔案：

```bash
ov search "某帳號慢請求分佈" --tags node_type=live_context --level 2
```

已有節點需重新掛載，或通過 `set_tags` 的 append 模式補上該標籤；僅更新標籤無需重新生成摘要或向量。手動替換或清空標籤可能移除該標記，下一次掛載時會自動補回。

**Python SDK**

```python
result = client.mount_mcp_tool(
    "viking://agent/tools/weather/current.json",
    "viking://resources/live/weather-beijing.md",
    "北京即時天氣",
    description="查詢北京當前天氣",
    arguments={"city": "Beijing"},
    tags=["source=mcp"],
    wait=True,
)
```

**TypeScript SDK**

```typescript
const result = await client.mountMCPTool(
  "viking://agent/tools/weather/current.json",
  "viking://resources/live/weather-beijing.md",
  "Beijing live weather",
  {
    description: "Query current weather in Beijing",
    arguments: { city: "Beijing" },
    tags: ["source=mcp"],
    wait: true,
  },
);
```

**HTTP API**

```bash
curl -X POST http://localhost:1933/api/v1/mcps/mount \
  -H "X-API-Key: your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "tool_uri": "viking://agent/tools/weather/current.json",
    "node_uri": "viking://resources/live/weather-beijing.md",
    "title": "北京即時天氣",
    "description": "查詢北京當前天氣",
    "arguments": {"city": "Beijing"},
    "tags": ["source=mcp"],
    "wait": true
  }'
```

**CLI**

```bash
ov mcps mount \
  viking://agent/tools/weather/current.json \
  viking://resources/live/weather-beijing.md \
  --title "北京即時天氣" \
  --description "查詢北京當前天氣" \
  --args '{"city":"Beijing"}' \
  --wait
```

當前 CLI 的 `mount` 不提供 `--tags`；需要標籤時使用 SDK 或 HTTP。

**響應契約**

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

批次請求體為 `{"mounts":[<不含 wait 的單項引數>],"wait":false}`，至少包含一項。Python、TypeScript 和 Go SDK 分別提供 `batch_mount_mcp_tools`、`batchMountMCPTools` 和 `BatchMountMCPTools`。響應為：

```json
{
  "status": "ok",
  "result": {
    "mounts": [{"node_uri": "viking://resources/live/weather-beijing.md", "mounted": true}],
    "total": 1,
    "succeeded": ["viking://resources/live/weather-beijing.md"],
    "failed": [],
    "not_attempted": []
  }
}
```

每個 `mounts` 項的完整欄位與單項掛載響應一致。
兩個批次介面均跳過失敗項並繼續處理獨立節點，保留已完成的檔案操作和掛載記錄。響應仍為 HTTP 200；呼叫方必須檢查 `failed`，其中也包含單節點引數和許可權檢查錯誤。`succeeded` 為成功節點 URI，`failed` 為錯誤項（`node_uri`、`code`、`message`、`applied`），兩者均保持請求順序。正常完成時 `not_attempted` 為空。空批次和重複 URI 返回 `INVALID_ARGUMENT`，且不會修改檔案。

`failed[].applied=true` 表示檔案修改已經生效並已儲存對應掛載記錄，但後續處理失敗；該節點也出現在 `mounts` 或 `unmounts` 中，`total` 為實際生效的項數，後續節點仍會執行。批次解除安裝不會重建已刪除節點，避免正文補償改變原有 ACL。掛載記錄儲存失敗時只重試當前資料庫快照一次，不重新執行檔案操作；如果仍失敗，則停止整批並返回 `PROCESSING_ERROR`，錯誤詳情包含 `node_uri`、`reconciliation_required=true`，以及 `succeeded`、`failed` 和 `not_attempted`。需要核對該節點與記錄；`not_attempted` 列出後續尚未開始檔案操作的有效節點。
掛載響應不返回 `tags`，因為向量索引處理可能仍在非同步進行。需要當前標籤時應呼叫查詢掛載介面，以向量索引中的標籤為準。

### 查詢掛載

`GET /api/v1/mcps/mounts` 的 `mcp` 和 `tool` 查詢引數均可選。不傳 `mcp` 時列出當前使用者個人空間和公共空間的全部可讀掛載節點，包括 Server 刪除後仍保留的節點；傳入 `target_uri` 後只查詢該空間。`tool` 可以獨立篩選工具名。
傳入 `mcp` 時，未指定 `target_uri` 則先找個人 MCP，個人不存在才找公共 MCP，同名時只返回個人 MCP 的掛載。顯式指定後只查詢目標空間；此時 Server 必須仍處於已註冊狀態。查詢兩個空間時響應返回 `root_uris`，查詢單一空間時返回 `root_uri`。
響應中的 `tags` 從向量索引讀取，掛載資料庫不再儲存獨立副本。

查詢會根據本地工具定義動態計算狀態，不連線上游 MCP，也不儲存狀態檔案。同一個工具定義在一次查詢中只讀取一次；只有 input revision 變化時才重新校驗預設引數，和 `sync` 共用判斷邏輯。狀態反映最近一次同步到本地的工具定義。

| 狀態 | 含義 |
|------|------|
| `VALID` | 本地工具 input revision 與掛載時一致 |
| `REVIEW` | input revision 已變化，預設引數仍符合新 schema |
| `INVALID` | input revision 已變化，預設引數不再符合新 schema |
| `REMOVED` | 本地工具定義已不存在 |
| `UNKNOWN` | 本地工具定義無法讀取或損壞，無法判斷狀態 |

`status=INVALID`（CLI：`--status INVALID`）按狀態篩選，支援逗號分隔的多個值，例如 `status=INVALID,REMOVED,UNKNOWN`；省略時返回全部狀態。支援 `VALID`、`REVIEW`、`INVALID`、`REMOVED`、`UNKNOWN`，大小寫不敏感。每項包含 `status` 和 `reason`。`total` 為返回的節點數，`matched_total` 為按 MCP、工具、空間和許可權篩選後的節點總數，`counts` 為這些節點的各狀態統計；狀態篩選不改變 `matched_total` 和 `counts`。

CLI 顯示總數、各狀態數量和實際顯示數量；`VALID` 節點省略 `status` 和 `reason`，其他狀態仍顯示原因。JSON 響應保留全部狀態欄位。

```python
result = client.list_mcp_mounts()
result = client.list_mcp_mounts("weather", tool="current")
```

```bash
ov mcps mounts
ov mcps mounts -p viking://agent/tools
ov mcps mounts --mcp weather --tool current
ov mcps mounts --status INVALID
ov mcps mounts --status INVALID,REMOVED,UNKNOWN
```

TypeScript 使用 `client.listMCPMounts()` 查詢全部掛載；Go 使用 `client.ListMCPMounts(ctx, "", "")` 省略 MCP 和工具篩選。

```json
{
  "status": "ok",
  "result": {
    "mounts": [{
      "node_uri": "viking://resources/live/weather-beijing.md",
      "mcp": "weather",
      "tool": "current",
      "tool_uri": "viking://agent/tools/weather/current.json",
      "input_revision": "sha256-input-revision",
      "arguments": {"city": "Beijing"},
      "title": "北京即時天氣",
      "description": "查詢北京當前天氣",
      "timeout_seconds": 60,
      "status": "VALID",
      "reason": "Tool input revision matches the mounted definition",
      "tags": ["source=mcp"],
      "created_at": "2026-10-21T08:30:00+00:00"
    }],
    "total": 1,
    "matched_total": 1,
    "counts": {"VALID": 1, "REVIEW": 0, "INVALID": 0, "REMOVED": 0, "UNKNOWN": 0}
  }
}
```

### 讀取即時上下文

掛載後使用普通內容讀取介面或 `ov read`。OpenViking 識別節點的 `OpenViking Live Context` 後設資料，並對符合只讀策略的工具按節點儲存的 `tool_uri`、`arguments` 和 `timeout_seconds` 發起呼叫。

```bash
ov read viking://resources/live/weather-beijing.md
```

即時讀取保留節點定義（YAML frontmatter、預設引數和正文指引），然後在 `## Live Result` 下追加工具執行結果。支援 MCP 文本結果和 `structuredContent`：多個文本塊用換行連線；只有結構化結果時，追加格式化 JSON。REST `read?raw=true` 和 MCP `read(raw=true)` 只返回已儲存的定義，不呼叫工具；分頁讀取也不執行工具。上游 `isError=true`、只有圖片或音訊等非文本內容，或者工具顯式宣告為非只讀或破壞性時，讀取返回 `PROCESSING_ERROR`。直接呼叫 `/invoke` 可以執行寫工具，並仍會保留原生 MCP 內容。

### 刪除掛載

`DELETE /api/v1/mcps/mount` 刪除一個掛載記錄和對應 Markdown 節點。批次介面 `POST /api/v1/mcps/batch-unmount` 接收至少一個且不重複的 `node_uris`；掛載不存在或刪除許可權不足時，將該節點記入 `failed`，其他節點繼續執行。每刪除一個節點立即儲存記錄，部分失敗使用上文的 `succeeded`、`failed` 和 `not_attempted` 契約，實際完成項位於 `unmounts`。

```python
client.unmount_mcp_tool(
    "viking://resources/live/weather-beijing.md",
    wait=True,
)
```

```bash
ov mcps unmount viking://resources/live/weather-beijing.md --wait
```

```bash
curl -X DELETE \
  "http://localhost:1933/api/v1/mcps/mount?node_uri=viking%3A%2F%2Fresources%2Flive%2Fweather-beijing.md&wait=true" \
  -H "X-API-Key: your-key"
```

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

批次請求體為 `{"node_uris":["viking://resources/live/weather-beijing.md"],"wait":true}`，響應包含 `unmounts` 和 `total`，每個 `unmounts` 項與單項響應欄位一致。

## 常見錯誤

| 錯誤碼 | 常見原因 |
|--------|----------|
| `INVALID_ARGUMENT` | 名稱或 URL 不合法、查詢為空、URI 格式錯誤、節點不是 `.md`、引數不符合工具 schema、批次 URI 重複 |
| `ALREADY_EXISTS` | 註冊了同名 MCP Server |
| `CONFLICT` | 重新註冊時提交了已輪換欄位的舊憑證值 |
| `NOT_FOUND` | Server、工具或掛載不存在 |
| `PERMISSION_DENIED` | 目錄或工具 ACL 不允許訪問、越權引用 Privacy、當前憑證不可用該工具 |
| `UNAVAILABLE` | 無法連線 MCP Server、協議協商失敗、工具呼叫失敗或工具呼叫超時 |

工具呼叫失敗不會自動重試。收到 `UNAVAILABLE` 或超時後，不應假設上游沒有執行具有副作用的操作。

## 相關文件

- [即時上下文接入和編排](../guides/24-live-context-arrangement.md)
- [MCP 整合](../guides/06-mcp-integration.md)
- [Privacy API](10-privacy.md)
- [內容 API](12-content.md)
- [SDK、HTTP 與 CLI 約定](01-overview.md)
