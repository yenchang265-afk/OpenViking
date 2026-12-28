---
description: 匯入資源、臨時檔案上傳、共享資源操作、索引重建與定時 Watch 監控任務的 HTTP API 與 SDK 參考。
---

# 資源與 Watch API

本頁提供外部資源匯入、臨時檔案上傳、共享資源複製/移動/刪除、索引重建與定時 Watch 管理的介面契約。認證請求頭、客戶端初始化、標準響應格式、錯誤碼與非同步任務輪詢（`GET /api/v1/tasks/{task_id}`）見[HTTP API 與 SDK 約定](overview.md)。

## 端點總覽

| 方法 | 路徑 | 用途 |
|---|---|---|
| POST | `/api/v1/resources` | 從遠端 URL 或 `temp_file_id` 匯入資源 |
| POST | `/api/v1/resources/temp_upload` | 上傳本地檔案至臨時儲存並返回 `temp_file_id` |
| POST | `/api/v1/resources/cp` | 在 `viking://resources/` 下複製共享資源 |
| POST | `/api/v1/resources/mv` | 在 `viking://resources/` 下移動或重新命名共享資源 |
| DELETE | `/api/v1/resources?uri={uri}` | 刪除 `viking://resources/` 下的共享資源 |
| POST | `/api/v1/content/reindex` | 校驗並重建已有內容的語義產物或向量索引 |
| GET | `/api/v1/watches` | 列出 Watch（支援分頁）或按 `to_uri` 查詢單個任務 |
| GET | `/api/v1/watches/{task_id}` | 按任務 ID 查詢單個 Watch |
| PATCH | `/api/v1/watches/{task_id}` | 按任務 ID 更新、暫停或恢復 Watch |
| PATCH | `/api/v1/watches?to_uri={to_uri}` | 按目標 URI 更新、暫停或恢復 Watch |
| DELETE | `/api/v1/watches/{task_id}` | 按任務 ID 刪除 Watch 計劃 |
| DELETE | `/api/v1/watches?to_uri={to_uri}` | 按目標 URI 刪除 Watch 計劃 |
| POST | `/api/v1/watches/{task_id}/trigger` | 按任務 ID 立即觸發一次 Watch 同步 |
| POST | `/api/v1/watches/trigger?to_uri={to_uri}` | 按目標 URI 立即觸發一次 Watch 同步 |

## 資源匯入

### 匯入資源

`POST /api/v1/resources` · 許可權：`USER / ADMIN`

