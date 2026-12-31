---
description: 瀏覽、檢視、打標、建立、複製、移動、刪除 viking:// 虛擬檔案系統條目以及通過 WebDAV 訪問資源的 HTTP 與 SDK 介面參考。
---

# 檔案系統與 WebDAV API

提供 `viking://` 虛擬檔案系統的類 Unix 操作及面向 `viking://resources` 的精簡 WebDAV 適配層。讀取或寫入檔案正文見[資源與內容 API](content.md)。

- **有效許可權 `access`**：`ls`、`tree` 和 `stat` 在 `original` 與 `agent` 輸出中均返回 `access`（`denied`、`container`、`read`、`write`、`manage`），`simple=true` 不返回。在共享 `viking://resources` 中，無權讀取的直接子項以 `{"name", "isDir", "uri", "access": "denied"}` 佔位返回，直接 `stat`/`read` 返回 `403`；`container` 僅允許展開目錄以到達獲授權後代。底層 `mode` 不代表呼叫方許可權。
- **名稱空間規則**：`viking://system` 對所有角色可讀，對帳號角色（含 `ADMIN`）只讀，由服務端 `ROOT` 管理（管理員可在 `viking://system/memory/memory_templates/custom/` 或通過[管理 API](admin.md) 釋出自定義記憶模板）。託管 MCP 工具目錄（`viking://agent/tools` 與個人目錄下 `tools`）及通用 Skill 路徑禁止直接執行檔案系統變更。在大小寫不敏感的 `localfs` 上，僅大小寫不同的路徑別名可能命中同一底層條目。
- **介面約定**：JSON 響應遵循[HTTP API 與 SDK 約定](overview.md)中的標準響應格式。

## 目錄瀏覽

### 列出目錄或條目

`GET /api/v1/fs/ls?uri={uri}` · 許可權：`USER / ADMIN / ROOT`（需 `uri` 的 `read` 許可權）

列出目錄的直接子項（不含目錄自身），或在 `uri` 為檔案時將該檔案作為單條記錄返回（`has_more=false`、摘要/概覽為空、無 `count`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | `string` | 是 | — | 檔案或目錄的 `viking://` URI |
| `simple` | Query | `boolean` | 否 | `false` | 僅返回 URI/相對路徑字串列表（省略 `access` 與後設資料） |
| `recursive` | Query | `boolean` | 否 | `false` | 遞迴列出子目錄（附帶 `rel_path`） |
| `output` | Query | `string` | 否 | HTTP：`"agent"`；SDK：`"original"` | 輸出格式：`agent` 或 `original`（`agent` 預設包含 `abstract`） |
| `abs_limit` | Query | `integer` | 否 | `256` | 返回摘要的最大長度 |
| `overview_limit` | Query | `integer` | 否 | `4000` | 返回概覽的最大長度（`>= 1`） |
| `show_all_hidden` | Query | `boolean` | 否 | `false` | 包含以 `.` 開頭的隱藏檔案（儲存內部檔案仍隱藏） |
| `node_limit` | Query | `integer` | 否 | `1000` | 每頁最大返回條數 |
| `limit` | Query | `integer` | 否 | `null` | `node_limit` 別名（`>= 1`，傳入時覆蓋 `node_limit`） |
| `offset` | Query | `integer` | 否 | `0` | 跳過的可見條目數（`>= 0`） |
| `sort_by` | Query | `string` | 否 | `null` | 分頁前分別按 `name` 或 `mtime` 排序目錄組與檔案組（目錄優先） |
| `sort_order` | Query | `string` | 否 | `"asc"` | 排序方向：`asc` 或 `desc` |
| `extra_fields` | Query | `string[]` | 否 | `null` | 重複傳入以按需附加 `locked`、`id`、`count`、`abstract`、`overview`、`tags`、`metadata` |
| `tags` | Query | `string[]` | 否 | `null` | 分頁前按重複 `k=v` 標籤 AND 過濾（響應同時包含 `tags`） |

**請求示例**

```bash
curl -G "http://localhost:1933/api/v1/fs/ls" \
  --data-urlencode "uri=viking://resources/" \
  --data-urlencode "output=original" \
  --data-urlencode "limit=100" \
  --data-urlencode "extra_fields=tags" \
  --data-urlencode "extra_fields=metadata" \
  -H "X-API-Key: your-key"
```

