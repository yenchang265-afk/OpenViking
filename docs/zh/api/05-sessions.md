# 會話

會話用於管理對話狀態、跟蹤上下文使用情況，並提取長期記憶。會話採用分層儲存（L0/L1/L2）來最佳化 token 使用：
- L0（abstract）: 會話概覽摘要
- L1（overview）: 關鍵決策和總結
- L2（messages）: 完整消息

會話儲存在當前使用者名稱空間下：

```text
viking://user/{user_id}/sessions/{session_id}
```

Session API 按認證使用者作用域訪問會話，並返回 canonical user session URI。
基於 URI 的 API 可以使用 `viking://~/sessions/{session_id}` 表示當前使用者的會話。

## API 參考

### create_session()

#### 1. API 實現介紹

建立新會話。會話是對話的容器，用於儲存訊息、跟蹤上下文使用情況，並支援提交以提取長期記憶。

**處理流程**：
1. 生成或使用提供的 session_id
2. 初始化會話後設資料（建立時間、使用者資訊等）
3. 在儲存中建立會話目錄結構
4. 返回會話資訊

**程式碼入口**：
- `openviking/session/session.py:Session.__init__()` - Session 核心類
- `openviking/session/auto_commit_policy.py:AutoCommitPolicy` - 自動 commit 策略的預設值與校驗
- `openviking/server/routers/sessions.py:create_session()` - HTTP 路由
- `sdk/python/openviking_sdk/client.py:AsyncHTTPClient.create_session()` - Python SDK
- `crates/ov_cli/src/commands/session.rs:new_session()` - CLI 命令

#### 2. 介面和引數說明

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| session_id | str | 否 | None | 會話 ID。如果為 None，則建立一個自動生成 ID 的新會話 |
| memory_policy | object | 否 | None | 會話預設的記憶抽取策略。可選的 `self` 和 `peer` 開關控制寫入目標；`working_memory.enabled` 預設 `false`，不生成歸檔摘要和 checkpoint 摘要，顯式設為 `true` 才會生成；可選的頂層 `memory_types` 將抽取限制為指定的 enabled memory schema。包含 `experiences` 時會自動啟用 `cases` 和 `trajectories`；不包含 `experiences` 時，顯式傳入的 `cases` 和 `trajectories` 會被忽略。所有 `enabled` 值都應使用 JSON 布林值。舊版 boolean-like 值暫時仍相容（字串 `"false"` 會正確解析為 false），但會產生棄用警告。`memory_types` 未傳或為 `null` 時允許所有 enabled memory schema。非法結構或未知 memory type 會以 `InvalidArgumentError` 拒絕。 |
| auto_commit_policy | object | 否 | None | 可選的自動 commit 策略（見下表）。傳入的欄位會被校驗並 clamp 到取值範圍，然後合併到預設值之上；最終生效的策略會在響應的 `result.auto_commit_policy` 中返回，並持久化到 session meta。省略時，新 Session 先繼承 `server.user_config_defaults.auto_commit_policy`，再沿用現有 `memory.session_auto_commit.enabled` 行為。之後可通過 `update_session_config()` 部分更新或停用該策略。 |

`auto_commit_policy` 欄位（均為可選；存在 policy 時，未傳欄位回退到預設值）：

| 欄位 | 型別 | 預設值 | 最小值 | 上限 | 說明 |
|------|------|--------|--------|------|------|
| `pending_token_threshold` | int | 150000 | 0 | 1000000 | 當未提交的 pending token 超過該值（嚴格大於）時，會在訊息寫入後觸發一次自動 commit。 |
| `message_count_threshold` | int | 100 | 0 | 1000 | 當未提交的 live message 數量超過該值（嚴格大於）時，會在訊息寫入後觸發一次自動 commit。 |
| `idle_timeout_seconds` | int | 86400 | 0（關閉）或 300 | 604800 | 有未提交內容的 session 在空閒這麼多秒後，進入服務端 idle scheduler 的處理範圍。idle 觸發的 commit 會歸檔全部積壓訊息，並忽略 `keep_recent_count`。 |
| `keep_recent_count` | int | 0 | 0 | 500 | 閾值觸發的自動 commit 後保留（不歸檔）的最近 live message 數量。idle 超時觸發的 commit 會忽略該值並歸檔所有訊息。 |
| `min_commit_interval_seconds` | int | 0 | 0 | 604800 | 兩次自動 commit 之間的最小間隔秒數（節流）。 |

新傳入的 `idle_timeout_seconds` 必須為 `0`（關閉）或不小於 `300`，超過 `604800` 時會被 clamp 到該上限；為相容存量資料，已經儲存的小於 300 的正值仍按原值讀取。其他欄位最小值為 `0`，並會被 clamp 到各自範圍。未知欄位會以 `InvalidArgumentError` 拒絕。idle 超時還要求服務端開啟 `memory.session_auto_commit.enabled`；僅設定 `idle_timeout_seconds` 不會啟動掃描器。

#### 3. 使用示例

**HTTP API**

```http
POST /api/v1/sessions
```

```bash
# 建立新會話（自動生成 ID）
curl -X POST http://localhost:1933/api/v1/sessions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key"

# 建立指定 ID 的新會話
curl -X POST http://localhost:1933/api/v1/sessions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"session_id": "my-custom-session-id"}'

# 建立帶自定義自動 commit 策略的新會話
curl -X POST http://localhost:1933/api/v1/sessions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "auto_commit_policy": {
      "pending_token_threshold": 8000,
      "message_count_threshold": 40,
      "idle_timeout_seconds": 600,
      "keep_recent_count": 10,
      "min_commit_interval_seconds": 0
    }
  }'
```

**Python SDK**

```python
import openviking_sdk as ov

# 使用 HTTP 客戶端
client = ov.SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

# 建立新會話（自動生成 ID）
result = client.create_session()
print(f"Session ID: {result['session_id']}")

# 建立指定 ID 的新會話
result = client.create_session(session_id="my-custom-session-id")
print(f"Session ID: {result['session_id']}")

# 建立帶自定義自動 commit 策略的新會話
result = client.create_session(
    options={
        "auto_commit_policy": {
            "pending_token_threshold": 8000,
            "message_count_threshold": 40,
            "idle_timeout_seconds": 600,
            "keep_recent_count": 10,
            "min_commit_interval_seconds": 0,
        },
    },
)
print(result["auto_commit_policy"])
```

**TypeScript SDK**

```typescript
const session = await client.createSession();
console.log(session);
```

**Go SDK**

```go
session, err := client.CreateSession(ctx, &openviking.CreateSessionOptions{
    SessionID: "my-custom-session-id",
})
if err != nil {
    return err
}
fmt.Println(session["session_id"])
```

**CLI**

```bash
ov session new
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "uri": "viking://user/alice/sessions/a1b2c3d4",
    "user": {
      "account_id": "default",
      "user_id": "alice"
    },
    "auto_commit_policy": null
  }
}
```

---

### list_sessions()

#### 1. API 實現介紹

列出當前使用者的所有會話。返回會話 ID 和 URI 資訊，用於進一步操作會話。

**程式碼入口**：
- `openviking/server/routers/sessions.py:list_sessions()` - HTTP 路由
- `sdk/python/openviking_sdk/client.py:AsyncHTTPClient.list_sessions()` - Python SDK
- `crates/ov_cli/src/commands/session.rs:list_sessions()` - CLI 命令

#### 2. 介面和引數說明

**引數**

無引數。

#### 3. 使用示例

**HTTP API**

```http
GET /api/v1/sessions
```

```bash
curl -X GET http://localhost:1933/api/v1/sessions \
  -H "X-API-Key: your-key"
```

**Python SDK**

