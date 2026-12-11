# 內容

內容 API 負責讀取 L0/L1/L2 內容、寫入文本，以及維護內容對應的語義和向量索引。

## API 參考

### abstract()

讀取目標物件的摘要：目錄返回 `.abstract.md` 中的 L0 摘要，不包括 OKF 檔案頭；檔案返回向量庫 L2 記錄中已儲存的 `abstract`，不讀取正文或現場生成摘要。目錄摘要的預設字元上限為 256；字元數不等於 token 數。

檔案 URI 返回檔案自身的摘要，不再回退到父目錄。已索引檔案的摘要為空或未設定時返回空字串；檔案不存在或沒有 L2 索引記錄時返回 `NOT_FOUND`。檔案摘要可能滯後於當前正文。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | 檔案或目錄的 Viking URI |


**Python SDK**

```python
abstract = client.abstract(uri="viking://resources/docs/")
print(f"Abstract: {abstract}")
# Output: "Documentation for the project API, covering authentication, endpoints..."
```

**TypeScript SDK**

```typescript
const abstract = await client.abstract("viking://resources/docs/");
console.log(abstract);
```

**Go SDK**

```go
abstract, err := client.Abstract(ctx, "viking://resources/docs/")
if err != nil {
    return err
}
fmt.Println(abstract)
```

**HTTP API**

```
GET /api/v1/content/abstract?uri={uri}
```

```bash
curl -X GET "http://localhost:1933/api/v1/content/abstract?uri=viking://resources/docs/" \
  -H "X-API-Key: your-key"
```

**CLI**

```bash
ov abstract viking://resources/docs/
ov abstract viking://resources/docs/report.md
```


**響應**

```json
{
  "status": "ok",
  "result": "Documentation for the project API, covering authentication, endpoints..."
}
```

---

### overview()

讀取 L1 概覽，適用於目錄，不包括 okf 檔案頭。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | Viking URI（必須是目錄） |


**Python SDK**

```python
overview = client.overview(uri="viking://resources/docs/")
print(f"Overview:\n{overview}")
```

**TypeScript SDK**

```typescript
const overview = await client.overview("viking://resources/docs/");
console.log(overview);
```

**Go SDK**

```go
overview, err := client.Overview(ctx, "viking://resources/docs/")
if err != nil {
    return err
}
fmt.Println(overview)
```

**HTTP API**

```
GET /api/v1/content/overview?uri={uri}
```

```bash
curl -X GET "http://localhost:1933/api/v1/content/overview?uri=viking://resources/docs/" \
  -H "X-API-Key: your-key"
```

**CLI**

```bash
ov overview viking://resources/docs/
```


**響應**

```json
{
  "status": "ok",
  "result": "## docs/\n\nContains API documentation and guides..."
}
```

---

### read()

讀取 L0/L1/L2 檔案完整文本內容。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | Viking URI（如 `viking://resources/docs/api.md`）或 32 字元十六進位制向量記錄 `id`（由 `stat()` 返回） |
| offset | int | 否 | 0 | 起始行號（0 開始） |
| limit | int | 否 | -1 | 讀取的行數，`-1` 表示讀到結尾 |
| with_meta | bool | 否 | false | 讀取包含 `timestamp_version` 的儲存元資訊；Python 用 `with_meta`，TypeScript 用 `withMeta`，Go 用 `ReadMeta()`，CLI 用 `--with-meta` |
| raw | bool | 否 | false | 跳過預設脫敏和 MEMORY_FIELDS 過濾，並按 Privacy 配置還原 Skill、Session 佔位符；即時上下文節點只返回已儲存的定義，不執行工具。Python 中使用 `client.read_raw(uri)`。 |

**說明**

- 完整讀取即時上下文（`raw=false`、`offset=0`、`limit=-1`）時，返回節點定義和正文指引，並在 `## Live Result` 下追加工具執行結果；分頁讀取不執行工具。
- `read()` 只接受檔案 URI。傳入已存在的目錄時返回 `INVALID_ARGUMENT`（HTTP `400`）。HTTP 響應的 `details` 包含 `expected: "file"`、`actual: "directory"` 和目標 `resource` URI，客戶端可據此改用目錄列表介面，無需解析錯誤訊息。
- `read()`（含 `raw=true`）會按常見二進位制拓展名攔截二進位制檔案（圖片、音影片、PDF、Office 文件、壓縮包、執行檔等），返回 `INVALID_ARGUMENT`（HTTP `400`）與 `details: {"resource": "<uri>", "expected": "text", "actual": "binary"}`，並提示改用 `GET /api/v1/content/download` 或 `ov get` 下載原檔案。文本格式（如 `.svg` 和 `.ts`）不受影響。
- 除 Viking URI 外，還可以傳入 `stat()` 返回的 32 字元十六進位制檔案 `id`。服務端通過向量索引查詢對應 URI 並執行相同的許可權校驗。由於索引是非同步生成的，新返回的 ID 可能暫時無法解析；對應向量記錄被刪除後，按 ID 查詢也會失敗。這兩種情況下，服務端都會返回 `NOT_FOUND`，並提示資料可能尚未索引或已經刪除。
- 公開 URI 引數接受 `resources`、`user` 和 `agent` 作用域。訪問 session 檔案時，使用 `viking://user/{user_id}/sessions/{session_id}/messages.jsonl`，或表示當前使用者的 `viking://~/sessions/{session_id}/messages.jsonl`。舊的 `viking://session/...` 以及 `temp`、`queue` 等內部作用域會返回 `INVALID_URI`。
- 敏感資訊的處理：預設讀取（`raw=false`）保留已有佔位符，並按 `privacy.mode` 對殘留的已登記明文脫敏；普通檔案僅在 `auto_strict` 下自動脫敏。當 `raw=true` 時，跳過自動脫敏，並在 `privacy.restore=true` 時自動還原 Skill、Session 中的佔位符（隻影響返回內容，不修改儲存檔案），詳見[隱私配置](../concepts/13-privacy.md)。

