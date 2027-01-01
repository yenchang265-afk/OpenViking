---
description: 語義查詢（find）、會話感知與上下文組裝檢索（search）、Item Search、正則 grep 及 glob 路徑匹配的 HTTP 與 SDK 介面參考。
---

# 檢索 API

提供語義向量檢索、BM25 關鍵詞檢索、按 token 預算組裝上下文、Item 聚合檢索、正則行匹配和萬用字元路徑匹配的 HTTP 與 SDK 契約。所有介面均遵循[標準響應格式](overview.md)。調優方法與漸進式讀取流程見[檢索與召回指南](../../features/retrieval.md)。

## 端點總覽

| 方法 | 路徑 | 說明 |
|---|---|---|
| `POST` | `/api/v1/search/find` | 直接向量、圖片或純過濾檢索（無會話、不重排） |
| `POST` | `/api/v1/search/search` | 會話感知排序檢索（`mode="list"`）或上下文組裝（`mode="context"`） |
| `POST` | `/api/v1/search/grep` | 基於 Rust `regex` 的逐行內容搜尋，支援 `strict` 直掃 |
| `POST` | `/api/v1/search/glob` | 萬用字元路徑匹配（`*`、`**`、`?`、`[]`） |

**通用檢索規則：**
- **目標解析與 Peer 範圍**：`target_uri` 為空時，預設搜尋當前使用者根 `viking://user/{user}` 與共享 `viking://resources`。個人目錄別名須寫為 `viking://~/memories`、`viking://~/resources`、`viking://~/skills`（服務端按身份展開為規範路徑；無 uid 的 `viking://user/memories` 會被拒絕）。按單 peer 過濾集合請傳請求頭 `X-OpenViking-Actor-Peer: <peer_id>`（或 SDK `actor_peer_id`），見[多租戶與訪問控制](../../concepts/multi-tenant-and-access.md)。
- **重排序與分數閾值**：`find` 從不重排（僅用向量分）；`search(mode="list")` 在配置 reranker 時對文本查詢執行重排（每條規劃查詢召回 `2 × limit` 條候選）；`search(mode="context")` 僅在開啟 `retrieval.apply_rerank_to_context=true` 時重排。省略 `score_threshold` 時，重排路徑預設採用 `rerank.threshold`（`0.1`），純向量路徑（含重排失敗回退）預設為 `0`。`score` 尺度取決於底層向量度量與後處理，見[系統與運維 API](system-and-ops.md)。
- **圖片檢索**：多模態 embedding 模型接受 `image_url`（`data:image/...;base64,...`、`http(s)://` 或 `viking://` URI），預設檢索 L2 葉子節點；純文本模型會拒絕圖片輸入。
- **事件時間衰減**：作用於語義 `find` 與 `search`（`list`/`context`）中帶 `memory_type=events` 標籤的命中。`events_time_decay_protection` 取 `null`（關閉）、`"0"`（立即衰減）或 `"Xm"`/`"Xh"`/`"Xd"`（保護期內保持原分，之後基於已索引 `updated_at` 指數衰減）。衰減在向量引擎召回階段、模型重排前完成；`list` 響應在最終 `score` 外另返回召回階段的 `origin_score` 與 `time_score`。

## 語義與上下文檢索

### 語義查詢（Find）

`POST /api/v1/search/find` · 許可權：`USER / ADMIN`

