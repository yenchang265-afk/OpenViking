---
description: 查詢 OpenViking 上下文 API 的配置欄位、環境變數、儲存後端、上下文配置項與上游設定。
---

# OpenViking 上下文 API 配置

本參考涵蓋嵌入模式（`ov.conf` 中的 `gateway` 段）與獨立模式（`gateway.conf`）的全部閘道器欄位、環境變數覆蓋規則、上下文配置欄位與上游設定。概念說明和 Studio 操作見[閘道器概覽](../../agents/gateway/overview.md)、[Studio 閘道器管理](../../agents/gateway/studio-management.md)與[閘道器運維](../../agents/gateway/operations.md)。

> **完整 JSON Schema**：獨立閘道器見 [`gateway.conf.schema.json`](/schemas/gateway.conf.schema.json)（嵌入模式見 [`ov.conf.schema.json`](/schemas/ov.conf.schema.json) 的 `gateway` 段），均由 Pydantic 模型自動匯出並受 CI 校驗。請通過編輯器 `json.schemas` 關聯，不要在 `gateway.conf` 內聯寫入 `"$schema"`。

## 配置檔案與位置 {#configuration-reference}

嵌入閘道器與獨立閘道器共用絕大部分欄位，區別僅在檔案位置和初始化命令（僅適用於單一形態的欄位在下方[閘道器欄位](#gateway-fields)中標註「僅嵌入」/「僅獨立」）：

| | 嵌入 | 獨立 |
| --- | --- | --- |
| 檔案 | `ov.conf` 的 `gateway` 段 | `gateway.conf` 根層，無 `gateway` 外層包裹 |
| 生成命令 | `openviking-server init` | `openviking-gateway init` |
| 讀取路徑 | Server 自身的 `ov.conf` | `--config` 或 `OPENVIKING_GATEWAY_CONFIG_FILE`（須存在）；否則依次讀取 `~/.openviking/gateway.conf`、`/etc/openviking/gateway.conf` |
| 監聽與程序 | 跟隨 Server | 由 `host`、`port`、`workers` 欄位指定 |

`OPENVIKING_CONFIG_FILE` 僅用於選擇 Server 的 `ov.conf`，不會影響獨立閘道器。

## 閘道器欄位 {#gateway-fields}

尚未配置帳號前直接路由 OpenViking 金鑰的獨立 `gateway.conf` 示例：

```json
{
  "openviking_url": "http://openviking:1933",
  "management_key": "$GATEWAY_MANAGEMENT_KEY",
  "openviking_keys": true,
  "default_upstreams": {
    "ark-chat": {
      "name": "Ark Chat",
      "protocol": "chat",
      "base_url": "https://ark.cn-beijing.volces.com/api/v3",
      "api_key": "$ARK_API_KEY",
      "models": ["your-model-id"]
    }
  },
  "default_profile": { "max_tokens": 2400 }
}
```

<table class="ov-grouped-table">
  <thead>
    <tr><th>分組</th><th>欄位</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-group" rowspan="8">監聽與公網</td>
      <td class="ov-key"><code>enabled</code></td>
      <td class="ov-def"><code>false</code></td>
      <td>（僅嵌入）在 <code>openviking-server</code> 中開啟閘道器</td>
    </tr>
    <tr>
      <td class="ov-key"><code>openviking_url</code></td>
      <td class="ov-def">必填</td>
      <td>（僅獨立）OpenViking Server 的 HTTP(S) 地址</td>
    </tr>
    <tr>
      <td class="ov-key"><code>host</code> / <code>port</code></td>
      <td class="ov-def"><code>127.0.0.1:1935</code></td>
      <td>（僅獨立）監聽地址與埠（<code>1</code>–<code>65535</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>workers</code></td>
      <td class="ov-def"><code>1</code></td>
      <td>（僅獨立）worker 程序數（<code>1</code>–<code>64</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>keep_alive_seconds</code></td>
      <td class="ov-def"><code>75</code></td>
      <td>（僅獨立）空閒 HTTP 連線保活秒數（<code>&gt; 0</code>），應大於上游 LB 後端空閒超時</td>
    </tr>
    <tr>
      <td class="ov-key"><code>public_url</code></td>
      <td class="ov-def">空</td>
      <td>不帶 <code>/context</code> 的對外地址（自動拼接）；為空時嵌入閘道器沿用 <code>server.public_base_url</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>mcp_file_links</code></td>
      <td class="ov-def"><code>"proxy"</code></td>
      <td><code>"proxy"</code> 改寫到 <code>public_url/context/{uploads,downloads}</code>；<code>"direct"</code> 透傳服務端連結</td>
    </tr>
    <tr>
      <td class="ov-key"><code>min_server_version</code></td>
      <td class="ov-def"><code>"0.4.16"</code></td>
      <td>獨立閘道器要求的最低 OpenViking Server 版本</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="3">儲存與加密</td>
      <td class="ov-key"><code>storage_path</code></td>
      <td class="ov-def"><code>~/.openviking/gateway</code></td>
      <td>本地 SQLite 儲存目錄</td>
    </tr>
    <tr>
      <td class="ov-key"><code>storage</code></td>
      <td class="ov-def">均為 <code>sqlite</code></td>
      <td>分別選擇 <code>kernel</code> / <code>management</code> 後端並共用 Redis（見下文儲存後端）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>encryption</code></td>
      <td class="ov-def">明文</td>
      <td>（僅獨立）同 <code>ov.conf</code> <code>encryption</code> 段；嵌入閘道器沿用服務端配置</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="6">鑑權與預設路由</td>
      <td class="ov-key"><code>management_api</code></td>
      <td class="ov-def"><code>true</code></td>
      <td>註冊閘道器管理路由；關閉時同步移除獨立閘道器管理代理與 Studio，保留模型路由與 <code>/health</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>management_key</code></td>
      <td class="ov-def">空</td>
      <td>修改上游與上下文配置所需的金鑰（不少於 32 字元），見<a href="../../agents/gateway/operations#gateway-management-key">閘道器管理金鑰</a></td>
    </tr>
    <tr>
      <td class="ov-key"><code>openviking_keys</code></td>
      <td class="ov-def"><code>false</code></td>
      <td>允許直接使用 OpenViking 使用者 API Key 訪問閘道器（沿用帳號預設配置與已啟用上游）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>tenancy</code></td>
      <td class="ov-def"><code>"account"</code></td>
      <td><code>"account"</code> 或 <code>"key"</code>；<code>"key"</code> 要求 <code>management_api: false</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>default_upstreams</code></td>
      <td class="ov-def"><code>{}</code></td>
      <td>帳號未配置上游時供 OpenViking 金鑰使用的預設上游對映（穩定 ID → 上游設定）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>default_profile</code></td>
      <td class="ov-def">內建預設</td>
      <td>帳號無 <code>default</code> 配置時的回退上下文配置（亦用於嵌入 <code>dev</code> 模式初始化）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="4">會話與規則</td>
      <td class="ov-key"><code>session_ttl_seconds</code></td>
      <td class="ov-def"><code>86400</code>（1 天）</td>
      <td>對話、OpenViking 金鑰與使用者記錄的閒置過期秒數（<code>&gt;= 3600</code>，使用期間自動續期）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>response_ttl_seconds</code></td>
      <td class="ov-def"><code>2592000</code>（30 天）</td>
      <td>Responses 響應 ID 與上游對映的保留秒數（<code>&gt;= 60</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>openviking_auto_commit</code></td>
      <td class="ov-def"><code>false</code></td>
      <td>將儲存對話提交交給 OpenViking 自動提交（空閒提交需服務端開啟 <code>memory.session_auto_commit.enabled</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>client_rules</code></td>
      <td class="ov-def"><code>{}</code></td>
      <td>增刪內建輔助請求、噪聲文本與外掛檢測規則（見下文客戶端規則）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="10">日誌與觀測</td>
      <td class="ov-key"><code>log_path</code></td>
      <td class="ov-def">空</td>
      <td>（僅獨立）應用日誌寫入輪轉檔案（256 MiB × 4，替代 stderr；須 <code>workers: 1</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>request_log_sink</code></td>
      <td class="ov-def"><code>"store"</code></td>
      <td><code>"store"</code>（儲存）、<code>"stdout"</code>（JSONL）或 <code>"file"</code>（輪轉檔案，須單 worker）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>request_log_path</code></td>
      <td class="ov-def">空</td>
      <td><code>request_log_sink: "file"</code> 時必填的目標檔案路徑</td>
    </tr>
    <tr>
      <td class="ov-key"><code>request_log_rotation_interval_hours</code></td>
      <td class="ov-def"><code>1</code></td>
      <td><code>"file"</code> 輸出按小時輪轉間隔（<code>&gt;= 1</code>，按起始 UTC 小時命名）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>request_log_backup_count</code></td>
      <td class="ov-def"><code>168</code></td>
      <td><code>"file"</code> 輸出保留歷史檔案數（<code>0</code> 全部保留）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>request_log_limit</code></td>
      <td class="ov-def"><code>10000</code></td>
      <td>概覽讀取上限及 Redis 單帳號保留條數（SQLite 不按條數裁剪；Redis 每萬條約 10 MB）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>log_retention_days</code></td>
      <td class="ov-def"><code>30</code></td>
      <td>儲存中請求日誌保留天數（<code>&gt;= 1</code>；stdout/file 由採集器管理）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>snapshot_interval_seconds</code> / <code>trusted_host_headers</code></td>
      <td class="ov-def"><code>0</code> / <code>false</code></td>
      <td>程序計數狀態行輸出間隔（<code>0</code> 關閉）；記錄可信前置服務傳入的 <code>X-OpenViking-{Resource-Id,Request-Source}</code>，按資源隔離狀態，並採納 <code>X-OpenViking-Probe</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>host_routing</code></td>
      <td class="ov-def"><code>false</code></td>
      <td>由可信前置服務隨請求下發上游與配置欄位，見<a href="../../agents/gateway/operations#host-routing">前置服務下發上游與配置</a></td>
    </tr>
    <tr>
      <td class="ov-key"><code>response_diagnostics</code></td>
      <td class="ov-def"><code>false</code></td>
      <td>允許呼叫方傳送 <code>X-OpenViking-Diagnostics: 1</code>，在回覆中取得診斷資訊（含上游 ID、模型、工具引數與結果），見<a href="../../agents/gateway/connect-clients#response-diagnostics">在回覆中返回診斷資訊</a></td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="11">超時、熔斷與限流</td>
      <td class="ov-key"><code>max_body_bytes</code></td>
      <td class="ov-def"><code>268435456</code></td>
      <td>請求體與上傳大小位元組上限（256 MiB，<code>&gt;= 1024</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>max_inflight_requests</code></td>
      <td class="ov-def"><code>0</code>（不限）</td>
      <td>單程序併發模型請求上限，超出返回 HTTP <code>503 gateway_overloaded</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>upstream_timeout_seconds</code></td>
      <td class="ov-def"><code>600</code></td>
      <td>等待上游首包及後續分塊秒數（<code>&gt; 0</code>），超時返回 <code>504 upstream_timeout</code> 或流錯誤</td>
    </tr>
    <tr>
      <td class="ov-key"><code>upstream_egress</code></td>
      <td class="ov-def"><code>"any"</code></td>
      <td><code>"public"</code> 將模型上游限制為 HTTPS 公網地址，見<a href="../../agents/gateway/operations#upstream-egress">上游地址限制</a></td>
    </tr>
    <tr>
      <td class="ov-key"><code>upstream_egress_exempt_hosts</code></td>
      <td class="ov-def"><code>[]</code></td>
      <td><code>"public"</code> 下允許解析到非公網地址的完整域名（不接受 IP、萬用字元、URL 或埠）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>prepare_timeout_seconds</code></td>
      <td class="ov-def"><code>0</code>（不限）</td>
      <td>上下文準備最長秒數，超時後不帶記憶轉發並標記 <code>prepare_timeout</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>summary_timeout_seconds</code></td>
      <td class="ov-def"><code>0</code></td>
      <td>單次壓縮摘要呼叫總超時（<code>0</code> 沿用 <code>upstream_timeout_seconds</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>openviking_budget_seconds</code></td>
      <td class="ov-def"><code>0</code></td>
      <td>單請求內鑑權、召回、畫像和工具列表共享截止秒數（<code>0</code> 用各自超時）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>openviking_breaker_failures</code></td>
      <td class="ov-def"><code>0</code>（關閉）</td>
      <td>單帳號（或可信資源 ID）OpenViking 連續無應答達到此次數後熔斷</td>
    </tr>
    <tr>
      <td class="ov-key"><code>openviking_breaker_seconds</code></td>
      <td class="ov-def"><code>30</code></td>
      <td>熔斷後跳過 OpenViking 呼叫的冷卻秒數（<code>&gt; 0</code>），期滿發試探呼叫</td>
    </tr>
    <tr>
      <td class="ov-key"><code>health_interval_seconds</code></td>
      <td class="ov-def"><code>60</code></td>
      <td>OpenViking 健康檢查間隔秒數（<code>&gt;= 1</code>）</td>
    </tr>
  </tbody>
</table>

## 儲存後端 {#storage}

預設使用本地 SQLite，無外部依賴。`storage.kernel` 與 `storage.management` 可分別選擇 `"sqlite"` 或 `"redis"`；選用 Redis 時共用一個由 `storage.redis` 配置的客戶端（非官方映象環境需 `pip install "openviking[expiry]"`）。閘道器 CI 覆蓋 Redis 單機與 Cluster；Sentinel 配置可通過校驗但不在閘道器 CI 覆蓋範圍內。

```json
{
  "storage": {
    "kernel": "redis",
    "management": "redis",
    "key_prefix": "ovgw:",
    "redis": {
      "mode": "standalone",
      "endpoints": ["rediss://redis.example.com:6379"],
      "username": "gateway",
      "password_env": "OPENVIKING_GATEWAY_REDIS_PASSWORD",
      "pool_size": 32,
      "command_timeout_ms": 5000
    }
  },
  "session_ttl_seconds": 604800
}
```

- `OPENVIKING_GATEWAY_STORAGE` 接受同一 `storage` 物件的 JSON 字串。
- `key_prefix` 預設 `"ovgw:"`，不可包含 `{`、`}`、`*`、`?`、`[`、`]`、`\`，所有鍵均以 `<key_prefix>v1:` 開頭；不同部署請使用不同字首。
- `storage.redis` 複用 OpenViking 的 `RedisCacheConfig` 欄位（`mode`、`endpoints`、`username`、`password_env`、`db`、`pool_size`、`connect_timeout_ms`、`command_timeout_ms`、`tls_insecure_skip_verify` 與 Sentinel 欄位）。`command_timeout_ms` 預設 `5000`（`> 0`）；`default_ttl_seconds` 不控制閘道器資料保留期。
- Cluster 模式設 `mode: "cluster"`、多種子節點與 `db: 0`。TLS 使用 `rediss://`，私有 CA 通過 `SSL_CERT_FILE` 指定。請為閘道器準備獨立 Redis 例項，啟用 `volatile-lru` 驅逐與 AOF；詳見[閘道器運維](../../agents/gateway/operations.md)。

建立最小許可權 Redis ACL 使用者（Cluster 必須在**每個節點**分別執行，ACL 不自動同步）：

```bash
redis-cli ACL SETUSER gateway reset on '>replace-with-secret' '~ovgw:*' \
  +@read +@write +@scripting +@connection +@transaction +ping +time +scan +unlink
```

Cluster 模式另需授予 `'+cluster|slots' '+cluster|shards'`。Lua 指令碼依賴 `+time`。應用命令遇連線錯誤不會自動重試，避免重複寫入。

## 環境變數 {#environment-variables}

兩種部署形態下，所有閘道器欄位均可通過 `OPENVIKING_GATEWAY_<大寫欄位名>` 覆蓋：

```bash
OPENVIKING_GATEWAY_OPENVIKING_URL=http://openviking:1933
OPENVIKING_GATEWAY_PUBLIC_URL=https://ov.example.com
OPENVIKING_GATEWAY_MANAGEMENT_KEY='<management-key>'
```

- **環境變數優先於配置檔案。** 非空值覆蓋檔案，空值視作未設定。
- 以 `tcp://` 或 `udp://` 開頭的值自動忽略，避免 Kubernetes Service 自動注入的變數（如 `OPENVIKING_GATEWAY_PORT=tcp://...`）誤覆蓋配置。
- 檔案中的值亦可使用 `"$VAR"` 引用環境變數；`encryption` 塊僅支援寫在配置檔案中。
- 物件類欄位（`client_rules`、`storage`、`default_upstreams`、`default_profile`）傳入整段 JSON（如 `OPENVIKING_GATEWAY_DEFAULT_PROFILE='{"max_tokens":2400}'`），`upstream_egress_exempt_hosts` 傳入 JSON 陣列。

## 校驗規則 {#validation}

| 物件 | 規則 |
| --- | --- |
| `openviking_url`、`public_url` | 須為 HTTP(S)，不含憑據、查詢引數與 fragment |
| 上游 `base_url` | 按[Studio 閘道器管理](../../agents/gateway/studio-management.md)中的上游端點規則校驗 |
| `management_key` | 展開 `$VAR` 後不少於 32 個字元；無法解析的 `$VAR` 直接報錯 |
| `tenancy` | `"key"` 要求 `management_api: false`；`openviking_keys` 關閉時不生效 |
| `host_routing` | 要求 `trusted_host_headers: true` 且 `management_api: false` |
| `upstream_egress` | 為 `"public"` 時，`default_upstreams` 各項須使用 HTTPS，且不得為非公網 IP |
| `client_rules` | 新增模式須為合法 Python 正則；新增標籤以英文字母開頭，僅含字母、數字、`_`、`.`、`:`、`-` |
| 未知欄位 | 校驗失敗 |
| 已刪除欄位 | 忽略並輸出啟動警告：`encryption_key_env`、`session_ttl_days`、`capture_concurrency`、`capture_delivery_records`、`request_log_max_bytes` 及 `ov.conf` 中已移除的 v0.5 欄位 |

## 客戶端規則 {#client-rules}

閘道器依據內建 [`client-rules.json`](https://github.com/volcengine/OpenViking/blob/main/openviking_gateway/client-rules.json) 識別輔助請求、客戶端插入的噪聲文本與客戶端記憶外掛。可通過 `client_rules` 增刪條目（`gateway.conf` 放根層，`ov.conf` 放 `gateway` 下）：

```json
{
  "gateway": {
    "enabled": true,
    "client_rules": {
      "auxiliary_patterns": {
        "add": ["You are the Acme title writer"],
        "remove": ["Create a short.{0,40}title"]
      },
      "noise_tags": { "add": ["acme-context"] }
    }
  }
}
```

| 列表 | 條目格式 | 命中效果 |
| --- | --- | --- |
| `auxiliary_patterns` | 不區分大小寫正則 | 匹配 Messages `system`、Responses `instructions`、最後一條使用者訊息及工具結果後附加文本；命中後歸類為**輔助請求**（不檢查 Chat Completions `messages` / Responses `input` 內的 system 訊息） |
| `noise_patterns` | 區分大小寫正則 | 分類、召回和儲存時忽略，仍原樣發給模型；剔除後為空的使用者訊息視為本輪延續 |
| `noise_tags` | 標籤名 | 不區分大小寫的 `<tag ...>...</tag>` 塊，處理同 `noise_patterns` |
| `plugin_tags` | 標籤名 | 程式碼塊之外出現完整 `<tag>...</tag>` 時識別為客戶端 OpenViking 記憶外掛，該對話此後僅透傳轉發 |

`add` 追加到內建列表，`remove` 按精確原文刪除（未匹配項警告並忽略）。噪聲正則建議錨定整條訊息（JSON 寫作 `"\\A...\\Z"`）以免誤裁正文。修改需重啟生效。

## 上下文配置項 {#context-profile-settings}

在 Studio 中：**上下文配置** → 開啟配置（管理 API 中稱為 `policies`）。**名稱**（`name`，預設 `"Default"`）為顯示名；**允許客戶端覆蓋設定**（`client_overrides`，預設 `true`）允許客戶端通過 `X-OpenViking-Context` 請求頭為新對話覆蓋其餘設定，但[金鑰封存](#profile-seal-secrets)除外。

### 金鑰封存 {#profile-seal-secrets}

詳見[閘道器概覽](../../agents/gateway/overview.md)。

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>seal_secrets</code></td>
      <td>封存金鑰</td>
      <td class="ov-def"><code>false</code></td>
      <td>已登記憑據及使用者新輸入 token 僅以引用發給模型，客戶端工具獲得真值（需 Server <code>0.5.7+</code>；無法封存時拒絕；不可經請求頭覆蓋）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>enroll_tool_secrets</code></td>
      <td>同時登記工具輸出中的金鑰</td>
      <td class="ov-def"><code>false</code></td>
      <td>同時登記工具結果與附件塊中的新 token（需開啟 <code>seal_secrets</code>；不可經請求頭覆蓋）</td>
    </tr>
  </tbody>
</table>

### 召回記憶 {#profile-recall}

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明與範圍</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>recall</code></td>
      <td>召回記憶</td>
      <td class="ov-def"><code>true</code></td>
      <td>為每條新使用者訊息檢索記憶</td>
    </tr>
    <tr>
      <td class="ov-key"><code>profile</code></td>
      <td>會話開頭提供使用者畫像</td>
      <td class="ov-def"><code>true</code></td>
      <td>新對話開始時注入使用者畫像（獨立於 <code>recall</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>soul</code></td>
      <td>會話開頭提供 soul.md</td>
      <td class="ov-def"><code>true</code></td>
      <td>新對話開始時全文注入 <code>memories/soul.md</code>，不佔 <code>profile_max_tokens</code>（獨立於 <code>recall</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>profile_max_tokens</code></td>
      <td>開頭內容預算</td>
      <td class="ov-def"><code>4000</code></td>
      <td>畫像和目錄獨立預算（<code>0</code>–<code>32000</code>；<code>0</code> 省略；目錄需提供 <code>openviking_read</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>show_recall</code></td>
      <td>顯示召回摘要</td>
      <td class="ov-def"><code>false</code></td>
      <td>在回覆開頭展示對使用者可見的召回摘要（模型不可見）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>context_types</code></td>
      <td>檢索範圍</td>
      <td class="ov-def">全部三類</td>
      <td><code>["memory", "resource", "skill"]</code>（開啟召回時至少選一項）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>max_tokens</code></td>
      <td>單條訊息預算</td>
      <td class="ov-def"><code>1600</code></td>
      <td>單條訊息最多補充的 token 數（<code>64</code>–<code>32000</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>session_max_tokens</code></td>
      <td>單上下文視窗預算</td>
      <td class="ov-def"><code>30000</code></td>
      <td>單視窗最多補充 token 數（壓縮後重置；<code>0</code> 關閉召回）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>score_threshold</code></td>
      <td>相關度閾值</td>
      <td class="ov-def"><code>0.35</code></td>
      <td>接受的最低相關度分數（<code>0</code>–<code>1</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>recall_timeout</code></td>
      <td>超時時間</td>
      <td class="ov-def"><code>2s</code></td>
      <td>召回最長等待秒數（<code>(0, 30]</code>），超時後不帶記憶繼續傳送</td>
    </tr>
    <tr>
      <td class="ov-key"><code>query_max_chars</code></td>
      <td>檢索文本長度</td>
      <td class="ov-def"><code>8000</code></td>
      <td>擷取多少字元作為檢索查詢（<code>3</code>–<code>32000</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>recall_peer_scope</code></td>
      <td>Peer 範圍</td>
      <td class="ov-def"><code>"all"</code></td>
      <td><code>"all"</code> 優先當前 Peer 且可召回其他 Peer；<code>"actor"</code> 僅限使用者級記憶與當前 Peer</td>
    </tr>
    <tr>
      <td class="ov-key"><code>quotas</code></td>
      <td>分類配額</td>
      <td class="ov-def"><code>{}</code>（關閉）</td>
      <td>鍵：<code>events</code>、<code>entities</code>、<code>preferences</code>、<code>experiences</code>、<code>resources</code>、<code>skills</code>（僅檢索 <code>&gt; 0</code> 分類；未知鍵會拒絕召回）</td>
    </tr>
  </tbody>
</table>

### 儲存對話 {#profile-saving}

開啟 `openviking_auto_commit: true` 時，閘道器會在首次寫入會話（以及配置變更後首次寫入）時將這些閾值作為會話的 `auto_commit_policy` 下發給 OpenViking。

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明與範圍</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>capture</code></td>
      <td>儲存對話</td>
      <td class="ov-def"><code>true</code></td>
      <td>將已完成輪次儲存到 OpenViking</td>
    </tr>
    <tr>
      <td class="ov-key"><code>idle_seconds</code></td>
      <td>空閒提交時間</td>
      <td class="ov-def"><code>1800s</code></td>
      <td>最後一輪結束後空閒提交秒數（<code>&gt;= 1</code>；開啟自動提交時限制 <code>300</code>–<code>604800</code> 且需服務端開啟 <code>memory.session_auto_commit.enabled</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>commit_tokens</code></td>
      <td>提交閾值</td>
      <td class="ov-def"><code>100000</code></td>
      <td>待提交 token 閾值（<code>&gt;= 1</code>；開啟自動提交時上限 <code>1000000</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>keep_recent_messages</code></td>
      <td>保留最近訊息</td>
      <td class="ov-def"><code>10</code></td>
      <td>按 token 閾值提交時保留的最近訊息數（<code>0</code>–<code>1000</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>capture_memory_types</code></td>
      <td>（僅 API）</td>
      <td class="ov-def"><code>null</code></td>
      <td><code>0.5.0+</code> 繼承使用者策略；<code>[]</code> 不提取（<code>cases</code>/<code>trajectories</code> 須隨 <code>experiences</code> 同列；未知/停用名會報 <code>400</code>）</td>
    </tr>
  </tbody>
</table>

### 長對話 {#profile-long-conversations}

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明與範圍</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>compaction</code></td>
      <td>壓縮</td>
      <td class="ov-def"><code>true</code></td>
      <td>接近上下文視窗上限時用摘要替換較早對話</td>
    </tr>
    <tr>
      <td class="ov-key"><code>compaction_threshold</code></td>
      <td>壓縮時機</td>
      <td class="ov-def"><code>0.9</code></td>
      <td>觸發壓縮的視窗使用比例（<code>0.5</code>–<code>0.98</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>summary_max_tokens</code></td>
      <td>摘要長度上限</td>
      <td class="ov-def"><code>8000</code></td>
      <td>單份壓縮摘要的最大 token 數（<code>1000</code>–<code>32000</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>context_window</code></td>
      <td>預設上下文視窗</td>
      <td class="ov-def"><code>1000000</code></td>
      <td>上游未宣告模型視窗時的回退值（<code>&gt;= 1024</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>agent_windows</code></td>
      <td>Agent 自管視窗</td>
      <td class="ov-def"><code>false</code></td>
      <td>實驗性；允許模型通過 OpenViking 工具自主開啟新視窗</td>
    </tr>
    <tr>
      <td class="ov-key"><code>window_soft_ratio</code></td>
      <td>軟提醒時機</td>
      <td class="ov-def"><code>0.7</code></td>
      <td>提醒模型儘快開新視窗的比例（<code>0.3</code>–<code>0.95</code>，須小於 <code>window_hard_ratio</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>window_hard_ratio</code></td>
      <td>硬提醒時機</td>
      <td class="ov-def"><code>0.85</code></td>
      <td>要求模型立即開新視窗的比例（<code>0.4</code>–<code>0.97</code>）</td>
    </tr>
  </tbody>
</table>

### OpenViking 工具 {#profile-tools}

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明與範圍</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>gateway_tools</code></td>
      <td>OpenViking 工具</td>
      <td class="ov-def"><code>true</code></td>
      <td>為 Chat Completions、完整歷史 Responses 和 Anthropic Messages 提供 OpenViking 工具</td>
    </tr>
    <tr>
      <td class="ov-key"><code>disabled_tools</code></td>
      <td>工具（未勾選）</td>
      <td class="ov-def"><code>[]</code></td>
      <td>新對話停用的工具名列表（不含 <code>openviking_</code> 字首）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>tools_read_only</code></td>
      <td>—（僅 API）</td>
      <td class="ov-def"><code>false</code></td>
      <td>只提供標為只讀的工具（<code>readOnlyHint</code> 為真且不帶 <code>destructiveHint</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>show_tool_calls</code></td>
      <td>顯示工具呼叫</td>
      <td class="ov-def"><code>true</code></td>
      <td>每次 OpenViking 工具呼叫附加一行提示</td>
    </tr>
    <tr>
      <td class="ov-key"><code>tool_max_rounds</code></td>
      <td>每次請求工具輪數</td>
      <td class="ov-def"><code>null</code>（不限）</td>
      <td>單次請求允許的最大工具呼叫輪數（<code>&gt;= 1</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>tool_timeout_seconds</code></td>
      <td>單次呼叫超時</td>
      <td class="ov-def"><code>30s</code></td>
      <td>單次工具超時（<code>(0, 120]</code>），超時向模型返回錯誤</td>
    </tr>
    <tr>
      <td class="ov-key"><code>tool_result_bytes</code></td>
      <td>結果大小上限</td>
      <td class="ov-def"><code>65536</code></td>
      <td>交給模型前的工具結果位元組截斷上限（<code>1024</code>–<code>1048576</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>tool_total_seconds</code></td>
      <td>總時長</td>
      <td class="ov-def"><code>null</code>（不限）</td>
      <td>單次請求累計工具呼叫時長上限（<code>&gt; 0</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>tool_total_tokens</code></td>
      <td>Token 預算</td>
      <td class="ov-def"><code>null</code>（不限）</td>
      <td>單次請求工具呼叫與結果的估算 token 預算（<code>&gt;= 1024</code>）</td>
    </tr>
  </tbody>
</table>

## 上游設定 {#upstream-settings}

在 Studio 中：**上游** → 開啟上游。使用說明見[Studio 閘道器管理](../../agents/gateway/studio-management.md)。

### 介面 {#upstream-endpoint}

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明與可選值</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>name</code></td>
      <td>名稱</td>
      <td class="ov-def">必填</td>
      <td>顯示名稱</td>
    </tr>
    <tr>
      <td class="ov-key"><code>vendor</code></td>
      <td>服務商型別</td>
      <td class="ov-def"><code>"generic"</code></td>
      <td><code>ark</code>、<code>byteplus</code>、<code>openai</code>、<code>anthropic</code>、<code>deepseek</code>、<code>generic</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>protocol</code></td>
      <td>協議</td>
      <td class="ov-def">必填</td>
      <td><code>anthropic</code>、<code>chat</code>、<code>responses</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>base_url</code></td>
      <td>Base URL</td>
      <td class="ov-def">必填</td>
      <td>服務商 HTTP(S) 端點地址</td>
    </tr>
    <tr>
      <td class="ov-key"><code>append_endpoint_path</code></td>
      <td>拼接協議介面路徑</td>
      <td class="ov-def"><code>true</code></td>
      <td>自動拼接協議路徑；關閉時直接請求 <code>base_url</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>models_url</code></td>
      <td>模型列表地址</td>
      <td class="ov-def"><code>null</code></td>
      <td>模型列表的完整地址，用於拉取模型和連通性測試，沿用相同憑據；未設定時由 <code>base_url</code> 推導。Studio 會為需要它的服務商自動填寫，修改 <code>base_url</code> 時重置</td>
    </tr>
  </tbody>
</table>

### 憑據 {#upstream-credentials}

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明與可選值</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>auth_mode</code></td>
      <td>API Key 提供方</td>
      <td class="ov-def"><code>"managed"</code></td>
      <td><code>"managed"</code>（閘道器託管）或 <code>"passthrough"</code>（透傳客戶端金鑰）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>key_header</code></td>
      <td>金鑰傳送方式</td>
      <td class="ov-def"><code>"authorization"</code></td>
      <td><code>"authorization"</code>、<code>"api-key"</code>、<code>"x-api-key"</code>（<code>base_url</code> 含 <code>{api_key}</code> 時忽略）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>api_key</code></td>
      <td>API Key</td>
      <td class="ov-def">空</td>
      <td>只寫金鑰</td>
    </tr>
    <tr>
      <td class="ov-key"><code>headers</code></td>
      <td>額外請求頭</td>
      <td class="ov-def"><code>{}</code></td>
      <td>只寫附加請求頭對映（頭名 → 值）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>coding_plan</code></td>
      <td>Coding Plan / 訂閱金鑰</td>
      <td class="ov-def"><code>false</code></td>
      <td>標記為訂閱套餐金鑰，預設拒絕轉發</td>
    </tr>
    <tr>
      <td class="ov-key"><code>allow_coding_plan</code></td>
      <td>允許通過閘道器使用</td>
      <td class="ov-def"><code>false</code></td>
      <td>允許路由被標記為 Coding Plan 的金鑰</td>
    </tr>
  </tbody>
</table>

### 模型 {#upstream-models}

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>models</code></td>
      <td>模型</td>
      <td class="ov-def"><code>[]</code></td>
      <td>提供的模型名列表（留空表示接受任意名稱）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>accept_unlisted</code></td>
      <td>—（僅 API）</td>
      <td class="ov-def"><code>false</code></td>
      <td>沒有上游列出所請求的模型時，也承接未列出的模型</td>
    </tr>
    <tr>
      <td class="ov-key"><code>aliases</code></td>
      <td>模型別名</td>
      <td class="ov-def"><code>{}</code></td>
      <td>客戶端模型名 → 上游模型名對映</td>
    </tr>
    <tr>
      <td class="ov-key"><code>context_windows</code></td>
      <td>上下文視窗</td>
      <td class="ov-def"><code>{}</code></td>
      <td>各模型上下文視窗 token 數（<code>&gt;= 1024</code>）</td>
    </tr>
  </tbody>
</table>

### 價格 {#upstream-prices}

上游 API 和 `default_upstreams` 均支援。單價均為每百萬 token（有限且 `>= 0`）。每個價格物件必填 `input` 與 `output`，可選 `cache_read`、`cache_write` 預設 `null`（沿用 `input`），未知欄位會被拒絕。

```json
{
  "prices": {
    "example-model": { "input": 2, "output": 8, "cache_read": 0.2 }
  },
  "currency": "USD"
}
```

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>prices</code></td>
      <td>價格</td>
      <td class="ov-def"><code>{}</code></td>
      <td>模型名 → 價格物件對映，讀日誌時用於估算費用</td>
    </tr>
    <tr>
      <td class="ov-key"><code>currency</code></td>
      <td>幣種</td>
      <td class="ov-def"><code>""</code></td>
      <td>自由標籤（最多 16 字元，如 <code>CNY</code>、<code>USD</code>；不同幣種不換算不合並）</td>
    </tr>
  </tbody>
</table>

### 路由 {#upstream-routing}

<table class="ov-grouped-table">
  <thead>
    <tr><th>API 欄位</th><th>Studio 名稱</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-key"><code>priority</code></td>
      <td>列表位置</td>
      <td class="ov-def"><code>0</code></td>
      <td>數值越大新對話越優先（相同時按上游 ID 升序）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>failover</code></td>
      <td>失敗時切換下一上游</td>
      <td class="ov-def"><code>false</code></td>
      <td>客戶端開始接收響應前遇可重試故障時，自動切換到下一上游</td>
    </tr>
    <tr>
      <td class="ov-key"><code>enabled</code></td>
      <td>啟用</td>
      <td class="ov-def"><code>true</code></td>
      <td>停用後不接收流量</td>
    </tr>
    <tr>
      <td class="ov-key"><code>allow_gateway_tools</code></td>
      <td>允許 OpenViking 工具</td>
      <td class="ov-def"><code>true</code></td>
      <td>是否允許經此上游提供 OpenViking 工具</td>
    </tr>
    <tr>
      <td class="ov-key"><code>replay_reasoning</code></td>
      <td>補全推理內容回傳</td>
      <td class="ov-def"><code>null</code></td>
      <td><code>null</code> 時對 <code>ark</code>、<code>byteplus</code>、<code>deepseek</code> 開啟，其餘關閉</td>
    </tr>
    <tr>
      <td class="ov-key"><code>cache_min_tokens</code></td>
      <td>最小可快取長度</td>
      <td class="ov-def"><code>1024</code></td>
      <td>火山方舟與 BytePlus ModelArk 觸發快取的最小 token 數（<code>&gt;= 0</code>）</td>
    </tr>
  </tbody>
</table>

## 相關文件 {#next-steps}

- [閘道器運維](../../agents/gateway/operations.md)：獨立部署、嵌入啟用、Redis 記憶體策略與監控。
- [Studio 閘道器管理](../../agents/gateway/studio-management.md)：在 Studio 中配置上游、上下文配置與閘道器金鑰。
- [客戶端接入](../../agents/gateway/connect-clients.md)：客戶端配置、OpenViking 工具與長對話管理。
- [閘道器管理 API](../api/gateway.md)：完整管理介面、許可權規則與錯誤碼。
