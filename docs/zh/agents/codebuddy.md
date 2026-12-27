---
description: "為 CodeBuddy Code 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。"
---

# CodeBuddy Code

為 CodeBuddy Code 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。

## 安裝

前置條件：Node.js 18+（Windows 上為 22+），以及 `codebuddy` CLI 在 `PATH` 中的 CodeBuddy Code。安裝過程中會引導配置 OpenViking 連線資訊；詢問要接入哪些 Agent 時選擇 **CodeBuddy Code**。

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

安裝後新建 CodeBuddy 會話生效；執行中的會話可用 `/reload-plugins` 載入。

安裝完成後，在 CodeBuddy 中新開一個會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 執行。它會檢查連線，並帶你完成首次使用，詳見[一鍵接入](onboarding.md)。

## 安裝內容

安裝器在 `~/.openviking/agent-integrations/codebuddy/marketplace/openviking-memory/` 下組裝自包含外掛，將其註冊為名為 `openviking` 的本地 marketplace，並通過 CodeBuddy CLI 完成安裝。外掛包含生命週期 Hook、以 stdio 代理形式提供的 OpenViking MCP 服務（含 `search`、`read`、`remember`、`add_skill` 等工具），以及 `openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search`、`ov-memory-doctor` 五個 skill。

hook 與 MCP 從 `~/.openviking/ovcli.conf` 讀取同一份憑據。`OPENVIKING_URL` 與 `OPENVIKING_API_KEY` 可覆蓋該檔案，按外掛的配置位於 `plugin.codebuddy` 下（見[外掛配置](../reference/config/client.md#外掛配置)）。會話在 OpenViking 中記為 `cb-<session id>`。

## 驗證

1. 執行 `codebuddy plugin list`，確認 `openviking-memory@openviking` 已啟用。
2. 新建一個互動式會話，確認 `openviking` MCP 服務已連線。
3. 告訴 CodeBuddy 一條測試偏好並正常結束會話。記憶抽取完成後，在同一工作區新建會話詢問它。

## 宿主特有的行為

CodeBuddy 註冊 `SessionStart`、`UserPromptSubmit`、`Stop`、`PreCompact`、`SessionEnd`，以及作用於 `Read|Write|Edit|Glob|Grep` 的 `PreToolUse` URI 保護。捕獲、提交、召回、離線佇列等共享行為見[能力參考](plugin-development.md)。

- `SessionEnd` **只在互動式 TUI 觸發**。headless 會話（`-p`、`--input-format stream-json`）在每次 `Stop` 捕獲，但沒有會話結束時的提交。
- CodeBuddy Code 2.185.0 之前 `UserPromptSubmit` 只在 TUI 觸發；從 2.185.0 起 headless `-p` 運行同樣會觸發。沒有它就沒有召回。
- 宿主自動生成的續寫輪次不當作提問，不會觸發召回。
- `SessionStart` 注入的上下文在壓縮或 `--resume` 之後會丟失，因此畫像和會話歷史說明隨下一次 `UserPromptSubmit` 送達。
- URI 保護不檢查 Shell 命令：該宿主的 `PreToolUse` 只能拒絕，因此只匹配檔案工具。
- 不採集子代理。

經過實測的宿主契約與 transcript 格式記錄在 [`hosts/codebuddy/DESIGN.md`](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/hosts/codebuddy/DESIGN.md)。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness codebuddy
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness codebuddy
```

:::

解除安裝會移除外掛、其本地 marketplace、CodeBuddy 快取的副本以及執行時檔案，其他配置保持不變。

## 故障排查

| 現象 | 原因與處理 |
|------|------------|
| headless 執行沒有召回 | CodeBuddy Code 2.185.0 之前 `UserPromptSubmit` 只在互動式 TUI 觸發，請升級或使用互動式會話。 |
| 外掛列表中沒有它 | 重新執行安裝器並確認 `codebuddy` 在 `PATH` 中，然後新建會話。 |
| MCP 連不上 | 檢查 `~/.openviking/ovcli.conf` 中的 URL/API Key，然後新建會話。 |
| 需要詳細診斷 | 以 `OPENVIKING_DEBUG=1` 啟動 CodeBuddy，檢視 `~/.openviking/logs/codebuddy-hooks.log`。 |

## 參見

- [能力參考](plugin-development.md)
- [認證](../operate/security/authentication.md)
- [原始碼：examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)