執行單次全域向量檢索，不觸發會話意圖分析或重排序。支援文本查詢、多模態圖片查詢、純過濾查詢與 Item Search。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `query` | Body | `string` | 否 | `""` | 查詢文本；圖片查詢或純過濾查詢可省略 |
| `image_url` | Body | `string \| string[]` | 否 | `null` | 圖片 URI（`data:image/...;base64,...`、`http(s)://`、`viking://`）；需多模態 embedding |
| `target_uri` | Body | `string \| string[]` | 否 | `""` | 限制檢索範圍的一條或多條 URI 字首 |
| `context_type` | Body | `string \| string[]` | 否 | `null` | 限定 `memory`、`resource` 和/或 `skill` |
| `tags` | Body | `string[]` | 否 | `null` | `key=value` 檢索標籤（保留輸入大小寫），多項按 AND 組合 |
| `limit` | Body | `integer` | 否 | `10` | 最大返回條數（`>= 1`） |
| `node_limit` | Body | `integer` | 否 | `null` | 可選別名，傳入時覆蓋 `limit`（`>= 1`） |
| `score_threshold` | Body | `number` | 否 | `null` | 最低相關性分數閾值 |
| `filter` | Body | `object` | 否 | `null` | 後設資料過濾表示式 |
| `since` | Body | `string` | 否 | `null` | 時間下界（`2h`、`30m`、ISO 8601、`YYYY-MM-DD`；無時區按 UTC 解析） |
| `until` | Body | `string` | 否 | `null` | 時間上界（格式同 `since`） |
| `time_field` | Body | `string` | 否 | `"updated_at"` | `since`/`until` 對應欄位：`"updated_at"` 或 `"created_at"` |
| `level` | Body | `integer \| string \| integer[]` | 否 | `null` | 限定層級：`0`（L0）、`1`（L1）、`2`（L2）或 `"0,1,2"` |
| `search_as_item` | Body | `boolean` | 否 | `false` | 開啟 [Item Search](#item-search-preview) |
| `args` | Body | `object` | 否 | `null` | Item 聚合選項，如 `{"aggregation":"sum"}`（預設 `"max"`） |
| `events_time_decay_protection` | Body | `string \| null` | 否 | `null` | 事件時間衰減保護期（`null`、`"0"`、`"7d"`）；須配合 `query` 或 `image_url` |
| `include_provenance` | Body | `boolean` | 否 | `false` | 在響應中附帶 provenance 資訊 |
| `extra_fields` | Body | `string[]` | 否 | `null` | 按需附加欄位：`tags`、`metadata`（僅 `mode="list"` 支援，`search_as_item=true` 不支援） |
| `read_content` | Body | `boolean` | 否 | `false` | 按可見內容語義內聯每條命中的完整正文為 `content`（請用 `limit` 控制大小） |
| `telemetry` | Body | `boolean \| object` | 否 | `false` | 在響應中附帶操作遙測摘要 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/search/find \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"query":"how to authenticate users","target_uri":"viking://resources","tags":["env=prod"],"limit":10}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "memories": [],
    "resources": [
      {
        "context_type": "resource",
        "uri": "viking://resources/docs/auth.md",
        "level": 2,
        "score": 0.84,
        "category": "",
        "match_reason": "",
        "abstract": "OAuth 2.0 and API key authentication guide.",
        "overview": null
      }
    ],
    "skills": [],
    "total": 1
  }
}
```

**返回欄位說明**：`memories`、`resources`、`skills` 包含 `MatchedContext` 條目（`uri`、`context_type`、`level`、`score`、`abstract`、`size`——來自索引 `metadata`（`__file_info.size`，相容舊 `description` 雙讀）的檔案位元組數，採用儲存 `stat.size` 含加密開銷，L0/L1 對應 `.abstract.md`/`.overview.md`，Item 根/舊資料/異常為 `null`，`0` 為合法值，可通過 `reindex` 在不重算向量的前提下補齊或校正，`overview`、`category`、`match_reason`，`extra_fields` 包含 `"metadata"` 時附帶 `metadata`，`read_content=true` 時附帶 `content`，開啟事件衰減時附帶 `origin_score`/`time_score`，Item 命中另含 `item_uuid`/`item_attrs`/`item_extra_info`）以及 `total`。如需在不重新向量化的前提下清理歷史非法標籤，可呼叫 `POST /api/v1/content/set_tags` 傳 `{"uri": "<uri>", "tags": [], "mode": "append"}`（目錄子樹加 `"recursive": true`）。常見錯誤：`400 INVALID_ARGUMENT`（未知欄位、非法標籤/URI、無查詢文本/圖片卻傳衰減保護期）、`501 UNIMPLEMENTED`（本地索引傳 `search_as_item=true`）。
**SDK**：Python `client.find(query, target_uri=..., options=...)` · TypeScript `client.find(query, options)` · Go `client.Find(ctx, query, opts)`

### 會話檢索（列表模式）

`POST /api/v1/search/search` · 許可權：`USER / ADMIN`

執行會話感知的語義或 BM25 關鍵詞檢索並返回排序命中列表（`mode="list"`，預設）。須提供 `query` 或 `image_url`（純過濾查詢請用 `find`）；僅當 `session_id` 有會話內容且開啟 `retrieval.enable_intent=true` 時觸發意圖分析（圖片與 Item 模式跳過）。

**請求引數**

繼承 `find` 的全部 Body 引數，另增：

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `mode` | Body | `string` | 否 | `"list"` | `"list"` 返回排序命中；設為 `"context"` 啟用[上下文組裝檢索](#search-context-mode) |
| `search_type` | Body | `string` | 否 | 自動 | 省略時：後端為已索引內容的 Elasticsearch，且請求未設定 `score_threshold`、`image_url`、`args` 或 `search_as_item`，則使用 `"hybrid"`；否則使用 `"semantic"`。`"auto"` 規則相同，但允許設定 `score_threshold`，此時門檻作用於混合檢索的排名分數；記憶外掛會傳送此值。可選值：`"semantic"`（向量召回）、`"keywords"`（遠端 VikingDB 或 Elasticsearch BM25 全文召回）或 `"hybrid"`（兩者並行，按排名融合）。`"keywords"` 與 `"hybrid"` 須提供非空 `query` 並拒絕 `image_url`；`"hybrid"` 另拒絕 `args` 與 `search_as_item` |
| `session_id` | Body | `string` | 否 | `null` | 用於意圖分析與查詢擴充套件的會話 ID（Item 模式忽略） |
| `args` | Body | `object` | 否 | `null` | `search_type="keywords"` 時支援 `bm25_k1`（`> 0`）、`bm25_b`（`[0, 1]`）、`post_process_input_limit`（`limit`–`2000000`）；或 Item `aggregation`（`"max"`/`"sum"`）。未知鍵報錯 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/search/search \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"query":"best practices","session_id":"abc123","context_type":"resource","events_time_decay_protection":"1d","limit":10}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "memories": [],
    "resources": [
      {
        "context_type": "resource",
        "uri": "viking://resources/docs/oauth-best-practices/.overview.md",
        "level": 1,
        "score": 0.95,
        "category": "",
        "match_reason": "Context-aware match: OAuth login best practices",
        "abstract": "OAuth 2.0 best practices for login pages.",
        "overview": "Covers token handling, redirect URI validation, and state parameters."
      }
    ],
    "skills": [],
    "query_plan": {
      "reasoning": "Expand OAuth implementation query using session history.",
      "queries": [
        {
          "query": "OAuth 2.0 best practices",
          "context_type": "resource",
          "intent": "Find OAuth implementation guidelines",
          "priority": 3
        }
      ]
    },
    "total": 1
  }
}
```

