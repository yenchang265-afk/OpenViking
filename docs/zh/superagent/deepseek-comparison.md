---
description: 總覽 OpenViking SuperAgent 的整體架構與三層狀態劃分，並逐項對照 DeepSeek Super-agent 原型的實現取捨。
---

# 與 DeepSeek Super-agent 原型的對比

OpenViking SuperAgent（`ovsa`）採用與 [`deepseek-ai/dsh-superagent-prototype`](https://github.com/deepseek-ai/dsh-superagent-prototype)（[設計探索文章](https://mp.weixin.qq.com/s/zoS7GlReWPhfCjENGxXCdg)）相同的 **Router / Worker** 雙層事件驅動模型，並針對多平臺工作群、本機多 Runtime 與長期記憶做了工程重構。

![OpenViking SuperAgent 系統架構](/superagent/01-overall-architecture.zh.svg)

## 系統整體架構 {#architecture-overview}

單條群聊訊息的完整執行路徑：

1. **Connector 接入**：各渠道作為獨立子程序執行，經 NDJSON 標準化上報 Core；Core 在同一 SQLite 事務內去重、分配單調遞增序號 `seq` 並寫入 `connector_events` 與 `cognition_journal`。
2. **門控與同步**：`listen` 門控決定是否喚醒主模型；未喚醒訊息標為 `held`（零 token 旁聽），但仍非同步同步進 OpenViking。
3. **收件箱排隊與上下文附著**：Router 忙碌時新輸入進 `inbox_pending`（3 秒後推送計數提示）；送入 Router 前附加 `[daemon preferences]`、`[daemon tasks]` 與 `[daemon context]`。
4. **Router 派發與 Worker 執行**：耗時任務經 `task_create` 派給獨立目錄 `<workspace>/tasks/tN` 的後臺 Worker；Worker 無外發許可權，完成後通過 `task_report` 回傳摘要與產物路徑。
5. **唯一齣口核驗**：Router 呼叫 `reply_message` 攜帶 `decision_id`、`covers` 與 `task_ids`，經 ActionService 執行許可權校驗、雙次 Freshness Fence 與 `outbox` 佔位防重發後交 Connector 投遞。

## 三層狀態儲存劃分 {#state-separation}

| 儲存層 | 存放內容 | 定位與恢復 |
| --- | --- | --- |
| **本地 SQLite** | 入站 `seq`、決策帳本、`outbox`、任務與目錄狀態、`cognition_journal` | 記錄“本地發生了什麼”，保證冪等、新鮮度校驗與重啟恢復 |
| **OpenViking** | 對話原文與歸檔、實體/事件記憶、按人雜湊偏好、`SOUL.md`、郵件與紀要 | 負責“長期記住了什麼”，跨群、跨平臺與切換 Runtime 共享 |
| **Runtime 原生會話** | Claude Code / Codex 等 CLI 自身會話檔案 | 僅作熱快取；切換 Runtime、策略變更或異常中斷時直接丟棄重建 |

## 與 DeepSeek 原型的逐項對照 {#comparison}

![架構對照：DeepSeek Super-agent 原型與 OpenViking SuperAgent](/superagent/02-deepseek-topology.zh.svg)

| 機制 | DeepSeek 原型 | OpenViking SuperAgent 實現 | 核心取捨 |
| --- | --- | --- | --- |
| **Router / Worker** | Router 分派，單 Ticket 獨立 Worker 與 Report 回傳 | 完整實現，新增 **Task Rounds**、**3+1 槽位**、單任務指定模型與額度耗盡跨 Runtime 交接 | 同一交付物複用會話與倉庫，避免重複克隆與快取失效（[排程架構](./router-and-workers.md)） |
| **部署與 Runtime** | 雲端 ReAct + 端側 daemon；原型繫結 DSH | **本機 BYOM**：Core 跑在本地，統一驅動 Claude Code / Codex / TRAE / Pi / DSH / Antigravity / Qoder | 程式碼、內網工具與憑據不出本機，不繫結單一模型或 CLI |
| **長期記憶** | Inline & Spill 鏈式召回 | **OpenViking 託管**：不做中間摘要，24k 滾動提交、48k 原文載入，按傳送者雜湊隔離偏好 | 避免多輪摘要丟數字與出處，切換 Runtime 保留完整原文（[記憶連續性](./memory-continuity.md)） |
| **兩級過濾** | 規則 Gate + 模型 Eval | Core 統一三檔熱載入門控（`mention`/`smart`/`all`）+ 安靜視窗 `ReleaseGate` + 五題判官（F1 = 93） | 保留全量入庫的同時過濾 88% 無效喚醒（[群聊門控](./message-gating.md)） |
| **Thread 直通** | 訂閱話題繞過 Router 直投 Worker | **暫不直通**：經 `[daemon tasks]` 索引打分提示後由 Router 按交付物歸屬，誤路由用 `task_handback` 退回 | 221 任務回放顯示按話題硬直通約 1/5 新需求會誤並舊任務 |
| **Inline & Spill** | 先給摘要與 ID，按需展開全文 | 郵件先推 500 字預覽（按需 `read_email`），記憶/紀要先查摘要，收件箱先推計數 | 暫未提供按單條訊息 ID 讀正文的獨立工具 |
| **投機執行** | 獨立規則准入表 + 觀察模式 | `smart`/`all` 檔下支援無 `@` 靜默派發 Worker，無結論則 `dropped`/`stay_silent` | 觸發邊界目前由 `SOUL.md` 約束，未單獨做靜態准入表 |
| **Watchdog** | 獨立語義監控會話巡檢 Worker | 確定性守衛：3 次無效呼叫 Loop Breaker、額度耗盡冷卻 30 分鐘換引擎、Shell 硬超時 | 零額外 token 消耗且行為確定 |
| **出口一致性** | SQLite Effects 佇列 | ActionService 程式碼強制雙次 Freshness Fence、`decisions` + `covers`、`outbox` 佔位與 20 輪互答熔斷 | 高併發群聊下由程式碼而非提示詞兜底（[Freshness Fence](./freshness-and-decisions.md)） |

## 架構中的重點工程取捨 {#key-tradeoffs}

- **約束下沉到程式碼**：新鮮度校驗、逐條決策結算、防重發佔位和 owner 許可權校驗全部在 ActionService 執行，不依賴模型自覺遵守提示詞。
- **推理共享與披露隔離**：全域會話共享記憶，但個人偏好按雜湊目錄隔離，私聊/郵件/紀要禁止流入群聊與外部群。
- **圍繞字首快取設計**：五層固定 System Prompt（`SOUL.md` 置末），動態偏好、上下文與任務目錄全部尾置，保持高快取命中率（[Prompt 與快取](./prompts-and-cache.md)）。

## 後續專題 {#next-articles}

- [記憶與上下文連續性](./memory-continuity.md) · [Freshness Fence 與逐條決策](./freshness-and-decisions.md) · [Router 與 Worker 排程架構](./router-and-workers.md) · [群聊訊息門控](./message-gating.md) · [Prompt 分層與字首快取](./prompts-and-cache.md)
