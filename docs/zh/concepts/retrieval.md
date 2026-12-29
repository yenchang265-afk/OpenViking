---
description: 理解 OpenViking 的會話意圖分析、全域向量檢索、`find` 與 `search` 區別、內部檢索模式及重排（Rerank）策略。
---

# 檢索機制

OpenViking 在統一的雙層儲存（RAGFS + 向量/全文索引）之上執行全域檢索，在召回前支援會話意圖分析，在召回階段統一疊加路徑字首、顯式標籤、時間衰減與 ACL 過濾，並在召回後執行可選的一次重排（Rerank）：

```text
查詢 → 意圖分析（可選）→ 路徑/Tag/ACL 過濾 + 向量/BM25 召回（含事件衰減）→ 可選重排 → 排序 / 組裝結果
```

## `find` 與 `search` 對比

| 維度 | `find` | `search` |
| --- | --- | --- |
| 會話上下文 | 不使用 | 可選（傳入 `session_id` 時使用） |
| 意圖分析 | 不使用 | `retrieval.enable_intent=true` 且會話有摘要或訊息時呼叫 LLM |
| 查詢數量 | 單條直接查詢 | 0–5 條規劃後的 `TypedQuery` |
| 內部檢索模式 | 始終為 `QUICK` | 配置可用 Rerank 時自動啟用 `THINKING`，否則 `QUICK` |
| 延遲 | 較低 | 取決於意圖分析、規劃查詢數與重排 |
| 適用場景 | 簡單直查 | 依賴上下文的複雜 Agent 任務 |

在 `search` 中，`limit` 作用於**每一條規劃查詢**；因此多條查詢合併後的總結果數可能超過 `limit`，且當前不保證跨查詢去重。

## 意圖分析

當 `retrieval.enable_intent=true` 且會話包含壓縮摘要或訊息時，`IntentAnalyzer` 呼叫 `query_planner` 模型（未配置時回退到 `vlm`，見[服務端配置](../reference/config/server.md)），輸入三項內容：

- 會話壓縮摘要
- 最近 5 條訊息
- 當前使用者查詢

輸出 0–5 條 `TypedQuery`（包含重寫後的 `query`、`context_type`、`intent` 及 1–5 級 `priority`）：

| 上下文型別 | 查詢風格 | 示例 |
| --- | --- | --- |
| `skill` | 動詞開頭 | `"建立 RFC 文件"`、`"提取 PDF 表格"` |
| `resource` | 名詞短語 | `"RFC 文件模板"`、`"API 使用指南"` |
| `memory` | 使用者視角描述 | `"使用者的程式碼規範偏好"` |

閒聊或問候會產出 `0` 條查詢以跳過無謂檢索；複雜任務則可同時拆出技能、資源與記憶多路查詢。

## 全域檢索與檢索模式

`HierarchicalRetriever` 對每條查詢執行一次全域向量搜尋，由目標目錄、上下文型別、ACL 許可權、後設資料過濾與可選 `level` 共同限定範圍。未指定 `level` 時，文本查詢直接命中 L0/L1/L2 記錄——系統已移除目錄優先佇列、逐層遞迴遍歷、父子分數傳播與多輪收斂邏輯。

| 內部模式 | 向量召回候選數 | 重排（Rerank）行為 |
| --- | --- | --- |
| `QUICK` | `limit` | 不執行 |
| `THINKING`（已配置可用 Rerank） | `2 × limit` | 對召回候選執行一次重排，返回最多 `limit` 條 |
| `THINKING`（無可用 Rerank） | `limit` | 不執行 |

補充規則：

- **與 LLM 思考引數無關**：`QUICK` / `THINKING` 是檢索層內部模式，不控制大模型的推理引數或意圖分析。
- **Context 模式（`search(mode="context")`）**：通過 `find()` 召回候選（預設按向量分數排序）；當服務端啟用 `retrieval.apply_rerank_to_context` 時，會在按配額與 Token 上限裁剪之前，結合原始查詢及會話擴充套件查詢，對合並後的候選集統一重排一次。
- **影像查詢**：跳過文本重排，召回 `limit` 條候選；未顯式指定 `level` 時預設搜尋 `level=2`。

## 過濾邊界、BM25 召回與事件時間衰減

- **路徑字首與多維過濾**：每條索引記錄均繫結規範 `viking://` 路徑、租戶/ACL 歸屬、上下文型別、層級（L0/L1/L2）、`k=v` 標籤與時間戳。檢索先在索引側按 `target_uri` 字首、`tags`（AND）、`context_type`、`level`、時間窗及 `actor_peer_id` 邊界收窄候選，確保“能搜到”與“能讀到”一致。
- **語義向量 vs BM25 關鍵詞**：`search` 在已索引內容的 Elasticsearch 上預設為混合檢索，其他情況預設走語義向量召回；在遠端 VikingDB 或 Elasticsearch 上傳入 `search_type="keywords"` 切換為 BM25 全文召回，適合精確術語、符號與錯誤碼；`search_type="hybrid"` 則並行兩者並按排名融合（`grep` 同樣優先複用全文索引候選，或以 `strict=true` 直掃檔案系統）。
- **事件時間衰減時機**：`events_time_decay_protection` 作用於帶 `memory_type=events` 的語義命中，在**向量召回階段、模型重排之前**按已索引 `updated_at` 施加指數衰減（保護期內維持原分），並在 `list` 響應中保留召回階段的 `origin_score` 與 `time_score`。

## 重排與分數閾值

重排僅作用於全域向量搜尋已召回的候選集合，不會觸發二次檢索：

- **輸入文本**：讀取每條候選向量記錄中儲存的 `abstract` 欄位。
- **純分值排序**：重排可用時直接使用重排分數；未配置重排、呼叫失敗或返回無效結果時回退為向量分數。系統不會將訪問頻次、更新時間或父目錄分數混入排序。
- **閾值生效時機**：在重排之後執行過濾。顯式傳入的請求引數 `score_threshold` 對任意分數生效；省略時，`rerank.threshold` 僅過濾模型重排分數，向量分數僅要求大於 `0`。

HTTP 與 SDK 返回結構（`MatchedContext`、`FindResult`、`query_plan`）見[檢索 API](../reference/api/retrieval.md)；路徑索引、標籤過濾、BM25 關鍵詞檢索與上下文組裝用法見[檢索指南](../features/retrieval.md)。

## 相關文件

- [上下文模型](context-model.md) — 五類上下文、統一檢索範圍與 L0/L1/L2 分層
- [上下文提取](extraction.md) — 所有寫入入口如何轉化為可檢索的 L0/L1/L2 與向量索引
- [檢索](../features/retrieval.md) — 路徑字首索引、Tag 過濾、BM25、上下文組裝與 `grep`/`glob`
- [檢索 API](../reference/api/retrieval.md) — `find`、`search`、Item Search 與多模態檢索契約
- [服務端配置](../reference/config/server.md) — `query_planner`、`retrieval` 與 `rerank` 配置
