---
name: openviking-rule-search
description: 檢索適用於擬執行操作或擬給出答覆的有效 OpenViking 規則。需要根據已儲存的政策或約束核對任務時使用。
metadata:
  vikingbot:
    always: true
---

# 檢索 OpenViking 規則

在 `task_context` 中說明目標、物件、計劃執行的操作、已知事實和可能影響判斷的未知項。寫明可能觸發規則或例外的事實。

## 檢索適用規則

使用已獲授權的連線，確認連線指向目標 OpenViking 例項並使用預期的使用者身份。不要在命令、日誌或對話中暴露憑據。

- **Python SDK**：在已初始化的 `SyncHTTPClient` 上呼叫 `client.rule_search(task_context=task_context)`。如果是新建客戶端，先呼叫 `client.initialize()`，用完後呼叫 `client.close()`。使用 `AsyncHTTPClient` 時，對這些呼叫使用 `await`。
- **HTTP**：使用宿主環境中已認證的客戶端向 `POST /api/v1/rules/search` 傳送請求，將任務上下文放入 JSON 請求體，並讀取響應中的 `result` 欄位。

  ```json
  {"task_context":"Delete a generated report. The owner has not confirmed deletion."}
  ```

如果沒有可用的已授權連線或請求失敗，請說明未能完成核對。不要用通用搜索代替規則檢索，也不要假定沒有適用規則。

## 應用檢索結果

- 閱讀 `rendered`，並檢查結果中是否有 `warning`。`rules` 為空列表表示本次檢索沒有匹配到有效規則。
- 若返回不完整或輸出被截斷，按 URI 讀取缺失的規則，或分段檢查已儲存的結果。若仍無法完成核對，暫停擬執行的操作。
- 根據已知事實逐條判斷 `applies_when` 和 `exception`。檢索命中不能證明未知事實成立；應遵循所有適用約束。
- 重要事實發生變化，或先前結果已不在當前上下文中時，重新檢索。
