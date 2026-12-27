---
description: "為 pi 提供跨會話的持久上下文。擴充套件基於 pi 原生擴充套件 API 執行在 pi 程序內：每次提問時召回相關上下文（記憶、資源與技能），把每一輪對話捕獲進 OpenViking session，把服務端的 MCP 工具註冊為 pi 原生工具，並可選擇接管 pi 的壓縮。"
---

# pi

為 [pi](https://github.com/earendil-works/pi) 提供跨會話的持久上下文。擴充套件基於 pi 原生擴充套件 API 執行在 pi 程序內：每次提問時召回相關上下文（記憶、資源與技能），把每一輪對話捕獲進 OpenViking session，把服務端的 MCP 工具註冊為 pi 原生工具，並可選擇接管 pi 的壓縮。

原始碼：[examples/pi-coding-agent-extension](https://github.com/volcengine/OpenViking/tree/main/examples/pi-coding-agent-extension)

## 安裝

前置條件：Node.js 22.19.0+ 和 npm、pi coding agent（`npm i -g @earendil-works/pi-coding-agent`），以及一個 OpenViking 服務（託管或自建；本地服務可用 `curl http://localhost:1933/health` 檢查）。

連線託管服務時選擇 **OpenViking Managed Service**，然後：

- **火山引擎：** 輸入服務 API key，URL 由安裝器填寫。
- **BytePlus：** 輸入 API key。見 [BytePlus 接入指南](../operate/deployment/cloud-providers.md)。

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

安裝器把擴充套件裝到 pi 的自動發現目錄之一 `~/.pi/agent/extensions/openviking`，並配置 `~/.openviking/ovcli.conf`。不要再對該路徑執行 `pi install`：擴充套件會被載入兩次，`/viking` 也會出現兩次。

從倉庫手動複製：

```bash
git clone https://github.com/volcengine/OpenViking.git
cd OpenViking
node examples/memory-plugin-shared/sync.mjs
mkdir -p ~/.pi/agent/extensions/openviking
cp -R examples/pi-coding-agent-extension/. ~/.pi/agent/extensions/openviking/
npm ci --prefix ~/.pi/agent/extensions/openviking --omit=dev --ignore-scripts
```

`sync.mjs` 生成擴充套件不在 git 中的 `shared/` 目錄；複製前先執行，每次 `git pull` 後再執行一次。憑據來自 `OPENVIKING_*` 環境變數、`~/.openviking/ovcli.conf` 或 `~/.openviking/ov.conf`；`node ~/.pi/agent/extensions/openviking/scripts/setup.mjs` 會寫入 `ovcli.conf`。`plugin.pi` 下的設定覆蓋共享的 `plugin` 鍵。

## 驗證

啟動 `pi`。連線成功後，底欄顯示 `OV ✓` 狀態段，`/viking` 會列印會話對映和已註冊的 `openviking_*` 工具數量。問一件之前會話裡提過的事，確認召回生效。

出現問題時，執行 `node ~/.pi/agent/extensions/openviking/scripts/ov-memory-doctor.mjs`，或讓 agent 使用 `ov-memory-doctor` skill。

## pi 上的不同之處

- **`/viking` 和 `/viking commit`：** `/viking` 列印狀態，包括已註冊的工具數或最近一次 MCP 握手錯誤；`/viking commit` 立即提交當前會話。
- **MCP 工具作為原生工具：** 擴充套件註冊服務端 MCP `tools/list` 返回的全部工具，統一加 `openviking_` 字首（`openviking_find`、`openviking_read`、`openviking_search` ……）。服務端增刪工具，在下一個 pi 會話生效。`mcpEnabled: false` 關閉工具和自帶 skills，召回與捕獲照常。握手失敗不會阻塞啟動，底欄顯示 `tools ✗`。
- **從 0.3.x 升級：** 所有工具都從 `viking_*` 改了名，沒有別名過渡期。請更新 `--tools` 或 `--exclude-tools` 列表，否則工具會靜默消失。
- **工具呼叫超時** 15 秒（`OPENVIKING_TIMEOUT_MS`）。超時或按 ESC 只讓本地呼叫失敗，已發出的請求會繼續執行，寫入仍可能生效。
- **bypass** 使用 `bypassSessionPatterns`；舊的 `bypassPatterns` 仍然有效。
- **接管**（`takeoverEnabled`，環境變數 `OPENVIKING_TAKEOVER`，預設關閉）：OpenViking 在 pi 的 `context` hook 中用最新歸檔概覽替換已提交的本地歷史，只保留最近幾輪。開啟接管後由接管負責提交（不設定服務端的 token 和空閒提交）。接管失敗時放行：提交或歸檔概覽未就緒時，pi 保留完整歷史或使用自己的壓縮。見 [pi 接管](plugin-development.md#pi-takeover)。
- **事件：** 在 `turn_end` 捕獲，壓縮前（`session_before_compact`）和 `session_shutdown` 時提交，pi 給 `session_shutdown` 3 秒。
- **viking:// 防護：** pi 的 `read`/`grep`/`find`/`ls`/`write`/`edit` 作用於 `viking://` 路徑時被攔截，並提示對應的 `openviking_*` 工具；攜帶該 URI 的 `bash` 命令照常執行，結果附帶提示。

## 封存金鑰 {#seal-secrets}

`sealSecrets` 讓 OpenViking 服務端已知的金鑰不出現在模型看到的內容裡；模型在工具呼叫中寫下的引用只在交給工具時還原為真實值。預設關閉，需要 OpenViking 服務端 0.5.7 或更新版本。

| 設定 | 環境變數 | 預設值 | 作用 |
|------|----------|--------|------|
| `sealSecrets` | `OPENVIKING_SEAL_SECRETS` | `false` | 封存你輸入的內容和每個工具結果 |
| `enrollToolSecrets` | `OPENVIKING_ENROLL_TOOL_SECRETS` | `false` | 同時儲存工具結果中發現的新金鑰 |

兩者都不能在工作區檔案中設定。無法封存時（服務端低於 0.5.7，或 `/health`、封存、還原呼叫失敗）會停止：你輸入的內容不傳送，工具結果被扣下，引用無法還原的工具呼叫不執行。不覆蓋：系統提示詞和上下文檔案、skill 與 prompt 模板文本、召回塊、壓縮摘要，以及開啟封存之前的歷史。詳見 [擴充套件 README](https://github.com/volcengine/OpenViking/blob/main/examples/pi-coding-agent-extension/README.md)。

召回、捕獲、提交、離線重試等與其他整合共用：見 [整合能力參考](plugin-development.md)。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness pi
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness pi
```

:::

解除安裝會移除 `~/.pi/agent/extensions/openviking`，以及 pi 設定中指向它的 `packages` 條目（如有）。`~/.openviking/ovcli.conf` 和其他配置保持不變。

## 參見

- [整合能力參考](plugin-development.md)
- [擴充套件 README](https://github.com/volcengine/OpenViking/tree/main/examples/pi-coding-agent-extension)
