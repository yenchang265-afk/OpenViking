---
description: 通過健康探針、Observer 介面、ov tui、Web Studio、請求級 Operation Telemetry、Prometheus/Grafana、OTLP 與離線 Trace 監控和排障 OpenViking。
---

# 監控與排障

按排查目標選擇觀測入口：服務存活與就緒、資料面落庫核驗、單次請求排障，還是長期趨勢與告警。

| 入口 | 適合看什麼 | 典型場景 |
| --- | --- | --- |
| `/health`、`/ready`、`/api/v1/observer/*` | 存活與就緒狀態、佇列堆積、VikingDB/VLM/鎖快照 | 部署驗收、值班巡檢 |
| `ov tui` | `viking://` 目錄樹、L0/L1 摘要、正文、向量記錄、圖片預覽 | 核對資源與向量是否真正落庫 |
| Web Studio（`/studio`） | 用量看板、審計日誌、檢索測試、會話瀏覽 | 互動式視覺化排查 |
| Operation `telemetry` | 單次請求耗時、Token、向量/cuVS 路由、匯入階段 | 排查單次慢請求或異常召回 |
| `/metrics` + OTLP | 低基數時序指標、告警、Grafana 看板 | 生產監控與容量規劃 |
| `/api/v1/stats/*` | 分析型統計（記憶健康度、陳舊度、提取統計） | 定期質量評估 |

## 健康探針、Observer 介面、`ov tui` 與 Web Studio

### 服務健康與元件快照

- `GET /health`（免鑑權）：存活檢查，返回 `{"status": "ok", "healthy": true}`。
- `GET /ready`（免鑑權）：就緒探針，檢查 AGFS、VectorDB、APIKeyManager、Embedding 與 Ollama。
- `GET /api/v1/debug/health`（需鑑權）與 `client.is_healthy()`：帶鑑權的快速健康檢查。
- `X-Process-Time` 響應頭：從請求進入服務端到開始傳送響應頭的耗時（秒，不含流式響應體傳輸時間）。
- `GET /api/v1/observer/system`（或 `client.get_status()`）：檢視整體健康與錯誤列表；單元件快照見 `/api/v1/observer/{queue,vikingdb,models,lock,retrieval,filesystem}`（詳見[系統與運維 API](../../reference/api/system-and-ops.md)）。模型 observer 健康不代表上游金鑰有效或額度充足。

### 資料面排查（`ov tui` 與 Web Studio）

執行 `ov tui /` 或 `ov tui viking://resources` 可互動瀏覽 `viking://` 目錄樹、檢視 `.abstract.md` / `.overview.md` / 正文（支援 `png`/`jpg`/`gif`/`bmp`/`webp`/`tiff` 內聯預覽）並核對向量記錄（`Tab` 切換面板、`.` 展開/摺疊、`v` 切換向量檢視、`c` 統計向量總數、`n` 翻頁、`q` 退出）。

瀏覽器訪問 `http://127.0.0.1:1933/studio`（與服務端同源，在**連線設定**中填入 `X-API-Key`）。核心觀測頁面包括：**首頁**（`/studio`，英文介面為 **Home**，基於 `/api/v1/console/*` 展示 Token、檢索與提交趨勢）、**請求日誌**（`/studio/request-logs`，英文介面為 **Request Logs**，基於 `/api/v1/console/audit` 過濾審計日誌）、**資源 / 檔案系統**（Resources）、**檢索**（Retrieval）與**會話**（Sessions）。

## 請求級 Operation Telemetry

Operation Telemetry 預設關閉，按需在 JSON 請求體中傳入 `{"telemetry": true}` 或 `{"telemetry": {"summary": true}}` 即可在頂層返回 `telemetry.id` 與 `telemetry.summary`（當前僅開放摘要模式，不支援 `{"events": true}`）。

```bash
curl -X POST http://localhost:1933/api/v1/search/find \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"query": "memory dedup", "limit": 5, "telemetry": true}'
```

