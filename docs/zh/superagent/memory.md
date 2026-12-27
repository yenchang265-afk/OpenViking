---
description: "介紹 OpenViking SuperAgent 的記憶體系：例項在 OpenViking 中的目錄結構、按人隔離的偏好儲存、統一記憶工具、跨會話與跨 Runtime 連續性、SOUL.md 角色設定及多例項隔離。"
---

# 記憶

SuperAgent 的所有長期記憶都存放在 OpenViking 中，由 Core 統一讀寫。啟動外部 Runtime（Claude Code、Codex、Pi 等）時，Core 會關閉這些 CLI 自帶的 OpenViking 外掛：CLI 原生外掛分不清群聊裡每句話是誰說的，還會獨立召回和寫入，導致同一份對話被重複儲存。

## 存了什麼 {#what-is-stored}

每個 SuperAgent 例項在 OpenViking 中擁有獨立的使用者身份，所有資料都歸檔在該使用者的 `viking://~/` 空間下：

![例項專屬的 OpenViking 記憶目錄結構與讀寫工具：左側展示會話歸檔、自動提取記憶、按人隔離的偏好目錄、郵件/會議/資料資源與 SOUL.md 的路徑佈局；右側展示 Core 統一暴露給各 Runtime 的 5 組記憶工具，底部說明不可用降級與控制台監控](/superagent/18-openviking-memory-layout.zh.svg)

| 內容 | 來源與寫入方式 | 儲存位置 |
| --- | --- | --- |
| **對話記錄** | 守護程序將所有私聊、群聊和文件評論同步進 OpenViking 會話，每條標明說話人（`from=`）；未喚醒主模型的群訊息同樣完整同步 | 例項的 OpenViking 會話 |
| **人物、實體、事件** | 由 OpenViking 後臺從對話中自動提取，每個事件只儲存一份 | 例項的 `memories/` |
| **個人偏好** | 當有人說明“以後怎麼回覆我”時，通過 `openviking_remember` 顯式寫入 | `memories/preferences/owner/`（主人）、`memories/preferences/<名字>~<id>/`（其他人） |
| **郵件** | 收到郵件時先完整入庫，PDF、Word、Excel、PPT 等附件自動解析為可檢索文本 | `viking://~/resources/emails/` |
| **會議紀要** | 開啟飛書會議同步後自動收錄你參加的會議的智慧紀要與逐字稿 | `viking://~/resources/meetings/` |
| **定時器狀態** | 定時器定義及每次觸發的檢查記錄 | `viking://~/resources/superagent/<例項 ID>/timers-state.json` |
| **別人讓儲存的資料** | 群裡或私聊有人發連結或檔案要求“存一下”時匯入 OpenViking | 預設 `viking://~/resources/inbox` |

郵件和會議紀要的詳細用法見 [定時器、會議紀要與郵件](./timers-meetings-email.md)。

## 按人記偏好 {#preferences}

偏好按傳送者的渠道身份雜湊存放，不按顯示名匹配。主人在所有渠道共用 `owner/` 目錄；其他成員落在 `<名字>~<id>/` 目錄中，其中 `id` 由渠道身份雜湊生成，同名成員不會衝突，對方改暱稱後依然能定位到原目錄。

偏好歸屬由守護程序根據訊息的真實發送者決定，模型只傳入主題和偏好文本，不能指定目標目錄。例如群裡小王說“以後給我的回覆都用英文”，該規則只對小王生效；主人在私聊裡說“週報別超過五條”，會成為它在所有對話裡的常駐規則。

訊息送入模型前，Core 會自動附加主人的偏好和當前發言人的偏好（讀取上限 3 秒，超時直接放行不阻塞回復）。他人的偏好僅用於回應本人，絕不會轉述給第三個人。

OpenViking 後臺自動提取記憶時不會寫入偏好，也不會改寫 Agent 的名字或角色。如果有人要求“以後對所有人都這麼回”或“對某某換種態度”，它會先向主人確認。

## 它怎麼用記憶 {#how-it-uses-memory}

遇到需要背景或歷史結論的問題時，Agent 會先查 OpenViking：之前是否回答過、定過什麼結論、還有哪些未收尾的事。無論底層用的是哪一個 Runtime，Core 都提供同一套記憶工具：

| 工具 | 用途 |
| --- | --- |
| `openviking_find`、`openviking_search` | 語義檢索和關鍵詞檢索 |
| `openviking_read`、`openviking_list` | 讀取原文或瀏覽 `viking://` 目錄 |
| `openviking_add_resource` | 將連結或工作區檔案匯入 OpenViking 資料庫 |
| `openviking_remember` | 儲存、修改或刪除當前說話人的偏好 |
| `read_openviking_session_context` | 分頁讀取更早歸檔的原始對話 |