**Python SDK**

```python
content = client.read(uri="viking://resources/docs/api.md")
print(f"Content:\n{content}")
```

**TypeScript SDK**

```typescript
const content = await client.read("viking://resources/docs/api.md", 0, -1);
console.log(content);
```

**Go SDK**

```go
content, err := client.Read(ctx, "viking://resources/docs/api.md", 0, -1)
if err != nil {
    return err
}
fmt.Println(content)
```

**HTTP API**

```
GET /api/v1/content/read?uri={uri}
```

```bash
curl -X GET "http://localhost:1933/api/v1/content/read?uri=viking://resources/docs/api.md" \
  -H "X-API-Key: your-key"
```

**CLI**

```bash
ov read viking://resources/docs/api.md
ov read viking://resources/docs/api.md --with-meta -o json
ov write viking://resources/docs/api.md --content "Updated." --expected-timestamp-version 1796601600123
```


**響應**

```json
{
  "status": "ok",
  "result": "# API Documentation\n\nFull content of the file..."
}
```

HTTP 返回新增 `meta`（預設 `null`）；`with_meta=true` 時先繞過快取 stat，再讀取正文，返回 `{"timestamp_version":1796601600123}`。普通讀取不增加版本 stat；按行擷取和 Privacy 投影保留版本，即時 MCP 輸出或版本不可用時為 `null`。
Python/TypeScript 的 `read()` 預設仍返回字串；`with_meta=True` / `withMeta: true` 返回 `{content, meta}`，版本分別為 `meta["timestamp_version"]` / `meta.timestampVersion`。Go 使用 `ReadMeta()` 的 `Meta.TimestampVersion`。
版本由底層修改時間派生為 Unix 毫秒整數，`modTime` 不變。S3 保留秒級精度；讀取不鎖定寫入，版本不是唯一修訂號，後設資料和正文也不是原子快照。需要位元組一致性時可在批次寫入中同時使用 `expected_sha256`。

---

### write()

寫入檔案，並自動重新整理相關語義與向量。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | 要寫入的檔案 URI |
| content | str | 是 | - | 要寫入的新內容 |
| mode | str | 否 | `replace` | `replace` 覆蓋已有檔案、缺失時建立；`append` 追加已有檔案、缺失時建立；`create` 是 `replace` 的相容別名 |
| wait | bool | 否 | `false` | 是否等待後臺語義/向量重新整理完成 |
| use_snapshot | bool | 否 | `false` | 在內容鎖內為寫入檔案儲存快照|
| defer_processing | bool | 否 | `false` | 對支援索引的名稱空間，只儲存正文，不派發語義或向量處理；FILE_ONLY 處理行為不變 |
| timeout | float | 否 | None | 已廢棄：僅為相容舊請求保留，傳入值會被忽略；HTTP 超時使用客戶端配置 |
| tags | string[] | 否 | 未設定 | 寫入檔案的顯式檢索標籤，例如 `["team=search", "env=prod"]` |
| tag_mode | string | 否 | `replace` | 標籤更新方式：`replace` 覆蓋、`append` 按 key 合併、`clear` 清空已有標籤且不要求傳 `tags` |
| resolve_conflicts | bool | 否 | false | 解決衝突 |
| expected_timestamp_version | integer | 否 | None | 寫入前要求版本匹配帶版本讀取返回的時間戳版本 |

**說明**

