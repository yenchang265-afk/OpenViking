# 執行輸入、角色、快照與恢復

本檔案約束 Agent 編排，不給現有 CLI 增加引數。先識別 `from` 中實際提供的角色，再檢查需要的依賴。
extract_facts.py 與 link_history.py 的介面和 schema 保持不變。

## 1. from 角色與授權

`from` 是一個或多個顯式來源目錄。逐個移除末尾 `/`，只按最後一個完整路徑段識別：

| 末段 | 角色 | 實際可讀取內容 |
|---|---|---|
| `pulls`、`pull_requests` | pulls | 該目錄中的 PR/Review 等歷史事件及分片 |
| `releases`、`tags` | releases | 該目錄中的 Release 正文與釋出後設資料；兩種名稱同義 |
| 其他目錄 | source | 經內容確認的原始碼、測試與倉內文件 |

`instruction` 不參與角色判定，也不能擴大讀取範圍；它只調整寫法、詳略與組織。

- 只讀取 `from` 顯式列出的目錄及其內部檔案。
- 不根據父目錄或倉庫命名拼接新的來源，不探測兄弟目錄。
- 根據命名推測出的倉庫或關聯 URI 只用於身份核對、來源記錄和證據引用，不構成讀取授權。
- 同時提供原始碼和歷史時，核對倉庫標識、PR 連結與原始碼元資訊；身份不一致時不做模組關聯。
- 僅提供歷史目錄時，即使能推測原始碼地址，也不讀取原始碼；按對應歷史流程的無原始碼降級執行。
- 本地掛載名不代替遠端 URI；缺少原始 `from` 時不能記錄真實來源。
- 帶 query/fragment 或 `.`/`..` 路徑段的輸入先規範化為明確目錄 URI，並保留原始值。
- 兩步式編譯的 instruction 只在 `compile create` 生效；`compile --compile-name` 不接收 instruction。

常見組合：

| 顯式 from | 執行範圍 |
|---|---|
| `[R]` | 只做原始碼現狀與程式碼 Wiki，不讀任何歷史 |
| `[R, pulls]` | 程式碼 Wiki + PR 歷史關聯、模組增補與開發者畫像 |
| `[R, releases]` | 程式碼 Wiki + Release 歸納與版本釋出頁 |
| `[R, pulls, releases]` | 上述內容按實際資料組合 |
| `[pulls]` | PR 主題演進、人物統計與開發者畫像，不讀 R |
| `[releases]` | 只讀取並歸納 Release 記錄 |

## 2. 輸入與工作記錄

| 輸入/記錄 | 適用範圍 | 約束 |
|---|---|---|
| input_uris、roles | 全部 | 儲存原始 from、規範化 URI、末段識別出的角色與路由依據 |
| instruction | 全部 | 儲存原文，僅用於寫作要求；不記錄“是否允許讀歷史”的語義判定 |
| source_uri | 顯式提供 source 時 | 原始碼主輸入；未提供時為空，不能通過推導補讀 |
| pulls_uri | 顯式提供 pulls 時 | pulls 主輸入及可選原始碼增補的歷史輸入 |
| releases_uri | 顯式提供 releases 時 | releases 主輸入及可選原始碼增補的釋出輸入 |
| repo_id | 全部 | 可核驗穩定倉庫身份；未知時不與其他資料合併 |
| repo、revision | 讀取原始碼時 | repo 為可讀本地快照或記錄遠端對映；只有本地 repo 才執行抽取指令碼 |
| work、output | 全部 | 本地 work 與 CLI 中間輸出使用新建空目錄且互不包含、均在輸入之外；Compile 的遠端 to 可複用並由平臺增量更新，Skill 不清空；to 只接收正文 |
| revision、exclude | 執行抽取時 | 僅作為指令碼內部選項，不是 Compile 請求引數；不因不生成 symbol 而排除語言或測試；非 Python 與 `.h` 保留檔案級降級，由 Agent 回讀原始碼 |
| 視窗/時區/知識截點/身份對映 | pulls、releases 按需 | 記錄真實來源；憑據只在執行時注入 |

