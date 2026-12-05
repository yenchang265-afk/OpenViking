# OVPack 匯入匯出

OVPack 是 OpenViking 的可恢復內容包格式，用來遷移或備份 `viking://` 下受支援的內容樹。
它儲存檔案內容、語義側邊檔案、可遷移的索引標量，以及可選的 dense 向量快照。

OVPack 不是裸 ZIP 複製，也不是可信釋出格式。匯入會校驗 manifest、檔案列表、目錄列表和
checksum，保證包內容沒有偏離 manifest；如果攻擊者能同時篡改檔案和 manifest，仍需要依賴
外部簽名、傳輸安全和訪問控制。

儲存加密不會加密匯出的備份包。匯出會經過透明解密層讀取檔案，再把明文內容寫入普通 ZIP 歸檔。應獨立保護 `.ovpack` 檔案的儲存和傳輸；拿到歸檔即可讀取內容，無需源儲存的金鑰。

## 支援範圍

普通 `export/import` 處理一個包根：

- `viking://resources/...`
- `viking://user/...`
- `viking://agent/...`

全量遷移使用單獨的 `backup/restore`，它會把支援的 scope root 一起打進備份包。這裡指名稱空間根，不表示內容對所有人公開：

- `viking://resources`
- 當前帳號下所有 `viking://user/{user_id}` 內容
- `viking://agent`

`backup/restore` 僅允許 ROOT 或 ADMIN 呼叫，並以帳號為邊界訪問所有使用者內容。備份包不包含
使用者帳號和服務端 API Key 登錄檔。使用者檔案仍屬於內容樹，包括可能存放外部憑證的 privacy 配置，因此需要保護歸檔。

Session 通過 user 名稱空間一起遷移，路徑為
`viking://user/{user_id}/sessions/{session_id}`。`viking://session/...`
別名不屬於 OVPack v3 的匯入/匯出 scope。

`temp`、`queue`、`upload`、鎖檔案、watch control 檔案、`.relations.json` 等內部或執行態資料
不屬於 OVPack 遷移範圍。

## 與主備儲存配合

V2 啟動會把當前 V1 primary 檔案匯入分割槽 metadata，並刪除 V1 sidecar。
匯入不會刪除 backup 中多餘的舊檔案。首次 V2 啟動前，應停服所有例項並建立
完整備份。

匯入開始後不支援原地回滾。要恢復 V1，必須恢復匯入前的完整備份。啟動後使用
普通檔案 API 驗證 primary 內容，並通過 Prometheus 指標觀察 backup lag。

更多說明見 [主備儲存指南](./13-multi-write-storage.md)。

## 快速開始

### 匯出和匯入資源目錄

```bash
ov export viking://resources/my-project ./exports/my-project.ovpack
ov import ./exports/my-project.ovpack viking://resources/imported/
```

匯入引數是目標父目錄，不是最終 root。假設包根名是 `my-project`，上面的匯入結果是：

```text
viking://resources/imported/my-project
```

需要替換已有 root 時，先備份目標，並確認允許刪除其整個子樹：

```bash
ov import ./exports/my-project.ovpack viking://resources/imported/ --on-conflict overwrite
```

### 匯出向量快照

預設匯出不儲存 dense 向量，匯入後由目標環境重新向量化：

```bash
ov export viking://resources/my-project ./exports/my-project.ovpack
ov import ./exports/my-project.ovpack viking://resources/imported/
```

如果確認匯出環境和匯入環境使用同一 embedding 配置，可以顯式匯出 dense 向量快照：

```bash
ov export viking://resources/my-project ./exports/my-project.ovpack --include-vectors
ov import ./exports/my-project.ovpack viking://resources/imported/ --vector-mode auto
```

`--vector-mode` 控制匯入時如何處理包內向量：

| 值 | 行為 |
| --- | --- |
| `auto` | 預設值。若包內有 dense 快照且 embedding 後設資料相容，則直接恢復；否則重新向量化。 |
| `recompute` | 忽略包內 dense 快照，始終重新向量化。 |
| `require` | 必須恢復相容 dense 快照；沒有快照、快照不完整、模型或維度不相容都會報錯。 |

