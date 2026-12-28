# 產物與統計協議

骨架與關聯目錄由附帶 CLI 生成；模組定義、歷史匯出、人員明細、Wiki 和最終校驗由執行 Agent 完成。
正文與 Mermaid 不能替代原始證據，數字必須可從明細重算。

## 工作目錄與讀者交付目錄

`work` 和 `output` 是兩個不互相包含的目錄，均在目標原始碼倉庫之外。
`work` 儲存可追溯的分析過程；`output`（遠端 Compile 的 `--to`）只接收讀者需要的文件。
不能把工作目錄整體同步到 Wiki，也不能僅把中間目錄改名隱藏後繼續上傳。
這裡是 Agent 組裝協議，不改變兩個已有 CLI 的引數或產物格式。

```text
<work>/                          # 不作為 Wiki 上傳
  run-manifest.json              # Agent：引數、版本、階段狀態、模型/提示版本
  facts/                         # extract_facts.py，含 docs-only 情況
    README.md
    meta.json
    files.jsonl
    skeleton.jsonl
    module-candidates.jsonl
    directory-paths.jsonl
    readmes.jsonl                # 原路徑、雜湊、範圍和 README 內容
    excluded.jsonl
    gaps.jsonl
  modules.json                   # LLM 聚類，主 Agent 凍結
  history/
    manifest.json                # Agent：來源、快照、視窗、各類覆蓋/內容雜湊
    events.jsonl                 # 標準化歷史，保留源事件與正文
  links-initial/                 # link_history.py 首輪，保留任務供追溯
    meta.json
    module-catalog.json
    module-event-links.jsonl
    unlinked-events.jsonl
    accepted-decisions.jsonl
    task-manifest.json
    tasks/<task-id>.json
  decisions/
    <task-id>.jsonl              # 每個任務執行者獨立寫入
    decisions.jsonl              # 主 Agent 合併
    manifest.json               # Agent：模型/提示、任務結果檔案與狀態
  links-final/                   # 帶 --decisions 重跑；結構與首輪相同
  generated/
    contributor-details.jsonl    # Agent：計數事件集合、角色、身份及視窗
    evidence-index.jsonl         # Agent：原始碼範圍/快照/歷史 URI 的引用對映
    unassigned-files.jsonl       # Agent：未進入模組的原始碼
    coverage.json               # Agent：解析、模組、歷史、人員與頁面缺口
    validation.json             # Agent：真實執行的檢查及失敗
  analysis/<module-id>.json       # 已讀原始碼/測試/事件與問答證據
  drafts/<module-id>.md           # 草稿，驗收後才進入 output

<output>/                        # 唯一的讀者釋出目錄
  README.md                      # 閱讀入口和導航
  index.md                       # 僅彙總本次實際生成的頁面
  modules/<module-id>.md          # 有 source 時為內碼表（可含 pulls 增補章節）；僅 pulls 且有原始碼依據時為演進頁
  evolution.md                   # 僅無 source 的 pulls 主流程：跨模組/主題的 PR 演進
  developer-profile.md           # 只要 from 顯式提供 pulls 就生成
  version-releases.md            # 提供 releases/tags 且有可讀記錄時生成
```

上表是所有輸入組合的產物並集，不是每次都生成的固定目錄。實際白名單：

| 顯式輸入角色 | 頁面 | 不生成 |
|---|---|---|
| 僅 source | README、index、程式碼 modules（有模組內容時）、必要圖表 | evolution、developer-profile、version-releases 及模組頁歷史章節 |
| source + pulls 和/或 releases | README、index、程式碼 modules（有模組內容時）與必要圖表；提供 pulls 時生成 developer-profile，按實際資料追加模組頁演進/評審章節，提供 releases 且有可讀記錄時生成 version-releases | 無資料支撐的演進/評審章節或版本頁不留空殼；有 pulls 時也不另生成 evolution.md |
| 僅 pulls（無 source） | README、index、developer-profile；有可展示材料時生成 evolution | 完整程式碼模組頁；未提供 releases 時不生成版本頁 |
| pulls + source | 固定程式碼產物、developer-profile；按實際資料追加模組內演進/評審章節 | 獨立 evolution、完整程式碼 Wiki 之外的第二套模組頁；無資料時不生成空章節 |
| pulls + releases（無 source） | README、index、developer-profile；按實際資料生成 evolution、version-releases | modules、原始碼圖表、完整程式碼模組頁 |
| 僅 releases | README、index；有可讀記錄時生成 version-releases | modules、evolution、developer-profile、原始碼圖表 |