Agent 在 `work/run-manifest.json` 記錄每個 input URI、角色、instruction 原文、
source/pulls/releases URI、requested_reads、actual_reads、快照/內容雜湊和各階段狀態。
未提供或未使用的 URI 可為空；推導得到但未讀取的 URI 必須與 actual_reads 區分。
未提供的歷史角色記 `not_requested`；已提供但讀取失敗記 `unavailable` 與原因，
不能偽裝成空資料。這些是編排記錄，不是對 facts/meta.json 或現有 CLI schema 的改動。

## 3. 版本與目錄隔離

- 原始碼：revision 採用呼叫方顯式提供的值，預設按全部未排除檔案的內容生成 snapshot ID；
  原始碼檔案雜湊變化時停止使用混合快照。
- 歷史：儲存實際事件欄位、版本、分片及雜湊；不能用當前行號套不同 revision 的 diff。
  當前原始碼與歷史提交分開。目標版本之後的討論不能回填為當時事實。
- releases：儲存原始釋出欄位及來源，不需要偽造原始碼 revision。
- work 不在 output 內；CLI out 為 work/facts 或 work/links-*，不能指向最終釋出目錄。
  每次使用新空目錄，禁止增量覆蓋舊事實。獨立事實包保留 README/meta/JSONL。
- 事實、modules、events 改變後舊 input_fingerprint 與分類決策失效；重新關聯並統計。
  機械步驟與已凍結決策可重放；首次 LLM 結論不保證位元組級一致。

## 4. 分角色執行與恢復

```text
有 source → 準備原始碼結構 → 研讀實現/測試 → 程式碼模組頁與首頁
         → 若顯式提供 pulls：並行讀取事件，模組凍結後關聯並按需增補演進/評審
         → 若顯式提供 releases：讀取完整發布記錄並歸納版本變化
有 pulls 無 source → 讀取完整事件 → 主題演進 + 人物統計/開發者畫像
有 releases → 讀取完整發布記錄 → 去重/分組/日期核驗 → 版本釋出頁
```

- 歷史讀取與原始碼準備可並行；關聯必須等待模組凍結，模組變更後下遊增補和統計重建。
- 某類已提供的歷史為空或不可讀，只跳過對應增補，不影響程式碼主體和另一類輸入的處理。
- 補交分類任務保持 facts/modules/events 與 batch-size 不變，合併已接受和新決策，
  在新目錄重跑；過期指紋、越界事件、重複決策和不合法引用必須修正。
- status=partial 不是免除原始碼回讀或歷史解釋的理由；未讀完分片仍是未完成。
  工作記錄標記受限階段，不把過程狀態搬進正文。
- 各類輸入獨立判空，空的一類只跳過對應產物；全部已提供主輸入均確認為空時才只生成 README/index，不寫缺失說明。
  主輸入不可讀則報告實際讀取失敗，不把失敗稱為空集合；不使用其他輸入的產物填補空白，不為未提供的輸入生成缺失頁。

## 5. 按需檢查依賴

- 需要執行原始碼抽取時檢查 Python ≥ 3.10；指令碼僅使用標準庫，不檢查或安裝外部語言工具鏈。
  Python 不可用時保留真實原始碼閱讀與手工證據，不暗裝業務依賴。
- 未提供 pulls 時不執行 link_history.py，不讀取任何評審或事件資料。
- 提供 pulls、可讀原始碼且有合法骨架/模組/事件時執行 link_history.py 關聯歷史；
  無原始碼或缺少合法 facts/modules 時跳過關聯，保留有證據的 PR 主題與人物分析。
- releases 只需要釋出資料只讀能力與頁面寫作，不檢查解析器或子 Agent 分類工具。
- LLM 聚類/待關聯事件歸類可按對應流程拆子 Agent 並行；無該能力或任務量較小時由主 Agent 順序完成，
  不因此報告 blocked。只有實際缺少讀取、寫入或其他必需能力時才報告對應受阻範圍。
- 遠端介面與鑑權由執行環境提供，不修改 ovcli 配置，不切換例項，不自動抓取外部網站。
  Key 不寫日誌、manifest 或 Wiki。讀取返回 401/403/404 時核實連線目標，不改用其他例項猜資料。
