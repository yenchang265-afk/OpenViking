---
description: 解析 OpenViking SuperAgent 的記憶與上下文架構：全域 Router 會話、24k/48k 滾動歸檔、按傳送者雜湊隔離的偏好儲存、郵件與紀要入庫及資訊邊界。
---

# 記憶與上下文連續性

SuperAgent 將工作上下文與長期記憶分為兩層：所有渠道共享**單一全域 Router 會話**，長期記憶由 **OpenViking** 原生託管，Core 不做中間層摘要壓縮。

![記憶與上下文流轉](/superagent/03-memory-pipeline.zh.svg)

## 單一全域 Router 會話 {#global-router-session}

飛書、Slack、微信、QQ、釘釘、Telegram、IMAP 與飛書紀要分別執行在獨立 Connector 子程序中，單渠道故障互不影響。Core 校驗傳送者與會話型別後，把所有事件格式化為統一單行輸入送入同一全域會話：

```text
[chat=oc_group_a thread=omt_thread_1 source=lark chat_type=group message_id=om_101 event=evt_101 time=2026-12-10T08:02Z from=小陳 mention=me] 幫我看下 Python 3.13 下 import 報錯的 PR 合了嗎
```

中括號內認證標籤由 Core 寫入，訊息正文無法篡改。跨群、跨平臺續聊成為預設能力；耗時執行交由後臺 Worker，避免阻塞前臺（見 [Router 與 Worker](./router-and-workers.md)）。

## `cognition_journal` 與 24k / 48k 滾動歸檔 {#rolling-archive}

Core 不解析外部 CLI 私有會話檔案，通過三層銜接跨 Runtime 重建：

1. **SQLite `cognition_journal`**：按 `seq` 記錄所有可觀察入站事件、對外投遞（含 `outcome=uncertain`）與控制事件，不存推理過程與臨時工具輸出。
2. **OpenViking 會話**：`ov_session_sync` 按 `epoch`（`/new` 遞增，換 Runtime 不遞增）將 `cognition_journal` 映象到例項獨享會話。
3. **Runtime 原生會話**：僅作熱快取；切換 Runtime、`policyHash` 變更或輪次中斷時直接丟棄，從 OpenViking 讀近期原文重建。

### 為什麼在 24k 提交、重啟時讀取 48k {#math-24k-48k}

Core 停用服務端自動提交，在空閒邊界按固定預算主動提交：

```javascript
const RETAINED_TOKENS = 24_000;
const COMMIT_TOKENS = 24_000;
const CONTEXT_TOKENS = RETAINED_TOKENS + COMMIT_TOKENS; // 48,000
```

- 待提交內容達 `24,000` token 時按 `retention_mode=turn_budget` 提交，保留最近 `24,000` token 活躍原文，更早輪次歸檔並提取記憶。
- 下次提交前活躍原文上限恆為 `48,000` token，因此重建會話時呼叫 `GET /sessions/{id}/context?token_budget=48000` 可完整恢復無斷檔；更早原文通過 `read_openviking_session_context` 按需讀取。

四項邊界處理：
- **過濾 Working Memory 摘要**：主動剔除舊版 OpenViking 產出的 `latest_archive_overview`/`checkpoint`，確保只保留原文。
- **`/new` 短對話收尾**：不足 24k 的舊 `epoch` 入隊以 `keep_recent_count=0` 在空閒時提交，不阻塞新會話首輪。
- **非同步 202 回執持久化**：輪詢前將 Task ID 與目標序號落 SQLite，重啟後優先複用原回執防重。
- **中途 `/runtime` 交接**：新引擎只讀至被打斷首條輸入前，附帶舊引擎已發訊息引用（最多 10 行）防重發。OpenViking 不可達時新會話照常無歷史啟動。

## 按人隔離的偏好儲存與外掛隔離 {#preferences}

![多成員記憶隔離與資訊邊界](/superagent/04-preference-isolation.zh.svg)

### 例項獨立使用者與執行時外掛隔離 {#ov-isolation}

每個例項在 OpenViking 持有獨立 user 身份且寫入不帶 `peer_id`（群聊事件只存一份）。啟動外部 CLI 時，`ov-isolation.mjs` 按 Runtime 關閉其自帶 OpenViking 外掛、MCP Server 與內建記憶並隔離 `OPENVIKING_*` 環境變數（不影響使用者終端手動使用）。

### 自動抽取與顯式偏好寫入分離 {#per-person-hash}

自動記憶抽取僅保留 `profile`、`entities`、`events`（跳過 `preferences`、`soul`、`identity`）。個人偏好只能由 `openviking_remember` 顯式寫入，且路徑完全由 Core 根據 `decision_id` 的認證傳送者計算：

| 物件 | 落盤路徑 | 注入規則 |
| --- | --- | --- |
| **主人（owner）** | `viking://~/memories/preferences/owner/` | 全部渠道訊息尾部附著（上限 3,000 字元） |
| **其他成員** | `viking://~/memories/preferences/<顯示名>~<12位雜湊>/` | 僅該成員發言時附著（上限 1,500 字元）；12 位雜湊為 `SHA-256(source\ntenantKey\nsenderId)`，改名按雜湊回查 |

偏好讀取快取 10 分鐘（寫入立即失效），單次超時 3 秒（超時直接放行）。

## 郵件與會議紀要 {#resources}

採用「全文入庫、摘要通知、按需讀取」：
- **郵件**：正文與解析附件寫入 `viking://~/resources/emails/`，Router 僅收發件人、主題與前 500 字預覽，按需 `read_email` 讀全文。
- **會議紀要**：飛書會議結束後 15–20 分鐘歸檔至 `viking://~/resources/meetings/`，按需 `openviking_find` / `openviking_read`。
- 入站自動語義檢索（`agents[].ovAutoRecall`，預設關）僅在私聊、`@`、文件評論與郵件入口觸發。

## 資訊邊界 {#information-boundary}

推理共享但披露嚴格隔離（優先順序高於 `SOUL.md`，正文與網頁不可覆蓋）：
- **跨對話不洩露**：不同私聊、群聊、郵箱的資訊不得互相引用或暗示，除非當事人明確要求。
- **郵件與紀要限主人私聊**：僅 `chat_type=p2p` 且 `owner=1` 可引用。
- **群聊與外部群**：所有群聊禁發憑據、內部配置、原始日誌與隱私；`external=true` 群禁發內部連結、倉庫與非公開資料。
- **偏好不轉述**：不向第三人複述他人或主人的偏好規則。
