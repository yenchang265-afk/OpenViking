---
description: OVPack 匯出、匯入、帳號備份、恢復、非同步下載以及 OpenViking Assets 解析與預檢的 HTTP 與 SDK 介面參考。
---

# OVPack 與 Assets API

使用 `.ovpack` 歸檔打包、遷移、備份和恢復 OpenViking 資料，並在資源入庫前校驗 `openviking-assets/1` Manifest。

- **非同步執行**：四個 `/api/v1/pack/*` 介面預設等待完成（`wait=true`）。傳入 `"wait": false` 立即返回 `result.task_id`，再通過 `GET /api/v1/tasks/{task_id}` 輪詢至 `completed` 並處理 `failed`/`cancelled`。非同步匯入和恢復須在 `POST /api/v1/resources/temp_upload` 上傳時指定 `upload_mode=shared`。非同步匯出/備份產物自任務完成起保留 24 小時。
- **包格式與隱藏檔案**：OVPack v3 ZIP 將使用者檔案存於 `<root>/files/`、後設資料存於 `<root>/_ovpack/`（`manifest.json`、`index_records.jsonl` 與可選 `dense.f32`）。執行態欄位（`id`、`uri`、`account_id`、`created_at`、`updated_at`、`active_count`）在匯入時重新生成。匯出與備份會保留範圍內的隱藏檔案，但以 `.` 開頭的檔案與目錄子樹跳過向量校驗、快照和恢復期索引重建（普通目錄下的 `.abstract.md` 與 `.overview.md` 仍用於 L0/L1）。
- **介面約定**：JSON 響應遵循[HTTP API 與 SDK 約定](overview.md)中的標準響應格式。操作流程見[OVPack 指南](../../features/ovpack.md)、[備份與恢復手冊](../../operate/storage/backup-and-restore.md)和[資源指南](../../features/resources.md)。

## OVPack 匯出與匯入

匯出/匯入暫不支援即時上下文遷移。節點檔案按普通檔案處理，不遷移掛載記錄；需要保留掛載關係時請使用備份/恢復。

### 匯出 OVPack

`POST /api/v1/pack/export` · 許可權：`USER / ADMIN / ROOT`（受 URI ACL 約束）

將指定 `viking://` 子樹打包為 OVPack v3 單檔案 ZIP 流或多分片歸檔包。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | `string` | 是 | — | 要匯出的 Viking URI |
| `include_vectors` | Body | `boolean` | 否 | `false` | 匯出純 dense float32 向量快照；底層為 hybrid 索引時拒絕 |
| `max_part_size` | Body | `integer` | 否 | `null` | 多分片模式單片最大位元組數（如 `268435456`）；省略為單檔案模式，上限為 `pack.max_single_file_bytes`（預設 256 MiB） |
| `wait` | Body | `boolean` | 否 | `true` | 是否等待完成；傳 `false` 轉為非同步並返回 `task_id` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/pack/export \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"uri":"viking://resources/my-project/","include_vectors":false,"wait":false}'
```

**返回示例**（`wait=false`；通過 `GET /api/v1/tasks/{task_id}` 輪詢至 `completed`）

```json
{
  "status": "ok",
  "result": {
    "task_id": "ceee086a-542a-4e03-90d7-3381d872d249",
    "status": "accepted"
  }
}
```

**返回欄位**：`wait=false` 時通過 `GET /api/v1/tasks/{task_id}` 輪詢至 `completed`（處理 `failed`/`cancelled`）；單檔案任務完成後返回 `download_path`、`filename` 與 `size`（位元組），多分片任務返回 `manifest.download_path` 及 `parts[].{part_index,filename,size,sha256,download_path}`。`wait=true` 且未傳 `max_part_size` 時直接返回 `Content-Type: application/zip` 位元組流（不使用標準響應格式）；`wait=true` 且傳 `max_part_size` 時返回包含 `task_id`、`kind: "openviking.ovpack.bundle"`、`manifest` 與 `parts[]` 的 JSON。常見錯誤：`400 INVALID_ARGUMENT`（hybrid 索引開啟 `include_vectors`、超單檔案上限或未知欄位）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.export_ovpack(uri, to, include_vectors=..., max_part_size=...)` · TypeScript `client.exportOVPack(uri, to, includeVectors, options)` · Go `client.ExportOVPack(ctx, uri, to, opts)`