**返回欄位說明**：與 `find` 返回相同的 `memories`、`resources`、`skills` 和 `total`，觸發意圖分析時額外返回 `query_plan`（`reasoning`、`queries[]`）。列表模式下 `limit` 限制每條規劃查詢的返回條數（多條擴充套件查詢時 `total` 可超 `limit`；Item 模式下 `limit` 限制總 Item 數）。常見錯誤：`400 INVALID_ARGUMENT`（`mode="list"` 傳入 context 專用欄位、`search_type="keywords"` 傳入 `image_url`、`args` 含未知鍵）。
**SDK**：Python `client.search(query, session_id=..., options=...)` · TypeScript `client.search(query, options)` · Go `client.Search(ctx, query, opts)`

### 上下文組裝檢索（Context 模式） {#search-context-mode}

`POST /api/v1/search/search` · 許可權：`USER / ADMIN`

在單次服務端請求中按 token 預算組裝可直接注入的 XML 上下文塊（`rendered`），支援有界查詢擴充套件、跨輪去重和可選服務端摘要重寫（`mode="context"`）。

**請求引數**

共用列表模式的 `query`、`search_type`、`image_url`、`context_type`、`limit`（僅無配額模式）、`node_limit`、`score_threshold`、`filter`、`tags`、`since`、`until`、`time_field`、`events_time_decay_protection` 與 `telemetry`（傳入 `target_uri`、`read_content=true`、`extra_fields` 或 `args` 返回 `400`；`level` 會被忽略），另增：

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `mode` | Body | `string` | 是 | `"list"` | 必須為 `"context"` |
| `session_id` | Body | `string` | 否 | `null` | 啟用 `query_expansion` 與 `dedup_turns` 必填 |
| `query_expansion` | Body | `string` | 否 | `"auto"` | `"auto"`（有界會話擴充套件，最多 3 條查詢，失敗回退原查詢）或 `"off"` |
| `max_tokens` | Body | `integer` | 否 | `1600` | Token 預算（`64`–`32000`；CJK ≥ `0x3000` 按 1.5 tok/字，其餘按字元數/4） |
| `purpose` | Body | `string` | 否 | `null` | 六桶預設配額：`"chat"`（`events:3, entities:3, preferences:1, experiences:1, resources:1, skills:1`）或 `"coding"`（`events:1, entities:2, preferences:1, experiences:1, resources:3, skills:2`）；傳 `quotas` 時忽略 |
| `quotas` | Body | `object` | 否 | `null` | `events`、`entities`、`preferences`、`experiences`、`resources`、`skills` 分桶上限（`0` 關閉該桶；剩餘名額讓給其他桶；忽略 `limit`） |
| `detail` | Body | `string \| object` | 否 | `null` | 全域或按類別指定最高檔位（`"abstract"`、`"overview"`、`"full"`；省略取各類預設檔；`"auto"` 已廢棄） |
| `dedup_turns` | Body | `integer` | 否 | `0` | 冷卻視窗：已返回 URI 在後續 N 次會話召回中跳過（`0`–`100`）；去重記錄存於 `{session_uri}/.recall_log.json` |
| `exclude_uris` | Body | `string[]` | 否 | `[]` | 無狀態排除 URI 列表（最多 200 條；目錄 URI 排除整棵子樹） |
| `peer_scope` | Body | `string` | 否 | `"all"` | `"actor"` 排除其他 peer；`"all"` 包含所有 peer |
| `other_peer_penalty` | Body | `number \| object` | 否 | 預設值 | 對其他 peer 命中的分數折損 |
| `rewrite` | Body | `boolean \| string` | 否 | `false` | 服務端 digest 重寫（`true`、`false` 或 `"auto"`，`"auto"` 需配置 `query_planner`） |
| `rewrite_max_bullets` | Body | `integer` | 否 | `6` | Digest 條數上限（`1`–`20`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/search/search \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"query":"繼續剛才的重構","mode":"context","session_id":"cc-1a2b3c","purpose":"coding","dedup_turns":5,"max_tokens":3000}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "entries": [
      {
        "uri": "viking://user/default/memories/events/2026/07/14/tier_design.md",
        "category": "events",
        "score": 0.45,
        "detail": "full",
        "text": "# Summary\n檔位預設策略按類別區分。",
        "origin": "self"
      }
    ],
    "rendered": "<memory uri=\"viking://user/default/memories/events/2026/07/14/tier_design.md\" type=\"events\" score=\"0.45\" detail=\"full\">\n# Summary\n檔位預設策略按類別區分。\n</memory>",
    "digest": "",
    "stats": {
      "candidates": 13,
      "returned": 1,
      "max_tokens": 3000,
      "used_tokens": 210,
      "query_expansion": "used",
      "rewrite": "off",
      "dedup": {"turns": 5, "status": "ok", "cooled": 2, "turn": 34}
    }
  }
}
```

**返回欄位說明**：`entries[]`（`uri`、`category`、`score`、`detail`、`text`、`origin`）、`rendered`（可直接注入的 XML 塊）、`digest`（重寫摘要或 `""`）與 `stats`（預算消耗、`tier_counts`、`query_expansion`、`rewrite` = `"off"|"ok"|"no_relevant"|"failed"|"timeout"`、`dedup`，以及可選 `ignored`、`rerank`、`retrieval_errors`）。預設檔位：`events` 預設 `overview`（有餘量可加深至 `full`）；`entities`/`preferences`/`experiences`/`memories`（僅無配額模式命中）/`resources`/`skills` 預設 `abstract`；目錄讀取 `.overview.md`（預置導航根不返回）；Skill 包在配額與去重前合併為單條 `<包根>/SKILL.md`。單條上限為 `max_tokens ÷ 候選數 × 2`（超限時逐檔退檔而不截斷，最低保底裸 `uri`）。當 `stats.rewrite == "no_relevant"` 時，`digest` 和 `rendered` 均返回 `""`，且不寫入去重記錄。常見錯誤：`400 INVALID_ARGUMENT`（傳 `target_uri`、`read_content=true`、`args` 或未知 `quotas`/`detail` 鍵）。
**SDK**：Python `client.search_context(query, ...)` · TypeScript `client.searchContext(query, options)` · Go `client.SearchContext(ctx, query, opts)`

## Item Search（預覽） {#item-search-preview}

僅支援配置了 Item 欄位的商業版 VikingDB 集合（按 `account_id` 分片、`uri` 為 path 型別、`list<string>` `item_uuids` 按 `union` 繼承、根節點儲存 `item_attrs`）；本地索引返回 `501 UNIMPLEMENTED`。

- 通過[檔案系統 API（`mkdir`）](filesystem.md)、[資源 API（`add_resource`）](resources.md)或[技能 API（`add_skill`）](skills.md)（預設關閉）傳入 `as_item=true` 及可選字串鍵值對 `item_attrs` 宣告 Item 目錄。重導或在可索引目錄間移動時保留 `item_uuid`；移入 `viking://system` 會清理源子樹宣告。
- 在 `POST /api/v1/search/find` 或 `POST /api/v1/search/search`（`mode="list"`）中傳 `search_as_item=true`；搭配 `level: [2]` 匹配正文檔案並歸併至 `level=0` Item 根，按 `args.aggregation`（預設 `"max"` 或 `"sum"`）聚合後應用 `score_threshold`。
- 須提供 `query` 或 `image_url`（不支援純過濾），直接使用引擎分數，跳過會話上下文，且 `read_content`、`include_provenance`、`extra_fields` 與 `events_time_decay_protection` 須保持預設值。

