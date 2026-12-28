---
description: 配置 V2 主備多寫儲存、RAGFS 查詢快取與分散式 PathLock（Redis/Dynamic/PostgreSQL），以及面向多例項競爭消費的 PostgreSQL QueueFS。
---

# 儲存、快取與佇列

OpenViking 預設採用本地嵌入式儲存與 SQLite QueueFS。當需要主備非同步檔案複製、查詢結果快取、分散式 PathLock 或多例項共享任務佇列時，可按需啟用以下能力。

---

## V2 主備多寫儲存

V2 多寫以一個主後端作為唯一權威資料來源，並在後臺將檔案變更非同步複製到一個或多個備後端。

### 讀寫與一致性語義

- **所有讀只走主後端：** 業務直接讀取始終訪問主後端，備後端不承接讀流量。
- **主後端成功即返回：** 寫入主後端成功即立即返回，不等待 metadata 持久化或備端完成複製應用。模型為最終一致——若程序在主後端寫入成功與事件持久化之間崩潰，可能丟失該次複製事件，需要從主後端重建受影響的備後端。
- **分割槽後設資料僅存於主後端：** 每個帳號在首次建立時固定分配 `initial_partitions`（預設 `16`）個 metadata partition，已有帳號不隨配置修改而變更，當前不支援擴縮容。
- **觀測方式：** V2 不提供同步狀態或手工重試 API/CLI，請通過 Prometheus 多寫指標監控佇列深度、worker 失敗、備端複製延遲（backup lag）與協議狀態（見[監控與排障](../observability/monitoring.md)）。

### 配置示例

```json
{
  "storage": {
    "workspace": "./data",
    "agfs": {
      "backend": "local",
      "backups": {
        "initial_partitions": 16,
        "checkpoint_interval_secs": 86400,
        "reconcile_existing_data": false,
        "provider": "filesystem",
        "items": [
          {
            "name": "local-backup",
            "backend": "local",
            "params": {
              "workspace": "./data/backup"
            }
          }
        ]
      }
    }
  }
}
```

| 欄位（`backups.*`） | 預設值 | 含義 |
| --- | --- | --- |
| `initial_partitions` | `16` | 帳號初始化時建立的 metadata partition 數量 |
| `checkpoint_interval_secs` | `86400` | Checkpoint 掃描間隔（最小 `60`） |
| `reconcile_existing_data` | `false` | 首次啟用時掃描主後端存量檔案並寫入 V2 metadata |
| `provider` | `"filesystem"` | 後設資料段提供方（Metadata segment provider）：`filesystem` 或 `cache` |
| `instance` | `"default"` | `provider` 為 `cache` 時選擇的頂層 `cache.instances.<name>` |

每個 `items[]` 需提供唯一 `name`（不得為 `"primary"`）、`backend`、對應 `params` 及可選的獨立 `encryption`（見[加密與公網訪問](../security/encryption-and-proxy.md)）。舊 V1 的 sync/ack/retry/exclude/redirect 欄位會列印警告並忽略。

### 首次啟用、變更備後端與回滾

- **首次啟用：** `.multiwrite.json` 不存在時，啟動會建立 `V2/migrating`、開啟前臺 V2 事件提交，若 `reconcile_existing_data: true` 則掃描存量主後端檔案對帳，完成後切至 `stable`（不會刪除備後端上多餘舊檔案）。啟用前及回滾二進位制前必須先完成完整備份。
- **增刪或更名備後端：** 當配置的備後端名稱集合與持久化 `backend_states` 不一致時，啟動會重置 V2 metadata 並全量掃描主後端現有檔案。該操作會抬升儲存 IOPS 且不保留歷史刪除/移動記錄，務必在停寫維護視窗內執行。

---

## RAGFS 查詢快取、CacheRuntime 與 PathLock

`CachedFileSystem` 是面向只讀查詢（`stat`、`read_dir`、`tree_directory`、`glob_directory`、`grep`）的可選加速層，底層檔案系統仍是權威資料來源。

> **CacheFS 單寫者前提：** 同一快取名稱空間只允許單個 OpenViking/RAGFS 程序寫入，且外部程序不得繞過 RAGFS 直接修改底層儲存。啟用分散式 PathLock 不會解除 CacheFS 的單寫者限制。

### 共享 CacheRuntime 架構

```text
OpenViking -> RAGFS / MountableFS
  |-> CachedFileSystem --------\
  |-> QueueFS (backend="cache") +-> CacheRuntime -> RedisProvider（內建）
  `-> RedisPathLockProvider ---/                `-> DynamicProvider（C ABI .so）
  `-> Backend FileSystem
