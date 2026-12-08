# PostgreSQL + pgvector

設定 `storage.vectordb.backend="pgvector"` 後，collection 後設資料、dense 向量、
標量欄位和 sparse 倒排記錄儲存在 PostgreSQL 中。OpenViking 通過有連線數上限的
psycopg2 連線池訪問資料庫，向量檢索在 PostgreSQL 程序內執行。
Embedding 仍由配置的模型提供方生成。

## 安裝與配置

安裝客戶端可選依賴：

```bash
pip install 'openviking[pgvector]'
```

在 PostgreSQL 服務端安裝 **0.8.0 或更新版本**的 pgvector，然後在 OpenViking
使用的資料庫內啟用擴充套件：

```sql
CREATE EXTENSION IF NOT EXISTS vector;
SELECT extversion FROM pg_extension WHERE extname = 'vector';
```

擴充套件需安裝在 `public` schema。連線帳號需要訪問該 schema、建立 collection
表和索引、讀寫資料的許可權。併發初始化通過 PostgreSQL advisory lock 序列化。
後設資料使用 `_ov_collection_meta` 和 `_ov_index_<collection>` 表。
獨立部署應使用不同資料庫或 collection 名稱，不能複用 openGauss collection 的名稱。

在服務端環境變數中設定 DSN；可按 PostgreSQL DSN 規範配置 `sslmode`、
`sslrootcert` 等連線引數：

```bash
export OV_POSTGRES_DSN='host=127.0.0.1 port=5432 dbname=openviking user=ov password=CHANGE_ME'
```

將下面片段合併到現有配置，向量維度需與 embedding 模型輸出一致：

```json
{
  "storage": {
    "vectordb": {
      "backend": "pgvector",
      "name": "context",
      "dimension": 4096,
      "distance_metric": "cosine",
      "pgvector": {
        "dsn_env": "OV_POSTGRES_DSN",
        "index_type": "flat",
        "connection_pool_min_size": 1,
        "connection_pool_max_size": 10
      }
    }
  }
}
```

這是 Cluster 級後端配置；Account 獨立 `vectordb` 配置目前僅接受
`http`。

## 檢索和索引引數

| `pgvector` 引數 | 預設值 | 說明 |
| --- | --- | --- |
| `dsn_env` | `OV_POSTGRES_DSN` | 儲存連線 DSN 的環境變數名稱 |
| `index_type` | `flat` | 精確 dense 檢索，或原生 `hnsw` ANN |
| `connection_pool_min_size` | `1` | 每個 adapter 的最小連線數 |
| `connection_pool_max_size` | `10` | 每個 adapter 的最大連線數，不能小於最小值 |
| `connection_pool_write_size` | `0` | 從最大總連線數中預留給寫池的連線數；`0` 保持共享池 |
| `m` | `16` | HNSW 每層連線數，範圍 2–100 |
| `ef_construction` | `64` | HNSW 構建候選列表，範圍 4–1000，至少是 `m` 的兩倍 |
| `ef_search` | `100` | HNSW 檢索候選列表，範圍 1–1000 |
| `candidate_limit` | `1000` | sparse/hybrid 或時間衰減排序中每路候選預算，範圍 1–10000 |

併發檢索耗盡連線池時，可通過以下配置預留寫入容量：

```json
{
  "connection_pool_min_size": 2,
  "connection_pool_max_size": 10,
  "connection_pool_write_size": 2
}
```

每個 adapter 使用相同 DSN 建立最多 8 個連線的讀池和最多 2 個連線的寫池。
檢索、fetch 和聚合走讀池；資料寫入、建表和後設資料初始化走寫池。巢狀呼叫
繼續使用當前事務的連線，commit 和 rollback 也保持在同一連線上。兩個池
都保留現有的 10 秒連線容量等待超時。

寫池預留數必須小於最大總連線數。最小連線數是合計預算，按比例分配且
每池至少一個，因此分池時配置的最小值為 1 會實際變為 2。兩個池不能
相互借用空閒容量，多 adapter、多程序的連線預算分別計算。分池隔離的是
連線等待；PostgreSQL CPU、I/O、資料庫鎖和 collection 鎖仍然共享，因此
不能消除所有讀寫競爭，也不會直接加速過濾 SQL。已有配置預設繼續使用
共享池，無需遷移；修改連線池配置後需重建 adapter，通常通過重啟服務生效。

Dense 使用全精度 `vector` 型別，支援 1–16000 維；該型別的原生 HNSW
最多支援 **2000 維**。4096 維模型需使用 `index_type="flat"`，不會自動截斷
或量化 embedding。當前未實現 `halfvec`、二進位制量化和 IVFFlat。

不超過 2000 維的模型可選擇：

```json
{
  "dsn_env": "OV_POSTGRES_DSN",
  "index_type": "hnsw",
  "m": 16,
  "ef_construction": 64,
  "ef_search": 100
}
```

