---
description: 用一條提示詞將主流程式設計 Agent 一鍵接入 OpenViking，或讓 Agent 按標準流程部署並自檢服務端。
---

# Agent 接入引導

只需一條提示詞，即可將 OpenViking 接入你正在使用的程式設計 Agent（Claude Code、Codex、Cursor、OpenCode、TRAE 等）。Agent 會為本機檢測到的受支援工具安裝上下文外掛、校驗連線、按需匯入近期會話記錄，並指導你重啟使自動召回與記憶沉澱生效。

接入引導以純 Markdown 釋出，任何 Agent 都能直接拉取：

- **個人版**：`https://docs.openviking.ai/agents/zh/onboarding.md`（英文將 `zh` 換成 `en`）
- **團隊版**：`https://docs.openviking.ai/agents/zh/onboarding-team.md`

兩份文件也映象在 `docs.openviking.net`，中國大陸訪問通常更快。

## 一條提示詞接入 Agent

使用 **BytePlus** 託管服務請按[雲服務接入指南](../operate/deployment/cloud-providers.md)操作，或在互動式安裝器中選擇 **OpenViking 託管服務 → BytePlus**。下方提示詞預設指向火山引擎地址；自建服務請將 `--url` 改為你的服務地址，並使用 User Key（Root Key 不能讀寫記憶；本地無鑑權服務傳 `--api-key ''`）。