匯入遠端 URL 或已上傳的臨時檔案（`temp_file_id`），解析規範 URI、寫入解析結果、執行語義與向量索引，並按需建立定時 Watch。直接 HTTP 呼叫不接受宿主機本地路徑，本地檔案須先通過[上傳臨時檔案](#上傳臨時檔案)獲取 `temp_file_id`。

支援的來源型別：文件（`.pdf`、`.md`、`.html`、`.doc`/`.docx`/`.odt`/`.rtf`、`.txt`、`.epub`）、表格與簡報（`.xlsx`/`.xls`/`.csv`/`.ods`、`.pptx`/`.ppt`/`.odp`）、程式碼與 Git（`*.py`、`git://...`、`https://github.com/{org}/{repo}` 含 `/raw/...`、`.zip`，遵循 `.gitignore`）、媒體檔案（圖片/影片/音訊，可選 VLM 理解預設關閉 `vlm.media.enabled=false`，見[服務端配置](../config/server.md)）、飛書/Lark（`doc`/`docx`、`wiki`、`sheets`、`bitable`、`mindnote`/`mindnotes`、`slides`、雲盤檔案與目錄）、網頁抓取（`https://host/path`）及整站匯入（`sitemap.xml`、`rss.xml`、`atom.xml`、`/feed` 或 `args.site=true`，受 `parsers.webfeed` 約束）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `path` | Body | string | 條件必填 | — | 遠端 URL（`http`/`https`/`git`/`tos://`），與 `temp_file_id` 二選一 |
| `temp_file_id` | Body | string | 條件必填 | — | `temp_upload` 返回的上傳 ID；一次性快照，不可與 `watch_interval > 0` 組合 |
| `to` | Body | string | 否 | — | 最終目標 URI。不存在則建立，已存在則覆蓋重新整理（清理目錄內未再生成的舊檔案）。與 `parent` 互斥 |
| `parent` | Body | string | 否 | — | 父目錄 URI，資源放入其下。與 `to` 互斥 |
| `create_parent` | Body | boolean | 否 | `false` | 父目錄不存在時自動建立 |
| `add_type` | Body | string | 否 | `null` | 顯式指定 Connector 型別；要求同時傳 `path` 和精確 `to`，禁止與 `parent` 或 `temp_file_id` 組合 |
| `source_name` | Body | string | 否 | `null` | 來源顯示名；上傳檔案省略時使用原始檔名 |
| `reason` | Body | string | 否 | `""` | 匯入原因。普通匯入時，若 `instruction` 為空，解析器使用 `reason` 作為處理指令 |
| `instruction` | Body | string | 否 | `""` | 語義提取處理指令（實驗特性） |
| `processing_mode` | Body | string | 否 | `"semantic_and_vectors"` | `"semantic_and_vectors"` 生成 `.abstract.md`/`.overview.md` 與向量；`"vectors_only"` 跳過 VLM 摘要、保留已有摘要並僅更新檔案向量 |
| `strict` | Body | boolean | 否 | `false` | `false` 僅允許全新空原生目標首次匯入部分提交（`status="partial"`、`import_complete=false`、`failed_files`）；已有目標更新遇到失敗始終拒絕 |
| `wait` | Body | boolean | 否 | `false` | 是否等待本次匯入的語義與向量處理完成；Connector 匯入不支援 `wait=true` |
| `timeout` | Body | float | 否 | `null` | 已廢棄，相容接受但忽略；請在 HTTP 客戶端配置超時 |
| `ignore_dirs` | Body | string | 否 | `null` | 要忽略的目錄名（逗號分隔） |
| `include` | Body | string | 否 | `null` | 包含檔案的 glob 模式 |
| `exclude` | Body | string | 否 | `null` | 排除檔案的 glob 模式 |
| `directly_upload_media` | Body | boolean | 否 | `true` | 是否直接上傳媒體檔案 |
| `preserve_structure` | Body | boolean | 否 | `null` | 是否保留源目錄結構 |
| `as_item` | Body | boolean | 否 | `false` | 將匯入目錄宣告為 [Item](retrieval.md) 或複用已有 Item 根（僅商業版 VikingDB 支援） |
| `item_attrs` | Body | object | 否 | — | Item 根的字串鍵值對；要求 `as_item=true` |
| `tags` | Body | string[] | 否 | `null` | 隨生成向量記錄寫入的顯式 `k=v` 檢索標籤 |
| `tag_mode` | Body | string | 否 | `"replace"` | `"replace"`、`"append"` 或 `"clear"`（`clear` 忽略 `tags`；空陣列配 `replace` 不修改已有標籤） |
| `acl` | Body | object | 否 | `null` | 最終匯入根節點的直接 ACL，需 `manage` 許可權，見[ACL API](acl.md) |
| `watch_interval` | Body | float | 否 | `0` | 定時更新間隔（分鐘）。`> 0` 建立 Watch（繫結 `to` 或解析出的 `root_uri`）；`<= 0` 時原生匯入若顯式傳 `to` 會暫停唯一可訪問 Watch（多工返回 `409`），Connector 匯入不影響已有 Watch |
| `is_active` | Body | boolean | 否 | `true` | Watch 初始啟用狀態。設為 `false` 要求 `watch_interval > 0` 且提供 `to` 或 `parent`（Connector 要求精確 `to`）；首次匯入仍執行一次，隨後保持暫停 |
| `args` | Body | object | 否 | `{}` | 來源專用解析/訪問引數（見下表）；核心請求欄位不得放入 `args` |
| `telemetry` | Body | boolean/object | 否 | `false` | 是否返回操作遙測資料 |

**來源專用 `args`**

| 來源 | 支援的欄位 |
|---|---|
| 通用 | `parse_mode`：`"default"`、`"no_split"`（每個文件轉為單個不拆分 Markdown；單檔案且省略 `to` 時不建包裹目錄；目錄檔案改用原生解析器）或 `"none"`（字串值，非 `null`——直接匯入已完成的 Understanding 結果 ZIP URL 或 `temp_file_id`，跳過格式解析並繼續走標準語義/向量/ACL/標籤流程；不可與 `site=true`、爬蟲引數、`parser_backend` 或 Connector 混用；解壓上限 1 GiB 且 ≤ 1,024 條目；禁止含 `.abstract.md`/`.overview.md`/`.relations.json`/`.artifact_manifest.json`/`.source.json`/控制檔案，忽略並重建 `.image_mappings.json`，拒絕 `..zip` 等無效名稱，按檔名或 `args.resource_name` 推斷原格式，預設 PDF） |
| Git（HTTPS） | `branch`、`commit`、`auth_config`：`{"username": "oauth2", "token": "..."}`（僅 TLS；`watch_interval > 0` 時存於 Watch 私有狀態且不暴露給查詢介面；拒絕明文 HTTP 與帶鑑權重定向） |
| 私有 TOS / Connector | 快照 URL：`tos_signature`（`X-Tos-Signature`）與 `tos_access`（`X-Tos-Access`）二選一（不持久化）。TOS Connector（`tos://` 不回退內建訪問器）：`tos_prefix` 與 `exclude` |
| 網頁爬蟲 | `depth`（`> 0` 啟用同域 BFS + trafilatura 提取）、`max_pages`、`include_paths` / `exclude_paths`（路徑字首匹配，如 `"/docs/"`）、`allow_external_links`、`skip_download_links`（預設 `true`） |
| 整站匯入 | `site`（`true`/`false`）以及 `max_pages` 等 `webfeed` 覆蓋引數 |
| 飛書 / Lark | `feishu_access_token`（使用者 token）、`feishu_refresh_token`（使用者 token Watch，可同時傳入 `feishu_app_id` + `feishu_app_secret`，否則由匹配的服務端 `FEISHU_APP_ID`/`FEISHU_APP_SECRET` 或 `ov.conf` `feishu.*` 重新整理）、`feishu_app_id`（請求級應用匯入，需宿主提供 Client Assertion）、`lark_file: {"tenant_access_token": "..."}`（一次性單文件，與使用者 token 互斥）、`feishu_preflight`（布林值，預設 `false`；開啟入隊前遠端預檢，預檢不自動重試）、`feishu_recursive`（遞迴 Wiki 子節點）、`feishu_expand_mentions`（布林值，預設 `false`；適用於內建飛書解析器處理的單文件、目錄及遞迴 Wiki，選擇 Understanding 後開啟此項會報引數錯誤；開啟後將 Docx 人員提及解析為姓名和郵箱，欄位/許可權不可用時保留原 `@open_id`）、`feishu_max_download_bytes`（預設每次匯入 1 GiB） |

**契約規則**：
- **目標作用域**：支援 `viking://resources/...`、個人目錄別名 `viking://~/resources/...`、`viking://user/{user_id}/resources/...` 與 `viking://user/{user_id}/peers/{peer_id}/resources/...`（`user_id`/`peer_id` 須為安全單段標識，禁止 `/`, `.`, `..`, `:`, `+`；拒絕無 uid 的 `viking://user/resources/...`）。省略 `to` 與 `parent` 時回退使用者或服務端 `add_targets.resource_uri`。寫許可權在入隊前校驗；不可讀同名衝突自動追加 `_1`、`_2`。
- **飛書與憑據**：Mindnote 需 `mindnote:node:read`（圖片下載需 `docs:document.media:download`，無許可權時保留正文與原圖連結）；Slides 匯出為 PPTX（超時 120 秒）；私有域名須配置 `feishu.oauth_base_url`。Watch 私有憑據儲存在服務端私有 Watch 狀態中（僅在開啟 VikingFS 檔案加密時靜態加密）。直接編輯純文本請使用[內容 API](content.md)。
- **非嚴格首次匯入**：`strict=false` 下僅全新空預佔的原生目標允許部分提交；零成功檔案、根節點/鑑權失敗或已有目標更新的任意失敗均拒絕整輪匯入。巢狀 ZIP 失敗以 `bundle.zip/path/to/file` 形式上報。
- **飛書流控與重試**：入隊前預檢預設關閉，遠端許可權與內容錯誤由後臺任務返回。後臺匯入按飛書域名與憑據身份（應用 ID、顯式 tenant token 或使用者 token）共享程序內 FIFO 併發 AIMD 視窗（上限由叢集配置 `feishu.max_concurrent` 控制，預設 `4`）與冷卻時間。僅自動重試 GET 的限流（HTTP 429、`99991400`、下載 `1061045`）和瞬態錯誤（非限流瞬態錯誤最多退避 3 次），單次 API 准入與重試總預算為 60 秒，並遵守 `Retry-After` / `X-OGW-RateLimit-Reset` 恢復頭；`POST` 等寫操作不自動重放。`wait=true` 會等待後臺重試。普通單文件仍可能在提交階段建立 Understanding 任務，其內部飛書呼叫不受本機視窗控制。

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/resources \
  -H "Authorization: Bearer your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "path": "https://example.com/guide.md",
    "to": "viking://resources/guide.md",
    "reason": "User guide",
    "tags": ["team=search", "env=prod"],
    "args": {"parse_mode": "no_split"}
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "status": "success",
    "root_uri": "viking://resources/guide.md",
    "task_id": "7f02e980-8df9-4f27-a570-4d8428cbed8a"
  }
}
```

**返回欄位**：`status`（原生匯入為 `"success"`，Connector 匯入為 `"accepted"`，非嚴格首次匯入部分成功為 `"partial"` 並附帶 `import_complete: false` 與 `failed_files`）、`root_uri`（目標需在後臺確定時，提交響應省略該欄位）、`task_id`。不建立 Watch 的飛書匯入關閉預檢、未傳 `to` 且來源名稱尚未知時，會在後臺讀取來源後確定目標；不使用 Understanding 的匯入也適用。最終 `root_uri` 從已完成任務的結果中獲取。`wait=false` 時 `"success"` 或 `"accepted"` 均不代表處理完成，須輪詢 `GET /api/v1/tasks/{task_id}`（見[系統與任務 API](system-and-ops.md)）至 `completed` 並處理 `failed`/`cancelled`（Git 匯入階段含 `queued`、`fetching`、`parsing`、`finalizing`、`processing_queue`）。常見錯誤：`400 INVALID_ARGUMENT`/`INVALID_URI`、`403 PERMISSION_DENIED`、`409 CONFLICT`。

**SDK**：Python `client.add_resource(path, to=..., parent=..., wait=..., options=...)` · TypeScript `client.addResource(source, options)` · Go `client.AddResource(ctx, path, opts)`（SDK 自動上傳本地檔案與目錄）。

---

### 上傳臨時檔案

`POST /api/v1/resources/temp_upload` · 許可權：`USER / ADMIN`（或一次性簽名 MCP 上傳令牌）

以 `multipart/form-data` 上傳本地檔案至服務端臨時儲存，返回 `temp_file_id` 供 `POST /api/v1/resources`、[Skills API](skills.md) 或 [OVPack API](ovpack.md) 消費。未攜帶 API Key 而攜帶簽名 MCP 上傳令牌時，服務端會在同次請求內完成繫結的資源或 Skill 匯入。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `file` | Body | UploadFile | 是 | — | 本地檔案（`multipart/form-data`；直接 HTTP 匯入本地目錄需先打包為 `.zip`） |
| `upload_mode` | Body | string | 否 | `"local"` | `"local"`（單節點）或 `"shared"`（分散式共享儲存，返回 `shared_<upload_id>`，上傳者本人在 `server.temp_upload.ttl_seconds` 預設 2d 內可重複消費；內容位於使用者 temp 桶並按日桶清理） |
| `telemetry` | Body | boolean | 否 | `false` | 是否返回操作遙測資料 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/resources/temp_upload \
  -H "Authorization: Bearer your-key" \
  -F "file=@./documents/guide.md" \
  -F "upload_mode=shared"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "temp_file_id": "shared_7f3c1b8d4f2e4b1bb0f6e8b2d9a4c123"
  }
}
```

