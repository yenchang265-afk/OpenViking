---
description: 關於 OpenViking 基礎概念、安裝配置、檢索調優、會話與記憶提取及常見故障排查的高頻問答。
---

# 常見問題（FAQ）

## 基礎概念

### OpenViking 是什麼？解決什麼問題？

OpenViking 用檔案系統組織 Agent 的資源、記憶和技能，支援按路徑瀏覽、語義檢索與按需分層讀取，並將從會話中提取的偏好與經驗沉澱下來供後續任務複用。

它主要解決構建 Agent 時的四個痛點：

- **上下文碎片化**：記憶、資源、技能分散在不同位置，難以統一治理
- **檢索效果不佳**：平鋪式切塊丟失目錄結構與上下文語境
- **檢索過程黑盒**：召回異常時缺乏可觀測手段定位原因
- **記憶迭代受限**：缺少跨會話持續演進的任務記憶

應用需要將檢索與會話提交接入自己的執行鏈路；單純部署服務端並不會自動為 Agent 注入上下文。建議先通過[快速開始](../../getting-started/quickstart.md)匯入並檢索一份資料，再按需參考 [Agent 整合概覽](../../agents/overview.md)。

### OpenViking 和傳統向量資料庫有什麼本質區別？

傳統向量資料庫聚焦向量儲存和相似度檢索；OpenViking 在此之上提供上下文目錄、分層摘要、資源匯入、會話管理與記憶提取能力。

| 需求 | OpenViking 提供的能力 |
| --- | --- |
| 組織上下文 | 通過 `viking://` 路徑統一管理資源、記憶與技能 |
| 檢索內容 | 在目錄與許可權範圍內執行向量檢索，可選意圖分析與 Rerank |
| 控制讀取量 | 先讀目錄摘要（L0）或概覽（L1），再按需載入全文（L2） |
| 複用會話經驗 | 提交會話後按記憶策略提取並更新長期記憶 |
| 排查檢索問題 | 通過日誌、Operation Telemetry 與指標追蹤檢索鏈路 |

若應用只需對已有向量做相似度查詢，應先評估現有向量庫是否已夠用；建議用真實業務資料與代表性問題對比召回質量、讀取量、延遲與成本後再選型。

### 什麼是 L0/L1/L2 分層模型？

Agent 先讀取簡短摘要定位目標，再按需載入正文，減少無關內容擠佔上下文視窗：

| 層級 | 內容 | 預設目標長度 | 用途 |
| --- | --- | --- | --- |
| L0 | 目錄摘要（`.abstract.md`） | 256 字元 | 檢索與快速篩選 |
| L1 | 目錄概覽（`.overview.md`） | 4,000 字元 | 導航與精排 |
| L2 | 原始檔案或解析正文 | 無統一上限 | 按需讀取細節 |

L0/L1 為目錄級伴隨檔案，是否可用取決於處理狀態和配置。資源目錄的 L1 開頭為生成摘要（按 `semantic.overview_max_chars` 截斷），末尾為導航指引；自動生成的 L0 儘量從 L1 取完整句子直至 `semantic.abstract_max_chars`（首句超限時保留完整首句）。詳見[上下文模型](../../concepts/context-model.md)。

### Viking URI 是什麼？

Viking URI（`viking://{scope}/{path}`）是 OpenViking 的統一資源識別符號，用於精確定位任意上下文：

```text
viking://
├── resources/              # 共享知識庫：文件、程式碼、網頁等
│   └── my_project/
├── user/
│   └── {user_id}/          # 使用者私有上下文（別名：viking://~/）
│       ├── memories/       # 使用者記憶
│       ├── resources/      # 使用者私有資料
│       ├── skills/         # 使用者私有技能（預設）
│       ├── peers/{peer_id}/
│       │   ├── memories/   # Peer 記憶
│       │   └── resources/  # Peer 資料
│       └── sessions/       # 會話與歸檔歷史
└── agent/                  # 可選的帳號級共享 Agent 能力
    └── skills/             # 共享技能
```

## 安裝與配置

### 環境要求是什麼？

- **Python**：3.10 及以上
- **編譯工具**（僅從原始碼安裝或無預編譯包平臺需要）：Rust/Cargo、GCC 9+ 或 Clang 11+
- **必需模型**：Embedding 提供方（火山引擎 Doubao、OpenAI、VikingDB、Jina 或本地 Ollama）
- **可選模型**：VLM（多模態解析、摘要與記憶提取）和 Rerank（提升檢索精度）

### OpenViking 如何訪問 AGFS/RAGFS 檔案系統？

OpenViking 通過 Rust 繫結（`ragfs_python` / `RAGFSBindingClient`）在 Python 程序內直接執行 RAGFS 邏輯，共享庫隨預編譯 wheel 分發（使用遠端儲存後端時仍會發起網路請求）。

