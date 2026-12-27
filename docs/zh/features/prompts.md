---
description: 自定義 OpenViking 普通 Prompt 模板與記憶 Schema YAML，查閱生效模板鍵、變數契約與安全校驗方法。
---

# Prompt 與記憶 Schema 自定義

OpenViking 將模型指令與記憶資料結構分為兩類别範本：

1. **普通 Prompt 模板**（`openviking/prompts/templates/<category>/*.yaml`）：Jinja2 指令，控制圖片/文件解析、語義摘要、檢索意圖規劃、Working Memory 壓縮與召回摘要。
2. **記憶 Schema 模板**（`openviking/system_assets/memory/memory_templates/builtin/*.yaml`）：定義各類記憶的欄位、檔名、正文模板、向量化文本、儲存目錄與合併策略。

**選型原則**：想改變“模型怎麼理解、總結或篩選”，先改普通 Prompt 模板；想改變“記憶長什麼樣、存到哪裡或如何合併”，先改或擴充套件記憶 Schema。

## 配置與載入順序

| 配置項 | 作用 |
| --- | --- |
| `prompts.templates_dir` | `ov.conf` 中普通 Prompt 模板的覆蓋目錄 |
| `OPENVIKING_PROMPT_TEMPLATES_DIR` | 覆蓋 `prompts.templates_dir` 的環境變數 |
| `memory.custom_templates_dir` | `ov.conf` 中自定義或覆蓋記憶 Schema 的目錄 |
| `memory.experimental_memory_switch` | 開啟後加載內建 `memory/experimental_memory/*.yaml` |

### 覆蓋普通 Prompt 模板

載入優先順序（按相對路徑命中即用，未命中時回退內建模板）：
1. 顯式傳入的模板目錄
2. 環境變數 `OPENVIKING_PROMPT_TEMPLATES_DIR`
3. `ov.conf` 中的 `prompts.templates_dir`
4. 內建目錄 `openviking/prompts/templates/`

複製內建檔案並保持 `<category>/<name>.yaml` 相對路徑不變，然後在 `ov.conf` 中配置：

```json
{
  "prompts": {
    "templates_dir": "/path/to/custom-prompts"
  }
}
```

> **Session Skill Schema 注意事項**：`skill_extract/session_skills.yaml` 直接從所選 Prompt 目錄下的 `skill_extract/` 載入，**不做單檔案內建回退**。使用自定義 `prompts.templates_dir` 或環境變數且開啟 Session Skill 提取時，必須同時複製內建 `skill_extract/` 目錄。

### 擴充套件或覆蓋記憶 Schema

載入順序（僅讀取各目錄頂層 `.yaml`/`.yml`，不遞迴；同名 `memory_type` 後加載覆蓋先載入）：
1. 內建 `memory/` 目錄
2. 內建 `memory/experimental_memory/`（開啟 `memory.experimental_memory_switch` 時）
3. `memory.custom_templates_dir`（未配置時嘗試讀取所選 Prompt 目錄下的 `memory/`）

```json
{
  "memory": {
    "custom_templates_dir": "/path/to/custom-memory"
  }
}
```

`PromptManager` 預設快取普通模板，記憶登錄檔也駐留記憶體。修改 YAML 檔案後需**重啟服務**（嵌入式呼叫需清空快取並重建登錄檔）。

## YAML 格式契約

### 普通 Prompt YAML

```yaml
metadata:
  id: "semantic.document_summary"
  name: "Document Summary"
  description: "Generate summary for documentation files"
  version: "1.0.0"
  language: "en"
  category: "semantic"

variables:
  - name: "file_name"
    type: "string"
    description: "Input file name"
    required: true
    max_length: 256

template: |
  Summarize {{ file_name }}...

output_schema: {}
llm_config: {}
```

保持 `metadata.id` 與相對路徑一致，且不要改動呼叫方依賴的變數名；`output_schema` 與 `llm_config` 為可選項。

### 記憶 Schema YAML

