---
description: 對比 OpenViking 各類 Agent 接入方案，涵蓋程式設計 Agent、Agent 框架、MCP 客戶端、OpenViking 上下文 API 與 OpenViking Helper。
---

# 選擇 Agent 接入方式

OpenViking 可以作為程式設計 Agent、Agent 框架和聊天客戶端的統一上下文後端（記憶、資源與技能）。接入有兩條路徑：

1. **安裝 Agent 外掛或擴充套件**：由程式設計 Agent 生命週期自動完成會話初始上下文注入、每輪召回、對話捕獲和提交，同時暴露 OpenViking 工具。
2. **零外掛接入**：通過 [OpenViking 上下文 API](gateway/overview.md)、直連 [MCP](mcp.md) 或[本地日誌匯入](log-ingestion.md)接入，無需改動客戶端。

所有整合都需要連線一個正在執行的 OpenViking 服務。如果尚未部署，請先參考[快速開始](../getting-started/quickstart.md)。本地預設端點為 `http://localhost:1933`，遠端部署需要 API Key（見[身份認證](../operate/security/authentication.md)）。

## 選擇整合方式

### 程式設計 Agent（共享流程）

以下程式設計 Agent 運行同一套 OpenViking 外掛流程，並由[統一安裝器](#install-the-plugins)部署。裝好後自動召回、捕獲與提交，並提供服務端 MCP 工具和內建 skill。

| 你在用… | 對應文件 | 核心特性 |
|---|---|---|
| **Claude Code** | [Claude Code](claude-code.md) | 市場外掛、狀態行、`/openviking-memory:ov`、來源卡片、金鑰封存 |
| **Codex / TraeCode CLI 2.0** | [Codex](codex.md) | 市場外掛與 Hook 信任機制；TraeCode CLI 2.0 共用同一外掛 |
| **Cursor** | [Cursor](cursor.md) | Hook、MCP 工具、常駐 Rule 與內建 skills |
| **TRAE / TRAE CN** | [TRAE](trae.md) | 同一安裝器同時支援國際版與國內版 |
| **OpenCode** | [OpenCode](opencode.md) | OpenCode 2 程序內 npm 外掛 |
| **DeepSeek Harness（`dsh` / Desktop）** | [DeepSeek Harness](dsh.md) | CLI 與桌面端共用的程序內 Cordis 外掛 |
| **CodeBuddy Code** | [CodeBuddy Code](codebuddy.md) | 原生本地外掛市場外掛 |
| **Qoder CLI（`qodercli` / `qoderclicn`）** | [Qoder CLI](qoder.md) | 原生本地外掛市場外掛，同時覆蓋國內版 |
| **GitHub Copilot** | [GitHub Copilot](copilot.md) | 寫入 `$COPILOT_HOME` 下的使用者 Hook、MCP 配置與 skills |
| **ZCode** | [ZCode](zcode.md) | 合併寫入 `~/.zcode/cli/config.json` |
| **Kimi Code** | [Kimi Code](kimicode.md) | `$KIMI_CODE_HOME` 下的原生託管外掛 |
| **Antigravity（`agy` / Desktop）** | [Antigravity](antigravity.md) | 桌面應用與 `agy` CLI 共用一個外掛 |
| **MiniMax Code（`mcode`）** | [MiniMax Code](mcode.md) | 合併進 MiniMax Code 使用者 Hooks 與 MCP |

### Agent 框架與獨立執行時

| 你在用… | 對應文件 | 核心特性 |
|---|---|---|
| **OpenClaw** | [OpenClaw](openclaw.md) | 共享流程上下文，歷史與壓縮由 OpenClaw 原生管理 |
| **Hermes Agent** | [Hermes](hermes.md) | 共享流程提供方，支援 HTTP MCP 工具與 Quick Local（舊版含內建提供方） |
| **QwenPaw** | [QwenPaw](qwenpaw.md) | 長期記憶後端外掛，支援自動召回、`memory_search` 工具和兩種提交策略 |
| **pi** | [pi](pi.md) | 原生擴充套件，支援 `/viking`、可選壓縮接管與金鑰封存 |
| **LangChain / LangGraph** | [LangChain / LangGraph](langchain-langgraph.md) | `langchain-openviking` 檢索器、工具、Store、中介軟體與會話記錄器 |
| **VikingBot** | [VikingBot](vikingbot.md) | OpenViking 內建 Agent，提供 `openviking_rule_search` 等工具 |
| **AstrBot / Open WebUI 等** | [社群外掛](community-plugins.md) | 社群維護的整合和獨立工具服務示例 |

### 零外掛與輔助工具

| 你在用… | 對應文件 | 核心特性 |
|---|---|---|
| **直接在飛書 / Slack 等群聊中協作的團隊 Agent** | [OpenViking SuperAgent](../superagent/overview.md) | OpenViking 自研團隊 Agent：把本機 Claude Code/Codex 接入群聊並將全部記憶留在 OpenViking，免裝外掛 |
| **任何可填模型 Base URL 的客戶端** | [OpenViking 上下文 API](gateway/overview.md) | 客戶端免安裝，由閘道器自動召回上下文、儲存對話並壓縮長會話 |
| **Claude Desktop / ChatGPT / Manus 等 MCP 客戶端** | [MCP 整合](mcp.md) | 通過 Streamable HTTP 直連 `/mcp`（API Key 或 OAuth 2.1），由模型主動調工具 |
| **任意 Agent Plugins 1.0 客戶端** | [Agent Plugins 1.0](plugin-development.md#agent-plugins) | 可移植 `plugin.json` + stdio MCP 代理 + skills（不含生命週期 Hook） |
| **離線或只讀匯入本地 Agent 日誌** | [本地日誌匯入](log-ingestion.md) | 使用 `openviking-server ingest` 回填歷史或增量監聽日誌，不改動原 Agent |
| **多本地程式設計 Agent 的桌面視覺化管理** | [OpenViking Desktop](openviking-desktop.md) | 桌面端應用，整合上下文工作臺、視覺化 Agent 接入、即時召回追蹤與本地資產同步 |

支援安裝外掛的 Agent 同樣可以通過閘道器接入，兩種方式的取捨見 [OpenViking 上下文 API](gateway/overview.md)。

## 整合機制與對比

上述程式設計 Agent 以及 [OpenClaw](openclaw.md)、[Hermes](hermes.md)、[pi](pi.md) 與 [magpie](plugin-development.md#magpie) 共用同一套 OpenViking 外掛流程，統一處理召回、會話初始上下文、捕獲、提交和離線重試。各 Agent 客戶端只負責橋接自身事件，並在工具 Hook 支援時啟用共享的 `viking://` URI 防護。安裝方式、身份歸屬、工具形態與可用生命週期事件仍因客戶端而異，完整基線與差異見[外掛架構與開發規範](plugin-development.md#capability-baseline)及[宿主差異](plugin-development.md#host-differences)。

完成接入並驗證後，可在[檢索與召回調優](../features/retrieval.md)中進一步配置查詢擴充套件、結果壓縮與超時策略。

## 安裝外掛 {#install-the-plugins}

一個安裝器即可接入 Claude Code、Codex、Cursor、TRAE、CodeBuddy Code、Qoder CLI、GitHub Copilot、MiniMax Code、DeepSeek Harness、OpenCode、pi、ZCode、Kimi Code 和 Antigravity。它會自動檢測本機已有的 Agent，引導配置 OpenViking 連線資訊，並在修改前列出每一項改動：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash
```

```powershell [Windows PowerShell (Beta)]
irm https://openviking.ai/install.ps1 | iex
```

:::

解除安裝用同一個安裝器，加上 `--uninstall` 即可（`curl -fsSL https://openviking.ai/install | bash -s -- --uninstall`）：它會預先勾選已安裝 OpenViking 的 Agent，列出將移除的內容，確認後執行。各 Agent 頁面給出了無需互動的解除安裝命令。

Windows（Beta）上直接使用系統自帶的 PowerShell 即可執行，無需 WSL 或 Git for Windows。如果希望通過桌面介面統一管理工作臺、多個程式設計 Agent 與即時召回軌跡，請檢視 [OpenViking Desktop](openviking-desktop.md)。

### 缺少依賴時 {#missing-dependencies}

安裝器需要 Node.js 18+（Windows 上為 22+）。缺少或版本過低時，安裝器會列出將要執行的安裝命令，確認後再執行。加上 `--with-dependencies` 則不詢問，直接安裝；使用 `--yes` 或沒有終端時，只有加上這個選項才會安裝依賴。

| 平臺 | 依賴的安裝方式 |
|---|---|
| macOS | 使用 Homebrew；沒有 Homebrew 時安裝 Node.js 官方安裝包，需要輸入管理員密碼（沒有終端時由系統對話方塊詢問） |
| Linux | 使用系統包管理器（`apt-get`、`dnf`、`pacman` 或 `apk`）安裝 Node.js 和 `unzip`；沒有終端時需要 root 或免密 `sudo` |
| Windows | 為當前使用者安裝 Node.js LTS，不需要管理員許可權 |
