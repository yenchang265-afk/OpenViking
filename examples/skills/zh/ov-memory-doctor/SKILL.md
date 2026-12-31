---
name: ov-memory-doctor
description: >
  診斷並修復本機的 OpenViking 上下文整合：檢查安裝（外掛是否啟用、鉤子、MCP 伺服器、技能）、客戶端配置（ovcli.conf / ov.conf / OPENVIKING_* 環境變數）及與 OpenViking 伺服器的連線（可達性、401/403、/mcp）。凡是 OpenViking “不工作”時都適用：沒有 <openviking-context> 塊、召回為空、採集的訊息未寫入、OpenViking MCP 工具缺失或呼叫失敗、出現 401/403、狀態列顯示離線。剛安裝或更新整合、切換伺服器或金鑰後，或使用者詢問整合狀態時，也使用本技能。觸發詞：“memory not working”、“context not injected”、“check OpenViking”、“plugin status”、“記憶沒生效”、“上下文沒注入”、“外掛狀態”、“連不上 OpenViking”、“recall 為空”、“401”。
allowed-tools: Bash(node *ov-memory-doctor.mjs*)
---

# OpenViking 上下文整合診斷

本技能用於排查 Claude Code、Codex、Cursor、TRAE、TRAE CN、ZCode、Antigravity、Kimi Code、CodeBuddy Code、Qoder CLI、GitHub Copilot、MiniMax Code、OpenCode、pi 和 DeepSeek Harness 中的 OpenViking 上下文整合問題。使用者機器上有三類故障容易悄無聲息地發生：

- **安裝**：檢查宿主載入的外掛（Claude Code、Codex、Antigravity、Kimi Code、CodeBuddy Code、Qoder CLI、OpenCode、pi、DeepSeek Harness），或安裝器寫入宿主配置的鉤子與 MCP 伺服器（Cursor、TRAE、ZCode、GitHub Copilot、MiniMax Code）；同時檢查隨附的執行時和技能。安裝出錯時，整合根本不會執行，也不會留下日誌。
- **配置**：`~/.openviking/ovcli.conf`、`~/.openviking/ov.conf` 與 `OPENVIKING_*` 環境變數的取值優先順序從高到低為：環境變數 → ovcli.conf → ov.conf → 預設值。檔案格式錯誤等同於“沒有配置”，整合會靜默回退到 `http://127.0.0.1:1933` 且不使用金鑰（Claude Code 則會自行停用整合）；意外殘留的環境變數也會靜默覆蓋檔案配置。
- **連線**：自建伺服器的 `/health` 即使收到錯誤金鑰也會返回 200，看似連線正常，實際請求卻全部返回 401。OpenViking Cloud 的閘道器連 `/health` 和 `/ready` 也要求認證，因此相同的探測不帶金鑰會返回 401，不能據此判斷 URL 是否正確。

如果配置最終解析出的 URL 指向迴環地址，伺服器就在本機執行，診斷報告會增加 **Server health** 一節，檢查是否有程序監聽埠、`ov.conf` 中是否含有會導致伺服器拒絕啟動的外掛專用配置項，以及 `GET /ready` 返回的各子系統自檢結果。如果伺服器在遠端，服務端健康檢查只探測 `/ready`。其餘服務端問題使用 `openviking-server doctor` 檢查，須在伺服器自己的 Python 環境中執行。

## 步驟 1：執行診斷工具

根據當前會話所在的宿主，只執行對應的一條命令：

