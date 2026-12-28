---
description: 配置 OpenViking 向量後端，優先推薦火山引擎 / BytePlus VikingDB，並提供 PostgreSQL pgvector 與 NVIDIA cuVS 示例。
---

# 向量後端

OpenViking 預設使用本地嵌入式向量庫（`storage.vectordb.backend: "local"`）。需要多副本共享、BM25/混合檢索、GPU 加速或雲託管向量庫時，按場景切換以下後端（切換不自動遷移舊向量，須重建索引或用 [OVPack](backup-and-restore.md) 遷移）：

| 後端 | `backend` | 多副本共享 | 特性支援 |
| --- | --- | --- | --- |
| **VikingDB（火山引擎 / BytePlus）** | `volcengine` / `vikingdb` | 是（叢集級/帳號級） | 稠密 + 稀疏混合檢索、BM25 關鍵詞檢索、Item 聚合、遠端 `path_glob` |
| **PostgreSQL + pgvector** | `pgvector` | 是（叢集級） | 複用既有 PostgreSQL、事務級批次寫入（不含原生 BM25） |
| **Elasticsearch 8.x** | `elasticsearch` | 是（叢集級） | 複用現有 Elasticsearch、稠密檢索、BM25 關鍵詞檢索、混合檢索 |
| **NVIDIA cuVS** | `cuvs`（或 `local` + `auto_enable`） | 否（本地儲存 + GPU） | 單機 GPU 加速稠密檢索 |
| **Local（預設）** | `local` | 否（獨佔 workspace 鎖） | 單機開發與輕量自建 |
| **遠端 HTTP** | `http` | 是（叢集級/帳號級） | 獨立遠端向量服務 |

## VikingDB（火山引擎 / BytePlus）

VikingDB 是生產多副本與全功能檢索（**BM25 關鍵詞檢索**、**Hybrid 稠密+稀疏混合檢索**、**Item 聚合檢索**及帳號級獨立向量庫）的首選遠端後端。

### 火山引擎 VikingDB（中國大陸）

