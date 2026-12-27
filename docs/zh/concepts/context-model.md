---
description: 理解 OpenViking 的五類上下文形態（資源、記憶、技能、規則、即時上下文）與 L0/L1/L2 漸進式分層載入模型。
---

# 上下文模型

OpenViking 從兩個正交維度刻畫 Agent 上下文：**上下文型別**（存什麼知識、如何進入系統與演進）與**上下文層級**（在不同階段載入多少資訊量）。

<ContextLayersDiagram />

## 上下文型別

| 型別 | 用途 | 寫入 / 來源 | 提取與讀取鏈路 | 核心功能 |
| --- | --- | --- | --- | --- |
| **資源（Resource）** | 外部參考知識與客觀資料 | 資源匯入、Watch 同步、FS 寫入、編譯 | 解析（匯入時）→ `SemanticQueue` → 向量化 | [資源匯入與組織](../features/resources.md) |
| **記憶（Memory）** | 使用者偏好、事實與任務經驗 | 會話提交、直接寫入、編譯 | 兩階段歸檔 + V3 提取 → `SemanticQueue` → 向量化 | [記憶與會話](../features/memory-and-sessions.md) |
| **技能（Skill）** | 可複用的任務流程與配套檔案 | Skill 安裝（`ov skills add`）、FS 寫入 | 直接寫入 → `SemanticQueue`（L1=`SKILL.md`）→ 向量化 | [技能管理](../features/skills.md) |
| **規則（Rule，Beta）** | 持久、可執行的強約束 | 顯式規則編譯 | 編譯落盤 → 向量化，按任務召回 | [規則（Beta）](../features/rules.md) |
| **即時上下文（Live Context）** | 外部系統的即時狀態 | Streamable HTTP MCP 掛載 | 僅索引工具與節點描述，L2 即時呼叫上游工具 | [即時上下文](../features/live-context.md) |

### 資源（Resource）

資源承載外部知識——API 文件、產品手冊、技術規範、論文與程式碼倉庫，按專案或主題以目錄樹形式存放在共享區 `viking://resources/` 或私有區 `viking://~/resources/`，通過重新匯入或 Watch 同步更新（見[資源匯入與組織](../features/resources.md)）。

### 記憶（Memory）

記憶儲存 Agent 在互動和任務執行中沉澱的持久化知識，存放在當前使用者名稱空間（`viking://~/memories/...`）或指定 Peer 名稱空間（`viking://user/{user_id}/peers/{peer_id}/memories/...`），不使用獨立的 `viking://agent/memories` 目錄。

| 內建型別 | 預設路徑 | 說明 |
| --- | --- | --- |
| **profile** | `~/memories/profile.md` | 使用者基礎畫像資訊 |
| **preferences** | `~/memories/preferences/` | 按主題組織的使用者偏好 |
| **entities** | `~/memories/entities/` | 人物、專案、組織等實體知識 |
| **events** | `~/memories/events/` | 決策、里程碑等事件記錄 |
| **cases** | `~/memories/cases/` | 用於訓練與評估的任務案例 |
| **trajectories** | `~/memories/trajectories/` | 可複用的任務執行軌跡 |
| **experiences** | `~/memories/experiences/` | 從執行結果提煉的可複用經驗 |

記憶模型的重要邊界：

- **模板可擴充套件**：應用可通過自定義模板擴充套件或調整內建記憶型別（見[上下文提取](extraction.md)與 [Prompt 自定義](../features/prompts.md)）。
- **已停用的 Schema 型別**：Schema 定義的 `memories/tools/` 與 `memories/skills/` 型別已停用，但這不影響存放在 `viking://~/skills/` 和 `viking://agent/skills/` 下的獨立 Skill。
- **靜態指令 `soul.md`**：`memories/soul.md` 儲存靜態 Agent 指令，在建立使用者工作區時以預設 Soul 模板初始化；已有使用者若缺失該檔案，會在初始化或下次提交使用者自身記憶時自動補齊。該檔案可通過檔案 API 編輯，但絕不參與會話提交時的自動提取或合併；已存在的 `soul.md` 與 `identity.md` 均保持原樣。

### 技能（Skill / `AgentDefinedContextType`）

技能由 `SKILL.md` 及可選指令碼/附件組成，描述一類工作的步驟與約束。Agent 按需檢索並讀取技能後，用自身工具執行任務；執行經驗單獨沉澱為記憶。

