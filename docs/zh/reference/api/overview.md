---
description: OpenViking HTTP API 與 Python/TypeScript/Go SDK 的連線認證、標準響應格式、錯誤碼、非同步任務輪詢及完整端點總覽。
---

# HTTP API 與 SDK 約定

所有 OpenViking 客戶端均通過 HTTP 連線 `openviking-server`（預設地址：`http://localhost:1933`）。

## 服務地址與認證

鑑權模式（`dev`、`api_key`、`trusted`、`oidc`、`ldap`）詳見[身份認證](../../operate/security/authentication.md)。

| 請求頭 | 說明 |
|---|---|
| `Authorization: Bearer <key>` | 推薦的 API Key 憑據頭（備選：`X-API-Key: <key>`） |
| `X-OpenViking-Account` | 帳號 ID；用於 `trusted`/`dev` 模式或透傳身份的閘道器（`api_key` 模式忽略） |
| `X-OpenViking-User` | 使用者 ID；用於 `trusted`/`dev` 模式或透傳身份的閘道器（`api_key` 模式忽略） |
| `X-OpenViking-Actor-Peer` | 可選的委託呼叫方 Peer ID |
| `X-Request-ID` | 客戶端傳入的請求關聯 ID |

- 僅當 `auth_mode` 與 `server.root_api_key` 均未設定時自動進入 `dev` 模式並跳過認證；`/health` 和 `/ready` 始終無需認證。
- 裸 HTTP 匯入本地檔案時須先呼叫 `POST /api/v1/resources/temp_upload`（本地目錄先打成 `.zip`；預設 `upload_mode=local`，僅在分散式共享上傳時傳 `shared`）再傳 `temp_file_id`。`POST /api/v1/resources` 可直接接收遠端 URL，不接受宿主機本地路徑。Python SDK（`ovcli.conf` 中設定 `upload.mode = "shared"`）和 `ov` CLI（`OPENVIKING_UPLOAD_MODE=shared`）會自動上傳本地檔案。

## SDK 與 CLI

