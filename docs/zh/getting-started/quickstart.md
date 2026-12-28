---
description: 匯入樣例專案資料、檢索原文並驗證帶來源引用的 Agent 回答，支援雲服務與本地執行。
---

# 快速開始

本指南帶你匯入一份虛構的“燈塔專案”說明，完成 **匯入資料 → 檢索與讀取 → 生成回答 → 核對來源** 全流程。你可以連線火山引擎或 BytePlus 的託管雲服務，也可以在本機執行 OpenViking 與內建的 VikingBot。

## 準備工作

先選擇執行方式，並準備對應工具：

| 執行方式 | 適用情況 | 準備項 |
| --- | --- | --- |
| **火山引擎雲服務** | 使用託管服務，並通過已有 Agent 提問 | Node.js/npm、火山引擎帳號，以及能執行本機終端命令的 Agent |
| **BytePlus 雲服務** | 使用亞太（柔佛）託管服務 | Node.js/npm、BytePlus OpenViking API Key，以及能執行本機終端命令的 Agent |
| **本地服務** | 在本機執行服務並使用內建 VikingBot | Node.js/npm、`uv`、Python 3.13，以及模型訪問憑據 |

### 安裝 Node.js

所有方式都通過 `ov` CLI 操作資料。前往 [Node.js 下載頁](https://nodejs.org/en/download)安裝對應系統的 **LTS** 版本（自帶 `npm`），重新開啟終端確認：

```bash
node --version
npm --version
```

使用託管雲服務可直接跳到[開通或啟動服務](#開通或啟動服務)。

### 準備本地執行環境

在 macOS / Linux 本機部署時，安裝 `uv` 和 Python 3.13（Windows 或 Docker 部署見[自建部署指南](../operate/deployment/self-hosted.md)）：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

重新開啟終端，確認 `uv` 可用並安裝 Python 3.13：

```bash
uv --version
uv python install 3.13
```

同時準備兩個模型的呼叫資訊（模型名稱、Endpoint 與 API Key）：

- **Embedding 模型**：用於資料向量化與語義檢索。
- **支援工具呼叫的 VLM**：用於內容理解與 VikingBot 問答。

可在[火山方舟模型管理頁](https://console.volcengine.com/ark/region:ark+cn-beijing/model)開通模型並在 [API Key 管理頁](https://console.volcengine.com/ark/region:ark+cn-beijing/apiKey)建立金鑰，完整步驟參見[雲服務接入指南](../operate/deployment/cloud-providers.md)。匯入和問答觸發的模型呼叫由對應模型服務商計費。

## 開通或啟動服務

按所選路徑完成一項，再繼續[連線 CLI](#連線-cli)。

### 火山引擎雲服務

1. 開啟[火山引擎 OpenViking 控制台](https://console.volcengine.com/vikingdb/openviking/region:openviking+cn-beijing)，登入並按提示開通服務。套餐與額度見[官方服務說明](https://docs.volcengine.com/docs/84313/2374478)。
2. 在控制台獲取 **OpenViking API Key**。
3. 準備一個能執行本機終端命令的 Agent，在後續問答步驟中呼叫 `ov`。

### BytePlus 雲服務

準備 BytePlus OpenViking 例項的 API Key（見[雲服務接入指南](../operate/deployment/cloud-providers.md)），以及一個能執行本機終端命令的 Agent。

### 本地服務

安裝帶 VikingBot 的 OpenViking：

```bash
uv tool install --python 3.13 "openviking[bot]" --upgrade
```

執行初始化嚮導，選擇本機訪問並填入 Embedding 與 VLM 配置（VikingBot 預設複用此 VLM）：

```bash
openviking-server init
```

檢查模型與服務配置；如有報錯，按提示修正後重新執行直至通過：

```bash
openviking-server doctor
```

啟動服務並啟用 VikingBot。保持該終端執行，另開一個終端執行後續命令：

```bash
openviking-server --with-bot
```

在新終端確認資料服務和 VikingBot 均已就緒：

```bash
curl -f http://127.0.0.1:1933/health
curl -f http://127.0.0.1:1933/bot/v1/health
```

確認 `/health` 返回 `"healthy": true`、`/bot/v1/health` 返回 `"status": "healthy"` 後繼續。

## 連線 CLI

安裝 `@openviking/cli`（已有 `ov` 可跳過）：

```bash
npm install -g @openviking/cli
```

設定顯示語言並開啟連線嚮導：

```bash
ov language zh-CN
ov config
```

按所選服務新增、儲存並激活連線：

| 執行方式 | 連線型別 | 填寫內容 |
| --- | --- | --- |
| 火山引擎雲服務 | OpenViking 託管服務 → Volcengine | 保留嚮導提供的服務地址，輸入控制台 API Key |
| BytePlus 雲服務 | OpenViking 託管服務 → BytePlus | 輸入 API Key |
| 本地服務 | 自定義（Custom） | URL 填 `http://127.0.0.1:1933`；預設無鑑權模式下金鑰留空 |

若本地服務已啟用認證，填入對應的 User/Admin Key（見[身份認證](../operate/security/authentication.md)）。測試當前連線：

```bash
ov health
```

## 匯入樣例

<a href="/quickstart/lighthouse.zh.txt" download="lighthouse.zh.md">下載燈塔專案資料</a>，儲存為 `lighthouse.zh.md`，並在終端切換到該檔案所在目錄。

匯入到獨立演示目錄（`--wait` 會等待處理完成；重複體驗時更換目錄名即可）：

```bash
ov add-resource ./lighthouse.zh.md --to viking://resources/lighthouse-demo --wait
```

檢視匯入後的目錄樹：

```bash
ov tree viking://resources/lighthouse-demo
```

若等待超時，可用返回的任務 ID 執行 `ov task status <task_id>` 查詢進度，待完成後繼續（任務狀態說明見[系統與運維 API](../reference/api/system-and-ops.md)）。

## 檢索、提問並核對

### 1. 檢索並讀取原文

查詢與反饋收集相關的內容：

```bash
ov find "燈塔專案第一版怎樣收集使用者反饋？" --uri viking://resources/lighthouse-demo
```

複製結果中的來原始檔 URI，讀取原文：

```bash
ov read "<來原始檔 URI>"
```

確認能讀到“試點環境”“反饋收集”等章節內容。

### 2. 讓 Agent 生成帶來源的回答

**使用雲服務**：向能執行本機終端命令的 Agent 傳送以下提示詞（若 Agent 執行在其他主機或容器中，需先在該環境完成 CLI 配置）：

```text
請使用本機已配置的 ov CLI，根據 OpenViking 中的專案資料回答問題。
先執行 ov health 確認連線，再執行：
ov find "燈塔專案第一版怎樣收集使用者反饋？" --uri viking://resources/lighthouse-demo
用 ov read 讀取檢索結果中的相關原文，然後回答：
燈塔專案第一版應怎樣收集使用者反饋，需要提前準備什麼？
請只依據該目錄中的資料，為關鍵結論列出來原始檔的完整 viking:// URI，
並明確指出資料未說明的內容。
```

**使用本地服務**：直接用 `ov chat` 向執行中的 VikingBot 提問：

```bash
ov chat -m "請只使用 viking://resources/lighthouse-demo 中的資料，先按問題進行語義檢索，再讀取相關原文並回答：燈塔專案第一版應怎樣收集使用者反饋，需要提前準備什麼？為關鍵結論列出來原始檔的完整 viking:// URI；資料沒有說明的部分請明確指出。"
```

### 3. 核對引用依據

用 `ov read` 或在 [Web Studio](studio.md) 中開啟被引用的檔案，核對以下核心結論：

| 應包含的結論 | 原文依據 |
| --- | --- |
| 反饋儲存在本地，由試點管理員每週匯出並交給專案負責人 | “反饋收集” |
| 提前準備離線安裝包和本地儲存目錄 | “試點環境” |
| 第一版沒有云端同步，後續是否支援尚未決定 | “反饋收集” |

作為邊界驗證，可再追問“試點何時結束？”，確認 Agent 會明確說明日期尚未確定而非自行編造。

## 常見問題

| 現象 | 排查方式 |
| --- | --- |
| 安裝後找不到 `uv`、`node` 或 `ov` | 重新開啟終端，檢查對應可執行目錄是否已加入 `PATH`。 |
| `ov health` 連線失敗 | 執行 `ov config` 核對 URL 和 API Key；本地服務需確認 `openviking-server` 正在執行。 |
| Bot 健康檢查返回 `503` | 確認以 `--with-bot` 啟動服務，並檢視 [VikingBot](../agents/vikingbot.md) 日誌。 |
| 匯入失敗或檢索無結果 | 用 `ov task status <task_id>` 檢查任務狀態、模型連通性與查詢目錄 URI。 |
| 模型返回 `UnsupportedModel` | 核對 `ov.conf` 中的模型名、Endpoint 與套餐，見[雲服務接入指南](../operate/deployment/cloud-providers.md)。 |
| Agent 無法呼叫 `ov` | 在 Agent 所處終端執行 `ov --version` 和 `ov health`，必要時在該環境單獨安裝配置 `ov`。 |

## 下一步

- 管理多套連線見 [CLI 入門](cli.md)，在瀏覽器介面中瀏覽與除錯見 [Web Studio](studio.md)。
- 一鍵接入 Claude Code、Codex、Cursor 等程式設計工具：[Agent 接入引導](../agents/onboarding.md)。
- 匯入並組織自己的多源專案資料：[資源匯入與組織](../features/resources.md)。
