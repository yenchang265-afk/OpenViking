---
description: "為 ZCode 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。"
---

# ZCode

為 ZCode 新增跨專案、跨會話的持久上下文。安裝完成後，OpenViking Hook 會在會話啟動和使用者提交問題時注入相關上下文（記憶、資源與技能），在回覆結束後捕獲新對話；MCP 用於主動搜尋、讀取和管理記憶。

## 安裝

前置條件：Node.js 18+（Windows 上為 22+），以及 ZCode。安裝過程中會引導配置 OpenViking 連線資訊；詢問要接入哪些 Agent 時選擇 **ZCode**。`zcode` 在 `PATH` 中或 `~/.zcode` 存在時會預設選中它。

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

安裝後重啟 ZCode 生效。

安裝完成後，在 ZCode 中新開一個會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 執行。它會檢查連線，並帶你完成首次使用，詳見[一鍵接入](onboarding.md)。

## 安裝內容

ZCode 從 `~/.zcode/cli/config.json` 讀取 Hook 與 MCP 配置，安裝器把 OpenViking 的條目合併進去：

- `hooks.enabled: true`，以及 `hooks.events` 下的生命週期 Hook 與 URI 保護。
- `mcp.servers.openviking`：以 stdio 代理形式提供的 OpenViking MCP 服務（含 `search`、`read`、`remember`、`add_skill` 等工具）。如果已有一個不是 OpenViking 寫入的 `openviking` 服務，安裝器保留它。
- `~/.zcode/skills/`：`openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search`、`ov-memory-doctor` 五個 skill。你修改過的 skill，或已有的同名非託管目錄，在升級和解除安裝時保留。

Hook 與 MCP 代理從 `~/.openviking/agent-integrations/zcode/` 下的執行時啟動。

hook 與 MCP 從 `~/.openviking/ovcli.conf` 讀取同一份憑據。`OPENVIKING_URL` 與 `OPENVIKING_API_KEY` 可覆蓋該檔案，按外掛的配置位於 `plugin.zcode` 下（見[外掛配置](../reference/config/client.md#外掛配置)）。會話在 OpenViking 中記為 `zc-<session id>`。

## 驗證

1. 執行 `node ~/.openviking/agent-integrations/zcode/scripts/ov-memory-doctor.mjs`，確認報告中沒有 ✗。
2. 重啟 ZCode 並新建會話，確認 `openviking` MCP 服務已連線。
3. 告訴 ZCode 一條測試偏好。記憶抽取完成後，在同一工作區新建會話詢問它。

## 宿主特有的行為

ZCode 註冊 `SessionStart`、`UserPromptSubmit`、`Stop`，外加作用於 `Read|Glob|Grep` 的 `PreToolUse` URI 保護。其餘行為與所有共享流程的宿主一致，見[能力參考](plugin-development.md#shared-baseline)。

- **沒有會話結束和壓縮事件**。外掛無法在會話結束或壓縮前提交，會話中的對話由服務端的自動提交策略提交：待提交 token 達到閾值時，或空閒 30 分鐘後。空閒提交需要服務端開啟 `memory.session_auto_commit.enabled`，火山引擎託管的 OpenViking 服務預設已開啟。
- **URI 保護只檢查檔案讀取**。ZCode 按嚴格 schema 校驗 hook 輸出，遇到不認識的欄位會丟棄整個輸出；shell 提示能否通過校驗尚未驗證，所以 matcher 不包含 shell 和寫入工具。
- **會話開場上下文上限 20,000 位元組**。ZCode 會丟棄超過 32 KB 的 hook 輸出，超出上限時先去掉記憶索引，再去掉 skill 清單。
- 捕獲讀取 rollout 檔案 `~/.zcode/cli/rollout/model-io-<session id>.jsonl`；該檔案不存在時，回退到 Hook 載荷中攜帶的提問和回覆。第一次捕獲讀取整個 rollout，所以在長時間執行的會話中安裝會產生一次大上傳。
- 不採集子代理。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness zcode
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness zcode
```

:::

解除安裝只移除 OpenViking 的 Hook、`openviking` MCP 服務、它安裝的 skill 以及執行時檔案，其他配置保持不變。

## 故障排查

| 現象 | 原因與處理 |
|------|------------|
| Hook 沒有執行 | Hook 配置被停用或已過期。重新執行安裝器並重啟 ZCode。 |
| MCP 工具沒有出現 | MCP 代理啟動失敗。檢查 `~/.zcode/cli/config.json` 中 `mcp.servers.openviking` 的絕對路徑命令。 |
| 同一輪被捕獲兩次 | 舊安裝留下了重複的 Hook 條目。先解除安裝，再重新安裝。 |
| MCP 連不上 | 檢查 `~/.openviking/ovcli.conf` 中的 URL/API Key，然後重啟 ZCode。 |
| 需要詳細診斷 | 以 `OPENVIKING_DEBUG=1` 啟動 ZCode，檢視 `~/.openviking/logs/zcode-hooks.log`。 |

## 參見

- [能力參考](plugin-development.md)
- [認證](../operate/security/authentication.md)
- [原始碼：examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)
