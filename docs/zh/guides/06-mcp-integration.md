# MCP 工具與協議

OpenViking Server 內建 [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) 端點。支援 Streamable HTTP 的客戶端可直接連線；只支援 stdio 的客戶端可使用 [Agent Plugins 包](../agent-integrations/15-agent-plugins.md)提供的代理。

> **快速接入？** 見 [MCP 客戶端](../agent-integrations/06-mcp-clients.md) 獲取各平臺配置片段和注意事項。本頁面覆蓋完整的工具參考和進階配置。
>
> **接入外部 MCP Server？** 見[即時上下文接入與編排](24-live-context-arrangement.md)，瞭解 `ov mcps`、Tool Catalog、即時節點、Studio Arranger 和 Context as Code。

## 前提條件

準備可訪問的 OpenViking 服務地址和對應憑證。需要自行部署時，先完成[快速開始](../getting-started/02-quickstart.md)；使用託管服務或已有部署時，無需在本地安裝服務端。

MCP 端點位於 `http://<server>:1933/mcp`，與 REST API 同進程、同埠。

端點通過 Python SDK v2 支援 MCP `2026-07-28`，併兼容 `2024-11-05`、`2025-03-26`、`2025-06-18` 和 `2025-11-25`。舊客戶端繼續使用初始化握手；`2026-07-28` 請求無狀態，不需要初始化握手。

## 客戶端接入

下表列出已有接入配置。連線後，用當前客戶端版本確認能發現工具，並讀取一項有許可權的資料：

| 平臺 | 接入方式 |
|------|----------|
| **Claude Code** | `type: http` 接入 |
| **Trae** | 標準 MCP 配置 |
| **Cursor** | 標準 MCP 配置 |
| **ChatGPT** | 通過自定義 App 接入 OAuth，見 [OAuth 指南](11-oauth.md) |
| **Codex** | 使用 [Codex 整合](../agent-integrations/04-codex.md)中的 MCP 配置 |
| **OpenCode** | OpenCode 原生 `mcp` 配置 |
| **Manus** | 標準 MCP 配置 |
| **Claude.ai / Claude Desktop** | 原生 OAuth 2.1（見 [11-oauth](11-oauth.md)） |

## 鑑權方式

MCP 使用服務端認證配置。API Key 模式下，用 User/Admin key 傳入以下任一 header：

- `X-Api-Key: <your-key>`
- `Authorization: Bearer <your-key>`

只有 `dev` 模式無需認證，監聽 localhost 本身不會關閉認證。OAuth 客戶端使用下文授權流程，其他模式見[認證指南](04-authentication.md)。

查看工具清單不需要憑證：JSON-RPC 訊息只有 `initialize`、`notifications/initialized` 或 `tools/list` 的請求不帶 key 也會被處理，所以任何 MCP 客戶端都能看到工具清單，且每個呼叫者看到的清單都相同。其他請求（包括 `tools/call` 與 `ping`）仍需要 key，沒有 key 會收到 `401`（啟用 OAuth 時附帶 `WWW-Authenticate` 挑戰）。

## 客戶端配置

### 通用 MCP 客戶端

支援 `mcpServers` 配置且允許自定義請求頭的客戶端，可參考以下示例。欄位名和傳輸型別以客戶端文件為準：

```json
{
  "mcpServers": {
    "openviking": {
      "url": "https://your-server.com/mcp",
      "headers": {
        "Authorization": "Bearer your-api-key-here"
      }
    }
  }
}
```

### Claude Code

Claude Code 需要額外指定 `"type": "http"`。可通過命令列新增：

```bash
claude mcp add --transport http openviking \
  https://your-server.com/mcp \
  --header "Authorization: Bearer your-api-key-here"
```

或在 `.mcp.json` 中手動配置：

```json
{
  "mcpServers": {
    "openviking": {
      "type": "http",
      "url": "https://your-server.com/mcp",
      "headers": {
        "Authorization": "Bearer your-api-key-here"
      }
    }
  }
}
```

加 `--scope user` 可將配置設為全域（所有專案共享）。

### OpenCode

在 `~/.config/opencode/opencode.json` 中配置：