**返回示例**（`output=original`）

```json
{
  "status": "ok",
  "result": [
    {
      "name": "docs",
      "size": 4096,
      "mode": 16877,
      "modTime": "2024-01-01T00:00:00Z",
      "isDir": true,
      "uri": "viking://resources/docs/",
      "access": "read",
      "tags": ["team=search"],
      "metadata": {
        "__file_info": {"size": 128, "created_by": "u_alice", "updated_by": "u_alice"}
      }
    }
  ],
  "has_more": true
}
```

**返回欄位**：`result[]` 條目包含 `name`、`size`、`mode`、`modTime`、`isDir`、`uri`、`access`，按引數可選附帶 `rel_path`（`recursive=true`）、`expires_at`（設定 TTL 時）及 `extra_fields` 請求的 `isLocked`/`id`/`count`/`abstract`/`overview`/`tags`/`metadata`。頂層 `has_more` 表示是否受 `limit`/`node_limit` 截斷。常見錯誤：`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.ls(uri, simple=..., recursive=..., output=..., offset=..., limit=..., extra_fields=...)` / `client.ls_page(uri, offset=..., limit=..., extra_fields=...)` · TypeScript `client.list(uri, options)` / `client.listPage(uri, options)` · Go `client.List(ctx, uri, opts)` / `client.ListPage(ctx, uri, opts)`

### 獲取目錄樹

`GET /api/v1/fs/tree?uri={uri}` · 許可權：`USER / ADMIN / ROOT`（需 `uri` 的 `read` 許可權）

以扁平陣列返回目錄後代節點並附帶 `rel_path`；`uri` 為檔案時返回單條記錄（`directories_only=true` 時返回空陣列）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | `string` | 是 | — | 檔案或目錄的 `viking://` URI |
| `directories_only` | Query | `boolean` | 否 | `false` | 僅返回目錄節點（分頁前過濾） |
| `level_limit` | Query | `integer` | 否 | `3` | 最大目錄遍歷深度 |
| `output` | Query | `string` | 否 | HTTP：`"agent"`；SDK：`"original"` | 輸出格式：`agent` 或 `original`（`agent` 預設包含 `abstract`） |
| `abs_limit` | Query | `integer` | 否 | HTTP：`256`；SDK：`128` | 返回摘要的最大長度 |
| `overview_limit` | Query | `integer` | 否 | `4000` | 返回概覽的最大長度（`>= 1`） |
| `show_all_hidden` | Query | `boolean` | 否 | `false` | 包含以 `.` 開頭的隱藏檔案（儲存內部檔案仍隱藏） |
| `node_limit` | Query | `integer` | 否 | `1000` | 每頁最大返回條數 |
| `limit` | Query | `integer` | 否 | `null` | `node_limit` 別名（`>= 1`，傳入時覆蓋 `node_limit`） |
| `offset` | Query | `integer` | 否 | `0` | 跳過的可見條目數（`>= 0`） |
| `extra_fields` | Query | `string[]` | 否 | `null` | 重複傳入以按需附加 `locked`、`id`、`count`、`abstract`、`overview`、`tags`、`metadata` |
| `tags` | Query | `string[]` | 否 | `null` | 分頁前按重複 `k=v` 標籤 AND 過濾 |

**請求示例**

```bash
curl -G "http://localhost:1933/api/v1/fs/tree" \
  --data-urlencode "uri=viking://resources/" \
  --data-urlencode "output=original" \
  --data-urlencode "level_limit=3" \
  --data-urlencode "directories_only=true" \
  -H "X-API-Key: your-key"
```

**返回示例**（`output=original`）

```json
{
  "status": "ok",
  "result": [
    {
      "name": "docs",
      "size": 4096,
      "mode": 16877,
      "modTime": "2024-01-01T00:00:00Z",
      "isDir": true,
      "rel_path": "docs/",
      "uri": "viking://resources/docs/",
      "access": "read"
    }
  ],
  "has_more": false
}
```