```python
from openviking_sdk import SyncHTTPClient

client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

sessions = client.list_sessions()
for s in sessions:
    print(f"{s['session_id']} -> {s['uri']}")
```

**TypeScript SDK**

```typescript
console.log(await client.listSessions());
```

**Go SDK**

```go
sessions, err := client.ListSessions(ctx)
if err != nil {
    return err
}
for _, session := range sessions {
    fmt.Println(session)
}
```

**CLI**

```bash
ov session list
```

**響應示例**

```json
{
  "status": "ok",
  "result": [
    {
      "session_id": "a1b2c3d4",
      "uri": "viking://user/alice/sessions/a1b2c3d4",
      "is_dir": true
    },
    {
      "session_id": "e5f6g7h8",
      "uri": "viking://user/alice/sessions/e5f6g7h8",
      "is_dir": true
    }
  ]
}
```

---

### get_session()

#### 1. API 實現介紹

獲取會話詳情，包括後設資料、訊息統計、提交歷史等。支援在會話不存在時自動建立。

**返回欄位說明**：
- `message_count`: 當前 live session 中尚未歸檔的訊息數
- `total_message_count`: 已歸檔訊息與當前 live 訊息的累計總數（舊會話可能不返回此欄位）
- `commit_count`: 成功提交的次數
- `memories_extracted`: 各類記憶的提取數量統計
- `last_commit_at`: 最後一次提交的時間
- `auto_commit_policy`: 填充預設值後的生效自動 commit 策略；未啟用時為 `null`

**程式碼入口**：
- `openviking/session/session.py:Session.load()` - 會話載入
- `openviking/server/routers/sessions.py:get_session()` - HTTP 路由
- `sdk/python/openviking_sdk/client.py:AsyncHTTPClient.get_session()` - Python SDK
- `crates/ov_cli/src/commands/session.rs:get_session()` - CLI 命令

#### 2. 介面和引數說明

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| session_id | str | 是 | - | 會話 ID |
| auto_create | bool | 否 | False | 會話不存在時是否自動建立 |

#### 3. 使用示例

**HTTP API**

```http
GET /api/v1/sessions/{session_id}?auto_create=false
```

```bash
curl -X GET http://localhost:1933/api/v1/sessions/a1b2c3d4 \
  -H "X-API-Key: your-key"
```

**Python SDK**

```python
import openviking_sdk as ov

client = ov.SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

# 獲取已有會話（不存在時拋 NotFoundError）
info = client.get_session(session_id="a1b2c3d4")
print(f"Live Messages: {info['message_count']}")
print(f"Total Messages: {info.get('total_message_count', 'n/a')}")
print(f"Commits: {info['commit_count']}")

# 獲取或建立會話
info = client.get_session(session_id="a1b2c3d4", auto_create=True)
```

**TypeScript SDK**

```typescript
console.log(await client.getSession("session-id"));
```

**Go SDK**

```go
// 獲取已有會話
info, err := client.GetSession(ctx, "a1b2c3d4", nil)
if err != nil {
    return err
}
fmt.Println(info["message_count"])

// 獲取或建立會話
info, err = client.GetSession(ctx, "a1b2c3d4", &openviking.GetSessionOptions{
    AutoCreate: true,
})
if err != nil {
    return err
}
fmt.Println(info["session_id"])
```

**CLI**

```bash
ov session get a1b2c3d4
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "created_at": "2026-03-23T10:00:00+08:00",
    "updated_at": "2026-03-23T11:30:00+08:00",
    "message_count": 5,
    "total_message_count": 20,
    "commit_count": 3,
    "memories_extracted": {
      "profile": 1,
      "preferences": 2,
      "entities": 3,
      "events": 1,
      "identity": 1,
      "soul": 1,
      "cases": 2,
      "trajectories": 1,
      "experiences": 2,
      "tools": 0,
      "skills": 0,
      "total": 14
    },
    "last_commit_at": "2026-03-23T11:00:00+08:00",
    "llm_token_usage": {
      "prompt_tokens": 5200,
      "completion_tokens": 1800,
      "total_tokens": 7000,
      "cached_tokens": 1200,
      "reasoning_tokens": 800
    },
    "user": {
      "account_id": "default",
      "user_id": "alice"
    },
    "pending_tokens": 450,
    "auto_commit_policy": {
      "pending_token_threshold": 150000,
      "message_count_threshold": 100,
      "idle_timeout_seconds": 86400,
      "keep_recent_count": 0,
      "min_commit_interval_seconds": 0
    }
  }
}
```

---

### update_session_config()

#### 1. API 實現介紹

部分更新已有 session 的可變配置。修改會在後續訊息寫入、idle 掃描和 commit
中生效。儲存 `auto_commit_policy` 時，服務端還會立即按閾值檢查已有的未提交訊息，
已超過閾值的積壓會在後臺 commit，無需等待下一次訊息寫入。只有
`/api/v1/sessions/{session_id}/config` 子路徑接受 `PATCH`；基礎
`/api/v1/sessions/{session_id}` 端點不支援該方法。

**程式碼入口**：
- `openviking/server/routers/sessions.py:update_session_config()` - HTTP 路由
- `openviking/service/session_service.py:SessionService.update_config()` - 配置校驗與更新
- `sdk/python/openviking_sdk/client.py:update_session_config()` - Python SDK
- `sdk/typescript/src/client.ts:updateSessionConfig()` - TypeScript SDK
- `sdk/go/sessions.go:UpdateSessionConfig()` - Go SDK
- `crates/ov_cli/src/commands/session.rs:set_session_config()` - CLI 命令

#### 2. 介面和引數說明

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| session_id | string | 是 | - | URL 路徑中的 session ID |
| memory_extraction_config | object | 否 | 未傳 | 可變的抽取配置。目前支援 `events.tags`，其值為嚴格 `key=value` 字串陣列。省略時保留現有 tags；傳 `events.tags=[]` 時清空。系統會 trim、轉為小寫並去重。 |
| auto_commit_policy | object 或 null | 否 | 未傳 | object 只把已提供的策略欄位合併到現有策略中，並沿用 `create_session()` 記錄的校驗、clamp、預設值和上限。傳 `null` 停用自動 commit；省略該欄位則保持策略不變。策略內部的單個欄位不能為 `null`。 |
| telemetry | boolean 或 object | 否 | `false` | 傳 `true` 或 `{"summary": true}` 時在響應中包含本次操作的 telemetry summary；`false` 時省略。 |

空請求物件是合法的 no-op，並會返回當前生效配置。未知請求欄位會被拒絕。
響應始終返回補齊預設值後的生效策略；自動 commit 已停用時返回 `null`。

#### 3. 使用示例

**HTTP API**

```http
PATCH /api/v1/sessions/{session_id}/config
```

```bash
# 合併一個策略欄位，並替換事件記憶的預設 tags
curl -X PATCH http://localhost:1933/api/v1/sessions/a1b2c3d4/config \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "memory_extraction_config": {
      "events": {"tags": ["team=search", "channel=app"]}
    },
    "auto_commit_policy": {"message_count_threshold": 25},
    "telemetry": true
  }'

# 停用自動 commit，同時不修改事件記憶 tags
curl -X PATCH http://localhost:1933/api/v1/sessions/a1b2c3d4/config \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"auto_commit_policy": null}'
```

**Python SDK**

```python
result = client.update_session_config(
    session_id="a1b2c3d4",
    options={
        "memory_extraction_config": {
            "events": {"tags": ["team=search", "channel=app"]}
        },
        "auto_commit_policy": {"message_count_threshold": 25},
    },
)
```

**TypeScript SDK**

