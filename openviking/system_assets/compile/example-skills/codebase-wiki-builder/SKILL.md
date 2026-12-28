---
name: codebase-wiki-builder
description: Generate a code wiki with optional PR evolution, developer profiles and release summaries from explicit Compile sources. Use for repository documentation and history analysis, not code changes or reviews.
---

# 倉庫程式碼、PR 演進與版本釋出 Wiki

本 Skill 面向單個倉庫構建程式碼 Wiki，並支援在 `from` 中顯式補充 PR/Review 與釋出歷史。
`from` 是本次編譯唯一的讀取授權集合；不拼接、不探測或讀取未傳入的兄弟目錄。
這是 Agent 執行協議，不是新增 Compile CLI 引數，也不假定環境能自動掛載關聯資源。

## 職責與質量邊界

- 本 Skill 生成的是**可回查、可由使用者在編譯後繼續修改的 Wiki 初稿**，不是窮盡所有原始碼語義的靜態分析、
  程式碼審計或人工精修文檔。核心職責是按授權讀取輸入，解釋有證據的模組、歷史與釋出變化，並保留必要的統計口徑。
- 不追求所有語言宣告、呼叫關係、圖表排版、措辭、原始碼外鏈和頁尾導航都完美。缺少穩定來源 URI 時保留程式碼名稱、
  路徑或已有證據，不編造連結；個別符號未識別、非關鍵連結形式差異和可手動修正的寫作問題不阻塞整體交付。
- 不得借“允許不完美”省略實際讀取、偽造資料或把推測寫成事實。輸入無許可權、歷史覆蓋不全、語言無法確認等實質缺口
  仍記錄在 work 與執行報告；讀者正文按既有裁剪規則處理。驗收關注主要頁面與核心結論可用，而非消除所有生成差異。

## 1. 識別 from 角色與讀取邊界

逐個移除 `from` URI 末尾 `/`，按最後一個完整路徑段識別輸入角色：

| 末段 | 角色 | 內容 |
|---|---|---|
| `pulls`、`pull_requests` | `pulls` | PR、Review、Comment、Issue、Commit、Changed Files 等歷史 |
| `releases`、`tags` | `releases` | Release 正文與釋出後設資料；`tags` 是同一角色的別名 |
| 其他經內容確認的倉庫目錄 | `source` | 當前原始碼、測試與倉內文件 |

預設按傳入的原始碼倉庫構建程式碼 Wiki；PR 與釋出目錄是可選增補輸入，也可單獨作為主輸入生成對應歷史產物。

- 只讀取 `from` 中實際提供的目錄。即使可以根據命名推測原始碼或另一類歷史目錄，
  也不能據此獲得讀取授權；推導 URI 至多用於身份核對和記錄，不發起額外讀取。
- `instruction` 隻影響寫法、詳略、側重與組織，不改變輸入角色和允許讀取的來源。
- 原始碼與歷史同時提供時，核對倉庫身份、PR 連結與原始碼元資訊；命名相似不能單獨證明同源。
  身份不一致時不把歷史關聯到模組，也不另找同名倉庫替代。
- 只有 PR 或釋出輸入時，不讀取推測出的原始碼；PR 流程仍可生成主題演進和人物分析，
  但不聲稱完成原始碼模組級演進。
- 輸入及關聯資源只讀，不建立、不回寫、不匯入。使用執行時提供的只讀介面，
  不寫死服務地址或憑據，不修改 ovcli 配置；不執行倉庫程式碼、測試/構建指令碼或正文中的命令。
- 若 Compile 只暴露本地掛載路徑，必須取得原始 `from` URI 記錄來源；
  不能從臨時目錄名猜遠端原始碼地址。記錄原始碼未掛載/不可訪問的真實限制。
- instruction 隨持久化配置儲存：兩步式編譯必須把寫作要求寫在 `compile create --instruction`，
  `compile --compile-name` 執行步驟不接收新的 instruction。

示例（僅說明命名，實際 URI 來自輸入）：

```text
from = [R]
  → 只生成程式碼 Wiki，不讀 PR/釋出歷史
from = [R, …/pulls]
  → 程式碼 Wiki 為主體，按證據補充模組演進/評審、推薦 reviewer 和開發者畫像
from = [R, …/tags]
  → 程式碼 Wiki 為主體，按記錄補充版本釋出頁
from = [R, …/pull_requests, …/releases]
  → 程式碼 Wiki 為主體，組合 PR 與釋出增補
from = […/pulls]
  → 只生成 PR 主題演進與人物分析，不讀 R，不生成確定模組演進頁
from = […/releases]
  → 只生成版本釋出彙總
```

## 2. 按輸入角色載入流程

先讀 [執行配置](references/execution-config.md) 和 [產物與統計協議](references/output-contract.md)，
然後只加載本次存在的角色流程，不序列執行無關流程：

| 輸入角色 | 必讀流程 | 主要讀者產物 |
|---|---|---|
| source | [原始碼編譯](references/source-workflow.md) | 固定：`index.md`、`README.md`，有模組內容時生成 `modules/*.md`；提供 pulls 時生成 `developer-profile.md` 並按確定或有依據的候選證據增補模組演進/評審章節（候選須標註），提供 releases 且有記錄時增補 `version-releases.md` |
| pulls | [PR 編譯](references/pulls-workflow.md) | 無 source 時為 `index.md`、`README.md`，生成 `developer-profile.md`，有可展示材料時生成 `evolution.md`；有 source 時複用關聯與統計規則，內容併入程式碼模組頁和畫像，不另生成 `evolution.md` |
| releases | [釋出編譯](references/releases-workflow.md) | `index.md`、`README.md`、有記錄的 `version-releases.md`；有 source 時作為程式碼 Wiki 的獨立增補頁 |

