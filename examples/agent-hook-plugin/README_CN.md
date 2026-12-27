# OpenViking 上下文：Hook 宿主外掛

本目錄是所有執行 hook 指令碼的宿主共用的 OpenViking 上下文外掛：Claude Code、Codex、Cursor、TRAE / TRAE CN、Antigravity、ZCode、Kimi Code、CodeBuddy Code、Qoder CLI、GitHub Copilot 和 MiniMax Code。每個宿主都執行 `lib/flow/` 裡的同一套流程：每次 prompt 召回，會話開始注入畫像和 skill 清單，回合結束捕獲，壓縮時和會話結束時 commit，服務端沒接收的寫入進入離線佇列。宿主只提供一個小模組，描述自己的事件、payload 和輸出格式。共享行為與配置見[能力參考](../../docs/zh/agent-integrations/16-capability-reference.md)。

```bash
curl -fsSL https://openviking.ai/install | bash
```

Windows 上（Beta）在 PowerShell 中執行：

```powershell
irm https://openviking.ai/install.ps1 | iex
```

安裝指令碼會詢問要安裝哪些宿主以及 OpenViking 連線資訊。要從倉庫 checkout 安裝，在倉庫根目錄執行 `bash examples/memory-plugin-shared/install.sh --harness <cursor|trae|trae-cn|zcode|kimicode|codebuddy|qoder|copilot|antigravity|mcode>`；Windows 上執行 `node examples\memory-plugin-shared\installer\install.mjs`，選項相同。

## 目錄結構

```text
agent-hook-plugin/
├── .claude-plugin/plugin.json   Claude Code manifest
├── hooks/hooks.json             Claude Code hooks
├── .mcp.json                    Claude Code MCP 服務
├── mods/  commands/             Claude Code mod 與斜槓命令
├── .codex-plugin/plugin.json    Codex manifest（指向 hosts/codex/）
├── lib/                         共享庫
│   └── flow/                    所有宿主執行的流程
├── scripts/
│   ├── hook.mjs                 hook 入口：hook.mjs <event> <host>
│   ├── uri-guard.mjs            viking:// 守衛：uri-guard.mjs <host>
│   ├── statusline.mjs           Claude Code 狀態列
│   └── ov-memory-doctor.mjs     體檢
├── servers/mcp-proxy.mjs        MCP 代理
├── skills/                      skill
└── hosts/<host>/                host.mjs、decode.mjs、註冊檔案、fixtures/
```

## 宿主

| 宿主 | 文件 |
|------|------|
| Claude Code | [02-claude-code.md](../../docs/zh/agent-integrations/02-claude-code.md) |
| Codex | [04-codex.md](../../docs/zh/agent-integrations/04-codex.md) |
| Cursor | [12-cursor.md](../../docs/zh/agent-integrations/12-cursor.md) |
| TRAE / TRAE CN | [13-trae.md](../../docs/zh/agent-integrations/13-trae.md) |
| CodeBuddy Code | [20-codebuddy.md](../../docs/zh/agent-integrations/20-codebuddy.md) |
| Qoder CLI | [21-qoder.md](../../docs/zh/agent-integrations/21-qoder.md) |
| GitHub Copilot | [22-copilot.md](../../docs/zh/agent-integrations/22-copilot.md) |
| MiniMax Code | [mcode.md](../../docs/zh/agents/mcode.md) |
| ZCode、Kimi Code、Antigravity | [08-community-plugins.md](../../docs/zh/agent-integrations/08-community-plugins.md) |

各宿主的事件列在能力參考中；如何接入新宿主見 [18-plugin-development.md](../../docs/zh/agent-integrations/18-plugin-development.md)。

## 體檢

```bash
node ~/.openviking/agent-integrations/<client>/scripts/ov-memory-doctor.mjs --offline
```

`<client>` 為 `cursor`、`trae`、`trae-cn`、`zcode`、`copilot`、`mcode` 或 `antigravity`。Kimi Code、CodeBuddy Code 和 Qoder CLI 執行已安裝外掛裡的副本：

```bash
node "${KIMI_CODE_HOME:-$HOME/.kimi-code}/plugins/managed/openviking-memory/agent-integrations/kimicode/scripts/ov-memory-doctor.mjs" --offline
node ~/.openviking/agent-integrations/codebuddy/marketplace/openviking-memory/agent-integrations/codebuddy/scripts/ov-memory-doctor.mjs --offline
node ~/.openviking/agent-integrations/qoder/marketplace/openviking-memory/agent-integrations/qoder/scripts/ov-memory-doctor.mjs --offline
```

去掉 `--offline` 會連帶探測服務端，加 `--json` 輸出機器可讀報告。在會話中，`ov-memory-doctor` skill 會為當前宿主執行體檢。對 Claude Code 和 Codex，已安裝外掛裡的 `scripts/ov-memory-doctor.mjs` 會轉交給 `hosts/claude-code/ov-memory-doctor.mjs` 或 `hosts/codex/ov-memory-doctor.mjs`，宿主取自引數（`claude-code`、`codex`）或執行環境；見各自的文件頁。

## 測試

```bash
node --test examples/memory-plugin-shared/flow.test.mjs examples/memory-plugin-shared/hosts.test.mjs examples/memory-plugin-shared/hook-entry.test.mjs
```
