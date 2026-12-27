---
description: "為 Cursor 新增跨專案、跨會話的持久上下文。OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。"
---

# Cursor

為 Cursor 新增跨專案、跨會話的持久上下文。OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。

原始碼：[examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)（Cursor 專屬檔案在 [hosts/cursor](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin/hosts/cursor)）

## 安裝

前置條件：Node.js 18+（Windows 上為 22+），建議使用最新穩定版 Cursor。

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

安裝後完全退出並重啟 Cursor。安裝指令碼會新增 hooks、`openviking` MCP 伺服器、一條常駐 Rule，以及 skill `openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search` 和 `ov-memory-doctor`。

安裝完成後，新開一個 Cursor 會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 操作。它會檢查連線，並帶你完成首次使用；參見[一鍵接入](onboarding.md)。

## 驗證

1. 重啟 Cursor 並新建 Agent 會話。
2. 開啟 **Cursor Settings → Hooks**，確認 OpenViking hooks 執行 `scripts/hook.mjs`，URI 防護 hook 執行 `scripts/uri-guard.mjs`。
3. 開啟 **Cursor Settings → Tools & MCPs**，確認 `openviking` 已連線。
4. 詢問已有的專案或偏好，確認回答用到了已儲存的記憶。需要診斷時，用 `OPENVIKING_DEBUG=1` 啟動 Cursor 並檢視 `~/.openviking/logs/cursor-hooks.log`。

## Cursor 上的不同之處

- **沒有可用的會話結束事件。** Cursor 註冊了 `sessionEnd`，但它只在關閉視窗時觸發，那時 Cursor 已不再執行 hook 命令，所以實際上不會提交。外掛不會提交會話的最後一段。請在服務端開啟 `memory.session_auto_commit.enabled`，由空閒提交兜底；火山引擎託管的 OpenViking 服務預設已開啟。見[退出時會發生什麼](plugin-development.md#退出時會發生什麼)。
- **工具結果隨輪次一起捕獲。** Cursor 自身的工具通過 `postToolUse` / `postToolUseFailure` 上報，MCP 呼叫通過 `afterMCPExecution` 上報；每個結果以 tool part 捕獲，帶呼叫 ID、輸入、輸出和成功或失敗狀態。缺少呼叫 ID 或工具名的結果會被跳過。
- **`viking://` 防護**：`beforeReadFile` 拒絕把 `viking://` 路徑當作本地檔案讀取，並引導 Agent 使用 OpenViking MCP 工具。shell 命令不檢查。
- **`session_history`**：`preToolUse` 只匹配 `MCP:session_history`，Agent 未傳 `session` 時補上當前對話。
- **不捕獲子 agent。**

其餘內容見[能力參考](plugin-development.md)。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝命令：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness cursor
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness cursor
```

:::

解除安裝只移除 OpenViking 管理的 Cursor hooks、MCP、Rule、skill 和執行時檔案，其他配置保持不變。

## 故障排查

| 現象 | 原因和處理 |
|------|------------|
| hooks 沒有執行 | 完全退出並重啟 Cursor，然後新建 Agent 會話。 |
| hook 輸出中有召回結果，但回答沒有使用 | 升級到最新穩定版 Cursor；舊版本可能不支援 `beforeSubmitPrompt.additional_context`。 |
| 同一個事件運行了多個 OpenViking hook | Cursor 可能匯入了舊版 Claude Code 外掛。移除安裝指令碼報告的舊 OpenViking 外掛 id，然後重啟 Cursor。 |
| MCP 無法連線 | 檢查 `~/.openviking/ovcli.conf` 中的 URL/API Key，然後重啟 Cursor。 |
| Windows 上所有 hook 都被拒絕 | Cursor 用 Git Bash 運行了 hook，在那裡會失敗。在編輯器裡把預設終端配置改成 PowerShell；`cursor-agent` 請從 PowerShell 啟動，不要從 Git Bash 啟動。 |

## 參見

- [能力參考](plugin-development.md)
- [認證](../operate/security/authentication.md)
- [Cursor Hooks 文件](https://cursor.com/docs/hooks)
