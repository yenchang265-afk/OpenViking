---
description: 解析 OpenViking SuperAgent 的 Router 與 Worker 排程架構：MCP 工具許可權邊界、8 狀態機與 Task Rounds、候選任務打分與三級目錄回收。
---

# Router 與 Worker 排程架構

SuperAgent 將前臺對話與耗時執行拆為 **Router**（輕量響應、統一對外出口）和 **Worker**（後臺獨立目錄與 CLI 會話並行執行），通過標準 MCP 工具與 Core 排程器銜接。

## 為什麼不復用 Runtime 自帶的 Subagent {#why-not-builtin-subagent}

| 維度 | Runtime 內建 Subagent | SuperAgent MCP 工具 + Core 排程器 |
| --- | --- | --- |
| **生命週期** | 繫結父會話單輪次，切 Runtime 或重啟即丟 | SQLite 持久化，Router 派發後立即返回繼續響應 |
| **跨 Runtime** | 各 CLI 介面不統一，部分不支援 | 任意非互動 CLI 可當 Worker，支援單任務指定模型 |
| **配額交接** | 觸限流直接失敗 | 冷卻 30 分鐘，攜目錄與末尾軌跡無縫換備用 Runtime |
| **唯一齣口** | 可能繞過 Freshness Fence 與 `outbox` | Worker 無外發許可權，全部經 Router 統一核驗傳送 |
| **中途補充與退回** | 難以注入新條件，誤路由無法退回 | 鉤子即時拉取 `task_route` 新輸入，誤路由 `task_handback` 退回 |
| **跨輪複用** | 結束即銷燬，同 PR 修改需重克隆 | `task_rounds` 圍繞同一交付物複用目錄與會話 |

## Router 和 Worker 各自能調哪些工具 {#tool-protocol}

Core 按 `router` / `worker` / `workerShared` 標記裁剪工具集，每輪 Worker 簽發一次性 authority token 通過 `actions.sock` 鑑權。

![Router 與 Worker 的工具許可權劃分](/superagent/07-router-worker-tools.zh.svg)

三道執行邊界：
- **Router 工作工具預算（`RouterToolBudget`）**：`PreToolUse` / `tool_call` 鉤子將 Router 的本地工作工具（`bash`/`read`/`edit`/`grep`/`websearch`）硬限為每輪 **6 次**、單次 Shell 最長 **30 秒**且禁 `sleep`，超限攔截並提示派給 Worker（Core 自身 MCP 工具不計入）。
- **Worker 無外發寫許可權**：Worker 在 `<workspace>/tasks/tN` 不受 6 次上限（Pi/TRAE 單次 Shell 放寬至 1 小時），僅可見只讀共享工具與 `task_check`/`task_handback`/`task_report`；需發 PR 或附件時寫 handoff 檔案由 Router 核驗代發。
- **即時拉取追加輸入（Live Input Hooks）**：Claude Code / Codex / TraeX 臨時注入 `PostToolUse` + `Stop` 鉤子，Pi 通過擴充套件在 `turn_end` 拉取，無鉤子 Runtime 依靠 `task_check` + 最多 3 次追趕輪次，避免等待整輪結束。

## 8 狀態機、Task Rounds 與槽位排程 {#state-machine}

![Worker 狀態機與三級目錄回收](/superagent/08-worker-lifecycle-and-dirs.zh.svg)

### 狀態劃分 {#eight-states}

| 分組 | 狀態 | 語義 |
| --- | --- | --- |
| **活躍態（Live）** | `queued` / `running` / `waiting` | 排隊 / 執行中 / 等人工答覆（不佔併發槽，5 天無響應轉 `dormant` 移出工作集） |
| **終態（Ended）** | `done` / `blocked` / `dropped` / `failed` / `stopped` | 前四項可在新訊息到來時重開新輪次；`stopped` 永久拒絕追加路由，須新建並通過 `follows` 引用 |

### Task Rounds：什麼時候續跑舊任務，什麼時候開新任務 {#task-rounds}

