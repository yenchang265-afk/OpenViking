# Agent Runtime API

OpenViking 管理 Compile 配置、執行任務、快照和恢復。它把任務持久化為佇列工作，並在伺服器程序內執行，因此中斷的任務會在重啟後恢復。

**程式碼入口**：

- `openviking/server/routers/compile.py` - Compile 配置與執行
- `openviking/server/routers/tasks.py` - 查詢和取消任務
- `openviking/service/compile_service.py` - 請求校驗與任務執行
- `openviking/service/external_task_service.py` - 基於持久佇列的任務生命週期
- `openviking/compile/` - Skill 流水線（plan、map、shuffle、reduce、finalize）

## Compile 配置與執行

`compile_name` 由呼叫者提供，標識持久配置及其成功增量基線。名稱由漢字、ASCII 字母、數字、下劃線或連字元組成，純 ASCII 名稱最多 64 個字元，含漢字的名稱總長最多 32 個字元，首字元不能是連字元，區分大小寫，在同一 account 的同一使用者內唯一；不同使用者或不同 account 可以使用相同名稱。普通空格和全形空格會轉換為下劃線；換行、製表符等其他空白字元直接拒絕。`task_id` 標識一次已受理的執行，使用 `cmp_` 字首。同一個配置可以多次執行；多個配置可以指向同一個 `to`，各自維護獨立基線和歷史。

普通 Compile 在建立或更新配置、手動或定時提交新執行時，統一校驗規範化後的目錄 URI：

- 每個 `from` 都不能與 `to` 相同，也不能互為祖先或後代。
- `to` 的任何嚴格祖先或後代目錄帶有 `compile_target=true` 時拒絕請求；`to` 自身已有該 tag 時允許複用。
- `to` 不能是 `viking://user/{user_id}/memories/experiences` 或其任意層級子目錄。`~/` 別名和末尾斜槓不能繞過限制；`experiences2` 等相似名稱不被這條規則拒絕。

目標標籤尚未可查詢時，Compile 也可能拒絕互為祖先或後代的目標。相同目標可以複用，任務依次執行。不傳 `from` 的獨立 `skill="memory"` 就地整理模式不使用這些目錄約束和目標標籤。

### 建立配置

```http
POST /api/v1/compile/create
```

| 欄位 | 型別 | 必填 | 說明 |
|------|------|------|------|
| `compile_name` | string | 是 | 呼叫者指定的配置名稱；空格會轉換為下劃線，返回規範化後的名稱 |
| `from` | string[] | 是 | 1 至 100 個來源目錄，按 URI 解析後去重計數 |
| `to` | string | 是 | 呼叫者可寫、與來源不重疊的輸出目錄 |
| `skill` | string | 是 | 可讀的 Skill 目錄或其 `SKILL.md` URI |
| `instruction` | string | 否 | 補充指令；null 使用 Skill 預設行為 |
| `args` | object | 否 | 可選 `wiki_links`、`owner_user_id`（僅 GLOBAL 呼叫者可用）和 `auto_update` / `update_schedule` 控制；其他鍵返回 `400 INVALID_ARGUMENT` |

```bash
curl -X POST http://localhost:1933/api/v1/compile/create \
  -H 'Content-Type: application/json' -H 'X-API-Key: your-key' \
  -d '{
    "compile_name": "research-summary",
    "from": ["viking://resources/research"],
    "to": "viking://resources/research-wiki",
    "skill": "viking://agent/skills/llm-wiki",
    "instruction": "整理成保留證據引用的中文知識庫。",
    "args": {
      "auto_update": true,
      "update_schedule": {"frequency": "daily", "hour": 10, "minute": 0}
    }
  }'
```

返回 `200 OK`：

```json
{"status":"ok","result":{"compile_name":"research-summary"}}
```

