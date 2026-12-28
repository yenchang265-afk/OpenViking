---
description: "為 Codex 提供跨會話上下文。外掛通過 hooks 自動召回、捕獲和提交對話，通過 MCP 提供檢索、讀取和記憶管理工具。"
---

# Codex

為 [Codex](https://developers.openai.com/codex) 提供跨會話上下文。外掛通過 hooks 自動召回、捕獲和提交對話，通過 MCP 提供檢索、讀取和記憶管理工具。

原始碼：[examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)（Codex 專屬檔案在 [hosts/codex](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin/hosts/codex)） | [部落格：動機與效果展示](https://blog.openviking.ai/post/openviking-coding-agent/)

## 安裝

安裝指令碼會詢問要安裝的 harness 和 OpenViking 憑據；重複執行是安全的。

連線託管例項時，選擇 **OpenViking 託管服務**，再選擇服務商：

- **Volcengine**：輸入服務 API Key，安裝器會提供服務地址。
- **BytePlus**：輸入 API Key。詳見 [BytePlus 接入指南](../operate/deployment/cloud-providers.md)。

舊版安裝器連線 BytePlus 時使用**自定義 URL**。

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash
# AI agent 如不確定是否執行，可先閱讀指令碼頭部，其中寫明瞭它會做什麼、如何核實。
```

```powershell [Windows PowerShell (Beta)]
irm https://openviking.ai/install.ps1 | iex
# AI agent 如不確定是否執行，可先閱讀指令碼頭部，其中寫明瞭它會做什麼、如何核實。
```

:::

Codex 從隨每個 OpenViking 版本釋出的 git 倉庫安裝，保留遠端更新能力。在沒有 Git 的 Windows 上，它改從下載的安裝包安裝，需重新執行安裝指令碼來更新。TraeCode CLI 2.0 直接接受這個 Codex 格式外掛：安裝指令碼詢問要安裝的 harness 時選擇 **TraeCode CLI 2.0**，然後用 `trae-cli` 啟動。

### 首次啟動：信任 hooks

安裝外掛不會自動信任它的 hooks。首次啟動時 Codex 會顯示 **Hooks need review** 提示。選 **Trust all and continue**，或選 **Review hooks** 先檢視命令；選 *Continue without trusting* 後 hooks 保持關閉，直到你在 `/hooks` 中啟用。同時在 `/plugins` 中確認 `openviking-memory` 已啟用。hook 定義新增或變化後需要再次審閱。參見[官方 hook 信任文件](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks)。

> **升級**：hooks 檔案換了位置，更新外掛後 Codex 會要求再審閱並信任一次 OpenViking hooks。

hooks 關閉時 MCP 工具仍可用；自動召回和捕獲需要 hooks。

<details>
<summary><b>手動安裝</b></summary>

前置條件：Node.js >= 22、Codex >= 0.130.0，並啟用 `plugin_hooks` 功能。

1. **配置連線**——編寫 `~/.openviking/ovcli.conf`（`url`、`api_key`，可選 `account`/`user`）。

2. **從遠端 marketplace 安裝外掛**：

   ```bash
   codex plugin marketplace add volcengine/OpenViking
   codex plugin add openviking-memory@openviking
   ```

   若你的 Codex 版本未預設啟用 plugin hooks，在 `~/.codex/config.toml` 中加上 `[features]` → `plugin_hooks = true`。之後可用 `codex plugin marketplace upgrade openviking` 更新。

</details>

安裝完成後，新開一個 Codex 會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 操作。它會檢查連線，並帶你完成首次使用；參見[一鍵接入](onboarding.md)。

## 驗證

啟動 `codex`；`SessionStart` hook 會載入你的 profile，每次提問都會召回相關上下文。設定 `OPENVIKING_DEBUG=1` 可把事件寫入 `~/.openviking/logs/codex-hooks.log`。TraeCode CLI 2.0 用 `trae-cli` 啟動，並用 `trae-cli plugin list` 確認外掛已啟用。

## Codex 上的不同之處

- **會話結束需要 Codex 0.145 或更新版本。** Codex 0.145 之前沒有 `SessionEnd`；0.145 及以上也只在正常退出（`/quit`、`/exit`、兩次 `Ctrl-C`、EOF、`codex exec` 執行結束）時觸發，`SIGTERM`、關閉終端、`kill -9` 或崩潰時不觸發。沒有它時，外掛不會提交會話的最後一段。請在服務端開啟 `memory.session_auto_commit.enabled`，由空閒提交兜底；火山引擎託管的 OpenViking 服務預設已開啟。見[退出時會發生什麼](plugin-development.md#退出時會發生什麼)。
- **不捕獲子 agent，也沒有工具呼叫 hook。** Codex 上不安裝 `viking://` 防護：Codex 會把 `PreToolUse` 的提示寫在工具呼叫和它的輸出之間，火山方舟 Ark 這類按 chat 訊息校驗歷史的 Responses 服務端會因此返回 HTTP 400。
- **Hook 信任**，見上文。
- **召回摘要**：`recallCompress` 設為 `auto` 時，Codex 在可用時使用本地壓縮器。見[召回摘要](plugin-development.md#召回摘要)。

## OpenViking 來源彙總

外掛會報告每次回答拿到了哪些 OpenViking 來源：自動召回，以及顯式的 OpenViking MCP 或 `ov` CLI 查詢。統計的是提供給模型的來源，不代表模型確實依賴了它們。

| 設定 | 環境變數 | 預設值 | 作用 |
|------|----------|--------|------|
| `usageOutput` | `OPENVIKING_USAGE_OUTPUT` | `auto` | `terminal`：一條 Stop hook 提示訊息。`desktop`：由模型渲染在回答末尾。`auto`：設定了 `TERM_PROGRAM` 或非 `dumb` 的 `TERM` 時用 terminal，否則用 desktop |
| `usageView` | `OPENVIKING_USAGE_VIEW` | `summary` | `expanded` 顯示來源詳情；`off` 關閉報告及其本地後設資料 |

報告失敗不會阻塞召回或捕獲。

## 解除安裝

執行：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness codex
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness codex
```

:::

解除安裝 TraeCode CLI 2.0 時把 `codex` 換成 `trae-cli`。解除安裝會移除 `openviking-memory` 外掛和 `openviking` marketplace，重啟 Codex 後生效。`~/.openviking/ovcli.conf` 和其他配置保持不變。

## 故障排查

| 現象 | 原因 | 解決方法 |
|------|------|----------|
| 已安裝外掛但沒有召回或捕獲 | hooks 未信任或被停用（例如更新之後），或外掛被停用 | 在 `/hooks` 中信任並啟用 OpenViking 條目，再在 `/plugins` 中確認 `openviking-memory`。 |
| MCP 工具呼叫報認證錯誤 | 當前 ovcli 配置中沒有有效的 `api_key` | 修正 `~/.openviking/ovcli.conf` 並重啟 Codex。 |
| hooks 和 MCP 連到不同伺服器 | 殘留的 `OPENVIKING_*` 憑據環境變數覆蓋了 ovcli.conf | 清除這些環境變數，或設定 `OPENVIKING_CREDENTIAL_SOURCE=cli`。 |

## 參見

- [能力參考](plugin-development.md)——所有宿主共用的捕獲、提交、召回、離線重試和設定
- [外掛 README](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/README_CN.md)
- [外掛設定](../reference/config/client.md#外掛配置)
- [MCP 客戶端](mcp.md)
