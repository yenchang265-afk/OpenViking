---
description: 讀取 L0/L1/L2 內容、下載原始位元組、帶 CAS 校驗的單檔案與批次寫入，以及管理檢索標籤的 HTTP API 與 SDK 參考。
---

# 內容 API

讀取 L0/L1/L2 內容、下載原始二進位制檔案、使用樂觀併發控制（CAS）執行單檔案或批次寫入，以及維護顯式檢索標籤。認證請求頭、客戶端初始化、標準響應格式、錯誤碼與非同步任務輪詢（`GET /api/v1/tasks/{task_id}`）見[HTTP API 與 SDK 約定](overview.md)。

## 端點總覽

| 方法 | 路徑 | 用途 |
|---|---|---|
| GET | `/api/v1/content/abstract?uri={uri}` | 讀取目錄 L0 摘要或檔案已儲存的 L2 摘要 |
| GET | `/api/v1/content/overview?uri={uri}` | 讀取目錄 L1 概覽 |
| GET | `/api/v1/content/read?uri={uri}` | 讀取文本檔案（L0/L1/L2），支援按行切片與 `timestamp_version` |
| GET | `/api/v1/content/download?uri={uri}` | 下載檔案原始位元組流（`application/octet-stream`） |
| POST | `/api/v1/content/write` | 寫入單個 UTF-8 文本檔案，支援 CAS 與索引重新整理 |
| POST | `/api/v1/content/batch-write` | 在同一目錄下批次寫入檔案，支援 CAS 與合併索引重新整理 |
| POST | `/api/v1/content/set_tags` | 為單個檔案或目錄設定顯式檢索標籤 |
| POST | `/api/v1/content/batch_set_tags` | 為 1–50 個 URI 批次設定顯式檢索標籤 |

## 讀取與下載

### 讀取摘要（L0）

`GET /api/v1/content/abstract?uri={uri}` · 許可權：`USER / ADMIN`

讀取目錄 `.abstract.md` 中的 L0 摘要（不含 OKF 檔案頭，預設上限 256 字元，非 token 數），或讀取檔案 L2 向量記錄中已儲存的 `abstract`（不讀取正文，也不現場生成）。檔案 URI 不會回退到父目錄：未設定摘要返回 `""`，檔案不存在或未建 L2 索引返回 `404 NOT_FOUND`，且檔案摘要可能滯後於最新正文。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | string | 是 | — | 檔案或目錄 Viking URI |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/content/abstract?uri=viking://resources/docs/" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": "Documentation for the project API, covering authentication and endpoints."
}
```

**返回欄位**：`result`（摘要字串；檔案記錄未設定摘要時為 `""`）。常見錯誤：`400 INVALID_URI`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.abstract(uri)` · TypeScript `client.abstract(uri)` · Go `client.Abstract(ctx, uri)`

---

### 讀取概覽（L1）

`GET /api/v1/content/overview?uri={uri}` · 許可權：`USER / ADMIN`

讀取目錄 `.overview.md` 中的 L1 概覽（不含 OKF 檔案頭）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | string | 是 | — | 目錄 Viking URI |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/content/overview?uri=viking://resources/docs/" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": "## docs/\n\nContains API documentation, authentication guides, and endpoint contracts."
}
```

**返回欄位**：`result`（概覽 Markdown 字串）。常見錯誤：`400 INVALID_URI`/`INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.overview(uri)` · TypeScript `client.overview(uri)` · Go `client.Overview(ctx, uri)`

---

### 讀取檔案內容（L2）

`GET /api/v1/content/read?uri={uri}` · 許可權：`USER / ADMIN`

讀取檔案（L0/L1/L2）的 UTF-8 文本內容，支援按行切片、返回繞過快取的 `timestamp_version` 元資訊或原始模式讀取。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | string | 是 | — | 檔案 Viking URI（支援 `resources`、`user`、`agent` 作用域；會話檔案用 `viking://user/{user_id}/sessions/...` 或個人目錄別名 `viking://~/sessions/...`）或 `stat()` 返回的 32 位十六進位制向量記錄 `id` |
| `offset` | Query | integer | 否 | `0` | 起始行號（從 0 開始） |
| `limit` | Query | integer | 否 | `-1` | 最多讀取行數（`-1` 表示讀至末尾） |
| `with_meta` | Query | boolean | 否 | `false` | 讀取前繞過快取執行 stat，在 `meta.timestamp_version` 返回版本時間戳 |
| `raw` | Query | boolean | 否 | `false` | 跳過脫敏、`MEMORY_FIELDS` 過濾與即時上下文工具執行；`privacy.restore=true` 時還原 Skill/Session 佔位符 |

