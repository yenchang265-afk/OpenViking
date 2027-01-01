---
description: "為 DeepSeek Harness（dsh）及 DeepSeek Harness Desktop 應用提供跨專案、跨會話的持久上下文。bundle 作為 Cordis 外掛執行在 DSH 程序內：每次提問時召回相關上下文（記憶、資源與技能），把每一輪對話捕獲進 OpenViking session，並…"
---

# DeepSeek Harness

為 [DeepSeek Harness](https://www.npmjs.com/package/@deepseek-ai/dsh)（`dsh`）及 DeepSeek Harness Desktop 應用提供跨專案、跨會話的持久上下文。bundle 作為 Cordis 外掛執行在 DSH 程序內：每次提問時召回相關上下文（記憶、資源與技能），把每一輪對話捕獲進 OpenViking session，並向模型提供 OpenViking MCP 工具和自帶的 skills。

原始碼：[examples/dsh-memory-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/dsh-memory-plugin)

## 安裝

前置條件：DSH 0.1.7-rc.2 或更新版本；使用 `dsh` CLI 時 `PATH` 中還需有 [pnpm](https://pnpm.io/installation)，`dsh plugin add` 通過它安裝外掛。沒有的話，先執行 `npm install -g pnpm`。

> **從 DSH 0.1.5 或更早版本升級：** 當前 bundle 需要 DSH 0.1.7-rc.2 或更新版本，請升級 DSH。繼續使用舊版 DSH 的使用者可以保留 `@openviking/dsh-memory-plugin@0`，該版本不再獲得修復。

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

安裝器會把外掛裝到 `web` profile。要裝到其他 profile，在安裝命令後加上 `--dsh-profile <name>`，例如 `curl -fsSL https://openviking.ai/install | bash -s -- --dsh-profile <name>`；Windows 上為 `& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --dsh-profile <name>`。使用桌面應用？見 [DeepSeek Harness Desktop](#deepseek-harness-desktop)。

<details>
<summary><b>手動安裝</b></summary>

1. **配置連線** —— 寫 `~/.openviking/ovcli.conf`（`url`、`api_key`，可選 `account`/`user`），或設定 `OPENVIKING_URL` 和 `OPENVIKING_API_KEY`。本地無鑑權服務（`http://127.0.0.1:1933`）可跳過。
2. **把 bundle 加到 profile：** `dsh plugin --profile web add @openviking/dsh-memory-plugin`。除 `desktop`（屬於桌面應用）外任何 profile 名都可以。
3. **檢查：** `dsh --profile web --dump-config` 的輸出中應有 `openviking-memory-runtime` 條目。

解除安裝：`dsh plugin --profile web rm @openviking/dsh-memory-plugin`。

</details>

## 驗證

啟動 `dsh --profile web` 並開啟對話。會話頂部應出現 OpenViking 上下文注入，模型應有 `mcp__openviking__*` 工具。問一件之前會話裡提過的事，確認召回生效。

出現問題時，讓 agent 執行 `ov-memory-doctor` skill，或執行 `node ~/.dsh/profiles/web/node_modules/@openviking/dsh-memory-plugin/scripts/ov-memory-doctor.mjs`（把 `web` 換成你的 profile）。

## DeepSeek Harness Desktop {#deepseek-harness-desktop}

bundle 也能在 macOS 和 Windows 上的桌面應用中執行。Desktop 把外掛放在自己的 `desktop` profile（`~/.dsh/profiles/desktop`），與 CLI 的 `web` profile 分開；兩者讀取同一個 `~/.openviking/ovcli.conf`。

### 用安裝器安裝 {#desktop-installer}

1. 先開啟一次 Desktop 讓它建立 profile，然後退出：macOS 上用 ⌘Q，Windows 上從托盤圖示退出。關閉視窗只會把它隱藏起來。
2. 執行安裝器並選擇 **DeepSeek Harness Desktop**（`dsh-desktop`）。在安裝命令後加上 `--harness dsh-desktop`，就只安裝 Desktop。
3. 重新開啟 Desktop，開始新對話。

安裝器需要 Node.js，Desktop 不自帶，[安裝器可以代為安裝](overview.md#missing-dependencies)。在 macOS 上，仍然沒有 Node.js，或找不到 Desktop 的 `dsh` 命令時，安裝器會改為列印手動步驟。

### 手動安裝 {#desktop-plugins-page}

1. **配置連線**，寫入 `~/.openviking/ovcli.conf`（Windows 上為 `%USERPROFILE%\.openviking\ovcli.conf`）：`{ "url": "https://<your-openviking-server>", "api_key": "<your-api-key>" }`。
2. **新增 bundle：** 在 Desktop 中開啟 **Plugins** → **Add plugin**，輸入 `@openviking/dsh-memory-plugin`，點選 **Install**，確認開關已開啟。macOS 上也可以退出 Desktop 後執行 `"/Applications/DeepSeek Harness.app/Contents/Resources/runtime/cli/bin/dsh" plugin --profile desktop add @openviking/dsh-memory-plugin`。
3. 開啟新對話。

### 在 Desktop 中驗證 {#verify-in-desktop}

`desktop` profile 不能用 `--dump-config`。在 `~/.dsh/profiles/desktop/package.json` 的 `dsh.profile.bundles` 下查詢 `@openviking/dsh-memory-plugin`，然後在新對話中檢查上下文注入和 `mcp__openviking__*` 工具。

### 配置 Desktop {#configure-desktop}

- 設定放在 `~/.openviking/ovcli.conf`（行為鍵放在 `plugin.dsh` 下）。Desktop 的恢復對話方塊會把 `cordis.patch.yml` 移走，只寫在那裡的設定在恢復後會丟失。
- Desktop 看不到終端裡 export 的變數。macOS 上它在應用啟動時讀取一次登入 shell 的環境；Windows 上讀取使用者環境變數。修改 `OPENVIKING_*` 變數後需退出並重新開啟 Desktop。

## DSH 上的不同之處

- **版本：** DSH 0.1.7-rc.2 及以後。
- **Cordis patch：** 除 `ovcli.conf`（`plugin.dsh` 覆蓋 `plugin`）外，行為鍵也可以寫在 profile 的 `cordis.patch.yml` 中 `openviking-memory-runtime` 條目的 `config` 下；`ovcli.conf` 和環境變數優先於 patch。憑據相反：patch 中寫明的憑據優先於其他所有來源。
- **事件：** 在 `agent/pre-step` 召回，在 `session/event` 捕獲，在 `compaction/start` 和 `session/dispose` 時提交，`session/dispose` 的預算為 3 秒。壓縮把 session-start 塊摘要掉後，下一步會重新傳送。
- **注入方式：** 注入的上下文是一條外掛訊息：會話開始時是指引，step 之前是召回。Agent 忙碌時，會話開始的上下文隨下一個 step 傳送。
- **預設捕獲工具結果**（`captureToolResults: true`），所以 `ov-experience-memory` 能完整執行；關閉後只能檢索和應用 Experience。
- **`mcpEnabled: false`**（寫在 `ovcli.conf` 的 `plugin` 或 `plugin.dsh` 中，或寫在 Cordis patch 中）既不掛載 MCP 工具，也不掛載內建 skill。
- **子 agent** 被標記為子會話；`skipSubagentSessions` 可跳過。
- **工具** 通過共享 MCP 代理以 `mcp__openviking__*` 釋出，該代理每個 profile 執行一份。
- **客戶端召回壓縮：** `recallCompress: "client"`（放在 `plugin.dsh` 下）用 DSH 自己配置的模型、通過一次不帶工具的呼叫壓縮召回結果，而不是交給服務端；`recallCompressModel` 選擇同一 provider 下的其他模型，`recallCompressThinking` 設定推理強度。`auto` 在可用時使用它，否則使用服務端 rewrite。壓縮預設關閉。

```json
{"plugin":{"dsh":{"recallCompress":"client","recallCompressTimeoutMs":10000}}}
```

召回、捕獲、提交、離線重試等與其他整合共用：見 [整合能力參考](plugin-development.md)。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness dsh
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness dsh
```

:::

外掛裝在 `web` 以外的 profile 時，加上 `--dsh-profile <name>`。解除安裝 Desktop 中的外掛時，先退出 Desktop，再把 `dsh` 換成 `dsh-desktop`。解除安裝只從 profile 中移除 `@openviking/dsh-memory-plugin`；profile 的其他內容和 `~/.openviking/ovcli.conf` 保持不變。

## 延伸閱讀

- [整合能力參考](plugin-development.md)
- [Bundle README](https://github.com/volcengine/OpenViking/tree/main/examples/dsh-memory-plugin)
