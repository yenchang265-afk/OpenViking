---
description: 理解 OpenViking 的路徑鎖、核心寫操作一致性順序、崩潰恢復、QueueFS 佇列完成語義與分組排程機制。
---

# 可靠性與恢復

OpenViking 通過**路徑鎖**（由 Rust RAGFS 維護）與**持久化佇列**（QueueFS）兩套機制保護併發寫入一致性，並在程序重啟後恢復中斷的後臺處理。二者協調併發與派生任務恢復，但不構成跨 VikingFS、VectorDB 與 QueueManager 的原子事務。

## 設計原則

在 OpenViking 中，檔案系統（RAGFS）是源資料，向量庫是派生索引。索引通常可以從源資料重建，而丟失源資料只能依賴備份。因此寫操作排序遵循一條核心原則：

> **寧可搜不到，不要搜到陳舊或錯誤的結果。**

<PathLockDiagram />

## 路徑鎖系統

`PathLockManager` 及其可插拔的鎖後端（Provider）負責協調受保護的核心寫操作（`rm`、`mv`、`add_resource`、`session.commit` 及派生伴隨檔案寫回）。普通讀取、`stat`、`ls` 和底層 `mkdir` 不會自動加鎖（除非上層顯式持鎖）；繞過 OpenViking 直接發起的作業系統 I/O 也不會被自動阻斷。

### 鎖型別（`EXACT` 與 `TREE`）

| 已持有 \ 新請求 | 同路徑 `EXACT` | 同路徑 `TREE` | 後代 `EXACT` | 祖先 `TREE` |
| --- | --- | --- | --- | --- |
| **`EXACT`（`E`）** | 衝突 | 衝突 | 允許 | 衝突 |
| **`TREE`（`T`）** | 衝突 | 衝突 | 衝突 | 衝突 |

- **`EXACT`**：保護單個具體路徑（檔案、目錄名或尚未建立的路徑），不覆蓋後代。
- **`TREE`**：邏輯上保護根路徑及整棵子樹，但在鎖後端中只為根路徑儲存一個鎖令牌（token）。
- **路徑規範化**：鎖路徑必須為規範化的絕對路徑（拒絕空路徑、相對路徑、重複 `/`、`.`/`..` 及 NUL；非根路徑移除末尾單個 `/`）。

### 鎖後端（Provider）對比

| 鎖後端（Provider） | 儲存與協調範圍 | 特點與限制 |
| --- | --- | --- |
| `filesystem`（預設） | 父目錄伴隨檔案（sidecar）`.exact.ovlock.<name>.<hash>` | 相容讀取舊版 `.path.ovlock`；鎖檔案存放在父目錄中，遞迴刪除目標路徑後鎖記錄依然保留，直到正式釋放。禁止新舊不相容協議版本同時寫入同一後端。 |
| `sqlite` | 本地 SQLite 資料庫 | 僅支援**同機本地磁碟**的多程序協調（不支援 EFS/NFS/SMB）。 |
| `postgres` | 共享 PostgreSQL 主庫 | 通過事務級名稱空間諮詢鎖（advisory lock）協調，時鐘以主庫為準；獨立於 Redis 快取，不會將業務檔案或 QueueFS 遷移到 PostgreSQL。 |
| `cache` | Redis HASH + Lua 指令碼 | Key 按 `{service_name}` cluster hash tag 隔離（`global`、`_system`、`account:{account}`）；拒絕 `/` 和 `/local` 的 `TREE` 鎖及跨 scope 批次鎖。 |
| `memory` | 僅單程序記憶體 | 僅適合單程序測試。 |

**獨立協調域約束**：`filesystem`、`sqlite`、`postgres` 與 `cache` 互不識別對方的鎖令牌。切換鎖後端前，必須先停止共用同一儲存的所有寫入服務與佇列消費者，修改配置後再統一重啟。詳見[服務端配置](../reference/config/server.md)與[儲存與快取](../operate/storage/storage-and-cache.md)。

### 租約（Lease）生命週期與失鎖檢測

