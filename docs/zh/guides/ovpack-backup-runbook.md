# OVPack 備份與恢復運維手冊

本手冊用於在維護視窗備份一個帳號，並在隔離目標中演練恢復。操作使用現有 OVPack v3
命令和 API。包範圍、欄位清單及介面細節見 [OVPack 指南](./09-ovpack.md) 和
[Pack API](../api/14-ovpack.md)。

執行順序：停止新寫入 → 排空已接納工作 → 保持源資料不變並生成服務端歸檔 →
歸檔任務完成後恢復寫入 → 下載 → 驗證恢復。停寫視窗包含排空和歸檔生成，
實際時長取決於負載。

## 1. 準備維護視窗

記錄源帳號、全部服務例項與 worker、操作人、服務端/CLI 版本、embedding 配置、
備份位置、排空截止時間，以及部署對應的停寫/恢復操作。指定故障或操作人掉線時負責
恢復服務的人。

- 使用源帳號的 ADMIN 身份。API Key 模式下，全域 root key 不能呼叫租戶範圍的 pack
  API。下載時仍需要原提交身份。
- 用 `ov backup --help`、`ov task status --help`、`ov restore --help` 確認 CLI
  支援對應引數。準備下載示例需要的 `curl`、`jq` 和 `shasum`。
- 預留服務端臨時/歸檔儲存及本地備份空間。Dense 資料、檔案大小、壓縮和臨時檔案都影響
  容量。256 MB 分片引數不是程序記憶體上限；大檔案可能獨佔更大的分片。
- 帳號登錄檔、API Key 登錄檔、服務配置及其他所需基礎設施另行備份。OVPack 包含受支援
  的 resources、使用者內容（包括 session）及 agent 內容，不是全例項備份。
  即使源儲存加密，匯出包內容仍是明文。
- 本地使用空目錄，操作證據放在包目錄之外，不記錄金鑰。

按常規客戶端配置讓 `ov` 指向源服務。HTTP 示例中，`OV_BASE_URL` 為源地址（末尾不帶
斜線）；通過憑證管理方式設定源帳號管理員的 `OV_API_KEY`。

```bash
export OV_BASE_URL=http://localhost:1933
mkdir -p ./backup-evidence ./backups/openviking
```

## 2. 停止新寫入，排空已有工作

使用部署已有的維護控制，在**所有例項**停止業務寫入和新的修改任務提交。暫停 watch/
connector 生產者、定時 reindex、session commit、import/restore，以及直接通過
SDK/CLI/儲存寫入的客戶端。會修改備份資料的讀觸發標量/計數更新和其他維護工作也要暫停。

保留 worker，讓此前已接納工作及語義、embedding 派生工作和延後重試完成。
不要先停 worker，也不要在等待時拒絕這些派生工作。

OVPack 當前沒有自動帳號凍結命令。部署無法隔離一個帳號的全部寫入方時，在維護視窗
暫停所有相關寫入方；保留可執行備份 API 的服務例項。

檢查佇列和任務：

```bash
ov system wait
ov observer queue
ov task list --status pending
ov task list --status running
ov task list --status cancelling

curl -fsS "$OV_BASE_URL/api/v1/observer/queue?scope=account&format=json" \
  -H "X-API-Key: $OV_API_KEY" \
  --output ./backup-evidence/queue-before.json

jq '.result.status | {summary, queues}' ./backup-evidence/queue-before.json
```

`ov system wait` 預設等待執行例項的佇列，其他活躍帳號可能延長等待。單帳號維護時，
可用下面的帳號級 HTTP 請求替換該命令，其餘檢查仍需執行：

```bash
curl -fsS -X POST "$OV_BASE_URL/api/v1/system/wait" \
  -H "X-API-Key: $OV_API_KEY" -H "Content-Type: application/json" \
  -d '{"scope":"account"}' \
  --output ./backup-evidence/wait-account.json

jq '.result' ./backup-evidence/wait-account.json
```

兩種等待方式都只覆蓋處理佇列，不覆蓋所有非同步操作。檢查其錯誤和帳號佇列計數。
任務列表受呼叫者可見範圍及分頁影響，一次列表不能證明全部使用者的工作已完成。
需要時通過 [Tasks API](../api/17-tasks.md) 查詢內部任務，並取得全部 worker 負責人的
確認。帳號佇列計數覆蓋 pending/running 的非 Inline 工作；同步/Inline 寫入、重試
及外部寫入方需要額外確認。

只有已接納寫入及派生工作結束、帳號佇列 pending/in-progress 均為零、沒有會重新寫入
的延後重試、沒有未解決失敗時才繼續。此後保持維護控制生效。
超過截止時間或排空失敗時不要開始備份；解決工作，或按已記錄的恢復步驟結束維護視窗。

## 3. 備份前檢查源資料

按帳號清單，對受支援的索引子樹執行一致性檢查，覆蓋相關 resource、user 和 agent 路徑：

```bash
ov system consistency viking://resources/my-project
```

