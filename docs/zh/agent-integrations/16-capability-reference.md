<a id="compare-agent-integration-capabilities"></a>

# Agent 整合能力

本頁說明各 OpenViking Agent 整合裝好之後實際會做什麼：Agent 能呼叫哪些工具，哪些事情會自動發生，退出、壓縮或連不上服務端時哪些內容會保留。

用的是 Claude Code、Codex、Cursor 這類共享流程的宿主？看[基線](#shared-baseline)和[你的宿主與基線的差異](#host-differences)就夠了。安裝請從[選擇 Agent 接入方式](./01-overview.md)開始。

<a id="integration-kinds"></a><a id="_1-3-grouping-by-form"></a>

## 三種整合方式

**共享流程的宿主**。OpenViking 只有一套外掛流程，每個宿主只是把自己的事件接到這套流程上。下面這些宿主都執行它：[Claude Code](./02-claude-code.md)、[Codex 與 TraeCode CLI 2.0](./04-codex.md)、[Cursor](./12-cursor.md)、[TRAE 與 TRAE CN](./13-trae.md)、[ZCode](./23-zcode.md)、[Kimi Code](./24-kimicode.md)、[CodeBuddy Code](./20-codebuddy.md)、[Qoder CLI](./21-qoder.md)、[GitHub Copilot](./22-copilot.md)、[Antigravity](./25-antigravity.md)、[OpenCode](./10-opencode.md)、[DSH](./17-dsh.md) 和 [pi](./11-pi.md)。

**自帶實現的整合**。[OpenClaw](./03-openclaw.md)、[Hermes](./05-hermes.md)、[VikingBot](../guides/17-vikingbot.md) 和 [LangChain / LangGraph](./07-langchain-langgraph.md) 有各自的程式碼和生命週期，行為分別說明。

**只提供工具**。[MCP 客戶端](./06-mcp-clients.md)、[Agent Plugins 外掛包](./15-agent-plugins.md)和 [ov CLI](#ov-cli) 讓模型或你自己呼叫 OpenViking，沒有自動召回和捕獲。

不想裝任何東西時，還可以把客戶端接到 [OpenViking 閘道器](../guides/15-gateway.md)：閘道器在模型請求鏈路上完成召回、儲存和壓縮，能填 Base URL 和 API Key 的客戶端都能用。

<a id="reading-guide"></a><a id="_1-capability-overview"></a><a id="_1-2-automatic-hook-surface-driven-by-the-harness"></a>

## 一覽

<a id="shared-baseline"></a><a id="自動行為"></a>

### 共享流程的基線

每個共享流程的宿主都這樣工作：

| 時機 | 發生什麼 | 預設 |
|---|---|---|
| 會話開始 | 注入開場上下文：使用者 profile、記憶索引和 skill 清單；重放離線佇列 | 開啟 |
| 每次提問 | 召回相關上下文（記憶、資源和 skill），隨這次提問交給模型 | 開啟；帶會話 ID，近 5 條訊息內不重複注入 |
| 每輪結束 | 把新的對話捕獲到 OpenViking 會話 | 開啟 |
| 會話中 | 服務端按自動提交策略提交 | 待提交 100,000 token，或空閒 30 分鐘 |
| 壓縮前 | 捕獲並提交 | 開啟 |
| 壓縮或恢復會話後 | 告訴模型完整會話儲存在 OpenViking，可以用 `session_history` 查詢 | 開啟 |
| 會話結束 | 捕獲並提交 | 開啟 |
| 寫入失敗 | 存進本地離線佇列，下次會話開始時重放 | 保留 7 天 |
| 檔案工具訪問 `viking://` | 拒絕，並提示改用 OpenViking 工具；shell 命令只附加提示 | 開啟 |
| 隨時可用 | 服務端全部 MCP 工具、5 個 skill、`ov-memory-doctor` 體檢、一份共享配置 | — |

會話中的自動提交依賴服務端版本和一項服務端配置，見[服務端會話與提交機制](#服務端會話與提交機制)。

<a id="host-differences"></a>

### 宿主差異

空白表示與基線相同。本表由各宿主模組及其 hook 清單生成（`node examples/memory-plugin-shared/host-table.mjs --deltas --lang zh`）。

<!-- host-deltas:start -->
| 宿主 | 會話結束時提交 | 壓縮前提交 | profile 注入 | `session_history` | `viking://` 防護 |
| --- | --- | --- | --- | --- | --- |
| Claude Code |  |  |  |  |  |
| Codex |  |  |  |  | 無 |
| Cursor | 實際不觸發 |  |  |  | 僅攔讀取 |
| TRAE | 無結束事件 | 無，只有壓縮後事件 |  | 需指定會話 | 不攔寫入 |
| TRAE CN | 無結束事件 | 無，只有壓縮後事件 |  | 需指定會話 | 不攔寫入 |
| Antigravity | 無結束事件 | 無壓縮事件 |  |  | 無 shell 提示 |
| ZCode | 無結束事件 | 無壓縮事件 |  |  | 僅攔讀取 |
| Kimi Code |  |  | 首次提問時 | 需指定會話 | 僅攔讀取 |
| CodeBuddy Code |  |  |  |  | 無 shell 提示 |
| Qoder CLI |  |  |  |  |  |
| GitHub Copilot |  |  |  | 需指定會話 |  |
| OpenCode |  |  | 首次提問時 |  | 不攔寫入 |
| DSH |  |  |  |  |  |
| pi |  |  |  |  |  |
<!-- host-deltas:end -->

表格表達不了的差異：

- **Codex**：`SessionEnd` 需要 Codex 0.145 或更高版本。**TraeCode CLI 2.0** 執行 Codex 的宿主，版本不帶 `SessionEnd` 時同樣沒有會話結束提交。
- **Cursor**：`sessionEnd` 只在關閉視窗時觸發，那時 Cursor 已經不再執行 hook。
- **CodeBuddy Code**：headless `-p` 執行不觸發 `SessionEnd`。
- **GitHub Copilot**：`--acp` 下每次提問後都觸發 `sessionEnd`，所以每次提問都會提交。
- **OpenCode**：關閉外掛自己的 MCP 服務時，`session_history` 也需指定會話。
- **子代理**：只有 Claude Code、OpenCode 和 DSH 捕獲子代理，見[子代理](#子代理)。

會話結束或壓縮前不提交的宿主由服務端的空閒提交兜底，見[退出時會發生什麼](#退出時會發生什麼)。

<a id="other-integrations-at-a-glance"></a>

### 不執行共享流程的整合

| 整合 | 工具 | 召回 | 開場上下文 | 提交 | 宿主壓縮 |
|---|---|---|---|---|---|
| [OpenClaw](#openclaw) | 16 個原生工具，預設啟用 15 個 | 每輪，放進 system prompt | 每輪放入 profile | 達到 token 預算的一半（預設 64,000）；`/new`、`/reset` | 外掛接管 |
| [Hermes](#hermes) | 7 個 `viking_*` 工具 | 每次模型呼叫前 | profile 與記憶清單 | 會話邊界；外部外掛另在 20,000 token 時提交 | 壓縮時提交 |
| [OpenViking 閘道器](../guides/15-gateway.md) | 服務端 MCP 工具，名為 `openviking_<tool>` | 每條新訊息 | soul 與 profile | 100,000 token 或空閒 30 分鐘 | 閘道器寫摘要 |
| [LangChain / LangGraph](./07-langchain-langgraph.md) | 預設 12 個 `viking_*` 工具 | middleware，每次模型呼叫前 | 無 | 按 `CommitPolicy`，預設不提交 | 不適用 |
| [MCP 客戶端、Agent Plugins](#其他整合) | 服務端 MCP 工具 | 無 | 無 | 只有 `remember` | 不適用 |
| [ov CLI](#ov-cli) | 不經過 Agent，每個操作都是命令 | 無 | 無 | `ov session commit` | 不適用 |

## 兩類能力

**Agent 可呼叫的工具**由模型決定是否呼叫，例如 `search`、`read`、`remember`。模型不呼叫，就不會發生任何事。只接 MCP 時，只有這一類能力。

**自動生命週期行為**由宿主事件觸發，不需要模型請求，包括：提問到達模型前的召回、會話開場注入的 profile 和 skill 上下文、把每輪對話捕獲到 OpenViking 會話，以及提交。hook、外掛和原生擴充提供這類能力。

長期記憶只在**提交**（commit）之後才會從會話中抽取。已捕獲但未提交的訊息留在服務端會話裡，要等之後的某次提交才會變成記憶。[捕獲與提交](#捕獲與提交)說明何時提交，以及退出時可能留下什麼。

<a id="_1-1-active-tool-surface-agentic-calls"></a><a id="_2-shared-capability-core"></a>

## Agent 可呼叫的工具

<a id="_2-1-server-side-mcp-tool-surface"></a>

### 服務端 MCP 工具

所有基於 MCP 的整合都暴露同一組由服務端定義的工具，自己不維護工具目錄。本地代理（pi 則是內建 MCP 客戶端）讀取 `~/.openviking/ovcli.conf`，連線服務端的 `/mcp`，原樣轉發 `tools/list` 的結果。服務端升級可以直接增加工具，不需要外掛發版；客戶端重新連線後即可看到。當前服務端有 28 個工具，各工具的引數見 [MCP 工具與協議](../guides/06-mcp-integration.md#可用的-mcp-工具)。

| 分組 | 工具 |
|---|---|
| 檢索與瀏覽 | `find`、`search`、`rule_search`、`read`、`download`、`list`、`tree`、`grep`、`glob` |
| 會話歷史 | `session_history` |
| 寫入 | `remember`、`write`、`edit`、`add_resource`、`add_skill` |
| 刪除 | `forget` |
| 隱私配置 | `privacy_tree`、`privacy_resolve`、`privacy_upsert` |
| 外部 MCP 工具 | `find_mcp_tools`、`invoke_mcp_tool` |
| 監聽資源 | `list_watches`、`cancel_watch`（商業版暫不支援） |
| 帳戶與許可權 | `list_users`、`list_groups`、`get_acl`、`set_acl` |
| 狀態 | `health` |

使用前需要了解的行為：

- **`remember`** 會建立一個名為 `mcp-store-<id>` 的一次性會話，寫入訊息後立即提交。它是唯一會提交的 MCP 工具。提交被接受後它立刻返回，結果裡帶後臺記憶提取任務的 `task_id`；提取過程再決定新建或更新哪些記憶。沒有任何 MCP 工具會提交 Agent 當前的對話，那是自動 hook 的工作。
- **`find` 與 `search`**：`find` 是不帶會話上下文的快速檢索。`search` 可以傳 `session_id`，並做意圖分析（`retrieval.enable_intent`，預設開啟）。`find` 傳 `context_type="skill"` 時，每個 skill 包只返回一條命中，指向它的 `SKILL.md`，範圍包括使用者自己的和帳戶共享的 skill。
- **`session_history`** 在已儲存的會話中查詢和讀取原始對話，壓縮後的會話歷史提示就指向它。
- **`privacy_*`** 檢視和儲存 API key、token 等隱私欄位。`privacy_tree` 只返回 <code v-pre>{{ov_privacy:…}}</code> 引用，不返回明文；需要真實值時用 `privacy_resolve`。
- **`find_mcp_tools` 與 `invoke_mcp_tool`** 檢索並呼叫在 OpenViking 中註冊的外部 MCP 工具。上游工具可能有外部副作用，呼叫不重試。
- **`write` 與 `edit`** 只能寫 `viking://resources`、`viking://user` 和 `viking://agent`。新檔案的副檔名必須是 `.md`、`.txt`、`.json`、`.yaml`、`.yml`、`.toml`、`.py`、`.js` 或 `.ts`。使用者的 `skills/`、`peers/`、`privacy/` 和 `sessions/` 目錄只讀。寫入 `viking://agent/skills` 不會被拒絕，但會跳過 skill 安裝流程，skill 請用 `add_skill`。
- **`add_resource` 傳本地路徑**時返回一個簽名上傳 URL（預設 600 秒有效）。模型需要把檔案上傳到這個 URL，例如用一條 shell 命令；上傳後自動開始入庫。遠端 URL 會直接入庫。
- **`forget`** 刪除傳入的任意 URI，預設不遞迴。它不檢查 URI 是記憶、資源還是 skill，見[寫入與刪除限制](#寫入與刪除限制)。
- **Schema** 在服務端啟動時被展平，只接受 OpenAPI 3.0 子集的客戶端（如 Gemini）也能載入。校驗仍按原始簽名進行，例如 `read` 也接受單個字串。所有客戶端拿到的 schema 相同。
- **身份**的解析方式與 REST 請求相同，見[認證](../guides/04-authentication.md)。

<a id="可呼叫工具"></a>

### 各整合的工具

| 整合 | Agent 可呼叫的工具 |
|---|---|
| 共享流程的宿主 | 服務端 MCP 工具，帶宿主自己的 MCP 名稱空間 |
| OpenCode | 名為 `openviking_<tool>` |
| DSH | 名為 `mcp__openviking__<tool>` |
| pi | 名為 `openviking_<tool>`，MCP 握手成功後註冊 |
| GitHub Copilot | 名為 `openviking-<tool>` |
| Qoder CLI | 通過 `mcp_call` 懶載入 |
| [OpenClaw](#openclaw-工具) | 16 個原生工具，預設啟用 15 個 |
| [Hermes](#hermes-工具) | 外部外掛 7 個 `viking_*` 工具；舊版內建 provider 6 個 |
| OpenViking 閘道器 | 服務端 MCP 工具，名為 `openviking_<tool>`，由閘道器執行 |
| MCP 客戶端、Agent Plugins | 服務端 MCP 工具 |
| ov CLI | 每個操作都是顯式命令，不經過 Agent |

幾處需要知道的細節：

- **DSH** 每個 DSH profile 只執行一個 MCP 代理，所以工具呼叫帶的是程序級 actor peer，`remember` 也不繫結 DSH 會話。召回、捕獲和提交仍按會話解析 peer。
- **pi** 只在會話未被 bypass、且 `/mcp` 握手返回了工具列表時註冊工具。握手失敗時，本次會話沒有 OpenViking 工具，但召回、同步和 takeover 照常進行，後續輪次會重試握手。`mcpEnabled: false` 會關閉這條橋接。root API key 訪問 `/mcp` 會得到 403，所以憑據鏈最終落到 `ov.conf` 的 `server.root_api_key` 時，會話裡沒有工具。
- **Codex** 只把 `.mcp.json` 的 `env_vars` 中列出的環境變數傳給 MCP 服務。

### 各 Agent 的 Rule 檢索

Rule Search 是執行受約束的操作或回覆前，由模型按需呼叫的只讀檢查。`task_context` 應包含使用者目標、計劃操作與相關事實；`rule_probability_threshold` 預設 `0.65`。返回結果保留完整 Rule。呼叫方仍需逐條檢查 `applies_when`、`exception` 和 `content`，並遵守所有適用 Rule。工具不可用或請求失敗，不代表沒有適用 Rule。

| 整合 | 註冊的工具名 |
|---|---|
| 共享流程的宿主（下面單列的除外）、Agent Plugins、其他 MCP 客戶端 | 服務端 `rule_search`，帶宿主的 MCP 名稱空間 |
| DSH / Desktop | `mcp__openviking__rule_search` |
| OpenCode、pi、VikingBot | `openviking_rule_search` |
| VikingBot 通過 MCP | `mcp_<server_name>_rule_search` |
| Microsoft Agent Framework 通過 MCP | 動態發現的 `rule_search`，可帶配置的字首 |
| OpenClaw、Open WebUI | `ov_rule_search` |
| Hermes 外部外掛、LangChain / LangGraph | `viking_rule_search` |
| Magpie | `magpie-plugin_rule_search`，原始碼安裝使用目錄名字首 |

先升級到會發布 `rule_search` 的服務端版本，再重連 MCP 客戶端。使用獨立 REST 工具的接入端需要升級外掛。共享 `openviking-rule-search` skill 隨每個共享流程的宿主、OpenClaw 和 Agent Plugins 分發；沒有附帶 skill 的宿主仍可發現工具。沿用現有 MCP 開關與工具白名單。新增的是按需查詢入口，沒有增加每輪自動檢查或強制攔截 hook。

Hermes 的 catalog 安裝固定在指定 commit，需要更新 catalog pin 才能收到新外掛；舊版內建 provider 保留原工具集。

### OpenClaw 工具

OpenClaw 註冊自己的工具，不轉發 MCP 工具。

| 分組 | 工具 | 說明 |
|---|---|---|
| 記憶 | `memory_recall`、`memory_store`、`memory_forget` | `memory_recall` 檢索記憶；`memory_store` 通過臨時會話提交 |
| Rule | `ov_rule_search` | 返回完整適用約束；預設啟用，也可用 `rules` 分組選擇 |
| 資源與 skill | `ov_search`、`ov_read`、`ov_multi_read`、`ov_list`、`add_skill`、`add_resource` | `ov_search` 預設檢索資源和使用者的 skill。`add_resource` 預設關閉，還需要開啟 `enableAddResourceTool` |
| 會話歸檔 | `ov_archive_search`、`ov_archive_expand` | 檢索並展開已歸檔的歷史 |
| 大塊工具輸出 | `openviking_tool_result_read`、`openviking_tool_result_search`、`openviking_tool_result_list` | 讀取服務端單獨存放的工具輸出 |
| 診斷 | `ov_recall_trace` | 檢視自動召回是如何構建的 |

### Hermes 工具

更新後的 Hermes 外部外掛有 7 個工具：`viking_search`、`viking_rule_search`、`viking_read`、`viking_browse`、`viking_remember`、`viking_forget` 和 `viking_add_resource`，沒有 skill 安裝工具。`viking_remember` 通過獨立會話提交一條事實，在抽取完成前就返回；抽取可能新增、合併或跳過這條事實。舊版內建 provider 保留原來的 6 個工具。分發方式的區別見 [Hermes](#hermes)。

<a id="_3-5-type-boundaries-for-writes-and-deletes"></a><a id="_3-5-1-write-boundary"></a><a id="_3-5-2-delete-boundary"></a>

### 寫入與刪除限制

無論刪除來自哪個工具或命令，服務端都做同樣的檢查：

- 呼叫方需要對該 URI 有 manage 許可權；正在被刪除的使用者會被拒絕。
- `viking://` 和 `viking://user` 不能刪除。刪除 `viking://resources`、`viking://agent` 或整個使用者根（如 `viking://user/<id>`）需要 ROOT 角色。非 root 呼叫方不能寫 `viking://temp` 根。
- 呼叫方的 actor-peer 檢視中不可見的 URI 會被拒絕。

這些檢查保護的是名稱空間，不區分內容型別。按型別的限制來自客戶端：

| 入口 | 能刪除 | 客戶端限制 |
|---|---|---|
| MCP `forget`（所有 MCP 整合，包括共享流程的宿主） | 傳入的任意 URI | 除非 `recursive=true`，否則不遞迴；不檢查型別或分數 |
| `ov rm` | 任意 URI | 不確認；`-r` 遞迴刪除 |
| `ov tui` 的 `d` 鍵 | 根目錄和 scope 目錄以外的任意 URI | 需要確認 |
| OpenClaw `memory_forget` | 只能刪記憶檔案 | 不遞迴；按搜尋刪除需唯一高分候選 |
| Hermes `viking_forget` | 一個使用者記憶 `.md` 檔案 | 拒絕目錄和自動生成的摘要檔案 |
| LangChain `viking_forget` | 任意 URI | 預設不提供 |
| Open WebUI | 無 | 沒有刪除工具 |

- **OpenClaw `memory_forget`**：URI 必須匹配使用者、peer 或 agent 的記憶路徑。按搜尋刪除時，只有唯一候選且分數不低於 0.85 才執行，否則列出候選。
- **Hermes `viking_forget`**：拒絕目錄、非 `.md` 檔案、自動生成的 `.abstract.md` 和 `.overview.md`，以及帶 query 或 fragment 的 URI。
- **LangChain `viking_forget`**：只在 `profile="admin"` 或 `allow_forget=True` 時提供；`recursive` 由模型決定。

skill 走單獨的路徑。建立、安裝或替換 skill 用 MCP `add_skill` 工具、OpenClaw 的 `add_skill`、`ov add-skill` 或 `POST /api/v1/skills`；`add_resource` 拒絕 skill URI。刪除 skill 用 `ov skills remove` 或 `DELETE /api/v1/skills/{name}`。MCP `forget` 和 `ov rm` 也能刪掉 skill 目錄，但會留下該 skill 的 privacy 配置。見[技能](../api/04-skills.md)。

<a id="_3-dimensions-in-detail"></a><a id="_3-2-automatic-recall-and-injection"></a>

## 自動召回與會話開場上下文

<a id="_3-2-1-mechanism-foundation-one-shared-pipeline-two-server-side-paths"></a>

### 召回請求如何到達服務端

共享流程的宿主最多依次嘗試三種請求：

1. **context 檢索**。`POST /api/v1/search/search`，帶 `mode: "context"`、`purpose: "coding"` 和會話 ID。預算、配額、查詢擴寫和摘要選項只在你配置後才傳送；否則使用服務端預設值，包括 1,600 token 的注入預算（`max_tokens`）。
2. **舊版 recall**。Context 檢索不可用時，外掛可回退到 `/api/v1/search/recall`。Context 請求返回 HTTP `400` 或 `422` 時，本輪召回結束。Codex 和 Claude Code 會在 hook 提示中顯示服務端錯誤，其他宿主將錯誤寫入 stderr。
3. **普通 find**。最後一步，外掛對 `viking://~/memories` 和 `viking://~/skills` 執行 `find`，在本地排序，並按自己的 token 預算裝填。`recallTokenBudget`、`recallMaxContentChars` 和 `recallPreferAbstract` 只在這一步生效。

共享流程預設的 context 檢索返回記憶、資源和 skill，資源只給摘要，需要全文時由模型自己讀取；舊版 recall 只返回記憶，普通 find 只查記憶和 skill。Hermes 開啟資源召回選項後可以包含資源，閘道器預設檢索記憶、資源和 skill。

服務端對會話 ID 有兩種處理方式：

- **context 模式**（context 檢索和舊版 recall）根據對話擴寫查詢，併為每個會話維護一份已注入記憶的臺帳。擴寫需要同時滿足：`retrieval.enable_intent` 開啟（預設開啟）、會話中已有訊息、存在歸檔概覽或當前訊息。原始查詢始終排第一，後面最多追加三條規劃出的查詢。
- **list 模式**（不傳 `mode` 時的預設值）由意圖分析替換查詢，原始查詢不一定保留，也不使用臺帳。Hermes 的 `viking_search(mode="deep")` 以及 Hermes 召回的首選路徑都走這裡。它們會發送會話 ID，但得不到擴寫和去重。

跨輪去重（`dedup_turns`）：

- 服務端在 context 模式下的預設值是 **0**，即關閉。共享流程傳送 5（`recallDedupTurns`）。直接呼叫 API 時必須自己傳送 `dedup_turns`，只帶會話 ID 不會開啟去重。
- 視窗按訊息條數計算，不按對話輪。同時捕獲使用者和助手訊息時，5 大約覆蓋兩輪。
- 關閉自動捕獲但開啟召回時，訊息數不會增長，已注入過的記憶會在整個會話裡一直被抑制。設定 `OPENVIKING_RECALL_DEDUP_TURNS=0` 可以關閉去重。
- OpenClaw 用 context 檢索併發送會話 ID，但在上下文組裝時關閉去重，因為它注入的上下文每輪重建，不寫入歷史。

<a id="_3-2-2-decision-matrix"></a>

### 各整合的召回方式

下表是預設路徑，開啟[召回摘要](#召回摘要)後請求會有變化。查詢內容是使用者的提問，去掉整合自己之前注入的塊；共享流程還會應用 `recallQueryFilters` 和 `minQueryLength`，同一個提問事件投遞兩次（事件 ID 相同，或 500 ms 內文本相同）時只答復一次。

| 整合 | 觸發時機 | 上下文放在哪裡 |
|---|---|---|
| 共享流程的宿主 | 每次提問 | 宿主提問 hook 的附加上下文（如 `additionalContext`），用 `<openviking-context>` 包裹 |
| Antigravity | 每個使用者輪的第一次模型呼叫；工具迴圈中的後續呼叫和被動喚醒跳過 | `systemMessage` step，留在對話中 |
| OpenCode | 每次提問一次 | 存進訊息 metadata，每個模型 step 複用，不發新請求 |
| DSH | 每個 `agent/pre-step` | 追加為一條使用者訊息 |
| pi | 每個 `context` 事件 | 前置到最後一條真實使用者訊息，本輪提問拿到本輪的記憶 |
| OpenClaw | 每次上下文組裝 | system prompt 中的 `<relevant-memories>`，每輪重建；提問截到 4,000 字元 |
| Hermes | 每次模型呼叫前，5 個字元及以上的輸入 | `<memory-context>`，只追加到本次請求中的當前使用者訊息，不寫入儲存 |
| OpenViking 閘道器 | 每條新的使用者訊息 | 附加在這條訊息末尾 |

<a id="_3-2-3-profile-opening-injection"></a>

### 會話開場上下文

共享流程的宿主在會話開始時注入一個 `<openviking-context>` 塊，包含使用者 profile（`viking://user/<space>/memories/profile.md`）、`preferences/` 和 `entities/` 記憶的索引，以及 `<available-skills>` skill 清單。會話帶有 actor peer 時，還會加入 `viking://user/<space>/peers/<peer>/memories/` 下的同名檔案：profile、preferences 和 entities 沒有訊息範圍，所以即使在 peer 會話中，抽取也會把使用者本人的事實寫到使用者根目錄。使用者根目錄在前；peer profile 是第二個 `<user-profile>` 元素，並去掉與使用者 profile 相同的行；兩個根目錄共用同一份預算：

```text
<openviking-context source="session-start">
<user-profile uri="viking://user/default/memories/profile.md">...</user-profile>
<available-memories>...</available-memories>
<available-skills>
  OpenViking skills (stored in OpenViking, not local files). Before following one, read <dir>/<name>/SKILL.md with the OpenViking read tool.
  viking://user/default/skills/
    - pr-review — Review a pull request against the team checklist.
  viking://agent/skills/
    - deploy-runbook — Shared deployment runbook for the payments service.
</available-skills>
</openviking-context>
```

會話開始的答覆到不了模型的宿主（Kimi Code、OpenCode）改在首次提問時注入。壓縮或恢復會話丟掉了這個塊時，下一次提問會重新發送。pi 把它放進 system prompt，pi 每輪重建 system prompt。OpenClaw 每輪把 `<user-profile>` 放進 system prompt，不注入記憶索引和 skill 清單。Hermes 用自己的讀取邏輯載入 profile 及 preferences、entities 清單，預設預算 6,000 token。閘道器在新對話開頭放入 soul（`soul.md`）和 profile。

預算與限制：

- `profileTokenBudget`（預設 10,000 token）覆蓋 profile 和記憶索引，profile 佔一半：先放使用者 profile，peer profile 使用剩餘部分，剩餘不足 200 token 時只放一行指向其 URI 的提示。兩個根目錄分攤索引預算。profile 超長時保留前 8 行和結尾；清單超長時以 `... +N more` 結尾。token 估算中，CJK 字元按 1.5 token 計，其他文本按每 4 個字元 1 token 計。
- `skillCatalogTokenBudget`（預設 1,200 token，`OPENVIKING_SKILL_CATALOG_TOKEN_BUDGET`）是 skill 清單的獨立預算。`skillCatalog`（`OPENVIKING_SKILL_CATALOG`）或把預算設為 0 都會關閉清單。
- 清單來自一次 `GET /api/v1/skills` 請求。使用者自己的 skill 排在前面，與使用者 skill 同名的帳戶 skill 不再列出。每條描述截到約 40 token。描述放不下時只列名稱；名稱也放不下時以 `... +N more` 結尾，或縮成一行數量。服務端沒有該介面時不注入清單。
- `sessionStartMaxBytes` 按 UTF-8 位元組限制整個塊：Claude Code 和 Codex 為 9,500，因為這兩個宿主會把超過約 10,000 字元的 hook 輸出存成檔案，只顯示預覽；ZCode 為 20,000，因為它會丟棄超過 32 KB 的輸出；其他宿主不設上限。超出上限時，先去掉記憶索引，再去掉 skill 清單。

恢復會話時，profile 沒有變化就不會再次傳送。開啟 `resumeArchiveInject`（預設關閉）後，壓縮或恢復會話時還會把該會話最近一次歸檔的概覽加入這個塊，最多佔 `sessionStartMaxBytes` 的一半。壓縮或恢復會話之後，會話歷史提示（`sessionHistoryPointer`，預設開啟）告訴模型 OpenViking 儲存著完整會話以及如何在其中查詢；第一個答覆能到達模型的事件會送出它。

<a id="_3-2-4-timeout-and-budget-chain"></a>

### 超時與預算

服務端的查詢擴寫在 5 秒後停止（`retrieval.recall_intent_timeout_s`），摘要改寫在 30 秒後停止（`retrieval.recall_rewrite_timeout_s`）。共享流程在開啟擴寫時把 context 請求超時提高到至少 15 秒，請求摘要時至少 45 秒，讓客戶端能等完服務端的每個階段。修改這些值見[調整召回延遲](./19-recall-tuning.md#請求超時)。

同一個宿主事件的所有請求共用一個截止時間，它按事件寫在宿主的 `host.mjs`（`budgets`）中，以落在宿主的 hook 超時之內，所以各請求的超時加起來不會超出它。提問事件的預算：Claude Code 20 秒，Codex 125 秒（包含本地壓縮器），pi 25 秒，其他 hook 宿主 17 秒。

OpenClaw 的 context search 預設 15 秒（`autoRecallTimeoutMs`），之前有一次 500 ms 健康檢查。Hermes 總計 4 秒，單請求 3 秒。兩者都把注入的召回內容限制在 4,000 字元，放不下的條目整條跳過，不截斷。

<a id="_3-2-5-recall-digest"></a>

### 召回摘要

召回摘要讓模型先把召回結果改寫成一份帶引用的簡短要點，再交給 Agent。

**服務端**。context 檢索接受 `rewrite`（`false`、`true` 或 `"auto"`，預設 `false`）和 `rewrite_max_bullets`（預設 6，範圍 1–20）。服務端使用 `query_planner` 模型；`rewrite=true` 且未配置 `query_planner` 時回退到主 `vlm`，`"auto"` 只在配置了 `query_planner` 時執行。摘要以 `OpenViking memory digest:` 開頭，每個要點一行 `- `。每個要點最多 500 字元，必須引用結果中的一個 `viking://` URI；沒有有效引用的要點會被丟棄。模型判斷沒有相關內容時，服務端返回 `stats.rewrite="no_relevant"` 和空塊，這一輪不記入去重臺帳。超過 30 秒時，服務端返回未改寫的塊。

**外掛**。`OPENVIKING_RECALL_COMPRESS` 或共享配置中的 `recallCompress` 選擇模式，`recallRewrite` 仍可作為別名使用。

| 模式 | 行為 |
| --- | --- |
| `off` | 不生成摘要 |
| `server` | 傳送 `rewrite: true`，優先使用服務端摘要 |
| `client` | 使用本地壓縮器；僅 Claude Code 和 Codex |
| `auto` | Claude Code 和 Codex 有本地壓縮器時使用它，否則傳送 `rewrite: "auto"`。其他整合傳送 `rewrite: "auto"` |

所有整合預設 `off`。每個共享流程的宿主、OpenClaw 和 Hermes 外部外掛都支援服務端摘要，且需要服務端支援 context-search rewrite。Hermes 內建 provider 不支援召回摘要。舊值 `1` 和 `0` 分別等同於 `auto` 和 `off`。`no_relevant` 結果會取消本輪注入，外掛不能回退到原始塊。

本地壓縮器（`client` 和 `auto` 使用）：

- **Claude Code** 用 `claude --version` 檢測 `claude`（結果快取 7 天），執行 `claude -p --model sonnet --effort low --strict-mcp-config`。子程序超時預設 110 秒（`recallCompressTimeoutMs`），但提問 hook 的預算可能更早結束它。少於 1,500 字元的輸入不壓縮。引用的 URI 按編輯距離匹配回真實的結果 URI，無法匹配的要點會被丟棄。失敗時注入本地格式化的結果，或注入渲染好的塊。
- **Codex** 從 `~/.codex/models_cache.json` 選擇模型（優先 `gpt-5.3-codex-spark`，其次低 effort 的 `gpt-5.6-luna`；快取 7 天），在只讀的臨時沙箱中執行 `codex exec`，預設超時 110 秒。執行失敗一次後，本地壓縮停用到下一次 `SessionStart`。輸出上限 4,000 字元；失敗時的回退方式與 Claude Code 相同。
- **DSH** 通過發起提問的 Agent 自己的 LLM 服務執行一次模型呼叫。

這些設定只作用於自動召回。模型顯式呼叫 MCP `search` 時，使用它自己傳入的引數。另見[調整召回延遲](./19-recall-tuning.md)。

<a id="_3-2-6-injection-backflow-protection"></a>

### 避免注入內容被重複捕獲

注入的上下文用固定標籤包裹，例如 `<openviking-context>`。捕獲時先去掉這些塊再發送，召回的記憶就不會被當成新對話再次儲存。共享捕獲程式碼還會去掉摘要塊、後設資料圍欄和時間戳字首。TRAE 和 ZCode 使用各自的清理函式，ZCode 的清理函式會去掉三類注入塊。OpenClaw 在捕獲一輪對話和構造下一次召回查詢時都會去掉 `<relevant-memories>`。Hermes 從捕獲批次中丟棄三個只讀工具的呼叫和結果，保留寫入類工具的呼叫。

<a id="_3-3-session-and-commit-lifecycle"></a>

## 捕獲與提交

<a id="_2-3-server-side-session-and-commit-semantics"></a><a id="_3-3-1-mechanism-foundations"></a>

### 服務端會話與提交機制

- **會話隱式建立**。服務端收到某個會話的第一條訊息時建立該會話；帶該會話 ID 的第一次 context 模式召回也會建立。
- **提交分兩個階段**。`POST /api/v1/sessions/{id}/commit` 在第一階段歸檔訊息後返回。響應中帶有第二階段（記憶抽取）的 `task_id`，抽取在後臺執行。提交請求成功不代表抽取已經完成。
- **`keep_recent_count`** 決定提交後會話中保留多少條最近的訊息。服務端預設 0，即全部歸檔。共享流程和 Hermes 都發送 0，只有 takeover 模式下的 pi 傳送最近 3 個使用者輪對應的確切訊息數；OpenClaw 在閾值提交時傳送 10，在 reset、`memory_store` 和壓縮時傳送 0。
- **自動提交策略**。會話可以帶一個自動提交策略：服務端在每次寫入訊息時以及設定策略時檢查的待提交 token 閾值，以及一個空閒超時。策略可以通過 `POST /api/v1/sessions`、`PATCH /api/v1/sessions/{id}/config`、SDK、`ov session new --auto-commit-policy-json` 與 `ov session config set` 設定，也可以通過 `server.user_config_defaults.auto_commit_policy` 為所有新會話設定。策略需要 OpenViking 服務端 0.4.13 或更高版本，為已有會話設定策略需要 0.4.14。共享流程在會話第一次寫入後才設定策略，所以服務端早於 0.4.14 時，會話只在壓縮或會話結束時提交。空閒超時還需要服務端開啟 `memory.session_auto_commit.enabled=true`：它預設 `false`，關閉時空閒掃描器不會啟動；火山引擎託管的 OpenViking 服務預設已開啟。
- **批次寫入**。共享流程每次 `POST /messages/batch` 最多傳送 100 條訊息，與服務端上限一致；批次介面返回 404 或 405 時改為逐條傳送。
- **大塊工具輸出單獨存放**。服務端把超過 20,000 字元的工具輸出移到單獨的記錄中，留下 `tool_output_ref`。外掛把自己的上限（`captureToolMaxChars`）提高到 1,000,000，只作為兜底。

<a id="_3-3-2-regular-commit-triggers"></a>

### 各整合何時提交

共享流程的規則：

- **輪次結束**時捕獲宿主 transcript 中位於會話游標之後的輪次。游標只越過服務端已接受或離線佇列已接收的訊息。
- **會話中**由服務端提交。會話第一次寫入後，外掛為會話設定一次[自動提交策略](#服務端會話與提交機制)：`commitTokenThreshold` 個待提交 token（預設 100,000）和 `commitIdleSeconds` 秒空閒（預設 1,800；0 表示不設，低於 300 的值按 300 計）。外掛自己從不檢查閾值。
- **壓縮前**外掛捕獲並提交，除非 `autoCommitOnCompact` 為 `false`。宿主可能還在寫最後一條助手訊息時，這條訊息留給下一次捕獲。
- **會話結束時**外掛捕獲並提交。
- **會話開始時**外掛重放離線佇列，除非捕獲已關閉。

哪些宿主缺少會話結束或壓縮前提交，見[宿主差異](#host-differences)。其他細節：

| 整合 | 細節 |
|---|---|
| Claude Code | `SubagentStop` 捕獲並提交子代理自己的會話。`PreCompact` 始終在 hook 內執行，因為宿主緊接著就會重寫 transcript |
| Codex、TraeCode CLI 2.0 | `SessionEnd` 始終在分離的 worker 中執行，Codex 預設只給它 1 秒，最多 3 秒。`PreCompact` 在 hook 內執行 |
| Kimi Code | `Interrupt`（Kimi Code 在取消的輪次後觸發它而不是 `Stop`）像 `SessionEnd` 一樣捕獲並提交，在 hook 內執行，預算 2 秒 |
| GitHub Copilot | Copilot 在 `agentStop` 之後稍晚才把每一輪寫進 transcript：互動式 TUI 中分離的捕獲程序仍能讀到它；headless `-p` 執行中回覆隨 `sessionEnd` 的捕獲發出 |
| pi | `/viking commit` 立即提交。開啟 takeover 時由 takeover 負責提交：外掛不設服務端策略，takeover 按自己的 token 閾值提交 |
| OpenClaw | 每輪結束後達到 `tokenBudget × commitTokenThresholdRatio`（預設 128,000 × 0.5）。`/new`、`/reset` 和 `memory_store` 提交併等待。`compact()` 提交，並最多等待 5 分鐘完成抽取 |
| Hermes（內建） | 會話中不提交。會話結束、會話切換（`/new`、`/resume`、`/branch`、fork 型壓縮）、gateway 快取驅逐，以及退出處理器會提交；`/undo` 和原地壓縮不提交 |
| OpenViking 閘道器 | 待提交 100,000 token 時提交，保留最近 10 條訊息；空閒 30 分鐘提交。也可以改由服務端提交 |
| ov CLI | `ov session commit`；`ov add-memory` 會建立、寫入並提交自己的會話 |

<a id="_3-3-3-shutdown-method-×-harness-outcome-matrix"></a>

### 退出時會發生什麼

在有會話結束事件的宿主上，正常退出會捕獲剩餘內容並提交。[宿主差異](#host-differences)中“會話結束時提交”一列不為空的宿主（以及 0.145 之前的 Codex）不提交會話的最後一段：已捕獲的訊息留在服務端會話中，等服務端的[空閒提交](#服務端會話與提交機制)或同一會話之後的某次提交。外掛已經隨策略傳送了空閒時間，客戶端不需要額外設定。

`kill -9` 或崩潰之後沒有任何整合會提交，空閒提交是唯一的兜底。各宿主特有的退出行為：

| 整合 | 退出時 |
|---|---|
| Claude Code | `SessionEnd` 把提交交給自成程序組的分離 worker，SIGHUP 不會終止它 |
| Codex | 連按兩次 Ctrl+C 屬於正常退出，會觸發 `SessionEnd`；只按一次不會 |
| Qoder CLI | `SessionEnd` 在 `/exit` 和 headless `-p` 執行結束時觸發 |
| GitHub Copilot | `sessionEnd` 在 `/exit` 和 headless `-p` 執行結束時觸發；在第一次提問前就關閉的會話沒有 `sessionEnd` |
| OpenCode | 刪除會話時提交 |
| DSH | `session/dispose` 給每個會話一次 3 秒預算內的提交。第二次 Ctrl+C 會強制退出，跳過提交。Web 形態下關閉瀏覽器標籤頁不會觸發 teardown |
| pi | `session_shutdown` 在 3 秒預算內提交，takeover 開啟時除外 |
| OpenClaw | `session_end` 處理器不提交。歸檔依賴 `/new`、`/reset` 和閾值 |
| Hermes（內建） | 退出處理器最多用 10 秒等待上傳完成，然後提交；上傳沒有完成就跳過提交，不提交半個會話。SIGTERM 和 SIGHUP 預設有 1.5 秒寬限期，Hermes 的退出看門狗可能中斷較慢的提交 |
| LangChain、Open WebUI、Agent Plugins、MCP 客戶端 | 沒有會話 hook。MCP 代理退出時傳送的 `DELETE /mcp` 只關閉協議會話。LangChain 依賴呼叫方的 `close()` |

<a id="_3-3-4-pending-queue-offline-compensation-comparison"></a>

### 離線重試

| 整合 | 寫入失敗時 |
|---|---|
| 共享流程的宿主 | 磁碟佇列，會話開始時重放，保留 7 天 |
| OpenClaw | 沒有佇列，失敗的輪次不會重發 |
| Hermes（內建） | 上傳在程序內執行緒中執行，不從磁碟重放。`$HERMES_HOME/openviking/pending_sessions/` 下的待提交標記讓之後的啟動能提交已退出程序留下的會話（僅 POSIX） |
| OpenViking 閘道器 | 不重試；結束的輪次儲存失敗時，由下一輪結束時補上 |
| LangChain | 提交失敗時在下一次 record 時重試，只儲存在記憶體中。部分寫入會丟擲 `OpenVikingPartialWriteError`，附帶計數，呼叫方可據此重試剩餘訊息 |
| 日誌匯入 | SQLite 游標庫，崩潰後核對服務端訊息數 |

共享流程的離線佇列：

- 佇列在 `~/.openviking/pending`。每次會話開始最多重放 50 條（Kimi Code 為 2 條），每條最多試 3 次；某條重放失敗時停止，以保證順序。
- 網路錯誤、408、429、5xx，以及不是服務端應答的 2xx（如閘道器的登入頁）入隊；其他 4xx 不入隊，服務端拒絕的內容不再發送。
- 因憑據被拒或無法入隊的寫入留給下一次捕獲。

<a id="_3-3-5-subagent-session-comparison"></a>

### 子代理

| 整合 | 子代理處理 |
|---|---|
| Claude Code | 每個子代理有自己的會話 `cc-<id>__subagent-<agent_id>`。`SubagentStop` 傳送它的 transcript 並提交 |
| OpenCode | 子代理使用 `oc-<parent>__subagent-<child>` 會話 |
| DSH | 子代理的事件進入它自己的子會話 |
| 其他共享流程的宿主 | 不捕獲子代理；GitHub Copilot 也不給子代理注入召回 |
| Hermes | 委派任務以 `skip_memory=True` 執行，子代理沒有 OpenViking 會話、召回或工具，輸出也不會被捕獲 |
| OpenClaw | 有獨立會話 ID 的子代理有自己的會話。可以用 `bypassSessionPatterns` 排除會話 |
| 日誌匯入 | Claude Code 介面卡跳過 sidechain 和 meta 記錄，子代理對話不會匯入 |

`skipSubagentSessions` 在支援子代理捕獲的整合上關閉它。

<a id="_3-4-compaction-takeover"></a><a id="_3-4-1-decision-matrix"></a>

## 宿主壓縮

宿主縮減上下文時，共享流程在壓縮前捕獲並提交，摘要由宿主生成；沒有壓縮前事件的宿主見[宿主差異](#host-differences)。壓縮之後，會話歷史提示把模型指向完整會話；壓縮丟掉了開場上下文時，下一次提問重新發送 profile。pi 和 OpenClaw 可以用 OpenViking 的歸檔替換宿主的摘要，閘道器則自己寫摘要。

| 整合 | 差異 |
|---|---|
| pi | 開啟 takeover 時，提交併等待歸檔概覽，用它替換 pi 的摘要；失敗時 pi 照常壓縮 |
| OpenClaw | 外掛接管壓縮：`compact()` 提交併等待，下一次上下文組裝從服務端重建歷史 |
| Hermes（內建） | fork 型壓縮提交舊會話；原地壓縮不做任何處理 |
| OpenViking 閘道器 | 對話用到模型上下文視窗的 90% 時，讓同一個模型寫摘要替換較早的內容，任何客戶端都適用 |

<a id="_3-4-2-pi-takeover"></a>

### pi takeover

- **改變了什麼**。pi 自己的歷史不會被修改。擴充改寫每次 `context` 事件中傳送的訊息：邊界之前的內容合併成一條合成使用者訊息 `[OpenViking Session Context]`，內容是截到 3,000 token 的歸檔概覽。它的時間戳取第一條保留訊息之前的時刻，讓發給 provider 的請求保持穩定，prompt 快取繼續生效。
- **何時執行**。由 token 壓力觸發，而不是 pi 的壓縮事件：約 30,000 token，保留最近 3 個使用者輪。提交時把這 3 輪對應的確切訊息數作為 `keep_recent_count` 傳送。
- **摘要來源**。該次提交產生的歸檔概覽，每 2 秒輪詢一次，最多 15 次。邊界作為 `ov-takeover` 條目存在 pi 的 branch 中，重啟後仍然有效。
- **何時回退**。指紋不匹配、歷史短於邊界或缺少概覽時，pi 使用完整歷史。如果概覽一直為空，邊界不移動，待提交計數歸零，重新累積後再試。
- **pi 自己的壓縮**。takeover 成功時，`session_before_compact` 把 OpenViking 摘要返回給 pi。沒有 `firstKeptEntryId` 時，pi 執行預設壓縮。

<a id="_3-4-3-openclaw-contextengine"></a>

### OpenClaw 上下文引擎

- OpenClaw 把外掛註冊為上下文引擎，並設定 `ownsCompaction: true`，宿主不再自己生成摘要。
- 上下文組裝分兩部分。`transformContext` 只新增召回，前面有五道 passthrough 檢查。主組裝呼叫 `getSessionContext(tokenBudget)`，用服務端的返回替換宿主的即時歷史，按四檔預算切分，前面有三道 passthrough 檢查和一個訊息清洗步驟。
- `compact()` 以 `keep_recent_count` 0 提交，每 500 ms 輪詢一次，最多 5 分鐘，然後把歸檔概覽作為摘要返回。
- `ingest()` 和 `ingestBatch()` 有意不做任何事；對話在每輪結束後捕獲。
- 存在歸檔時，system prompt 會加入一段簡短指引，要求模型在回答“沒有相關資訊”之前先重讀摘要，並用 `ov_archive_search` 至少嘗試兩組關鍵詞。

<a id="_3-4-4-pi-vs-openclaw-takeover"></a>

### pi 與 OpenClaw 接管對比

| | pi takeover | OpenClaw 上下文引擎 |
|---|---|---|
| 宿主契約 | 在 `context` 事件中改寫訊息 | 上下文引擎，`ownsCompaction: true` |
| 歷史來源 | pi 本地的 branch | 服務端的會話上下文 |
| 觸發 | 客戶端 token 閾值（30,000，保留最近 3 個使用者輪） | 宿主每次呼叫 assemble 或 compact |
| 結果 | 一條合成使用者訊息，最多 3,000 token | 重建的訊息列表，加上壓縮摘要 |
| 失敗時 | 完整歷史 | 宿主的即時訊息 |
| 召回 | 帶會話 ID 的 context 檢索，跨輪去重 | 帶會話 ID 的 context 檢索，組裝時不去重 |

<a id="_3-6-degradation-and-fault-tolerance"></a><a id="_3-6-1-decision-matrix"></a>

## 服務端不可用時

召回出錯時，宿主可以在沒有注入記憶的情況下繼續。但請求仍可能讓提問一直等到請求結束或到達截止時間；出錯後能繼續，不代表不用等待。

| 整合 | 服務端不可達 | 等待 |
|---|---|---|
| 共享流程的宿主 | 不注入，捕獲進入離線佇列 | 最多到事件預算 |
| OpenClaw | 500 ms 健康檢查失敗時跳過召回 | 只有 `memory_store` 的錯誤會返回給模型；`compact()` 最多可能等 5 分鐘 |
| Hermes（內建） | 失敗的連線在 30 秒內不重試，除非連線設定改變 | 召回在 4 秒總預算內等待，然後不帶上下文繼續 |
| OpenViking 閘道器 | 請求照常轉發，只是不帶記憶 | 召回最多等 2 秒 |
| ov CLI | 多數命令以狀態碼 1 退出；表格模式的 `ov status` 和 `ov health` 即使不健康也退出 0 | 不適用 |

共享流程的細節：

- 每個事件自己捕獲錯誤，宿主照常繼續。召回或捕獲前不做健康檢查。
- 召回等待自己的請求，最多到該事件的預算；不支援 context 檢索的服務端會被記住，之後直接走回退路徑。
- 安裝後從未配置的外掛（沒有 `ovcli.conf`、沒有 `ov.conf`，環境中也沒有服務端）什麼都不做。

<a id="_3-6-2-common-timeouts"></a>

### 共享超時與鎖

共享流程的 HTTP 超時為 15 秒（最小 1 秒）。MCP 代理請求 15 秒超時，退出時傳送的 `DELETE /mcp` 為 2 秒。每個會話一把鎖，為同一會話的事件排序；它等待 5 秒，60 秒後視為過期，會話結束或壓縮時的捕獲會等它更久，以免丟掉最後一次提交。正在重放的佇列條目 10 分鐘後被回收。MCP 代理不處理 SIGHUP，關閉終端時不會發送 `DELETE /mcp`；服務端以無狀態方式執行 MCP，不會留下殘留狀態。

<a id="_3-1-integration-forms-installation-and-configuration"></a><a id="_3-1-1-decision-matrix"></a>

## 安裝、會話與配置

從會話 ID 字首可以看出服務端上的會話由哪個整合寫入。

| 整合 | 安裝方式 | 會話 ID | 配置來源 |
|---|---|---|---|
| 共享流程的宿主 | [統一安裝器](#統一安裝器) | `<字首><會話 id>`，字首見下文 | 共享配置，`plugin.<宿主>` |
| Claude Code | 也可以用外掛市場 | 子代理 `cc-<id>__subagent-<agent_id>` | |
| Codex、TraeCode CLI 2.0 | 也可以用 `codex plugin marketplace add`；TraeCode CLI 用 `--harness trae-cli` | TraeCode CLI 同 Codex | |
| OpenCode | 也可以用 npm（`@openviking/opencode-plugin`）或原始碼 | 子代理 `oc-<parent>__subagent-<child>` | |
| DSH | 也可以用 `dsh plugin add @openviking/dsh-memory-plugin` 或 Desktop 的外掛頁 | | 之後是 Cordis patch |
| OpenClaw | ClawHub、npm 安裝器或離線包；之後執行 `openclaw openviking setup` | 會話 UUID，或會話 key 的 SHA-256 | `openclaw.json` 和少量環境變數 |
| Hermes（內建） | 隨 Hermes 釋出；執行 `hermes memory setup openviking` | Hermes 自己的會話 ID | `.env`、關聯的 `ovcli.conf` 和 Hermes `config.yaml` |
| OpenViking 閘道器 | 不裝客戶端：改 Base URL 和 API Key | 閘道器識別出的每段對話一個會話 | Studio 中的上下文配置 |
| ov CLI | npm、`uv tool install`、cargo 或 GitHub Releases | 不管理 | `ovcli.conf` profile |

會話字首：`cc-` Claude Code、`cx-` Codex 與 TraeCode CLI、`cu-` Cursor、`tr-` TRAE、`trcn-` TRAE CN、`zc-` ZCode、`kc-` Kimi Code、`cb-` CodeBuddy Code、`qd-` Qoder CLI、`cp-` GitHub Copilot、`ag-` Antigravity、`oc-` OpenCode、`dsh-` DSH、`pi-` pi。

“共享配置”指[配置與工作區檔案](#配置與工作區檔案)中分層的外掛配置。

<a id="_3-1-2-unified-installer"></a>

### 統一安裝器

`examples/memory-plugin-shared/install.sh` 安裝全部共享流程的宿主：Claude Code、Codex、TraeCode CLI 2.0、Cursor、TRAE、TRAE CN、ZCode、Kimi Code、CodeBuddy Code、Qoder CLI、GitHub Copilot、Antigravity、OpenCode、pi 和 DSH，也可以安裝 ov CLI。OpenClaw 和 Hermes 有各自的安裝渠道。需要知道的幾點：

- 不帶 `--harness` 時顯示多選選單。各外掛自帶的 setup 指令碼會替你傳入 `--harness`。通過 `curl` 管道執行時，從 `/dev/tty` 讀取輸入。
- 從文件站下載；在倉庫 checkout 中執行時，使用本地 checkout。
- hook 和 MCP 條目帶有 `OPENVIKING_INTEGRATION_ID` 標記，重新執行只替換自己的條目，不動其他工具的條目。每個被修改的檔案先備份為 `.bak`，再以 `0600` 許可權原子替換。
- 憑據步驟為本地服務端、OpenViking Service 或自定義 URL 寫入 `~/.openviking/ovcli.conf`。已有配置會先顯示當前值（API key 打碼），再讓你選擇保留或修改。
- `--uninstall` 支援 Cursor、TRAE、TRAE CN、ZCode、Kimi Code、CodeBuddy Code、Qoder CLI、GitHub Copilot 和 Antigravity。其他整合通過宿主自己的外掛管理解除安裝，安裝結束時會列印對應命令。
- 需要 Node.js 18 或更高版本。

<a id="_3-1-3-credential-systems"></a>

### 憑據來源

一共有四套憑據體系，各自使用不同的變數名和請求頭。連線失敗時，先確認整合用的是哪一套。

| 使用方 | 服務端 URL | API key | 身份 | 認證頭 |
|---|---|---|---|---|
| 共享流程的宿主、Agent Plugins | `OPENVIKING_URL`，其次 `OPENVIKING_BASE_URL` | `OPENVIKING_BEARER_TOKEN`，其次 `OPENVIKING_API_KEY` | `OPENVIKING_ACCOUNT`、`OPENVIKING_USER`、`OPENVIKING_PEER_ID` | 只有 `Authorization: Bearer` |
| OpenClaw | `OPENVIKING_BASE_URL`，其次 `OPENVIKING_URL` | `OPENVIKING_API_KEY` 或 SecretRef | `OPENVIKING_ACCOUNT_ID`、`OPENVIKING_USER_ID` | `X-API-Key` |
| Hermes | `OPENVIKING_ENDPOINT` | `OPENVIKING_API_KEY` | `OPENVIKING_ACCOUNT`、`OPENVIKING_USER`、`OPENVIKING_AGENT` | 同時傳送 `X-API-Key` 和 `Bearer`。有 key 時不發租戶頭，服務端要求時補發並重試一次 |
| ov CLI | `ovcli.conf` | `ovcli.conf` | `--account`、`--user`、`--actor-peer-id` | `X-API-Key`；按 `auth_mode` 使用 Basic 或 Bearer。含兩個及以上點號的 key 也會以 Bearer 傳送 |

共享流程的規則：

- `OPENVIKING_CREDENTIAL_SOURCE`（`env`、`cli` 或 `auto`，預設 `auto`）決定憑據來源。`auto` 下，環境中只要有任一憑據變數就以環境為準；只有一個都沒設、且 `ovcli.conf` 中有憑據時，外掛才改用該檔案。`env` 不讀任何檔案，URL 預設為 `http://127.0.0.1:1933`。
- hook 和 MCP 代理用同一個函式解析連線，且都不讀取工作目錄，所以從外掛目錄啟動的代理與 hook 連到同一個服務端，使用同一身份。
- `X-OpenViking-Account` 和 `X-OpenViking-User` 只在 trusted 模式下發送。使用 API key 時，服務端從 key 中讀取身份。

完整的解析順序見[客戶端配置欄位](../configuration/02-client.md#連線與鑑權)和[外掛開發指南](./18-plugin-development.md#_4-2-憑據不是普通-workspace-配置)。

<a id="_3-1-4-configuration-layers"></a>

### 配置與工作區檔案

共享流程的宿主按以下優先順序（從高到低）讀取行為配置：`OPENVIKING_*` 環境變數、每機工作區登錄檔、倉庫的 `.openviking/config.local.json` 和 `.openviking/config.json`、`ovcli.conf` 的 `plugin.<harness>`、`ovcli.conf` 的 `plugin`，以及 `ov.conf` 中舊的 harness 段。工作區檔案不能設定 URL、key 或其他憑據。見[外掛配置](../configuration/02-client.md#外掛配置)和[工作區配置](../configuration/02-client.md#工作區配置)。OpenClaw 讀取 `openclaw.json`，Hermes 讀取自己的 `.env` 和 `config.yaml`。

**工作區 peer**。共享流程預設用倉庫規範化後的 `origin` URL 推導一個 peer 來標記記憶，所以同一倉庫的所有 clone 共用一個 peer。不在倉庫中時不傳送 peer，記憶進入使用者自己的空間。可以用 `peer.source` 和 `.openviking/config.json` 修改，見[工作區 peer](../configuration/02-client.md#工作區-peer)。OpenClaw 根據 `peer_role` 和 `peer_prefix` 推導 peer；`peer_role=sender` 時，如果宿主沒有提供傳送者，工具呼叫會失敗。Hermes 預設不設助手 peer，除非由 `OPENVIKING_AGENT`、關聯的 OpenViking peer 或 YAML 的 `agent` 鍵設定。Agent Plugins 不傳送 peer。

只對部分整合生效的設定：

- `OPENVIKING_WRITE_PATH_ASYNC`：寫入可以在後臺完成的宿主，即[宿主事件參考](#host-events)中“寫入可脫離程序”為“是”的宿主。
- `OPENVIKING_RECALL_COMPRESS=client`：Claude Code 和 Codex。`server` 和 `auto` 適用於[召回摘要](#召回摘要)中列出的所有整合。
- `OPENVIKING_SEAL_SECRETS`（`sealSecrets`）：Claude Code 和 pi，見 [Claude Code 的封存金鑰](./02-claude-code.md#seal-secrets)和 [pi 的封存金鑰](./11-pi.md#seal-secrets)。
- 工作區檔案、`ovcli.conf` 的 `plugin` 段、`OPENVIKING_RECALL_DEDUP_TURNS`、`OPENVIKING_RECALL_QUERY_EXPANSION`、`OPENVIKING_PEER_SOURCE`、提交策略相關設定和 skill 清單相關設定：所有共享流程的宿主，不包括 OpenClaw 和 Hermes。

<a id="_3-7-additional-ux-comparison"></a>

## 其他宿主功能

| 整合 | 附帶的 skill | 額外功能 |
|---|---|---|
| 共享流程的宿主 | 5 個：`openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search`、`ov-memory-doctor` | `viking://` 防護；`ov-memory-doctor` 體檢 |
| Claude Code | 同上 | 狀態列；`/openviking-memory:ov` 顯示服務端狀態、身份和注入內容的來源；配置嚮導；本地召回壓縮器；[封存金鑰](./02-claude-code.md#seal-secrets)（`sealSecrets`） |
| Codex、TraeCode CLI 2.0 | 同上 | 配置嚮導；本地召回壓縮器 |
| Cursor | 同上，外加一條常駐 rule | |
| Antigravity | 同上，每個也可以用 `/<name>` 呼叫 | |
| OpenCode、DSH | 同上；關閉外掛自己的 MCP 服務時不提供 | |
| pi | 同上；`mcpEnabled` 為 `false` 時不提供 | 狀態列；`/viking`、`/viking commit`；[封存金鑰](./11-pi.md#seal-secrets)（`sealSecrets`） |
| OpenClaw | 四個外掛 skill，含 `openviking-rule-search` | `/add-resource`、`/add-skill`、`/ov-search`、`/ov-query-config`、`/ov-recall-trace`；配置嚮導檢查 key 的角色和版本相容性 |
| Hermes（內建） | 無 | 配置嚮導；`hermes memory status` 列出環境變數覆蓋項 |
| ov CLI | 無 | CLI 本身；`ov config` |

`viking://` 防護：檔案工具的路徑是 `viking://` URI 時，呼叫被拒絕，並提示改用 OpenViking 工具；shell 命令中包含這種 URI 時照常執行，只附帶一條提示。各宿主檢查的範圍見[宿主差異](#host-differences)中的“`viking://` 防護”一列。

<a id="_4-harness-profile-cards"></a>

## 各整合說明

共享流程的宿主都從 `examples/agent-hook-plugin/` 釋出（外掛版本均為 1.0.1），共用一個 hook 入口、一個 MCP 代理和同一組 skill。它們與基線的差異見[宿主差異](#host-differences)，差異的原因寫在各自的頁面上。

<a id="claude-code"></a><a id="codex"></a><a id="codex-與-traecode-cli-2-0"></a><a id="trae-cli-traecode-cli-2-0"></a><a id="cursor"></a><a id="trae-與-trae-cn"></a><a id="trae-trae-cn-ide-editions"></a><a id="zcode"></a><a id="kimi-code"></a><a id="kimicode"></a><a id="codebuddy-code"></a><a id="qoder-cli"></a><a id="github-copilot"></a><a id="antigravity"></a><a id="opencode"></a><a id="dsh-deepseek-harness"></a><a id="dsh"></a><a id="pi-pi-coding-agent-extension"></a><a id="pi"></a>

| 宿主 | 安裝形式 |
|---|---|
| [Claude Code](./02-claude-code.md) | 外掛市場外掛 |
| [Codex 與 TraeCode CLI 2.0](./04-codex.md) | 外掛市場外掛 |
| [Cursor](./12-cursor.md) | hook 與 MCP 配置，外加一條常駐 rule |
| [TRAE 與 TRAE CN](./13-trae.md) | hook 與 MCP 配置 |
| [ZCode](./23-zcode.md) | 合併進 `~/.zcode/cli/config.json` |
| [Kimi Code](./24-kimicode.md) | Kimi Code 託管外掛 |
| [CodeBuddy Code](./20-codebuddy.md) | 本地 marketplace 外掛 |
| [Qoder CLI](./21-qoder.md) | 本地 marketplace 外掛 |
| [GitHub Copilot](./22-copilot.md) | 寫入 `$COPILOT_HOME` 的 hook 與 MCP 配置 |
| [Antigravity](./25-antigravity.md) | 桌面應用與 `agy` CLI 共用的外掛 |
| [OpenCode](./10-opencode.md) | npm 外掛，在 OpenCode 程序內執行 |
| [DSH](./17-dsh.md) | 同進程 Cordis 外掛 |
| [pi](./11-pi.md) | 原生擴充 |

下面三個整合不執行共享流程，行為分別說明。

### OpenClaw

[OpenClaw 外掛](./03-openclaw.md)。接管壓縮的 context-engine 外掛，包含 16 個工具（預設啟用 15 個）、5 個斜槓命令、生命週期 hook、Gateway HTTP 路由，以及受功能開關控制的 RPC 方法。

- `memory_recall` 檢索記憶，`ov_search` 檢索資源和使用者的 skill；通過顯式引數，兩個工具都能查另一類內容。
- 自動召回走帶會話 ID 的 context 檢索；上下文組裝時不做跨輪去重，因為注入內容每輪重建。預設每條召回的記憶多一次 read（`recallPreferAbstract=false`）。
- 退出不提交。歸檔依賴 `/new`、`/reset` 和閾值。沒有離線佇列，失敗的輪次不會重發。
- `compact()` 最多可能阻塞 5 分鐘。
- 配置嚴格校驗：有未知鍵或非法值時，外掛進入 setup-only 模式。
- 提交閾值是 `tokenBudget`（預設 128,000）乘以 `commitTokenThresholdRatio`（預設 0.5）。

<a id="hermes-nous-research"></a>

### Hermes

[Hermes Agent](./05-hermes.md)。根據版本不同，Hermes 使用目錄外掛或名為 `openviking` 的內建 provider：

- **目錄外掛**在本倉庫的 [`examples/hermes-plugin`](https://github.com/volcengine/OpenViking/tree/main/examples/hermes-plugin) 中維護。先執行 `hermes plugins install openviking --enable`，再執行 `hermes memory setup openviking`。
- **內建 provider** 存在於舊版 Hermes 的 `plugins/memory/openviking` 中，無需安裝。本頁的 Hermes（內建）行描述 [Hermes 提交 `989798c`](https://github.com/NousResearch/hermes-agent/tree/989798cd5e691230b54b2ea72e5937b68133014c/plugins/memory/openviking) 時的內建 provider。

仍包含內建 provider 的版本會優先載入內建副本。當更新從已配置 OpenViking 的 profile 中移除內建副本時，Hermes 會自動嘗試安裝目錄外掛。provider 名、配置和已存資料均保持不變。

兩者是獨立的程式碼庫。行為差異如下：

| | 內建 provider（Hermes `989798c`） | 外部外掛（本倉庫） |
|---|---|---|
| 會話中的提交 | 只在會話邊界 | 待提交 token 達到 20,000 時後臺提交（`commit_token_threshold`） |
| 召回摘要 | 不支援 | 可選的服務端摘要（`recall_compress`） |
| 映象 Hermes 內建記憶 | 只同步新增 | 同步新增、替換和刪除，用 URI 登錄檔跟蹤 |
| `viking_forget` | 帶明確使用者 ID 的使用者記憶檔案 | 還接受 `viking://~/`，拒絕不帶使用者 ID 的路徑，刪除前檢查歸屬 |
| cron、子代理和 flush 上下文 | 該提交中沒有說明 | 召回可用；跳過自動寫入和映象 |

上述固定提交中內建 provider 的行為：

- 每次模型呼叫前召回，走帶會話的 `search/search`，以 `/find` 作為回退。預設值：6 條結果、分數閾值 0.15、4,000 字元、總計 4 秒、單請求 3 秒。
- `viking_remember` 把事實原樣通過獨立會話傳送並提交，返回 `status: submitted`。
- 提交不保留訊息（`keep_recent_count` 0）。上傳不持久化，但在 POSIX 上，待提交標記讓之後的啟動能提交已退出程序留下的會話。
- 記憶寫入 `viking://user/<uid>/memories/`；設定了 peer 時寫入 `viking://user/<uid>/peers/<peer>/memories/`。
- 關聯 OpenViking 的 `ovcli.conf` profile 會清除 Hermes `.env` 中的 5 個連線變數。`hermes backup` 會包含 `$HOME` 下預設或由環境變數指定的 `ovcli.conf`；通過 YAML 關聯的檔案需要單獨備份。

<a id="_5-ov-cli-command-reference"></a><a id="_5-1-command-tree"></a><a id="_5-2-global-options-and-unique-mechanisms"></a><a id="_5-3-capabilities-only-the-cli-has"></a>

### ov CLI

[安裝與使用 CLI](../getting-started/05-cli-setup.md)。`ov` 是 REST API 的 Rust 客戶端，沒有宿主事件、自動召回或壓縮處理；每個動作都是由你或指令碼執行的命令。執行 `ov --help` 檢視命令列表，JSON 輸出見 [CLI 輸出格式](../api/01-overview.md#cli-輸出格式)。

CLI 提供而外掛沒有的能力：多個 `ovcli.conf` profile、帳戶與使用者管理（`ov admin`）、用 `--sudo` 執行 root 操作、隱私策略管理（`ov privacy`）、快照、備份與恢復、匯出與匯入、`ov reindex`、在本地生成 root key（`ov system crypto init-key`）、`ov tui` 檔案瀏覽器，以及會話自動提交策略（`ov session new --auto-commit-policy-json`、`ov session config set`）。其中的服務端操作也可以通過 HTTP API 和 SDK 完成。

在指令碼中需要注意：

- `ov rm` 不確認就刪除；`-r` 遞迴刪除。
- 服務端報告不健康時 `ov health` 仍退出 0，表格模式的 `ov status` 始終退出 0。
- `echo_command` 開啟時（預設開啟），`find`、`search`、`ls`、`tree`、`grep` 和 `glob` 會先在標準輸出列印一行 `cmd: …` 再輸出結果，使用 `-o json` 時也是如此。
- 大多數命令在 compact JSON 模式下輸出 `{"ok": true, "result": …}` 或 `{"ok": false, "error": …}`；`ov config` 系列命令輸出 `{"status": "ok", "result": …}`。
- 執行命令前必須配置顯示語言；在非互動 shell 中未配置時，CLI 以狀態碼 2 退出。
- `ov doctor` 只存在於用 `uv tool install openviking` 安裝的 Python 包中，用於檢查服務端的 `ov.conf`。npm 和 cargo 安裝的二進位制不包含它。

<a id="_6-custom-agent-integration-guide"></a><a id="_6-1-integration-path-×-capabilities-you-get"></a>

## 自建整合

如果你的 Agent 不在上面的列表中，按需要的行為選擇工作量最小的方式：

| 方式 | 工作量 | Agent 可用的工具 | 自動召回與捕獲 | 提交 |
|---|---|---|---|---|
| [OpenViking 閘道器](../guides/15-gateway.md) | 幾分鐘 | 服務端 MCP 工具，由閘道器執行 | 閘道器完成 | 閘道器完成 |
| [通過 MCP 連線](#通過-mcp-連線) | 幾分鐘 | 服務端 MCP 工具 | 無；由模型自己呼叫工具 | 只有 `remember`，在它自己的會話中 |
| [Agent Plugins 外掛包](./15-agent-plugins.md) | 幾分鐘 | 服務端 MCP 工具，外加教模型使用這些工具的 skill | 無 | 只有 `remember` |
| [HTTP API、SDK 或 LangChain](#呼叫-http-api-或-sdk) | 幾小時 | 取決於你呼叫的介面 | 自己實現，或使用 LangChain 中介軟體 | 由你決定 |
| [新增一個共享流程的宿主](#複用共享外掛程式碼) | 幾天 | 通過代理使用服務端 MCP 工具 | 繼承整條[基線](#shared-baseline) | 取決於你接入的宿主事件 |

<a id="_6-2-path-1-direct-mcp-connection-recommended-starting-point"></a>

### 通過 MCP 連線

支援 Streamable HTTP 的客戶端可以連線服務端的 `/mcp`。下面的示例使用常見的 `mcpServers` 格式；其他客戶端的欄位見 [MCP 客戶端](./06-mcp-clients.md)。

```json
{
  "mcpServers": {
    "openviking": {
      "url": "http://127.0.0.1:1933/mcp",
      "headers": {
        "Authorization": "Bearer <api_key>"
      }
    }
  }
}
```

使用使用者或管理員 API key，服務端從 key 中讀取帳戶和使用者。`X-OpenViking-Account` 和 `X-OpenViking-User` 只在 trusted 身份模式下生效，不能覆蓋普通 key 的身份。需要工作區 peer 上下文時，新增 `X-OpenViking-Actor-Peer`，見[認證](../guides/04-authentication.md)。只支援 stdio 的客戶端可以使用 [Agent Plugins 代理](./15-agent-plugins.md)。直接通過 MCP 連線沒有自動召回、捕獲或提交。

<a id="_6-3-path-2-programmatic-integration"></a>

### 呼叫 HTTP API 或 SDK

- **REST**。召回用 `POST /api/v1/search/search`；查詢擴寫和去重需要 `mode: "context"`、`session_id` 和 `dedup_turns`（見[召回請求如何到達服務端](#召回請求如何到達服務端)），`rewrite` 用於請求[召回摘要](#召回摘要)。寫入用 `POST /api/v1/sessions/{id}/messages/batch`（最多 100 條，會自動建立會話），提交用 `POST /api/v1/sessions/{id}/commit`，讀取用 `GET /api/v1/content/read`。見[會話](../api/05-sessions.md)和[檢索](../api/06-retrieval.md)。服務端自動提交見[服務端會話與提交機制](#服務端會話與提交機制)。
- **LangChain 與 LangGraph**（`pip install langchain-openviking`）。`OpenVikingContextMiddleware` 在模型呼叫前把召回內容注入 `<openviking_context>`，在 Agent 執行後按 `CommitPolicy`（預設 `never`）捕獲並提交。只讀呼叫重試一次，寫入從不重試。部分寫入會丟擲 `OpenVikingPartialWriteError`，附帶重試剩餘部分所需的計數。見 [LangChain / LangGraph](./07-langchain-langgraph.md)。
- **Open WebUI**。`python -m openviking_openwebui` 啟動一個獨立的 OpenAPI 工具伺服器，沒有刪除工具和 hook。見[其他整合](#其他整合)。

<a id="_6-4-path-3-reuse-a-reference-implementation-for-automatic-hooks"></a><a id="_2-2-the-memory-plugin-shared-layer"></a>

### 複用共享外掛程式碼

需要自動召回、捕獲、提交和離線重試時，複用現有程式碼，不必重寫：

- **`examples/agent-hook-plugin/`**（Node.js）在 `lib/` 中包含共享庫，在 `lib/flow/` 中包含每個宿主執行的流程：帶回退的召回、會話開場上下文、捕獲、提交、離線佇列、MCP 代理、會話 ID 和憑據。一個宿主就是 `hosts/` 下的一個目錄，其中的 `host.mjs` 把宿主事件對映到流程的各階段，並解碼宿主的載荷和 transcript；同進程外掛用 `runStage` 把事件交給同一套流程。新宿主自動繼承整條基線，只需要宣告自己的事件和限制。
- **Agent Plugins 外掛包**（`agent-plugins/`）由可移植的 `plugin.json`、`skills/` 和 `mcp.json` 組成，帶 stdio 到 HTTP 的代理，沒有 hook。它的 `plugin.test.mjs` 檢查是否符合 Agent Plugins 規範，可以作為你自己外掛包的 lint 基線。

[外掛開發指南](./18-plugin-development.md)介紹模組職責、配置、生成副本、安裝器和測試。無論構建什麼，都遵守以下三條規則，讓它的行為與現有整合一致：

1. 使用帶會話 ID 和 `dedup_turns` 的 context 模式召回，讓服務端能擴寫查詢並跨輪去重。
2. 不要讓介面卡自己的超時截斷共享程式碼計算出的截止時間。
3. 在關閉時提交，或給會話設定帶空閒超時的[服務端自動提交策略](#服務端會話與提交機制)。否則對話尾部會一直未提交，直到其他事件觸發提交。完成後，在真實宿主中檢查退出事件和寫入是否完成。

<a id="_7-appendix-non-coding-integrations-at-a-glance"></a>

## 其他整合

| 整合 | 是什麼 | 工具 | 會話與提交 | 失敗處理 | 何時生效 |
|---|---|---|---|---|---|
| [Open WebUI](./08-community-plugins.md#open-webui-tool-server) | 獨立的 OpenAPI 工具伺服器 | 8 個：`ov_search`、`ov_rule_search`、`ov_recall_memories`、`ov_add_memory`、`ov_list_memories`、`ov_read_resource`、`ov_add_resource`、`ov_session_status`；沒有刪除工具 | 沒有會話 | 不重試，不快取失敗。它的 `/health` 只回顯配置，不連線 OpenViking | 你啟動程序後 |
| [LangChain 與 LangGraph](./07-langchain-langgraph.md) | Python SDK 適配層：retriever、tools、store、middleware、recorder | `create_openviking_tools()` 提供 12 個工具；`viking_forget` 不在預設 agent profile 中 | 會話 ID 和 thread ID 由呼叫方提供；`CommitPolicy` 預設 `never` | 讀取重試一次，寫入不重試；部分寫入丟擲結構化錯誤 | 你構造它之後 |
| [Agent Plugins](./15-agent-plugins.md) | 帶 stdio 到 HTTP MCP 代理的可移植外掛包 | 服務端 MCP 工具；沒有 hook，由 skill 告訴模型何時呼叫 | 只有 `remember` | 代理在 401 或 403 後用新憑據重試一次，在 400 或 404 後用新 MCP 會話重試一次 | 客戶端載入後 |
| [MCP 客戶端](./06-mcp-clients.md) | 直連 `/mcp` | 服務端 MCP 工具 | 只有 `remember` | 由客戶端決定 | 服務端始終提供 |
| [日誌匯入](./09-log-ingestion.md) | `openviking-server ingest`，在日誌所在的機器上執行 | 無，只匯入 | 會話 ID `{prefix}__{harness}__{id}`；待提交 token 達到 6,000 或空閒 5 秒時提交，`keep_recent_count` 0 | 游標庫、單例項鎖，崩潰後核對服務端訊息數 | 預設關閉 |
| [OpenViking Helper](./14-openviking-helper.md) | 閉源桌面應用 | 本頁不涉及 | 本頁不涉及 | 本頁不涉及 | 本頁不涉及 |

日誌匯入需要同時開啟 `ingest.enabled` 和各介面卡的 `enabled`。介面卡有 Claude Code、Codex、Hermes、OpenCode、OpenClaw 和 Cursor。

<a id="host-events"></a><a id="宿主事件"></a>

## 宿主事件參考

排查問題或開發宿主時需要知道：每個階段由宿主的哪個事件啟動。本表由各宿主模組生成（`node examples/memory-plugin-shared/host-table.mjs --lang zh`）。

<!-- host-table:start -->
| 宿主 | 會話開始 | 提問 | 輪次結束 | 壓縮前 | 會話結束 | 工具呼叫 | 寫入可脫離程序 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| claude-code | `SessionStart` | `UserPromptSubmit` | `Stop` | `PreCompact` | `SessionEnd`, `SubagentStop` | `PreToolUse` | 是 |
| codex | `SessionStart` | `UserPromptSubmit` | `Stop` | `PreCompact` | `SessionEnd` | — | 是 |
| cursor | `sessionStart` | `beforeSubmitPrompt` | `stop` | `preCompact` | `sessionEnd` | `beforeReadFile` | 否 |
| trae | `session-start` | `user-prompt-submit` | `stop` | `post-compact` (壓縮後) | — | `PreToolUse` | 否 |
| trae-cn | `session-start` | `user-prompt-submit` | `stop` | `post-compact` (壓縮後) | — | `PreToolUse` | 否 |
| antigravity | `session-start` | `pre-invocation` | `stop` | — | — | `PreToolUse` | 是 |
| zcode | `session-start` | `user-prompt-submit` | `stop` | — | — | `PreToolUse` | 是 |
| kimicode | `session-start` | `user-prompt-submit` | `stop` | `pre-compact` | `session-end`, `interrupt` | `PreToolUse` | 是 |
| codebuddy | `session-start` | `user-prompt-submit` | `stop` | `pre-compact` | `session-end` | `PreToolUse` | 是 |
| qoder | `session-start` | `user-prompt-submit` | `stop` | `pre-compact` | `session-end` | `PreToolUse` | 是 |
| copilot | `sessionStart` | `userPromptSubmitted` | `agentStop` | `preCompact` | `sessionEnd` | `preToolUse` | 是 |
| opencode | `session.created` | `prompt` | `execution.ended` | `compaction` | `session.deleted` | `execute.before` | 程序內 |
| dsh | `agent/created` | `agent/pre-step` | `session/event` | `compaction/start` | `session/dispose` | `tools/pre-execute` | 程序內 |
| pi | `session_start`, `session_compact` | `context` | `turn_end` | `session_before_compact` | `session_shutdown`, `viking_commit` | `tool_call` | 程序內 |
<!-- host-table:end -->

- “工具呼叫”列是實際執行 `viking://` 防護的事件。
- “寫入可脫離程序”指輪次結束、壓縮和會話結束的寫入可以先答覆宿主，再在分離的程序中完成（`writePathAsync`，預設開啟）。Claude Code 和 Codex 的 `PreCompact` 始終在 hook 內執行；Codex 的 `SessionEnd` 始終分離執行。“程序內”指外掛在 Agent 程序內執行，寫入不經過 hook。

## 原始碼依據

以上內容依據以下位置核對。需要確認某項限制在你的版本中是否成立時，可以檢視這些位置。

- 服務端 MCP 工具：`openviking/server/mcp_endpoint.py`，以其中的 `@mcp.tool` 註冊為準。
- 寫入與刪除檢查：`openviking/storage/content_write.py` 和 `openviking/storage/viking_fs/_access.py`。
- 服務端自動提交：`openviking_cli/utils/config/memory_config.py` 和 `openviking/session/auto_commit_policy.py`。
- 外掛配置與預設值：`examples/agent-hook-plugin/lib/config-schema.mjs`。
- 每個共享流程的宿主執行的流程：`examples/agent-hook-plugin/lib/flow/`，宿主契約在 `host.d.mts` 中。
- 宿主：hook 宿主為 `examples/agent-hook-plugin/hosts/<host>/host.mjs` 及其 hook 清單，另有 `examples/opencode-plugin/`、`examples/dsh-memory-plugin/` 和 `examples/pi-coding-agent-extension/` 中的 `host.mjs`。[宿主差異](#host-differences)和[宿主事件參考](#host-events)兩張表由 `examples/memory-plugin-shared/host-table.mjs` 根據它們生成。
- pi takeover：`examples/pi-coding-agent-extension/lib/takeover-core.mjs`。
- OpenClaw 工具和生命週期 hook：`examples/openclaw-plugin/registries/openviking-tools.ts` 和 `examples/openclaw-plugin/plugin/openviking-lifecycle-hooks.ts`。
- Hermes：[Hermes](#hermes) 中連結的舊版內建 provider 固定提交，以及目錄外掛的 [README](https://github.com/volcengine/OpenViking/blob/main/examples/hermes-plugin/README.md)。
- OpenViking 閘道器：`openviking_gateway/`，使用者文件見 [OpenViking 閘道器](../guides/15-gateway.md)。

## 參見

- [選擇 Agent 接入方式](./01-overview.md)
- [OpenViking 閘道器](../guides/15-gateway.md)
- [調整召回延遲](./19-recall-tuning.md)
- [開發與維護 Agent 外掛](./18-plugin-development.md)
- [MCP 客戶端](./06-mcp-clients.md)
- [MCP 工具與協議](../guides/06-mcp-integration.md)
- [客戶端配置欄位](../configuration/02-client.md)
- [檢索 API](../api/06-retrieval.md)
- [會話 API](../api/05-sessions.md)
- [認證](../guides/04-authentication.md)
