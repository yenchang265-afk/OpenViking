---
description: "為 Hermes Agent 配置 OpenViking 持久上下文。"
---

# Hermes

> **推薦通過 [OpenViking 上下文 API](gateway/overview.md) 接入。** 關掉下面的外掛，把模型的 Base URL 指向閘道器、API Key 換成閘道器金鑰，閘道器會為新使用者訊息召回上下文並儲存對話。[上游](gateway/studio-management.md#upstreams)要自帶服務商 API Key，訂閱登入無法走閘道器。配置見[把客戶端接入 OpenViking 上下文 API](gateway/connect-clients.md#openclaw-and-hermes)，從零開始見[閘道器快速上手](gateway/overview.md)，兩種方式的取捨見[閘道器還是外掛](gateway/overview.md#gateway-or-plugin)，官網介紹見 [openviking.ai/gateway](https://openviking.ai/gateway)。

為 [Hermes Agent](https://hermes-agent.nousresearch.com/) 配置 OpenViking 持久上下文。

## 開始使用

在要使用的 Hermes profile 中執行：

```bash
hermes plugins install openviking --enable
hermes memory setup openviking
hermes
```

安裝時接受依賴安裝提示（Python 與 Node 各一個）。如果當前 Hermes 版本仍內建 OpenViking，請跳過安裝命令。
該版本會使用內建副本，不提供 Quick Local。

對話歷史用於理解當前聊天，OpenViking 儲存有用的上下文供後續聊天使用。共享上下文不關聯某個傳送者。

選擇 **Personal Agent** 可召回共享上下文和當前傳送者的上下文，並保留現有對話歷史設定。選擇 **Shared Agent** 可在每個群組或話題內共享對話歷史，並召回同一 OpenViking 使用者下所有傳送者的上下文。Shared Agent 會要求確認。

然後在 **Hermes 自己的配置選單**中選擇連線方式：

- **OpenViking Managed Service** 提供 **Volcengine** 和 **BytePlus** 兩個選項。
  Volcengine 使用固定的服務地址和
  [託管服務](https://www.volcengine.com/product/openviking-service?utm_source=opensource_docs&utm_medium=referral&utm_campaign=agent-integrations_05-hermes)的 API Key。
  BytePlus 使用者輸入 OpenViking API Key。
  詳見 [BytePlus 接入指南](../operate/deployment/cloud-providers.md)。
- **Custom** 使用服務地址和憑據連線 OpenViking，也可以複用已儲存的 `ovcli.conf`。
- **Quick Local** 安裝本地服務和 embedding 模型，複用受支援的 Hermes LLM 抽取上下文。
  LLM 仍可使用遠端 API。

舊版外掛連線 Volcengine 時使用 **OpenViking Service (VolcEngine Cloud)**，
連線 BytePlus 時使用 **Custom**。

嚮導還會在 profile 的 `config.yaml` 中寫入 HTTP MCP 連線 `mcp_servers.openviking`，覆蓋已有同名條目前會詢問。API Key 通過 profile `.env` 中的變數引用，不會以明文複製到 YAML；key 僅存在於 `ovcli.conf` 時，嚮導提示將其移到 `.env`。

自動召回和採集由一個 **Node.js** 橋接程式完成，即與外掛同版本的 npm 包 `@openviking/hermes-plugin`。Hermes 安裝外掛時會詢問是否安裝它；Node.js 或橋接程式缺失、版本不符時，嚮導會安裝，執行時不會下載。缺少時外掛提示一次並跳過這些自動操作，HTTP MCP 工具仍然可用。

## 自動上下文與身份

外掛將 Hermes 回呼對映到共享 OpenViking flow：`prefetch` 在模型呼叫前提供 `<openviking-context>`，`sync_turn` 採集本輪。首次提問包含 profile 上下文，某個傳送者首次出現時補充其 peer profile。對話歷史和壓縮繼續由 Hermes 管理；外掛繼續映象 Hermes 原生上下文的新增、替換和刪除。

聊天平臺使用者訊息使用 `<平臺>.<傳送者>` 作為 peer，助手訊息使用配置的 agent peer，CLI 輪次不帶 peer。`recall_scope: peer` 召回共享使用者上下文及當前傳送者的上下文；`shared` 和未設定 scope 時跨 peer 檢索。peer 用於組織同一 OpenViking 使用者內的上下文，不承擔使用者間授權。

服務端預設在 **20,000 待提交 token** 時提交，也按空閒策略提交。外掛在會話結束和壓縮前主動提交；重置、分支和恢復會話時結束舊會話並開啟新會話。空閒提交需要服務端開啟 `memory.session_auto_commit.enabled=true`。採集的上下文完成抽取後才能被召回。

可重試寫入進入 `$HERMES_HOME/openviking/` 下按 profile 隔離的離線佇列。投遞為至少一次，確認丟失後重試可能產生重複。定時任務、子代理和 flush 上下文可以召回，但跳過自動採集、提交和原生上下文映象；MCP 工具仍可用，包括寫入工具。這些顯式工具呼叫獨立於自動採集。

## 工具

服務端通過 HTTP MCP 提供全部工具，例如 `mcp__openviking__search`、`mcp__openviking__remember`、`mcp__openviking__add_skill` 和 `mcp__openviking__session_history`。各平臺的工具呼叫使用配置的 agent peer，自動按 actor 限定的召回使用當前傳送者。外掛不再維護自己的工具列表或刪除限制，遵循服務端許可權和工具引數。

客戶端打包本地檔案和目錄的功能已移除。遠端服務使用遠端 URL 或服務端上傳流程；僅提供客戶端本地路徑不會上傳檔案。

## Quick Local

Quick Local 保留本地服務的安裝、啟動、重啟和包管理。Hermes 退出後服務繼續執行；正常聊天使用已安裝的版本，不檢查更新。嚮導新增 HTTP `/mcp` 連線，並將專用的 `OPENVIKING_QUICK_LOCAL_API_KEY` 寫入 profile 的 `.env`。

本地服務啟動期間的寫入可以排隊，在下次會話開始時重放。服務就緒前啟動的 CLI 會話可能沒有 OpenViking 工具；服務就緒後執行 `/reload-mcp`。原埠被佔用導致 Quick Local 更換埠時，重新執行嚮導更新 MCP URL。

支援的模型、服務控制和執行環境升級說明見[外掛指南](https://hermes-agent.nousresearch.com/docs/plugins/openviking)。

## 檢視狀態

```bash
hermes memory status
```

`available` 表示 provider 已配置，不代表服務健康，也不代表上下文抽取成功。

## 更新並遷移到 3.0 {#upgrade-notes}

```bash
hermes plugins update openviking
hermes memory setup openviking
```

**升級後必須重跑一次嚮導，Quick Local 使用者也一樣。** 嚮導新增 MCP 連線，替換外掛原有工具。未執行這一步時，新外掛沒有 OpenViking 工具，並在注入的上下文中提示執行嚮導。配置後重啟 Hermes 或 gateway；連線設定和已有服務端資料保留。

- 將提示詞和 skill 中的 `viking_*` 工具名改為 `mcp__openviking__*`，具體名稱和引數以服務端工具列表為準。現在提供服務端完整工具列表，包括定時任務和子代理中的寫入能力。
- 自動採集現在包含外掛自己的工具呼叫和結果；提交閾值由服務端執行，不再由客戶端輪詢。
- `recall_full_read_limit`、`recall_resources`、`recall_request_timeout_seconds`、`recall_max_injected_chars` 及舊的葉子命中加分已退役。
- 自動召回與其他 OpenViking 外掛傳送相同的請求，範圍是 events、entities、preferences、experiences、resources 和 skills。case 和 trajectory 記憶（僅在服務端開啟 agent evolution 時產生）不再自動注入，`search` 工具仍可檢索到。
- 未設定 `recall_scope` 現在等同於 `shared`，召回不帶 actor peer；此前使用 agent actor，但不顯式指定範圍。
- 外掛保留一個遷移版本來恢復舊的待提交標記，按連線篩選後提交併刪除已恢復的標記。

更新 Quick Local 服務時，重新執行嚮導並選擇 Quick Local。Hermes 更新移除舊內建 provider 時，會為已使用 OpenViking 的 profile 嘗試安裝目錄外掛；失敗時執行上面的安裝命令。本頁的 3.0 行為適用於目錄外掛，不適用於舊內建 provider。

## 更多資訊

- [外掛指南](https://hermes-agent.nousresearch.com/docs/plugins/openviking)
- [整合能力參考](plugin-development.md)
- [服務部署](../operate/deployment/self-hosted.md)
- [API Key](../operate/security/authentication.md)