**返回欄位**：條目結構與[列出目錄或條目](#列出目錄或條目)一致，另含相對 `uri` 的 `rel_path`（單檔案時為檔名）及頂層 `has_more`。常見錯誤：`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.tree(uri, output=..., level_limit=..., directories_only=...)` / `client.tree_page(uri, offset=..., limit=...)` · TypeScript `client.tree(uri, options)` / `client.treePage(uri, options)` · Go `client.Tree(ctx, uri, opts)` / `client.TreePage(ctx, uri, opts)`

## 狀態檢視與標籤

### 檢視後設資料狀態

`GET /api/v1/fs/stat?uri={uri}` · 許可權：`USER / ADMIN / ROOT`（需 `uri` 的 `read` 許可權）

獲取檔案或目錄後設資料、提示性鎖狀態、有效許可權 `access`，以及檔案的向量 `id` 或目錄的已索引 `count`。支援傳入 `viking://` URI 或 32 位小寫十六進位制向量記錄 `id`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | `string` | 是 | — | `viking://` URI 或 32 位十六進位制向量記錄 `id` |

**請求示例**

```bash
curl -G "http://localhost:1933/api/v1/fs/stat" \
  --data-urlencode "uri=viking://resources/docs/api.md" \
  -H "X-API-Key: your-key"
```

**返回示例**（檔案條目；目錄不含 `id` 並包含 `count`）

```json
{
  "status": "ok",
  "result": {
    "name": "api.md",
    "size": 1024,
    "mode": 33188,
    "modTime": "2024-01-01T00:00:00Z",
    "isDir": false,
    "isLocked": false,
    "access": "write",
    "id": "a1b2c3d4e5f678901234567890abcdef",
    "uri": "viking://resources/docs/api.md"
  }
}
```

**返回欄位**：`isLocked` 為提示性鎖狀態（自身持 Exact 鎖或任一祖先持 TreeLock；寫入仍須處理 `ResourceBusyError`）。`id`（僅檔案）為確定性 L2 向量主鍵 `md5(f"{account_id}:{uri}")`，未索引或已刪除時按 `id` 查詢返回 `404 NOT_FOUND`。`count`（僅目錄）為子樹下呼叫方可見的 `level=2` 向量記錄數（受非同步索引影響，非物理條目數；破壞性變更：不再統計全部層級）。常見錯誤：`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.stat(uri)` · TypeScript `client.stat(uri)` · Go `client.Stat(ctx, uri)`

### 獲取擴充套件屬性

`GET /api/v1/fs/attrs?uri={uri}` · 許可權：`USER / ADMIN / ROOT`（需 `uri` 的 `read` 許可權）

獲取檔案或目錄的邏輯擴充套件屬性，包括顯式檢索標籤 `tags`，以及記憶檔案的 `memory` 後設資料（不含正文）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | `string` | 是 | — | 檔案或目錄的 `viking://` URI |

**請求示例**

```bash
curl -G "http://localhost:1933/api/v1/fs/attrs" \
  --data-urlencode "uri=viking://resources/docs/api.md" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/docs/api.md",
    "context_type": "resource",
    "attrs": {
      "tags": ["team=search", "env=prod"],
      "metadata": {
        "__file_info": {"size": 1024, "created_by": "u_alice", "updated_by": "u_alice"},
        "doc_id": "biz-1"
      }
    }
  }
}
```

**返回欄位**：`uri`（規範 URI）、`context_type`（`resource`、`memory`、`skill` 等）、`attrs.tags`（顯式 `k=v` 檢索標籤）、`attrs.metadata`（向量索引結構化後設資料，包含內部 `__*` 鍵與外部鍵）以及 `attrs.memory`（僅記憶檔案：去除正文後的 `MEMORY_FIELDS` 後設資料）。常見錯誤：`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.attrs(uri)` · TypeScript `client.attrs(uri)` · Go `client.Attrs(ctx, uri)`

### 設定檢索標籤（相容別名）

`POST /api/v1/fs/attrs/set_tags` · 許可權：`USER / ADMIN / ROOT`（需 `uri` 的 `write` 許可權）

`POST /api/v1/content/set_tags` 的相容別名，為單個檔案或目錄更新顯式 `k=v` 檢索標籤。批次更新 1–50 個 URI 見[資源與內容 API](content.md)。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | `string` | 是 | — | 目標檔案或目錄的 `viking://` URI |
| `tags` | Body | `string[]` | 否 | `null` | `k=v` 標籤（`append` 模式還支援有序有限小數 `k+=number`/`k-=number`；`mode="clear"` 時忽略） |
| `mode` | Body | `string` | 否 | `"replace"` | `replace`、`append` 或 `clear` |
| `recursive` | Body | `boolean` | 否 | `false` | 遞迴應用到目錄下的所有後代條目 |
| `telemetry` | Body | `boolean \| object` | 否 | `false` | 是否在響應中包含操作遙測資料 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/fs/attrs/set_tags \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"uri":"viking://resources/docs","tags":["team=search"],"mode":"append","recursive":true}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/docs",
    "updated_uris": ["viking://resources/docs/api.md"],
    "root_uri": "viking://resources/docs",
    "context_type": "resource",
    "tags": ["team=search"],
    "mode": "append",
    "success_count": 1,
    "skipped_count": 0,
    "failed_count": 0,
    "tags_updated": true
  }
}
```

**返回欄位**：`updated_uris` 列出已更新的語義記錄 URI；目標尚無語義記錄時 `tags_updated` 為 `false`；`success_count`/`skipped_count`/`failed_count` 彙總處理結果。常見錯誤：`400 INVALID_ARGUMENT`（不支援的 `mode`、不支援打標的名稱空間或未知欄位）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.set_tags(uri, tags=..., mode=..., recursive=..., options=...)` · TypeScript `client.setTags(uri, tags, options)` · Go `client.SetTags(ctx, uri, tags, opts)`