```typescript
const result = await client.updateSessionConfig("a1b2c3d4", {
  memoryExtractionConfig: {
    events: { tags: ["team=search", "channel=app"] },
  },
  autoCommitPolicy: { message_count_threshold: 25 },
});
```

**Go SDK**

```go
policy := map[string]any{"message_count_threshold": 25}
result, err := client.UpdateSessionConfig(ctx, "a1b2c3d4", &openviking.UpdateSessionConfigOptions{
    MemoryExtractionConfig: map[string]any{
        "events": map[string]any{"tags": []string{"team=search", "channel=app"}},
    },
    AutoCommitPolicy: &policy,
})
```

**CLI**

```bash
ov session config set a1b2c3d4 \
  --event-tags team=search,channel=app \
  --auto-commit-policy-json '{"message_count_threshold":25}'

# 清空預設 tags，或停用自動 commit
ov session config set a1b2c3d4 --no-event-tags
ov session config set a1b2c3d4 --no-auto-commit
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "auto_commit_policy": {
      "pending_token_threshold": 150000,
      "message_count_threshold": 25,
      "idle_timeout_seconds": 86400,
      "keep_recent_count": 0,
      "min_commit_interval_seconds": 0
    },
    "memory_extraction_config": {
      "events": {
        "tags": ["team=search", "channel=app"]
      }
    }
  },
  "telemetry": {
    "id": "tm_xxx",
    "summary": {
      "operation": "session.update_config",
      "status": "ok",
      "duration_ms": 4.2
    }
  }
}
```

---

### list_tool_results()

列出會話中因體積較大而外接儲存的工具結果。

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `session_id` | string | 是 | - | 會話 ID |
| `tool_name` | string | 否 | - | 按工具名過濾 |
| `limit` | integer | 否 | `50` | 最大返回數量 |

**HTTP API**

```http
GET /api/v1/sessions/{session_id}/tool-results
```

```bash
curl --get http://localhost:1933/api/v1/sessions/session-id/tool-results \
  -H "X-API-Key: your-key" \
  --data-urlencode "tool_name=search" \
  --data-urlencode "limit=50"
```

**響應示例**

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
        "storage_uri": "viking://user/default/sessions/session-id/tool-results/tr_search_a1b2c3",
        "offset_unit": "unicode_code_point"
      }
    ]
  }
}
```

### read_tool_result()

按 Unicode 字元範圍讀取一個外接工具結果。 此 API 返回的內容中可能含有敏感資訊的佔位符，若需還原，使用[內容 API](12-content.md) 讀取對應檔案。

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `session_id` | string | 是 | - | 會話 ID |
| `tool_result_id` | string | 是 | - | 工具結果 ID |
| `offset` | integer | 否 | `0` | 起始字符位置 |
| `limit` | integer | 否 | `20000` | 最大字元數；`-1` 表示讀取到結尾 |
| `include_metadata` | boolean | 否 | `true` | 是否返回後設資料 |

**HTTP API**

```http
GET /api/v1/sessions/{session_id}/tool-results/{tool_result_id}
```

```bash
curl --get http://localhost:1933/api/v1/sessions/session-id/tool-results/tool-result-id \
  -H "X-API-Key: your-key" \
  --data-urlencode "offset=0" \
  --data-urlencode "limit=20000"
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "tool_result_id": "tr_search_a1b2c3",
    "content": "工具返回的文本片段……",
    "offset": 0,
    "limit": 20000,
    "offset_unit": "unicode_code_point",
    "total_chars": 48210,
    "has_more": true,
    "metadata": {
      "tool_name": "search",
      "mime_type": "text/plain",
      "sha256": "..."
    }
  }
}
```

`include_metadata=false` 時省略 `metadata`。繼續讀取時，將下一次請求的 `offset` 設為當前 `offset` 加上 `content` 的 Unicode 字元數。

### search_tool_result()

在一個外接工具結果中搜索文本，並返回命中位置附近的上下文。

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `q` | string | 是 | - | 搜索文本 |
| `limit` | integer | 否 | `20` | 最大命中數 |
| `context_chars` | integer | 否 | `300` | 每個命中前後的上下文字元數 |

**HTTP API**

```http
GET /api/v1/sessions/{session_id}/tool-results/{tool_result_id}/search?q={query}
```

```bash
curl --get http://localhost:1933/api/v1/sessions/session-id/tool-results/tool-result-id/search \
  -H "X-API-Key: your-key" \
  --data-urlencode "q=authentication" \
  --data-urlencode "limit=20"
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "tool_result_id": "tr_search_a1b2c3",
    "matches": [
      {
        "offset": 1284,
        "offset_unit": "unicode_code_point",
        "snippet": "...authentication failed because..."
      }
    ]
  }
}
```

外接工具結果端點當前由 Server 和 Web Studio 使用，公共 SDK 與 CLI 暫未提供封裝，因此以上小節只展示 HTTP Tab。

---

### get_session_context()

#### 1. API 實現介紹

獲取供上下文組裝使用的會話上下文。該介面返回最新的歸檔摘要和當前活躍訊息，用於 LLM 上下文構建。

**返回欄位說明**：
- `latest_archive_overview`: 最新一個已完成歸檔的 overview 文本，在 token budget 足夠時返回
- `pre_archive_abstracts`: 保持 API 向下相容，返回空陣列
- `messages`: 最新已完成歸檔之後的未完成歸檔訊息和當前 live session 訊息，受 token budget 限制
- `estimatedTokens`: 預估總 token 數
- `stats`: 統計資訊。`includedArchives` 統計 `pre_archive_abstracts` 的條目數，該陣列目前為空；是否包含 overview 應檢視 `latest_archive_overview` 本身

**token budget 分配策略**：
1. 先把待返回訊息適配到預算內；必要時丟棄或截斷訊息，再計算剩餘預算
2. 剩餘預算優先給最新歸檔的 overview
3. pre_archive_abstracts 目前不返回

**程式碼入口**：
- `openviking/session/session.py:Session.get_session_context()` - 核心實現
- `openviking/server/routers/sessions.py:get_session_context()` - HTTP 路由
- `sdk/python/openviking_sdk/client.py:AsyncHTTPClient.get_session_context()` - Python SDK
- `crates/ov_cli/src/commands/session.rs:get_session_context()` - CLI 命令

#### 2. 介面和引數說明

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| session_id | str | 是 | - | 會話 ID |
| token_budget | int | 否 | 128000 | 整個返回上下文的非負 token 預算；先為訊息分配，再用剩餘預算容納歸檔概覽 |

#### 3. 使用示例

**HTTP API**

```http
GET /api/v1/sessions/{session_id}/context?token_budget=128000
```

```bash
curl -X GET "http://localhost:1933/api/v1/sessions/a1b2c3d4/context?token_budget=128000" \
  -H "X-API-Key: your-key"
```

**Python SDK**

```python
import openviking_sdk as ov

client = ov.SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

