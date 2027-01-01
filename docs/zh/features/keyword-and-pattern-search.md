---
description: 使用 OpenViking 的 BM25 全文關鍵詞檢索、Rust 正則 grep（索引加速與 strict 檔案系統直掃）以及多根路徑通配 glob 精確查詢程式碼、識別符號、錯誤碼與檔案。
---

# 關鍵詞、正則與路徑搜尋

向量語義檢索擅長理解意圖與同義表達，但在查詢**精確函式名、錯誤碼、配置鍵、日誌片段或檔案路徑**時，詞面與模式匹配更直接可靠。OpenViking 提供三檔精確檢索工具，全部原生支援路徑字首、顯式標籤（`--tags k=v`）和 ACL / Peer 許可權隔離：

| 工具 | 匹配方式 | 適用場景 | 依賴條件 |
| --- | --- | --- | --- |
| **`search --search-type keywords`** | BM25 全文相關性打分 | 術語、錯誤碼、識別符號、長文件詞面相關性排序 | 遠端 VikingDB 或 Elasticsearch 後端 |
| **`grep`** | Rust `regex` 逐行正則匹配 | 精確程式碼符號、配置項、帶上下文行的全文查詢 | 所有部署模式（有全文索引時自動加速，支援 `strict` 直掃） |
| **`glob`** | Shell 路徑通配（`*`、`**`、`?`、`[]`） | 按檔名或目錄層級定位檔案與目錄 | 所有部署模式 |

完整 HTTP 與多語言 SDK 引數見[檢索 API](../reference/api/retrieval.md)。

## BM25 全文關鍵詞檢索

將 `ov search` 的 `--search-type` 設為 `keywords`，即可使用 BM25 全文召回替代向量檢索。支援疊加 `--uri` 路徑字首、`--tags` 標籤過濾、時間視窗與重排，並可通過 `--args` 調節 BM25 引數：

```bash
# 按錯誤碼或精確符號在文件目錄內執行 BM25 檢索
ov search "ERR_PATH_LOCK_TIMEOUT" --search-type keywords \
  --uri viking://resources/docs

# 結合標籤過濾並自定義 BM25 引數（bm25_k1 > 0, bm25_b ∈ [0, 1]）
ov search "SessionCompressorV3" --search-type keywords \
  --uri viking://resources/codebase \
  --tags team=core \
  --args '{"bm25_k1":1.5,"bm25_b":0.75}'
```

