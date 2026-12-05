# 上下文編譯

將燈塔專案的四份資料整理成一份小型 Wiki，開啟正文核對來源和未知事項。

## 認識 LLM Wiki

LLM Wiki 利用大模型，將分散在文件、會議記錄和反饋中的資訊，整理成按主題組織、相互連結的 Markdown 知識庫。同一專案或概念的相關內容可以彙集到一頁，通過導航頁瀏覽，並保留指向原始資料的引用，方便讀者和 Agent 查閱、核對與複用。

例如，燈塔專案的目標、反饋流程和準備事項分佈在四份資料中。編譯後，一篇專案頁面就可以串起這些資訊，標明尚未確定的日期和預算，併為關鍵事實附上來源。後續瞭解專案時，可以先閱讀這篇頁面，再沿引用檢視細節。

OpenViking 通過 LLM Wiki Skill 定義整理方式，由 Compile Runtime 讀取來源並生成頁面。生成的 Wiki 可繼續用於閱讀和檢索；關鍵結論仍需結合原始資料核對。下面用燈塔資料完成一次編譯。

## 準備來源與技能

本頁需要已配置 Compile Runtime 的服務。本機預設使用已安裝 `openviking[bot]` 並以 `--with-bot` 啟動的 VikingBot，模型和連線配置見[快速開始](02-quickstart.md)。

先完成[資料檢索](08-resources.md#準備資料)的資料匯入，確認 `viking://resources/onboarding-zh-v1` 可讀取。下載 [Wiki Skill v1](/quickstart/llm-wiki-v1.zip)，安裝到有寫許可權的共享技能目錄：

```bash
ov add-skill ./llm-wiki-v1.zip -p viking://agent/skills --wait
ov read viking://agent/skills/llm-wiki/SKILL.md
```

這個樣例包包含專案自帶的 LLM Wiki Skill。編譯將呼叫模型並在下面的新目錄中寫入產物。

對於圖片來源，Compile 送給模型的臨時圖長邊最多為 2,048 畫素，內聯大小最多為 3.75 MiB。符合兩項限制的圖片原樣傳送。較大的靜態圖按需縮放或壓縮，引用仍指向原始資源。原圖下載前檢查 20 MiB 的大小上限，超過 2,400 萬畫素的圖片會在解碼前被拒絕。

## 提交編譯

先建立命名配置，儲存來源、目標、Skill 和可選的 `--instruction`、`--args`。

```bash
ov compile create --compile-name lighthouse-wiki \
  --from viking://resources/onboarding-zh-v1 \
  --to viking://resources/onboarding-wiki-v1 \
  --skill viking://agent/skills/llm-wiki \
  --instruction "請用中文生成一個 index.md 和一篇 entity/lighthouse.md。正文圍繞隔離網路中的反饋試點，綜合專案、反饋和會議資料，保留完整來源 viking:// URI，明確未知日期。僅在目標目錄寫入。"
```

配置只需建立一次。按名稱提交編譯：

```bash
ov compile --compile-name lighthouse-wiki
```

執行時會複用配置中已儲存的 `from`、`to`、`skill` 和 `instruction`。

記錄返回的 `cmp_...` 任務 ID，查詢進度：

```bash
ov task status <cmp_task_id>
```

每隔 5 秒檢視一次，先觀察最多 5 分鐘。狀態為 `completed` 後讀取產物；仍在執行時可稍後再查，或用 `ov task cancel <cmp_task_id>` 請求取消。失敗時檢視任務錯誤和 Compile Runtime 配置。

編譯完成後，目標目錄中應包含導航頁和專案正文。你可以參考 [Wiki 正文示例](/quickstart/wiki-output-zh-v1.txt)，瞭解內容組織和來源引用方式，再按下文核對生成結果。

首次執行執行全量編譯，後續執行使用上次成功的增量基線。名稱必填，由漢字、ASCII 字母、數字、下劃線或連字元組成，純 ASCII 名稱最多 64 個字元，含漢字的名稱總長最多 32 個字元，首字元不能是連字元，區分大小寫，在同一 account 的同一使用者內唯一；不同使用者可以使用相同名稱。定時計劃和呼叫時間說明見[配置與執行介面](../api/23-agent-runtime.md)。

直接傳入 `ov compile --from … --to … --skill …` 的寫法已棄用，仍可執行一次性全量編譯。

如需更換 Compile 的儲存後端，參見[服務端配置](../guides/01-configuration.md#compile-store)。

## 開啟正文

```bash
ov tree viking://resources/onboarding-wiki-v1
ov read viking://resources/onboarding-wiki-v1/index.md
ov read viking://resources/onboarding-wiki-v1/entity/lighthouse.md
```

如果實際檔名與指令不同，可從 `tree` 和導航頁找到正文 URI。核對以下內容：隔離網路條件、離線安裝包與本地目錄、每週五匯出反饋、模板與演練準備，以及尚未確定的日期和預算。開啟正文引用的來源，逐項確認依據。

| 情況 | 檢查方向 |
| --- | --- |
| Runtime 不可用 | 服務端是否安裝 Bot 依賴並啟用編譯執行端 |
| 找不到來源或 Skill | URI、讀許可權與前置處理結果 |
| 正文缺少依據 | 檢查實際讀取記錄和來源引用，補充編譯指令後使用新目標重試 |

完成標誌是一篇可閱讀、可導航且關鍵事實有來源支援的正文。檔案結構、頁面型別和視覺化見 [LLM Wiki 示例](../context-compilation/02-llm-wiki.md)。清理時確認演示目標目錄，保留需要的產物後在 Studio 中刪除。