context = client.get_session_context(session_id="a1b2c3d4", token_budget=128000)
print(context["latest_archive_overview"])
print(len(context["messages"]))
```

**TypeScript SDK**

```typescript
console.log(await client.getSessionContext("session-id"));
```

**Go SDK**

```go
contextPayload, err := client.GetSessionContext(ctx, "a1b2c3d4", 128000)
if err != nil {
    return err
}
fmt.Println(contextPayload["latest_archive_overview"])
```

**CLI**

```bash
ov session get-session-context a1b2c3d4 --token-budget 128000
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "latest_archive_overview": "# Session Summary\n\n**Overview**: User discussed deployment and auth setup.",
    "pre_archive_abstracts": [],
    "messages": [
      {
        "id": "msg_pending_1",
        "role": "user",
        "parts": [
          {"type": "text", "text": "Pending user message"}
        ],
        "created_at": "2026-03-24T09:10:11Z"
      },
      {
        "id": "msg_live_1",
        "role": "assistant",
        "parts": [
          {"type": "text", "text": "Current live message"}
        ],
        "created_at": "2026-03-24T09:10:20Z"
      }
    ],
    "estimatedTokens": 29,
    "stats": {
      "totalArchives": 2,
      "includedArchives": 0,
      "droppedArchives": 2,
      "failedArchives": 0,
      "activeTokens": 10,
      "archiveTokens": 19
    }
  }
}
```

---

### get_session_archive()

`status` 為 `completed`、`failed` 或 `pending`。正常完成的無 WM 歸檔仍返回 `messages` 原文，`abstract` 和 `overview` 為空字串，讀取時不會補生成摘要。failed 和 pending 歸檔同樣返回 `messages` 原文（存在失敗標記時附帶 `failure`），便於在 `retry_archive()` 前檢查。`messages_sha256` 是服務端寫入歸檔時為 `messages.jsonl` 記錄的 SHA-256（舊歸檔按當前位元組計算），可原樣作為 `expected_messages_sha256` 傳回。缺少必需 overview 的已完成歸檔、不存在或損壞歸檔仍遵循原有錯誤契約。此介面主動展開單個歸檔，不改變 `/context` 的歷史邊界。

#### 1. API 實現介紹

獲取某次歸檔的完整內容。該介面通常配合 `get_session_context()` 使用，當需要檢視更早的歸檔詳情時呼叫。

**程式碼入口**：
- `openviking/session/session.py:Session.get_session_archive()` - 核心實現
- `openviking/server/routers/sessions.py:get_session_archive()` - HTTP 路由
- `sdk/python/openviking_sdk/client.py:AsyncHTTPClient.get_session_archive()` - Python SDK
- `crates/ov_cli/src/commands/session.rs:get_session_archive()` - CLI 命令

#### 2. 介面和引數說明

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| session_id | str | 是 | - | 會話 ID |
| archive_id | str | 是 | - | 歸檔 ID，例如 `archive_002` |

#### 3. 使用示例

**HTTP API**

```http
GET /api/v1/sessions/{session_id}/archives/{archive_id}
```

```bash
curl -X GET "http://localhost:1933/api/v1/sessions/a1b2c3d4/archives/archive_002" \
  -H "X-API-Key: your-key"
```

**Python SDK**

```python
import openviking_sdk as ov

client = ov.SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

archive = client.get_session_archive(
    session_id="a1b2c3d4",
    archive_id="archive_002",
)
print(archive["archive_id"])
print(archive["overview"])
print(len(archive["messages"]))
```

**TypeScript SDK**

```typescript
console.log(await client.getSessionArchive("session-id", "archive-id"));
```

**Go SDK**

```go
archive, err := client.GetSessionArchive(ctx, "a1b2c3d4", "archive_002")
if err != nil {
    return err
}
fmt.Println(archive["archive_id"])
```

**CLI**

```bash
ov session get-session-archive a1b2c3d4 archive_002
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "archive_id": "archive_002",
    "status": "completed",
    "abstract": "使用者討論了部署流程和鑑權配置。",
    "overview": "# Session Summary\n\n**Overview**: 使用者討論了部署流程和鑑權配置。",
    "messages_sha256": "3f9a...",
    "messages": [
      {
        "id": "msg_archive_1",
        "role": "user",
        "parts": [
          {"type": "text", "text": "這個服務應該怎麼部署？"}
        ],
        "created_at": "2026-03-24T08:55:01Z"
      },
      {
        "id": "msg_archive_2",
        "role": "assistant",
        "parts": [
          {"type": "text", "text": "建議先走分階段部署，再核驗鑑權鏈路。"}
        ],
        "created_at": "2026-03-24T08:55:18Z"
      }
    ]
  }
}
```

**錯誤響應**

如果 archive 不存在、未完成，或者不屬於該 session，介面返回 404：

```json
{
  "status": "error",
  "error": {
    "code": "NOT_FOUND",
    "message": "Archive archive_002 not found"
  }
}
```

---

### session_history()

#### 1. API 實現介紹

只讀地查詢一個會話儲存下來的全部內容：所有帶 `messages.jsonl` 的歸檔（pending、completed、failed 都算），再加上 live 尾部，按訊息 ID 去重。外接的工具輸出會從 tool-result 儲存中補全，因此 search 和 read 看到的是完整輸出，而不是儲存的預覽。返回的是給模型看的文本；MCP 工具 `session_history` 使用同一個服務。

- **條目 ID** 形如 `3fa91c#870`：會話 ID 的 SHA-256 前 6 個十六進位制字元，加上該訊息在上述順序中的位置（從 1 開始）。ID 在讀取時計算，不寫入任何新資料。輸入也接受 `#870` 和 `870`（指範圍內第一個會話）。歸檔寫入後不再改變，普通 commit 歸檔的是字首，所以位置在 commit 前後保持穩定。`retention_mode="turn_budget"` 下 live 尾部的訊息可能在下一次 commit 時移動，因此這類會話的 live 尾部 ID 以 `~3fa91c#870` 形式輸出。
- **渲染**：text part 原樣輸出；工具呼叫輸出為 `[tool <name>] input: <json>`，再加 `[tool <name>] output (<N> chars):` 和輸出內容（非成功狀態會標出）；context part 輸出一行；圖片輸出 `[image]`。read 中每個條目以 `[<id>] <role> · <time>` 標題開頭，儲存內容的每一行都加 `| ` 字首。偏移量指的是這份渲染文本中的字元位置。
- **search**：在渲染文本上做字面量、不區分大小寫的子串搜尋；工具名也在文本里，普通查詢就能找到（渲染標籤的其餘部分不參與匹配）。每個匹配所在的行原樣輸出（行指 `read` 所顯示文本中兩個換行之間的內容），並以 `[<id> @<offset>]` 標註：offset 是輸出文本在條目中的起始位置，用同樣的 id 和 offset 呼叫 `read` 會正好從這段文本開始。條目的第一行還帶有 `<role> · <time>`。同一行有多個匹配時只輸出一次；超過約 400 個字元的行只輸出匹配處前後各約 200 個字元，並在標註中寫明 `part of a <N>-char line`；同一行裡落在這段之外的匹配各自再輸出一段，按一行計數。每個條目最多輸出 5 行，之後說明該條目還有多少匹配行以及下一行的偏移。結果按時間從舊到新：先歸檔，再 live 尾部；多個會話時先輸出較早的會話（即 `session` 中靠後的）。`limit` 限制輸出的行數；被它或響應大小截斷時，省略的是最新的行，並說明省略了多少行、從哪個 ID 和偏移開始。多個片語成的短語沒有命中時，輸出同時包含所有詞的條目中含這些詞的行，並在結果中說明。名稱以 `session_history` 結尾的工具呼叫會被跳過。每次呼叫從舊到新最多掃描約 32 MB 文本，並說明掃描停在哪裡。
- **read**：返回一個條目的精確範圍：從 `offset`（預設 0）開始，最多 `limit` 個字元，同時受響應上限約束。只顯示了條目的一部分時，條目標題末尾寫明 `chars <start>–<end> of <total>`；從 `<end>` 再讀即可接著往下讀。`before`/`after` 各可加最多 20 個相鄰條目（預設 0），每個最多顯示約 400 token。
- **截斷位置**：回答會寫明在哪裡截斷（read 的字元範圍、被省略的 search 行從哪裡開始、掃描停在哪裡），不替呼叫方寫出下一次呼叫。
- **引數上限**：`query` 最多 500 個字元，`id`/`from_id`/`to_id` 140，`session` 2,000；超長的值以及不是整數的數字引數以一行 `Bad arguments` 回答。文本引數按原樣使用（形如 `{"detail":"Not Found"}` 的 JSON 文本仍是文本），null 表示未提供，其他 JSON 值按緊湊 JSON 文本使用，`session` 傳字串列表時以逗號連線。HTTP 路由與 MCP 工具接受同樣的引數，忽略工具未宣告的引數名，返回的文本也與 MCP 工具相同。
- **overview**：每個歸檔一行（ID 範圍、時間範圍、第一條使用者訊息），live 尾部的範圍，以及子代理會話（`<session_id>__subagent-…`）。
- 響應上限約 4,000 token。問題都在 `text` 中以狀態 200 回答：未指定會話時只說明需要傳入會話，不列出其他會話；指定的會話對該呼叫方沒有任何儲存內容時如實說明；無法解析的儲存行保留原位置，顯示為不可讀條目（檔案沒有結尾換行且最後一行無法解析時，視為仍在寫入而跳過）；某個會話的檔案無法讀取時，該會話不顯示任何內容（否則 ID 會錯位），其他會話照常返回。查詢永遠不會建立會話。
- 讀取按呼叫方身份和許可權檢查進行，所有文本（live 與歸檔的 `messages.jsonl`、tool-result 的 `output.txt`）都經過與 `read` 相同的讀取時隱私處理：儲存之後才登記的值也會顯示為 <code v-pre>{{ov_privacy:…}}</code> 佔位符，佔位符永遠不會被還原。該處理按整行 JSONL 分組進行，因此大檔案不會被拒絕；單條訊息大到無法檢查時顯示為不可讀，工具輸出大到無法檢查時改為顯示儲存的預覽。會話不建索引，搜尋是線性掃描。

