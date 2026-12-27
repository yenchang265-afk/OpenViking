---
description: 使用 OpenViking 的路徑字首索引、顯式 Tag 過濾、L0/L1/L2 層級、時間視窗與事件衰減、多模態以圖搜圖和 Item 聚合檢索精準定位上下文。
---

# 語義檢索與多維過濾

與傳統扁平向量庫不同，OpenViking 的檢索建立在 `viking://` 虛擬檔案系統與雙層索引之上：**路徑字首索引**、**顯式標籤（Tag）**、**L0/L1/L2 層級**、**時間視窗與衰減**以及 **ACL / Peer 許可權邊界**統一作用於各類檢索。

<RetrievalOverviewDiagram />

OpenViking 按場景提供三套核心檢索能力（規則合規召回見[規則（Beta）](rules.md)）：

| 場景 | 推薦能力 | 詳情指南 |
| --- | --- | --- |
| 按語義、路徑、標籤、時間或圖片找資料 | `find` / `search(mode="list")` | **本頁** |
| 精確搜函式名、錯誤碼、正則或檔案路徑 | BM25 關鍵詞 / `grep` / `glob` | [關鍵詞、正則與路徑搜尋](keyword-and-pattern-search.md) |
| 為 Agent 每輪自動拼裝帶預算的 Prompt 上下文 | `search(mode="context")` + 外掛召回調優 | [上下文組裝與召回調優](context-assembly.md) |

完整 HTTP/SDK 引數與響應欄位見[檢索 API](../reference/api/retrieval.md)；意圖分析與重排原理見[檢索機制](../concepts/retrieval.md)。

## `find` 與 `search`（列表模式）怎麼選

| 維度 | `find` | `search`（`mode="list"`） |
| --- | --- | --- |
| 會話意圖分析與查詢規劃 | 不啟用 | 傳入 `session_id` 且 `retrieval.enable_intent=true` 時啟用（0–5 條規劃查詢） |
| 重排（Rerank） | 永不重排（僅向量分） | 配置可用 Reranker 時對文本查詢執行重排 |
| 預設分數閾值 | 省略 `score_threshold` 時預設 `0` | 走重排路徑預設 `rerank.threshold`（`0.1`），回退純向量時預設 `0` |
| 純過濾查詢（省略 `query`） | 支援 | 不支援（須傳 `query` 或 `image_url`） |
| 典型場景 | 簡單直查、低延遲檢索、以圖搜圖、純條件篩選 | 依賴對話歷史的複雜語義檢索 |

## 路徑字首索引（`--uri` / `target_uri`）

每條索引記錄都攜帶規範 `viking://` 路徑。查詢時直接把範圍限定在單個專案目錄、個人記憶子樹或一組目錄字首（支援單條或多條 URI），並自動疊加 ACL 與 `--actor-peer-id` 單 Peer 檢視過濾：

```bash
# 只在單個專案文件子樹內檢索，不掃全庫
ov find "OAuth 回呼地址校驗規則" --uri viking://resources/auth-service

# 明確限定到當前使用者的偏好記憶目錄
ov find "程式碼評審輸出格式偏好" --uri viking://~/memories/preferences

# 結合 --actor-peer-id 限定單一協作物件檢視
ov --actor-peer-id review-agent find "歷史評審意見" --uri viking://~/peers/review-agent
```

未傳 `target_uri` 時，非 ROOT 身份預設檢索當前使用者空間（`viking://user/{user}`）與帳號共享資源（`viking://resources`）。如需同時召回帳號共享技能，顯式加入 `viking://agent/skills`。

## 顯式標籤過濾（`--tags k=v`）

當業務維度橫跨多個目錄（例如團隊、環境、專案階段）時，先通過 `ov attrs set-tags` 或寫入時打上 `k=v` 標籤；檢索時傳入多個標籤按 **AND** 組合過濾（保留輸入大小寫），`find`、`search`、`grep`、`glob` 全鏈路統一支援：

