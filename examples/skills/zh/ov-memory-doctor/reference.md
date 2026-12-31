# OpenViking 上下文診斷參考手冊

本文配合 SKILL.md 使用，列出配置和狀態檔案的位置、錯誤原文及含義、常見症狀，以及帶有專用診斷指令碼的宿主的排障說明。以下均為預設路徑；`OPENVIKING_HOME`、`OPENVIKING_CONFIG_FILE`、`OPENVIKING_CLI_CONFIG_FILE`、`OPENVIKING_DEBUG_LOG`、`OPENVIKING_HOOK_STATE_DIR` 和 `OPENVIKING_PENDING_DIR` 可調整相應位置。下文的 `<harness>` 是配置中使用的客戶端名稱，如 `claude_code`、`codex`、`cursor`、`trae`、`trae_cn`、`zcode`、`opencode`、`dsh`、`pi` 等。

## 檔案位置與用途

| 路徑 | 用途 |
|---|---|
| `~/.openviking/ovcli.conf` | 客戶端連線配置：`url`、`api_key`、`account`、`user`，以及可選的 `plugin.<harness>.*` 調優項。檔案許可權為 0600。 |
| `~/.openviking/ov.conf` | 服務端配置。整合僅讀取 `server.url/host/port`、`server.root_api_key`（最後才嘗試的金鑰）和舊版頂層 `<harness>` 配置塊。 |
| `~/.openviking/ovcli.conf.<name>` | 已儲存的 CLI 配置檔案（`ov config switch` 會用選中的檔案覆蓋 `ovcli.conf`）。`ovcli.conf.bak.<epoch>` 是安裝程式生成的備份，不是配置檔案。 |
| `<repo root>/.openviking/config.json` / `config.local.json` | 工作區的兩層配置，必須指定 `version: 1`。支援 `peer.source`、`peer.id`、`recall.*`、`capture.*`、`bypass.session_patterns`、`labels`。`config.json` 提交入庫並共享；`config.local.json` 僅供本地使用，由 Git 忽略。讀取時預設信任，不會彈窗確認，但會剔除連線及憑據欄位（`url`、`api_key`、`account`、`user`、`extra_headers` 等）併發出警告，也不會展開 `${VAR}`。若 `.gitignore` 將整個 `.openviking/` 排除，`config.json` 就無法正常提交；應將忽略範圍縮小到 `.openviking/media/` 和 `.openviking/downloads/`。 |
| `~/.openviking/workspaces/<slot>.json` | 本機工作區登記檔案，每個工作區一個（`<dir name>-<hash>.json`，許可權 0600）。優先順序高於上述兩份工作區配置。沒有程式會自動寫入，需由使用者手動建立。為其他倉庫登記的配置會被忽略，不會繼承。 |
| `~/.openviking/agent-integrations/<client>/` | 安裝程式為 Cursor、TRAE、TRAE CN、ZCode、GitHub Copilot、MiniMax Code 和 Antigravity 組裝的執行環境；CodeBuddy Code 和 Qoder CLI 在此目錄下儲存本地外掛市場。 |
| `~/.openviking/hook-state/<client>/<session>.json` / `.lock` | 每個會話的鉤子狀態（採集游標、召回及使用者畫像記錄），以及使同一會話的鉤子序列執行的鎖。 |
| `~/.openviking/logs/<client>-hooks.log` | JSONL 格式的鉤子和代理日誌（Claude Code 使用 `cc-hooks.log`）；僅在 `OPENVIKING_DEBUG=1` 或 `debug: true` 時寫入。 |
| `~/.openviking/pending/` | 離線寫入佇列（只收錄可重試的失敗）。會話啟動時，`/health` 檢查通過後重放佇列。 |

## 配置解析順序

