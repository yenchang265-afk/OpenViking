---
description: 將 Claude Code、Codex、聊天應用與 SDK 接入 OpenViking 上下文 API，配置內建 OpenViking 工具與長對話壓縮。
---

# 接入客戶端與內建工具

接入任意客戶端只需三項：**閘道器地址**（`<server>/context`）、**閘道器金鑰**（`ovgw_…`，開啟 `openviking_keys: true` 時也可用 OpenViking API Key）以及繫結匹配協議的**已啟用上游**。

通用前提：不接受直連訂閱令牌（Codex 可經 CLIProxyAPI 代理）；OpenAI **Responses** 每輪鬚髮完整歷史並設 `store: false`。

## 客戶端設定一覽 {#client-settings}

可在 Studio **接入**頁直接複製對應配置。Anthropic 客戶端不加 `/v1`，OpenAI 相容加 `/v1`，方舟加 `/api/v3` 或 `/api/compatible`。

| 客戶端 | 協議 | Base URL | 對話識別 |
| --- | --- | --- | --- |
| [Claude Code](#claude-code) | Anthropic Messages | `https://ov.example.com/context` | Claude Code 會話頭 |
| [Codex CLI](#codex-cli) | Responses | `https://ov.example.com/context/v1` | Codex 會話頭 |
| [聊天客戶端 / SDK](#chat-clients-and-sdks) | 對應協議 | `…/context/v1`（Anthropic 不加 `/v1`） | 建議傳 `X-OpenViking-Session` |
| [Open WebUI](#open-webui) | Chat Completions | `https://ov.example.com/context/v1` | `X-OpenViking-Session` |
| [OpenCode / pi / DSH](#opencode-pi-dsh) | 三種均可 | `…/context/v1`（Anthropic 用 `…/context`） | 會話頭或歷史匹配 |
| [OpenClaw / Hermes](#openclaw-and-hermes) | Chat / Anthropic | `…/context/v1`（Anthropic 用 `…/context`） | 歷史匹配 / `session_affinity_header` |
| [方舟 / ModelArk SDK](#ark-sdks) | 三種均可 | `…/context/api/v3` 或 `…/context/api/compatible` | 客戶端請求頭 |

## 常用請求頭 {#common-headers}

所有 `X-OpenViking-*` 請求頭在轉發給服務商前自動剝離。

### 客戶端自帶服務商 API Key {#bring-your-own-provider-key}

上游設為**每個客戶端自帶 API Key**（`auth_mode: passthrough`）時，API Key 仍填閘道器金鑰，並按請求傳 `X-OpenViking-Upstream-Key: <provider-key>`（缺失返回 `401 upstream_key_missing`）。

### 覆蓋上下文配置 {#override-profile-settings}

新對話首請求可通過 `X-OpenViking-Context: {"recall":false,"disabled_tools":["rm","mv"]}` 覆蓋允許修改的配置項（工具許可權與上限只可收窄，不可改封存開關，見[客戶端覆蓋設定](studio-management.md#client-overrides)）。

### 按 Peer 區分記憶 {#peer}

單金鑰服務多個對話物件時傳 `X-OpenViking-Actor-Peer: <peer-id>`（單段合法標識，非法返回 `400 peer_invalid`；預設用金鑰 `default_peer_id`）。召回疊加該 Peer 記憶、使用者訊息打 `peer_id`；設 `recall_peer_scope: "actor"` 可排除其他 Peer。**注意**：Peer 僅收窄召回，不是訪問隔離；嚴格隔離須[每人簽發一把金鑰](studio-management.md#issue-a-key)。

### 各客戶端新增自定義請求頭 {#add-a-header}

| 客戶端 | 寫法 |
| --- | --- |
| Claude Code | `export ANTHROPIC_CUSTOM_HEADERS=$'X-OpenViking-Upstream-Key: <key>\nX-OpenViking-Context: {"recall":false}'` |
| Codex CLI | `[model_providers.openviking]` 下配 `http_headers` 或 `env_http_headers` |
| OpenAI / Anthropic SDK | `default_headers` 或單次 `extra_headers` |
| Open WebUI | 連線設定裡的自定義請求頭 JSON |

### 在回覆中返回診斷資訊 {#response-diagnostics}

回覆可以附帶一份診斷資訊，說明閘道器為該請求做了什麼：上下文、耗時、服務商呼叫與內建工具呼叫。部署側設 [`response_diagnostics: true`](../../reference/config/gateway.md#gateway-fields)（預設關閉），請求帶 `X-OpenViking-Diagnostics: 1` 即可；其他取值會被忽略。

```bash
curl https://ov.example.com/context/v1/chat/completions \
  -H "Authorization: Bearer $OPENVIKING_GATEWAY_KEY" -H "Content-Type: application/json" \
  -H "X-OpenViking-Diagnostics: 1" \
  -d '{"model": "example-model", "messages": [{"role": "user", "content": "哪天釋出？"}]}'
```

回覆會多出一個鍵 `openviking_diagnostics`，值形如：

```json
{
  "request_id": "7c1e4a90b2d8435f9a06e3d15b7f2c84",
  "context": {"applied": true, "recall_count": 4, "recall_reason": "recalled"},
  "timings_ms": {"auth": 3.1, "read": 0.4, "route": 1.2, "prepare": {"total": 212.5, "recall": 180.3}, "upstream_ttfb": 1826.4},
  "upstream_calls": [
    {"kind": "model", "upstream_id": "example-upstream", "model": "example-model", "status": 200, "duration_ms": 1830.2, "usage": {"prompt_tokens": 5200, "completion_tokens": 48, "total_tokens": 5248}, "stop_reason": "tool_calls", "response_id": "chatcmpl-example-1"},
    {"kind": "tool_continuation", "upstream_id": "example-upstream", "model": "example-model", "status": 200, "duration_ms": 950.6, "usage": {"prompt_tokens": 6300, "completion_tokens": 120, "total_tokens": 6420}, "stop_reason": "stop", "response_id": "chatcmpl-example-2"}
  ],
  "tools": [{"round": 1, "name": "openviking_search", "outcome": "done", "duration_ms": 142.7, "result_bytes": 5120, "arguments": {"query": "釋出日期"}, "result": "計劃於 5 月 20 日釋出。……", "result_truncated": true}],
  "degradations": []
}
```

| 回覆 | 鍵的位置 |
| --- | --- |
| JSON 回覆或[閘道器錯誤](../../reference/api/gateway.md#model-route-errors) | 頂層。JSON 回覆會重新序列化，數字寫法可能不同 |
| Chat Completions 流 | 最後一個 chunk，它會與 `[DONE]` 一起到達 |
| Messages 流 | `message_stop` 的 data |
| Responses 流 | `response.completed`、`response.incomplete` 或 `response.failed` 的 `response` 物件 |
| 閘道器在 Chat Completions 或 Messages 流中追加的錯誤事件 | 與 `error` 同級 |

沒有值的欄位會省略；`upstream_calls`、`tools`、`degradations` 可能為空列表：

| 欄位 | 內容 |
| --- | --- |
| `request_id` | 與響應頭 `X-OpenViking-Request-Id` 相同 |
| `context.applied`、`.reason` | 對話上下文是否生效（未召回到內容時也為 `true`），以及未生效的原因（見下表）。請求在此之前失敗則沒有 `context` |
| `context.recall_count`、`.recall_reason` | 本次請求新召回的上下文條數（記憶、資源、技能）與結果：`recalled`、`empty`、`disabled`、`budget`、`recall_timeout` 或 `openviking_*` 錯誤 |
| `context.compaction_tokens`、`.compaction_failed` | 本次請求所寫摘要的估算 Token 數，以及壓縮失敗的原因 |
| `timings_ms` | 單位毫秒。`auth`：校驗金鑰；`read`：接收請求體；`route`：選擇上游；`prepare.total`：準備上下文，其中包含 `prepare.recall` 與 `prepare.compaction`；`seal`：全部[金鑰封存](overview.md#seal-secrets)耗時，部分已計入 `prepare.total`；`upstream_ttfb`：實際作答的上游首次響應的耗時 |
| `upstream_calls[]` | 按順序列出服務商呼叫。`kind` 為 `model`、`tool_continuation` 或 `summary`；`usage` 為服務商上報的 Token 數；`error` 為閘道器原因碼。Responses 呼叫以 `provider_status` / `incomplete_reason` 代替 `stop_reason` |
| `tools[]` | 按順序列出[內建工具](#openviking-tools)呼叫。`outcome` 為 `done`、`failed`、`skipped`（未執行）或 `unknown`（未得到結果，寫操作可能已生效）。`result_bytes` 為呼叫返回文本的大小 |
| `tools[].arguments`、`.result` | 模型傳入的引數（通常是物件，不是 JSON 物件時為字串），以及呼叫返回的文本，最多 4096 位元組，截斷時帶 `result_truncated: true`。開啟[金鑰封存](overview.md#seal-secrets)時不返回 `result`，`arguments` 保留引用 |
| `tools[].reason` | 未執行：`tools_closed`、`round_limit`、`token_budget`、`history_budget`。結果未知：`timeout`、`receipt_missing`。失敗：錯誤碼，如 `invalid_arguments`、`tool_error`、`openviking_http_503`。`reused_receipt` 表示沿用此前一次嘗試的結果 |
| `failover[]` | 切換前放棄的上游：`upstream_id`、`status`、`reason`，摘要呼叫另有 `kind: "summary"`。僅在發生故障轉移時出現 |
| `degradations[]` | [降級標記](operations.md#cache-compaction-and-degraded)，同 `X-OpenViking-Degraded` |

| `context.reason` | 含義 |
| --- | --- |
| `responses_store_enabled` / `responses_server_state` | Responses 未設 `store: false`，或使用了 `previous_response_id`、`conversation`、`background` |
| `plugin_present` | 該對話已啟用原生 OpenViking 外掛，且無可回放內容 |
| `auxiliary_request` | 客戶端的輔助請求，且無可回放內容 |
| `subagent_request` | 子 Agent 請求，且無可回放內容 |
| `compressed_body` | 請求帶 `Content-Encoding` |
| `unsafe_json` | 請求體為空或無法安全解析 |
| `probe` | 前置服務的連通性探測 |
| `prepare_timeout` / `memory_store_failure` | 準備上下文超時或失敗，模型呼叫不帶上下文 |

- **絕不包含**：召回上下文的原文與 URI、服務商錯誤訊息、上游地址，以及閘道器與服務商的金鑰。
- **不帶該鍵**：原樣透傳的服務商錯誤體與 `error` 事件；壓縮或非 JSON 的服務商回覆；中途斷開且閘道器未追加錯誤事件的流；沒有 `finish_reason` 的 Chat Completions 流，以及缺少結束事件的 Messages、Responses 流；`count_tokens` 等其他路由。
- **在客戶端讀取**：非流式回覆中它是一個額外欄位，如 Python SDK 的 `reply.openviking_diagnostics`。流式回覆請直接讀結束事件：部分輔助方法重組的最終訊息（如 Anthropic 的 `get_final_message()` / `finalMessage()`）不含它。許多客戶端會完整列印閘道器錯誤體，其中也包括該物件。

## 客戶端配置指南 {#client-setup}

### Claude Code {#claude-code}

```bash
export ANTHROPIC_BASE_URL=https://ov.example.com/context
export ANTHROPIC_AUTH_TOKEN='<gateway-key>'
export CLAUDE_CODE_GATEWAY_HINT_HEADERS=1
```

不加 `/v1`；`CLAUDE_CODE_GATEWAY_HINT_HEADERS=1` 用於跳過子 Agent 與壓縮請求的召回/儲存。若裝有原生 Claude Code 外掛，閘道器會[自動退讓](overview.md#when-both-are-in-use)。

### Codex CLI {#codex-cli}

在 `~/.codex/config.toml`（頂層鍵置於所有 `[section]` 之前）繫結 **Responses** 上游並匯出 `OPENVIKING_GATEWAY_KEY`：

```toml
model_provider = "openviking"
model = "<model>"

[model_providers.openviking]
name = "OpenViking Context API"
base_url = "https://ov.example.com/context/v1"
wire_api = "responses"
env_key = "OPENVIKING_GATEWAY_KEY"
```

Codex 探測 WebSocket 遇 HTTP 426 後自動回退 HTTP。用 ChatGPT 訂閱可將 [CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI) 配為*自定義* **Responses** 上游。

### 聊天客戶端與 SDK {#chat-clients-and-sdks}

```python
from openai import OpenAI

client = OpenAI(base_url="https://ov.example.com/context/v1", api_key="<gateway-key>")
reply = client.chat.completions.create(
    model="<model>",
    messages=[{"role": "user", "content": "釋出日期最後定在哪天？"}],
    extra_headers={"X-OpenViking-Session": "chat-42"},
)
```

- Chat Completions 流式建議帶 `"stream_options": {"include_usage": true}`；Responses 須帶完整歷史且 `store: false`；Anthropic 指向 `…/context`。
- 嵌入應用可發 `X-OpenViking-Session-Prefix: <prefix>`（1–32 位字母/數字/`_`/`-`）定製儲存會話名字首。
- 流式中途上游超時/斷連時，閘道器追加原生錯誤事件（`error` / `response.failed`）並關閉流。

### Open WebUI {#open-webui}

在 **Admin Panel → Settings → Connections** 填 `https://ov.example.com/context/v1` + 閘道器金鑰，加自定義請求頭 `{"X-OpenViking-Session":"{{CHAT_ID}}","X-OpenViking-Task":"{{TASK}}"}`，並設環境變數 `RAG_SYSTEM_CONTEXT=true`（共用連線的使用者共享記憶）。

### OpenCode、pi 與 DSH {#opencode-pi-dsh}

關閉原生外掛後在各自配置中新增 `openviking` 服務商並匯出 `OPENVIKING_GATEWAY_KEY`（完整片段可在 Studio **接入**頁複製）：
- **OpenCode**（`~/.config/opencode/opencode.json`）：`baseURL: "https://ov.example.com/context/v1"`，`apiKey: "{env:OPENVIKING_GATEWAY_KEY}"`，`npm` 按協議選 `@ai-sdk/openai-compatible` / `@ai-sdk/openai` / `@ai-sdk/anthropic`。
- **pi**（`~/.pi/agent/models.json`）：`apiKey: "$OPENVIKING_GATEWAY_KEY"`，`api` 選 `openai-completions` / `openai-responses`（`…/context/v1`）或 `anthropic-messages`（`…/context`）。
- **DSH**（`cordis.patch.yml`）：在 `llm-pi-ai → providers.openviking` 使用與 pi 相同的 `api`/`baseURL` 及 `apiKeyEnv: OPENVIKING_GATEWAY_KEY`。

### OpenClaw 與 Hermes {#openclaw-and-hermes}

關閉原生外掛後配置模型服務商（閘道器自動跳過心跳、定時任務與子 Agent 喚醒）：
- **OpenClaw**：`models.providers.openviking` 配 `baseUrl`、`api`、`apiKey` 並將 `agents.defaults.model.primary` 設為 `openviking/<model>`。
- **Hermes**（`config.yaml`）：配 `api: "https://ov.example.com/context/v1"`、`api_key` 與 `session_affinity_header: X-OpenViking-Session`（切勿在 `extra_headers` 寫死會話 ID）。

### 火山方舟與 BytePlus 方舟 SDK {#ark-sdks}

直接替換地址與金鑰，原生相容 `/api/v3/*` 與 `/api/compatible/v1/messages`：

```python
from volcenginesdkarkruntime import Ark

client = Ark(base_url="https://ov.example.com/context/api/v3", api_key="<gateway-key>")
```

## 驗證接入與對話識別機制 {#conversation-recognition}

連發兩條訊息，在 Studio **請求日誌**核對兩條均為 `200`、同一**對話**且**儲存**為**正常**。對話識別按優先順序取首個存在的請求頭：
`X-OpenViking-Session` → `thread-id` → `x-claude-code-session-id` → `x-opencode-session-id` → `x-deepseek-harness-session-id` → `Ark-Agent-Session-Id` → `x-session-id` → `session-id` → `session_id`（nginx 需 `underscores_in_headers on`），均無則按最近助手回覆反查。

## 內建 OpenViking 工具 {#openviking-tools}

![閘道器在單條回覆內迴圈執行 OpenViking 工具並在下一輪原樣回填](/gateway/tool-loop.zh.svg)

配置與上游均開啟 **OpenViking 工具**（預設開）時，閘道器在回覆內直接代執行 `openviking_*` 工具並在下一輪原樣回填結果；客戶端自有工具原樣交回客戶端。

### 可用工具、提示行與風控 {#choose-tools}

工具自動同步自 OpenViking MCP（加 `openviking_` 字首）：`find`、`search`、`grep`、`glob`、`session_history`、`list`、`tree`、`read`、`remember`、`write`、`edit`、`add_resource`、`add_skill`、`rm`、`mv`、`download`。

> **風控警告**：勾選的工具**不經客戶端確認**直接執行（全選約佔 3,500 Token）。聊天應用建議取消 `rm`/`mv`（舊配置禁 `forget` 時自動同禁 `rm`/`mv`），或在配置上設 `tools_read_only: true`（僅 API）只提供標為只讀的工具；需逐次審批請改用外掛或 MCP。開啟**顯示工具呼叫**時會在回覆中展示單行進度（如 `> OpenViking find: "..." — done`）。

### 客戶端要求與不提供工具的原因 {#client-requirements}

客戶端須每輪迴傳完整歷史（Responses 須 `store: false`）。工具開關在首個可用請求鎖定，跳過原因見日誌 `tool_skip_reason`：

| `tool_skip_reason` | 原因 |
| --- | --- |
| `tools_require_full_history` | Responses 未設 `store: false` 或缺完整歷史 |
| `upstream_tools_disabled` | 上游關閉了**允許 OpenViking 工具** |
| `tools_multiple_choices` / `tools_structured_output` | `n > 1` 或要求結構化輸出 |
| `tools_non_function` / `tools_forced_choice` | 非 function 工具或 `tool_choice` 非 `auto`/`none` |
| `deepseek_reasoning_history_required` | DeepSeek 思考模式缺推理歷史（在上游開啟**補全推理內容回傳**） |
| `tool_name_collision` | 客戶端已有 OpenViking 工具 |
| `tools_unavailable` / `tools_not_selected_at_session_start` | 工具拉取失敗或配置未選任何工具 |

### 匯入檔案與技能 {#import-files-and-skills}

開啟 `add_resource` / `add_skill` 後支援三種匯入：**URL 直接匯入**；**客戶端 shell 上傳**（返回 `<public_url>/context/uploads` 一次性連結，或設 `mcp_file_links: direct`）；**訊息附件內嵌 `base64`/`text`**（不抓附件外鏈，受 `max_body_bytes` 限制）。

### 工具上限與失敗處理 {#tool-limits}

在 **上下文配置 → OpenViking 工具 → 進階設定** 配置：單次呼叫超時（預設 30 秒）、結果大小上限（預設 65,536 位元組）、每請求工具輪數 / Token 預算 / 總時長（預設不限；非流式建議配總時長，超限返 `504 tool_loop_timeout`）。單次工具出錯會回傳模型繼續作答，不自動重做中斷寫入。

## 長對話與壓縮 {#long-conversations}

估算用量達到視窗 **0.9**（**壓縮時機**）時，閘道器自動摘要較早歷史（預設開啟，**摘要長度上限** 8,000 Token，思考模型額外預留 16,000 Token）。

### 設定模型的上下文視窗 {#context-window}

解析順序：（1）上游 **模型 → 上下文視窗**（立即生效）→（2）配置 **預設上下文視窗** →（3）回退 `1,000,000` Token。**視窗小於 1M 的模型務必手動配置**，避免壓縮過晚被服務商拒收。

### 壓縮如何工作與查詢被壓縮內容 {#how-compaction-works}

閘道器向同上遊發一次非流式摘要請求（命中提示詞快取；超時 `summary_timeout_seconds` 預設 600 秒），截斷點前原文不保留（保護 Claude 思考簽名），保留 soul 與使用者畫像。開啟儲存時會立即寫入截斷前歷史，並在摘要末尾附帶 `openviking_session_history`（或 `grep` + `read`）原文回查指引。

### 壓縮失敗與副作用 {#compaction-failures}

- **失敗退避**：摘要失敗時改發完整歷史、標 `compaction_failed` 並退避 **60 秒**（`still_over_threshold` 保留已寫摘要同樣退避；原因碼見[排障](operations.md#cache-compaction-and-degraded)）。
- **副作用**：壓縮後窗口召回預算清零；閘道器提交預設傳 `enable_working_memory=false`；客戶端持續傳送完整歷史超 `max_body_bytes` 返 413。

### 實驗性：Agent 自管上下文視窗 {#agent-managed-context-windows}

開啟後向模型提供 `openviking_new_context(reason, notes, next_steps)`（主動開新視窗，零額外摘要呼叫）與 `openviking_context_remaining()`，並在視窗達 `0.7`（軟提醒）與 `0.85`（硬提醒）時追加 `[context-status]` 狀態行。

## 下一步 {#next-steps}

- [在 Studio 中管理閘道器](studio-management.md) · [部署運維與排障](operations.md) · [閘道器配置參考](../../reference/config/gateway.md)
