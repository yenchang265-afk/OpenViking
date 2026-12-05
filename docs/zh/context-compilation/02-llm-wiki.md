# 示例：LLM Wiki

將不同來源的材料整理成 Karpathy 風格的 LLM Wiki，即互相連結的 Markdown 知識庫。每頁圍繞一個實體、概念或問題，先給結論，再列出處；`index.md` 提供導航。

這套 Skill 會按頁面的檢索目的挑選最合適的頁面型別：

| 頁面型別 | 用於 |
|---------|------|
| `entity` | 有穩定身份的具名事物（人、組織、產品、專案、系統、資料集、標準、事件……） |
| `concept` | 可複用的思想、機制、模式、協議、心智模型 |
| `method` | 有前置條件、有序步驟、可驗證結果的可複用流程 |
| `comparison` | 在明確維度上對兩個及以上物件做並排評估 |
| `analysis` | 圍繞一個問題的跨來源結論 |
| `summary` | 單一來源的忠實數字化摘要（僅當 `--instruction` 明確要求時才生成） |

預設生成 `entity` 和 `concept` 頁面，其他型別按 Skill 中的條件生成。多個來源中的相關內容會合併到同一主題下。

Skill 原始碼：[openviking/system_assets/compile/example-skills/llm-wiki](https://github.com/yenchang265-afk/OpenViking/tree/main/openviking/system_assets/compile/example-skills/llm-wiki) · 視覺化指令碼：[examples/compile/graph-show/llm-wiki](https://github.com/volcengine/OpenViking/tree/main/examples/compile/graph-show/llm-wiki)

先確認[前置條件](01-overview.md#前置條件)，並在 OpenViking 倉庫根目錄執行以下命令。來源目錄需替換為自己的資料目錄。

## 第一步：準備來源

如果材料還沒進 OpenViking，先匯入。目錄型來源用 `ov add-resource`，單檔案可以用 `ov write`：

```bash
# 匯入一個目錄作為來源
ov add-resource ./my-research --to viking://resources/research --wait

# 或者寫入單個檔案
ov mkdir viking://resources/research
ov write viking://resources/research/notes.md \
  --from-file ./notes.md --mode create
```

確認來源已就位：

```bash
ov ls -r viking://resources/research
```

## 第二步：添加 Skill

LLM Wiki Skill 隨 OpenViking 一起發佈。每個帳戶都有一份唯讀副本 `viking://system/compile/example-skills/llm-wiki`，由伺服器映像檔直接提供，`--skill` 可直接使用。確認它已存在：

```bash
ov ls viking://system/compile/example-skills
# → viking://system/compile/example-skills/llm-wiki/
```

如需自訂此 Skill，請安裝一份可編輯的副本，並改用該 URI 作為 `--skill`：

```bash
ov add-skill openviking/system_assets/compile/example-skills/llm-wiki -p viking://agent/skills
```

## 第三步：執行編譯

LLM Wiki 在编译时通过随 Skill 安装的 `scripts/write_wiki.py` 保存每个页面，包括 `index.md`。使用 VikingBot 时，请先按[脚本执行配置](01-overview.md#使用-vikingbot-编译的-skill-里带有脚本时的特殊说明)选择 Direct 或 OpenSandbox，并确认脚本所在的宿主机或容器能运行 `python3` 和 `ov write`。

```bash
ov compile create --compile-name research-wiki \
  --from viking://resources/research \
  --to viking://resources/research-wiki \
  --skill viking://system/compile/example-skills/llm-wiki \
  --instruction "面向團隊檢索整理成 Wiki，保留每條結論的出處"
ov compile --compile-name research-wiki
```

- `--from` 可以重複或用逗號分隔，一次傳多個來源。
- `--to` 目錄不存在時會自動建立。
- 想要機器可讀結果加 `-o json`；命令會立即返回 `task_id`，用它查詢或取消任務：

```bash
ov task status cmp_01abc      # 檢視進度與最終結果
ov task cancel cmp_01abc      # 協作式取消
```

## 第四步：檢視產物

編譯完成後目標目錄裡就是一套 Markdown 知識庫。先看導航頁，再按需鑽進去：

```bash
ov tree viking://resources/research-wiki
ov read viking://resources/research-wiki/index.md
```

典型結構（頁面型別對應目錄）：

```text
research-wiki/
├── index.md            # 導航入口，型別 index
├── entity/
│   └── <標題>.md
├── concept/
│   └── <標題>.md
├── method/…  comparison/…  analysis/…
```

## 第五步：視覺化成互動式圖譜

在 Studio 中，於檔案系統頁面開啟產物資料夾，並將標頭從 **內容** 切換為 **圖譜**，即可在瀏覽器中探索同一張圖：點選節點檢視詳細資訊、搜尋、按頁面類型篩選，並逐跳擴大高亮的鄰居範圍。下方腳本則會產生一個獨立的 HTML 檔案。

`wiki_graph.py` 會**直接連線 OpenViking 服務**讀取 Wiki 頁面（不需要先下載到本地），把頁面按型別著色、按連結連邊，生成一個獨立的互動式 HTML：

```bash
python examples/compile/graph-show/llm-wiki/wiki_graph.py \
  viking://resources/research-wiki \
  -o research-wiki-graph.html \
  --title "研究知識庫"
```

用瀏覽器開啟 `research-wiki-graph.html` 即可。節點是頁面（按 `entity`/`concept`/`method`… 分色），邊是頁面之間的連結，點節點能看正文。

連線配置的解析順序和 `ov` 一致：命令列引數 → `OPENVIKING_*` 環境變數 → `~/.openviking/ovcli.conf`。遠端服務顯式傳參：

```bash
python examples/compile/graph-show/llm-wiki/wiki_graph.py \
  viking://resources/research-wiki \
  --url https://openviking.example.com \
  --api-key "$OPENVIKING_API_KEY" \
  -o research-wiki-graph.html --title "研究知識庫"
```

一次傳多個 Wiki，可以把它們畫在同一張圖裡對比：

```bash
python examples/compile/graph-show/llm-wiki/wiki_graph.py \
  viking://resources/wiki-a viking://resources/wiki-b \
  -o combined.html --title "兩個知識庫對照"
```

## 相關文件

- [上下文編譯概覽](./01-overview.md)
- [Knowledge Graph 示例](./03-knowledge-graph.md)
- [Agent Runtime API](../api/23-agent-runtime.md)