**返回欄位**：`temp_file_id`（`local` 模式返回 `upload_<id>.<ext>`，`shared` 模式返回 `shared_<YYYYMMDD>-<uuid>`，傳入 `POST /api/v1/resources`）。shared 上傳位於 `viking://buckets/temp/{user_id}/{YYYY}/{MM}/{DD}/up-{uuid}/`。`api_key` 模式下該介面僅接受 user/admin API Key，ROOT Key 在解析上傳正文前即返回 `403`（`dev` 模式預設 ROOT 仍支援普通上傳；ROOT 全量恢復須改用 `POST /api/v1/admin/full-restore/upload`，見 [OVPack API](ovpack.md)）。常見錯誤：`400 INVALID_ARGUMENT`、`401 UNAUTHENTICATED`、`403 PERMISSION_DENIED`、`413`（超過體積上限）。

**SDK**：本地路徑由 Python（`ovcli.conf` 中設定 `upload.mode = "shared"`）、TypeScript 與 Go（`Config{UploadMode: "shared"}`）SDK 自動呼叫。

### 查詢上傳限制

返回伺服器的上傳限制（`server.upload`），讓客戶端在上傳前先檢查檔案。

**API 實現介紹**

Web Studio、各 SDK 與 CLI 會讀取這些限制，而不是寫死在程式中。服務端會強制執行相同的數值：[temp_upload](#上傳臨時檔案) 會拒絕大於 `max_file_bytes` 的檔案。

**介面和引數說明**

此介面沒有引數。

**響應欄位**

| 欄位 | 型別 | 說明 |
|------|------|------|
| max_file_bytes | int | 單一檔案的大小上限 |
| max_session_bytes | int | 單次上傳（例如一個資料夾）的總大小上限 |
| max_files | int | 單次上傳的檔案數量上限 |
| part_size_bytes | int | 分片上傳時客戶端使用的分片大小 |

**使用示例**

**HTTP API**

```
GET /api/v1/uploads/limits
```

```bash
curl http://localhost:1933/api/v1/uploads/limits \
  -H "X-API-Key: your-key"
```

**響應示例**

```json
{
  "status": "ok",
  "result": {
    "max_file_bytes": 2147483648,
    "max_session_bytes": 5368709120,
    "max_files": 10000,
    "part_size_bytes": 1048576
  }
}
```

---

### 分片上傳工作階段

把一個大檔案，或整個資料夾（不需壓縮），按檔案切成編號的分片上傳。分片可以重送、中斷的上傳可以續傳，客戶端與服務端都不會把整個檔案載入記憶體。完成工作階段後會返回 `temp_file_id`，可像其他臨時上傳一樣傳給 [add_resource](#匯入資源)；資料夾工作階段的匯入結果與對應的 zip 上傳完全相同。

Python SDK、Go SDK、TypeScript SDK（Node.js）、`ov add-resource` 與 Web Studio 會自動使用工作階段，伺服器不支援時會退回 [temp_upload](#上傳臨時檔案)。

**API 實現介紹**

| 方法 | 路徑 | 用途 |
|------|------|------|
| POST | `/api/v1/uploads` | 為一個檔案或一個資料夾建立工作階段 |
| PUT | `/api/v1/uploads/{upload_id}/files/{file_index}/parts/{part_number}` | 以原始請求主體儲存某檔案的一個分片（從 1 開始編號） |
| GET | `/api/v1/uploads/{upload_id}` | 查詢已收到的分片，用於續傳 |
| POST | `/api/v1/uploads/{upload_id}/complete` | 完成工作階段（所有分片都必須已收到）並返回 `temp_file_id` |
| DELETE | `/api/v1/uploads/{upload_id}` | 中止並丟棄工作階段 |

**限制與規則**：
- 每個檔案不得超過 `server.upload.max_file_bytes`，總大小不得超過 `max_session_bytes`，檔案數不得超過 `max_files`（見 [upload_limits](#查詢上傳限制)）；超過限制的上傳或分片會返回 HTTP 413。
- 除了每個檔案的最後一個分片外，每個分片都必須剛好是 `part_size_bytes`（建立工作階段時返回）；最後一個分片為剩餘部分。空檔案沒有分片。
- 路徑必須是相對路徑、使用正斜線，並在建立時檢查：絕對路徑、`..`、磁碟代號、NUL、空白或 `.` 路徑段，以及互相衝突的路徑（包括大小寫不同或同時作為檔案與資料夾）都會被拒絕並返回 HTTP 400。
- 工作階段屬於建立它的 account 與 user，並在 `server.temp_upload.ttl_seconds` 後過期。
- 新工作階段依 `server.temp_upload.default_mode` 決定存放位置：
  - `local`：分片暫存在接收請求的伺服器磁碟上；`upload_id` 為 32 個十六進位字元，`complete` 返回 `session_<upload_id>`。
  - `shared`：工作階段及其分片存放在 `viking://buckets/temp/{user_id}/` 下的共享儲存中，任一副本都能處理該工作階段的任何請求；`upload_id` 形如 `<YYYYMMDD>-<32 個十六進位字元>`，`complete` 返回 `shared_<upload_id>`，與其他 shared 上傳一樣使用。`complete` 只檢查所有分片均已儲存；分片在上傳被使用時才合併一次。
- 對已存在工作階段的請求會交給擁有該 `upload_id` 的儲存處理，因此在 `default_mode` 變更前開始的工作階段仍可完成。

**介面和引數說明**

**建立工作階段的請求主體**

| 欄位 | 型別 | 必填 | 說明 |
|------|------|------|------|
| kind | string | 是 | `"file"` 或 `"directory"` |
| name | string | 是 | 檔名或資料夾名稱（作為 `source_name`），必須是單一路徑段 |
| files | array | 是 | `[{"path": "...", "size": <bytes>}]`；`kind="file"` 時只能有一個項目，且 path 必須等於 `name` |

**上傳分片**：以 `Content-Type: application/octet-stream` 將位元組作為原始請求主體送出。重送同一分片會覆蓋原內容。

**使用示例**

**HTTP API**

```bash
# 1. 為包含一個 10 MiB 檔案與一個小檔案的資料夾建立工作階段
curl -X POST http://localhost:1933/api/v1/uploads \
  -H "X-API-Key: your-key" -H "Content-Type: application/json" \
  -d '{"kind": "directory", "name": "docs", "files": [{"path": "big.pdf", "size": 10485760}, {"path": "notes/a.md", "size": 120}]}'

# 2. 逐一送出分片（檔案 0 有兩個分片，檔案 1 有一個）
curl -X PUT http://localhost:1933/api/v1/uploads/9f1c2e7a/files/0/parts/1 \
  -H "X-API-Key: your-key" -H "Content-Type: application/octet-stream" \
  --data-binary @part-0-1.bin
curl -X PUT http://localhost:1933/api/v1/uploads/9f1c2e7a/files/0/parts/2 \
  -H "X-API-Key: your-key" -H "Content-Type: application/octet-stream" \
  --data-binary @part-0-2.bin
curl -X PUT http://localhost:1933/api/v1/uploads/9f1c2e7a/files/1/parts/1 \
  -H "X-API-Key: your-key" -H "Content-Type: application/octet-stream" \
  --data-binary @docs/notes/a.md

# 3. 中斷後，查詢已收到的分片，只補送缺少的部分
curl http://localhost:1933/api/v1/uploads/9f1c2e7a \
  -H "X-API-Key: your-key"

# 4. 完成工作階段，再把 temp_file_id 傳給 add_resource
curl -X POST http://localhost:1933/api/v1/uploads/9f1c2e7a/complete \
  -H "X-API-Key: your-key"

# 若要放棄，則中止工作階段
curl -X DELETE http://localhost:1933/api/v1/uploads/9f1c2e7a \
  -H "X-API-Key: your-key"
```

**響應示例**（建立）

```json
{
  "status": "ok",
  "result": {
    "upload_id": "9f1c2e7a",
    "part_size_bytes": 1048576,
    "expires_at": 1791370000.0,
    "files": [
      {"index": 0, "path": "big.pdf", "size": 10485760, "total_parts": 2},
      {"index": 1, "path": "notes/a.md", "size": 120, "total_parts": 1}
    ]
  }
}
```

**響應示例**（完成）

```json
{
  "status": "ok",
  "result": {
    "temp_file_id": "session_9f1c2e7a"
  }
}
```

## 共享資源操作

以下端點將[檔案系統 API](filesystem.md) 的複製、移動與刪除嚴格限定在 `viking://resources/` 子路徑內。共享根目錄本身、其他名稱空間以及含 `.` / `..` 的路徑均被拒絕；操作執行身份認證與檔案系統 ACL 檢查。

### 複製共享資源

`POST /api/v1/resources/cp` · 許可權：`USER / ADMIN`

在 `viking://resources/` 下複製共享檔案或目錄及其關聯向量記錄。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `from_uri` | Body | string | 是 | — | `viking://resources/` 下的源共享資源 URI |
| `to_uri` | Body | string | 是 | — | `viking://resources/` 下的目標共享資源 URI |
| `recursive` | Body | boolean | 否 | `false` | 複製目錄時須設為 `true` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/resources/cp \
  -H "Authorization: Bearer your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "from_uri": "viking://resources/guide.md",
    "to_uri": "viking://resources/guide-copy.md",
    "recursive": false
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "from": "viking://resources/guide.md",
    "to": "viking://resources/guide-copy.md",
    "recursive": false
  }
}
```

**返回欄位**：`from`、`to`（規範 URI）、`recursive`。常見錯誤：`400 INVALID_ARGUMENT`（超出 `viking://resources/` 或複製目錄未傳 `recursive=true`）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`409 CONFLICT`。

**SDK**：僅提供 HTTP 端點（通用檔案系統複製見[檔案系統 API](filesystem.md)）。

---

### 移動共享資源

`POST /api/v1/resources/mv` · 許可權：`USER / ADMIN`

在 `viking://resources/` 內移動或重新命名共享檔案或目錄。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `from_uri` | Body | string | 是 | — | `viking://resources/` 下的源共享資源 URI |
| `to_uri` | Body | string | 是 | — | `viking://resources/` 下的目標共享資源 URI |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/resources/mv \
  -H "Authorization: Bearer your-key" \
  -H "Content-Type: application/json" \
  -d '{
    "from_uri": "viking://resources/guide-copy.md",
    "to_uri": "viking://resources/guide-renamed.md"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "from": "viking://resources/guide-copy.md",
    "to": "viking://resources/guide-renamed.md"
  }
}
```

**返回欄位**：`from`、`to`（規範 URI）。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`409 CONFLICT`。

**SDK**：僅提供 HTTP 端點（通用檔案系統移動見[檔案系統 API](filesystem.md)）。

---

### 刪除共享資源

`DELETE /api/v1/resources?uri={uri}` · 許可權：`USER / ADMIN`（需 `MANAGE` ACL）

刪除 `viking://resources/` 下的子資源，移除關聯向量、重新整理父目錄摘要並同步受影響的 Watch；已有記憶及其 `resource_refs` 會保留。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | string | 是 | — | `viking://resources/` 下的共享資源 URI（禁止刪除共享根目錄本身） |
| `recursive` | Query | boolean | 否 | `false` | 是否遞迴刪除目錄 |
| `wait` | Query | boolean | 否 | `true` | 是否等待刪除任務完成；設 `false` 返回非同步 `task_id` |