ADMIN 的普通一致性請求也不能訪問其他使用者的 `viking://user/<uid>` 子樹。
檢查這些子樹時，逐個切換到對應使用者的源客戶端配置和金鑰，例如：

```bash
OPENVIKING_CLI_CONFIG_FILE=./source-alice.ovcli.conf \
  ov system consistency viking://user/alice/memories
```

按清單覆蓋相關使用者及路徑。備份和下載仍使用原管理員身份；pack 的帳號級維護許可權
不會賦予普通一致性請求同樣的訪問範圍。

要求 `ok=true`，並檢查錯誤及缺失記錄。非索引路徑按名稱空間策略處理。
缺記錄或已知存在舊向量時，先修復受影響子樹，再重新排空和檢查：

```bash
ov reindex viking://resources/my-project --mode vectors_only --force
```

Reindex 會修改資料，並可能呼叫 embedding 服務。只有語義側邊檔案也需重建時才使用
`semantic_and_vectors`，它會修改側邊檔案。修復業務資料前查閱
[reindex 行為](../api/12-content.md)。

現有一致性檢查發現缺失記錄，不驗證向量來源新鮮度。若驗收要求來源對應，在保持停寫時
執行部署已有、經過驗證的審計流程：將記錄 `md5` 分別與最終儲存的 L2 正文位元組、L0/L1
`.abstract.md`/`.overview.md` 的 UTF-8 位元組核對。不支援或缺失指紋應記為審計失敗。
當前沒有能證明全部記錄類別來源對映的內建 CLI 命令。

不能僅憑 `ok=true` 認證向量新鮮度，也不能憑 v3 包認證全部自定義業務欄位已備份：
v3 匯出的是可遷移標量白名單。所需欄位不在白名單時，先安排獨立、經過驗證的匯出，
再判斷本備份是否滿足需求。

## 4. 生成服務端歸檔

非同步提交帶 dense 向量的分片備份：

```bash
ov backup --include-vectors --max-part-size 256MB --wait false
```

`--wait false` 時不傳本地輸出路徑。記錄返回的 task ID，再設定供後續示例使用：

```bash
export OV_PACK_TASK_ID='<returned-task-id>'
ov task status "$OV_PACK_TASK_ID"

curl -fsS "$OV_BASE_URL/api/v1/tasks/$OV_PACK_TASK_ID" \
  -H "X-API-Key: $OV_API_KEY" \
  --output ./backup-evidence/task-status.json

jq '.result | {task_id, status, error, result}' \
  ./backup-evidence/task-status.json
```

以適當間隔重複查詢。`pending`、`running`、`cancelling` 均不是完成；
`failed` 或 `cancelled` 表示本次嘗試不能驗收。停止輪詢不會取消服務端任務。

恢復寫入前，要求任務 `status=completed`、無任務錯誤，並且分片結果包含 manifest
和全部分片元資訊：

```bash
jq -e '
  .result.status == "completed" and .result.error == null and
  .result.result.kind == "openviking.ovpack.bundle" and
  .result.result.manifest.download_path != null and
  (.result.result.parts | length) == .result.result.total_parts
' ./backup-evidence/task-status.json
```

不能憑 task ID、已出現的部分檔案或佇列為空恢復寫入。歸檔生成期間若有寫入方修改源資料，
即使歸檔任務成功也應廢棄本次嘗試。

## 5. 恢復源寫入，再下載

第 4 步成功後記錄歸檔完成時間，按部署步驟恢復暫停的寫入方和生產者，檢查正常讀寫。
保留完成任務元資訊，用它定位已經生成的歸檔。客戶端下載不應延長停寫視窗。

使用原提交身份，在**任務完成後 24 小時內**下載。下面逐片下載示例將 curl 客戶端速度
限制為 20,000,000 位元組/秒，並用任務結果的 hash 校驗 manifest 和分片。
在前述目錄執行；命令失敗會停止指令碼。

```bash
set -e
jq '.result.result' ./backup-evidence/task-status.json \
  > ./backup-evidence/archive-result.json

manifest_path=$(jq -er '.manifest.download_path' ./backup-evidence/archive-result.json)
manifest_hash=$(jq -er '.manifest.sha256' ./backup-evidence/archive-result.json)
curl -fsS --limit-rate 20000000 "$OV_BASE_URL$manifest_path" \
  -H "X-API-Key: $OV_API_KEY" --output ./backups/openviking/manifest.json
printf '%s  %s\n' "$manifest_hash" ./backups/openviking/manifest.json \
  | shasum -a 256 -c -

jq -r '.parts[] | [.part_index, .download_path, .sha256] | @tsv' \
  ./backup-evidence/archive-result.json > ./backup-evidence/parts.tsv
while IFS="$(printf '\t')" read -r part_index download_path expected_hash; do
  part_file=$(printf './backups/openviking/part-%04d.ovpack' "$part_index")
  curl -fsS --limit-rate 20000000 "$OV_BASE_URL$download_path" \
    -H "X-API-Key: $OV_API_KEY" --output "$part_file"
  printf '%s  %s\n' "$expected_hash" "$part_file" | shasum -a 256 -c -
done < ./backup-evidence/parts.tsv
```

