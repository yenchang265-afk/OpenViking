# 語義搜尋（`ov find` / `ov search`）

OpenViking 提供兩條語義搜尋命令，可從資源、記憶和技能中檢索上下文。

## `ov find`：純向量相似度搜索

按層級進行向量相似度搜索，不使用會話上下文，適合簡單、直接的查詢。

```bash
# 在全部上下文中搜索
ov find "how to handle API rate limits"

# 在指定 URI 範圍內搜尋
ov find "authentication flow" --uri "viking://resources/my-project"

# 限制結果數量並設定相關性閾值
ov find "error handling" --node-limit 5 --threshold 0.3

# 按時間過濾
ov find "invoice" --after 7d --time-field created_at

# 按層級過濾（僅 L0）
ov find "overview" --level 0

# 指定多個層級
ov find "details" -L 1,2
```

## `ov search`：結合上下文和意圖分析進行搜尋

在 `find()` 的基礎上加入會話上下文理解和意圖分析，更適合對話式查詢。

```bash
# 結合會話上下文搜尋
ov search "best practices" --session-id abc123

# 設定時間範圍
ov search "watch vs scheduled" --after 2026-03-15 --before 2026-03-20

# 不指定會話也會進行意圖分析
ov search "how to implement OAuth 2.0 authorization code flow"

# 按層級過濾
ov search "best practices" --level 0
ov search "how to implement OAuth" -L 1,2
```

## 如何選擇搜尋命令

| 對比項 | `find` | `search` |
|--------|--------|----------|
| 意圖分析 | 不支援 | 支援 |
| 會話上下文 | 不使用 | 使用 |
| 查詢擴充套件 | 不支援 | 支援 |
| 預設結果上限 | 10 | 10 |
| 適用場景 | 簡單查詢 | 對話式搜尋 |

## 常用引數

| 引數 | 說明 |
|---|---|
| `--uri` | 只搜尋指定 URI 字首下的內容 |
| `--node-limit` / `--limit` | 返回的最大結果數 |
| `--threshold` / `--score-threshold` | 最低相關性得分（0–1） |
| `--after` | 起始時間（`2h`、`7d` 或 ISO 8601 時間） |
| `--before` | 截止時間（`30m` 或 ISO 8601 時間） |
| `--time-field` | `updated_at`（預設）或 `created_at` |
| `--level` / `-L` | 限定層級：`0`、`1`、`2`、`0,1,2` |
| `--peer-id` | 互動物件的穩定 ID |
| `--session-id` | 用於上下文搜尋的會話 ID（僅 `search` 支援） |

## 搜尋結果結構

結果按 `context_type` 分組：

```json
{
  "memories": [],
  "resources": [
    {
      "uri": "viking://resources/docs/auth.md",
      "context_type": "resource",
      "level": 2,
      "score": 0.95,
      "abstract": "OAuth 2.0 best practices...",
      "overview": "This guide covers...",
      "match_reason": "Context-aware match: OAuth login best practices"
    }
  ],
  "skills": [],
  "total": 1,
  "query_plan": {
    "reasoning": "User is asking about OAuth implementation...",
    "queries": [...]
  }
}
```

只有 `search` 的結果包含 `query_plan`。

## 用 URI 限定搜尋範圍

```bash
# 只搜尋資源
ov find "authentication" --uri "viking://resources"

# 只搜尋記憶
ov find "preferences" --uri "viking://~/memories"

# 只搜尋技能
ov find "web search" --uri "viking://~/skills"

# 搜尋指定專案
ov find "API endpoints" --uri "viking://resources/my-project"
```

## 結合搜尋與瀏覽

```bash
# 第一步：通過語義搜尋找到相關目錄
ov find "authentication" --uri "viking://resources/project-A"

# 第二步：讀取概覽，瞭解上下文
ov overview viking://resources/project-A/backend

# 第三步：讀取具體檔案內容
ov read viking://resources/project-A/backend/auth.md
```