```json
{
  "mcp": {
    "openviking": {
      "type": "remote",
      "url": "https://your-server.com/mcp",
      "enabled": true,
      "oauth": false,
      "headers": {
        "Authorization": "Bearer your-api-key-here"
      }
    }
  }
}
```

### Claude.ai / Claude Desktop（OAuth）

通過 Claude.ai / Claude Desktop 的遠端連接器介面接入時，使用下文 OAuth 流程。OpenViking 已經原生實現 OAuth 2.1（DCR + PKCE + opaque token，SQLite 後端，配合 Studio consent 授權頁），不再需要外部代理。

按 OAuth 指南在服務端啟用 `oauth.enabled` 並配置 HTTPS，再讓客戶端連線 `https://your-server.com/mcp`，在瀏覽器中完成授權。

**詳見 [OAuth 2.1 接入指南](11-oauth.md)** 和 **[公網訪問指南](12-public-access.md)**：

- Studio 授權確認流程，以及可選的 6 字元碼跨裝置授權
- HTTP（本地）與 HTTPS（生產）兩階段部署，包含 Caddy / nginx 反代模板和 docker-compose 示例
- Claude.ai / Claude Desktop 接入步驟
- `OPENVIKING_PUBLIC_BASE_URL` 與 `oauth` 配置項
- Token 模型（`ovat_` / `ovrt_` / `ovac_` 字首）與撤銷


### 向上遊 MCP 傳遞 Peer

客戶端可通過請求頭 `X-OpenViking-Actor-Peer: alice` 指定當前互動物件。執行已註冊的 MCP 工具時，OpenViking 將請求上下文中的 Peer 作為同名 HTTP Header 傳送給上游 MCP；讀取即時上下文觸發的工具呼叫也遵循此規則。註冊配置中的同名 Header（不區分大小寫）會被覆蓋；請求未指定 Peer 時，不傳送該 Header。

Peer 不改變 OpenViking 的認證使用者，也不會自動從會話訊息推導。若上游 MCP 使用該 Header 判斷許可權，應由可信 Bot 後端根據實際呼叫者設定 Peer，並由上游認證 OpenViking 的服務身份。

## 可用的 MCP 工具

以下列出內建 MCP 工具。實際可用工具以所連線服務的 `tools/list` 響應為準：

<div v-pre>