- `expected_timestamp_version` 在寫鎖內通過繞過快取的後端 stat 校驗。版本變化或檔案目標缺失時返回 `CONFLICT`（HTTP 409），不會寫正文、快照或索引任務。不傳或 `null` 時保持原有邏輯；`0` 是有效版本。空字串、數字字串、布林值、浮點數和負數均會被拒絕。
- 時間戳 CAS 失敗的 `details` 包含 `conflict_type="timestamp_version_mismatch"`、`expected_timestamp_version` 和 `actual_timestamp_version`（目標缺失或版本不可用時為 null）。批次返回的 `conflicts` 也保留這些資訊。
- CacheFS 查詢元資訊在 `v2` 快取名稱空間中保留毫秒精度。滾動升級期間，舊寫入節點只會使 `v1` 快取失效，因此應繞過查詢快取，直到所有寫入節點均使用 `v2`。配置了 TTL 的舊快取會過期；無過期時間的舊快取及舊索引需要在升級完成後單獨清理。
- 已安裝 Skill 的檔案通過 Skill 專用介面修改，包括包內 `resources/` 和 `memories/` 目錄下的檔案。此規則適用於 `wait` 和 `defer_processing` 的全部組合。
- `replace`、`append` 和作為相容別名的 `create` 都會在目標缺失時建立檔案；`append` 會以傳入內容作為新檔案的初始內容，其他情況下 `create` 與 `replace` 完全相同。目錄目標在比較時間戳版本之前返回 `INVALID_ARGUMENT`（HTTP 400）。
- 使用任意模式建立缺失檔案時，都只允許以下文本類副檔名：`.md`、`.txt`、`.json`、`.yaml`、`.yml`、`.toml`、`.py`、`.js`、`.ts`。所有寫入模式都會自動建立父目錄。
- 已存在的 `.abstract.md` / `.overview.md` 可以修改正文，但不能通過公共 API 建立；只提交正文時會保留現有 OKF metadata，提交完整 OKF 時 metadata 必須與存量值一致。未知 metadata 欄位會靜默丟棄。sidecar 正文寫入只重建該目錄實際存在的 L0/L1 向量，不觸發語義重新生成。
- 只有 `wait=false` 且 `defer_processing=false` 時，單檔案寫入才會登記檔案寫入任務。介面儲存正文後返回任務編號 `task_id`。
- 設定 `wait=true` 後，介面在本次請求內儲存檔案、生成該檔案的摘要並更新搜尋索引，完成後返回。目錄摘要沿用原有的累計變化閾值。達到閾值時，介面將父目錄重新整理作為獨立任務提交到語義佇列。入隊後即可返回，由後臺更新目錄摘要。
- `defer_processing=true` 優先於 `wait`。介面只儲存正文，並在指定 `use_snapshot=true` 時在同一寫鎖內儲存快照。支援索引的目錄會返回 `semantic_status=deferred` 和 `vector_status=deferred`。需要通過搜尋找到新內容時，可執行 `reindex()`。推遲處理不能與實際生效的標籤或訪問許可權更新、`resolve_conflicts=true` 合用。
- 兩種直接寫入方式都省略 `task_id`。`viking://system/` 等只儲存檔案的目錄會將兩項索引狀態都標記為 `skipped`，此類目錄不支援重建索引。
- 可通過 `processing_mode` 選擇要執行的索引工作。介面會拒絕已經移除的 `regenerate_semantics` 和 `revectorize` 引數。
- 如果正文已儲存，隨後重新整理檔案自身的索引失敗，介面會返回錯誤，已寫入的正文仍可讀取。
- 提供非空 `tags` 時，標籤會在該檔案首次向量 upsert 時寫入，而非在處理完成後再單獨更新。省略 `tags`，或顯式傳 `tags: []` 配合 `tag_mode: "replace"`，都不會修改已有標籤。使用 `tag_mode: "clear"` 可清空全部已有標籤，且 `clear` 會忽略同時傳入的標籤值。
- `resolve_conflicts=true` 表示編輯目的是進行衝突解決。


**Python SDK**

```python
result = client.write(
    uri="viking://resources/docs/api.md",
    content="# Updated API\n\nFresh content.",
    mode="replace",
    options={"tags": ["team=search", "env=prod"], "tag_mode": "replace"},
)
print(result["root_uri"])
```

**TypeScript SDK**

```typescript
await client.write("viking://resources/docs/new.md", "# New document\n", {
  tags: ["team=search", "env=prod"],
  tagMode: "replace",
});
```

**Go SDK**

```go
result, err := client.Write(
    ctx,
    "viking://resources/docs/api.md",
    "# Updated API\n\nFresh content.",
    &openviking.WriteOptions{
        Mode: "replace",
        Tags: []string{"team=search", "env=prod"},
        TagMode: "replace",
    },
)
if err != nil {
    return err
}
fmt.Println(result["root_uri"])
```

**HTTP API**

```
POST /api/v1/content/write
```

```bash
curl -X POST "http://localhost:1933/api/v1/content/write" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "uri": "viking://resources/docs/api.md",
    "content": "# Updated API\n\nFresh content.",
    "mode": "replace",
    "tags": ["team=search", "env=prod"],
    "tag_mode": "replace"
  }'
```

**CLI**

```bash
ov write viking://resources/docs/api.md \
  --content $'# Updated API\n\nFresh content.' \
  --tags team=search,env=prod \
  --tag-mode replace
```