- **個人預設路徑**：`viking://~/skills/{skill-name}/`
- **帳號共享路徑**：`viking://agent/skills/{skill-name}/`（需具備寫入許可權）
- **子型別**：`agent/skills/` 存放工作流定義，`agent/tools/` 存放共享 MCP 工具定義。

把 `SKILL.md` 當作普通資源上傳到 `viking://resources/` 並不會註冊為技能，需使用 Skill API 或 `ov skills add`（見[技能管理](../features/skills.md)）。

### 規則（Rule，Beta）

規則是從制度或規範中顯式編譯出的強約束，包含義務、禁止項與例外。OpenViking 按當前任務召回適用規則，由 Agent 結合當前任務上下文核驗並調整行動（見[規則指南](../features/rules.md)）。

### 即時上下文（Live Context）

即時上下文將遠端 Streamable HTTP MCP 工具與預設引數繫結為 `viking://resources/...` 下可檢索的 Markdown 節點，工具目錄由 `viking://~/tools/` 或 `viking://agent/tools/` 託管。系統僅靜態索引描述資訊；完整讀取（L2）時按需解析憑據並呼叫上游工具，在 `## Live Result` 下返回即時結果（見[即時上下文指南](../features/live-context.md)）。

### 統一檢索範圍

單次檢索可同時召回資源、記憶與技能。預設檢索範圍覆蓋當前使用者空間與帳號共享資源；如需同時召回共享技能，需在目標範圍中顯式加入 `viking://agent/skills`。

## 上下文層級（L0 / L1 / L2）

為避免把整棵文件樹直接塞入提示詞視窗，OpenViking 將目錄內容組織為三個遞進層級：

| 層級 | 名稱 | 儲存形式 | 預設正文上限 | 核心用途 |
| --- | --- | --- | --- | --- |
| **L0** | 摘要（Abstract） | 目錄內 `.abstract.md` | 256 字元 | 向量檢索與快速相關性過濾 |
| **L1** | 概覽（Overview） | 目錄內 `.overview.md` | 4,000 字元 | 重排（Rerank）、目錄導航與 L2 選讀 |
| **L2** | 詳情（Detail） | 原始或解析後的檔案與子目錄 | 無統一上限 | 完整正文，按需載入 |

### 核心結構約束

- **目錄級伴隨檔案（sidecar）**：L0 和 L1 描述的是**目錄**而非單個普通檔案。普通檔案摘要（包括圖片、音訊、影片生成的文本摘要）會聚合到所在目錄的 L0/L1 中，系統不會為每個檔案生成獨立的 L0/L1。
- **允許單獨存在**：雖然通常成對生成，但 L0 和 L1 允許獨立存在。例如 `mkdir()` 會先建立 L0（未傳 `description` 時使用目錄名）。讀取和向量重建只處理實際存在的層級。
- **正文字元上限**：`semantic.abstract_max_chars`（預設 `256`）與 `semantic.overview_max_chars`（預設 `4000`）僅作用於生成的 Markdown 正文，不含 frontmatter 後設資料。
- **L2 形態**：L2 儲存原始檔或解析後的正文（例如 PDF 解析為 Markdown），不保證保留原始二進位制格式。

### 生成機制

`SemanticProcessor` 自底向上生成目錄語義：

```text
檔案摘要 / 子目錄 L0 → 目錄 L0 → 模板渲染目錄 L1 → 父目錄
```

- **資源目錄**：模型依據檔案摘要和子目錄 L0 生成目錄簡介；L1 以完整簡介開頭並拼接導航條目，L0 取同一簡介的精簡版本。
- **記憶目錄**：型別模板可為缺失的 L0 寫入 `manual` 預設文案，L1 直接由已存記憶欄位渲染，因此普通記憶寫入後的目錄重新整理無需呼叫文本生成模型。
- **Skill 根目錄**：L0 來自 Skill 元資訊，L1 使用 `SKILL.md` 正文。

### OKF 伴隨檔案格式與讀取檢視

新生成的目錄摘要與概覽檔案使用最小 OKF Markdown（YAML frontmatter + 可見 Markdown 正文）：

```markdown
---
directory: viking://resources/docs/auth/
source:
  kind: http
  uri: https://example.com/auth.pdf
generated_by:
  component: SemanticProcessor
  trigger: resource_ingest
freshness:
  total_entries: 3
  sampled_entries: 3
  unsampled_entries: 0
  pending_child_changes: 0
---

API 認證指南，涵蓋 OAuth 2.0、JWT 令牌和 API 金鑰。
```