| 宿主 | 命令 |
|---|---|
| Claude Code、Codex、OpenCode、pi、DeepSeek Harness | `node <directory of this skill>/../../scripts/ov-memory-doctor.mjs` |
| Cursor | `node ~/.openviking/agent-integrations/cursor/scripts/ov-memory-doctor.mjs` |
| TRAE | `node ~/.openviking/agent-integrations/trae/scripts/ov-memory-doctor.mjs` |
| TRAE CN | `node ~/.openviking/agent-integrations/trae-cn/scripts/ov-memory-doctor.mjs` |
| ZCode | `node ~/.openviking/agent-integrations/zcode/scripts/ov-memory-doctor.mjs` |
| Antigravity | `node ~/.openviking/agent-integrations/antigravity/scripts/ov-memory-doctor.mjs` |
| GitHub Copilot | `node ~/.openviking/agent-integrations/copilot/scripts/ov-memory-doctor.mjs` |
| MiniMax Code | `node ~/.openviking/agent-integrations/mcode/scripts/ov-memory-doctor.mjs` |
| Kimi Code | `node "${KIMI_CODE_HOME:-$HOME/.kimi-code}/plugins/managed/openviking-memory/agent-integrations/kimicode/scripts/ov-memory-doctor.mjs"` |
| CodeBuddy Code | `node ~/.openviking/agent-integrations/codebuddy/marketplace/openviking-memory/agent-integrations/codebuddy/scripts/ov-memory-doctor.mjs` |
| Qoder CLI | `node ~/.openviking/agent-integrations/qoder/marketplace/openviking-memory/agent-integrations/qoder/scripts/ov-memory-doctor.mjs` |

在表格首行列出的宿主中，診斷工具與本技能隨同一個外掛分發；指令碼位於本技能目錄向上兩級的 `scripts/` 下。在 Claude Code 和 Codex 中，指令碼會通過環境識別宿主，並轉交給該宿主專用的診斷工具（若識別成別的客戶端，用 `claude-code` 或 `codex` 作為第一個引數）。如果設定了 `OPENVIKING_HOME`，原本位於 `~/.openviking` 下的副本改為放在該目錄下。可選引數：`--json`（機器可讀輸出）、`--offline`（跳過網路探測）、`--timeout <ms>`（每次探測的超時，預設 5000 毫秒）、`--no-color`（關閉顏色）。

報告包括 Environment（環境）、Plugin install（外掛安裝）、Configuration（配置）、Workspace（工作區）、Connection（連線）、Server health（伺服器健康狀況）、Recent activity（近期活動）等部分。Summary（彙總）列出所有 ✗/⚠ 項及對應修復方法。先讀完整份報告再動手：一個根因通常會在多處出現，例如金鑰錯誤會同時導致 “api key rejected” 和 “system/status → 401”。

報告從不完整列印 API 金鑰。三段式金鑰顯示為 `account=<a> user=<u> secret=abcd…wxyz`（前兩段是經 base64url 編碼的身份，解碼後可看出金鑰所宣告的帳號和使用者）。其他格式顯示為 `abcd…wxyz (N chars, unsupported format)`。向用戶展示任何結果時都要保留這種遮蔽方式。

## 步驟 2：根據診斷結果定位原因

從上到下處理：先修復第一個 ✗，重新執行診斷後，再看下一項。只有 Claude Code 或 Codex 會報告的問題見 [reference.md](reference.md) 中對應宿主的章節。