對於 multipart 上傳介面（`POST /api/v1/resources/temp_upload`），通過表單欄位 `-F "telemetry=true"` 開啟（分散式臨時上傳傳 `-F "upload_mode=shared"`；Python 客戶端可在 `ovcli.conf` 設 `upload.mode: "shared"`，Rust CLI 設 `OPENVIKING_UPLOAD_MODE=shared`）。

支援介面包括 `/api/v1/search/{find,search}`、`/api/v1/resources`、`/api/v1/resources/temp_upload`、`/api/v1/skills`、`/api/v1/skills/find`、`/api/v1/skills/{skill_name}`、`/api/v1/sessions*`（建立、訊息、批次、提交、配置）以及 `/api/v1/content/{write,batch-write,set_tags,batch_set_tags}`。Python SDK 高層方法只返回 `result`，需要讀取 `payload["telemetry"]["summary"]` 時請直接發 HTTP 請求（如 `httpx`）。注意 `session.commit` 的 telemetry 僅覆蓋同步歸檔與提交，不含後臺記憶提取；`wait=false` 的資源匯入同理。

### 常見摘要（Summary）分組

始終返回：`summary.operation`、`summary.status`、`summary.duration_ms`。其餘分組僅在產生資料時返回（可選組中的 0 值通常省略，cuVS 視訊記憶體估算除外）：

| 分組 | 核心欄位 |
| --- | --- |
| `summary.tokens` | `total`、`llm.{input,output,total}`、`embedding.total` |
| `summary.vector` | `searches`、`scored`、`passed`、`returned`、`scanned`、`scan_reason`；啟用 cuVS 時另含 `vector.cuvs`（演算法、dtype、`routes`、`filter_kinds`、`micro_batching_*`、`memory.{estimated_peak,free,usable}_bytes_*`、`timings_ms.<stage>.{sum,max}`） |
| `summary.search` | `target_abstract`、`intent_analysis`、`embed_query`、`vector_retrieval`（`duration_ms`）、`typed_queries_count` |
| `summary.resource` | 各階段耗時（`source_execute`、`source_prepare`、`parse_artifact`、`target_resolve`、`update_plan.*`、`content_commit`、`derived_enqueue`、`semantic.{queue_wait,execute}`、`embedding.{queue_wait,execute}`）及 `flags.{wait,build_index,summarize,watch_enabled}` |
| `summary.queue` | `semantic` 與 `embedding` 的 `{processed,requeue_count,error_count}`（同步等待模式 `wait=true` 匯入） |
| `summary.semantic_nodes` | `total`、`done`、`pending`、`running` |
| `summary.memory` | `extracted`、`extract.duration_ms`、`candidates.{total,standard}`、`actions.{created,merged,deleted,skipped,failed}`、`actions_by_type`、`stages.*_ms` |
| `summary.errors` | `stage`、`error_code`、`message` |

## 指標體系架構與核心指標族

OpenViking 指標經過四層鏈路（`DataSource` → `Collector` → `MetricRegistry` → `Exporter`），通過免鑑權的 `GET /metrics` 輸出 Prometheus 文本（預設關閉返回 `404`，生產請在反代層限制訪問），並支援 OTLP gRPC/HTTP 推送。

### 標籤約束與直方圖 `bucket_schema`

- **常見標籤：** `account_id`（僅在 `account_dimension.metric_allowlist` 命中的指標上輸出，僅支援末尾 `*` 字首通配；未識別歸入 `__unknown__`，超上限歸入 `__overflow__`）、`route`、`method`、`status`、`operation`、`context_type`、`provider`、`model_name`、`stage`、`valid`（`"1"` 最新有效 / `"0"` 過期回退）。切勿將高基數字段（`user_id`、`session_id`、`resource_uri`）設為標籤。
- **耗時直方圖：** Python 從 `0.01s` 起（每標籤組 30 條時序），RAGFS 從 `0.0001s` 起（每標籤組 36 條時序），按 1/2/5 檔覆蓋至 `5,000,000s`。直方圖自帶 `bucket_schema`——**聚合分位數時務必保留 `bucket_schema`**，避免滾動升級混算不同分桶：
  ```promql
  histogram_quantile(0.99,
    sum by (le, bucket_schema, operation) (
      rate(openviking_operation_duration_seconds_bucket[5m])
    )
  )
  ```