**`wait=true` 且重新整理完成時的響應**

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
    "semantic_status": "complete",
    "vector_status": "complete",
    "queue_status": null
  }
}
```

---

### batch_write()

在一個 Resource 或 Memory 目錄下寫入多個檔案；全部寫完後，再統一重新整理一次受影響的語義與向量索引。

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| `root_uri` | string | 是 | - | 包含所有寫入目標的已存在 Resource 或 Memory 目錄 |
| `operations` | array | 是 | - | 要校驗並執行的檔案寫入 |
| `wait` | boolean | 否 | `true` | 是否等待語義/向量重新整理 |
| `use_snapshot` | boolean | 否 | `false` | 釋放內容鎖前，將成功寫入的檔案合併儲存為一個快照 |
| timeout | float | 否 | None | 已廢棄：僅為相容舊請求保留，傳入值會被忽略；HTTP 超時使用客戶端配置 |
| `telemetry` | boolean/object | 否 | `false` | 是否返回操作遙測資訊 |
| `processing_mode` | string | 否 | `semantic_and_vectors` | 整批統一的處理模式：`semantic_and_vectors` 或 `vectors_only` |
| `defer_processing` | boolean | 否 | `false` | 對支援索引的名稱空間，只儲存檔案，不派發語義和向量處理；後處理由呼叫方安排。FILE_ONLY 處理行為不變 |
| `skip_conflicts` | boolean | 否 | `false` | 保留 revision 或存在性校驗衝突的目標，返回衝突詳情，同時繼續執行相容的 operation |

每個 operation 包含：

| 欄位 | 型別 | 必填 | 說明 |
|------|------|------|------|
| `uri` | string | 是 | 位於 `root_uri` 下的目標檔案 URI |
| `content` | string | 條件必填 | UTF-8 文本；與 `content_base64` 必須且只能提供一個 |
| `content_base64` | string | 條件必填 | Base64 編碼的位元組；Memory 目標不支援 |
| `mode` | string | 否 | `replace`（預設）、`append`、`create` 或 `upsert` |
| `expected_sha256` | string | 否 | 要求已有檔案位元組匹配指定的小寫 SHA-256 digest |
| `expected_timestamp_version` | integer | 否 | 在批次鎖內、任何寫入之前校驗檔案時間戳版本；不傳或 `null` 時不校驗，否則必須為非負整數 |
| `if_absent` | boolean | 否 | 僅在目標不存在時建立；不能與 `expected_sha256`、`expected_timestamp_version` 或 `append` 同時使用 |
| `resolve_conflicts` | boolean | 否 | 將這次替換標記為對已有 Resource Markdown 的人工衝突解決 |
| `tags` | string[] | 否 | - | 該檔案的顯式檢索標籤 |
| `tag_mode` | string | 否 | `replace` | 該檔案標籤寫入方式：`replace`、`append` 或 `clear` |
| `acl` | object | 否 | - | 該檔案的直接 ACL；需要該檔案的 manage 許可權 |

**說明**

- 不設定 operation 數量、單檔案大小或總內容大小的應用層上限。
- 所有目標必須是 `root_uri` 下的檔案、屬於同一 context type，且 canonical URI 不能重複。
- Resource 目標允許任意安全副檔名；Memory 目標仍使用文本副檔名白名單，且不接受二進位制內容。
- `create`、`replace`、`upsert` 是“寫成請求最終正文”的相容寫法：檔案存在時覆蓋，缺失時建立。`append` 在檔案存在時追加，檔案缺失時以請求正文建立檔案。
- `processing_mode` 對整個 batch 生效，不能在不同 operation 中混用語義模式；`vectors_only` 不重新整理父目錄語義，只維護變化檔案的向量。
- `tags`、`tag_mode` 與 `acl` 按 operation 生效；tags 會隨該檔案首次向量 upsert 寫入，`clear` 不要求傳 `tags` 並會忽略同時傳入的標籤值。
- `expected_sha256` 和 `if_absent` 會在整批目標鎖持有期間校驗。設定 `skip_conflicts=true` 後，校驗失敗的目標會進入 `conflicts` 且不會被覆蓋；許可權、傳輸和實際寫入失敗仍然報錯。
- `expected_timestamp_version` 使用相同的衝突處理方式，整批校驗完成後才開始寫入；可與 `expected_sha256` 合用，要求兩項校驗都通過。
- 目錄目標在比較時間戳版本之前識別：預設返回 `INVALID_ARGUMENT`；設定 `skip_conflicts=true` 後記錄目錄衝突並跳過該 operation。
- `resolve_conflicts=true` 會比較新舊 Markdown、保留衝突歷史，並更新 `has_conflict` 與 `conflict_num` 標籤。它對 `replace` 及其相容別名 `create` 生效，只接受文本正文，且不能與 `defer_processing` 同時使用；目標不存在、不是 Resource Markdown，或 mode 為 `append` / `upsert` 時仍按普通寫入處理。
- 整批先獲取所有目標檔案的精確鎖，再校驗並寫入。同一目錄下不同檔案的寫入可以並行，同一檔案的寫入以及父目錄刪除、移動仍會衝突。檔案鎖保護批次寫入及其關聯的處理，目錄重新整理另行執行。
- 批次寫入按直接父目錄安排獨立重新整理。同一批對同一父目錄的變更合計一次提交。父目錄重新整理沿用 `write()` 的規則。
- 底層 I/O 中途失敗時，本批次較早完成的寫入仍可能已經可見。
- 已存在的 `.abstract.md` / `.overview.md` 可以 replace 或 append；系統會保留並校驗受保護的 OKF metadata，並只重建對應目錄實際存在的 L0/L1 向量。
- `semantic_status` 和 `vector_status` 表達此次批次寫入所跟蹤的語義和向量工作。父目錄重新整理在獨立的後臺任務中完成。
- 每個成功請求都會建立一個持久化 `content_batch_write` Task。未啟用延遲處理時，會向 QueueFS 的 `ContentWrite` 佇列寫入一條根訊息；預設 SQLite QueueFS 會持久化該訊息，顯式配置 `backend=memory` 時程序退出後不保留。`wait=false` 在入隊後返回 `task_id`，`wait=true` 等待 Task 終態並移除 `task_id`。
- 對支援索引的名稱空間，設定 `defer_processing=true` 後不會產生 `ContentWrite`、`Semantic` 或 `Embedding` QueueFS 訊息；正文提交後 Task 會被直接完成。`wait=false` 返回已經處於終態的 `task_id`，`wait=true` 讀取相同終態結果並移除 `task_id`。同時設定 `use_snapshot=true` 時，會在 Task 完成前為成功寫入的檔案生成一次快照。呼叫方需另行安排後處理，例如執行 `reindex()`；該模式拒絕實際的 tags/ACL 更新及 `resolve_conflicts=true`。
- FILE_ONLY 批寫在 `defer_processing` 為 true 或 false 時都保持原有行為：語義/向量狀態為 `skipped`，仍通過一條 `ContentWrite` 根訊息完成 Task，不執行索引處理。`wait=false` 在入隊後返回，`wait=true` 等待該 Task 完成。名稱空間及引數校驗仍然生效，FILE_ONLY 目標不支援 reindex。
- 若正文已提交但非同步重新整理入隊失敗，正文不會回滾。可使用相同最終正文通過 `replace`、`create` 或 `upsert` 重寫；不要直接重放已經成功過的 `append`，否則會重複追加。

**Python SDK**

```python
result = client.batch_write(
    root_uri="viking://resources/wiki",
    operations=[
        {
            "uri": "viking://resources/wiki/new.md",
            "content": "# 新頁面\n",
            "mode": "upsert",
        },
        {
            "uri": "viking://resources/wiki/existing.md",
            "content": "# 更新後的頁面\n",
            "mode": "replace",
            "resolve_conflicts": True,
        },
    ],
    wait=True,
)
```

**TypeScript SDK**

```typescript
const result = await client.batchWrite("viking://resources/wiki", [
  {
    uri: "viking://resources/wiki/new.md",
    content: "# New page\n",
    mode: "upsert",
  },
]);
console.log(result);
```

**Go SDK**

```go
content := "# New page\n"
result, err := client.BatchWrite(ctx, "viking://resources/wiki", []openviking.BatchWriteOperation{
    {URI: "viking://resources/wiki/new.md", Content: &content, Mode: "upsert"},
}, nil)
if err != nil {
    return err
}
fmt.Println(result)
```

**HTTP API**

```
POST /api/v1/content/batch-write
```

```bash
curl -X POST http://localhost:1933/api/v1/content/batch-write \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "root_uri": "viking://resources/wiki",
    "operations": [
      {
        "uri": "viking://resources/wiki/new.md",
        "content": "# 新頁面\n",
        "mode": "upsert"
      }
    ],
    "wait": true
  }'
