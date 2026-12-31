---
description: 接入火山引擎或 BytePlus 託管 OpenViking 服務，或在自建服務端中配置火山方舟模型。
---

# 雲服務接入

OpenViking 與雲平臺的配合方式分為兩種：直接將客戶端連線到**雲託管 OpenViking 服務**（無需執行本地服務端），或在自建服務端中接入 **火山方舟（Volcengine Ark）** 作為 VLM 與 Embedding 模型提供方。

## 雲託管 OpenViking 服務

### 火山引擎託管 OpenViking（中國大陸）

[火山引擎託管 OpenViking](https://www.volcengine.com/product/openviking-service?utm_source=opensource_docs&utm_medium=referral&utm_campaign=guides_03-deployment) 無需本地服務端與模型配置，開箱即用：

1. 在[火山引擎 OpenViking 控制台](https://console.volcengine.com/vikingdb/openviking/region:openviking+cn-beijing?utm_source=opensource_docs&utm_medium=referral&utm_campaign=guides_03-deployment)建立例項並獲取 **OpenViking API Key**（地域、套餐與配額見[火山引擎官方服務文件](https://docs.volcengine.com/docs/84313/2374478)）。
2. **連線 `ov` CLI**：按 [CLI 入門](../../getting-started/cli.md) 安裝 `ov`，執行 `ov config` 新增連線並選擇 **OpenViking 託管服務** → **Volcengine**，保留嚮導端點、填寫 API Key 並設為當前生效配置，隨後執行 `ov health` 確認連通。
3. **連線編碼 Agent**：Hermes 使用者見 [Agent 框架整合](../../agents/overview.md)；其他受支援 Agent（Claude Code、Codex、Cursor 等）執行通用安裝器（缺少 Node.js 時會[詢問是否安裝](../../agents/overview.md#missing-dependencies)），選擇 **OpenViking 託管服務** → **Volcengine** 並填入 API Key（Windows 上改為在 PowerShell 中執行 `irm https://openviking.ai/install.ps1 | iex`）：

```bash
curl -fsSL https://openviking.ai/install | bash
```

安裝器會更新共享的 `~/.openviking/ovcli.conf`，重啟 Agent 前可用 `ov config show` 核對當前生效地址。

### BytePlus 託管 OpenViking（全球 / 亞太柔佛）

[BytePlus](https://openviking.ai/byteplus?utm_source=opensource_docs&utm_medium=referral&utm_campaign=guides_27-byteplus-setup) 在亞太（柔佛）提供託管服務，客戶端只需準備 BytePlus 例項的 OpenViking API Key（勿混用火山引擎金鑰）：

- **預設服務地址**：`https://api.vikingdb.ap-southeast-1.bytepluses.com/openviking`（在 `ov config` 或安裝器中選擇 **OpenViking 託管服務** → **BytePlus** 自動填入；舊版客戶端選**自定義**手填該地址）。
- CLI 與編碼 Agent 的連線步驟同上，只需將託管服務選為 **BytePlus** 並輸入例項 API Key。

## 火山方舟模型接入（自建服務）

自建 OpenViking 需要 VLM（內容理解、摘要、記憶提取）與 Embedding 模型（向量化與語義檢索）。配置前請在[火山方舟模型管理頁](https://console.volcengine.com/ark/region:ark+cn-beijing/model)開通模型，並在 [API Key 管理頁](https://console.volcengine.com/ark/region:ark+cn-beijing/apiKey)建立 API Key（開通步驟與計費規則見[火山方舟 API 文件](https://www.volcengine.com/docs/82379)和[方舟價格說明](https://www.volcengine.com/product/ark)）。

### 方式一：通過 `openviking-server init` 瀏覽器授權配置

北京地域個人帳號可直接通過瀏覽器授權完成配置，無需手動複製 API Key：

```bash
openviking-server init
# 或指定獨立配置檔案先隔離驗證：
openviking-server init --config /tmp/openviking-volcengine-test/ov.conf
```

在互動選單選擇 **VolcEngine account setup（火山帳號授權配置）** 並選定接入方式。嚮導會開啟火山官方裝置碼授權頁，自動獲取專案（預設 `default`）下匹配的 API Key，並提供模型選擇及可選的線上連通性驗證。

| 接入方式 | 憑據來源 | API 路徑 | 預設 Embedding 模型 | 預設 VLM 模型 |
| --- | --- | --- | --- | --- |
| Agent Plan 個人版 | 個人套餐專屬 Key | `/api/plan/v3` | `doubao-embedding-vision` | `doubao-seed-2.1-lite` |
| Coding Plan 個人版 | 普通方舟 Key | `/api/coding/v3` | `doubao-embedding-vision` | `doubao-seed-2.1-lite` |
| 按量付費 | 普通方舟 Key | `/api/v3` | `doubao-embedding-vision-251215` | `doubao-seed-2-1-lite-260915` |

授權配置說明：

- Agent Plan 通過控制面 `ListAgentPlanVirtualModelID` 獲取當前訂閱檔位的可用模型；Coding Plan 與按量付費查詢對應端點的 `/models` 目錄。目錄可見不代表已開通，建議完成線上驗證。
- 臨時 OAuth/STS 憑據僅駐留在嚮導程序內，不讀取或修改 `ArkCLI`、`ve CLI` 狀態；選定的 API Key 會以 `0600` 許可權寫入 `ov.conf`。
- 企業席位或其他地域請使用下方的手動配置。

### 方式二：手動配置 `ov.conf`

將 `vlm` 與 `embedding` 配置段合併到 `~/.openviking/ov.conf`（保留原有的 `server`、`storage` 等配置）。此處的方舟 API Key 僅用於呼叫上游模型，與連線 OpenViking Server 的 User/Admin Key 相互獨立。

```json
{
  "vlm": {
    "provider": "volcengine",
    "api_key": "your-ark-api-key",
    "model": "doubao-seed-2-1-lite-260915",
    "api_base": "https://ark.cn-beijing.volces.com/api/v3",
    "temperature": 0.1,
    "max_retries": 3
  },
  "embedding": {
    "dense": {
      "provider": "volcengine",
      "api_key": "your-ark-api-key",
      "model": "doubao-embedding-vision-251215",
      "api_base": "https://ark.cn-beijing.volces.com/api/v3",
      "dimension": 1024,
      "input": "multimodal"
    }
  }
}
```

關鍵欄位說明（完整欄位見[服務端配置](../../reference/config/server.md)）：

- `provider`：固定填 `"volcengine"`。
- `api_base`：北京地域預設為 `https://ark.cn-beijing.volces.com/api/v3`（訂閱套餐對應 `/api/plan/v3` 或 `/api/coding/v3`，請求 `/api/v3` 會按量計費而不扣減套餐額度）；其他地域請從方舟控制台複製完整地址。BytePlus ModelArk 使用 `https://ark.ap-southeast.bytepluses.com/api/v3`（Coding Plan `/api/coding/v3`，模型 `skylark-embedding-vision-251215` / `seed-2-0-lite-260428`，套餐去日期字尾）。
- `model`：示例中的 `doubao-seed-2-1-lite-260915` 與 `doubao-embedding-vision-251215` 為按量付費參考版本（訂閱套餐使用上表無日期字尾模型名），最新可用模型見[方舟模型釋出記錄](https://docs.volcengine.com/docs/ark/model-release-announcement?lang=zh)。
- `embedding.dense.dimension` 與 `input`：須與模型輸出維度及輸入模態（`"multimodal"` 或 `"text"`）一致，見[方舟向量化文件](https://docs.volcengine.com/docs/ark/vectorization?lang=zh)。對存量資料更換 Embedding 模型前需評估索引重建。

### 驗證配置

```bash
openviking-server doctor
openviking-server
```

另開終端執行匯入與語義檢索（介面受理請求並不代表模型配置可用，必須等待後臺任務執行完成）：

```bash
ov add-resource ./quickstart.md --to viking://resources/model-check --wait
ov find "誰負責備份流程？" --uri viking://resources/model-check
```

### 常見模型錯誤

| 報錯 | 排查重點 |
| --- | --- |
| `Invalid API Key` | 檢查是否複製了多餘空格、Key 是否過期，或誤填了 OpenViking 服務端金鑰 |
| `Model not activated` | 在[方舟控制台](https://console.volcengine.com/ark/region:ark+cn-beijing/model)確認模型已開通、套餐權益及帳戶餘額 |
| `Connection timeout` | 檢查執行環境到 `api_base` 的外網連通性（尤其是海外主機），必要時在[服務端配置](../../reference/config/server.md)調整超時 |

如需將火山引擎或 BytePlus VikingDB 用作向量儲存後端，請見[向量後端](../storage/vector-backends.md)。