### 更新外部後設資料

`PATCH /api/v1/fs/attrs/metadata` · 許可權：`USER / ADMIN / ROOT`（需 `uri` 的 `write` 許可權；批次模式按 URI 逐個校驗）

更新單條 URI 或 1–50 條 URI 的非索引外部後設資料。後設資料儲存於向量索引的 `metadata` JSON 列，不參與嵌入與檢索過濾；需要可過濾屬性時請使用檢索標籤。頂層 `__*` 鍵為內部只讀保留欄位，傳入會被拒絕。單條 URI 直接返回條目結果；批次請求返回 `items` 與逐 URI 的 `failed` 條目，單個目標失敗不影響其餘目標。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | `string \| string[]` | 是 | — | 目標 `viking://` URI，或 1–50 條 URI 的批次列表 |
| `metadata` | Body | `object` | 否 | `null` | 外部後設資料（序列化後最大 32KB；不參與過濾；頂層 `__*` 鍵為保留欄位）。`merge` 模式下值為 `null` 表示刪除該鍵（RFC 7396 JSON Merge Patch） |
| `mode` | Body | `string` | 否 | `"merge"` | `merge`、`replace`（替換全部外部鍵，保留內部鍵）或 `clear`（清空全部外部後設資料，保留內部鍵） |
| `recursive` | Body | `boolean` | 否 | `false` | 遞迴應用到目錄下的所有後代條目 |
| `telemetry` | Body | `boolean \| object` | 否 | `false` | 是否在響應中包含操作遙測資料 |

**請求示例**

```bash
curl -X PATCH http://localhost:1933/api/v1/fs/attrs/metadata \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"uri":"viking://resources/docs/api.md","metadata":{"doc_id":"biz-1","extra":{"a":1}},"mode":"merge"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/docs/api.md",
    "updated_uris": ["viking://resources/docs/api.md"],
    "root_uri": "viking://resources/docs/api.md",
    "context_type": "resource",
    "metadata": {"doc_id": "biz-1", "extra": {"a": 1}},
    "mode": "merge",
    "success_count": 1,
    "skipped_count": 0,
    "failed_count": 0,
    "metadata_updated": true
  }
}
```

**返回欄位**：`updated_uris` 列出已更新的語義記錄 URI；目標尚無語義記錄時 `metadata_updated` 為 `false`；`success_count`/`skipped_count`/`failed_count` 彙總處理結果。批次請求返回 `{"items": [...], "failed": [{"uri": "...", "error": {"code": "...", "message": "..."}}]}`。常見錯誤：`400 INVALID_ARGUMENT`（保留鍵、後設資料超過 32KB、不支援的 `mode` 或名稱空間、非法 URI）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