`distance_metric` 支援 `cosine`、`l2`、`ip`、`l1`，結果遵循 OpenViking
分數越高排名越靠前的約定。標量、租戶、ACL 和 URI 範圍過濾轉換為引數化 SQL。
HNSW 開啟 strict iterative scanning 來改善帶過濾的召回，但不保證 ANN
召回率或過濾後 TopK 數量；需用真實過濾條件驗證召回率和 p99。
pgvector HNSW 的 cosine 索引不包含零向量。

Cosine 檢索同樣從 flat 結果以及 hybrid/時間衰減的 dense 候選中排除零向量。
原生 dense 查詢在距離排序和分頁之後排除 NaN：PostgreSQL 將 NaN 排在所有
有限距離之後，因此零向量不會擠掉有效結果或改變有效分頁。hybrid 的 sparse
分支在候選預算擷取之前排除零向量，並通過 CASE 保證標量過濾通過後才計算範數。
僅 sparse 查詢仍允許這些記錄參與檢索。普通 dense 查詢只將查詢向量轉為字串
一次，供兩個 SQL 引數複用。

即使表中額外存在 ANN 索引，flat 檢索仍保持精確。重新連線時會校驗配置與
持久化後設資料中的維度、距離和索引型別，ANN 索引缺失或無效會明確報錯。
修改 `ef_search` 在重新連線後生效，不需要重建索引；修改索引型別或構建引數
需要安排索引/collection 重建。

Sparse term 以 JSONB 和倒排表儲存。Sparse-only 只召回有正向 term overlap
的記錄；hybrid 合併有限 dense/sparse 候選，在候選並集中補齊分數後排序，
不保證全域融合 TopK。`sparse_weight` 與 embedding 配置仍沿用既有語義。

## 目錄過濾調優

### 選擇檢索實現

`pgvector.search_implementation` 只接受 `native`（預設）和 `enhanced`：

- `native` 使用社群原生 pgvector SQL，由 PostgreSQL 選擇執行計劃。
- `enhanced` 使用位元組增強檢索，當前通過 `ov_filtered_knn` envelope-v1 API 實現。
  初始化時校驗擴充歸屬、函式簽名、PG 版本和許可權；能力缺失或 dense 索引不支援時
  明確報錯，不自動回退。執行時錯誤、許可權錯誤和預算不足直接傳播。

選擇與過濾條件無關：無過濾、帳號、ACL 和路徑過濾查詢均使用所選實現。
正常帳號繫結搜尋仍新增 `account_id`，兩種實現都保留這些條件、MVCC 和 RLS。
此配置選擇查詢實現，不更換資料庫擴充二進位制，也不選擇或建立索引；
安裝位元組擴充的資料庫也可以使用 `native`。

舊配置 `filtered_knn` 和 `unfiltered_use_native` 已移除，傳入會觸發配置校驗錯誤。
遷移時明確選擇 `search_implementation`；`filtered_knn_options` 保留為增強入口的引數，
僅在 `enhanced` 下使用。其 `mode="exact"` 選擇增強演算法，不改變檢索實現。

能力探測只在 adapter 初始化的 `_connect()` 中執行，結果會快取並複製到 Collection。
`native` 不探測增強能力。資料庫升級為位元組擴充或修改檢索實現後，
需要重新建立 adapter 及其 Collection，通常通過重啟或滾動重啟服務完成。
連線池補建或替換連線、重新載入 Collection 不會重新整理實現選擇和能力探測結果。

增強 cosine HNSW 的 stored marker 最佳化使用 generated `_ov_vector_nonzero` 列，以及支援表示式校驗
的 bd-pgvector 二進位制（MR !8）。載入、檢查、查詢或刪除存量集合均不會建列。
先升級擴充套件，再在維護視窗顯式呼叫索引建立入口遷移：

```python
collection = adapter.get_collection()
collection.create_index("default", collection.get_index_meta_data("default"))
```

若配置的索引名不是 `"default"`，請使用實際名稱。此操作複用相容的物理 HNSW 索引；
新建集合也會建立該列。在業務表或索引 DDL 前，臨時空表上的 cosine HNSW 探針確認
擴充套件會拒絕錯誤的 stored 表示式；僅檢查 envelope version 1 無法區分舊二進位制。
探針需要資料庫 `TEMP` 許可權，並會完整回滾。遷移需要表所有權、schema `USAGE`
和擴充套件函式 `EXECUTE` 許可權。新增 stored 列會回填存量資料、重寫表並阻塞寫入，
併發建列由集合鎖序列化。重複操作會校驗已有列，不再重寫。
普通擴充套件對尚未遷移的集合保留原有的逐次 norm 計算；遷移後才複用 stored 值。

目前新能力支援 PostgreSQL 17、最多 2000 維的全精度 HNSW 向量。
Dense、hybrid 和 time-decay 共用候選 hook，sparse-only 沿用倒排路徑。
候選和欄位在同一條 SQL 中讀取，單次 DEBUG 日誌包含 route、stop_reason 和預算統計，
空結果也保留這些資訊。