**契約規則**：
- **目錄與二進位制攔截**：傳入目錄返回 `400 INVALID_ARGUMENT`，`details` 為 `{"resource": "<uri>", "expected": "file", "actual": "directory"}`。已知二進位制副檔名（圖片、音影片、PDF、Office 文件、壓縮包、執行檔等）即使傳 `raw=true` 也返回 `400 INVALID_ARGUMENT`，`details` 為 `{"resource": "<uri>", "expected": "text", "actual": "binary"}`，請改用[下載原始檔案](#下載原始檔案)。`.svg`、`.ts` 等文本格式不受影響。
- **`with_meta` 與 `timestamp_version`**：HTTP 響應始終包含 `meta`（預設 `null`）。開啟 `with_meta=true` 時，`meta.timestamp_version` 由底層 `modTime` 派生為 Unix 毫秒整數（按行切片與隱私投影均保留；即時 MCP 輸出或版本不可用時為 `null`）。S3 僅保留秒級精度且讀取不阻塞寫入，版本不是唯一修訂號，元資訊與正文也不是原子快照（需要位元組級一致性時請在[批次寫入檔案](#批次寫入檔案)中配合 `expected_sha256`）。
- **作用域、ID、即時上下文與隱私**：舊 `viking://session/...` 及 `temp`、`queue` 返回 `400 INVALID_URI`。32 位十六進位制 `id` 通過異步向量索引解析（未索引或已刪除返回 `404 NOT_FOUND`）。完整讀取即時上下文（`raw=false`、`offset=0`、`limit=-1`）會追加 `## Live Result`，分頁讀取不執行工具。脫敏與還原規則（`privacy.mode`、`auto_strict`、`privacy.restore`）見[安全與隱私](../../concepts/security-and-privacy.md)。

**請求示例**

```bash
curl "http://localhost:1933/api/v1/content/read?uri=viking://resources/docs/api.md&with_meta=true" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": "# API Documentation\n\nFull content of the file.",
  "meta": {
    "timestamp_version": 1796601600123
  }
}
```

**返回欄位**：`result`（UTF-8 文本）、`meta`（預設 `null`；`with_meta=true` 時為 `{"timestamp_version": <int|null>}`）。常見錯誤：`400 INVALID_ARGUMENT`/`INVALID_URI`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.read(uri, offset=..., limit=..., with_meta=...)` / `client.read_raw(uri, offset=..., limit=...)` · TypeScript `client.read(uri, offset, limit, options)` · Go `client.Read(ctx, uri, offset, limit)` / `client.ReadMeta(ctx, uri, offset, limit)`

---

### 下載原始檔案

`GET /api/v1/content/download?uri={uri}` · 許可權：`USER / ADMIN`（或一次性簽名 MCP 下載令牌）

下載圖片、PDF、壓縮包或任意已儲存檔案的原始位元組流。未攜帶 API Key 而攜帶簽名 MCP 下載令牌時，服務端僅返回令牌繫結的檔案並忽略 `uri`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | string | 條件必填 | — | 檔案 Viking URI；除非通過簽名 MCP 下載令牌鑑權，否則必填 |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/content/download?uri=viking://resources/images/logo.png" \
  -H "Authorization: Bearer your-key" \
  --output logo.png
```

**返回示例**

成功時返回 HTTP `200 OK` 與原始二進位制位元組，不使用標準響應格式：

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename*=UTF-8''logo.png

<binary body>
```

**返回欄位**：響應體為檔案原始位元組，響應頭含 `Content-Type: application/octet-stream` 與 UTF-8 `Content-Disposition`。錯誤時返回標準響應格式錯誤包（`400 INVALID_ARGUMENT`/`INVALID_URI`、`401 UNAUTHENTICATED`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`）。

**SDK**：Python `client.download_bytes(uri)` · TypeScript `client.downloadBytes(uri)` · Go `client.DownloadBytes(ctx, uri)`

## 寫入與批次寫入

### 單檔案寫入

`POST /api/v1/content/write` · 許可權：`USER / ADMIN`

寫入 UTF-8 文本檔案，可選樂觀併發 CAS 校驗（`expected_timestamp_version`）、儲存快照並重新整理關聯的語義產物與向量索引。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | string | 是 | — | 目標檔案 Viking URI |
| `content` | Body | string | 是 | — | UTF-8 文本內容 |
| `mode` | Body | string | 否 | `"replace"` | `"replace"` 覆蓋或建立；`"append"` 追加或建立；`"create"` 在寫鎖內檢查，檔案已存在則返回 `409 ALREADY_EXISTS` |
| `expected_timestamp_version` | Body | integer | 否 | `null` | 樂觀併發 CAS 版本（`>= 0`，`0` 有效）；在寫鎖內通過繞過快取的後端 stat 校驗；不可與 `"create"` 同傳 |
| `wait` | Body | boolean | 否 | `false` | 是否等待檔案摘要與向量重新整理完成（符合條件的父目錄重新整理仍非同步執行） |
| `defer_processing` | Body | boolean | 否 | `false` | 優先於 `wait`；只提交正文（及可選快照）不派發索引（狀態 `"deferred"`，後續呼叫 `reindex()`） |
| `processing_mode` | Body | string | 否 | `"semantic_and_vectors"` | `"semantic_and_vectors"` 或 `"vectors_only"`（拒絕已移除的 `regenerate_semantics`/`revectorize`） |
| `use_snapshot` | Body | boolean | 否 | `false` | 在內容鎖內為寫入檔案儲存快照 |
| `tags` | Body | string[] | 否 | `null` | 隨首次向量 upsert 寫入的顯式 `k=v` 標籤；省略或 `[]` 配 `replace` 保留已有標籤 |
| `tag_mode` | Body | string | 否 | `"replace"` | `"replace"`、`"append"` 或 `"clear"`（`clear` 清除已有標籤並忽略 `tags`） |
| `acl` | Body | object | 否 | `null` | 目標檔案直接 ACL，需 `manage` 許可權，見[ACL API](acl.md) |
| `resolve_conflicts` | Body | boolean | 否 | `false` | 標記本次編輯為人工衝突解決 |
| `timeout` | Body | float | 否 | `null` | 已廢棄，相容接受並忽略；請在 HTTP 客戶端配置超時 |
| `telemetry` | Body | boolean/object | 否 | `false` | 是否返回操作遙測資料 |

**契約規則**：
- **CAS（`expected_timestamp_version`）**：版本不一致或檔案缺失會在落盤正文、快照或任務前返回 `409 CONFLICT`，`details` 含 `{"conflict_type": "timestamp_version_mismatch", "expected_timestamp_version": ..., "actual_timestamp_version": ...}`（缺失或不可用時為 `null`）。拒絕字串、布林、浮點與負數；目錄目標在 CAS 前返回 `400 INVALID_ARGUMENT`。
- **目標與副檔名**：自動建立缺失父目錄。新建檔案僅允許文本副檔名（`.md`、`.txt`、`.json`、`.yaml`、`.yml`、`.toml`、`.py`、`.js`、`.ts`）。已安裝 Skill（含 `resources/` 與 `memories/`）須通過[Skills API](skills.md)修改。已存在的 `.abstract.md`/`.overview.md` 可修改正文（僅提交正文保留 OKF 後設資料，提交完整 OKF 須與存量一致；僅重建目錄 L0/L1 向量），不能通過公共 API 新建。
- **任務與延遲處理**：當 `defer_processing=false` 時，單檔案寫入都會建立持久任務並通過後臺佇列執行索引（`wait=false` 立即返回 `task_id` 供 `GET /api/v1/tasks/{task_id}` 輪詢；`wait=true` 等待該任務完成後返回且響應不含 `task_id`）。`defer_processing=true` 優先於 `wait`，只提交正文、不建立任務也不派發索引佇列，且禁止組合生效的 `tags`/`acl` 更新或 `resolve_conflicts=true`。只儲存檔案的名稱空間（`viking://system/`）返回 `"skipped"` 且不支援 `reindex()`。正文提交後若索引失敗，已寫入正文仍可讀。

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/content/write \
  -H "Authorization: Bearer your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "uri": "viking://resources/docs/api.md",
    "content": "# Updated API\n\nFresh content.",
    "expected_timestamp_version": 1796601600123,
    "tags": ["team=search", "env=prod"],
    "tag_mode": "replace"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/docs/api.md",
    "root_uri": "viking://resources/docs",
    "context_type": "resource",
    "mode": "replace",
    "written_bytes": 29,
    "content_updated": true,
    "semantic_status": "queued",
    "vector_status": "queued",
    "queue_status": null,
    "task_id": "tsk_01j9x"
  }
}
```

**返回欄位**：`uri`、`root_uri`、`context_type`、`mode`、`written_bytes`、`content_updated`、`semantic_status` / `vector_status`（非同步為 `"queued"`，`wait=true` 為 `"complete"`，`defer_processing=true` 為 `"deferred"`，只儲存檔案名稱空間為 `"skipped"`）、`queue_status`，以及 `task_id`（僅在 `wait=false` 且 `defer_processing=false` 時返回，輪詢 `GET /api/v1/tasks/{task_id}` 至 `completed`）。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`409 CONFLICT`（CAS 衝突或鎖競爭）。

**SDK**：Python `client.write(uri, content, mode=..., wait=..., options=...)` · TypeScript `client.write(uri, content, options)` · Go `client.Write(ctx, uri, content, opts)`

---

### 批次寫入檔案

`POST /api/v1/content/batch-write` · 許可權：`USER / ADMIN`

在同一已存在的 Resource 或 Memory 目錄（`root_uri`）下，持所有目標檔案的精確鎖批次寫入，並在寫完後合併執行一次語義與向量重新整理。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `root_uri` | Body | string | 是 | — | 包含全部目標的已存在 Resource 或 Memory 目錄 |
| `operations` | Body | array | 是 | — | 寫入項列表（`root_uri` 下的規範 URI 不可重複且須屬同一 context type，見下表） |
| `wait` | Body | boolean | 否 | `true` | 是否等待 `content_batch_write` 任務完成（`false` 返回 `task_id`） |
| `use_snapshot` | Body | boolean | 否 | `false` | 釋放鎖前將成功寫入合併儲存為一個快照 |
| `processing_mode` | Body | string | 否 | `"semantic_and_vectors"` | 整批統一模式（`"semantic_and_vectors"` 或 `"vectors_only"`） |
| `defer_processing` | Body | boolean | 否 | `false` | 正文提交後直接完成任務、不派發索引佇列（拒絕生效的 `tags`/`acl` 與 `resolve_conflicts=true`） |
| `skip_conflicts` | Body | boolean | 否 | `false` | 跳過 CAS、存在性或目錄校驗失敗的目標並寫入 `conflicts`，相容項繼續寫入 |
| `timeout` | Body | float | 否 | `null` | 已廢棄，相容接受並忽略；請在 HTTP 客戶端配置超時 |
| `telemetry` | Body | boolean/object | 否 | `false` | 是否返回操作遙測資料 |

**單個寫入項（`operations[]`）**

| 欄位 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|
| `uri` | string | 是 | — | `root_uri` 下的目標檔案 URI（Resource 允許任意安全副檔名；Memory 僅限文本副檔名） |
| `content` | string | 條件必填 | — | UTF-8 文本；與 `content_base64` 二選一 |
| `content_base64` | string | 條件必填 | — | Base64 編碼位元組（僅 Resource 目標支援） |
| `mode` | string | 否 | `"replace"` | `"replace"`、`"append"`、`"create"` 或 `"upsert"`（`replace`/`create`/`upsert` 均覆蓋或建立） |
| `expected_sha256` | string | 否 | `null` | 已有位元組的小寫 64 位十六進位制 SHA-256，可與 `expected_timestamp_version` 組合 |
| `expected_timestamp_version` | integer | 否 | `null` | 非負整數版本時間戳，在整批鎖內於任意寫入前校驗 |
| `if_absent` | boolean | 否 | `false` | 僅目標不存在時建立；不可與 `expected_sha256`、`expected_timestamp_version` 或 `append` 同用 |
| `resolve_conflicts` | boolean | 否 | `false` | 僅對已有 Resource Markdown 的 `replace`/`create` 生效（更新 `has_conflict`/`conflict_num` 標籤） |
| `tags` | string[] | 否 | `null` | 該檔案的 `k=v` 檢索標籤，隨首次向量 upsert 寫入 |
| `tag_mode` | string | 否 | `"replace"` | `"replace"`、`"append"` 或 `"clear"` |
| `acl` | object | 否 | `null` | 該檔案直接 ACL，需 `manage` 許可權 |

**契約規則**：先獲取整批目標精確鎖並完成全部 CAS/存在性/目錄校驗再寫入；目錄目標返回 `400 INVALID_ARGUMENT`（開啟 `skip_conflicts=true` 時計入 `conflicts` 並跳過）。同目錄下不同檔案可並行寫入；父目錄重新整理按直接父目錄非同步合併提交一次。只儲存檔案的名稱空間無論 `defer_processing` 取值均返回 `"skipped"`。若正文已提交但非同步重新整理入隊失敗，請用最終正文以 `replace`/`create`/`upsert` 重試，切勿盲目重放 `append`。

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/content/batch-write \
  -H "Authorization: Bearer your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "root_uri": "viking://resources/wiki",
    "operations": [
      {
        "uri": "viking://resources/wiki/new.md",
        "content": "# New page\n",
        "mode": "upsert",
        "if_absent": true
      }
    ],
    "wait": false
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "root_uri": "viking://resources/wiki",
    "created": ["viking://resources/wiki/new.md"],
    "updated": [],
    "unchanged": [],
    "semantic_status": "queued",
    "vector_status": "queued",
    "queue_status": null,
    "task_id": "tsk_01j9z"
  }
}
```

