# 開發與維護 Agent 外掛

本文規定如何新增和維護通過生命週期 hook 自動讀寫 OpenViking 上下文、通過 MCP 提供工具的 OpenViking Agent 外掛，涵蓋宿主契約、共享 flow、配置與憑據、MCP、測試、生成和釋出。宿主是指承載 Agent 的客戶端或執行時，程式碼中也稱 harness。

所有 hook 宿主運行同一套 flow。新宿主只描述自己的事件、payload、transcript 格式和輸出信封，不決定傳送什麼、會話何時 commit、模型看到什麼。MCP-only 或原生工具整合可採用相關規則，不必補齊不適用的 hook 能力。

## 使用 VibeCoding 開發外掛

使用 VibeCoding 或其他 AI 輔助程式設計方式新增、修復、重構 Agent 外掛時，**必須讓 coding agent 在修改前完整閱讀並遵循本文**。將文件路徑和具體任務一起交給 Agent，要求它先核實宿主契約，再實施，並按驗收檢查單報告結果。生成了程式碼或測試通過，都不能替代對協議、恢復和安裝產物的驗證。

下面的提示詞可以直接交給 coding agent；把最後一行替換為具體任務：

```text
Before changing any OpenViking agent plugin, read and follow
docs/en/agent-integrations/18-plugin-development.md
(Chinese: docs/zh/agent-integrations/18-plugin-development.md).

Inspect examples/agent-hook-plugin/lib/flow/host.d.mts (the host contract),
lib/flow/index.mjs, and two existing hosts under
examples/agent-hook-plugin/hosts/. Verify the target host's events, payloads,
output schema, time limits, and installation contract.

A host module describes the host and decides nothing: no network, no queue,
no state files. Do not edit generated shared/ copies. Cover configuration,
hook/MCP identity, fixtures, installation, versioning, and bilingual
documentation as applicable.

Before finishing, use the guide's acceptance checklist and report what was
changed, what was verified, and any remaining limitations.

Task: <describe the plugin addition, fix, or maintenance change>
```

## 1. 設計原則

1. **同一行為有一個權威實現**。每個階段做什麼，只在 `lib/flow/` 中決定。宿主提供事實，不提供規則。
2. **統一必須發生在執行鏈上**。配置只有由同一段程式碼解析和消費，才能保持一致。複製檔案、約定大家保持一致，都不足以防止分叉。
3. **能推導的清單不手寫**。配置鍵來自 schema；執行時檔案來自 import 閉包；能力參考頁裡的宿主表來自宿主模組。
4. **真實差異以資料表達**。沒有會話結束事件、輸出 schema 嚴格、退出預算很短，這些通過 `events`、`facts`、`budgets` 和 `emit` 表達，而不是在共享程式碼裡按宿主名分支。
5. **交付方式決定生成時機**。宿主直接載入倉庫目錄時，目錄必須完整；打包分發的外掛在打包時生成副本。
6. **每次抽象都減少維護點**。擴充宿主契約前，先說明哪項宿主事實現在無法表達。不為假想中的未來 Agent 做設計。