**請求示例**

```bash
curl -X DELETE "http://localhost:1933/api/v1/resources?uri=viking://resources/guide-renamed.md&recursive=false&wait=true" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/guide-renamed.md",
    "estimated_deleted_count": 1,
    "semantic_status": "complete"
  }
}
```

**返回欄位**：`uri`（已刪除的規範 URI），以及可選的 `estimated_deleted_count`、`semantic_root_uri`、`semantic_status`、`queue_status`，`wait=false` 時附帶 `task_id`（通過 `GET /api/v1/tasks/{task_id}` 輪詢）。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`409 CONFLICT`。

**SDK**：僅提供 HTTP 端點（通用檔案系統刪除見[檔案系統 API](filesystem.md)）。

## 索引維護

### 重建內容索引

`POST /api/v1/content/reindex` · 許可權：`USER / ADMIN`（`api_key` 模式下 `viking://resources/...` 需 `ADMIN`；`USER` 僅可重建自身 `viking://user/<user_id>/...` 或個人目錄別名 `viking://~/...`；`ROOT` 不可訪問租戶級資料介面）

校驗並修復已有 `viking://` 內容的語義產物和/或向量索引，不匯入新檔案。請求體忽略未知欄位。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | string | 是 | — | 目標 Viking URI（先解析路徑變數）。支援 `viking://`、`viking://user`、`viking://user/<user_id>`、`viking://resources/...`、`viking://user/<user_id>/memories/...`、`viking://user/<user_id>/skills/...`（拒絕或跳過 session） |
| `mode` | Body | string | 否 | `"vectors_only"` | `"vectors_only"` 按內容指紋修復缺失/過期的 L0/L1/L2 向量，不重寫摘要；`"semantic_and_vectors"` 重新整理 `.abstract.md`/`.overview.md` 與向量 |
| `wait` | Body | boolean | 否 | `true` | 是否等待完成；設 `false` 返回非同步任務（`task_type="admin_reindex"`） |
| `force` | Body | boolean | 否 | `false` | 跳過指紋比對，強制重建範圍內全部 resource/skill 檔案與目錄層級 |
| `recursive` | Body | boolean | 否 | `true` | 是否遞迴處理下級（resource/skill 目錄設 `false` 僅重建自身 L0/L1；名稱空間重建須為 `true`） |
| `tags` | Body | string[] | 否 | `null` | 寫入成功重建記錄的檢索標籤；省略或 `[]` 配 `replace` 保留已有標籤 |
| `tag_mode` | Body | string | 否 | `"replace"` | `"replace"`、`"append"` 或 `"clear"`（`clear` 清除已有標籤並忽略 `tags`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/content/reindex \
  -H "Authorization: Bearer your-admin-key" \
  -H "Content-Type: application/json" \
  -d '{
    "uri": "viking://resources",
    "mode": "vectors_only",
    "wait": false,
    "force": true,
    "tags": ["team=search", "env=prod"],
    "tag_mode": "replace"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources",
    "mode": "vectors_only",
    "object_type": "resource",
    "status": "accepted",
    "task_id": "tsk_01j9x"
  }
}
```

**返回欄位**：`wait=false` 返回 `status: "accepted"` 與 `task_id`（`task_type="admin_reindex"`；輪詢 `GET /api/v1/tasks/{task_id}` 或用 `GET /api/v1/tasks?task_type=admin_reindex&resource_id=viking://resources` 列出）。`wait=true` 返回 `status: "completed"`、`uri`、`object_type`、`mode`、`scanned_records`、`rebuilt_records`、`deleted_records`、`unsupported_records`（無摘要且無可用兜底向量的非文本檔案）、`failed_records`、`duration_ms` 及 `warnings`。僅在儲存與向量兩端均完整讀取（最多重試 3 次）後才清理孤兒向量；Memory 重建使用原檔案 L2 並清理歷史 `#chunk_NNNN` 記錄；子樹標籤更新非事務性。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`（直接目標缺失時請對存在的父範圍重建以清理殘留）、`409 CONFLICT`（同一 URI 與歸屬者存在併發重建）。

