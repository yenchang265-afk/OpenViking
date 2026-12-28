---
description: "為 Qoder CLI 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。"
---

# Qoder CLI

為 Qoder CLI 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。

## 安裝

前置條件：Node.js 18+（Windows 上為 22+），以及 `qodercli`（或國內版 `qoderclicn`）在 `PATH` 中的 Qoder CLI。Windows 上請使用 Qoder CLI 1.1.88 或更新版本，外掛的 hook 才不依賴 Git Bash。安裝過程中會引導配置 OpenViking 連線資訊；詢問要接入哪些 Agent 時選擇 **Qoder CLI**。

連線託管例項時，選擇 **OpenViking 託管服務**，再選擇服務商：

- **Volcengine**：輸入服務 API Key，安裝器會提供服務地址。
- **BytePlus**：輸入 API Key。詳見 [BytePlus 接入指南](../operate/deployment/cloud-providers.md)。

舊版安裝器連線 BytePlus 時使用**自定義 URL**。

服務執行在本機時選擇 **自建 / 本地**（`http://127.0.0.1:1933`）。遠端自建服務選擇**自定義 URL**並填寫其地址；已有連線時，此選項顯示為**自定義 URL / 保持當前**。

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

安裝後新建一個 `qodercli` 會話生效。

安裝完成後，在 Qoder 中新開一個會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 執行。它會檢查連線，並帶你完成首次使用，詳見[一鍵接入](onboarding.md)。

如果之前從 OpenViking 的 GitHub marketplace 把 Claude Code 外掛裝進了 Qoder，安裝器會替換這個 `openviking` marketplace，兩個外掛不會重複捕獲同一會話。

## 安裝內容

安裝器在 `~/.openviking/agent-integrations/qoder/marketplace/openviking-memory/` 下組裝自包含外掛，將其註冊為名為 `openviking` 的本地 marketplace，並用 `qodercli plugins install` 安裝。外掛包含生命週期 Hook、以 stdio 代理形式提供的 OpenViking MCP 服務（含 `search`、`read`、`remember`、`add_skill` 等工具），以及 `openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search`、`ov-memory-doctor` 五個 skill，以外掛名為字首列出，例如 `openviking-memory:openviking-skills`。

`PATH` 中的每個 Qoder CLI 版本都會裝上外掛：`qodercli` 裝在 `~/.qoder`（`QODER_CONFIG_DIR`），國內版 `qoderclicn` 裝在 `~/.qoder-cn`（`QODERCN_CONFIG_DIR`）。解除安裝時兩處都會移除。

hook 與 MCP 從 `~/.openviking/ovcli.conf` 讀取同一份憑據。`OPENVIKING_URL` 與 `OPENVIKING_API_KEY` 可覆蓋該檔案，按外掛的配置位於 `plugin.qoder` 下（見[外掛配置](../reference/config/client.md#外掛配置)）。會話在 OpenViking 中記為 `qd-<session id>`。

## 驗證

1. 執行 `qodercli plugins list`，確認 `openviking-memory@openviking` 已啟用。
2. 新建會話，確認 `openviking` MCP 服務已連線。
3. 告訴 Qoder 一條測試偏好並正常結束會話。記憶抽取完成後，在同一工作區新建會話詢問它。

## 宿主特有的行為

Qoder 註冊 `SessionStart`、`UserPromptSubmit`、`PreToolUse`、`Stop`、`PreCompact`、`SessionEnd`。捕獲、提交、召回、離線佇列等共享行為見[能力參考](plugin-development.md)。

- `UserPromptSubmit` 與 `SessionEnd` 在 TUI 和 headless `-p` 執行中都會觸發。每次 `-p` 執行還會結束一個沒有 transcript 的輔助會話，不會從中捕獲任何內容。
- Qoder 懶載入 MCP 工具：模型通過 `mcp_call` 呼叫它們，因此 URI 保護的拒絕資訊給出的是 `mcp_call` 寫法。在預設許可權模式的 headless 執行中，MCP 工具需要許可權規則或更寬鬆的許可權模式。
- URI 保護覆蓋 `Read|Write|Edit|Glob|Grep|Bash`：檔案工具訪問 `viking://` URI 會被拒絕，包含這種 URI 的 Bash 命令照常執行並附加一條提示。`mcp_call` 上的第二個 `PreToolUse` 條目在 `session_history` 呼叫沒傳 session 時補上當前會話。
- Qoder 把注入的上下文作為獨立的 attachment 記錄寫進 transcript；捕獲只讀取對話記錄，召回的記憶不會被再次捕獲。
- 外掛相關命令請使用 `qodercli`：`qoder` 遇到某些引數會開啟 Qoder IDE。
- 不採集子代理。

經過實測的宿主契約與 transcript 格式記錄在 [`hosts/qoder/DESIGN.md`](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/hosts/qoder/DESIGN.md)。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness qoder
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness qoder
```

:::

解除安裝會移除外掛、其本地 marketplace、Qoder 快取的副本以及執行時檔案，其他配置保持不變。

## 故障排查

| 現象 | 原因與處理 |
|------|------------|
| `-p` 執行中 MCP 工具請求授權 | 為 `openviking` MCP 服務新增許可權規則，或使用更寬鬆的許可權模式。 |
| 外掛列表中沒有它 | 重新執行安裝器並確認 `qodercli` 在 `PATH` 中，然後新建會話。 |
| MCP 連不上 | 檢查 `~/.openviking/ovcli.conf` 中的 URL/API Key，然後新建會話。 |
| 需要詳細診斷 | 以 `OPENVIKING_DEBUG=1` 啟動 Qoder，檢視 `~/.openviking/logs/qoder-hooks.log`。 |

## 參見

- [能力參考](plugin-development.md)
- [認證](../operate/security/authentication.md)
- [原始碼：examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)
- [Qoder CLI 外掛](https://docs.qoder.com/cli/plugins)
