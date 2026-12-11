# 選擇 Agent 接入方式

OpenViking 可以作為多種 Agent 執行時的上下文後端（記憶、資源與技能）。接入有兩條路：在 Agent 裡裝 OpenViking 外掛，或者把客戶端接到 [OpenViking 閘道器](../guides/15-gateway.md)，客戶端裡什麼都不用裝。按你的執行時挑選即可。

## 該用哪個整合？

### 程式設計 Agent：共享流程的宿主

這些宿主運行同一套 OpenViking 外掛流程，裝好後都會自動召回、捕獲和提交，並提供 OpenViking 工具與 skill。

| 你在用… | 選這個 |
|---------|---------|
| **Claude Code** | [Claude Code 外掛](./02-claude-code.md) — 外掛市場安裝，外加狀態列和 `/openviking-memory:ov` 命令 |
| **Codex / TraeCode CLI 2.0** | [Codex 外掛](./04-codex.md) — Codex 外掛市場安裝，TraeCode CLI 共用同一個外掛 |
| **Cursor** | [Cursor 整合](./12-cursor.md) — 一條命令裝好 Hook、MCP 工具、Rule 與 Skill |
| **TRAE / TRAE CN** | [TRAE 整合](./13-trae.md) — 一個安裝器同時支援國際版和國內版 |
| **CodeBuddy Code** | [CodeBuddy Code 整合](./20-codebuddy.md) — 以原生外掛形式安裝 |
| **Qoder CLI** | [Qoder CLI 整合](./21-qoder.md) — 以原生外掛形式安裝，支援國內版 `qoderclicn` |
| **GitHub Copilot** | [GitHub Copilot 整合](./22-copilot.md) — 寫好 Copilot 的使用者 Hook、MCP 配置與 Skill |
| **ZCode** | [ZCode 整合](./23-zcode.md) — 合併進 ZCode 的配置檔案 |
| **Kimi Code** | [Kimi Code 整合](./24-kimicode.md) — Kimi Code 原生託管外掛 |
| **Antigravity** | [Antigravity 整合](./25-antigravity.md) — 桌面應用和 `agy` CLI 共用一個外掛 |
| **OpenCode** | [OpenCode 外掛](./10-opencode.md) — 在 OpenCode 程序內執行的 npm 外掛 |
| **DeepSeek Harness（`dsh`）/ DeepSeek Harness Desktop** | [DeepSeek Harness 外掛](./17-dsh.md) — 程序內 Cordis 外掛 |
| **pi** | [pi Coding Agent 擴充](./11-pi.md) — 原生擴充，帶 `/viking` 命令，可選 takeover |

### 其他 Agent 與框架

| 你在用… | 選這個 |
|---------|---------|
| **OpenClaw** | [OpenClaw 外掛](./03-openclaw.md) — 共享 flow 上下文，歷史和壓縮由 OpenClaw 原生管理 |
| **Hermes Agent** | [Hermes Agent](./05-hermes.md) — 共享 flow provider，提供 HTTP MCP 工具和 Quick Local |
| **LangChain / LangGraph** | [LangChain 和 LangGraph](./07-langchain-langgraph.md) — retriever、tools、context backend、store 和 middleware |
| **VikingBot** | [VikingBot 安裝與配置](../guides/17-vikingbot.md) — OpenViking 自帶的 Agent，提供 `openviking_rule_search` 規則搜尋工具（Beta） |
| **AstrBot / Open WebUI / …** | [社群外掛](./08-community-plugins.md) — 社群維護的整合和更多示例 |

### 不裝外掛

| 你在用… | 選這個 |
|---------|---------|
| **聊天客戶端 / SDK 與 API 應用 / 任何能填 Base URL 的客戶端** | [OpenViking 閘道器](../guides/15-gateway.md) — 客戶端裡不用裝任何東西，由閘道器召回上下文、儲存對話、壓縮長對話 |
| **Manus / Claude Desktop / ChatGPT / 其他 MCP 客戶端** | [MCP 客戶端](./06-mcp-clients.md) — 直接對接內建 `/mcp` 端點，由模型自己呼叫工具 |
| **任意支援 Agent Plugins 1.0 的客戶端** | [Agent Plugins 1.0 外掛包](./15-agent-plugins.md) — 一個可移植的包：OpenViking MCP 工具與 skill |
| **多個本地開發 Agent / 希望使用桌面介面** | [OpenViking Helper](./14-openviking-helper.md) — 視覺化完成 Agent 接入、會話分析和記憶管理 |

能裝外掛的 Agent 也可以接入閘道器。兩者怎麼選，見[閘道器還是外掛](../guides/15-gateway.md#gateway-or-plugin)。

## 整合是怎麼工作的

上述編碼宿主、OpenClaw、Hermes 和 [magpie](./16-capability-reference.md#magpie) 共用一套外掛流程，處理召回、開場上下文、採集、提交和離線重試。每個宿主接入自己的事件，並在工具 hook 支援時使用共享的 `viking://` 防護。安裝、身份、工具和可用生命週期事件仍因宿主而異，見[宿主差異](./16-capability-reference.md#host-differences)。

## 安裝外掛 {#install-the-plugins}

一個安裝器即可接入 Claude Code、Codex、Cursor、TRAE、CodeBuddy Code、Qoder CLI、GitHub Copilot、DeepSeek Harness、OpenCode、pi、ZCode、Kimi Code 和 Antigravity。它會找出本機已有的 Agent，詢問 OpenViking 連線資訊，並在動手前列出每一項改動：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash
```

```powershell [Windows PowerShell (Beta)]
irm https://openviking.ai/install.ps1 | iex
```

:::

Windows 上用系統自帶的 PowerShell 即可執行，不需要 WSL 或 Git for Windows；沒有 Node.js 時會提出幫你安裝。選項和細節見[統一安裝器](./16-capability-reference.md#_3-1-2-unified-installer)。

## 橫向對比各整合能力

共享流程的基線、各宿主的差異，以及其他整合在工具、召回、提交、壓縮和降級上的區別，見[整合能力參考](./16-capability-reference.md)。

## 開發與維護外掛

新增宿主或維護整合時，請遵循 [Hook + MCP Agent 外掛開發與維護規範](./18-plugin-development.md)，其中說明了共享流程和宿主模組的分工。使用 VibeCoding 時，務必讓 coding agent 在修改前閱讀並遵循該規範；實現可以參考 Claude Code、Codex 和其他現有外掛。

## 所有集成的共同前置

本頁所有整合都需要連線到一個正在執行的 OpenViking 服務。如果你還沒有，請先按 [快速開始](../getting-started/02-quickstart.md) 部署。預設端點是 `http://localhost:1933`；遠端使用需要 API Key（參見 [鑑權](../guides/04-authentication.md)）。

## 低延遲召回

接入並驗證外掛後，可按[調整召回延遲](19-recall-tuning.md)配置查詢擴充、結果壓縮與超時。