這些原則與倉庫[貢獻指南的職責與設計要求](https://github.com/volcengine/OpenViking/blob/main/docs/repository/CONTRIBUTING_CN.md#職責與設計)一致。

## 2. 接入前先確定宿主契約

開發前，在宿主的 README 或設計說明中記錄以下事實，並註明來源：宿主文件、帶版本的原始碼或實測行為。不要用另一個 Agent 的經驗補空白。

| 方面 | 必須確認的內容 |
| --- | --- |
| 版本與平臺 | 宿主和 Node.js 最低版本、已驗證的作業系統、舊版本上的行為 |
| 安裝方式 | 原生外掛、marketplace、配置檔案 hook 或 npm 擴充；宿主實際載入的目錄 |
| 事件 | 啟動、提交 prompt、輪次結束、壓縮前、會話結束、子代理、工具呼叫事件是否存在 |
| 輸入 | stdin 是否為 JSON；會話、cwd、transcript、輪次欄位，以及它們何時缺失 |
| 輸出 | 上下文注入、放行/拒絕欄位、空響應、退出碼，未知鍵是否讓整份輸出失效 |
| 時間限制 | 單位、上限、宿主是否會截斷，超時殺掉單個程序還是程序組 |
| 訊息來源 | transcript/rollout 格式、落盤時機、穩定的訊息 ID、工具呼叫與結果的關聯 |
| MCP | 配置格式、stdio 支援、根目錄變數、啟動 cwd、繼承的環境變數、工具名稱空間 |
| 恢復 | resume、clear、異常退出、壓縮、transcript 截斷時保留的身份與狀態 |

把每項能力標記為已驗證、帶降級支援或不支援，並寫明驗證版本。不要把 `Stop` 當作會話結束，也不要註冊宿主從不發出的事件。沒有可用會話結束事件的宿主，會話最後一段不會被 commit，除非服務端的空閒 commit 兜底；要如實寫明（見[各整合何時提交](./16-capability-reference.md#各整合何時提交)）。

### 2.1 選擇最小的接入形態

| 宿主約束 | 形態 | 參考 |
| --- | --- | --- |
| hook 以配置檔案中的命令執行 | `examples/agent-hook-plugin/hosts/` 下的一個目錄 | [agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin) |
| 宿主 SDK 回呼在宿主程序內執行 | 帶自己 `host.mjs`、呼叫 `runStage` 的擴充包 | [OpenCode](https://github.com/volcengine/OpenViking/tree/main/examples/opencode-plugin)、[DSH](https://github.com/volcengine/OpenViking/tree/main/examples/dsh-memory-plugin)、[pi](https://github.com/volcengine/OpenViking/tree/main/examples/pi-coding-agent-extension) |
| 宿主能註冊原生工具但不支援 MCP | 用官方 MCP client，把服務端 `tools/list` 以 `openviking_` 字首註冊為宿主原生工具 | [pi](https://github.com/volcengine/OpenViking/tree/main/examples/pi-coding-agent-extension) |
| 有 MCP，但沒有自動注入或完整會話記錄 | 寫明限制的 MCP-only 整合 | [Agent Plugins](https://github.com/volcengine/OpenViking/tree/main/agent-plugins) |

## 3. 外掛佈局與 flow

### 3.1 程式碼在哪裡

`examples/agent-hook-plugin/` 是所有 hook 指令碼宿主共用的唯一外掛目錄，Claude Code 和 Codex 也在其中。

```text
examples/agent-hook-plugin/
  .claude-plugin/plugin.json   Claude Code manifest；hooks/hooks.json、.mcp.json、mods/、commands/、
                               scripts/statusline.mjs 是它的預設位置
  .codex-plugin/plugin.json    Codex manifest，指向 hosts/codex/hooks.json 和 hosts/codex/.mcp.json
  lib/                         共享庫（配置、憑據、HTTP、召回、佇列、MCP 核心等）
  lib/flow/                    flow：宿主契約、runStage、每個階段一個模組
  scripts/hook.mjs             唯一的 hook 入口：hook.mjs <event> <host>
  scripts/uri-guard.mjs        URI guard 入口：uri-guard.mjs <host>
  servers/mcp-proxy.mjs        唯一的 MCP proxy
  skills/                      唯一一份 skill
  hosts/index.mjs              loadHost(id)：按需匯入 hosts/<id>/host.mjs
  hosts/<host>/                host.mjs、decode.mjs、註冊檔案、fixtures/、宿主獨有的部分

examples/memory-plugin-shared/ 安裝器（installer/，由 install.sh 和 install.ps1 執行）、sync.mjs、釋出工具及其測試
```

宿主目錄：`claude-code`、`codex`、`cursor`、`trae`（同時服務 `trae-cn`）、`antigravity`、`zcode`、`kimicode`、`codebuddy`、`qoder`、`copilot`。Claude Code 目錄還包含 statusline 狀態、壓縮器、doctor、seal 和 skill-experience 程式碼；Codex 目錄包含壓縮器、usage 和 doctor 程式碼。

`hook.mjs` 載入宿主後，將程序處理交給 `lib/flow/entry.mjs` 的 `runHookProcess(host)`：事件名位於 `argv[2]`，payload 來自 stdin，通過 `host.emit(...)` 輸出。Hermes 的 Node.js 橋呼叫同一入口，不脫離寫程序。程序入口與 `flow/index.mjs` 分開，程序內宿主不會匯入子程序處理邏輯。

### 3.2 宿主契約

[`lib/flow/host.d.mts`](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/lib/flow/host.d.mts) 是契約。宿主模組匯出一個物件，包含：

| 欄位 | 含義 |
| --- | --- |
| `id`、`sessionPrefix` | 客戶端 id；宿主會話寫入的 OpenViking 會話 id 字首 |
| `events` | hook 入口傳入的宿主事件名到階段的對映：`start`、`prompt`、`turnEnd`、`compactSoon`、`end`、`compacted`、`toolCall`、`toolResult` |
| `budgets` | 同一事件所有請求共享的毫秒數 |
| `minRequestMs` | 發起單次請求所需的最低剩餘時間，預設 1,000 ms；magpie 調低至 100 ms |
| `canDetach`、`syncEvents`、`detachEvents` | 寫事件能否先應答、在脫離的程序裡幹活；哪些必須留在 hook 內完成；哪些因宿主給的時間太短而總是脫離 |
| `facts` | `peer`（`"workspace"` 或 `"counterpart"`）、`profileAt`（`"start"` 或 `"firstPrompt"`）、`compactionDropsProfile`、`resumeDropsStart`、`compactionDropsTranscript`、`historySession`、`historyTool`、`transcript`（`false` 或 `"optional"`）、`replayLimit` |
| `config` | 日誌檔名不是 `<id>-hooks.log` 時的 `logFile`；`rootKeyFallback` |
| `toolHints` | URI guard 給出的替代工具和示例呼叫 |
| `read(event, payload, io)` | 一個事件的 payload 說了什麼：會話、cwd（`null` 表示沒有工作區）、讀取時的 peer、prompt、transcript 引用、`resumed`、`defer`、`child`、`skip`、`note`。純函式；`io.text` 是檢視檔案的唯一途徑 |
| `locate(ref)` | transcript 的路徑；同步 |
| `decode(input)` | 尚未確認的輪次（可逐條設定 `peer`）和 `cursorAfter(count)`。純函式 |
| `emit(event, output, payload)` | 針對 `{ context }`、`{ deny }`、`{ notice }`、`{ input }` 要輸出的值，或不輸出 |
| `tool`、`mcpSession`、`legacyCursor`、`present`、`compress` | 工具呼叫 payload 的形狀；MCP 呼叫 `_meta` 中的會話 id；舊版本的 cursor；宿主特有的呈現；本地召回壓縮器 |
| `observe(ctx, outcome)` | 每個事件之後被告知做了什麼，用於宿主為自身介面儲存的檔案。不能改變應答；失敗只記日誌 |

[`lib/flow/index.mjs`](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/lib/flow/index.mjs) 匯出 `runStage(host, event, payload, { detached, cfg, outcome })`。它執行一個事件並返回輸出，由呼叫方交給 `host.emit`。遇到 `read.skip`、`disabled`、`unconfigured`、`bypass`、`subagent`（開啟 `skipSubagentSessions` 時的子會話）時跳過並記錄原因。各階段是 `start.mjs`、`prompt.mjs`、`capture.mjs`（輪次結束、壓縮、會話結束）、`commit.mjs`、`pointer.mjs` 和 `tool.mjs`；行為見[能力參考](./16-capability-reference.md#捕獲與提交)。

### 3.3 宿主能做什麼、不能做什麼

宿主模組不髮網絡請求、不碰離線佇列、不寫狀態檔案：這些都歸 flow。`read` 和 `decode` 是輸入的純函式，因此可以用 fixture 測試。cursor、鎖、離線佇列、commit 以及會話的自動 commit 策略都歸 flow。宿主可通過 `cfg` 提供獨立的狀態和佇列目錄（包括召回快取的 `cfg.stateDir`），使快取、狀態和排隊寫入與其他連線分開；OpenClaw、Hermes 和 magpie 使用該能力。

宿主可以通過 `observe` 儲存自身介面用的檔案（statusline 快照、會話繫結），可以通過 `compress` 執行本地壓縮器。兩者都不能改變 flow 傳送或應答的內容。

共享程式碼不得 import 宿主目錄，也不得按宿主 id 分支。宿主需要契約表達不了的東西時，在 `host.d.mts` 中加一項事實，並在 flow 中只實現一次它的效果。

### 3.4 程序內宿主

OpenCode、DSH、pi、OpenClaw 和 magpie 執行在各自 harness 的程序內。它們各有自己的 `host.mjs`，呼叫庫中 `flow/index.mjs` 的 `runStage(host, event, payload, { cfg, outcome })`；這份庫是生成的 `shared/` 副本（OpenCode 為 `lib/shared/`）。它們把自己解析好的配置作為 `cfg` 傳入，需要知道事件做了什麼時再傳一個 `outcome` 物件。宿主模組同樣什麼都不決定；擴充套件程式碼只負責把 SDK 回呼變成事件和 payload，並把返回的上下文放到 harness 期望的位置。

`counterpart` 宿主的訊息歸屬僅來自 `Turn.peer`，讀取身份僅來自 `EventRead.peer`。缺失 peer 時，不得回退到程序目錄或配置。按 actor 限定的召回請求失敗時返回空上下文，不以更寬範圍重試。profile 注入和召回快取按 peer 跟蹤。

`Outcome.error` 報告 flow 未能接收的工作，包括採集鎖失敗和 transcript 不可用。OpenClaw 僅在無錯誤且無 held 採集時確認 `commitTurn`。投遞仍為至少一次：穩定的輪次 ID 是後設資料，不是服務端冪等保證。

## 4. 配置、憑據和身份

### 4.1 一次宣告，統一解析

新增行為配置在 `config-schema.mjs` 中宣告：規範名、型別、預設值、範圍、所屬能力，以及適用的環境變數、舊別名和 workspace 鍵。通過 `buildPluginConfig(harness, options)` 解析；hook 程序通過 `loadAgentHookConfig(host.id, cwd, host.config)` 獲得配置。不要新增重複共享預設值的外掛私有 `config.json`，也不要另維護 doctor/workspace 鍵表。

行為配置按以下順序解析，優先順序從高到低：

1. `OPENVIKING_*` 環境變數。
2. 本機 workspace registry。
3. Workspace `.openviking/config.local.json`。
4. Workspace `.openviking/config.json`。
5. `ovcli.conf` 的 `plugin.<harness>`。
6. `ovcli.conf` 的 `plugin`。
7. `ov.conf` 中舊的宿主段。
8. Schema 預設值。

下面的 `ovcli.conf` 片段提供共享召回預設值，併為 Codex 關閉自動捕獲；更高優先順序的環境變數或 workspace 配置仍可覆蓋它：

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

在 `HARNESS_KEYS` 中註冊規範宿主 ID，並確認連字元/下劃線別名符合現有約定。同一層內規範名優先於別名。

區分未配置、顯式 `false` 和解析結果恰好等於預設值。標記為 `sendOnlyWhenConfigured` 的欄位只在真正配置時傳送，避免客戶端預設值覆蓋服務端預設值。允許 `false`、`0` 或空字串的欄位不要寫成 `value || default`。

開關必須控制真實行為。共享的 `isRecallEnabled()` 和 `isCaptureEnabled()` 是最後一道檢查。`mcpEnabled` 這類配置，只在宿主確實消費時才對該宿主公開。

### 4.2 憑據不是普通 workspace 配置

連線和身份通過 `credentials.mjs` 的 `resolveConnection()` 解析，`buildPluginConfig()` 會呼叫它。`OPENVIKING_CREDENTIAL_SOURCE` 的 `auto`、`cli`、`env` 模式選擇憑據來源，並不簡單沿用上面的行為配置優先順序。MCP proxy 匯出 `readProxyConfig(env)`，與它的 hook 走同一個 loader 解析，再用 `toMcpProxyConfig()` 對映結果；它不手工挑欄位，也不直接呼叫 `credentials.mjs`。如果宿主只給 MCP server 傳白名單環境變數，白名單必須覆蓋 `MCP_PROXY_ENV_VARS`；如果給的是封閉環境，用 `forwardConnectionEnv()` 轉發解析好的連線。每個新 proxy 都要加入 `mcp-hook-parity.test.mjs`，沒有對應行時該測試會失敗。

Workspace 檔案不得包含 URL、API key、使用者憑據等禁止的連線或憑據欄位，也不得插值環境變數。這條規則由 [`workspace-config.mjs`](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/lib/workspace-config.mjs) 負責，不要為每個宿主另加白名單。安裝器不得把解析出的 API key 寫進 `.mcp.json`，也不得替換使用者選擇的雲端連線。

請求頭用 `buildOvHeaders()` 構造。API key 以 `Authorization: Bearer` 傳送，不重複傳送 `X-API-Key`；只有解析後的 `sendIdentityHeaders` 為 true 時才傳送 account/user 頭。保留 `User-Agent` 和錯誤中的 `traceId`，用於識別執行版本和追蹤請求。statusline 和診斷探測不得自行實現鑑權。

診斷中，`credentialSource` 表示解析模式，`apiKeySource` 表示 key 的實際來源。`rootKeyFallback`（在宿主的 `config` 中設定）是為舊安裝保留的；新宿主不能因為參考宿主開啟了它就照搬。

### 4.3 會話身份與 peer 分開處理

原生會話 ID 標識一段對話；peer 標識專案記憶歸屬。flow 由 `sessionPrefix` 加宿主會話 id（或宿主自行推導時的 `read.session`）得到 OpenViking 會話，併為子會話（`read.child`）單獨分配狀態、鎖和 OpenViking 會話。字首是資料相容契約；修改時說明舊狀態如何繼續可讀，並用 `legacyCursor` 讓升級後不重複傳送舊版本已捕獲的內容。

使用共享 peer 解析。預設從 Git 推導身份；普通非 Git 目錄沒有自動 peer，可以用標記檔案指定。flow 按 payload 的實際 cwd 重新載入 workspace 配置，而不是外掛安裝目錄。

常駐 MCP proxy 無法從啟動 cwd 推斷當前專案。使用 `resolveMcpActorPeerId()`：寬範圍讀取不帶 actor peer 頭；按 actor 限定的讀取需要顯式 peer。peer 範圍用於在已鑑權使用者內組織記憶和檢索，不要把它說成不同使用者之間的授權隔離。

## 5. 新增一個宿主

1. **建立 `examples/agent-hook-plugin/hosts/<id>/`**。`hosts/index.mjs` 按需載入 `./<id>/host.mjs`；由其他目錄服務的客戶端 id（如 `trae` 服務 `trae-cn`）寫進它的 `DIRECTORY` 對映，模組匯出 `hosts: { <id>: ... }`。
2. **編寫 `host.mjs`**。把宿主事件名對映到階段，按宿主已驗證的超時設定 `budgets`，按已驗證的程序行為設定 `canDetach` / `syncEvents` / `detachEvents`，並宣告 `facts`。`read` 從 payload 中提取欄位；`emit` 只構造宿主接受的信封（ZCode 這類嚴格 schema 絕不能出現未知鍵）。
3. **編寫 `decode.mjs`**。把 transcript（`transcript: false` 時則是 payload 和 `notes`）轉換成尚未確認的輪次和 `cursorAfter`。保留帶 id 的工具呼叫和結果；合適時使用 `lib/flow/turns.mjs` 的 `parseJsonl` 和 `resumeTurns`。
4. **添加註冊檔案**。宿主的 hook 配置對 `events` 中每個事件呼叫 `node <plugin root>/scripts/hook.mjs <event> <client id>`，宿主有工具呼叫前事件時再加 `scripts/uri-guard.mjs <client id>`；加上宿主的 manifest 或 integration 檔案，以及指向 `servers/mcp-proxy.mjs` 的 MCP 配置。
5. **新增 `fixtures/`**。把真實 payload 和 transcript 記錄為用例（見第 9 節）。
6. **完成登記**。把宿主加入安裝器；宿主從自己目錄打包 skill 時加入 `sync.mjs` 的 `SKILL_TARGETS`；加入 `host-table.mjs` 的 `HOOK_HOSTS`；更新文件：新增宿主頁面（`docs/{en,zh}/agent-integrations/<NN>-<host>.md`，只寫與基線的差異及原因），在 `docs/.vitepress/theme/docs-sections.ts` 登記，並加進 `01-overview.md` 和能力參考中共享流程的宿主列表。

不要為宿主沒有的事件註冊空處理器。

## 6. MCP 與模型可見工具

hook 自動完成生命週期行為；MCP 暴露由模型決定呼叫的工具。兩者使用宿主解析的連線。工作區宿主通常使用同一身份；聊天物件型別的宿主需說明工具身份與逐條採集或逐次召回身份的差異。文件要寫清哪些內容自動注入、哪些操作需要模型呼叫、關閉自動行為後哪些 MCP 工具仍可用。

OpenClaw 和 Hermes 使用宿主管理的 HTTP MCP 連線；magpie 在載入時將服務端列表橋接為 Magpie 工具。支援 stdio MCP 的宿主使用唯一的 proxy `servers/mcp-proxy.mjs`：它解析配置，用 `buildMcpProxyConfig()` 整形，再交給 `createOpenVikingMcpProxy()`。MCP 呼叫的 `_meta` 中帶有宿主會話的宿主提供 `mcpSession`，讓 `session_history` 預設指向當前會話。以服務端 `tools/list` 和 `tools/call` 為準，不另維護一份工具目錄。必要的本地工具使用共享的 `localToolProvider` 介面，不得遮蔽服務端工具。

每個新宿主都要驗證：

- 從宿主實際工作目錄啟動，包括相對路徑、根目錄變數和環境變數白名單。
- `initialize` 協商、無普通響應的通知、JSON/SSE 處理、併發響應 ID，以及乾淨的 stdout 協議輸出。
- 在環境變數配置、預設/自定義檔案和 profile 切換下，hook 和 MCP 的 URL 與身份符合預期。觀察實際請求目標和請求頭，而不只是看配置內容。
- 診斷和文件中的工具名與宿主實際暴露的一致。

## 7. URI guard、Skill 和診斷

`viking://` 是虛擬 URI。路徑引數是 `viking://` URI 的本地檔案工具不可能成功，所以宿主有工具呼叫前事件時，由 `scripts/uri-guard.mjs <host>` 拒絕。帶 `viking://` URI 的 shell 命令可能只是把它當資料使用，因此放行，並通過宿主的模型可見通道附加提示。規則在 `lib/uri-guard.mjs` 和 `lib/flow/tool.mjs` 中；宿主只提供 `tool`、`toolHints` 和 `emit` 中的信封。沒有所需事件時，寫明限制，並通過 skill 引導模型。

共享 skill 源在 [`examples/skills/`](https://github.com/volcengine/OpenViking/tree/main/examples/skills/)，通過 `sync.mjs` 的 `SKILL_TARGETS` 分發。不要在多個副本中分別修改同一段指引。skill 只能描述實際可呼叫的工具。生成的 skill 檔案不得在 YAML frontmatter 之前加橫幅。

存放在 OpenViking 中的 skill 通過服務端的 `add_skill` MCP 工具建立、安裝、共享和替換。不要在宿主中重新實現安裝。URI guard（`isSkillUri()`）會把被拒絕的 skill URI 本地寫入或編輯引向 `add_skill`。

診斷使用 `runDoctor(hostSpec)`。宿主提供安裝路徑、manifest、hook 註冊和狀態檢查；`doctor-core.mjs` 負責通用的配置、憑據、網路和輸出處理。日誌保留宿主、階段、會話關聯、延遲和 trace ID，預設不得記錄 API key、完整 Authorization 頭或整段使用者 transcript。

## 8. 生成與安裝

### 8.1 `sync.mjs` 如何複製共享庫

共享庫在 `examples/agent-hook-plugin/lib/`。hook 宿主原地 import。其他位置的外掛由 [`sync.mjs`](https://github.com/volcengine/OpenViking/blob/main/examples/memory-plugin-shared/sync.mjs) 生成副本：

- `TARGETS` 中每一項只寫外掛自身程式碼的位置、副本輸出位置，以及副本是否 `committed`。檔案集合是該程式碼 import 的傳遞閉包（靜態 import、字面量動態 import，以及通過 `new URL("./x.json", import.meta.url)` 讀取的 JSON 檔案）；外掛的 TypeScript import 這些副本時，還會帶上 `.d.mts` 宣告。
- 副本帶有檔案頭 `// GENERATED FROM examples/agent-hook-plugin/lib. DO NOT EDIT.`；JSON 資料檔案逐位元組複製。
- `committed: true` 用於宿主直接指向本倉庫目錄安裝的外掛（Agent Plugins），由 bot 在 main 上重新生成。`committed: false` 用於構建成 npm 包或 tarball 的外掛（OpenCode、DSH、pi、OpenClaw，以及 `examples/hermes-plugin/node` 中的 Hermes Node 橋接程式），在打包時生成副本。
- `DATA_TARGETS` 把 lib 資料檔案複製到外掛之外（gateway 的 `server-features.json`）；`SKILL_TARGETS` 原樣複製 skill：`agent-hook-plugin/skills/`（每個 hook 宿主都從這一份安裝）、OpenClaw 和 Agent Plugins 的副本提交到倉庫，OpenCode、DSH 和 pi 的副本在打包時生成。
- 指令碼會報告不再被 import 的副本（`stale`）和沒有任何 target import 的 lib 模組（`unused`）。

修改共享庫後執行：

```bash
node examples/memory-plugin-shared/sync.mjs
```

保持 import 可被發現，不要藏在拼接字串後面。不要依賴開發機絕對路徑、軟連結或 `NODE_PATH`。PR 必須包含最新的已提交副本。

### 8.2 安裝與解除安裝的行為要求

複用 [`installer/`](https://github.com/volcengine/OpenViking/tree/main/examples/memory-plugin-shared/installer/) 裡的 Node.js 安裝器，`install.sh`（macOS、Linux）和 `install.ps1`（Windows）都執行它：新增 Agent 就是在 `installer/hosts/` 下加一個模組。JSON/JSONC 合併邏輯放在 [`lib/install/`](https://github.com/volcengine/OpenViking/tree/main/examples/memory-plugin-shared/lib/install/)。安裝器應當：

1. 在修改使用者配置前解析、校驗並準備好所需檔案。無效 JSON/JSONC 必須報錯並保留原檔案。
2. 冪等，不產生重複的 hook/MCP 條目。保留其他外掛、使用者設定和有意義的註釋。
3. 處理帶空格的路徑、不展開變數的宿主和自定義配置路徑。
4. 只移除本外掛擁有的條目，包括 URI guard。保留憑據、記憶和會話資料。
5. 移除一個客戶端後，共享執行時檔案對其他客戶端仍可用。

用 [`stage-memory-plugin-marketplace.sh`](https://github.com/volcengine/OpenViking/blob/main/.github/scripts/stage-memory-plugin-marketplace.sh) 和 [`check-marketplace-archive.mjs`](https://github.com/volcengine/OpenViking/blob/main/.github/scripts/check-marketplace-archive.mjs) 校驗歸檔。釋出前解開最終歸檔或 tarball，冒煙測試入口和安裝。

## 9. 測試

flow 只測一次，在 [`examples/memory-plugin-shared/flow.test.mjs`](https://github.com/volcengine/OpenViking/blob/main/examples/memory-plugin-shared/flow.test.mjs) 中針對一個最小宿主和 mock 服務端。所有宿主共有的行為（會話開始、召回、捕獲、cursor、commit、佇列、pointer、工具呼叫）放在這裡，不放在單個宿主的測試裡。

[`hosts.test.mjs`](https://github.com/volcengine/OpenViking/blob/main/examples/memory-plugin-shared/hosts.test.mjs) 檢查 `agent-hook-plugin/hosts/` 下每個含 `host.mjs` 的目錄：模組是否滿足契約，以及 `fixtures/` 中的用例。一個用例是一個 JSON 檔案，含 `what` 和以下之一：

| 用例 | 輸入 | 期望 |
| --- | --- | --- |
| `decode` | `{ transcript?, cursor?, notes?, payload?, cfg? }` | `messages`：flow 傳送的會話訊息；可選 `cursor`，即全部確認後的 cursor |
| `read` | `{ event, payload, transcript? }` | `expect`：列出的欄位 |
| `tool` | `{ payload }` | `expect`：宿主輸出的內容 |
| `emit` | `{ event, output, payload? }` | `expect`：宿主輸出的內容 |
| `mcp` | `{ meta }` | `expect`：MCP 呼叫 `_meta` 指向的 OpenViking 會話 |

`transcript` 指用例旁邊的檔案。`UPDATE_FIXTURES=1` 按宿主當前行為重寫每個用例的期望；提交前先看 diff。`OV_TEST_HOST=<directory>` 只執行一個宿主的用例。

```bash
OV_TEST_HOST=zcode node --test examples/memory-plugin-shared/hosts.test.mjs
```

[16-capability-reference.md](./16-capability-reference.md) 中的宿主事件表和宿主差異表（位於 `host-table` 與 `host-deltas` 標記之間）由 [`host-table.mjs`](https://github.com/volcengine/OpenViking/blob/main/examples/memory-plugin-shared/host-table.mjs) 從宿主模組及其 hook 清單生成，任一語言頁面與之不一致時 `host-table.test.mjs` 失敗。修改宿主的事件、facts 或 hook 清單後，把 `node examples/memory-plugin-shared/host-table.mjs --lang <lang>`（以及加 `--deltas` 的輸出）貼上到對應標記之間。`--json` 輸出同樣的資料，供官網使用。程序內宿主 import 的是生成的 `shared/` 副本，所以新 checkout 上先執行 `sync.mjs`。

共享庫測試（`plugin-config`、`credentials`、`mcp-proxy-*`、`pending-queue`、`recall-core`、`uri-guard` 等）也在 `examples/memory-plugin-shared/` 中。公共 helper 放在 [`testing/support.mjs`](https://github.com/volcengine/OpenViking/blob/main/examples/memory-plugin-shared/testing/support.mjs)。使用私有臨時目錄、隔離的配置和 pending 路徑以及動態埠。安裝器和 marketplace 測試會生成檔案，要像 CI 一樣序列執行：

```bash
node --test --test-concurrency=1 \
  examples/memory-plugin-shared/install-agent-hooks.test.mjs \
  examples/memory-plugin-shared/release-marketplace.test.mjs
```

完整命令以 [PR CI](https://github.com/volcengine/OpenViking/blob/main/.github/workflows/pr.yml) 為準。Node.js 測試通過不代表 Windows 上的脫離程序、路徑引號或程序清理可用；未測試的平臺要寫明。驗收證據應寫明產物、宿主版本、場景和觀察結果。

## 10. 維護、釋出和文件同步

### 10.1 按改動型別完成維護

| 改動 | 必需的後續工作 |
| --- | --- |
| flow 或共享庫修復 | 修改 `lib/`，擴充 `flow.test.mjs` 或庫測試，執行 `sync.mjs`，升級版本 |
| 宿主 payload 或事件變化 | 更新 `host.mjs` / `decode.mjs`，用真實 payload 新增 fixture，事件或 facts 變化時重新生成宿主表 |
| 新增配置 | schema、真實消費者、已配置語義、診斷來源、使用者文件 |
| 目錄或包改名 | import、manifest、安裝器、marketplace、CI 路徑過濾、skill、連結、解除安裝識別 |
| 僅文件 | 準確性和連結可用 |

某個宿主暴露出的共享缺陷仍歸 flow；只屬於某個宿主的 payload 變化歸該宿主目錄。

### 10.2 版本與釋出鏈

新外掛必須加入版本檢查和釋出流程，而不只是新增目錄。[`check-plugin-version-bumps.sh`](https://github.com/volcengine/OpenViking/blob/main/.github/scripts/check-plugin-version-bumps.sh) 會為它登記的每個外掛統計共享 `lib/` 的變化；新增或修改 target 時都要檢查登記。宿主 manifest、`package.json`、lockfile、安裝 manifest 和安裝器版本檢查要保持一致。`User-Agent` 和 doctor 輸出應報告實際產物版本。

npm/歸檔構建在打包前從乾淨原始碼生成共享檔案。[`plugin-npm-release.yml`](https://github.com/volcengine/OpenViking/blob/main/.github/workflows/plugin-npm-release.yml) 矩陣覆蓋 DSH 和 OpenCode；其他包的釋出路徑要逐個確認。

```bash
bash .github/scripts/check-plugin-version-bumps.sh origin/main
git diff --check
git status --short --untracked-files=normal -- examples agent-plugins
```

版本檢查比較已提交的 `base...HEAD`；對最終 commit 執行。

### 10.3 文件是介面的一部分

外掛 README 應包含支援的能力和版本、最快的安裝方式、憑據來源、自動行為與 MCP 的區別、核心開關、限制、升級/解除安裝和診斷。共享行為只在[能力參考](./16-capability-reference.md)中寫一次；宿主頁面寫差異。使用者指南和本規範位於 `docs/{en,zh}/agent-integrations/`，中英文頁面一起維護。

## 11. 合入前檢查單

- [ ] 宿主版本、輸入/輸出格式、時間限制、訊息來源和結束語義都有依據；不支援的能力已寫明。
- [ ] 宿主模組只描述宿主：不髮網絡請求、不碰佇列、不寫狀態檔案；`read` 和 `decode` 是純函式。
- [ ] `events` 中每個事件都以 `scripts/hook.mjs <event> <host>` 註冊，沒有註冊宿主從不發出的事件。
- [ ] fixture 用真實 payload 覆蓋 `read`、`decode`、`emit` 和工具呼叫；該宿主的 `hosts.test.mjs` 通過。
- [ ] 配置只宣告一次，開關影響執行，實際的 hook/MCP 連線和身份已驗證。
- [ ] 能力參考中的兩張宿主表在兩種語言下都與 `host-table.mjs` 一致。
- [ ] `sync.mjs` 輸出、安裝、解除安裝、歸檔和釋出觸發都完整；已測試最終產物。
- [ ] 版本和相關 manifest 一致；未測試的平臺和場景已寫明。
- [ ] 中英文文件描述最終行為。

## 12. 維護者閱讀入口

- 各整合共有的行為：[能力參考](./16-capability-reference.md)。
- 宿主契約與 flow：[host.d.mts](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/lib/flow/host.d.mts)、[flow/](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin/lib/flow)。
- hook 宿主：[hosts/](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin/hosts)、[agent-hook-plugin README](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/README_CN.md)。
- 生成與測試：[sync.mjs](https://github.com/volcengine/OpenViking/blob/main/examples/memory-plugin-shared/sync.mjs)、[hosts.test.mjs](https://github.com/volcengine/OpenViking/blob/main/examples/memory-plugin-shared/hosts.test.mjs)、[flow.test.mjs](https://github.com/volcengine/OpenViking/blob/main/examples/memory-plugin-shared/flow.test.mjs)、[pr.yml](https://github.com/volcengine/OpenViking/blob/main/.github/workflows/pr.yml)。