缺少 `compile_name` 或名稱非法時直接報錯，服務端不會生成備用名稱。同一 account 的同一使用者重名建立（包括併發建立）返回衝突，不覆蓋配置或增量基線；不同使用者可以建立同名配置。配置名稱不支援修改。

`args.owner_user_id` 用於選擇當前 account 內的歸屬使用者，省略時使用當前認證使用者。僅 GLOBAL 呼叫者可用，普通使用者必須省略，否則返回 403。建立、更新、按名稱執行和一次性執行都使用該引數；一次性執行時它決定任務歸屬使用者。它不改變檔案訪問許可權，也不改變執行時使用的 Runtime 憑據，且不進入儲存的 Runtime 引數。委託的一次性任務僅對歸屬使用者可見並可取消，提交方看不到該任務。`args.owner_id` 不再用於選擇配置歸屬使用者。

建立介面校驗輸入和許可權，必要時建立 `to`，無需等待目標標籤可查詢。建立配置不會執行 Compile，也不會產生執行記錄。

排程控制與 Runtime 引數分開儲存。非空計劃預設開啟自動更新，除非顯式指定 `auto_update=false`。計劃必填 `frequency`（`daily` 或 `weekly`），使用北京時間（`Asia/Shanghai`）。

只傳頻率時，服務端在 00:00–03:59 中為計劃分配固定時間。每週計劃省略 `weekday` 時也會分配固定執行日（1 為週一，7 為週日）。只傳 `hour`（0–23）時，在該小時內分配固定分鐘，例如 `hour: 10` 對應 10:00–10:59。只傳 `minute`（0–59）時，小時取 0。查詢配置的 `update_schedule` 可檢視分配結果。

定時執行要求開啟 `compile_api.scheduler_enabled=true`，並通過
`expiry.cache.instance` 選擇 Redis CacheRuntime。憑據加密儲存，每次觸發時重新驗證
憑據及當前使用者組許可權。排程未啟用或不可用時返回錯誤，不會退化為立即執行。停用計劃後
`next_triggered_slot` 為 null。

### 執行編譯

```http
POST /api/v1/compile
```

只接受以下兩種互斥請求：

```json
{"compile_name":"research-summary"}
```

```json
{
  "from":["viking://resources/research"],
  "to":"viking://resources/research-wiki",
  "skill":"viking://agent/skills/llm-wiki",
  "instruction":"整理成保留證據引用的中文知識庫。",
  "args":{}
}
```

執行 Compile 時傳入 `compile_name`，會複用該配置中已儲存的 `from`、`to`、`skill` 和 `instruction`。可通過 `args` 為本次執行設定 `session-id` 和 `loop_turn`。`owner_user_id` 用於選擇配置歸屬使用者，但僅 GLOBAL 呼叫者可用。

直接提交 `from`、`to` 和 Skill URI 的寫法已棄用。受理時，`Deprecation` 和 `Link` 響應頭提供棄用日期和遷移指南。請先將這些輸入連同 `compile_name` 提交到 `POST /api/v1/compile/create`，之後通過 `POST /api/v1/compile` 按名稱執行。

傳完整輸入時始終執行一次性全量編譯，即使同一輸出目錄已有配置，也不會修改配置或寫入該配置的執行歷史。`skill="memory"` 保留不傳 `from` 的獨立就地整理行為，不支援通過建立介面儲存配置或開啟定時執行。

兩種普通執行形式都會校驗目標，必要時建立目錄。受理成功不代表目標標籤已經可查詢。補標獨立進行，失敗不會使 Compile 失敗。

執行介面拒絕排程控制。`args.mode`、`last_compile_time`、`changes` 和 `operation_id` 不是公開執行引數；執行計劃由 OpenViking 生成。

VikingBot Simple 模式接受正整數 `args.loop_turn`，將本次任務的最大輪數設為 `max(150, loop_turn)`，任務可以提前完成。例如 `--args '{"loop_turn":300}'` 允許最多 300 輪。省略或傳入其他型別、非正數時沿用服務預設上限（通常為 150 輪）。Complex 模式忽略此引數。