```

**`wait=true` 且重新整理完成時的響應**

```json
{
  "status": "ok",
  "result": {
    "root_uri": "viking://resources/wiki",
    "created": ["viking://resources/wiki/new.md"],
    "updated": [],
    "unchanged": [],
    "semantic_status": "complete",
    "vector_status": "complete",
    "queue_status": {
      "Semantic": {
        "processed": 1,
        "error_count": 0,
        "errors": []
      }
    }
  }
}
```

CLI 當前不直接提供批次寫入命令。

---

### download()

以原始位元組流下載檔案，適用於圖片、PDF 和其他非文本內容。響應使用 `application/octet-stream`，並通過 `Content-Disposition` 返回檔名。

| 引數 | 型別 | 必填 | 說明 |
|------|------|------|------|
| `uri` | string | 是 | 要下載的檔案 URI |

**Python SDK**

```python
from pathlib import Path

Path("logo.png").write_bytes(
    client.download_bytes("viking://resources/images/logo.png")
)
```

**TypeScript SDK**

```typescript
import { writeFile } from "node:fs/promises";

const bytes = await client.downloadBytes("viking://resources/images/logo.png");
await writeFile("logo.png", bytes);
```

**Go SDK**

```go
// Requires the os package.
data, err := client.DownloadBytes(ctx, "viking://resources/images/logo.png")
if err != nil {
    return err
}
if err := os.WriteFile("logo.png", data, 0600); err != nil {
    return err
}
```

**HTTP API**

```http
GET /api/v1/content/download?uri={uri}
```

```bash
curl --get http://localhost:1933/api/v1/content/download \
  -H "X-API-Key: your-key" \
  --data-urlencode "uri=viking://resources/images/logo.png" \
  --output logo.png
```

**CLI**

```bash
ov get viking://resources/images/logo.png ./logo.png
```

**響應**

成功時返回 HTTP `200` 和檔案原始位元組，不使用標準 JSON 響應包：

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename*=UTF-8''logo.png

<binary body>
```

`ov get <uri> <local-path>` 通過上述 HTTP API 下載檔案並寫入本地路徑。

---

### ensure_directory_index()

確保一個既有目錄的語義索引就緒，保留已有 L0/L1 內容和標籤。僅當 `.abstract.md` 和 `.overview.md` 都不存在時，使用 `fallback_abstract` 建立 L0。已有摘要保持不變，只補缺失索引，不呼叫 LLM。目標為檔案、namespace 不支援語義索引、摘要為空或格式損壞、無許可權時返回錯誤。