| 後設資料欄位 | 含義 |
| --- | --- |
| `directory` | 該伴隨檔案所描述目錄的規範 URI（必填） |
| `source` | 可選匯入來源（通常僅記錄在匯入根目錄） |
| `generated_by` | 生成元件與粗粒度觸發原因 |
| `freshness` | 直接子項覆蓋率與待重新整理變化計數 |

已知欄位會經過 schema 校驗，未知的頂層或巢狀欄位會直接丟棄（不報錯）；不含 frontmatter 的舊版伴隨檔案仍按普通 Markdown 讀取；若 YAML 損壞、缺少 `directory` 或已知欄位型別錯誤，則會顯式報錯。

同一個伴隨檔案在不同訪問入口返回不同檢視：

| 訪問方式 | 返回檢視 |
| --- | --- |
| `abstract()` / `overview()` | 僅 Markdown 正文 |
| `find` / `search` / 重排預覽 | 僅 Markdown 正文 |
| `ls output=agent` / `tree` Agent 輸出 | 僅 Markdown 正文 |
| 直接 `read(".../.abstract.md")` | 原始 frontmatter + 正文 |
| 普通 `ls` | 預設隱藏伴隨檔案 |

生成父目錄摘要時也僅使用子目錄 L0 正文（`source`、`generated_by`、`freshness` 不會進入總結 Prompt）。向量化遵循 **Embedding 後設資料白名單**，除正文外僅保留 `directory` 欄位，確保常規向量化與管理員 `vectors_only` 重建使用完全一致的檢索輸入；L1 重排打分也僅基於純 L1 正文。

### 新鮮度（Freshness）、穩定取樣與傳播策略

`freshness` 僅統計目錄的**直接子項**（不含更深層子樹）：`total_entries`、`sampled_entries`、`unsampled_entries`（`sampled + unsampled = total`）與 `pending_child_changes`（同一子項多次變化分別累計）。

- **確定性穩定取樣**：直接子項超過 `semantic.overview_sample_limit`（預設 `32`）時，系統採用確定性、保序取樣，相同目錄樹重複重新整理會選中相同樣本（模型生成的文字措辭仍可能變化）。
- **閾值驅動的向上傳播**：資源、記憶和技能目錄共用同一套自動重新整理策略。子目錄 L0 正文未變化時不向上傳播；發生變化後，若父目錄尚無基線或 `total_entries <= overview_sample_limit`，會立即重新整理；更大的目錄則先累計 `pending_child_changes`，直到 `pending_child_changes / total_entries >= semantic.freshness_refresh_ratio`（預設 `0.10`）時再觸發重新整理。手動重新整理或匯入僅對所請求的根目錄跳過閾值，向上傳播到名稱空間根邊界即停止；未達閾值前目錄仍可正常讀取（此時 `pending_child_changes > 0`），該策略不保證定時後臺重新整理。

### 防寫與人工 L0 保留

公共 `write` / `batch_write` 支援更新已有 `.abstract.md` 或 `.overview.md` 正文，並施加後設資料保護：

- 目標伴隨檔案必須已存在，公共 API 不允許直接新建 `.abstract.md` 或 `.overview.md`。
- 僅更新正文時會保留原有後設資料，並按規範 OKF 格式寫回；提交完整 OKF 內容時，若改動受保護欄位則會被拒絕；`append` 僅向正文末尾追加內容。
- 更新正文後僅重建該目錄現有 L0/L1 向量，不觸發語義重算以免覆蓋人工修改。
- 修改已有 L0 正文時，系統會自動寫入由服務端維護的 `maintenance: manual` 標記（無法通過公共介面修改或清除）；此後自動重新整理與語義重建都會保留這份人工編寫的 L0，同時繼續更新 L1 導航。系統預置的 L0 同樣受此保護；L1 則不提供人工保留機制，重新生成時會覆蓋手工編輯的正文。

## 層級選用建議

| 場景 | 推薦層級 |
| --- | --- |
| 批次候選快速篩查相關性 | **L0** |
| 理解目錄結構並決定開啟哪些檔案 | **L1** |
| 提取精確事實、程式碼或原文引用 | **L2** |
| 排查來源或新鮮度（`freshness`） | 直接 `read` 原始伴隨檔案 |

## 相關文件

- [Viking URI](viking-uri.md) — 作用域劃分、個人目錄別名（`~`）與目錄規範
- [上下文提取](extraction.md) — 各類寫入入口如何生成 L0/L1/L2 與向量索引
- [檢索機制](retrieval.md) — 意圖分析、全域向量檢索與重排