| 診斷工具輸出 | 含義 | 處理方法 |
|---|---|---|
| `plugin files missing` / `the shared runtime is not assembled beside this integration` | 安裝不完整或中斷；第一個鉤子因模組缺失而退出，宿主不報錯 | 重新執行安裝器：Windows 在 PowerShell 中執行 `& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --harness <client>`；其他系統執行 `curl -fsSL https://openviking.ai/install \| bash -s -- --harness <client>`。 |
| `<hooks file> not found` / `has no OpenViking hooks` | 從未為此宿主安裝整合，或宿主配置被重寫後丟失了 OpenViking 條目 | 為此宿主重新執行安裝器。 |
| `<hooks file> cannot be parsed` | 宿主配置不是有效的 JSON；安裝器拒絕覆蓋無法讀取的檔案 | 與使用者一起修復 JSON，再重新執行安裝器。 |
| `an installed hook names a script that is not on disk` / `the MCP server points at a proxy that is not on disk` | 安裝後執行時目錄被移動或刪除 | 重新執行安裝器。 |
| `<host> has not loaded this plugin` | 外掛已部署到磁碟，但宿主未將其列為已安裝且啟用。CodeBuddy Code、Qoder CLI：安裝時宿主 CLI 不在 PATH 中，或外掛已在宿主中解除安裝或停用。Kimi Code：`plugins/installed.json` 中的外掛條目缺失或被停用 | 如已停用，在宿主中重新啟用；安裝器會保留停用選擇。否則重新執行安裝器；對於 CodeBuddy Code 和 Qoder CLI，確保宿主 CLI 在 PATH 中。 |
| `OpenCode does not load this plugin` / `loads a plugin that is not on disk` | OpenCode 既沒有 `plugins/openviking.js` 包裝指令碼，配置的外掛列表中也沒有 `@openviking/opencode-plugin`，或包裝指令碼指向不存在的目錄 | 使用 `--harness opencode` 重新執行安裝器。 |
| `OpenCode loads this plugin twice` | 檔案包裝指令碼和 npm 包都已註冊，導致所有操作執行兩次 | 從外掛列表中移除 `@openviking/opencode-plugin`，或重新執行安裝器。 |
| `the extension is not installed where pi discovers it` / `the MCP client dependency is not installed` | pi：`~/.pi/agent/extensions/openviking` 下沒有擴充套件，或其 `node_modules` 不完整；後一種情況下 pi 完全無法載入擴充套件 | 使用 `--harness pi` 重新執行安裝器，或執行診斷結果給出的 `npm ci` 命令。 |
| `pi's settings turn this extension off` | pi 的使用者或專案 `settings.json` 中有停用擴充套件的 `-` 覆蓋項；在 `pi config` 中關閉擴充套件時就會寫入該項 | 在 `pi config` 中重新啟用。 |
| `no DeepSeek Harness profile … has the plugin` / `installed in profile <p> but turned off` / `enables the plugin but has no copy of it` | DeepSeek Harness 按配置檔（profile）載入外掛：當前會話的配置檔沒有該外掛，或其 Plugins 頁面已關閉外掛 | 執行診斷結果給出的 `dsh plugin --profile <p> add` 命令，或在 Plugins 頁面啟用外掛。 |
| `no config outside profile <p>'s cordis.patch.yml` | DeepSeek Harness：連線設定在配置檔的補丁檔案中，而診斷工具不讀該檔案，因此連線檢查的目標伺服器可能與外掛實際使用的不同 | 核對該檔案中的 `endpoint` 和 `apiKey`，或將連線設定遷移到 `~/.openviking/ovcli.conf`。 |
| `ZCode's hook runner is off` | `~/.zcode/cli/config.json` 中的 `hooks.enabled` 不是 `true`，因此所有鉤子都不會觸發 | 重新執行安裝器，或設定 `hooks.enabled = true`。 |
| `MiniMax Code's user hooks are off` | `${MINIMAX_DATA_DIR:-~/.minimax}/hooks.json` 的頂層 `enabled` 不是 `true`，因此所有鉤子都不會觸發 | 重新執行安裝器，或在該檔案中設定 `"enabled": true`。 |
| `no 'openviking' MCP server` / `<mcp file> not found` | 鉤子可能正常，但未接入 OpenViking MCP 工具 | 重新執行安裝器。 |
| `the installer wrote no MCP server`（提示） | Antigravity 的 `~/.gemini/config/mcp_config.json` 中原本就有 `openviking` 伺服器，安裝器保留了它，沒有再寫入第二個 | 無須修復；此時 MCP 診斷針對原有伺服器，而非外掛。 |
| `the MCP server is tagged for <other client>` | 代理以另一個客戶端的名稱讀取配置 | 為此宿主重新執行安裝器。 |
| `skills missing from …` | 技能已被移除，或安裝器保留了不是它建立的同名目錄 | 重新執行安裝器；如果使用者同意，先將非安裝器管理的目錄移到別處。 |
| `this copy was installed for <other client>` | 執行的是為另一個宿主安裝的診斷工具副本 | 使用步驟 1 中當前宿主對應的命令。 |
| `ovcli.conf cannot be parsed` / `no usable config` | 如有尾隨逗號或註釋，檔案會被視為不存在，轉而使用 localhost 預設值 | 修復 JSON。新機器上建立 `~/.openviking/ovcli.conf`，填寫 `url` 和 `api_key`，並設定 `chmod 600`。 |
| `node is not on PATH` / node < 18 | 鉤子和 MCP 伺服器要執行 `node`；從圖形介面啟動宿主時，環境中常常缺少 nvm/volta 提供的命令入口 | 確保啟動宿主的環境中能通過 PATH 找到 node。 |
| `server unreachable`（refused / dns / timeout / tls） | URL 或埠錯誤、服務停機、DNS/VPN 問題或私有 CA 問題 | 對比 `curl -sS <url>/health` 的結果；curl 正常而診斷工具失敗，說明問題在代理或 CA（見步驟 3）。 |
| `base URL ends with /api/v1` 或 `/mcp`、缺少協議、`GET /health → 404` | URL 格式錯誤；Cloud 需要 `/openviking` 字首 | 將 `url` 修正為 API 根地址。 |
| `/health is authenticated at this deployment`（提示）/ `api key rejected on /health → 401` | OpenViking Cloud 閘道器對 `/health` 和 `/ready` 都執行認證 | 提示行無須修復；✗ 表示閘道器拒絕此金鑰，須使用為該部署簽發的金鑰。 |
| `api key rejected`，隨後出現 `system/status → 401 Invalid API Key` | 金鑰無效、已吊銷或屬於另一個部署 | 重新簽發金鑰；確認沒有其他設定覆蓋 ovcli.conf（檢查 Configuration 一節的 “← env”）。 |
| `using the ROOT api key` / `403 ROOT API keys cannot access tenant-scoped data APIs` | `api_key` 回退到了 `ov.conf server.root_api_key`，或配置中貼上的是 root 金鑰 | 使用使用者或管理員金鑰。 |
| `server is in trusted mode and needs account + user` | 伺服器通過請求頭確定身份 | 在 ovcli.conf 中設定 `account` 和 `user`。 |
| `configured account/user differ from the key's identity` / `plugin auth mode 'trusted' differs from the server's 'api_key'` | 在 `api_key` 模式下，伺服器忽略身份請求頭；資料寫在金鑰對應的身份下 | 移除這些身份配置（或設定 `OPENVIKING_AUTH_MODE=api_key`），或使用與目標身份對應的金鑰。 |
| `request/capture timeout exceeds the hook budget` | 宿主在請求完成前就終止了鉤子 | 調低診斷結果指出的超時值（`OPENVIKING_TIMEOUT_MS`、`OPENVIKING_RECALL_TIMEOUT_MS`、`OPENVIKING_CAPTURE_TIMEOUT_MS`）。 |
| `POST /mcp tools/list → 404/406/502/504`，但 /health 正常 | 反向代理未轉發 `/mcp`、改寫了 `Accept` 或緩衝了 SSE | 修復代理配置（`proxy_buffering off`、轉發 `/mcp`、透傳 `Authorization`）。 |
| `proxy variables set`，且 curl 正常但鉤子失敗 | Node 的 fetch 忽略 `HTTP(S)_PROXY`；未處理 CA | 在啟動宿主的環境中設定 `NODE_USE_ENV_PROXY=1` 或 `NODE_EXTRA_CA_CERTS=<ca.pem>`。 |
| `MCP proxy last started against <other url>` | 代理是常駐程序；更改 URL 後重啟才會生效 | 重啟宿主。 |
| `one or more injection paths are switched off` | 設定了 `OPENVIKING_AUTO_RECALL=0` / `OPENVIKING_AUTO_CAPTURE=0`，或相應的 `plugin.<client>` 配置 | 如果不是使用者有意停用，重新啟用。 |
| `no hook state … yet` / `no hook log … debug is on but no hook has run` | 宿主根本沒有啟動鉤子 | 排查安裝、註冊或 node，而不是伺服器。 |
| `no session has ever captured a turn` | Stop 鉤子運行了，但寫入失敗 | 先修復 Connection 一節的問題；失敗的寫入會進入佇列，下次會話啟動時重放。 |
| `ov.conf has a top-level '<harness>' block` / `server.url is rejected` | 伺服器配置中混入外掛專用配置項；下次重啟時伺服器會拒絕啟動 | 將這些配置移入 ovcli.conf（`plugin.<client>`、`url`），並從 ov.conf 中刪除。 |
| `nothing listens on port … — the server is not running` | 伺服器已停機或從未啟動 | 使用 `openviking-server` 啟動（首次執行先執行 `openviking-server init`）。重啟使用者執行的伺服器前必須詢問。 |
| `/ready: embedding → error …` | 執行中的伺服器無法呼叫嵌入模型提供方：召回查不到內容，提交也提取不出內容 | 修復 ov.conf 中的 `embedding.*` 並重啟；`openviking-server doctor` 會列印提供方的響應。 |
| `/ready: vectordb → …` / `/ready: agfs → …` | 儲存故障：磁碟已滿、兩個伺服器共用一個工作區，或索引損壞 | 查伺服器日誌；停止重複例項；釋放磁碟空間。 |
| `server is still initializing (503 /ready)` | 首次啟動正在下載本地嵌入模型，或初始化較慢 | 等待後重新執行診斷；若一直未完成，檢視伺服器日誌。 |
| `docker container is up but has no ov.conf` | 官方映象啟動時未掛載配置（所有請求都返回 503） | 將 `~/.openviking` 掛載到 `/app/.openviking`，或執行 `docker exec -it openviking openviking-server init`。 |