**返回欄位**：`root_uri`、`created`、`updated`、`unchanged`、可選 `conflicts`（`skip_conflicts=true` 時保留 CAS 詳情）、`semantic_status`、`vector_status`、`queue_status`，以及 `task_id`（`wait=false` 時返回，輪詢 `GET /api/v1/tasks/{task_id}`；`wait=true` 時省略並返回 `"complete"`）。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`409 CONFLICT`。

**SDK**：Python `client.batch_write(root_uri, operations, wait=..., options=...)` · TypeScript `client.batchWrite(rootUri, operations, options)` · Go `client.BatchWrite(ctx, rootURI, operations, opts)`

## 檢索標籤

### 設定檢索標籤

`POST /api/v1/content/set_tags` · 許可權：`USER / ADMIN`

為單個檔案或目錄設定顯式 `k=v` 檢索標籤（供[檢索 API](retrieval.md)過濾使用）。相容別名 `POST /api/v1/fs/attrs/set_tags` 行為完全一致，當前 SDK 預設走該別名路徑。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | string | 是 | — | 目標檔案或目錄 Viking URI |
| `tags` | Body | string[] | 否 | `null` | `k=v` 列表；`append` 模式另支援按序有限十進位制算術 `k+=number`/`k-=number`（缺失鍵按 `0` 計算，允許負值；讀改寫非原子）。`mode="clear"` 時忽略 |
| `mode` | Body | string | 否 | `"replace"` | `"replace"` 覆蓋標籤，`"append"` 按鍵按序合併/運算，`"clear"` 清除全部標籤 |
| `recursive` | Body | boolean | 否 | `false` | 目標為目錄時是否遞迴更新下級檔案 |
| `telemetry` | Body | boolean/object | 否 | `false` | 是否返回操作遙測資料 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/content/set_tags \
  -H "Authorization: Bearer your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "uri": "viking://resources/project/",
    "tags": ["team=search", "env=prod"],
    "mode": "replace",
    "recursive": true
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/project/",
    "updated_uris": ["viking://resources/project/guide.md"],
    "root_uri": "viking://resources/project/",
    "context_type": "resource",
    "tags": ["team=search", "env=prod"],
    "mode": "replace",
    "success_count": 1,
    "skipped_count": 0,
    "failed_count": 0,
    "tags_updated": true
  }
}
```

**返回欄位**：`uri`、`updated_uris`（實際更新的語義記錄 URI）、`root_uri`、`context_type`、`tags`、`mode`、`success_count`、`skipped_count`、`failed_count`、`tags_updated`。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.set_tags(uri, tags=..., mode=..., recursive=..., options=...)` · TypeScript `client.setTags(uri, tags, options)` · Go `client.SetTags(ctx, uri, tags, opts)`