## 變更操作

### 建立目錄

`POST /api/v1/fs/mkdir` · 許可權：`USER / ADMIN / ROOT`（需父目錄 `write` 許可權）

建立目錄並寫入 `.abstract.md`（省略 `description` 時以目錄名作為預設 L0），隨後將 L0 向量化入隊。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | `string` | 是 | — | 新目錄的 Viking URI |
| `description` | Body | `string` | 否 | `null` | 寫入 `.abstract.md` 的初始 L0 說明 |
| `acl` | Body | `object` | 否 | `null` | 可選內聯 [ACL 配置](acl.md)（`acl_mode`、`entries`） |
| `as_item` | Body | `boolean` | 否 | `false` | 在商業版 VikingDB 上將目錄宣告為 [Item](retrieval.md#item-search-preview)（或重試已有宣告） |
| `item_attrs` | Body | `object` | 否 | `null` | 儲存在 Item 根上的字串鍵值對，需搭配 `as_item=true`（拒絕客戶端傳入 `item_uuid`/`item_uuids`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/fs/mkdir \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"uri":"viking://resources/new-project/","description":"介面文件目錄"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/new-project/"
  }
}
```

**返回欄位**：`uri`（建立的目錄規範 URI）。`as_item=true` 時響應額外返回服務端生成的 `item_uuid` 與 `item_attrs`。常見錯誤：`400 INVALID_ARGUMENT`（託管工具/Skill 路徑或客戶端傳入 `item_uuid`）、`403 PERMISSION_DENIED`、`501 NOT_IMPLEMENTED`（本地索引開啟 `as_item=true`）。

**SDK**：Python `client.mkdir(uri, description=..., acl=..., as_item=..., item_attrs=...)` · TypeScript `client.mkdir(uri, description, acl)` · Go `client.Mkdir(ctx, uri, description, acl...)`

### 刪除檔案或目錄

`DELETE /api/v1/fs?uri={uri}` · 許可權：`USER / ADMIN / ROOT`（需 `uri` 的 `write` 許可權）

冪等刪除檔案或遞迴刪除目錄，合法但不存在的 URI 同樣返回成功。遞迴刪除按 URI 範圍在單次儲存呼叫中清理向量記錄；已有記憶保留 `resource_refs`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | `string` | 是 | — | 要刪除的檔案或目錄 `viking://` URI |
| `recursive` | Query | `boolean` | 否 | `false` | 刪除目錄時必填 `true` |
| `wait` | Query | `boolean` | 否 | `false` | 是否等待後臺刪除任務完成 |
| `timeout` | Query | `number` | 否 | `null` | 已廢棄：僅為相容保留並被忽略 |

**請求示例**

```bash
curl -X DELETE "http://localhost:1933/api/v1/fs?uri=viking://resources/old-project/&recursive=true" \
  -H "X-API-Key: your-key"
```