每類輸入獨立判空：某一類為空只跳過它對應的頁面、表格或章節，不影響其他有資料的輸入；developer-profile 是例外，顯式提供 pulls 時即使為空也生成，並保留固定五列。
只有全部已提供的主輸入均確認為空時，不生成其他資料表、缺失頁或解釋為什麼缺資料的段落；顯式提供 pulls 時仍按前述例外生成 developer-profile；
讀取失敗在 work 與執行報告記錄，不能冒充空資料或成功完成。
有部分材料時僅生成可支撐的目標頁，缺口記入 work 與執行報告，不在正文解釋；
所有入口、頁尾與相對連結隨實際頁面裁剪。
work 中也只建立所執行階段的目錄；releases 不造空 facts/modules/history/links。
未提供的歷史角色記 not_requested；已提供但未讀到的歷史記 unavailable 與原因，
不把未讀取誤寫成 unavailable，也不把讀取失敗偽裝成空資料。
最終 Wiki 不含 references/；Skill 自身 references/ 方法檔案保留。

無候選任務時可直接將首輪關聯作為最終關聯，工作 manifest 指明實際目錄。
只交付 facts 時，其內自帶 README/meta 即可獨立使用。
最終 Wiki 引用的原始碼需保留版本/雜湊和範圍；若不隨包帶原始碼，引用真實原始碼瀏覽地址，
不能僅留下本機臨時路徑。私有資料沿用原許可權，不自動釋出。
有穩定原始碼/PR URI 時直接引用；原始碼快照的行範圍與讀取內容雜湊登記在 work 的 evidence-index，
不要把 snapshot ID 複製到每頁頁頭。歷史陳述連結事件正文，不只連結候選關聯 JSONL。
來源與統計口徑就近寫在對應頁面（模組頁、開發者畫像、版本釋出），不再生成集中的 references/sources.md；
無穩定來源連結時必要證據片段儲存在 work，不向讀者目錄傾倒過程檔案。
若使用者需要分析包，單獨交付完整 work（事實包保持自包含）；預設 Wiki 不攜帶它。

釋出前按允許目錄逐個複製驗收通過的頁面並檢查連結，禁止遞迴複製 work 到 output。
平臺若自動同步某目錄，就把該目錄僅作為 output，分析工作另選沙箱位置。

## 骨架欄位

`meta.json` 的實際 schema 為 `repository-outline-v1`：
`repo_id`、`repo`、`revision`、`source_sha256`、`status`、
`analysis_mode`、`counts`、`engines`、`versions`、`scope`、`warnings`。

- `analysis_mode` 為 outline/docs-only，`status` 為 complete/partial。
- `engines` 為實際使用的 python-ast/unparsed/header-unresolved；只有 Python 生成 AST symbol，其他語言保留檔案級證據。
- complete 表示已登記原始碼的抽取未記 gap，不代表呼叫圖或業務語義完整。
- `skeleton.jsonl` 記錄宣告路徑、閉區間行號、行數、符號與原始來源；resolution 固定 syntax。
- `source_sha256` 彙總所有未排除檔案的內容雜湊與完整路徑清單；`files.jsonl` 記錄已登記原始碼及保守降級 `.h` 的雜湊/總行數/前端。
  `.h` 為 `header-unknown` / `language_detection=unspecified`，提取器為 `header-unresolved`，
  只保留檔案級候選並記錄 `header-language-unspecified` gap；`.c` 按 unsupported/unparsed 保留檔案級證據。
- `directory-paths.jsonl` 保留檔案及目錄路徑。
- `module-candidates.jsonl` 含檔案與宣告候選，無識別原始碼時含 README 候選。
- 預設過濾和不可解析範圍分別寫 excluded/gaps；未知字尾在 `files.jsonl` 中沒有逐檔案記錄，但仍保留路徑並納入 `source_sha256`。

## 模組定義

`modules.json` 是關聯 CLI 直接讀取的物件；以下為合成示例：

```json
{
  "repo_id": "repo-123",
  "revision": "<facts-meta-revision>",
  "modules": [
    {
      "module_id": "resource-lifecycle",
      "name": "資源生命週期",
      "description": "資源建立、查詢、修改與刪除",
      "reason": "四個入口圍繞同一業務物件及校驗、儲存邊界",
      "basis": "source-and-facts",
      "members": [
        {"symbol_id": "<actual-symbol-id>"},
        {"path": "src/resource.py", "start_line": 40, "end_line": 72}
      ]
    }
  ]
}
```