VikingBot 的 Simple 和 Complex 模式均以首次任務 ID 建立本地會話。後續執行傳入 `--args '{"session-id":"cmp_…"}'` 即可繼續該會話。每次執行都有獨立的任務 ID，供查詢和取消使用。併發 worker 的輪次按分工標識寫入同一份會話 JSONL。

每次成功受理均返回 `202 Accepted` 和通用 TaskRecord：

```json
{
  "status":"ok",
  "result":{
    "task_id":"cmp_0123456789abcdef",
    "task_type":"compile",
    "status":"pending",
    "stage":"queued",
    "resource_id":"viking://resources/research-wiki"
  }
}
```

執行重試可使用 `Idempotency-Key`；查詢和取消使用 `/api/v1/tasks/{task_id}`。手動執行使用當前呼叫者的許可權和連線，不借用儲存的排程憑據。GLOBAL 呼叫者可在一次性執行中通過 `args.owner_user_id` 指定其他使用者作為任務歸屬；該任務僅對歸屬使用者可見並可取消，檔案訪問和 Runtime 呼叫仍使用呼叫方憑據。

源目錄被刪除或移動後，新執行在建立任務前返回 HTTP `404` / `NOT_FOUND`。錯誤標明缺失的 Viking URI，`details.type="compile source directory"`，並提示修改配置中的源目錄後重試；許可權錯誤保持獨立。使用相同 `Idempotency-Key` 恢復已有提交時，不重新校驗源目錄。

### CLI 與 SDK

```bash
ov compile create --compile-name research-summary --from viking://resources/research \
  --to viking://resources/research-wiki --skill viking://agent/skills/llm-wiki \
  --args '{"auto_update":true,"update_schedule":{"frequency":"daily","hour":10}}'
ov compile --compile-name research-summary
```

`--args` 是 JSON 物件。建立必須傳入 `--compile-name` 並返回該配置名稱；兩種執行方式都返回任務 ID。

::: code-group

```python [Python]
created = client.create_compile_task(
    ["viking://resources/research"],
    "viking://resources/research-wiki",
    "viking://agent/skills/llm-wiki",
    compile_name="research-summary",
)
task = client.compile(compile_name=created["compile_name"])
```

```ts [TypeScript]
const created = await client.createCompileTask({
  compile_name: "research-summary",
  from: ["viking://resources/research"],
  to: "viking://resources/research-wiki",
  skill: "viking://agent/skills/llm-wiki",
});
const task = await client.compile({ compile_name: created.compile_name });
```

```go [Go]
created, err := client.CreateCompileTask(ctx, "research-summary", openviking.CompileInput{
    FromURIs: []string{"viking://resources/research"},
    To: "viking://resources/research-wiki",
    Skill: "viking://agent/skills/llm-wiki",
})
if err != nil { return err }
task, err := client.Compile(ctx, openviking.CompileRequest{CompileName: created["compile_name"].(string)})
```

:::

Python 示例使用 `SyncHTTPClient`；使用 `AsyncHTTPClient` 時新增 `await`。

### 配置與執行歷史

| HTTP API | 結果 |
|----------|------|
| `GET /api/v1/compile/config?compile_name={compile_name}` | 公開配置輸入、排程、建立與執行時間 |
| `POST /api/v1/compile/config/update` | 按請求體 `compile_name` 替換配置 |
| `GET /api/v1/compile/configs` | `configs` 和 `next_cursor`；按配置名稱的字典序劃分頁，每頁內部按 `last_run_time` 倒序排列（null 置後） |
| `GET /api/v1/compile/runs?compile_name={compile_name}` | `runs` 和 `next_cursor`，按 `created_at`、`task_id` 從新到舊排序 |
| `GET /api/v1/compile/runs/{task_id}?compile_name={compile_name}` | 本次執行凍結的 run |
| `GET /api/v1/compile/runs/{task_id}/outputs?compile_name={compile_name}` | 由本次快照推導的變更產出，包含 `outputs` 和 `next_cursor` |

