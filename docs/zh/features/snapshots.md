---
description: 為選定目錄樹儲存不可變快照、檢視歷史與差異、使用正向提交安全恢復舊版本，並配置 .ovgitignore、S3 儲存與路徑日誌索引。
---

# 快照與版本管理

快照將選定範圍內的檔案樹儲存為不可變版本。多版本管理預設開啟（`git.enabled: true`），由內嵌在 Rust RAGFS 中的 [gitoxide](https://github.com/Byron/gitoxide) 驅動，以 `account_id` 為粒度透明維護邏輯 Git 倉庫——請勿用外部 `git` 工具直接操作內部目錄。

快照僅對檔案樹做版本管理，**不會**儲存未提交改動、被排除檔案、ACL 或歷史向量索引（`restore` 寫回檔案後會按需非同步重建索引）。注意區分職責：`snapshot commit` 儲存檔案版本，`session commit` 用於歸檔對話並提取記憶。

各介面完整引數與響應格式見[快照、OVPack 與 Assets API](../reference/api/snapshots.md)。

## 快速上手：提交、比對、預覽與恢復

先按[CLI 入門](../getting-started/cli.md)連線服務，在獨立目錄中跑通 **提交 → 修改 → 檢視差異 → 預覽 → 恢復 → 驗證檢索** 流程：

```bash
# 1. 寫入第一版並提交
ov mkdir viking://resources/onboarding-versions-v1
ov write viking://resources/onboarding-versions-v1/plan.md \
  --mode create --content "反饋每週五匯出。" --wait
ov snapshot commit -m "onboarding v1" --paths viking://resources/onboarding-versions-v1 -o json
# 記錄返回的 commit_oid 為 <v1>

# 2. 修改並提交第二版
ov write viking://resources/onboarding-versions-v1/plan.md \
  --content "反饋每週一匯出。" --wait
ov snapshot commit -m "onboarding v2" --paths viking://resources/onboarding-versions-v1 -o json
# 記錄返回的 commit_oid 為 <v2>

# 3. 檢視歷史版本內容與差異
ov snapshot show <v1> --path viking://resources/onboarding-versions-v1/plan.md
ov snapshot diff viking://resources/onboarding-versions-v1/plan.md --from <v1> --to <v2>

# 4. 恢復前先用 --dry-run 預覽改動範圍
ov snapshot restore <v1> viking://resources/onboarding-versions-v1 --dry-run -o json

# 5. 執行恢復，確認正文與歷史
ov snapshot restore <v1> viking://resources/onboarding-versions-v1 -m "restore onboarding v1" -o json
ov read viking://resources/onboarding-versions-v1/plan.md
ov snapshot log --paths viking://resources/onboarding-versions-v1 -o json
```

如果恢復涉及索引檔案變更，響應會返回後臺重建索引的 `task_id`，等待任務完成後再驗證檢索：

```bash
ov task status <task_id>
ov find "反饋什麼時候匯出？" --uri viking://resources/onboarding-versions-v1
```

Python SDK（`client.snapshot.*`）最小示例：

```python
from openviking_sdk import SyncHTTPClient

client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

root = "viking://resources/snapshot-demo"
client.write(uri=f"{root}/guide.md", content="# Guide\n\nv1\n", mode="create")
client.wait_processed()
v1 = client.snapshot.commit(message="v1 initial import", paths=[root])

client.write(uri=f"{root}/guide.md", content="# Guide\n\nv2\n", mode="replace")
client.wait_processed()
client.snapshot.commit(message="v2 update", paths=[root])

# 先預覽計劃，確認後再改 dry_run=False 執行
print(client.snapshot.restore(project_dir=root, source_commit=v1["commit_oid"], dry_run=True))
client.close()
```

## 核心語義

### 提交範圍與併發加鎖

`USER` / `ADMIN` 呼叫方必須為 `commit`/`log` 指定 `paths`、為 `restore` 指定 `project_dir`、為 `show` 指定檔案 `path`；僅本地 `ROOT` 允許省略範圍引數。

| `commit(paths=...)` 輸入 | 行為 |
| --- | --- |
| 現存檔案 URI | 處理該檔案 |
| 現存目錄 URI | 遞迴處理當前檔案，並記錄該子樹中已刪除檔案的變更 |
| 缺失 URI | 記錄該路徑及其子樹從上一次快照中刪除（此前不存在則無改動） |
| `[]` | 顯式空範圍，不產生改動 |
| `None` / 省略 | 整棵帳號樹（僅限 `ROOT`） |

區域性提交沿用分支上一次快照作為基礎，範圍外檔案保持原版本。刪除檔案後，必須在下次 `paths` 中包含被刪除 URI 或其父目錄——從 `paths` 中省去該 URI 會漏記刪除。

非 ROOT 的顯式路徑提交按執行時 PathLock 提供方（Provider）選擇鎖模式：
- **現存檔案 / 目錄**：申請 `Exact` 或 `Tree` 鎖。
- **缺失路徑**：Filesystem PathLock 跳過該目標加鎖（避免為存鎖檔案而建立業務目錄），邏輯路徑提供方（Redis / SQLite / PostgreSQL / memory）申請 `Tree` 鎖。
- 快照並非任意併發 I/O 的全域原子檢視——如需內容一致的快照檢查點，先完成目標範圍內的寫入再提交。詳見[可靠性與事務](../concepts/reliability.md)及[服務端配置](../reference/config/server.md)。

### 正向提交恢復（Forward-Commit Restore）

`restore` 採用**正向提交**語義：讀取 `source_commit` 內容，將差異寫回 `project_dir`，並在**當前 HEAD 之上追加一條新提交**（父提交是恢復前的 HEAD，而非 `source_commit`）。

- `project_dir` 之外的檔案不受影響。
- 若選定範圍內的 `source_commit` 與 HEAD 樹完全一致，即使工作區有未提交改動，也會返回 `result: "noop"` 且不生成新提交。
- 恢復受當前 ACL 約束，並可能覆蓋 `project_dir` 內的未提交改動，務必先執行 `--dry-run`。

## 使用 `.ovgitignore` 排除檔案

帳號根目錄下的 `.ovgitignore`（UTF-8 文本，上限 64 KiB）用於按帳號相對路徑（如 `*.log`、`build/`、`/cache/**`）排除無需納入 `commit` 快照的檔案，並與系統內建排除規則（`_system`、`tasks`、向量索引派生檔案等）疊加生效。

規則與限制：
- `.ovgitignore` 自身**永遠不會被排除**（確保規則變更可追溯），也不會進入向量索引。
- 規則**僅在 `commit` 時生效**；`restore`、`show`、`log` 以歷史提交內容為準。
- 忽略空行與 `#` 註釋行；**不支援** `!` 取反與反斜槓轉義（出現會導致 `commit` 報錯）。
- 新增規則命中歷史已跟蹤檔案時，下次 `commit` 會將其移出新快照（不刪工作區檔案）。

```bash
ov snapshot ignore-set --content "*.log" -o json
ov snapshot ignore-get -o json
ov snapshot ignore-delete -o json
```

Python SDK 對應方法為 `client.snapshot.set_gitignore(content=...)`、`get_gitignore()` 與 `delete_gitignore()`。

## 儲存後端、垃圾回收與路徑日誌索引

`git.backend` 支援 `local` 或 `s3`，未顯式配置時**自動繼承 `storage.agfs.backend`**（`memory` 對映為 `local`）。修改 `git` 配置後需重啟 OpenViking 服務。

### 本地與 S3 物件儲存

- **本地後端**：`git.local.base_dir` 留空時，物件與引用儲存在 `{storage.workspace}/.ovgit/{account_id}/`。`.ovgit` 為內部目錄，不通過 `viking://` 暴露。做物理備份時需先暫停寫入並同時複製工作區與 `.ovgit`（[OVPack](ovpack.md) 只匯出當前內容，不含快照歷史）。
- **S3 後端**：資料存放在 `{prefix}/{account}/...`（預設 `prefix: ".ovgit"`，`cas_mode: "native"` 使用 S3 `If-Match` 條件寫）。未顯式填寫 `bucket`、`region`、`endpoint`、`access_key`、`secret_key` 時自動繼承 `storage.agfs.s3.*`（`bucket` 與 `region` 必填）。火山引擎 TOS 等虛擬主機風格設 `use_path_style: false`，MinIO 通常設 `true`。

倉庫配置示例：[ov.conf.git-local.example](https://github.com/volcengine/OpenViking/blob/main/examples/snapshot/ov.conf.git-local.example) 與 [ov.conf.git-s3-tos.example](https://github.com/volcengine/OpenViking/blob/main/examples/snapshot/ov.conf.git-s3-tos.example)。

### 垃圾回收（`git.snapshot.gc`）

- `git.snapshot.gc.enabled` 預設為 `true`，寬限期 `grace_seconds` 預設 `3600`（最低 `600`）。
- 使用 S3 時，物理回收要求儲存桶**從未啟用版本控制**（啟動時通過 `GetBucketVersioning` 探測）。寫入節點會重新整理超過 300 秒的複用物件，因此在開啟版本控制的桶上即使關閉本地 GC 仍可能產生新版本。
- 多例項共享物件儲存時，可使用 `git.snapshot.gc.scheduler: "expiry"`，要求各例項時鐘同步、寬限期與 expiry 名稱空間/共享快取一致，且需先升級所有過期事件釋出節點（expiry publisher）與佇列工作節點（queue worker）。

### 按路徑查詢的日誌索引（`git.snapshot.log`）

`git.snapshot.log` 用於加速 `snapshot/log?paths=...` 查詢，不影響快照提交內容或響應結構：

| 提供方（Provider） | 適用場景 | 配置要點 |
| --- | --- | --- |
| `sqlite` | 單機（預設） | 預設存於 `{storage.workspace}/_system/snapshot/log/snapshot_log.db`，可用絕對路徑 `sqlite.path` 覆蓋 |
| `mysql` | 多例項 | 先執行 `openviking/service/sql/snapshot_log_mysql_init.sql` 建表，授予 `snapshot_log`、`snapshot_commit`、`snapshot_log_generation` 許可權並配置 `OPENVIKING_SNAPSHOT_LOG_DSN` |
| `postgres` | 多例項（PG 14+） | 先執行 `openviking/service/sql/snapshot_log_postgres_init.sql`，授予表 DML 及自增序列 `USAGE` 許可權並配置 `OPENVIKING_SNAPSHOT_LOG_POSTGRES_DSN` |
| `none` | 關閉索引 | 回退到 Git 歷史掃描（最多掃描 1,000 個候選提交） |

PostgreSQL 路徑索引配置示例（`ov.conf`）：

```json
{
  "git": {
    "enabled": true,
    "snapshot": {
      "log": {
        "provider": "postgres",
        "postgres": {
          "dsn_env": "OPENVIKING_SNAPSHOT_LOG_POSTGRES_DSN",
          "max_connections": 32,
          "connect_timeout_ms": 3000,
          "operation_timeout_ms": 3000
        }
      }
    }
  }
}
```

多例項執行注意點：
- 索引記錄與追加鎖均按頂層 `service_name`（1–64 個 ASCII 字母/數字/`.`/`_`/`-`）隔離，多個部署可安全共享同一資料庫。
- 服務啟動時不自動建表或遷移；若資料庫不可用或缺少表，該例項會停用索引並回退到最多 1,000 個候選提交的掃描（恢復資料庫後需重啟例項）。
- PostgreSQL 驅動已內置於 Rust 擴充套件繫結中，無需額外安裝 PostgreSQL 擴充套件或 Python 可選依賴；`operation_timeout_ms` 會同時配置 `statement_timeout` 與 `lock_timeout`；索引支援最長 128 位元組的分支名與 2,048 位元組的路徑，追加索引超時後會轉入後臺非同步回填。

## 相關文件

- [快照、OVPack 與 Assets API](../reference/api/snapshots.md) — HTTP、SDK 與 CLI 完整參考
- [服務端配置](../reference/config/server.md) — `git`、PathLock 與儲存後端欄位
- [OVPack 匯入匯出](ovpack.md) — 跨環境匯出與匯入當前上下文內容
- [儲存與快取](../operate/storage/storage-and-cache.md) — 多寫儲存與 S3 配置
- [可靠性與事務](../concepts/reliability.md) — PathLock 協議與併發模型