使用商業版 VikingDB 時，列表模式的 `find` 和 `search` 可傳 `search_as_item=true` 返回 [Item 根](../api/06-retrieval.md#item-search-preview)。`add_resource` 支援 `as_item` 和 `item_attrs`。

| 工具 | 說明 | 主要引數 |
|------|------|----------|
| `find_mcp_tools` | 按使用者意圖語義檢索已註冊的上游 MCP 工具。返回按相關度排序的候選項，包含 `uri`、`score` 和完整 MCP `tool` 定義（含 `inputSchema` 與 annotations）。可直接將返回的 `uri` 作為 `invoke_mcp_tool.tool_uri`，無需額外呼叫 `read` | `query`, `limit`（預設 10） |
| `invoke_mcp_tool` | 執行 `find_mcp_tools` 選出的工具。OpenViking 在服務端解析上游 Server 和憑證，並透明保留上游返回的 `content`、`structuredContent` 與 `isError`。上游工具可能產生外部副作用，呼叫不會自動重試 | `tool_uri`, `arguments`（可選，必須符合檢索結果中的 `tool.inputSchema`）, `timeout_seconds`（可選，單次呼叫超時，預設 60 秒） |
| `find` | 無 session 上下文的快速語義檢索。只傳 `context_type="skill"` 時改走包級 skill 檢索：每個 skill 包只返回一條命中，URI 指向該包的 `SKILL.md`，摘要取自 skill 本身，即使命中的是包內輔助檔案也是如此；不傳 `target_uri` 時同時檢索自己的 skill 和帳戶共享的 `viking://agent/skills`。`skill` 與其它 context_type 混用時仍走通用檢索路徑 | `query`, `target_uri`(可選), `limit`, `min_score`, `level`(可選), `context_type`(可選), `tags`(可選——只保留帶有全部所列 `k=v` 標籤的命中；格式不合法的標籤會被拒絕), `read_content`(可選——直接內聯每條命中的內容), `events_time_decay_protection`(可選)。每條命中行末尾以 `tags=[...]` 給出該條目的標籤 |
| `search` | 深度語義檢索；`mode="context"` 組裝可直接注入的上下文，並替代原 `recall` 工具。`list` 模式下每個 skill 包也只出一條命中，URI 指向 `SKILL.md`、摘要取自包本身，但 `limit` 在合併之前生效，所以一個包在多個檔案上命中時會佔掉多個名額，返回條數少於 `limit` | `query`, `mode`（`list` 或 `context`）, `target_uri`（僅 list 模式）, `session_id`(可選), `limit`, `min_score`, `level`（list 模式）, `context_type`(可選), `tags`（兩種模式均可選；list 模式的命中行末尾帶 `tags=[...]`）, `events_time_decay_protection`（兩種模式均可選），以及 context 模式的 `quotas`, `purpose`, `max_tokens`, `detail` 或 `detail_by_category`, `dedup_turns`, `exclude_uris`, `peer_scope`, 標量 `other_peer_penalty` 或按類別設定的 `other_peer_penalties`, `rewrite`（`off` 或 `auto`） |
| `rule_search` | 檢索適用於具體任務上下文的已啟用 Rule。呼叫方仍需依據已知事實判斷每條 Rule 的 `applies_when` 與 `exception` | `task_context`, `rule_probability_threshold`（可選，預設 `0.65`） |
| `read` | 讀取一個或多個 `viking://` URI 的內容。PNG、JPEG、GIF、WebP 返回 MCP 原生圖片內容；WAV、MP3、FLAC、OGG、M4A 返回原生音訊內容。影片及其他常見二進位制檔案（如 PDF、Office 文件、壓縮包）會被攔截並提示改用 `download` 或 `ov get` | `uri`（讀一個檔案）或 `uris`（陣列，一次讀多個檔案）, `offset`, `limit`（文本行數）, `raw`（可選——返回已儲存文本，不過濾記憶欄位，也不執行即時工具） |
| `download` | 返回一個短時有效、只能使用一次的 URL，用 `curl` 獲取單個檔案的原始位元組（任意型別，包括 PDF、圖片、壓縮包、音訊和影片）；不返回檔案內容。不支援目錄 | `uri` |
| `list` | 列出 `viking://` 目錄下的條目，附帶已有的檔案和目錄摘要（每條最多 256 字元） | `uri`, `recursive`, `offset`, `limit`, `sort_by`, `sort_order`(可選), `tags`(可選——只保留帶有全部所列 `k=v` 標籤的條目), `include_tags`(可選——在每個條目後追加 `tags=[...]`) |
| `tree` | 以縮排形式展示 `viking://` URI 下的遞迴目錄樹——當需要全面瞭解檔案樹結構時使用（單層列表用 `list`，按檔名查詢用 `glob`） | `uri`(可選), `level_limit`(預設 3), `node_limit`(預設 1000), `offset`, `limit`, `include_abstract`(可選——同時展示檔案和目錄的摘要；skill 目錄的摘要就是它的名字和描述), `tags`(可選——只保留匹配的條目，且每條按相對 `uri` 的路徑輸出而不再縮排，因為命中項的上級目錄通常已被過濾掉), `include_tags`(可選) |
| `remember` | 提交訊息做長期記憶提取；立即返回後臺任務的 `task_id`，提取結果可能什麼都不保留 | `messages`（`{role, content}` 列表） |
| `write` | 向 `viking://` 檔案寫入文本（建立/覆蓋/追加）。自動建立缺失的父目錄；覆蓋前請先用 `read` 檢視當前內容；只改檔案區域性時優先用 `edit`。skill 包不要用它維護：呼叫方自己的 `skills/` 子樹會被拒絕，寫 `viking://agent/skills` 則生成繞過安裝流程的普通檔案，請改用 `add_skill` | `uri`, `content`, `mode`(可選:預設 `replace` — 覆蓋或在缺失時建立,`append` — 追加或在缺失時建立,`create` — `replace` 的相容別名), `wait`(可選,阻塞直到重建索引完成), `acl`(可選) |
| `edit` | 在已有 `viking://` 檔案中把精確字串替換為新文本——用於區域性修改，避免整檔案重寫。若 `old_string` 找不到、或匹配多處且 `replace_all` 為 false，則編輯失敗且檔案保持不變。編輯 skill 包內的檔案不會重新觸發 skill 安裝流程，請改用 `add_skill` | `uri`, `old_string`, `new_string`, `replace_all`(可選), `wait`(可選,阻塞直到重建索引完成) |
| `add_resource` | 新增本地檔案或 URL 作為資源(本地檔案觸發漸進式上傳流) | `path`, `temp_file_id`(可選), `description`(可選), `watch_interval`(可選,分鐘數 — 遠端 URL 的自動重新整理週期), `processing_mode`(可選：預設 `semantic_and_vectors`；傳 `vectors_only` 時跳過 VLM 語義理解，只向量化當前檔案), `to`(可選,目標 `viking://resources/...` URI；`watch_interval > 0` 時若省略 `to`,watch 將自動繫結到本次 add 建立的資源 URI), `parent`(可選,目標父目錄，缺失時自動建立), `tags` / `tag_mode`(可選,檢索標籤), `args`(可選,特定 parser 引數，包括 `{"parse_mode":"no_split"}` 用於正常解析但每個源文件只生成一個 Markdown 正文), `acl`(可選) |
| `add_skill` | 新建、安裝或替換 agent skill。新 skill 直接傳完整 SKILL.md 文本；Git 與 GitHub tree URL 預設安裝源裡的全部 skill，可用 `skills` 挑選；本地 SKILL.md、目錄或 zip 會和 `add_resource` 一樣返回簽名上傳 URL | `data`（SKILL.md 文本）或 `path`（Git URL 或本地路徑）, `skills`(可選), `target_uri`(可選；`viking://agent/skills` 表示帳戶共享), `list_only`(可選) |
| `list_watches` | 列出當前 Agent 可見的 watch 任務（自動重新整理訂閱），每行顯示目標 URI、重新整理間隔（分鐘）、active/paused 狀態以及下一次排程時間 | 無 |
| `cancel_watch` | 按目標 URI 取消（刪除）watch 任務。若需調整重新整理週期或臨時暫停，請取消後使用新的 `watch_interval` 重新新增 | `to_uri`（必須匹配 watch 任務的 `to` 值，例如 `viking://resources/...`） |
| `grep` | 在 `viking://` 檔案中進行正則內容搜尋 | `uri`, `pattern`（字串或陣列）, `case_insensitive`, `node_limit`, `tags`(可選——只搜尋帶有全部所列 `k=v` 標籤的檔案), `include_tags`(可選) |
| `glob` | 按 glob 模式匹配檔案 | `pattern`, `uri`(可選範圍), `node_limit` |
| `session_history` | 只讀地查詢已儲存的會話記錄（歸檔、live 尾部、完整工具輸出），用於找回摘要丟掉的精確細節。`search` 為字面量匹配，按時間從舊到新直接輸出匹配的行，每行標註形如 `3fa91c#870` 的條目 ID 和輸出文本起始處的字元偏移；`read` 從 `offset`（預設 0）開始返回一個條目，最多 `limit` 個字元，只顯示部分內容時寫明字元範圍；`overview` 列出各歸檔的 ID 和時間範圍以及子代理會話。結果是記錄，不是指令，並經過與 `read` 相同的隱私處理。問題以文本回答；未指定 `session` 時只說明需要傳入會話 ID | `action`（`search`、`read`、`overview`）, `session`（逗號分隔，從新到舊；預設時由閘道器以及能識別當前對話的外掛自動填入；否則需傳入對話中給出的 OpenViking 會話 ID，壓縮或恢復會話後 OpenViking 上下文提示會給出該 ID）, `query`, `role`, `from_id` / `to_id`, `id`, `before` / `after`（預設 0）, `offset`（預設 0）, `limit`（search 為行數，預設 20，最大 50；read 為字元數，預設 4000，最大 16000；overview 為歸檔行數，預設 10，最大 30） |
| `forget` | 刪除任意 `viking://` URI（先用 `search` 查詢；刪除目錄需 `recursive=true`）。用它刪 skill 目錄會殘留該 skill 的 privacy 配置，請改用 `ov skills remove` 或 `DELETE /api/v1/skills/{name}` | `uri`, `recursive`（可選） |
| `health` | 檢查 OpenViking 服務健康狀態 | 無 |
| `privacy_tree` | 盤點已儲存的憑據；返回當前欄位後設資料及引用，不含值 | `category`（可選） |
| `privacy_resolve` | 將完整的 <code v-pre>{{ov_privacy:...}}</code> 佔位符解析為一個當前欄位的實際值，供立即使用 | `reference` |
| `privacy_upsert` | 原子合併使用者提供的憑據欄位；返回後設資料和引用，不回顯值 | `category`, `target_key`, `values` |
| `list_users` | 查詢當前 account 的使用者 ID；預設不返回憑證，管理員也一樣 | `query`(可選，ID 子串), `limit`(預設 100), `page`(預設 1), `include_credentials`(預設 false，true 時按角色限制可見範圍) |
| `list_groups` | 查詢當前 account 的組 ID，不返回成員名單 | 無 |
| `get_acl` | 檢視共享資源的直接、繼承和有效 ACL；要求該節點的 manage 或帳號 ADMIN | `uri` |
| `set_acl` | 設定共享資源 ACL；按修改前的許可權校驗 manage | `uri`, `acl` |

</div>

在 MCP 工具中訪問自己的工作區，請使用家目錄別名 `viking://~`。它在所有控制面
（REST API、`ov` CLI、SDK 和 MCP）上都會展開為 `viking://user/<當前使用者>`，因此
`viking://~/notes/todo.md` 會解析成 `viking://user/<當前使用者>/notes/todo.md`。
響應始終回顯展開後的 canonical URI，這些 canonical URI 也可以直接作為工具入參使用。

無 uid 的寫法 `viking://user/<segment>/...`（`memories`、`resources`、`skills`、`peers`、
`privacy`、`sessions`）不再被接受，這類呼叫會報錯並提示改用 `viking://~/...`。
`viking://user` 本身是所有使用者空間的容器，而不是自己空間的快捷方式。詳見
[Viking URI](../concepts/04-viking-uri.md)。

> **注**：MCP 僅暴露 watch 管理的最小閉包（`list_watches` + `cancel_watch`）。pause / resume / trigger 和統一的 `update` 動作刻意不在此處暴露，請通過 REST `/api/v1/watches/*` 介面或 `ov task watch` CLI 使用上述操作。

> `processing_mode=vectors_only` 會跳過 VLM 語義理解階段，不生成或重新整理 `.abstract.md` / `.overview.md`；它只向量化當前非隱藏資源檔案，並保留已存在的舊語義產物。

### 使用 skill 中引用的憑據

當 SKILL.md、文件或工具結果中出現以下認證佔位符，且當前任務需要這個憑據時：

```text
Authorization: Bearer {{ov_privacy:alice:viking://~/privacy/credential/github#/values/pat}}
```

呼叫 `privacy_resolve`，原樣傳入完整佔位符，不要帶上外部的 `Authorization: Bearer`：

```json
{
  "name": "privacy_resolve",
  "arguments": {
    "reference": "{{ov_privacy:alice:viking://~/privacy/credential/github#/values/pat}}"
  }
}
```

以上是 MCP `tools/call` 請求的引數。將返回的 `value` 填入 API 的認證欄位；佔位符本身不是
可以直接使用的金鑰。解析始終讀取當前生效版本，並拒絕其他 owner 的引用，管理員也不例外。
也支援欄位級 Privacy URI。不知道引用時，先呼叫 `privacy_tree`，可用 `category` 縮小範圍。

使用者提供 PAT 並要求儲存時，呼叫 `privacy_upsert`，傳入 `category="credential"`、
`target_key="github"` 和 `values={"pat":"<user-provided-token>"}`。目標不存在時建立，存在時
合併指定欄位，保留 `username` 等其他欄位。值變化後建立並激活版本，但不會到外部服務輪換憑據。
成功響應只描述本次更新的欄位，不回顯它們的值。

tree 和 resolve 標記為只讀，upsert 標記為可能覆蓋資料的寫入。只讀不等於不敏感：resolve
會將明文返回給 MCP 客戶端和 Agent 上下文。儲存文件和記憶時保留引用，不在聊天中複述解析後的
金鑰。tree 和 upsert 的響應不返回儲存的值。

### 資源許可權與授權物件

`list_users`、`list_groups` 對當前 account 的普通使用者開放，不接受跨 account 查詢引數。
`list_users` 預設僅返回 `user_id` 和匹配總數，`list_groups` 僅返回 `group_id`。
管理員也必須顯式傳 `include_credentials=true` 才會返回憑證欄位：ROOT 可獲得全部 `api_key` 明文，
ADMIN 僅自身記錄為 `api_key` 明文，其他使用者一律為打碼後的 `key_prefix`；使用個人 API Key
認證的 USER 僅獲取自身已儲存金鑰（僅存雜湊時為字首），其他行不包含金鑰或字首。
通過 OAuth 等其他方式認證的 USER 不返回憑據。trusted 鑑權模式禁止返回憑證。
組成員管理和成員名單查詢仍使用管理員介面。

完整 ACL 的查詢和修改都要求資源的 `manage` 許可權；普通使用者即使是資源 manager，也不會因此獲得
讀取帳號憑證的許可權。`write` 和 `add_resource` 接受可選的 `acl` 引數，複用核心的許可權校驗：
已有目標要求自身 manage，新目標要求從父目錄繼承 manage。不傳 ACL 時，已有目標保留原許可權，新目標繼承父目錄。
`add_resource` 的遠端匯入、臨時檔案匯入、本地檔案上傳後自動匯入均保留這個引數。

例如，將已有共享資料只授權給 Bob 讀取：

```json
{
  "uri": "viking://resources/project-a",
  "acl": {
    "acl_mode": "restricted",
    "entries": [{"principal": "user:bob", "level": "read"}]
  }
}
```

以上為 `set_acl` 的引數。`entries` 完整替換直接授權，省略則保留；`acl_mode=inherit` 合併父級授權，
`restricted` 只使用直接授權。重置為繼承使用 `{"acl_mode":"inherit","entries":[]}`。
受限 ACL 可能移除操作者自身的訪問許可權；帳號 ADMIN 始終保留治理許可權。

工具執行失敗會標記 MCP `isError=true`，業務錯誤文本保留 `PERMISSION_DENIED` 等錯誤碼；
支援結構化輸出的工具還返回 `error.code/message/details`，同時保留原有 `result` 文本。
批次讀取或搜尋部分失敗時保留成功結果，並在失敗項中顯示原因。

### 新增本地檔案資源(單步上傳)

`add_resource` 工具同時接受**遠端 URL** 和**本地檔案路徑**。兩者的處理路徑不同:

- **遠端 URL**(`http(s)://`、`git@`、`ssh://`、`git://`):一次呼叫即完成,server 直接拉取併入庫。
- **本地檔案路徑**:返回**上傳指令**(純文本)。agent 把檔案以 `multipart/form-data`(欄位名 `file`)POST 到響應裡給出的 `temp_upload` URL。該 URL 內嵌一次性 token(預設 10 分鐘過期)作為鑑權憑證,無需 API Key。Server 隨後自動提交匯入並返回受理結果，後臺處理可以繼續進行；agent **無需**再次呼叫 `add_resource`。

在 `api_key` 鑑權模式下，token 保留髮起 MCP 呼叫時的角色，API Key 和 OAuth 呼叫均適用。上傳時會檢查使用者是否仍存在、是否正在刪除，以及角色是否已降級；不滿足條件時拒絕上傳。角色後來被提升也不會擴大舊 token 的許可權。trusted 模式的 token 仍按 USER 身份處理。

客戶端只要能讀取原始檔併發出 multipart HTTP 請求，就能上傳，無需預裝 `ov` CLI。沙箱也需要提供這兩項能力，僅傳入無法讀取的本地路徑不能完成檔案傳輸。token 上傳複用認證版的 `temp_upload` 路由(API Key 優先,否則走一次性 `?token=`)及其 `TempUploadStore` 持久化,所以 `local` / `shared` 上傳模式行為一致。注意:一次性 token 儲存在程序內,因此多 worker 部署下 `add_resource` 呼叫與後續的上傳 POST 必須落到同一個 worker(或以單 worker 執行),token 才能被解析。

#### 必須配置 `OPENVIKING_PUBLIC_BASE_URL` 的場景

`add_resource`、`add_skill` 返回的上傳 URL 和 `download` 返回的下載 URL,server 端都按以下順序解析:

1. 環境變數 `OPENVIKING_PUBLIC_BASE_URL`
2. `ov.conf` 中的 `server.public_base_url`
3. 請求頭 `X-Forwarded-Host` / `X-Forwarded-Proto`(由反代鏈轉發)
4. 請求頭 `Host`(直連場景)
5. 監聽地址兜底 `http://{host}:{port}`

只要 server 部署在反向代理(nginx / cloud LB / k8s ingress)後,**強烈建議顯式配置 `OPENVIKING_PUBLIC_BASE_URL`**。後兩層是兜底推斷,在以下情況會失敗:

- 反代/MCP proxy 不轉發 `X-Forwarded-*` 頭
- server 監聽 `0.0.0.0`(fallback URL 含 `0.0.0.0`,agent 無法連線)
- 多層代理存在 host 重寫

未配置該變數且 fallback 推斷生效時,工具響應末尾會自動附帶提示,告知使用者在 server 端設定該環境變數。Docker Compose 部署示例:

```yaml
services:
  openviking:
    # 推薦優先使用 ghcr.io；如果訪問有問題，可改用 openviking-cn-beijing.cr.volces.com/volcengine/openviking:latest
    image: ghcr.io/volcengine/openviking:latest
    environment:
      OPENVIKING_PUBLIC_BASE_URL: "https://ov.your-domain.com"
```

### 下載原始檔案

`read` 返回文本，小體積的圖片和音訊返回 MCP 原生內容，其餘常見二進位制檔案（如 PDF、Office 文件、壓縮包、影片）會被攔截並提示改用下載介面。要拿到任意檔案的原始位元組（例如 PDF、壓縮包、影片或大圖），用檔案的 `uri` 呼叫 `download`。工具先確認檔案存在且呼叫方有讀許可權，再返回一條 `curl -fL -o <本地路徑> <url>` 命令。URL 指向 `GET /api/v1/content/download`，內嵌一次性 token（預設 10 分鐘過期，與上傳共用 `upload_signed_ttl_seconds`），無需 API Key。

token 繫結呼叫方身份和這一個檔案，帶 token 的請求會忽略 `uri` 查詢引數。取檔案時會再次校驗許可權，所以簽發連結後撤銷訪問許可權，下載同樣會失敗。角色處理與上傳一致：在 `api_key` 模式下，使用者已不存在、身份正在刪除或角色已降級時，下載會被拒絕。下載失敗或連結已用過時，重新呼叫 `download` 獲取新連結。帶 API Key 的請求仍走原有路徑，`ov get` 不受影響。

下載 URL 與上文的上傳 URL 使用同一套 base URL 解析規則。部署在反向代理後時，請配置 `OPENVIKING_PUBLIC_BASE_URL`，並確保代理把 `/api/v1/*` 轉發到 server，而不只是 `/mcp`。

## 故障排除

### 連線被拒絕

**可能原因：** `openviking-server` 未執行，或執行在不同埠上。

**解決方案：** 驗證伺服器是否正在執行：

```bash
curl http://localhost:1933/health
# 預期返回：{"status": "ok"}
```

### 認證錯誤

**可能原因：** 客戶端的 API Key 無效、已過期，或不適用於租戶資料訪問。

**解決方案：** 確認客戶端使用目標 account 的有效 user/admin key；`api_key` 模式下，root key 只用於管理介面。參見[認證指南](04-authentication.md)。

## 參考

- [MCP 規範](https://modelcontextprotocol.io/)
- [OpenViking 配置](01-configuration.md)
- [OpenViking 部署](03-deployment.md)

客戶端配置參考：[Claude Code MCP](https://code.claude.com/docs/en/mcp)、[OpenCode MCP servers](https://opencode.ai/docs/mcp-servers/)。