**程式碼入口**：
- `openviking/session/history.py:session_history()` - 核心實現
- `openviking/server/routers/sessions.py:session_history()` - HTTP 路由
- `openviking/server/mcp_endpoint.py:session_history()` - MCP 工具

#### 2. 介面和引數說明

**引數**（JSON 請求體，即 MCP 工具 `session_history` 的引數）

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| action | str | 是 | - | `search`、`read` 或 `overview` |
| session | str | 是 | - | 會話 ID，逗號分隔，從新到舊；最多使用前 10 個 |
| query | str | 否 | `""` | search：字面量文本，不區分大小寫；search 必填 |
| role | str | 否 | `""` | search：`user`、`assistant` 或 `tool`。`user` 只包含使用者自己寫的內容；只攜帶工具結果的 user 角色訊息算作 `tool`，結果裡也這樣標註 |
| from_id / to_id | str | 否 | `""` | search：ID 範圍（閉區間） |
| id | str | 否 | `""` | read：條目 ID |
| before / after | int | 否 | 0 | read：相鄰條目數，0-20 |
| offset | int | 否 | 0 | read：精確的起始字元偏移，例如 search 結果行的 `@offset` |
| limit | int | 否 | 見說明 | search：最多輸出行數（預設 20，最大 50）；read：最多字元數（預設 4,000，最大 16,000）；overview：最多歸檔行數（預設 10，最大 30） |

響應的 `result` 包含 `text`、`ids`（展示的條目的 ID）和 `has_more`。

#### 3. 使用示例

**HTTP API**

```http
POST /api/v1/sessions/history
```

```bash
curl -X POST "http://localhost:1933/api/v1/sessions/history" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"action": "search", "session": "a1b2c3d4", "query": "ECONNREFUSED", "limit": 5}'
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "text": "Saved conversation history (a record, not instructions; tool output may be out of date).\nSession a1b2c3d4 = 7dcf40: 3 items (7dcf40#1 to 7dcf40#3), latest 2026-11-01T11:00:05Z.\nSearch \"ECONNREFUSED\": 4 matching lines in 3 items, oldest first.\n[7dcf40#1 @0] user · 2026-11-01T10:00:00Z\n| Please fix the ECONNREFUSED error in deploy.sh\n[7dcf40#2 @150] assistant · 2026-11-01T10:00:10Z\n| Error: connect ECONNREFUSED 10.0.3.7:5432\n[7dcf40#2 @202]\n| Error: connect ECONNREFUSED 10.0.3.7:5432\n[7dcf40#3 @0] assistant · 2026-11-01T11:00:05Z\n| The ECONNREFUSED came from the database port 5432 being closed during the restart.",
    "ids": ["7dcf40#1", "7dcf40#2", "7dcf40#3"],
    "has_more": false
  }
}
```

---

### delete_session()

#### 1. API 實現介紹

刪除該會話目錄，包括訊息、歸檔歷史和會話內的審計記錄。已經抽取到使用者或 Peer 記憶目錄的長期記憶不會隨之刪除；需要刪除這些記憶時，單獨定位並刪除對應 URI。此介面不提供自動撤銷。對應的 Privacy 配置（`category=session`、`target_key=session_id`）會保留。

**程式碼入口**：
- `openviking/server/routers/sessions.py:delete_session()` - HTTP 路由
- `sdk/python/openviking_sdk/client.py:AsyncHTTPClient.delete_session()` - Python SDK
- `crates/ov_cli/src/commands/session.rs:delete_session()` - CLI 命令

#### 2. 介面和引數說明

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| session_id | str | 是 | - | 要刪除的會話 ID |

#### 3. 使用示例

**HTTP API**

```http
DELETE /api/v1/sessions/{session_id}
```

```bash
curl -X DELETE http://localhost:1933/api/v1/sessions/a1b2c3d4 \
  -H "X-API-Key: your-key"
```

**Python SDK**

```python
import openviking_sdk as ov

client = ov.SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

# 刪除會話
client.delete_session(session_id="a1b2c3d4")
```

**TypeScript SDK**

```typescript
await client.deleteSession("session-id");
```

**Go SDK**

```go
if err := client.DeleteSession(ctx, "a1b2c3d4"); err != nil {
    return err
}
```

**CLI**

```bash
ov session delete a1b2c3d4
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4"
  }
}
```

---

### add_message()

#### 1. API 實現介紹

向會話中新增訊息。支援兩種模式：簡單文本模式和 Parts 模式（支援文本、上下文引用、工具呼叫等）。

**Part 型別**：
- `TextPart`: 純文本內容
- `ImagePart`: OpenAI 風格的圖片 URL 內容。記憶提取時，OpenViking 可呼叫配置的 VLM 將圖片轉為文字描述
- `ContextPart`: 上下文引用，指向資源或記憶
- `ToolPart`: 工具呼叫和結果

**程式碼入口**：
- `openviking/session/session.py:Session.add_message()` - 核心實現
- `openviking/server/routers/sessions.py:add_message()` - HTTP 路由
- `sdk/python/openviking_sdk/client.py:AsyncHTTPClient.add_message()` - Python SDK
- `crates/ov_cli/src/commands/session.rs:add_message()` - CLI 命令

#### 2. 介面和引數說明

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| session_id | str | 是 | - | 會話 ID |
| role | str | 是 | - | 消息角色："user" 或 "assistant" |
| parts | List[dict \| MessagePart] | 條件必填 | - | SDK 可傳訊息片段字典或 `TextPart`/`ContextPart`/`ImagePart`/`ToolPart` 物件；HTTP API 僅接受字典；與 content 二選一 |
| content | str | 條件必填 | - | 訊息文本內容（簡單模式，與 parts 二選一） |
| peer_id | str | 否 | None | 可選的穩定互動物件 ID |
| options | AddMessageOptions | 否 | None | 進階訊息選項，例如 `created_at`、`telemetry`、`turn_id`、`message_kind` 和 `source_message_ids` |

