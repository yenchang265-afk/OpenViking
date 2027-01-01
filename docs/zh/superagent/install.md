---
description: "安裝 OpenViking SuperAgent，瞭解本機目錄結構、Runtime 準備條件、ovsa setup 四步接入嚮導、常用私聊命令與排障方式。"
---

# 安裝與配置

完成本頁步驟後，你的機器上會執行一個名為 `primary` 的 SuperAgent 例項。在飛書、Slack 或微信裡給它發訊息，它會在你指定的工作區中執行任務並把結果發回對話。

## 準備 {#prerequisites}

| 專案 | 要求 |
| --- | --- |
| **作業系統與基礎依賴** | macOS / Linux / WSL2（x64 或 arm64），需具備 `sh`、`curl`、`tar` 和 `sha256sum`（或 `shasum`），暫不支援 musl / Alpine。Windows 10/11 x64（預覽版）需 PowerShell 5.1 或 7，普通使用者許可權即可，不需要管理員許可權。Node、npm、PM2 和 lark-cli 均隨安裝包附帶，無需單獨安裝。 |
| **OpenViking 服務** | 一個當前機器可訪問的本地或遠端 OpenViking 服務，準備好地址與憑證（或由嚮導匯入已有配置）。尚未部署見 [快速開始](../getting-started/quickstart.md)。 |
| **程式設計 Agent（Runtime）** | 至少準備一個可用的程式設計 Agent，具體前置條件見下表。 |
| **聊天帳號** | 飛書需使用手機號註冊帳號或企業帳號；通過豆包帳號登入的飛書無法獲取應用憑證（`tenant_access_token`）。其他渠道按 `ovsa setup` 提示準備憑證。 |

各 Runtime 需要提前完成的準備：

| Runtime | 安裝與登入要求 |
| --- | --- |
| **Claude Code** | 安裝 2.1.259 或更新版本並完成登入 |
| **Codex** | 安裝 Codex CLI 並完成登入 |
| **TRAE CLI（TraeX）** | 安裝支援 `app-server` 的版本並完成登入 |
| **Pi** | 隨安裝包附帶，直接複用 `~/.pi/agent` 下的模型配置；如尚未配置，安裝後執行 `ovsa pi` 並執行 `/login` |
| **OpenCode** | 安裝 1.x（1.15.7 或更新版本）並登入，暫不支援 2.x |
| **Antigravity** | 安裝 `agy` CLI 並完成登入。在 Windows 上，安裝或解除安裝 CLI 後請重新整理例項設定，重新檢測本機命令。檢測到命令後仍需確認登入狀態。 |
| **GitHub Copilot** | 安裝 `copilot` CLI 並執行 `copilot login`，需登入 GitHub 帳號 |
| **Factory Droid** | 安裝 `droid` 並登入，或配置環境變數 `FACTORY_API_KEY` |
| **Qoder** | 安裝 `qoderclicn`（國際版為 `qodercli`）並完成登入 |
| **DeepSeek Harness** | 自行安裝 `dsh` 0.2.x（需要 Node 24.9+），模型路由通過 `ovsa dsh model` 管理 |

不要把 API Key 直接寫進 `config.json`，也不要提交到程式碼倉庫。

![多 Runtime 驅動與前後臺引擎分工：左側為主人私聊中的 /runtime、/model、/effort 等控制命令，中間為 Core 驅動層將前臺 Router 會話與後臺 Worker 池分開並自動關閉各 CLI 自帶的 OpenViking 外掛，右側列出本機支援的 10 種 Coding Agent](/superagent/13-runtime-adapter-topology.zh.svg)

## 安裝 {#install}

::: code-group

```bash [macOS / Linux / WSL2]
curl -fsSL https://openviking.ai/superagent/install | sh
```

```powershell [Windows PowerShell（預覽）]
irm https://openviking.ai/superagent/install.ps1 | iex
```

:::

