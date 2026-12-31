---
description: 安裝並配置 ov CLI、管理多環境連線、在終端或 Agent 中瀏覽 viking:// 目錄並執行語義檢索。
---

# CLI 入門

`ov` 是 OpenViking 的命令列客戶端。它通過 HTTP 訪問服務端，單獨安裝時無需本地 Python 環境或模型配置，資料處理由服務端配置的模型完成。完整子命令引數與多環境指令碼化配置見[參考手冊：`ov` CLI 參考](../reference/cli/ov.md)和 [CLI 配置與多環境管理](../reference/cli/cli-config.md)。

## 安裝與設定語言

先安裝 [Node.js](https://nodejs.org/en/download) LTS 版本（自帶 `npm`），再全域安裝 `@openviking/cli`（`ov lang` 為 `ov language` 的簡寫別名）：

```bash
npm install -g @openviking/cli
ov language zh-CN   # 或：ov lang zh-CN
ov --version
```

在 Linux RISC-V 上，請從發行版倉庫安裝 Node.js 和 npm；Node.js 官方目前不提供 `linux-riscv64` 預編譯包。

在指令碼或 Agent 環境中，也可以通過環境變數 `OPENVIKING_LANG=zh-CN` 或 `OPENVIKING_LANG=en` 指定語言，無需預先儲存語言配置；若本地已儲存語言設定，則優先於環境變數生效。

## 連線服務

開啟連線嚮導，新增並激活一個命名連線（如 `local` 或 `cloud`）：

```bash
ov config
```

| 服務型別 | 嚮導連線型別 | 填寫說明 |
| --- | --- | --- |
| 本機預設服務 | 自定義（Custom） | URL 填 `http://127.0.0.1:1933`；未開認證時金鑰留空 |
| 遠端自建服務 | 自定義（Custom） | 填寫管理員提供的服務 URL 與 User/Admin Key |
| 火山引擎託管服務 | OpenViking 託管服務 → Volcengine | 使用嚮導地址並輸入控制台獲取的 API Key（見[雲服務接入指南](../operate/deployment/cloud-providers.md)） |
| BytePlus 託管服務 | OpenViking 託管服務 → BytePlus | 輸入例項 API Key |

通過嚮導輸入金鑰可避免明文落入終端歷史。開啟 API Key 認證後，日常讀寫使用 User/Admin Key，服務管理使用 Root Key（見[身份認證](../operate/security/authentication.md)）。

檢查當前連線與服務健康狀態（`ov config show` 會隱藏金鑰）：

```bash
ov config show
ov config validate
ov health
```

## 瀏覽、讀取與檢索

列出資源目錄、檢視目錄樹並讀取原文：

```bash
ov ls viking://resources
ov tree viking://resources/lighthouse-demo
ov read "<檔案 URI>"
```

按語義在指定目錄下檢索（若尚未匯入樣例，先完成[快速開始](quickstart.md)）：

```bash
ov find "燈塔專案第一版怎樣收集使用者反饋？" --uri viking://resources/lighthouse-demo
```

若服務端已通過 `--with-bot` 啟用 **VikingBot**，可用 `ov chat` 直接提問（見 [VikingBot](../agents/vikingbot.md)）；託管雲服務預設由本地 Agent 呼叫 `ov find` 與 `ov read` 完成問答。

## 多連線切換與配置檔案

同時使用本地與雲端服務時，可隨時列出並切換命名連線：

```bash
ov config list
ov config switch
ov config show
ov health
```

各環境匯入的資料各自儲存在對應服務端中；如需跨例項遷移資料，請參考 [OVPack](../features/ovpack.md)。

客戶端與服務端配置分別由兩個檔案維護（詳見[客戶端配置](../reference/config/client.md)）：

| 配置檔案 | 用途 |
| --- | --- |
| `~/.openviking/ovcli.conf` | CLI 當前連線、訪問憑據與命令預設值 |
| `~/.openviking/ov.conf` | 自建服務端的模型、儲存與執行引數 |

## 常用 CLI 命令

| 用途 | 命令 |
| --- | --- |
| 瀏覽目錄 | `ov ls "<目錄 URI>"`、`ov tree "<目錄 URI>"` |
| 語義檢索 | `ov find "問題" --uri "<目錄 URI>"` |
| 讀取完整原文 | `ov read "<檔案 URI>"` |
| 檢視目錄概覽 | `ov overview "<目錄 URI>"` |
| 查詢後臺任務 | `ov task status <task_id>` |
| 檢視幫助 | `ov --help`、`ov <命令> --help` |

完整子命令清單與指令碼化多環境配置見 [`ov` CLI 參考](../reference/cli/ov.md)與[CLI 配置與多環境管理](../reference/cli/cli-config.md)。

## 讓 Agent 幫你配置 `ov`

複製以下提示詞並補充服務型別、連線名稱和自建地址，即可讓 Agent 完成 CLI 安裝與連線校驗。API Key 通過交互向導輸入或由可信環境變數傳入。

<AgentPrompt>

```text
請幫我安裝並配置 OpenViking CLI（ov），連線我指定的 OpenViking 服務。

先檢查 ov 是否已安裝；需要安裝時使用 npm install -g @openviking/cli。
如果缺少 Node.js/npm，請說明安裝方式。將 CLI 顯示語言設為 zh-CN。

根據我提供的目標，檢視 ov config list -o json，複用匹配的命名連線；
新建連線前檢視 ov config add ov-service --help 或 ov config add custom --help。
使用明確的 --name 儲存連線，並將已確認的目標設為當前啟用連線。
如果服務型別、URL 或憑據來源缺失，請向我詢問缺失項。
遇到同名但內容不同的配置，先說明差異，再詢問是否替換。

API Key 使用 --api-key-env 從已有環境變數讀取，或通過 --api-key-stdin 傳入。
如果沒有可用的安全輸入方式，引導我在終端執行 ov config 輸入金鑰。
展示配置時使用 ov config show，避免輸出憑據。

完成後執行 ov config validate 和 ov health，檢查實際返回結果。
告訴我當前連線的服務地址、檢查結果，以及仍需處理的問題。
本次任務只負責安裝與連線配置，資料匯入將在後續任務中另行指定。
```

</AgentPrompt>

## 解除安裝

執行：

::: code-group

```bash [macOS / Linux]
curl -fsSL https://openviking.ai/install | bash -s -- --uninstall --yes --harness cli
```

```powershell [Windows PowerShell (Beta)]
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --uninstall --yes --harness cli
```

:::

解除安裝會移除全域安裝的 `@openviking/cli`；`~/.openviking/ovcli.conf` 和已儲存的語言設定保持不變。

## 常見問題

| 現象 | 處理方式 |
| --- | --- |
| 找不到 `npm` 或 `ov` | 安裝 Node.js 後重開終端，確認 npm 全域可執行目錄在 `PATH` 中。 |
| npm 報許可權錯誤（`EACCES`） | 按 [npm 許可權指南](https://docs.npmjs.com/resolving-eacces-permissions-errors-when-installing-packages-globally)調整全域安裝目錄許可權。 |
| 命令提示設定語言 | 執行 `ov language zh-CN` 或 `ov language en`（或設定 `OPENVIKING_LANG`）。 |
| 連線或鑑權失敗 | 用 `ov config show` 和 `ov config validate` 核對地址與 Key 型別，見[身份認證](../operate/security/authentication.md)。 |
| `ov chat` 返回 `404` | 當前服務未開啟 VikingBot；本地請用 `--with-bot` 啟動，雲服務改由外部 Agent 呼叫 `ov`。 |

## 下一步

- 查閱全部子命令、選項與多環境指令碼化配置：[`ov` CLI 參考](../reference/cli/ov.md) · [CLI 配置與多環境管理](../reference/cli/cli-config.md)。
- 在瀏覽器中視覺化瀏覽資料、驗證檢索與跟蹤任務：[Web Studio](studio.md)。
- 一條提示詞把 OpenViking 接入日常程式設計工具：[Agent 接入引導](../agents/onboarding.md)。
- 匯入並組織自己的專案資料：[資料管理](../features/resources.md)。