**SDK**：Python `client.reindex(uri, mode=..., wait=..., recursive=..., force=..., options=...)` · TypeScript `client.reindex(uri, options)` · Go `client.Reindex(ctx, uri, opts)`（傳非 `nil` 的 `ReindexOptions` 時 `Wait` 採用 Go 零值 `false`；傳 `nil` 才採用 `wait=true`）。

## 資源 Watch

管理通過 `POST /api/v1/resources`（`watch_interval > 0`）建立的定時同步任務：
- **目標占用**：同帳號內同一解析目標只允許一個原生 Watch，即使已暫停也佔用（衝突返回 `409 CONFLICT`）。Connector Watch 可與任意 Watch 共享目標且不阻塞 `mkdir`/`rm`/`mv`/`cp`；執行中的原生 Watch 保持佔用保護直至當前輪次結束。
- **雙鍵定位**：所有單任務端點支援路徑 `{task_id}`（可選 `?to_uri=` 交叉校驗，不一致返回 `400`）或 `?to_uri={to_uri}`（多個可訪問 Watch 共享目標時返回 `409 CONFLICT`）。任務不存在或無權訪問均返回 `404`。
- **生命週期**：重新匯入不會更新或恢復已有 Watch；暫停（`is_active: false`）保留 `watch_interval` 且仍允許手動 `trigger`；刪除 Watch 僅移除定時計劃，保留已匯入資源。請通過 REST `/api/v1/watches` 或 `ov task watch` 管理 Watch（MCP 的 `add_resource` 傳 `watch_interval > 0` 仍可建立 Watch）。

