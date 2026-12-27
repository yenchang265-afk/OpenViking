---
description: "為 OpenCode 提供跨專案、跨會話的持久上下文。外掛執行在 OpenCode 程序內：每次提問時召回相關上下文（記憶、資源與技能），把每一輪對話捕獲進 OpenViking session，並向模型提供 OpenViking MCP 工具。"
---

# OpenCode

為 [OpenCode](https://opencode.ai/) 提供跨專案、跨會話的持久上下文。外掛執行在 OpenCode 程序內：每次提問時召回相關上下文（記憶、資源與技能），把每一輪對話捕獲進 OpenViking session，並向模型提供 OpenViking MCP 工具。

原始碼：[examples/opencode-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/opencode-plugin)

## 安裝

前置條件：[OpenCode](https://opencode.ai/) 2.0.15+、Node.js 18+（Windows 上為 22+），以及一個 OpenViking 服務（託管或自建；本地服務可用 `curl http://localhost:1933/health` 檢查）。服務端啟用了鑑權時，還需要 OpenViking API key。

> **從 OpenCode 1.x 升級：** 外掛只支援 OpenCode 2，在 OpenCode 1.x 上不做任何事。請升級 OpenCode，或固定使用 `@openviking/opencode-plugin@2026.11.26`，這是最後一個支援 OpenCode 1.x 的版本。

### 一鍵安裝（推薦）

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

安裝器把外掛作為本地檔案外掛複製到 `~/.config/opencode/plugins/`，在 `~/.config/opencode/opencode.json` 中寫入 `openviking` MCP server 條目，並配置 `~/.openviking/ovcli.conf`。

### 手動 npm 安裝

npm 包名為 `@openviking/opencode-plugin`。首次配置 OpenCode 時：

```bash
mkdir -p ~/.config/opencode
cat > ~/.config/opencode/opencode.json <<'JSON'
{
  "$schema": "https://opencode.ai/config.json",
  "plugin": ["@openviking/opencode-plugin"]
}
JSON
opencode
```

如果 `~/.config/opencode/opencode.json` 已存在，不要覆蓋，只把 `"@openviking/opencode-plugin"` 合併進現有的 `plugin` 陣列。OpenCode 啟動時下載 npm 包，外掛會自動註冊 MCP server。

### 原始碼安裝

```bash
git clone https://github.com/volcengine/OpenViking.git
cd OpenViking
node examples/memory-plugin-shared/sync.mjs
mkdir -p ~/.config/opencode/plugins/openviking
cp examples/opencode-plugin/wrappers/openviking.js ~/.config/opencode/plugins/openviking.js
cp examples/opencode-plugin/index.mjs examples/opencode-plugin/package.json ~/.config/opencode/plugins/openviking/
cp -r examples/opencode-plugin/lib ~/.config/opencode/plugins/openviking/
cp -r examples/opencode-plugin/servers ~/.config/opencode/plugins/openviking/
```

`sync.mjs` 生成不在 git 中的 `lib/shared/`；複製前先執行，每次 `git pull` 後再執行一次。

憑據從 `OPENVIKING_*` 環境變數或 `~/.openviking/ovcli.conf` 讀取；嚮導 `node examples/opencode-plugin/scripts/setup.mjs` 會寫入該檔案。`ovcli.conf` 中 `plugin.opencode` 下的設定覆蓋共享的 `plugin` 鍵。

## 驗證

重啟 OpenCode 並開啟會話。`openviking` MCP server 應已連線，工具以 `openviking_*` 列出。問一件之前會話裡提過的事，確認召回生效。外掛日誌在 `~/.config/opencode/openviking/openviking-memory.log`。

出現問題時，執行 `node ~/.config/opencode/plugins/openviking/scripts/ov-memory-doctor.mjs`，或讓 agent 使用 `ov-memory-doctor` skill。

## OpenCode 上的不同之處

- **只支援 OpenCode 2**；OpenCode 1.x 使用者固定使用 `@openviking/opencode-plugin@2026.11.26`。
- **畫像在首個 prompt 注入：** session-start 塊（畫像和 skill 目錄）隨第一個 prompt 送達，而不是在會話建立時。
- **每次提問只召回一次：** 結果存進使用者訊息的 metadata，後續模型 step 直接複用，不發新請求，prompt 快取因此保持穩定。
- **`viking://` 防護：** 工具執行前拒絕路徑為 `viking://` URI 的 `read`、`glob` 和 `grep` 呼叫，並給出對應的 `openviking_*` 工具呼叫示例。
- **工具名：** OpenCode 給 MCP 工具加上 server 名字首，所以工具是 `openviking_find`、`openviking_read`、`openviking_search` 等。外掛把 MCP server 設為 `codemode: false`，工具保持可直接呼叫，不會被摺疊進 Code Mode。
- **子 agent：** 子 agent 會話捕獲進獨立的 OpenViking session `oc-<parent>__subagent-<child>`；`skipSubagentSessions` 可跳過。
- **事件：** 在 `execution.ended` 捕獲，壓縮前和 `session.deleted` 時提交。沒有 transcript 檔案，外掛從 OpenCode 讀取會話訊息。
- **Skills：** 外掛通過 OpenCode 的 `skill.transform` 註冊自帶的 skills；OpenViking MCP server 被停用時不註冊。

召回、捕獲、提交、離線重試等與其他整合共用：見 [整合能力參考](plugin-development.md)。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness opencode
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness opencode
```

:::

解除安裝會移除 `~/.config/opencode/plugins/` 下的 `openviking` 目錄和 `openviking.js`，以及 OpenCode 配置中的 `openviking` MCP 條目。`~/.openviking/ovcli.conf` 和其他配置保持不變。如果是手動 npm 安裝，請自行從 `plugin` 陣列中刪除 `"@openviking/opencode-plugin"`。

## 參見

- [整合能力參考](plugin-development.md)
- [外掛 README](https://github.com/volcengine/OpenViking/tree/main/examples/opencode-plugin)
