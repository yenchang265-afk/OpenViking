---
description: 理解 OpenViking 覆蓋資源解析、會話提交與記憶提取、技能安裝、FS 寫入和上下文編譯的統一提取、語義佇列與向量化流水線。
---

# 上下文提取

OpenViking 將所有靜態上下文寫入——**資源匯入**、**會話提交與記憶提取**、**技能安裝**、**檔案系統直接寫入（`fs write` / `mkdir`）**以及**上下文編譯**——匯聚到同一套雙層儲存（RAGFS + 向量索引）和非同步語義佇列（`SemanticQueue → EmbeddingQueue`），產出可檢索的 L0 / L1 / L2 分層上下文。

<IngestionPipelineDiagram />

## 寫入與提取入口總覽

不同上下文型別在進入語義佇列之前擁有各自的前置入口，落盤後共享同一套目錄語義重新整理與向量化機制：

| 入口 | 處理鏈路 | 預設根 URI | 說明 |
| --- | --- | --- | --- |
| **資源匯入 / Watch** | Parser → `TreeBuilder` → RAGFS → `SemanticQueue` | `viking://resources` | 個人私有資源顯式指定 `viking://~/resources/...`；支援 Watch 持續同步 |
| **會話提交與記憶提取** | 兩階段歸檔 → `SessionCompressorV3` → `MemoryUpdater` → `SemanticQueue` | `viking://~/sessions`、`viking://~/memories` | 支援 Peer 記憶空間與 Agent Evolution 演進 |
| **技能安裝** | Skill 寫入（`SKILL.md` 與附件）→ `SemanticQueue` | `viking://~/skills` | 支援安裝到帳號共享的 `viking://agent/skills`；L0 來自元資訊，L1 取 `SKILL.md` |
| **FS 直接寫入 / `mkdir`** | 路徑鎖下寫入 RAGFS → `SemanticQueue` / 伴隨檔案重新整理 | 任意可寫名稱空間 | 直接更新已有 `.abstract.md` / `.overview.md` 正文僅重建對應向量，不重跑語義生成 |
| **上下文編譯** | 編譯任務產出衍生頁面或規則 → 寫入目標目錄 → `SemanticQueue` | 目標資源/記憶/規則目錄 | 增量編譯，產物與普通上下文統一檢索 |

> **即時上下文（Live Context）例外**：掛載遠端 MCP 工具時只索引工具與節點描述，不落盤靜態內容；完整讀取 L2 時即時呼叫上游 MCP 工具並返回 `## Live Result`（見[即時上下文](../features/live-context.md)）。

解析與目錄語義生成是兩個獨立階段。部分解析器會呼叫模型或外部解析服務，因此解析階段也可能產生 LLM 呼叫。匯入與提交介面通常在後臺處理完成前返回 `task_id`，執行依賴新內容的檢索前應先確認任務已完成（見[系統與運維 API](../reference/api/system-and-ops.md)）。

## 資源解析與程式碼骨架提取

### 1. 解析器與文件分節

Parser 將原始輸入轉換為臨時目錄（本地磁碟或 AGFS）中的結構化檔案樹：

| 格式 | 解析器 | 副檔名 | 說明 |
| --- | --- | --- | --- |
| Markdown | `MarkdownParser` | `.md`、`.markdown` | 按標題層級與字元上限分節 |
| 純文本 | `TextParser` | `.txt` | 已支援 |
| PDF | `PDFParser` | `.pdf` | 已支援 |
| HTML | `HTMLParser` | `.html`、`.htm` | 已支援 |
| 程式碼 | `CodeRepositoryParser` | `.py`、`.js`、`.go` 等 | 遵循 `.gitignore` 並忽略常見非程式碼目錄 |
| 圖片 | `ImageParser` | `.png`、`.jpg` 等 | 依賴媒體配置 |
| 影片 | `VideoParser` | `.mp4`、`.avi`、`.mov`、`.mkv`、`.webm`、`.flv`、`.wmv`、`.ts` | `.ts` 僅支援 MPEG-TS；依賴媒體配置 |
| 音訊 | `AudioParser` | `.mp3`、`.wav`、`.ogg`、`.flac`、`.aac`、`.m4a`、`.opus`、`.ac3` | 依賴媒體配置 |

**Markdown 分節策略**：`MarkdownParser` 按標題與 `max_section_chars`（預設 `2000`；舊配置 `max_section_size` 與 `section_size_flexibility` 僅做相容保留）合併短節、拆分長節。普通文本遵守字元上限，過長表格行保持完整。需要保留單檔案時可在支援的匯入中傳入 `parse_mode="no_split"`（見[資源與內容 API](../reference/api/resources.md)）。

### 2. 目錄樹定位與持久化

`TreeBuilder` 檢查解析產物並確定最終目標 URI（預設根路徑為 `viking://resources`；個人私有資源須顯式指定 `viking://~/resources/...`）。隨後匯入處理器在路徑鎖保護下將內容寫入 RAGFS、將語義處理任務加入佇列，並清理臨時產物。

### 3. 程式碼骨架提取

程式碼檔案統一採用固定的骨架提取流程（長短檔案一致，不按語言單獨配置引數）：

1. 若該語言已有官方維護的 `tags.scm` 規則，優先使用 tags query 提取 import、類、方法與函式等符號。
2. 否則使用 `tree-sitter-language-pack.process()` 提取。
3. 僅當上述結構化方式均無可用結果時，回退到 `semantic.code_summary`。

## 會話提交與記憶提取

會話（Session）遵循 **建立 → 互動 → 提交** 三個階段（使用前必須顯式建立，按 ID 獲取不會隱式新建），將多輪對話歸檔並提煉為長期記憶。