**返回示例**（遞迴刪除目錄；單檔案不含 `estimated_deleted_count`）

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/old-project/",
    "estimated_deleted_count": 42
  }
}
```

**返回欄位**：`uri`（規範 URI）、`estimated_deleted_count`（遞迴刪除時提交清理的向量記錄數，未索引檔案計為 `0`），觸發父目錄重新整理或後臺任務時可選返回 `semantic_root_uri`/`semantic_status`/`queue_status`/`task_id`。常見錯誤：`400 INVALID_URI` / `INVALID_ARGUMENT`（非法 URI、內部 `temp`/`queue`、託管工具/Skill 路徑或刪目錄未傳 `recursive=true`）、`403 PERMISSION_DENIED`。

**SDK**：Python `client.rm(uri, recursive=..., wait=...)` · TypeScript `client.remove(uri, options)` · Go `client.Remove(ctx, uri, opts)`

### 複製檔案或目錄

`POST /api/v1/fs/cp` · 許可權：`USER / ADMIN / ROOT`（需 `from_uri` 的 `read` 與目標路徑的 `write` 許可權）

將檔案或目錄複製到精確目標路徑 `to_uri`（父目錄須已存在，不追加源名稱），並直接改寫複用源向量而無需重新解析或嵌入。已有檔案將被覆蓋（保留目標 ACL）；已有目錄遞迴合併，保留目標獨有條目與已有目錄摘要（新條目繼承目標父目錄 ACL）。同名覆蓋條目的向量記錄按目標 URI 覆蓋寫，目標獨有向量保留。檔案加雙 Exact 鎖、目錄加雙 Tree 鎖；操作非原子，向量複製失敗不會回滾或清理目標，目標可能保留已複製/已覆蓋的檔案和部分向量更新。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `from_uri` | Body | `string` | 是 | — | 源 `viking://` URI |
| `to_uri` | Body | `string` | 是 | — | 精確目標 `viking://` URI（不得與 `from_uri` 重疊） |
| `recursive` | Body | `boolean` | 否 | `false` | `from_uri` 為目錄時必填 `true` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/fs/cp \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"from_uri":"viking://resources/docs","to_uri":"viking://resources/docs-backup","recursive":true}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "operation_id": "61ec2a80bf5f46a28aa3497fbdcb56dd",
    "operation": "copy",
    "from": "viking://resources/docs",
    "to": "viking://resources/docs-backup",
    "recursive": true,
    "phase": "completed",
    "files_created": 3,
    "vectors": {
      "scanned": 5,
      "written": 5,
      "deleted": 0,
      "restored": 0,
      "batches": 1
    },
    "semantic_root_uri": "viking://resources",
    "semantic_status": "queued"
  }
}
```

**返回欄位**：`vectors` 彙報向量改寫統計；`semantic_status` 為 `"queued"`（非同步重新整理目標父目錄 L0/L1；合併到已有目錄時重新整理目標目錄本身）或 `"failed"`（附 `semantic_error`，不回滾已完成的複製）。常見錯誤：`400 INVALID_ARGUMENT`（複製目錄未傳 `recursive=true`、型別衝突、源/目標重疊或託管工具/Skill 路徑）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`409 CONFLICT`（路徑鎖繁忙）。

**SDK**：Python `—` · TypeScript `—` · Go `—`

### 移動或重新命名

`POST /api/v1/fs/mv` · 許可權：`USER / ADMIN / ROOT`（需 `from_uri` 與目標路徑的 `write` 許可權）

通過複製目標資料、遷移向量記錄並刪除源路徑，將檔案或目錄移動或重新命名至精確目標路徑 `to_uri`（父目錄須已存在，不追加源名稱）。已有檔案覆蓋、已有目錄遞迴合併；檔案加雙 Exact 鎖、目錄加雙 Tree 鎖，操作非原子——合併後失敗回滾可能刪除目標目錄。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `from_uri` | Body | `string` | 是 | — | 源 `viking://` URI |
| `to_uri` | Body | `string` | 是 | — | 精確目標 `viking://` URI（不得與 `from_uri` 重疊） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/fs/mv \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"from_uri":"viking://resources/old-name/","to_uri":"viking://resources/new-name/"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "from": "viking://resources/old-name/",
    "to": "viking://resources/new-name/"
  }
}
```

**返回欄位**：`from` 與 `to`（源與目標規範 URI）。常見錯誤：`400 INVALID_ARGUMENT`（型別衝突、源/目標重疊或託管工具/Skill 路徑）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`409 CONFLICT`（路徑鎖繁忙）。

**SDK**：Python `client.mv(from_uri, to_uri)` · TypeScript `client.move(fromUri, toUri)` · Go `client.Move(ctx, fromURI, toURI)`

## WebDAV（資源名稱空間）

面向 `viking://resources` 的精簡 WebDAV 適配層（不含 memories、skills、sessions）。除 `OPTIONS` 外沿用標準鑑權頭，路徑禁止逃逸 `/webdav/resources`（含 `..`、反斜槓或磁碟機代號返回 `400`）。派生與內部檔案（`.abstract.md`、`.overview.md`、`.path.ovlock`、多寫後設資料）在 `PROPFIND` 中隱藏且直接訪問返回 `404`；使用者自建隱藏檔案保持可見。`PUT` 僅接受 UTF-8 文本，要求父目錄已存在（先 `MKCOL`），並觸發語義與向量更新。WebDAV 為協議入口，不提供 SDK 封裝。

### 支援方法矩陣