- **心跳續租與過期**：活躍租約每隔 `lock_expire / 3` 自動續期一次（預設 `lock_expire_secs = 30.0`，它不是單次操作的最長耗時限制）。超過 `lock_expire` 未續期的過期令牌會在後續加鎖時自動回收。
- **授權撤銷**：令牌丟失或歸屬不符（`TokenLost`）會立即使同一持有者（owner）下共享該路徑令牌的所有本地租約（含待交接租約）全部失效。發生傳輸異常時，原授權僅保留至上次成功確認後的 `0.8 × lock_expire`（預設 24 秒），超時即觸發 `ConfirmationDeadlineExceeded`；釋放或降級鎖失敗時則通過 `ReleaseFailed` 撤銷授權。
- **清理視窗與邊界**：失效租約無法再授權後續寫入、續租或交接；若因後端不可達導致遠端清理持續失敗，超過 `2 × lock_expire`（預設 60 秒）後會記錄日誌並移除本地引用，遠端令牌則依賴超時自動過期。失鎖檢測會阻斷尚未開始的後續操作，但不會中止已通過檢查的在途寫入，也不提供儲存側防腦裂隔離（fencing）。

## 核心寫操作的一致性順序

| 操作 | 加鎖策略 | 執行順序與失敗語義 |
| --- | --- | --- |
| `rm(uri)` | 目錄用 `TREE`；檔案用 `EXACT` | **先刪 VectorDB 索引，再刪檔案系統檔案。** 索引刪除失敗時原始檔仍完好；檔案刪除失敗時可安全重試以完成清理。即使目標檔案已不存在，`rm` 仍會嘗試清理殘留的向量記錄。 |
| `mv(old, new)` | 目錄對源/目標子樹各加 `TREE`；檔案對源/目標各加 `EXACT` | 先複製到新位置 → 移動目錄時清理副本中帶過去的鎖檔案 → 更新 VectorDB URI → 刪除源路徑。若向量更新失敗，會嘗試清理目標副本（重試前需核對部分寫入狀態）。 |
| `add_resource` | 在 `final_uri` 上持有貫穿匯入週期的 `TREE` 鎖 | 持鎖構建 `R/N/F/V` 快照並同步執行 `ContextUpdatePlan` 內容變更，清理臨時產物後將索引和 `SemanticMsg` 加入佇列，再**將鎖交接**給語義處理流程（期間執行 `rm` 會返回 `ResourceBusyError`）。自動生成 `_1`/`_2` 字尾命名時，僅對尚不存在的候選路徑執行非阻塞試鎖。 |
| 派生伴隨檔案（`.abstract.md`、`.overview.md`） | `coalesce_version` + 寫回時短暫 `EXACT` 鎖 | 同目錄下的同級檔案併發寫入時各自持有獨立 `EXACT` 鎖，互不阻塞；後臺目錄重新整理通過 `coalesce_version` 丟棄過時結果，僅最新版本在短暫 `EXACT` 鎖下寫回。 |
| `session.commit()` | 僅階段 1 在會話根持 `EXACT` 鎖 | 階段 1 切分訊息、落盤歸檔、入隊 `SessionCommitMsg`、更新活躍訊息後立即放鎖；階段 2 在鎖外執行 LLM 總結與記憶提取，重啟後由持久化佇列恢復（重試的 LLM 輸出不保證逐字一致）。 |

### 鎖交接恢復

程序重啟或切換鎖後端後，後臺消費者（`AddResource`、`Reindex`、`ContentWrite`、`Semantic`）會呼叫 `adopt_or_reacquire` 接管仍存活的租約，或以原持有者身份重新申請完整的邏輯鎖覆蓋。遇到 `HandoffRecoveryBlocked` 時，每條投遞鏈最多按 `min(0.5 × 2^retry, 30)` 秒指數退避重試 8 次；重試耗盡後將任務標記為 `FAILED`，並遞增指標 `openviking_pathlock_recovery_blocked_total{queue, outcome}`（見[監控與觀測](../operate/observability/monitoring.md)）。

## 佇列狀態與完成語義

QueueFS 通過顯式 ACK 生命週期追蹤每條訊息：

```text
enqueue → pending → dequeue → processing → ack → removed
```

### 佇列完成判定標準