原生路徑中的 HNSW 掃描使用 `ef_search`（1–1000），不使用增強入口的 search width、
訪問預算或 recover。增強路徑對於 adapter 收到的 `None` 或 `{}` 同樣呼叫增強入口。

```json
{
  "index_type": "hnsw",
  "search_implementation": "enhanced",
  "filtered_knn_options": {
    "mode": "adaptive",
    "exact_threshold": 1000,
    "search_width": 100,
    "max_graph_visits": 20000,
    "max_heap_fetches": 200000,
    "eligible_memory_limit": 67108864,
    "recover": false
  }
}
```

64 位擴充的 `eligible_memory_limit` 範圍為 1 MiB–4 GiB，單位為位元組，
4 GiB 對應 `4294967296`，預設仍為 64 MiB。它是單請求按需分配的累計記憶體
檢查預算，檢查間可能短暫超額；SPI executor 和最終 JSON 的記憶體未完全計入。
32 位擴充仍限制為最高 1 GiB。

引數經過嚴格校驗。`mode="exact"` 強制精確候選檢索；
`exact_threshold=0` 對非空資格集合選擇 ANN。
Search width 至少等於候選預算。ANN 可能返回部分合格結果，並記錄停止原因。
當前資格構建仍掃描完整過濾集合；生產啟用前需驗證召回率、掃描成本和 p99。

增強路徑的純 dense 分頁使用 `candidate_k = limit + offset`，實際
`search_width = max(配置值, candidate_k)`。配置的 `search_width` 是起始寬度，
不是請求硬上限；候選預算和實際寬度的硬上限均為 `100000`。
超過上限時 adapter 在執行查詢前丟擲 `ValueError`，不會截斷分頁或回退原生 SQL；
`mode="exact"` 也受此限制。直接呼叫擴充時，超限 `candidate_k` 返回 SQLSTATE
`22023`，訊息為 `ov_filtered_knn: candidate_k must be between 1 and 100000`。
這些擴充預算限制不適用於原生 SQL 路徑，`limit=0` 仍返回空結果。
合法預算內，ANN 候選不足可能導致分頁少於 `limit` 條，甚至為空；
停止原因僅記錄在 DEBUG 診斷中，不作為 `SearchResult` 的額外欄位返回。

測試恢復機制時，設定 `search_implementation="enhanced"`，確保查詢進入增強遍歷。
以下配置固定 width=2000、開啟恢復並限制總圖訪問次數；可分別測試
`max_graph_visits=100000`、`200000`、`400000`，對比 Recall@10 和延遲。
恢復取消啟發式停止，但仍受總訪問次數、heap 和記憶體預算限制；訪問上限不保證召回率。

```json
{
  "index_type": "hnsw",
  "search_implementation": "enhanced",
  "filtered_knn_options": {
    "search_width": 2000,
    "exact_threshold": 10000,
    "max_graph_visits": 200000,
    "max_heap_fetches": 2000000,
    "eligible_memory_limit": 4294967296,
    "recover": true
  }
}
```

大規模 collection 的歸一化 URI 範圍過濾可評估租戶與路徑的 B-tree
複合表示式索引。索引 SQL、level/depth 語義、百萬行實測和部署邊界見
[pgvector 目錄過濾索引最佳化](26-pgvector-directory-filtering.md)。
該索引目前需要手工評估和部署，後端不會自動建立。

## 資料與部署邊界

批次 upsert 和 sparse 倒排更新在同一事務中完成，失敗時整批迴滾。
資料與索引後設資料在服務重啟後保留。配置 PostgreSQL 複製、備份和 PITR 後，
這些資料庫記錄可獲得相應的保護。

當前不支援 TTL 寫入和原生 BM25/full-text 檢索。`content` 欄位儲存在
PostgreSQL 中（服務寫入鏈路仍沿用現有的 1 MB content payload 限制），
grep 沿用檔案系統回退。初始化會執行 collection DDL；
當前不提供自動 schema 遷移或損壞索引自動修復。

修改 backend 配置不會匯入原有 local 向量。需要建立新 collection 並重新索引
資源，或單獨執行經過核驗的遷移；在完成核驗前保留舊向量庫。

資原始檔、佇列、Account/Task 儲存和 PathLock 各自獨立配置。僅共享 pgvector
不能讓本地 workspace 安全地供多個 OpenViking 程序使用。
共享儲存和協調配置請參考[部署指南](03-deployment.md)；
PostgreSQL PathLock 是獨立功能。

## 整合測試

測試使用隨機 collection 名稱，完成後刪除測試資料。請使用啟用了 pgvector 的
測試資料庫：

```bash
export OV_PGVECTOR_TEST_DSN='host=127.0.0.1 port=5432 dbname=ov_test user=ov'
pytest tests/storage/test_pgvector_adapter.py
```
