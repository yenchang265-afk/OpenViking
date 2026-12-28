---
description: 執行 OpenViking 內建多渠道 AI Agent（VikingBot）：支援隨服務一體啟動、本地除錯對話或作為獨立 Gateway 接入聊天平臺與 Web Studio 管理。
---

# VikingBot

**VikingBot** 是 OpenViking 內建的多渠道 AI Agent。OpenViking 負責統一管理長期上下文（Resource、Memory、Skill、Session 與檢索）；VikingBot 負責接收來自命令列、聊天平臺或 HTTP 的任務，執行推理與工具呼叫迴圈，並把新產生的記憶和經驗迴流到 OpenViking。

| 元件 | 核心職責 | 典型能力 |
| --- | --- | --- |
| **OpenViking** | 上下文儲存、組織與檢索 | Resource、Memory、Skill、Session、語義檢索、記憶與經驗提取 |
| **VikingBot** | Agent 執行時與多端互動 | 多渠道訊息、模型推理、工具呼叫、Skill 執行、沙箱隔離、Cron/Heartbeat |

## 系統概覽

<VikingBotOverviewDiagram />

所有入口最終匯入同一套 **AgentLoop**：不同渠道事件轉換為統一訊息後，載入工作區規則、漸進式 Skill、會話歷史與 OpenViking 上下文，通過 `ToolRegistry` / `SandboxManager` 執行工具呼叫，並將結果投遞迴原渠道。

核心能力一覽：
- **多入口與多渠道**：`ov chat` / `vikingbot chat`、聊天平臺（飛書、Slack、Telegram、Discord、WhatsApp、釘釘、QQ、Email、MoChat，按 `type + channel_id + chat_id` 隔離會話），以及 `/bot/v1` HTTP 與 SSE 流式介面。
- **工具、Skill、MCP 與子 Agent**：內建檔案、Shell、Web、圖片、定時任務與 OpenViking 工具（含 Beta 階段 `openviking_rule_search`），支援外部 MCP Server、漸進式載入 Skill 及後臺 Subagent。
- **沙箱隔離**：支援 `direct`、`srt`、`opensandbox` 與 `aio`。`direct` 直接繼承 Bot 程序許可權、**非強隔離**，面向不可信使用者時必須切換為隔離沙箱並收緊策略。
- **主動任務**：**Cron**（一次性、固定間隔或 cron 表示式）與 **Heartbeat**（週期讀取工作區 `HEARTBEAT.md`）。
- **OpenViking 上下文增強**：召回 Resource、Peer Profile（基於可信 `actor_peer_id`）、`events`/`entities`/`preferences` 與可複用 Experience，並將本地會話增量同步至 OpenViking Session 提取長期記憶。注意：`actor_peer_id` 僅限制同一使用者下的 peer 集合，真正的多使用者隔離需要獨立的 OpenViking 使用者身份。

> **兩個 Gateway 的區別**：**VikingBot Gateway** 承接 Bot 對話與聊天渠道；為 OpenAI/Anthropic 相容客戶端提供帶上下文的模型請求代理見 [OpenViking 上下文 API](gateway/overview.md)。

## 安裝與共享配置

推薦使用 Python 3.11 及以上版本（`uv` 示例推薦 Python 3.13）：

::: code-group

```bash [uv（推薦）]
uv tool install "openviking[bot]" --upgrade
```

```bash [pip]
pip install "openviking[bot]" --upgrade
```

```bash [pipx]
pipx install "openviking[bot]"
```

:::