| 欄位 | 優先順序（從高到低） |
|---|---|
| url | `OPENVIKING_URL` → `OPENVIKING_BASE_URL` → `ovcli.conf url` → `ov.conf server.url` → `http://{server.host\|127.0.0.1}:{server.port\|1933}` |
| api_key | `OPENVIKING_BEARER_TOKEN` → `OPENVIKING_API_KEY` → `ovcli.conf api_key` → `ovcli.conf plugin.<harness>.apiKey` → `ovcli.conf plugin.apiKey` → `ov.conf <harness>.apiKey` → `ov.conf server.root_api_key` |
| account / user | `OPENVIKING_ACCOUNT` / `OPENVIKING_USER` → `ovcli.conf account/user` → `ovcli.conf plugin.<harness>.accountId/userId` → `ovcli.conf plugin.accountId/userId` → `ov.conf <harness>.accountId/userId` |
| peer | `OPENVIKING_PEER_ID` → 本機工作區登記檔案 → `config.local.json` → `config.json`（`peer.id`）→ `ovcli.conf plugin.<harness>.peerId` → `ovcli.conf plugin.peerId` → `ovcli.conf actor_peer_id/peer_id` → `ov.conf <harness>.peerId` → 按 `peer.source` 推導（除非 `OPENVIKING_WORKSPACE_PEER=0`） |
| peer.source | `OPENVIKING_PEER_SOURCE` → 本機工作區登記檔案 → `config.local.json` → `config.json` → `ovcli.conf plugin.<harness>.peerSource` → `ovcli.conf plugin.peerSource` → `ov.conf <harness>.peerSource` → `git` |
| 鑑權模式 | `OPENVIKING_AUTH_MODE` → `ovcli.conf plugin.<harness>.authMode` → `ovcli.conf plugin.authMode` → `ov.conf <harness>.authMode` → `ov.conf server.auth_mode` → 已設定 account/user 時為 `trusted`，否則為 `api_key` |
| 調優項 | 環境變數 → 本機工作區登記檔案 → `config.local.json` → `config.json` → `ovcli.conf plugin.<harness>.*` → `ovcli.conf plugin.*` → `ov.conf <harness>.*` → 預設值 |

上表適用於 `auto` 模式下已設定憑據環境變數，或 ovcli.conf 中沒有憑據的情況。如果 ovcli.conf 指定了 URL、金鑰、身份或 peer，且未設定憑據環境變數，就固定以該檔案為憑據來源：跳過憑據環境變數；`api_key` 仍可依次回退到 `plugin` 下的欄位及 `ov.conf <harness>.apiKey`；account/user 則只回退到 `plugin` 下的欄位。`OPENVIKING_CREDENTIAL_SOURCE=cli` 強制使用這一方式；`=env` 只讀取環境變數，兩份配置檔案都不讀。診斷指令碼以 `credential source` 顯示實際採用的模式，MCP 代理也使用同一套解析順序。

URL 只會去掉末尾斜槓，不檢查協議，也不規範化路徑。`https://api.vikingdb.cn-beijing.volces.com/openviking`（火山引擎託管的 OpenViking 服務）是合法的路徑字首；不要加 `/api/v1` 或 `/mcp` 字尾。

`peer.source` 決定如何推導 peer。預設值 `git` 相當於模板列表 `["{git_remote}", "{git_root}"]`：先用規範化的 origin URL（例如 `git@github.com:volcengine/OpenViking.git` → `github.com-volcengine-openviking`，會去掉使用者資訊，避免 URL 中的令牌進入 ID）；沒有 origin 則用倉庫根路徑（舊規則 `[^A-Za-z0-9] → -`）；兩者都沒有就不生成 ID。因此在 Git 倉庫之外，預設不傳送 peer，記憶寫入使用者級空間。`{cwd}` 仍可作為變數，但不在預設推導鏈中；`{dir}` 是工作區根目錄的目錄名，當前目錄不屬於工作區時為空。`cwd` 單獨使用舊規則（引入 Git 推導之前的行為）；`none` 表示不傳送 peer，與 `OPENVIKING_WORKSPACE_PEER=0` 同義。其他值按模板或按順序嘗試的模板列表解釋，例如 `"git-{git_remote}"`、`["team-{dir}", "{cwd}"]`；模板引用了空變數就試下一個。推導只讀檔案系統，不啟動 `git` 子程序，因此未安裝 `git` 或 Git 因目錄所有權可疑而拒絕操作，都不影響推導。各 worktree 通過 `commondir` 歸到同一身份，子模組則保留自己的身份；`$HOME` 和 `/` 都不會作為工作區根目錄。同一倉庫的所有克隆共享一個 peer；fork 的 origin 不同，因此單獨歸類；`gh pr checkout` 不改變 origin。

此前生成的 peer 無需遷移：舊版按 cwd 推導的 ID 會在本機重新算出；`peer_scope: "all"` 的跨 peer 召回本就包含它，使用 `"actor"` 時也會單獨查詢它。診斷指令碼將其顯示為 `previous peer`。各工作區配置層的列表取並集，而不是相互覆蓋；在列表開頭放入 `"!reset"` 可清除低優先順序層貢獻的項。未知欄位會保留但不起作用；檔案宣告的版本不是 `1` 時會跳過整個檔案並警告。

傳送的請求頭有：`Authorization: Bearer <key>`、`X-OpenViking-Account/User`（僅 trusted 模式）、`X-OpenViking-Actor-Peer`、`User-Agent: openviking-memory-<client>/<version>`。整合從不傳送 `X-API-Key`。開源服務端仍接受該請求頭，且兩個金鑰同時存在時優先採用它，因此網關注入的 `X-API-Key` 會覆蓋整合提供的金鑰；火山引擎託管的 OpenViking 服務只接受 Bearer。

