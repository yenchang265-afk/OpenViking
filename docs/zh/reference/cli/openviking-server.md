---
description: openviking-server 與 openviking-gateway 的完整命令、子命令、啟動引數、服務角色與環境變數參考。
---

# `openviking-server` CLI 命令參考

`openviking-server` 是 OpenViking 服務端可執行入口，用於啟動 HTTP/MCP 服務、執行配置嚮導、執行離線診斷以及匯入本地對話日誌。獨立閘道器部署另提供 `openviking-gateway` 命令。客戶端 CLI 請見[`ov` CLI 參考](./ov.md)，`ov.conf` 欄位說明請見[服務端配置](../config/server.md)。

## 可執行入口總覽

| 命令 | 用途 | 配置檔案 |
|---|---|---|
| `openviking-server [選項]` | 啟動 OpenViking 服務端 | `ov.conf`（`--config` → `OPENVIKING_CONFIG_FILE` → `~/.openviking/ov.conf` → `/etc/openviking/ov.conf`） |
| `openviking-server init` | 互動式建立或更新 `ov.conf` | `ov.conf` |
| `openviking-server doctor` | 離線與啟動前檢查（無需服務端執行） | `ov.conf` |
| `openviking-server ingest <子命令>` | 將本地 Agent 宿主對話日誌回放到 OpenViking | `ov.conf` 的 `ingest` 段（或環境變數） |
| `openviking-gateway [init]` | 初始化或啟動獨立 OpenViking 上下文 API | `gateway.conf`（`--config` → `OPENVIKING_GATEWAY_CONFIG_FILE` → `~/.openviking/gateway.conf` → `/etc/openviking/gateway.conf`） |

`--config <path>`（或 `--config=<path>`）會在匯入 `openviking` 之前預解析並寫入 `OPENVIKING_CONFIG_FILE`，對 `init`、`doctor`、`ingest` 和啟動服務統一生效。

## 啟動服務端（`openviking-server`）

```bash
openviking-server [選項]
```

在互動式終端下且四級查詢鏈均未找到 `ov.conf` 時，`openviking-server` 會提示是否立即執行 `openviking-server init`。非互動環境（Docker、CI、systemd）會跳過提示並以退出碼 `1` 終止。

### 啟動引數

| 引數 | 型別 / 可選值 | 預設值 | 說明 |
|---|---|---|---|
| `--config` | `<path>` | 四級查詢鏈 | 指定 `ov.conf` 路徑（同步設定 `OPENVIKING_CONFIG_FILE`） |
| `--host` | `<host>` | `ov.conf` `server.host`（`127.0.0.1`） | 監聽地址（傳 `all` 取消監聽地址覆蓋） |
| `--port` | `<int>` | `ov.conf` `server.port`（`1933`） | 監聽埠 |
| `--workers` | `<int>`（`>= 1`） | `ov.conf` `server.workers`（`1`） | Uvicorn worker 程序數，各 worker 載入相同角色 |
| `--roles` | `api`、`queue_worker`、`scheduler` 的逗號分隔組合 | `ov.conf` `server.roles`（全部三個） | 可組合的服務角色（覆蓋 `server.roles`） |
| `--with-bot`, `--bot` | 開關 | `ov.conf` `server.with_bot`（`false`） | 啟用 VikingBot 代理並拉起託管 VikingBot 閘道器（要求包含 `api` 角色） |
| `--bot-port` | `<int>` | `18790` | 託管 VikingBot 閘道器監聽埠 |
| `--enable-bot-logging` | 開關 | 啟用 bot 時預設 `true` | 將託管 VikingBot 輸出寫入日誌檔案 |
| `--disable-bot-logging` | 開關 | `false` | 停用 VikingBot 日誌檔案 |
| `--bot-log-dir` | `<dir>` | `{storage.workspace 或 ~/.openviking/data}/bot/logs` | 託管 VikingBot 日誌目錄 |
| `--version` | 開關 | — | 列印 `openviking-server <version>` 並退出 |
| `-h`, `--help` | 開關 | — | 顯示幫助並退出 |

