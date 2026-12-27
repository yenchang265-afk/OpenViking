---
description: 將支援 Streamable HTTP 或 OAuth 2.1 的 MCP 客戶端接入 OpenViking /mcp 端點，並瞭解全部內建工具與上傳下載協議。
---

# MCP 客戶端接入與工具協議

OpenViking Server 內建 [Model Context Protocol（MCP）](https://modelcontextprotocol.io/) Streamable HTTP 端點 `http://<server>:1933/mcp`，與 REST API 共享同一程序和埠。僅支援 stdio 的客戶端可使用 [Agent Plugins 1.0 外掛包](plugin-development.md#agent-plugins)中的代理。

該端點通過 Python SDK v2 支援 MCP `2026-07-28`，併兼容 `2024-11-05`、`2025-03-26`、`2025-06-18` 和 `2025-11-25`。舊客戶端繼續使用初始化握手；`2026-07-28` 請求無狀態，不需要初始化握手。

> **需要把外部 MCP Server 接入 OpenViking？** 請參閱[即時上下文（Live Context）](../features/live-context.md)瞭解 `ov mcps`、工具目錄與 Context as Code。

## 前置條件與認證

先準備好執行中的 OpenViking 服務（見[快速開始](../getting-started/quickstart.md)）。在 API Key 認證模式下，使用 **User** 或 **Admin** Key（Root Key 僅用於管理操作），支援以下任一請求頭：

- `Authorization: Bearer <your-key>`
- `X-Api-Key: <your-key>`

只有 `dev` 模式會關閉認證，僅繫結 `localhost` 不會跳過鑑權。Claude.ai、Claude Desktop 與 ChatGPT 等遠端連接器可使用 OpenViking 原生 OAuth 2.1 授權流程。詳見[身份認證](../operate/security/authentication.md)。

### 向上遊 MCP 傳遞 Peer

客戶端可通過請求頭 `X-OpenViking-Actor-Peer: alice` 指定當前互動物件。執行已註冊的 MCP 工具時，OpenViking 會將請求上下文中的 Peer 作為同名 HTTP Header 傳送給上游 MCP 服務端；讀取即時上下文觸發的工具呼叫也遵循此規則。註冊配置中的同名 Header（不區分大小寫）會被覆蓋；請求未指定 Peer 時不傳送該 Header。

Peer 不改變 OpenViking 的認證使用者，也不會自動從會話訊息推導。若上游 MCP 服務端使用該 Header 判斷許可權，應由可信 Bot 後端根據實際呼叫者設定 Peer，並由上游驗證 OpenViking 的服務身份。

## 客戶端配置

### 通用 Streamable HTTP 客戶端（Cursor、TRAE、Manus 等）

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

Claude Code 需要顯式宣告 `"type": "http"`。通過命令列新增（加 `--scope user` 全域生效）：

```bash
claude mcp add --transport http openviking \
  https://your-server.com/mcp \
  --header "Authorization: Bearer your-api-key-here"
```

或在 `.mcp.json` 中配置：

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

> 如需免手動調工具的自動召回與自動捕獲，請優先使用 [Claude Code 外掛](claude-code.md)。Codex 使用者請使用 [Codex 外掛](codex.md)以保證 stdio 代理與 Hook 共用憑據。

### OpenCode

寫入 `~/.config/opencode/opencode.json`：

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

### Claude.ai、Claude Desktop 與 ChatGPT（OAuth 2.1）

OpenViking 內建原生 OAuth 2.1（DCR + PKCE + SQLite 儲存的 `ovat_` / `ovrt_` / `ovac_` 不透明令牌，帶 Studio 授權頁與可選 6 位跨裝置授權碼）。在服務端開啟 `oauth.enabled` 並配置 HTTPS 後，讓客戶端連線 `https://your-server.com/mcp`，在瀏覽器用已有的 User/Admin Key 完成授權；ChatGPT 在開發者模式下建立自定義 App 並走同一 OAuth 流程。

HTTPS 反向代理模板與完整流程見 [OAuth 2.1](../operate/security/oauth.md) 及[加密與公網訪問](../operate/security/encryption-and-proxy.md)。

## 給模型的使用說明（未裝外掛的直連 MCP）

直連 MCP 不會自動召回或儲存。僅在**未安裝任何 OpenViking 外掛**的客戶端中，將下方說明加入系統提示詞、自定義指令或規則檔案（`AGENTS.md`、`CLAUDE.md`、Cursor rules），避免與外掛重複儲存。要求服務端 >= 0.4.16（支援 `search(mode="context")` 與 `viking://~`）。載入 [Agent Plugins 1.0 外掛包](plugin-development.md#agent-plugins)的客戶端已通過內建 `openviking-memory` skill 具備同等規則。

> 以下提示詞有意保留英文原文，以確保在不同模型與多語言對話中保持穩定的指令遵循效果，可直接複製使用。

```markdown
## OpenViking

OpenViking (OV) is this user's context database: memories (profile, preferences, people, past decisions and lessons), resources (documents and team knowledge) and skills, addressed by `viking://` URIs. You reach it only through the OpenViking tools. No plugin runs here: nothing is recalled or saved for you automatically, so ignore any OV skill text saying context is injected or the conversation is captured for you.

Recall
- For a request that may depend on what the user or their team has said, decided or done before (messages, scheduling, reports, people, incidents, team process, project conventions, past decisions), first call OpenViking's `search` with `mode="context"` and the user's message verbatim as `query`. Don't shorten it into keywords: that drops the user's preferences from the results. On the first such request in a conversation, also read `viking://~/memories/profile.md` in the same turn; it says who the user is and who they work with. Use what comes back and follow stored preferences exactly.
- If you need an exact detail (ID, command, error code, number) that the result only summarizes, use OpenViking's `read` on the cited URI or its `grep` for the literal string.
- You can skip OV for a request that clearly stands on its own (arithmetic, general knowledge, small talk).
- If OV has nothing relevant, carry on with the conversation and your other tools; don't present a guess as something remembered. `viking://` URIs are not local paths: open them only with the OpenViking tools.

Save — you are the only thing that saves
- Save first, then answer. Before you write your reply, check: did the user state something that will still matter in a future conversation? If so, call OpenViking's `remember` once with that information in the user's words (who/what/when), even if they didn't ask you to remember: a changed schedule or routine, a preference or rule, a decision, a lesson or pitfall (what went wrong and the fix), a person's role or ID. Then give your complete answer in your final message; never end with only a note that you saved.
- Don't save secrets or credentials, chit-chat, one-off questions or calculations, or drafts you wrote.
- When the user gives you a document, file or link to keep, ingest it with OpenViking's `add_resource` (for a local file, follow the upload instruction it returns).
- If the `ov` CLI is installed, it does what the tools can't, such as export and backup (`ov export`). Check `ov <command> --help` before using a command.
```

## 可用 MCP 工具 {#available-mcp-tools}

開源 OpenViking 服務端提供 **18 個內建 MCP 工具**，實際可用工具以連線服務的 `tools/list` 為準。商業版 VikingDB 上可在列表模式的 `find` / `search` 中傳 `search_as_item=true` 返回 Item 根（見[檢索 API](../reference/api/retrieval.md)），`add_resource` 支援 `as_item` 和 `item_attrs`。

<div v-pre>

| 工具 | 說明 | 主要引數 |
|---|---|---|
| `find_mcp_tools` | 按意圖語義檢索已註冊的上游 MCP 工具，返回 `uri`、`score` 及完整 `tool` 定義（含 `inputSchema` 與 annotations），可直接傳給 `invoke_mcp_tool` | `query`, `limit`（預設 10） |
| `invoke_mcp_tool` | 執行 `find_mcp_tools` 選出的上游工具，透傳 `content`、`structuredContent` 與 `isError`，不自動重試 | `tool_uri`, `arguments`, `timeout_seconds`（預設 60） |
| `find` | 無會話上下文的快速語義檢索；僅傳 `context_type="skill"` 時按包去重並返回 `SKILL.md` URI，覆蓋個人與帳號共享（`viking://agent/skills`）技能 | `query`, `target_uri`, `limit`, `min_score`, `level`, `context_type`, `tags`（`k=v`）, `read_content`, `events_time_decay_protection` |
| `search` | 深度語義檢索；`mode="context"` 組裝可直接注入的上下文（替代原 `recall`）；`list` 模式在 `limit` 後按 skill 包合併 | `query`, `mode`（`list`/`context`）, `target_uri`（list）, `session_id`, `limit`, `min_score`, `level`（list）, `context_type`, `tags`, `events_time_decay_protection`；context 模式另含 `quotas`, `purpose`, `max_tokens`, `detail`/`detail_by_category`, `dedup_turns`, `exclude_uris`, `peer_scope`, `other_peer_penalty`/`other_peer_penalties`, `rewrite`（`off`/`auto`） |
| `read` | 讀取一個或多個 `viking://` URI；PNG/JPEG/GIF/WebP 返回原生圖片塊，WAV/MP3/FLAC/OGG/M4A 返回原生音訊塊；影片及其他常見二進位制檔案（如 PDF、Office 文件、壓縮包）會被攔截並提示改用 `download` 或 `ov get` | `uri` 或 `uris`, `offset`, `limit`（行數）, `raw` |
| `download` | 返回單檔案的短時單次 `curl` 下載連結（支援任意檔案型別，不支援目錄） | `uri` |
| `list` | 列出目錄條目並附帶已有摘要（每條最多 256 字元） | `uri`, `recursive`, `offset`, `limit`, `sort_by`, `sort_order`, `tags`, `include_tags` |
| `tree` | 縮排展示遞迴目錄樹（單層列表用 `list`，按名匹配用 `glob`） | `uri`, `level_limit`（3）, `node_limit`（1000）, `offset`, `limit`, `include_abstract`, `tags`, `include_tags` |
| `remember` | 向一次性會話提交訊息觸發後臺長期記憶提取，立即返回 `task_id` | `messages`（`[{role, content}]`） |
| `write` | 在 `viking://resources`、`viking://user` 或 `viking://agent` 下建立/覆蓋/追加文本（維護 skill 請用 `add_skill`，使用者 `skills/` 子樹拒絕寫入） | `uri`, `content`, `mode`（`replace`/`append`/`create`）, `wait`, `acl` |
| `edit` | 對已有 `viking://` 檔案執行精確字串替換（未找到或歧義時保持原檔案不變） | `uri`, `old_string`, `new_string`, `replace_all`, `wait` |
| `add_resource` | 直接匯入遠端 URL，或為本地檔案返回單次簽名上傳 URL | `path`, `temp_file_id`, `description`, `watch_interval`（分鐘）, `processing_mode`（`semantic_and_vectors` 或 `vectors_only`）, `to`, `parent`, `tags`/`tag_mode`, `args`（如 `parse_mode`、飛書 token）, `acl` |
| `add_skill` | 從 `SKILL.md` 文本、Git/GitHub tree URL 或本地檔案/目錄/zip 新建、安裝或替換 skill | `data` 或 `path`, `skills`, `target_uri`（`viking://agent/skills` 為帳號共享）, `list_only` |
| `grep` | 在 `viking://` 檔案中執行正則搜尋 | `uri`, `pattern`（字串或陣列）, `case_insensitive`, `node_limit`, `tags`, `include_tags` |
| `glob` | 按 glob 模式查詢檔案 | `pattern`, `uri`, `node_limit` |
| `session_history` | 只讀查詢已儲存會話的歸檔、活躍尾部與完整工具輸出 | `action`（`search`/`read`/`overview`）, `session`, `query`, `role`, `from_id`/`to_id`, `id`, `before`/`after`, `offset`, `limit` |
| `rm` | 立即刪除，沿用與舊 `forget` 相同的範圍與許可權校驗；解除安裝 skill 並清理隱私配置請改用 `ov skills remove` 或 `DELETE /api/v1/skills/{name}` | `uri`, `recursive`（預設 `false`） |
| `mv` | 移動或重新命名普通資源或記憶；目標須傳含最終名稱的完整 URI，與 `ov mv` 同樣合併目錄並覆蓋同名檔案 | `from_uri`, `to_uri` |

</div>

**URI 與匯入要點：**
- 訪問個人空間請使用個人目錄別名（`~`）（`viking://~` 自動展開為 `viking://user/<當前使用者>`）；無 uid 寫法 `viking://user/memories/...` 已被拒絕，詳見 [Viking URI](../concepts/viking-uri.md)。
- `processing_mode="vectors_only"` 跳過 VLM 語義理解（不生成/重新整理 `.abstract.md` 與 `.overview.md`），僅向量化當前檔案。
- `add_resource` 傳入 `watch_interval > 0` 仍可建立 Watch；管理已有 Watch 請使用 `ov task watch` 或[資源與 Watch API](../reference/api/resources.md)。
- 飛書/Lark 未傳 `args.feishu_access_token` 時保持應用/tenant token 行為並支援 watch；一次性使用者 token 匯入只傳 `args.feishu_access_token`；使用者 token watch 還須傳入 `args.feishu_refresh_token`，並使用服務端應用憑據（或請求級 `feishu_app_id`/`feishu_app_secret`，須與使用者 token 簽發應用一致）。

## 關鍵工具工作流

### 刪除與移動注意事項（`rm`、`mv`）

- `rm` 會立即執行刪除。呼叫前應向用戶展示精確 URI 與作用範圍並等待確認；僅在獲得明確同意刪除整棵目錄樹時才傳 `recursive=true`。結果不明時用 `list` 核實，不要盲目重試。
- `mv` 僅接受資源與記憶根目錄下的路徑；將資源移入記憶不會遷移其 Watch 訂閱。

### 升級後遷移 MCP 呼叫

升級開源服務端後請重新整理客戶端工具列表（OpenViking 上下文 API 會快取服務端工具目錄 5 分鐘且單會話保持初始工具列表，快取重新整理後請開啟新會話）：

- **`forget` → `rm` / `mv`**：開源 `/mcp` 用 `rm` 替換 `forget`（保留 `uri`/`recursive` 引數）並新增 `mv`（舊版或商業部署可能仍只提供 `forget`）。閘道器上下文配置中若舊版 `disabled_tools` 包含 `forget`，升級後會自動同時停用 `rm` 和 `mv`；停用 `rm` 在舊版服務端上也會遮蔽 `forget`。
- **開源 `/mcp` 已精簡移除以下 11 個工具**：
  - `list_watches` / `cancel_watch` → 改用 `ov task watch ls` / `ov task watch rm <task-or-uri>`
  - `health` → 改用 `ov health` 或 `GET /health`
  - `list_users` / `list_groups` → 改用[管理 API](../reference/api/admin.md)（列使用者傳 `include_credentials=false` 排除憑據；列使用者組需 `ROOT`/`ADMIN`）
  - `rule_search` → 改用 Python SDK `client.rule_search(task_context=...)` 或 [`POST /api/v1/rules/search`](../reference/api/rules.md)（`find` 與 `search` 均不執行規則校驗）
  - `get_acl` / `set_acl` → 改用 `ov acl get <uri>` / `ov acl set` 或[訪問控制 API](../reference/api/acl.md)
  - `privacy_tree` / `privacy_resolve` / `privacy_upsert` → 改用 `ov privacy tree --references`、`ov privacy resolve`（本地命令需要憑據時優先用 `ov privacy run --env` 避免明文進入對話）、`ov privacy upsert --field` 或[隱私憑據 API](../reference/api/privacy.md)（`GET /api/v1/privacy-configs/tree?category=auto` 與 `PATCH /api/v1/privacy-configs/credential/<target>`）

### 寫入時的資源許可權

`write` 與 `add_resource` 仍支援可選 `acl` 物件（修改已有節點需 `manage` 許可權，新建節點需從父目錄繼承 `manage`；省略 `acl` 時保留原許可權或按父目錄繼承）。工具呼叫失敗時返回 MCP `isError=true` 並保留 `PERMISSION_DENIED` 等業務錯誤碼。

### 本地檔案上傳、下載與 `OPENVIKING_PUBLIC_BASE_URL`

- **單步上傳（`add_resource` / `add_skill`）**：遠端 URL（`http(s)://`、`git@`、`ssh://`、`git://`）直接拉取匯入；本地路徑返回一段上傳指引，其中 `temp_upload` URL 內嵌單次有效令牌（預設 TTL 10 分鐘，無需 API Key）。客戶端以 `multipart/form-data`（欄位名 `file`）POST 檔案後即自動入庫，無需再次呼叫 `add_resource`。令牌存放在程序記憶體中，多 worker 部署須確保上傳請求路由到同一 worker。
- **原始檔案下載（`download`）**：`read` 返回文本以及小體積圖片/音訊的原生內容塊，其餘常見二進位制檔案（如 PDF、Office 文件、壓縮包、影片）會被攔截並提示改用下載介面。獲取任意檔案的原始位元組請呼叫 `download`，工具返回指向 `GET /api/v1/content/download` 的 `curl -fL -o <本地路徑> <url>` 命令，內嵌繫結呼叫者身份與單檔案的單次令牌，拉取時會再次校驗許可權與角色。反向代理須同時轉發 `/api/v1/*`，不能只轉發 `/mcp`。
- **公網地址解析順序**：服務端按 (1) 環境變數 `OPENVIKING_PUBLIC_BASE_URL`、(2) `ov.conf` 中的 `server.public_base_url`、(3) `X-Forwarded-Host` / `X-Forwarded-Proto`、(4) `Host` 請求頭、(5) 監聽地址 `http://{host}:{port}` 解析上傳與下載 URL。位於反向代理、負載均衡後或監聽 `0.0.0.0` 時務必顯式配置 `OPENVIKING_PUBLIC_BASE_URL`：

```yaml
services:
  openviking:
    # 優先使用 ghcr.io；國內映象：openviking-cn-beijing.cr.volces.com/volcengine/openviking:latest
    image: ghcr.io/volcengine/openviking:latest
    environment:
      OPENVIKING_PUBLIC_BASE_URL: "https://ov.your-domain.com"
```

## 故障排查

| 現象 | 原因與解決方法 |
|---|---|
| 連線被拒絕 | 確認 `openviking-server` 正常執行：`curl http://localhost:1933/health`（應返回 `{"status": "ok"}`）。 |
| 401 / 403 認證錯誤 | 使用目標帳號的有效 User 或 Admin Key（`root` Key 不可訪問 `/mcp` 資料介面），見[身份認證](../operate/security/authentication.md)。 |
| 上傳或下載連結指向 `0.0.0.0` 或內網地址 | 配置 `OPENVIKING_PUBLIC_BASE_URL`（或[服務端配置](../reference/config/server.md)中的 `server.public_base_url`），並在代理層放行 `/api/v1/*`。 |
