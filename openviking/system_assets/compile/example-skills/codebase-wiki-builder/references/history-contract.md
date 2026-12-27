# 已匯入歷史的消費協議

本協議供顯式提供 pulls 或 pull_requests 輸入的編譯使用；pulls_uri 直接取對應的 `from` 目錄。
原始碼只在 `from` 同時顯式提供時讀取和關聯，未提供 pulls 時不載入歷史，releases 不讀取本集合。
不根據目錄命名拼接或探測原始碼地址，也不規定 pulls 內部組織、匯入排期、切分或向量化方式。
使用環境已有隻讀介面訪問本次 pulls，不能虛構 HTTP 路徑或鑑權方式，也不回寫該目錄。
下列協議是匯出給本包指令碼的本地格式，不聲稱 OpenViking 原始記錄已經使用這些欄位。

## 讀取與覆蓋

讀取 Commit、PR、Review、Comment、Issue，以及各自 Changed Files。
逐類使用實際可得資料，缺失的 Changed Files/diff 跳過，不阻塞原始碼研讀或演進總結。
一個事件可能分成多個檔案：先列出其分片，再按序讀完整正文、討論、Review。
僅取 `_1.md` 不能稱為完整 PR；後續分片未讀不能判定作者、Review 或 Commit 記錄缺失。
相關重點事件必須讀完可用分片後進入模組正文；大集合分批續讀，記錄實際讀取範圍。
先按穩定倉庫身份、事件 ID 與實際清單讀取，檢索用於補充線索。
固定快照或儲存讀取內容雜湊，避免把滾動更新中的不同版本混為一次統計。
在 `<work>/history/manifest.json` 儲存：

- 實際 root URI、snapshot ID（若有）、repo_id、讀取時間、歷史視窗、知識截點。
- 每種事件和 Changed Files/子事件的 complete/partial/unavailable/not_requested。
- 已讀頁數、平臺宣告總量（若有）、has_more、截斷/許可權缺失原因。
- 源 URI、標準化事件 ID、內容雜湊對映；模型提示/決策不得覆蓋原文。
- 每事件分片清單、已讀分片、缺片/截斷狀態。PR 數量、已列舉數量與正文讀取完整性分別記錄。

top-k 檢索不能證明完整；讀取失敗不等於無歷史，未提供 Review 不等於沒人評審。
陣列未知時使用 `[]` 並另寫 coverage，不能用空陣列冒充 complete；CLI 陣列欄位不接受 null。
時間缺失不得以抓取時間冒充活動時間。
用於演進時間線的 PR 日期優先取已確認的合併時間；僅有建立時間時明確是“提出”該變化。
Review/Comment 時間只用於相應評審或討論，不能代作 PR 的建立/合併時間。
保留原始時間及其欄位來源，統一時區後再排序和顯示日期；時間不可得的事件單列“日期未提供”。

## 事件欄位

`events.jsonl` 每行一個 JSON 物件：

| 欄位 | 約束與用途 |
|---|---|
| `event_id` | 必填、穩定唯一；建議 provider/repo/kind/source_id 組合，勿用標題作 ID |
| `repo_id` | 必填；執行原始碼關聯時必須與骨架/模組相同，沒有原始碼時仍保留事件所屬倉庫身份 |
| `kind` | 使用 commit / pull_request / review / comment / issue |
| `title`、`body` | 原始文本或明確標記的截斷文本，供語義分類 |
| `source_uri`、`source_url`、`evidence_refs` | 原資料可追溯引用；候選決策引用須來自此事件或 event_id |
| `actor`、`author`、`committer` | 保留平臺穩定人員 ID，角色不得混同 |
| `occurred_at` 及原始時間欄位 | 事件排序與對應統計時間 |
| `state`、`merged_at`、版本欄位 | 區分提案/合併/撤回和當前程式碼 |
| `changed_files_status` | complete / partial / unavailable / not_requested；未知不能預設偽裝完整 |
| `changed_files` | 檔案及差異陣列；無可用資料為 []，配合覆蓋狀態 |
| `symbols` | 可選精確符號陣列，每項 `{symbol_id, revision}`，名稱不等於 ID |
| `parent_event_ids` | 已有系統證據的父事件陣列，不從標題猜測 |
| `coverage`、`content_hash` | 補充各類欄位缺口與凍結內容版本；CLI 保留但不代替 Agent 的覆蓋核對 |

只有 event_id/repo_id 由 CLI 做最小必填檢查；業務欄位的存在性與語義由 Agent 核實。
`changed_files_status` 預設按 unknown 處理，不得視為 complete；已有檔案命中也不能消除該覆蓋缺口。
同 ID 內容相同可去重，內容衝突報錯；不同型別即使平臺編號相同也必須使用不同 ID。

各型別需要額外保留：