相容性校驗會比較包內記錄的 embedding provider、model、input、query/document 引數和維度。
當前 OVPack 向量快照只支援純 dense 索引；如果底層向量索引的 `VectorIndex.IndexType` 是 hybrid，`--include-vectors` 會直接拒絕匯出。匯入到 hybrid index 環境時，`auto` 會重新向量化，`require` 會報錯。

匯出 dense 向量快照前，OpenViking 會先做資料一致性檢查。也就是檢查匯出範圍內按系統規則
應該進入向量索引的內容，是否已經有對應索引記錄。缺失時會拒絕匯出，避免生成不完整的
遷移包。

可以單獨呼叫一致性檢查來除錯當前資料狀態：

```bash
ov system consistency viking://resources/my-project
```

介面只返回摘要和最多 20 條缺失記錄，不返回完整 expected 列表。`--include-vectors`
匯出失敗時，錯誤 details 只攜帶 1 條缺失 key，避免錯誤日誌過大。

Python SDK：

```python
report = client.check_consistency(uri="viking://resources/my-project")
print(report["ok"], report["missing_records"])
```

Go SDK：

```go
report, err := client.CheckConsistency(ctx, "viking://resources/my-project")
if err != nil {
    return err
}
fmt.Println(report["ok"], report["missing_records"])
```

HTTP API：

```bash
curl -X POST http://localhost:1933/api/v1/system/consistency \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-admin-key" \
  -d '{"uri":"viking://resources/my-project"}'
```

### 全量備份和恢復

全量遷移不要用 `export viking://`；使用專門的備份包：

```bash
ov backup ./backups/openviking.ovpack
```

當匯出或備份資料超過單檔案上限（預設 `256MB`，可通過服務端 `pack.max_single_file_bytes` 配置）時，服務端會拒絕單檔案打包並提示使用多檔案分片模式。`export` 和 `backup` 均支援傳入 `--max-part-size` 輸出 OVPack v3 多檔案分片目錄（`manifest.json` + `part-0001.ovpack`…），單個大於閾值的業務檔案會獨佔一個分片：

```bash
# 多檔案分片匯出與備份（預設每片 256MB，也可指定如 128MB）
ov export viking://resources/my-project ./exports/my-project --max-part-size 256MB
ov backup ./backups/openviking --max-part-size 256MB

# 匯入與恢復自動識別單個 .ovpack 檔案或多檔案目錄 / manifest.json
ov import ./exports/my-project viking://resources/imported/
ov restore ./backups/openviking --on-conflict overwrite
```

備份包只能通過 `restore` 恢復，不能通過普通 `import` 匯入到任意父目錄。

備份是線上逐檔案讀取，不是同一時刻的原子快照。備份期間仍在變化的內容可能來自不同時間點；
需要嚴格一致性時，應由使用方在備份視窗暫停寫入。

API Key 模式下，新目標必須在恢復**之前**具備 account 和管理員身份。root key 可以建立這個身份，但不能呼叫租戶級 pack API。先將 `OPENVIKING_ROOT_API_KEY` 設定為目標 root key，再呼叫目標服務建立 account，並選擇一個不在備份包中的使用者 ID 作為恢復操作使用者：

```bash
curl -f -X POST http://localhost:1933/api/v1/admin/accounts \
  -H "X-API-Key: $OPENVIKING_ROOT_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"account_id": "acme", "admin_user_id": "restore-operator"}'
```

把返回的 `user_key` 作為 `api_key` 寫入專用的目標客戶端配置，例如 `restore.ovcli.conf`：

```json
{
  "url": "http://localhost:1933",
  "api_key": "<target-admin-user-key>"
}
```

建立 account 已會生成 scope 目錄。因此，即使新 account 還沒有業務資料，`fail` 也會拒絕恢復；使用不同的恢復操作使用者不能避開這個 scope 級檢查。確認目標**只有新建 account 的預置內容**後，再使用 `overwrite`：

