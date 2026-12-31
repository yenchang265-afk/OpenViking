---
description: 在 Studio 中管理 OpenViking 上下文 API：許可權解鎖、上游與路由故障轉移、上下文配置、閘道器金鑰、概覽指標與請求日誌。
---

# 在 Studio 中管理 OpenViking 上下文 API

用 OpenViking API Key 登入 Studio（本地 dev 免金鑰）→ 側邊欄 **上下文 API**（獨立閘道器訪問自身 `/studio/`）。同一帳號內，**上游**與**上下文配置**共享，**金鑰**與**請求日誌**歸屬各自使用者（管理員/`root` 可看整帳號）。

> 設為 `management_api: false` 後將關閉 Studio 管理能力。

## Studio 標籤頁、許可權與生效時機 {#studio-overview}

| 標籤頁 | 作用 | 可見範圍 |
| --- | --- | --- |
| **概覽** | 請求量、首次快取命中率、估算費用、OpenViking 狀態與降級統計 | 本人（管理員/`root`：整帳號） |
| **上游** | 新增、排序、測試與匯入模型端點 | 帳號共享 |
| **上下文配置** | 召回、儲存、壓縮、OpenViking 工具、覆蓋與封存策略 | 帳號共享 |
| **金鑰** | 簽發/吊銷閘道器金鑰，清理單使用者閘道器資料 | 本人（管理員/`root`：整帳號） |
| **請求日誌** | 最近 1,000 條請求明細、錯誤與重新同步 | 本人（管理員/`root`：整帳號） |
| **接入** | 閘道器地址與各客戶端複製即用配置 | 通用 |

### 編輯許可權與管理金鑰解鎖 {#who-can-change-what}

