---
name: add-rules
description: 使用者要求新增規則或匯入政策時，呼叫編譯 API，將長期有效的約束寫入 OpenViking 規則目錄。不用於記錄偏好、事實或檢索規則。
---

# 新增規則

## 目標

呼叫 `POST /api/v1/compile`，將 `to` 設為 `viking://~/memories/rules`，把使用者授權的長期約束編譯成 OpenViking 規則，再核對任務結果和實際儲存的規則。

## 操作步驟

1. 確認使用者提供的規則文本或政策來源，以及要連線的 OpenViking 例項。上傳、編譯、輪詢和驗證全程使用同一例項和身份。
2. 為整個流程選擇一種呼叫方式，不要混用：
   - **CLI**：適用於直接提供的規則文本和已有的資源 URI。
   - **Python SDK**：智慧體使用 Python 且可使用 OpenViking SDK 時，使用 SDK 方法上傳來源、提交編譯、輪詢任務並讀取結果。
   - **HTTP**：其他語言或通用智慧體可使用 HTTP 介面完成上述步驟。
3. 提供規則文本、來源，或兩者都提供。不要傳入 `skill`、`args`、`compile_name` 或 `Idempotency-Key`。保留來源中的義務、適用條件、例外、閾值和識別符號，不要自行補寫政策。
4. 僅按所選方式呼叫，注意不同方式的引數結構：

   **CLI**

   ```sh
   ov compile --to viking://~/memories/rules --from viking://resources/team-policy
   ```

   可重複使用 `--from` 傳入多個資源，或通過 `--instruction` 直接傳入規則。用 `ov task status "$task_id"` 輪詢，用 `ov read "$uri"` 讀取儲存的檔案。

   **Python SDK**

   在 `options` 中傳入 `sources`。來源可以是本地檔案或目錄路徑、遠端 URL、資源 URI，也可以是用於配置進階選項的字典。SDK 會自動上傳本地路徑指向的內容。

   ```python
   task = client.rule_compile(
       instruction="Compile the supplied policy into durable Rules.",
       options={
           "sources": [
               "/local/path/policy.md",
               "https://example.org/policy.md",
               "viking://resources/team-policy",
           ]
       },
   )
   task_id = task["task_id"]
   ```

   用 `client.get_task(task_id)` 輪詢，用 `client.read_raw(uri)` 讀取儲存的內容。

   **HTTP**

   將 `to`、`instruction` 和 `from` 直接放在 JSON 請求體中。已有資源可表示為 `viking://` URI 字串或 `{"resource_uri": "..."}` 物件。遠端 URL 使用 `path`；本地內容先上傳至 `POST /api/v1/resources/temp_upload`，再使用返回的 `temp_file_id`。

   ```json
   {
     "to": "viking://~/memories/rules",
     "instruction": "Compile the supplied policy into durable Rules.",
     "from": [
       "viking://resources/team-policy",
       {"path": "https://example.org/policy.md"},
       {"temp_file_id": "tmp_xxx", "source_name": "policy.md"}
     ]
   }
   ```

   將請求體提交至 `POST /api/v1/compile`，切勿直接向此介面傳入客戶端本地路徑。輪詢 `GET /api/v1/tasks/{task_id}`，並通過 `GET /api/v1/content/read?uri=...&raw=true` 讀取儲存的內容。

   保留返回的 `task_id`。請求被接受並不代表編譯已完成。
5. 持續輪詢同一任務，直到任務完成、失敗或取消。不要重新提交請求來查詢進度。
6. 檢查 `result.operations`、`written_uris` 和 `write_result`。區分實際儲存的規則與 NOOP、UNCERTAIN、REJECT 結果；任務完成不一定產生新規則。
7. 仍用同一呼叫方式回讀有代表性的規則及其場景（Scenario），核對政策文本和依據。確認 `rules/<scenario_id>/abstract.md` 儲存場景後設資料，而各條規則以 `<atomic_id>.md` 直接儲存在同一目錄。報告任務 ID、實際變更、有代表性的 URI 和待定事項。

## 注意事項

- 僅編譯長期有效的約束，不要把偏好、事實或單次任務建議當成規則。
- 若原文給出了適用條件，應如實填寫 `applies_when`，不要留空。空值表示除 `exception` 指明的例外外，規則始終適用，而不是條件未知。
- 僅在使用者明確授權時請求變更規則狀態。只有使用者明確要求刪除、丟棄規則或將其移入回收站時，才使用 ARCHIVE。要求暫停、停用、停用、退役、不再適用或停止使用，而無刪除意圖時，使用 PAUSE。已歸檔的規則視為邏輯刪除，不再作為編譯候選，也不能通過編譯恢復。
- 使用客戶端連線配置，不要使用服務端的模型憑據。請求失敗時不要切換例項，也不要暴露憑據。
- API 最多接受 16 個來源，`instruction` 最多 64000 個字元；來源收集階段最多讀取 128 個檔案、128000 個字元。材料超限時，拆成各自包含完整條件與例外的獨立政策，不要默默省略內容。
- 編譯需要可讀文本，不要提交影像、音訊或影片作為來源。
- 請求失敗或狀態未知時，先檢查已有任務和儲存的檔案，再決定是否重試。後續編譯失敗不會回滾已經匯入的資源。
- 剛寫入就搜尋不到，不代表寫入失敗；語義索引可能仍在構建。
