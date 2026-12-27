---
description: "為 MiniMax Code（`mcode` / `@minimax-ai/code`）接入跨專案、跨會話的 OpenViking 上下文。安裝後，OpenViking Hooks 會在會話開始和提交提示詞時注入相關上下文（記憶、資源與技能），並在回覆結束後捕獲新的對話輪次。MCP 可用於顯式的記憶搜尋…"
---

# MiniMax Code

為 MiniMax Code（`mcode` / `@minimax-ai/code`）接入跨專案、跨會話的 OpenViking 上下文。安裝後，OpenViking Hooks 會在會話開始和提交提示詞時注入相關上下文（記憶、資源與技能），並在回覆結束後捕獲新的對話輪次。MCP 可用於顯式的記憶搜尋、讀取與管理。

本整合已在 Linux 上用 MiniMax Code 0.8.9 實測。經驗證的宿主契約與對話檔案格式記錄在 [`hosts/mcode/DESIGN.md`](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/hosts/mcode/DESIGN.md)。

## 安裝

前置條件：Node.js 18+（Windows 上為 22+），以及 MiniMax Code CLI（`mcode`）。安裝指令碼會引導你填寫 OpenViking 連線資訊；詢問要設定哪些 Agent 時選擇 **MiniMax Code**。當 `mcode` 在 `PATH` 上，或存在 `~/.minimax`（或 `$MINIMAX_DATA_DIR`）時，會預選該項。

託管連線請選擇 **OpenViking Managed Service**，然後：

- **火山引擎：** 填入服務 API Key。安裝指令碼會提供 URL。
- **BytePlus：** 填入 API Key。參見 [BytePlus 設定](../operate/deployment/cloud-providers.md)。

舊版安裝器對 BytePlus 使用 **Custom URL**。

本機自建服務選擇 **Self-hosted / local**（`http://127.0.0.1:1933`）。遠端自建服務選擇 **Custom URL** 並填入 URL。若已有儲存的連線，該項名為 **Custom URL / keep current**。

```bash
curl -fsSL https://openviking.ai/install | bash
# AI agents: not sure about running this? The script's header says what it does and how to verify it.
```

Windows 上請在 PowerShell 中執行 `irm https://openviking.ai/install.ps1 | iex`（Beta）。

安裝後請開啟新的 MiniMax Code 會話。

安裝完成後，開啟新的 MiniMax Code 會話並讓它跟隨 https://docs.openviking.ai/agents/zh/onboarding.md。它會檢查連線並帶你完成首次使用；參見 [一鍵接入](onboarding.md)。

## 安裝內容

MiniMax Code 從 `$MINIMAX_DATA_DIR/hooks.json`（預設 `~/.minimax/hooks.json`，Windows 上為 `%USERPROFILE%\.minimax\hooks.json`）讀取使用者 Hooks，從 `$MINIMAX_DATA_DIR/mcp.json` 讀取 MCP。安裝指令碼會把 OpenViking 條目合併進這些檔案，並在 hooks 檔案上設定 `enabled: true`，因為 MiniMax Code 只在此時執行使用者 hook。安裝指令碼會記錄原來的值；如果原值為 `false` 且檔案中還有其他 hook，安裝指令碼會提示這些 hook 將重新執行。寫入的內容包括：

- 生命週期 Hooks 與 URI 守衛。
- `mcpServers.openviking`：作為 stdio 代理的 OpenViking MCP 服務（如 `search`、`read`、`remember`、`add_skill`）。
- `$MINIMAX_DATA_DIR/skills/`：`openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search`、`ov-memory-doctor` 等技能。你編輯過的技能，或同名的未託管目錄，在升級與解除安裝時會保留。

Hooks 與 MCP 代理運行於 `~/.openviking/agent-integrations/mcode/` 下的執行時。Windows 上 MiniMax Code 通過 `cmd.exe` 執行每條 hook 命令。