- **上游與上下文配置**：帳號內使用者均可檢視；修改須先點**輸入閘道器管理金鑰**並貼上 `ovgm_…` 金鑰（管理員與 `root` 也不例外，僅在當前瀏覽器標籤頁有效）。部署未設管理金鑰時保持只讀，須由運維人員[設定](operations.md#gateway-management-key)。本地 dev 模式無需金鑰。
- **閘道器金鑰**：普通使用者給自己簽發，管理員可給本帳號成員簽發，與管理金鑰無關。

### 快速開始清單與快速模式 {#get-started-checklist}

首個請求前，**概覽**頁提供四步向導與一鍵**快速模式**（複用可用上游或匯入 VLM 配置 → 建預設配置 → 簽發金鑰）。

### 修改何時生效 {#when-changes-take-effect}

| 修改項 | 生效時機 |
| --- | --- |
| 上游引數（金鑰、模型、視窗、啟用、允許工具）與**封存金鑰**開關 | 立即生效（含進行中對話） |
| 上游排序、其他上下文配置項 | 僅新對話生效（保護提示詞快取） |
| 閘道器金鑰 | 不可修改——重籤新金鑰並吊銷舊金鑰 |

## 上游 {#upstreams}

單上游固定一種協議（Anthropic Messages / Chat Completions / Responses），客戶端用到幾種協議就建幾個上游。

### 新增與配置上游 {#add-an-upstream}

先選**服務商**，有多個套餐時再選**套餐**，然後選**協議**。Studio 會填好 Base URL 和名稱；模型列表不在該地址下的服務商，還會填好模型列表地址。最後從表單裡的連結獲取 API Key 並貼上。代理、自建模型或未列出的服務商請選**自定義**，自行填寫地址。要把新的服務商加進列表，見[服務商目錄說明](https://github.com/volcengine/OpenViking/blob/main/docs/images/providers/README.md)。

服務商還會決定服務商型別（在**進階設定**裡，選自定義時可自行選擇），不同型別的特殊處理如下：

| 服務商型別 | 特殊行為 |
| --- | --- |
| **通用 / Anthropic / OpenAI** | 無 |
| **DeepSeek** | 預設開**補全推理內容回傳** |
| **火山方舟 / BytePlus 方舟** | 預設開**補全推理內容回傳**；按對話發固定 `prompt_cache_key` |

關鍵規則：
- **路徑拼接**：Chat 拼 `/chat/completions`、Responses 拼 `/responses`（不自動補 `/v1`）、Anthropic 拼 `/v1/messages`（拒絕以 `/v1` 結尾）。已是完整地址（如舊 Azure 部署 URL）則關閉**拼接協議介面路徑**。
- **憑據與安全**：API Key 與額外請求頭只寫不讀；**改 Base URL 或填寫新的模型列表地址會清空已存金鑰與請求頭**；切換服務商或改 Base URL 還會重置模型列表地址。金鑰預設以 Bearer 傳送，Anthropic Messages 同時發 `x-api-key`，可用**金鑰傳送方式**修改。需放進 URL 的金鑰寫 `{api_key}` 佔位符，切勿明文寫入 URL。
- **Coding Plan / 訂閱金鑰**：選 Coding Plan 類套餐時自動標識（其他訂閱金鑰須自行勾選），仍須手動勾選**允許通過閘道器使用這個套餐**（否則返 `403 coding_plan_disabled`）；始終拒絕 Claude 訂閱令牌（`sk-ant-oat…`）。

### 模型、別名與費用估算 {#models-and-prices}

- **模型 / 別名 / 視窗**：模型留空匹配任意模型（可點**拉取模型**）；別名把客戶端模型名對映到上游 ID；視窗按對映後模型名填寫（見[上下文視窗](connect-clients.md#context-window)）。
- **價格（可選，每百萬 Token）**：填輸入/輸出價與可選快取價（訂閱中轉留空）；讀取時動態統計 `api_key` 主呼叫、工具續寫與壓縮摘要費用。

### 路由、故障轉移與 X-OpenViking-Upstream-URL {#routing}

- **排序**：按列表從上到下（API `priority` 越大越優先）匹配首個已啟用、已繫結、協議與模型一致的上游（空模型列表會承接其下方同協議全部模型）。
- **未列出的模型（`accept_unlisted`，僅 API）**：沒有其他已繫結上游列出或接受所請求的模型時，該上游也可承接；故障轉移只在這類上游之間進行，並額外包含 `404`。
- **故障轉移（`failover`，預設關）**：僅在**發往客戶端任何位元組之前**，遇連線失敗/斷連、`402`/`429`/`5xx` 或欠費類 `403` 時切往下一個存有金鑰的上游（**絕不**在超時、其他 `4xx`、流式已開始或工具續寫時轉移；下輪仍優先原上游）。
- **按請求指定**：傳 `X-OpenViking-Upstream-URL` 精確匹配已繫結上游 Base URL（未繫結返 `403 upstream_url_not_allowed`）。停用或缺失金鑰的上游會報錯攔截，請修復或關閉。

### 測試、從 OpenViking 匯入與自定義上游 {#import-and-custom-upstreams}

- **測試與刪除**：**測試**依次驗連通與小額生成；被金鑰繫結的上游不可刪除。
- **從 OpenViking 匯入**（僅嵌入）：同步 `ov.conf` 的 VLM 憑據，重複匯入保留已有名稱、順序、模型與故障轉移設定。
- **預設與自定義上游**：無已存上游時可用配置 `default_upstreams`（金鑰寫 `"$VAR"`）；LiteLLM、new-api、CLIProxyAPI 新增為*自定義*上游。

## 上下文配置 {#context-profiles}

直接用 OpenViking API Key 時沿用帳號 `default` 配置；被金鑰引用的配置不可刪除。**工具**與**長對話壓縮**詳見[接入客戶端與內建工具](connect-clients.md#openviking-tools)。

### 召回記憶與召回摘要 {#recall-memory}

| 設定 | 預設值 | 說明 |
| --- | --- | --- |
| **使用者畫像 / `soul.md`** | 均開啟 | 新對話注入（`soul.md` 不佔預算；**開頭預算** 4,000 Token） |
| **顯示召回摘要** | 關閉 | 回覆開頭顯示模型不可見的召回摘要行 |
| **單條 / 單視窗預算** | `1,600` / `30,000` Token | 視窗預算設為 `0` 即關閉召回；壓縮後重置 |
| **相關度閾值 / 超時** | `0.35` / `2 秒` | 最低得分與單次檢索等待上限 |
| **進階設定** | `8,000` 字元 / `all` Peer / 分類不限 | 檢索截斷、Peer 範圍（`all` 或 `actor`）與六類條數上限 |

### 儲存對話與提交模式 {#save-conversations}

| 設定 | 預設值 | 說明 |
| --- | --- | --- |
| **空閒提交時間** | `1,800` 秒 | 輪末靜默滿時長後提交全部剩餘訊息 |
| **提交閾值 / 保留最近訊息** | `100,000` Token / `10` 條 | 達閾值時立即提交，保留最近 N 條活躍訊息 |

- **閘道器託管提交（預設）**：相容所有 Server，到期時間持久在閘道器儲存中每分鐘掃描（重啟不丟）。
- **OpenViking 自動提交（`openviking_auto_commit: true`）**：委託服務端按 `auto_commit_policy` 提交（空閒提交需服務端開啟 `memory.session_auto_commit.enabled: true`，最低 300 秒）。
- **記憶型別**：預設繼承使用者策略（閘道器提交傳 `enable_working_memory=false`）；需限定型別可用 API / 請求頭傳 `capture_memory_types`。

### 客戶端覆蓋設定與金鑰封存 {#client-overrides}

- **`client_overrides`（預設開）**：首請求可用 `X-OpenViking-Context` 覆蓋配置（禁止改封存開關，工具與超時/預算上限只可收窄；關掉後傳該頭返 `403`）。
- **`seal_secrets` / `enroll_tool_secrets`**：預設關，即時生效，Fail-Closed（見[金鑰封存](overview.md#seal-secrets)）。

## 閘道器金鑰 {#gateway-keys}

### 簽發、限制與吊銷金鑰 {#issue-a-key}

1. **金鑰 → 簽發金鑰**：填名稱、歸屬使用者、上下文配置、至少一個上游與可選**允許的模型**（限定模型後須未壓縮 JSON 且寫明模型）。
2. 立即複製 `ovgw_…`（僅展示一次，閘道器只存雜湊）。
3. **運維要點**：金鑰不可編輯（重籤後可無縫續接原對話）；服務端開金鑰雜湊時須手動貼上使用者 Key；原 OpenViking 金鑰輪換或刪使用者後約 30 秒內自動失效關聯閘道器金鑰。

### 直接使用 OpenViking API Key {#openviking-keys}

開啟 `openviking_keys: true` 後客戶端可直接傳使用者/管理員 OpenViking Key（不接受 `root`），使用 `default` 配置與全部已啟用上游；配合 `tenancy: key`（需關管理面並配預設上游/配置）可按單金鑰完全隔離分割槽。

### 刪除使用者的閘道器資料 {#delete-user-data}

管理員或 `root` 在 **金鑰 → … → 刪除該使用者的閘道器資料…** 可一鍵吊銷其金鑰並清理閘道器對話狀態與日誌（不影響 OpenViking 記憶）。

## 概覽與請求日誌 {#overview-and-requests}

讀取儲存中的後設資料日誌（預設留 30 天；設 `request_log_sink: "stdout"` 後新日誌不再進 Studio）。

### 概覽卡片、估算費用與快取告警 {#overview-tab}

彙總最近 `request_log_limit` 條（預設 10,000）：請求數與召回耗時、**首次呼叫快取命中率**（核心健康指標）、OpenViking 狀態與儲存失敗對話數、估算費用，以及**長對話快取告警**（連續 3 次 ≥ 32k Token 且 5 分鐘內 0 命中）。

### 請求日誌、篩選與請求型別 {#requests-tab}

展示最近 1,000 條（每 30 秒重新整理），支援按狀態/**異常**/**請求型別**篩選及按模型/對話/上游搜尋。**記憶**列符號：`+3`（新召回）、`↺ 4`（回放歷史）或失敗。

| 請求型別 | 召回與回放 | 儲存 |
| --- | --- | --- |
| **新訊息** | 檢索 + 回放 | 輪末儲存 |
| **工具步驟** | 僅回放 | 整輪結束儲存 |
| **輔助 / 子 Agent / Token 計數** | 僅回放 | 否（輪中壓縮前歷史除外） |
| **直接轉發** | 無 | 否 |

### 儲存狀態與重新同步對話 {#saving-status}

**儲存**列為**正常**、`已關閉` 或**儲存失敗**（懸停看原因碼，下輪自動補齊）。若需把整段對話重新寫入全新的 OpenViking 會話，展開日誌行點 **重新同步對話…**（舊會話保留）。

## 下一步 {#next-steps}

- [部署運維與排障](operations.md) · [接入客戶端與內建工具](connect-clients.md) · [閘道器配置參考](../../reference/config/gateway.md)