原始碼安裝可在虛擬環境中執行 `uv pip install -e ".[bot]"`（構建依賴見 [CONTRIBUTING.md](https://github.com/volcengine/OpenViking/blob/main/CONTRIBUTING.md)）。安裝後執行 `vikingbot --version` 驗證。

VikingBot 與 OpenViking 共用 `~/.openviking/ov.conf`（可通過 `export OPENVIKING_CONFIG_FILE=/path/to/ov.conf` 覆蓋）。修改配置後需重啟程序生效。

## 三種執行模式

| 模式 | 適用場景 | 啟動命令 | OpenViking 連線 |
| --- | --- | --- | --- |
| **A. 服務 + Bot 一體啟動** | 本地完整體驗（同時提供 Compile Runtime） | `openviking-server --with-bot` | 固定連線當前啟動的 Server |
| **B. 本地除錯 Agent** | 快速試用、開發 Tool 或 Skill | `vikingbot chat` | 可選（未配置時可降級為獨立模式（standalone）） |
| **C. 獨立 Gateway** | 長期服務、遠端訪問或接入聊天平臺 | `vikingbot gateway` | 連線已有 Server 或以獨立模式（standalone）執行 |

### 模式 A：隨 OpenViking Server 一體啟動

推薦用於本地完整體驗與教程演練（`ov chat → OpenViking Server → VikingBot Gateway → Agent`）：

```bash
openviking-server init
openviking-server doctor
openviking-server --with-bot
```

若服務端啟用了 `api_key` 模式，啟動前須註冊 User 或 Admin Key 並填入 `bot.ov_server.api_key`——Root Key 不能作為 Bot 使用者金鑰使用（見[身份認證](../operate/security/authentication.md)）。在 `--with-bot` 模式下，Bot 固定連線同進程啟動的服務，忽略 `bot.ov_server.server_url`。

另開終端安裝並配置 `ov` CLI，依次檢查服務與 Bot 健康狀態：

```bash
npm install -g @openviking/cli
ov config                       # 地址填寫 http://127.0.0.1:1933
ov health
curl -f http://127.0.0.1:1933/bot/v1/health
```

在同一會話中驗證多輪上下文連續性：

```bash
ov chat --session bot-review-v1 -m "以下是虛構任務清單：資料匯入已完成，來源核對待完成，演示排練待完成。請整理為簡短的已完成和待完成清單。"
ov chat --session bot-review-v1 -m "沿用剛才的清單，建議先完成哪一步，並用一句話說明理由。"
```

第二輪追問應直接沿用上一輪待辦項而無需重複清單。如需跨**不同會話**複用偏好與專案背景，繼續閱讀[記憶與會話](../features/memory-and-sessions.md)（記憶提取在 commit 後非同步執行）。

### 模式 B：使用 `vikingbot chat` 本地除錯

`vikingbot chat` 直接在當前程序執行 AgentLoop，無需先啟 Gateway：

```bash
vikingbot chat -m "幫我總結當前目錄的專案結構"
vikingbot chat --session my-session
```

`ov.conf` 中的模型優先順序：
- 當 `bot.agents.model` 與 `bot.agents.credentials` 均未配置時，完整繼承根級 `vlm` 配置（包含主備故障轉移與自動恢復策略）。
- 只要配置了其中任意一項，就僅使用 Bot 自身的模型配置（不會與根級 `vlm` 的憑據鏈混用）。如果只配置 `credentials` 列表而省略外層 `model`，列表中的每條憑據都必須顯式宣告 `model`；憑據級別的 `max_tokens` 會覆蓋 `bot.agents.max_tokens`。

```json
{
  "bot": {
    "agents": {
      "max_tokens": 8192,
      "credentials": [
        {
          "id": "bot-primary",
          "provider": "volcengine",
          "model": "bot-primary-model",
          "api_key": "${BOT_PRIMARY_API_KEY}",
          "max_tokens": 4096
        },
        {
          "id": "bot-backup",
          "provider": "openai",
          "model": "bot-backup-model",
          "api_key": "${BOT_BACKUP_API_KEY}"
        }
      ],
      "failback_timeout_seconds": 600,
      "failback_request_count": 50
    }
  }
}
```

未顯式設定 `bot.ov_server.server_url` 時，繼承的服務不可達會降級為獨立模式（standalone）（保留本地檔案、Shell、Web 與 Skill，停用 OpenViking 檢索與長期記憶）；顯式配置的服務不可達、認證模式不匹配或鑑權失敗都會中止啟動。

### 模式 C：執行獨立 Gateway（`vikingbot gateway`）

適用於長期執行、遠端訪問與接入飛書/Slack/Telegram 等聊天平臺，同時代理 `/bot/v1/*` 與 `/api/v1/*`：

```json
{
  "bot": {
    "agents": {
      "provider": "openai",
      "model": "gpt-4o-mini",
      "api_key": "<your-model-api-key>"
    },
    "gateway": {
      "host": "127.0.0.1",
      "port": 18790
    },
    "ov_server": {
      "server_url": "https://openviking.example.com",
      "api_key_type": "user",
      "api_key": "<bot-openviking-user-api-key>"
    }
  }
}
```

啟動 `vikingbot gateway` 後，將 `~/.openviking/ovcli.conf` 指向同一地址即可同時執行 `ov chat` 與 `ov find`/`ov ls`：

```json
{
  "url": "http://127.0.0.1:18790",
  "api_key": "<caller-openviking-user-or-admin-api-key>",
  "actor_peer_id": "cli"
}
```

安全邊界：
- 將 `bot.gateway.host` 設為 `0.0.0.0` 或非 localhost 地址時，必須配置 `bot.gateway.token`（客戶端同步配置 `gateway_token`）。Gateway Token 僅保護入口，**不能**替代 OpenViking 使用者身份認證。
- 對外暴露前請配置渠道 `allow_from` 白名單與隔離沙箱，詳見[聊天渠道配置](https://github.com/volcengine/OpenViking/blob/main/bot/docs/zh/concepts/05-channel.md)。

## 通過 Web Studio 管理飛書連線

開啟 Studio 的 `/vikingbot` 頁面可在網頁對話或管理由 Server 託管的 Bot 的飛書連線。渠道管理與飛書歷史僅允許 **ROOT** 訪問（按所選帳號隔離，帳號 ADMIN Key 無權操作）。

飛書掃碼接入三步：
1. 選擇同帳號下的普通使用者作為連線執行身份（服務端繫結憑據，瀏覽器不接觸該使用者 API Key）。
2. 掃碼建立飛書應用、配置許可權與事件並提交發布（已有應用可改用手動配置憑據）。
3. 將機器人拉入群聊並驗證收發訊息（API 接受回覆不代表群內可見，須在群內確認）。

運維注意點：
- 連線資訊與捕獲訊息存於 Bot 資料目錄的 `studio.sqlite3`（許可權 `0600`），含應用與繫結使用者憑據，備份請參照 `ov.conf` 妥善保護。
- Studio 管理的飛書會話**僅開放**繫結身份允許的 OpenViking 查詢與記憶工具，停用 Shell、本地檔案、定時任務與未批准 MCP 工具。
- 暫停連線保留歷史與上下文；刪除連線僅移除本地記錄（不刪飛書應用或群訊息）；刪除重建會生成新上下文。既有 `ov.conf` 渠道不會自動遷入。

## 常見問題

| 現象 | 排查方向 |
| --- | --- |
| 埠已被佔用 | 先停止已有 `openviking-server` 程序，再帶 `--with-bot` 啟動 |
| `/bot/v1/health` 返回 `503` | 確認啟動引數帶 `--with-bot`，檢視服務日誌中的 Bot 啟動報錯 |
| 健康檢查通過但模型呼叫失敗 | 檢查模型名、端點、API Key 以及模型是否支援工具呼叫 |
| 追問未沿用上一輪內容 | 核對兩次命令的 `--session` 與 CLI 身份一致，且首輪已完整返回 |

## 相關文件

- [Agent 與 Bot API](../reference/api/agents-and-bot.md) — `/bot/v1` HTTP 與 SSE 介面參考
- [資源匯入與組織](../features/resources.md)、[記憶與會話](../features/memory-and-sessions.md)、[技能管理](../features/skills.md) 與 [上下文編譯](../features/context-compilation.md) — 結合 OpenViking 上下文使用 VikingBot
- [服務端配置](../reference/config/server.md) — `bot` 與 `vlm` 配置段參考
- [VikingBot 完整中文文件](https://github.com/volcengine/OpenViking/blob/main/bot/README_CN.md) — 完整架構、渠道與工具說明