倉庫與 revision 必須匹配骨架。每模組要求唯一非空 ID、名稱、聚類理由和非空 members。
member 可以是現存符號 ID、檔案/目錄路徑、檔案中的有效行範圍。
目錄成員展開為當前快照的下屬檔案；`.` 或 `./` 表示倉庫根目錄並展開全部檔案，不能附帶單個檔案的行範圍；檔案無範圍代表檔案級歸屬。
宣告成員自動取得路徑與行範圍；若同時填 path 必須一致。
使用粗粒度目錄成員時在工作記錄說明；正文仍需通過原始碼閱讀解釋實際業務函式和物件。
空倉庫沒有任何成員時不執行關聯 CLI，在 work/coverage.json 記錄無可組織內容；
讀者目錄不生成空模組頁或“無可組織內容”說明。只有 README/文件時可儲存文件成員供盤點，
但不得把文件路徑偽裝成實現模組或程式碼呼叫證據。

同一檔案/符號可屬於多個模組。測試按被測功能加入 members，跨模組測試允許多歸屬。
實現、測試、支撐檔案的角色另存 analysis 記錄，保留現有 CLI schema 不變。
主 Agent 儲存聚類決策和未分配範圍；不能把 tests 或未解析語言整體作為非核心丟棄。
模組改名優先保留 module_id；拆分/合併記錄沿革，並重建關聯。

## 關聯結果

`module-event-links.jsonl` 實際欄位為：

```json
{
  "event_id": "example/repo-123/pull_request/42",
  "module_id": "resource-lifecycle",
  "method": "path",
  "resolution": "evidence-backed",
  "evidence": {
    "path": "src/resource.py",
    "side": "new",
    "event_revision": "<event-after-revision>",
    "module_revision": "<facts-meta-revision>",
    "granularity": "file",
    "reason": "path-hit"
  },
  "input_fingerprint": "<actual-input-fingerprint>"
}
```

| method | 含義 |
|---|---|
| symbol-id | 同 revision 的精確符號 ID |
| path | 檔案路徑歸屬，不宣稱符號精度 |
| explicit-parent | 繼承已有系統父事件的模組，evidence 儲存 parent_event_id |
| llm-inferred | 子 Agent 或主 Agent 的候選歸類，evidence 儲存 reason/evidence_refs/task_id |

多條證據可指向同一 event/module pair，`link_records` 不等於關聯事件數。
父關係繼承 candidate 時仍為 candidate；不因傳播升級。
`unlinked-events.jsonl` 包括 pending / abstained / classified-as-candidate / awaiting-parent / inherited-from-parent，
因此檔案非空不一定表示還有未執行任務；`meta.pending_events` 只統計尚未回收的分類任務，
candidate/abstain 即使已處理，整體仍 partial。
實際任務/decisions 格式見 [指令碼用法](script-usage.md)。

當前 matcher 按檔案是否有命中判斷缺口，不對每個 hunk 的未歸屬片段做完整審計；
主 Agent 仍須核對模組覆蓋，不能將關聯成功率等同於全 diff 的語義覆蓋。

## 貢獻者與評審員口徑

Compile/Agent 計算並儲存原始事件 ID 集合，不能接受模型直接自報累計數量。

| 角色/維度 | 統計單位 | 注意事項 |
|---|---|---|
| 已落地程式碼貢獻 | 去重 merged PR 或未歸屬 PR 的可達 Commit | 同一 PR 的 Commit 不另加頂層貢獻；squash 需合併證據 |
| 程式碼作者 | Commit author / 已明確的共同作者 | PR 作者單列；無 Commit 作者資訊時只能稱 PR 貢獻者 |
| 提交執行者 | Commit committer | 不預設與 author 同一人 |
| 方案貢獻者 | 未合併 PR | 單列，不加入已落地程式碼貢獻 |
| 實際評審員 | 有 Review/評審內聯意見的不同 PR 數 | 請求評審不計；自評、機器人及系統事件單列 |
| 評審活動量 | Review 次數、內聯意見數 | 與已評審 PR 數分開 |
| 問題/討論貢獻者 | Issue、普通 Comment | 不預設視為程式碼作者或評審員 |

發生時間分別用 merged_at、獨立 Commit committed_at、Review submitted_at、Comment/Issue created_at。
updated_at 不因編輯正文增加一次活動；缺時間單列。
缺 PR 資料只展示 Commit 維度；缺 Review 資料可展示實際可識別的內聯意見，註明覆蓋範圍。
普通評論從 PR 繼承模組僅表示該 PR 涉及該模組，不證明評論者逐個評審了相關檔案。

預設不計算綜合分。程式碼貢獻名單按有確定證據的已落地貢獻單元數排序，
評審名單按實際已評審 PR 數排序；並列按最近活動時間、穩定 actor ID。
候選關聯數量單列，跨模組總數取事件集合並集。
預設展示全部符合條件人員，首頁可按已記錄的 Top N 擷取。
同名不合並帳號；身份對映需確認。歷史參與不推斷績效、個人背景或當前正式職責。