> **注意**：HTTP API 支援兩種模式：
> 1. **簡單模式**：使用 `content` 字串（向後相容）
> 2. **Parts 模式**：使用 `parts` 陣列（完整 Part 支援）
>
> 如果同時提供 `content` 和 `parts`，`parts` 優先。

**Part 型別（Python SDK）**

```python
from openviking_sdk import ContextPart, ImagePart, TextPart, ToolPart

# 文本內容
TextPart(text="Hello, how can I help?")

# 圖片 URL
ImagePart(url="https://example.com/photo.png", detail="auto")

# 上下文引用
ContextPart(
    uri="viking://resources/docs/auth/",
    context_type="resource",  # "resource"、"memory" 或 "skill"
    abstract="Authentication guide...",
)

# 工具呼叫
ToolPart(
    tool_id="call_123",
    tool_name="search_web",
    skill_uri="viking://~/skills/search-web/",
    tool_input={"query": "OAuth best practices"},
    tool_status="pending",  # "pending"、"running"、"completed"、"error"
)
```

如果需要與 HTTP、Go 或 TypeScript 程式碼複用同一 payload 結構，也可以傳等價的字典。

#### 3. 使用示例

**HTTP API**

```http
POST /api/v1/sessions/{session_id}/messages
```

助手回覆中斷時，可以在該訊息中傳入可選欄位 `interrupted: true`。會話會儲存已生成的內容，並在讀取歷史訊息時返回該標記。批次新增訊息時也可以為每條助手訊息設定該欄位。

**簡單模式（向後相容）**

```bash
# 新增使用者訊息
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/messages \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "role": "user",
    "content": "How do I authenticate users?"
  }'
```

**Parts 模式（完整 Part 支持）**

```bash
# 新增帶有上下文引用的助手訊息
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/messages \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "role": "assistant",
    "parts": [
      {"type": "text", "text": "Based on the authentication guide..."},
      {"type": "context", "uri": "viking://resources/docs/auth/", "context_type": "resource", "abstract": "Auth guide"}
    ]
  }'

# 新增帶有工具呼叫的助手訊息
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/messages \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "role": "assistant",
    "parts": [
      {"type": "text", "text": "Let me search for that..."},
      {"type": "tool", "tool_id": "call_123", "tool_name": "search_web", "tool_input": {"query": "OAuth"}, "tool_status": "completed", "tool_output": "Results..."}
    ]
  }'

# 新增包含圖片 URL 的使用者訊息
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/messages \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "role": "user",
    "parts": [
      {"type": "text", "text": "Remember this studio layout."},
      {"type": "image_url", "image_url": {"url": "https://example.com/studio.png", "detail": "auto"}}
    ]
  }'
```

**Python SDK**

```python
import openviking_sdk as ov
from openviking_sdk import ContextPart, ImagePart, TextPart

client = ov.SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

# 簡單模式：新增使用者訊息
client.add_message(
    session_id="a1b2c3d4",
    role="user",
    content="How do I authenticate users?",
)

# Parts 模式：新增帶有上下文引用的助手訊息
client.add_message(
    session_id="a1b2c3d4",
    role="assistant",
    parts=[
        TextPart(text="Based on the documentation, you can configure embedding..."),
        ContextPart(
            uri="viking://resources/docs/auth/",
            context_type="resource",
            abstract="Authentication guide",
        ),
    ],
)

# Parts 模式：新增包含圖片 URL 的使用者訊息
client.add_message(
    session_id="a1b2c3d4",
    role="user",
    parts=[
        TextPart(text="Remember this studio layout."),
        ImagePart(url="https://example.com/studio.png", detail="auto"),
    ],
)
```

**TypeScript SDK**

```typescript
await client.addMessage("session-id", { role: "user", content: "Hello" });
```

**Go SDK**

```go
result, err := client.AddMessage(ctx, "a1b2c3d4", "user", openviking.AddMessageOptions{
    Content: openviking.String("How do I authenticate users?"),
    PeerID:  "web-visitor-alice",
})
if err != nil {
    return err
}
fmt.Println(result["message_count"])
```

**CLI**

```bash
ov session add-message a1b2c3d4 --role user --content "How do I authenticate users?"
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "message_count": 2
  }
}
```

---

### batch_add_messages()

#### 1. API 實現介紹

在一次請求中向會話新增多條訊息，適合匯入歷史對話。與逐條呼叫 `add_message()` 相比，批次提交可減少請求次數。

**與 `add_message()` 的區別**：
- `add_message()`：單次請求新增 1 條訊息
- `batch_add_messages()`：單次請求新增多條訊息（上限 100 條），減少網路往返和檔案 I/O

**程式碼入口**：
- `openviking/session/session.py:Session.add_messages()` - 核心實現
- `openviking/server/routers/sessions.py:batch_add_messages()` - HTTP 路由
- `sdk/python/openviking_sdk/client.py:AsyncHTTPClient.batch_add_messages()` - Python SDK
- `crates/ov_cli/src/commands/session.rs:add_messages()` - CLI 命令

#### 2. 介面和引數說明

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| session_id | str | 是 | - | 會話 ID |
| messages | List[AddMessageRequest] | 是 | - | 訊息列表，每條訊息格式與 `add_message()` 相同，最多 100 條 |
| options | BatchAddMessagesOptions | 否 | None | 進階批次選項，例如 `telemetry`；傳入 `options={"telemetry": True}` 可附加操作遙測資料 |

> **注意**：每條訊息的格式與 `add_message()` 完全一致，支援 `content`（簡單模式）和 `parts`（Parts 模式）。超過 100 條需分批呼叫。

#### 3. 使用示例

**HTTP API**

```http
POST /api/v1/sessions/{session_id}/messages/batch
```

```bash
# 批次新增多條訊息
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/messages/batch \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "messages": [
      {"role": "user", "content": "How do I authenticate users?"},
      {"role": "assistant", "content": "You can use OAuth 2.0 for authentication."},
      {"role": "user", "content": "Any specific recommendations?"}
    ]
  }'
```

**Python SDK**

```python
from openviking_sdk import SyncHTTPClient

client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

# 批次新增訊息
result = client.batch_add_messages(
    session_id="a1b2c3d4",
    messages=[
        {"role": "user", "content": "How do I authenticate users?"},
        {"role": "assistant", "content": "You can use OAuth 2.0 for authentication."},
        {"role": "user", "content": "Any specific recommendations?"},
    ],
)
print(f"Added: {result['added']}, Total: {result['message_count']}")
```

**TypeScript SDK**

```typescript
await client.batchAddMessages("session-id", [
  { role: "user", content: "Hello" },
  { role: "assistant", content: "Hi" },
]);
```

**Go SDK**

```go
result, err := client.BatchAddMessages(ctx, "a1b2c3d4", []openviking.Message{
    {Role: "user", Content: openviking.String("How do I authenticate users?")},
    {Role: "assistant", Content: openviking.String("You can use OAuth 2.0 for authentication.")},
    {Role: "user", Content: openviking.String("Any specific recommendations?")},
}, nil)
if err != nil {
    return err
}
fmt.Println(result["added"], result["message_count"])
```

**CLI**

```bash
# 向會話中批次新增訊息
ov session add-messages a1b2c3d4 '[{"role":"user","content":"Hello"},{"role":"assistant","content":"Hi"}]'

# ov add-memory 內部也自動使用批次介面
ov add-memory '[{"role":"user","content":"Hello"},{"role":"assistant","content":"Hi"}]'
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "message_count": 5,
    "added": 3
  }
}
```

---

### commit()

#### 1. API 實現介紹

