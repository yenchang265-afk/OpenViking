---
description: 部署 OpenViking 上下文 API（嵌入 Server、Docker Compose、Helm 或獨立部署），配置 Redis 多副本、觀測日誌與排障速查。
---

# OpenViking 上下文 API 運維與排障

面向運維人員，覆蓋部署、反代、管理金鑰與加密、Redis 多副本、觀測與排障。完整欄位見[閘道器配置參考](../../reference/config/gateway.md)，介面見[閘道器管理 API](../../reference/api/gateway.md)。

## 環境要求與部署方式 {#deployment-options}

- **認證與版本**：OpenViking 須為 `api_key` 或本地 dev（不支援 `trusted`）；獨立形態要求 Server **0.4.16+**（金鑰封存需 **0.5.7+**）；多副本 Redis 需 `openviking[expiry]`（映象已預裝），可選 `openviking[gateway-fast]`。

| 形態 | 適用場景 | 啟動方式 | 預設地址 |
| --- | --- | --- | --- |
| **嵌入 Server** | 自建 Server，免額外程序 | `ov.conf` 設 `gateway.enabled: true` | `http://127.0.0.1:1933/context` |
| **獨立執行** | 對接已有或雲端 OpenViking | `openviking-gateway init` → `openviking-gateway` | `http://127.0.0.1:1935/context` |

## 嵌入部署 {#embedded-deployment}

### 在 OpenViking Server 中啟用 {#enable-it-in-the-server}

預設關閉，任選一種開啟（資料存 `<storage.workspace>/gateway`）：
1. **CLI 嚮導**：`openviking-server init` 開啟同埠閘道器並重啟。
2. **配置檔案**：`ov.conf` 加 `{"gateway": {"enabled": true, "management_key": "<management-key>"}}` 並重啟。
3. **Studio**：API Key 模式下 `root` 點 **上下文 API → 開啟閘道器**（需單 worker 且 `ov.conf` 可寫）。