```bash
OPENVIKING_CLI_CONFIG_FILE=./restore.ovcli.conf \
  ov restore ./backups/openviking.ovpack --on-conflict overwrite
```

如果目標 account 已存在，使用它的 admin key，不要重複建立。如果其中已有業務資料，不要直接照抄這條恢復命令：先暫停寫入、備份目標，並比對包內路徑和目標內容，明確允許覆蓋的內容，或使用獨立的乾淨目標。`overwrite` 會替換同路徑內容；檔案與目錄的型別衝突可能刪除已有子樹。`fail` 檢查 scope 根是否存在，不是逐檔案衝突預檢；`skip` 在 scope 已存在時跳過整次恢復。每次備份/恢復均以 account 為邊界；其他 account 需要使用對應身份分別處理。

恢復內容後，再按備份中的相同 `user_id` 註冊其餘使用者。使用者目錄已存在不代表使用者帳號已建立。目標會生成新 API Key，不會恢復源 key；切換客戶端前，應使用各目標使用者的 key 驗證讀取。

## Python SDK

跨部署遷移時，匯出和備份使用源端身份，匯入和恢復使用單獨配置的目標客戶端。下方全量恢復示例以已完成上述目標 account 初始化和覆蓋檢查為前提。佇列結束不證明索引重建成功，仍需檢查錯誤和一致性結果。

```python
from openviking_sdk import SyncHTTPClient


def migrate_project():
    client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
    client.initialize()
    try:
        client.export_ovpack(
            uri="viking://resources/my-project",
            to="./exports/my-project.ovpack",
            include_vectors=False,
        )

        imported_uri = client.import_ovpack(
            file_path="./exports/my-project.ovpack",
            parent="viking://resources/imported/",
            on_conflict="fail",
            vector_mode="auto",
        )
        print(imported_uri)
        print(client.wait_processed())
        print(client.check_consistency(uri=imported_uri))
    finally:
        client.close()
```

全量備份：

```python
client.backup_ovpack(
    to="./backups/openviking.ovpack",
    include_vectors=True,
)
client.restore_ovpack(
    file_path="./backups/openviking.ovpack",
    on_conflict="overwrite",
    vector_mode="auto",
)
```

## Go SDK

```go
outPath, err := client.ExportOVPack(
    ctx,
    "viking://resources/my-project",
    "./exports/my-project.ovpack",
    &openviking.PackOptions{IncludeVectors: false},
)
if err != nil {
    return err
}

importedURI, err := client.ImportOVPack(
    ctx,
    outPath,
    "viking://resources/imported/",
    &openviking.ImportPackOptions{
        OnConflict: "fail",
        VectorMode: "auto",
    },
)
if err != nil {
    return err
}
fmt.Println(importedURI)
```

全量備份：

```go
backupPath, err := client.BackupOVPack(
    ctx,
    "./backups/openviking.ovpack",
    &openviking.PackOptions{IncludeVectors: true},
)
if err != nil {
    return err
}

restoredURI, err := client.RestoreOVPack(
    ctx,
    backupPath,
    &openviking.ImportPackOptions{
        OnConflict: "overwrite",
        VectorMode: "auto",
    },
)
if err != nil {
    return err
}
fmt.Println(restoredURI)
```

## HTTP API

HTTP 匯出介面直接返回檔案流；HTTP 匯入和恢復必須先上傳本地 `.ovpack`，再用
`temp_file_id` 呼叫 pack 介面。

匯出：

```bash
curl -f -X POST http://localhost:1933/api/v1/pack/export \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-admin-key" \
  -d '{"uri":"viking://resources/my-project","include_vectors":false}' \
  --output my-project.ovpack
```

匯入：