**Python SDK**

```python
result = client.ensure_directory_index(
    uri="viking://resources/project/",
    fallback_abstract="This is the compile generated folder",
    wait=True,
)
client.set_tags(
    uri="viking://resources/project/",
    tags=["compile_target=true"],
    mode="append",
    recursive=False,
)
```

TypeScript 對應 `client.ensureDirectoryIndex(uri, fallbackAbstract, { wait: true })`；Go 對應 `client.EnsureDirectoryIndex(ctx, uri, fallbackAbstract, nil)`，預設等待索引就緒。

**HTTP API**

```http
POST /api/v1/content/ensure_directory_index
Content-Type: application/json

{
  "uri": "viking://resources/project/",
  "fallback_abstract": "This is the compile generated folder",
  "wait": true
}
```

`uri` 和非空的 `fallback_abstract` 必填。`wait` 預設 `true`，返回時確認已有摘要對應的全部索引層可讀取。`wait=false` 時缺失索引進入佇列，結果包含 `task_id`；`indexed_levels` 只列出響應時已經可讀取的層。介面檢查目錄寫許可權，不處理子目錄。

**響應**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/project",
    "created_abstract": true,
    "indexed_levels": [0],
    "vector_status": "complete"
  }
}
```

---

### set_tags()

設定用於檢索過濾的顯式標籤。`replace` 替換已有標籤，`append` 按輸入順序執行 `k=v`、`k+=number`、`k-=number`，`clear` 清空已有標籤。算術操作使用有限十進位制數，key 不存在時按 0 處理，結果允許為負數；該過程是讀改寫，不保證併發原子性。對目錄設定 `recursive=true` 時會更新目錄下的檔案。

**Python SDK**

```python
result = client.set_tags(
    uri="viking://resources/project/",
    tags=["team=search", "env=prod"],
    mode="replace",
    recursive=True,
)

batch = client.batch_set_tags(
    ["viking://resources/project/a.md", "viking://resources/project/b.md"],
    ["used_count+=1"],
    mode="append",
)
```

**TypeScript SDK**

```typescript
const result = await client.setTags(
  "viking://resources/project/",
  ["team=search", "env=prod"],
  { mode: "replace", recursive: true },
);
const batch = await client.batchSetTags(
  ["viking://resources/project/a.md", "viking://resources/project/b.md"],
  ["used_count+=1"],
  { mode: "append" },
);
```

**Go SDK**

```go
result, err := client.SetTags(
    ctx,
    "viking://resources/project/",
    []string{"team=search", "env=prod"},
    &openviking.SetTagsOptions{Mode: "replace", Recursive: true},
)
batch, err := client.BatchSetTags(
    ctx,
    []string{"viking://resources/project/a.md", "viking://resources/project/b.md"},
    []string{"used_count+=1"},
    &openviking.SetTagsOptions{Mode: "append"},
)
```

**HTTP API**

```http
POST /api/v1/content/set_tags
POST /api/v1/content/batch_set_tags
Content-Type: application/json
```

```bash
curl -X POST http://localhost:1933/api/v1/content/set_tags \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{
    "uri":"viking://resources/project/",
    "tags":["team=search","env=prod"],
    "mode":"replace",
    "recursive":true
  }'
```

`POST /api/v1/fs/attrs/set_tags` 是等價相容路徑，當前 Python、TypeScript、Go SDK 和 CLI 使用該路徑。

批次介面接受 1～50 個 URI，返回 `items` 和 `failed`。目標沒有語義記錄時仍屬於成功項，`tags_updated=false`；只有真實異常進入 `failed`。

**CLI**

```bash
ov set-tags viking://resources/project/ \
  --tags team=search,env=prod \
  --mode replace \
  --recursive

ov attrs batch-set-tags \
  viking://resources/project/a.md viking://resources/project/b.md \
  --tags used_count+=1 --mode append
```

**響應**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/project/",
    "updated_uris": [
      "viking://resources/project/guide.md"
    ],
    "root_uri": "viking://resources/project/",
    "context_type": "resource",
    "tags": [
      "team=search",
      "env=prod"
    ],
    "mode": "replace",
    "success_count": 1,
    "skipped_count": 0,
    "failed_count": 0,
    "tags_updated": true
  }
}
```

`updated_uris` 是實際更新的語義記錄 URI；目錄遞迴更新時，`success_count`、`skipped_count` 和 `failed_count` 彙總各目標的處理結果。

---

### reindex()

對已經儲存在 OpenViking 中的現有內容，校驗並修復語義產物和/或向量索引。對於 resource 和 skill，reindex 會比較正式內容與已有向量記錄：缺失或過期的記錄會被重建，內容已不存在的孤兒向量會被刪除，狀態一致的記錄會被跳過。只有完整讀取兩邊狀態後才允許刪除；需要無條件重建現有內容時使用 `force=true`，但完整性檢查仍會執行。

這個介面面向已有的 `viking://...` 內容，不負責匯入新檔案。常規匯入請使用 [Resources](02-resources.md)。

**認證**

