---
description: 在瀏覽器中使用 OpenViking Studio 瀏覽資料與記憶、測試語義檢索、跟蹤後臺任務以及管理上下文 API 與技能。
---

# Web Studio

OpenViking Studio 是由 `openviking-server` 直接在 `/studio/` 路徑提供的 Web 工作臺（本地預設地址：`http://127.0.0.1:1933/studio/`），用於瀏覽 `viking://` 檔案、驗證檢索結果、跟蹤後臺任務並核對 Agent 實際讀取的上下文。

## 開啟並連線服務

1. 確認 OpenViking 服務正在執行（本地執行 `openviking-server`，或準備遠端服務地址）。
2. 在瀏覽器訪問 `<服務地址>/studio/`。
3. 在連線嚮導中選擇**開源服務**，填入服務地址（如 `http://127.0.0.1:1933`）與介面語言。
4. 在身份頁面填寫 User/Admin API Key（本地未開認證可留空），點選**驗證連線**，核對帳號（Account）和使用者（User）資訊後進入 Studio。

Root/Admin Key 為可選管理憑據，日常瀏覽與檢索按使用者身份範圍執行。後續可隨時通過左上角連線選單或**連線設定**切換環境。

## 首頁與檔案系統

**首頁**展示上下文資料量、今日 Token 用量、今日檢索次數及提交趨勢：

![首頁：上下文資料量、Token 用量和檢索次數](/quickstart/studio/home-zh.jpg)

進入**檔案系統**可展開 `resources`（共享與專案資料）、`user`（使用者記憶）和 `agent`（共享技能與工具）。選中檔案可切換**預覽**或**原始碼**、從工具欄複製完整 `viking://` URI、點選**新增資源**匯入新資料，或在工具欄使用[版本快照](../features/snapshots.md)與 [OVPack](../features/ovpack.md)：

![檔案系統：展開燈塔專案目錄並閱讀資料原文](/quickstart/studio/files-zh.jpg)

## 檢索與核對原文

進入**檢索**，選定檢索方式與目標目錄（如[快速開始](quickstart.md)中的 `viking://resources/lighthouse-demo`）即可驗證召回效果：

![檢索：限定燈塔專案目錄，返回原文和目錄摘要](/quickstart/studio/retrieval-zh.jpg)

| 方式 | 適用場景 |
| --- | --- |
| `find` | 單次問題的語義檢索 |
| `search` | 結合會話上下文理解意圖的增強檢索 |
| `grep` | 在檔案內容中匹配文本或正規表示式 |
| `glob` | 按路徑模式匹配 URI |

每條結果都會展示 URI、摘要描述、上下文層級與相關度；點選即可檢視原文核對事實。

## 跟蹤任務與會話

資料匯入、會話提交與索引重建均以非同步任務執行。進入**任務中心**可按任務型別或狀態篩選，檢視各處理階段進度、耗時與執行日誌：

![任務詳情：資料處理完成，並顯示解析、語義處理和向量化進度](/quickstart/studio/task-zh.jpg)

任務變為**已完成**後，返回**檔案系統**和**檢索**核對結果；若任務失敗，可在詳情日誌中定位出錯階段。

## 其他常用頁面

| 頁面 | 功能 | 延伸閱讀 |
| --- | --- | --- |
| **會話** | 瀏覽對話記錄並檢視會話提交帶來的記憶更新 | [記憶與會話](../features/memory-and-sessions.md) |
| **VikingBot** | 與內建 Agent 對話並呼叫資料工具（需啟用 `--with-bot`） | [VikingBot](../agents/vikingbot.md) |
| **技能** | 瀏覽與管理可供 Agent 複用的技能（Skill） | [技能管理](../features/skills.md) |
| **編譯** | 將資料整理為 Wiki 等產物（需配置 Compile Runtime） | [上下文編譯](../features/context-compilation.md) |
| **定時同步** | 管理週期性資源同步任務 | [資源與 Watch API](../reference/api/resources.md) |
| **請求日誌 / 監控** | 排查呼叫失敗、檢視佇列、模型和儲存狀態 | [監控與觀測](../operate/observability/monitoring.md) |
| **上下文 API** | 管理上游模型、上下文策略與閘道器金鑰 | [在 Studio 中管理閘道器](../agents/gateway/studio-management.md) |

頁面可見功能與資料範圍受服務端配置和身份許可權控制，詳見[訪問控制](../features/access-control.md)。

## 常見問題

| 現象 | 處理方式 |
| --- | --- |
| 連線或鑑權失敗 | 核對服務地址，並確認所用 API Key 與服務端認證模式匹配，見[身份認證](../operate/security/authentication.md)。 |
| 目錄概覽不存在 | 在**任務中心**檢查處理狀態；概覽生成取決於處理模式與配置，見[上下文模型](../concepts/context-model.md)。 |
| 看不到上下文 API 或 VikingBot 頁面 | 上下文 API 需在 `ov.conf` 開啟 `gateway.enabled: true`，VikingBot 需以 `openviking-server --with-bot` 啟動。 |

## 下一步

- 在終端或 Agent Shell 中使用命令列客戶端：[CLI 入門](cli.md)。
- 一條提示詞把 OpenViking 接入日常程式設計工具：[Agent 接入引導](../agents/onboarding.md)。
- 在自己的語料上調優並評估召回效果：[檢索指南](../features/retrieval.md)。