```

`CacheRuntime` 在頂層 `cache.instances` 中宣告（必須包含 `default`），頂層 `service_name`（預設 `"openviking-server"`）作為 Redis key 名稱空間；獨立部署務必使用不同 `service_name`。

### 配置示例

```json
{
  "service_name": "openviking-server",
  "cache": {
    "instances": {
      "default": {
        "provider": "redis",
        "params": {
          "mode": "standalone",
          "endpoints": ["redis://127.0.0.1:6379"],
          "pool_size": 32,
          "connect_timeout_ms": 10000,
          "command_timeout_ms": 5000,
          "default_ttl_seconds": 300
        }
      },
      "locks": {
        "provider": "redis",
        "params": {
          "endpoints": ["redis://127.0.0.1:6379"]
        }
      }
    }
  },
  "storage": {
    "workspace": "./data",
    "agfs": {
      "backend": "local",
      "cachefs": {
        "backend": "cache",
        "instance": "default",
        "shared_redis_ttl_seconds": 0
      },
      "pathlock": {
        "provider": "cache",
        "instance": "locks",
        "lock_expire_secs": 30.0
      }
    }
  }
}
```

### 關鍵引數與不相容遷移

- **Redis 引數（`cache.instances.<name>.params`）：** `mode`（`"standalone"`）、`endpoints`（明文 `redis://` 或 TLS `rediss://`）、`username`、`password_env`、`pool_size`（`32`）、`connect_timeout_ms`（`10000`）、`command_timeout_ms`（`5000`，**必須 `> 0`**，Server、RAGFS 與 Gateway 均已拒絕顯式 `0`）、`default_ttl_seconds`（`300`，`0` 表示無 TTL）、`tls_insecure_skip_verify`（`false`）。所有 Redis 讀命令統一發往主節點。
- **共享 Redis TTL（`storage.agfs.cachefs.shared_redis_ttl_seconds`）：** 當 CacheFS 與 QueueFS、cache PathLock 或 expiry 排程共用 Redis 時，可將其設為低於 `default_ttl_seconds` 以縮短快取保留（Redis `maxmemory` 與淘汰策略仍作用於整個例項，硬隔離請使用獨立 Redis）。
- **DynamicProvider（`provider: "dynamic"`）：** 通過 `params.library` 載入匯出 `openviking_cache_provider_v1` 符號的外部 `.so`（C 契約見 `crates/ragfs/include/openviking_cache_provider_v1.h`，用於接入 YuanRong、Mooncake 等系統）。支援 CacheFS 與 QueueFS；cache PathLock 僅支援內建 `redis`。
- **PathLock（`storage.agfs.pathlock`）：** `provider` 支援 `"filesystem"`（預設）、`"memory"`、`"sqlite"`、`"postgres"`（配置 `postgres_dsn_env`，無需 Redis，見[服務端配置](../../reference/config/server.md)）或 `"cache"`（Redis）。Redis HASH 按 scope 拆分：`{service_name}:ov:pathlock:{global|scope:_system|scope:account:{account}}:tokens`。切勿混部舊單 HASH 版本與新 scope 版本，升級時須停寫並等待至少 `2 * lock_expire_secs`。

| 已移除舊配置 | 標準替代配置 |
| --- | --- |
| `storage.agfs.cache` | 頂層 `cache.instances` + `storage.agfs.cachefs.backend: "cache"` |
| `storage.agfs.queuefs.backend: "redis"` 與 `queuefs.redis` | `storage.agfs.queuefs.backend: "cache"` + 頂層 `cache` |
| Redis `mode: "singleton"` | `mode: "standalone"` |
| `tls_enabled: true` | `rediss://` 地址 |
| `read_from_replica` / `command_timeout_ms: 0` | 已移除 / 拒絕；請配置正數 `command_timeout_ms` |

### 失效機制、請求合併與容錯

查詢結果按 `{<service_name>}:ov:cache:v1:<path_key>:<op>` 分桶並登記在 ZSET 索引 `{<service_name>}:ov:cacheidx:v1` 中，配合 `__epoch` 令牌與完整請求引數校驗防止回寫陳舊資料。寫操作通過 Lua 原子執行 `UNLINK` + `ZREM` 並用 `ZSCAN` 清理後代桶；程序內併發 miss 通過 inflight 表合併。內部 PathLock 檔案（`.path.ovlock`、`.exact.ovlock.*`）不進入快取。任何快取讀寫異常均回源底層儲存，不影響正確性。

---

## VikingFS 正文快取