```json
{
  "query": "港口日落",
  "target_uri": "viking://resources/videos/harbor",
  "level": [2],
  "search_as_item": true,
  "args": {"aggregation": "max"}
}
```

## 正則與路徑匹配

### 正則內容搜尋（Grep）

`POST /api/v1/search/grep` · 許可權：`USER / ADMIN`

使用 Rust `regex` 語法逐行匹配檔案內容（不支援環視與反向引用）。傳入多條 URI 時按 URI 順序合併去重。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | `string \| string[]` | 是 | — | 單條 URI 或 1–10 條 `viking://` URI 列表 |
| `exclude_uri` | Body | `string` | 否 | `null` | 要排除的 URI 字首 |
| `pattern` | Body | `string` | 是 | — | Rust `regex` 逐行匹配模式 |
| `case_insensitive` | Body | `boolean` | 否 | `false` | 忽略大小寫 |
| `tags` | Body | `string[]` | 否 | `null` | 匹配前按全部 `k=v` 標籤預過濾檔案（AND） |
| `files_with_matches` | Body | `boolean` | 否 | `false` | 只返回去重的匹配檔案 URI（`files`、`count`、`files_scanned`）；`node_limit` 按檔案數計數，忽略上下文與行內容 |
| `before_context` | Body | `integer` | 否 | `0` | 每條命中前返回的上下文行數（`>= 0`） |
| `after_context` | Body | `integer` | 否 | `0` | 每條命中後返回的上下文行數（`>= 0`） |
| `extra_fields` | Body | `string[]` | 否 | `null` | 不過濾時按需在每條命中中附加欄位（支援 `tags`、`metadata`） |
| `node_limit` | Body | `integer` | 否 | `256` | 最大返回命中行數（`files_with_matches=true` 時為最大檔案數） |
| `level_limit` | Body | `integer` | 否 | `10` | 最大目錄遍歷深度 |
| `strict` | Body | `boolean` | 否 | `false` | 跳過全文索引候選召回，直接掃描檔案系統原文（仍受 `node_limit`、`level_limit` 和 ACL 約束） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/search/grep \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"uri":"viking://resources","pattern":"authentication","case_insensitive":true,"before_context":1,"after_context":1,"tags":["team=search"],"strict":false}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "matches": [
      {
        "uri": "viking://resources/docs/auth.md",
        "line": 15,
        "size": 16384,
        "content": "User authentication is handled by...",
        "before_context": [{"line": 14, "content": "## Authentication"}],
        "after_context": [{"line": 16, "content": "Configure an API key before sending requests."}],
        "tags": ["team=search"]
      }
    ],
    "count": 1
  }
}
```

**返回欄位說明**：預設返回 `matches[]`（`uri`、`line`、`size`——完整檔案位元組數，加密檔案為解密後位元組數，不可用時為 `null`、`content`，可選 `before_context`/`after_context`、`tags`/`metadata`）與 `count`；設定 `files_with_matches=true`（CLI `-l` / `--files-with-matches`）時僅返回去重的 `files[]`、`count`、`files_scanned`（不返回 `matches` 與行內容，仍保留 `limit_reached`/`candidate_limit_reached`/`notice`）。可選 `limit_reached`（原生檔案系統 grep 在 ACL 過濾前應用 `node_limit`，截斷時為 `true`）、可選 `candidate_limit_reached`（BM25 候選達上限時為 `true`）及可選 `notice`。只要使用了索引候選召回，無論是否命中或達到上限，響應均攜帶 `result.notice`（檔案系統直掃及 `strict=true` 省略）：
> This search used index-based candidate retrieval, so results may be incomplete. For strict search, call grep again with the same parameters and set strict=true.

常見錯誤：`400 INVALID_ARGUMENT`（非法正則、超過 10 條 URI、非法 URI/標籤）、`404 NOT_FOUND`。
**SDK**：Python `client.grep(uri, pattern, ...)` · TypeScript `client.grep(uri, pattern, options)` · Go `client.Grep(ctx, uri, pattern, opts)` / `client.GrepMulti(ctx, uris, pattern, opts)`

### 萬用字元路徑匹配（Glob）

`POST /api/v1/search/glob` · 許可權：`USER / ADMIN`

按 shell 萬用字元（`*`、`**`、`?`、`[]`）相對各根目錄匹配檔案與目錄 URI，結果按 URI 順序合併去重。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `pattern` | Body | `string` | 是 | — | Glob 模式（如 `**/*.md`） |
| `uri` | Body | `string \| string[]` | 否 | `"viking://"` | 單條或 1–10 條起始根 URI |
| `node_limit` | Body | `integer` | 否 | `256` | 最大返回匹配數 |
| `extra_fields` | Body | `string[]` | 否 | `null` | 附加 `name`、`uri`、`path`、`type`、`size`、`mode`、`mtime`、`locked`、`id`、`count`、`tags`、`metadata`（傳入後 `matches` 由 URI 字串變為條目物件） |
| `tags` | Body | `string[]` | 否 | `null` | 按全部 `k=v` 標籤過濾（AND；返回含 `tags` 的條目物件） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/search/glob \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"pattern":"**/*.md","uri":"viking://resources","tags":["team=search"],"extra_fields":["tags","metadata"]}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "matches": [
      {
        "uri": "viking://resources/docs/api.md",
        "tags": ["team=search"],
        "metadata": {
          "__file_info": {"size": 2048, "created_by": "u_alice", "updated_by": "u_alice"}
        }
      }
    ],
    "count": 1
  }
}
```

**返回欄位說明**：`matches`（預設返回 URI 字串陣列；指定 `extra_fields` 或 `tags` 時返回含 `uri` 及所請求欄位的條目物件陣列）與 `count`。常見錯誤：`400 INVALID_ARGUMENT`（超過 10 條 URI、非法 URI/標籤）、`404 NOT_FOUND`。
**SDK**：Python `client.glob(pattern, uri=..., ...)` · TypeScript `client.glob(pattern, uri, options)` · Go `client.Glob(ctx, pattern, uri, opts)` / `client.GlobMulti(ctx, pattern, uris, opts)`

## 相關文件

- [檢索與召回指南](../../features/retrieval.md)
- [檢索機制](../../concepts/retrieval.md)
- [資源與內容 API](content.md)
- [會話與記憶 API](memory.md)
- [上下文模型](../../concepts/context-model.md)
