---
description: "為 TRAE、TRAE CN 和 TraeCode CLI 2.0 新增跨專案、跨會話的持久上下文。OpenViking Hook 會載入相關上下文（記憶、資源與技能）並捕獲每輪對話；MCP 用於主動搜尋、讀取和管理記憶。"
---

# TRAE

為 TRAE、TRAE CN 和 TraeCode CLI 2.0 新增跨專案、跨會話的持久上下文。OpenViking Hook 會載入相關上下文（記憶、資源與技能）並捕獲每輪對話；MCP 用於主動搜尋、讀取和管理記憶。

原始碼：[examples/agent-hook-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin)（TRAE 和 TRAE CN 專屬檔案在 [hosts/trae](https://github.com/volcengine/OpenViking/tree/main/examples/agent-hook-plugin/hosts/trae)）

## 安裝

前置條件：Node.js 18+（Windows 上為 22+），以及支援 `SessionStart`、`UserPromptSubmit`、`PreToolUse`、`Stop`、`PostCompact` Hook 的 TRAE/TRAE CN 版本。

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

安裝器詢問要安裝的 harness 時，勾選 **TRAE**、**TRAE CN** 或 **TraeCode CLI 2.0**，也可以多選。安裝後完全退出並重啟對應客戶端。TRAE 和 TRAE CN 使用安裝的 `hooks.json`，無需審批 hook。

**TraeCode CLI 2.0** 安裝的是 Codex 外掛。啟動 `trae-cli` 時會顯示 hook 審閱提示：選 **Trust all and continue**，並在 `/plugins` 中確認 `openviking-memory` 已啟用。其行為與 [Codex 頁面](codex.md)所述相同，包括 [hook 信任](codex.md#首次啟動-信任-hooks)。

安裝完成後，新開一個 TRAE 會話，讓它按 https://docs.openviking.net/agents/zh/onboarding.md 操作。它會檢查連線，並帶你完成首次使用；參見[一鍵接入](onboarding.md)。

## 驗證

1. 重啟客戶端並新建 Agent 會話。
2. 在客戶端的 MCP 設定中確認 `openviking` 已連線。
3. 詢問已有的專案或偏好，確認回答用到了已儲存的記憶。
4. TraeCode CLI 2.0 執行 `trae-cli plugin list` 確認 `openviking-memory` 已啟用，再在會話中執行 `/hooks`，確認 OpenViking 條目已信任並開啟。

排查 Hook 時，用 `OPENVIKING_DEBUG=1` 啟動客戶端並檢視 `~/.openviking/logs/trae-hooks.log`（TRAE）、`~/.openviking/logs/trae-cn-hooks.log`（TRAE CN）或 `~/.openviking/logs/codex-hooks.log`（TraeCode CLI 2.0）。

## TRAE 和 TRAE CN 上的不同之處

- **沒有會話結束事件，也沒有壓縮前事件。** 外掛不會提交會話的最後一段，也不會在壓縮前提交。請在服務端開啟 `memory.session_auto_commit.enabled`，由空閒提交兜底；火山引擎託管的 OpenViking 服務預設已開啟。見[退出時會發生什麼](plugin-development.md#退出時會發生什麼)。
- **壓縮之後**，`PostCompact` 讓下一次提問帶上一條簡短提示，寫明該會話的 OpenViking id 和 `session_history` MCP 工具；Agent 把這個 id 作為工具的 `session` 引數傳入。
- **捕獲讀取 Stop 事件**（提示和最後一條助手訊息），不解析對話記錄檔案。
- **`viking://` 防護**：`PreToolUse` 拒絕路徑為 `viking://` 的 `Read`、`Glob`、`Grep` 呼叫並引導使用 OpenViking MCP 工具；攜帶 `viking://` URI 的 `Bash` 或 `RunCommand` 命令仍會執行，並附帶提示。
- **Skill** `openviking-memory`、`openviking-skills`、`ov-experience-memory`、`openviking-rule-search` 和 `ov-memory-doctor` 安裝到 `~/.trae/skills/<name>`（TRAE CN：`~/.trae-cn/skills/<name>`）。你修改過的 skill，或同名的非託管目錄，升級時會保留。TraeCode CLI 也讀取 `~/.trae/skills`，所以同時安裝 TRAE 整合和 TraeCode CLI 2.0 外掛時，CLI 會把這些 skill 各列兩次。
- **TRAE 和 TRAE CN 寫入不同的會話**（字首 `tr-` 與 `trcn-`），同樣的工作在兩個客戶端中要等抽取完成後才共享記憶。
- **不捕獲子 agent。**

其餘內容見[能力參考](plugin-development.md)。

## 升級與解除安裝

重新執行安裝命令即可升級。解除安裝 TRAE CN：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness trae-cn
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness trae-cn
```

:::

解除安裝 TRAE 時把 `trae-cn` 換成 `trae`。解除安裝會移除 OpenViking 管理的 Hook、MCP 配置和 skill；你修改過的 skill 和同名的非託管目錄會保留。TraeCode CLI 2.0 使用 `--harness trae-cli`，它會移除外掛及其 marketplace，以及舊版 1.0 外掛留下的副本。

## 故障排查

| 現象 | 原因和處理 |
|------|------------|
| 自動召回沒有執行 | 完全退出並重啟客戶端，然後新建 Agent 會話。 |
| TraeCode CLI 2.0 裝了外掛，但沒有召回或捕獲 | 在 `/hooks` 中信任並啟用 OpenViking 條目，並在 `/plugins` 中確認 `openviking-memory` 已啟用；兩個開關都要開啟。更新改動了 hook 時會再次要求信任。 |
| MCP 無法連線 | 檢查 `~/.openviking/ovcli.conf` 中的 URL/API Key，然後重啟客戶端。 |
| 同一內容被重複捕獲 | 檢查使用者級和專案級 Hook 中是否有舊的 `trae-auto-recall.mjs` 或 `trae-auto-capture.mjs` 條目。重新執行安裝指令碼會移除 OpenViking 管理的舊條目。 |
| TraeCode CLI 2.0 沒有列出外掛 | 執行 `trae-cli plugin list`；如果沒有 `openviking-memory`，重新執行安裝指令碼並選擇 **TraeCode CLI 2.0**。 |

## 參見

- [能力參考](plugin-development.md)
- [認證](../operate/security/authentication.md)