### 匯入 OVPack

`POST /api/v1/pack/import` · 許可權：`USER / ADMIN / ROOT`（新路徑需 `parent` 的 `write`；覆蓋已有目錄需該目錄 `manage`；覆蓋 `viking://resources` 或 `viking://agent` 根需 `ROOT`）

匯入通過 `POST /api/v1/resources/temp_upload` 上傳的普通 `.ovpack` 包（拒絕備份包）。拒絕已廢棄的 `vectorize`/`force` 欄位，以及缺少 manifest、`format_version != 3`、`context_type` 不匹配或大小/`sha256`/`content_sha256` 校驗失敗的歸檔。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `parent` | Body | `string` | 是 | — | 目標父級 URI（頂層 `resources`/`agent` 包必須匯入到 `viking://`） |
| `temp_file_id` | Body | `string` | 條件必填 | `null` | 單檔案上傳 ID（與多分片引數互斥） |
| `manifest_temp_file_id` | Body | `string` | 條件必填 | `null` | 多分片 `manifest.json` 上傳 ID（需搭配 `part_temp_file_ids`） |
| `part_temp_file_ids` | Body | `string[]` | 條件必填 | `null` | 按 `part_index` 排序的各分片 `.ovpack` 上傳 ID 列表 |
| `on_conflict` | Body | `string` | 否 | `"fail"` | `fail`（返回 `409 CONFLICT`）、`overwrite`（替換目標根）或 `skip`（目標根級跳過） |
| `vector_mode` | Body | `string` | 否 | `"auto"` | `auto`（相容則恢復 dense 快照，否則重算）、`recompute` 或 `require` |
| `wait` | Body | `boolean` | 否 | `true` | 傳 `false` 非同步執行（上傳須指定 `upload_mode=shared`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/pack/import \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"temp_file_id":"tmp_123","parent":"viking://resources/imported/","on_conflict":"fail","vector_mode":"auto","wait":false}'
```

**返回示例**（`wait=false`；任務完成或 `wait=true` 時返回 `{"uri": "viking://resources/imported/my-project/"}`）

```json
{
  "status": "ok",
  "result": {
    "task_id": "a7b8c9d0-1234-4567-89ab-cdef01234567",
    "status": "accepted"
  }
}
```

**返回欄位**：通過 `GET /api/v1/tasks/{task_id}` 輪詢至 `completed`（處理 `failed`/`cancelled`）獲取 `result.uri`（`wait=true` 時直接返回 `{"uri": "..."}`）。dense 向量相容性比對 provider、model、輸入模式、query/document 引數與維度；Session 檔案（`viking://user/{user_id}/sessions/...`）不觸發向量化；`.abstract.md`/`.overview.md` 作為伴隨語義檔案恢復，`.relations.json` 被排除。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`409 CONFLICT`（`on_conflict="fail"` 衝突時返回 `error.details.resource`）。

**SDK**：Python `client.import_ovpack(file_path, parent, on_conflict=..., vector_mode=...)` · TypeScript `client.importOVPack(source, parent, options)` · Go `client.ImportOVPack(ctx, filePath, parent, opts)`

## 帳號備份與恢復

### 全量備份與恢復（僅 ROOT）

