# Magpie 的 OpenViking 外掛

`@openviking/magpie-plugin` 在模型請求前召回上下文，採集完整對話輪次，並橋接
OpenViking 服務端的 MCP 工具。外掛同時在 **Agents → OpenViking** 提供獨立開關
控制的 OV/VikingBot 模型管理。

[English](README.md) · [模型管理](models/README_CN.md)

## 安裝

使用支援非同步閘道器鉤子和宿主來源識別的 Magpie；識別 `magpie-key` 來源需要
v0.1.2208 或更新版本。外掛執行在 Magpie 的 Bun 宿主中，舊宿主的未知來源會跳過。

```sh
magpie plugin add @openviking/magpie-plugin
```

更新或移除：

```sh
magpie plugin update
magpie plugin rm @openviking/magpie-plugin
```

`magpie plugin update` 會更新所有通過 npm 安裝的外掛，從本地路徑新增的外掛會跳過。

從原始碼目錄安裝時先生成共享模組：

```sh
node examples/memory-plugin-shared/sync.mjs
magpie plugin add ./examples/magpie-memory-plugin
```

`npm pack` 會自動生成共享模組。原始碼目錄與 npm 安裝的工具字首可能不同。
直接新增整個 OpenViking 倉庫不會選中這個外掛子目錄。服務端需支援 MCP 和會話
自動提交策略（OpenViking 0.4.14 或更新版本），無需啟用 OpenViking 上下文 API。

## 連線和開關

外掛讀取 `~/.openviking/ovcli.conf`，也可以通過 **Magpie 程序環境**中的
`OPENVIKING_CLI_CONFIG_FILE` 指定檔案。遠端宿主讀取遠端檔案；檔案修改在後續
鉤子生效，程序環境修改後需重啟 Magpie。

```json
{
  "url": "http://127.0.0.1:1933",
  "api_key": "<your-user-api-key>",
  "plugin": {
    "magpie": {
      "autoRecall": true,
      "autoCapture": true,
      "mcpEnabled": true,
      "recallPeerScope": "all",
      "recallContextTimeoutMs": 2000
    }
  }
}
```

連線欄位包括 `url`、`api_key`、`account`/`account_id`、`user`/`user_id`、
`actor_peer_id`/`peer_id`、秒單位的 `timeout`、`extra_headers`（別名
`extra_header`）。LDAP 使用 `auth_mode: "ldap"`、`ldap_username`（或 `user`）和
`ldap_password`；OIDC 使用 `auth_mode: "oidc"` 和 `oidc_token`（或 `api_key`）。
LDAP/OIDC 的 Authorization 優先於 API key，不傳送斷言帳號/使用者身份的頭。
額外頭不能覆蓋認證、身份或傳輸頭。其他環境變數、`ov.conf`、`root_api_key` 和
`gateway_token` 不用於上下文鉤子和工具連線。客戶端檔案只讀，HTTP 重定向被拒絕。

Magpie Options 的 `memoryEnabled` 和 `modelsEnabled` 分別控制上下文與模型管理，
預設均為 true。全域性 `plugin.enabled: false` 停用鉤子、工具和自動模型同步/重啟。
移除模型 Agent 前應斷開連線，恢復原模型；顯式恢復 CLI 仍可使用。Root 憑證僅用於
模型管理。舊獨立模型外掛的遷移、許可權和恢復參見[模型管理](models/README_CN.md)。

Options 可覆蓋 `autoRecall`、`autoCapture`、`mcpEnabled`、
`captureWithoutSession`、`recallMaxTokens`、`recallContextTimeoutMs` 和
`nativeAgents`，優先順序為宿主 Options → `plugin.magpie` → 共享 `plugin`。
連線身份始終由檔案決定。升級保留顯式關閉項；工具和採集預設開啟。

## 召回與位置重放

只有 Magpie 分類為 `local` 或 `magpie-key` 的請求使用檔案身份。共享/遠端來源、
未知來源、標題/壓縮輔助請求、顯式子 agent 請求和旁路會話跳過鉤子。
`bypassSession`、`bypassSessionPatterns` 可以按會話 ID 或 cwd 旁路。

每個新使用者輪次由共享 flow 併發獲取 profile 和相關上下文，追加到當前使用者訊息的
`<openviking-context source="magpie-recall">` 塊。返回請求前，私有帳本持久化訊息
歷史字首的雜湊和完整注入塊。後續請求按原位置重放，相同文字在不同歷史中有不同
錨點。歷史未知、帳本缺失或損壞時跳過注入。工具續輪只重放；`autoRecall: false`
停止新搜尋並保留已記錄的重放。profile 受 `profileTokenBudget` 限制，召回受
`recallMaxTokens` 限制，與共享 flow 對其他宿主使用的預算相同。