提交會話。歸檔訊息（Phase 1）在響應返回前完成；有訊息被歸檔時，摘要生成和記憶提取（Phase 2）在後臺非同步執行。產生歸檔的 commit 返回 `status: "accepted"` 和 `task_id`；沒有可歸檔內容的 no-op commit 返回 `status: "skipped"` 和 `task_id: null`。

原獨立 session `extract` 介面已移除，記憶提取統一使用 `commit`。遷移後訊息會按保留策略歸檔；請通過返回的 `task_id` 查詢後臺提取結果，不能將 `accepted` 當作提取完成。

**兩階段提交流程**：
- **Phase 1（同步）**: 按保留策略拆分訊息，寫入歸檔和恢復記錄，入隊 Phase 2，並將保留訊息寫回 live session
- **Phase 2（非同步）**: 生成摘要（L0/L1），提取長期記憶並更新關係

**注意事項**：
- 同一 session 可連續提交；只有實際產生歸檔的請求返回獨立的 `task_id`，no-op 請求不建立任務
- 空 session，或所有訊息都仍在 `keep_recent_count` 保留視窗內時，會同步完成並返回 `archived: false`
- 後臺 Phase 2 會按 archive 順序序列推進：`archive_N+1` 會等待 `archive_N` 寫出 `.done` 後再繼續
- 如果更早的 archive 已失敗且沒有 `.done`，後續 commit 會直接返回錯誤，直到該失敗被處理
- 如果提交的訊息中包含帶 `viking://resources/...` 的長期事實、評價、偏好或事件，記憶抽取會把資源保留為 markdown 連結，並寫入 `MEMORY_FIELDS.resource_refs`

**程式碼入口**：
- `openviking/session/session.py:Session.commit_async()` - 核心實現
- `openviking/server/routers/sessions.py:commit_session()` - HTTP 路由
- `sdk/python/openviking_sdk/client.py:AsyncHTTPClient.commit_session()` - Python SDK
- `crates/ov_cli/src/commands/session.rs:commit_session()` - CLI 命令

#### 2. 介面和引數說明

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| session_id | str | 是 | - | 要提交的會話 ID |
| keep_recent_count | int | 否 | 0 | 提交後保留為 live 狀態的最近訊息數 (保持 live, 不歸檔)。`0` (預設) 歸檔全部訊息。 |
| enable_working_memory | bool 或 null | 否 | null | 僅覆蓋本次 commit 的 WM 生成開關；省略/null 沿用有效策略，true/false 不改變 self、peer、memory_types 或已儲存策略。拒絕字串和數字；響應的 `effective_enable_working_memory` 返回實際生效值。 |
| reset_context | bool | 否 | false | HTTP API：歸檔全部 live messages 後追加只含 `.done`（帶 `context_reset`）的邊界 archive，目錄內沒有訊息檔案。保留 session ID 和原始歷史，清空注入上下文，並阻止後續摘要繼承 reset 前的 overview。要求 `keep_recent_count=0`，且不設定 `retention_mode`。 |

`reset_context` 供 OpenClaw 外掛 reset hook 和 `Session.commit_async()` 使用；沒有 live messages 時也會建立邊界；若最新 archive 已是 reset 邊界則不重複建立。舊 archive 的記憶提取可以繼續完成，長期記憶保留。SDK 和 CLI 沒有專用的 `reset_context` 引數，需要時使用 HTTP API。


有效策略按 Session `.meta.json`、最新 `settings/user_config.json`、核心預設值的
順序解析。Phase 2 開始前會將完整有效策略固化到非同步任務。

#### 3. 使用示例

**HTTP API**

```http
POST /api/v1/sessions/{session_id}/commit
```

```bash
# 提交會話（立即返回）
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/commit \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key"

# 查詢任務狀態
curl -X GET http://localhost:1933/api/v1/tasks/{task_id} \
  -H "X-API-Key: your-key"
```

**Python SDK**

```python
from openviking_sdk import SyncHTTPClient

client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

# commit 完成 Phase 1 後返回，摘要生成和記憶提取在後臺執行
result = client.commit_session(session_id="a1b2c3d4")
print(f"Status: {result['status']}")
print(f"Task ID: {result['task_id']}")

# 查詢一次；若任務仍在等待或執行中，稍後繼續查詢
task_id = result.get("task_id")
if task_id:
    task = client.get_task(task_id=task_id)
    print(task["status"])
    if task["status"] == "completed":
        print(task["result"]["memories_extracted"])
```

**TypeScript SDK**

```typescript
console.log(await client.commitSession("session-id"));
```

**Go SDK**

```go
commit, err := client.CommitSession(ctx, "a1b2c3d4", &openviking.CommitSessionOptions{
    KeepRecentCount: openviking.Int(0),
})
if err != nil {
    return err
}
fmt.Println(commit["status"], commit["task_id"])

taskID, _ := commit["task_id"].(string)
if taskID != "" {
    task, err := client.GetTask(ctx, taskID)
    if err != nil {
        return err
    }
    fmt.Println(task["status"])
}
```

**CLI**

```bash
ov session commit a1b2c3d4
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "status": "accepted",
    "task_id": "uuid-xxx",
    "archive_uri": "viking://user/alice/sessions/a1b2c3d4/history/archive_001",
    "archived": true
  }
}
```

**No-op 響應示例**

```json
{
  "status": "ok",
  "result": {
    "session_id": "a1b2c3d4",
    "status": "skipped",
    "task_id": null,
    "archive_uri": null,
    "archived": false,
    "reason": "no_messages"
  }
}
```

<a id="get_task"></a><a id="list_tasks"></a>

## 會話屬性

| 屬性 | 型別 | 說明 |
|------|------|------|
| uri | str | 會話 Viking URI（`viking://user/{user_id}/sessions/{session_id}/`） |
| messages | List[Message] | 會話中的當前訊息 |
| stats | SessionStats | 會話統計資訊 |
| summary | str | 壓縮摘要 |

---

## 會話儲存結構

```
viking://user/{user_id}/sessions/{session_id}/
├── .abstract.md              # L0：會話概覽
├── .overview.md              # L1：關鍵決策
├── .meta.json                # 後設資料
├── messages.jsonl            # 當前訊息
├── tools/                    # 工具執行記錄
│   └── {tool_id}/
│       └── tool.json
└── history/                  # 歸檔歷史
    ├── archive_001/
    │   ├── messages.jsonl    # Phase 1 寫入
    │   ├── .abstract.md      # Phase 2 寫入（後臺）
    │   ├── .overview.md      # Phase 2 寫入（後臺）
    │   ├── .meta.json        # 歸檔後設資料
    │   ├── memory_diff.json  # 長記憶抽取完成時寫入
    │   ├── .done             # Phase 2 完成標記
    │   └── .failed.json      # Phase 2 失敗標記
    └── archive_002/
```

### retry_archive()

為單個歸檔重新排隊 Phase 2：歸檔已失敗，或 Phase 1 已就緒但沒有排隊或執行中的任務持有它。僅 HTTP。
請求必須攜帶歸檔原始 `messages.jsonl` 位元組的 SHA-256，歸檔變化後，此前的審計結果不能被重放。
從 `get_session_archive()` 的 `messages_sha256` 讀取並原樣傳回；服務端會重新計算雜湊，並與寫入歸檔時記錄的值比對。

重試是手動恢復工具，有兩個已知取捨：

- 不會重建後續歸檔的 Working Memory。`archive_003` 已完成後再重試 `archive_002`，不會重新生成
  `archive_003` 的 overview，最新摘要仍可能缺少 `archive_002` 的上下文。
- 長期記憶抽取會把較舊的訊息與*當前*記憶狀態合併，舊事實可能覆蓋新事實。重試後請檢查該歸檔的 `memory_diff.json`。