| 型別 | 需要消費的資訊 |
|---|---|
| Commit | SHA、parents、message、author、committer、authored_at/committed_at、目標版本可達性、已證實 PR 關聯 |
| PR | author、base/head/merge SHA、state、created_at、merged_at、Commit 清單/完整性、合併策略、顯式 Issue 關聯 |
| Review | PR ID、reviewer、state、submitted_at、reviewed commit；被請求評審名單不能替代實際 Review |
| Comment | parent、作者、正文、comment_kind、建立時間；內聯意見保留路徑、範圍、側與 reviewed/original revision |
| Issue | 作者、正文、狀態、建立/關閉時間、顯式 PR/Commit 關聯；關閉不自動錶示實現完成 |

PR 的關聯 Commit、評論的父 PR 等只能按已知系統關係填 `parent_event_ids`。
選定傳遞方向，避免為了關聯而構造無意義雙向迴圈。
普通評論可繼承父事件的模組，但不證明評論者逐個評審了所有檔案。

## 路徑和 diff 欄位

```json
{
  "event_id": "example/repo-123/pull_request/42",
  "repo_id": "repo-123",
  "kind": "pull_request",
  "title": "統一資源建立與更新校驗",
  "body": "兩個入口共用資源約束。",
  "source_uri": "<actual-event-uri>",
  "changed_files_status": "complete",
  "changed_files": [
    {
      "old_path": "src/resource.py",
      "new_path": "src/resource.py",
      "before_revision": "<base-sha>",
      "after_revision": "<head-sha>",
      "diff_status": "complete",
      "hunks": [{"old_start": 40, "old_count": 6, "new_start": 40, "new_count": 12}]
    }
  ],
  "symbols": [],
  "parent_event_ids": []
}
```

這裡是合成示例；source_uri/revision 必須換成真實資料，不能原樣關聯生產倉庫。
路徑相對原始碼根，用 `/`，不含 `..` 或絕對路徑。
新增/刪除檔案不存在的一側省略路徑；hunk 兩側均保留非負 start/count，count=0 不產生相交區間。
僅有路徑也可關聯，不生成偽造 diff。內聯評論自身定位可規範化為該 reviewed revision 的單側 hunk，
另一側 count=0；標明 `comment_kind=inline`，不要複製整個 PR 的 Changed Files。

本指令碼只有當前骨架：

- 已有 `parent_event_ids`、至少一個父事件在本次輸入中，且自身沒有 `changed_files`、`symbols` 的事件不單獨建立 LLM 分類任務；
  等待父事件分類後通過 `explicit-parent` 繼承模組關聯，狀態記為 awaiting-parent/inherited-from-parent。
  父事件均不在本次輸入中時，該事件仍建立分類任務。
  自身有檔案或符號證據的內聯評論、Commit 等仍獨立處理。
- 同 revision 的 symbol_id 可形成符號級證據；Changed Files 路徑命中形成檔案級證據，不根據 hunk 與模組行範圍生成精確行級歸屬。
- 符號版本不一致時不採用該 symbol-id；diff 不完整或 hunk 缺失不影響已有路徑證據，但相應覆蓋缺口仍需記錄。
- 不切換歷史版本或推導多版本重新命名鏈；找不到路徑/符號時進入候選歸類，可由子 Agent 或主 Agent 完成。

## 語義候選與版本結論

缺定位/截斷/匹配失敗事件保留原文和模組描述，進入分類任務；可並行分給子 Agent，也可由主 Agent 順序處理。
LLM 只能提出模組候選或 abstain，不能創造 PR↔Commit 系統關聯、人物身份或已合併狀態。
未合併 PR、目標版本之後的討論、非祖先 Commit 分開呈現。
歷史關聯僅提供演進線索；是否影響當前程式碼需要原始碼與版本證據複核。
候選關聯可用於模組演進正文、主要參與模組、推薦 reviewer 和模組活動統計，但必須保留“候選/含候選”標記；
同一 PR/模組的確定證據優先且不重複計數，confirmed/candidate 數量分別儲存，候選不得升級為確定檔案修改關係。

## 進入 Wiki 前的內容分析

分類決策只是導航。原始碼可讀時撰寫者必須回讀事件原文和對應原始碼、測試，回答問題場景、前後行為、
改動機制、設計取捨、驗證與剩餘問題。只列 PR 標題不能通過驗收。
正文中的明確陳述可以用“PR 描述……”準確轉述；原始碼說明當前行為；
兩者相符不自動證明精確行級變更或合併狀態。推理說明依據，不偽造 diff。
候選標籤和任務 ID 留在 work，正文對具體不確定結論作簡潔說明。
實際審批和評論從完整分片中提取，機器人總結與人工評審分開。
原始碼不可用時只交付基於 PR 原文的主題演進與開發者畫像，明確其證據邊界；
不製造確定模組歸屬、不聲稱已核實當前實現。此時跳過需要 facts/modules 的關聯 CLI。