佇列負載不能用單一計數衡量。QueueFS 通過 `/status` 從同一後端快照原子返回兩項狀態指標（基於 SQLite 事務快照、Redis Lua `ZCARD` 或記憶體 `processing` 集合）：

| 指標 | 含義 |
| --- | --- |
| `pending` | 尚未 dequeue 的訊息數（含因分組佔用暫時阻塞的訊息） |
| `processing` | 已 dequeue 但尚未 ACK 的在途訊息數 |
| `unacked` | `pending + processing` |

佇列僅在滿足以下條件時視為完成：

```text
pending == 0 && processing == 0
```

把 `/size`（僅 `pending`）與程序內計數器拼接判斷完成存在跨執行緒/跨程序競態，系統不再採用。累計指標（`processed`、`requeue_count`、`error_count`）描述處理結果，不代表當前佇列佔用。

> **佇列為空 ≠ 業務成功**：`unacked == 0` 僅表示當前無未確認訊息，不能證明每個匯入或會話提交都執行成功。確認業務結果請查詢對應 `task_id` 的終態（`completed` / `failed` / `cancelled`，見[系統與運維 API](../reference/api/system-and-ops.md)）。

因處理異常、ACK 失敗或 Worker 退出而未確認的訊息會保持未完成狀態，並通過 `/retry` 或重啟恢復回到 `pending`。

### 分組排程（`/enqueue_ext`）

同一佇列可混用三種互斥的訊息排程方式（不承諾嚴格 FIFO）：

| 排程 Key | 同隊列內語義 | 典型場景 |
| --- | --- | --- |
| 無 Key | 普通獨立投遞 | 常規非同步任務 |
| `serial_key` | 同 Key 同時最多 1 條訊息在 `processing`，最終 ACK 後才投遞下一條 | `ExternalTask` 按帳號、任務型別與提供方標識（provider key）序列化（在支援 `serial_key` 前入隊的 Compile 訊息無同目標序列保護，升級前請先處理完） |
| `group_key` | 同 Key 允許多條併發，但全部固定歸屬同一消費者例項，直至最後一條在途訊息 ACK 後釋放 | `SessionCommit` 按帳號/使用者聚合，複用流式記憶批處理器 |

各後端能力邊界：

- **Redis / Cache**：在共享 `service_name` 和佇列路徑的多例項間同時強制 `serial_key` 與 `group_key`，依賴心跳完成退出恢復。涉及不相容 Redis 佈局升級時，需先排空共享佇列並同步升級生產者與消費者。
- **SQLite**：僅支援單消費者程序（`serial_key` 約束程序內序列，`group_key` 保留後設資料，啟動時重投未 ACK 訊息）。
- **Memory**：僅支援單程序記憶體排程，程序退出後佇列狀態丟失。

## 崩潰恢復速覽

| 故障點 | 防護機制 | 恢復時機 |
| --- | --- | --- |
| 持鎖期間程序崩潰 | 鎖令牌過期（`lock_expire_secs`）+ 過期鎖檢測 | 下次申請同路徑或同範圍鎖時 |
| `add_resource` 語義處理崩潰 | 持久化 `SemanticQueue` + `adopt_or_reacquire` 接管或重新申請鎖 | Worker 重啟後 |
| `session.commit` 階段 2 崩潰 | 持久化 `SessionCommit` 佇列從已儲存歸檔續跑 | 服務/Worker 重啟時 |
| 入隊後、消費前崩潰 | 持久化 QueueFS（SQLite / Redis / Postgres） | Worker 重啟後 |
| 孤兒向量索引 | `rm` 對已缺失的檔案系統路徑仍嘗試清理相關向量記錄 | 觸發 `rm` 請求時 |

關於版本快照處理缺失目標路徑時的併發規則，請參見[版本快照指南](../features/snapshots.md)。

## 相關文件

- [架構與儲存](architecture.md) — 雙層 RAGFS 與向量索引架構
- [上下文提取](extraction.md) — 會話兩階段提交、語義佇列與記憶提取機制
- [儲存與快取](../operate/storage/storage-and-cache.md) — PostgreSQL/Redis 路徑鎖與 QueueFS 配置
- [監控與觀測](../operate/observability/monitoring.md) — 恢復阻塞指標與 Prometheus 告警配置
