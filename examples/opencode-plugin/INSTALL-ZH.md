# 安裝 OpenViking OpenCode 統一外掛

這個外掛新增了一個面向 OpenCode 的統一 OpenViking 外掛：

- 面向 memory、resources 和 code context 的 OpenViking MCP 工具
- 持久上下文、session 同步、生命週期邊界 commit、自動 recall

這是倉庫中唯一繼續維護的 OpenCode 外掛示例。這個外掛不要求 agent 使用 `ov` 命令。模型工具由與其他 OpenViking 外掛相同的 stdio MCP proxy 提供。

使用指南：[OpenCode](../../docs/zh/agent-integrations/10-opencode.md)。共同行為（capture 與 commit、recall、會話開場上下文、離線重試、子 agent、壓縮）見[能力參考](../../docs/zh/agent-integrations/16-capability-reference.md)。不支援 OpenCode 1.x：外掛只會在日誌裡寫一行說明，然後什麼都不做。

## 前置條件

需要先準備：

- OpenCode 2.0.15+
- OpenViking HTTP Server
- Node.js 18+
- 如果服務端啟用了認證，需要可用的 OpenViking API Key

建議先啟動 OpenViking：

```bash
openviking-server --config ~/.openviking/ov.conf
```

檢查服務：

```bash
curl http://localhost:1933/health
```

## 安裝方式一：一鍵安裝（推薦）

OpenCode 與其他 OpenViking 外掛共用同一個安裝器。它會詢問要安裝的宿主和 OpenViking 憑據：

```bash
curl -fsSL https://openviking.ai/install | bash
```

Windows 上（Beta）在 PowerShell 中執行：

```powershell
irm https://openviking.ai/install.ps1 | iex
```

安裝器會把外掛作為本地檔案外掛複製到 `~/.config/opencode/plugins/`，把 `openviking` MCP server 條目寫進 `~/.config/opencode/opencode.json`，並配置 `~/.openviking/ovcli.conf`。

## 安裝方式二：釋出包安裝

也可以通過 OpenCode 的 package plugin 機制啟用：

```json
{
  "plugin": ["@openviking/opencode-plugin"]
}
```

OpenCode v2 會在載入時規範化為原生的 `plugins`，無需手工遷移配置。

## 安裝方式三：原始碼安裝

用於開發除錯或 PR 測試。OpenCode 推薦外掛目錄：

```bash
~/.config/opencode/plugins
```

在倉庫根目錄執行：

```bash
node examples/memory-plugin-shared/sync.mjs
mkdir -p ~/.config/opencode/plugins/openviking
cp examples/opencode-plugin/wrappers/openviking.js ~/.config/opencode/plugins/openviking.js
cp examples/opencode-plugin/index.mjs examples/opencode-plugin/package.json ~/.config/opencode/plugins/openviking/
cp -r examples/opencode-plugin/lib ~/.config/opencode/plugins/openviking/
cp -r examples/opencode-plugin/servers ~/.config/opencode/plugins/openviking/
```

`sync.mjs` 會生成 `lib/shared/`，外掛和 MCP 代理都從這裡 import 共享模組。這個目錄不在 git 裡，所以複製前要先執行；之後每次 `git pull` 也要重新執行再複製。

安裝後結構應類似：

```text
~/.config/opencode/plugins/
├── openviking.js
└── openviking/
    ├── index.mjs
    ├── host.mjs
    ├── package.json
    ├── lib/
    └── servers/
```

頂層 `openviking.js` 只負責把 OpenCode 能發現的一級 `.js` 入口轉發到外掛目錄：

```js
export { OpenVikingPlugin, default } from "./openviking/index.mjs"
```

這個 wrapper 只用於上面這種原始碼安裝目錄結構。npm 包安裝會通過 `package.json` 直接載入 `index.mjs`。原始碼安裝請使用 `.js` wrapper；OpenCode 的本地外掛掃描器會發現 JavaScript/TypeScript 外掛檔案。

如果你使用 npm 包方式安裝，也可以將 `examples/opencode-plugin` 作為一個普通 OpenCode 外掛包使用。

## 配置

設定寫在共享的客戶端配置檔案 `~/.openviking/ovcli.conf` 裡，可以放在共享的 `plugin` 段，或放在 `plugin.opencode` 覆蓋段（對 OpenCode 優先生效）：

```json
{
  "url": "http://127.0.0.1:1933",
  "api_key": "your-api-key-here",
  "plugin": {
    "opencode": {
      "enabled": true,
      "mcpEnabled": true,
      "timeoutMs": 30000,
      "repoContext": true,
      "repoContextCacheTtlMs": 60000
    }
  }
}
```

`repoContext` 會把已索引的 `viking://resources/` 倉庫注入 system prompt；`dataDir` 用來修改執行時檔案目錄。其他所有設定、解析順序、身份 header 和 peer 見[客戶端配置](../../docs/zh/configuration/02-client.md)。

推薦通過環境變數提供 API Key，而不是寫進配置檔案：

```bash
export OPENVIKING_API_KEY="your-api-key-here"
```