```bash
TEMP_FILE_ID=$(
  curl -fsS -X POST http://localhost:1933/api/v1/resources/temp_upload \
    -H "X-API-Key: your-admin-key" \
    -F "file=@./exports/my-project.ovpack" \
  | jq -er ".result.temp_file_id"
)

curl -f -X POST http://localhost:1933/api/v1/pack/import \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-admin-key" \
  -d "{
    \"temp_file_id\": \"$TEMP_FILE_ID\",
    \"parent\": \"viking://resources/imported/\",
    \"on_conflict\": \"fail\",
    \"vector_mode\": \"auto\"
  }"
```

全量備份：

```bash
curl -f -X POST http://localhost:1933/api/v1/pack/backup \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-admin-key" \
  -d '{"include_vectors":true}' \
  --output openviking-backup.ovpack
```

## 衝突策略

`on_conflict` 只在匯入 root 已存在時生效。

| 值 | 行為 |
| --- | --- |
| `fail` | 預設值。目標 root 已存在時返回 `409 CONFLICT`。 |
| `overwrite` | 刪除已有 root，再寫入包內容和重建索引。 |
| `skip` | 目標 root 已存在時直接返回該 URI，不寫入任何包內容。 |

`skip` 是 root 級跳過，不是檔案級補齊匯入。

檔案和目錄型別衝突是合併覆蓋的例外：如果包內檔案替換目標目錄（或反向替換），恢復會先刪除衝突目標；該目錄已有的後代也會被刪除。

上表描述普通 `import`。全量 `restore` 的 `overwrite` 使用合併覆蓋：包內不存在的目標路徑會
建立，同路徑內容會覆蓋，目標環境中僅有而備份中沒有的路徑會保留。恢復不會刪除整個
`viking://resources`、`viking://user` 或 `viking://agent`，也不會建立或寫入 `viking://user` 聚合目錄本身。
向量只恢復或重建包內新增、覆蓋的內容，目標環境獨有內容的向量保持不變。

無論使用哪種衝突策略，都會先完整校驗 manifest、檔案、checksum 和向量後設資料。損壞的包
即使使用 `skip` 也會報錯，不會返回成功。

## 包結構

OVPack v3 是標準 ZIP。ZIP 內部有一個包根目錄：

```text
my-project/
my-project/files/
my-project/files/notes.txt
my-project/files/.abstract.md
my-project/files/.overview.md
my-project/_ovpack/
my-project/_ovpack/index_records.jsonl
my-project/_ovpack/dense.f32                # 僅 --include-vectors 且存在可匯出向量時出現
my-project/_ovpack/manifest.json
```

`files/` 下儲存使用者內容，路徑與 OpenViking 中的相對路徑完全一致，不再對點檔案做 `_._` 轉義。
`_ovpack/` 下儲存 OVPack 內部檔案，不參與使用者內容匯入。

下方 manifest 僅示意格式，含佔位 checksum，不能作為有效包匯入。manifest 儲存包結構、檔案 checksum 和內部索引檔案的 checksum，不直接內嵌每個檔案的索引記錄：

```json
{
  "kind": "openviking.ovpack",
  "format_version": 3,
  "root": {
    "name": "my-project",
    "uri": "viking://resources/my-project",
    "scope": "resources"
  },
  "entries": [
    {"path": "", "kind": "directory"},
    {
      "path": "notes.txt",
      "kind": "file",
      "size": 5,
      "sha256": "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
    }
  ],
  "content_sha256": "b2a6e9582119c7510d68e3446de3e71a486934bf450d68f65596259ed1cf7997",
  "index": {
    "records": {
      "path": "_ovpack/index_records.jsonl",
      "count": 2,
      "sha256": "..."
    },
    "dense": {
      "path": "_ovpack/dense.f32",
      "count": 1,
      "dtype": "float32",
      "byte_order": "little",
      "dimensions": 1024,
      "sha256": "...",
      "embedding": {
        "provider": "volcengine",
        "model": "doubao-embedding-vision-251215",
        "input": "multimodal",
        "dimensions": 1024
      }
    }
  }
}
```

`entries[].path == ""` 表示包根目錄本身。多層目錄使用相對路徑，例如：

