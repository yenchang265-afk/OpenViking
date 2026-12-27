---
description: ovcli.conf 檔案查詢順序、ov config 多環境管理、憑據與選項優先順序以及 CLI 環境變數完整參考。
---

# CLI 配置與多環境管理

本頁說明 `ov` CLI 如何定位 `ovcli.conf`、如何通過 `ov config` 管理多套服務端連線配置，以及憑據、顯示語言和環境變數的生效優先順序。`ovcli.conf` 完整欄位表、`plugin` 外掛段和倉庫級工作區配置請見[客戶端配置](../config/client.md)。

## 配置檔案一覽

| 檔案 | 預設路徑 | 用途 |
|---|---|---|
| 當前 CLI 配置 | `~/.openviking/ovcli.conf` | 服務地址、憑據、身份頭、命令預設行為、上傳過濾及可選 `plugin` 段 |
| 命名配置 | `~/.openviking/ovcli.conf.<name>` | 儲存在當前配置檔案同目錄下的多套環境配置 |
| CLI 介面設定 | `~/.openviking/ovcli.settings.conf` | `ov language` 儲存的顯示語言（`{"language": "en"}` 或 `{"language": "zh-CN"}`） |
| Assets 憑據檔案 | `~/.openviking/openviking_assets_credentials.yaml` | `ov add-resource -m <manifest.yaml>` 使用的可選憑據別名 YAML |

連線遠端 API Key 服務端的最小 `ovcli.conf` 示例：

```json
{
  "url": "https://openviking.example.com",
  "api_key": "<user-or-admin-key>",
  "timeout": 120,
  "output": "table"
}
```

## 配置檔案解析順序

### `ov` CLI

`ov` 按兩級順序定位當前生效的配置檔案：

1. 環境變數 `OPENVIKING_CLI_CONFIG_FILE`（非空時具有最高優先順序；值為空會報配置錯誤；指向不存在的檔案時，需要連線服務端的命令會直接報錯）。
2. 預設路徑 `~/.openviking/ovcli.conf`。

以下本地命令無需預先存在 `ovcli.conf` 即可執行：`ov config`（交互向導）、`ov config add`、`ov config edit`、`ov config delete`、`ov config list`、`ov config switch`、`ov skills validate`、`ov language` 和 `ov version`。其餘命令均要求目標 `ovcli.conf` 存在。

> Python HTTP SDK（`SyncHTTPClient` / `AsyncHTTPClient`）採用四級查詢鏈（建構函式 `config_path` → `OPENVIKING_CLI_CONFIG_FILE` → `~/.openviking/ovcli.conf` → `/etc/openviking/ovcli.conf`），且顯式構造引數覆蓋檔案中的對應欄位。

### 命名配置存放位置

`ov config list`、`switch`、`add`、`edit` 與 `delete` 均在與當前生效檔案相同的目錄下管理命名配置：

```text
<active-config-dir>/ovcli.conf.<name>
```

未設定 `OPENVIKING_CLI_CONFIG_FILE` 時，命名配置位於 `~/.openviking/ovcli.conf.<name>`。

## 使用 `ov config` 管理多套配置

不帶引數執行 `ov config` 開啟互動式管理介面；指令碼與 Agent 自動化請使用子命令：

| 子命令 | 語法 | 用途 |
|---|---|---|
| `ov config` | `ov config` | 開啟互動式配置管理器（新增、編輯、切換、刪除） |
| `ov config show` | `ov config show` | 列印脫敏後的當前生效配置 |
| `ov config validate` | `ov config validate` | 校驗 JSON 語法、執行時引數、服務連通性與鑑權 |
| `ov config list` | `ov config list` | 列出全部已儲存配置並標記當前啟用項 |
| `ov config switch` | `ov config switch [name]` | 啟用 `<name>`（省略名稱時進入互動選擇器） |
| `ov config add ov-service` | `ov config add ov-service [選項]` | 非互動新增 OpenViking 託管服務配置 |
| `ov config add custom` | `ov config add custom [選項]` | 非互動新增自託管 / 自定義地址配置 |
| `ov config edit` | `ov config edit <name> [選項]` | 非互動修改或重新命名已儲存配置 |
| `ov config delete` | `ov config delete <name> [--force]` | 刪除已儲存配置（`--force` 可刪除無法解析的損壞檔案） |