覆蓋前建議先參考倉庫中的[內建記憶 Schema](https://github.com/volcengine/OpenViking/tree/main/openviking/system_assets/memory/memory_templates/builtin)：

```yaml
memory_type: "entities"
description: "Describe third-party entities in {{ language or 'English' }}."
directory: "viking://user/{{ user_space }}/memories/entities"
filename_template: "{{ category|lower }}/{{ name|lower }}.md"
enabled: true
operation_mode: "upsert"
stage: "user"
peer_enabled: true
fields:
  - name: "category"
    type: "string"
    description: "Entity category"
  - name: "name"
    type: "string"
    description: "Entity name"
  - name: "content"
    type: "string"
    description: "Facts"
    merge_op: "patch"
content_template: |-
  # {{ name }}
  {{ content }}
embedding_template: |-
  {{ category }}
  {{ name }}
  {{ content }}
overview_template: |-
  # {{ directory_name }}
  {% for item in items %}
  - [{{ item.file_content.name|default(item.file_name, true) }}](./{{ item.file_name }})
  {% endfor %}
```

關鍵欄位說明：
- `stage`：預設 `user`（參與會話使用者記憶抽取）；`agent` 保留給執行態產物（如 `trajectories`、`experiences`）。
- `peer_enabled`：預設 `true`（識別到 peer 時分目錄儲存）；設為 `false` 則始終保留在當前使用者空間。
- `operation_mode`：更新模式（如 `upsert`）。

### 記憶 Schema 模板變數與 `extract_context` 輔助方法

| 位置 | 渲染時機 | 可用變數 |
| --- | --- | --- |
| `description`、`fields[].description` | 呼叫模型前構建抽取 Schema | 僅提供 `language`（建議加兜底 <code v-pre>{{ language or 'English' }}</code>） |
| `directory` | 查詢已有檔案、初始化與生成寫入 URI | `user_space`（避免依賴抽取後欄位以免影響查詢與初始化；寫入 URI 同時可訪問記憶欄位） |
| `filename_template` | 生成寫入 URI | 當前記憶欄位 + `user_space`（路徑中引用的欄位構成記憶身份） |
| `content_template` | 寫入 Markdown 正文 | 合併後的欄位、`content`、`links`、`backlinks`、`source_uri`、`uri_basename(uri)`、`link_target(uri)`（初始化時取 `fields[].init_value` 或空串） |
| `embedding_template` | 向量索引文本渲染 | 擴充套件欄位 + `content`（純摘要文本） |
| `overview_template` | 生成目錄 `.overview.md` | `memory_type`、`directory_name`、`items`（含 `file_name` 與 `file_content`） |

抽取階段（不含檔案初始化），路徑、正文、向量與概覽模板還可使用 `extract_context`：
- `read_message_ranges(ranges)`：按範圍讀取結構化原始訊息。
- `get_first_message_time_from_ranges(ranges)`、`get_first_message_time_with_weekday_from_ranges(ranges)`：首條源訊息日期（可選星期，無源時間時可能為空）。
- `get_year(ranges)`、`get_month(ranges)`、`get_day(ranges)`、`get_timestamp_from_ranges(ranges)`：年/月/日欄位或緊湊時間戳（缺失時回退當前時間）。
- `get_session_timestamp()`、`get_source_archive_suffix()`：會話時間戳及歸檔/範圍穩定字尾。
- `get_event_content(ranges, summary[, ratio_threshold])` 用於組裝事件正文。

錯誤行為：`description` / `fields[].description` 引用未宣告變數會報 `unknown_variable` 並中止該批抽取；寫入 URI 中缺少必要佔位符變數會被拒絕；embedding 或正文渲染異常回退為純摘要/正文；概覽渲染失敗保留原 `.overview.md`。帳號級模板覆蓋與白名單規則見[管理與 ACL API](../reference/api/admin.md)。

## 模板清單

模板位於 `openviking/prompts/templates/` 不代表每次請求都會呼叫，實際是否生效取決於呼叫鏈路、模型名稱和功能開關。

### 當前生效的普通 Prompt 模板

| 模板 ID | 生效階段 / 觸發條件 | 關鍵輸入變數 |
| --- | --- | --- |
| `compression.ov_wm_v2` | 首次生成 Working Memory 文件 | `messages` |
| `compression.ov_wm_v2_update` | Working Memory 增量更新（保留/更新/追加） | `previous_working_memory`、`messages` |
| `parsing.image_summary` | 圖片節點語義概覽 | `context` |
| `parsing.audio_summary`、`parsing.video_summary` | 音影片概覽（需支援對應媒體的 VLM） | `filename`、`fallback_language`（+ 媒體檔案） |
| `retrieval.intent_analysis` | 檢索前意圖分析與查詢規劃（開啟意圖分析且會話有內容） | `compression_summary`、`recent_messages`、`current_message`、`context_type`、`target_abstract` |
| `retrieval.ov_intent_analysis_sft_v4`、`retrieval.ov_intent_analysis_sft_v7` | 查詢規劃 `model` 精確匹配 `ollama/guoxuter/ov_intent_analysis_sft:v4_q8` 或 `v7_q8` 時自動選用 | 對應模型規劃契約 |
| `retrieval.recall_rewrite` | 可選的服務端召回摘要壓縮 | `query`、`rendered`、`max_bullets` |
| `semantic.code_summary`、`semantic.document_summary`、`semantic.file_summary` | 語義佇列按檔案型別生成單檔案摘要 | `file_name`、`content`、`output_language` |
| `semantic.overview_generation` | 生成目錄級 `.overview.md` | `dir_name`、`file_summaries`、`children_abstracts`、`output_language` |
| `skill.overview_generation` | 生成 Skill 檢索摘要 | `skill_name`、`skill_description`、`skill_content` |
| `skill.privacy_extraction` | 識別 Skill 中需使用者自行維護的隱私配置項 | `skill_name`、`skill_description`、`skill_content` |
| `vision.batch_filtering` | 多圖批次篩選 | `document_title`、`image_count`、`images_info` |
| `vision.image_filtering` | 單圖篩選 | `document_title`、`context` |
| `vision.image_understanding` | 圖片三層理解（`abstract`、`overview`、`detail_text`） | `instruction`、`context` |
| `vision.page_understanding` | 單頁掃描 PDF 理解 | `instruction`、`page_num` |
| `vision.page_understanding_batch` | 多頁掃描 PDF 批次理解 | `page_count`、`instruction` |
| `vision.table_understanding` | 表格圖片三層理解 | `instruction`、`context` |
| `vision.unified_analysis` | 含圖片、表格與章節的複雜文件統一分析 | `title`、`instruction`、`reason`、`content_preview`、`image_count`、`images_section`、`table_count`、`tables_section` |

### 內建記憶 Schema

| `memory_type` | 預設狀態 | 關鍵欄位 |
| --- | --- | --- |
| `profile` | 啟用 | `content` |
| `preferences` | 啟用 | `user`、`topic`、`content` |
| `entities` | 啟用 | `category`、`name`、`content` |
| `events` | 啟用 | `event_name`、`goal`、`summary`、`ranges` |
| `cases` | 啟用 | `case_name`、`task_signature`、`input`、`rubric`、`evidence` |
| `experiences` | 啟用 | `experience_name`、`content`、`supersedes`（可選） |
| `trajectories` | 啟用（`stage: agent`，僅追加（add-only）） | `trajectory_name`、`outcome`、`retrieval_anchor`、`content` |
| `skills` | **預設關閉**（`enabled: false`） | `skill_name`、`total_executions`、`success_count`、`fail_count`、`best_for`、`recommended_flow` |
| `tools` | **預設關閉**（`enabled: false`） | `tool_name`、`static_desc`、`call_count`、`success_time`、`when_to_use`、`optimal_params` |

此外，`skill_extract/session_skills.yaml` 採用記憶 Schema 格式但獨立載入，用於使用者主動保留的 Session Skill 提取（與 `memory/skills.yaml` 的使用統計相互獨立）。

### 保留但當前未接入呼叫鏈的模板

以下檔案保留在 `openviking/prompts/templates/` 供擴充套件或維護參考，當前服務端原始碼中無對應呼叫點，修改它們不會改變線上行為：
- `compression.structured_summary`（`latest_archive_overview`、`messages`）
- `indexing.relevance_scoring`（`query`、`candidate`）
- `parsing.chapter_analysis`（`start_page`、`end_page`、`total_pages`、`content`）、`parsing.context_generation`（`title`、`content`、`children_info`、`instruction`、`context_type`、`is_leaf`）、`parsing.semantic_grouping`（`items`、`threshold`、`mode`）
- `processing.interaction_learning`（`interactions_summary`、`effective_resources`、`successful_skills`）、`processing.strategy_extraction`（`reason`、`instruction`、`abstract`）、`processing.tool_chain_analysis`（`tool_calls`）
- `test.skill_test_generation`（`skills_info`）

## 安全修改與驗證

| 改動型別 | 風險 | 建議 |
| --- | --- | --- |
| 調整措辭、補充示例、強化保留/忽略規則 | 低 | 優先從這裡開始，每次只改一個分類 |
| 調整輸出風格、摘要粒度 | 中 | 使用相同測試輸入做前後對照 |
| 修改變數名、輸出 JSON 結構、記憶欄位名 | 高 | 極易破壞呼叫方或下游解析邏輯 |
| 修改 `directory`、`filename_template`、`merge_op` | 極高 | 直接改變儲存路徑、身份與合併語義 |

驗證步驟：
1. 檢查 YAML 合法性、相對路徑一致、變數名未改動，並重啟服務。
2. 用相同輸入與模型在獨立測試目錄/會話上覆跑受影響階段（`vision` 重解析圖片、`semantic` 重匯入文件、`retrieval` 重跑檢索、`compression`/`memory` 提交新會話；注意修改 `compression.ov_wm_v2` 影響 Working Memory 與歸檔概覽，不等同於改變長期記憶提取）。
3. 樣例應同時包含“應保留事實”“應忽略噪音”和“易遺漏條件”，避免以措辭順暢替代事實準確。

| 常見現象 | 優先排查 |
| --- | --- |
| 修改後效果完全無變化 | 未重啟服務、`templates_dir` 未生效、相對路徑不匹配，或規劃模型命中了專用 SFT 模板 |
| 報缺少變數錯誤 | 改動了呼叫方約定的變數名，或在 Schema `description` 中使用了未宣告變數 |
| 解析報錯或輸出格式損壞 | 修改了輸出格式但下游解析器仍按舊結構解析 |
| 新增記憶型別未生效 | `memory.custom_templates_dir` 未生效、檔案放在了子目錄（僅讀頂層 YAML），或啟動日誌報校驗失敗 |

## 相關文件

- [服務端配置](../reference/config/server.md) — `prompts` 與 `memory` 配置段
- [上下文提取](../concepts/extraction.md) — 會話提交與 V3 記憶提取流程
- [管理與 ACL API](../reference/api/admin.md) — 帳號級記憶模板覆蓋
- [檢索](retrieval.md) — 驗證改動前後的語義與關鍵詞檢索表現