- `api_key` 模式下，共享區 `viking://resources/...` 需要 admin key；普通 user key 只能重建自己的 `viking://user/<user_id>/...`，也可以使用等價的 `viking://~/...` 家目錄別名。root key 不能訪問租戶級資料 API。
- Python HTTP client / CLI：使用當前認證身份發起請求

**引數**

| 引數 | 型別 | 必填 | 預設值 | 說明 |
|------|------|------|--------|------|
| uri | str | 是 | - | 要重新索引的 Viking URI |
| mode | str | 否 | `vectors_only` | 重建模式：`vectors_only` 或 `semantic_and_vectors` |
| wait | bool | 否 | `true` | 是否等待任務完成 |
| force | bool | 否 | `false` | 是否跳過內容指紋比較並強制重新處理範圍內全部 resource/skill 檔案和目錄 level |
| recursive | bool | 否 | `true` | 是否遞迴處理下級內容；resource/skill 的兩種重建模式都遵守該引數 |
| tags | list[str] | 否 | `null` | 寫入本次成功重建的全部向量記錄。省略或空陣列配合 `replace` 時保留已有 tags |
| tag_mode | str | 否 | `replace` | 標籤寫入模式：`replace`、`append` 或 `clear`；`clear` 不要求傳 `tags` 並清空已有標籤 |

HTTP 請求體會忽略未知欄位，便於客戶端與服務端在欄位演進期間相容。`uri` 可以使用其他 content API 支援的 OpenViking 路徑變數，服務端會先解析再校驗。

**支援的 URI 範圍**

- `viking://`
- `viking://user`
- `viking://user/<user_id>`
- `viking://resources`
- `viking://resources/...`
- `viking://user/<user_id>/memories/...`
- `viking://user/<user_id>/skills`
- `viking://user/<user_id>/skills/<skill_name>`

`reindex()` 不支援會話名稱空間。請求 `viking://session/...` 或
`viking://user/<user_id>/sessions/...` 會被拒絕；重建更大的 user 名稱空間時，
session 子樹會被跳過。

具體 user 根的 namespace reindex 會處理 `resources`、skill package、memory shard、peer 的 resources/memories，以及其他已索引的直屬檔案和自定義一級目錄。寬範圍操作使用分頁淺層發現，跳過 session、privacy、內部 settings 與儲存控制子樹。帶 actor-peer 檢視的請求應指定明確可見的內容目標，因為更大的 namespace 無法提供完整的正式內容檢視。

namespace 會結合正式內容和已有向量記錄發現目標，並按受支援的 URI 字首一次讀取、複用完整的輕量向量記錄清單，因此可以清理已經缺失的內容根。可重試錯誤或記錄數量變化最多觸發三次整份重讀；讀取不完整時不執行刪除。直接請求已經缺失的目標仍返回 `NOT_FOUND`，應從仍存在的父範圍或 namespace 清理其殘留向量；具體內容請求不會擴大到兄弟範圍。

memory 使用原檔案的 L2，不再生成虛擬 `#chunk_NNNN` 記錄。reindex 會清理全部孤兒記錄和歷史 chunk；顯式檔案請求也會清理自身舊 chunk。原 memory 檔案處理失敗時保留其已有 L2，名稱類似 chunk URI 的真實檔案也不會被誤刪。

memory 目錄 L0/L1 分別要求有效且非空的 `.abstract.md`/`.overview.md` 來源。確認來源缺失或為空時刪除該 level 的舊記錄；IO 或格式錯誤時保留舊記錄，增加 `failed_records` 並報告 warning。另一 level 與健康檔案繼續處理。

`semantic_and_vectors` 模式中，memory 目錄目標先清理孤兒記錄，再複用與 `add_resources` 相同的處理流程，並等待相關語義和向量任務完成。精確 memory 檔案目標只重建自身 L2 和清理歷史 chunk，不重新生成目錄語義。

**模式說明**

- `vectors_only`：比較當前內容指紋與向量記錄指紋，只重建缺失或過期的 L0/L1/L2；不會重寫 `.abstract.md` 和 `.overview.md`
- `semantic_and_vectors`：先修復語義產物，再更新對應的 L0/L1/L2 向量

對於 `resource` 和 `skill`，`semantic_and_vectors` 會重新整理目錄/檔案語義產物，包括 `.abstract.md` 和 `.overview.md`。對於 `memory`，它會重建當前已持久化 memory 子樹的語義和向量。

resource/skill 的兩種模式共用一次正式內容掃描和一次輕量向量記錄讀取。每個來源只讀取一次，並在後續處理中複用。`force=true` 會跳過指紋相等判斷並重新處理範圍內全部可用 level；完整性檢查仍然執行。

對 resource/skill 目錄設定 `recursive=false` 時，兩種模式都只處理目標目錄自身的 L0/L1。直接子項只用於聚合目標目錄，不會被掃描或重建。namespace 重建按子樹執行，使用目錄中已有的摘要和概覽補建名稱空間根目錄的 L0/L1，並要求 `recursive=true`。memory 仍使用原有 reindex 鏈路。

