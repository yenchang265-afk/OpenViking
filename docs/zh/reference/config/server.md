---
description: OpenViking 服務端配置（ov.conf）的最小示例、各模組 JSON 配置與分組欄位列表參考。
---

# 服務端配置（`ov.conf`）

OpenViking 服務端在啟動時讀取 JSON 配置檔案 `ov.conf`。首次配置推薦執行 `openviking-server init`，儲存後執行 `openviking-server doctor` 校驗環境與模型連通性。

```bash
# 查詢順序：--config → OPENVIKING_CONFIG_FILE → ~/.openviking/ov.conf → /etc/openviking/ov.conf
export OPENVIKING_CONFIG_FILE=/path/to/ov.conf
openviking-server --config /path/to/ov.conf
```

- **環境變數**：`${NAME}` 在載入時替換為程序環境變數值，缺失時中止啟動並僅提示變數名與鍵路徑；`$NAME` 與 `${NAME:-default}` 原樣保留。
- **修改生效**：`ov.conf` 僅在啟動時讀取；單 worker 服務支援在 Studio「服務端配置」點選**儲存並重啟**（含 `${NAME}`/`%VAR%` 時切檔案模式編輯），多 worker 需通過部署平臺重啟。未知欄位列印 `WARNING` 並忽略，**`gateway` 段除外**（校驗失敗）。
- **完整 JSON Schema**：[`ov.conf.schema.json`](/schemas/ov.conf.schema.json)（由 Pydantic 自動匯出並受 CI 校驗，可在編輯器 `json.schemas` 中關聯獲取補全）。

## 最小示例