| 方法 | 路徑 | 成功狀態 | 常見失敗 |
|---|---|---|---|
| `OPTIONS` | `/webdav/resources`、`/webdav/resources/{resource_path}` | `204`（`Allow`、`DAV: 1`、`MS-Author-Via: DAV`） | — |
| `PROPFIND` | `/webdav/resources`、`/webdav/resources/{resource_path}` | `207 Multi-Status` XML（`Depth: 0` \| `1`） | `400` 非法路徑；`404` 不存在 |
| `GET` / `HEAD` | `/webdav/resources`、`/webdav/resources/{resource_path}` | `200` 檔案內容 / 響應頭 | `404` 不存在；`405` 目錄或根目錄 |
| `PUT` | `/webdav/resources`、`/webdav/resources/{resource_path}` | `201` 新建（`Location`）；`204` 覆蓋 | `405` 根目錄或目錄；`409` 父目錄缺失；`415` 非 UTF-8 |
| `MKCOL` | `/webdav/resources`、`/webdav/resources/{resource_path}` | `201` 建立 | `405` 根目錄或已存在；`409` 父目錄缺失 |
| `MOVE` | `/webdav/resources`、`/webdav/resources/{resource_path}` | `201` 新建；`204` 覆蓋 | `400` `Destination` 缺失或非法；`404` 源缺失；`405` 根目錄；`409` 父目錄缺失；`412` `Overwrite: F` |
| `DELETE` | `/webdav/resources`、`/webdav/resources/{resource_path}` | `204` 刪除（目錄遞迴） | `404` 不存在；`405` 不可刪根目錄 |

### 請求與響應頭

| Header | 方向 | 適用方法 | 必填 | 說明 |
|---|---|---|---|---|
| `X-API-Key` | 請求 | 除 `OPTIONS` 外全部 | 視鑑權模式 | 標準 OpenViking 鑑權請求頭 |
| `Depth` | 請求 | `PROPFIND` | 否 | `0` 僅返回目標本身；`1`（預設）包含直接子項 |
| `Destination` | 請求 | `MOVE` | 是 | `/webdav/resources` 下的目標路徑或 URL |
| `Overwrite` | 請求 | `MOVE` | 否 | `T`（預設）覆蓋已有目標；`F` 時目標存在返回 `412` |
| `Allow`、`DAV`、`MS-Author-Via` | 響應 | 全部 | — | 能力宣告頭（`DAV: 1`、`MS-Author-Via: DAV`） |
| `Location` / `Last-Modified` | 響應 | `PUT`（`201`）/ `GET`、`HEAD` | — | 新建資源路徑 / RFC 7231 修改時間 |

### WebDAV 示例

**請求示例**

```bash
curl -X PROPFIND http://localhost:1933/webdav/resources/docs \
  -H "X-API-Key: your-key" \
  -H "Depth: 1"

curl -X MKCOL http://localhost:1933/webdav/resources/archive \
  -H "X-API-Key: your-key"

curl -X PUT http://localhost:1933/webdav/resources/docs/readme.md \
  -H "X-API-Key: your-key" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary @README.md

curl -X MOVE http://localhost:1933/webdav/resources/docs/readme.md \
  -H "X-API-Key: your-key" \
  -H "Destination: /webdav/resources/archive/readme.md"

curl -X DELETE http://localhost:1933/webdav/resources/archive \
  -H "X-API-Key: your-key"
```

**返回示例**（`PROPFIND` `207 Multi-Status`，`Content-Type: application/xml`）

```xml
<?xml version='1.0' encoding='utf-8'?>
<d:multistatus xmlns:d="DAV:">
  <d:response>
    <d:href>/webdav/resources/docs/</d:href>
    <d:propstat>
      <d:prop>
        <d:displayname>docs</d:displayname>
        <d:resourcetype><d:collection /></d:resourcetype>
        <d:getcontenttype>httpd/unix-directory</d:getcontenttype>
      </d:prop>
      <d:status>HTTP/1.1 200 OK</d:status>
    </d:propstat>
  </d:response>
</d:multistatus>
```

## 相關文件

- [資源與內容 API](content.md)
- [檢索 API](retrieval.md)
- [ACL API](acl.md)
- [HTTP API 與 SDK 約定](overview.md)
- [CLI 命令參考](../cli/ov.md)