### 列出或按 URI 查詢 Watch

`GET /api/v1/watches` · 許可權：`USER / ADMIN`

列出可見的 Watch 任務（支援按時間倒序游標分頁），或按 `to_uri` 查詢單個 Watch 任務。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `active_only` | Query | boolean | 否 | `false` | 僅返回 `is_active=true` 的任務（翻頁時須保持一致；`to_uri` 查詢同樣生效） |
| `to_uri` | Query | string | 否 | — | 按目標 URI 直接在 `result` 返回單個任務物件（與 `limit`/`cursor` 混用返回 `400`；多匹配返回 `409`） |
| `limit` | Query | integer | 否 | — | 每頁條數 `1–200`，啟用游標分頁（按 `created_at DESC, task_id DESC`） |
| `cursor` | Query | string | 否 | — | 上一頁返回的 `next_cursor`（省略 `limit` 時預設每頁 100 條；非法游標返回 `400`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/watches?active_only=true&limit=100" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "tasks": [
      {
        "task_id": "7f02e980-8df9-4f27-a570-4d8428cbed8a",
        "path": "https://example.com/guide.md",
        "source_type": "url",
        "to_uri": "viking://resources/guide.md",
        "parent_uri": "viking://resources",
        "reason": "keep documentation current",
        "instruction": "",
        "watch_interval": 30,
        "build_index": true,
        "summarize": false,
        "processing_mode": "semantic_and_vectors",
        "processor_kwargs": {},
        "created_at": "2026-07-24T10:00:00",
        "last_execution_time": null,
        "last_task_id": null,
        "last_status": null,
        "last_error": null,
        "next_execution_time": "2026-07-24T10:30:00",
        "is_active": true,
        "account_id": "default",
        "user_id": "default",
        "original_role": "user"
      }
    ],
    "total": 1,
    "has_more": false,
    "next_cursor": null
  }
}
```

**返回欄位**：未分頁返回 `{tasks, total}`；分頁附帶 `has_more` 與 `next_cursor`；傳 `to_uri` 直接返回單個任務物件。`source_type` 優先返回顯式 Connector `add_type`，否則為 `feishu`/`git`/`url`/`local`（歷史任務為 `null`）。`last_status` 取 `completed`/`failed`/`cancelled`；`last_error` 為脫敏錯誤資訊（≤ 500 字元）。常見錯誤：`400 INVALID_ARGUMENT`、`404 NOT_FOUND`、`409 CONFLICT`。

**SDK**：Python `client.list_watches(active_only=..., to_uri=...)` · TypeScript `client.listWatches(options)` · Go `client.ListWatches(ctx, opts)`

---

### 按 ID 查詢 Watch

`GET /api/v1/watches/{task_id}` · 許可權：`USER / ADMIN`

按任務 ID 獲取單個 Watch 任務詳情，可選用 `to_uri` 交叉校驗。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | — | Watch 任務 ID |
| `to_uri` | Query | string | 否 | — | 可選交叉校驗；須與該任務的 `to_uri` 一致，否則返回 `400 INVALID_ARGUMENT` |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/watches/7f02e980-8df9-4f27-a570-4d8428cbed8a" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "7f02e980-8df9-4f27-a570-4d8428cbed8a",
    "path": "https://example.com/guide.md",
    "source_type": "url",
    "to_uri": "viking://resources/guide.md",
    "watch_interval": 30,
    "is_active": true,
    "last_execution_time": "2026-07-24T10:30:05",
    "last_task_id": "tsk_01j9y",
    "last_status": "completed",
    "last_error": null,
    "next_execution_time": "2026-07-24T11:00:05"
  }
}
```