```json
[
  {"path": "", "kind": "directory"},
  {"path": "docs", "kind": "directory"},
  {"path": "docs/a.md", "kind": "file", "size": 12, "sha256": "..."}
]
```

`index_records.jsonl` 一行一條索引記錄，覆蓋檔案、目錄、根目錄：

```jsonl
{"record_id":"r000001","path":"","kind":"directory","level":0,"text":"root abstract","scalars":{"abstract":"root abstract","context_type":"resource","level":0}}
{"record_id":"r000002","path":"notes.txt","kind":"file","level":2,"scalars":{"abstract":"note summary","tags":"demo"},"vector":{"dense":{"offset":0,"dimensions":1024}}}
```

`dense.f32` 是連續 little-endian float32 陣列。`index_records.jsonl` 中的 `vector.dense.offset`
是 float 陣列偏移，不是位元組偏移。示例中 `offset=0, dimensions=1024` 表示從第 0 個 float
開始讀取 1024 個 float。

## 索引字段

預設會匯出可遷移的索引標量：

```text
type, context_type, level, name, description, tags, abstract
```

這些欄位不會從包裡直接恢復，而是在目標環境重新生成：

```text
id, uri, account_id, owner_user_id, owner_space,
created_at, updated_at, active_count
```

使用者歸屬從 `viking://user/{user_id}` 路徑重建；使用者帳號和 API Key 不屬於 OVPack 內容。

如果使用 `--include-vectors`，會額外匯出純 dense 向量和 embedding 後設資料。匯入時即使恢復
dense 快照，也會按目標 URI、目標帳號和當前時間重建執行態欄位。hybrid index 當前不支援
向量快照匯出。

## 匯入校驗

匯入會先完整校驗，再寫入目標環境。核心校驗包括：

1. ZIP 成員必須都在同一個包根下，不能包含絕對路徑、反斜槓、磁碟機代號或 `..`。
2. 必須存在 `<root>/_ovpack/manifest.json`。
3. `kind` 必須是 `openviking.ovpack`，`format_version` 必須等於當前支援版本。
4. `root.name` 必須和 ZIP 根目錄一致，`root.uri` 的末段也必須和 `root.name` 一致。
5. manifest 宣告的檔案集合、目錄集合必須和 ZIP 內容一致，不能缺失也不能混入額外內容。
6. 每個檔案的 `size` 和 `sha256` 必須匹配實際內容。
7. `content_sha256` 必須匹配按路徑排序後的檔案清單。
8. `_ovpack/index_records.jsonl` 和可選 `_ovpack/dense.f32` 必須匹配 manifest 中的 hash、數量和維度。
9. source scope 和 target scope 必須一致；`user` 這類結構化 scope 還要求 root 層級一致。
10. 校驗通過前不會寫入包內容；衝突策略也在寫入前處理。

典型拒絕示例：

```text
INVALID_ARGUMENT: Missing ovpack manifest
INVALID_ARGUMENT: ovpack file sha256 does not match manifest
INVALID_ARGUMENT: ovpack entries do not match manifest
INVALID_ARGUMENT: ovpack source scope does not match target scope
INVALID_ARGUMENT: ovpack package does not contain a dense vector snapshot
```

## 匯入路徑規則

普通子樹包匯入到同 scope 的父目錄，並保留包根：

```bash
ov export viking://resources/a ./exports/a.ovpack
ov import ./exports/a.ovpack viking://resources/imported/
```

結果：

```text
viking://resources/imported/a
```

頂級目錄包只能匯入到 `viking://`。覆蓋已存在的 `resources` 或 `agent` 根需要 ROOT 許可權。

```bash
ov export viking://resources ./exports/resources.ovpack
ov import ./exports/resources.ovpack viking:// --on-conflict overwrite
```

以下匯入會被拒絕：

```bash
# resources 包不能匯入 user
ov import ./exports/a.ovpack viking://user/alice/

# user session 子樹不能匯入 resources
ov import ./exports/sess_123.ovpack viking://resources/

# session 子樹不能把自身路徑當父目錄，否則會變成 sessions/sess_123/sess_123
ov import ./exports/sess_123.ovpack viking://user/alice/sessions/sess_123/
```