::: warning 注意
OpenViking 已移除廢棄的 AGFS HTTP 客戶端模式。服務端檔案系統訪問僅通過程序內 Rust 繫結完成；這不影響 OpenViking Server HTTP API、`ov` CLI 或 `SyncHTTPClient` / `AsyncHTTPClient`。
:::

### 遇到 `"AGFS binding library not found"` 怎麼辦？

通常表示 RAGFS 共享庫缺失或載入失敗。先確認當前 Python 版本與平臺存在預編譯 wheel 並重新安裝（`pip install openviking --upgrade --force-reinstall`）；僅在無對應 wheel 或需改動原生程式碼時[從原始碼構建](https://github.com/volcengine/OpenViking/blob/main/docs/repository/CONTRIBUTING_CN.md)。

### 如何配置 OpenViking？

建立 `~/.openviking/ov.conf`（預設自動載入，也可通過 `OPENVIKING_CONFIG_FILE` 或 `--config` 指定路徑），替換下方示例模型與憑據；完整欄位見[服務端配置參考](../../reference/config/server.md)：

```json
{
  "embedding": {
    "dense": {
      "provider": "volcengine",
      "api_key": "your-api-key",
      "model": "doubao-embedding-vision-251215",
      "dimension": 1024,
      "input": "multimodal"
    }
  },
  "vlm": {
    "provider": "volcengine",
    "api_key": "your-api-key",
    "model": "doubao-seed-2-0-lite-260428",
    "api_base": "https://ark.cn-beijing.volces.com/api/v3"
  },
  "rerank": {
    "provider": "vikingdb",
    "ak": "your-access-key",
    "sk": "your-secret-key",
    "model_name": "doubao-seed-rerank",
    "model_version": "251028"
  },
  "storage": {
    "workspace": "./data",
    "agfs": { "backend": "local" },
    "vectordb": { "backend": "local" }
  }
}
```

### 支援哪些 Embedding 提供方和檔案格式？

- **Embedding 提供方**（支援 Dense、Sparse、Hybrid 模式）：`volcengine`、`openai`、`vikingdb`、`jina`、`ollama`（本地 OpenAI 相容服務，無需 API Key）。
- **檔案格式**：文本（`.txt`、`.md`、`.json`、`.yaml`）、程式碼（`.py`、`.js`、`.ts`、`.go`、`.java`、`.cpp` 等）、文件（`.pdf`、`.docx`）、圖片（`.png`、`.jpg`、`.jpeg`、`.gif`、`.webp`）、影片（`.mp4`、`.mov`、`.avi`）與音訊（`.mp3`、`.wav`、`.m4a`）。

## 核心功能

### 如何初始化 Python SDK 並操作檔案系統、資源與會話？

模型與儲存配置統一由服務端 `ov.conf` 管理，客戶端通過 HTTP 連線：

```python
from openviking_sdk import SyncHTTPClient, TextPart

client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")
client.initialize()

# 新增資源並等待處理完成
client.add_resource(
    path="./document.pdf",
    parent="viking://resources",
    options={"reason": "專案技術文件"},
)
client.wait_processed()

# 類 Unix 檔案瀏覽與分層讀取
items = client.ls(uri="viking://resources/")
abstract = client.abstract(uri="viking://resources")
overview = client.overview(uri="viking://resources")
content = client.read(uri="viking://resources/doc.md")

# 會話與記憶提取
session_info = client.create_session()
session = client.session(session_id=session_info["session_id"])
session.add_message(role="user", parts=[TextPart(text="幫我分析這段程式碼的效能問題")])
session.add_message(role="assistant", parts=[TextPart(text="我來檢查一下...")])
session.commit()
```

### 新增資源時 `to` 和 `parent` 有什麼區別？

| 維度 | `to` | `parent` |
| --- | --- | --- |
| 傳入內容 | 完整最終 URI，**含葉子名** | **已存在的父目錄**，葉子名由來源推導 |
| 同名衝突處理 | 原地同步目標目錄（刪除新來源中不存在的可見條目；保留 `.abstract.md`、`.overview.md`、`.search_tags.json` 等以點號開頭的隱藏後設資料檔案） | 不覆蓋，自動重新命名為 `name_1`、`name_2`…… 並返回 warning |
| 適用場景 | 路徑名確定或原地更新已有資源 | 葉子名由服務端派生（URL/倉庫/大檔案切分）或不可觸碰目標已有內容 |

同時傳 `to` 和 `parent` 會報錯；兩者都留空時行為同 `parent`。`to` 指向 `viking://resources` 等名稱空間根時按父目錄處理（其他不存在的父目錄可傳 `options={"create_parent": True}`）。注意 `processing_mode="vectors_only"` 會跳過語義處理，導致保留下來的 `.abstract.md`/`.overview.md` 仍描述舊內容；需同步更新摘要時使用預設 `semantic_and_vectors`。

### `find()` 和 `search()` 有什麼區別？

| 特性 | `find()` | `search()` |
| --- | --- | --- |
| 會話上下文與意圖分析 | 不使用 | 可選；傳入有內容的 `session_id` 且開啟 `retrieval.enable_intent` 時呼叫 LLM |
| 延遲 | Embedding + 檢索（+ 可選 Rerank） | 觸發意圖分析時增加一次 LLM 呼叫 |
| 適用場景 | 明確的語義直查 | 需要理解上下文的複雜任務 |

### 支援哪些記憶型別？

內建 `profile`、`preferences`、`entities`、`events`、`cases`、`trajectories`、`experiences`（可按策略擴充套件）。記憶均儲存在當前 User 或 Peer 名稱空間下，不存在可寫的 `viking://agent/memories` 目錄，詳見[上下文模型](../../concepts/context-model.md)。

## 檢索最佳化

### 如何提升檢索質量？分數如何計算？

1. **檢查 L0/L1 摘要：** 若 `.abstract.md`/`.overview.md` 偏差較大，可調整匯入 `instruction` 或摘要模板。
2. **合理組織目錄：** 檢索時配合 `target_uri` 縮小範圍。
3. **利用會話上下文：** 保持 `retrieval.enable_intent` 開啟並向 `search()` 傳入 `session_id`。
4. **匹配 Embedding 模態：** 多模態內容使用 `input: "multimodal"`。
5. **評估 Rerank：** 對比啟用前後的排序結果（支援 VikingDB、Jev / TypeSafe System One 等，見[服務端配置參考](../../reference/config/server.md)）。

**分數與全域檢索機制：** 未啟用 Rerank 時直接按向量分數排序並返回最多 `limit` 條（訪問頻次、更新時間與父目錄分數不額外加權）。啟用可用 Rerank 時，THINKING 模式在目錄、許可權與 level 過濾條件下執行一次全域檢索召回最多 `2 × limit` 條候選，統一精排後返回最多 `limit` 條（Rerank 失敗則回退向量分數）；不會逐層遞迴目錄，也不在精排後發起二次召回。

## 故障排查

### 資源新增後沒有被索引

1. **確認非同步任務狀態：** 新匯入可傳 `wait=True`，已提交任務通過 `client.get_task(task_id)` 查詢而勿重複匯入（`pending`/`running` 需繼續等待，`failed`/`cancelled` 檢視錯誤詳情，見[系統與運維 API](../../reference/api/system-and-ops.md)）。
2. **核對 Embedding 配置：** 檢查 `ov.conf` 中的 `api_key`、`model`、`api_base` 與 `dimension`。
3. **檢查檔案格式與服務端日誌：** 確認副檔名在支援列表中並檢視服務端日誌（客戶端 Python 日誌設定不會影響遠端服務端）。

### 搜尋未返回預期結果

1. 確認資源已落庫（`client.ls(uri="viking://resources/")`）且匯入任務為 `completed`。
2. 檢查 `target_uri` 是否範圍過窄，嘗試放寬目錄範圍。
3. 用 `client.abstract(uri=...)` 檢查 L0 摘要質量，並對比 `find()` 與 `search()`。

### 記憶提取未生效

1. 確認已呼叫 `session.commit()`（非同步模式下檢查 commit 任務狀態）。
2. 確認 `ov.conf` 已配置可用的 `vlm`。
3. 確認對話包含可提取事實或偏好而非純閒聊，隨後檢查 `client.ls(uri="viking://~/memories/")`。

### 效能排查

1. 先通過[監控與排障](monitoring.md)定位瓶頸（佇列、模型延遲或儲存 I/O），再調整併發。
2. 合理設定 Embedding `batch_size`；本地開發使用 `local` 後端；在 FastAPI 或 Agent 框架等非同步事件迴圈中優先使用 `AsyncHTTPClient`，指令碼和 Notebook 使用 `SyncHTTPClient`。

## 開源協議

核心服務端、Web Studio 前端與 VikingBot 採用 **AGPLv3** 協議；SDK、CLI、外掛及大多數示例採用 **Apache 2.0** 協議。詳見倉庫 [LICENSING.md](https://github.com/volcengine/OpenViking/blob/main/LICENSING.md)。

## 相關文件

- [產品概覽](../../getting-started/overview.md) 與 [快速開始](../../getting-started/quickstart.md)
- [架構與儲存](../../concepts/architecture.md)、[上下文提取](../../concepts/extraction.md) 與 [檢索機制](../../concepts/retrieval.md)
- [監控與排障](monitoring.md) 與 [服務端配置參考](../../reference/config/server.md)
