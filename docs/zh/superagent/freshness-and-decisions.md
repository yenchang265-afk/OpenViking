---
description: 解析 OpenViking SuperAgent 的群聊一致性機制：Freshness Fence 雙次校驗、decision_id 與 covers 逐條決策帳本、顯式沉默與熔斷守衛。
---

# Freshness Fence 與逐條決策

併發群聊有兩個典型故障：模型推理耗時期間群裡已有新回答導致**發出去的話已經過時**，以及短時間多人連發導致**漏答前面訊息**。SuperAgent 在 Core 唯一齣口（ActionService）通過 **Freshness Fence** 與 **逐條決策帳本（`decisions` + `covers`）** 用程式碼強制約束，不依賴提示詞自覺。

## Freshness Fence：傳送前的新鮮度校驗 {#freshness-fence}

![Freshness Fence 校驗時序](/superagent/05-freshness-fence.zh.svg)

推理期間同一會話若有新訊息入帳（如 `seq=102` 晚於模型所見 `decision_id=evt_A`），發件呼叫會被攔截並立刻把錯過的原話反饋給模型重新決策（改口、點贊或 `stay_silent`）。

### 傳送前怎麼校驗新鮮度 {#fence-internals}

`packages/daemon/src/actions/service.mjs` 的 `assertFresh()` 遵循五條規則：
- **本地單調 `seq` 比較**：僅看 SQLite `connector_events` 自增序號，不依賴平臺時間戳，免疫時鐘漂移。
- **按 `scope_key` 隔離**：群主時間線、群話題、郵件執行緒與定時器各自獨立，互不攔截。
- **只計已路由輸入**：表情回應、編輯事件和 `listen='held'` 旁聽行不觸發攔截。
- **雙次校驗無非同步空窗**：工具入口先檢一次省去無效準備；寫入 `outbox` 佔位前緊挨著二次校驗，中間無 `await`。
- **攔截即饋新訊息**：拋 `stale_decision` 時立刻推入 `inbox_pending` 待處理行或附帶最多 5 條錯過原話。

### 為什麼不直接查詢 IM 服務端最新訊息 {#why-not-poll-im}

IM 列表含系統進群通知、門控過濾行及長連線丟失事件，它們在 Core 無合法 `event=`；若以此攔截，模型永無更新的 `decision_id` 會導致永久卡死。Core 因此只以本地已路由事件為基準（受限於 IM 無條件 CAS 介面及 2–4 秒長連線延遲，存在極短有界視窗）。

## 逐條決策帳本：`decisions`、`covers` 與輪末提醒 {#per-message-decisions}

SuperAgent 將**新鮮度圍欄**與**結算清單**徹底解耦，防止多人連發時用最新 `decision_id` 誤把前面未答訊息標為已處理。

![逐條決策帳本](/superagent/06-decision-covers.zh.svg)

### 四個欄位的職責劃分 {#four-fields}

| 欄位 | 型別 | 職責 |
| --- | --- | --- |
| `decision_id` | `event=` | **新鮮度圍欄**：必須為當前 scope 已見最新輸入，有更新已路由輸入即攔截 |
| `covers` | `event=` 列表 | **結算清單**：顯式列出本次處理的輸入（跨 scope、晚於 `decision_id` 或空列表均拒絕） |
| `response_to_id` | `event=` | **主要答覆物件**：省略 `covers` 時預設僅結算該項，而非誤結 `decision_id` |
| `message_id` | 平臺訊息 ID | **IM 渲染位置**：僅決定引用/回覆哪條訊息，不參與記帳 |

輪末 `DecisionPolicy` 核對本輪消費過的每條聊天訊息：發現未結算項則複用**原 `seq` 和 `event=`** 帶 `undecided=1` 重送提醒（不推移圍欄，最多 2 次，仍未表態記 `missing`；曾被圍欄攔截項 60 秒後另觸發一次提醒）。

### 顯式沉默與狀態升級規則 {#stay-silent}

- **`stay_silent` 不受圍欄攔截**：高活躍群中對舊訊息記沉默仍成功，並附推新訊息供繼續決策。
- **狀態只升不降（`missing < silent < delivered`）**：派發 Worker 時先記 `silent`，結果發出自動升 `delivered`；已投遞不被覆蓋。
- **先記帳後發件**：`outbox` 佔位後即寫 `decisions`；發件中途崩潰時 `outbox` 為 `UNCERTAIN`、`decisions` 已記 `delivered`，避免重啟重發。線上連續 **7,315** 條決策實測 `missing = 0`（1,472 `delivered`、5,843 `silent`）。

## 其他配套機制 {#companion-mechanisms}

### 400ms 合批與判斷對話物件 {#burst-and-context}

群聊首條訊息等待 400ms 合批緊隨補充（私聊不等待），並在訊息後附帶 5–20 行 `[daemon context]`（含自身回覆與 `held` 行），用於判斷是直呼、他人對話還是開放提問（介入他人對話的唯一例外是已核實的事實糾錯）。

### `interim` 與臨時 `OnIt` 表情 {#interim-and-onit}

階段進度（`interim=true`）與臨時工作表情（`temporary=true`）均不寫入終態；最終投遞或 `stay_silent` 後 Core 自動移除臨時表情。

### 主人專屬工具的校驗方式 {#owner-fence}

`create_timer`、`list_timers`、`cancel_timer` 與 `openviking_write` 僅主人可觸發：若主人發言後有人插話，將最新訊息填 `decision_id`（過圍欄）、主人未結算輸入填 `response_to_id`（過身份校驗），且須**先調工具再發回覆**（發回復結算後工具會報 `inactive_decision`）。

### Bot 互答熔斷與 Loop Breaker {#fuses}

- **Bot 互答熔斷**：自上次真人發言後連續回覆其他 bot 達 20 次（`OV_SUPERAGENT_BOT_REPLY_FUSE`）即熔斷並私聊主人。
- **Loop Breaker**：同一輸入連續 3 次無效重複呼叫時中止本輪並重放一次，再次觸發則報錯停止。
