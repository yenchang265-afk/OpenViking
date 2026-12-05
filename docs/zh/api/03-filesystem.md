# 檔案系統

OpenViking 提供類 Unix 的檔案系統操作來管理上下文。

<a id="webdav"></a><a id="webdav-phase-1"></a>

讀取或寫入檔案正文見[內容 API](12-content.md)。通過 WebDAV 客戶端訪問檔案見 [WebDAV](20-webdav.md)。

`viking://system` 的檔案系統和內容 API 對所有角色開放讀取；ROOT 和 ADMIN
只能修改 `viking://system/memory/memory_templates/custom/` 下的具體資產。
內建記憶模板、`viking://system/semantic/templates/builtin/` 中的目錄 L0 和 L1 模板，
以及 `viking://system/compile/example-skills/` 官方示例由伺服器映像檔直接提供，
API 不允許寫入、追加、刪除、移動或覆蓋複製，也不能通過操作其父目錄繞過限制。
自定義模板也可以通過[模板管理 API](08-admin.md)釋出。

## API 參考

<a id="abstract"></a><a id="overview"></a><a id="read"></a><a id="write"></a>

### ls()

列出目錄的子節點；URI 指向檔案時，將檔案自身作為一條記錄返回。目錄列表不包含請求的目錄自身。

| 目標 | `ls` | `ls` 設定 `recursive=true` / `tree` |
|------|------|-------------------------------------|
| 目錄 URI | 直接子節點 | 後代節點，`rel_path` 相對於目標目錄 |
| 檔案 URI | 一條檔案記錄，不帶 `rel_path` | 一條檔案記錄，`rel_path` 為檔名 |

檔案結果沿用目錄列表的 `original`、`agent` 和 `simple` 純 URI 輸出格式。
請求檔案摘要或概覽時，對應欄位為空字串，不讀取父目錄摘要。
檔案結果的 `has_more=false`；`offset>=1` 或 tags 不匹配時返回空陣列。
通過 `extra_fields=id,locked` 按需返回 `id` 和 `isLocked`，檔案不返回 `count`。
顯式指定隱藏檔案時無需設定 `show_all_hidden=true`，儲存內部名稱仍不暴露。
目錄讀取已明確丟擲的 `NOT_FOUND`、`PERMISSION_DENIED` 等錯誤繼續傳播。

檔案目標相容由檔案系統服務提供，作用於 HTTP、SDK、CLI 和 MCP 入口。
內部 `VikingFS.ls/tree` 保留原有目錄介面行為，同步和 OVPack 等操作不增加檔案型別探測。

首先嚐試目錄讀取，收到 Not-a-directory 錯誤後改為讀取檔案後設資料。
由於部分物件儲存後端對檔案目標返回空列表，目錄讀取為空時也會檢查目標型別。
目錄讀取成功為空、隨後後設資料確認不存在時，保留原來的空列表結果。
例如 S3 的非遞迴 `ls` 對不存在的字首仍返回 HTTP 200 和空陣列。
後設資料查詢的許可權錯誤及其他後端錯誤繼續傳播；Not-a-directory 後確認目標不存在時，仍返回 `NOT_FOUND`。

對外介面的非空目錄列表不增加型別檢查請求。普通請求讀取到空頁且 `offset>0` 時，
直接返回空列表，不再探測後設資料。GLOBAL 和有資料訪問範圍約束的請求仍保留型別校驗，
因為被授權遍歷的容器必須是目錄。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | 檔案或目錄的 Viking URI |
| simple | bool | 否 | False | 僅返回相對路徑 |
| recursive | bool | 否 | False | 遞迴列出所有子目錄 |
| output | str | 否 | HTTP：`agent`；SDK：`original` | 輸出格式：`agent` 或 `original` |
| abs_limit | int | 否 | 256 | 返回的摘要最大長度 |
| include_abstract | bool | 否 | 未設定 | 是否返回目錄 L0 摘要和檔案摘要。未設定時沿用舊 `output` 語義（`agent` 返回，`original` 不返回） |
| include_overview | bool | 否 | 未設定 | 是否返回目錄 L1 概覽。未設定時不返回 |
| overview_limit | int | 否 | 4000 | 返回的概覽最大長度 |
| show_all_hidden | bool | 否 | False | 像 `-a` 一樣包含隱藏檔案 |
| node_limit | int | 否 | 1000 | 最大返回節點數 |
| offset | int | 否 | 0 | 跳過的可見節點數 |
| limit | int | 否 | None | `node_limit` 的別名 |
| sort_by | str | 否 | None | 在分頁前，分別按 `name` 或 `mtime` 排序目錄組和檔案組；目錄仍優先 |
| sort_order | str | 否 | `asc` | 排序方向：`asc` 或 `desc` |
| extra_fields | list[str] | 否 | None | 額外返回的欄位：`locked`、`id`、`count` |
| include_tags | bool | 否 | False | 不按標籤過濾時，也返回 tags |
| tags | string[] | 否 | 未設定 | 僅返回同時匹配全部 `k=v` 檢索標籤的條目 |