普通同步 CLI 流程的 `--max-download-mbps` 預設 20 MB/s，`0` 表示不限速。
同步流程會一直等到下載完成；上述非同步流程單獨識別歸檔完成時刻。
不要為了下載前一任務而再次執行 `ov backup`。本手冊不增加服務端吞吐限速；
歸檔期間監控 CPU、RSS、臨時磁碟和共享儲存負載。

## 6. 在隔離目標演練恢復

準備獨立的目標帳號/例項、相容的 embedding 配置和專用目標管理員客戶端配置。
按 [帳號初始化說明](./09-ovpack.md#全量備份和恢復) 準備目標。初始化會建立 scope root，
所以新帳號也可能被 `fail` 拒絕。確認目標只有可丟棄的初始化內容後才能使用 `overwrite`：

```bash
OPENVIKING_CLI_CONFIG_FILE=./restore.ovcli.conf \
  ov restore ./backups/openviking --on-conflict overwrite --vector-mode require
```

上述同步示例適用於能在配置的 HTTP 超時內完成的小包恢復，預設超時為 60 秒。
分片上傳的動態超時單獨計算，不會延長最終同步 restore POST 的超時。
大包演練建議改用非同步提交：

```bash
OPENVIKING_CLI_CONFIG_FILE=./restore.ovcli.conf \
  ov restore ./backups/openviking --on-conflict overwrite --vector-mode require \
  --wait false

export OV_RESTORE_TASK_ID='<returned-restore-task-id>'
OPENVIKING_CLI_CONFIG_FILE=./restore.ovcli.conf \
  ov task status "$OV_RESTORE_TASK_ID"
```

使用同一目標管理員身份輪詢，只有 `status=completed` 且無任務錯誤時，才開始驗證或
恢復目標寫入。`pending`、`running`、`cancelling` 不代表成功。同步請求超時後，
服務端可能仍在寫入；重試、重新初始化目標或恢復寫入前，先通過部署監控/控制確認操作
已停止。客戶端超時本身不等於取消。

帳號備份包用 `restore`，不用 `import`。`require` 在向量不相容或缺失時拒絕恢復，
避免靜默重新 embedding。恢復不提供現有業務帳號原子替換保證。
目標保持停寫；恢復失敗可能留下部分資料。

檢查使用者子樹前，先用源 `user_id` 註冊目標使用者。使用者目錄存在不代表使用者已註冊，
源 API Key 不會恢復。

核對恢復後的檔案/側邊檔案位元組、manifest 檔案與記錄計數、代表性可遷移標量/tag、
向量是否可用，以及已知查詢的檢索結果。對恢復後的索引子樹執行 `ov system consistency`。
檢查其他使用者子樹時，使用對應目標使用者的新金鑰和客戶端配置，不使用恢復管理員配置：

```bash
OPENVIKING_CLI_CONFIG_FILE=./target-alice.ovcli.conf \
  ov system consistency viking://user/alice/memories
```

按清單覆蓋相關使用者及路徑，並用新金鑰檢查使用者讀許可權。
要求 dense 逐位元組保留時，通過經過驗證的後端審計比較
規範化 float32 值；檢索成功本身不能證明向量相等。

下載校驗及所需恢復檢查全部通過後，才能將備份標為已驗收。

## 失敗處理與交接

| 故障 | 運維動作 |
| --- | --- |
| 排空超時、工作未解決、參與方失聯 | 不開始備份；解決工作或恢復服務後另約維護視窗 |
| 缺索引、向量不相容/hybrid、缺所需標量 | 修復或安排獨立匯出，不能靜默省略所需資料 |
| 歸檔期間源資料變化 | 廢棄本次歸檔，重新停寫並執行完整流程 |
| 歸檔失敗、取消或操作人掉線 | 恢復前查任務狀態；通過支援的任務控制或部署步驟終止活躍匯出，並確認已停止 |
| 下載返回 `412` | 任務尚未完成；查狀態，不能驗收備份 |
| 下載返回 `404` | 核對提交身份及保留期；過期後需重新安排維護視窗備份 |
| 下載中斷或 checksum 不匹配 | 保留期內重試同一完成歸檔；丟棄未經驗證的本地檔案 |
| 恢復請求超時 | 目標保持停寫；確認服務端工作停止後才能重試或重新初始化 |
| 隔離恢復失敗 | 目標不投入服務；確認恢復工作停止後，丟棄/重新初始化演練目標再嘗試 |

取消許可權取決於任務歸屬，ROOT 不能取消任務。不能把輪詢超時視為匯出已停止。
必須在終止活躍匯出前恢復服務時，將本次嘗試標為無效，並確保之後出現的結果不會被驗收。

交接記錄包含帳號/版本/配置標識、各寫入方停寫確認、排空證據、task ID 及完成元資訊、
checksum、備份位置、恢復結果、未解決限制、排空/歸檔/總停寫耗時、峰值 RSS 和臨時磁碟
用量。不記錄金鑰。