配置列表預設使用 `scope=user`。帳號管理員可以指定 `scope=account`，檢視當前帳號內各使用者的配置。可傳 `compile_name` 按名稱篩選。

執行歷史按當前帳號、使用者和 `compile_name` 查詢。沒有匹配的執行記錄時返回空列表；指定執行記錄不存在時，詳情和產出介面返回 `404`。

列表接受 `limit`（1–100，預設 20）及可選 `cursor`。原樣傳遞 `next_cursor`；null 表示結束。產出項包含 `uri`、`snapshot_id`、`latest_snapshot_id`、`change_type`。`snapshot_id` 是本次執行的產出快照；`latest_snapshot_id` 為查詢時該檔案的最新變更版本，無歷史時為 null。最近變更可能是後續刪除，此時讀取該版本正文返回 `404`。

配置更新必填 `compile_name`、`from`、`skill` 和頂層 `auto_update`。可選的 `instruction` 和 `args` 替換已儲存的值。省略 `to` 或傳 null 時沿用已儲存的目標目錄；傳入不同的目錄會把配置切換到該目錄。舊目錄保留已生成的產物和 `compile_target=true` 標籤，新目錄不能是舊目錄的祖先或後代。

只有配置所屬使用者或該配置儲存的執行者可以更新配置。`from`、`to`、`skill` 與已儲存值一致時不會重新校驗目錄許可權，因此目標目錄許可權被回收後仍可關閉定時任務；這些欄位發生變化時仍會按新值校驗。

省略頂層 `update_schedule` 或傳 null 時保留已有計劃。開啟自動更新需要本次提供或已儲存的計劃；關閉自動更新會保留計劃並清除下次觸發時間。更新時不要在 `args` 中傳排程引數。

更新配置不會啟動 Compile 或重置呼叫時間。除 `to` 外的輸入變化會保留上次成功的增量基線；修改 `to` 會清空基線，下一次執行需要全量編譯。指令、Skill、Skill 版本或 `model_name` 變化時，下一次執行需要全量編譯。增量執行中新加入的來源目錄會完整處理。

配置列表返回 `updated_by`，初始值為配置歸屬使用者的 ID。更新時可在請求體頂層傳入字串 `updated_by`，最多 255 個 Unicode 字元；省略時記錄當前認證使用者的 ID。

巢狀 `args` 的私有欄位在公開響應中脫敏並加密儲存供執行使用：公開引數不變時保留私有值，修改含私有欄位的巢狀子樹時須重新傳入這些私有欄位，刪除子樹則同時刪除其儲存的私有值。

建立與執行時間使用 Unix 秒。

- `task_first_create_time` 記錄 `POST /api/v1/compile/create` 儲存配置的時間，儲存後保持固定。
- `last_run_time` 記錄最近一次成功受理的新 task 的 `created_at`。首次受理前為 null。後續失敗或取消不回退，冪等重放不重新整理。

手動與定時提交均更新 `last_run_time`。`last_triggered_slot`、`next_triggered_slot` 僅用於排程，手動執行不推進 slot。

run 凍結儲存 `task_id`、`actor`、`status`、`created_at`、`started_at`、`finished_at`、`params`、`result`、`error`、`meta`。`params` 是本次受理時的完整公開輸入及排程配置；`result` 包含 `created`、`updated`、`deleted` 數量，未執行時還包含 `completion_status: "noop"`。`meta` 僅包含：