`tags` 使用 AND 語義，並在 `offset` 和 `limit` 前應用。摘要和概覽只附加到分頁選中的條目，不佔用 `node_limit`。檔案摘要讀取向量庫 L2 記錄的 `abstract` 欄位；未索引或沒有摘要的檔案返回空字串，列舉時不會現場生成摘要。目錄摘要讀取 `.abstract.md`；概覽仍僅適用於目錄，檔案的 `overview` 為空。顯式傳入 `include_abstract=true|false` 會覆蓋 `output` 隱含的舊行為。帶 tags 過濾的響應會返回 `tags`；未過濾時需傳 `include_tags=true`（CLI：`-f tags`）才返回它們。HTTP 的 `simple=true` 保持僅返回路徑；CLI 同時指定 `--simple` 和 `--fields` 時會獲取條目物件，再按指定列輸出。

**條目結構**

```python
{
    "name": "docs",           # 檔案/目錄名稱
    "size": 4096,             # 大小（位元組）
    "mode": 16877,            # 文件模式
    "modTime": "2024-01-01T00:00:00Z",  # ISO 時間戳
    "isDir": True,            # 如果是目錄則為 True
    "uri": "viking://resources/docs/",  # Viking URI
    "meta": {},               # 可選後設資料
    "tags": ["team=search"] # 顯式檢索標籤；未設定時為空陣列
}
```

如果呼叫方可以讀取父目錄，但沒有某個直接子項的讀取許可權，`ls` 仍會返回該
子項的名稱佔位，但不會返回大小、修改時間、摘要或儲存後設資料：

```python
{
    "name": "restricted",
    "isDir": True,
    "uri": "viking://resources/restricted",
    "access": "denied"
}
```

對這個 URI 呼叫 `stat`、`read` 等內容介面會返回 HTTP 403 `PermissionDenied`。遞迴
列舉會保留無許可權目錄本身，但不會繼續展開其內容，搜尋結果也不會包含無權讀取的
內容。該行為只適用於共享的
`viking://resources` 名稱空間；個人和 peer 私有名稱空間仍按原有規則隱藏。

在大小寫不敏感的 `localfs` 上，目錄名大小寫別名可能影響 `ls`、`tree` 和 `glob`
看到的內容。例如真實目錄是 `viking://resources/bob-private/`，請求
`viking://resources/BOB-PRIVATE/` 也可能列出同一目錄；大小寫敏感系統上，別名目錄
不存在時會返回 `NOT_FOUND`。


**Python SDK (HTTP)**

```python
page = client.ls_page(
    uri="viking://resources/",
    offset=100,
    limit=100,
    sort_by="mtime",
    sort_order="desc",
    tags=["team=search", "env=prod"],
    include_abstract=True,
    include_overview=True,
)
for entry in page["result"]:
    type_str = "dir" if entry['isDir'] else "file"
    print(f"{entry['name']} - {type_str}")
print("是否還有更多節點：", page["has_more"])
```

**TypeScript SDK**

```typescript
const page = await client.listPage("viking://resources/docs/", {
  tags: ["team=search", "env=prod"],
  includeAbstract: true,
  includeOverview: true,
});
console.log(page.result);
console.log("是否還有更多節點：", page.hasMore);
```

**Go SDK**

```go
page, err := client.ListPage(ctx, "viking://resources/", &openviking.ListOptions{
    Tags:            []string{"team=search", "env=prod"},
    IncludeAbstract: openviking.Bool(true),
    AbsLimit:        512,
    IncludeOverview: openviking.Bool(true),
    OverviewLimit:   4000,
})
if err != nil {
    return err
}
for _, entry := range page.Result {
    fmt.Println(entry)
}
fmt.Println("是否還有更多節點：", page.HasMore)
```

僅需要節點陣列時可繼續使用相容介面：Python 使用 `ls`、TypeScript 使用 `list`、Go 使用 `List`。需要判斷結果是否因 `limit` 或 `node_limit` 被截斷時，分別使用 `ls_page`、`listPage`、`ListPage`。

**HTTP API**

```
GET /api/v1/fs/ls?uri={uri}&offset={int}&limit={int}
```

