---
description: "為 Antigravity 新增跨專案、跨會話的持久上下文。Antigravity 桌面應用和 agy CLI 從同一個目錄載入外掛，一次安裝兩者都能用。安裝完成後，OpenViking Hook 會在會話啟動和每輪的第一次模型呼叫前注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用…"
---

# Antigravity

為 Antigravity 新增跨專案、跨會話的持久上下文。Antigravity 桌面應用和 `agy` CLI 從同一個目錄載入外掛，一次安裝兩者都能用。安裝完成後，OpenViking Hook 會在會話啟動和每輪的第一次模型呼叫前注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。

## 安裝

前置條件：Node.js 18+（Windows 上為 22+），以及 Antigravity 應用或 `agy`。安裝過程中會引導配置 OpenViking 連線資訊；詢問要接入哪些 Agent 時選擇 **Antigravity**。`agy` 在 `PATH` 中或 `~/.gemini/config` 存在時會預設選中它。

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

已經用 `ov config` 儲存過連線時，可以不經詢問直接安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --yes --harness antigravity
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --yes --harness antigravity
```

:::

安裝後重啟 Antigravity 應用，或開啟新的 `agy` 會話生效。

安裝完成後，在 Antigravity 中新開一個會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 執行。它會檢查連線，並帶你完成首次使用，詳見[一鍵接入](onboarding.md)。

## 安裝內容

安裝器把外掛寫到 `~/.gemini/config/plugins/openviking-memory/`，這個目錄完全歸 OpenViking 所有：

- `plugin.json` 與 `hooks.json`：生命週期 Hook 與 URI 保護。Antigravity 的 `hooks.json` 自成一套格式（頂層 key 是 hook 的名字），不能直接複用 Claude Code 的 `hooks.json`。
- `mcp_config.json`：OpenViking MCP 服務 `openviking`，以 stdio 代理形式提供（含 `search`、`read`、`remember`、`add_skill` 等工具）。如果 `~/.gemini/config/mcp_config.json` 已定義名稱中帶 `openviking` 的服務，安裝器保留你的服務，不寫這個檔案，避免每個工具出現兩次。
- `skills/`：`openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search`、`ov-memory-doctor` 五個 skill，每個也可以用 `/<name>` 呼叫。

Hook 與 MCP 代理從 `~/.openviking/agent-integrations/antigravity/` 下的執行時啟動。如果外掛目錄已存在且不是 OpenViking 寫入的，安裝器保留它並停止。

hook 與 MCP 從 `~/.openviking/ovcli.conf` 讀取同一份憑據。`OPENVIKING_URL` 與 `OPENVIKING_API_KEY` 可覆蓋該檔案，按外掛的配置位於 `plugin.antigravity` 下（見[外掛配置](../reference/config/client.md#外掛配置)）。會話在 OpenViking 中記為 `ag-<conversation id>`。

## 驗證

1. 執行 `node ~/.openviking/agent-integrations/antigravity/scripts/ov-memory-doctor.mjs`，確認報告中沒有 ✗。
2. 開啟新的 `agy` 會話，確認 `~/.gemini/antigravity-cli/log/` 下的日誌出現 `loaded 1 named hooks`。
3. 告訴 Antigravity 一條測試偏好。記憶抽取完成後，新建會話詢問它。

## 宿主特有的行為

Antigravity 註冊 `SessionStart`、`PreInvocation`、`Stop`，外加作用於所有工具的 `PreToolUse` URI 保護。其餘行為與所有共享流程的宿主一致，見[能力參考](plugin-development.md#shared-baseline)。

- **每輪只召回一次**。Antigravity 在每次模型呼叫前都執行 `PreInvocation`，包括工具迴圈中的每次呼叫和後臺任務、子代理訊息引起的被動喚醒。外掛只在一個使用者輪的第一次模型呼叫時召回，上下文以 `injectSteps` 中的 `systemMessage` step 返回，會留在對話中。
- **沒有會話結束和壓縮 hook**。外掛無法在會話結束或壓縮前提交，會話中的對話由服務端的自動提交策略提交：待提交 token 達到閾值時，或空閒 30 分鐘後。空閒提交需要服務端開啟 `memory.session_auto_commit.enabled`，火山引擎託管的 OpenViking 服務預設已開啟。外掛從 transcript 的 checkpoint 中發現壓縮，在下一次提問時重新傳送 profile。
- **URI 保護不檢查 shell 命令**。位置引數（名稱以 `Path`、`File` 或 `Directory` 結尾的引數）是 `viking://` URI 時，檔案工具呼叫被拒絕；`run_command` 不檢查，也不附加提示。
- `Stop` 不攜帶訊息文本。捕獲讀取 transcript 中已完成的 step，旁邊有未截斷的 `transcript_full.jsonl` 時優先讀它。
- 不採集子代理。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness antigravity
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness antigravity
```

:::

解除安裝移除外掛目錄和執行時檔案。外掛目錄不是 OpenViking 寫入的時，解除安裝會保留它。

## 故障排查

| 現象 | 原因與處理 |
|------|------------|
| 安裝器在外掛目錄處停止 | `~/.gemini/config/plugins/openviking-memory` 已存在且不是 OpenViking 寫入的。移走它後重新執行安裝器。 |
| 每個 OpenViking 工具出現兩次 | 你自己的 `mcp_config.json` 和外掛都定義了 OpenViking 服務。重新執行安裝器，它會保留你的服務並去掉外掛的那一份。 |
| Windows 上安裝器提示 hook 需要更新版本的 agy | Node.js 不在 `PATH` 中，hook 用完整路徑啟動 `node.exe`，這需要 agy 1.5.8 及以上或 Antigravity 應用 2.33.0 及以上。升級 agy，或把 Node.js 加入 `PATH`，然後重新執行安裝器。 |
| MCP 連不上 | 檢查 `~/.openviking/ovcli.conf` 中的 URL/API Key，然後開啟新會話。 |
| 需要詳細診斷 | 以 `OPENVIKING_DEBUG=1` 啟動 `agy`，檢視 `~/.openviking/logs/antigravity-hooks.log`。從程式塢開啟的桌面應用讀不到 shell 中設定的環境變數。 |

## 參見

- [能力參考](plugin-development.md)
- [認證](../operate/security/authentication.md)
- [原始碼：examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)