更多症狀、準確的報錯原文、各元件的位置及各宿主的注意事項見 [reference.md](reference.md)。

## 步驟 3：有針對性地核驗（僅在報告不能明確定位時）

**確認鉤子是否實際執行。** 在啟動宿主的環境中設定 `OPENVIKING_DEBUG=1`，完成一輪對話，再檢視 `~/.openviking/logs/<client>-hooks.log`（Claude Code 的日誌名為 `cc-hooks.log`；格式為 JSONL；用 grep 查詢 `"error"`）。一輪完整對話後日志仍不存在或沒有變化，說明宿主未啟動鉤子。MiniMax Code 僅向鉤子傳遞固定的一組環境變數，`OPENVIKING_DEBUG` 不會傳入；請改在 `ovcli.conf` 的 `plugin.mcode` 下設定 `"debug": true`。OpenCode、pi 和 DeepSeek Harness 在宿主程序內執行，沒有鉤子日誌；Recent activity 一節會給出各自實際寫入的日誌。

**手動驗證金鑰和身份。** `Bearer` 區分大小寫，後面必須恰好有一個空格：

```bash
URL=<url>; KEY=<key>
curl -sS "$URL/health"                                  # 檢查可達性、版本、auth_mode（Cloud 返回 401：閘道器對 /health 實施認證）
curl -sS -H "Authorization: Bearer $KEY" "$URL/health"  # 返回 200 但沒有 account_id/user_id/role ⇒ 金鑰無效
curl -sS -w '\n%{http_code}\n' -H "Authorization: Bearer $KEY" "$URL/api/v1/system/status"  # 檢查實際的 401/403
```

