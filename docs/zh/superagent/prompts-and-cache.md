---
description: 解析 OpenViking SuperAgent 的五層 Prompt 架構、Worker 策略拆分，以及基於 221 任務回放將跨 Runtime 字首快取命中率恢復至 97%–99% 的實踐。
---

# Prompt 分層與字首快取

常駐 Router 與長程 Worker 的單輪上下文通常在 5 萬–40 萬 token，字首快取按位元組匹配——靠前改動一個位元組即導致後續歷史全價重算。SuperAgent 通過五層固定 Prompt 與動態內容尾置維持 **97%–99%** 的字首快取命中率。

![五層 Prompt 分層架構與字首快取命中率對比](/superagent/10-prompt-layers-and-cache.zh.svg)

## 五層 Prompt：固定規則和動態資訊分開 {#five-layer-prompt}

`conversation-policy.mjs` 將 Router 系統提示詞按固定順序拆為五層，避免改人設誤傷安全邊界：

| 層級 | 來源 | 職責與優先順序 |
| --- | --- | --- |
| **L1 · Facts** | `agent/facts.md` | 輸入語法與認證後設資料定義（`owner=1`、`chat_type`、`event=` 等） |
| **L2 · Boundaries** | `agent/boundaries.md`、`policy-priority.md`、Shell 規則 | **最高優先順序**：身份授權、資訊邊界、群聊插話與路徑限制（下層只能收緊） |
| **L3 · Mechanisms** | `mechanisms.md`、`events.md`、`openviking.md`、排程協議 | 投遞帳本（`decision_id`/`covers`/`stay_silent`）、檢索與 Worker 協議 |
| **L4 · Concepts** | `agent/concepts.md` | 自然語言到工具動作的對映（不授予許可權） |
| **L5 · SOUL** | `viking://~/SOUL.md` | **唯一使用者可編輯層**，動態圍欄包裹置末 |

### 怎麼保證改配置、換任務不破壞快取 {#decoupling-for-cache}

- **`policyHash` 校驗**：按完整策略與版本計算 `SHA-256`；未變時重啟直接 resume 原生會話保快取，改 `SOUL.md` 後執行 `/new` 生效。
- **Worker 不載入 `SOUL.md`**：Worker 只加載固定邊界與工作規則，專注輸出完整事實與證據，對外語氣統一由 Router 呈現。
- **動態內容全尾置**：`[daemon preferences]`、`[daemon context]`、`[daemon tasks]` 全部附在當輪使用者訊息尾部；`listen.json` 與 owner 鑑權在 Core 程式碼執行，不碰 System Prompt。

## 快取失效排查一：221 個任務回放與 `cwd` 變更 {#case-study-221}

221 個線上任務（398 條追問）回放暴露出兩個極端：同話題硬合併導致 ~1/5 新需求誤入舊任務；徹底禁止重開則讓單個 PR 的 12 輪評審分裂出 10 個任務、17 次倉庫克隆，且跨目錄 fork 首輪 **52,000 token 僅命中 2,048 token（< 4%）**。

### 根因定位 {#case-study-221-root-cause}

Pi 等 Runtime 預設把 `cwd`（`.../tasks/t42` → `.../tasks/t43`）寫入第 0 條 system 訊息。僅兩字元變化即讓其後整套策略、工具宣告和 45k 複製歷史全部快取失效。

### 修復方案與跨 Runtime 實測 {#case-study-221-fix}

1. **Task Rounds**：同一交付物續跑原任務（17 次克隆降為 1 次），僅新交付物通過 `follows` fork（會話 ≤ 4 MB）。
2. **`cwd` 尾置**：在 `before_agent_start` 鉤子將 Worker System Prompt 中的目錄佔位固定為常量 `WORKER_CWD`，真實目錄改為隨本輪 Brief 放在訊息尾部。

跨目錄 Fork 與同任務續輪實測命中率：

| Runtime | `follows` 跨目錄 Fork 首輪 | 同任務續輪（Task Rounds） | 說明 |
| --- | --- | --- | --- |
| **Pi** | **97%** | **99%+** | 第 0 條 system 訊息逐位元組一致 |
| **TRAE CLI** | **98%** | **99%+** | 複用 exec fork 執行緒檔案直接繼承字首 |
| **Claude Code** | **複製歷史全段命中** | **99%+** | 目錄變更追加在複製歷史之後 |
| **Codex** | **固定字首（~12k）** | **99%** | 服務端按執行緒 ID 生成快取鍵，同任務續輪維持 99% |

## 快取失效排查二：中斷輪次與懸空 Tool Call {#case-study-dangling}

若程序在 `tool_use` 後、`tool_result` 前中斷，部分 CLI 下次 resume 會自動修補懸空呼叫從而改寫歷史中部，曾導致單會話連續 **17 次字首重寫**（多消耗 **890 萬 cache-write token**）。修復方式：**任何異常中斷或未完整寫入的原生會話一律禁止 resume**，直接丟棄並從 OpenViking 讀 48k 原文重建。

## 小模型判官的字首排序 {#judge-cache}

`smart` 檔判官同樣按變化頻率從低到高排序，消除約 40% 的零快取命中：
1. **不變字首**：判官規則、防注入條款、`agent_name`、`aliases`、`owner`、`role`；
2. **低頻欄位**：`open_tasks`、群名、`focus`；
3. **每批必變尾部**：`<context>`（前 10 行）與 `<messages>`。

## 成本控制的整體結構 {#cost-levers}

1. **前置門控砍無效喚醒**：`mention` 零 token 旁聽 + `smart` 判官（F1 = 93）過濾約 88% 沉默輪次。
2. **最大化字首快取**：五層固定系統提示詞 + 動態資訊與 `cwd` 尾置 + 異常會話從 OpenViking 重建。
3. **複用狀態與模型分層**：Task Rounds 複用目錄與會話，Router 用輕量快模型、後臺 Worker 按任務選強模型。執行監控見本機控制台 `http://127.0.0.1:3737`（[運維](./operations.md#console)）。