使用 `backend: "volcengine"` 並填寫地域與 AK/SK（完整雲上示例見 [`examples/cloud/GUIDE.md`](https://github.com/volcengine/OpenViking/blob/main/examples/cloud/GUIDE.md)）：

```json
{
  "storage": {
    "workspace": "./data",
    "vectordb": {
      "backend": "volcengine",
      "name": "openviking_context",
      "index_name": "context_index",
      "project": "default",
      "distance_metric": "cosine",
      "sparse_weight": 0.3,
      "volcengine": {
        "region": "cn-beijing",
        "ak": "<your-volcengine-ak>",
        "sk": "<your-volcengine-sk>"
      }
    }
  }
}
```

- **混合檢索與 ACL 預建欄位**：開啟混合檢索時配置 `embedding` 的 `volcengine`/`vikingdb` `sparse` 或 `hybrid` 通道並將 `sparse_weight > 0`；遠端預建集合須包含 ACL 標量欄位（`acl_mode` 字串，以及帶標量索引的 `list<string>` `acl_direct_grants`、`acl_inherited_grants`，預設 `["none"]`）。
- **臨時 STS 憑據**：僅在使用臨時金鑰時補充 `session_token`（OpenViking 不自動重新整理 STS，過期須同步輪換 AK/SK/Token）。

### BytePlus VikingDB（全球 / 亞太柔佛）

連線 BytePlus（如 `ap-southeast-1`）沿用 `backend: "volcengine"`，額外**同時**配置不含協議與路徑的 `console_host` 與 `data_host`（省略任一欄位會回退至火山引擎端點）：

| 用途 | 主機名（`ap-southeast-1`） |
| --- | --- |
| 管理面（`volcengine.console_host`） | `vikingdb.ap-southeast-1.byteplusapi.com` |
| 資料面（`volcengine.data_host`）與 `embedding.dense.host` | `api-vikingdb.vikingdb.ap-southeast-1.bytepluses.com` |

## 其他向量後端示例

### PostgreSQL + pgvector

安裝 `pip install 'openviking[pgvector]'` 並在 PostgreSQL `public` schema 啟用 **pgvector 0.8.0+**（`CREATE EXTENSION IF NOT EXISTS vector;`），僅支援叢集級配置（不支援原生 BM25 與 TTL）：

```json
{
  "storage": {
    "vectordb": {
      "backend": "pgvector",
      "name": "context",
      "dimension": 1024,
      "distance_metric": "cosine",
      "pgvector": {
        "host": "${OV_PG_HOST}",
        "port": 5432,
        "user": "${OV_PG_USER}",
        "password": "${OV_PG_PASSWORD}",
        "db_name": "openviking",
        "sslmode": "require",
        "index_type": "hnsw",
        "connection_pool_max_size": 64,
        "async_read_pool_size": 64,
        "connection_pool_write_size": 2
      }
    }
  }
}
```

- `connection_pool_max_size` 限制**通用非同步池**的連線總數，`async_read_pool_size` 獨立限制**非同步只讀連線**（稠密查詢、頂層 `get`、以及 `fetch`、scalar/random/aggregate 等無需事務的讀），兩者預設均為 **64**。`connection_pool_write_size` 只從通用池上限中預留寫連線。沒有合併上限；兩個預設 adapter 最多合計使用 256 條資料庫連線。
- 例如，`max_connections=100` 且有兩個 adapter 時，每個 adapter 將**兩個上限都設為 20**，可給其他客戶端及資料庫保留連接合計留下 20 個名額。從將 `connection_pool_max_size` 作為總上限的配置升級時，請顯式設定兩個上限，以維持原有連線預算。
- pgvector 與 openGauss 未顯式配置 `connection_pool_min_size` 時，使用 `min(32, connection_pool_max_size)`，存量較小上限配置仍然有效；顯式最小值超過上限仍會報錯。
- pgvector 使用統一 SQL runtime 事件迴圈；非同步只讀池按需建立 `autocommit=True` 連線，供稠密查詢和無事務只讀操作共享。顯式設定 `async_read_pool_size: 0` 表示使用預設值 64。最小連線數僅對通用池生效。pgvector 的資料庫操作全部使用 psycopg 3 非同步池。
- 非同步稠密查詢在首次載入集合時讀取並校驗一次集合後設資料、表身份（OID）和索引後設資料，之後複用快取的 SQL 建構子；正常熱查詢只發送一條取 TopK 的 `SELECT`（`BEGIN`、`SET LOCAL`、`COMMIT` 仍按搜尋需要保留）。`output_fields` 顯式請求的列直接進入搜尋 SQL；實際表缺少 `content` 時返回資料庫缺列錯誤，不再用 `NULL` 佔位。搜尋 SQL 耗時與連線池等待分別記錄，超過 **500 ms** 記錄慢查詢並按集合限頻觸發索引診斷；只有確認 HNSW 索引缺失或無效時才告警，不會僅憑耗時推斷。原生稠密查詢在物理 HNSW 索引缺失時可能退化為順序掃描；`search_implementation: "enhanced"`（`bd-pgvector`）會把物理 HNSW 索引傳給 `ov_filtered_knn(...::regclass)`，索引缺失時直接丟擲 PostgreSQL `UndefinedTable` 錯誤，不會回退順序掃描。本例項成功刪除集合後，下一次查詢丟擲 `CollectionNotFoundError`（`limit: 0` 也遵循此規則）；其他副本刪除並同名重建後，已快取的例項不會主動發現新表或新配置。
- `index_type`：`hnsw` 僅支援 ≤ **2000 維**（4096 維模型須用 `flat`）；也可用 `dsn_env` 替代分欄位連線；`search_implementation: "enhanced"` 支援 `bd-pgvector`（PG 17 且 ≤ 2000 維 HNSW）。大表窄目錄查詢建議對 `(account_id, rtrim(btrim(uri), '/') text_pattern_ops)` 建複合索引。

### Elasticsearch

安裝 `pip install 'openviking[elasticsearch]'`，並將 `hosts` 指向 Elasticsearch 8.x 叢集：

```json
{
  "storage": {
    "vectordb": {
      "backend": "elasticsearch",
      "name": "context",
      "elasticsearch": {
        "hosts": ["https://es.example.com:9200"],
        "api_key": "${OV_ES_API_KEY}",
        "index_content": true
      }
    }
  }
}
```

- `index_content`（預設 `true`）會儲存每個檔案至多 1M 字元的文字，供 BM25 關鍵詞檢索使用，並使 `search` 預設採用[混合檢索](../../features/keyword-and-pattern-search.md#混合檢索)，索引體積會隨之增加。
- `content_analyzer`（預設 `"standard"`）：`standard` 會把中日韓文字拆成單一字元，容易產生雜訊；`"cjk"` 改以兩字詞建立索引，此時單字查詢只會匹配獨立出現的該字。分析器在建立索引時固定，對既有索引設定不同的值會報錯，請改用新的集合名稱並重建索引。
- `bm25_k1`（預設 `1.2`，`> 0`）與 `bm25_b`（預設 `0.75`，`[0, 1]`）用於調整 BM25，在建立索引時套用。既有索引的值不同時只會記錄警告；若要套用，請關閉索引、更新 `index.similarity.default` 後重新開啟，關閉期間搜尋會失敗。
- **安全**：檔案加密不涵蓋儲存在 Elasticsearch 中的文字。設定 `index_content: false` 可停止寫入檔案文字，但會停用關鍵詞檢索；已索引的文字會保留到對應記錄被刪除為止。
- **升級**：索引 mapping 不變，但舊版本寫入的記錄沒有文字。請對各內容根目錄執行 `ov reindex <uri> --mode vectors_only`，此操作會重新呼叫 embedding 模型。帳號內所有記錄都沒有文字時，關鍵詞檢索會返回 `FAILED_PRECONDITION`；之後只會涵蓋已重建索引的記錄。

### NVIDIA cuVS（單機 GPU 稠密檢索）

安裝 `cuvs-cu12` 與 `cupy-cuda12x[ctk]`（CUDA 13 用 `cu13`，Linux + NVIDIA GPU + Python 3.11+）。設為 `backend: "local"` 並開啟 `cuvs.auto_enable: true` 時視訊記憶體充足自動走 GPU、不足自動回退 CPU（顯式 `backend: "cuvs"` 不可用時直接報錯；GPU 索引不持久化，冒煙驗證 `python examples/cuvs_smoke.py`）：

```json
{
  "storage": {
    "vectordb": {
      "backend": "local",
      "cuvs": {
        "auto_enable": true,
        "algorithm": "brute_force",
        "auto_memory_reserve_mb": 1024,
        "auto_background_rebuild": true
      }
    }
  }
}
```

## 相關文件

- [儲存、快取與佇列](storage-and-cache.md) · [自建服務部署](../deployment/self-hosted.md) · [服務端配置參考](../../reference/config/server.md)
