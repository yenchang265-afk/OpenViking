---
description: 通過 Understanding API 將 PDF、Office、3D STEP/STP、CAD DWG、音影片等 43 種多模態檔案解析為 Markdown + JSON，按用量計費，火山引擎託管。
---

# 多模態內容理解

OpenViking 內建輕量 parser 處理 Markdown、文本和程式碼，但 PDF、Office 文件、圖片、音影片以及 **3D 模型與 CAD 圖紙** 等重型格式，推薦接入 [Understanding API](https://openviking.ai/understanding-api) —— 一個託管的多模態內容理解服務，解析後輸出 Markdown + JSON 結構化產物，直接進入 OpenViking 的檢索與 Agent 消費鏈路。

## 能解析什麼

| 檔案型別 | 大小上限 | 支援格式 | 輸出產物 |
| --- | --- | --- | --- |
| 純文本 | 10 MB | txt, markdown, html | Markdown, JSON |
| 文件 | 350 MB | doc, docx, ppt, pptx, xlsx, csv | Markdown, JSON |
| 文件 | 1 GB | pdf, epub | Markdown, JSON |
| 圖片 | 200 MB | jpg, jpeg, png, webp, bmp, tiff | Markdown, JSON |
| 音訊 | 1 GB | mp3, flac, aac, wav, ogg, ac3, opus, m4a | 轉寫 JSON |
| 影片 | 2 GB | mp4, mov, avi, flv, mkv, webm | 切片 MP4、幀 PNG、影片指令碼 Markdown、轉寫 JSON |
| **CAD 圖紙** | **20 MB** | **dwg** | 原始檔 DWG、檢視 PNG、檢視詳情 Markdown、圖紙明細 JSON |
| **3D 模型** | **50 MB** | **step, stp, sldprt, sldasm** | 原始檔 STEP、**14 檢視 PNG**、資訊摘要 Markdown、模型明細 JSON |

## 3D 模型與 CAD 圖紙

這是 OpenViking 有別於其他文件解析服務的地方。

匯入 STEP/STP 檔案後，Understanding API 會生成 **6 個正交檢視**（前/後/左/右/上/下）和 **8 個軸測檢視**，連同資訊摘要和模型明細 JSON 一起存進 OpenViking。所有幾何、PMI（尺寸/公差/基準）、裝配層級和工藝細節都被保留，而且區分設計標註與系統自動計算的包裹體積。

Agent 拿到這些產物後，可以做自然語言查詢：

- "找一個帶水平 4 孔（Φ11，160×160mm）底座的 L 型支架"
- "生成 Part X 的 BOM 並用歷史採購報價估算成本"
- "列出所有使用 M3×8 內六角螺釘的產品及用量"

CAD 圖紙（DWG）保留整圖佈局，按檢視拆解識讀，結構化輸出標題欄、BOM 和技術要求。同一裝配體的 STEP 和 DWG 可以分別匯入，後續通過圖號/料號交叉關聯。

## 解析質量

Understanding API 在兩個公開文件理解榜單上的得分：

- **OmniDocBench v1.6 Full**：**98.58**（第二名 PaddleOCR-VL-1.8 為 97.43）
- **PureDocBench**：**80.45**（第二名 79.69）

複測指令碼已開源，見 [`benchmark/document_understanding/`](https://github.com/volcengine/OpenViking/tree/main/benchmark/document_understanding)。

## 三種解析路徑對比

OpenViking 有三種方式處理非文本類檔案，按需選擇即可：

| 路徑 | 能解析什麼 | 接入方式 | 適合場景 |
| --- | --- | --- | --- |
| **內建 parser** | Markdown、txt、程式碼 | 預設啟用 | 程式碼倉庫、純文本資料 |
| **Understanding API** | 表格中全部格式（含 3D/CAD） | 在 `ov.conf` 中開啟 `parser_api` | 需要高質量多模態解析 |
| **第三方 bridge** | PDF、Office、圖片（不含 3D/CAD） | 寫一個小服務，適配 `POST /api/v3/files`、`POST /api/v3/responses`、`GET /api/v3/responses/{id}` 三個端點 | 已有 LlamaParse / Azure AI Document Intelligence / Amazon Textract 訂閱，想複用 |

Bridge 示例見 [`examples/llamaparse-understanding-bridge/`](https://github.com/volcengine/OpenViking/blob/main/examples/llamaparse-understanding-bridge/README.md) —— 100 行左右 Python，把 OpenViking 的請求轉成 LlamaParse v2 就能跑通。

## 5 分鐘接入

1. **開通 Understanding API**：訪問 [產品頁](https://openviking.ai/understanding-api) 獲取 API Key

2. **編輯 `ov.conf`**，新增 `parser_api` 段：

```json
{
  "parser_api": {
    "enable": true,
    "host": "https://api.vikingdb.cn-beijing.volces.com/understanding-api",
    "api_key": "${UNDERSTANDING_API_KEY}",
    "extensions": ["pdf", "docx", "pptx", "xlsx", "epub", "dwg", "step", "stp", "sldprt", "sldasm", "jpg", "png", "mp4", "wav"],
    "http_timeout_seconds": 130
  }
}
```

`extensions` 控制哪些副檔名走 Understanding API，其他格式繼續使用內建 parser。

3. **重啟服務**，驗證連通性：

```bash
openviking-server doctor
```

4. **匯入一個 STEP 檔案試一下**：

```bash
ov add-resource demo.step --to viking://resources/try-understanding --wait
ov tree viking://resources/try-understanding
# 應該能看到 14 檢視 PNG、資訊摘要 Markdown、模型明細 JSON
```

## 計費

按解析服務折算後的 `usage.total_tokens` 計費，**¥4.8 / 百萬 tokens**。解析 100 萬 tokens ≈ ¥4.8，一個典型 PDF 大約幾千 tokens（幾分錢）。tokens 不等同於原檔案位元組數，也不等同於單次 LLM 呼叫的 input/output 之和，是服務端統一的計費用量單位。

開通入口和帳戶管理在 [火山引擎控制台](https://console.volcengine.com/vikingdb/openviking/region:openviking+cn-beijing/content-understanding/preview?screen=console&tab=activation&projectName=default)。