```bash
# 基本列表
curl -X GET "http://localhost:1933/api/v1/fs/ls?uri=viking://resources/" \
  -H "X-API-Key: your-key"

# 簡單路徑列表
curl -X GET "http://localhost:1933/api/v1/fs/ls?uri=viking://resources/&simple=true" \
  -H "X-API-Key: your-key"

# 單個檔案，仍使用列表響應結構
curl -G "http://localhost:1933/api/v1/fs/ls" \
  --data-urlencode "uri=viking://resources/project/readme.md" \
  --data-urlencode "output=original" \
  -H "X-API-Key: your-key"

# 遞迴列表
curl -X GET "http://localhost:1933/api/v1/fs/ls?uri=viking://resources/&recursive=true" \
  -H "X-API-Key: your-key"

# 按全部 tags 過濾（重複 query 引數）
curl -G "http://localhost:1933/api/v1/fs/ls" \
  -H "X-API-Key: your-key" \
  --data-urlencode "uri=viking://resources/" \
  --data-urlencode "tags=team=search" \
  --data-urlencode "tags=env=prod"

# 不過濾、但在結果中攜帶 tags
curl -G "http://localhost:1933/api/v1/fs/ls" \
  -H "X-API-Key: your-key" \
  --data-urlencode "uri=viking://resources/" \
  --data-urlencode "include_tags=true"
```

**CLI**

```bash
ov ls viking://resources/ [--simple] [--recursive] [--include-abstract[=true|false]] [--include-overview[=true|false]] [--tags team=search,env=prod] [-f FIELDS]
ov tree viking://resources/my-project/ [--simple] [--tags team=search,env=prod] [-f FIELDS]
ov glob "**/*.md" [--uri viking://resources/] [--simple] [--tags team=search,env=prod] [-f FIELDS]

# 顯示檔案和目錄的摘要
ov list viking://resources/ --fields name,abstract

# 在對齊的表格中顯示名稱和 tags
ov ls viking://resources/ --fields name,tags

# 無表頭，每行輸出逗號分隔的 URI 和 tags
ov ls viking://resources/ --simple --fields uri,tags
```

`-f` / `--fields` 接受逗號分隔的列名。在預設的 table 輸出模式下，結果為帶表頭、按列對齊的表格。支援的欄位為 `name`、`uri`、`path`、`type`、`size`、`mode`、`mtime`、`locked`、`id`、`count`、`abstract`、`overview`、`tags`。同時指定 `--simple` 和 `-f` 時，每行輸出逗號分隔的欄位值，不帶表頭或樹縮排；僅使用 `--simple` 時仍每行輸出一個 URI。若未選擇 `name`、`uri` 或 `path`，列表會自動補充 `name` 列，樹會補充 `path` 列。

CLI 會按所選列請求 `extra_fields`（`locked`、`id`、`count`）；選擇 `tags` 列時會請求 `include_tags=true`。這些列選擇不改變 `tags` 的 AND 過濾語義。

HTTP 響應中的 `result` 保持為條目陣列。`has_more=true` 表示在應用可見性、tags、offset 和 limit 後仍有後續匹配節點；Python、TypeScript 和 Go SDK 繼續返回 `result` 陣列。CLI 檢測到後續節點時會在輸出末尾顯示翻頁提示。