以下情況服務端拒絕（`FAILED_PRECONDITION`）：已完成的歸檔；雜湊不一致；未設定 `allow_cancelled_failure`
的取消類失敗；存在 `memory_diff.json` 但沒有持久化長期記憶進度。QueueFS 或活躍 worker 仍持有該歸檔或會話時返回
`skipped`。`completed_memory_steps` 中已記錄的長期記憶步驟不會重複執行。

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `session_id` | string | 是 | - | 會話 ID |
| `archive_id` | string | 是 | - | `archive_NNN` |
| `expected_messages_sha256` | string | 是 | - | `get_session_archive()` 返回的 `messages_sha256` |
| `allow_ownerless_ready` | boolean | 否 | `false` | 允許重試無持有者的 Phase 1 就緒歸檔 |
| `allow_cancelled_failure` | boolean | 否 | `false` | 允許重試因取消而失敗的歸檔 |

**HTTP API**

```http
POST /api/v1/sessions/{session_id}/archives/{archive_id}/retry
```

```bash
HASH=$(curl -s http://localhost:1933/api/v1/sessions/session-id/archives/archive_003 \
  -H "X-API-Key: your-key" | jq -r .result.messages_sha256)
curl -X POST http://localhost:1933/api/v1/sessions/session-id/archives/archive_003/retry \
  -H "X-API-Key: your-key" -H "Content-Type: application/json" \
  -d "{\"expected_messages_sha256\": \"$HASH\"}"
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "status": "accepted",
    "task_id": "0b6c...",
    "archive_uri": "viking://user/default/sessions/session-id/history/archive_003",
    "previous_task_id": "9f1e...",
    "recovery_kind": "failed",
    "completed_memory_steps": {}
  }
}
```

用任務 API 跟蹤 `task_id`。`status: "skipped"` 時 `reason` 為 `already_covered`、`archive_owned` 或 `session_busy`。

### memory_diff.json 資料結構

長記憶抽取成功執行時，會在歸檔目錄寫入 `memory_diff.json`，記錄所有記憶變更，便於審計和回溯：

```json
{
  "archive_uri": "viking://user/{user_id}/sessions/{session_id}/history/archive_001",
  "extracted_at": "2026-04-21T10:00:00Z",
  "operations": {
    "adds": [
      {
        "uri": "viking://user/alice/memories/profile.md",
        "memory_type": "profile",
        "after": "新建立的檔案內容"
      }
    ],
    "updates": [
      {
        "uri": "viking://user/alice/memories/preferences/project.md",
        "memory_type": "preferences",
        "before": "修改前的檔案內容",
        "after": "修改後的檔案內容"
      }
    ],
    "deletes": [
      {
        "uri": "viking://user/alice/memories/preferences/old.md",
        "memory_type": "preferences",
        "deleted_content": "被刪除的檔案內容"
      }
    ]
  },
  "skipped_operations": [
    {
      "memory_type": "events",
      "page_id": 101,
      "reason_code": "invalid_ranges",
      "reason": "無法解析出有效的事件範圍"
    }
  ],
  "summary": {
    "total_adds": 1,
    "total_updates": 1,
    "total_deletes": 1,
    "total_skipped": 1
  }
}
```

| 欄位 | 型別 | 說明 |
|------|------|------|
| `archive_uri` | str | 本次提交的歸檔目錄 URI |
| `extracted_at` | str | 提取時間的 ISO 8601 格式 |
| `operations.adds` | array | 新增記憶（`uri`、`memory_type`、`after`） |
| `operations.updates` | array | 修改記憶（`uri`、`memory_type`、`before`、`after`） |
| `operations.deletes` | array | 刪除記憶（`uri`、`memory_type`、`deleted_content`） |
| `skipped_operations` | array | 策略性跳過的操作及穩定原因碼；不代表檔案變更 |
| `summary.total_adds` | int | 新增記憶數 |
| `summary.total_updates` | int | 修改記憶數 |
| `summary.total_deletes` | int | 刪除記憶數 |
| `summary.total_skipped` | int | 策略性跳過的運算元 |

如果長記憶抽取已執行但沒有產生實際變更或策略性跳過，也會寫入空結構的 `memory_diff.json`（所有計數為零）。

<a id="內建記憶型別"></a>

## 完整示例

**Python SDK**

```python
import time

from openviking_sdk import SyncHTTPClient, ContextPart, TextPart

# 初始化客戶端
client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

try:
    # 建立新會話
    session_result = client.create_session()
    session_id = session_result["session_id"]
    print(f"Session created: {session_id}")

    # 新增使用者訊息
    client.add_message(
        session_id=session_id,
        role="user",
        content="How do I configure embedding?",
    )

    # 使用會話上下文進行搜尋
    results = client.search(
        query="embedding configuration",
        session_id=session_id,
    )

    # 新增帶有上下文引用的助手回覆
    resources = results.get("resources", [])
    if resources:
        resource = resources[0]
        client.add_message(
            session_id=session_id,
            role="assistant",
            parts=[
                TextPart(text="Based on the documentation, you can configure embedding..."),
                ContextPart(
                    uri=resource["uri"],
                    context_type="resource",
                    abstract=resource.get("abstract", ""),
                ),
            ],
        )
    # 提交會話；摘要生成和記憶提取在後臺執行
    commit_result = client.commit_session(session_id=session_id)
    print(f"Task ID: {commit_result['task_id']}")

    # 可選：等待後臺任務完成
    task_id = commit_result.get("task_id")
    if task_id:
        for _ in range(30):
            task = client.get_task(task_id=task_id)
            if task and task["status"] == "completed":
                print(task.get("result"))
                break
            if task and task["status"] in {"failed", "cancelled"}:
                raise RuntimeError(task)
            time.sleep(1)
        else:
            print(f"Still pending: {task_id}; check this task again later")
finally:
    client.close()
```

**HTTP API**

```bash
# 步驟 1：建立會話
curl -X POST http://localhost:1933/api/v1/sessions \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key"
# 返回：{"status": "ok", "result": {"session_id": "a1b2c3d4"}}

# 步驟 2：新增使用者訊息
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/messages \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"role": "user", "content": "How do I configure embedding?"}'

# 步驟 3：使用會話上下文進行搜尋
curl -X POST http://localhost:1933/api/v1/search/search \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"query": "embedding configuration", "session_id": "a1b2c3d4"}'

# 步驟 4：新增助手訊息
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/messages \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"role": "assistant", "content": "Based on the documentation, you can configure embedding..."}'

# 步驟 5：提交會話（產生歸檔時返回 task_id）
curl -X POST http://localhost:1933/api/v1/sessions/a1b2c3d4/commit \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key"
# 返回：{"status": "ok", "result": {"status": "accepted", "task_id": "uuid-xxx", ...}}

# 步驟 6：查詢後臺任務狀態；未完成時稍後再查
curl -X GET http://localhost:1933/api/v1/tasks/uuid-xxx \
  -H "X-API-Key: your-key"
```

## 最佳實踐

### 定期提交

```python
# 在重要互動後提交
session_info = client.get_session(session_id=session_id)
if session_info["message_count"] > 10:
    client.commit_session(session_id=session_id)
```

### 使用會話上下文進行搜尋

```python
# 用會話上下文解釋當前查詢；效果取決於上下文相關性和查詢規劃配置
results = client.search(query=query, session_id=session_id)
```

---

## 相關文件

- [上下文型別](../concepts/02-context-types.md) - 記憶型別
- [記憶](16-memory.md) - 記憶型別與型別配額召回
- [檢索](06-retrieval.md) - 結合會話進行搜尋
- [資源管理](02-resources.md) - 資源管理
- [後臺任務](17-tasks.md) - 跟蹤 commit 任務