全量備份與恢復面向**全部已註冊帳號**（含身份與使用者組、帳號配置、內容、ACL、凍結檔案策略、MCP 文件與 Live Context 掛載繫結；不含部署配置、API Key、Watch 控制檔案與派生關係——恢復保留目標已有 API Key、目標獨有身份及其私有 MCP 登錄檔，替換已儲存帳號的內容、設定與 MCP 文件）。帳號身份資料寫入 `full-dump.json`（v3，緊湊 JSON，預設上限 256 MiB，由 `pack.full_dump_manifest_max_bytes` 控制）。MCP 文件與掛載記錄分別寫入每個帳號資料包的 `_ovpack/mcps.json` 和 `_ovpack/live_context_nodes.jsonl`，與普通備份共用格式。舊版全量備份須重新生成。

全量介面僅允許 `ROOT` 呼叫，固定非同步執行並返回 HTTP `202`（`{"status":"ok","result":{"task_id":"...","status":"accepted"}}`）：

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/v1/admin/full-backup` | JSON `{"max_part_size": 268435456}`（僅接受可選 `max_part_size`，固定非同步含向量；傳 `wait`/`include_vectors` 返回 `400`） |
| GET | `/api/v1/tasks/{task_id}` | 查詢進度；備份完成返回 `result.download_path`，恢復完成返回 `result.restored=true` |
| GET | `/api/v1/pack/download/{task_id}` | 複用下載介面：分片與全量備份返回 `result.files[]`（`path`、`size`、`sha256`、`download_path`）；`/manifest` 下 `full-dump.json`，`/parts/{part_index}` 按 1 起序號下各檔案 |
| POST | `/api/v1/admin/full-restore/upload` | Multipart `file`，固定使用 ROOT 管理暫存區 `viking://upload/.full-restore/`（拒絕 `upload_mode=local`，普通使用者 temp 上傳不可用於全量恢復），返回 `result.temp_file_id`（`full_restore_...`）。恢復任務成功後刪除暫存檔案，失敗時保留以便重試 |
| POST | `/api/v1/admin/full-restore` | JSON `{"wait": false, "manifest_temp_file_id": "full_restore_...", "part_temp_file_ids": ["full_restore_..."]}`（按檔案相對路徑 ASCII 升序排列；拒絕 `wait=true`、`on_conflict`、`vector_mode`） |

- **限制與停寫**：全量備份預設不限總大小與檔案數（可選正數上限 `pack.full_dump_max_bytes` / `pack.full_dump_max_files`），單檔案上限仍為 512 MiB（`temp_upload.shared_max_size_bytes`）。全量恢復目前僅支援啟用獨佔工作區程序鎖的本地 VikingFS 部署。提交備份或恢復前及整個排隊執行期間須全程停寫（寫入階段失敗可能標記 `target_may_be_partial: true`，無自動回滾或重放，確認原任務終止後用同一歸檔重試）。
- **`trusted` 模式 ROOT 查詢**：僅攜帶 Root API Key（省略帳號/使用者/角色頭）即可完成上傳、全量備份/恢復、任務查詢與下載；恢復上傳與提交須保持同一 owner。
- **CLI（全量操作使用 HTTP API 或 CLI；語言 SDK 提供帳號級備份/恢復）**：

```bash
ov backup --full --sudo --max-part-size 256MB
ov task status <backup-task-id> --sudo
ov restore ./full-dump.ovpack --full --sudo        # 或傳入目錄 ./backup-directory
ov task status <restore-task-id> --sudo
```

### 備份帳號

`POST /api/v1/pack/backup` · 許可權：`ADMIN / ROOT`