### 代表性指標族

只有對應功能開啟且產生觀測樣本時才會輸出時序（未出現不代表數值為 0）：

| 子系統 | 核心指標族 | 關鍵標籤與口徑 |
| --- | --- | --- |
| HTTP 與操作 | `openviking_http_requests_total`、`openviking_http_request_duration_seconds`、`openviking_http_inflight_requests`、`openviking_operation_requests_total`、`openviking_operation_duration_seconds` | `account_id, method, route, status, operation` |
| 檢索與資源匯入 | `openviking_retrieval_{requests,results,zero_result,rerank_used,rerank_fallback}_total`、`openviking_retrieval_latency_seconds`、`openviking_resource_imports_total`、`openviking_resource_stage_{total,duration_seconds}`、`openviking_resource_wait_duration_seconds` | 階段：`source_prepare`、`parse_artifact`、`target_resolve`、`update_plan`、`content_commit`、`derived_enqueue`、`semantic_{queue_wait,execute}`、`embedding_{queue_wait,execute}` |
| 向量、記憶與語義 | `openviking_vector_{searches,scored,passed,returned,scanned}_total`、`openviking_memory_extracted_total`、`openviking_semantic_nodes_total` | `operation, memory_type, status` |
| 模型呼叫與 Token | `openviking_model_{calls,tokens}_total`、`openviking_model_aimd_window`、`openviking_{vlm,embedding,rerank}_{calls,tokens_input,tokens_output,tokens}_total`、`openviking_{vlm,embedding,rerank}_call_duration_seconds`、`openviking_{vlm,embedding}_ingestion_tokens_total`、`openviking_embedding_{requests,errors}_total`、`openviking_embedding_latency_seconds`、`openviking_operation_tokens_total` | `*_requests_*` 為業務請求視角，`*_calls_*` 為模型呼叫視角；`aimd_window` 跟蹤模型自適應併發視窗；`operation_tokens_total` 需在查詢側跨 `token_type` 聚合求和 |
| 佇列、執行緒池與鎖 | `openviking_queue_{processed,errors}_total`、`openviking_queue_{pending,in_progress}`、`openviking_queue_{process,end_to_end}_duration_seconds`、`openviking_executor_{max_workers,threads,active_tasks,pending_tasks}`、`openviking_executor_{submitted,completed,failed}_total`、`openviking_lock_{active,waiting,stale}`、`openviking_lock_{conflicts,stale_leases_released,descendant_scans,redis_slow_acquisitions}_total`、`openviking_lock_{descendant_scan,redis_acquire}_duration_seconds` | 佇列 `outcome`：`success`/`failed`/`requeued`/`cancelled`/`exception`；Redis 鎖慢呼叫閾值 > 10ms |
| RAGFS 與多寫 | `openviking_ragfs_operation_{results_total,duration_seconds}`、`openviking_ragfs_cache_{requests,backend_fallbacks,operations,invalidations,errors}_total`、`openviking_ragfs_multiwrite_{background_tasks,pending_events,backend_lag_events,protocol_version,protocol_status}`、`openviking_ragfs_multiwrite_errors_total` | 無 `account_id`/`mount` 標籤；多寫跟蹤 `v2`、`migrating`/`stable` 與分割槽 lag |
| 任務、快取與會話 | `openviking_task_{pending,running,completed,failed,cancelling,cancelled}`、`openviking_cache_{hits,misses}_total`、`openviking_session_{lifecycle,archive}_total` | `task_type`、`level`、`account_id, action, status` |
| VikingBot 反饋 | `openviking_feedback_{sessions_scanned,responses,tracked_responses,responses_with_feedback,events,thumb_up,thumb_down}_total`、`openviking_feedback_{coverage,thumbs_up_rate,thumbs_down_rate,positive_feedback_rate,negative_feedback_rate,reask_rate,one_turn_resolution_rate}`、`openviking_feedback_channel_*` | 抓取時重算的快照 **Gauge**（直接查當前值，勿套 `rate()`）；對 `valid="0"` 配置告警 |
| 探針與加密 | `openviking_{service,api_key_manager,storage,model_provider,async_system,retrieval_backend}_readiness`、`openviking_component_{health,errors}`、`openviking_vikingdb_collection_{health,vectors}`、`openviking_encryption_{component_health,root_key_ready,kms_provider_ready}`、`openviking_encryption_{operations,bytes,auth_failed,key_derivation}_total` | `valid="1"` 最新有效 / `"0"` 過期回退；`model_provider_readiness` 僅校驗客戶端構造 |