## 記憶和 Session

記憶目錄有固定結構。匯入時把包匯入到對應目錄的父目錄，避免產生重複路徑。

使用者記憶：

```bash
ov export viking://user/default/memories ./exports/user-memories.ovpack
ov import ./exports/user-memories.ovpack viking://user/default/ --on-conflict overwrite
```

Session 資料：

```bash
ov export viking://user/alice/sessions/sess_123 ./exports/sess_123.ovpack
ov import ./exports/sess_123.ovpack viking://user/alice/sessions/ --on-conflict overwrite
```

Session 只恢復檔案狀態，不觸發向量化。

結果：

```text
viking://user/alice/sessions/sess_123
```

## 舊包和未來版本

當前實現只接受 OVPack v3。舊版無 manifest 包沒有檔案集合、目錄集合和 checksum 資訊，無法判斷
是否被刪改或混入內容，因此預設拒絕。需要遷移舊包時，應先在可信舊環境中匯入，再用當前版本
重新匯出為 OVPack v3。

OVPack v2 包也會被當前 OpenViking 拒絕。匯入舊包前，需要先用當前版本服務重新匯出。

未來版本包也不會靜默相容。處理方式是升級 OpenViking，或在支援該版本的環境中重新匯出為當前
支持格式。

## 常見錯誤

| 錯誤 | 常見原因 | 處理方式 |
| --- | --- | --- |
| `Missing ovpack manifest` | 舊版無 manifest 包 | 在可信環境重新匯出為 v3。 |
| `Unsupported ovpack format_version` | 包格式版本不是當前支援版本 | 升級 OpenViking 或重新匯出。 |
| `sha256 does not match manifest` | 檔案或內部索引內容被改動 | 丟棄該包，或從可信源重新匯出。 |
| `ovpack entries do not match manifest` | ZIP 中缺檔案/目錄，或混入額外檔案/目錄 | 丟棄該包，或重新匯出。 |
| `source scope does not match target scope` | 跨 scope 匯入，例如 user 匯入 resources | 匯入到同 scope 的父目錄。 |
| `source path is incompatible with target path` | 結構化 scope 的 root 層級會改變 | 匯入到正確系統父目錄。 |
| `Top-level scope ovpack packages must be imported to viking://` | 將頂級 scope 包匯入了非根父目錄 | 改為匯入 `viking://`。 |
| `Backup ovpack packages must be restored` | 用普通 import 匯入 backup 包 | 使用 `ov restore`。 |
| `Resource already exists` | 目標 root 已存在 | 換用新的目標父目錄；用 `--on-conflict skip` 保留已有 root；或備份目標後用 `--on-conflict overwrite` 替換。 |
| `incomplete OpenViking vector index snapshot` | 使用 `--include-vectors` 時，匯出範圍內應索引內容缺少索引記錄 | 先執行 `ov system consistency <uri>` 定位問題，再等待處理完成或重新 reindex。 |
| `dense vector snapshot is incompatible` | 包內 embedding 後設資料和當前配置不一致 | 用 `--vector-mode recompute`，或換到相容配置。 |

## 常見問題

**OVPack 可以手動解壓檢視嗎？**

可以。OVPack 是 ZIP 檔案，可以用普通解壓工具檢視。不要手動修改後再匯入，修改會破壞
manifest 校驗；如果同時修改 manifest 和內容，則需要依賴外部簽名和可信來源判斷。

**為什麼不預設匯出向量？**

向量只在 embedding 模型、輸入模式、引數和維度完全相容時才可直接複用。預設重新向量化更穩；
需要冷遷移加速時，再顯式使用 `--include-vectors` 和 `--vector-mode auto/require`。

**大包匯入很慢怎麼辦？**

匯入保留包內語義側邊檔案；未恢復相容 dense 快照時，會提交向量重算。大包遷移可以使用 `--include-vectors` 減少重算，或按目錄
拆成多個 OVPack 分批匯入。
