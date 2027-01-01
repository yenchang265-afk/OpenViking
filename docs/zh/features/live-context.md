---
description: 註冊 Streamable HTTP MCP Server、將遠端工具掛載為 viking:// 下的即時上下文節點，並通過 CLI、Context as Code 與 Studio 持續編排與同步。
---

# 即時上下文

**即時上下文（Live Context）** 將遠端 MCP Tool 與固定引數繫結為 `viking://resources/...` 下可檢索的 Markdown 節點。Agent 像查詢普通資料一樣檢索並完整讀取該節點時，OpenViking 會自動解析憑據、呼叫上游 MCP Tool，並返回節點定義及 `## Live Result` 下的即時結果。

- **高頻、引數穩定的查詢**（專案進度、待處理佇列、服務指標）適合預先掛載為即時節點，Agent 無需關心上游地址、憑據和引數格式。
- **低頻、引數隨問題變化的查詢**或寫操作工具，適合通過 `find_mcp_tools` 和 `invoke_mcp_tool` 動態發現並呼叫。

完整 REST 介面、SDK 方法與公共 MCP 憑據提取機制見[即時上下文與 MCP API](../reference/api/live-context-and-mcp.md)；將外部 MCP 客戶端接入 OpenViking 見 [MCP 客戶端](../agents/mcp.md)。

## 核心模型與安全邊界

```text
遠端 Streamable HTTP MCP Server
        |  ov mcps validate / add / sync
        v
Tool Catalog：viking://~/tools/<server>/<tool>.json
          或  viking://agent/tools/<server>/<tool>.json
        |  ov mcps mount + 預設引數
        v
即時節點：viking://resources/<project>/<node>.md
        |  完整讀取（offset=0, limit=-1）
        v
OpenViking 解析憑據 -> 呼叫上游 Tool -> 在 ## Live Result 下追加原生結果
```

前提與安全邊界：
- **僅支援 Streamable HTTP**：僅接入 Streamable HTTP MCP Server；明文 HTTP 不加密傳輸，需自行評估憑據與工具資料暴露風險。
- **命名約束**：Server 名稱僅允許字母、數字、`_`、`-`（最長 64 字元）；Tool 名稱須為合法 OpenViking 檔名。
- **受管目錄**：`viking://~/tools`（使用者私有）與 `viking://agent/tools`（帳號共享）為受管目錄，禁止使用普通 `mkdir`、`rm`、`cp`、`mv` 修改。
- **憑據隔離**：Header 與 URL 查詢引數中的憑據會自動提取至呼叫者 Privacy 空間；公共 MCP 的每位呼叫者需配置各自憑據。始終通過環境變數傳入金鑰，切勿提交到倉庫。
- **不自動重試**：即時讀取與 `invoke` 可能產生外部副作用，結果未知時不會自動重試（描述檔案中的 `retry` 塊為預留後設資料）。
- **Schema 校驗與受管狀態**：掛載引數按 `inputSchema` 校驗；掛載關係同時按帳號記錄在工作區 SQLite 資料庫 `_system/live_context/live_context_nodes.db` 中，請勿手工編輯已掛載節點的 Markdown 檔案。

## 本地樣例快速上手

下面掛載一個本地 `project_status` 工具，把後端待處理反饋數從 `3` 改為 `1`，驗證無需重新掛載即可讀到最新資料。

### 前置條件