### `ov config add` 與 `ov config edit` 選項

| 選項 | 適用子命令 | 說明 |
|---|---|---|
| `--name <name>` | `add ov-service`、`add custom` | 命名配置名稱（Agent 重試建議顯式指定以保證冪等；省略時自動生成） |
| `--new-name <name>` | `edit` | 重新命名已有配置 |
| `--url <url>` | `add custom`、`edit` | 服務端地址（`ov-service` 配置使用固定地址） |
| `--api-key-env <ENV>` | `add`、`edit` | 從環境變數 `<ENV>` 讀取 `api_key` 並寫入配置 |
| `--api-key-stdin` | `add`、`edit` | 從標準輸入讀取 `api_key`（與 `--api-key-env`、`--root-api-key-stdin` 互斥） |
| `--clear-api-key` | `edit` | 清除配置中的 `api_key` |
| `--root-api-key-env <ENV>` | `add custom`、`edit` | 從環境變數 `<ENV>` 讀取 `root_api_key` 並寫入配置 |
| `--root-api-key-stdin` | `add custom`、`edit` | 從標準輸入讀取 `root_api_key` |
| `--clear-root-api-key` | `edit` | 清除配置中的 `root_api_key` |
| `--account <account>` | `add`、`edit` | 設定 `account`（`X-OpenViking-Account`） |
| `--user <user>` | `add`、`edit` | 設定 `user`（`X-OpenViking-User`） |
| `--activate` | `add`、`edit` | 校驗通過後立即啟用為當前配置 |
| `--force` | `add`、`edit`、`delete` | 覆蓋同名配置（或強制刪除損壞配置） |

### 切換與欄位保留規則

- `ov config switch <name>` 會把 `ovcli.conf.<name>` 複製覆蓋到**當前生效檔案**（包括 `OPENVIKING_CLI_CONFIG_FILE` 指向的路徑）。如需切換預設 `~/.openviking/ovcli.conf`，請先取消該環境變數。
- 當 `OPENVIKING_CLI_CONFIG_FILE` 直接指向某個命名檔案 `ovcli.conf.<name>` 時，該配置會顯示為當前啟用項，選中期間無法刪除或重新命名。
- 編輯或重新命名配置會保留 `plugin` 等額外頂層鍵；切換配置時，若新配置省略 `plugin`，則保留當前生效檔案中已有的 `plugin` 段；若新配置顯式包含 `plugin`，則以新配置為準。
- 新的 `ov` 命令立即讀取變更後的檔案；已在執行的 Agent 記憶外掛需重啟後才會重新載入。

### 指令碼化配置示例

避免將金鑰留在 shell 歷史中，通過環境變數寫入並激活配置：

```bash
export OPENVIKING_API_KEY="your-user-or-admin-key"
ov config add custom \
  --name prod \
  --url https://openviking.example.com \
  --api-key-env OPENVIKING_API_KEY \
  --activate

ov config validate
ov health
```

或從標準輸入傳入金鑰：

```bash
printf '%s' "$MY_SECRET_KEY" | ov config add custom \
  --name staging \
  --url https://staging.openviking.example.com \
  --api-key-stdin \
  --activate
```

## 憑據、身份與選項優先順序

### API Key 選擇

| 呼叫方式 | 優先順序（從高到低） |
|---|---|
| `ov --sudo <命令>` | 僅使用 `ovcli.conf` 中的 `root_api_key`（未配置則以退出碼 `2` 報錯；`--sudo` 僅支援 `admin`、`system`、`reindex`、`task status`、`task list`） |
| 普通 `ov <命令>` | `ovcli.conf` `api_key` → 回退 `ovcli.conf` `root_api_key` → 無鑑權（僅本地 `dev` 模式） |
| Python HTTP SDK | 建構函式 `api_key` → `ovcli.conf` `api_key`（**不會**回退到 `root_api_key`） |

### 請求頭與命令選項