## Peer：讓一個目錄擁有獨立記憶

```json
{"version": 1, "peer": {"id": "my-project"}}
```

把這段配置儲存為目標目錄下的 `.openviking/config.json`。無論是否為倉庫，該目錄及其所有子目錄的記憶都會寫入指定 peer。

| 使用者需求 | 操作 |
|---|---|
| “讓這個資料夾單獨記憶” | 在該目錄的 `.openviking/config.json` 中填寫 `peer.id`。 |
| “這兩個倉庫應該共享記憶” | 在兩個倉庫的 `.openviking/config.json` 中填寫相同的 `peer.id`。 |
| “只召回這個專案的記憶” | 在同一檔案中將 `recall.peer_scope` 設為 `"actor"`。 |
| “恢復以前按目錄區分的方式” | 在同一檔案中設定 `peer.source: "cwd"`；要對本機所有目錄生效，則設定 `OPENVIKING_PEER_SOURCE=cwd`。 |
| “完全不按專案區分” | 在同一檔案中設定 `peer.source: "none"`。 |

管理 peer 只涉及這個配置檔案和診斷指令碼顯示路徑的本機工作區登記檔案。沒有用於建立、重新命名或合併 peer 的 `ov` 子命令。更改 ID 不會移動已有記憶：`peer_scope: "all"` 的跨 peer 召回仍能查到之前寫入的內容；`"actor"` 下的額外查詢也仍能查到引入 Git 推導前使用的 cwd ID。

## 服務端鑑權模式（見 `GET /health` → `auth_mode`）

| 模式 | 憑據 | 身份 |
|---|---|---|
| `dev` | 無需憑據，任何金鑰均可 | 取 `X-OpenViking-Account/User` 請求頭，否則為 `default`；角色為 root。 |
| `api_key` | 必須提供金鑰 | 從金鑰獲取；服務端會靜默去掉 account/user 請求頭。 |
| `trusted` | root 金鑰可選 | 從請求頭獲取；缺失時返回 400 `Trusted mode requests must include X-OpenViking-Account …`。 |

金鑰格式：`base64url(account).base64url(user).base64url(secret)`（三段，身份資訊可讀）。其他格式返回 `401 Invalid API Key`，沒有單獨的“帳號錯誤”提示。

`role: root` 的金鑰只允許訪問 `/api/v1/system/status`、`/api/v1/admin/*`、`/api/v1/observer/*`、`/api/v1/tasks/*` 和少數系統路徑；整合使用的資料介面（`/api/v1/sessions`、`/api/v1/search`、`/api/v1/fs`、`/mcp`）均返回 `403 ROOT API keys cannot access tenant-scoped data APIs in api_key mode`。

## 錯誤資訊對照

服務端（REST）格式：`{"status":"error","error":{"code":…,"message":…}}`

| HTTP | code | message | 含義 |
|---|---|---|---|
| 401 | UNAUTHENTICATED | `Missing API Key when resolving identity.` | 憑據未到達服務端（閘道器移除了 `Authorization`，或使用了小寫 `bearer`）。 |
| 401 | UNAUTHENTICATED | `Invalid API Key` | 金鑰未知或已撤銷，或者金鑰格式正確，但對應的帳號或使用者不存在。 |
| 403 | PERMISSION_DENIED | `ROOT API keys cannot access tenant-scoped data APIs …` | 將 root 金鑰用作整合金鑰。 |
| 403 | PERMISSION_DENIED | `Requires role: …` | 金鑰有效，但角色不足以訪問該路由。 |
| 400 | INVALID_ARGUMENT | `Trusted mode requests must include X-OpenViking-Account …` | trusted 模式缺少 account/user。 |
| 412 | FAILED_PRECONDITION | `User deletion is in progress` | 使用者正在刪除中。 |

直接訪問 `/mcp` 時：`406 Not Acceptable: Client must accept both application/json and text/event-stream` 表示客戶端必須接受這兩種響應型別；`400` 返回純文本 `Invalid Content-Type header`；`401/403` 以 JSON-RPC `-32001` 攜帶服務端訊息；`404` 表示該 URL 下沒有 MCP 端點。

整合的 MCP 代理報錯（即宿主在工具呼叫失敗時顯示的內容）：

