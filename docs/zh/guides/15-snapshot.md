# 版本管理指南

快照將指定範圍內的檔案樹儲存為不可變版本。使用 `commit` 儲存、`log` 檢視歷史、`show` 讀取舊版檔案、`restore` 恢復已儲存的內容。快照不儲存未提交的改動或提交時被排除的檔案，ACL 和向量索引也不儲存歷史版本。恢復會比較來源快照與 HEAD，因此受影響路徑上的未提交改動可能被覆蓋。

多版本管理由內嵌在 Rust RAGFS 層的 [gitoxide](https://github.com/Byron/gitoxide) 驅動，以 `account_id` 為粒度維護一個邏輯 Git 倉庫（每個帳號一個倉庫），對呼叫方完全透明——你無需手動執行任何 `git` 命令。

> 關於各命令引數和響應結構的完整 API 參考，見 [多版本管理 API](../api/11-snapshot.md)。

## 何時需要 commit

Snapshot 儲存檔案樹的版本，不會回滾當前 ACL，也不儲存向量索引的歷史。`restore` 寫回檔案後按需非同步重建索引；它會修改工作區，執行前先用 `dry_run` 檢查計劃。

`client.snapshot.commit()` 與會話的 `session.commit()` 職責不同：前者儲存檔案版本，後者歸檔對話並處理記憶。部分記憶流程會在更新 experience 後呼叫 snapshot，這不等於所有寫入都自動快照。

## 提交範圍與併發

USER / ADMIN 必須給 `commit` 和 `log` 傳入 `paths`，給 `restore` 傳入 `project_dir`，給 `show` 傳入檔案 `path`。只有本地 ROOT 可以省略這些範圍引數。對自己有讀許可權的專案目錄提交，可以避免把無關資源納入同一次快照。

| `commit(paths=...)` 輸入 | 含義 |
| --- | --- |
| 現存檔案 URI | 處理該檔案 |
| 現存目錄 URI | 遞迴處理當前檔案，並記錄此前快照中該子樹內檔案的刪除 |
| 缺失 URI | 記錄此前快照中該路徑及其子樹的刪除；此前也不存在則無改動 |
| `[]` | 顯式空範圍，不產生改動 |
| `None` / 省略 | 整棵帳號樹，僅限 ROOT |

區域性提交沿用分支上一次快照作為基礎，範圍外檔案保留原快照版本。刪除後仍要提交被刪除 URI 或覆蓋它的父目錄；從 `paths` 中去掉該 URI 會漏記刪除。路徑末尾 `/` 不是檔案/目錄型別宣告，當前介面沒有逐目標的顯式型別引數。

非 ROOT 的顯式路徑提交先按當前狀態選鎖，再檢查範圍許可權並生成快照：

| 目標狀態 | Filesystem PathLock | 邏輯路徑 PathLock（Redis / SQLite / PostgreSQL / memory） |
| --- | --- | --- |
| 現有檔案 | Exact | Exact |
| 現有目錄 | Tree | Tree |
| 缺失路徑 | 跳過該目標的鎖 | Tree |

Filesystem 對缺失目標跳過鎖，避免鎖檔案建立目標目錄或缺失的父目錄鏈；該目標仍參與快照刪除處理。此時併發重建同一路徑可能被漏記或讀到尚未寫完的內容，後續提交才能記錄最終狀態。ROOT 不經過這段顯式路徑加鎖流程。

快照通過 native binding 查詢實際執行的 Provider 的 handle mode。
邏輯路徑 Provider 會為缺失目標申請 Tree 鎖，無需建立業務目錄；
memory 僅協調同一個客戶端內的操作。租約有效期間，共享同一鎖狀態的參與者
無法取得與它衝突的鎖。初始狀態檢查與取得鎖之間，路徑仍可能變化。
共享資料庫協調配置見 [PostgreSQL PathLock 配置](../configuration/01-server.md#postgresql-pathlock)。

快照不能視為任意併發 I/O 的全域原子檢視。需要確定的業務檢查點時，應先結束該範圍內的寫入，再提交；鎖只協調參與 [PathLock 協議](../concepts/09-transaction.md) 的操作。

## 前置條件

- 已有可用的 `ov.conf`。
- 已確認資源的讀寫正常（多版本管理建立在檔案系統資源之上）。
- 如果選擇 S3 後端存放 Git 物件，已準備好 bucket、region、endpoint 和訪問憑據。

## 啟用多版本管理

多版本管理預設**開啟**（`git.enabled` 預設為 `true`）。Git 物件的儲存後端可以選擇 `local`（本地檔案系統）或 `s3`（S3 相容物件儲存）；當不顯式設定 `git.backend` 時，會**自動繼承 `storage.agfs.backend`**（`storage.agfs.backend` 為 `memory` 時對映為 `local`）。如需關閉多版本管理，把 `git.enabled` 設為 `false` 即可。

### 本地後端（推薦用於單機部署）

```json
{
  "storage": {
    "workspace": "./data"
  },
  "git": {
    "enabled": true,
    "backend": "local",
    "default_branch": "main",
    "author_name": "viking-bot",
    "author_email": "bot@viking.local",
    "local": {
      "base_dir": ""
    },
    "snapshot": {
      "log": {
        "provider": "sqlite",
        "sqlite": {
          "path": "/data/openviking/_system/snapshot/log/snapshot_log.db"
        }
      }
    }
  }
}
```

配置說明：

| 欄位 | 預設值 | 說明 |
|------|--------|------|
| `git.enabled` | `true` | 是否啟用多版本管理。設為 `false` 可關閉快照功能 |
| `git.backend` | 繼承 `storage.agfs.backend` | Git 物件後端：`local` 或 `s3`。不顯式設定時繼承 `storage.agfs.backend`（`memory` 對映為 `local`） |
| `git.default_branch` | `main` | 未顯式指定時使用的預設分支名 |
| `git.author_name` | `viking-bot` | 呼叫方未傳 `author_name` 時使用的預設提交者名字 |
| `git.author_email` | `bot@viking.local` | 預設提交者郵箱 |
| `git.local.base_dir` | `""` | Git 物件/引用的存放目錄。**留空時預設使用 `{storage.workspace}/.ovgit`** |
| `git.snapshot.gc.enabled` | `true` | 刪除快照後在後臺回收物件。使用 S3 時，儲存桶須從未啟用版本控制。只有 `GetBucketVersioning` 確認版本控制從未啟用時才會物理回收。查詢失敗時可檢視告警日誌，恢復訪問後重啟例項以重新探測。 |
| `git.snapshot.gc.grace_seconds` | `3600` | 物理回收的寬限期（秒），最小值為 600。 |
| `git.snapshot.gc.scheduler` | `local` | 同一帳號的兩輪掃描間隔至少一小時，從前一輪結束計時。`local` 在例項內合併刪除；多例項共享物件庫時可選 `expiry`，各例項須使用一致的 GC 寬限期、同步的系統時鐘，以及相同的 expiry 名稱空間和共享快取，並執行 publisher 和 queue worker。 |
| `git.snapshot.log.provider` | `sqlite` | `snapshot/log?paths=...` 的路徑歷史索引 provider：`sqlite`、`mysql`、`postgres` 或 `none` |
| `git.snapshot.log.sqlite.path` | `{storage.workspace}/_system/snapshot/log/snapshot_log.db` | 可選 SQLite 資料庫絕對路徑。留空時每個 workspace 使用自己的索引庫 |

上述工作區預設路徑由 OpenViking 服務端解析。直接使用 RAGFS binding 配置時沒有工作區預設值：若省略 SQLite 路徑，快照功能仍可使用，路徑歷史會回退為掃描 Git 提交。這類呼叫方可設定明確的 SQLite 絕對路徑來啟用索引。

多例項部署應在所有 expiry publisher 和 queue worker 升級後，再啟用 `git.snapshot.gc.scheduler = "expiry"`。舊 publisher 會清理無法識別的任務型別。

寫入節點複用超過 300 秒的舊物件時會重新整理其修改時間，使配置滾動更新期間採用最短寬限期的其他節點也能安全回收。已開啟版本控制的 S3 儲存桶在重新整理舊物件時可能產生新版本，即使本節點已停用物理回收。

> 通常把 `git.local.base_dir` 留空即可，讓快照資料自動落在工作區下的 `.ovgit` 目錄，便於和資源資料一起備份與遷移。

### S3 後端（推薦用於分散式/雲端部署）

把 Git 物件與引用存到 S3 相容物件儲存（如火山引擎 TOS、MinIO、AWS S3）。當 `backend` 為 `s3` 時，**必須**提供 `git.s3` 段，且 `bucket`、`region` 不能為空。

> 提示：`git.s3` 的 `bucket`、`region`、`endpoint`、`access_key`、`secret_key` 在未顯式設定時會**自動繼承 `storage.agfs.s3`** 的對應欄位。因此當 `storage.agfs` 已經配置為 s3 後端時，通常無需重複填寫 `git.s3`——只要不顯式設定 `git.backend`，多版本管理會直接複用 `storage.agfs` 的 bucket 與訪問憑據。

```json
{
  "storage": {
    "workspace": "./data"
  },
  "git": {
    "enabled": true,
    "backend": "s3",
    "default_branch": "main",
    "author_name": "viking-bot",
    "author_email": "bot@viking.local",
    "s3": {
      "bucket": "your-tos-bucket",
      "region": "cn-beijing",
      "endpoint": "https://tos-s3-cn-beijing.volces.com",
      "access_key": "<your-volcengine-ak>",
      "secret_key": "<your-volcengine-sk>",
      "prefix": ".ovgit",
      "use_path_style": false,
      "cas_mode": "native"
    },
    "snapshot": {
      "log": {
        "provider": "mysql",
        "mysql": {
          "dsn_env": "OPENVIKING_SNAPSHOT_LOG_DSN",
          "max_connections": 16,
          "connect_timeout_ms": 3000
        }
      }
    }
  }
}
```

配置說明：

| 欄位 | 預設值 | 說明 |
|------|--------|------|
| `git.s3.bucket` | 繼承 `storage.agfs.s3.bucket` | 存放 Git 物件/引用的 bucket，必填（可由 `storage.agfs.s3` 繼承） |
| `git.s3.region` | 繼承 `storage.agfs.s3.region`，否則 `us-east-1` | bucket 所在區域，必填 |
| `git.s3.prefix` | `.ovgit` | 鍵字首，所有資料存放在 `{prefix}/{account}/...` 下 |
| `git.s3.endpoint` | 繼承 `storage.agfs.s3.endpoint`，否則 `""` | 自定義 S3 端點（MinIO/TOS 等）；標準 AWS S3 留空 |
| `git.s3.access_key` / `git.s3.secret_key` | 繼承 `storage.agfs.s3` 對應欄位，否則 `null` | 直接讀取的憑據；留空則走 SDK 預設憑據鏈 |
| `git.s3.use_path_style` | `true` | `true` 用 path-style 定址（MinIO 等）；`false` 用 virtual-host 定址（TOS 等） |
| `git.s3.cas_mode` | `native` | 引用 CAS 模式。`native` 使用 S3 條件寫（If-Match） |
| `git.snapshot.log.provider` | `sqlite` | `snapshot/log?paths=...` 的路徑歷史索引 provider。多例項部署可使用 `mysql` 或 `postgres` |
| `git.snapshot.log.mysql.dsn_env` | `OPENVIKING_SNAPSHOT_LOG_DSN` | 儲存 MySQL DSN 的環境變數名 |
| `git.snapshot.log.mysql.max_connections` | `16` | MySQL 連線池最大連線數 |
| `git.snapshot.log.mysql.connect_timeout_ms` | `3000` | MySQL 連線超時時間，單位毫秒 |
| `git.snapshot.log.postgres.dsn_env` | `OPENVIKING_SNAPSHOT_LOG_POSTGRES_DSN` | 儲存 PostgreSQL 連線 URL 的環境變數名，可包含 TLS 引數 |
| `git.snapshot.log.postgres.max_connections` | `16` | PostgreSQL 連線池最大連線數 |
| `git.snapshot.log.postgres.connect_timeout_ms` | `3000` | PostgreSQL 連線池獲取連線的超時時間，單位毫秒 |
| `git.snapshot.log.postgres.operation_timeout_ms` | `3000` | 初始化及每次完整索引操作的執行期限，包含獲取連線、等鎖和全部寫入批次，單位毫秒 |

### 按路徑查詢的日誌索引

`git.snapshot.log` 控制 `snapshot/log` 在傳入 `paths` 時使用的派生索引。
它不改變快照提交、檔案內容儲存或 API 響應格式，只減少查詢某個檔案或
目錄相關提交時的儲存讀取。

provider 取值：

| Provider | 適用場景 |
| --- | --- |
| `sqlite` | 單機部署。預設資料庫位於 `{storage.workspace}/_system/snapshot/log/snapshot_log.db`；如需覆蓋，設定絕對路徑 `git.snapshot.log.sqlite.path` |
| `mysql` | 多例項部署。先建表，DSN 從 `git.snapshot.log.mysql.dsn_env` 指定的環境變數讀取 |
| `postgres` | 多例項部署。先建表，再配置 `git.snapshot.log.postgres.dsn_env` |
| `none` | 關閉索引，保留原有歷史掃描邏輯 |

首次部署 MySQL，或從只有 `snapshot_log` 表且該表已含 `service_name` 列的版本升級時，請先用遷移帳號執行建表指令碼，再啟動新版服務例項。升級時，指令碼會新增 `snapshot_commit` 和 `snapshot_log_generation` 兩張表，並在已有的 `snapshot_log` 表上補建 `idx_snapshot_log_commit` 索引。

```bash
mysql -h HOST -u MIGRATION_USER -p openviking < openviking/service/sql/snapshot_log_mysql_init.sql
```

接著，用具備授權許可權的帳號為執行帳號授予以下表級許可權。請將示例中的資料庫名以及執行帳號的 MySQL 使用者名稱和主機名替換為實際值。

```sql
GRANT SELECT, INSERT, UPDATE, DELETE ON openviking.snapshot_log TO 'runtime_user'@'app_host';
GRANT SELECT, INSERT, UPDATE, DELETE ON openviking.snapshot_commit TO 'runtime_user'@'app_host';
GRANT SELECT, INSERT, UPDATE ON openviking.snapshot_log_generation TO 'runtime_user'@'app_host';
```

將 `git.snapshot.log.mysql.dsn_env` 指定的環境變數設為執行帳號的 DSN，然後啟動服務或滾動升級。服務啟動時會檢查這三張表。任一表不可讀，該例項就會停用索引，按路徑查詢歷史時回退到 Git 掃描，最多檢查 1,000 個候選提交。

```bash
export OPENVIKING_SNAPSHOT_LOG_DSN='mysql://user:password@host:3306/openviking'
```

索引資料按頂層 `service_name` 隔離，多個部署可以共用同一個資料庫。

PostgreSQL（14+）部署時，由管理員或 migration role 一次性建表：

```bash
psql "$OV_POSTGRES_ADMIN_DSN" -v ON_ERROR_STOP=1 \
  -f openviking/service/sql/snapshot_log_postgres_init.sql
export OPENVIKING_SNAPSHOT_LOG_POSTGRES_DSN='postgresql://user:password@host:5432/openviking?sslmode=verify-full&sslrootcert=/etc/ssl/pg-ca.pem'
```

```json
{
  "git": {
    "snapshot": {
      "log": {
        "provider": "postgres",
        "postgres": {
          "dsn_env": "OPENVIKING_SNAPSHOT_LOG_POSTGRES_DSN",
          "max_connections": 16,
          "connect_timeout_ms": 3000,
          "operation_timeout_ms": 3000
        }
      }
    }
  }
}
```

執行時不會建立或遷移 PostgreSQL 表。執行帳號需要 `snapshot_log` 和 `snapshot_commit` 的
`SELECT`、`INSERT`、`UPDATE`、`DELETE` 許可權，`snapshot_log` 的 identity sequence 的 `USAGE` 許可權，
以及 `snapshot_log_generation` 的 `SELECT`、`INSERT`、`UPDATE` 許可權。升級時請重新執行建表指令碼。
記錄、索引和追加鎖都按頂層 `service_name` 隔離，多個部署可以共用資料庫或 schema。
同一部署的副本使用相同名稱，不同部署使用不同名稱。
`service_name` 允許 1–64 個 ASCII 字母、數字、`.`、`_` 或 `-`；`account` 上限為 64 位元組。
每個部署使用獨立資料庫或 schema 也仍然可行。
自定義 schema 可通過連線 URL 的 `options` 引數指定
`-c search_path=your_schema`，引數值需要 URL 編碼。

PostgreSQL 索引操作有執行期限，連線同時設定 `statement_timeout` 和
`lock_timeout`。初始化超時後，啟動繼續使用 Git 歷史掃描；寫索引超時後，
提交或恢復繼續，並觸發後臺盡力回填；索引不可用時查詢回退到 Git。
提交前超時的寫事務會回滾。如果正常索引操作超過預設期限，可增大 `operation_timeout_ms`。

無需安裝 PostgreSQL 擴充或 Python 資料庫 extra，驅動由 Rust binding 提供；
獨立 Rust 接入需啟用 `ragfs/postgres` feature。

同一服務、帳號、分支的索引追加使用事務 advisory lock 序列化，包括空索引的首次寫入。
僅當最新索引提交等於預期父提交時，整批路徑記錄才會原子提交。
路徑索引使用完整路徑查詢和保證唯一性。
PostgreSQL 索引的分支上限為 128 位元組，路徑上限為 2048 位元組。
切換 provider 不會複製舊索引，按路徑查詢會在需要時觸發從 Git 歷史後臺回填。
啟動時資料庫不可用或缺少表，會為該例項關閉索引並回退到歷史掃描；
恢復後需重啟例項。回退掃描仍受 1000 個候選提交上限約束。

修改服務端配置後，重啟 OpenViking 服務。重新初始化 HTTP SDK 客戶端不會重新載入服務端配置。

> 倉庫中提供了可直接參考的完整示例：[ov.conf.git-local.example](https://github.com/volcengine/OpenViking/blob/main/examples/snapshot/ov.conf.git-local.example) 與 [ov.conf.git-s3-tos.example](https://github.com/volcengine/OpenViking/blob/main/examples/snapshot/ov.conf.git-s3-tos.example)。

## 目錄結構變化：`.ovgit` 目錄

啟用 `local` 後端且 `base_dir` 留空時，OpenViking 會在工作區下新增一個 **`.ovgit`** 目錄用於存放 Git 物件和引用：

```text
data/                      # storage.workspace
├── viking/                # 使用者可見的資源樹（viking:// 對映到這裡）
│   └── ...
└── .ovgit/                # 多版本管理資料（新增）
    └── {account_id}/      # 每個帳號一個邏輯 Git 倉庫
        ├── objects/       # Git 物件（commit/tree/blob），標準 fanout 佈局 aa/bb...
        ├── refs/
        │   └── heads/
        │       └── main   # 分支引用，內容為 40 位十六進位制 OID
        └── HEAD           # 當前分支指標，內容為 "ref: refs/heads/main"
```

要點：

- `.ovgit` 是內部資料目錄，**不會**通過 `viking://` 暴露，使用者在檔案系統 API（`ls`/`read` 等）中看不到也無法修改它。
- 它與 Git 的標準物件庫佈局一致（內容定址的 `objects/`、loose 引用的 `refs/`），但由 OpenViking 自動管理，**無需也不應**手動執行 `git` 命令去操作它。
- 物理備份或遷移前先暫停寫入，在同一檢查點複製工作區和 `.ovgit`。[OVPack 匯出](09-ovpack.md) 儲存當前內容，不包含快照歷史。
- 選擇 `s3` 後端時，不會建立本地 `.ovgit` 目錄，資料改為存放在 bucket 的 `{prefix}/{account}/...` 鍵下。

## 使用方法

啟用後，三種呼叫方式都會出現快照相關命令。下面以一個"提交 → 修改 → 恢復"的最小流程演示。

### Python SDK

快照方法掛在 `client.snapshot.*` 名稱空間下。

```python
from uuid import uuid4
from openviking_sdk import SyncHTTPClient

client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

root = f"viking://resources/snapshot-demo-{uuid4().hex[:8]}"

# 1. 寫入初始內容並提交 v1
client.write(
    uri=f"{root}/guide.md",
    content="# Guide\n\nv1 content\n",
    mode="create",
)
print(client.wait_processed())
v1 = client.snapshot.commit(message="v1 initial import", paths=[root])
if not v1.get("commit_oid"):
    raise RuntimeError(f"No snapshot created: {v1}")
print("v1:", v1["commit_oid"])

# 2. 修改後再提交 v2
client.write(
    uri=f"{root}/guide.md",
    content="# Guide\n\nv2 content\n",
    mode="replace",
)
print(client.wait_processed())
v2 = client.snapshot.commit(message="v2 update", paths=[root])

# 3. 檢視歷史
for c in client.snapshot.log(limit=10, paths=[root]):
    print(c["oid"][:8], c["message"])

# 4. 讀取歷史檔案內容
print(client.snapshot.show(v1["commit_oid"], path=f"{root}/guide.md"))

# 5. 預覽恢復計劃，暫不修改檔案
print(client.snapshot.restore(project_dir=root, source_commit=v1["commit_oid"], dry_run=True))

client.close()
```

示例每次建立新目錄，在每次提交前等待後臺處理結束，最後只預覽恢復計劃。檢查處理結果中的錯誤；佇列結束不代表索引一致。檢查計劃後，重新連線客戶端，使用相同的 `project_dir` 和 `source_commit`，並設定 `dry_run=False` 才會執行恢復。

### CLI

CLI 子命令位於 `ov snapshot` 下：

```bash
# 提交當前工作區狀態
ov snapshot commit -m "v1 initial import" --paths viking://resources/my_project -o json

# 回溯歷史（最新在前）
ov snapshot log --paths viking://resources/my_project --limit 10 -o json

# 填入上面返回的 commit_oid
COMMIT_OID="replace-with-commit-oid"

# 讀取歷史檔案內容
ov snapshot show "$COMMIT_OID" --path viking://resources/my_project/guide.md

# 讀取某個提交中的檔案內容（預設輸出到 stdout，可用 --out-file 寫入本地檔案）
ov snapshot show "$COMMIT_OID" --path viking://resources/my_project/guide.md --out-file ./guide.md

# 預覽會改動的檔案
ov snapshot restore "$COMMIT_OID" viking://resources/my_project --dry-run -o json
```

確認預覽後，執行恢復：

```bash
ov snapshot restore "$COMMIT_OID" viking://resources/my_project -m "restore to v1" -o json
```

### HTTP API

```bash
# 提交
curl -X POST "http://localhost:1933/api/v1/snapshot/commit" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"message": "v1 initial import", "paths": ["viking://resources/my_project"]}'

# 回溯歷史
curl -X GET "http://localhost:1933/api/v1/snapshot/log?branch=main&limit=10&paths=viking://resources/my_project" \
  -H "X-API-Key: your-key"

# 讀取歷史檔案內容
curl -X GET "http://localhost:1933/api/v1/snapshot/show?target_ref=<commit_oid>&path=viking://resources/my_project/guide.md" \
  -H "X-API-Key: your-key"

# 預覽恢復
curl -X POST "http://localhost:1933/api/v1/snapshot/restore" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"project_dir": "viking://resources/my_project", "source_commit": "<commit_oid>", "message": "restore to v1", "dry_run": true}'
```

將 `<commit_oid>` 替換為儲存的提交 ID。上面的恢復請求只預覽；確認執行時再把 `dry_run` 改為 `false`。

## 重要語義：正向恢復

`restore` 採用**正向恢復（forward-commit）**：它讀取 `source_commit` 的內容，把差異寫回工作區，並在**當前 HEAD 之上生成一個新的提交**。因此：

- 新提交的父提交是恢復操作發生前的 HEAD，**不是** `source_commit`。
- 所選範圍內的來源快照與 HEAD 檔案樹存在差異時，恢復會追加提交，不改寫歷史。兩棵樹相同時返回 `result: "noop"`，不建立提交，即使工作區檔案已有變化。快照儲存本身仍需要備份。
- `restore` 隻影響 `project_dir`（省略時為整棵帳號樹）範圍內的檔案，範圍之外的檔案保持不變。

## 使用 `.ovgitignore` 排除文件

帳號根目錄下的 `.ovgitignore` 是一個帳號級的排除規則檔案，作用類似根 `.gitignore`：匹配該規則的檔案在 `commit` 時被排除出快照。它與系統內建的剪枝規則（`_system`、`tasks`、向量索引派生檔案等）疊加生效。

要點：

- 規則檔案本身**不會被 `.ovgitignore` 規則忽略**，即使規則匹配 `.ovgitignore` 也會被正常納入快照——這樣規則的變更可追溯、可恢復。
- 規則**隻影響 `commit`**；`restore`、`show`、`log` 仍以提交內容為準，不把當前 `.ovgitignore` 當作過濾器。因此恢復一個歷史快照時，即便其中某些檔案匹配當前規則，仍會被正常恢復。
- 若某個檔案在更早的提交中已被跟蹤、之後新增規則匹配到它，下一次 `commit` 會把它從新快照中移除（工作區的檔案本身不受影響）。
- `.ovgitignore` 不會進入向量索引/檢索。

### 規則語法

`.ovgitignore` 為 UTF-8 文本，支援常見的 glob 子集：

- 空行被忽略。
- 首個非空白字元為 `#` 的行是註釋。
- 行首/行尾空白會被裁剪。
- **不支援** `!` 取反（出現會讓 `commit` 失敗並報錯）。
- **不支援** Git 風格的反斜槓轉義。
- 文件大小上限 64 KiB。

匹配路徑使用帳號相對的 Git 樹路徑（`/` 分隔），如 `resources/proj/a.log`。例如 `*.log` 匹配任意深度的 `.log` 檔案，`build/` 匹配名為 `build` 的目錄及其內容，`/cache/**` 僅匹配帳號根下的 `cache/`。

### Python SDK

```python
# 寫入規則
client.snapshot.set_gitignore(content="*.log\n")

# 讀取（不存在時返回空字串）
print(client.snapshot.get_gitignore())

# 刪除（不存在也視為成功，冪等）
client.snapshot.delete_gitignore()
```

隨後提交時，匹配規則的檔案會被排除，響應裡的 `ignored` 欄位給出本次被排除的候選路徑數：

```python
v = client.snapshot.commit(message="with ignore", paths=["viking://resources/my_project"])
print(v["result"], v.get("ignored"))
```

### CLI

```bash
# 設定（用 --content 直接傳內容，或用 --file 從檔案讀取）
ov snapshot ignore-set --content "*.log" -o json
ov snapshot ignore-set --file ./my-rules -o json

# 讀取（-o json 返回 {"result": "<內容>"}；不加 -o json 時直接把內容打到 stdout）
ov snapshot ignore-get -o json

# 刪除（冪等）
ov snapshot ignore-delete -o json
```

### HTTP API

```bash
# 讀取
curl -X GET "http://localhost:1933/api/v1/snapshot/ignore" \
  -H "X-API-Key: your-key"

# 寫入
curl -X PUT "http://localhost:1933/api/v1/snapshot/ignore" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"content": "*.log\n"}'

# 刪除
curl -X DELETE "http://localhost:1933/api/v1/snapshot/ignore" \
  -H "X-API-Key: your-key"
```

## 注意事項

- 修改服務端 `git` 配置後，重啟服務使其生效。
- 啟用 `s3` 後端時，`git.s3.bucket` 與 `git.s3.region` 為必填項，缺失會導致初始化失敗。
- `git.snapshot.log.sqlite.path` 必須是絕對路徑。將 `provider` 設為 `"none"` 可關閉路徑索引。
- 恢復操作如涉及向量副作用（寫入/刪除檔案），響應會返回一個 `task_id`，可通過 `GET /api/v1/tasks/{task_id}` 輪詢後臺向量重建進度（參見 [系統指南](05-observability.md) 與 [API 概覽](../api/01-overview.md)）。
- `.ovgitignore` 內容過大（超過 64 KiB）或包含 `!` 取反、反斜槓轉義等不支援語法時，`commit` 會失敗並報 `invalid operation` 錯誤；寫入時（`set_gitignore`）會預先校驗大小。
- 不要手動用外部 `git` 工具去操作 `.ovgit` 目錄，它由 OpenViking 維護。

## 相關文件

- [多版本管理 API](../api/11-snapshot.md)：命令引數與響應的完整參考
- [配置說明](01-configuration.md)：`ov.conf` 完整配置項
- [主備儲存指南](13-multi-write-storage.md)：資源資料的多後端複製
