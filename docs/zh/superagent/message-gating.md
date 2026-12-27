---
description: 解析 OpenViking SuperAgent 的群聊訊息門控：全量先入庫、三檔熱載入規則、ReleaseGate 安靜視窗、五題機率判官（F1=93）與設計來源。
---

# 群聊訊息門控

未加門控前，4 天實測的 **1,670 條**群訊息中有 **88%** 在喚醒 42 萬 token 上下文的主模型後最終選擇 `stay_silent`。SuperAgent 將「入庫記憶」「喚醒主模型（Listen Gate）」與「決定發言（Router + `SOUL.md`）」拆為三道獨立環節：所有訊息先持久入庫 OpenViking，再由低成本門控攔截無效喚醒。

![訊息門控全鏈路](/superagent/09-listen-gate-pipeline.zh.svg)

## 哪些訊息過門控：先入庫，再決定是否喚醒 {#scope-and-principle}

- 門控**僅作用於群聊訊息**（`chat_type === 'group'` 且 `kind` 為 `message.*`）；私聊、文件評論、郵件、定時器與斜槓命令始終直通。
- 所有群訊息在門控前已寫入 SQLite 並排入 OpenViking 同步佇列；被攔為 `listen='held'` 的訊息零 token 旁聽，但長期記憶完整保留，隨時可檢索。

## 三層門控流水線 {#three-layer-pipeline}

### 第一層：確定性規則分流（`listenVerdict`） {#layer-1-rules}

零 token 規則按優先順序分三檔（配置熱載入自 `<dataDir>/listen.json`）：

| 優先順序 | 觸發訊號 | 結果 |
| --- | --- | --- |
| **1. 直接喚醒** | `@bot`、回覆/引用/卡片點選/表情、正文命中名稱或 `names`（中英邊界精確匹配）、`data.addressed === true` | `listen=NULL`，立即放行 |
| **2. 粘性與弱訊號** | 30 分鐘人粘性、8 小時話題粘性（明確 `@`/回覆他人即失效）、`keywords`（10 分鐘冷卻）、`@` 主人 | `listen='pending'`，進安靜視窗 |
| **3. 按群檔位分流** | 無以上訊號：`all` → `pending`；`smart` → `judge`；`mention` → **`held`** | 僅 `pending`/`judge` 進下一層 |

- `held` 行不喚醒模型、不需寫 `decisions`、不觸發 Freshness Fence；下次該群喚醒時自動把最多 20 條未處理行（含 `held`）拼入 `[daemon context]`。
- 同一群或話題連續交流時只補增量。執行時無法可靠上報壓縮，或切換會話後在 30 分鐘內返回時，歷史不足 2 條會用舊訊息補齊。首次參與、間隔達到 30 分鐘、壓縮成功、輪次失敗或會話重置後，補齊下限為 5 條。每批只在首條輸入附帶歷史，排除本批直接投遞的訊息。話題歷史不足 5 條時可額外附上根訊息。

### 第二層：等群聊安靜後再批次放行（`ReleaseGate`） {#layer-2-release-gate}

活躍群成員常連續發短訊息，立刻喚醒會反覆觸發 Freshness Fence 重算。`release-gate.mjs` 用單調時鐘（`performance.now()`）計算批釋放時刻：

```text
due = min(
  max(lastActivity + SETTLE_MS, grace ? lastRelease + TURN_GRACE_MS : -∞),
  firstWaiting + MAX_HOLD_MS
)
```

- `SETTLE_MS = 3s`：安靜防抖，連發順延 3 秒成批釋放。
- `TURN_GRACE_MS = 20s`：釋放後給正在推理的輪次留出冷卻窗（發出回覆或判官判不喚醒即提前解除）。
- `MAX_HOLD_MS = 45s`：持續刷屏時的最長等待上限；直呼訊號不等待視窗，立即連同積壓行一併放行。

### 第三層：用小模型判斷是否喚醒（`smart` 檔） {#layer-3-smart-judge}

安靜視窗到期後，`listen-judge.mjs` 送入本批訊息（最多 50 條）、前 10 條上下文、角色描述首段、活躍任務與單群 `focus`，並行評估 5 個是非題：

- `addressed`（直呼/延續對話）、`owner_signal`（實質主人訊號）、`owned_domain`（職責/活躍任務/`focus`）、`open_call`（全群開放提問）、`other_recipient`（明確指向他人）。

```text
p = max(
  addressed,
  max(owner_signal, owned_domain, open_call) × (1 - other_recipient)
)
```

- 預設閾值 `0.5`；47 條真實群聊樣本四輪評測下，System One（`doubao-seed-2-1-lite`）平均 **F1 = 93**（召回 95%–100%、精確 84%–96%），通用 chat 模型 F1 ≈ 83。
- **防注入與降級**：呼叫前剝離偽造 `[daemon ...]`/`<profile>` 標籤；硬限 **10 秒超時、不重試**，失敗安全回落 `held`（連續失敗超 10 分鐘私聊通知主人）。

### `listen.json` 熱載入 {#hot-reload}

通過檢查 `ino:size:mtimeMs` 自動熱載入：啟動期配置非法直接報錯退出，執行期保留舊合法配置繼續工作；調整檔位/關鍵詞/focus 不改 `policyHash`，不破壞主模型字首快取。

## 開源參考與演進取捨 {#inspirations}

- **全量入站收件箱**：參考 [Raft.build](https://github.com/botiverse/raft-source) 的常駐收件箱模型，並針對飛書/Slack/微信大群噪聲補充三檔門控與安靜視窗。
- **統一收歸 Core 裁決**：參考 DeepSeek 兩級過濾（Gate + Eval），將原分散在各 Connector 的過濾收歸 Core 的 `Listen` 與 `ReleaseGate`，確保跨渠道行為一致。