---

### 批次設定檢索標籤

`POST /api/v1/content/batch_set_tags` · 許可權：`USER / ADMIN`

單次請求為 1–50 個去重後的 URI 批次更新顯式檢索標籤，並對每個目標隔離錯誤。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uris` | Body | string[] | 是 | — | 1–50 個目標檔案或目錄 Viking URI（按輸入順序規範化並去重） |
| `tags` | Body | string[] | 否 | `null` | `k=v` 列表（`append` 模式支援 `k+=number`/`k-=number`）；`mode="clear"` 時忽略 |
| `mode` | Body | string | 否 | `"replace"` | `"replace"`、`"append"` 或 `"clear"` |
| `recursive` | Body | boolean | 否 | `false` | 對 `uris` 中的目錄是否遞迴更新下級檔案 |
| `telemetry` | Body | boolean/object | 否 | `false` | 是否返回操作遙測資料 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/content/batch_set_tags \
  -H "Authorization: Bearer your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "uris": [
      "viking://resources/project/a.md",
      "viking://resources/project/b.md"
    ],
    "tags": ["used_count+=1"],
    "mode": "append"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "items": [
      {
        "uri": "viking://resources/project/a.md",
        "updated_uris": ["viking://resources/project/a.md"],
        "root_uri": "viking://resources/project",
        "context_type": "resource",
        "tags": ["used_count=1"],
        "mode": "append",
        "success_count": 1,
        "skipped_count": 0,
        "failed_count": 0,
        "tags_updated": true
      }
    ],
    "failed": [
      {
        "uri": "viking://resources/project/b.md",
        "error": {
          "code": "NOT_FOUND",
          "message": "Resource not found: viking://resources/project/b.md"
        }
      }
    ]
  }
}
```

**返回欄位**：`items`（逐項更新結果；目標無語義記錄仍計入成功且 `tags_updated: false`）、`failed`（真實失敗項 `{uri, error: {code, message}}`）。常見錯誤：`400 INVALID_ARGUMENT`（`uris` 超出 1–50 或 `mode` 非法）。

**SDK**：Python `client.batch_set_tags(uris, tags=..., mode=..., recursive=..., options=...)` · TypeScript `client.batchSetTags(uris, tags, options)` · Go `client.BatchSetTags(ctx, uris, tags, opts)`

## 相關文件

- [資源與 Watch API](resources.md) · [HTTP API 與 SDK 約定](overview.md) · [檔案系統 API](filesystem.md)
- [檢索 API](retrieval.md) · [系統與任務 API](system-and-ops.md) · [安全與隱私](../../concepts/security-and-privacy.md)