支援 Chat Completions、Anthropic Messages、Gemini，保留 system、圖片/工具、
模型與流式欄位。Responses 要求 `store: false` 和完整 input，不支援
`previous_response_id`、`conversation`、`background`、`item_reference`。
Anthropic 快取標記不影響錨點。請求歷史限制為 2 MiB、2,000 條訊息。

Magpie 預設鉤子預算為 1,000 毫秒。介面卡扣除已用時間，預留 200 毫秒用於組裝、
狀態寫入和序列化，共享 flow 的單次請求下限為 100 毫秒。遠端服務可在 Options 儲存：

```json
{ "recallContextTimeoutMs": 2000, "gatewayTimeoutMs": 3000 }
```

包內只是 Options 示例，升級不會覆蓋已有配置。宿主允許 100–30,000 毫秒。
閘道器預算應大於召回預算，並確保客戶端 `timeout` 足夠。宿主整條請求鏈的期限可能
更早到達；召回失敗仍會放行模型請求。

## 採集、peer 和提交

首個請求把對話繫結到連線身份、Magpie agent/會話/cwd、協議和首條使用者訊息。
未知的已有歷史，包括憑證切換後的舊歷史，不會拷到新身份。完整輪次交由共享 flow
採集；不完整工具交換與失敗的完成回撥不算完整輪次。共享採集邏輯清洗系統指令、
注入上下文和私有推理。下一次完整歷史請求可補採漏掉的 `onResponse`，程序重啟後
同樣適用。

同一會話按 **prompt → start/離線重放 → 補採集** 序列執行。先等待召回結果並儲存
注入帳本，寫入在請求鉤子返回後繼續使用同一會話佇列，回覆採集也經過該佇列。
不再有獨立採集 worker，也不再每輪提交。

採集的工作區 peer 由共享庫從客戶端 `ctx.cwd` 推導；顯式 `actor_peer_id` 優先。
目錄為空或本機不可讀時沒有工作區 peer。Git 身份直接讀取本地倉庫檔案，不啟動
Git 子程序。預設 `recallPeerScope: "all"` 搜尋使用者共享和 peer 上下文，`"actor"`
限制為當前有效 peer。actor 範圍召回出錯時返回空、沒有有效 peer 時跳過，不會回退
到不限定範圍的搜尋。工具回撥拿不到客戶端 cwd，只使用配置 peer，因此工具寫入
與採集可能使用不同 peer。

flow 向服務端設定會話策略：預設待處理 100,000 token，或空閒 1,800 秒。
可用 `commitTokenThreshold` / `commitIdleSeconds` 調整。**空閒提交要求服務端開啟
`memory.session_auto_commit.enabled: true`，預設是關閉的。** 未開啟時短對話需等待
token 閾值。Magpie 沒有會話結束事件。提交只表示安排了抽取，不證明上下文已經生成。

沒有宿主會話 ID 時，flow 狀態和重放帳本按連線作用域加首條訊息錨點區分；重複請求
重放相同塊，不同開頭有獨立 profile 和召回狀態。採集仍預設關閉，
需顯式 `captureWithoutSession: true`。該選項沿用舊派生身份（agent、cwd、協議、
首條歸一化使用者訊息）。相同開頭的獨立對話可能合併，已投遞字首不同則跳過。
啟用採集後應新建會話。若程序崩潰後再無完整歷史請求，無法恢復從未收到的回覆。

## 原生外掛歸屬與 Library 工具

與 OpenViking 上下文 API 一樣，請求中出現完整、非空的原生外掛上下文塊時，Magpie 避讓自動
召回與採集。標籤名單由共享庫提供：`openviking-context`、`relevant-memories`、
`relevant-memory`、`memory-context`。自己的 `source="magpie-recall"` 塊、程式碼圍欄、
引用、行內例子、不完整標籤和 assistant/tool 輸出不算歸屬訊號。未引用且格式完全
相同的示例無法區分。已知裝了原生外掛的 agent 可設 `nativeAgents`，例如
`["pi", "codex", "claude"]`，名稱須匹配 Magpie ID。`openviking-models` 始終避讓。