如果希望每次對話都自動先做一次語義檢索，可在 `config.json` 裡把 `agents[].ovAutoRecall` 設為 `true`（預設 `false`）。自動檢索只在高機率需要回復的入口執行（私聊、`@` 它的群訊息、文件評論、郵件等），不拖慢常規群訊息處理。

## 換會話、換 runtime、重啟 {#session-continuity}

正常執行時，各 CLI 沿用自己的原生會話和壓縮機制。一旦開啟新會話（執行 `/new`、通過 `/runtime` 切換引擎，或原原生會話異常中斷無法恢復），首條輸入會自動帶上 OpenViking 中最近的原始對話，更早的歸檔在需要時通過 `read_openviking_session_context` 按需讀取。例如從 Codex 切到 Claude Code，新會話仍然知道剛才在討論哪個 PR。

![記憶與上下文流轉：多渠道入站進入全域 Router 會話與 cognition_journal，按 epoch 映象到 OpenViking；待提交達到 24k token 觸發 turn_budget 提交併保留 24k 活躍原文，切換 Runtime 或新建會話時一次讀取 48k 原文](/superagent/03-memory-pipeline.zh.svg)

關於 24k 滾動提交、48k 原文讀取預算以及多成員隔離的底層實現，見 [記憶與上下文連續性](./memory-continuity.md)。

## 角色設定：SOUL.md {#soul}

角色設定（Soul）是一份普通 Markdown 檔案，預設存放在例項 OpenViking 使用者的 `viking://~/SOUL.md`（也可通過 `agents[].soulUri` 指向其他 `viking://` 路徑或本地檔案），由兩部分組成：

- **身份和職責**：它是誰、為誰工作、負責什麼範圍、在群裡的參與積極度和說話風格。
- **預設行為**：如何確認收到請求、是否彙報階段進度、最終結果如何呈現，以及私聊和群聊中的習慣。

初始化時 `ovsa setup` 提供兩套內建模板：**同事型**（`colleague`，作為工作群裡的協作同事）和**答疑型**（`qa`，回答產品問題並嚴守隱私與話題邊界）。目標路徑已有內容時會先詢問再覆蓋，後續版本升級也不會改動已有的 `SOUL.md`。

調整角色時，可以直接在 OpenViking 中編輯，或在主人私聊裡讓它修改，隨後重啟例項或傳送 `/new` 生效。關於主人或產品的事實知識應存進 OpenViking 記憶，不要堆在 `SOUL.md` 中。`SOUL.md` 可以收緊行為與披露範圍，不能放寬系統安全邊界（見 [資訊邊界](./groups-and-boundaries.md#information-boundary) 與 [Prompt 分層與字首快取](./prompts-and-cache.md)）。

> **注意**：早期版本的角色檔案位於 `viking://~/memories/soul.md`。當根目錄 `SOUL.md` 不存在或為空時系統仍會相容讀取該舊路徑，此相容最晚於 2027 年 3 月 31 日移除，請在此之前遷移到 `viking://~/SOUL.md`。

## 多個例項 {#multiple-instances}

每個例項都需要獨立的 OpenViking 配置（`ovConfig`）。通過 `ovsa setup` 新建例項時會自動建立獨立使用者身份，因此多個例項之間的記憶預設互不相通。使用 API Key 連線託管服務時按 Key 區分使用者：如果該 Key 已被另一例項佔用，嚮導會提示你明確確認是否共享記憶，或更換新的 Key。

同一個例項和同一個 OpenViking 使用者同一時間只應在一臺機器上執行；遷移到新機器前請先停掉舊機器上的程序。

## OpenViking 不可用時 {#when-openviking-is-down}

OpenViking 臨時不可達時不會中斷聊天收發：新會話暫時不帶歷史照常啟動，後臺持續重試同步並在恢復後補齊；已經在執行的原生會話不會被中途強行插入歷史。期間定時器操作會提示暫不可用，避免用空狀態覆蓋 OpenViking 中已有資料。如果啟動階段 OpenViking 明確拒絕配置或憑證（返回 4xx），守護程序會直接報錯退出。

開啟本地控制台（`http://127.0.0.1:3737`）的“記憶”頁，可以直觀看到對話已同步進度、收錄的郵件和會議紀要列表、`SOUL.md` 讀取來源，以及最近每條訊息附帶的偏好與檢索結果。
