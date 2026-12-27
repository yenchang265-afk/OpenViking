---
description: "將 OpenViking 配置為 QwenPaw 的長期記憶後端，選擇提交策略並驗證跨會話召回。"
---

# QwenPaw

在 QwenPaw 中安裝 [OpenViking 記憶外掛](https://github.com/agentscope-ai/QwenPaw/tree/main/plugins/memory/openviking)後，Agent 可以在新對話中自動召回相關記憶，也可以呼叫 `memory_search` 主動查詢記憶。

外掛通過 REST API 將對話文本和搜尋請求傳送到你指定的 OpenViking 服務。請使用可信的服務地址。

## 前置條件

- 外掛 `1.0.1` 要求 [QwenPaw](https://github.com/agentscope-ai/QwenPaw) `2.3.0b3` 或更高版本。
- 一個 QwenPaw 可以訪問的 OpenViking 服務。自行部署時，請按[快速開始](../getting-started/quickstart.md)配置向量模型（Embedding）和記憶提取模型（VLM）。
- 目標使用者的 [OpenViking API Key](../operate/security/authentication.md)。不要使用模型提供商的 API Key。

## 安裝外掛

在 QwenPaw 控制台的 **官方外掛** 中搜索 **OpenViking Memory**，安裝並確認外掛已啟用。

也可以在執行 QwenPaw 的環境中通過命令列安裝指定版本：

```bash
qwenpaw plugin install https://download.qwenpaw.agentscope.io/files/plugins/memory/memory-openviking/memory-openviking-1.0.1.zip
```

如需從原始碼安裝，請參閱 [QwenPaw 外掛 README](https://github.com/agentscope-ai/QwenPaw/blob/main/plugins/memory/openviking/README_ZH.md)。

## 連線 OpenViking

1. 開啟目標 Agent 的 **執行配置**，將 **長期記憶管理後端** 設為 **OpenViking**。
2. 在 **OpenViking 記憶配置** 中填寫 **服務端點** 和 **租戶 API Key**。使用上面準備的 OpenViking 使用者金鑰。
3. 在 **自動記憶搜尋** 中保持 **啟用自動召回** 開啟，選擇 **提交策略**，儲存配置。首次驗證建議選擇 **每個完成的對話輪次提交**。

如果兩個服務都直接執行在同一臺機器上，服務端點通常是 `http://127.0.0.1:1933`。
如果它們在同一 Docker Compose 網路中，且服務名為 `openviking`，請使用 `http://openviking:1933`。

自動召回會在模型回答前檢索相關記憶。關閉它不會停止後臺寫入，也不會停用 `memory_search`。
不同對話有各自的會話，但使用同一個 OpenViking 使用者身份的 Agent 可能共享長期記憶。

## 選擇提交策略

每輪對話結束後，外掛都會在後臺把新增的使用者和助手文本追加到 OpenViking 會話。兩種策略的區別是**何時提交這些訊息**。

| 提交策略 | 何時提交 | 適用場景 |
| --- | --- | --- |
| 由 OpenViking 自動提交（`auto`，預設） | 服務端根據會話中的訊息量或空閒時間等條件批次提交。 | 日常對話，減少提交次數。 |
| 每個完成的對話輪次提交（`every_turn`） | 每輪訊息追加成功後，外掛立即請求提交該會話的全部待提交訊息。 | 短對話，或首次驗證跨會話召回。 |

在 `auto` 下，訊息數超過 20 條（不是 20 輪）是觸發條件之一。按訊息數提交時，最近 4 條訊息留在活動會話中，暫不歸檔。
兩次自動提交至少間隔 60 秒。

只有服務端開啟 `memory.session_auto_commit.enabled`，空閒 300 秒的提交策略才會生效。空閒提交會歸檔全部待提交訊息。詳見[服務端配置](../reference/config/server.md)。

**提交成功不等於記憶已可檢索。** 提交會歸檔訊息並觸發後臺[記憶提取](../features/memory-and-sessions.md)。提取需要時間，也不是每條訊息都會形成長期記憶。

## 驗證跨會話召回

### 寫入一條測試記憶

使用同一個 Agent 和 OpenViking 使用者，選擇 `every_turn` 並開啟自動召回。先在一段對話中告訴 Agent：

> 我負責維護藍杉溫標，裝置編號是 LS-4827，每週三檢查一次。

等 Agent 回覆，並給 OpenViking 留出提取記憶的時間。如果 [OpenViking CLI](../reference/cli/ov.md) 已連線到同一服務並使用同一使用者身份，可以先檢查能否檢索到這條記憶：

```bash
ov find "藍杉溫標" --uri viking://~/memories --read-content
```

### 驗證自動召回

在 QwenPaw 中**新建對話**，不要在問題中給出答案：

> 請不要呼叫工具。藍杉溫標的裝置編號是什麼？每週哪天檢查？

確認回答包含 `LS-4827` 和“每週三”，並檢查本輪沒有呼叫 `memory_search`。

### 驗證工具搜尋

關閉自動召回並儲存，再新建對話：

> 請呼叫 `memory_search` 查詢藍杉溫標的裝置編號和檢查日。

如果 QwenPaw 請求審批，請確認此次搜尋。展開工具呼叫，檢查 **工具返回的內容** 是否包含編號和檢查日。驗證後恢復你需要的召回設定和提交策略。

## 常見問題

- **連不上服務**：從 QwenPaw 所在的環境檢查服務地址。容器中的 `127.0.0.1` 指向容器自身。
- **認證失敗**：確認填寫的是目標使用者的 OpenViking 金鑰，且寫入和查詢使用同一個使用者身份。
- **新對話中查不到記憶**：使用 `auto` 時，短對話可能尚未提交。可切換到 `every_turn` 後傳送一條新事實再試。如果訊息已歸檔，檢查服務端的記憶提取任務和模型呼叫。僅 `/health` 正常不能證明提取成功。
