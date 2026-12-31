---
description: "介紹 OpenViking SuperAgent 的定位、整體架構、訊息處理流程、支援的 Runtime 與渠道，以及與 Agent 外掛和 OpenViking 上下文 API 的選型對比。"
---

# OpenViking SuperAgent

OpenViking SuperAgent（命令 `ovsa`）是 OpenViking 面向團隊協作場景的本地 Agent 執行框架：它跑在你自己的電腦或雲主機上，把本機已經登入好的 Claude Code、Codex 等程式設計 Agent 接入飛書、Slack、微信等聊天工具。團隊成員在群聊或私聊裡提出需求，它在你指定的工作區裡讀程式碼、跑測試、寫文件，再把結果發回原來的對話。

系統職責拆得很清楚：**OpenViking 負責記，SuperAgent 負責說和排程。** 所有群聊、私聊、郵件與會議紀要都同步存進例項自己的 OpenViking 使用者空間，切換會話、更換程式設計 Agent 或重啟程序後上下文都能接上；SuperAgent 負責判斷每條群訊息要不要喚醒模型、該不該開口、哪些活交給後臺並行執行，以及傳送前的許可權與新鮮度檢查。

## 它和別的聊天機器人有什麼不同 {#what-is-different}

把本地程式設計 Agent 接到聊天工具裡的方案並不少見。面向真實的多人團隊群聊，SuperAgent 額外解決了下面六個問題：

| 能力 | 具體表現與機制 |
| --- | --- |
| **跨群與跨平臺記憶連續** | 所有群聊、私聊、郵件與會議紀要同步進例項專屬的 OpenViking 空間。週一在飛書研發群裡定下來的方案，週三在微信私聊裡追問進度，它能直接接上。詳見 [記憶](./memory.md) 與 [記憶與上下文連續性](./memory-continuity.md)。 |
| **按人隔離偏好** | 群裡有人說“以後用英文回我”，偏好記在這個人的渠道身份雜湊下，只對他本人生效；主人（owner）的偏好作為全域常駐規則在所有渠道生效。 |
| **知道什麼時候開口，也不發過時回覆** | 進入模型的每條訊息都要有明確結果：回覆、派後臺任務，或顯式沉默（`stay_silent`）。別人已經答了、兩人私下對話、純道謝都不出聲；傳送前還會再查一次當前會話，剛出現新訊息就攔下重想。詳見 [Freshness Fence 與逐條決策](./freshness-and-decisions.md)。 |
| **按群設定叫醒方式** | 公告大群可以只在被 `@` 時叫醒，核心業務群交給小模型判斷相關再叫醒，答疑群每條都看。沒叫醒主模型的訊息仍然存進 OpenViking，下次開口時自動帶入最近討論。詳見 [群聊訊息門控](./message-gating.md)。 |
| **多人同時提問，並行幹活不漏人** | 前臺 Router 保持輕量，能快速答的當場回覆，查日誌、改程式碼等耗時任務派給後臺 Worker 並行執行（預設 3 個常規槽 + 1 個追問預留槽），做完各自回給提問者。詳見 [Router 與 Worker 排程架構](./router-and-workers.md)。 |
| **程式碼與憑證留在本機** | 倉庫程式碼、內網工具、CLI 登入態全部留在你自己的機器上，只有標準化後的聊天訊息進出。 |

## 一次對話裡發生了什麼 {#how-it-works}

![OpenViking SuperAgent 整體架構：左側多渠道 Connector 子程序將訊息標準化接入，中間 Core 守護程序負責入站帳本、門控、收件箱、全域 Router 與 ActionService 唯一齣口，底部 OpenViking 託管長期記憶，右側後臺 Worker 池並行執行任務](/superagent/01-overall-architecture.zh.svg)

以研發群裡的一個常見場景為例：小陳在群裡 `@bot` 說“幫我查下這個 PR 的 CI 為什麼掛了”。這條訊息在系統裡按五步流轉：

1. **Connector 收訊息**：每個聊天渠道執行在獨立的子程序裡，把飛書、Slack、微信、郵件等不同平臺的事件轉換成統一格式交給 Core；單個渠道斷線重連不影響其他渠道。
2. **Core 入帳與把關**：Core 守護程序校驗傳送者身份與會話型別，去重並記錄每條輸入，按該群配置決定是否喚醒主模型，把對話非同步同步進 OpenViking，並在送入模型前附上主人與發言人的偏好。
3. **Router 做決定**：全域 Router 逐條處理輸入，簡單問題直接回答。排查 CI 故障時，Router 把切換分支、檢視日誌和執行測試交給後臺任務，繼續響應其他會話。Router 預設跳過例行確認。等待時間較長時，可在支援的渠道新增臨時 `OnIt` 表情。
4. **Worker 隔離幹活**：後臺 Worker 在獨立目錄和獨立 CLI 會話中完成排查，把結論、草稿和產物路徑通過結構化報告交回 Router。
5. **Core 統一發出回覆**：只有 Router 能對外發言，Worker 沒有發訊息許可權。無論結果來自哪個後臺 Worker，最終回覆都經過 Core 的同一個出口（ActionService），統一完成許可權檢查、傳送前新鮮度核對以及防重發佔位。

