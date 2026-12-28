---
description: 理解 OpenViking 的模組化系統架構、Service 分層、核心資料流與雙層儲存引擎設計。
---

# 架構與儲存

OpenViking 是面向 AI Agent 的上下文資料庫，將資源、記憶、技能和規則統一抽象為虛擬檔案系統，並提供語義檢索與漸進式載入能力。本頁說明各模組如何協作、寫入/檢索/會話三條核心資料流如何運轉，以及雙層儲存引擎如何分離內容與索引。

如果你尚未實際執行過 OpenViking，建議先完成[快速開始](../getting-started/quickstart.md)，再回到這裡理解結果是如何產生的。

## 系統概覽

<ArchitectureDiagram />

<details>
<summary>純文本架構圖</summary>

```text
CLI / SDK / HTTP client
          |
      HTTP Server
          |
      Service Layer
          |
   +------+------+----------------+
   |             |                |
Retrieval     Sessions       Resource / Skill import
   |             |                |
   |       Memory extraction  Parse / Semantic queues
   |             |                |
   +-------------+----------------+
                 |
             VikingFS
           /          \
      RAGFS         Vector index
```

</details>

所有客戶端（`ov` CLI、Python/TypeScript/Go SDK、Agent 外掛、Studio 與閘道器）均通過 HTTP 連線獨立執行的 `openviking-server` 程序。部署與接入細節見[自建部署指南](../operate/deployment/self-hosted.md)與 [API 概覽](../reference/api/overview.md)。

### 核心模組與 Service 層

Service 層將業務邏輯與 HTTP 傳輸解耦：

| Service / 模組 | 職責 | 關鍵能力 |
| --- | --- | --- |
| **FSService** | 檔案系統操作 | `ls`、`mkdir`、`rm`、`mv`、`tree`、`stat`、`read`、`abstract`、`overview`、`grep`、`glob` |
| **SearchService / Retrieve** | 上下文檢索 | 意圖分析（`IntentAnalyzer`）、目錄範圍全域檢索（`HierarchicalRetriever`）、可選重排（Rerank） |
| **SessionService / Memory** | 會話與記憶 | 訊息記錄、使用追蹤、會話歸檔、按 `MemoryType` Schema 提取記憶（`ExtractLoop`）並以增量補丁合併寫回（`MemoryUpdater`），由 `SessionCompressorV3` 編排 |
| **ResourceService / Parse** | 上下文提取 | 文件解析（PDF/Markdown/HTML/程式碼）、目錄樹構建（`TreeBuilder`）、非同步 L0/L1 語義生成 |
| **PackService** | 遷移與備份 | `export_ovpack`、`import_ovpack`、`backup_ovpack`、`restore_ovpack` |
| **DebugService** | 執行診斷 | 通過 `ObserverService` 檢視佇列、儲存和模型狀態 |
| **Storage（VikingFS）** | 統一儲存層 | 封裝 RAGFS 內容儲存與向量索引的虛擬 URI 檔案系統 |

## 核心資料流

### 1. 上下文匯入

```text
輸入 → Parser → TreeBuilder → ResourceProcessor → RAGFS → SemanticQueue → 向量庫
```

Parser 將原始資源解析為檔案與目錄樹（是否呼叫模型取決於所選 Parser），`TreeBuilder` 確定目標 URI，`ResourceProcessor` 將檔案寫入 RAGFS 並將語義處理任務加入佇列，`SemanticQueue` 隨後非同步自底向上生成 L0/L1 摘要並建立向量索引。

### 2. 上下文檢索

```text
查詢 → 意圖分析 → 全域檢索 → 可選重排（Rerank）→ 排序結果
```

`search` 通過意圖分析生成 0–5 條帶上下文型別的查詢（`TypedQuery`；`find` 直接執行檢索），在許可權允許的範圍內執行向量搜尋，按需對召回候選統一執行一次重排（Rerank），最終按相關性返回上下文。

### 3. 會話提交

```text
訊息 → 歸檔邊界 → 歸檔（L0/L1）→ 記憶提取 → RAGFS + 向量庫
```

提交會話時，系統按提交引數劃分歸檔邊界（預設歸檔當前全部訊息），為歷史片段生成 L0/L1 歸檔，再按記憶策略與 `MemoryType` Schema 提取記憶並寫入雙層儲存。

## 雙層儲存架構

OpenViking 將完整檔案內容與語義檢索索引分離，使檔案讀取和向量查詢可以獨立配置與擴充套件。

<StorageLayersDiagram />

| 儲存層 | 職責 | 儲存內容 |
| --- | --- | --- |
| **RAGFS**（AGFS 的 Rust 重寫實現） | 內容儲存 | L0/L1/L2 檔案（`.abstract.md`、`.overview.md`、原始檔）及多媒體資產 |
| **向量庫** | 語義與標量索引 | URI、父目錄 URI、密集/稀疏向量、後設資料及檢索文本（摘要；記憶記錄的正文存入 `abstract` 欄位，上限 50,000 位元組） |

