---
description: "為 Kimi Code CLI 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。"
---

# Kimi Code

為 Kimi Code CLI 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。

## 安裝

前置條件：Node.js 18+（Windows 上為 22+），以及 Kimi Code CLI。安裝過程中會引導配置 OpenViking 連線資訊；詢問要接入哪些 Agent 時選擇 **Kimi Code**。`kimi` 在 `PATH` 中或 `~/.kimi-code` 存在時會預設選中它。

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

安裝後新建一個 Kimi Code 會話生效。

安裝完成後，在 Kimi Code 中新開一個會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 執行。它會檢查連線，並帶你完成首次使用，詳見[一鍵接入](onboarding.md)。

## 安裝內容

本整合是 Kimi Code 的原生託管外掛。安裝器在 `$KIMI_CODE_HOME/plugins/managed/openviking-memory/`（Kimi home 預設為 `~/.kimi-code`）下組裝一份自包含外掛，並且只更新 `plugins/installed.json` 中的 `openviking-memory` 記錄，不動其他外掛，也不修改 Kimi 舊式的 `config.toml` 或 `mcp.json`。外掛包含：

- 生命週期 Hook 與 URI 保護。
- OpenViking MCP 服務 `openviking`，以 stdio 代理形式提供（含 `search`、`read`、`remember`、`add_skill` 等工具）。
- `openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search`、`ov-memory-doctor` 五個 skill。

如果你在 Kimi Code 中關閉了這個外掛，升級後它仍保持關閉。

hook 與 MCP 從 `~/.openviking/ovcli.conf` 讀取同一份憑據。`OPENVIKING_URL` 與 `OPENVIKING_API_KEY` 可覆蓋該檔案，按外掛的配置位於 `plugin.kimicode` 下（見[外掛配置](../reference/config/client.md#外掛配置)）。會話在 OpenViking 中記為 `kc-<session id>`。

## 驗證

1. 確認 Kimi home 下 `plugins/installed.json` 中有 `openviking-memory` 記錄，並且外掛在 Kimi Code 中已啟用。
2. 新建會話，讓 Kimi Code 使用 `ov-memory-doctor` skill 做一次體檢。
3. 告訴 Kimi Code 一條測試偏好並正常結束會話。記憶抽取完成後，在同一工作區新建會話詢問它。

## 宿主特有的行為

Kimi Code 註冊 `SessionStart`、`UserPromptSubmit`、`Stop`、`PreCompact`、`SessionEnd`、`Interrupt`，外加作用於 `Read|Glob|Grep` 的 `PreToolUse` URI 保護。其餘行為與所有共享流程的宿主一致，見[能力參考](plugin-development.md#shared-baseline)。

- **profile 在首次提問時注入**。只有 `UserPromptSubmit` 的輸出能到達模型，所以會話開場上下文隨第一次提問送達，而不是在會話啟動時。上下文以純文本輸出，不是 JSON。
- **`session_history` 需要模型傳入會話**。MCP 服務無法得知是哪個會話在呼叫它。
- **取消的輪次也會提交**。取消一輪後 Kimi 觸發 `Interrupt` 而不是 `Stop`；外掛像會話結束一樣同步捕獲並提交，全部 OpenViking 請求共用 2 秒預算。捕獲慢時，提交留給同一會話的下一次提交。
- **會話啟動時最多重放 2 條離線佇列記錄**。Kimi 會丟棄帶額外欄位的 hook 條目，所以這個上限寫在外掛裡，而不是 hook 清單裡。
- URI 保護只檢查檔案讀取工具，shell 命令和寫入不檢查。
- 捕獲讀取會話的 `wire.jsonl`。
- 不採集子代理。

經過實測的宿主契約與版本記錄在 [`hosts/kimicode/DESIGN.md`](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/hosts/kimicode/DESIGN.md)。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness kimicode
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness kimicode
```

:::

解除安裝會移除託管外掛、它在 `installed.json` 中的記錄以及執行時檔案，其他外掛保持不變。

## 故障排查

| 現象 | 原因與處理 |
|------|------------|
| 沒有召回 | 外掛可能在 Kimi Code 中被關閉。在 Kimi Code 中啟用 `openviking-memory`，然後新建會話。 |
| 安裝器提示外掛安裝不完整 | 重新執行安裝器。 |
| MCP 連不上 | 檢查 `~/.openviking/ovcli.conf` 中的 URL/API Key，然後新建會話。 |
| 需要詳細診斷 | 以 `OPENVIKING_DEBUG=1` 啟動 Kimi Code，檢視 `~/.openviking/logs/kimicode-hooks.log`。 |

## 參見

- [能力參考](plugin-development.md)
- [認證](../operate/security/authentication.md)
- [原始碼：examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)