**響應（`output=original`、`include_tags=true`）**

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
      "tags": ["team=search"]
    }
  ],
  "has_more": true
}
```

`ls`、遞迴列表、`tree` 和 `stat` 的條目均返回 `access`，表示當前請求身份對該 URI 的有效許可權。`original` 和 `agent` 輸出都包含該欄位；`simple=true` 的純路徑列表保持不變。

| access | 含義 |
|------------|------|
| `denied` | 無權訪問；列表只保留名稱佔位，不能展開；直接請求 `stat` 仍返回 403 |
| `container` | 僅可展開目錄以訪問獲授權的子項，不能讀取目錄自身的內容或修改它 |
| `read` | 可讀 |
| `write` | 可讀、可寫 |
| `manage` | 可讀、可寫、可管理 |

共享資源合併直接授權、繼承授權、使用者組和管理員隱式許可權。ACL 欄位缺失或直接授權為空不會自動變成 `denied`：仍按祖先 ACL 及預設共享規則解析；`restricted` 且無匹配授權時才拒絕普通使用者。關閉 ACL 時、或 URI 不屬於共享資源時，使用原有身份及目錄許可權規則，包括系統檔案的只讀限制，不以是否存在向量記錄決定許可權。

客戶端可以複用列表中的 `access` 控制編輯入口，無需逐項請求 `stat` 或管理員專用的 ACL 介面。`access` 不代表格式可編輯、目錄可刪除或所有後代均已授權；具體操作仍執行其路徑限制與當時的許可權檢查。底層檔案模式 `mode` 不是當前身份的許可權。

---

### tree()

獲取目錄的後代節點；URI 指向檔案時，將該檔案作為單節點樹返回。
響應仍是扁平節點陣列。檔案的 `rel_path` 為檔名（如 `readme.md`），
`level_limit` 不產生額外後代節點。設定 `directories_only=true` 時排除檔案，返回空陣列。
檔案分頁、tags、後設資料和錯誤行為與上面的 `ls` 一致。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | 檔案或目錄的 Viking URI |
| output | str | 否 | HTTP：`agent`；SDK：`original` | 輸出格式：`agent` 或 `original` |
| abs_limit | int | 否 | HTTP：256；SDK：128 | 返回的摘要最大長度 |
| include_abstract | bool | 否 | 未設定 | 是否返回目錄 L0 摘要和檔案摘要。未設定時沿用舊 `output` 語義（`agent` 返回，`original` 不返回） |
| include_overview | bool | 否 | 未設定 | 是否返回目錄 L1 概覽。未設定時不返回 |
| overview_limit | int | 否 | 4000 | 返回的概覽最大長度 |
| show_all_hidden | bool | 否 | False | 像 `-a` 一樣包含隱藏檔案 |
| directories_only | bool | 否 | False | 僅返回目錄節點 |
| node_limit | int | 否 | 1000 | 最大返回節點數 |
| offset | int | 否 | 0 | 跳過的可見節點數 |
| limit | int | 否 | None | `node_limit` 的別名 |
| level_limit | int | 否 | 3 | 最大目錄遍歷深度 |
| extra_fields | list[str] | 否 | None | 額外返回的欄位：`locked`、`id`、`count` |
| include_tags | bool | 否 | False | 不按標籤過濾時，也返回 tags |
| tags | string[] | 否 | 未設定 | 僅保留同時匹配全部 `k=v` 檢索標籤的節點 |

目錄過濾和 `tags` 均在 `offset`、`limit` 前應用。摘要和概覽不佔用 `node_limit`。與 `ls` 一樣，檔案摘要讀取向量庫 L2 記錄，缺失時為空；概覽仍僅適用於目錄。顯式傳入 `include_abstract=true|false` 會覆蓋 `output` 隱含的舊行為。帶 tags 過濾的響應會返回 `tags`；未過濾時需傳 `include_tags=true` 才返回它們。


**Python SDK (HTTP)**

```python
page = client.tree_page(
    uri="viking://resources/",
    offset=100,
    limit=100,
    tags=["team=search", "env=prod"],
    include_abstract=True,
    include_overview=True,
    directories_only=True,
)
for entry in page["result"]:
    type_str = "dir" if entry['isDir'] else "file"
    print(f"{entry['rel_path']} - {type_str}")
print("是否還有更多節點：", page["has_more"])
```

**TypeScript SDK**

```typescript
const page = await client.treePage("viking://resources/docs/", {
  nodeLimit: 100,
  tags: ["team=search", "env=prod"],
  includeAbstract: true,
  includeOverview: true,
});
console.log(page.result);
console.log("是否還有更多節點：", page.hasMore);
```

**Go SDK**

```go
page, err := client.TreePage(ctx, "viking://resources/", &openviking.TreeOptions{
    Tags:            []string{"team=search", "env=prod"},
    DirectoriesOnly: true,
    IncludeAbstract: openviking.Bool(true),
    IncludeOverview: openviking.Bool(true),
})
if err != nil {
    return err
}
for _, entry := range page.Result {
    fmt.Println(entry["rel_path"], entry["isDir"])
}
fmt.Println("是否還有更多節點：", page.HasMore)
```

僅需要節點陣列時可繼續使用相容介面：Python/TypeScript 使用 `tree`、Go 使用 `Tree`。需要判斷結果是否因 `limit` 或 `node_limit` 被截斷時，分別使用 `tree_page`、`treePage`、`TreePage`。

**HTTP API**

```
GET /api/v1/fs/tree?uri={uri}&offset={int}&limit={int}
```

```bash
curl -X GET "http://localhost:1933/api/v1/fs/tree?uri=viking://resources/" \
  -H "X-API-Key: your-key"

# 僅返回同時包含 team=search 和 env=prod 的節點
curl -G "http://localhost:1933/api/v1/fs/tree" \
  -H "X-API-Key: your-key" \
  --data-urlencode "uri=viking://resources/" \
  --data-urlencode "tags=team=search" \
  --data-urlencode "tags=env=prod"
```

**CLI**

```bash
ov tree viking://resources/my-project/ --fields path,type,tags

# 與 ls、glob 一樣支援 --simple 和列選擇組合
ov tree viking://resources/my-project/ --simple --fields path,tags