- 支援即時上下文的 OpenViking 服務與 CLI（執行 `ov mcps --help`、`ov health`、`ov mcps list` 確認）。`api_key` 模式下需使用具備 `viking://resources/` 寫許可權的 User 或 Admin Key（Root Key 不用於資料操作）。
- Python 3.10+ 與 [uv](https://docs.astral.sh/uv/getting-started/installation/)。若 OpenViking 執行在容器或遠端，請使用服務端可達的 Streamable HTTP 地址替代 `127.0.0.1`。

### 1. 啟動樣例服務、驗證並掛載

下載[即時上下文樣例包](/quickstart/live-context-demo-v1.zip)並啟動本地 MCP 服務（預設監聽 `http://127.0.0.1:8765/mcp`，端口占用時可傳 `--port 18765`）：

```bash
unzip live-context-demo-v1.zip
cd live-context-demo
uv run live-context-demo.py
```

在同目錄另開終端，驗證連通性、註冊 Server 並掛載節點：

```bash
ov mcps validate '{"mcpServers":{"onboarding-live-v1":{"url":"http://127.0.0.1:8765/mcp"}}}'
ov mcps add '{"mcpServers":{"onboarding-live-v1":{"url":"http://127.0.0.1:8765/mcp"}}}' --wait
ov mcps show onboarding-live-v1

ov mcps mount \
  viking://~/tools/onboarding-live-v1/project_status.json \
  viking://resources/onboarding-live-context-v1/status.md \
  --title "Lighthouse 待處理反饋" \
  --description "查詢燈塔（Lighthouse）演示專案當前的待處理反饋數量。" \
  --args '{"project":"Lighthouse"}' \
  --wait

ov mcps mounts --mcp onboarding-live-v1
```

### 2. 檢索、讀取、修改資料來源並再次讀取

```bash
# 按業務問題檢索，無需知道上游工具名
ov find "Lighthouse 專案現在有多少條待處理反饋？" \
  --uri viking://resources/onboarding-live-context-v1

# 完整讀取會呼叫上游工具 -> 返回 pending_feedback: 3
ov read viking://resources/onboarding-live-context-v1/status.md

# 修改本地資料來源，再讀同一 URI -> 返回 pending_feedback: 1
printf '%s\n' '{"pending_feedback":1}' > status.json
ov read viking://resources/onboarding-live-context-v1/status.md
```

“即時”意味著每次完整讀取按需查詢上游，上游不會主動推送變更，Agent 已生成的歷史回答也不會自動重新整理。

體驗結束後，一次刪除樣例 MCP 和關聯即時上下文節點：

```bash
ov mcps remove onboarding-live-v1 --unmount
```

## 管理 Server、同步與掛載（`ov mcps`）

### 個人空間與帳號共享空間

`ov mcps add` 預設註冊到個人 `viking://~/tools`，傳 `-p viking://agent/tools` 可共享給帳號內所有使用者。推薦結合 `jq` 與環境變數構造 JSON，避免金鑰落盤：

```bash
MCP_TOKEN='replace-me'
ov mcps add -p viking://agent/tools --wait "$(jq -cn \
  --arg token "$MCP_TOKEN" \
  '{mcpServers:{weather:{url:"https://mcp.example.com/mcp",headers:{Authorization:("Bearer " + $token)}}}}')"
```

空間解析規則：
- 未傳 `-p` 時，`ov mcps list` 與 `ov mcps find` 合併個人與共享空間。
- 未傳 `-p` 時，`show`、`status`、`sync`、`remove` 優先查找個人 Server，僅在個人空間不存在同名 Server 時回退到共享空間（個人 Server 許可權或連線錯誤不會回退）。顯式指定 `-p` 會停用回退。
- `ov mcps mounts` 始終查詢兩個空間，指定 `--mcp <name>` 時也一樣；`-p/--uri` 按即時上下文節點 URI 或目錄過濾，不用於選擇 tools 根目錄。MCP 登出後仍可查詢其殘留掛載。

### 同步上游工具變更

上游 Tool 定義更新後執行同步（加 `--wait` 等待索引重新整理）：

```bash
ov mcps sync -p viking://agent/tools weather --wait
ov mcps mounts --status REVIEW,INVALID,REMOVED,UNKNOWN
```

`revision` 覆蓋完整工具定義，`input_revision` 根據工具名與 `inputSchema` 計算（僅改描述或輸出 schema 不會觸發掛載告警）。`sync` 不會自動刪除受影響節點，需人工或 CaC 顯式處理：

| 掛載狀態 | 含義 | 處理建議 |
| --- | --- | --- |
| `VALID` | `input_revision` 與本地 Catalog 一致 | 無需處理 |
| `REVIEW` | `input_revision` 已變更，但預設引數仍滿足新 schema | 複核語義變化後重新掛載確認 |
| `INVALID` | 預設引數不再滿足新 schema | 修正引數並重新掛載 |
| `REMOVED` | 上游已刪除該工具 | 改綁替代工具或 `ov mcps unmount` |
| `UNKNOWN` | 無法檢查本地工具定義 | 檢查 Server 註冊並重新同步 |

### 刪除 Server

`ov mcps remove <name> [-p <tools-root>]` 在存在關聯掛載時返回 `CONFLICT`，拒絕刪除。加 `--unmount` 後，先刪除全部關聯即時上下文節點和掛載記錄，再刪除 MCP；其他空間的同名 MCP 不受影響。

```bash
ov mcps remove -p viking://agent/tools weather --unmount
```

## 讀取語義與 Agent 動態發現

即時呼叫**僅在完整讀取時觸發**（REST/CLI 的 `offset=0, limit=-1` 或 MCP 預設 `read`）：

- **無副作用瀏覽**：`find`、`search`、`list`、`tree`、分頁讀取以及原始讀取（`read?raw=true` / `read(raw=true)`）只返回描述檔案，**不會**呼叫上游工具。
- **只讀保護**：未宣告 `annotations` 的工具預設按只讀處理；宣告 `readOnlyHint: false` 或 `destructiveHint: true` 的工具不能通過 `read` 執行（錯誤中返回掛載 URI 和引數供顯式呼叫）。
- **動態發現與呼叫**：CLI 提供 `ov mcps find "<查詢>"` 與 `ov mcps invoke <tool-uri> --args '{...}'`；OpenViking MCP 端點向 Agent 暴露 `find_mcp_tools(query, limit=10)` 和 `invoke_mcp_tool(tool_uri, arguments={}, timeout_seconds=None)`（預設超時 60 秒），不暴露註冊、同步或掛載等控制面操作。

## 宣告式編排：Context as Code 與 Studio

### Python SDK 與 `ContextArranger`

Python、Go 與 TypeScript SDK 均支援註冊、發現、呼叫、單條/批次掛載（`batch_mount_mcp_tools` / `batch_unmount_mcp_tools`）和同步。Python 額外提供 **Context as Code（CaC）** 編排器 `ContextArranger`：

```python
import os
from openviking_sdk import ContextArranger, SyncHTTPClient

client = SyncHTTPClient(
    url=os.environ.get("OPENVIKING_URL", "http://127.0.0.1:1933"),
    api_key=os.environ.get("OPENVIKING_API_KEY"),
)
client.initialize()

arranger = ContextArranger(
    client,
    name="weather-live-context",
    root_uri="viking://resources/arrange",
)
arranger.live_context(
    "beijing-weather.md",
    tool_uri="viking://agent/tools/weather/current.json",
    title="北京天氣",
    arguments={"city": "Beijing"},
    tags=["domain=weather"],
)
arranger.file(
    "weather-guide.md",
    content="# 天氣查詢指南\n\n使用 beijing-weather.md 查詢北京當前天氣。\n",
    tags=["domain=weather"],
)
raise SystemExit(arranger.main())
```

執行自帶 CLI 工作流：

```bash
python arrange.py plan --output json
python arrange.py apply --dry-run
python arrange.py apply --wait
python arrange.py apply --prune --wait
```

`ContextArranger` 規則：
- `file(path, content, tags=...)` 宣告靜態文本檔案，支援 Markdown；`live_context(...)` 宣告 MCP 即時節點，同一個 arrangement 可以混合管理兩者。
- 靜態檔案按宣告內容完整寫入，內容或標籤變化時更新；實際檔案內容被手工修改時也會在 `plan` 中顯示為 `UPDATE`。
- `plan` 計算 `CREATE`、`UPDATE`、`DELETE`、`UNCHANGED`（加 `--show-unchanged` 展示）和 `CONFLICT`（目標存在但不歸當前編排例項（arrangement）管理）。
- `apply` 預設只建立與更新，將待刪節點標為 `PENDING DELETE`；顯式傳 `--prune` 才會刪除歸屬當前編排例項（由 `ov-cac-owner`、`ov-cac-kind` 與指紋標籤標識）的多餘節點。
- `root_uri` 支援帳號共享的 `viking://resources` 或規範化的使用者私有 `viking://user/<user_id>/resources`。請勿讓兩個宣告不同的編排例項在重疊目錄下使用相同名稱。

一個 `ContextArranger` 只管理自己 `root_uri` 下、帶有其 owner 標籤的靜態檔案和即時節點。靜態檔案與即時節點不能在同一 URI 上直接互換型別，必須先刪除原資源再重新宣告。

### Studio Arranger

OpenViking Studio 的 **Arranger** 頁面複用同一套 API 與掛載庫：
- 瀏覽並語義檢索已同步工具，按 `inputSchema` 填引數、維護節點，並在上下文圖中檢視 Tool 與節點對映。
- 變更前預檢目標路徑，按連線和身份快取最近 20 個路徑；重新命名、移動或複製目錄時自動同步其下即時節點掛載。
- 基於本地 Tool Catalog 按狀態著色（綠色表示正常、黃色表示待複核、紅色表示失效或已移除、灰色表示未知），每 15 秒自動重新整理目錄與掛載狀態（即時工具結果需手動重新整理）。

## 常見問題

| 現象 | 常見原因 | 處理方法 |
| --- | --- | --- |
| `validate` 或 `add` 失敗 | 非 Streamable HTTP、服務端無法訪問目標 URL（如容器內訪問 `127.0.0.1`）或 Header 錯誤 | 從 OpenViking 服務端確認網路連通性後重試 `ov mcps validate` |
| `ov find` 查不到掛載節點 | 後臺索引尚未完成或 `--uri` 範圍不匹配 | 用 `ov mcps mounts` 核對掛載，等待索引（`--wait`）並核對查詢範圍 |
| `ov read` 只返回描述檔案 | 使用了分頁引數或 `raw=true` | 改用不帶分頁的完整 `ov read <uri>` |
| `ov read` 報工具非只讀 | 工具聲明瞭 `readOnlyHint: false` 或 `destructiveHint: true` | 改用 `ov mcps invoke` 或 MCP `invoke_mcp_tool` 顯式呼叫 |
| CaC 報 `CONFLICT` 或未刪除節點 | 目標非當前編排例項（arrangement）託管，或未傳 `--prune` | 更換 URI / 顯式遷移；核對 `PENDING DELETE` 後執行 `apply --prune` |

## 相關文件

- [即時上下文與 MCP API](../reference/api/live-context-and-mcp.md) — 完整 REST 介面、SDK 方法與憑據機制
- [MCP 客戶端](../agents/mcp.md) — 將外部 Agent 連線到 OpenViking MCP 端點
- [Agent 接入](../agents/onboarding.md) — 讓 Agent 自動檢索並讀取即時節點
- [CLI 入門](../getting-started/cli.md)與 [Web Studio](../getting-started/studio.md) — 安裝 `ov` CLI 與使用 Studio
