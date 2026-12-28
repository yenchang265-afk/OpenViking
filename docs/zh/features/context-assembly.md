---
description: 使用 search --mode context 在單次服務端請求中按 Token 預算、六桶配額、漸進檔位退檔、跨輪去重冷卻與服務端摘要重寫組裝 Agent 上下文，並調優外掛自動召回延遲。
---

# 上下文組裝與召回調優

在真實 Agent 迴圈中，只拿回一堆原始檢索列表遠遠不夠：你還需要控制 **Token 預算**、平衡**記憶/資源/技能配額**、避免**連續多輪重複注入相同內容**，並儘量壓低每輪自動召回的延遲。

OpenViking 的 **`search --mode context`** 將這套上下文編排收斂到單次服務端請求中，直接返回可注入 Prompt 的 XML 塊（`rendered`）或精煉摘要（`digest`）。完整引數契約見[檢索 API（Context 模式）](../reference/api/retrieval.md#search-context-mode)。

```text
查詢 + session_id
  → 有界查詢擴充套件（query_expansion，最多 3 條）
  → 向量 / 關鍵詞召回（含標籤、時間衰減、Peer 權重）
  → 可選統一重排（retrieval.apply_rerank_to_context）
  → 六桶配額分配（purpose / quotas）+ 跨輪去重冷卻（dedup_turns）
  → Token 預算裁剪與檔位退檔（full → overview → abstract → uri）
  → 可選服務端摘要重寫（rewrite）→ 返回 rendered XML / digest + stats
```

## 快速呼叫示例

CLI 與 HTTP 呼叫：

```bash
# CLI 直接輸出組裝後的 rendered 文本（或非空 digest）；加 -o json 檢視 entries 與 stats
ov search "繼續剛才的許可權重構" --mode context --session-id cc-1a2b3c \
  --events-time-decay-protection 7d
```

```bash
curl -sS -X POST "http://127.0.0.1:1933/api/v1/search/search" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "query": "繼續剛才的許可權重構",
    "mode": "context",
    "session_id": "cc-1a2b3c",
    "purpose": "coding",
    "max_tokens": 3000,
    "dedup_turns": 5,
    "events_time_decay_protection": "7d",
    "rewrite": "auto"
  }'
```

> Context 模式面向全域上下文組裝，不接受 `target_uri`、`read_content=true` 或 `args`（傳入返回 `400`），並會忽略 `level`（由檔位退檔策略自動決定）。

## 六桶配額與場景預設

通過 `purpose` 一鍵選擇場景配額，或通過 `quotas` 精細控制 6 類上下文的條數上限（設為 `0` 關閉該桶；某桶未用滿的名額會自動讓渡給其他高分桶）：

| 預設 `purpose` | `events` | `entities` | `preferences` | `experiences` | `resources` | `skills` | 適用場景 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **`coding`** | 1 | 2 | 1 | 1 | 3 | 2 | 程式設計與工程任務（側重專案資料與技能） |
| **`chat`** | 3 | 3 | 1 | 1 | 1 | 1 | 對話與協作任務（側重近期事件與實體記憶） |

- 傳入自定義 `quotas` 時會忽略 `purpose` 與 `limit`。
- Skill 包在配額與去重之前自動合併為單條 `<包根>/SKILL.md`，避免同一個技能包的多個附件重複佔坑。

### 系統級自定義配額（`context_quotas.json`） {#system-context-quotas}

帳號 `ADMIN` 或 `ROOT` 可在 `viking://system/strategy/search/context_quotas.json` 中按 `purpose`（如 `default`、`coding`、`chat`）宣告帳號級配額桶（包括指向團隊共享目錄的自定義桶，如[團隊經驗編譯](team-experiences.md)產出的 `team_experiences`）：

```json
{
  "default": {
    "events": { "uri": ["viking://~/memories/events"], "limit": 5 },
    "team_experiences": {
      "uri": ["viking://resources/team-experiences/"],
      "limit": 3,
      "min_score": 0.2
    }
  }
}
```

關鍵約束：
- **查詢順序**：精確匹配請求 `purpose` → 回退 `default` → 回退內建六桶；單次請求顯式傳入的 `quotas` 與 `score_threshold` 優先於系統配置。
- **欄位邊界**：每套 Profile 最多 `20` 個桶，每桶 `limit` 上限 `50`、`min_score` 範圍 `[0.0, 1.0]`，檔案大小上限 `64 KiB`；`uri` 支援 `viking://~/` 與路徑變數，但禁止指向 `viking://system/...`。
- **快取與許可權**：僅 `ADMIN` 與 `ROOT` 可寫入（所有角色可讀），服務端按帳號快取 `30` 秒並在寫入或刪除時立即失效。

## Token 預算與漸進檔位退檔

`max_tokens` 控制最終組裝結果的總 Token 上限（範圍 `64`–`32000`，CJK 字元按 1.5 token/字、其餘按字元數/4 估算）：

- **預設檔位（`detail`）**：`events` 預設 `overview`（預算有餘量可加深至 `full`）；`entities`、`preferences`、`experiences`、`resources`、`skills` 預設 `abstract`；可通過 `detail` 在全域或按類別指定最高檔位（`"abstract"`、`"overview"`、`"full"`）。
- **逐級退檔而非硬截斷**：單條條目上限為 `max_tokens ÷ 候選數 × 2`。超出時按 **`full → overview → abstract → 裸 uri`** 逐級降檔，保留完整語義與 URI 引用，絕不把一段 Markdown 從中間攔腰截斷。

## 跨輪去重、Peer 權重與摘要重寫

- **跨輪去重冷卻（`dedup_turns`）**：設定 `0`–`100`（配合 `session_id`），已注入過的 URI 會記錄在 `{session_uri}/.recall_log.json`，在後續 N 次會話召回中自動跳過；也可通過 `exclude_uris`（最多 200 條，目錄 URI 自動排除整棵子樹）做無狀態排除。
- **Peer 作用域權重**：`peer_scope="actor"` 僅保留當前 Peer，`"all"` 包含全部 Peer 並通過 `other_peer_penalty` 對其他 Peer 命中施加分數折損。
- **服務端摘要重寫（`rewrite`）**：設為 `true` 或 `"auto"`（`"auto"` 需配置 `query_planner`）時，由服務端將候選條目綜合壓縮為最多 `rewrite_max_bullets`（預設 `6`）條精煉 `digest`。若模型判定本輪候選與問題無關（`stats.rewrite == "no_relevant"`），`digest` 與 `rendered` 均返回空串且**不寫入**去重日誌。

## 調優 Agent 外掛自動召回延遲

在已接入 OpenViking 外掛的編碼工具與框架（見[Agent 生態](../agents/overview.md)）中，Hook 自動召回底層呼叫 `search --mode context`，最多可能增加兩次額外模型呼叫：**查詢擴充套件（`recallQueryExpansion`）**與**召回壓縮（`recallCompress`）**。

若優先追求極速響應，可關閉兩項模型呼叫（檢索、Token 預算與跨輪去重仍保持生效）：

```bash
export OPENVIKING_RECALL_QUERY_EXPANSION=off
export OPENVIKING_RECALL_COMPRESS=off
```

或在 `~/.openviking/ovcli.conf` 中持久化配置（`plugin.<harness>` 可覆蓋單個客戶端，環境變數優先順序更高）：

```json
{
  "plugin": {
    "recallQueryExpansion": "off",
    "recallCompress": "off"
  }
}
```

### 壓縮模式選擇

| `recallCompress` 取值 | 行為 |
| --- | --- |
| `off`（預設） | 不做摘要重寫，直接注入 `rendered` 上下文 |
| `server` | 請求 OpenViking 服務端執行 `rewrite` 摘要壓縮 |
| `client` | 僅使用本地壓縮器（Claude Code 的 `claude -p`、Codex 的 `codex exec`） |
| `auto` | 有本地壓縮器時優先本地，否則回退服務端壓縮 |

- 以上設定僅控制 **Hook 自動召回**（修改後重啟對應 Agent 生效，無需改動服務端 `ov.conf`）；模型主動呼叫 MCP `search` 工具時遵循該次呼叫引數。舊環境變數 `OPENVIKING_RECALL_REWRITE` 仍作為 `OPENVIKING_RECALL_COMPRESS` 的別名生效。

### 超時預算配置

查詢擴充套件、檢索與摘要重寫按順序執行：
- **服務端預設超時**：查詢擴充套件 `5` 秒（`retrieval.recall_intent_timeout_s`），摘要重寫 `30` 秒（`retrieval.recall_rewrite_timeout_s`）。
- **客戶端總超時**：通過 `OPENVIKING_RECALL_CONTEXT_TIMEOUT_MS` 或 `plugin.recallContextTimeoutMs` 設定。未顯式設定時，帶會話且開啟查詢擴充套件時預設不低於 `15` 秒，請求服務端摘要時不低於 `45` 秒。自定義上限應**大於服務端可能耗時之和，同時低於宿主 Agent 的 Hook 超時**（客戶端提前超時會丟棄整份響應）。

## 相關文件

- [語義檢索與多維過濾](retrieval.md) — `find`、`search(list)`、路徑字首、Tag 過濾與時間衰減
- [關鍵詞、正則與路徑搜尋](keyword-and-pattern-search.md) — BM25 關鍵詞、`grep` 與 `glob`
- [檢索 API（Context 模式）](../reference/api/retrieval.md#search-context-mode) — 完整引數、響應 `stats` 與錯誤碼
- [外掛架構與開發規範](../agents/plugin-development.md) — 各編碼工具與框架外掛的召回與壓縮能力對照
- [客戶端配置](../reference/config/client.md) — `ovcli.conf` 外掛引數完整說明