將當前帳號匯出為僅用於恢復的 `.ovpack` 備份包，包含 `viking://resources`、所有 `viking://user/{user_id}`（含 `sessions` 及可能儲存外部服務憑據的 privacy 配置目錄）和 `viking://agent`，不含 `temp`、`queue`、使用者帳號及 OpenViking API Key。單帳號備份僅允許 `ROOT` 或 `ADMIN` 對只有一個管理員使用者的帳號呼叫，多使用者帳號會被拒絕（全帳號備份請由 `ROOT` 呼叫 `POST /api/v1/admin/full-backup`）。公開單帳號備份包含 MCP 登錄檔（`_ovpack/mcps.json`）與全部 Live Context 掛載記錄（`_ovpack/live_context_nodes.jsonl`），包括孤立記錄；不採集路徑 ACL，也不開放 ACL 或掛載引數。ZIP 包不加密且逐檔案讀取線上資料，備份期間須暫停所有寫入，包括 MCP 註冊、掛載與 Privacy 修改。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `include_vectors` | Body | `boolean` | 否 | `false` | 匯出純 dense float32 向量快照；hybrid 索引拒絕匯出向量 |
| `max_part_size` | Body | `integer` | 否 | `null` | 多分片模式單片最大位元組數；省略為單檔案模式 |
| `wait` | Body | `boolean` | 否 | `true` | 是否等待完成；傳 `false` 轉為非同步並返回 `task_id` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/pack/backup \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-admin-key" \
  -d '{"include_vectors":false,"wait":false}'
```

**返回示例**（`wait=false`；通過 `GET /api/v1/tasks/{task_id}` 輪詢至 `completed`）

```json
{
  "status": "ok",
  "result": {
    "task_id": "ceee086a-542a-4e03-90d7-3381d872d249",
    "status": "accepted"
  }
}
```

**返回欄位**：非同步、同步與分片響應契約與[匯出 OVPack](#匯出-ovpack)一致。`wait=true` 且未傳 `max_part_size` 時返回 `Content-Type: application/zip` 位元組流與 `Content-Disposition: attachment; filename="openviking-backup.ovpack"`。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`。

**SDK**：Python `client.backup_ovpack(to, include_vectors=..., max_part_size=...)` · TypeScript `client.backupOVPack(to, includeVectors, options)` · Go `client.BackupOVPack(ctx, to, opts)`

### 恢復備份

`POST /api/v1/pack/restore` · 許可權：`ADMIN / ROOT`

將 `POST /api/v1/pack/backup` 生成的備份包恢復到當前帳號對應作用域根目錄。僅允許 `ROOT` 或 `ADMIN` 對只有一個管理員使用者的帳號呼叫，多使用者帳號會被拒絕。公開的資料恢復沿用目標 ACL，並從歸檔恢復 MCP 登錄檔與 Live Context 掛載記錄，不開放 ACL 或掛載恢復引數。使用 `on_conflict=overwrite` 時，替換完整登錄檔集合及恢復作用域內的掛載記錄，保留原始掛載欄位與 Privacy 引用，不連線遠端 MCP；空快照清除目標對應後設資料。未宣告 `backup_files` 的舊普通備份只恢復檔案，保留目標登錄檔與掛載記錄。資料恢復不建立使用者帳號、不恢復 API Key，遷移至新環境後需按相同 `user_id` 建立帳號並簽發新 API Key。新版服務端相容僅含 `resources` 和 `user` 的 v3 備份；含 `agent` 的備份需支援該作用域的服務端。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `temp_file_id` | Body | `string` | 條件必填 | `null` | 單檔案上傳 ID（與多分片引數互斥） |
| `manifest_temp_file_id` | Body | `string` | 條件必填 | `null` | 多分片 `manifest.json` 上傳 ID（需搭配 `part_temp_file_ids`） |
| `part_temp_file_ids` | Body | `string[]` | 條件必填 | `null` | 按 `part_index` 排序的各分片 `.ovpack` 上傳 ID 列表 |
| `on_conflict` | Body | `string` | 否 | `"fail"` | `fail`（返回 `409 CONFLICT`）、`overwrite`（替換宣告作用域）或 `skip`（作用域根目錄級跳過） |
| `vector_mode` | Body | `string` | 否 | `"auto"` | `auto`、`recompute` 或 `require` |
| `wait` | Body | `boolean` | 否 | `true` | 傳 `false` 非同步執行（上傳須指定 `upload_mode=shared`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/pack/restore \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-admin-key" \
  -d '{"temp_file_id":"tmp_123","on_conflict":"overwrite","vector_mode":"auto","wait":false}'