# 僅返回目錄，並附加 L0/L1 內容
ov tree viking://resources/my-project/ \
  --directories-only --include-abstract --include-overview
```

與 `ls` 一致，HTTP 響應中的 `result` 保持為節點陣列，`has_more` 位於響應頂層。CLI 檢測到 `has_more=true` 時會在樹輸出末尾顯示後續節點提示。

**響應（`output=original`、`include_tags=true`）**

```json
{
  "status": "ok",
  "result": [
    {
      "name": "docs",
      "size": 4096,
      "isDir": true,
      "rel_path": "docs/",
      "uri": "viking://resources/docs/",
      "tags": ["team=search"]
    },
    {
      "name": "api.md",
      "size": 1024,
      "isDir": false,
      "rel_path": "docs/api.md",
      "uri": "viking://resources/docs/api.md",
      "tags": ["team=search", "env=prod"]
    }
  ],
  "has_more": true
}
```

---

### stat()

獲取檔案或目錄的狀態資訊。對於目錄，會返回目錄下的專案計數。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | Viking URI（如 `viking://resources/docs/api.md`）或 32 字元十六進位制向量記錄 `id` |


**Python SDK (HTTP)**

```python
info = client.stat(uri="viking://resources/docs/api.md")
print(f"Size: {info['size']}")
print(f"Is directory: {info['isDir']}")

# 對於目錄，會返回專案計數
dir_info = client.stat(uri="viking://resources/docs")
if dir_info.get('isDir'):
    print(f"Item count: {dir_info.get('count')}")
```

**TypeScript SDK**

```typescript
const metadata = await client.stat("viking://resources/docs/api.md");
console.log(metadata);
```

**Go SDK**

```go
info, err := client.Stat(ctx, "viking://resources/docs/api.md")
if err != nil {
    return err
}
fmt.Println(info["size"], info["isDir"])
```

**HTTP API**

```
GET /api/v1/fs/stat?uri={uri}
```

```bash
curl -X GET "http://localhost:1933/api/v1/fs/stat?uri=viking://resources/docs/api.md" \
  -H "X-API-Key: your-key"
```

**CLI**

```bash
ov stat viking://resources/my-project/docs/api.md
ov stat viking://resources/my-project/docs
```


**響應（檔案）**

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

**響應（目錄）**

```json
{
  "status": "ok",
  "result": {
    "name": "docs",
    "size": 4096,
    "mode": 16877,
    "modTime": "2024-01-01T00:00:00Z",
    "isDir": true,
    "isLocked": false,
    "access": "manage",
    "uri": "viking://resources/docs",
    "count": 42
  }
}
```

`isLocked` 欄位反映路徑當前是否被路徑鎖持有：路徑自身存在有效鎖（包括目標路徑對應的 exact-path lock），或者任一祖先目錄持有 TreeLock。當 LockManager 不可用或查詢失敗時返回 `false`。這只是狀態查詢，不會預留鎖；查詢後仍可能有其他寫入者取得鎖，寫入時仍需處理 `ResourceBusyError`。

`id` 欄位（僅檔案）是 VikingDB 中向量記錄的確定性主鍵，對 level 2（常規檔案）記錄按 `md5(f"{account_id}:{uri}")` 計算。該值與向量集合 schema 中的 `id` 欄位一致，可用於直接交叉引用向量記錄而無需額外查詢。目錄不返回此欄位，因為一個目錄在多個語義層（L0 abstract、L1 overview）下可能對應多條向量記錄，id 不唯一。由於索引是非同步生成的，新返回的 ID 可能暫時無法解析；對應向量記錄被刪除後，按 ID 查詢也會失敗。這兩種情況下，`stat(id)` 都會返回 `NOT_FOUND`，並在原因中提示資料可能尚未索引或已經刪除。

`count` 欄位（僅目錄）統計目錄 URI 子樹下當前呼叫方可見的 `level=2` 向量記錄數。它受非同步索引進度和孤兒記錄清理影響，不是物理檔案系統條目數；`ls`、`tree` 和 `glob` 通過 `extra_fields=count` 按需返回該欄位。

**破壞性變更：** `count` 以前包含所有已索引的向量層級；現在只統計當前呼叫方可見的 `level=2` 記錄。

在大小寫不敏感的 `localfs` 上，`stat` 也可能通過大小寫別名返回真實檔案或目錄的後設資料。例如 `viking://resources/docs/REPORT.md` 可能命中真實的 `viking://resources/docs/report.md`；大小寫敏感系統上，別名目標不存在時返回 `NOT_FOUND`。

---

### attrs()

獲取檔案或目錄的邏輯擴充屬性。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | Viking URI |