| 配置項 | 優先順序（從高到低） |
|---|---|
| `X-OpenViking-Account` | `--account` 引數 → `ovcli.conf` `account` |
| `X-OpenViking-User` | `--user` 引數 → `ovcli.conf` `user` |
| `X-OpenViking-Actor-Peer` | `--actor-peer-id` 引數 → `ovcli.conf` `actor_peer_id` → 舊欄位 `agent_id`（檔案中不可同時配置兩者） |
| `X-Gateway-Token` | `ovcli.conf` `gateway_token` → `ovcli.conf` `extra_headers["X-Gateway-Token"]`（大小寫不敏感；會從常規附加頭中剝離，專用於閘道器鑑權挑戰重試） |
| 輸出格式 | `-o` / `--output` 引數 → `ovcli.conf` `output` → `"table"` |
| 效能分析 / 上傳互動 | `--profile`、`--progress` / `--no-progress`、`-v` / `--verbose` → `ovcli.conf` 對應布林項 |
| 上傳過濾（`add-resource`） | 命令列 `--ignore-dirs`、`--include`、`--exclude` 與 `ovcli.conf` `upload.*` 及 `.gitignore` **累加合併** |

### 顯示語言優先順序

1. `~/.openviking/ovcli.settings.conf` 中儲存的語言（由 `ov language en` 或 `ov language zh-CN` 寫入）
2. 環境變數 `OPENVIKING_LANG`（`en`、`zh`、`zh-CN` 等）
3. POSIX locale 變數：`LC_ALL` → `LC_MESSAGES` → `LANG`
4. 預設回退：`en`

在 CI、容器或 Agent Shell 等非互動環境中，若尚未生成 `ovcli.settings.conf`，請設定 `OPENVIKING_LANG=zh-CN`（或 `en`）或先執行一次 `ov language zh-CN` 以通過首次執行的語言檢查。

## CLI 環境變數

| 環境變數 | 讀取方 | 作用 |
|---|---|---|
| `OPENVIKING_CLI_CONFIG_FILE` | `ov`、Python HTTP SDK | 指定 `ovcli.conf` 路徑（覆蓋預設 `~/.openviking/ovcli.conf`） |
| `OPENVIKING_LANG` | `ov` | 未在 `ovcli.settings.conf` 儲存語言時指定顯示語言（`en` / `zh-CN`），並滿足非互動語言檢查 |
| `OPENVIKING_UPLOAD_MODE` | `ov` | 指定本地檔案臨時上傳模式：`local` 或 `shared`（Rust `ov` CLI 不讀取 `ovcli.conf` 中的 `upload.mode`） |
| `OPENVIKING_PRIVACY_RUN_STRICT` | `ov privacy run` | 設為 `1` 時禁止展開命令引數中的 <code v-pre>{{ov_privacy:...}}</code> 佔位符（`--env`/`--env-file` 環境變數注入仍生效） |
| `OPENVIKING_ASSETS_CREDENTIALS_FILE` | `ov add-resource -m` | 覆蓋 OpenViking Assets 憑據 YAML 路徑（預設 `~/.openviking/openviking_assets_credentials.yaml`） |
| `VIKINGBOT_ENDPOINT` | `ov chat` | 直接覆蓋 VikingBot 對話端點 |
| `OPENVIKING_URL` | `ov chat`（及 Agent 外掛） | 未設 `VIKINGBOT_ENDPOINT` 時作為 `ov chat` 回退地址（`<OPENVIKING_URL>/bot/v1`）。普通 `ov` 命令僅從 `ovcli.conf` 讀取 `url` |
| `VIKINGBOT_API_KEY` | `ov chat` | `ov chat` 可選 API Key 覆蓋 |
| `OPENVIKING_API_KEY`（或自定義 `<ENV>`） | Agent 外掛、SDK 指令碼、`ov config add/edit --api-key-env` | 普通 `ov` 命令不會隱式讀取該變數；可通過 `--api-key-env OPENVIKING_API_KEY` 寫入配置，或直接供記憶外掛使用 |

## 相關文件

- [`ov` CLI 命令參考](./ov.md)
- [客戶端配置（`ovcli.conf`）](../config/client.md)
- [`openviking-server` CLI 參考](./openviking-server.md)
- [CLI 入門](../../getting-started/cli.md)