## 可觀測性配置（`server.observability`）

修改配置後須重啟 `openviking-server`。使用 OTLP gRPC（`protocol: "grpc"`）時，`headers` 的 key 必須全小寫（如 `"x-byteapm-appkey"`）。

```json
{
  "server": {
    "observability": {
      "metrics": {
        "enabled": true,
        "account_dimension": {
          "enabled": true,
          "max_active_accounts": 100,
          "metric_allowlist": [
            "openviking_http_requests_total",
            "openviking_http_request_duration_seconds",
            "openviking_operation_requests_total",
            "openviking_operation_duration_seconds",
            "openviking_vlm_calls_total",
            "openviking_rerank_*"
          ]
        },
        "exporters": {
          "prometheus": { "enabled": true },
          "otel": {
            "enabled": false,
            "protocol": "grpc",
            "tls": { "insecure": true },
            "endpoint": "otel-collector:4317",
            "service_name": "openviking-server",
            "export_interval_ms": 10000,
            "headers": {}
          }
        }
      },
      "traces": {
        "enabled": false,
        "protocol": "grpc",
        "tls": { "insecure": true },
        "endpoint": "otel-collector:4317",
        "service_name": "openviking-server",
        "headers": {}
      },
      "logs": {
        "enabled": false,
        "protocol": "grpc",
        "tls": { "insecure": true },
        "endpoint": "otel-collector:4317",
        "service_name": "openviking-server",
        "headers": {}
      },
      "dump_body": {
        "enabled": false,
        "max_bytes": 4096
      },
      "usage_audit": {
        "enabled": true,
        "sqlite_path": null,
        "timezone": "local"
      }
    }
  }
}
```

- `dump_body`：將截斷後的 HTTP 請求/響應體掛到 trace span（預設關閉，可能包含敏感資訊）。
- `usage_audit`：預設開啟供 Web Studio 統計；多例項部署時請為每例項配置獨立本地 `sqlite_path`。
- **可選 JSONL 事件上報（`server.observability.reporting`）：** 預設關閉。開啟 `reporting.enabled: true` 並配置 `file_log.path` 後，後臺執行緒將空間/成員變更、`cost_bearer`、`source_task_ids`、`first_contributor_user_id` 等事件寫入輪轉 JSONL（不含正文、提示詞和金鑰；預設 `telemetry.queue_capacity: 1024`；`reporting.telemetry.deployment.account_id` 支援回退讀取環境變數 `OV_METRICS_ACCOUNT_ID`）。POSIX 下新建目錄/檔案預設許可權為 `0700`/`0600`（跨使用者採集可配共享組 + setgid 並顯式設為 `0750`/`0640`）。詳見[服務端配置](../../reference/config/server.md)。

## Prometheus 與 Grafana 接入

1. 在 `ov.conf` 中設定 `server.observability.metrics.enabled: true`，重啟服務並確認 `curl http://localhost:1933/metrics` 輸出 `openviking_*` 指標。
2. 啟動倉庫內建 Compose 示例（Prometheus 對映 `:30909`、Grafana 對映 `:13000`，預設帳號 `admin`/`admin`；僅本地使用時請將埠繫結至 `127.0.0.1`）：
   ```bash
   # 方案 A：OpenViking 監聽 0.0.0.0（容器內訪問 host.docker.internal）
   docker compose -f examples/grafana/docker-compose.yml up -d

   # 方案 B：Linux 本機迴環（host 網路，保持 OpenViking 監聽 127.0.0.1）
   docker compose -f examples/grafana/docker-compose.localhost.yml up -d
   ```