**返回欄位**：直接在 `result` 返回單個 Watch 任務物件（欄位同[列出或按 URI 查詢 Watch](#列出或按-uri-查詢-watch)）。常見錯誤：`400 INVALID_ARGUMENT`（`to_uri` 不匹配）、`404 NOT_FOUND`。

**SDK**：Python `client.get_watch(task_id, to_uri=...)` · TypeScript `client.getWatch(taskId, toUri)` · Go `client.GetWatch(ctx, taskID, toURI)`

---

### 按 ID 更新 Watch

`PATCH /api/v1/watches/{task_id}` · 許可權：`USER / ADMIN`

按 `task_id` 部分更新 Watch 配置。未傳欄位保留原值；未知欄位返回 `400 INVALID_ARGUMENT`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | — | Watch 任務 ID |
| `to_uri` | Query | string | 否 | — | 可選交叉校驗；須與該任務的 `to_uri` 一致 |
| `watch_interval` | Body | float | 否 | — | 新週期（分鐘，須 `> 0`；暫停並保留週期請用 `is_active: false`） |
| `is_active` | Body | boolean | 否 | — | 暫停（`false`）或恢復（`true`），不影響 `watch_interval` |
| `reason` | Body | string | 否 | — | 更新記錄原因 |
| `instruction` | Body | string | 否 | — | 更新語義處理指令 |
| `credential_state` | Body | object | 否 | — | 僅託管 Connector 控制面提交的憑據狀態通知（含 `account_id`、`resource_id`、`user_id`、`ov_user_id`、`ov_account_id`、`type`、`platform`、正整數 `version` 及布林 `authorized`），不可與上述欄位組合 |

**請求示例**

```bash
curl -X PATCH "http://localhost:1933/api/v1/watches/7f02e980-8df9-4f27-a570-4d8428cbed8a" \
  -H "Authorization: Bearer your-key" \
  -H "Content-Type: application/json" \
  -d '{"is_active": false}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "7f02e980-8df9-4f27-a570-4d8428cbed8a",
    "to_uri": "viking://resources/guide.md",
    "watch_interval": 30,
    "is_active": false,
    "next_execution_time": "2026-07-24T11:00:05"
  }
}
```

**返回欄位**：直接在 `result` 返回更新後的 Watch 任務物件。本輪已預佔執行期間提交的修改將在下一輪生效。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.update_watch(task_id=..., watch_interval=..., is_active=..., reason=..., instruction=...)` · TypeScript `client.updateWatch({ taskId }, changes)` · Go `client.UpdateWatch(ctx, UpdateWatchOptions{TaskID: ..., ...})`

---

### 按 URI 更新 Watch

`PATCH /api/v1/watches?to_uri={to_uri}` · 許可權：`USER / ADMIN`

按 `to_uri` 部分更新繫結的唯一可訪問 Watch。若多個可訪問 Watch 共享同一目標，返回 `409 CONFLICT`（改用[按 ID 更新 Watch](#按-id-更新-watch)）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `to_uri` | Query | string | 是 | — | Watch 目標 Viking URI |
| `watch_interval` | Body | float | 否 | — | 新週期（分鐘，須 `> 0`） |
| `is_active` | Body | boolean | 否 | — | 暫停（`false`）或恢復（`true`），不影響 `watch_interval` |
| `reason` | Body | string | 否 | — | 更新記錄原因 |
| `instruction` | Body | string | 否 | — | 更新語義處理指令 |
| `credential_state` | Body | object | 否 | — | 僅託管 Connector 控制面提交的憑據狀態通知，不可與上述欄位組合 |

**請求示例**

```bash
curl -X PATCH "http://localhost:1933/api/v1/watches?to_uri=viking://resources/guide.md" \
  -H "Authorization: Bearer your-key" \
  -H "Content-Type: application/json" \
  -d '{"watch_interval": 60, "is_active": true}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "7f02e980-8df9-4f27-a570-4d8428cbed8a",
    "to_uri": "viking://resources/guide.md",
    "watch_interval": 60,
    "is_active": true,
    "next_execution_time": "2026-07-24T11:30:05"
  }
}
```

**返回欄位**：直接在 `result` 返回更新後的 Watch 任務物件。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`409 CONFLICT`。

**SDK**：Python `client.update_watch(to_uri=..., watch_interval=..., is_active=..., reason=..., instruction=...)` · TypeScript `client.updateWatch({ toUri }, changes)` · Go `client.UpdateWatch(ctx, UpdateWatchOptions{ToURI: ..., ...})`

---

### 按 ID 刪除 Watch

`DELETE /api/v1/watches/{task_id}` · 許可權：`USER / ADMIN`

按任務 ID 刪除 Watch 定時計劃，不刪除已匯入的資源內容。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | — | Watch 任務 ID |
| `to_uri` | Query | string | 否 | — | 可選交叉校驗；須與該任務的 `to_uri` 一致 |

**請求示例**

```bash
curl -X DELETE "http://localhost:1933/api/v1/watches/7f02e980-8df9-4f27-a570-4d8428cbed8a" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "7f02e980-8df9-4f27-a570-4d8428cbed8a",
    "to_uri": "viking://resources/guide.md",
    "deleted": true
  }
}
```

**返回欄位**：`task_id`、`to_uri`、`deleted`（`true`）。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.delete_watch(task_id=...)` · TypeScript `client.deleteWatch({ taskId })` · Go `client.DeleteWatch(ctx, WatchRef{TaskID: ...})`