啟動前請在[火山方舟模型管理頁](https://console.volcengine.com/ark/region:ark+cn-beijing/model)開通模型並在 [API Key 管理頁](https://console.volcengine.com/ark/region:ark+cn-beijing/apiKey)建立金鑰（各套餐端點、預設模型與瀏覽器授權見[雲服務接入](../../operate/deployment/cloud-providers.md)）：

```json
{
  "service_name": "openviking-server",
  "embedding": {
    "dense": {
      "provider": "volcengine",
      "model": "doubao-embedding-vision-251215",
      "api_base": "https://ark.cn-beijing.volces.com/api/v3",
      "api_key": "${ARK_API_KEY}",
      "dimension": 1024,
      "input": "multimodal"
    }
  },
  "vlm": {
    "provider": "volcengine",
    "model": "doubao-seed-2-1-lite-260915",
    "api_base": "https://ark.cn-beijing.volces.com/api/v3",
    "api_key": "${ARK_API_KEY}",
    "thinking": false
  },
  "storage": { "workspace": "./data" },
  "server": { "host": "127.0.0.1", "port": 1933 }
}
```

## 模型配置（`embedding` / `vlm` / `query_planner` / `rerank`）

四個模型段各自獨立校驗，未配置 `query_planner` 時回退 `vlm`，配置有效憑據即自動啟用 `rerank`：

```json
{
  "embedding": {
    "dense": {
      "provider": "volcengine",
      "model": "doubao-embedding-vision-251215",
      "api_base": "https://ark.cn-beijing.volces.com/api/v3",
      "api_key": "${ARK_API_KEY}",
      "dimension": 1024,
      "input": "multimodal"
    }
  },
  "vlm": {
    "provider": "volcengine",
    "model": "doubao-seed-2-1-lite-260915",
    "api_base": "https://ark.cn-beijing.volces.com/api/v3",
    "api_key": "${ARK_API_KEY}",
    "temperature": 0,
    "max_retries": 3,
    "thinking": false
  },
  "query_planner": {
    "provider": "volcengine",
    "model": "doubao-seed-2-1-lite-260915",
    "api_base": "https://ark.cn-beijing.volces.com/api/v3",
    "api_key": "${ARK_API_KEY}",
    "thinking": false
  },
  "rerank": {
    "provider": "vikingdb",
    "ak": "${VOLCENGINE_AK}",
    "sk": "${VOLCENGINE_SK}",
    "host": "api-vikingdb.vikingdb.cn-beijing.volces.com",
    "model_name": "doubao-seed-rerank",
    "model_version": "251028",
    "threshold": 0.1,
    "max_input_tokens": 0
  }
}
```

<table class="ov-grouped-table">
  <thead>
    <tr><th>模組</th><th>配置項</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-group" rowspan="5"><code>embedding</code></td>
      <td class="ov-key"><code>max_concurrent</code></td>
      <td class="ov-def"><code>10</code></td>
      <td>入庫文件向量化最大併發（查詢向量化不受限）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>max_retries</code></td>
      <td class="ov-def"><code>3</code></td>
      <td>瞬態重試次數（<code>429</code> 退避 <code>5s</code>–<code>120s</code>，其他 <code>0.5s</code>–<code>8s</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>text_source</code></td>
      <td class="ov-def"><code>"content_only"</code></td>
      <td>原文優先或 <code>"summary_first"</code>（摘要優先）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>max_input_tokens</code></td>
      <td class="ov-def"><code>4096</code></td>
      <td>原文向量化估算 token 上限</td>
    </tr>
    <tr>
      <td class="ov-key"><code>circuit_breaker</code></td>
      <td class="ov-def"><code>5 / 60s / 600s</code></td>
      <td>連續失敗閾值、半開探測基礎間隔與最大退避間隔</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="5"><code>embedding.&lt;ch&gt;</code><br><small>dense / sparse / hybrid</small></td>
      <td class="ov-key"><code>provider</code></td>
      <td class="ov-def"><code>"local"</code></td>
      <td><code>volcengine</code>、<code>vikingdb</code>、<code>openai</code>、<code>azure</code>、<code>gemini</code>、<code>ollama</code>、<code>jina</code>、<code>voyage</code>、<code>local</code> 等（僅前兩者支援 <code>sparse</code>/<code>hybrid</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>model</code> / <code>api_base</code> / <code>api_key</code></td>
      <td class="ov-def">—</td>
      <td>模型名、端點與金鑰（<code>vikingdb</code> 使用 <code>ak</code>、<code>sk</code>、<code>region</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>dimension</code></td>
      <td class="ov-def">模型預設</td>
      <td>向量維度，須與模型及集合一致（<code>local</code> 固定 <code>512</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>input</code> / <code>batch_size</code></td>
      <td class="ov-def"><code>"text"</code></td>
      <td><code>"multimodal"</code> 支援圖文與以圖搜圖；單次批大小</td>
    </tr>
    <tr>
      <td class="ov-key"><code>credentials</code></td>
      <td class="ov-def"><code>[]</code></td>
      <td>有序主備憑據陣列（索引 <code>0</code> 最高優先；支援 <code>encoding_format</code>、<code>extra_body</code>）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="8"><code>vlm</code><br><code>query_planner</code></td>
      <td class="ov-key"><code>provider</code></td>
      <td class="ov-def">—</td>
      <td><code>volcengine</code>、<code>openai</code>、<code>openai-codex</code>、<code>kimi</code>、<code>glm</code>、<code>litellm</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>thinking</code></td>
      <td class="ov-def"><code>false</code></td>
      <td>火山方舟思考模式開關</td>
    </tr>
    <tr>
      <td class="ov-key"><code>temperature</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>取樣溫度（<code>null</code> 不傳該欄位，沿用服務端預設）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>reasoning_effort</code></td>
      <td class="ov-def">未設</td>
      <td><code>openai</code>、<code>azure</code>、<code>kimi</code>、<code>glm</code>、<code>openai-codex</code> 推理強度</td>
    </tr>
    <tr>
      <td class="ov-key"><code>max_concurrent</code> / <code>max_retries</code></td>
      <td class="ov-def"><code>32</code> / <code>3</code></td>
      <td>最大併發與瞬態錯誤重試次數（<code>0</code> 關閉）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>timeout</code> / <code>keepalive_expiry</code></td>
      <td class="ov-def"><code>600s</code> / 預設</td>
      <td>單次請求超時；OpenAI 相容空閒保活（<code>0</code> 關閉複用）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>credentials</code> / <code>backup</code></td>
      <td class="ov-def"><code>[]</code> / <code>null</code></td>
      <td>有序主備憑據（回切 <code>600s</code> / <code>50</code> 次）；單層備用 VLM</td>
    </tr>
    <tr>
      <td class="ov-key"><code>media.*</code></td>
      <td class="ov-def"><code>enabled: false</code></td>
      <td>音影片理解：<code>max_concurrent: 2</code>、<code>video_fps: 1.0</code>（<code>0.2</code>–<code>5.0</code>）、<code>file_processing_timeout: 1800</code></td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="5"><code>rerank</code></td>
      <td class="ov-key"><code>provider</code></td>
      <td class="ov-def">自動推斷</td>
      <td><code>vikingdb</code>、<code>openai</code>、<code>cohere</code>、<code>litellm</code>、<code>jev</code>（不支援 <code>credentials</code> 與 <code>max_retries</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>ak</code> / <code>sk</code> / <code>region</code> / <code>host</code></td>
      <td class="ov-def"><code>cn-beijing</code></td>
      <td>VikingDB 鑑權與資料面地址（BytePlus 設 <code>ap-southeast-1</code> 及對應 host）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>model_name</code> / <code>model_version</code></td>
      <td class="ov-def"><code>doubao-seed-rerank</code></td>
      <td>VikingDB Rerank 模型與版本（預設 <code>251028</code>）；其他用 <code>api_key</code> / <code>api_base</code> / <code>model</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>threshold</code></td>
      <td class="ov-def"><code>0.1</code></td>
      <td>最低重排分（<code>0.0</code>–<code>1.0</code>，僅過濾重排分；請求級 <code>score_threshold</code> 優先）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>max_input_tokens</code> / <code>timeout</code></td>
      <td class="ov-def"><code>0</code> / <code>30s</code></td>
      <td>每對 query-doc 最大估算 token（<code>0</code> 不截斷）；單次請求超時；Jev 另支援 <code>api_url</code> / <code>mode</code></td>
    </tr>
  </tbody>
</table>

**主備憑據故障轉移示例（`credentials`）：**

```json
{
  "vlm": {
    "provider": "volcengine",
    "model": "doubao-seed-2-1-lite-260915",
    "api_base": "https://ark.cn-beijing.volces.com/api/v3",
    "credentials": [
      { "id": "primary", "api_key": "${ARK_API_KEY_PRIMARY}" },
      { "id": "backup", "api_key": "${ARK_API_KEY_BACKUP}" }
    ]
  }
}
```

<details>
<summary><b>其他模型提供商速查（OpenAI、Azure、Codex、Gemini、Kimi、GLM、Ollama 等）</b></summary>

| 用途 | `provider` | `api_base` / 鑑權 | 示例 `model` | 關鍵附加項 |
|---|---|---|---|---|
| Embedding | `vikingdb` | `ak`、`sk`、`region: "cn-beijing"` | `bge_large_zh` | 維度 `1024` |
| Embedding | `openai` / `azure` | `https://api.openai.com/v1` / Azure 端點 | `text-embedding-3-small` | `encoding_format: "float"`、`extra_body` |
| Embedding | `gemini` / `ollama` / `jina` / `voyage` | 對應 `api_key`（Ollama `http://127.0.0.1:11434/v1`） | `gemini-embedding-2` / `nomic-embed-text` | Gemini 配 `query_param`/`document_param` |
| Embedding | `local` | 需 `pip install "openviking[local-embed]"` | `bge-small-zh-v1.5-f16` | 固定維度 `512` |
| VLM | `openai` / `openai-codex` | `https://api.openai.com/v1` 或 Codex OAuth | `gpt-5.4` / `gpt-5.6-terra` | `reasoning_effort`；Codex OAuth 免 `api_key` |
| VLM | `kimi` / `glm` / `litellm`（Ollama） | 對應訂閱端點或 `http://127.0.0.1:11434` | `kimi-code` / `glm-5v-turbo` / `ollama/llama3.1` | Ollama 設 `extra_request_body: {"think": false}` |
| Rerank | `openai` / `cohere` / `litellm` / `jev` | 對應 `api_key`（`openai` 另必填 `api_base`） | 按服務商填寫 | `jev` 支援 `api_url`、`mode: "noul"\|"choice"` |

其餘相容提供商（`dashscope`、`minimax`、`cohere`、`litellm`）按對應 `provider` 與憑據填入即可；BytePlus ModelArk / VikingDB 端點見[雲服務接入](../../operate/deployment/cloud-providers.md)。

</details>

## 儲存與快取（`storage` / `cache`）

即時上下文掛載記錄僅在 `storage.meta_store.provider=http` 時通過 HTTP Metastore 儲存。未配置或使用其他 provider 時，仍使用工作區的 `_system/live_context/live_context_nodes.db`，首次掛載時建庫。

預設本地部署使用 `local` 檔案/向量儲存，並通過統一的 `storage.meta_store`（`sqlite`）託管 Account / Task / Watch / Compile 四類後設資料（配置 `meta_store` 後無需再單獨配置各獨立 Store）：

```json
{
  "storage": {
    "workspace": "./data",
    "agfs": { "backend": "local" },
    "vectordb": { "backend": "local", "name": "context" },
    "meta_store": {
      "provider": "sqlite",
      "params": {
        "encryption_key": "${OV_META_ENCRYPTION_KEY}",
        "busy_timeout_ms": 5000
      }
    }
  }
}
```

<table class="ov-grouped-table">
  <thead>
    <tr><th>模組</th><th>配置項</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-group"><code>storage</code></td>
      <td class="ov-key"><code>workspace</code></td>
      <td class="ov-def"><code>"./data"</code></td>
      <td>本地資料根目錄</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="9"><code>storage.agfs</code></td>
      <td class="ov-key"><code>backend</code></td>
      <td class="ov-def"><code>"local"</code></td>
      <td><code>"local"</code>、<code>"local_to_nas"</code>（NAS 並行 grep）、<code>"s3"</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>grep_respect_ignore_files</code></td>
      <td class="ov-def"><code>true</code></td>
      <td>普通 LocalFS grep 是否讀取忽略規則。<code>local</code> 和 <code>local_to_nas</code> 預設都遵守忽略規則，<code>null</code> 按 <code>true</code> 處理。顯式設為 <code>false</code> 時跳過探測，被 <code>.ignore</code>、<code>.gitignore</code> 或 Git exclude 規則排除的檔案會進入搜尋範圍。隱藏檔案過濾、搜尋範圍、深度限制和許可權檢查繼續生效。</td>
    </tr>
    <tr>
      <td class="ov-key"><code>content_cache</code></td>
      <td class="ov-def"><code>enabled: false</code></td>
      <td>可選的按 <code>VikingFS</code> 例項隔離的文本正文 LRU+TTL 快取（<code>ttl_seconds: 600</code>、<code>max_entries: 4096</code>、<code>max_entry_bytes: 262144</code>）；僅限單程序/單寫者，不快取 ACL/帳號校驗結果，<code>with_meta</code> 與 <code>max_bytes</code> 始終繞過</td>
    </tr>
    <tr>
      <td class="ov-key"><code>s3.*</code></td>
      <td class="ov-def">—</td>
      <td><code>bucket</code>、<code>region</code>、<code>endpoint</code>、<code>access_key</code>/<code>secret_key</code>；火山引擎 TOS 設 <code>use_path_style: false</code>、<code>directory_marker_mode: "nonempty"</code>；多程序設 <code>cache_enabled: false</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>cachefs</code></td>
      <td class="ov-def"><code>backend: "local"</code></td>
      <td>查詢快取層，設 <code>backend: "cache"</code> 複用共享 Redis</td>
    </tr>
    <tr>
      <td class="ov-key"><code>coordination</code></td>
      <td class="ov-def"><code>"memory"</code></td>
      <td>Watch 選主與版本號協調：<code>"memory"</code>、<code>"sqlite"</code>（禁放 NFS）、<code>"cache"</code>（多節點必填）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>pathlock</code></td>
      <td class="ov-def"><code>"filesystem"</code></td>
      <td>路徑鎖：<code>"filesystem"</code>、<code>"sqlite"</code>（禁放 NFS）、<code>"postgres"</code>（<code>postgres_dsn_env</code>）、<code>"cache"</code>（<code>lock_expire_secs: 30.0</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>queuefs</code></td>
      <td class="ov-def"><code>"sqlite"</code></td>
      <td>任務佇列：<code>"sqlite"</code>、<code>"cache"</code>、<code>"postgres"</code>（<code>postgres_dsn_env</code>、<code>postgres_lease_seconds: 60</code>），<code>mode: "shared"</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>backups</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>V2 非同步主備多寫配置（<code>initial_partitions: 16</code>、<code>items[]</code>）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="4"><code>storage.vectordb</code></td>
      <td class="ov-key"><code>backend</code></td>
      <td class="ov-def"><code>"local"</code></td>
      <td><code>local</code>、<code>volcengine</code>、<code>vikingdb</code>、<code>pgvector</code>、<code>cuvs</code>、<code>http</code>、<code>opengauss</code>（生產推薦火山引擎 VikingDB）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>name</code> / <code>project</code></td>
      <td class="ov-def"><code>"context"</code> / <code>"default"</code></td>
      <td>集合名稱與專案名稱</td>
    </tr>
    <tr>
      <td class="ov-key"><code>distance_metric</code> / <code>dimension</code></td>
      <td class="ov-def"><code>"cosine"</code> / 自動</td>
      <td>距離度量（<code>cosine</code>/<code>l2</code>/<code>ip</code>）與向量維度（預設跟隨 Embedding）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>sparse_weight</code> / <code>enable_path_glob</code></td>
      <td class="ov-def"><code>0.0</code> / 後端預設</td>
      <td>稀疏權重（<code>&gt; 0</code> 啟用混合檢索）；遠端 <code>path_glob</code>（VikingDB 預設開啟）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="2"><code>storage.meta_store</code></td>
      <td class="ov-key"><code>provider</code></td>
      <td class="ov-def">推薦 <code>"sqlite"</code></td>
      <td>統一託管 Account / Task / Watch / Compile，支援 <code>"sqlite"</code>、<code>"http"</code>、<code>"mysql"</code>、<code>"postgres"</code> 與 <code>"file"</code>（<code>"file"</code> 已棄用；啟用後不可再配獨立 Store）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>params</code></td>
      <td class="ov-def">—</td>
      <td>非 <code>file</code> 必填 32 位元組 base64 <code>encryption_key</code>；<code>sqlite</code> 可選 <code>busy_timeout_ms: 5000</code>；<code>http</code> 另配 <code>base_url</code>、<code>token</code>；SQL 後端放連線/TLS 引數及 <code>account</code> / <code>task.table</code> / <code>watch.table</code> / <code>compile.table</code>。每個 Store 連線池的 <code>maxsize</code> 預設 PostgreSQL 為 <code>32</code>、MySQL 為 <code>10</code>（HTTP/MySQL/PG 啟用 Watch 排程須顯式配 <code>agfs.coordination</code>）</td>
    </tr>
    <tr>
      <td class="ov-group"><code>storage.*_store</code></td>
      <td class="ov-key"><code>task</code> / <code>compile</code> / <code>watch</code></td>
      <td class="ov-def">已棄用</td>
      <td>將在下一版本移除，請遷移至 <code>storage.meta_store</code>（SQL 見 <code>openviking/service/sql/</code>；File 資料遷移見倉庫 <code>scripts/maintenance/meta_store/README.md</code>）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="3"><code>cache.instances</code><br><small>須含 default</small></td>
      <td class="ov-key"><code>provider</code></td>
      <td class="ov-def">—</td>
      <td><code>"redis"</code> 或 <code>"dynamic"</code>（<code>pathlock</code> / <code>expiry</code> / <code>redis_mysql</code> / <code>redis_postgres</code> 僅支援 <code>"redis"</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>params.mode</code> / <code>endpoints</code></td>
      <td class="ov-def"><code>"standalone"</code></td>
      <td><code>standalone</code> / <code>cluster</code> / <code>sentinel</code>；<code>redis://</code> 或 TLS <code>rediss://</code> 地址列表</td>
    </tr>
    <tr>
      <td class="ov-key"><code>params</code> 超時與 TTL</td>
      <td class="ov-def"><code>5000ms</code> / <code>300s</code></td>
      <td><code>password_env</code>、<code>pool_size: 32</code>、<code>command_timeout_ms &gt; 0</code>、<code>default_ttl_seconds</code>（供 <code>expiry</code> 須設 <code>0</code>）</td>
    </tr>
  </tbody>
</table>

> 向量後端完整示例（火山引擎 VikingDB、BytePlus VikingDB、`pgvector`、`cuVS`）見[向量後端](../../operate/storage/vector-backends.md)；V2 多寫、Redis 快取與 PostgreSQL PathLock / QueueFS 詳見[儲存、快取與佇列](../../operate/storage/storage-and-cache.md)。

## HTTP 服務、角色與預設策略（`server`）

```json
{
  "server": {
    "host": "0.0.0.0",
    "port": 1933,
    "workers": 1,
    "roles": ["api", "queue_worker", "scheduler"],
    "auth_mode": "api_key",
    "root_api_key": "${OV_ROOT_API_KEY}",
    "public_base_url": "https://ov.your-domain.com",
    "cors_origins": ["*"],
    "temp_upload": { "default_mode": "local" },
    "user_config_defaults": {
      "privacy": { "mode": "off", "restore": true },
      "auto_commit_policy": {
        "pending_token_threshold": 150000,
        "message_count_threshold": 100,
        "idle_timeout_seconds": 86400,
        "keep_recent_count": 0
      }
    },
    "tool_output_externalization": {
      "enabled": true,
      "threshold_chars": 20000,
      "preview_chars": 2000,
      "failure_mode": "preserve_raw"
    }
  }
}
```

<table class="ov-grouped-table">
  <thead>
    <tr><th>分組</th><th>配置項</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-group" rowspan="4">監聽與角色</td>
      <td class="ov-key"><code>host</code> / <code>port</code></td>
      <td class="ov-def"><code>127.0.0.1:1933</code></td>
      <td>HTTP 監聽地址與埠</td>
    </tr>
    <tr>
      <td class="ov-key"><code>workers</code></td>
      <td class="ov-def"><code>1</code></td>
      <td>Uvicorn worker 數（各 worker 載入相同 <code>roles</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>roles</code></td>
      <td class="ov-def">全部三角色</td>
      <td><code>api</code>、<code>queue_worker</code>、<code>scheduler</code>（可用 <code>--roles</code> 拆分；OAuth 與內嵌閘道器須同進程）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>executor_threads</code> / <code>timeout_keep_alive</code></td>
      <td class="ov-def"><code>64</code> / <code>5s</code></td>
      <td>asyncio 執行緒池上限；空閒 keep-alive（應高於上游 LB 超時）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="4">鑑權與公網</td>
      <td class="ov-key"><code>auth_mode</code> / <code>root_api_key</code></td>
      <td class="ov-def">自動 / <code>null</code></td>
      <td><code>"dev"</code>、<code>"api_key"</code>、<code>"trusted"</code>、<code>"oidc"</code>、<code>"ldap"</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>public_base_url</code> / <code>upload_signed_ttl_seconds</code></td>
      <td class="ov-def"><code>null</code> / <code>600s</code></td>
      <td>MCP 對外基準 URL（<code>OPENVIKING_PUBLIC_BASE_URL</code> 優先）與簽名有效期</td>
    </tr>
    <tr>
      <td class="ov-key"><code>temp_upload.default_mode</code></td>
      <td class="ov-def"><code>"local"</code></td>
      <td>多副本須設 <code>"shared"</code>（上限 <code>512 MiB</code>，預設保留 <code>2 d</code>，按日桶清理）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>cors_origins</code> / <code>with_bot</code></td>
      <td class="ov-def"><code>["*"]</code> / <code>false</code></td>
      <td>允許跨域來源；啟用託管 VikingBot 代理（<code>bot_api_url</code> 預設 <code>18790</code>）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="3">帳號與使用者預設</td>
      <td class="ov-key"><code>account_store</code></td>
      <td class="ov-def">由 <code>meta_store</code> 託管</td>
      <td>後端入口已棄用，請遷至 <code>storage.meta_store</code>；帳號策略保留 <code>bootstrap_default_account</code> 與 <code>params.read_only</code>（僅 File/HTTP 支援只讀）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>user_config_defaults</code></td>
      <td class="ov-def">內建預設</td>
      <td>部署級預設項：<code>add_targets.{resource_uri, skill_uri}</code>、<code>memory_policy</code>、<code>privacy.{mode, restore}</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>auto_commit_policy</code></td>
      <td class="ov-def"><code>150k / 100 / 86400s</code></td>
      <td><code>pending_token_threshold</code>、<code>message_count_threshold</code>、<code>idle_timeout_seconds</code>（<code>0</code> 或 <code>300</code>–<code>604800</code>）、<code>keep_recent_count</code>、<code>min_commit_interval_seconds</code></td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="4">執行與觀測</td>
      <td class="ov-key"><code>tool_output_externalization</code></td>
      <td class="ov-def"><code>enabled: true</code></td>
      <td>超長工具輸出外接：<code>threshold_chars: 20000</code>、<code>preview_chars: 2000</code>、<code>assistant_turn_inline_budget_chars: 100000</code>、<code>failure_mode: "preserve_raw"</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>observability.usage_audit</code></td>
      <td class="ov-def"><code>"sqlite"</code></td>
      <td>切 <code>"postgres"</code> 須預執行 <code>openviking/observability/usage_audit/sql/001_usage_audit_postgres.sql</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>usage_reporter</code></td>
      <td class="ov-def"><code>enabled: false</code></td>
      <td>記憶使用事件上報：<code>file_log</code>（<code>path</code>、<code>resource_id_env</code>）或 <code>custom</code>，按 <code>(tenant_id, object_id)</code> 去重</td>
    </tr>
    <tr>
      <td class="ov-key"><code>enable_task_history_cleanup</code> / <code>gc_freeze_on_startup</code></td>
      <td class="ov-def"><code>true</code> / <code>true</code></td>
      <td>每 5 分鐘清理過期任務歷史（只讀副本設 <code>false</code>）；啟動後 <code>gc.freeze()</code>；<code>agent_evolution.enabled</code> 預設 <code>false</code></td>
    </tr>
  </tbody>
</table>

> 認證模式與帳號表 SQL 見[身份認證](../../operate/security/authentication.md)；多副本與拆分角色部署見[自建服務部署](../../operate/deployment/self-hosted.md)。

### PostgreSQL 帳號儲存的 Redis 快取

安裝 `openviking[postgres]`，並在 PostgreSQL 執行 `openviking/server/account_stores/sql/postgres/init.sql`。按下例配置 `server.account_store`，省略 `storage.meta_store`。在 `cache.instances` 中定義對應名稱的快取例項，provider 設為 `"redis"`。

```json
{
  "provider": "redis_postgres",
  "params": {
    "postgres": {"host": "127.0.0.1", "port": 5432, "user": "openviking", "database": "openviking"},
    "cache": {"instance": "accountstore"}
  }
}
```

`redis_postgres` 和 `redis_mysql` 的帳號快取預設在寫入 Redis 60 秒後過期。可用正整數 `params.cache.ttl_seconds` 覆蓋預設值。如果之前依賴快取例項的 `default_ttl_seconds` 設定 `redis_mysql` 的 TTL，請在 `params.cache.ttl_seconds` 中填入同一個值以保留原行為。

資料庫仍是權威資料來源。所有帳號寫入方應使用相同的 provider、服務名和 Redis 例項，確保寫入後各副本的舊快取失效。如果 Redis 失效操作失敗，已有快取可能在過期前繼續返回舊資料。

## 檢索、記憶與解析器（`retrieval` / `grep` / `memory` / `parsers`）

```json
{
  "retrieval": {
    "enable_intent": true,
    "apply_rerank_to_context": false
  },
  "grep": { "engine": "auto", "switch_to_remote_threshold": 10000 },
  "glob": { "engine": "fs", "switch_to_remote_threshold": 100 },
  "memory": {
    "extraction_enabled": true,
    "eager_prefetch": true,
    "session_skill_extraction_enabled": false,
    "session_auto_commit": { "enabled": false, "idle_backend": "local" }
  },
  "queue_workers": {
    "idle_poll_interval_seconds": 0.2,
    "add_resource": { "max_concurrent": 4 },
    "external_parse": { "max_concurrent": 4 },
    "reindex": { "max_concurrent": 4 },
    "session_commit": { "max_concurrent": 4 },
    "external_task": { "max_concurrent": 10 }
  },
  "feishu": { "app_id": "${FEISHU_APP_ID}", "app_secret": "${FEISHU_APP_SECRET}", "domain": "https://open.feishu.cn", "max_concurrent": 4 },
  "parsers": {
    "pdf": { "strategy": "auto", "mineru_endpoint": null, "mineru_token": null },
    "code": { "github_domains": ["github.com", "github.example.com"] },
    "directory": { "preserve_structure": true, "max_depth": 10, "max_concurrent": 4 },
    "anydoc": { "enabled": true }
  }
}
```

<table class="ov-grouped-table">
  <thead>
    <tr><th>模組</th><th>配置項</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-group" rowspan="2"><code>retrieval</code></td>
      <td class="ov-key"><code>enable_intent</code> / <code>apply_rerank_to_context</code></td>
      <td class="ov-def"><code>true</code> / <code>false</code></td>
      <td>帶 <code>session_id</code> 時做意圖規劃；在配額前用 <code>rerank</code> 重排上下文候選</td>
    </tr>
    <tr>
      <td class="ov-key"><code>recall_intent_timeout_s</code> / <code>rewrite_timeout_s</code></td>
      <td class="ov-def"><code>5s</code> / <code>30s</code></td>
      <td>意圖分析與召回改寫超時（超時優雅回退）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="2"><code>grep</code> / <code>glob</code></td>
      <td class="ov-key"><code>grep.engine</code> / <code>threshold</code></td>
      <td class="ov-def"><code>"auto"</code> / <code>10000</code></td>
      <td><code>"auto"</code> / <code>"fulltext"</code> / <code>"fs"</code>；VikingDB 索引 <code>content</code> 截斷至 <strong>1 MB</strong>（原文保留）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>glob.engine</code> / <code>threshold</code></td>
      <td class="ov-def"><code>"fs"</code> / <code>100</code></td>
      <td><code>"auto"</code> 在支援遠端 <code>path_glob</code> 的後端按閾值切換</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="4"><code>memory</code><br><code>expiry</code></td>
      <td class="ov-key"><code>extraction_enabled</code> / <code>skill_extraction</code></td>
      <td class="ov-def"><code>true</code> / <code>false</code></td>
      <td>會話提交時抽取長期記憶 / 可複用 Skill</td>
    </tr>
    <tr>
      <td class="ov-key"><code>eager_prefetch</code> / <code>prefetch_search_topn</code></td>
      <td class="ov-def"><code>true</code> / <code>5</code></td>
      <td>抽取前預取已有記憶；另支援 <code>custom_templates_dir</code>、<code>link_enabled</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>session_auto_commit</code></td>
      <td class="ov-def"><code>false</code> / <code>"local"</code></td>
      <td><code>idle_backend: "redis"</code> 時必填頂層 <code>expiry</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>expiry.*</code></td>
      <td class="ov-def"><code>shard_count: 128</code></td>
      <td><code>service_name</code>、<code>cache.instance</code>（Redis 須 <code>default_ttl_seconds: 0</code>）、<code>publisher_separate_process: true</code>、<code>session_consumer_concurrency: 8</code></td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="2"><code>queue_workers</code></td>
      <td class="ov-key"><code>&lt;queue&gt;.max_concurrent</code></td>
      <td class="ov-def"><code>4</code>（外任務 <code>10</code>）</td>
      <td><code>add_resource</code>、<code>external_parse</code>、<code>reindex</code>、<code>session_commit</code>、<code>external_task</code>（修改須重啟）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>idle_poll_interval_seconds</code></td>
      <td class="ov-def"><code>0.2</code></td>
      <td>所有佇列沒有可領取訊息時的空閒輪詢間隔，單位為秒，實際等待上下浮動 10% 以錯開不同程序的輪詢（修改須重啟）。併發滿載時，任務完成後立即繼續嘗試領取；其他情況沿用輪詢等待。原生重試在退回佇列前等待 1 秒；Semantic 因普通鎖衝突生成替代訊息時，在投遞前等待 1 秒。熔斷器和 handoff 恢復退避仍按原有規則執行。</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="5"><code>parsers</code><br>外部擴充套件</td>
      <td class="ov-key"><code>pdf</code></td>
      <td class="ov-def"><code>strategy: "auto"</code></td>
      <td><code>"auto"</code> / <code>"local"</code> / <code>"mineru"</code>；支援 <code>mineru_endpoint</code>、<code>mineru_token</code>、<code>mineru_timeout</code>、<code>mineru_bodys</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>code</code></td>
      <td class="ov-def">公共主機</td>
      <td><code>github_domains</code>、<code>gitlab_domains</code>、<code>azure_devops_domains</code>、<code>code_hosting_domains</code>；離線可設 <code>TREE_SITTER_LANGUAGE_PACK_MANIFEST_URL</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>directory</code></td>
      <td class="ov-def"><code>max_depth: 10</code></td>
      <td><code>max_concurrent: 4</code>（全域共享）、<code>max_files</code>（Understanding 路由生效）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>feishu</code> / <code>anydoc</code></td>
      <td class="ov-def"><code>open.feishu.cn</code> / <code>true</code></td>
      <td>飛書匯入與 Office/EPUB 解析（其餘內建：<code>image</code>、<code>audio</code>、<code>video</code>、<code>markdown</code>、<code>html</code>、<code>text</code>、<code>webfeed</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>parser_api</code> / <code>compile_api</code> / <code>bot.compile</code> / <code>rules</code></td>
      <td class="ov-def">未啟用 / 預設</td>
      <td>外部 <a href="../../features/understanding-api">Understanding API</a>、遠端 Compile Runtime、Bot Compile 併發（受 <code>vlm.max_concurrent</code> 約束）與 Compiled Rule</td>
    </tr>
  </tbody>
</table>

## 加密與日誌（`encryption` / `log`）

```json
{
  "encryption": {
    "enabled": true,
    "provider": "local",
    "local": { "key_file": "~/.openviking/master.key" },
    "api_key_hashing": { "enabled": true }
  },
  "log": {
    "level": "INFO",
    "output": "file",
    "rotation": true,
    "rotation_days": 3,
    "rotation_interval": "midnight"
  }
}
```

<table class="ov-grouped-table">
  <thead>
    <tr><th>模組</th><th>配置項</th><th>預設值</th><th>說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-group" rowspan="5"><code>encryption</code></td>
      <td class="ov-key"><code>enabled</code></td>
      <td class="ov-def"><code>false</code></td>
      <td>啟用檔案級 AES-GCM 靜態加密（僅保護新寫入，不自動加密存量明文）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>provider</code></td>
      <td class="ov-def"><code>"local"</code></td>
      <td><code>"local"</code>、<code>"volcengine_kms"</code>（雲上生產推薦）、<code>"vault"</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>local</code></td>
      <td class="ov-def"><code>~/.openviking/master.key</code></td>
      <td><code>key_file</code> 或 64 位十六進位制 <code>root_key</code>（二者互斥）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>volcengine_kms</code> / <code>vault</code></td>
      <td class="ov-def"><code>cn-beijing</code> / <code>transit</code></td>
      <td>KMS（<code>key_id</code>、<code>region</code>、<code>access_key</code>、<code>secret_key</code>、<code>key_file</code>）或 Vault（<code>address</code>、<code>token</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>api_key_hashing.enabled</code></td>
      <td class="ov-def"><code>false</code></td>
      <td>僅檔案帳號儲存：Argon2id 單向雜湊儲存 API Key（獨立於檔案加密）</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="3"><code>log</code></td>
      <td class="ov-key"><code>level</code></td>
      <td class="ov-def"><code>"INFO"</code></td>
      <td><code>DEBUG</code> / <code>INFO</code> / <code>WARNING</code> / <code>ERROR</code> / <code>CRITICAL</code>（統一控制 Python / Rust / C++，原生改動須重啟）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>output</code></td>
      <td class="ov-def"><code>"stdout"</code></td>
      <td><code>"stdout"</code>、<code>"stderr"</code>、<code>"file"</code>（<code>{workspace}/log/openviking.log</code>）或自定義路徑</td>
    </tr>
    <tr>
      <td class="ov-key"><code>rotation</code> / <code>format</code></td>
      <td class="ov-def"><code>true</code> / <code>3</code> / <code>midnight</code></td>
      <td>Python 檔案輪轉並通知 Rust 重開；固定格式 <code>%(asctime)s %(levelname)s %(name)s pid=%(process)d request_id=%(request_id)s trace_id=%(trace_id)s message=%(message)s</code></td>
    </tr>
  </tbody>
</table>

> 火山引擎 KMS、Local 與 HashiCorp Vault 完整配置及存量遷移見[加密與公網代理](../../operate/security/encryption-and-proxy.md)。

## 執行時動態配置作用域

通過管理介面（`PATCH /api/v1/admin/configuration` 或帳號級介面，三態語義：省略 = 不變，具體值 = 寫入，`null` = 清除覆蓋）僅可動態修改以下配置項，永不改寫 `ov.conf`（詳見[管理員 API](../api/admin.md)）：

| 作用域 | 配置項 | 生命週期 | 生效行為 |
|---|---|---|---|
| 叢集 | `agent_evolution` | 動態 | 僅 ROOT 可更新，用作叢集預設 |
| 帳號 | `feishu`、`agent_evolution` | 動態 | ROOT 或本帳號 ADMIN 可更新；帳號未配 `feishu` 時回退叢集，已配時僅 `domain` 回退 |
| 帳號 | `github`、`acl` | 動態 | ROOT 或本帳號 ADMIN 可更新，無叢集回退 |
| 帳號 | `output_language_override`、`memory.extraction_enabled` | 動態 | ROOT 或本帳號 ADMIN 可更新；`null` 用叢集預設，語言設為 `""` 強制自動檢測 |
| 帳號 | `vlm`、`query_planner`、`parser_api.api_key` | 動態 | 僅 ROOT 可讀寫；Planner 順序：帳號 `query_planner` → 帳號 `vlm` → 叢集 `query_planner` → 叢集 `vlm` |
| 帳號 | `embedding` | 混合 | 僅 ROOT；憑據/重試/併發/熔斷動態更新，模型與向量空間僅建立帳號時指定 |
| 帳號 | `vectordb` | 僅建立時 | 僅 ROOT 建立帳號時設定；僅支援遠端 `volcengine`、`vikingdb`、`http` 且須預建集合 |

## 常見配置排障

| 現象 | 排查項 |
|---|---|
| `Invalid API key` | 核對 `api_key`、`api_base`（按量 vs 套餐端點）、帳號許可權及已匯出的 `${NAME}` 環境變數 |
| `Vector dimension mismatch` | 確保 `embedding.*.dimension`、`storage.vectordb.dimension` 與模型輸出及已有集合一致 |
| `VLM request timeout` | 檢查網路連通性，調高 `vlm.timeout` 或降低 `vlm.max_concurrent` |
| `Rate limit exceeded`（`429`） | 降低 `embedding.max_concurrent` / `vlm.max_concurrent`，必要時提升配額 |
| PostgreSQL PathLock 異常 | 檢查 `ragfs/postgres` 原生繫結、已匯出 `postgres_dsn_env`、UTF8 編碼與一致的 `service_name` |

## 相關文件

- [客戶端配置（`ovcli.conf`）](./client.md) · [閘道器配置](./gateway.md) · [完整 JSON Schema](/schemas/ov.conf.schema.json)
- [`openviking-server` CLI 參考](../cli/openviking-server.md) · [雲服務接入](../../operate/deployment/cloud-providers.md)
- [向量後端](../../operate/storage/vector-backends.md) · [儲存與快取](../../operate/storage/storage-and-cache.md) · [加密與公網代理](../../operate/security/encryption-and-proxy.md)
