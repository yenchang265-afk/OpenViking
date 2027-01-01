---
description: OpenViking Agent 外掛的共享能力基線、Agent Plugins 1.0 可移植包規範，以及 Hook + MCP 外掛開發與維護標準。
---

# 外掛架構與開發規範

本頁彙總 OpenViking Agent 整合的共享能力基線、可移植的 [Agent Plugins 1.0](#agent-plugins) 外掛包，以及新增和維護 Hook + MCP 外掛的工程規範。下文中涉及外掛契約時，將接入 OpenViking 外掛的 Agent 客戶端統稱為**宿主（Agent 客戶端）**。

<a id="shared-baseline"></a>
## 共享能力基線 {#capability-baseline}

`examples/agent-hook-plugin/lib/flow/` 中的同一套 OpenViking 流水線統一處理召回、畫像、捕獲、提交與離線重試，覆蓋全部編碼宿主（Claude Code、Codex、Cursor、TRAE、OpenCode、DSH、CodeBuddy Code、Qoder CLI、GitHub Copilot、MiniMax Code、ZCode、Kimi Code、Antigravity 與 pi），以及 [OpenClaw](openclaw.md)、[Hermes 目錄外掛](hermes.md)與 [magpie](#magpie)（三者保留各自的安裝方式、身份歸屬與工具連線；舊版 Hermes 內建提供方維持原有行為）：

| 生命週期階段 | 共享行為 | 預設值 |
|---|---|---|
| 會話開始 | 注入 `<openviking-context>`（使用者畫像、`preferences/` 與 `entities/` 索引、`<available-skills>` 目錄）並重放離線佇列 | 開啟（`profileTokenBudget` 10,000；`skillCatalogTokenBudget` 1,200） |
| 每次提問 | 觸發 context 模式召回並隨提問注入（捕獲前剝離，防止迴流） | 開啟；`dedup_turns=5`（服務端預設 `0`） |
| 每輪結束 | 按游標增量批次捕獲新輪次（每批 ≤ 100 條訊息） | 開啟 |
| 會話進行中 | 首次寫入前設定一次服務端自動提交策略（需服務端 ≥ 0.4.14） | 待提交 100,000 tokens（Hermes 為 20,000）或空閒 1,800 秒（空閒提交需服務端開啟 `memory.session_auto_commit.enabled=true`） |
| 壓縮前 | 捕獲並提交；壓縮或恢復後注入 `session_history` 提示 | 開啟（`autoCommitOnCompact`） |
| 會話結束 | 捕獲並提交 | 開啟（宿主支援會話結束事件時） |
| 寫入失敗 | 將可重試失敗（`408`/`429`/`5xx`/網路異常）寫入本地離線佇列（編碼宿主預設 `~/.openviking/pending`；OpenClaw、Hermes、magpie 使用獨立目錄），下次會話啟動重放（至少一次投遞） | 保留 7 天（每次啟動最多 50 條，Kimi Code 為 2 條；單條最多重試 3 次） |
| 檔案/Shell 訪問 `viking://` | 攔截本地檔案工具並引導改用 OpenViking 工具；Shell 命令附帶提示放行 | 開啟（工具 Hook 支援時） |
| 工具與 skill | 服務端 MCP 工具；可用範圍、隨外掛安裝的 skill 和配置因宿主而異 | 見下文 |

### 宿主差異 {#host-differences}

空白表示與基線相同。本表由各宿主模組及其 hook 清單生成（`node examples/memory-plugin-shared/host-table.mjs --deltas --lang zh`）：

<!-- host-deltas:start -->
| 宿主 | 會話結束時提交 | 壓縮前提交 | profile 注入 | `session_history` | Peer | `viking://` 防護 |
| --- | --- | --- | --- | --- | --- | --- |
| Claude Code |  |  |  |  |  |  |
| Codex |  |  |  |  |  | 無 |
| Cursor | 實際不觸發 |  |  |  |  | 僅攔讀取 |
| TRAE | 無結束事件 | 無，只有壓縮後事件 |  | 需指定會話 |  | 不攔寫入 |
| TRAE CN | 無結束事件 | 無，只有壓縮後事件 |  | 需指定會話 |  | 不攔寫入 |
| Antigravity | 無結束事件 | 無壓縮事件 |  |  |  | 無 shell 提示 |
| ZCode | 無結束事件 | 無壓縮事件 |  |  |  | 僅攔讀取 |
| Kimi Code |  |  | 首次提問時 | 需指定會話 |  | 僅攔讀取 |
| CodeBuddy Code |  |  |  |  |  | 無 shell 提示 |
| Qoder CLI |  |  |  |  |  |  |
| GitHub Copilot |  |  |  | 需指定會話 |  |  |
| MiniMax Code |  |  |  | 需指定會話 |  |  |
| OpenCode |  |  | 首次提問時 |  |  | 不攔寫入 |
| DSH |  |  |  |  |  |  |
| pi |  |  |  |  |  |  |
| Magpie | 無結束事件 | 無壓縮事件 | 首次提問時 | 需指定會話 |  | 無 |
| OpenClaw |  |  | 首次提問時 | 需指定會話 | 對話物件 | 無 |
| Hermes |  |  | 首次提問時 | 需指定會話 | 對話物件 | 無 |
<!-- host-deltas:end -->

表格補充說明：

- **編碼宿主**：Codex 的 `SessionEnd` 需 ≥ 0.145；Cursor 的 `sessionEnd` 僅在關閉視窗且停止執行 Hook 後觸發；CodeBuddy 的無介面模式（headless `-p`）不觸發 `SessionEnd`；Copilot `--acp` 每次提問後都觸發 `sessionEnd`；OpenCode 關閉外掛自帶 MCP 服務時，`session_history` 也需指定會話。
- **OpenClaw**：召回需要對話訪問授權（`allowConversationAccess`）；工具需要帶傳送者的請求者，且 CLI 後端不可用。
- **Hermes**：自動召回與採集需要 Node.js（HTTP MCP 工具無需 Node.js）；服務端提交閾值預設 20,000 tokens。
- **magpie**：沒有會話結束與壓縮事件；工具在外掛載入時發現，發現失敗後需過載外掛。
- **子代理**：僅 Claude Code、OpenCode 和 DSH 捕獲子 Agent（可用 `skipSubagentSessions` 關閉）；Hermes 的定時任務、子代理與 flush 上下文可召回並使用 MCP 工具（含寫入），但跳過自動採集、提交與原生映象；OpenClaw 按獨立會話 ID 維護獨立 flow 狀態（可用 `bypassSessionPatterns` 排除），無傳送者的執行沒有 MCP 工具。無會話結束提交的宿主由服務端空閒提交（`memory.session_auto_commit.enabled=true`）兜底。

### magpie {#magpie}

[`examples/magpie-memory-plugin`](https://github.com/volcengine/OpenViking/tree/main/examples/magpie-memory-plugin) 在 Magpie 模型請求鏈路（`onRequest`）中執行共享流程的召回與採集，並保留位置帳本以在原位置重放先前上下文。工作區 peer 來自可用的客戶端目錄；工具無法獲取客戶端目錄，僅使用顯式配置的 peer。

- **工具**：**預設開啟**，在外掛載入時通過服務端 MCP 發現（`ls` 改為 `list`，引數和新增寫入工具均來自服務端）；發現失敗不影響 Hook，但需過載外掛才能恢復工具。工具列表在載入時固定——若某 Agent 同時裝有原生 OpenViking 外掛或 MCP 連線，應在 **Magpie Library** 中為它關閉重複工具（見[兩者同時使用時](gateway/overview.md#when-both-are-in-use)）。
- **提交與共存**：不再每輪提交，改設服務端 token/空閒策略（短對話需開啟 `memory.session_auto_commit.enabled=true`）。檢測到原生外掛上下文塊或命中 `nativeAgents` 名單時暫停該會話的召回與採集（僅掛載 MCP 工具不觸發避讓；Magpie 不透傳請求頭，無法使用 `X-OpenViking-Plugin` 訊號）。投遞為至少一次，在預設 1 秒閘道器 Hook 預算內將 `minRequestMs` 調低至 100 ms。

### 非共享流程整合一覽

| 整合 | 工具 | 召回與會話初始上下文 | 提交與客戶端壓縮 |
|---|---|---|---|
| [OpenViking 上下文 API](gateway/overview.md) | 服務端 MCP 工具（`openviking_<tool>`） | 每條新訊息（2 秒預算）；會話開始注入 soul 與 profile | 100k tokens 或空閒 30 分鐘；上下文達 90% 時由閘道器摘要壓縮 |
| [LangChain / LangGraph](langchain-langgraph.md) | 12 個 `viking_*` 工具（`viking_forget` 需顯式開啟） | `OpenVikingContextMiddleware` 在模型呼叫前注入 | 由 `CommitPolicy` 控制（預設 `never`）；部分寫入拋 `OpenVikingPartialWriteError` |
| [MCP 客戶端](mcp.md) / [Agent Plugins](#agent-plugins) | 服務端 MCP 工具 | 僅模型主動呼叫 | 僅 `remember` 一次性會話 |
| [ov CLI](../reference/cli/ov.md) | 顯式子命令 | 無 | `ov session commit` / `ov add-memory` |

### 核心行為契約

- <a id="召回摘要"></a>**召回降級、去重與摘要壓縮**：共享流程優先呼叫 `POST /api/v1/search/search`（`mode="context"`、`purpose="coding"`，預設 1,600 tokens 預算），不可用時回退到 `viking://~/memories` 與 `viking://~/skills` 上的 `find`。**對話物件類宿主（OpenClaw、Hermes）** 按 actor 限定的召回失敗時（400/422/404/5xx/超時）直接返回空上下文，不回退到更寬範圍。跨輪去重視窗 `dedup_turns`（共享流程預設 `5`，服務端預設 `0`）**按該會話的召回次數而非訊息條數計算**，與每輪訊息數及是否開啟捕獲無關（`OPENVIKING_RECALL_DEDUP_TURNS=0` 可關閉）；對話物件類宿主將當前 peer 納入召回快取與重複提問鍵。`recallCompress`（`OPENVIKING_RECALL_COMPRESS`，預設 `off`）支援 `off`、`server`（`rewrite: true`）、`client`（Claude Code、Codex、DSH 本地壓縮）或 `auto`，OpenClaw、Hermes 目錄外掛與 magpie 在服務端與宿主預算允許時均支援服務端摘要；返回 `no_relevant` 時本輪不注入。詳見[檢索與召回調優](../features/retrieval.md)。
- <a id="捕獲與提交"></a><a id="退出時會發生什麼"></a><a id="子代理"></a><a id="pi-takeover"></a>**畫像注入、採集與壓縮**：對話物件類宿主共享使用者根目錄上下文，每個 peer 首次出現時補充其畫像（壓縮後重置）；畫像與召回請求併發執行。`keep_recent_count` 在所有共享流程宿主（含 OpenClaw、Hermes、magpie）均預設為 `0`，僅 pi takeover 傳送最近 3 輪使用者訊息數。共享採集會自動剝離注入包裝標籤；OpenClaw 額外清洗髮送者信封與壓縮器訊息，Hermes 現已採集自身工具呼叫與結果。OpenClaw 與 Hermes 均將壓縮交由宿主原生處理，僅 pi 保留可選歸檔接管。
- **超時、鎖與投遞語義**：共享 HTTP 超時預設 15 秒（最低 1 秒；宿主可調低 `minRequestMs`，如 magpie 為 100 ms；查詢擴充套件/摘要改寫會自動延長）。同一事件內所有請求共享 `budgets` 總截止時間（Claude Code 20 秒、Codex 125 秒、pi 25 秒、其餘 Hook 宿主 17 秒；OpenClaw 對映 `autoRecallTimeoutMs` [預設 15 秒]，Hermes 在宿主 8 秒 prefetch 上限內維持 4 秒召回，magpie 預設 1 秒）。單會話檔案鎖等待 5 秒（60 秒過期），採集拿不到鎖或 transcript 不可用時通過 `Outcome.error` 上報（OpenClaw 遇錯誤或掛起採集時拒絕確認 `commitTurn`，讓宿主重試）。離線重放保證**至少一次**（確認丟失可能造成重複；穩定 `turn_id` 僅為後設資料，不提供服務端冪等）。`sessionStartMaxBytes` 限制會話初始上下文大小（Claude Code/Codex 為 9,500 位元組，ZCode 為 20,000 位元組）。
- **讀寫、刪除與規則邊界**：`write`/`edit` 僅限 `viking://resources`、`viking://user`、`viking://agent` 下的文本副檔名（`.md`、`.txt`、`.json`、`.yaml`、`.yml`、`.toml`、`.py`、`.js`、`.ts`），禁止直寫使用者只讀子樹（`skills/`、`peers/`、`privacy/`、`sessions/`）。技能統一用 `add_skill` 與 `DELETE /api/v1/skills/{name}` 維護。開源 `/mcp` 端點現提供 **18 個工具**（用 `rm` 替換 `forget`，新增 `mv` 移動/重新命名資源或記憶；舊版或商業部署可能仍提供 `forget`，請以 `tools/list` 為準）。OpenClaw 與 Hermes 直接呼叫服務端 MCP 工具並遵循宿主許可權與服務端 ACL。開源 `/mcp` 不再暴露 `rule_search`——程式設計宿主外掛、OpenClaw 與 Agent Plugins 內建 `openviking-rule-search` skill，通過 `client.rule_search(task_context=...)` 或 `POST /api/v1/rules/search` 校驗（VikingBot `openviking_rule_search`、Open WebUI `ov_rule_search`、LangChain `viking_rule_search` 仍原生可用）。詳見 [MCP 整合](mcp.md#available-mcp-tools)。

## Agent Plugins 1.0 外掛包 {#agent-plugins}

[Agent Plugins 1.0](https://agent-plugins.org/specification) 是跨廠商的標準外掛打包格式（`plugin.json` + `skills/` + `mcp.json`），倉庫位於 [`agent-plugins/`](https://github.com/volcengine/OpenViking/tree/main/agent-plugins)，零 npm 依賴（需 Node.js 18+，Windows 上為 22+）：

```text
agent-plugins/
├── plugin.json                              # Agent Plugins 1.0 清單（name: openviking）
├── mcp.json                                 # stdio MCP 服務："openviking"
├── servers/mcp-proxy.mjs                    # stdio -> streamable-HTTP 代理（轉至 /mcp）
├── servers/shared/                          # 由 examples/agent-hook-plugin/lib 生成
├── skills/{openviking-memory,ov-experience-memory,ov-memory-troubleshoot,openviking-skills}/SKILL.md
└── plugin.test.mjs                          # node --test 規範一致性測試
```

- **為何採用 stdio 代理**：`mcp.json` 中靜態 `streamable-http` 條目無法攜帶每臺機器不同的 URL 或憑據。`mcp-proxy.mjs` 在執行時動態解析憑據（修改 `ovcli.conf` 無需重啟）並將 JSON-RPC 轉發到 `/mcp`。
- **憑據解析優先順序**（從高到低，可通過 `OPENVIKING_CREDENTIAL_SOURCE=auto|cli|env` 鎖定來源）：
  1. 環境變數：`OPENVIKING_URL`（`OPENVIKING_BASE_URL`）、`OPENVIKING_MCP_URL`、`OPENVIKING_API_KEY`（`OPENVIKING_BEARER_TOKEN`）、`OPENVIKING_ACCOUNT`、`OPENVIKING_USER`、`OPENVIKING_PEER_ID`、`OPENVIKING_AUTH_MODE`。
  2. `~/.openviking/ovcli.conf`（`OPENVIKING_CLI_CONFIG_FILE`），再讀取其中的 `plugin.agent_plugins` 與 `plugin` 段。
  3. `~/.openviking/ov.conf`（`OPENVIKING_CONFIG_FILE`）的 `agent_plugins` 段，再回退到 `server` 段。
  4. 預設 `http://127.0.0.1:1933`（本地無鑑權）。訪問 `/mcp` 必須使用 User/Admin Key（Root Key 返回 403）。
- **定位與邊界**：僅包含技能與 MCP 工具，不含生命週期 Hook；由內建 `openviking-memory` skill 指導模型通過 `search(mode="context")` 召回並用 `remember` 儲存。若宿主支援 Hook，請優先使用專用外掛。除錯設定 `OPENVIKING_DEBUG=1`（日誌位於 `~/.openviking/logs/agent-plugins.log`），一致性驗證執行 `node --test agent-plugins/plugin.test.mjs`。

## Hook + MCP 外掛架構與宿主契約 {#host-contract}

### 使用 AI 程式設計助手開發外掛

使用 AI 程式設計助手新增、修復或重構外掛時，務必先讓它通讀本頁並核驗宿主契約：

```text
修改任何 OpenViking Agent 外掛前，請先閱讀並遵循
docs/zh/agents/plugin-development.md
（英文版：docs/en/agents/plugin-development.md）。

先檢視 examples/agent-hook-plugin/lib/flow/host.d.mts（宿主契約）、
lib/flow/index.mjs 以及 examples/agent-hook-plugin/hosts/ 下的兩個現有宿主，
核實目標宿主的事件、載荷、輸出 schema、超時限制與安裝契約。

宿主模組只描述事實、不做業務決策：禁止髮網絡請求、操作佇列或寫狀態檔案；
不要直接編輯生成的 shared/ 副本。按需覆蓋配置、Hook/MCP 身份一致、
fixtures、安裝指令碼、版本號與中英文文件。

完成前對照合入前檢查清單，逐項彙報改動、驗證結果與遺留限制。

任務：<描述外掛新增、修復或維護需求>
```

### 設計原則與形態選型

1. **同一行為只保留一個權威實現**：各階段決策全部在 `lib/flow/` 完成，宿主只提供事實。
2. **在執行路徑中複用**：配置與憑據通過共享載入器解析，禁止複製預設值表。
3. **清單儘量自動生成**：配置鍵派生自 `config-schema.mjs`，同步檔案由模組匯入依賴自動推導（`sync.mjs`），宿主表派生自 `host-table.mjs`。
4. **差異表達為資料**：缺失事件、嚴格輸出校驗或極短的退出超時預算通過 `events`、`facts`、`budgets`、`emit` 宣告，共享程式碼禁止按宿主 ID 分支。
5. **分發形態決定生成時機**：倉庫直裝外掛提交生成的 `shared/` 副本；發包類外掛在打包階段生成。
6. **控制維護範圍**：只有當前契約無法表達的已核實宿主事實，才允許擴充套件 `host.d.mts`。

| 宿主條件 | 推薦形態 | 參考實現 |
|---|---|---|
| Hook 通過配置檔案執行命令 | `examples/agent-hook-plugin/hosts/<id>/` 子目錄 | [`examples/agent-hook-plugin`](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin) |
| 宿主提供程序內 SDK 回呼 | 獨立擴充套件包，內建 `host.mjs` 呼叫 `runStage()` | OpenCode、DSH、pi、OpenClaw、magpie |
| 僅支援原生工具、無 MCP 客戶端 | 使用官方 MCP 客戶端將 `tools/list` 註冊為 `openviking_*` | [`examples/pi-coding-agent-extension`](https://github.com/volcengine/OpenViking/tree/main/examples/pi-coding-agent-extension) |
| 僅支援 MCP、無可用 Hook | 可移植外掛包並明示邊界 | [`agent-plugins/`](https://github.com/volcengine/OpenViking/tree/main/agent-plugins) |

### 程式碼佈局與宿主契約（`host.d.mts`）

```text
examples/agent-hook-plugin/
├── .claude-plugin/plugin.json   # Claude Code 清單及預設 hooks/commands/statusline
├── .codex-plugin/plugin.json    # Codex 清單 -> hosts/codex/{hooks.json,.mcp.json}
├── lib/                         # 共享配置、憑據、HTTP、召回、佇列與 MCP 核心
├── lib/flow/                    # host.d.mts、index.mjs（runStage）、entry.mjs（runHookProcess）與各階段模組
├── scripts/{hook.mjs,uri-guard.mjs}  # 唯一 Hook 入口與 URI 防護入口
├── servers/mcp-proxy.mjs        # 唯一 stdio-to-HTTP MCP 代理
├── skills/                      # Hook 宿主共享技能副本
└── hosts/{index.mjs,<host>/}    # host.mjs、decode.mjs、註冊檔案與 fixtures/
examples/memory-plugin-shared/   # installer/（由 install.sh 與 install.ps1 執行）、sync.mjs、host-table.mjs、釋出指令碼與測試
```

`hook.mjs <event> <host>` 載入宿主後，將程序處理交給 `lib/flow/entry.mjs` 中的 `runHookProcess(host)`（事件名位於 `argv[2]`，載荷來自 stdin，輸出經 `host.emit(...)`）；Hermes 的 Node.js 橋接程式呼叫同一入口且不脫離寫程序。程序入口與 `flow/index.mjs` 分離，確保程序內宿主（OpenCode、DSH、pi、OpenClaw 和 magpie）直接從生成的 `shared/` 呼叫 `runStage(host, event, payload, { cfg, outcome })` 時不引入子程序處理邏輯。

對 `counterpart` 宿主，`Turn.peer` 是訊息歸屬的唯一來源，`EventRead.peer` 是讀取身份的唯一來源（缺失時不得回退到工作目錄或配置）；按 actor 限定的召回失敗時返回空上下文而不放寬查詢範圍；畫像注入與召回快取按 peer 獨立追蹤。宿主可通過 `cfg`（含 `cfg.stateDir`）隔離狀態、佇列與召回快取目錄（OpenClaw、Hermes 與 magpie 均採用此機制）。`Outcome.error` 上報 flow 未能接收的工作（如採集鎖失敗或 transcript 不可用）；OpenClaw 僅在無錯誤且無掛起採集時確認 `commitTurn`。

[`lib/flow/host.d.mts`](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/lib/flow/host.d.mts) 核心欄位：

| 欄位 | 職責 |
|---|---|
| `id`、`sessionPrefix` | 客戶端 ID 與會話字首（資料相容契約；變更字首須配合 `legacyCursor`） |
| `events` | 將宿主事件對映到階段：`start`、`prompt`、`turnEnd`、`compactSoon`、`end`、`compacted`、`toolCall`、`toolResult` |
| `budgets`、`minRequestMs`、`canDetach`、`syncEvents`、`detachEvents` | 單事件總預算（毫秒）、單次請求最低剩餘時間（預設 1,000 ms，magpie 調低至 100 ms）以及同步或分離程序寫入規則 |
| `facts`、`config`、`toolHints` | 宣告式事實（`peer` [`"workspace"` \| `"counterpart"`]、`profileAt`、`compactionDropsProfile`、`resumeDropsStart`、`historySession`、`transcript`、`replayLimit`）、日誌檔名與 URI 防護提示 |
| `read(event, payload, io)`、`locate(ref)`、`decode(input)` | 純函式載荷與 transcript 解析器（`cwd: null` 表示無工作區；`read` 可返回讀取 `peer`，`decode` 可逐條附帶 `peer`；僅經 `io.text` 讀檔案，零網路/佇列/狀態 I/O） |
| `emit(event, output, payload)` | 按宿主格式封裝 `{ context }`、`{ deny }`、`{ notice }`、`{ input }` 或空輸出 |
| `tool`、`mcpSession`、`compress`、`observe` | 工具載荷結構、`_meta` 會話提取、可選本地壓縮器與僅限 UI 的副作用（如狀態行） |

### 宿主事件參考 {#host-events}

本表由各宿主模組生成（`node examples/memory-plugin-shared/host-table.mjs --lang zh`）：

<!-- host-table:start -->
| 宿主 | 會話開始 | 提問 | 輪次結束 | 壓縮前 | 會話結束 | 工具呼叫 | Peer | 寫入可脫離程序 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| claude-code | `SessionStart` | `UserPromptSubmit` | `Stop` | `PreCompact` | `SessionEnd`, `SubagentStop` | `PreToolUse` | 工作區 | 是 |
| codex | `SessionStart` | `UserPromptSubmit` | `Stop` | `PreCompact` | `SessionEnd` | — | 工作區 | 是 |
| cursor | `sessionStart` | `beforeSubmitPrompt` | `stop` | `preCompact` | `sessionEnd` | `beforeReadFile` | 工作區 | 否 |
| trae | `session-start` | `user-prompt-submit` | `stop` | `post-compact` (壓縮後) | — | `PreToolUse` | 工作區 | 否 |
| trae-cn | `session-start` | `user-prompt-submit` | `stop` | `post-compact` (壓縮後) | — | `PreToolUse` | 工作區 | 否 |
| antigravity | `session-start` | `pre-invocation` | `stop` | — | — | `PreToolUse` | 工作區 | 是 |
| zcode | `session-start` | `user-prompt-submit` | `stop` | — | — | `PreToolUse` | 工作區 | 是 |
| kimicode | `session-start` | `user-prompt-submit` | `stop` | `pre-compact` | `session-end`, `interrupt` | `PreToolUse` | 工作區 | 是 |
| codebuddy | `session-start` | `user-prompt-submit` | `stop` | `pre-compact` | `session-end` | `PreToolUse` | 工作區 | 是 |
| qoder | `session-start` | `user-prompt-submit` | `stop` | `pre-compact` | `session-end` | `PreToolUse` | 工作區 | 是 |
| copilot | `sessionStart` | `userPromptSubmitted` | `agentStop` | `preCompact` | `sessionEnd` | `preToolUse` | 工作區 | 是 |
| mcode | `session-start` | `user-prompt-submit` | `stop` | `pre-compact` | `session-end` | `PreToolUse` | 工作區 | 否 |
| opencode | `session.created` | `prompt` | `execution.ended` | `compaction` | `session.deleted` | `execute.before` | 工作區 | 程序內 |
| dsh | `agent/created` | `agent/pre-step` | `session/event` | `compaction/start` | `session/dispose` | `tools/pre-execute` | 工作區 | 程序內 |
| pi | `session_start`, `session_compact` | `context` | `turn_end` | `session_before_compact` | `session_shutdown`, `viking_commit` | `tool_call` | 工作區 | 程序內 |
| magpie | `open` | `prompt` | `reply` | — | — | — | 工作區 | 程序內 |
| openclaw | `session_start` | `before_prompt_build` | `commitTurn`, `afterTurn` | `before_compaction` | `before_reset`, `session_end` | — | 對話物件 | 程序內 |
| hermes | `start` | `prompt` | `turnEnd` | `compactSoon` | `end` | — | 對話物件 | 否 |
<!-- host-table:end -->

## 配置、憑據與 MCP 一致性

- **單一配置宣告（`config-schema.mjs`）**：所有行為開關集中宣告型別、預設值、範圍、環境變數及 `sendOnlyWhenConfigured` 語義，並在 `HARNESS_KEYS` 註冊編碼宿主 ID。編碼宿主通過 `buildPluginConfig()` / `loadAgentHookConfig()` 按以下 8 層優先順序解析（從高到低）：(1) `OPENVIKING_*` 環境變數、(2) 本機工作區登錄檔、(3) `.openviking/config.local.json`、(4) `.openviking/config.json`、(5) `ovcli.conf` `plugin.<harness>`、(6) `ovcli.conf` `plugin`、(7) 舊版 `ov.conf` 宿主段、(8) schema 預設值。OpenClaw（`openclaw.json`）、Hermes（profile `.env` 與 `config.yaml`）及 magpie 將各自宿主配置對映到 flow，不讀取 `ovcli.conf` 的 plugin 層或工作區檔案。

```json
{
  "plugin": {
    "autoRecall": true,
    "codex": {
      "autoCapture": false
    }
  }
}
```

- **憑據與 MCP 對齊**：編碼宿主統一經 `credentials.mjs` 的 `resolveConnection()` 解析連線、經 `buildOvHeaders()` 構造請求頭（僅傳送 `Authorization: Bearer`；僅在 `sendIdentityHeaders` 為真時發租戶頭）。OpenClaw 與 Hermes 使用宿主管理的 HTTP MCP 連線，magpie 在載入時將服務端工具列表橋接為 Magpie 工具；stdio MCP 宿主統一使用 `servers/mcp-proxy.mjs`，須匯出 `readProxyConfig(env)`、經 `toMcpProxyConfig()` 轉換、放行 `MCP_PROXY_ENV_VARS`（或用 `forwardConnectionEnv()` 透傳），並在 `mcp-hook-parity.test.mjs` 登記。工作區宿主通常保持 Hook 與 MCP 身份一致；對話物件類宿主須明確說明工具身份與採集、召回身份的差異。工作區檔案禁止寫入 URL 與金鑰（由 `workspace-config.mjs` 強制攔截），安裝器禁止把明文金鑰寫入 `.mcp.json`。常駐代理通過 `resolveMcpActorPeerId()` 解析 peer。
- **URI 防護、技能與診斷**：複用 `scripts/uri-guard.mjs`（`isSkillUri()` 將技能寫入引導至 `add_skill`）。外掛打包 `examples/skills/en/` 中的英文技能，經 `sync.mjs` 的 `SKILL_TARGETS` 分發；修改技能時也應更新 `examples/skills/zh/` 中的對應譯本。宿主 doctor 基於 `doctor-core.mjs` 的 `runDoctor(hostSpec)` 實現，預設禁止列印 API Key 或完整對話記錄。

## 新增宿主、測試與釋出

### 標準流程

1. **固化宿主契約**：在 `hosts/<id>/DESIGN.md` 記錄實測版本、安裝目錄、事件可用性、輸入輸出格式、超時上限、transcript 格式、MCP 與恢復語義；絕不註冊宿主不發出的事件。
2. **實現與測試夾具**：編寫 `hosts/<id>/host.mjs`、`decode.mjs`、Hook/MCP 註冊檔案以及來自真實載荷的 `fixtures/`（`read`、`decode`、`emit`、`tool`、`mcp` JSON 用例）。
3. **註冊與同步**：接入 `hosts/index.mjs`、`examples/memory-plugin-shared/installer/` 中的 Node.js 安裝器（由 macOS/Linux 的 `install.sh` 與 Windows 的 `install.ps1` 執行；新增 Agent 在 `installer/hosts/` 下新增模組，JSON/JSONC 合併邏輯保留在 `lib/install/`，需滿足冪等合併、`.bak` 備份、原子寫入與精準解除安裝）、`sync.mjs`、`host-table.mjs`、版本檢查指令碼與中英文文件（[程式設計 Agent 整合](overview.md)與上方宿主表）。執行：

```bash
# 同步生成的 shared/ 與 skills（Agent Plugins 為 committed: true；OpenCode、DSH、pi、OpenClaw 與 Hermes Node 橋接程式在打包時生成）
node examples/memory-plugin-shared/sync.mjs

# 執行共享流程測試與單宿主 fixtures 測試
node --test examples/memory-plugin-shared/flow.test.mjs
OV_TEST_HOST=zcode node --test examples/memory-plugin-shared/hosts.test.mjs

# 事件或事實變更後重新生成宿主表
node examples/memory-plugin-shared/host-table.mjs --lang zh
node examples/memory-plugin-shared/host-table.mjs --deltas --lang zh

# 序列執行安裝器與市場包測試
node --test --test-concurrency=1 \
  examples/memory-plugin-shared/install-agent-hooks.test.mjs \
  examples/memory-plugin-shared/release-marketplace.test.mjs

# 合併前相對基線分支檢查版本號遞增
bash .github/scripts/check-plugin-version-bumps.sh origin/main
```

### 合入前檢查清單

- [ ] 宿主版本、輸入輸出 schema、超時、transcript 格式與退出語義均有實測依據，未支援能力明確寫出。
- [ ] 宿主模組無網路、佇列和狀態檔案 I/O，`read` 與 `decode` 均為純函式。
- [ ] `events` 中每個事件均註冊到 `scripts/hook.mjs <event> <host>`，無無效處理器。
- [ ] 真實載荷 fixtures 通過 `hosts.test.mjs`，且 `mcp-hook-parity.test.mjs` 已覆蓋該代理。
- [ ] 配置項集中宣告在 `config-schema.mjs`，開關實際生效，且實測 Hook 與 MCP 身份一致。
- [ ] 中英文文件中的 `host-deltas` 與 `host-table` 區塊與 `host-table.mjs` 輸出完全一致。
- [ ] `sync.mjs`、安裝解除安裝、外掛市場歸檔包校驗（`stage-memory-plugin-marketplace.sh` / `check-marketplace-archive.mjs`）及版本號遞增檢查均通過。
- [ ] 中英文文件同步更新並如實說明未測平臺。
