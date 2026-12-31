---
description: 通過 OpenViking 上下文 API，讓任意使用 API Key 的模型客戶端擁有 OpenViking 記憶、內建記憶工具、對話儲存與金鑰封存能力。
---

# OpenViking 上下文 API

OpenViking 上下文 API 是一個模型 API 代理：把客戶端的 Base URL 指向閘道器、API Key 換成閘道器金鑰，無需裝外掛或改程式碼，即可自動獲得 **記憶召回**、**內建 OpenViking 工具**、**對話沉澱** 與 **長對話壓縮**。

> 原名 OpenViking 閘道器。只是改名：閘道器金鑰、`openviking-gateway` 命令和 `gateway` 配置都不變。地址字首已由 `/gateway` 改為 `/context`；`/gateway` 將在不久後刪除，請改用 `/context`。

> 與負責聊天平臺接入的 `vikingbot gateway` 是兩個獨立元件。演示見 [openviking.ai/gateway](https://openviking.ai/gateway)。

## 適合誰 {#who-it-is-for}

- **適用**：任意可改 Base URL 與 API Key 的客戶端（聊天應用、SDK、低程式碼、Claude Code / Codex 等），以及需在 Studio 集中管上游和策略的團隊。
- **不適用**：直連訂閱登入的客戶端（Codex 可經 [CLIProxyAPI](connect-clients.md#codex-cli) 代理 ChatGPT 訂閱），以及由廠商雲端發起模型呼叫的客戶端（如 Cursor、TRAE）。
- **協議**：原生透傳 **Anthropic Messages**、**OpenAI Chat Completions**、**OpenAI Responses**（需每輪帶完整歷史），不做協議轉換。

## 關鍵術語 {#key-terms}

同一 OpenViking 帳號內，**上游**與**上下文配置**由帳號共享，**閘道器金鑰**與**請求日誌**歸屬各自使用者。

| 術語 | 作用 |
| --- | --- |
| **上游** | 模型服務地址與憑據，單上游固定一種協議（[配置上游](studio-management.md#upstreams)）。 |
| **上下文配置** | 命名的召回、儲存、壓縮、工具與封存策略（[上下文配置](studio-management.md#context-profiles)）。 |
| **閘道器金鑰（`ovgw_…`）** | 繫結 1 位 OpenViking 使用者 + 1 份配置 + 一組上游（[閘道器金鑰](studio-management.md#gateway-keys)）。 |
| **閘道器管理金鑰（`ovgm_…`）** | 部署級金鑰，修改上游與配置時必須提供（[管理金鑰](operations.md#gateway-management-key)）。 |
| **OpenViking 工具** | 閘道器在回覆中代執行的 `openviking_*` 工具（[內建工具](connect-clients.md#openviking-tools)）。 |

## 架構與單輪處理流程 {#how-it-works}

![OpenViking 上下文 API 的嵌入與獨立兩種架構](/gateway/architecture.zh.svg)

- **執行形態**：**嵌入** `openviking-server`（預設 `127.0.0.1:1933/context`）或通過 `openviking-gateway` **獨立**執行（預設 `127.0.0.1:1935/context`），所有介面均在 `/context` 下。
- **儲存與容錯**：記憶正本在 OpenViking；閘道器配置與回放狀態預設存本地 SQLite（多副本用 Redis）。OpenViking 不可達時模型呼叫照常轉發（無記憶），恢復後自動補寫漏存輪次。

![一輪對話經由 OpenViking 上下文 API 的處理流程：識別、原樣回填、召回、轉發、儲存](/gateway/one-turn.zh.svg)

每輪請求固定經過 **識別對話 → 原樣回填歷史注入 → 新訊息召回 → 轉發上游 → 輪末儲存會話** 五步。

### 召回與會話初始上下文 {#recall-and-opening-context}

- **單輪召回**：僅對新使用者訊息檢索 OpenViking，在訊息末尾附加 `<openviking-context source="gateway-recall">`（預設不對客戶端顯示；單訊息預算 1,600 Token、單視窗預算 30,000 Token，同窗口不重複注入）。
- **會話初始上下文**：新對話開頭載入一次 `<openviking-context source="gateway-session-start">`，含 `soul.md`（全文、不佔預算）、`profile.md`、記憶/技能目錄（開頭預算 4,000 Token）與閘道器歸屬說明。

### 原樣回填與提示詞快取 {#replay}

閘道器記錄每輪注入的記憶與工具原文，後續請求逐位元組回填到原位置——既保住**服務商提示詞快取字首**（不改寫系統提示詞），也維持 **Claude 思考簽名**有效。可在 Studio **概覽**監控**首次呼叫快取命中率**。

### 儲存與提交對話 {#saving-conversations}

- **儲存**：最終回覆完成即寫入 `gateway-…` 會話（剝離網關注入塊與噪聲；子 Agent/輔助/計數請求不儲存）。失敗輪次在下一輪自動補齊；僅[重新同步對話](studio-management.md#saving-status)開啟新會話。
- **提交**：預設由閘道器按 **100,000 Token**（保留最近 10 條）或 **空閒 1,800 秒**自動提交提取記憶；也可開啟 `openviking_auto_commit: true` 交由服務端提交（詳見[儲存對話與提交模式](studio-management.md#save-conversations)）。

### 使用須知 {#behaviors-to-expect}

- **召回超時**：預設 2 秒，超時直接無記憶轉發。
- **配置隔離**：修改上下文配置僅對新對話生效（封存開關除外），避免破壞進行中對話的提示詞快取。
- **每人一把金鑰**：共用金鑰即共享記憶；[Peer 請求頭](connect-clients.md#peer)僅區分對話物件，不構成許可權隔離。
- **體積與透傳**：請求體上限 `max_body_bytes`（預設 256 MiB，超限 413）；非模型路徑（如 embeddings）直通轉發。

## 閘道器還是 Agent 外掛 {#gateway-or-plugin}

| 維度 | OpenViking 上下文 API | 原生 [Agent 外掛](../overview.md) |
| --- | --- | --- |
| 客戶端 | 任意可配 Base URL/Key 的客戶端（不含 Cursor/TRAE） | 程式設計工具與框架（含 Cursor/TRAE、訂閱登入） |
| 工具執行 | 閘道器代執行 `openviking_*`，無需逐次確認 | Agent 內執行，走宿主許可權審批 |
| 專案隔離 | 按使用者/金鑰隔離 | 自動按本地倉庫或會話身份標記 |
| 運維 | Studio 集中管理上游與策略，鏈路多一跳 | 按機器安裝，不攔截模型主鏈路 |

### 兩者同時使用時 {#when-both-are-in-use}

請求出現外掛上下文塊（如 `<openviking-context>`）或 `X-OpenViking-Plugin` 頭時，閘道器對該對話自動退讓為純透傳（僅接入 OpenViking MCP 時不退讓，只隱藏重複閘道器工具）。傳送 `X-OpenViking-Plugin` 可避免首輪召回為空時的雙邊重複採集。

## 快速上手 {#quickstart}

前提：已按[快速開始](../../getting-started/quickstart.md)配好 OpenViking 服務（獨立部署見[獨立部署](operations.md#standalone-deployment)）。

### 本地服務（dev 模式） {#local-server}

1. 執行 `openviking-server init` 開啟同埠閘道器（或在 `ov.conf` 加入 `{"gateway": {"enabled": true}}`）並重啟。
2. 開啟 `http://127.0.0.1:1933/studio/` → **上下文 API**（自動匯入 VLM 為上游並建 `default` 配置）。
3. 在**概覽**點**一鍵生成金鑰**，複製 `ovgw_…` 金鑰（僅展示一次）。

### 遠端服務（API Key 模式） {#remote-server}

1. `openviking-server init` 選遠端繫結並開啟閘道器，複製生成的 `ovgm_…` 管理金鑰，重啟服務。
2. 用 OpenViking API Key 登入 `https://ov.example.com/studio/` → **上下文 API**。
3. 點**輸入閘道器管理金鑰**並貼上 → 在**上游**新增並測試模型端點 → **上下文配置**點推薦建立 → **金鑰**簽發 `ovgw_…` 金鑰。

### 傳送測試請求並驗證記憶 {#verify-memory}

> 提示：測試提取時可新建**空閒提交時間**為 `30` 秒的配置（預設 1,800 秒）。

```bash
export GATEWAY_URL=http://127.0.0.1:1933/context
export GATEWAY_KEY='ovgw_...'

curl -s "$GATEWAY_URL/v1/chat/completions" \
  -H "Authorization: Bearer $GATEWAY_KEY" -H "Content-Type: application/json" \
  -H "X-OpenViking-Session: quickstart-1" \
  -d '{"model": "<model>", "messages": [{"role": "user", "content": "記住：我喜歡簡短的回答。"}]}'
```

在 Studio 依次確認：**請求日誌**有 `200` 且儲存正常 → **會話**頁出現 `gateway-…` → 空閒提交完成後換新 `X-OpenViking-Session` 提問“回答應該多長？”，**記憶**列出現 `+N`。

## 安全與資料 {#security-and-data}

每把閘道器金鑰嚴格以繫結使用者身份呼叫 OpenViking；`tenancy: key` 下不同金鑰按獨立分割槽隔離。

### 閘道器儲存什麼 {#what-the-gateway-stores}

| 儲存（SQLite 或 Redis） | 儲存內容 | 安全要求 |
| --- | --- | --- |
| `management` | 上游、配置、金鑰雜湊、請求日誌、Responses 路由 | 含上游與 OpenViking Key，須啟用[加密](operations.md#encryption) |
| `kernel` | 回放記憶原文、工具輪次、壓縮摘要、儲存游標與空閒提交定時 | 含記憶原文，須啟用加密（Redis 另開 TLS + ACL） |

### 請求日誌、服務商可見範圍與訪問控制 {#access-and-logs}

- **僅存後設資料**：日誌只記耗時、Token、狀態與計數，**絕不**記錄訊息正文、記憶原文或金鑰（`stdout` 輸出為明文 JSON）。
- **剝離內部頭**：轉發上游前剝離 `X-OpenViking-*`、客戶端憑據與 Cookie；`/context/uploads` 和 `/context/downloads` 含一次性令牌，反代日誌須過濾查詢串。
- **邊界**：管理金鑰僅能改上游和配置；帳號管理員可替成員簽發金鑰；僅可信前置服務才開 `trusted_host_headers: true` 或 [`host_routing: true`](operations.md#host-routing)；用 [`upstream_egress: public`](operations.md#upstream-egress) 將上游限制為公網 HTTPS 地址。

### 保留期限、刪除與備份 {#retention-and-backups}

- **預設保留**：對話狀態與 OpenViking 金鑰記錄 `session_ttl_seconds`（1 天，活躍自動續期）；請求日誌 30 天（`log_retention_days`）；Responses 路由 30 天（`response_ttl_seconds`）。
- **清理**：吊銷金鑰不刪資料；刪除閘道器資料用 Studio **金鑰 → 刪除使用者閘道器資料** 或 `DELETE /context/admin/users/{user_id}/data`（不影響 OpenViking 記憶）。
- **備份**：`storage_path`（或 Redis AOF）須與 **加密根金鑰** 一併備份；丟 `kernel` 僅一次快取未命中，丟根金鑰兩庫均不可讀。

## 金鑰封存 {#seal-secrets}

開啟上下文配置中的**封存金鑰**（預設關，需 **OpenViking 0.5.7+**），請求發往模型前將敏感憑據替換為 <code v-pre>{{ov_privacy:...}}</code> 引用，客戶端工具呼叫返回前再還原真值。

![新輸入的 Token 在發給模型前被封存為引用，在客戶端工具呼叫時還原真值](/gateway/seal-journey.zh.svg)

### 開啟方式與封存範圍 {#what-gets-sealed}

在 **上下文配置** 開啟 `seal_secrets`（按需開 `enroll_tool_secrets` 登記工具輸出中的金鑰）；即時生效，客戶端不可覆蓋（返回 400）。

| 位置 | 替換已登記金鑰 | 自動登記新 Token |
| --- | --- | --- |
| 使用者訊息 | 全部輪次 | 僅最新一條使用者訊息 |
| 工具結果與附件 | 是 | 僅 `enroll_tool_secrets` 開啟時 |
| 助手/系統/工具定義/網關注入塊 | 發往上游前統一掃描替換 | 否 |
| 非 JSON、短於 6 字元、`never_mask`、帶簽名推理 | 原樣保留 | 否 |

### 新 Token、工具呼叫與流式輸出 {#new-tokens-and-tools}

- **自動登記**：新 Token 存入 Privacy `auto` 分類（單次上限 1,024 個），可用 `ov privacy upsert credential` 轉為長期憑據或 `delete` + `never_mask` 撤銷誤報（見[隱私脫敏與憑據管理](../../features/privacy.md)）。
- **啟封與流式**：僅客戶端工具引數還原真值（助手正文、`openviking_*` 工具與 `ov privacy` 命令保持引用）；工具引數收齊後下發，普通正文正常流式輸出。
- **日誌與快取**：僅記錄封存/啟封計數與耗時；記憶體快取上限 64 MiB/程序，單次超時 10 秒。

### 異常攔截（Fail-Closed）與覆蓋邊界 {#sealing-errors}

金鑰封存遵循 **異常攔截（Fail-Closed）**，無法封存即拒絕轉發：
- `503 secret_seal_failed`：OpenViking < 0.5.7、不可達/超時（>10 秒）或超 1,024 新值。
- `400 secret_seal_invalid_request`：非法/壓縮 JSON、舊 `functions` 或 `background: true`。
- `502 secret_unseal_failed`：工具引數引用解析失敗。

> 邊界：防日常意外外洩，不防惡意模型或不可信本機；無固定格式密碼須先手動登記。

## 下一步 {#next-steps}

- [接入客戶端與內建工具](connect-clients.md) · [在 Studio 中管理閘道器](studio-management.md) · [部署運維與排障](operations.md)
- [閘道器配置參考](../../reference/config/gateway.md) · [閘道器管理 API](../../reference/api/gateway.md)