### 可組合服務角色（`--roles`）

配合共享儲存後端擴充套件時，可將不同職責拆分到獨立程序：

```bash
# HTTP / MCP / Studio 介面層
openviking-server --config /etc/openviking/ov.conf --roles api --workers 4

# QueueFS 後臺任務消費層
openviking-server --config /etc/openviking/ov.conf --roles queue_worker --workers 2

# Watch、Compile、Session 空閒與分散式到期排程層
openviking-server --config /etc/openviking/ov.conf --roles scheduler
```

| 角色 | 執行內容 |
|---|---|
| `api` | 業務 HTTP/MCP 路由；按配置掛載 Studio、OAuth 與內嵌閘道器 |
| `queue_worker` | QueueFS 佇列任務消費與分散式到期回呼 |
| `scheduler` | Watch、Compile、Session 空閒與歸檔規則清理掃描；啟用 Redis 到期時託管獨立到期釋出程序（Expiry publisher） |

所有節點均暴露 `/health`、`/ready` 及需鑑權的 `/api/v1/system/{status,wait,consistency}`（`/metrics` 按配置開啟）。OAuth 和內嵌閘道器要求三個角色同進程執行；使用內建 VikingBot 的 Skill Compile 要求 `api` 與 `queue_worker` 同進程（除非配置 `compile_api.base_url` 指向共享 Compile Runtime）。完整生命週期與排空順序見[服務端配置](../config/server.md)。

## 配置嚮導（`openviking-server init`）

```bash
openviking-server init [--config /path/to/ov.conf]
```

互動式引導完成首次配置並寫入 `ov.conf`：

- Embedding 與 VLM 提供商及憑據（支援 OpenAI Codex OAuth 登入/匯入）
- 可選拉取並配置本地 Ollama `query_planner` 輕量模型
- 本地工作目錄與服務監聽/鑑權引數
- 可選開啟內嵌閘道器（API Key 模式下會生成 `ovgm_*` 管理金鑰）

按 `Ctrl+C` 取消時會以退出碼 `130` 退出，不會寫入半成品配置。

## 環境與配置診斷（`openviking-server doctor`）

```bash
openviking-server doctor [--config /path/to/ov.conf]
```

與探測執行中服務的 `ov health` 不同，`openviking-server doctor` 在無需啟動服務的情況下逐項校驗本地依賴與配置：

| 檢查項 | 校驗內容 |
|---|---|
| `Config` | 檔案存在、`${NAME}` 變數已解析、JSON 合法並通過服務端配置 schema 校驗 |
| `Python` | Python 執行時版本是否受支援 |
| `Native Engine` | 本地向量引擎與原生庫可用性 |
| `AGFS` | RAGFS 原生繫結可用性 |
| `Authentication` | 鑑權模式與必需憑據配置 |
| `Embedding` | 所配 Embedding 提供商連通性與憑據 |
| `VLM` | 所配 VLM 提供商連通性與憑據 |
| `Ollama` | 配置了 Ollama 時檢查本地服務可達性 |
| `VikingBot` | 啟用時檢查 VikingBot 可用性與認證 |
| `Disk` | `storage.workspace` 所在磁碟至少剩餘 1 GB 可用空間 |

**退出碼**：全部通過（含僅有警告）返回 `0`，任一項失敗返回 `1`。

## 對話日誌匯入（`openviking-server ingest`）

客戶端命令，將本地 Agent 宿主的對話日誌按游標增量回放到 OpenViking 服務端，游標預設存於 `~/.openviking/ingest`（或 `ov.conf` 的 `ingest.state_dir`）。宿主配置見[日誌匯入指南](../../agents/log-ingestion.md)。

```bash
openviking-server ingest <子命令> [選項]
```