3. 按實際服務埠修改 `examples/grafana/prometheus.yml` 或 `prometheus.localhost.yml`（示例預設埠 `30300`，OpenViking 預設埠 `1933`），然後重啟 Prometheus：
   ```yaml
   scrape_configs:
     - job_name: openviking
       metrics_path: /metrics
       static_configs:
         - targets: ["127.0.0.1:1933"]
   ```
4. Compose 會自動配置 Prometheus 資料來源並載入 `examples/grafana/openviking_demo_dashboard.json`（效果參考：[grafana-demo-dashboard.png](/grafana-demo-dashboard.png)）及 `OpenViking - Feedback Baseline`。如需匯入 `examples/grafana/openviking_token_demo_dashboard.json`，請先安裝 `tim012432-calendarheatmap-panel` 外掛。

常用 PromQL 示例（Grafana Explore）：

```promql
# 按路由和狀態碼檢視 QPS
sum by (route, status) (rate(openviking_http_requests_total[5m]))

# P95 HTTP 延遲（必須保留 bucket_schema）
histogram_quantile(0.95, sum by (le, route, bucket_schema) (rate(openviking_http_request_duration_seconds_bucket[5m])))

# 佇列積壓與模型呼叫速率
openviking_queue_pending
rate(openviking_model_calls_total[5m])

# VikingBot 反饋覆蓋率（快照 Gauge，不要套 rate()）
openviking_feedback_coverage{valid="1"}

# 列出當前全部活躍 OpenViking 指標
{__name__=~"openviking_.*"}
```

## 離線本地 Trace 收集與排障

在離線環境或 `telemetry.summary` 不足以定位問題時，可將 OpenTelemetry Trace 寫入本地輪轉 JSONL 檔案：

```json
{
  "server": {
    "observability": {
      "traces": {
        "enabled": true,
        "protocol": "local",
        "service_name": "openviking-server",
        "local_path": "~/.openviking/logs/traces.jsonl",
        "local_rotation_mb": 40,
        "local_backup_count": 2
      }
    }
  }
}
```

重啟服務並復現問題，等待數秒（或優雅停止服務以刷盤），將 `~/.openviking/logs/traces.jsonl*` 連同 `trace_id`、復現時間段、步驟、版本和脫敏後的 `ov.conf` 一併提交給管理員。管理員可在具備 OTLP 訪問能力的原始碼環境執行上傳：

```bash
python tests/upload_offline_trace.py \
  --file /path/to/traces.jsonl \
  --config /path/to/otlp-upload-ov.conf
```

（僅上傳當前檔案可加 `--no-include-rotated`。）

### 常見監控排查

| 現象 | 檢查與處理 |
| --- | --- |
| `/metrics` 返回 `404 Prometheus metrics are disabled.` | 設定 `server.observability.metrics.enabled: true` 並重啟服務 |
| `/metrics` 正常但 Prometheus 查無資料 | 核對 `prometheus.yml` 中的埠/IP（Linux 容器訪問宿主機可將 `host.docker.internal` 換為宿主機 IP）並檢視 Prometheus 日誌 |
| 匯入 Dashboard 後面板為空 | 確認繫結的 Prometheus 資料來源無誤，在 Explore 驗證 `{__name__=~"openviking_.*"}`，並觸發對應介面產生初始樣本 |
| 探針或反饋指標出現 `valid="0"` | 採集重新整理失敗並回退到舊快照，請檢查服務端日誌與依賴連通性 |

## 相關文件

- [系統與運維 API](../../reference/api/system-and-ops.md) · [服務端配置參考](../../reference/config/server.md) · [常見問題](faq.md)