**直接驗證 `/mcp`。** 該介面無狀態，無須先發 initialize：

```bash
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$URL/mcp" \
  -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  -H "Authorization: Bearer $KEY" -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

**確認採集的訊息已寫入。** OpenViking 的會話 ID 是在宿主自己的會話 ID 前加上對應字首（`cc-` Claude Code、`cx-` Codex、`cu-` Cursor、`tr-` TRAE、`trcn-` TRAE CN、`zc-` ZCode、`ag-` Antigravity、`kc-` Kimi Code、`cb-` CodeBuddy Code、`qd-` Qoder CLI、`cp-` GitHub Copilot、`mc-` MiniMax Code）。通過鉤子整合的宿主將會話狀態儲存在 `~/.openviking/hook-state/<client>/`。`GET $URL/api/v1/sessions/<id>`（或 `ov session get <id>`）應能看到採集到的訊息；`commit_count > 0` 證明記憶提取已執行。

**用 CLI 交叉核對。** `ov health` 和 `ov config validate` 讀取同一份 `~/.openviking/ovcli.conf`。用 `ov config list` 檢查是否通過 `ov config switch` 切換到了另一套配置；若沒有優先順序更高的環境變數，整合也會隨之切換連線目標。

**服務端檢查**（僅當伺服器執行在本機時才有意義）：

```bash
curl -sS "$URL/ready"                       # agfs / vectordb / api_key_manager / embedding / ollama
openviking-server doctor                    # 在伺服器自己的環境中檢查配置、原生引擎、嵌入模型、VLM 金鑰、磁碟
lsof -nP -iTCP:1933 -sTCP:LISTEN            # 檢視哪個程序佔用了埠
docker logs --tail 100 openviking           # 容器部署的日誌
```

## 修復

- 只有徵得使用者同意後才能編輯 `~/.openviking/ovcli.conf`。向用戶展示改動，保留未識別的配置項，保持許可權模式 0600，絕不回顯金鑰。
- 遇到安裝問題，為當前宿主重新執行安裝器；不要手工編輯宿主的鉤子或 MCP 配置。唯一例外是 reference.md 中明確列出的 Claude Code 和 Codex 開關；只允許修改其中點名的配置項。
- 更改 `url`、安裝或更新後，重啟宿主或新建會話。鉤子每次呼叫都會重新讀取配置，MCP 代理則不會。
- 重新執行診斷，再確認下一次提交提示詞時出現 `<openviking-context>` 塊，以驗證修復效果。

## 文件

- 原始碼與問題反饋：<https://github.com/volcengine/OpenViking>。各宿主整合位於 `examples/` 下，共用安裝器位於 `examples/memory-plugin-shared/` 下。
- 文件索引（適合大模型讀取）：<https://docs.openviking.ai/llms.txt>。索引指向的各宿主整合頁面介紹了安裝路徑、配置項和已知限制。
- `https://api.vikingdb.cn-beijing.volces.com/openviking` 是火山引擎託管的 OpenViking 服務（OpenViking Cloud）。路徑字首是基礎 URL 的一部分；該服務只接受 `Authorization: Bearer` 認證，金鑰由火山引擎控制台簽發，而非自建伺服器的管理員簽發。

## 規則

- 絕不列印完整的 API 金鑰或 `ovcli.conf` 的原始內容；展示的資訊不得多於診斷工具遮蔽後顯示的內容。
- `/health` 返回 200 只能證明可達。驗證認證是否成功，要檢查攜帶金鑰的請求返回的身份欄位，或檢查 `/api/v1/system/status`。
- `ov doctor` 就是 `openviking-server doctor`：它驗證的是伺服器自身的配置和提供方，不能說明本整合是否正常。僅在提供方層面出現故障時執行，不作為第一步。
- 診斷工具是隻讀的。未經使用者同意，絕不能停止、重啟或 `kill` 使用者的伺服器，也不能編輯 `ov.conf`。
- 舊版代理會提示 “check that 'ov serve' is running”。不存在這條命令；啟動伺服器應使用 `openviking-server`。