每條訊息（`msg_{UUID}`）包含 `role`（`user` 或 `assistant`）、時間戳以及一個或多個訊息片段（Part）：

| Part 型別 | 承載內容 | 在記憶提取中的作用 |
| --- | --- | --- |
| `TextPart` | 文本內容 | 核心對話語料 |
| `ImagePart` | 圖片 URL（含 `detail`） | 提取記憶時由已配置的 VLM 轉為文本描述 |
| `ContextPart` | 上下文引用（`uri`、`context_type`、`abstract`） | 記錄本輪迴答實際引用了哪些上下文 |
| `ToolPart` | 工具呼叫入參與輸出 | 為任務案例（`case`）和執行軌跡（`trajectory`）提供依據 |

### 兩階段提交與歸檔

會話提交（`commit`）將請求內完成的輕量歸檔與耗時的後臺 LLM 處理拆分為兩個階段：

1. **階段 1：歸檔準備（請求內同步）**
   - 在會話路徑鎖保護下分配歸檔編號（`archive_001`、`archive_002`…），按提交引數劃分歸檔訊息與保留訊息（預設歸檔全部當前訊息）。
   - 將歸檔切片寫入 `history/archive_NNN/messages.jsonl`，向持久化佇列投遞後臺任務並更新活躍 `messages.jsonl`。
   - 返回 `status: "accepted"` 及追蹤階段 2 的 `task_id`；無可歸檔訊息時返回 `status: "skipped"` 且 `task_id: null`。
2. **階段 2：摘要生成與記憶提取（後臺非同步）**
   - 當開啟 Working Memory（預設關閉，見[記憶與會話指南](../features/memory-and-sessions.md)）時，生成結構化會話摘要並寫入歸檔目錄下的 `.abstract.md`（L0）和 `.overview.md`（L1）。
   - 執行結構化記憶提取，並將變更合併寫回使用者（或 Peer）記憶空間，觸發語義與向量重新整理。
   - 在歸檔目錄下寫入審計日誌 `memory_diff.json` 和 `.done` 完成標記。

### V3 記憶提取與 Agent Evolution

<MemoryExtractionDiagram />

在階段 2 中，`SessionCompressorV3` 根據生效的記憶策略編排基於 Schema 的記憶提取（`ExtractLoop`）與增量補丁合併（`MemoryUpdater`）：

- **名稱空間路由**：提取結果寫入當前使用者記憶空間（`viking://~/memories/...`）；當對話涉及穩定 Peer 且記憶策略允許時，相關記憶寫入 `viking://user/{user_id}/peers/{peer_id}/memories/...`。
- **內建與自定義型別**：支援 `profile`、`preferences`、`entities`、`events`、`cases`、`trajectories`、`experiences` 以及自定義模板（見[上下文模型](context-model.md)與 [Prompt 自定義](../features/prompts.md)）。
- **基於已有記憶的合併更新**：提取過程參考當前已有記憶，按需執行新增、合併修改或刪除；受 Schema、寫入許可權與輸出校驗約束，並非每次提交都會產生新記憶。
- **Agent Evolution 觸發條件**：在 `memory_policy.memory_types` 中包含 `experiences` 時，系統啟用完整 Agent Evolution 流水線並自動啟用 `cases` 與 `trajectories`（前提是生效的 `agent_evolution.enabled` 為開啟）。若未包含 `experiences`，顯式傳入的 `cases` 和 `trajectories` 會被忽略（不報錯）。僅當本次提取產出至少一個 `case` 時，後續才會生成 `trajectory`、`experience` 及可選的會話技能（session skill）。

會話目錄佈局、`memory_diff.json` 完整結構、Working Memory 配置與端到端實操見[記憶與會話指南](../features/memory-and-sessions.md)。

## 非同步語義佇列與向量化

所有落盤變更最終由 `SemanticQueue` 自底向上處理目錄（`葉子目錄 → 父目錄 → 根目錄`），單目錄執行六個步驟：

1. **併發生成檔案摘要**：併發度受 `vlm.max_concurrent` 控制（預設 `32`；內部 `VLMProcessor` 單次上限為 `10` 張圖片、`20` 個章節）。
2. **收集子目錄摘要**：讀取子目錄 `.abstract.md` 正文（OKF frontmatter 不進入 Prompt）。
3. **生成 L0（`.abstract.md`）**：彙總選中條目生成摘要，並保留 `maintenance: manual` 的人工 L0。
4. **渲染 L1（`.overview.md`）**：程式基於 L0 與條目摘要直接渲染目錄概覽與導航，不再額外呼叫模型生成整篇概覽。
5. **寫入 OKF 伴隨檔案**：落盤正文與受保護後設資料（超過 `semantic.overview_sample_limit` 預設 `32` 項時啟用穩定取樣）。
6. **加入向量化佇列**：攜帶正文與白名單欄位 `directory` 推送至 `EmbeddingQueue`。

父目錄重新整理傳播遵循[上下文模型](context-model.md)中的新鮮度（Freshness）閾值規則。

## 相關文件

- [上下文模型](context-model.md) — 五類上下文形態、L0/L1/L2 伴隨檔案、OKF 格式與新鮮度閾值
- [檢索機制](retrieval.md) — 意圖分析、全域向量檢索與重排
- [可靠性與恢復](reliability.md) — 路徑鎖、佇列狀態、完成語義與崩潰恢復
- [記憶與會話指南](../features/memory-and-sessions.md) — 會話目錄結構、`memory_diff.json` 審計、Working Memory 與實操流程
- [服務端配置](../reference/config/server.md) — `vlm`、`semantic` 與記憶提取相關配置