雙層分離後，檔案 API 直接從 RAGFS 讀取完整原文，檢索介面則可直接返回索引中的摘要文本，無需逐一讀取原始檔。備份與訪問控制需同時覆蓋兩層儲存。

### VikingFS 虛擬檔案系統

VikingFS 將 `viking://` URI 對映到 RAGFS 中的多租戶物理路徑，並協調雙層變更：

```text
viking://resources/docs/auth  →  /local/{account_id}/resources/docs/auth
viking://~/memories           →  /local/{account_id}/user/{user_id}/memories
viking://~/skills             →  /local/{account_id}/user/{user_id}/skills
```

完成語義處理的目錄通常包含以下結構：

```text
viking://resources/docs/auth/
├── .abstract.md   # L0 摘要（語義處理完成前可能不存在）
├── .overview.md   # L1 概覽（僅生成 L0 時可能不存在）
└── *.md           # L2 完整正文
```

檔案系統變更會同步協調索引：`rm` 會遞迴刪除向量庫中匹配該 URI 字首的記錄，`mv` 會更新向量庫中的 `uri` 和 `parent_uri`。目錄摘要重新整理可能非同步繼續執行，異常中斷時可能出現短暫不一致（詳見[檔案系統 API](../reference/api/filesystem.md)與[可靠性與恢復](reliability.md)）。

### 內容儲存後端（RAGFS / AGFS）

RAGFS 提供 POSIX 風格介面並支援多種底層儲存：

- `localfs`：本地檔案系統（`path`）
- `s3fs`：S3 相容物件儲存（`bucket`、`endpoint`）
- `memory`：記憶體儲存（測試用）

預設採用單後端模式。配置 `storage.agfs.backups` 後進入**主備多寫模式**：頂層 `storage.agfs.backend` 仍是唯一直接讀取來源並獨佔分割槽 V2 後設資料，`storage.agfs.backups.items[]` 在後臺非同步備份寫入，客戶端介面保持不變。詳見[儲存與快取](../operate/storage/storage-and-cache.md)。

### 向量庫後端與本地記錄格式

支援的向量後端包括 `local`（本地持久化）、`http`（遠端服務）、`volcengine`（支援中國大陸服務的火山引擎 VikingDB 與全球服務的 BytePlus VikingDB；連線 BytePlus 時需將 `console_host` 與 `data_host` 設定為 BytePlus 主機名）與 PostgreSQL `pgvector`（見[向量後端](../operate/storage/vector-backends.md)）。每條上下文記錄包含 `id`、`uri`、`parent_uri`、`context_type`、`is_leaf`、`vector`、`sparse_vector`、`abstract`、`name`、`description`、`created_at` 與 `active_count`。

**本地記錄格式相容性**：本地向量後端會將非向量欄位打包為 JSON。當前寫入的記錄和 Delta 日誌改用帶 32 位長度字首的 `text` 欄位儲存該 JSON，解除了原有 65,535 位元組上限，不再截斷內容。歷史未分版本記錄仍可直接讀取，並在後續更新時按需升級，無需全庫重寫或重新計算向量（Embedding）。但該格式僅為**單向相容**：舊版 OpenViking 無法讀取新版記錄，如需降級，必須恢復首次寫入新格式之前的備份。

## 設計原則與邊界

- **儲存層職責單一**：儲存層只負責 RAGFS 讀寫與基礎向量/標量過濾，意圖分析與重排（Rerank）均位於檢索層。
- **漸進式載入**：藉助 L0/L1/L2 分層，Agent 可先篩選目錄再按需載入 L2 原文。
- **非同步一致性邊界**：摘要生成與主備備份寫入均為非同步流程，在判斷新匯入內容已完全可檢索前應檢查任務完成狀態。

## 概念閱讀地圖

| 主題 | 核心內容 |
| --- | --- |
| [上下文模型](context-model.md) | 五類上下文形態（資源、記憶、技能、規則、即時上下文）與 L0/L1/L2 分層載入 |
| [Viking URI](viking-uri.md) | URI 定址規範、空間劃分（`resources`、`user`、`agent` 及內部作用域）與解析規則 |
| [上下文提取](extraction.md) | 覆蓋資源、會話記憶、技能、FS 寫入與編譯的統一提取和非同步語義流水線 |
| [檢索機制](retrieval.md) | `find` 與 `search` 區別、意圖分析、全域向量檢索與重排 |
| [可靠性與恢復](reliability.md) | 路徑鎖、崩潰恢復、佇列狀態與任務完成語義 |
| [多租戶與訪問控制](multi-tenant-and-access.md) | 帳號（Account）、使用者（User）、Peer 隔離模型與層次化資源 ACL |
| [安全與隱私](security-and-privacy.md) | 基於信封加密的靜態資料加密、金鑰層次與隱私自動脫敏/還原 |
| [監控與觀測](../operate/observability/monitoring.md) | Prometheus `/metrics`、遙測與佇列/儲存觀測 |
| [規則（Beta）](../features/rules.md) 與 [VikingBot](../agents/vikingbot.md) | 編譯式強約束規則與內建多渠道 Agent |