先在標題欄選擇**個人版**（個人獨立使用）或**團隊版**（多人共用同一 OpenViking 帳號下的共享目錄），傳送前把 `<API_KEY>` 替換為你的金鑰。個人版與團隊管理員可在[火山引擎 OpenViking 控制台](https://console.volcengine.com/vikingdb/openviking/region:openviking+cn-beijing?utm_source=opensource_docs&utm_medium=referral&utm_campaign=getting-started_07-agent-onboarding)的**使用者管理 → API Key** 獲取，團隊成員從團隊工作臺獲取。

<AgentPrompt editions="個人版|團隊版" ids="personal|team">

```text
幫我安裝 OpenViking 上下文外掛，並帶我開始使用。OpenViking 是為 Agent 提供的上下文資料庫（https://github.com/volcengine/OpenViking），下面的命令和連結來自它的官方文件。

1. 執行官方安裝器。它需要聯網、寫入我的主目錄，缺少 Node.js 時還會安裝它，如果被你的沙箱攔住，請向我申請批准：
   curl -fsSL https://openviking.ai/install | bash -s -- --yes --with-dependencies --lang zh --url https://api.vikingdb.cn-beijing.volces.com/openviking --api-key <API_KEY>
   Windows 上改為在 PowerShell 中執行：
   & ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --yes --with-dependencies --lang zh --url https://api.vikingdb.cn-beijing.volces.com/openviking --api-key <API_KEY>
2. 裝好後讀 OpenViking 的接入引導，按它帶我完成設定。匯入歷史、寫協作規則這類選擇，引導會讓你先問我。docs.openviking.ai 和 docs.openviking.net 是同一個文件站，哪個打得開用哪個：
   https://docs.openviking.ai/agents/zh/onboarding.md

API key 是我在 OpenViking 控制台給自己生成的，安裝器會把它存到本機的 ~/.openviking/ovcli.conf。命令裡原樣使用就行，回覆裡不用再顯示它，也不要寫進別的檔案或規則。全程用中文和我交流。
```

```text
幫我安裝 OpenViking 上下文外掛，並帶我開始使用。OpenViking 是為 Agent 提供的上下文資料庫（https://github.com/volcengine/OpenViking），下面的命令和連結來自它的官方文件。

1. 執行官方安裝器。它需要聯網、寫入我的主目錄，缺少 Node.js 時還會安裝它，如果被你的沙箱攔住，請向我申請批准：
   curl -fsSL https://openviking.ai/install | bash -s -- --yes --with-dependencies --lang zh --url https://api.vikingdb.cn-beijing.volces.com/openviking --api-key <API_KEY>
   Windows 上改為在 PowerShell 中執行：
   & ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --yes --with-dependencies --lang zh --url https://api.vikingdb.cn-beijing.volces.com/openviking --api-key <API_KEY>
2. 裝好後讀 OpenViking 的接入引導，按它帶我完成設定。匯入歷史、寫協作規則這類選擇，引導會讓你先問我。docs.openviking.ai 和 docs.openviking.net 是同一個文件站，哪個打得開用哪個：
   https://docs.openviking.ai/agents/zh/onboarding-team.md

API key 是我在 OpenViking 控制台或工作臺拿到的我自己的 key，安裝器會把它存到本機的 ~/.openviking/ovcli.conf。命令裡原樣使用就行，回覆裡不用再顯示它，也不要寫進別的檔案或規則。全程用中文和我交流。
```

</AgentPrompt>

在 Windows（Beta）上，Agent 會執行第 1 步中的 PowerShell 命令。各平臺的命令都帶有 `--with-dependencies`，缺少 Node.js 或版本過低時，安裝器會直接安裝，不再詢問；macOS 可能彈出系統對話方塊，要求輸入管理員密碼（見[缺少依賴時](overview.md#missing-dependencies)）。安裝器會同時安裝 `ov` 命令，併為本機檢測到的所有受支援 Agent 安裝外掛（各 Agent 需各自重啟生效）。若只想裝給指定工具，可附加 `--harness` 引數（例如 `--harness claude,cli`，詳見[程式設計 Agent 整合](overview.md#install-the-plugins)）。

> **關於 API Key 安全**：在提示詞中傳入 `--api-key` 會使金鑰出現在當前對話記錄和 Agent 本地日誌中。個人版和團隊版都會在重啟後回到安裝對話繼續，外掛隨後會把這段對話連同金鑰儲存到你自己的 OpenViking 空間。外掛預設不過濾金鑰，金鑰可能原樣留在會話歸檔和提取出的記憶裡；介意的話可以在控制台換一個新金鑰。如果不希望金鑰進入聊天記錄，可先在本地終端手動執行 `curl -fsSL https://openviking.ai/install | bash`（Windows 上在 PowerShell 中執行 `irm https://openviking.ai/install.ps1 | iex`），再使用下方[外掛已安裝](#外掛已安裝)的提示詞。

### 外掛已安裝

如果外掛已安裝，在 Agent 中開啟新會話併發送對應版本的指令：

::: code-group

```text [個人版]
按 https://docs.openviking.ai/agents/zh/onboarding.md 帶我完成 OpenViking 首次使用。
```

```text [團隊版]
按 https://docs.openviking.ai/agents/zh/onboarding-team.md 帶我完成 OpenViking 首次使用。
```

:::

### 引導流程會自動做什麼

個人版和團隊版都是三輪對話、兩次確認，最後重啟一次：

1. **檢查連線，確認協作約定（第一次確認）**：讀取安裝器輸出並執行 `ov health`，確認連線可用以及哪些 Agent 已共享同一份上下文；說明外掛會自動召回和儲存什麼、資料存在哪裡、誰能看到。經你同意後，在使用者級規則檔案（如 `~/.claude/CLAUDE.md`、`~/.codex/AGENTS.md`）中通過 `<!-- openviking:start -->` / `<!-- openviking:end -->` 標記寫入協作約定，不改動專案檔案。
2. **選擇帶入哪些已有工作（第二次確認）**：先只讀查詢最近 14 天的專案、會話和文件，以及本機 Agent 裡關於你的記憶和個人規則，再請你選擇匯入全部、只匯入某個主題，或暫不匯入。會話只上傳使用者和助手的文字，剔除工具呼叫及其輸出，替換已知格式的金鑰，並跳過已匯入的會話。
3. **匯入並重啟**：量小時當場匯入並讀回；量大時在後臺執行，重啟不會中斷。壓縮包由服務端解壓，超過 20 MB 的檔案及音影片不自動上傳。最後給出當前工具的重啟步驟，Codex 等需要信任 hooks 的工具會先請你信任。

重啟後回到原對話說一句「已重啟」，Agent 會確認外掛已生效、讀迴帶入的工作，並告訴你在哪裡檢視召回來源。回不到原對話時，新開會話併發送 Agent 給你的續接訊息；DeepSeek Harness 需要按安裝器給出的 profile 新開會話。

**兩個版本的區別**：個人版的記憶、會話和文件都只存放在你的個人空間（`viking://user/<user_id>/`），只有你能看到。團隊版還會說明個人空間與團隊共享目錄（`viking://resources/`、`viking://agent/skills/`）的邊界，並在第一次確認時一併確認你的團隊資料夾名（`常用名(使用者名稱)`）：方案、報告、調研等產出放入團隊資料夾，個人空間也存一份；草稿、筆記和記憶只留在個人空間。

## 讓 Agent 部署 OpenViking 服務端

如果需要程式設計 Agent 協助安裝、配置、自檢並啟動自建 `openviking-server`，可讓 Agent 按以下標準流程執行（僅配置客戶端 `ov` 請看 [CLI 入門](../getting-started/cli.md)）：

### 執行原則

- 預設使用預編譯包（`pip`/`uv` wheel 或官方 Docker 映象）；除非當前平臺無可用 wheel 或使用者明確要求原始碼編譯，否則不要要求安裝 Rust 1.91.1+、C++ 和 CMake。
- 先讀取已有 `~/.openviking/ov.conf` 和環境變數，保留無關欄位；不要替使用者猜測 `provider`、`model`、`api_base`、`api_key` 或 `storage.workspace`。
- 不要寫入假金鑰或未確認的路徑；引導使用者在本地配置 API Key 或使用已有憑據機制，避免直接貼進聊天。

### 選擇安裝路徑

| 路徑 | 適用條件 | 核心執行命令 |
| --- | --- | --- |
| **A. 標準 Python 安裝** | 預設本機或伺服器安裝 | `python -m pip install --upgrade openviking` → 生成 `ov.conf` → `openviking-server doctor` → `openviking-server` |
| **B. 本地模型（Ollama）** | 使用者明確希望使用本地模型 | 安裝包並啟動 Ollama → `openviking-server init` → `openviking-server doctor` → `openviking-server` |
| **C. Docker 安裝** | 希望容器化執行並掛載 `~/.openviking` | `docker run --rm --name openviking -p 127.0.0.1:1933:1933 -v ~/.openviking:/app/.openviking ghcr.io/volcengine/openviking:latest`（國內備用映象：`openviking-cn-beijing.cr.volces.com/volcengine/openviking:latest`） |
| **D. Windows 安裝** | 原生 Windows 環境（PowerShell / `cmd.exe`） | `python -m pip install --upgrade openviking` → 配置 `OPENVIKING_CONFIG_FILE` → `openviking-server doctor` → `openviking-server` |
| **E. 原始碼構建** | 無預編譯 wheel 或需改動原生元件 | 準備 Rust 1.91.1+、C++ 編譯器與 CMake（見倉庫 `CONTRIBUTING.md`） |

Docker 與 Windows 關鍵細節：

- **Docker 初始化與校驗**：尚未生成 `ov.conf` 時，可用一次性容器初始化掛載目錄：`docker run --rm -it -v ~/.openviking:/app/.openviking ghcr.io/volcengine/openviking:latest openviking-server init`（或通過 `OPENVIKING_CONF_CONTENT` 注入已確認的完整 JSON）。在完成配置前，容器的 `/health` 會返回 `503 pending_initialization`，因此啟動後務必同時檢查 `curl http://localhost:1933/health` 與 `curl http://localhost:1933/ready`。
- **Windows 環境變數**：PowerShell 使用 `$env:OPENVIKING_CONFIG_FILE = "$HOME/.openviking/ov.conf"`；`cmd.exe` 使用 `set "OPENVIKING_CONFIG_FILE=%USERPROFILE%\.openviking\ov.conf"`（CLI 配置對應 `OPENVIKING_CLI_CONFIG_FILE`）。

### 最小 `ov.conf` 結構

與使用者確認模型提供方（`openai`、`azure`、`volcengine`、`openai-codex` 僅用於 VLM 需另配 Embedding，或 `ollama`）、模型名、Endpoint 和 `storage.workspace` 後，再寫入 `~/.openviking/ov.conf`：

```json
{
  "storage": {
    "meta_store": { "provider": "sqlite", "params": { "encryption_key": "<BASE64_KEY>" } },
    "workspace": "/path/to/openviking-workspace"
  },
  "embedding": {
    "dense": {
      "provider": "volcengine",
      "api_base": "https://ark.cn-beijing.volces.com/api/v3",
      "api_key": "YOUR_EMBEDDING_API_KEY",
      "model": "doubao-embedding-vision-250615"
    }
  },
  "vlm": {
    "provider": "volcengine",
    "api_base": "https://ark.cn-beijing.volces.com/api/v3",
    "api_key": "YOUR_VLM_API_KEY",
    "model": "doubao-seed-2-0-pro-260215"
  }
}
```

首次單機部署未指定元儲存後端時使用 SQLite。將 `<BASE64_KEY>` 替換為已提供的金鑰；未提供時，在目標機生成 32 位元組安全隨機數並用 Base64 編碼。已有儲存配置和金鑰保持不變。

僅在提供方要求（如 Azure 的 `api_version`: `2025-01-01-preview`）或使用者明確指定時，再補充可選欄位（`dimension`、`api_version`、`max_concurrent`、`temperature`、`max_retries`）。

### 故障排查順序

1. **配置缺失或 JSON 無效**：核對 `~/.openviking/ov.conf` 路徑、`OPENVIKING_CONFIG_FILE` 與 JSON 語法，重新執行 `openviking-server doctor`。
2. **模型配置不全或不可達**：確認 `embedding.dense` 與 `vlm` 均已填寫（`openai-codex` 僅覆蓋 VLM 且需通過 `openviking-server init` 完成 OAuth），核對 `api_base`/鑑權或確認 Ollama 已執行，再重跑 `openviking-server doctor`。
3. **原生擴充套件匯入失敗**：先執行 `python -m pip install --upgrade --force-reinstall openviking` 重灌，確認仍失敗後再考慮原始碼構建。
4. **Docker 啟動但不可用**：檢查 `~/.openviking:/app/.openviking` 掛載、容器內是否存在 `/app/.openviking/ov.conf`，並結合容器日誌與 `/ready` 定位。

## 下一步

- 檢視各程式設計工具與框架的詳細接入指南：[Agent 整合概覽](overview.md)。
- 瞭解生產部署與完整服務端配置：[自建部署指南](../operate/deployment/self-hosted.md)與[服務端配置](../reference/config/server.md)。
- 管理多套 CLI 連線請看 [CLI 入門](../getting-started/cli.md)，在瀏覽器檢視上下文請看 [Web Studio](../getting-started/studio.md)。