```

**返回示例**（`wait=false`；任務完成或 `wait=true` 時返回 `{"uri": "viking://"}`）

```json
{
  "status": "ok",
  "result": {
    "task_id": "7f3c1e2a-9b4d-4c81-a2f0-112233445566",
    "status": "accepted"
  }
}
```

**返回欄位**：通過 `GET /api/v1/tasks/{task_id}` 輪詢至 `completed`（處理 `failed`/`cancelled`）獲取 `result.uri`（`"viking://"`）。`on_conflict="overwrite"` 會替換備份宣告的作用域（缺失路徑建立、同名路徑覆蓋、宣告作用域內目標獨有舊路徑刪除，未宣告作用域與排除的執行態/控制檔案保留），**不自動備份或回滾舊資料**——覆蓋恢復前請先備份目標，中斷後使用同一備份包重新發起 `overwrite` 恢復即可。非同步任務在包括索引在內的終態成功前可能持續報告 `target_may_be_partial: true`。`on_conflict="skip"` 在完整校驗 manifest、內容 checksum 和向量後設資料後才執行作用域根級跳過（損壞的備份包始終失敗）。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`409 CONFLICT`、`412 FAILED_PRECONDITION`。

**SDK**：Python `client.restore_ovpack(file_path, on_conflict=..., vector_mode=...)` · TypeScript `client.restoreOVPack(source, options)` · Go `client.RestoreOVPack(ctx, filePath, opts)`

## 非同步歸檔下載

### 下載單檔案歸檔

`GET /api/v1/pack/download/{task_id}` · 許可權：`USER / ADMIN / ROOT`（須與提交任務同身份；備份產物須 `ADMIN / ROOT`）

流式下載已完成的單檔案非同步匯出或備份任務生成的 `.ovpack` ZIP 歸檔（自完成起保留 24 小時）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | `string` | 是 | — | 已完成的單檔案匯出或備份任務 ID |

**請求示例**

```bash
curl -f http://localhost:1933/api/v1/pack/download/ceee086a-542a-4e03-90d7-3381d872d249 \
  -H "X-API-Key: your-key" \
  --output archive.ovpack
```

**返回示例**

```http
HTTP/1.1 200 OK
Content-Type: application/zip
Content-Disposition: attachment; filename*=UTF-8''my-project.ovpack
Content-Length: 1048576

<ovpack binary stream>
```

**返回欄位**：原始 `application/zip` 二進位制流（不使用標準響應格式）。常見錯誤：`400 INVALID_ARGUMENT`（多分片任務請改用 manifest/分片端點）、`403 PERMISSION_DENIED`（下載備份無 `ADMIN`/`ROOT` 許可權）、`404 NOT_FOUND`（任務不存在、屬於其他身份或已過期）、`412 FAILED_PRECONDITION`（任務尚未完成）。

**SDK**：由各語言 SDK 的匯出與備份方法自動呼叫。

### 下載分片任務 Manifest

`GET /api/v1/pack/download/{task_id}/manifest` · 許可權：`USER / ADMIN / ROOT`（須與提交任務同身份；備份產物須 `ADMIN / ROOT`）

下載已完成的多分片（`max_part_size`）匯出或備份任務的 `manifest.json` 描述檔案。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | `string` | 是 | — | 已完成的多分片匯出或備份任務 ID |

**請求示例**

```bash
curl -f http://localhost:1933/api/v1/pack/download/ceee086a-542a-4e03-90d7-3381d872d249/manifest \
  -H "X-API-Key: your-key"