**Python SDK (HTTP)**

```python
attrs = client.attrs(uri="viking://resources/docs/api.md")
print(attrs["attrs"]["tags"])
```

**TypeScript SDK**

```typescript
const attributes = await client.attrs("viking://resources/docs/api.md");
console.log(attributes);
```

**Go SDK**

```go
attrs, err := client.Attrs(ctx, "viking://resources/docs/api.md")
if err != nil {
    return err
}
metadata := attrs["attrs"].(map[string]any)
fmt.Println(metadata["tags"])
```

**HTTP API**

```
GET /api/v1/fs/attrs?uri={uri}
POST /api/v1/fs/attrs/set_tags
```

```bash
curl -X GET "http://localhost:1933/api/v1/fs/attrs?uri=viking://resources/docs/api.md" \
  -H "X-API-Key: your-key"

curl -X POST "http://localhost:1933/api/v1/fs/attrs/set_tags" \
  -H "X-API-Key: your-key" \
  -H "Content-Type: application/json" \
  -d '{"uri":"viking://resources/docs","tags":["team=search"],"mode":"append","recursive":true}'

```

**CLI**

```bash
ov attrs get viking://resources/docs/api.md
ov attrs get viking://resources/docs/api.md tags
ov attrs get viking://user/alice/memories/experiences/foo.md memory.resource_refs
ov attrs set-tags viking://resources/docs/api.md --tags team=search,env=prod
ov attrs set-tags viking://resources/docs --tags team=search --mode append --recursive
ov attrs batch-set-tags viking://resources/docs/api.md viking://resources/docs/guide.md \
  --tags count+=1 --mode append
```

`set-tags` 的目錄目標會更新目錄語義記錄；`recursive=true` 還會更新已有子檔案和子目錄語義記錄。


**響應（Resource）**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/docs/api.md",
    "context_type": "resource",
    "attrs": {
      "tags": ["team=search", "env=prod"]
    }
  }
}
```

**響應（Memory）**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://user/alice/memories/experiences/foo.md",
    "context_type": "memory",
    "attrs": {
      "memory": {
        "memory_type": "experiences",
        "name": "foo",
        "tags": ["ui"],
        "resource_refs": ["viking://resources/docs/api.md"]
      },
      "tags": ["team=search"]
    }
  }
}
```

`attrs.memory` 來自 `MEMORY_FIELDS` 元資訊，已去掉正文內容。`attrs.tags` 是 `attrs set-tags` 和搜尋過濾使用的顯式檢索標籤。

批次請求接受 1～50 個 URI，會對規範化後的 URI 去重，並按輸入順序返回 `items` 和 `failed`；單項失敗不會讓整個 HTTP 請求失敗。

---

### mkdir()

建立目錄。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | 新目錄的 Viking URI |
| description | str | 否 | `null` | 目錄初始說明。未傳入時使用目錄名作為預設 L0；傳入後使用該說明。兩種情況都會寫入 `.abstract.md` 並進入 L0 向量化佇列。 |
| as_item | bool | 否 | False | 將新目錄宣告為 [Item](06-retrieval.md#item-search-preview)，或重試已有宣告。僅商業版 VikingDB 支援 |
| item_attrs | object | 否 | 省略 | Item 根的字串鍵值對。要求 `as_item=true` |


傳入 `as_item=true` 時，HTTP 返回 `item_uuid` 和 `item_attrs`。Python SDK 的 `mkdir()` 返回 `None`。

**Python SDK (HTTP)**

```python
client.mkdir(uri="viking://resources/new-project/")
client.mkdir(uri="viking://resources/new-project/", description="介面文件目錄")
```

**TypeScript SDK**

```typescript
await client.mkdir("viking://resources/docs/guides/", "Project guides");
```

**Go SDK**

```go
if err := client.Mkdir(ctx, "viking://resources/new-project/", "介面文件目錄"); err != nil {
    return err
}
```

**HTTP API**

```
POST /api/v1/fs/mkdir
```

```bash
curl -X POST http://localhost:1933/api/v1/fs/mkdir \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "uri": "viking://resources/new-project/",
    "description": "介面文件目錄"
  }'
```

**CLI**

```bash
ov mkdir viking://resources/new-project/
ov mkdir viking://resources/new-project/ --description "介面文件目錄"
```


**響應**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/new-project/"
  }
}
```

在大小寫不敏感的 `localfs` 上，建立僅大小寫不同的目錄可能命中已有目錄。例如已存在 `viking://resources/docs/` 時，`ov mkdir viking://resources/DOCS/` 可能作用到同一個底層目錄；大小寫敏感系統上二者是不同路徑。

---

### rm()