歸屬對整個會話保持生效，後續標籤消失也不會恢復。接管會取消活動寫入，阻止後續批次
發出；寫入結束後只清理該作用域的待發佇列。已傳送到服務端的訊息無法撤銷。移除原生外掛後請新建會話。Magpie 無法讀取
`X-OpenViking-Plugin` 請求頭；原生外掛尚未注入任何內容時，兩邊可能採集前幾輪。

**只有 MCP 工具不觸發整段避讓。** 僅掛載 OpenViking MCP 的客戶端仍有自動召回與
採集。Magpie 外掛工具名單載入後固定，無法按請求或 agent 自動過濾。與原生外掛並用
時，請到 **Magpie Library** 關閉該 agent 上本外掛伺服器的開關，以免兩套工具重複。
按 agent 和按工具的開關歸宿主管理。

## 服務端 MCP 工具

工具預設開啟。載入時通過共享 MCP proxy 完成初始化、讀取服務端工具清單，並原樣
註冊描述和引數 schema；執行時轉發 `tools/call`，外掛不手寫工具定義。
發現過程受配置 timeout 和最多 15 秒總時限約束。失敗時鉤子和模型管理繼續可用；
服務端恢復後重載外掛才會重新填充固定名單。

`find`、`read`、`remember` 基礎名不變，引數遵循服務端。
`ls` 改為 `list`。其餘服務端工具（含寫入工具）自動出現。
Magpie 按安裝方式加字首。`session_history` 必須顯式傳 session。每次執行重新檢查
全域性開關和 `mcpEnabled`，認證/會話恢復交給共享 proxy。媒體內容塊通過 Magpie 的
JSON/文本工具結果介面返回。

僅靠內建 MCP 無法檢查規則。請使用已獲授權的 Python SDK 或可信 HTTP 客戶端，
以同一使用者身份訪問同一服務端的 `POST /api/v1/rules/search` 介面。

啟用 Library 伺服器會把配置檔案身份的訪問許可權授予 Magpie 允許的呼叫方，服務端
ACL 仍生效，工具引數不能更改連線身份。不希望開放時關閉 `mcpEnabled` 或 Library
開關。載入時關閉的工具名單，之後啟用需要過載。

## 狀態與 0.3 升級

狀態放在 `~/.openviking/magpie/`，可用 `plugin.magpie.dataDir` 修改。
`recall/` 帳本格式不變；`flow-state/` 儲存 flow 狀態；`state/<scope>/` 儲存召回
快取；`pending/<scope>/` 儲存離線寫入。作用域包含連線身份，憑證變化不會把舊佇列
發到新連線。佇列在同一對話下次請求時重放。歸屬和首訊息繫結仍在 `capture/`。
私有狀態可能包含召回上下文、對話和工具輸出，不含連線憑證；活躍對話應保留帳本。
帳本目錄/檔案許可權為 0700/0600，原子更新，每個帳本上限 1 MiB。

舊 `capture/state/<scope>.json` 的已投遞雜湊通過 `legacyCursor` 接管，已確認訊息
不會重發。新游標持久化後刪除該作用域舊 pending 快照。升級後再無請求的會話會丟失
最後一輪舊排隊資料；活躍會話請繼續一次完整歷史請求。舊的確認不明寫入可能重複。
新投遞保證為**至少一次**：確認丟失時可重複一條訊息，服務端 `turn_id` 是來源資訊，
不會對追加訊息去重。這替代舊 worker 的回執核對和逐輪提交。

## 開發與市場

```sh
node examples/memory-plugin-shared/sync.mjs
npm run check --prefix examples/magpie-memory-plugin
npm test --prefix examples/magpie-memory-plugin
npm pack ./examples/magpie-memory-plugin
```

單元/整合測試使用臨時配置和本地 HTTP fixture。可選 `test:host` 指令碼執行真實 Magpie
Bun 外掛宿主；`test:cli` 通過 Magpie 執行 Claude Code，環境變數見對應指令碼。
設定 `NATIVE_PLUGIN_DIR` 指向 `examples/agent-hook-plugin` 可額外驗收實際原生鉤子
生命週期；未設定時使用歸屬標記場景。記錄型 OpenViking fixture 不是真實 OpenViking
部署，驗收報告應分別說明宿主與服務端的真實性。

[marketplace.json](marketplace.json) 提供建議的 middleware 分類條目；包同時宣告
Agent、hooks 和圖示。npm 釋出不會自動加入 [Magpie 社群列表](https://github.com/magpie-community/plugins/blob/main/registry.json)。