```

**返回示例**（原始 `manifest.json`，不使用標準響應格式）

```json
{
  "kind": "openviking.ovpack.bundle",
  "format_version": 3,
  "bundle_id": "b1c2d3e4f5a6",
  "root": {
    "name": "my-project"
  },
  "max_part_size": 268435456,
  "total_parts": 2,
  "total_files": 120,
  "total_bytes": 419430400,
  "total_dense_count": 0,
  "parts": [
    {
      "part_index": 1,
      "filename": "part-0001.ovpack",
      "size": 268400000,
      "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "content_sha256": "fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210",
      "file_count": 70,
      "has_dense": false
    }
  ]
}
```

**返回欄位**：原始 `application/json` 附帶 `Content-Disposition` 附件頭；`parts[]` 按從 1 開始的順序給出各分片及 `sha256`/`content_sha256` 校驗值。常見錯誤：`403 PERMISSION_DENIED`、`404 NOT_FOUND`（非分片任務、任務不存在、屬於其他身份或已過期）、`412 FAILED_PRECONDITION`。

**SDK**：由各語言 SDK 的多分片匯出與備份方法自動呼叫。

### 下載分片歸檔

`GET /api/v1/pack/download/{task_id}/parts/{part_index}` · 許可權：`USER / ADMIN / ROOT`（須與提交任務同身份；備份產物須 `ADMIN / ROOT`）

流式下載已完成的多分片匯出或備份任務的單個 `.ovpack` 分片；下載後應按 manifest 中的 `parts[].sha256` 校驗完整性。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_id` | Path | `string` | 是 | — | 已完成的多分片匯出或備份任務 ID |
| `part_index` | Path | `integer` | 是 | — | 從 1 開始的分片序號（對應 `parts[].part_index`） |

**請求示例**

```bash
curl -f http://localhost:1933/api/v1/pack/download/ceee086a-542a-4e03-90d7-3381d872d249/parts/1 \
  -H "X-API-Key: your-key" \
  --output part-0001.ovpack
```

**返回示例**

```http
HTTP/1.1 200 OK
Content-Type: application/zip
Content-Disposition: attachment; filename*=UTF-8''part-0001.ovpack
Content-Length: 268400000

<ovpack part binary stream>
```

**返回欄位**：所請求分片的原始 `application/zip` 二進位制流。常見錯誤：`403 PERMISSION_DENIED`、`404 NOT_FOUND`（`part_index` 不存在、任務缺失、屬於其他身份或已過期）、`412 FAILED_PRECONDITION`。

**SDK**：由各語言 SDK 的多分片匯出與備份方法自動呼叫。

## OpenViking Assets

供自定義客戶端在資源入庫前校驗 `openviking-assets/1` Manifest 的只讀介面；兩個端點均不會克隆倉庫、建立資源或啟動同步任務。

### 解析資產 Manifest

`POST /api/v1/openviking-assets/resolve` · 許可權：`USER / ADMIN / ROOT`