刪除檔案或目錄。遞迴刪除按 URI 範圍清理向量記錄，並向儲存後端發起一次遞迴刪除請求，無需在 Python 層遍歷檔案子樹。

`rm` 是冪等操作：刪除一個合法但不存在的 URI 仍會成功。
URI 格式非法、scheme 不支援，或使用 `temp`、`queue` 等內部作用域時返回 `INVALID_URI`。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | 要刪除的 Viking URI |
| wait | bool | 否 | False | 確認本次刪除任務完成 |
| timeout | float | 否 | None | 已廢棄：僅為相容舊請求保留，傳入值會被忽略；HTTP 超時使用客戶端配置 |
| recursive | bool | 否 | False | 遞迴刪除目錄 |


**Python SDK (HTTP)**

```python
# 刪除單個檔案
client.rm(uri="viking://resources/docs/old.md")

# 遞迴刪除目錄
client.rm(uri="viking://resources/old-project/", recursive=True)
```

**TypeScript SDK**

```typescript
await client.remove("viking://resources/docs/old.md");
```

**Go SDK**

```go
err := client.Remove(ctx, "viking://resources/old-project/", &openviking.RemoveOptions{
    Recursive: true,
})
if err != nil {
    return err
}
```

**HTTP API**

```
DELETE /api/v1/fs?uri={uri}&recursive={bool}
```

```bash
# 刪除單個檔案
curl -X DELETE "http://localhost:1933/api/v1/fs?uri=viking://resources/docs/old.md" \
  -H "X-API-Key: your-key"

# 遞迴刪除目錄
curl -X DELETE "http://localhost:1933/api/v1/fs?uri=viking://resources/old-project/&recursive=true" \
  -H "X-API-Key: your-key"
```

**CLI**

```bash
ov rm viking://resources/old.md [--recursive]
```


**響應（單個檔案）**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/docs/old.md"
  }
}
```

**響應（遞迴刪除）**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/old-project/",
    "estimated_deleted_count": 42
  }
}
```

`estimated_deleted_count` 表示已提交刪除的向量記錄數量。一個檔案或目錄可以對應多條記錄，未索引內容不計入數量；該數量不保證向量索引立即可見。CLI 會在輸出中顯示此數量。

刪除資源後，已有記憶會保留原有內容和 `resource_refs`，HTTP 響應不再包含 `memory_cleanup`。

在大小寫不敏感的 `localfs` 上，大小寫別名可能影響刪除目標。例如真實檔案是 `viking://resources/bob-private/private.md`，執行 `ov rm viking://resources/BOB-PRIVATE/private.md` 可能刪除同一個檔案；大小寫敏感系統上，別名目標不存在時該冪等刪除仍會成功，但不會刪除真實檔案。

---

### cp()

把檔案或目錄複製到新的 Viking URI，源內容保持不變。源 URI 下已有的向量記錄會同步複製並改寫為目標 URI，因此無需重新解析複製內容，也無需重新執行檔案級 VLM 或 embedding。

目標父目錄必須已經存在。目標檔案存在時直接覆蓋；目標目錄存在時遞迴合併，保留目標獨有檔案。`to_uri` 就是實際目標位置，不額外追加源目錄名；檔案與目錄型別衝突時拒絕。複製目錄時必須設定 `recursive=true`（CLI 中使用 `-r`）。源、目標不能相同或互為祖先與後代。覆蓋時保留目標原有訪問許可權；新目標繼承目標父級許可權。

檔案使用源、目標雙 Exact Lock，目錄使用雙 Tree Lock，不鎖父目錄整樹。複製失敗可能保留部分目標；向量複製失敗時嘗試清理目標向量和目標資料。舊目標不備份，合併後發生向量失敗可能刪除整個目標目錄，包括其原有內容；該操作不是原子事務。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| from_uri | str | 是 | - | 源 Viking URI |
| to_uri | str | 是 | - | 目標 Viking URI，必須包含新的檔名或目錄名 |
| recursive | bool | 否 | False | 源為目錄時必須設為 `true` |

**HTTP API**

```
POST /api/v1/fs/cp
```

```bash
# 複製單個檔案
curl -X POST http://localhost:1933/api/v1/fs/cp \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "from_uri": "viking://resources/docs/guide.md",
    "to_uri": "viking://resources/archive/guide-copy.md",
    "recursive": false
  }'

# 遞迴複製目錄
curl -X POST http://localhost:1933/api/v1/fs/cp \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "from_uri": "viking://resources/docs",
    "to_uri": "viking://resources/docs-backup",
    "recursive": true
  }'
```

**CLI**