| SDK | 安裝命令 | 完整示例 |
|---|---|---|
| Python | `pip install openviking-sdk` | [`sdk/python/README_CN.md`](https://github.com/volcengine/OpenViking/blob/main/sdk/python/README_CN.md) |
| TypeScript（Node.js 18+） | `npm install @openviking/sdk` | [`sdk/typescript/README_CN.md`](https://github.com/volcengine/OpenViking/blob/main/sdk/typescript/README_CN.md) |
| Go（不含舊 `agent_id`） | `go get github.com/volcengine/OpenViking/sdk/go` | [`sdk/go/README_CN.md`](https://github.com/volcengine/OpenViking/blob/main/sdk/go/README_CN.md) |

**Python SDK**

```python
from openviking_sdk import SyncHTTPClient
client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key", timeout=120.0)
client.initialize()  # 用完呼叫 client.close()
```

**TypeScript SDK**

```ts
import { OpenVikingClient } from "@openviking/sdk";
const client = new OpenVikingClient({ baseUrl: "http://localhost:1933", apiKey: "your-key" });
const results = await client.search("部署文件", { targetUri: "viking://resources" });
```

**Go SDK**

```go
client, err := openviking.NewClient(openviking.Config{BaseURL: "http://localhost:1933", APIKey: "your-key"})
if err != nil { return err }
defer client.CloseIdleConnections()
```

**HTTP API**

```bash
curl "http://localhost:1933/api/v1/fs/ls?uri=viking://" -H "Authorization: Bearer your-key"
```

- **請求關聯**：可從基礎客戶端派生共享連線池的輕量檢視（不修改基礎例項）：Python `client.with_options(request_id=id)`、TypeScript `client.withOptions({ requestId: id })`、Go `client.WithOptions(openviking.ClientOptions{RequestID: id})`；空串或純空白 ID 保留基礎請求頭。
- **客戶端配置與 CLI**：Python `SyncHTTPClient`/`AsyncHTTPClient`（顯式引數覆蓋檔案配置，預設超時 `60s`）與 `ov` CLI 共用 `~/.openviking/ovcli.conf`（`OPENVIKING_CLI_CONFIG_FILE`）。詳見[客戶端配置](../config/client.md)、[CLI 參考](../cli/ov.md)和[CLI 配置](../cli/cli-config.md)。

## 標準響應格式與錯誤碼

常規 JSON 介面統一返回以下標準響應格式（檔案下載、SSE、Metrics 與 WebDAV 使用各介面專屬格式）：

```json
{"status": "ok", "result": {"uri": "viking://resources/docs/"}}
```

```json
{"status": "error", "error": {"code": "NOT_FOUND", "message": "Resource not found: viking://resources/nonexistent/"}}
```

- 頂層 `status` 表示傳輸/API 請求是否成功（`result` 內的業務狀態如 `"accepted"` 或任務狀態不屬於傳輸錯誤）。同步處理失敗一律返回非 2xx 與 `status="error"`；Python HTTP SDK 會丟擲對應的 `OpenVikingError` 子類（如 `ProcessingError`）。
- 請求校驗失敗（JSON 格式錯、缺參或值非法）統一返回 HTTP `400`、`error.code="INVALID_ARGUMENT"` 及可選 `error.details.validation_errors`（不返回 FastAPI 原生 `{"detail": ...}`）。

| 錯誤碼 | HTTP | 說明 | 錯誤碼 | HTTP | 說明 |
|---|---|---|---|---|---|
| `OK` | 200 | 成功 | `DEADLINE_EXCEEDED` | 504 | 操作或遠端抓取超時 |
| `INVALID_ARGUMENT` | 400 | 引數非法、缺 `recursive=true` 或域名不存在 | `UNAVAILABLE` | 503 | 服務或來源站不可用 |
| `INVALID_URI` | 400 | 無效 Viking URI 格式 | `PROCESSING_ERROR` | 500 | 資源或語義處理失敗 |
| `UNAUTHENTICATED` | 401 | 缺少或無效的 API Key | `INTERNAL` | 500 | 服務端內部錯誤、鎖損壞或解密失敗 |
| `PERMISSION_DENIED` | 403 | 許可權不足 | `UNIMPLEMENTED` | 501 | 功能未實現 |
| `NOT_FOUND` | 404 | 資源未找到 | `EMBEDDING_FAILED` | 500 | Embedding 生成失敗 |
| `ALREADY_EXISTS` | 409 | 資源已存在 | `VLM_FAILED` | 500 | VLM 呼叫失敗 |
| `CONFLICT` | 409 | 進行中任務或路徑鎖競爭衝突 | `SESSION_EXPIRED` | 410 | 會話已過期 |
| `FAILED_PRECONDITION` | 412 | 前置條件不滿足 | `NOT_INITIALIZED` | — | 客戶端/元件未初始化（須先 `initialize()`） |
| `RESOURCE_EXHAUSTED` | 429 | 超出速率限制 | | | |

## 非同步任務輪詢

資源匯入、會話提交、規則編譯、索引重建、非同步匯出/備份等後臺操作會返回 `task_id`（通常為 HTTP `202`）。建議輪詢 `GET /api/v1/tasks/{task_id}` 直至 `result.status` 變為 `"completed"`，並顯式處理 `"failed"` 或 `"cancelled"`，而非依賴 `wait=true` 或全域 `POST /api/v1/system/wait`：

```json
{"status": "ok", "result": {"task_id": "tsk_01j9x", "status": "completed", "result": {}}}
```

## API 端點總覽

以下目錄以服務端實際掛載路由為準，每組標題跳轉對應詳細頁（詳細頁僅展示真實支援的 SDK/CLI Tab）。

### [資源與 Watch](resources.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/v1/resources/temp_upload` | 上傳後續匯入所需的臨時檔案 |
| GET | `/api/v1/uploads/limits` | 獲取伺服器上傳限制 |
| POST | `/api/v1/uploads` | 建立分片上傳工作階段 |
| PUT | `/api/v1/uploads/{upload_id}/files/{file_index}/parts/{part_number}` | 上傳檔案的一個分片 |
| GET | `/api/v1/uploads/{upload_id}` | 獲取上傳工作階段已收到的分片 |
| POST | `/api/v1/uploads/{upload_id}/complete` | 完成上傳工作階段 |
| DELETE | `/api/v1/uploads/{upload_id}` | 中止上傳工作階段 |
| POST / DELETE | `/api/v1/resources` | 從 URL/臨時檔案新增資源，或刪除共享資源 |
| POST | `/api/v1/resources/cp` | 在共享資源子樹內複製資源 |
| POST | `/api/v1/resources/mv` | 在共享資源子樹內移動或重新命名資源 |
| GET | `/api/v1/watches`, `/api/v1/watches/{task_id}` | 列出 watch、按 `to_uri` 或任務 ID 查詢 |
| PATCH | `/api/v1/watches`, `/api/v1/watches/{task_id}` | 按 `to_uri` 或任務 ID 更新 watch |
| DELETE | `/api/v1/watches`, `/api/v1/watches/{task_id}` | 按 `to_uri` 或任務 ID 刪除 watch |
| POST | `/api/v1/watches/trigger`, `/api/v1/watches/{task_id}/trigger` | 按 `to_uri` 或任務 ID 觸發 watch |

### [內容](content.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/v1/content/read` | 讀取完整內容（L2） |
| GET | `/api/v1/content/abstract` | 讀取摘要（L0） |
| GET | `/api/v1/content/overview` | 讀取概覽（L1） |
| GET | `/api/v1/content/download` | 下載原始檔案位元組 |
| POST | `/api/v1/content/write` | 寫入內容並重新整理語義索引 |
| POST | `/api/v1/content/batch-write` | 寫入多個檔案並重新整理索引 |
| POST | `/api/v1/content/set_tags` | 設定檢索標籤 |
| POST | `/api/v1/content/batch_set_tags` | 批次設定 1～50 個 URI 的檢索標籤 |
| POST | `/api/v1/content/reindex` | 重建語義或向量索引 |

### [檔案系統與 WebDAV](filesystem.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/v1/fs/ls` | 列出目錄 |
| GET | `/api/v1/fs/tree` | 獲取目錄樹 |
| GET | `/api/v1/fs/stat` | 獲取資源狀態 |
| GET | `/api/v1/fs/attrs` | 獲取邏輯擴充套件屬性 |
| PATCH | `/api/v1/fs/attrs/metadata` | 更新非索引外部後設資料（單條或批次） |
| POST | `/api/v1/fs/attrs/set_tags` | 設定檢索標籤（相容別名） |
| POST | `/api/v1/fs/mkdir` | 建立目錄 |
| DELETE | `/api/v1/fs` | 刪除資源 |
| POST | `/api/v1/fs/cp` | 複製檔案或目錄及其向量記錄 |
| POST | `/api/v1/fs/mv` | 移動或重新命名資源 |
| OPTIONS | `/webdav/resources`, `/webdav/resources/{resource_path}` | 查詢 WebDAV 能力 |
| PROPFIND | `/webdav/resources`, `/webdav/resources/{resource_path}` | 查詢資源屬性 |
| GET / HEAD | `/webdav/resources`, `/webdav/resources/{resource_path}` | 讀取檔案或目錄 |
| PUT | `/webdav/resources`, `/webdav/resources/{resource_path}` | 寫入 UTF-8 文本檔案 |
| DELETE | `/webdav/resources`, `/webdav/resources/{resource_path}` | 刪除檔案或目錄 |
| MKCOL | `/webdav/resources`, `/webdav/resources/{resource_path}` | 建立目錄 |
| MOVE | `/webdav/resources`, `/webdav/resources/{resource_path}` | 移動或重新命名資源 |

### [檢索](retrieval.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/v1/search/find` | 語義搜尋 |
| POST | `/api/v1/search/search` | 上下文感知搜尋（`mode="context"` 返回可注入的組裝上下文） |
| POST | `/api/v1/search/grep` | 內容模式搜尋 |
| POST | `/api/v1/search/glob` | 檔案模式匹配 |

### [會話](sessions.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST / GET | `/api/v1/sessions` | 建立或列出會話 |
| GET / DELETE | `/api/v1/sessions/{session_id}` | 獲取或刪除會話 |
| PATCH | `/api/v1/sessions/{session_id}/config` | 更新可變會話配置 |
| GET | `/api/v1/sessions/{session_id}/tool-results` | 列出外接工具結果 |
| GET | `/api/v1/sessions/{session_id}/tool-results/{tool_result_id}` | 讀取工具結果 |
| GET | `/api/v1/sessions/{session_id}/tool-results/{tool_result_id}/search` | 在工具結果內搜尋 |
| GET | `/api/v1/sessions/{session_id}/context` | 獲取組裝後的上下文 |
| GET | `/api/v1/sessions/{session_id}/archives/{archive_id}` | 獲取會話歸檔 |
| POST | `/api/v1/sessions/history` | 搜尋、讀取或概覽已儲存歷史（面向模型的文本） |
| POST | `/api/v1/sessions/{session_id}/commit` | 歸檔會話並提取記憶 |
| POST | `/api/v1/sessions/{session_id}/archives/{archive_id}/retry` | 重試失敗或無主的會話歸檔 |
| POST | `/api/v1/sessions/{session_id}/messages` | 新增單條訊息 |
| POST | `/api/v1/sessions/{session_id}/messages/batch` | 批次新增訊息 |

### [記憶與 Agent 進化](memory.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/v1/agent-evolution/experiences/trajectories` | 分頁查詢消費過指定 Experience 的 Trajectory |
| GET | `/api/v1/agent-evolution/experiences/outcomes` | 聚合消費過指定 Experience 的 Trajectory 結果分佈 |

### [技能](skills.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET / POST | `/api/v1/skills` | 列出或新增技能 |
| POST | `/api/v1/skills/find` | 搜尋技能 |
| POST | `/api/v1/skills/validate` | 校驗技能資料 |
| GET | `/api/v1/skills/{skill_name}` | 獲取技能 |
| GET | `/api/v1/skills/{skill_name}/audit` | 查詢技能歸屬與修改歷史 |
| PUT / DELETE | `/api/v1/skills/{skill_name}` | 更新或刪除技能 |

### [MCP 與即時上下文](live-context-and-mcp.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/v1/mcps/validate` | 校驗 MCP Server 連線並發現工具（不儲存） |
| POST / GET | `/api/v1/mcps` | 註冊 MCP Server 或列出已註冊服務 |
| GET / DELETE | `/api/v1/mcps/{name}` | 檢視或刪除 MCP Server 及其工具目錄 |
| GET | `/api/v1/mcps/status` | 檢查 MCP Server 連通性 |
| POST | `/api/v1/mcps/{name}/sync` | 同步工具目錄並報告受影響的即時上下文掛載 |
| POST | `/api/v1/mcps/find` | 語義檢索 MCP 工具 |
| POST | `/api/v1/mcps/invoke` | 呼叫 MCP 工具 |
| POST / DELETE | `/api/v1/mcps/mount` | 建立/替換或刪除單個 MCP 即時上下文節點 |
| POST | `/api/v1/mcps/batch-mount` | 批次建立或替換即時上下文節點 |
| POST | `/api/v1/mcps/batch-unmount` | 批次刪除掛載及其節點 |
| GET | `/api/v1/mcps/mounts` | 查詢 MCP Server 或工具的掛載 |

### [規則（Beta）](rules.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/v1/rules/search` | 按任務上下文召回適用的 active 規則 |

### [快照](snapshots.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/v1/snapshot/commit` | 建立快照 |
| GET | `/api/v1/snapshot/log` | 檢視快照歷史 |
| GET | `/api/v1/snapshot/versions` | 列出檔案原生快照歷史 |
| POST | `/api/v1/snapshot/restore` | 恢復歷史快照 |
| GET | `/api/v1/snapshot/show` | 檢視快照或其中的檔案 |
| GET | `/api/v1/snapshot/diff` | 對比快照 |
| GET | `/api/v1/snapshot/diff-paths` | 分頁列出變化的原始檔 |
| GET | `/api/v1/snapshot/ignore` | 讀取快照忽略規則 |
| PUT / DELETE | `/api/v1/snapshot/ignore` | 替換或清空快照忽略規則 |

### [OVPack 與資產](ovpack.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/v1/pack/export` | 匯出 `.ovpack` |
| POST | `/api/v1/pack/import` | 匯入 `.ovpack` |
| POST | `/api/v1/pack/backup` | 備份公開作用域 |
| POST | `/api/v1/pack/restore` | 恢復帳號備份包 |
| POST | `/api/v1/admin/full-backup` | 僅 ROOT：非同步備份全部帳號 |
| POST | `/api/v1/admin/full-restore` | 僅 ROOT：使用 shared 清單和分片上傳 ID 非同步恢復全部帳號 |
| POST | `/api/v1/admin/full-restore/upload` | 僅 ROOT：將全量恢復輸入上傳至 `viking://upload` 管理暫存區 |
| GET | `/api/v1/pack/download/{task_id}` | 下載單檔案 `.ovpack`，或列出分片/全量備份的檔案清單 |
| GET | `/api/v1/pack/download/{task_id}/manifest` | 下載 `manifest.json` 或 `full-dump.json` |
| GET | `/api/v1/pack/download/{task_id}/parts/{part_index}` | 下載多檔案分片匯出/備份的單個分片 |
| POST | `/api/v1/openviking-assets/resolve` | 解析校驗 Catalog 與 Manifest，返回標準化資產計劃 |
| POST | `/api/v1/openviking-assets/preflight` | 只讀校驗 Git 倉庫與 ref 訪問許可權 |

### [管理員](admin.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/v1/admin/metric-inventory` | 流式匯出離線報表後設資料清單（僅 ROOT） |
| GET / PATCH | `/api/v1/admin/configuration` | 獲取或更新叢集層執行時配置 |
| POST | `/api/v1/admin/configuration/test-model` | 測試草稿模型或 Embedding 連線（不儲存） |
| GET | `/api/v1/studio/features` | 獲取 Studio 功能開關（任何已認證使用者） |
| PATCH | `/api/v1/admin/studio/features` | 更新 Studio 功能開關（ROOT） |
| POST | `/api/v1/admin/restart` | 請求支援的服務端程序優雅重啟（僅 ROOT） |
| GET / PATCH | `/api/v1/admin/accounts/{account_id}/configuration` | 獲取或更新帳號層執行時配置及 Agent 進化開關 |
| GET / PUT | `/api/v1/admin/agent-evolution` | 獲取或更新 Agent 進化狀態（deprecated） |
| GET / PATCH | `/api/v1/admin/accounts/{account_id}/settings` | 獲取或更新存量帳號配置（deprecated） |
| GET | `/api/v1/admin/accounts/{account_id}/memory-templates` | 列出可編輯記憶模板、預設值及生效值 |
| GET | `/api/v1/admin/accounts/{account_id}/memory-templates/{memory_type}` | 查詢單個記憶模板 |
| PUT / DELETE | `/api/v1/admin/accounts/{account_id}/memory-templates/{memory_type}` | 釋出記憶模板覆蓋，或刪除覆蓋恢復預設 |
| POST / GET | `/api/v1/admin/accounts` | 建立帳號（及首個管理員）或列出帳號 |
| POST | `/api/v1/admin/migrate` | 預留遷移入口（僅 ROOT；當前返回 400） |
| GET / DELETE | `/api/v1/admin/accounts/{account_id}` | 獲取單個帳號的無憑據後設資料或刪除帳號 |
| POST / GET | `/api/v1/admin/accounts/{account_id}/users` | 註冊使用者或列出使用者 |
| GET / DELETE | `/api/v1/admin/accounts/{account_id}/users/{user_id}` | 獲取使用者成員資訊或移除使用者 |
| GET / PATCH | `/api/v1/admin/accounts/{account_id}/users/{user_id}/settings` | 獲取或更新使用者新增位置、記憶策略與隱私設定 |
| GET | `/api/v1/user-settings/add-locations` | 讀取當前使用者新增位置（deprecated） |
| PATCH / DELETE | `/api/v1/user-settings/add-locations` | 更新或清除當前使用者新增位置（deprecated） |
| GET / PUT | `/api/v1/admin/accounts/{account_id}/users/{user_id}/frozen-file` | 查詢（`path`）或凍結/解凍 USER 檔案 |
| GET | `/api/v1/admin/accounts/{account_id}/users/{user_id}/mcp-tools` | 獲取使用者允許的 MCP 工具 |
| PUT | `/api/v1/admin/accounts/{account_id}/users/{user_id}/mcp-tools` | 設定使用者允許的 MCP 工具 |
| POST | `/api/v1/admin/accounts/{account_id}/users/{user_id}/prune-preset-summaries` | 移除使用者已儲存、與內建文字相同的預設目錄摘要；query `dry_run` |
| POST | `/api/v1/admin/accounts/{account_id}/prune-preset-summaries` | 移除帳號已儲存、與內建文字相同的 `agent` / `resources` 預設目錄摘要，以及內建系統資產的已儲存副本；query `dry_run` |
| PUT | `/api/v1/admin/accounts/{account_id}/users/{user_id}/role` | 在 USER 與 ADMIN 間變更角色 |
| POST | `/api/v1/admin/accounts/{account_id}/users/{user_id}/key` | 重新生成使用者 API Key |
| POST / GET | `/api/v1/admin/accounts/{account_id}/groups` | 建立或列出使用者組 |
| DELETE | `/api/v1/admin/accounts/{account_id}/groups/{group_id}` | 刪除使用者組 |
| GET | `/api/v1/admin/accounts/{account_id}/groups/{group_id}/members` | 列出使用者組成員 |
| PUT / DELETE | `/api/v1/admin/accounts/{account_id}/groups/{group_id}/members` | 批次新增或移除使用者組成員 |

### [上傳審核](approvals.md)

| 方法 | 路徑 | 說明 |
|--------|------|-------------|
| GET | `/api/v1/approvals` | 列出上傳審核紀錄（審核者：整個帳戶；其他人：自己的） |
| GET | `/api/v1/approvals/summary` | 統計待審數量 |
| GET | `/api/v1/approvals/{approval_id}` | 讀取單筆審核紀錄 |
| GET | `/api/v1/approvals/{approval_id}/tree` | 列出上傳的暫存檔案 |
| GET | `/api/v1/approvals/{approval_id}/content` | 預覽單一暫存檔案 |
| POST | `/api/v1/approvals/{approval_id}/approve` | 核准並匯入上傳內容（ADMIN、ROOT） |
| POST | `/api/v1/approvals/{approval_id}/reject` | 附備註退回上傳內容（ADMIN、ROOT） |
| POST | `/api/v1/approvals/{approval_id}/withdraw` | 撤回自己的待審上傳 |
| POST | `/api/v1/approvals/{approval_id}/retry` | 重新執行失敗的匯入（ADMIN、ROOT） |
| POST | `/api/v1/approvals/batch` | 一次核准或退回最多 100 筆上傳 |

### [訪問控制（ACL）](acl.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/v1/acl` | 獲取資源的直接、繼承和有效 ACL |
| PUT / DELETE | `/api/v1/acl` | 替換或清空資源的直接 ACL |
| POST | `/api/v1/acl/grant` | 設定單個 principal 的直接許可權級別 |
| POST | `/api/v1/acl/revoke` | 刪除單個 principal 的直接授權 |

### [隱私配置](privacy.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/v1/privacy-configs` | 列出隱私配置分類 |
| GET | `/api/v1/privacy-configs/tree` | 樹形列出目標和欄位後設資料（不返回值） |
| POST | `/api/v1/privacy-configs/scan` | 掃描或修復正文中的登記值 |
| POST | `/api/v1/privacy-configs/seal` | 把登記值替換為引用（可選登記新 token） |
| GET | `/api/v1/privacy-configs/{category}` | 列出分類目標 |
| GET / POST | `/api/v1/privacy-configs/{category}/{target_key}` | 獲取生效配置，或寫入並激活新版本 |
| PATCH / DELETE | `/api/v1/privacy-configs/{category}/{target_key}` | 原子合併欄位（不存在則建立），或刪除目標及全部版本 |
| GET | `/api/v1/privacy-configs/{category}/{target_key}/fields` | 列出不含明文的安全欄位後設資料 |
| GET / DELETE | `/api/v1/privacy-configs/{category}/{target_key}/field` | 獲取/顯式讀取欄位，或刪除當前欄位 |
| POST | `/api/v1/privacy-configs/resolve` | 按 reference/URI 顯式讀取欄位值 |
| GET | `/api/v1/privacy-configs/{category}/{target_key}/versions` | 列出配置版本 |
| GET | `/api/v1/privacy-configs/{category}/{target_key}/versions/{version}` | 獲取指定版本 |
| POST | `/api/v1/privacy-configs/{category}/{target_key}/activate` | 啟用指定版本 |
| DELETE | `/api/v1/privacy-configs/selector` | 按 URI/reference 刪除目標或欄位 |

### [系統、任務、觀測與指標](system-and-ops.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/health` | 基礎健康檢查（無需認證） |
| GET | `/ready` | AGFS、VectorDB、API Key 管理器與 Embedding 就緒檢查（無需認證） |
| GET | `/api/v1/system/status` | 系統狀態 |
| POST | `/api/v1/system/wait` | 等待後臺處理完成 |
| POST | `/api/v1/system/consistency` | 檔案系統與向量索引一致性檢查 |
| POST | `/api/v1/tasks/emit` | 提交任務（當前支援 `directory_expire`） |
| GET | `/api/v1/tasks/{task_id}` | 獲取後臺任務 |
| POST | `/api/v1/tasks/{task_id}/cancel` | 取消後臺任務 |
| GET | `/api/v1/tasks` | 列出後臺任務 |
| GET | `/api/v1/tasks/events` | 串流推送後臺任務變更（SSE） |
| GET | `/api/v1/tasks/summary` | 彙總近 24 小時任務結果 |
| GET | `/api/v1/observer/queue` | 佇列狀態 |
| GET | `/api/v1/observer/vikingdb` | VikingDB 狀態 |
| GET | `/api/v1/observer/models` | 模型狀態 |
| GET | `/api/v1/observer/lock` | 鎖狀態 |
| GET | `/api/v1/observer/retrieval` | 檢索狀態 |
| GET | `/api/v1/observer/filesystem` | 檔案系統狀態 |
| GET | `/api/v1/observer/system` | 聚合執行狀態 |
| GET | `/metrics` | Prometheus 指標 |

### [閘道器管理](gateway.md)

內嵌閘道器複用服務端埠，獨立閘道器使用自身埠。OpenViking API Key 決定帳號作用域；修改上游與上下文配置須攜帶閘道器管理金鑰，未設金鑰的本地 dev 模式除外。

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/context/admin/access` | 讀取呼叫方許可權與部署告警 |
| GET | `/context/admin/guides` | 讀取客戶端使用的閘道器地址 |
| GET | `/context/admin/tools` | 列出呼叫方可用的 OpenViking 工具 |
| GET | `/context/admin/upstreams/{identifier}` | 讀取單個上游 |
| GET | `/context/admin/policies/{identifier}` | 讀取單個上下文配置 |
| GET | `/context/admin/keys/{identifier}` | 讀取單個閘道器金鑰（不含金鑰本身） |
| GET | `/context/admin/overview` | 讀取呼叫方可見範圍內的用量概覽 |
| GET | `/context/admin/logs` | 讀取呼叫方可見的請求日誌 |
| GET | `/context/admin/upstreams` | 列出本帳號的上游 |
| PUT / DELETE | `/context/admin/upstreams/{identifier}` | 建立/替換或刪除上游 |
| POST | `/context/admin/upstreams/{identifier}/test` | 測試上游連線或模型 |
| POST | `/context/admin/upstreams/{identifier}/models` | 使用已儲存的上游設定拉取模型 ID |
| POST | `/context/admin/upstreams/import-vlm` | 把服務端 VLM 配置匯入為上游（僅內嵌部署） |
| GET | `/context/admin/policies` | 列出本帳號的上下文配置 |
| PUT / DELETE | `/context/admin/policies/{identifier}` | 建立/替換或刪除上下文配置 |
| GET / POST | `/context/admin/keys` | 列出可見閘道器金鑰或簽發新金鑰 |
| DELETE | `/context/admin/keys/{identifier}` | 吊銷閘道器金鑰 |
| POST | `/context/admin/keys/{identifier}/capture/reset` | 將對話改存到新的 OpenViking 會話 |
| DELETE | `/context/admin/users/{user_id}/data` | admin/root：刪除某個使用者的閘道器資料 |
| DELETE | `/context/admin/account/data` | root：刪除整個帳號的閘道器資料 |
| POST | `/context/host/upstreams/test` | 供前置服務測試未儲存的上游（僅 `host_routing`，無需憑證） |
| POST | `/context/host/upstreams/models` | 供前置服務拉取未儲存上游的模型 ID（僅 `host_routing`，無需憑證） |

### [Agent Runtime、Compile 與 VikingBot](agents-and-bot.md)

| 方法 | 路徑 | 說明 |
|---|---|---|
| POST | `/api/v1/compile/create` | 建立持久 Compile 配置並標記輸出目錄 |
| POST | `/api/v1/compile` | 建立非同步 Compile 任務 |
| GET | `/api/v1/compile/config` | 按 `compile_name` 讀取配置 |
| POST | `/api/v1/compile/config/update` | 按 `compile_name` 更新配置 |
| GET | `/api/v1/compile/configs` | 列出可見配置 |
| GET | `/api/v1/compile/runs` | 按 `compile_name` 列出執行記錄 |
| GET | `/api/v1/compile/runs/{task_id}` | 按 `compile_name` 和 `task_id` 讀取 run |
| GET | `/api/v1/compile/runs/{task_id}/outputs` | 由快照推導執行產出 |
| POST | `/api/v1/compile/embeddings` | 生成 Compile 臨時路由文本的向量 |
| GET | `/api/v1/compile/capabilities` | 檢查 Compile 可用性 |
| GET | `/api/v1/compile/submissions/{key}` | 按提交鍵查詢任務 |
| GET | `/bot/v1/health` | VikingBot 健康檢查 |
| POST | `/bot/v1/chat` | VikingBot 非流式對話 |
| POST | `/bot/v1/chat/stream` | VikingBot 流式對話 |
| POST | `/bot/v1/feedback` | 提交 VikingBot 回答反饋 |
| POST | `/bot/v1/sessions/{session_id}/interrupt` | 中斷活躍或排隊中的 VikingBot 會話 |
| POST | `/bot/v1/sessions/{session_id}/steer` | 向活躍流式會話傳送追加輸入 |
| POST | `/bot/v1/compile` | 已停用；返回新 Compile 介面遷移提示 |
| GET | `/bot/v1/compile/{task_id}` | 已停用；返回 Task 介面遷移提示 |
| POST | `/bot/v1/compile/{task_id}/cancel` | 已停用；返回 Task 取消介面遷移提示 |

呼叫 `POST /api/v1/compile` 時，未指定 `compile_name` 的請求由 `to` 和 `skill` 決定編譯模式。

| 目標目錄（`to`） | `skill` | 模式 |
|---|---|---|
| `viking://~/memories/rules` | 不傳 | [規則編譯](rules.md) |
| `viking://~/memories` 或其下的記憶型別目錄 | `memory` | [記憶整理](../../features/memory-consolidation.md) |
| 支援的資源、記憶型別或技能目錄 | Skill URI | [按指定 Skill 編譯](agents-and-bot.md) |

規則編譯的目標只能是當前使用者的規則根目錄。其他模式不能寫入該目錄或其子目錄。

## 相關文件

- [客戶端配置（`ovcli.conf`）](../config/client.md)
- [服務端配置（`ov.conf`）](../config/server.md)
- [CLI 參考（`ov`）](../cli/ov.md)
- [身份認證](../../operate/security/authentication.md)
