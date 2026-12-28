---
description: "為 Claude Code 新增跨專案、跨會話（session）的持久上下文。安裝完成後，每輪對話均會自動召回相關上下文（記憶、資源與技能）並捕獲新內容，無需模型主動呼叫任何工具。"
---

# Claude Code

為 [Claude Code](https://docs.claude.com/zh-CN/docs/claude-code/overview) 新增跨專案、跨會話（session）的持久上下文。安裝完成後，每輪對話均會自動召回相關上下文（記憶、資源與技能）並捕獲新內容，無需模型主動呼叫任何工具。

原始碼：[examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)（Claude Code 專屬檔案在 [hosts/claude-code](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin/hosts/claude-code)） | [部落格：動機與效果展示](https://blog.openviking.ai/post/openviking-coding-agent/)

## 安裝

安裝指令碼會詢問要安裝的 harness 和 OpenViking 憑據；重複執行是安全的。

連線託管例項時，選擇 **OpenViking 託管服務**，再選擇服務商：

- **Volcengine**：輸入服務 API Key，安裝器會提供服務地址。
- **BytePlus**：輸入 API Key。詳見 [BytePlus 接入指南](../operate/deployment/cloud-providers.md)。

舊版安裝器連線 BytePlus 時使用**自定義 URL**。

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

> **外掛更新**：Claude Code 2.1.224 及以上版本，安裝指令碼註冊的是 OpenViking 文件站託管的 marketplace 並開啟自動更新，新版外掛在後臺下載，重啟 Claude Code 後生效。更早的 Claude Code 註冊的是本地目錄 marketplace，無法自動更新——更新請重跑安裝指令碼。

<details>
<summary><b>手動安裝</b></summary>

1. **配置連線**——編寫 `~/.openviking/ovcli.conf`（`url`、`api_key`，可選 `account`/`user`），或在安裝後執行自帶嚮導 `node <plugin-dir>/hosts/claude-code/setup.mjs`。本地無認證服務（`http://127.0.0.1:1933`）可跳過此步。

2. **從遠端 marketplace 安裝外掛**：

   ```bash
   claude plugin marketplace add https://raw.githubusercontent.com/volcengine/OpenViking/main/.claude-plugin/marketplace.json
   claude plugin install openviking-memory@openviking
   ```

3. **啟動 Claude Code**，執行 `/mcp` 確認 OpenViking 條目已連線。

Claude Code 低於 2.0 時安裝指令碼會跳過並提示升級。

</details>

安裝完成後，新開一個 Claude Code 會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 操作。它會檢查連線，並帶你完成首次使用；參見[一鍵接入](onboarding.md)。

## 驗證

啟動 `claude`，然後：

- `/plugins` → **openviking-memory** 出現在 "Installed" 下，下方 **openviking** MCP 已連線。
- `/mcp` → OpenViking 條目顯示你的伺服器地址且認證有效。
- `/openviking-memory:ov` → 檢視伺服器、身份、最近一次注入與召回，以及各開關。

如果外掛沒有生效，設定 `OPENVIKING_DEBUG=1` 並檢視 `~/.openviking/logs/cc-hooks.log`。

## Claude Code 上的不同之處

Claude Code 具備外掛用到的全部事件：會話開始、提交提示、輪次結束、壓縮前、會話結束、子 agent 結束和工具呼叫。捕獲、提交、召回和離線佇列按[能力參考](plugin-development.md)所述工作。

- **子 agent**：每個子 agent 結束時捕獲到它自己的會話 `cc-<id>__subagent-<agent_id>`。見[子 agent](plugin-development.md#子代理)。
- **狀態命令**：`/openviking-memory:ov` 顯示外掛狀態。
- **狀態行**：輸入框下方的 OpenViking 指示器顯示連線、召回、捕獲和會話狀態。見 [STATUSLINE.md](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/hosts/claude-code/STATUSLINE.md)。
- **`viking://` 防護**不讀配置，外掛自身的開關關閉時仍然執行。
- **skill 經驗 hook**（`PostToolUse:Read`，`skillExperience`）預設關閉。
- **來源卡片**和**封存金鑰**，見下文。

## 來源卡片

外掛會在每次回答下方加一行卡片，列出這次回答用到的 OpenViking 來源：自動召回加進提示的內容，以及 Claude 自己搜尋、讀取的內容。例如 `OV · 8 sources · 4 past events · 3 work memories · 1 team doc · 1 read in full  [Expand]`。用卡片上的按鈕展開單張卡片，或用 `/openviking-usage expand`、`/openviking-usage collapse` 展開或摺疊全部卡片。卡片預設摺疊。

卡片需要 Claude Code 2.1.286 或更高版本，並啟用外掛 hooks 模組。版本更早或模組未啟用時不顯示卡片，召回、捕獲等 hook 照常工作。

## 封存金鑰 {#seal-secrets}

開啟 `sealSecrets` 後，外掛會把 OpenViking 服務端已知的金鑰在 Claude 讀到的內容裡換成 <code v-pre>{{ov_privacy:…}}</code> 引用，交給工具時再換回真值。預設關閉，需要 OpenViking 服務端 0.5.7 或更新版本。它執行在你的機器上。

| 設定 | 環境變數 | 預設值 | 作用 |
|------|----------|--------|------|
| `sealSecrets` | `OPENVIKING_SEAL_SECRETS` | `false` | 開啟封存 |
| `enrollToolSecrets` | `OPENVIKING_ENROLL_TOOL_SECRETS` | `false` | 工具輸出中的新金鑰也登記 |

這幾項寫在 `ovcli.conf` 或環境變數裡；改動在新 session 中生效。封存由外掛的 hooks 模組執行，所以要求與[來源卡片](#來源卡片)相同；沒有載入該模組時不會封存任何內容。

- **封存的內容**：你的提示詞、工具結果，以及 Claude Code 附帶的檔案、提醒和 hook 上下文。新金鑰從提示詞中登記；工具結果中的新金鑰只在開啟 `enrollToolSecrets` 時登記。Claude 在工具呼叫裡寫下的引用，在工具執行前換成真值。本機對話記錄裡，提示詞和工具結果存的是引用；附帶的檔案和提醒保留 Claude Code 自己的記錄，即原文。
- **無法封存時**（服務端低於 0.5.7，或讀不到服務端版本、封存或解析請求失敗）會攔下：提示詞不會發出，工具結果被扣下，引用解析不了的工具呼叫不會執行。提示裡會說明原因。升級服務端或恢復連線，或者關閉 `sealSecrets`。
- **覆蓋不到的內容**：系統提示詞、斜槓命令引數、skill 正文，以及開啟封存之前寫下的歷史。

## 工作區 peer

記憶按當前所在倉庫推匯出的 peer 歸檔，詳見[工作區 peer](../reference/config/client.md#工作區-peer)。要讓一個不是倉庫的目錄擁有獨立記憶，在其中建立 `.openviking/config.json`，內容為 `{"version": 1, "peer": {"id": "my-project"}}`。

## 解除安裝

執行：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness claude
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness claude
```

:::

解除安裝會移除 `openviking-memory` 外掛、`openviking` marketplace，以及 `~/.claude/settings.json` 中 OpenViking 的狀態行和 marketplace 自動更新條目，重啟 Claude Code 後生效。`~/.openviking/ovcli.conf` 和其他配置保持不變。

## 故障排查

| 問題 | 原因 | 解決方法 |
|------|------|----------|
| 外掛未生效 | 缺少 `ov.conf` 或 `ovcli.conf` | 執行[安裝指令碼](#安裝)，或設定 `OPENVIKING_MEMORY_ENABLED=1` 以及 URL/API_KEY 環境變數 |
| MCP 工具連到 `127.0.0.1` 而不是遠端伺服器 | `~/.openviking/ovcli.conf` 中沒有 `url` | 修正 `ovcli.conf` 後重啟 Claude Code |
| 遠端認證 401 / 403 | 憑據無效或許可權不足 | 檢查 `ovcli.conf` 中當前使用的 key；MCP 代理在認證失敗後會重新讀取它 |
| Windows 上每個會話提示一次找不到 Git Bash、hook 改在 PowerShell 中執行 | 沒有安裝 Git for Windows，Claude Code 改用 PowerShell 執行 hook | 無需處理，OpenViking 的 hook 已正常執行；安裝 [Git for Windows](https://gitforwindows.org/) 後不再提示 |

## 參見

- [能力參考](plugin-development.md)——所有宿主共用的捕獲、提交、召回、離線重試和設定
- [外掛 README](https://github.com/volcengine/OpenViking/blob/main/examples/agent-hook-plugin/hosts/claude-code/README_CN.md)
- [外掛設定](../reference/config/client.md#外掛配置)
- [MCP 客戶端](mcp.md)