| 子命令 | 選項 | 說明 |
|---|---|---|
| `list-sources` | — | 列出已註冊的宿主介面卡及當前 `ingest` 配置 |
| `status` | `-H`, `--harness <name>`（可重複） | 檢視游標庫中各會話已匯入訊息數與最近提交時間 |
| `backfill` | `-H`, `--harness <name>`（可重複）<br>`--since <ISO 日期>`（如 `2026-06-01`）<br>`--dry-run`<br>`--reset` | 一次性回放歷史日誌（`--dry-run` 只統計不連服務端；`--reset` 刪除並重建對應 OV 會話） |
| `watch` | `-H`, `--harness <name>`（可重複） | 增量輪詢新增或變更的日誌並回放 |
| `run` | — | 按各宿主配置的 `mode`（`backfill` / `watch` / `both`）依次執行 |

## 獨立閘道器（`openviking-gateway`）

獨立執行 OpenViking 上下文 API 程序，完全不讀取 `ov.conf` 或 `OPENVIKING_CONFIG_FILE`。

```bash
openviking-gateway init [--config /path/to/gateway.conf]
openviking-gateway [--config /path/to/gateway.conf]
```

| 子命令 / 引數 | 說明 |
|---|---|
| `init` | 互動式建立或更新 `gateway.conf`（探測 OpenViking `/health`、配置監聽地址與埠，並預設生成 `ovgm_*` 管理金鑰） |
| `--config <path>` | 指定配置檔案路徑（同步寫入 `OPENVIKING_GATEWAY_CONFIG_FILE`；預設依次查詢 `~/.openviking/gateway.conf` 和 `/etc/openviking/gateway.conf`） |

`openviking-gateway` 不接受 `--host`、`--port` 等其他啟動引數（傳入會報錯提示）。執行配置請寫入 `gateway.conf` 或使用 `OPENVIKING_GATEWAY_<欄位>` 環境變數，詳見[閘道器配置](../config/gateway.md)。

## 環境變數

| 環境變數 | 適用入口 | 說明 |
|---|---|---|
| `OPENVIKING_CONFIG_FILE` | `openviking-server`（全部子命令） | 指定 `ov.conf` 路徑（`--config` 優先） |
| `OPENVIKING_PUBLIC_BASE_URL` | `openviking-server` | 對外可達的服務基準地址，用於 MCP 上傳/下載連結（覆蓋 `server.public_base_url`） |
| `OPENVIKING_PROMPT_TEMPLATES_DIR` | `openviking-server` | 覆蓋自定義 Prompt 模板目錄 |
| `OV_RESOURCE_ID` | `openviking-server` | 部署資源標識，用於外部 `parser_api` 的 `X-OpenViking-Resource-Id` 與 `usage_reporter` |
| `FEISHU_APP_ID`、`FEISHU_APP_SECRET` | `openviking-server` | `parsers.feishu` 的飛書/Lark 應用憑據回退環境變數 |
| `OPENVIKING_INGEST_ENABLED` | `openviking-server ingest` | 通過環境變數開啟日誌匯入 |
| `OPENVIKING_INGEST_SERVER_URL` | `openviking-server ingest` | 日誌回放目標 OpenViking 服務端地址 |
| `OPENVIKING_INGEST_API_KEY` | `openviking-server ingest` | 日誌回放使用的 API Key |
| `OPENVIKING_GATEWAY_CONFIG_FILE` | `openviking-gateway` | 指定 `gateway.conf` 路徑（`--config` 優先） |
| `OPENVIKING_GATEWAY_<欄位>` | 嵌入與獨立閘道器 | 覆蓋閘道器任意標量或 JSON 物件配置項 |

`ov.conf` 中的 `${NAME}` 佔位符會在載入時展開為對應環境變數值；若變數未設定，服務會列出變數名與配置鍵路徑並中止啟動。

## 相關文件

- [服務端配置（`ov.conf`）](../config/server.md)
- [閘道器配置](../config/gateway.md)
- [`ov` CLI 參考](./ov.md)
- [自託管部署](../../operate/deployment/self-hosted.md)
- [VikingBot 使用指南](../../agents/vikingbot.md)