首頁模組表第三列“推薦review人”使用每模組的實際已評審 PR 數，取最高者、並列全部列出。
同一 reviewer 對同一 PR 的多次評審/行內意見去重；排除自評、機器人和僅受邀未評審者。
不將全倉評審頻次直接套到各模組。確定關聯的 reviewer 優先；候選模組關聯也可參與排序，
但含候選的結果必須標註“候選/含候選”，人數寫成“N 個 PR（含候選）”，不得稱為精確模組評審次數。
缺少實際評審記錄時該單元格留空，不寫佔位文字。推薦只說明歷史參與線索，不授予 Owner 身份。

明細至少儲存 module_id、actor_id、role、metric、count、event_ids、window、
resolution、identity_basis；count 必須等於其去重計數集合大小，另保留貢獻單元去重對映。
“主要參與模組”只統計本人 authored 且 merged 的 PR，最多 3 個，可合併 evidence-backed 確定關聯與 llm-inferred 候選；
預設按去重 PR 數排序，同一 PR/模組同時有確定和候選證據時只計一次並優先視為確定。
只有檔案級或 hunk 級增刪行可按模組歸屬時，才用模組行數作為次級排序依據；PR 級總行數不得分攤到模組。
含候選的模組必須標註“候選”或“含候選”。無 source、模組未凍結或無任何有依據的關聯時留空。
模組級活動統計可使用候選，但必須分別儲存 confirmed_pr_count 與 candidate_pr_count，頁面不得把候選數表述為精確模組次數；
全倉 PR、Review 與增刪行統計仍按原始事件精確計算，不需要模組關聯。

## 輸入組合與獨立頁

輸入角色與授權規則以 execution-config 為準：from 顯式提供原始碼、pulls 和/或 releases。
只有 source 時只編譯原始碼；同時提供歷史時，以程式碼為主體並按存在性併入增補。
pulls 只讀取顯式輸入，原始碼也必須顯式提供才可用於模組關聯；releases 只讀取釋出記錄。
讀者頁面目標與依賴讀取是兩個維度，不因為 pulls 需要原始碼就額外生成程式碼 Wiki。

`developer-profile.md`：只要 `from` 顯式提供 pulls（包括 `[pulls]` 和 `[source, pulls]`）就生成；未提供 pulls 時不生成。
貢獻表固定五列，開發者畫像使用自然語言歸納，不在單元格堆疊 PR 標題、編號或評審計數；
代表 event IDs、正文依據和模組聚合明細儲存在 work，不要求在畫像單元格中羅列 PR 連結。

`version-releases.md`（消費 releases/tags；提供 releases 且有可讀記錄時生成）：

- 僅收錄所提供 release 記錄中可核驗的版本、日期、型別、摘要；欄位缺失單元格留空，不用檔案/抓取時間替代。
- 未提供 releases 或記錄為空時不生成本頁、導航不出現，不造版本表；不以 git 標籤臨時拼版本頁。

## 演進、圖表與覆蓋

每個演進主題包括時間/適用版本、問題背景、討論方案、實際改動、驗證狀態、事件引用和參與者。
對沒有 diff 的事件仍需讀完正文及討論，解釋明確描述的變化；精確行級歸屬未知不能替代內容分析。
Issue→PR→Commit 鏈條必須有顯式關係；語義相似只作候選解釋。
圖表中的呼叫關係需要回讀原始碼或豐富事實證明，宣告骨架不能直接支援執行流程圖。

工作目錄中的 `coverage.json` 分開記錄：

- execution_status：complete/partial/blocked，表示流程是否執行完。
- analysis_mode：原樣記錄本包 meta 模式與 engines；外部語義事實另列，不覆蓋原值。
- history_coverage：每種集合的 complete/partial/unavailable/not_requested。
- 模組成員與未分配檔案、頁面完成狀態、候選/未關聯事件、身份缺口及統計視窗。

validation 只記錄已實際執行的檢查，按所選流程應用相應門檻：
source 使用 module-analysis 的現狀要求，pulls 使用其歷史/證據要求及模組演進模板，
releases 核對完整發布記錄，不套原始碼圖表或歷史關聯門檻；未提供的輸入不設驗收項。
所有指令碼成功不代表頁面合格；不把“需回讀核心邏輯”的佔位頁標記 complete。
依賴不可用時按本次輸入角色縮小有證據的交付範圍，不讀取未授權輸入或冒充完成。
