# OpenViking OpenClaw 外掛運維與開發指南

外掛負責採集、召回、服務端 MCP 工具連線和 peer 身份。OpenClaw 負責原生歷史與壓縮。最低版本為 OpenClaw 2026.8.1；安裝步驟見 [INSTALL-ZH.md](../INSTALL-ZH.md)，完整配置與遷移表見 [配置參考](./openviking-plugin-reference.md)。

## 接入與驗收

```bash
openclaw plugins install clawhub:@openviking/openclaw-plugin
openclaw openviking setup --base-url <URL> --api-key <API_KEY> --json
openclaw gateway restart
openclaw openviking status --json
```

確認 `configured=true`、`slotActive=true`、`health.ok=true`。然後通過有真實發送人的渠道發起一輪對話，檢查上下文中的 `<openviking-context>`，服務端會話中的使用者訊息 peer，以及一次 `openviking__search` 呼叫。觸發壓縮後確認服務端提交，同時 OpenClaw 繼續管理自己的歷史。

setup 會設定 `plugins.entries.openviking.hooks.allowConversationAccess=true`，但保留顯式拒絕。沒有授權時，`before_prompt_build` 不會注入召回，`assemble` 不再補召回。

## 身份與工具

預設 `peer_role=sender`；主人訊息也按傳送人歸屬，助手、工具訊息不帶傳送人 peer。同一人的跨渠道 ID 不自動合併。顯式 `none` 保持共享使用者記憶。`assistant` 的採集與召回使用 agent peer，工具則沒有 agent peer，因為 SDK 連線解析器拿不到 agent ID。

工具直接來自 `/mcp`，名稱為 `openviking__<服務端工具名>`。以宿主即時 schema 為準，不維護外掛工具引數副本。常用工具為 `find`、`search`、`read`、`list`、`remember`、`rule_search`、`session_history`，均帶上述字首。

`openviking__remember` 只確認提交後臺抽取，不保證已經新增記憶。`openviking__session_history` 要顯式傳入注入上下文中的 session。遠端匯入不再自動打包 OpenClaw 本機檔案。

MCP 工具屬於 `bundle-mcp` / `group:plugins`，受宿主 allow/deny、agent 和沙箱策略限制。沒有傳送人的執行和 CLI 後端不可使用該連線。已有 `mcp.servers.openviking` 會被外掛解析器接管，獨立伺服器應另取名稱。

## 生命週期與投遞

`session_start` 對應 flow start；首個 prompt 注入 profile；`before_prompt_build` 召回；`commitTurn` / `afterTurn` 採集；壓縮前後分別觸發 `compactSoon` / `compacted`；重置和非壓縮結束觸發 end。同輪重試複用召回上下文，壓縮後重新注入 profile。

實際釋出的 OpenClaw 2026.8.1 已通過 `commitTurn` 投遞主會話，且不會再呼叫該輪的 `afterTurn`。外掛按收到的回呼採集，不按版本號跳過；獨立 runner 仍用 `afterTurn`。`commitTurn` 只在服務端接收該輪後確認；否則拋錯，由 OpenClaw 把該輪留在 outbox 裡重新投遞。確認丟失時可能重複，不能把 turn ID 當成已實現的服務端去重。

普通提交由服務端會話策略控制，空閒提交需服務端開啟 `memory.session_auto_commit.enabled`。會話結束和壓縮仍主動提交。配置只來自 OpenClaw 配置和外掛原有環境變數，狀態與離線佇列儲存在 OpenClaw 自己的狀態目錄，不與編碼宿主共享。

## 升級與排障

舊託管模式統一按 native 執行；原 trace、執行時 query config、手寫工具和匯入 slash command 均已刪除。舊配置鍵仍接受並提示，不必先刪配置才能啟動。自定義 prompt、skill 應按 MCP schema 更新工具名。

```bash
openclaw openviking status --json
openclaw config get plugins.slots.contextEngine
openclaw logs --follow
```

需要召回細節時，為 Gateway 程序設定 `OPENVIKING_DEBUG=1` 再檢視日誌。無召回先查對話授權、當前 peer 和伺服器響應；無工具先查 requester、後端和宿主工具策略。採集成功但無新記憶時，檢查服務端提交策略和抽取日誌。不要把憑據寫進驗收報告。

## 開發與打包

在外掛目錄執行：

```bash
node ../memory-plugin-shared/sync.mjs
npm ci
npm run typecheck
npm test
npm run build
```

共享 flow 由第一條命令生成到 `shared/`，該目錄不提交（`npm run prepack` 和 `build.sh` 也會生成）。原始碼 ref 安裝由 ov-install 按 `install-manifest.json` 的 `files.sources` 直接下載同一 ref 的 `examples/agent-hook-plugin/lib/`。釋出包必須帶 `dist/`、共享 `.mjs` 模組、清單和 skills；備份安裝路徑還需要完整原始檔清單，見 [package contract](./openviking-install-package-contract.md)。

升級外掛與升級伺服器是兩次獨立操作。回滾時安裝經過驗證的舊外掛版本，恢復對應配置備份並重啟；切換 peer 模式不會自動遷移已抽取記憶。

開啟 debug 後，共享 flow 的診斷日誌位於 `$OPENCLAW_STATE_DIR/openviking/debug.log`（預設 `~/.openclaw/openviking/debug.log`）；同時檢查 Gateway 日誌中的外掛提示。