API Key 模式下，嚮導和 Studio 會在沒有[管理金鑰](#gateway-management-key)時自動生成一把，僅展示一次。本地 dev 模式無需金鑰。

### Docker Compose {#docker-compose}

在 `.env` 設 `OPENVIKING_GATEWAY_ENABLED=true` 和 `OPENVIKING_GATEWAY_MANAGEMENT_KEY`（按需加 `OPENVIKING_PUBLIC_BASE_URL`），執行 `docker compose up -d`（改 `.env` 須用 `up -d` 而非 `restart`）。

### 嵌入 Helm Chart {#embedded-helm}

`deploy/helm/openviking` 保持 `replicaCount: 1` 並啟用（加密繼承 `config.encryption`，詳見 [Helm README](https://github.com/volcengine/OpenViking/blob/main/deploy/helm/README.md#openviking-context-api)）：

```bash
kubectl create secret generic openviking-gateway \
  --from-literal=management-key="$(openssl rand -base64 32)"
```

```yaml
gateway:
  enabled: true
  existingSecret: openviking-gateway
config:
  gateway:
    public_url: https://ov.example.com
```

## 獨立部署 {#standalone-deployment}

### 初始化、配置與啟動檢查 {#standalone-init}

執行 `openviking-gateway init` 寫入 `~/.openviking/gateway.conf`（`OPENVIKING_GATEWAY_*` 環境變數可覆蓋任意欄位），再啟動 `openviking-gateway`（支援 `--config`），隨後登入 `/studio/` 手動新增上游：

```json
{
  "openviking_url": "https://ov.example.com",
  "host": "127.0.0.1",
  "port": 1935,
  "management_key": "<management-key>"
}
```

容器執行（`--no-healthcheck` 關閉 1933 探針，改探 `1935/health`）：

```bash
docker run -d --no-healthcheck -p 1935:1935 \
  -v "$PWD/gateway.conf:/etc/openviking/gateway.conf:ro" \
  -v gateway-data:/app/.openviking \
  ghcr.io/volcengine/openviking:'<gateway-image-tag>' openviking-gateway
```

啟動檢查：Redis `PING` 失敗直接退出；拒絕 `trusted` 認證；繫結公網地址時會退避探測 OpenViking 至確認 `api_key` 模式才開埠（K8s 留足 `startupProbe`）。

### 獨立 Helm Chart（`deploy/helm/openviking-gateway`） {#standalone-helm}

```bash
kubectl create secret generic gateway-credentials \
  --from-literal=management-key="$(openssl rand -base64 32)"
helm upgrade --install gateway ./deploy/helm/openviking-gateway \
  --set-string image.tag='<gateway-image-tag>' \
  --set-string existingSecret=gateway-credentials \
  --set-string config.openviking_url=https://ov.example.com
```

- **儲存**：預設單副本 SQLite + PVC（擴容前須將 **kernel 與 management 均切 Redis**）。
- **Secret**：`existingSecret` 支援 `management-key`、`redis-password`、`root-key`；上游金鑰在 `config` 寫 `$VAR` 經 `extraEnv` 注入。
- **網路**：Service 80 → 1935（不自動建 Ingress），可選 `networkPolicy.enabled`。

## 路由、反向代理與對外地址 {#reverse-proxy}

將整站轉發至 Server（1933）或獨立閘道器（1935），無需路徑分流，並配置 **`public_url`**（不含 `/context`）。按路徑分流的反代須轉發 `/context`，上傳和下載連結固定使用該字首：

```caddyfile
ov.example.com {
    reverse_proxy 127.0.0.1:1933 {
        flush_interval -1
    }
}
```

反代必須滿足 4 條（見[加密與公網訪問](../../operate/security/encryption-and-proxy.md)）：**關閉響應緩衝**（流式 15 秒心跳）、**請求體 ≥ 256 MiB**、**讀取超時 ≥ 600 秒**、**對 `/context/uploads` 和 `/context/downloads` 剝離日誌查詢串**。

## 金鑰、管理金鑰與加密 {#keys-and-encryption}

### 閘道器管理金鑰 {#gateway-management-key}

修改上游與上下文配置（含匯入 OpenViking 模型配置）須在 `X-OpenViking-Gateway-Management-Key` 中攜帶這把部署級金鑰，`root` 和管理員也不例外。**未設管理金鑰時，上游與上下文配置對所有人只讀**。唯一例外是本地 dev 模式的 OpenViking 服務，無需金鑰。

- **設定方式**：通過 `init`、`management_key`、`OPENVIKING_GATEWAY_MANAGEMENT_KEY` 或 Helm Secret 設定，至少 32 字元（如 `openssl rand -base64 32`），重啟生效。輪換不影響已簽發金鑰。
- **無需金鑰**：模型請求、簽發金鑰、檢視日誌，以及 `management_api: false` 的部署。

### 加密 {#encryption}

複用 OpenViking 加密引擎保護儲存中的憑據與對話狀態：嵌入形態繼承 `ov.conf` 的 `encryption`；獨立形態在 `gateway.conf` 配置相同結構。

- 多副本須在所有 Pod 只讀掛載**同一份** `root-key`（`local` 生成十六進位制文本 `openssl rand -hex 32`；`volcengine_kms` 先本地生成密文檔案再入 Secret；Vault 無需掛載）。
- 開啟平滑相容歷史明文；**關閉加密或丟失根金鑰會導致既有密文不可讀**。

## 擴充套件：SQLite 與 Redis 多副本 {#scaling}

SQLite 僅限單機單部署；K8s 建議保持 `workers: 1` 擴 Pod 副本。

### Redis 多副本配置與記憶體策略 {#redis-multi-replica}

獨立多副本必須將 `storage.kernel` 與 `storage.management` **均設為 `redis`** 並共用 `key_prefix` 與只讀根金鑰：

```yaml
replicaCount: 2
existingSecret: gateway-credentials
config:
  storage:
    kernel: redis
    management: redis
    key_prefix: "ovgw:"
    redis:
      mode: standalone
      endpoints: ["redis://redis:6379"]
      password_env: OPENVIKING_GATEWAY_REDIS_PASSWORD
```

- **高可用與過載**：支援 `standalone`/`cluster`（TLS 用 `rediss://`）；Redis 異常返 `503 store_unavailable`（`Retry-After: 1`、`X-OpenViking-Upstream-Attempted: 0`）；配 `max_inflight_requests` 防過載（`503 gateway_overloaded`）；`terminationGracePeriodSeconds` 設 `15 + 最長流 + 30`（預設 660 秒）；配置變更 2 秒內跨副本同步。
- **專用 Redis 策略**（勿與 `expiry_redis_host` 共用）：設 `maxmemory-policy volatile-lru` 與 `appendonly yes`——**絕不能用 `allkeys-*`**（會驅逐無 TTL 的金鑰與配置）。

### 無管理面模式與前置服務整合約定 {#host-integration-contract}

前置服務後按金鑰隔離部署：`management_api: false`、`openviking_keys: true`、`tenancy: key`、`default_upstreams`、`request_log_sink: stdout`。

| 方向 | 關鍵請求/響應頭 | 說明 |
| --- | --- | --- |
| **前置 → 閘道器** | `Authorization: Bearer`、`X-OpenViking-Upstream-URL`、`X-OpenViking-Upstream-Key`、`X-OpenViking-Request-Id`；開啟 `trusted_host_headers: true` 時還有 `X-OpenViking-Resource-Id`、`X-OpenViking-Request-Source`、`X-OpenViking-Probe` | 轉發上游前自動剝離全部 `X-OpenViking-*` |
| **閘道器 → 前置** | `X-OpenViking-Request-Id`、`X-OpenViking-Degraded`、`X-OpenViking-Error-Reason`、`X-OpenViking-Error-Origin`、`X-OpenViking-Upstream-Attempted`、`X-OpenViking-Upstream-Id`（作出響應的上游，百分號編碼） | **僅** `Upstream-Attempted: 0` 可安全重試；無 `Error-Reason` 的非 2xx 來自服務商 |

開啟 `trusted_host_headers: true` 後，`X-OpenViking-Resource-Id` 還用於隔離 OpenViking 熔斷、工具列表與封存快取，一個閘道器可服務多個 OpenViking；`X-OpenViking-Probe: true` 使請求成為普通模型呼叫，不新增也不儲存任何內容。閘道器無法分辨這些請求頭由誰設定：須用網路策略只放行前置服務，並由前置服務覆蓋或刪除客戶端發來的同名請求頭。

### 前置服務下發上游與配置 {#host-routing}

開啟 `host_routing: true`（要求 `trusted_host_headers: true` 且 `management_api: false`）後，前置服務可隨每個請求下發上游與配置欄位，無需儲存在閘道器：

| 請求頭 | 值 |
| --- | --- |
| `X-OpenViking-Upstreams` | JSON 陣列，最多 16 項、8,192 位元組，每項為[上游欄位](../../reference/config/gateway.md#upstream-settings)加唯一 `id`（`[A-Za-z0-9._:-]{1,128}`）與 `api_key`，`auth_mode` 僅限 `managed`。取代已儲存的上游和預設上游，並忽略 `X-OpenViking-Upstream-URL` |
| `X-OpenViking-Profile` | JSON 物件，最多 2,048 位元組，內容為[配置欄位](../../reference/config/gateway.md#context-profile-settings)，替換請求所用配置的同名欄位；允許時 `X-OpenViking-Context` 仍在其上生效 |

```text
X-OpenViking-Upstreams: [{"id":"svc-a.chat","protocol":"chat","base_url":"https://models.example.com/v1","api_key":"<provider-key>","models":["example-model"],"priority":1,"failover":true}]
X-OpenViking-Profile: {"max_tokens":3000,"client_overrides":false}
```

對話和已儲存的 Responses 按 `id` 固定上游，同一上游須始終使用同一 `id`。請求頭無效時返回 `400 host_upstreams_invalid` / `host_profile_invalid`，最多指出欄位名。下發的金鑰僅用於本次請求，絕不儲存、記錄或返回。使用前可呼叫[前置服務上游檢查](../../reference/api/gateway.md#host-upstream-checks)測試上游。

> **警告**：閘道器直接採信這兩個請求頭，且 `/context/host/` 無需憑證。須用網路策略只放行前置服務；前置服務須刪除客戶端發來的這兩個請求頭，且不轉發 `/context/host/` 及舊字首的 `/gateway/host/`；地址由使用者填寫時須設定 `upstream_egress: public`。

### 上游地址限制 {#upstream-egress}

預設允許連線任意上游地址。`upstream_egress: public` 要求 HTTPS，並拒絕私有、迴環、鏈路本地（含雲後設資料）與保留地址：儲存上游、載入 `default_upstreams` 時檢查，建立連線時再檢查全部 DNS 解析結果（`upstream_address_blocked`）。可信服務商使用內網 DNS 時，將其完整域名加入 `upstream_egress_exempt_hosts`，如 `["ark.cn-beijing.volces.com"]`；列出的域名可解析到任意地址，因此只列 DNS 由你控制的域名。`openviking_url` 不受限制。

## 觀測、日誌輪轉與狀態行 {#monitoring}

通過 `request_log_sink` 選擇後設資料日誌去向（不匯出 Prometheus 指標）：
- **`store`（預設）**：供 Studio 概覽與請求日誌查詢。
- **`stdout`**：每請求輸出一行 JSON（無正文/憑據，不進 Studio）。
- **`file`**：非同步寫 `request_log_path`，預設每小時輪轉、保留 168 份（`requests.jsonl.YYYY-MM-DD_HH`，**僅限單 worker**，K8s 路徑含 `$HOSTNAME`）。

開啟 `snapshot_interval_seconds: 60` 按週期輸出狀態行，建議告警：`store_unavailable`、`upstream_timeout`/`unreachable`、`openviking.state != ok`、`rejected_overload`、`records_dropped`、`capture.failed` 及**首次呼叫快取命中率**驟降。

## 升級與遷移 {#upgrades}

- **順序**：獨立部署先升 OpenViking Server（≥ `0.4.16`）；啟用 `prices`/`currency`/`failover` 前先升齊所有閘道器副本。
- **切換儲存與止損**：SQLite 切 Redis 需重建上游、配置與 `ovgw_` 金鑰；緊急止損可移除代理路由或縮容為 0。
- **舊版遷移**：從舊版 sidecar / 0.5 遷移先備份，執行 `openviking-server init` → **Update Context API** 清理廢棄欄位並切客戶端至 `/context` 路徑，首次啟動保留舊加密金鑰完成轉換。

## 排障速查 {#troubleshooting}

優先看三處：Studio **概覽 → OpenViking** 卡片、篩選**異常**的**請求日誌**、Server/閘道器日誌。呼叫方也可[在回覆中取得診斷資訊](connect-clients.md#response-diagnostics)。

### 啟動失敗與 Studio 設定卡片 {#startup-and-studio}

| 現象 / 日誌 | 原因與處理 |
| --- | --- |
| `management_key must resolve to at least 32 characters` | 管理金鑰不足 32 字元或 `$VAR` 未匯出 |
| `Gateway data is encrypted` / `holds data encrypted by ... 0.5` | 恢復原加密配置與根金鑰（0.5 遷移首次啟動需帶舊金鑰） |
| `does not support trusted authentication` / 探測失敗 | OpenViking 須為 `api_key` 模式且可達，或獨立閘道器改綁 `127.0.0.1` |
| `host_routing requires trusted_host_headers: true and management_api: false` | 按要求設定這兩項，或關閉 [`host_routing`](#host-routing) |
| Studio 提示**未開啟閘道器（404）** / **金鑰無效（401）** | 開 `gateway.enabled: true` 重啟，或更新連線金鑰 / `openviking_url` |
| 上游/配置只讀（`management_key_required`） | 點**輸入閘道器管理金鑰**解鎖 |
| 上游/配置只讀（`management_key_not_configured`） | 設定[管理金鑰](#gateway-management-key)並重啟 |

### 簽發金鑰與客戶端/上游錯誤 {#key-and-request-errors}

| 狀態碼 / 原因 | 處理 |
| --- | --- |
| `user_key_unreadable` / `root_key_not_allowed` | 手動貼上非 `root` 使用者金鑰 |
| 401 `gateway_key_invalid` / `upstream_key_missing` | 重籤或修正閘道器金鑰；透傳上游補 `X-OpenViking-Upstream-Key` |
| 403 `oauth_credential_unsupported` / `coding_plan_disabled` | 換 API Key（拒 Claude 訂閱）或在 Studio 放行 Coding Plan |
| 403 `model_not_allowed` / `upstream_url_not_allowed` / 404 `no_matching_upstream` | 核對允許模型、協議、已啟用上游與 `X-OpenViking-Upstream-URL` |
| 400 `peer_invalid` / `context_override_invalid` / 403 `context_override_not_allowed` | 核對請求頭格式與配置 `client_overrides` 開關 |
| 400 `host_upstreams_invalid` / `host_profile_invalid` | 修正前置服務下發的請求頭，見[前置服務下發上游與配置](#host-routing) |
| 403 `upstream_address_blocked` | 改用 HTTPS 公網地址，或豁免可信的內網 DNS 域名，見[上游地址限制](#upstream-egress) |
| 503 `secret_seal_failed` / 502 `secret_unseal_failed` | 見[金鑰封存](overview.md#sealing-errors) |
| 413 `body_too_large` / 426 | 查 `max_body_bytes`（256 MiB）與反代上限；426 為 Codex 自動回退 HTTP 屬正常 |
| 503 `gateway_overloaded` / `store_unavailable` | 達併發上限或 Redis 異常，按 `Retry-After` 重試 |
| 504 `upstream_timeout` / 502 `upstream_unreachable` | 在上游點**測試**或調大 `upstream_timeout_seconds` |

### OpenViking 異常、未補充記憶與對話未儲存 {#memory-and-saving-issues}

| 現象 | 排查方向 |
| --- | --- |
| OpenViking 不可達 / 熔斷（`openviking_circuit_open`） | 模型照常無記憶轉發；調 `openviking_budget_seconds` 或恢復 OpenViking |
| 未補充記憶（`empty` / `disabled` / `budget` / `plugin_present`） | 新使用者未提取屬正常；查召回開關、預算（≥ 64 Token）或是否因原生外掛自動退讓 |
| 看不到會話或未提取記憶 | 查**儲存**列原因碼；以金鑰所屬使用者看**會話**頁；等待**空閒提交時間**（`openviking_auto_commit` 須服務端開 `memory.session_auto_commit.enabled`） |

### 快取命中率、壓縮、檔案連結與降級標記 {#cache-compaction-and-degraded}

| 現象 | 排查方向 |
| --- | --- |
| 首次快取命中率下降 | 查 `upstream_changed`、`ark_cache_parameters_changed`、系統提示詞含動態時間戳或中轉丟棄快取欄位 |
| 壓縮失敗（`compaction_failed`） | 在上游配真實**上下文視窗**；`summary_incomplete` 調大摘要上限，`still_over_threshold` 調小摘要上限，失敗後冷卻 60 秒 |
| 檔案上傳/下載失敗 | 配可達 `public_url` 並反代 `/context/uploads`、`/context/downloads`（或改 `mcp_file_links: direct`） |
| 其他降級標記 | `memory_store_failure` 查儲存、`unsafe_json` 原樣透傳、`hidden_tool_loop_failed` 查工具超時與上游日誌 |

### Redis 不可用 {#redis-unavailable}

啟動失敗核對 `endpoints`、TLS、密碼與 `openviking[expiry]`；執行時故障會在 `connect_timeout_ms + command_timeout_ms` 內對新鑑權返 `503 store_unavailable`（已鑑權請求降級為 `memory_store_failure`，`/health` 不因此失敗）。

## 下一步 {#next-steps}

- [閘道器配置參考](../../reference/config/gateway.md) · [閘道器管理 API](../../reference/api/gateway.md) · [在 Studio 中管理閘道器](studio-management.md)