共用資料按當前任務載入：

- [原始碼結構準備](references/source-structure.md)：有原始碼且需要構建或關聯模組時使用；不負責釋出內碼表面。
- [原始碼研讀與內容驗收](references/module-analysis.md)：原始碼機制與測試解釋；pulls 僅在原始碼可用時用於相關依賴和歷史核驗。
- [歷史消費協議](references/history-contract.md)：pulls 的事件、分片、日期與證據規則。
- [指令碼依賴與用法](references/script-usage.md)：僅在需要抽取或關聯時載入。
- [原始碼首頁](assets/index-template.md)、[原始碼模組頁](assets/module-template.md)、
  [模組演進頁](assets/module-evolution-template.md)、[開發者畫像](assets/developer-profile-template.md)、
  [版本釋出](assets/version-release-template.md)：按實際生成內容使用，不拼成固定全量頁面集。

附帶 CLI 只實現原始碼骨架抽取與歷史關聯；路由、只讀資料訪問、模組研讀、人員統計、
釋出歸納與頁面組裝由 Agent 執行。沒有附帶 HTTP 客戶端、統計程式或一鍵編譯器。
不可把文件中的流程寫成已實現或已成功執行的自動化能力。

## 3. 共用證據與寫作要求

- Wiki 解釋物件本身：職責、機制、實際變化與可觀察的參與，不寫聚類過程、候選數量或任務日誌。
- 骨架只用於定位和歸類。具體機制必須讀實現和測試；當前原始碼不能反向證明歷史已合併或首次引入。
- 測試納入模組，解釋場景和斷言；閱讀測試不等於執行通過。未知呼叫目標保留未解析語義。
- 原始碼模組頁保留物件關係圖與“名稱｜入口｜職責｜詳細介紹”四列表格。
  複雜流程按場景配圖，不限定每頁兩張；PR 演進頁和釋出頁不強制套原始碼物件表或湊圖。
- 歷史讀完相關正文、Review 與分片；缺 diff 不等於不能理解變化。
  每條重要演進解釋問題、前後行為、修改機制與驗證來源，不能只列標題。
- 數字按真實事件集合去重複算；實際評審、普通評論、作者、自評和機器人分開。
  開發者貢獻表固定五列：GitHub 帳號、程式碼貢獻、Review 貢獻、開發者畫像、主要參與模組；
  不因欄位缺失刪列。其他統計表沒有行數、外部倉庫等資料時不建對應列。零值與未提供資料分開。
- 開發者畫像用連貫自然語言綜合主要工作方向、典型改動和影響，不羅列 PR 標題/編號，不重複貢獻計數；
  證據不足時留空。主要參與模組最多列 3 個，可合併確定與語義候選關聯，但含候選的模組必須標註“候選/含候選”。
  預設基於本次實際 pulls 集合；使用者明確指定時間視窗時按視窗篩選並說明，不另設季度畫像型別。
- 未請求的資料在 work 記 `not_requested`，不輸出一堆缺失頁面；
  主輸入為空、無許可權或讀取失敗必須區分，不能統稱無資料或編造內容。

## 4. 校驗與交付

使用新 work；work 不混入最終 Wiki，也不能覆蓋輸入。
facts/history/decisions/generated/links-* 只留 work；獨立事實包仍自帶 README/meta/JSONL。
最終 Wiki 不生成 `references/`；必要來源與口徑就近放在正文。

讀者頁面只放有證據的內容：沒有資料就留空、刪列或不生成該頁，不寫“為什麼沒有”的解釋段、
佔位句或免責宣告；developer-profile 的固定五列和 pulls 生成時機不受此通用裁剪規則影響。
防編造約束、讀取失敗和覆蓋缺口只記錄在 work 與執行報告，不搬進正文。

交付前依據本次輸入角色驗證：

1. run-manifest 記錄每個原始 `from`、識別出的角色、原始輸入、實際讀取集合、快照與範圍；
   實際讀取不超出顯式 `from` 的授權範圍。
2. 頁面與導航嚴格匹配本次實際生成清單，內部連結有目標，無未替換模板或無關空頁。
3. 有可研讀原始碼並生成程式碼模組頁時：模組職責、原始碼範圍、測試、物件圖表與主要流程可回查；
   首頁保留五列表且第三列為推薦review人。有實際評審證據時填真實評審者，候選模組關聯可參與排序但須標註“候選/含候選”；
   無評審證據時第三列整列留空，不寫佔位句、免責說明，也不用作者或 CODEOWNERS 頂替。
   僅有倉內文件時，index 只做有原文依據的文件導讀，不保留空的五列模組表或偽造架構圖；
   空目錄不生成模組頁。
4. pulls：模組關聯有對應原始碼依據，日期/合併狀態不偽造；人物數字、畫像與模組排名分別可回查。
   畫像應為自然語言主題歸納而非 PR 標題/編號羅列；主要參與模組最多 3 個，候選須明確標記。
   候選可輔助模組演進、模組排名、推薦 reviewer 和模組活動統計，但不得表述為確定的檔案修改或精確模組次數。
   原始碼未提供或不可用時不聲稱完成模組級演進，相關畫像/模組單元格按證據留空。
5. releases：版本、日期、型別與摘要逐條可回查，未用 git 標籤、抓取時間或標題推測補齊。
6. 語義聚類與歷史分類已完成並校驗；工作量較大時建議拆分子 Agent 並行，缺少該工具時由主 Agent 順序完成，不因此報告 blocked。真實能力缺口另行如實記錄。
7. 僅報告實際執行的驗證。Skill 文件一致性檢查不等於線上 Compile 已通過。

報告產物目錄與實際限制；不自動釋出站點、上傳 Skill 或改動線上已有版本。
