# OpenViking for OpenClaw

OpenViking 為 OpenClaw 提供自動記憶召回、對話採集和服務端 MCP 工具。對話歷史與壓縮由 OpenClaw 管理。要求 **OpenClaw 2026.8.1 或更高版本**，以及 與宿主相容的 Node.js（OpenClaw 2026.8.1 要求 22.22.3+）。

## 快速開始

```bash
openclaw plugins install clawhub:@openviking/openclaw-plugin
openclaw openviking setup --base-url http://my-server:1933 --api-key <API_KEY> --json
openclaw gateway restart
openclaw openviking status --json
```

setup 會選擇 `openviking` context-engine 槽位，併為自動召回授予對話訪問許可權。如果已有顯式拒絕，setup 會保留它；自動召回需要 `plugins.entries.openviking.hooks.allowConversationAccess: true`。服務端需要提前啟動，詳見 [安裝指南](./INSTALL-ZH.md)。

## 工作方式

| 時機 | 行為 |
| --- | --- |
| 回覆之前 | 共享 flow 通過 `before_prompt_build` 召回記憶、資源和 profile。同一輪重建提示詞時複用已得到的上下文。 |
| 一輪結束 | 主會話的 `commitTurn`，或獨立 runner 的 `afterTurn`，將新增訊息發給 OpenViking 會話。 |
| 壓縮、重置、會話結束之前 | 提交待處理訊息；OpenClaw 繼續負責自己的歷史組裝與壓縮。 |
| 模型主動用工具 | OpenClaw 使用當前請求者的身份連線服務端 `/mcp`。 |

服務端按會話策略觸發抽取。空閒提交需要服務端開啟 `memory.session_auto_commit.enabled`。`openviking__remember` 成功表示已提交後臺抽取，不代表新記憶已經生成。

`commitTurn` 只在服務端接收該輪後確認；否則拋錯，由 OpenClaw 把該輪留在 outbox 裡重新投遞。投遞保證為至少一次：確認丟失時可能重複訊息，穩定的 turn ID 不代表服務端已經支援去重。

## 工具

工具名稱、引數和可用範圍由當前服務端決定，常見工具包括：

| 工具 | 用途 |
| --- | --- |
| `openviking__find`、`openviking__search` | 檢索記憶、資源、技能。 |
| `openviking__read`、`openviking__list` | 讀取精確 `viking://` URI、瀏覽目錄。 |
| `openviking__remember` | 將明確的事實、偏好提交給記憶抽取。 |
| `openviking__session_history` | 查詢、讀取原始會話訊息；需要顯式提供 session。 |
| `openviking__add_resource`、`openviking__add_skill` | 按服務端支援的來源匯入資源、技能。 |

要檢查當前任務適用的規則，請按 [`openviking-rule-search` 技能](./skills/openviking-rule-search/SKILL.md) 的指引，使用已獲授權的 Python SDK 或可信 HTTP 客戶端，以當前請求者的身份訪問同一服務端。僅靠內建 MCP 無法檢查規則。

呼叫時以宿主展示的 schema 為準。外掛不再打包上傳本地檔案，遠端服務不能直接讀取 OpenClaw 所在機器的路徑。

工具策略分類是 `bundle-mcp`，也屬於 `group:plugins`。使用 OpenClaw 的 `tools.deny` 或 `mcp.servers.openviking.toolFilter` 限制工具；沙箱策略還會額外過濾。沒有傳送人的合成執行和 CLI 後端拿不到這組按請求者連線的工具。

## 身份與配置

`peer_role` 預設是 `sender`：使用者訊息歸屬於傳送人，主人自己的訊息同樣處理；助手和工具訊息不帶傳送人 peer。自動召回包含使用者共享記憶和當前傳送人的記憶。不同渠道的傳送人 ID 不會自動合併，主人在不同渠道的 peer 記憶也相互獨立。

顯式配置的 `none` 保留。`assistant` 模式的召回和採集繼續使用 agent peer 及可選 `peer_prefix`，但 MCP 工具不帶 agent peer，因為連線解析器拿不到 agent ID。切換模式不會遷移已有記憶。

配置仍來自 `openclaw.json` 和外掛原有環境變數，不讀取共享 `ovcli.conf` 的 plugin 配置或工作區覆蓋。採集狀態、離線佇列位於 OpenClaw 狀態目錄，與編碼宿主的外掛隔離。

訊息和工具請求發往配置的 OpenViking 服務端，後續模型處理由服務端配置決定。API key、租戶身份通過請求頭傳遞；推薦使用 SecretRef，勿將憑據寫進日誌或報告。

## 升級

升級前閱讀[遷移參考](./docs/openviking-plugin-reference.md#upgrade-from-the-legacy-plugin)。託管上下文、外掛手寫工具、召回 trace、執行時查詢覆蓋已經刪除。舊 `contextManagementMode: "openviking"` 仍可解析，會提示並按 native 執行。

如果已有獨立的 `mcp.servers.openviking` 條目，外掛解析器會接管這個名字；請先給獨立伺服器改名。

## 文件

- [安裝、升級、解除安裝](./INSTALL-ZH.md)
- [Agent 安裝指南](./INSTALL-AGENT.md)
- [配置與遷移](./docs/openviking-plugin-reference.md)
- [運維與開發](./docs/openviking-openclaw-plugin-guide.md)
- [MCP 與 Gateway RPC](./docs/openviking-websocket-rpc-api.md)

開啟 debug 後，共享 flow 的診斷日誌位於 `$OPENCLAW_STATE_DIR/openviking/debug.log`（預設 `~/.openclaw/openviking/debug.log`）；同時檢查 Gateway 日誌中的外掛提示。