以**是否推進同一交付物**為唯一分界（基於一週 221 任務 / 398 條後續訊息回放收斂）：
- **同一交付物迭代**（如修同一 PR 的 review/CI）：`task_route(role="owner")` 開 **Round N+1**，複用原目錄與原生會話（≤ 4 MB）。
- **新獨立交付物**：`task_create` 建新任務；依賴前序產物傳 `follows=tN` 自動附帶結論與目錄並 fork 會話。
- **誤路由回滾**：Worker 調 `task_handback` 退回全部輸入，Core 回滾原終態並將訊息重投 Router 收件箱。

### 槽位排程、跨 Runtime 交接與投遞事務 {#slots-and-handover}

- **3 + 1 併發槽**：3 個常規槽（`OV_SUPERAGENT_WORKER_SLOTS`）+ 1 個預留槽（`OV_SUPERAGENT_WORKER_RESERVED_SLOTS`）專供已有任務追問，防止被突發新需求阻塞。
- **配額交接**：遇限流/HTTP 402 或連續兩次瞬時失敗時冷卻該 Runtime 30 分鐘，保留原目錄並提取末尾最多 8 條關鍵訊息（≤ 6,000 字元）交接給備用 Runtime。
- **原子事務**：`task_input_claims` 在輪次成功時 ack（異常中斷自動釋放）；終態與 `task_report_deliveries` 同事務提交，待 Router 帶 `task_ids` 回覆或沉默才結算。

## 候選任務召回與打分：`[daemon tasks]` {#recall-and-scoring}

```text
[daemon tasks] near this input: t42 [done 2h ago, 2 rounds] "修復 Python 3.13 import 報錯" last asked: "CI 掛了看下" (replies to its message, same thread)
```

### 怎麼從十萬級歷史任務裡快速篩出候選 {#candidate-pool}

`candidatesFor()` 全程命中 SQLite 索引（10 萬條歷史任務下約 **1.5 ms**）：非休眠活躍任務 + 最近結束 **32 個**任務，疊加回覆命中（查 `task_inputs`/`outbox`）及同話題最近 **10 個**任務。

### 四項打分權重 {#scoring-weights}

非主人訊息先按同群或回覆命中過濾（僅主人跨群召回），再累加打分取前 **3 個**（附當前/末輪前 40 字摘要）：

| 訊號 | 權重 | 規則 |
| --- | --- | --- |
| `replies to its message` | **+5** | 回覆任務路由輸入或回執/結果訊息（話題根訊息須為 Agent 所發） |
| `same thread` | **+4** | 同 `(chat_id, thread_id)` |
| `waiting for this person` | **+4** | `waiting` 狀態且等待物件即當前發言人 |
| `similar words` | **+1** | 雙字組（character bigrams）餘弦相似度 `> 0.25`（非主人場景僅作排序加分，不可單獨觸發） |

## 三級目錄回收與未儲存 Git 檢查 {#directory-management}

每小時巡檢一次 `<workspace>/tasks/tN/`，按三級策略清理：

| 階段 | 觸發條件 | 清理動作 |
| --- | --- | --- |
| **階段 1** | 結束滿 **3 天**（`OV_SUPERAGENT_TASK_DIR_PRUNE_DAYS=3`） | 刪除可重建依賴（`node_modules`、venv、`__pycache__`、`.next`、Rust/Maven `target` 等），保留原始碼與 `.git` |
| **階段 2** | 結束滿 **14 天**（`OV_SUPERAGENT_TASK_DIR_REMOVE_DAYS=14`） | 只讀 Git 檢查（`git status --porcelain` + `git log --all --not --remotes`）確認無未提交/未推送改動後刪整目錄；有未儲存或檢查失敗一律保守保留 |
| **階段 3** | 總佔用超 **20 GB**（`OV_SUPERAGENT_TASK_DIR_BUDGET_GB=20`） | 按結束時間由舊到新依次清依賴 → 刪乾淨目錄 → 最後刪未儲存最舊目錄並告警 `task_dir_removed_unsaved` |

檔案系統保護：跳過活躍/`follows` 引用目錄，校驗 `lstat`/`realpath` 防軟連結越界，通過**同步原子 `renameSync` 移入 `.trash` + 後臺非同步刪除**避免併發重開踩進半刪目錄。
