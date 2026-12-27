---
description: 將可複用的工作流打包為 Skill（SKILL.md 及配套檔案），安裝、檢索並在不同會話與 Agent 間複用。
---

# 技能管理

**技能（Skill）** 把一項重複任務的操作步驟、輸出格式、約束和配套檔案封裝為可複用說明，使 Agent 在面對新輸入時能夠按一致標準執行。OpenViking 負責技能的儲存、索引與檢索；具體啟用、工具許可權約束與執行由使用該技能的 Agent 或執行時負責。

完整技能格式、更新選項與 MCP 自動轉換規則見[技能 API](../reference/api/skills.md)。

## 儲存範圍與支援格式

技能支援兩個儲存範圍：

| 範圍 | URI | 可見性 |
| --- | --- | --- |
| 使用者私有 | `viking://~/skills/`（`viking://user/{user_id}/skills/`） | 僅當前認證身份可見 |
| 帳號共享 | `viking://agent/skills/` | 當前帳號內共享（受 ACL 控制） |

新增技能時若未指定目標 URI，按以下順序解析目標路徑：請求 `target_uri` → 使用者 `add_targets.skill_uri` → 服務端 `user_config_defaults.add_targets.skill_uri` → 當前使用者私有根目錄。不支援省略使用者 ID 的 `viking://user/skills/`，也不支援 Peer 級技能。

OpenViking 支援四種技能輸入形式：
1. **`SKILL.md` 檔案**：帶 YAML Frontmatter 的 Markdown 說明。
2. **技能包與合集**：包含 `SKILL.md` 及輔助檔案的本地目錄、ZIP 壓縮包或 Git/GitHub tree URL（輔助檔案預設一起進入摘要與向量索引）。
3. **結構化字典**：包含 `name`、`description`、`content` 等欄位的物件。
4. **MCP 工具定義**：包含 `inputSchema` 欄位時自動轉換為 Skill 文件（僅轉為說明文件，不會連線 MCP Server 或註冊可執行工具）。

## 實操：新增並複用樣例技能

### 前置條件

- **OpenViking 服務與 CLI**：按[快速開始](../getting-started/quickstart.md)完成連線。
- **VikingBot**：按 [VikingBot](../agents/vikingbot.md) 啟用並配置模型，以執行 `ov chat`。
- **目錄許可權**：當前帳號具備 `viking://agent/skills/` 寫入許可權，且 CLI 與 VikingBot 連線同一服務。

### 1. 安裝並檢視樣例技能

下載[反饋簡報技能包](/quickstart/feedback-brief-v1.zip)，解壓並新增到共享技能目錄：

```bash
unzip feedback-brief-v1.zip
ov add-skill ./feedback-brief -p viking://agent/skills --wait
ov skills list
ov read viking://agent/skills/feedback-brief/SKILL.md
```

該技能要求 Agent 僅依據輸入內容，使用輸入語言生成以下三部分：

| 內容 | 要求 |
| --- | --- |
| 已知事實 | 保留輸入事實與數字，標註輸入編號 |
| 建議行動 | 以表格列出行動、負責人和依據；區分建議與事實，缺失負責人標為“未指定” |
| 待確認 | 列出缺失資訊，缺失日期標為“尚未確定” |

### 2. 對兩組獨立輸入複用技能

使用兩個獨立會話，避免第一組反饋的上下文影響第二組結果：

```bash
ov chat --session feedback-skill-a -m "請先發現並讀取 viking://agent/skills/feedback-brief/SKILL.md，按技能整理以下輸入，只在對話中返回結果：反饋 A：離線匯出耗時 8 分鐘，試點管理員建議增加進度提示；上線日期未確定。"

ov chat --session feedback-skill-b -m "請先發現並讀取 viking://agent/skills/feedback-brief/SKILL.md，按技能整理以下輸入，只在對話中返回結果：反饋 B：登記模板缺少問題分類欄位；有 3 條重複反饋，負責人未指定。"
```

對照[簡報示例與技能讀取記錄](/quickstart/skill-output-zh-v1.txt)核對結果：

| 檢查項 | 預期結果 |
| --- | --- |
| 技能已新增 | `ov skills list` 中出現 `feedback-brief` 且 `SKILL.md` 可讀 |
| Agent 讀取了技能 | 工具呼叫輸出或 Bot 日誌包含對 `SKILL.md` 的讀取記錄 |
| 工作方法複用 | 兩份簡報保持一致的三部分結構、行動表和輸入編號（A / B） |
| 事實準確保留 | 數字與事實與輸入一致，建議有區分標註，缺失負責人/日期保持未指定/尚未確定 |

## 編寫自定義 `SKILL.md`

技能目錄下的 `SKILL.md` 使用 YAML Frontmatter（必填 `name`，最長 64 字元的 ASCII 字母/數字/下劃線/連字元，推薦 kebab-case；以及必填 `description`）：

```markdown
---
name: feedback-brief
description: 將原始試點反饋整理為包含已知事實、建議行動與待確認事項的結構化簡報
allowed-tools: Read Bash(python3 *)
tags:
  - reporting
metadata:
  author: example-team
---

# Feedback Brief

## 步驟
1. 提取帶來源編號的客觀事實。
2. 用行動表區分建議行動與事實。
3. 顯式列出尚未確定的事項。
```

編寫與使用注意點：
- `SKILL.md` Frontmatter 中必須使用連字元 **`allowed-tools`**（解析後的 API 摘要返回 `allowed_tools`）。由於摘要中的 `allowed_tools: []` 無法區分“未宣告”和“顯式置空”，執行前應讀取完整 `SKILL.md`。
- `metadata`（例如 `metadata.vikingbot.requires`）會原樣保留，但 OpenViking 不會自動安裝外部依賴。
- 升級前已匯入的舊技能不會自動補建輔助檔案摘要；如需補全，請執行 `semantic_and_vectors` 重建索引。

## 常見問題

| 現象 | 排查方式 |
| --- | --- |
| `ov skills list` 中看不到技能 | 檢查 `add-skill` 返回的連線、ACL 許可權或模型報錯 |
| CLI 能讀取但 VikingBot 無法訪問 | 確認兩者連線同一服務且 VikingBot 身份對 `viking://agent/skills/` 有讀許可權 |
| 日誌中沒有讀取技能的記錄 | 核對提示詞中的技能 URI 可讀，且 VikingBot 的 OpenViking 工具已啟用 |
| 輸出未遵循技能格式 | 確認已讀取 `SKILL.md`，指出差異並讓 Agent 按說明修訂 |

體驗結束後，可在 Studio 中確認 `feedback-brief` 是本次新增的樣例技能後再刪除。

## 相關文件

- [技能 API](../reference/api/skills.md) — `add_skill`、技能包索引與 MCP 轉換
- [會話與記憶 API](../reference/api/sessions.md) — 會話提交、記憶與 Agent Evolution 介面
- [上下文編譯](context-compilation.md) — 讓 Agent 結合技能生成可維護的知識庫檔案
- [記憶與會話](memory-and-sessions.md) — 記錄與提交會話以提取長期記憶
- [VikingBot](../agents/vikingbot.md) — 配置 `ov chat` 與技能執行環境