| JSON-RPC | 訊息 | 含義 |
|---|---|---|
| `-32001` | `OpenViking MCP authentication failed (HTTP 401\|403). Check ~/.openviking/ovcli.conf or OPENVIKING_API_KEY …` | 憑據錯誤；`data.serverMessage` 包含服務端原文。 |
| `-32001` | `OpenViking MCP request failed. Check the configured URL (<mcpUrl>) …` | 傳輸錯誤。檢視 `data.cause`：`fetch failed` 表示連線被拒、DNS 或 TLS 錯誤；`This operation was aborted` 表示超時；JSON `SyntaxError` 表示 SSE 響應體無法解析。訊息中的 URL 就是實際使用的地址。 |
| `-32002` | `OpenViking MCP upstream returned HTTP <n>.` | 其他 HTTP 狀態碼；若 `data.serverMessage` 是 HTML，說明該 URL 不是 OpenViking 端點。 |
| `-32003` | `OpenViking MCP upstream returned an empty response` | 返回 2xx，但響應體為空或不是 JSON，可能是網路認證門戶或代理插入的中間頁面。 |

鉤子日誌可按階段檢索：`health_check`（連通性）；`push_turns` / `capture_write` / `pending_enqueue`（採集）；`recall_context_assembled` / `recall_search_summary` / `recall_injection_built`（召回）；`mcp-proxy` 的 `start`（可見解析後的 `mcpUrl`，`hasApiKey` 只表示存在金鑰，不代表有效）；`uncaught`（崩潰）。一般的代理請求失敗不會寫日誌，應檢視標準輸出上的 JSON-RPC 錯誤。

## 本地服務端（僅適用於迴環地址）

| 路徑 | 用途 |
|---|---|
| `~/.openviking/ov.conf`（或 `OPENVIKING_CONFIG_FILE` 指定的位置，再回退到 `/etc/openviking/ov.conf`） | 服務端配置。診斷指令碼針對整合解析到的那份配置檢查是否混入外掛專用欄位；如果服務端以其他 `--config` 啟動，它實際使用的是啟動時指定的檔案。 |
| `<storage.workspace>/` | 資料目錄：`viking/`（內容）、`vectordb/context/`（索引）、`_system/queue/queue.db`。`storage.workspace` 預設為相對於服務端工作目錄的 `./data`。 |
| `<workspace>/log/openviking.log` | 僅在 `log.output: "file"` 時使用。預設輸出到 stdout（終端、tmux、nohup 輸出檔案、`journalctl -u openviking` 或 `docker logs openviking`）。日誌按時間輪轉，檔名為 `openviking.log.YYYY-MM-DD`。 |
| docker | 容器名 `openviking`，映象 `ghcr.io/volcengine/openviking`；`~/.openviking` 掛載到 `/app/.openviking`，其中包含配置、ovcli.conf 和資料。可執行 `docker exec openviking openviking-server doctor`。 |

程序命令為 `<python> -E …/bin/openviking-server`。請按命令列中的 `openviking-server` 查詢，不要按程序名（`Python`）查詢。預設監聽 `127.0.0.1:1933`；`--host`/`--port` 會覆蓋 `server.host`/`server.port`。初始化完成後才監聽埠，因此啟動期間出現 `connection refused` 屬正常現象；`/health` 返回 200 不代表 embedding 或 VLM 正常。如果服務端啟動時退出，會在啟動終端輸出原因；在前臺執行 `openviking-server` 是最快的檢視方式。這是使用者的程序，停止或重啟前先徵得同意。

`GET /ready`（無需鑑權，返回 200 或 503）：`{"status":"ready"|"not_ready","checks":{"agfs":{"status":…,"checks":{"filesystem":…}},"vectordb":…,"api_key_manager":…,"embedding":…,"ollama":…}}`。`ok`、`not_configured` 和 `not_supported` 均算作健康；`embedding` 會實際呼叫一次嵌入介面，時限 10 秒。啟動期間返回 `503 {"status":"not_ready","reason":"initializing"}`；尚未提供此端點的舊服務端返回 404。官方 Docker 映象在沒有 ov.conf 時，對所有路由都返回 `503 {"status":"pending_initialization", "fix":[…]}`。

啟動失敗資訊（由服務端輸出；除另有說明外，退出碼為 1）：

| 錯誤原文 | 原因 |
|---|---|
| `OpenViking configuration file not found.` | 所有解析出的路徑下都沒有 ov.conf。 |
| `Unknown config field '…' in OpenVikingConfig` / `Extra inputs are not permitted` | 出現未知欄位，包括只有整合才讀取的頂層 `<harness>` 塊和 `server.url`。 |
| `SECURITY: server.auth_mode='dev' requires server.host to be localhost` | 以 dev 模式（未配置 `auth_mode` 和 `root_api_key`）監聽非迴環地址。 |
| `Invalid server.root_api_key: empty string is not allowed` | 配置使用了 `""` 而不是 `null`。 |
| `Another OpenViking process is already using the data directory` | 兩個服務端使用同一工作區（退出碼 3，`Application startup failed. Exiting.`）。 |
| `EmbeddingRebuildRequiredError` / `embedding dimension (…) does not match current configuration` | 已有工作區更換了 embedding 模型（退出碼 3）。 |
| `[Errno 48] / [Errno 98] Address already in use` | 埠被佔用；可用 `lsof -nP -iTCP:1933 -sTCP:LISTEN` 檢查。 |
| `FATAL: AUTHENTICATION HEALTH CHECK FAILED` | OIDC/LDAP 後端不可達。 |