`storage.agfs.content_cache` 是面向 `VikingFS.read_file` 完整文本正文的可選程序內 LRU+TTL 快取。每次讀取仍先執行 URI 解析和 ACL/namespace 校驗，再查詢快取，因此不會快取鑑權或帳號結果；`with_meta=True` 與 `max_bytes` 讀取始終繞過快取。寫入、刪除、複製、移動、快照恢復、帳號清理以及底層 AGFS 直寫都會使受影響條目失效。

| 配置項 | 預設值 | 說明 |
| --- | --- | --- |
| `enabled` | `false` | 為每個 `VikingFS` 例項啟用文本正文快取 |
| `ttl_seconds` | `600` | 快取項存活時間（秒，有限正浮點數） |
| `max_entries` | `4096` | 每個例項最多快取的條目數 |
| `max_entry_bytes` | `262144` | 單條正文可快取的最大 UTF-8 位元組數 |

> **僅限單程序 / 單寫者：** 該快取只存在於當前 Python 程序內，不會跨程序或跨副本同步。僅建議在單程序、單寫者且沒有繞開 OpenViking 的外部直寫時開啟；多副本部署或要求寫入後立即全域一致時應保持關閉。

---

## PostgreSQL QueueFS

PostgreSQL QueueFS 將佇列、訊息和消費者租約持久化到 PostgreSQL，支援連線同一可寫主庫且共享 `service_name` 的多例項競爭消費。

### 初始化與配置

1. 由管理員或 migration 角色在目標庫執行一次 v1 schema（執行時僅執行 DML，不建表不遷移）：
   ```bash
   psql "$OV_QUEUE_PG_DSN" -v ON_ERROR_STOP=1 \
     -f crates/ragfs/src/plugins/queuefs/postgres_schema.sql
   ```
2. 為專用執行帳號授予最小 DML 許可權：
   ```sql
   GRANT USAGE ON SCHEMA public TO queue_runtime;
   GRANT SELECT ON public.ov_queuefs_schema TO queue_runtime;
   GRANT SELECT, INSERT, UPDATE, DELETE
     ON public.ov_queuefs_queues, public.ov_queuefs_workers, public.ov_queuefs_messages
     TO queue_runtime;
   GRANT USAGE ON SEQUENCE public.ov_queuefs_messages_sequence_seq TO queue_runtime;
   ```
3. 在每個服務端/worker 環境匯出 `OV_QUEUE_PG_DSN`，並在 `ov.conf` 中配置（競爭消費須設為 `mode: "shared"`；從 SQLite 切換不會自動遷移存量本地訊息）：

```json
{
  "service_name": "production",
  "storage": {
    "agfs": {
      "queuefs": {
        "mode": "shared",
        "backend": "postgres",
        "postgres_dsn_env": "OV_QUEUE_PG_DSN",
        "postgres_lease_seconds": 60
      }
    }
  }
}
```

### 投遞、租約與運維維護

- **持久化與領取：** `enqueue` 在 `synchronous_commit=on` 提交後返回（資料庫需開啟 `fsync`）。`dequeue` 通過佇列級 advisory lock + `FOR UPDATE SKIP LOCKED` 領取，完整支援 `serial_key` 序列順序與 `group_key` 單消費者歸屬。
- **至少一次投遞與心跳：** 每個例項使用兩條連線（建連與語句超時 5 秒，鎖超時 1 秒），每 `floor(postgres_lease_seconds / 3)` 秒續約一次，支援超過租約時長的長任務。ACK 與 retry 均校驗原領取例項的存活租約與歸屬；由於是至少一次投遞，業務消費側應按訊息 ID 保證冪等。
- **故障恢復與清理：** 每次 `dequeue` 會自動回收所屬節點缺失或租約已過期的處理中（`processing`）訊息（不會影響存活節點正在執行的任務；租約過期的例項無法自動恢復，必須重啟）。崩潰較多時可按需清理過期 worker 記錄：
  ```sql
  DELETE FROM public.ov_queuefs_workers WHERE lease_expires_at <= clock_timestamp();
  ```
- **安全與驗證：** `service_name`（1–256 UTF-8 位元組）為協作例項間的邏輯名稱空間（要求使用普通持久化表（logged table）且停用 RLS）；如需互不信任租戶間的強隔離，請使用獨立的資料庫與帳號。可通過臨時庫指令碼驗證全部契約：`PG_BIN=/path/to/pg/bin python3 scripts/test_postgres_queuefs.py`。

## 相關文件

- [向量後端](vector-backends.md) 與 [備份與恢復](backup-and-restore.md)
- [自建服務部署](../deployment/self-hosted.md)
- [服務端配置參考](../../reference/config/server.md)
- [監控與排障](../observability/monitoring.md)