```bash
# 給目錄子樹批次打標籤（見檔案系統指南）
ov attrs set-tags viking://resources/auth-service --tags team=security,env=prod --recursive

# 語義檢索疊加多標籤 AND 過濾
ov find "金鑰輪換步驟" --tags team=security,env=prod

# 結合會話檢索與標籤過濾
ov search "線上鑑權排障流程" --session-id ops-42 --tags team=security,env=prod
```

## 上下文型別、L0/L1/L2 層級與純過濾查詢

- **按上下文型別過濾（`--context-type`）**：限定 `resource`、`memory`、`skill` 或組合。
- **按層級控粒度（`-L` / `level`）**：`0` 命中目錄 L0 摘要、`1` 命中目錄 L1 概覽、`2` 命中檔案正文；配合 `--read-content` 可在 `list` 模式直接內聯返回每條命中的完整可見正文（建議配合 `--limit` 控制響應體積）。
- **後設資料與純過濾（`--filter`）**：`find` 允許省略 `query`，直接按 `target_uri`、`tags`、`since`/`until`、`filter` 篩選符合條件的上下文條目。

```bash
# 僅檢索最近 7 天更新的記憶與資源 L1/L2，並直接返回正文
ov find "釋出凍結視窗" --context-type memory,resource -L 1,2 --after 7d --limit 10 --read-content
```

## 時間視窗與事件衰減保護

- **時間視窗**：`--after` / `--before`（HTTP 為 `since` / `until`，支援相對時間如 `48h`、`7d` 或 ISO-8601），按 `time_field`（預設 `updated_at`，可選 `created_at`）過濾。
- **事件時間衰減（`--events-time-decay-protection`）**：針對帶 `memory_type=events` 標籤的事件記憶，在向量召回階段（模型重排之前）按已索引 `updated_at` 施加指數衰減。設為 `"7d"` 表示 7 天保護期內保留原分、超出後平滑降權；設為 `"0"` 立即衰減；`list` 響應在最終 `score` 外同時返回 `origin_score` 與 `time_score` 便於排查。

```bash
ov search "最近的架構決策" --session-id dev-101 --events-time-decay-protection 7d
```

## 多模態以圖搜圖與 Item 聚合檢索

### 多模態以圖搜圖

服務端配置多模態 Embedding 模型後，`find` 與 `search` 支援通過 `--image`（HTTP 為 `image_url`）傳入本地檔案路徑、`data:image/...;base64,...`、HTTP URL 或 `viking://` URI。圖片查詢跳過文本重排，預設檢索 L2 葉子節點：

```bash
ov find --image ./arch-sketch.png --uri viking://resources/design-docs --limit 5
```

### Item Search（實體聚合檢索，Preview）

在配置了 Item 欄位的商業版 VikingDB 集合上（本地開源索引返回 `501 UNIMPLEMENTED`），可將包含多份分塊或影片/多模態素材的目錄宣告為實體 Item（`as_item=true` + `item_attrs`），檢索時按實體根聚合 L2 分塊得分，避免單個長文件或影片的多個分塊佔滿結果列表：

```bash
# 宣告實體目錄並寫入結構化屬性（也支援在 add-resource / add-skill 時傳入）
ov mkdir viking://resources/videos/harbor --as-item --item-attrs '{"city":"shanghai","year":"2026"}'

# 命中 L2 分塊並按 max 或 sum 聚合回 L0 Item 根，可按 item_attrs 過濾
ov find "港口日落" --uri viking://resources/videos -L 2 \
  --search-as-item --aggregation max
```

Item Search 須提供 `query` 或 `image_url`（不支援純過濾），跳過會話上下文，且與 `--read-content` 及事件時間衰減互斥。

## 相關文件

- [關鍵詞、正則與路徑搜尋](keyword-and-pattern-search.md) — BM25 全文檢索、`grep` 與 `glob`
- [上下文組裝與召回調優](context-assembly.md) — `search --mode context` 預算組裝與外掛召回延遲調優
- [檢索機制](../concepts/retrieval.md) — 意圖分析、全域檢索模式與重排原理
- [檢索 API](../reference/api/retrieval.md) — 完整 HTTP 與多語言 SDK 契約
- [檔案系統](filesystem.md) — `viking://` 目錄管理與 `ov attrs set-tags`