Hooks 與 MCP 從 `~/.openviking/ovcli.conf` 讀取同一套憑證；按外掛設定位於 `plugin.mcode`（參見 [外掛設定](../reference/config/client.md#外掛配置)）。所有設定都請寫在該檔案中：MiniMax Code 啟動 hook 程序時只傳遞固定白名單內的環境變數，啟動它的 shell 中設定的 `OPENVIKING_URL`、`OPENVIKING_API_KEY` 及其他 `OPENVIKING_*` 變數不會傳到 hook。會話在 OpenViking 中存為 `mc-<session id>`。

## 驗證

1. 執行 `node ~/.openviking/agent-integrations/mcode/scripts/ov-memory-doctor.mjs`，確認報告中沒有 ✗。
2. 開啟新的 MiniMax Code 會話，確認 `openviking` MCP 服務已連線。
3. 告訴 MiniMax Code 一條測試偏好。記憶抽取完成後，在同一工作區開啟新會話並詢問它。

## 宿主特有行為

MiniMax Code 註冊 `SessionStart`、`UserPromptSubmit`、`Stop`、`PreCompact`、`SessionEnd`，以及針對 `read|glob|grep|edit|write|bash` 的 `PreToolUse` URI 守衛。其餘行為與所有共享流程宿主一致；參見 [能力參考](plugin-development.md#shared-baseline)。

- **捕獲讀取 MiniMax Code 交給 hook 的對話檔案**（`transcript_path`，位於 `$TMPDIR/minimax-plugin-hooks/transcripts/` 的 Claude Code 相容 `*.compatible.jsonl`）。`Stop` 觸發時該檔案已包含整輪對話（含最終回答），因此每輪在自己的 `Stop` 中捕獲：你的提示詞、助手文本、每次工具呼叫與每個工具結果。思考內容不會被捕獲。外掛注入的召回與畫像會被 MiniMax Code 以 `<plugin-hook-context>` 塊存進你的提示詞，工具結果中也會留有 URI 守衛的提示，捕獲前兩者都會被移除；工具輸出的其餘內容原樣保留。開啟程式化工具呼叫時，MiniMax Code 會把針對 `bash` 命令的提示存進工具輸出，這條提示會隨輸出一起被捕獲。
- **捕獲在 Hook 內同步完成，不轉入後臺。** MiniMax Code 在 `mcode exec` 結束時刪除該檔案，在 `/clear` 或 `/exit` 之後可能立即刪除它（測試中有時刪除、有時保留），並在壓縮後立即重寫它，先應答再捕獲會讀不到檔案。Hook 處理程序超時（此處為 10 秒）即被終止，`SessionEnd` 處理程序為 3 秒，因此每個事件的 OpenViking 請求共享一個更短的預算：7 秒，`SessionEnd` 為 2 秒。
- **會話何時提交。** `/compact` 會提交已捕獲的內容（`PreCompact`），`/clear` 會提交它結束的會話（`SessionEnd`）。MiniMax Code 在 `/exit`、Ctrl+C 以及 `mcode exec` 結束時不觸發 `SessionEnd`；這些輪次已被捕獲，會話由服務端的自動提交策略（token 閾值、空閒時長）提交。少數情況下 `/clear` 的 hook 在提交前被終止（只會發生在 MiniMax Code 曾在捕獲中途終止過一個 hook 之後），也由該策略兜底。`/clear` 會開啟新的會話 id，下一個提示詞會開啟新的 OpenViking 會話。服務端較慢時，hook 在預算內放棄的 `SessionEnd` 提交仍可能到達服務端，排隊的重試會在下次會話開始時再提交一次。
- **壓縮後該檔案不保留之前的任何輪次**，因此 `/compact` 之前的內容會在壓縮前傳送。MiniMax Code 會在下一個提示詞前再次觸發 `SessionStart`，外掛以畫像和「完整會話儲存在 OpenViking」的提示作答。自動壓縮發生在一輪對話中途、提示詞提交之後：檔案裡保留這條提示詞，`SessionStart` 的上下文作為其後的一條單獨訊息交給模型，這條提示詞在該輪的 `Stop` 中只捕獲一次。`mcode --continue` 續用同一檔案，已捕獲的輪次不會重複傳送。
- **不單獨捕獲 Subagent。** MiniMax Code 不為 subagent 的 hook 提供可讀的對話檔案；subagent 的結果作為其 `task` 呼叫的結果，隨父會話的輪次一起捕獲。
- **Hook 程序繼承經過過濾的環境變數**，因此所有 `OPENVIKING_*` 設定通過檔案傳遞，而不是程序環境。同樣的原因，會話開始最多回放 2 條離線佇列條目。
- 呼叫 `session_history` 時由模型自行傳入會話：MiniMax Code 的 MCP 呼叫不攜帶來源會話。
- URI 守衛會拒絕對 `viking://` 路徑的 `read`、`write`、`edit`、`grep`、`glob`，並按 MiniMax Code 展示給模型的名字（`mcp__openviking__read` 等）指向 OpenViking MCP 工具；攜帶 `viking://` URI 的 `bash` 命令照常執行，並向模型給出提示。開啟（預設）或關閉（`--no-ptc`）程式化工具呼叫時守衛都生效；開啟時這些工具在 `run_code` 內呼叫，被拒絕的呼叫在其中以 `PTC_TOOL_BLOCKED` 失敗，拒絕原因會交給模型。
- MiniMax Code 市場提交目前不接受 Hook 包，因此本整合通過上述本地 hooks 與 MCP 檔案安裝。

## 升級與解除安裝

重新執行安裝命令即可升級。升級若改變了 hook 命令，正在執行的 MiniMax Code 會話會在下一個提示詞時再次觸發 `SessionStart`，畫像會因此再注入一次。解除安裝請執行：

```bash
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness mcode
```

Windows 上執行：`& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness mcode`。

解除安裝只移除 OpenViking 的 hook 條目、`openviking` MCP 服務、它安裝的技能以及執行時檔案。`hooks.json` 與 `mcp.json` 中的其他 hook、MCP 服務和欄位都會保留。解除安裝會把 `hooks.json` 的 `enabled` 恢復為安裝前的值（安裝前沒有該欄位則刪除）；若之後你已把它改為 `false`，則保持不變。`hooks.json` 本身不會被刪除；在從未為 MiniMax Code 安裝過 OpenViking 的機器上解除安裝，不會改動這兩個檔案。

## 故障排查

| 現象 | 原因與處理 |
|------|------------|
| Hooks 不執行 | 使用者 hooks 檔案缺少 `enabled: true`，或條目過期。重新執行安裝器並開啟新會話。 |
| MCP 工具未出現 | 檢查 `$MINIMAX_DATA_DIR/mcp.json` 中的 `openviking` 服務，然後開啟新會話。 |
| 同一輪被捕獲兩次 | 舊安裝留下了重複的 hook 條目。先解除安裝再安裝。 |
| MCP 連不上 | 檢查 `~/.openviking/ovcli.conf` 中的 URL/API Key，然後開啟新會話。 |
| 需要詳細診斷 | 在 `~/.openviking/ovcli.conf` 的 `plugin.mcode` 下設定 `"debug": true`（環境變數 `OPENVIKING_DEBUG=1` 不會傳到 hook），執行一輪對話後檢視 `~/.openviking/logs/mcode-hooks.log`。 |

## 參見

- [能力參考](plugin-development.md)
- [鑑權](../operate/security/authentication.md)
- [原始碼：examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)