安裝包同時釋出在北京 TOS 和 [GitHub Releases](https://github.com/volcengine/OpenViking/releases)。安裝指令碼併發請求兩處下載源並選用先響應的一方，下載後校驗 SHA-256，解壓安裝到 `~/.ov-superagent/releases/`。如果需要直接從 TOS 安裝或固定版本：

```bash
curl -fsSL https://ovrelease.tos-cn-beijing.volces.com/superagent/install.sh | sh
# 安裝指定版本
curl -fsSL https://ovrelease.tos-cn-beijing.volces.com/superagent/releases/<version>/install.sh | sh -s -- --version <version>
```

首次互動式安裝結束後會自動進入 `ovsa setup`。如果當前終端找不到 `ovsa` 命令，重開一個終端視窗，或直接執行 `~/.ov-superagent/bin/ovsa`（`ov-superagent` 是同一命令的別名）。

![安裝鏈路、本地目錄結構與四步配置嚮導：上半部分展示雙源下載、SHA-256 校驗、~/.ov-superagent 目錄佈局與獨立工作區隔離；下半部分展示 ovsa setup 的四步配置與收發驗證流程](/superagent/12-install-and-setup-flow.zh.svg)

## 用 setup 配置第一個例項 {#setup}

```bash
ovsa setup
```

配置嚮導包含四個步驟。在任意一步按左方向鍵或 `Esc` 都可以返回上一步修改，此前填寫的內容會自動保留：

1. **連線 OpenViking**：選擇自動檢測到的本機配置，或手動填寫本地 / 遠端地址與憑證，校驗通過後繼續。每個例項會在 OpenViking 裡擁有獨立的使用者身份。
2. **配置 Agent**：設定例項名稱、工作區路徑和預設 Runtime。工作區用於存放程式碼倉庫與後臺任務目錄，建議單獨新建一個目錄，不要指向 `~/.ov-superagent/` 安裝目錄。
3. **接入聊天渠道**：勾選並授權一個或多個聊天渠道。同時接入多個渠道時需指定一個主渠道，用於接收主動通知和外發郵件審批；郵件不能單獨啟用，必須搭配一個聊天渠道。
4. **驗證收發**：儲存配置後守護程序啟動。飛書機器人會先主動發一條問候訊息，你在聊天裡回覆一句即可確認雙向收發正常。

接入飛書時需要掃碼兩次：第一次建立或選擇飛書應用，SuperAgent 會按需申請許可權並配置長連線事件訂閱；第二次是你本人身份授權。也可以改為手動填寫 App ID 與 App Secret。若複用已有飛書應用，必須啟用長連線模式，且不能同時被另一套機器人服務監聽，否則平臺會把訊息隨機分流到不同服務。

嚮導還會明確詢問兩項授權邊界：

- **是否允許以你的身份搜尋和讀取飛書訊息**：開啟後，它能搜尋你所在但機器人未加入的群；關閉時，它只能看到機器人自己加入的群和私聊。授權前先確定你希望開放的範圍。
- **隱私確認**：逐項列出它可能以你的身份讀寫的飛書資料（文件、日曆、聊天記錄等），勾選允許項後輸入“同意”。後續可隨時在 `ovsa setup` 的“其他設定”裡調整。

其餘渠道（Slack、微信、QQ、OneBot、Telegram、釘釘、郵件）的接入方式見 [聊天渠道](./channels.md)。

## 確認它在工作 {#verify}

不要只看程序是否線上，直接在私聊裡給它發一個會在工作區裡產生實際動作的任務，例如：

> 看一下你工作區裡的專案，說說怎麼啟動，再跑一下測試看能不能過。

收到準確回覆、並且工作區裡確實執行了相應檢查，才算端到端接通。

在終端裡可以隨時檢查例項狀態和即時日誌：

```bash
ovsa status          # 檢視所有例項狀態
ovsa logs primary    # 跟蹤 primary 例項日誌
```

瀏覽器開啟 `http://127.0.0.1:3737` 可進入本機控制台，檢視每條訊息的處理過程、後臺任務進度、記憶同步和定時器狀態（詳見 [運維](./operations.md#console)）。

## 聊天裡的常用命令 {#chat-commands}

在主人與它的私聊裡直接傳送：

| 命令 | 作用 |
| --- | --- |
| `/help` | 列出可用命令 |
| `/status` | 檢視當前 Runtime、模型、會話、群門控與後臺任務狀態 |
| `/runtime` | 檢視或切換 Runtime（可在卡片上把前臺回訊息與後臺幹活設為不同引擎） |
| `/model`、`/effort` | 檢視或切換當前 Runtime 的模型和推理強度，從下一輪生效，不重建會話 |
| `/new` | 開啟新會話，歷史記憶仍保留在 OpenViking 中 |
| `/tasks` | 檢視後臺任務列表；`/tasks t12` 檢視詳情，`/tasks stop t12` 停止指定任務 |
| `/primary` | 將當前聊天渠道設為主渠道 |

飛書上的命令回覆以互動卡片呈現，其他渠道回覆純文本。在飛書群裡 `@` 它可以使用只讀的 `/help`、`/status`、`/tasks` 和 `/task`；涉及切換引擎、新建會話等變更命令只在主人私聊中生效。Slack 客戶端會攔截斜槓命令，傳送時在斜槓前加一個空格（例如 ` /new`）。

## 常見問題 {#troubleshooting}

| 現象 | 排查項 |
| --- | --- |
| OpenViking 驗證失敗 | 檢查服務地址、網路連通性與憑證；若 OpenViking 部署在私有網路，需確保執行 SuperAgent 的機器能直接訪問 |
| 嚮導裡沒有可選的 Runtime | 確認對應 CLI 已在當前機器完成登入；或執行 `ovsa pi` 為隨包附帶的 Pi 配置模型 |
| 飛書收不到訊息 | 核對應用是否啟用長連線、是否已訂閱訊息事件、應用版本是否釋出或通過審批，以及是否有其他機器人服務在監聽同一應用 |
| 能收訊息但呼叫飛書工具報許可權錯誤 | 檢查應用許可權與個人授權，執行 `ovsa login lark` 可自動檢測並補齊缺失授權 |
| 服務啟動或附件處理報錯 | 檢視 `ovsa logs primary` 定位具體錯誤 |

## 從舊版本遷移 {#migrate-from-pre-release}

早期預覽版安裝在 `~/.vika`、`~/.ovsa` 或 `~/.superagent`，不支援原地自動遷移。安裝指令碼會自動停掉舊版程序並移除舊開機自啟項，再全新安裝到 `~/.ov-superagent`；舊目錄保持不動，確認不再需要後手動刪除即可。
