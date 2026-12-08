# OpenClaw

> **推薦通過 [OpenViking 閘道器](../guides/15-gateway.md) 接入。** 關掉下面的外掛，把模型的 Base URL 指向閘道器、API Key 換成閘道器金鑰，閘道器會為新使用者訊息召回上下文並儲存對話。[上游](../gateway/07-upstreams.md#upstreams)要自帶服務商 API Key，訂閱登入無法走閘道器。配置見[把客戶端接入 OpenViking 閘道器](../gateway/03-connect-clients.md#openclaw-and-hermes)，從零開始見[閘道器快速上手](../gateway/02-quickstart.md)，兩種方式的取捨見[閘道器還是外掛](../guides/15-gateway.md#gateway-or-plugin)，官網介紹見 [openviking.ai/gateway](https://openviking.ai/gateway)。

為 [OpenClaw](https://github.com/openclaw/openclaw) 新增持久上下文。安裝完成後，OpenClaw 會自動儲存對話中的有用上下文，並在每次回覆前召回相關上下文。

原始碼：[examples/openclaw-plugin](https://github.com/volcengine/OpenViking/tree/main/examples/openclaw-plugin)

## 前置條件

| 元件 | 版本要求 |
| --- | --- |
| Node.js | >= 22 |
| OpenClaw | >= 2026.8.1 |

外掛需要連線到一個正在執行的 OpenViking 服務——參見 [部署指南](../guides/03-deployment.md)。

<details>
<summary><b>從舊版 <code>memory-openviking</code> 升級？</b></summary>

舊外掛不相容，請先清理：

```bash
curl -fsSL https://raw.githubusercontent.com/volcengine/OpenViking/main/examples/openclaw-plugin/upgrade_scripts/cleanup-memory-openviking.sh -o cleanup-memory-openviking.sh
bash cleanup-memory-openviking.sh
```

</details>

## 安裝

```bash
openclaw plugins install clawhub:@openviking/openclaw-plugin
openclaw openviking setup --base-url https://openviking.example.com --api-key sk-xxx --json
openclaw gateway restart
```

`setup` 嚮導寫入配置並激活外掛。安裝完成後開始對話——OpenClaw 會自動採集和召回上下文。

<details>
<summary><b>備用方案：通過 <code>ov-install</code> 安裝</b></summary>

當 ClawHub 不可用時：

```bash
npm install -g openclaw-openviking-setup-helper
ov-install --base-url https://openviking.example.com
```

常用引數：

| 引數 | 含義 |
| --- | --- |
| `--workdir PATH` | OpenClaw 資料目錄（預設 `~/.openclaw`） |
| `--plugin-version=VER` | 插件版本：npm 版本、dist-tag 或 Git ref |
| `--base-url URL` | OpenViking 服務地址 |
| `--api-key KEY` | OpenViking API Key |
| `--peer-role ROLE` | 上下文歸屬：`none`、`assistant` 或 `sender` |
| `--uninstall` | 解除安裝外掛 |

完整引數列表見 [安裝指南](https://github.com/volcengine/OpenViking/blob/main/examples/openclaw-plugin/INSTALL.md)。

</details>

## 選擇上下文歸屬

`peer_role` 決定對話關聯誰的上下文。peer 用於組織同一已認證 OpenViking 使用者內的上下文，不是不同使用者之間的授權邊界。

| 值 | 上下文路徑 | 行為 |
| --- | --- | --- |
| `sender`（預設） | `viking://user/<user_id>/peers/<sender_id>/memories/...` | 使用者訊息帶傳送者的 peer；助手和工具訊息不帶。召回和工具使用當前傳送者身份。 |
| `assistant` | `viking://user/<user_id>/peers/<assistant_id>/memories/...` | 助手訊息和自動召回使用 agent peer。OpenClaw 的連線解析器不提供 agent ID，所以 MCP 工具不帶 agent peer。 |
| `none` | `viking://user/<user_id>/memories/...` | 不附加 peer。升級保留顯式配置的 `none`。 |

例如：

```bash
openclaw openviking setup --base-url https://openviking.example.com --api-key sk-xxx --peer-role sender --json
```

舊值 `person` 仍作為 `sender` 的別名相容；新配置使用 `sender`。`peer_prefix` 僅在 `peer_role` 為 `assistant` 時生效：為由 agent ID 得到的 peer ID 新增字首；sender 的 peer ID 不加字首。切換歸屬不會搬遷已有上下文。

`sender` 模式下，主人的訊息和其他傳送者一樣使用自己的傳送者 ID。同一個人在不同渠道可能擁有不同 ID：一個渠道 peer 下的上下文不會被另一個渠道召回。召回始終包含使用者共享根目錄，外掛不合並跨渠道身份。

## 自動行為

OpenClaw 使用共享 OpenViking flow 處理召回、profile、採集、提交和離線佇列。對話歷史和壓縮繼續由 OpenClaw 管理。

- **提問前：** `before_prompt_build` 通過 `prependContext` 新增 `<openviking-context>`。首次提問包含使用者 profile 和目錄；某個 peer 首次出現時補充其 profile。OpenClaw 為重試重建本輪提示詞時，外掛複用同一上下文塊。壓縮後可重新注入 profile 上下文。
- **每輪結束後：** 將新訊息傳送到 OpenViking 會話。受支援的 OpenClaw 宿主通過 `commitTurn` 投遞已接納的輪次；獨立 runner 仍可使用 `afterTurn`。`commitTurn` 的輪次只在服務端接收後確認，否則 OpenClaw 把它留在 outbox 裡重新投遞。投遞為至少一次：確認丟失可能產生重複訊息，即使輪次 ID 穩定也一樣。
- **會話中：** 服務端按會話的 token 閾值和空閒策略提交。外掛也在壓縮前、重置和會話結束時提交。空閒提交需要服務端開啟 `memory.session_auto_commit.enabled`；見[捕獲與提交](./16-capability-reference.md#捕獲與提交)。
- **服務不可用時：** 召回不注入上下文；`commitTurn` 投遞的輪次留在 OpenClaw 的 outbox 裡，直到服務端接收；獨立 runner 經 `afterTurn` 的寫入進入外掛自己的離線佇列，在會話開始時重放。

自動召回需要 `plugins.entries.openviking.hooks.allowConversationAccess`，setup 會寫入該授權。手工配置缺少授權時，重新執行 setup；`assemble()` 不再提供召回回退路徑。

外掛保留 `contextEngine` 槽位以接收可靠的輪次投遞。`assemble()` 原樣返回宿主訊息，`compact()` 委託 OpenClaw。已儲存的會話歷史通過 `openviking__session_history` 讀取；外掛不再用 OpenViking 歸檔重建模型歷史。

## 工具

OpenClaw 直接連線服務端 `/mcp`，工具名和引數由服務端提供，例如 `openviking__search`、`openviking__read`、`openviking__remember`、`openviking__add_skill` 和 `openviking__session_history`。工具列表包含寫入和刪除能力；通過 OpenClaw 的 `tools.deny` 或 `mcp.servers.openviking.toolFilter` 選擇工具。

只有 OpenClaw 提供帶傳送者 ID 的請求者時才有工具。沒有傳送者的執行（包括定時任務、心跳和子代理）以及 CLI 後端沒有 OpenViking MCP 工具；自動召回和採集仍按外掛的生命週期設定執行。

`add_resource` 的本地檔案和目錄打包已移除。仍可使用遠端 URL 和服務端上傳流程；僅提供本地路徑不會上傳客戶端檔案。

## 升級說明

- 更新外掛前先升級到 **OpenClaw 2026.8.1 或更高版本**。新裝和未設定的 `peer_role` 預設使用 `sender`；顯式設定的 `none` 保持不變。
- 將提示詞和 skill 中的舊工具名改為服務端 MCP 名稱。例如，用 `openviking__search` 檢索、`openviking__remember` 顯式儲存、`openviking__session_history` 讀取已存會話。舊工具列表及 `/add-resource`、`/add-skill`、`/ov-search` 命令已刪除。
- `contextManagementMode=openviking` 仍可解析，但按 OpenClaw 原生歷史和壓縮執行，並給出遷移提示。`commitTokenThresholdRatio`、`commitRetentionMode` 和 `commitKeepRecentCount` 不再控制提交，改用服務端會話策略。
- `enabledTools`、`disabledTools` 和 `enableAddResourceTool` 已退役，改用上述宿主工具控制項。外掛解析器會接管已有的 `mcp.servers.openviking` 同名伺服器；自行配置過該條目的使用者應檢查它。
- `/ov-recall-trace`、`/ov-query-config`、`ov_recall_trace` 和 `/api/openviking/recall-traces*` 已刪除。`runtimeQueryConfigPath` 檔案中的覆蓋不再生效，排查使用 `debug` 日誌。
- `recallTargetTypes`、`recallResources`、`recallMaxInjectedChars`、`ingestReplyAssist*`、`agentExperience`、`traceRecall*`、`runtimeQueryConfigPath`、`targetUri` 和 `logFindRequests` 也已退役。舊配置鍵保留解析並給出提示，確保已有配置可以載入。
- 已有 OpenViking 會話 ID 保持不變；升級前等待在 OpenClaw outbox 中的輪次仍會交給新的 `commitTurn`。

## 驗證

```bash
openclaw openviking status
```

一鍵檢查外掛註冊、服務端連通性和版本相容性。追加 `--json` 獲取機器可讀結果。

<details>
<summary><b>手動驗證</b></summary>

確認外掛佔用了 `contextEngine` 槽位：

```bash
openclaw config get plugins.slots.contextEngine
# 期望輸出：openviking
```

先按 HEALTHCHECK.md 啟用 Gateway 的 `/v1/responses` 端點，再從 OpenViking 原始碼目錄執行全鏈路檢查。該命令會發起真實模型請求並寫入測試對話：

```bash
python examples/openclaw-plugin/health_check_tools/ov-healthcheck.py
```

詳見 [HEALTHCHECK.md](https://github.com/volcengine/OpenViking/blob/main/examples/openclaw-plugin/health_check_tools/HEALTHCHECK.md)。

</details>

<details>
<summary><b>配置</b></summary>

外掛配置位於 `plugins.entries.openviking.config`，通常 setup 已經寫好。

| 引數 | 預設值 | 含義 |
| --- | --- | --- |
| `baseUrl` | `http://127.0.0.1:1933` | OpenViking 服務端點 |
| `apiKey` | 空 | OpenViking API Key |
| `peer_role` | `sender` | `none`、`assistant` 或 `sender`；舊值 `person` 作為 `sender` 的別名相容 |
| `peer_prefix` | 空 | agent peer ID 的可選字首；僅在 `peer_role` 為 `assistant` 時使用 |
| `autoRecallTimeoutMs` | `15000` | 整個 auto-recall 流程的外層超時（毫秒）；本地嵌入硬體較慢時可調大（取值範圍 1000–300000） |

```bash
openclaw config set plugins.entries.openviking.config.baseUrl https://openviking.example.com
openclaw config set plugins.entries.openviking.config.apiKey your-api-key
```

</details>

## 解除安裝

```bash
curl -fsSL https://raw.githubusercontent.com/volcengine/OpenViking/main/examples/openclaw-plugin/upgrade_scripts/uninstall-openclaw-plugin.sh -o uninstall-openviking.sh
bash uninstall-openviking.sh
```

## 參見

- [整合能力參考](./16-capability-reference.md)
- [完整安裝指南](https://github.com/volcengine/OpenViking/blob/main/examples/openclaw-plugin/INSTALL.md) — 所有安裝路徑與引數
- [外掛設計說明](https://github.com/volcengine/OpenViking/blob/main/examples/openclaw-plugin/README.md) — 架構、身份與路由、hook 生命週期
- [Agent 操作指南](https://github.com/volcengine/OpenViking/blob/main/examples/openclaw-plugin/INSTALL-AGENT.md) — 給代使用者執行安裝的 agent 看