---

### 按 URI 刪除 Watch

`DELETE /api/v1/watches?to_uri={to_uri}` · 許可權：`USER / ADMIN`

按 `to_uri` 刪除繫結的唯一可訪問 Watch 定時計劃，不刪除已匯入內容。多個可訪問 Watch 共享目標時返回 `409 CONFLICT`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `to_uri` | Query | string | 是 | — | Watch 目標 Viking URI |

**請求示例**

```bash
curl -X DELETE "http://localhost:1933/api/v1/watches?to_uri=viking://resources/guide.md" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "7f02e980-8df9-4f27-a570-4d8428cbed8a",
    "to_uri": "viking://resources/guide.md",
    "deleted": true
  }
}
```

**返回欄位**：`task_id`、`to_uri`、`deleted`（`true`）。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`409 CONFLICT`。

**SDK**：Python `client.delete_watch(to_uri=...)` · TypeScript `client.deleteWatch({ toUri })` · Go `client.DeleteWatch(ctx, WatchRef{ToURI: ...})`

---

### 按 ID 觸發 Watch

`POST /api/v1/watches/{task_id}/trigger` · 許可權：`USER / ADMIN`

按 `task_id` 立即提交或複用一次後臺重新整理任務；Watch 處於暫停狀態時也可手動觸發。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | string | 是 | — | Watch 任務 ID |
| `to_uri` | Query | string | 否 | — | 可選交叉校驗；須與該任務的 `to_uri` 一致 |

**請求示例**

```bash
curl -X POST "http://localhost:1933/api/v1/watches/7f02e980-8df9-4f27-a570-4d8428cbed8a/trigger" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "7f02e980-8df9-4f27-a570-4d8428cbed8a",
    "to_uri": "viking://resources/guide.md",
    "scheduled": true
  }
}
```

**返回欄位**：`task_id`、`to_uri`、`scheduled`（`true` 僅表示已提交或複用後臺執行，不代表匯入完成）。請重新查詢 `GET /api/v1/watches/{task_id}` 直至 `last_execution_time` 更新，再檢視 `last_status`、`last_task_id` 與 `last_error`。常見錯誤：`400 INVALID_ARGUMENT`、`404 NOT_FOUND`。

**SDK**：Python `client.trigger_watch(task_id=...)` · TypeScript `client.triggerWatch({ taskId })` · Go `client.TriggerWatch(ctx, WatchRef{TaskID: ...})`

---

### 按 URI 觸發 Watch

`POST /api/v1/watches/trigger?to_uri={to_uri}` · 許可權：`USER / ADMIN`

按 `to_uri` 為繫結的唯一可訪問 Watch 立即提交或複用一次後臺重新整理。多個可訪問 Watch 共享目標時返回 `409 CONFLICT`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `to_uri` | Query | string | 是 | — | Watch 目標 Viking URI |

**請求示例**

```bash
curl -X POST "http://localhost:1933/api/v1/watches/trigger?to_uri=viking://resources/guide.md" \
  -H "Authorization: Bearer your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "7f02e980-8df9-4f27-a570-4d8428cbed8a",
    "to_uri": "viking://resources/guide.md",
    "scheduled": true
  }
}
```

**返回欄位**：`task_id`、`to_uri`、`scheduled`（`true` 僅表示已提交或複用後臺執行，不代表匯入完成）。請重新查詢 `GET /api/v1/watches/{task_id}` 直至 `last_execution_time` 更新，再檢視 `last_status`、`last_task_id` 與 `last_error`。常見錯誤：`400 INVALID_ARGUMENT`、`404 NOT_FOUND`、`409 CONFLICT`。

**SDK**：Python `client.trigger_watch(to_uri=...)` · TypeScript `client.triggerWatch({ toUri })` · Go `client.TriggerWatch(ctx, WatchRef{ToURI: ...})`

## 相關文件

- [內容 API](content.md) · [HTTP API 與 SDK 約定](overview.md) · [系統與任務 API](system-and-ops.md)
- [檔案系統 API](filesystem.md) · [ACL API](acl.md) · [資源資料組織指南](../../features/resources.md)