想了解整體架構與 DeepSeek Super-agent 原型的詳細對比，見 [與 DeepSeek Super-agent 原型的對比](./deepseek-comparison.md)。

## 支援的 runtime 和渠道 {#runtimes-and-channels}

- **Runtime（實際執行任務的程式設計 Agent）**：Claude Code、Codex、TRAE CLI（TraeX）、Pi（隨安裝包附帶）、OpenCode、Antigravity、GitHub Copilot CLI、Factory Droid、Qoder、DeepSeek Harness。在 `ovsa setup` 中任選其一，執行後隨時可在主人私聊裡用 `/runtime` 切換，前臺回訊息和後臺幹活也可以分別指定不同 Runtime 和模型。
- **聊天渠道**：飛書 / Lark、Slack、微信、QQ（官方機器人，或通過 OneBot 接入個人號）、Telegram、釘釘群、郵件，並支援通過外部 Connector 接入其他聊天工具。同一個例項可同時連多個渠道並共享記憶，詳細差異見 [聊天渠道](./channels.md)。
- **執行平臺**：macOS、Linux、WSL2（x64 或 arm64），以及 Windows 10/11 x64（預覽版）。

## SuperAgent、Agent 外掛和閘道器怎麼選 {#superagent-plugin-or-gateway}

![三種接入方式對比：SuperAgent 面向團隊聊天協作並由 Core 統一寫入帶說話人的記憶；Agent 外掛面向個人終端程式設計會話；OpenViking 上下文 API 為任何支援 Base URL 的客戶端提供代理記憶；SuperAgent 與終端外掛可在同一臺機器共存](/superagent/11-integration-modes.zh.svg)

三者底層讀寫的都是 OpenViking，選哪一種取決於使用人群和入口：

| 對比項 | SuperAgent | [Agent 外掛](../agents/overview.md) | [OpenViking 上下文 API](../agents/gateway/overview.md) |
| --- | --- | --- | --- |
| **適用形態** | 在團隊聊天工具裡幹活的協作 Agent | 給你自己在終端裡用的程式設計 Agent 加記憶 | 給任何可配置 Base URL 的客戶端加記憶 |
| **誰在使用** | 接入的私聊與群聊裡的團隊成員 | 本機終端裡的你本人 | 接入閘道器的各類客戶端 |
| **記憶怎麼寫** | 由 SuperAgent 統一寫入，區分說話人並按人存偏好 | 外掛跟隨終端 Agent 的生命週期寫入 | 閘道器在每輪呼叫結束後自動寫入 |
| **和已裝外掛的關係** | 啟動外部 CLI 時自動關閉其自帶的 OpenViking 外掛，避免重複讀寫 | 僅作用於終端會話 | 可與外掛按需組合使用 |

如果你已經在終端裡配合 OpenViking 外掛使用 Claude Code，同時希望同事在飛書或 Slack 群裡也能找它協作，直接安裝 SuperAgent 即可。兩者可以裝在同一臺機器上：SuperAgent 拉起 Claude Code 時會臨時關閉它的 OpenViking 外掛，而你自己開終端用 Claude Code 時外掛不受影響。

## 開始之前 {#before-you-start}

安裝前先準備好三樣東西：

- **一個可訪問的 OpenViking 服務**：本地或遠端均可，`ovsa setup` 會自動檢測本機已有配置（如 `~/.openviking/ovcli.conf`）。尚未部署的話，先按 [快速開始](../getting-started/quickstart.md) 搭建，或使用火山引擎託管的 OpenViking。
- **至少一個已登入的 Runtime**：例如已登入的 Claude Code 或 Codex。本機暫未安裝其他程式設計 Agent 時，也可以直接使用隨安裝包附帶的 Pi 配置模型。
- **一個聊天帳號或機器人憑證**：飛書需要手機號註冊帳號或企業帳號；其他渠道按 `ovsa setup` 引導準備憑證。

準備就緒後繼續閱讀 [安裝與配置](./install.md)。

> **注意**：任何接入的聊天會話都可以讓 SuperAgent 在你指定的工作區裡讀寫檔案和執行命令，只接入你信任的私聊和群。
