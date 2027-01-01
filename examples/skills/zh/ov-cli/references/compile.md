# Compile

## 確認任務

- 對已儲存的任務，使用 `ov compile list` 和 `ov compile get "$name"`，複用已儲存的輸入。若匹配多項，請使用者選擇。檢視任務或產出不需要啟動執行。
- 要儲存新任務，先確認名稱、來源目錄、輸出目錄和編譯技能 URI（服務端執行的編譯方案）。通過只讀的目錄列表核對路徑。生成 Wiki 時，檢查 `viking://system/compile/example-skills/llm-wiki/SKILL.md` 是否可用。只有使用者提出排程需求時才詢問時間安排。
- 有多個來源時，重複使用 `--from`。輸出目錄必須與各個來源目錄分開，既不能相同，也不能互為父子目錄。
- 將缺失或有歧義的資訊合併為一個問題，不重複詢問已知項。優先使用宿主提供的提問卡片，否則在對話中詢問。得到答覆前不要寫入或執行任何任務。使用者取消時就停止。

只需用技能編譯一次時，執行 `ov compile --from "$source" --to "$target" --skill "$skill"`。它會立即開始，不建立具名任務，也不計入已儲存任務的執行歷史。

## 編譯規則

以當前使用者的規則根目錄為目標。提供 `--instruction`、一個或多個指向現有資源的 `--from` URI，或同時提供兩者。不傳 `--skill`、`--args`、`--compile-name` 和 `--idempotency-key`。

```sh
ov compile --to viking://~/memories/rules --instruction "Confirm before deleting files."
```

重試前用 `ov task status "$task_id"` 檢視狀態。每次受理提交都會建立一個獨立任務。

## 儲存或更新

```sh
ov compile create --compile-name "$name" --from "$source" --to "$target" --skill "$skill"
```

後續命令使用返回的 `compile_name`。若要在建立時設定每天 UTC 10:00 執行，新增 `--args '{"auto_update":true,"update_schedule":{"frequency":"daily","hour":10,"minute":0}}'`。時區不明確時先確認，並將當地時間及星期幾換算為 UTC。定時執行要求服務端啟用排程器。

更新已有任務時，只更改使用者要求的欄位。用 `ov compile update "$name" --instruction "$text"` 更改編譯指令。要設定與上例相同的排程時間，執行：

```sh
ov compile update "$name" --auto-update true \
  --update-schedule '{"frequency":"daily","hour":10,"minute":0}'
```
按小時間隔排程時改用 `{"frequency":"hourly","interval_hours":5,"minute":15}`（間隔 1–23 小時，`minute` 可選）。

使用 `--auto-update false` 暫停。恢復時，同時傳入 `--auto-update true` 和指定 UTC 排程時間的 `--update-schedule`。新的 `--from` 會替換所有來源，更改 `--to` 會重置增量基線，`--args` 會替換本次提供的頂層鍵。要移除 `args` 中已儲存的鍵，使用 `--unset-arg <key>`。遇到修訂衝突時，重新讀取配置並檢查此間的變更，再決定是否重試。更新後核對儲存的配置。儲存和更新都不會立即發起執行。

## 執行並核驗已儲存的任務

只在使用者要求時提交執行。每次有意發起新的執行時都生成新的 UUID。

```sh
key=$(uuidgen)
ov compile --compile-name "$name" --idempotency-key "$key"
```

超時後重試時，使用相同的鍵、身份和引數。若鍵已丟失，再次提交前先檢視歷史。用 `ov task status "$task_id"` 或宿主提供的任務工具檢查進度。任務 ID 只能證明已提交。

```sh
ov compile runs list "$name"
ov compile runs get "$name" "$task_id"
ov compile runs outputs "$name" "$task_id"
```

從歷史記錄中選擇使用者指定的那次執行。列舉執行記錄和輸出時，如需更多結果，將 `next_cursor` 傳給 `--cursor` 繼續翻頁。報告執行狀態和實際發生變更的 URI。若 `result.completion_status` 為 `noop`，報告 `meta.noop_reason` 並說明沒有生成新輸出。