服務端執行日誌中的關鍵資訊：`Dimension mismatch`（配置的維度不符），`Dense vector dimension mismatch`（寫入被丟棄），`Credential … failed with auth` 和 `Backup VLM also failed`（VLM 金鑰問題），`Embedding circuit breaker is open`（服務提供方不可用，訊息已重新入隊）。

`openviking-server doctor`（等同於 `ov doctor`）檢查配置、Python、原生引擎、AGFS、鑑權、Embedding（實際探測）、VLM（只檢查金鑰是否存在）、Ollama、VikingBot 和磁碟。只輸出文本，遇到 FAIL 時退出碼為 1；需要使用服務端的 Python 環境。僅通過 npm / cargo 安裝的獨立 Rust `ov` 二進位制會報告 `unknown command`。

## 常見症狀與排查方法

| 症狀 | 可能原因 | 如何確認 | 處理方式 |
|---|---|---|---|
| 修改 `ovcli.conf` 後不再工作 | 編輯時破壞了 JSON 格式 | 診斷輸出含 `cannot be parsed` | 修復 JSON。 |
| 編輯 `ovcli.conf` 或執行 `ov config switch` 都不生效 | 環境變數或 shell 啟動檔案匯出的值優先（`credential source: env`） | 診斷輸出含 `← env`；執行 `env \| grep OPENVIKING_` | 移除對應的 export。 |
| 服務端健康但召回為空 | 金鑰錯誤（401 也表現為無結果）、使用者空間不符、peer 範圍或分數閾值不合適 | 攜帶金鑰訪問 `/health`；檢查 `/api/v1/system/status` → `result.user` | 修正金鑰；設定 `OPENVIKING_PEER_ID`；降低 `OPENVIKING_SCORE_THRESHOLD`。 |
| 移動倉庫或改名後召回為空 | 現在很少出現：peer 預設跟隨 `origin`，移動、改名、使用 worktree 或重新克隆都不改變它。無 origin 的倉庫會回退到根路徑，移動後身份仍會變化 | 檢視診斷結果 `peer … ← workspace (…)`：`{git_remote}` 不受移動影響，`{git_root}` 會受影響；`previous peer` 顯示舊 ID | 執行 `git remote add origin …`，或在 `.openviking/config.json` 中固定 `peer.id`，也可設定 `OPENVIKING_PEER_ID`。 |
| 非倉庫目錄中沒有專案記憶 | 這是預期行為：向上找不到 `.git` 或 `.openviking/config.json` 時沒有 peer，記憶存於使用者級空間 | 診斷報告的 Workspace 節顯示 `not a workspace: …` | 在該目錄建立含 `peer.id` 的 `.openviking/config.json`，也可保持現狀。 |
| 只有某個倉庫無法召回或採集 | 已提交的 `.openviking/config.json` 關閉了 `recall.enabled` / `capture.enabled`，或固定了 `peer.id` | Workspace 節有 `<key> = … ← config.json (workspace)`，並伴有提示警告 | 用 `.openviking/config.local.json` 或 `~/.openviking/workspaces/<slot>.json` 覆蓋。 |
| 看似連線正常，MCP 工具仍返回 401 | `/health` 不需要鑑權 | 診斷結果含 `api key rejected` | 修正金鑰。 |
| 缺少 MCP 工具 | 外掛 MCP 未載入、缺少 node，或 `/mcp` 未經代理轉發 | 檢查診斷報告的 Plugin install 部分和 Connection 部分的 `/mcp` 探測結果 | 啟用外掛、修復 node 環境或反向代理配置。 |
| curl 正常，整合卻顯示離線 | 使用了企業代理或私有 CA，Node 預設不使用它們 | 檢視診斷報告的代理/TLS 提示；執行 `node -e "fetch('<url>/health')"` | 在啟動環境中設定 `NODE_USE_ENV_PROXY=1` / `NODE_EXTRA_CA_CERTS`。 |
| 出現 `0 memories extracted`，或提交會話始終不產生記憶 | 服務端未配置 VLM、VLM 呼叫失敗，或 embedding 失敗 | 診斷報告 `/ready: embedding`；ov.conf 缺少 `vlm` 塊；服務端日誌出現 `Backup VLM also failed` / `Credential … failed with auth` | 修正 ov.conf 中的 VLM/embedding 配置，重啟服務端。 |
| 編輯 ov.conf 後立刻出現 `server unreachable` | 新配置導致服務端在重啟時退出 | 檢視診斷報告 Server health 中的配置檢查，以及服務端終端的啟動資訊 | 修正指出的問題，再次啟動。 |
| 切換 embedding 模型後召回為空且索引不再增長 | 維度不匹配，所有向量寫入均被丟棄 | 啟動時報 `EmbeddingRebuildRequiredError`，或執行中的日誌出現 `Dense vector dimension mismatch` | 恢復原模型或使用新工作區。 |
| 安裝程式提示 `Unsupported OS` | 系統是 Windows | — | 按該宿主的文件手動安裝。 |