```bash
# 複製單個檔案
ov cp viking://resources/docs/guide.md viking://resources/archive/guide-copy.md

# 遞迴複製目錄
ov cp -r viking://resources/docs viking://resources/docs-backup
```

**響應**

```json
{
  "status": "ok",
  "result": {
    "operation_id": "61ec2a80bf5f46a28aa3497fbdcb56dd",
    "operation": "copy",
    "from": "viking://resources/docs/guide.md",
    "to": "viking://resources/archive/guide-copy.md",
    "recursive": false,
    "phase": "completed",
    "files_created": 1,
    "vectors": {
      "scanned": 3,
      "written": 3,
      "deleted": 0,
      "restored": 0,
      "batches": 1
    },
    "semantic_root_uri": "viking://resources/archive",
    "semantic_status": "queued"
  }
}
```

`semantic_status: "queued"` 表示複製已經提交，目標父目錄的 overview 和 abstract 將根據目標目錄中已有的摘要非同步重建，介面不會等待重新整理完成。若語義重新整理入隊失敗，響應可能包含 `semantic_status: "failed"` 和 `semantic_error`；已經完成的檔案和向量複製不會因此回滾。

常見錯誤包括：源或目標父目錄不存在時返回 `NOT_FOUND`；路徑鎖繁忙時返回 `CONFLICT`；複製或刪除目錄但未設定 `recursive=true`、對檔案執行目錄操作、源和目標關係非法或型別衝突時返回 `INVALID_ARGUMENT`（HTTP 400）。

在大小寫不敏感的 `localfs` 上，`from_uri` 和 `to_uri` 都可能受大小寫別名影響。例如 `ov cp viking://resources/BOB-PRIVATE/private.md viking://resources/archive/copy.md` 可能從真實的 `bob-private/private.md` 複製；`to_uri` 僅大小寫不同也可能覆蓋已有目標。大小寫敏感系統上，大小寫不同的源不存在時返回 `NOT_FOUND`，大小寫不同的目標按獨立路徑處理。

---

### mv()

移動檔案或目錄。目標檔案存在時覆蓋，目標目錄存在時遞迴合併並保留目標獨有內容；`to_uri` 為實際目標位置，不追加源目錄名。檔案與目錄型別衝突、源目標相同或互相包含時拒絕。

檔案使用雙 Exact Lock，目錄使用源、目標雙 Tree Lock，不鎖父目錄整樹。執行順序為複製目標、遷移向量、刪除源。複製失敗不統一清理部分目標；向量遷移或 ACL 更新失敗時嘗試恢復源向量並刪除目標；最後刪除源失敗時保留目標與殘餘源，不重建源。舊目標不備份，合併目標可能在回滾清理中被整體刪除，因此不保證失敗後恢復原狀。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| from_uri | str | 是 | - | 源 Viking URI |
| to_uri | str | 是 | - | 目標 Viking URI |


**Python SDK (HTTP)**

```python
client.mv(
    from_uri="viking://resources/old-name/",
    to_uri="viking://resources/new-name/",
)
```

**TypeScript SDK**

```typescript
await client.move(
  "viking://resources/docs/old.md",
  "viking://resources/docs/new.md",
);
```

**Go SDK**

```go
if err := client.Move(ctx, "viking://resources/old-name/", "viking://resources/new-name/"); err != nil {
    return err
}
```

**HTTP API**

```
POST /api/v1/fs/mv
```

```bash
curl -X POST http://localhost:1933/api/v1/fs/mv \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "from_uri": "viking://resources/old-name/",
    "to_uri": "viking://resources/new-name/"
  }'
```

**CLI**

```bash
ov mv viking://resources/old-name/ viking://resources/new-name/
```


**響應**

```json
{
  "status": "ok",
  "result": {
    "from": "viking://resources/old-name/",
    "to": "viking://resources/new-name/"
  }
}
```

在大小寫不敏感的 `localfs` 上，`from_uri` 和 `to_uri` 都可能受大小寫別名影響。例如 `ov mv viking://resources/BOB-PRIVATE/private.md viking://resources/archive/private.md` 可能移動真實的 `bob-private/private.md`；`to_uri` 僅大小寫不同也可能覆蓋或合併已有目標。大小寫敏感系統上，大小寫不同的源不存在時返回 `NOT_FOUND`，大小寫不同的目標按獨立路徑處理。

<a id="grep"></a><a id="glob"></a>

<a id="export_ovpack"></a><a id="import_ovpack"></a><a id="backup_ovpack"></a><a id="restore_ovpack"></a>

## 相關文件

- [Viking URI](../concepts/04-viking-uri.md) - URI 規範
- [Context Layers](../concepts/03-context-layers.md) - L0/L1/L2
- [Resources](02-resources.md) - 資源管理