解析並校驗自包含 Manifest（內聯 `catalog`）或搭配 `catalog_yaml` 的 Manifest，返回標準化資產計劃。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `manifest_yaml` | Body | `string` | 是 | — | Manifest 完整 YAML（`1`–`4,000,000` 字元） |
| `catalog_yaml` | Body | `string` | 否 | `null` | Catalog 完整 YAML（`1`–`4,000,000` 字元）；按名選擇資產時必填，內聯 `catalog` 時禁止傳入 |
| `manifest_label` | Body | `string` | 否 | `"manifest.yaml"` | 錯誤資訊中使用的 Manifest 標籤（`1`–`1,024` 字元） |
| `catalog_label` | Body | `string` | 否 | `"catalog.yaml"` | 錯誤資訊中使用的 Catalog 標籤（`1`–`1,024` 字元） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/openviking-assets/resolve \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"manifest_yaml":"protocol: openviking-assets/1\ncatalog:\n  - name: openviking\n    connector: git\n    watch_interval: 1440\n    params:\n      repo_url: https://github.com/volcengine/OpenViking\n      branch: main\n"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "protocol": "openviking-assets/1",
    "manifest": "manifest.yaml",
    "catalog": "manifest.yaml",
    "assets": [
      {
        "name": "openviking",
        "connector": "git",
        "repo_url": "https://github.com/volcengine/OpenViking",
        "branch": "main",
        "auth_ref": null,
        "watch_interval": 1440.0,
        "locator": "github.com/volcengine/OpenViking",
        "git_ref": "main",
        "asset_id": "a1b2c3d4e5f6"
      }
    ]
  }
}
```

**返回欄位**：`asset_id` 為由連接器、規範化 `locator` 與 `git_ref` 派生的 12 位穩定標識；`watch_interval` 單位為分鐘；自包含 Manifest 的 `catalog` 回顯 `manifest_label`。常見錯誤：`400 INVALID_ARGUMENT`（欄位校驗詳情見 `error.details.validation_errors`），涵蓋 YAML 語法錯誤、未知欄位、`protocol` 非法、非空 `include`、`catalog`/`catalog_yaml` 衝突或缺失、引用不存在資產、連接器/URL/ref 非法或資產身份重複。

**SDK**：Python `client.resolve_openviking_assets(manifest_yaml, options=...)` · TypeScript `client.resolveOpenVikingAssets(manifestYaml, options)` · Go `client.ResolveOpenVikingAssets(ctx, manifestYAML, opts)`

### 預檢 Git 倉庫許可權

`POST /api/v1/openviking-assets/preflight` · 許可權：`USER / ADMIN / ROOT`

在服務端執行只讀 `git ls-remote` 校驗倉庫與 ref 可讀性。傳入 `commit` 時僅驗證遠端 `HEAD` 可讀，精確 SHA 在入庫 fetch/checkout 階段校驗。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `name` | Body | `string` | 是 | — | 資產名稱（`1`–`256` 字元） |
| `connector` | Body | `string` | 是 | — | 連接器型別，當前必須為 `"git"` |
| `repo_url` | Body | `string` | 是 | — | Git clone URL（`1`–`8,192` 字元） |
| `branch` | Body | `string` | 否 | `null` | 要驗證的 branch 或 tag（`1`–`1,024` 字元）；省略時驗證遠端 `HEAD` |
| `commit` | Body | `string` | 否 | `null` | 40 位十六進位制 commit SHA，與 `branch` 互斥 |
| `auth_config.username` | Body | `string` | 否 | `"oauth2"` | HTTP Basic 使用者名稱（`1`–`256` 字元） |
| `auth_config.token` | Body | `string` | 否 | `null` | 一次性 Git token，通過子程序環境傳遞，不持久化且不回退到服務端憑據助手 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/openviking-assets/preflight \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"name":"private-repo","connector":"git","repo_url":"https://github.com/example/private-repo","branch":"main","auth_config":{"username":"oauth2","token":"ghp_example"}}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "private-repo",
    "connector": "git",
    "locator": "github.com/example/private-repo",
    "git_ref": "main",
    "accessible": true
  }
}
```

**返回欄位**：`locator`（規範化倉庫定位符）、`git_ref`（校驗的 ref）、`accessible`（可讀時為 `true`）。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`（倉庫不存在、憑據無效或無讀取許可權）、`404 NOT_FOUND`（倉庫可讀但 branch/tag 不存在）、`503 UNAVAILABLE`（DNS、網路或 Git 命令不可用）、`504 DEADLINE_EXCEEDED`（超過 15 秒）。

**SDK**：Python `client.preflight_openviking_asset(name, repo_url, options=...)` · TypeScript `client.preflightOpenVikingAsset(name, repoUrl, options)` · Go `client.PreflightOpenVikingAsset(ctx, name, repoURL, opts)`

## 相關文件

- [OVPack 指南](../../features/ovpack.md)
- [備份與恢復手冊](../../operate/storage/backup-and-restore.md)
- [資源與 OpenViking Assets 指南](../../features/resources.md)
- [資源與內容 API](content.md)
- [後臺任務 API](system-and-ops.md)
- [HTTP API 與 SDK 約定](overview.md)