使用邊界：
- 須提供非空 `query`，不接受 `--image`（多模態圖片僅用於語義檢索）。
- `--args` 支援 `bm25_k1`（詞頻飽和度，`> 0`）、`bm25_b`（文件長度歸一化，`[0, 1]`）與 `post_process_input_limit`（`limit`–`2000000`）；傳入未知鍵會直接報錯。Elasticsearch 的 BM25 引數[按索引配置](../operate/storage/vector-backends.md#elasticsearch)，因此會在此拒絕 `bm25_k1` / `bm25_b`，並忽略 `post_process_input_limit`。
- 在 Elasticsearch 上，支援全文索引之前寫入的記錄須先[重建索引](../operate/storage/vector-backends.md#elasticsearch)。
- 適合與[語義檢索與多維過濾](retrieval.md)搭配：先用 `keywords` 查專有名詞/錯誤碼，再用 `semantic` 查概念與設計方案。

## 混合檢索

混合檢索並行語義檢索與關鍵詞檢索，適合同時包含概念與精確術語的查詢。在 Elasticsearch 上，帳戶已有索引內容時，`search`（不含 `find`）預設使用混合檢索。如需停用，請傳入 `--search-type semantic`。

未指定檢索類型但設定了 `--threshold` 或 `--image` 的請求仍使用語義檢索；配額桶設定了 `min_score` 時，上下文組裝亦同。若要在混合檢索中使用門檻，請明確指定：

```bash
ov search "會話為何出現 ERR_PATH_LOCK_TIMEOUT" --search-type hybrid --threshold 0.4 \
  --uri viking://resources/docs
```

- 兩份結果以倒數排名融合（RRF）合併，兩種檢索都命中的文件會排在只被其中一種命中的文件之前。
- 分數介於 0 到 1，代表**排名而非相似度**：`1.0` 表示在兩種檢索中都排第一，只被一種命中的文件最高為 `0.5`。請勿沿用為語義檢索調整的 `--threshold`。啟用重排時，結果改用重排模型的分數。
- 後端與查詢要求與關鍵詞檢索相同，另需 embedding 模型，且不接受 `--args`。`events_time_decay_protection` 只影響語義檢索部分。

記憶外掛（Claude Code、Codex、OpenClaw 等）的自動召回在 Elasticsearch 上同樣使用混合檢索，在其他後端使用語義檢索。使用混合檢索時，外掛的 `scoreThreshold` 按排名過濾：預設 `0.35` 約保留任一檢索的前 25 筆，高於 `0.5` 則只保留兩種檢索都命中的結果。

## 正則內容搜尋（`grep`）

`grep` 基於 Rust `regex` 引擎逐行匹配檔案內容（不支援環視與反向引用），支援一次傳入 1–10 條 `-u/--uri` 根路徑、`-x/--exclude-uri` 排除字首、`-i` 忽略大小寫、`-b`/`-a` 上下文行和 `--tags` 預過濾：

```bash
# 在多個目錄內搜尋配置項並顯示前後 2 行上下文，排除歸檔目錄
ov grep "recall_rewrite_timeout_s" \
  -u viking://resources/docs -u viking://resources/codebase \
  -x viking://resources/docs/archive \
  -b 2 -a 2 --tags env=prod

# 忽略大小寫並輸出命中檔案標籤
ov grep "token_header_prefix" -u viking://resources/docs -i -f tags
```

### 索引候選加速 vs `strict` 嚴格直掃

| 模式 | 行為 | 適用場景 |
| --- | --- | --- |
| **預設（`strict=false`）** | 存在全文索引時先通過索引快速召回候選檔案，再對候選執行正則匹配；響應中會附帶 `notice` 提示結果來自索引候選 | 大規模倉庫下的日常快速搜尋 |
| **嚴格直掃（`strict=true`）** | 跳過全文索引候選，直接遍歷掃描檔案系統原文（仍受 `node_limit`、`level_limit` 和 ACL 約束） | 審計、遷移核查或要求 100% 不漏檢的精確掃描 |

HTTP / SDK 中啟用嚴格直掃示例：

```bash
curl -sS -X POST "http://127.0.0.1:1933/api/v1/search/grep" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "uri": "viking://resources/docs",
    "pattern": "ov_privacy:[a-z0-9_-]+:",
    "before_context": 1,
    "after_context": 1,
    "strict": true
  }'
```

返回結果包含 `matches[]`（含 `uri`、`line`、`size`、`content` 及可選上下文行）與 `count`；當命中數達到 `node_limit`（預設 `256`）或 BM25 候選達上限時，響應會顯式標記 `limit_reached` / `candidate_limit_reached`。

## 萬用字元路徑匹配（`glob`）

`glob` 按標準萬用字元（`*`、`**`、`?`、`[]`）相對 1–10 條起始根 URI 匹配檔案與目錄，結果按 URI 順序合併去重：

```bash
# 查詢使用者私有和帳號共享目錄下的全部 SKILL.md
ov glob "**/SKILL.md" -u viking://~/skills -u viking://agent/skills

# 結合標籤過濾，並附加後設資料欄位（返回結構化條目物件）
ov glob "**/*.md" -u viking://resources/docs \
  --tags team=security \
  -f uri,size,mtime,tags
```

- 預設返回匹配 URI 字串列表；傳入 `--tags` 或 `-f/--fields` / `extra_fields`（支援 `name,uri,path,type,size,mode,mtime,locked,id,tags,metadata`）後返回包含所請求欄位的條目物件陣列。

## 相關文件

- [語義檢索與多維過濾](retrieval.md) — `find`、`search`、路徑字首、Tag、時間衰減與多模態檢索
- [上下文組裝與召回調優](context-assembly.md) — `search --mode context` 預算組裝與外掛延遲調優
- [檔案系統](filesystem.md) — `ov ls`、`ov tree`、`ov read` 與 `ov attrs set-tags`
- [檢索 API](../reference/api/retrieval.md) — BM25、`grep` 與 `glob` 完整引數與錯誤碼
