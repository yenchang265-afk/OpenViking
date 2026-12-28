---
description: 瞭解 OpenViking 的上下文型別、使用入口與部署模式，快速選定適合的接入路徑。
---

# 產品概覽

OpenViking 是面向 AI Agent 的開源上下文資料庫，將資料、記憶、技能、規則與即時上下文統一組織在 `viking://` 虛擬檔案系統中，結合路徑字首索引、標籤過濾、L0/L1/L2 分層載入與多租戶許可權邊界，向 Agent 按需供給精準上下文。

首次使用建議先完成[快速開始](quickstart.md)，在本地跑通一次可核對來源的問答，再按下面的任務和部署方式選擇後續路徑。

## 從任務出發

| 你的任務 | OpenViking 提供什麼 | 核心功能 |
| --- | --- | --- |
| 基於專案文件或程式碼回答問題 | 匯入資料、按路徑與標籤過濾檢索並回溯原文 | [資源匯入與組織](../features/resources.md) · [檢索](../features/retrieval.md) |
| 讓新會話延續已有背景與經驗 | 記錄會話、抽取 User / Peer 長期記憶並追蹤經驗複用 | [記憶與會話](../features/memory-and-sessions.md) |
| 複用成熟的工作方法 | 儲存與檢索技能（Skill），引導 Agent 按規範執行 | [技能管理](../features/skills.md) |
| 接入即時外部系統狀態 | 將遠端 MCP 工具掛載為可檢索的即時上下文節點 | [即時上下文](../features/live-context.md) |
| 按規範約束檢查任務與行動 | 將規範或策略編譯為規則（Rule），按任務召回適用條款 | [規則（Beta）](../features/rules.md) |
| 將原始資料整理成結構化知識 | 按技能將資料增量編譯為 Wiki、知識圖譜或報告 | [上下文編譯](../features/context-compilation.md) |
| 匯入 3D / CAD / 多模態資料並保留細節 | 通過 Understanding API 將 STEP、DWG、音影片等 43 種檔案解析為 Markdown + JSON 產物 | [多模態內容理解](../features/understanding-api.md) |
| 多團隊隔離、目錄共享與憑據脫敏 | Account / User / Peer 隔離、目錄 ACL 與版本化隱私脫敏 | [租戶、使用者與 Peer 隔離](../features/tenancy-and-peers.md) · [訪問控制](../features/access-control.md) |

## 上下文型別

| 型別 | 儲存內容 | 如何驗證效果 |
| --- | --- | --- |
| **資料（Resource）** | 文件、網頁、程式碼倉庫等外部資料 | 回答中的關鍵結論能夠直接回到原文核對 |
| **記憶（Memory）** | 從會話提取的 User / Peer 偏好、事實與任務經驗 | 新會話無需重複交代即可應用歷史背景 |
| **技能（Skill）** | 工作流指令與配套檔案 | Agent 讀取 Skill 後輸出符合要求的產物 |
| **規則（Rule，Beta）** | 特定條件下必須遵守的義務、禁止項和例外 | Agent 結合當前任務上下文核對召回規則，並調整行動或回答 |
| **即時上下文（Live Context）** | 繫結遠端 Streamable HTTP MCP 工具的即時節點 | 讀取節點 L2 時按需呼叫上游工具並返回即時結果 |

所有內容均通過 `viking://` URI 定位。已知路徑時可直接讀取；未知位置時先檢索，再按目錄摘要、概覽到正文的順序按需展開。底層設計見[上下文模型](../concepts/context-model.md)與 [Viking URI](../concepts/viking-uri.md)。

## 使用入口

![CLI、已有 Agent 和 VikingBot 連線 OpenViking 上下文服務；閘道器為相容客戶端提供接入路徑。](/quickstart/overview.zh.svg)

| 入口 | 適用場景 |
| --- | --- |
| **CLI 與 Web Studio** | 通過終端命令操作上下文見 [CLI 入門](cli.md)（`ov`），視覺化瀏覽檔案、檢索與監控任務見 [Web Studio](studio.md)。 |
| **已有 Agent** | 為日常程式設計工具或 Agent 框架接入共享上下文與記憶。不同外掛的捕獲、提交和召回能力各有差異，見 [Agent 接入引導](../agents/onboarding.md)與 [Agent 整合概覽](../agents/overview.md)。 |
| **VikingBot** | OpenViking 內建 Agent，用於開箱即用的問答與工具任務，[快速開始](quickstart.md)預設走這條路線。 |
| **上下文 API** | 為支援 API Key 接入的客戶端代理模型請求，無需開發外掛即可獲得記憶與 OpenViking 工具能力。見[OpenViking 上下文 API](../agents/gateway/overview.md)。 |
| **SDK / HTTP** | 在自有應用中精細控制匯入、檢索、會話與管理流程。見 [API 概覽](../reference/api/overview.md)。 |

## 部署模式

按資料存放位置、運維分工和支援訴求選擇合適的執行方式。

| 方式 | 執行環境與資料 | 運維與支援 | 準備工作 |
| --- | --- | --- | --- |
| **開源自建** | 本機、自有伺服器或雲環境，儲存自行配置 | 自行負責部署、升級、備份與訪問控制；社群提供幫助 | 執行環境、模型憑據與儲存 |
| **託管雲服務** | 火山引擎或 BytePlus 託管（區域與資料條款以服務說明為準） | 服務方維護基礎設施；使用者管理接入、資料與金鑰 | 開通服務並獲取 API Key |
| **企業私有化部署** | 按交付方案部署到自有云帳號、VPC 或離線環境 | 運維分工、技術支援與驗收範圍按交付協議約定 | 申請部署物料、License 並完成環境檢查 |

### 開源自建

適合需要自主控制環境、本地除錯或深度整合到自有應用的場景。開源服務端採用 [AGPLv3](https://github.com/volcengine/OpenViking/blob/main/LICENSE) 協議。

- 本地評估請直接跟隨[快速開始](quickstart.md)。
- 團隊共享前，按[自建部署指南](../operate/deployment/self-hosted.md)配置認證、持久化儲存與備份。

### 託管雲服務

- **火山引擎**：OpenViking Context 是基於開源核心的託管服務。在[火山引擎 OpenViking 控制台](https://console.volcengine.com/vikingdb/openviking/region:openviking+cn-beijing)獲取 API Key 後，於 `ov config` 中選擇 **OpenViking 託管服務 → Volcengine** 儲存連線即可。套餐額度、可用區域及 VikingBot / Compile Runtime 支援範圍見[官方服務文件](https://docs.volcengine.com/docs/84313/2374478)。
- **BytePlus**：託管在亞太（柔佛）區域。按[雲服務接入指南](../operate/deployment/cloud-providers.md)使用例項 API Key 連線，在 `ov config` 中選擇 BytePlus 會自動填入服務地址。

### 企業私有化部署

適合需要私有化交付、部署物料與官方支援的團隊。通過[官方諮詢表單](https://my.feishu.cn/share/base/form/shrcnMFqymCd9sq77sLk34Krxoc)確認方案並申請部署物料與 License。Kubernetes 與 VikingDB 部署要求見[企業私有化部署](../operate/deployment/private-deployment.md)。

## 下一步

- 5 分鐘跑通本地閉環：[快速開始](quickstart.md)。
- 已有服務地址？直接配置命令列見 [CLI 入門](cli.md)，或開啟 [Web Studio](studio.md)。
- 為你的日常程式設計工具接入記憶：[Agent 接入引導](../agents/onboarding.md)。
- 深入瞭解路徑字首索引、Tag 過濾、BM25 與上下文組裝：[檢索](../features/retrieval.md)。
