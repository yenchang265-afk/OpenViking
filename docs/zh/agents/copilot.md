---
description: "為 GitHub Copilot 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。"
---

# GitHub Copilot

為 GitHub Copilot 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。

本整合已在 Linux 上用 Copilot CLI 1.0.119 實測。GitHub 文件稱 VS Code 和 GitHub Copilot 應用與 CLI 使用同一套 hook 格式，但它們尚未與本整合一起測試過。

## 安裝

前置條件：Node.js 18+（Windows 上為 22+），以及 GitHub Copilot CLI。安裝過程中會引導配置 OpenViking 連線資訊；詢問要接入哪些 Agent 時選擇 **GitHub Copilot**。`~/.copilot`（或 `$COPILOT_HOME`）存在時會預設選中它。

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

安裝後新建一個 Copilot 會話生效。

安裝完成後，在 Copilot 中新開一個會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 執行。它會檢查連線，並帶你完成首次使用，詳見[一鍵接入](onboarding.md)。

## 安裝內容

安裝器寫入 `$COPILOT_HOME`（預設 `~/.copilot`）下 Copilot 的使用者配置：

- `hooks/openviking-copilot.json`：生命週期 Hook 與 URI 保護。Copilot 載入使用者 hook 檔案時不彈出信任確認。
- `mcp-config.json`：OpenViking MCP 服務 `openviking`，以 stdio 代理形式提供（含 `search`、`read`、`remember`、`add_skill` 等工具）。Copilot 以 `openviking-<tool>` 的名字把這些工具提供給模型，例如 `openviking-search`。檔案中的其他服務保持不變。
- `skills/`：`openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search`、`ov-memory-doctor` 五個 skill。

Hook 與 MCP 代理從 `~/.openviking/agent-integrations/copilot/` 下的執行時啟動。安裝器不需要 `copilot` 執行檔，也不安裝 Copilot 外掛。

hook 與 MCP 從 `~/.openviking/ovcli.conf` 讀取同一份憑據。`OPENVIKING_URL` 與 `OPENVIKING_API_KEY` 可覆蓋該檔案，按外掛的配置位於 `plugin.copilot` 下（見[外掛配置](../reference/config/client.md#外掛配置)）。會話在 OpenViking 中記為 `cp-<session id>`。

## 驗證

1. 執行 `node ~/.openviking/agent-integrations/copilot/scripts/ov-memory-doctor.mjs`，確認報告中沒有 ✗。
2. 新建 Copilot 會話，確認 `openviking-*` 工具可用。
3. 告訴 Copilot 一條測試偏好，用 `/exit` 結束會話。記憶抽取完成後，在同一工作區新建會話詢問它。

## 宿主特有的行為

Copilot 註冊 `sessionStart`、`userPromptSubmitted`、`agentStop`、`preCompact`、`sessionEnd`，外加作用於 `view|create|edit|grep|glob|bash|powershell` 的 `preToolUse` URI 保護。捕獲、提交、召回、離線佇列等共享行為見[能力參考](plugin-development.md)。

- 會話開場上下文作為一條獨立的前置使用者訊息送達模型。召回內容放在 `<system_reminder>` 中追加到提問之後。捕獲讀取使用者原樣輸入的提問，召回的記憶不會被再次捕獲。
- `agentStop` 只捕獲不提交。`preCompact` 與 `sessionEnd` 捕獲並提交，預設在分離的 worker 中進行，hook 可以立即返回。因此 Copilot 可能在 `preCompact` 的提交完成之前就發出壓縮摘要請求；這不會丟失內容，因為 Copilot 只向 transcript 追加。由於壓縮會移除會話開場訊息，profile 與會話歷史提示會隨下一次提問重新發出。兩者之間按服務端的自動提交策略提交。
- Copilot 在 `agentStop` 觸發後稍晚才把這一輪寫進 transcript。互動式 TUI 中，分離的捕獲程序讀取時這一輪已經完整；headless `-p` 執行中，回覆隨 `sessionEnd` 的捕獲發出，在提交之前。外掛不等待 Copilot 的最後一次寫入：如果 `sessionEnd` 的捕獲在 Copilot 寫完之前讀取 transcript（測試中未出現），最後一輪要等會話被恢復後才會捕獲。
- `sessionEnd` 在 `/exit` 和 headless `-p` 執行結束時觸發。在 `--acp` 下它在每次提問之後都會觸發，所以每次提問都會提交。在第一次提問之前就關閉的會話沒有 `sessionEnd`。
- `sessionEnd` 不帶 transcript 路徑；外掛讀取 `$COPILOT_HOME/session-state/<session id>/events.jsonl`，這是在 Copilot CLI 上觀察到的目錄佈局，不是公開介面。
- URI 保護拒絕對 `viking://` URI 呼叫 `view`、`create`、`edit`、`grep`、`glob`，並給出呼叫對應 `openviking-<tool>` 的示例。帶有 `viking://` URI 的 Shell 命令（`bash`、`powershell`）照常執行，模型會收到一條指明 OpenViking 工具的提示。
- Copilot 對 `preToolUse` hook 按失敗即拒絕處理：hook 命令本身失敗時（例如執行時被刪除），Copilot 會拒絕這七個工具。hook 超時則放行該呼叫。
- 恢復會話（`--resume`、`--continue`）時，Copilot 用新的會話開場上下文替換之前的那一條，所以每次恢復會話時外掛都隨它重新傳送 profile 與會話歷史提示，即使 profile 沒有變化。
- 模型自己把會話傳給 `session_history`。
- 子代理不注入召回，也不被捕獲。

經過實測的宿主契約與 transcript 格式記錄在 [`hosts/copilot/DESIGN.md`](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/hosts/copilot/DESIGN.md)。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness copilot
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness copilot
```

:::

解除安裝只移除 OpenViking 的 hook、`openviking` MCP 服務、它安裝的 skill 以及執行時檔案，其他配置保持不變。

## 故障排查

| 現象 | 原因與處理 |
|------|------------|
| hook 沒有執行 | 新建會話。如果設定了 `COPILOT_HOME`，執行安裝器時使用相同的值，檔案才會寫到 Copilot 讀取的位置。 |
| `view`、`create`、`edit`、`grep`、`glob`、`bash`、`powershell` 全部被拒絕 | URI 保護的 hook 命令執行失敗，Copilot 將其視為拒絕。執行體檢，然後重新執行安裝器。 |
| 安裝器提示無法安全更新 `mcp-config.json` | Copilot 允許該檔案中有註釋，但安裝器只編輯純 JSON。刪除註釋後重新執行安裝器。 |
| 安裝器警告存在另一個 OpenViking hook 檔案 | Copilot 會載入 `$COPILOT_HOME/hooks/` 下的所有檔案，兩個檔案都會執行。刪除警告中指出的那個檔案。 |
| skill 列出兩次 | 未設定 `COPILOT_HOME` 時，Copilot 還會讀取 `~/.agents/skills`。刪除那裡的重複副本。 |
| MCP 連不上 | 檢查 `~/.openviking/ovcli.conf` 中的 URL/API Key，然後新建會話。 |
| 需要詳細診斷 | 以 `OPENVIKING_DEBUG=1` 啟動 Copilot，檢視 `~/.openviking/logs/copilot-hooks.log`。 |

## 參見

- [能力參考](plugin-development.md)
- [認證](../operate/security/authentication.md)
- [原始碼：examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)
- [Copilot hooks 配置](https://docs.github.com/en/copilot/reference/hooks-configuration)