| 欄位 | 含義 |
|------|------|
| `trigger` | 配置的第一次受理執行為 `initial`，與觸發來源和執行結果無關；後續執行為 `manual` 或 `scheduled` |
| `mode` | 實際執行策略：`full` 或 `incremental` |
| `base_snapshot` | 本次採用的成功源基線；完整重算時為 null |
| `start_snapshot` | 執行開始時凍結的來源及目標狀態 |
| `finish_snapshot` | 釋出或回滾完成後保留的目標快照；尚未提交時為 null |
| `skill_snapshot_id` | Skill 快照；系統 Skill 為 null |
| `noop_reason` | 僅 noop 執行存在：`empty_sources` 表示符合下述源目錄跳過條件，`no_changes` 表示增量計劃沒有變化 |

無變化時可複用開始快照。沒有成功基線，且所有 `from` 目錄的檔案索引計數為 0 且目錄為空或僅包含以 `.` 開頭的檔案時，跳過編譯。執行直接以 `completed` 結束，`result.completion_status` 為 `noop`，不會提交 Runtime。已有成功基線時仍會計算增量計劃，以便處理刪除。失敗、取消不推進成功源基線。公開的配置、執行記錄和任務響應不返回執行憑據。

成功執行會發布產物快照。完整交付且目標有檔案新增、修改或刪除時，會推進增量基線。部分交付後的增量執行即使沒有修改目標，也可在處理完所有新增或修改的來源，並核對讀取內容與凍結源快照一致後推進基線。回滾後，恢復的檔案可能需要一段時間才可檢索。

### 檢查 Compile 可用性

```http
GET /api/v1/compile/capabilities
```

使用當前認證上下文，無需請求引數。返回 `200 OK`：

```json
{
  "status": "ok",
  "result": {
    "configured": true,
    "can_create": true,
    "reason_code": null
  }
}
```

| 欄位 | 含義 |
|------|------|
| `configured` | 是否已配置 Compile 執行端點 |
| `can_create` | 當前認證上下文是否允許向該端點提交任務 |
| `reason_code` | 未配置端點時為 `NOT_CONFIGURED`；遠端端點需要可轉發的 OV API Key 時為 `API_KEY_REQUIRED`；其他情況為 `null` |

配置不可用時，在結果中返回 `can_create: false`，不會因此返回 HTTP 錯誤。此介面僅檢查配置和憑證，不探測執行後端的健康狀態，也不校驗具體 Compile 請求。

### Compile 路由向量

`POST /api/v1/compile/embeddings` 使用當前認證上下文生成臨時路由文本的向量，不建立索引或保留文本。

請求體：必填 `target_uri`（已存在且有讀取許可權的資源或 Skill 名稱空間目標）；可選 `texts`（字串陣列，預設 `[]`，最多 32 條，每條 1–1024 個字元且不能僅含空白）；可選 `expected_model`（模型指紋，非空值必須與當前模型一致）。

返回 `200 OK`，包含 `status: "ok"` 和 `result: {"model": "...", "vectors": [...]}`。向量按輸入順序排列；`texts` 為空時僅返回模型指紋和空向量陣列。

### 按提交鍵查詢任務

```http
GET /api/v1/compile/submissions/{key}
```

建立任務的響應丟失或超時時，可通過此介面找回任務。傳入的鍵必須與 `POST /api/v1/compile` 請求中可選的 `Idempotency-Key` 請求頭一致。

| 引數 | 位置 | 型別 | 必填 | 說明 |
|------|------|------|------|------|
| `key` | 路徑 | string | 是 | 長度為 16–128 個字元；僅允許字母、數字、`:`、`.`、`_` 和 `-` |

```bash
curl http://localhost:1933/api/v1/compile/submissions/studio-compile-001 \
  -H "X-API-Key: your-key"
```

返回 `200 OK`，其中 `status` 為 `"ok"`，`result` 為已有的 OV 任務記錄，結構與上方建立任務響應一致。查詢範圍限定為當前帳號和使用者，不會建立任務。提交不存在（包括鍵僅被其他使用者使用）時返回 `404`；鍵格式不合法時返回 `400 INVALID_ARGUMENT`。