## Claude Code

專用診斷指令碼為 `hosts/claude-code/ov-memory-doctor.mjs`；`scripts/ov-memory-doctor.mjs` 會轉交給它執行。如果報告顯示 `this script is not running from the registered install`，請從報告給出的路徑重新執行：Claude Code 實際執行的是該副本中的鉤子。

| 路徑 | 用途 |
|---|---|
| `~/.claude/plugins/installed_plugins.json` | 安裝登記資訊：`plugins["openviking-memory@openviking"][0].installPath/version/lastUpdated`。 |
| `~/.claude/plugins/known_marketplaces.json` | `openviking` 市場對應的 `source`（`directory` 路徑、`github` 或 TOS 清單的 `url`）、`installLocation`、`autoUpdate`。 |
| `~/.claude/plugins/cache/openviking/openviking-memory/<version>/` | Claude Code 實際執行的副本，按 `.claude-plugin/plugin.json` 中的版本號區分。 |
| `~/.claude/settings.json` | `enabledPlugins`、`statusLine`、可選 `env` 及舊版 `hooks`。 |
| `~/.openviking/marketplaces/openviking-claude/` | 舊安裝程式生成的目錄型市場；重新執行安裝程式會將市場登記切換到 TOS URL。 |
| `~/.openviking/memory-plugin-marketplace/` | 發行包解壓後的外掛目錄。僅在 Claude Code 2.1.224 之前作為市場使用，不支援自動更新。 |
| `~/.openviking/state/` | `last-recall.json`、`last-capture.json`、`last-session-event.json`、`daily-stats.json`、`server-probe.json`、`host-cli-probe.json`、`recall-digest.json`、`ws-identity-<hash>.json`。僅由 Claude Code 寫入。 |
| `~/.openviking/last_inject.md` | 最近一次 SessionStart 注入的完整文本。 |

| 診斷結果 | 含義 | 操作 |
|---|---|---|
| `plugin disabled — every hook exits immediately` | 沒有可解析的配置、`OPENVIKING_MEMORY_ENABLED=0`，或 ov.conf 設定了 `claude_code.enabled: false` | 按報告指出的原因修復。新機器上建立 `~/.openviking/ovcli.conf`，填寫 `url` 和 `api_key`（`chmod 600`）。 |
| `not registered in installed_plugins.json` / `claude plugin list does not show …` | 外掛從未安裝，或安裝在舊 ID 下 | 用 `--harness claude` 重新執行安裝程式。 |
| `plugin is disabled in ~/.claude/settings.json` | 已安裝，但 `enabledPlugins` 對應值為 false 或缺失 | 執行 `claude plugin enable openviking-memory@openviking`，重啟 Claude Code。 |
| `marketplace 'openviking' … missing directory`，或登記為檔案 | 檢出目錄或歸檔已移動，或市場被登記成檔案（`marketplace update` 會報 EISDIR） | 執行 `claude plugin marketplace remove openviking`，再重新執行安裝程式。 |
| `no skills/ directory in this plugin copy`，或已登記版本落後於倉庫 | 按版本號區分的快取已過時；若版本號未變，`claude plugin update` 不會做任何改動 | 執行 `claude plugin marketplace update openviking && claude plugin uninstall openviking-memory@openviking && claude plugin install openviking-memory@openviking`。 |
| `legacy openviking hooks … settings.json`、多餘外掛 ID，或使用者級 MCP `openviking` | 2.0 之前的安裝殘留導致每個鉤子觸發兩次、MCP 服務註冊兩次 | 先備份 `~/.claude/settings.json`，移除 `.hooks` 中的 openviking 項；執行 `claude plugin uninstall <stale id>` 和 `claude mcp remove openviking -s user`。 |
| `last auto-recall … reason=offline/bypass/disabled/short_query` | 鉤子已執行，但決定不注入 | `offline` → 檢查連線；`bypass` → 檢查 `OPENVIKING_BYPASS_SESSION*`；`short_query` → 提示詞短於 `minQueryLength`。只有 `no_results`/`filtered_out` 表示執行了搜尋；搜尋返回 401 也會顯示為 `no_results`。 |
| `turns_failed > 0` / `capture payload(s) waiting` | 寫入被拒（401/403/404 直接丟棄，不進佇列），或當時服務端不可用（進入佇列，下次 SessionStart 重放） | 修復憑據或連線；`OPENVIKING_WRITE_PATH_ASYNC=0` 可讓錯誤顯示在 stderr。 |