`OPENVIKING_API_KEY`、`OPENVIKING_ACCOUNT`、`OPENVIKING_USER` 和 `OPENVIKING_PEER_ID` 優先於 `ovcli.conf` 中對應的值。進階場景可以用 `OPENVIKING_CLI_CONFIG_FILE` 指向其他路徑的 `ovcli.conf`。

### 僅 Hooks 模式

如果其他 MCP server 已經提供 OpenViking，可以關閉本外掛附帶的 MCP 註冊，同時保留生命週期 hooks：

```json
{
  "plugin": {
    "opencode": { "mcpEnabled": false }
  }
}
```

repository context、自動 recall、訊息 capture 和生命週期 commit 會繼續工作，也不會新增或覆蓋 OpenCode 的 `mcp.openviking` 配置。

## 驗證

修改外掛或 OpenViking 配置後，需要重啟 OpenCode。

進入新的 OpenCode session 後，可以讓 agent 瀏覽 OpenViking 上下文，或搜尋一個已索引的資源。外掛應暴露 OpenViking MCP server，OpenCode 中的工具名會帶 `openviking_` 字首：

- `openviking_search`、`openviking_find`
- `openviking_read`、`openviking_download`、`openviking_list`、`openviking_tree`、`openviking_grep`、`openviking_glob`
- `openviking_remember`、`openviking_write`、`openviking_edit`、`openviking_add_resource`、`openviking_add_skill`
- `openviking_rm`、`openviking_mv`

工具名以服務端 `tools/list` 返回的清單為準。舊版服務端的刪除工具可能仍叫 `openviking_forget`。驗證連線時可用 `openviking_list` 等只讀工具。

如果行為異常，先執行診斷。它檢查外掛安裝、客戶端配置和服務端連線，併為發現的每個問題給出修復方法；npm 包在 `scripts/` 下帶有同一個指令碼，會話中也可以用 `ov-memory-doctor` skill 執行它：

```bash
node ~/.config/opencode/plugins/openviking/scripts/ov-memory-doctor.mjs
```

執行時檔案記錄外掛日誌和 session 狀態：

```bash
ls ~/.config/opencode/openviking/
tail -n 100 ~/.config/opencode/openviking/openviking-memory.log
```

如果使用本地 server，也確認 OpenViking 可訪問：

```bash
curl http://localhost:1933/health
```

## 可用 MCP 工具

外掛會通過 OpenCode config 註冊 OpenViking stdio MCP proxy。服務端實際返回的 `tools/list` 是最終工具清單；OpenCode 中的工具名帶 `openviking_` 字首。

- 如果 agent 誤用 OpenCode 本地 `read`、`glob`、`grep` 工具訪問 `viking://` URI，外掛會阻止這次本地檔案系統呼叫，並提示改用 MCP 工具。
- `bash` 命令裡帶 `viking://` URI 時照常執行，外掛會在輸出末尾附一段提示，建議改用 MCP 工具；URI 本來就是命令引數時，agent 可以忽略這段提示。

## `openviking_add_resource` 本地文件

`openviking_add_resource` 支援三類輸入：

- 遠端 `http(s)` URL：直接呼叫 `/api/v1/resources`
- 本地檔案路徑：先呼叫 `/api/v1/resources/temp_upload`，再用返回的 `temp_file_id` 新增資源
- `file://` URL：按本地檔案處理

相對路徑會按 OpenCode 當前專案目錄解析。示例：

```text
openviking_add_resource(path="https://example.com/spec.md", to="viking://resources/spec")
openviking_add_resource(path="./docs/notes.md", to="viking://resources/notes.md")
openviking_add_resource(path="file:///home/alice/project/notes.md", description="project notes")
```

當前仍不支援本地目錄自動打 zip 上傳；傳入目錄時會返回明確錯誤。

## 執行時檔案

外掛預設會把執行時檔案寫入：

```bash
~/.config/opencode/openviking/
```

可能包含：

- `openviking-memory.log`
- `openviking-session-state.json`

可以通過 `plugin.opencode` 裡的 `dataDir` 修改這個目錄。

這些是本地執行時檔案，不建議提交到版本庫。

## 故障排查

| 問題 | 排查方向 |
|------|----------|
| 外掛沒有載入 | package 安裝檢查 `~/.config/opencode/opencode.json` 是否包含 `@openviking/opencode-plugin`；原始碼安裝檢查 `~/.config/opencode/plugins/openviking.js` 是否存在 |
| 載入時報找不到 `lib/shared/*.mjs` | 原始碼複製前沒有執行 `sync.mjs`。在倉庫根目錄執行 `node examples/memory-plugin-shared/sync.mjs` 後重新複製 `lib/` |
| MCP tools 連到了錯誤的 server | 檢查 `~/.openviking/ovcli.conf`，或用 `OPENVIKING_*` 環境變數 / `OPENVIKING_CLI_CONFIG_FILE` 指向正確配置 |
| OpenViking 返回 401 / 403 | 檢查 `OPENVIKING_API_KEY`；trusted-mode 部署還要檢查 `OPENVIKING_ACCOUNT` 和 `OPENVIKING_USER` |
| recall 為空 | 確認 OpenViking 中已有 memories/resources，並且 `autoRecall` 為 `true` |
| 本地 `openviking_add_resource` 失敗 | 傳入檔案路徑而不是目錄；目前還不支援自動上傳本地目錄 |