傳入非空 `tags` 時，標籤會隨 reindex 生成的向量記錄在同一次寫入中儲存，不會在完成後額外呼叫 `set_tags`。目錄或 namespace reindex 會把標籤應用到本次成功重建的目錄 L0/L1 和葉子 L2 記錄。`replace` 覆蓋已有標籤，`append` 按 key 合併；`replace` 配合空陣列時不修改已有標籤。`clear` 不要求傳 `tags`，會清空已有標籤；即使同時傳入標籤值也會忽略。

子樹 reindex 不是事務性操作。如果部分記錄因缺少語義來源或 embedding 失敗而未重建，只有成功寫入的記錄會更新標籤。

**Python SDK**

```python
result = client.reindex(
    uri="viking://resources",
    mode="vectors_only",
    wait=False,
    options={
        "tags": ["team=search", "env=prod"],
        "tag_mode": "replace",
    },
)
print(result)
```

```python
result = client.reindex(
    uri="viking://user/default/skills",
    mode="semantic_and_vectors",
    force=True,
    wait=False,
)
print(result["status"])
```

**TypeScript SDK**

```typescript
console.log(await client.reindex("viking://resources/docs/", {
  force: true,
  tags: ["team=search"],
  tagMode: "append",
}));
```

**Go SDK**

傳入非 `nil` 的 `ReindexOptions` 時，省略 `Wait` 使用 Go 的布林零值 `false`；
只有 `opts=nil` 時 SDK 才會應用 `wait=true` 的預設值。

```go
result, err := client.Reindex(ctx, "viking://resources", &openviking.ReindexOptions{
    Mode: "vectors_only",
    Force: true,
    Tags: []string{"team=search"},
    TagMode: "replace",
})
if err != nil {
    return err
}
fmt.Println(result["status"])
```

**HTTP API**

```
POST /api/v1/content/reindex
```

不存在 `/api/v1/maintenance/reindex` 端點。請使用 `/api/v1/content/reindex`。

```bash
curl -X POST http://localhost:1933/api/v1/content/reindex \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-admin-key" \
  -d '{
    "uri": "viking://resources",
    "mode": "vectors_only",
    "wait": false,
    "force": true,
    "tags": ["team=search", "env=prod"],
    "tag_mode": "replace"
  }'
```

**CLI**

```bash
ov reindex viking://resources --mode vectors_only \
  --force --tags team=search,env=prod --tag-mode replace
```

使用 `--tag-mode clear` 且無需傳 `--tags` 即可清空已有標籤：

```bash
ov reindex viking://resources --mode vectors_only --tag-mode clear
```

```bash
ov reindex viking://user/default/skills --mode semantic_and_vectors --wait false
```

**非同步響應（`wait=false`）**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources",
    "mode": "vectors_only",
    "object_type": "resource",
    "status": "accepted",
    "task_id": "task_xxx"
  }
}
```

使用返回的 task 查詢後臺任務：

```bash
curl -X GET http://localhost:1933/api/v1/tasks/task_xxx \
  -H "X-API-Key: your-admin-key"
```

Reindex 後臺任務的 `task_type` 為 `admin_reindex`，`resource_id` 等於請求中的 `uri`，也可以這樣列出：

```text
GET /api/v1/tasks?task_type=admin_reindex&resource_id=viking://resources
```

任務記錄持久化在 `/local/{account_id}/_system/tasks/{user_id}/{task_id}.json`，服務重啟後仍可查詢。

**結果欄位**

| 欄位 | 說明 |
|------|------|
| status | 同步完成時為 `completed`，後臺執行時為 `accepted` |
| uri | 解析路徑變數後的請求 URI |
| object_type | 推斷出的目標型別，例如 `resource`、`skill`、`memory`、`user_namespace`、`skill_namespace` 或 `global_namespace` |
| mode | 實際執行的 reindex 模式 |
| scanned_records | 被檢查的記錄或語義源數量 |
| rebuilt_records | 成功重建的向量記錄數量 |
| deleted_records | 已確認沒有對應內容並刪除的向量記錄數量 |
| unsupported_records | 因沒有可用向量來源而跳過的記錄數量 |
| failed_records | 重建失敗的記錄數量 |
| duration_ms | 同步執行耗時，單位毫秒 |
| warnings | 可恢復的單條記錄級 warning |
| task_id | 後臺任務 ID，僅 `wait=false` 時返回 |

**行為說明**

- Reindex 不會刪除整個向量集合；它覆蓋有效內容的向量記錄，並只刪除已確認沒有對應內容的記錄。
- 同一個 URI 和 owner 同時只能執行一個 reindex 任務。對同一目標的併發請求會返回 conflict。
- 對 resource 檔案，文本檔案在沒有 summary 時可以使用檔案正文；非文本檔案需要已生成的 summary 或已有向量記錄 fallback，否則會計為 unsupported。

**當前限制**

- Reindex 會使用當前系統中“儘可能可恢復”的輸入進行重建，不保證所有場景都能逐位元組回放歷史當時的 embedding 輸入。
- Memory 的 semantic reindex 基於當前已持久化的 memory 樹，不會重建最初按時間順序執行的記憶抽取流水線。

---

## 相關文件

- [檔案系統](03-filesystem.md) - 目錄與檔案操作
- [檢索](06-retrieval.md) - 語義搜尋與模式搜尋
- [後臺任務](17-tasks.md) - 跟蹤非同步 reindex 任務