- `OPENVIKING_DEBUG=1` 必須傳給 Claude Code 自身的程序。僅在 shell 中 export 不會生效，應寫入 `~/.claude/settings.json` 的 `env` 塊。`PATH`、`NODE_USE_ENV_PROXY` 和 `NODE_EXTRA_CA_CERTS` 也在這裡設定。`cc-hooks.log` 中出現 `subagent-stop transcript_read ENOENT` 無害，可忽略。
- MCP 接入：`claude mcp list`（較慢，約 30–60 秒）應顯示 `plugin:openviking-memory:openviking: node <installPath>/servers/mcp-proxy.mjs - ✔ Connected`；執行 `claude mcp get 'plugin:openviking-memory:openviking'` 時需使用帶引號的完整名稱。在會話內使用 `/mcp` 可重新連線代理。
- 追蹤一次採集：從 `~/.openviking/state/last-capture.json` 讀取 `ov_session_id`。`last-capture.json` 還記錄 `turns_captured`、`turns_queued`（可重試）、`turns_failed`（已丟棄）、`pending_tokens`、`commit_count`；`last-recall.json` 記錄 `reason`（`ok`、`no_results`、`filtered_out`、`short_query`、`offline`、`bypass`、`disabled`、`bad_stdin`）、`count` 和 `latency_ms`。
- 狀態列：`OV ✓` 表示 `/health` 在 1 秒內返回 200（不代表鑑權成功）；`OV ⚠ slow` 表示探測超時；`OV ✗ offline` 表示連線被拒、DNS/TLS 錯誤或響應不是 2xx；`OV ⚡ bypass` 表示匹配繞過條件；`✗ N dropped` 對應 `turns_failed`。不活躍超過 30 分鐘後，狀態列會隱藏細分項；只剩 `OV ✓` 說明空閒，不是故障。狀態列全空則可能是 `statusLine.command` 指向的路徑不存在、設定了 `OPENVIKING_STATUSLINE=off`，或外掛已停用。
- `hooks/hooks.json` 中的鉤子超時：SessionStart 120 秒，UserPromptSubmit 60 秒，Stop 和 SubagentStop 45 秒，PreCompact 和 SessionEnd 30 秒，SubagentStart 10 秒，PreToolUse 和 PostToolUse 5 秒。提交提示詞時若多等約 10–30 秒，是本地壓縮器啟動 `claude -p` 所致（可將 `OPENVIKING_RECALL_COMPRESS=off`，或設為 `server`）。
- 更新：通過 GitHub 安裝的，執行 `claude plugin marketplace update openviking && claude plugin update openviking-memory@openviking`；通過 TOS 安裝且 Claude Code 版本為 2.1.224 或更高的，會在後臺自動更新，也可按需執行 `claude plugin update openviking-memory@openviking`；舊版 TOS、歸檔和開發倉庫檢出安裝則需重新執行安裝程式。
- `hosts/claude-code/setup.mjs` 需要 TTY；新機器可直接寫入 `ovcli.conf`，或重新執行安裝程式。不要將 `claude plugin list` 通過管道傳給 `grep -q`，先儲存輸出再檢查（啟用 `pipefail` 時，管道提前退出會被誤判為“未安裝”）。
- `OPENVIKING_MEMORY_ENABLED=0` 會停用鉤子，但不會停用 MCP 工具；`OPENVIKING_MCP_URL` 對此外掛無效。

## Codex

專用診斷指令碼為 `hosts/codex/ov-memory-doctor.mjs`；`scripts/ov-memory-doctor.mjs` 會轉交給它執行。Codex 從外掛快取執行鉤子，因此應從本技能原始檔所在的副本執行診斷。如果報告顯示 `cached plugin X differs from this copy`，請從 `~/.codex/plugins/cache/openviking/openviking-memory/<newest version>/` 重新執行。