用任務歸屬使用者的憑據查詢提交鍵。重試建立請求時，複用相同的呼叫身份、`Idempotency-Key` 和請求引數。同一任務歸屬下，使用同一鍵提交不同引數會返回 `409`。未傳入該請求頭的建立請求，不提供用於此查詢的提交鍵。

### 查詢任務

普通使用者只能查詢自己建立的任務；任務不存在或屬於其他使用者時均返回 `404`。ROOT 查詢使用獨立的管理可見範圍，且不能取消任務。

```http
GET /api/v1/tasks/{task_id}
```

```bash
ov task status cmp_01abc
```

任務進入終態後，響應還會包含結果或錯誤。


### 取消任務

```http
POST /api/v1/tasks/{task_id}/cancel
```

```bash
ov task cancel cmp_01abc
```

執行中的 Compile 任務進入 `cancelling`，直到執行停止並完成必要清理。恢復使用凍結的目標開始快照，隻影響 `to`，不恢復來源目錄。釋出或回滾完成後才能收斂終態；失敗或取消不推進成功增量基線。重複取消已經取消的任務是冪等的。

| Status | 常見 Stage |
|--------|------------|
| `pending` | `queued` |
| `running` | 執行端返回的執行 Stage，例如 `agent`、`writing` |
| `cancelling` | 收斂當前程序內工作和清理資源 |
| `completed` | `completed`、`salvaged` |
| `failed` | 失敗發生時的 Stage；響應包含 `error` |
| `cancelled` | `cancelled` |

### 舊介面

OV 上的以下舊 VikingBot 代理路由已經停用，只返回遷移提示：

```http
POST /bot/v1/compile
GET /bot/v1/compile/{task_id}
POST /bot/v1/compile/{task_id}/cancel
```

建立任務使用 `/api/v1/compile`，查詢和取消統一使用 `/api/v1/tasks/{task_id}`。

## 執行與重啟恢復

Compile 在 OpenViking 伺服器內執行，方式與 `add_resource` 的處理相同：

- 每個任務是 `ExternalTask` 佇列上的一條持久 QueueFS 訊息，任務結果儲存後才確認（ack）該訊息。
- 任務執行中伺服器停止或崩潰時，下次啟動會重新投遞訊息，任務**從頭重新執行**。中斷那次的部分工作會被丟棄；只有在一次執行結束時才寫入目標，未變化的頁面保持不變。
- 同一目標的任務逐個執行，其他任務在佇列中等待。
- 模型呼叫使用帳號的 `vlm` 配置，並共用伺服器級的 `vlm.max_concurrent` 容量。單任務的各階段並行度在 [`compile_api`](../guides/01-configuration.md#compile-api) 下設定。
- 每個任務最多執行 3 次，`meta.attempts` 記錄次數；被中斷三次的任務以 `INTERRUPTED` 失敗，不會在每次重啟時重新執行。
- 任務以建立者的身份和權限執行，不會隨任務儲存 API Key 或其他憑證。使用 API Key 或 trusted 鑑權時，每次執行前會重新檢查建立者：只保留使用者仍所屬的群組；使用者正在刪除或帳號不再處於啟用狀態時以 `UNAUTHENTICATED` 失敗。API Key 鑑權還會取提交時與當前角色中較低者，並在使用者已被刪除時失敗。失敗執行的暫存檔保留 7 天，並隨使用者或帳號一併刪除。重啟後，恢復的任務會等鑑權就緒後再執行。
- 每個使用者最多同時有 `compile_api.max_active_tasks_per_user`（預設 10）個待執行或執行中的 Compile 任務，超出返回 `429 RESOURCE_EXHAUSTED`。

`queue_workers.external_task.max_concurrent` 控制同時執行的 Compile 任務數。

## 相關文件

- [後臺任務](17-tasks.md) - 通用任務查詢、取消和列表介面
- [上下文編譯](../context-compilation/01-overview.md) - Compile 使用場景和示例
- [Skills API](04-skills.md) - 管理 Compile 使用的 Skill