| 路徑 | 用途 |
|---|---|
| `~/.codex/config.toml` | `[features] hooks`（或舊版 `plugin_hooks`）、`[plugins."openviking-memory@openviking"] enabled`、`[marketplaces.openviking]`（來源、ref），以及 `session_start`、`user_prompt_submit`、`stop`、`session_end`、`pre_compact` 對應的 `[hooks.state."openviking-memory@openviking:hosts/codex/hooks.json:<event>:0:0"] trusted_hash`。`CODEX_CONFIG_FILE` 可更改檔案位置。 |
| `~/.codex/plugins/cache/openviking/openviking-memory/<version>/` | Codex 實際執行鉤子的副本，按 `.codex-plugin/plugin.json` 中的版本號區分。 |
| `~/.codex/.tmp/marketplaces/openviking/` | 市場的 Git 克隆；`codex plugin list --json` 報告的源路徑指向其中的外掛。 |
| `~/.openviking/codex-plugin-state/recall-compressor-profile.json` | 本地壓縮器探測結果快取（`profile.enabled`、`model`、`source`）；`OPENVIKING_CODEX_STATE_DIR` 可更改位置。如果其中有舊版外掛的 `<session_id>.json`，會讀取一次，作為起始游標。 |
| `~/.openviking/codex-plugin.rc.sh`、`~/.openviking/codex-memory-plugin/runtime/` | 引入外掛市場前的安裝程式殘留。如果仍通過 source 載入該 rc 指令碼，它會匯出 `OPENVIKING_*` 並鎖定為環境變數憑據模式。 |

| 診斷結果 | 含義 | 操作 |
|---|---|---|
| `codex plugin list does not show …` | 外掛從未安裝，或安裝在舊 ID 下 | 用 `--harness codex` 重新執行安裝程式。 |
| `hooks disabled in [features]` / `hooks feature is disabled in Codex` | 當前版本使用的鉤子功能已停用 | 在 `~/.codex/config.toml` 的 `[features]` 下設定 `hooks = true`（舊版 Codex 用 `plugin_hooks = true`），並重啟 Codex。 |
| `[features] hooks enabled by default` | 當前 CLI 報告鉤子已啟用；舊版 `plugin_hooks` 不起作用 | 繼續檢查其餘專案。 |
| `[features] hooks is not set`（提示） | CLI 探測未能確定功能狀態，舊版開關也未給出結論 | 用 `codex features list` 核實；不能僅憑欄位未設定就認定鉤子被停用。 |
| `[plugins."…"] enabled = false` / `installed but disabled` | config.toml 中停用了外掛 | 設定 `enabled = true` 並重啟 Codex。 |
| `hooks disabled in [hooks.state]` | 使用者在信任提示中拒絕了某個鉤子 | 從對應 `[hooks.state."…"]` 塊中移除 `enabled = false`；再次批准該鉤子。 |
| `hooks without a trust record yet` | Codex 尚未批准這些鉤子（新安裝，或更新時 `hooks.json` 有變更） | 啟動 Codex 會話並接受鉤子提示；這不是故障。 |
| `marketplace 'openviking' is not registered`，或根目錄缺失 | 市場已移除，或其克隆目錄已被刪除 | 重新執行安裝程式。 |
| `plugin.json does not declare skills` | 外掛副本過舊，未載入附帶的技能 | 更新外掛。 |
| 意外出現 `credential source: env` | 遺留的 `OPENVIKING_*` 變數強制使用環境變數模式，`ov config switch` 和 ovcli.conf 改動均不生效 | 取消設定該變數（檢查 shell 啟動檔案及殘留的 `~/.openviking/codex-plugin.rc.sh`）。 |
| `more than one copy of openviking-memory is installed` | 同時安裝了兩個外掛 ID（舊版為 `openviking-plugins-local`） | 執行 `codex plugin remove <stale id>`。 |

- `hosts/codex/hooks.json` 中的鉤子超時：SessionStart 70 秒，UserPromptSubmit 130 秒，Stop 30 秒，SessionEnd 3 秒（Codex 強制限制在 3 秒，鉤子會另起獨立工作程序），PreCompact 60 秒。提交提示詞時若卡頓，可能是每次召回時運行了本地壓縮器（`codex exec`）；可用 `OPENVIKING_RECALL_COMPRESS=0` 驗證。
- 修改 `~/.codex/config.toml` 時，只改上文點名的欄位。要停用外掛，可執行 `codex plugin remove openviking-memory@openviking`，或設定 `enabled = false`。
- 更新：對 GitHub/TOS 的 Git 市場執行 `codex plugin marketplace upgrade openviking`（保留已固定的 ref；安裝程式則會以當前 ref 重新登記）。對於本地目錄市場，或升級報告已是最新版但故障仍在的情況，重新執行安裝程式。
- `hosts/codex/setup.mjs` 需要 TTY；新機器可直接寫入 `ovcli.conf` 或重新執行安裝程式。`~/.openviking/state/*.json` 和 `cc-hooks.log` 屬於 Claude Code，不屬於 Codex。

## 連結

- 原始碼：<https://github.com/volcengine/OpenViking>
- 文件索引：<https://docs.openviking.ai/llms.txt>
