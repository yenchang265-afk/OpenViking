---
description: ov CLI 客戶端的全部命令、子命令與選項速查參考。
---

# `ov` CLI 命令參考

`ov` 是 OpenViking 的 Rust 命令列客戶端（通過 Python 包安裝時同時提供 `openviking` 別名，也可通過 `npm install -g @openviking/cli` 獨立安裝）。HTTP 介面與各語言 SDK 請見[API 概覽](../api/overview.md)，`ovcli.conf` 多環境配置與環境變數請見[CLI 配置與多環境管理](./cli-config.md)。

## 呼叫語法與全域選項

```bash
ov [全域選項] <命令> [引數] [命令選項]
```

首次執行前需確定顯示語言（執行 `ov language en` / `ov language zh-CN`，或在非互動環境中設定 `OPENVIKING_LANG`）。`ov` 不提供 `--config` 引數，如需指定其他配置檔案請設定環境變數 `OPENVIKING_CLI_CONFIG_FILE`。

| 選項 | 可選值 | 預設值 | 說明 |
|---|---|---|---|
| `-o`, `--output` | `table`、`json` | `ovcli.conf` `output`（`table`） | 人類可讀表格或機器可讀 JSON 輸出 |
| `-c`, `--compact` | `true`、`false`（`--compact=false`） | `true` | 緊湊表格/JSON 渲染 |
| `--account` | `<account>` | `ovcli.conf` `account` | 本次命令覆蓋 `X-OpenViking-Account` 請求頭 |
| `--user` | `<user>` | `ovcli.conf` `user` | 本次命令覆蓋 `X-OpenViking-User` 請求頭 |
| `--actor-peer-id` | `<id>` | `ovcli.conf` `actor_peer_id` | 指定 `X-OpenViking-Actor-Peer` 作用域請求頭 |
| `--sudo` | 開關 | `false` | 使用 `ovcli.conf` 中的 `root_api_key`；**僅支援** `admin`、`system`、`reindex`、`task status`、`task list` |
| `--profile` | 開關 | `false` | 請求服務端返回 cProfile 效能資料（`profile=1`，需服務端開啟 `server.profile_enabled`） |
| `-V`, `--version` | 開關 | — | 列印 CLI 版本 |
| `-h`, `--help` | 開關 | — | 檢視幫助（請用 `ov <命令> --help`，不要用 `ov help`） |

舊版前置上傳選項（`--progress`、`--no-progress`、`-v`/`--verbose`）僅相容 `add-resource`、`add-skill` 與 `skills add`，建議寫在子命令之後。

**退出碼**：`0` 成功、`1` 執行時或介面錯誤、`2` 用法/語言檢查/配置錯誤、`130` 收到中斷訊號（`SIGINT`）。

## 本地與互動命令

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov config` | `ov config [show \| validate \| list \| switch [name] \| add ov-service\|custom \| edit <name> \| delete <name>]` | 管理 `ovcli.conf` 多套連線（不帶子命令進入交互向導）。完整引數見[CLI 配置與多環境管理](./cli-config.md) |
| `ov language`（`lang`） | `ov language [en\|zh-CN]` | 將 CLI 顯示語言寫入 `~/.openviking/ovcli.settings.conf`（終端下省略引數彈出互動選擇器） |
| `ov version` | `ov version` | 顯示 CLI 版本（不要求存在 `ovcli.conf`） |
| `ov tui` | `ov tui [uri]`（預設 `/`） | 啟動終端互動式檔案瀏覽器 |
| `ov chat` | `ov chat [-m <text>] [-s <session-id>] [--sender <id>] [--stream <bool>] [--no-format] [--no-history]` | 與服務端 VikingBot 對話（可選讀取 `VIKINGBOT_ENDPOINT`、`OPENVIKING_URL`、`VIKINGBOT_API_KEY`） |

## 資源與檔案系統

### `ov add-resource`

匯入本地檔案/目錄、遠端 URL、Connector 資料來源或 OpenViking Assets 清單。

```bash
ov add-resource <path-or-url> [選項]
ov add-resource -m <manifest.yaml> [--args <k:v|json>] [--wait]
```

| 選項 | 取值 / 預設值 | 說明 |
|---|---|---|
| `-m`, `--manifest` | `<file>` | 應用 `openviking-assets/1` 清單（`--args` 接受本地執行引數 `catalog`、`dry_run`、`skip_failed`；與目標路徑/過濾/ACL 選項互斥） |
| `--add-type` | `<type>`（如 `tos`、`git`） | 原樣交由服務端 Connector 處理（須搭配 `--to`；與 `--manifest`、`--parent`、`--parent-auto-create` 互斥） |
| `--to` | `<uri>` | 精確目標 URI（不可已存在） |
| `--parent` | `<uri>` | 已存在的目標父目錄 URI |
| `-p`, `--parent-auto-create` | `<uri>` | 目標父目錄 URI，不存在時自動建立 |
| `--wait` | 開關 | 等待非同步匯入與語義處理完成 |
| `--processing-mode` | `semantic_and_vectors`（預設）、`vectors_only` | 匯入後處理模式 |
| `--include` / `--exclude` / `--ignore-dirs` | 逗號分隔模式或目錄名 | 本地目錄上傳過濾（與 `ovcli.conf` `upload.*` 及 `.gitignore` 累加合併） |
| `--strict` | 開關 | 目錄掃描遇到不支援檔案時直接失敗 |
| `--no-directly-upload-media` | 開關 | 停用媒體檔案直傳 |
| `--watch-interval` | `<minutes>` | 註冊自動重新整理 Watch 間隔分鐘數（`0` 不監控） |
| `--args` | `k:v` 或 JSON 物件 | 解析器引數（如 `feishu_access_token:u-xxx`）或清單執行引數 |
| `--tags` / `--tag-mode` | `k=v,...` / `replace`（預設）、`append`、`clear` | 匯入後寫入的顯式檢索標籤 |
| `--as-item` / `--item-attrs` | 開關 / 扁平 JSON 字串對映 | 將匯入根目錄宣告為 Item 並附帶不可變屬性（僅商業版 VikingDB） |
| `--acl` | JSON 物件 | 初始 ACL，如 `'{"acl_mode":"restricted","entries":[]}'` |
| `--reason` / `--instruction` | `<text>` | 匯入原因與附加處理指令 |
| `--progress` / `--no-progress` / `-v`, `--verbose` | 開關 | 覆蓋本地上傳進度條與診斷輸出 |

### 目錄、檔案與內容命令

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov ls`（`list`） | `ov ls [uri]`（預設 `viking://`） `[-s/--simple] [-r/--recursive] [-a/--all] [-n/--node-limit 256] [--offset 0] [--limit <n>] [--sort-by name\|mtime] [--sort-order asc\|desc] [--include-abstract[=bool]] [--include-overview[=bool]] [-l/--abs-limit 256] [--overview-limit 4000] [-f/--fields <FIELDS>] [--tags k=v,...]` | 列出目錄條目（`FIELDS`：`name,uri,path,type,size,mode,mtime,locked,id,count,tags,abstract,overview`） |
| `ov tree` | `ov tree <uri> [-L/--level-limit 3] [--directories-only] [-s/--simple] [-a/--all] [-n/--node-limit 256] [--offset 0] [--limit <n>] [--include-abstract[=bool]] [--include-overview[=bool]] [-l/--abs-limit 128] [--overview-limit 4000] [-f/--fields <FIELDS>] [--tags k=v,...]` | 檢視目錄樹結構 |
| `ov stat` | `ov stat <uri>` | 檢視資源元資訊 |
| `ov read` | `ov read <uri> [--offset 0] [--limit -1]` | 讀取 L2 檔案正文（`--offset` 為 0 起始行偏移；`--limit -1` 讀至末尾） |
| `ov abstract` | `ov abstract <directory-uri>` | 讀取 L0 摘要 |
| `ov overview` | `ov overview <directory-uri>` | 讀取 L1 目錄概覽 |
| `ov get` | `ov get <uri> <local-path>` | 下載檔案（支援圖片/二進位制）至尚不存在的本地路徑 |
| `ov write` | `ov write <uri> (--content <text> \| --from-file <path>) [--append \| --mode replace\|append\|create] [--wait] [--use-snapshot] [--processing-mode semantic_and_vectors\|vectors_only] [--defer-processing] [--tags k=v,...] [--tag-mode replace\|append\|clear] [--acl <json>]` | 寫入或追加文本內容到檔案 URI |
| `ov mkdir` | `ov mkdir <uri> [--description <text>] [--as-item] [--item-attrs <json>] [--acl <json>]` | 建立目錄 |
| `ov rm`（`del`、`delete`） | `ov rm <uri> [-r/--recursive] [--wait]` | 刪除檔案或目錄 |
| `ov cp` | `ov cp <source> <target> [-r/--recursive]` | 複製檔案或目錄 |
| `ov mv`（`rename`） | `ov mv <from-uri> <to-uri>` | 移動或重新命名資源 |
| `ov attrs` | `ov attrs get <uri> [key]`<br>`ov attrs set-tags <uri> --tags <k=v,...> [--mode replace\|append\|clear] [--recursive]`<br>`ov attrs batch-set-tags <uri>... --tags <k=v,...> [--mode ...] [--recursive]` | 讀取擴充套件屬性或更新顯式檢索標籤（`append` 支援 `k=v`、`k+=n`、`k-=n`；隱藏快捷命令 `ov set-tags` 同 `attrs set-tags`） |
| `ov reindex` | `ov reindex <uri> [--mode vectors_only\|semantic_and_vectors] [--wait <bool>] [--force] [--tags k=v,...] [--tag-mode replace\|append\|clear] [--recursive <bool>]` | 重建向量或語義+向量產物（`--mode` 預設 `vectors_only`，`--wait` 與 `--recursive` 預設 `true`；支援 `--sudo`） |

## 檢索與搜尋

### `ov find` 與 `ov search`

```bash
ov find [query] [選項]
ov search [query] [--search-type semantic|keywords|hybrid] [--mode list|context] [--session-id <id>] [選項]
```

| 選項 | 適用命令 | 取值 / 預設值 | 說明 |
|---|---|---|---|
| `--image` | `find`、`search` | `<path\|uri>` | 多模態圖片查詢（本地路徑、data URI、HTTP URL 或 `viking://` URI） |
| `-u`, `--uri` | `find`、`search` | `<uri>`（預設 `""`） | 限定檢索目標目錄（`search` 僅在 `list` 模式生效） |
| `-n`, `--node-limit`（`--limit`） | `find`、`search` | 整數（預設 `10`） | 結果上限（`find` 為最終條數，`search` 為單輪條數） |
| `-t`, `--threshold` | `find`、`search` | 浮點數 | 最低相關度分數閾值 |
| `--after` / `--before` | `find`、`search` | `48h`、`7d`、`2026-03-10`、ISO-8601 | 時間範圍過濾 |
| `-L`, `--level` | `find`、`search` | `0,1,2` | 按層級過濾（`0`=摘要、`1`=概覽、`2`=原文；`search --mode context` 忽略） |
| `--context-type` | `find`、`search` | `memory,resource,skill` | 按上下文型別過濾 |
| `--tags` | `find`、`search` | `k=v,...` | 要求同時命中全部顯式標籤 |
| `--read-content` | `find`、`search` | 開關 | 為命中 URI 一併返回完整可見正文（僅 `list` 模式） |
| `--events-time-decay-protection` | `find`、`search` | `0` 或 `<n>m\|h\|d` | 事件時間衰減保護視窗 |
| `--filter` | `find`、`search` | JSON 物件 | 後設資料過濾 JSON（Item 屬性使用 `field=item_attrs`） |
| `--search-as-item` / `--aggregation` | `find`、`search` | 開關 / `max`、`sum` | 按 Item 根聚合分塊（僅商業版 VikingDB；與 `--read-content` 及衰減保護互斥） |
| `--search-type` | `search` | `semantic`、`keywords`、`hybrid` | 預設在可用時為 `hybrid`，否則（或設定 `--threshold` 時）為 `semantic`。語義向量檢索、BM25 關鍵詞檢索，或兩者按排名融合 |
| `--mode` | `search` | `list`（預設）、`context` | 返回排序列表或拼裝好的上下文負載 |
| `--session-id` | `search` | `<id>` | 傳入會話 ID 啟用意圖分析與查詢擴充套件 |
| `--args` | `find`、`search` | JSON 字串 | 進階後端引數（如 BM25 `bm25_k1`/`bm25_b` 或 Item 聚合） |

### `ov grep` 與 `ov glob`

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov grep` | `ov grep <pattern> [-u/--uri <uri>]... [-x/--exclude-uri <uri>] [-i/--ignore-case] [-l/--files-with-matches] [-a/--after-context 0] [-b/--before-context 0] [-n/--node-limit 256] [-L/--level-limit 10] [--tags k=v,...] [-f/--fields tags] [--strict]` | 正文模式搜尋（`-u` 可重複，預設 `viking://`；`-l` 僅輸出匹配檔案 URI） |
| `ov glob` | `ov glob <pattern> [-u/--uri <uri>]... [-n/--node-limit 256] [-s/--simple] [--tags k=v,...] [-f/--fields <FIELDS>]` | 路徑通配匹配（`FIELDS`：`name,uri,path,type,size,mode,mtime,locked,id,tags`） |

## 會話與記憶

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov session new` | `ov session new [--session-id <id>] [--event-tags k=v,...] [--auto-commit-policy-json <json> \| --no-auto-commit]` | 建立新會話 |
| `ov session list` | `ov session list` | 列出會話 |
| `ov session get` | `ov session get <session-id>` | 檢視會話詳情與生效策略 |
| `ov session get-session-context` | `ov session get-session-context <session-id> [--token-budget 128000]` | 獲取合併後的活躍訊息與歸檔概覽 |
| `ov session get-session-archive` | `ov session get-session-archive <session-id> <archive-id>` | 檢視指定已完成歸檔 |
| `ov session add-message` | `ov session add-message <session-id> --role <role> --content <text> [--peer-id <id>]` | 追加單條訊息 |
| `ov session add-messages` | `ov session add-messages <session-id> <messages-json>` | 批次追加 `{"role","content"}` JSON 陣列 |
| `ov session config set` | `ov session config set <session-id> [--event-tags k=v,... \| --no-event-tags] [--auto-commit-policy-json <json> \| --no-auto-commit]` | 更新可變會話配置 |
| `ov session commit` | `ov session commit <session-id> [--event-tags k=v,... \| --no-event-tags]` | 歸檔訊息並觸發長期記憶提取 |
| `ov session delete` | `ov session delete <session-id>` | 刪除會話 |
| `ov add-memory` | `ov add-memory <content>` | 一次性建立會話、寫入訊息並提交（支援純文本、單條 JSON 訊息物件或訊息陣列） |

## 技能、MCP 與編譯

### `ov skills`（及 `ov add-skill`）

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov skills add`（`ov add-skill`） | `ov skills add <source> [-s/--skill <NAME,...>\|'*'] [-l/--list] [-w/--wait] [-y/--yes] [-p/--parent-auto-create <uri>] [--progress\|--no-progress\|-v]` | 從本地檔案/目錄、Git 倉庫、GitHub 目錄連結或原始內容安裝技能（預設寫入使用者私有技能空間） |
| `ov skills list`（`ls`） | `ov skills list [-n/--node-limit 1000] [-p/--uri <uri>]` | 列出已安裝技能（預設合併使用者與 Agent 空間） |
| `ov skills find` | `ov skills find <query> [-n/--node-limit 10] [-t/--threshold <score>] [-L/--level 0,1,2] [-p/--uri <uri>]` | 語義檢索已安裝技能 |
| `ov skills show` | `ov skills show <name> [-L/--level 0\|1\|2] [-f/--files] [--source] [--format table\|json] [-p/--uri <uri>]` | 檢視技能元資訊、檔案列表或 `SKILL.md` 正文 |
| `ov skills update` | `ov skills update [skill]... [-w/--wait] [-y/--yes] [-p/--parent-auto-create <uri>]` | 按記錄的來源重新同步技能 |
| `ov skills remove`（`rm`、`delete`） | `ov skills remove [skill]... [--all] [-y/--yes] [-p/--parent-auto-create <uri>]` | 刪除指定或全部已安裝技能 |
| `ov skills validate` | `ov skills validate <path> [--strict]` | 離線校驗本地 `SKILL.md` 或技能目錄（不要求存在 `ovcli.conf`） |

### `ov mcps`

管理 Streamable HTTP MCP 服務端、工具目錄與即時上下文掛載（詳見[即時上下文](../../features/live-context.md)）。

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov mcps add` | `ov mcps add <json> [-w/--wait] [-p/--uri <uri>]` | 使用 `{"mcpServers": {...}}` JSON 註冊 MCP 服務端 |
| `ov mcps validate` | `ov mcps validate <json>` | 校驗連通性與工具發現而不入庫 |
| `ov mcps list` / `show` / `status` | `ov mcps list [-p <uri>]`<br>`ov mcps show\|status <name> [-p <uri>]` | 列出、檢視或探活已註冊的 MCP 服務端 |
| `ov mcps remove` | `ov mcps remove <name> [-p/--uri <uri>] [--unmount]` | 存在關聯掛載時返回 `CONFLICT`，拒絕刪除；`--unmount` 先刪除關聯節點和掛載記錄，再移除服務端 |
| `ov mcps sync` | `ov mcps sync <name> [-w/--wait] [-p/--uri <uri>]` | 重新整理已註冊 MCP 服務端的工具目錄 |
| `ov mcps find` | `ov mcps find <query> [-n/--limit 10] [-p/--uri <uri>]` | 檢索已註冊 MCP 工具（`limit` 範圍 `1`–`100`） |
| `ov mcps invoke` | `ov mcps invoke <tool-uri> [--args <json>] [--timeout-seconds <sec>]` | 呼叫已註冊 MCP 工具 |
| `ov mcps mount` | `ov mcps mount <mcp-tool-uri> <live-context-node-uri> --title <title> [--description <text>] [--timeout-seconds 60] [--args <json>] [-w/--wait]` | 將 MCP 工具掛載為即時上下文 Markdown 節點 |
| `ov mcps unmount` | `ov mcps unmount <live-context-node-uri> [-w/--wait]` | 解除安裝即時上下文節點 |
| `ov mcps mounts` | `ov mcps mounts [--mcp <name>] [--tool <tool>] [--status VALID,REVIEW,INVALID,REMOVED,UNKNOWN] [-p/--uri <uri>] [--offset <N>] [--limit <N>]` | 查詢私有和共享空間的即時上下文掛載；`--uri` 按節點 URI 或目錄過濾；預設從第 0 條開始，返回最多 100 條，單頁上限 1000 條 |

### `ov compile`

執行或儲存 VikingBot 技能編譯任務（詳見[上下文編譯](../../features/context-compilation.md)）。

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov compile`（一次性執行） | `ov compile --from <uri,...> --to <uri> --skill <uri\|memory> [--instruction <text>] [--args <json>]` | 提交一次性編譯任務（使用 `--skill memory` 時省略 `--from` 對 `--to` 原地整理） |
| `ov compile --compile-name` | `ov compile --compile-name <name> [--idempotency-key <key>] [--args <json>]` | 執行已儲存的配置。傳入 `--args '{"is_full_mode":true}'` 可強制本次全量編譯。超時重試請複用同一 `--idempotency-key`。按名稱執行時不可同時傳入 `--from`、`--to`、`--skill`、`--instruction`。 |
| `ov compile create` | `ov compile create --compile-name <name> --from <uri,...> --to <uri> --skill <uri> [--instruction <text>] [--args <json>]` | 儲存命名編譯配置但不立即執行 |
| `ov compile list` / `get` / `update` | `ov compile list [--compile-name <name>] [--scope account] [--limit 20] [--cursor <c>]`；`ov compile get <name>`；`ov compile update <name> [--auto-update true\|false] [--update-schedule <json>] [--args <json>] [--unset-arg <key>]` | 列出、檢視與增量更新已儲存配置（自動攜帶 `revision` 檢測併發修改，`--unset-arg` 移除頂層引數鍵） |
| `ov compile runs` | `ov compile runs list <name> [--limit 5] [--cursor <c>]`；`ov compile runs get <name> <task_id>`；`ov compile runs outputs <name> <task_id> [--limit 20] [--cursor <c>]` | 檢視執行歷史、任務狀態與生成產物列表 |
| `ov compile memory` | `ov compile memory [--to viking://~/memories] [--instruction <text>] [--args <json>]` | 原地整理已有記憶 |
| `ov compile rules` | `ov compile rules [--instruction <text>] [--from <uri,...>]` | 編譯規則到當前使用者的規則目錄。`--instruction` 和 `--from` 至少提供一項。 |

## 快照與 OVPack 遷移

### `ov snapshot`

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov snapshot commit` | `ov snapshot commit -m <msg> [--paths <uri,...>] [--branch main] [--author-name <name>] [--author-email <email>]` | 建立快照提交（USER/ADMIN 必須傳 `--paths`；僅本地 ROOT 可省略以提交整帳號目錄樹） |
| `ov snapshot restore` | `ov snapshot restore <source-commit> [project-dir] [--file <uri> [--current-commit-id <oid>]] [--branch main] [--dry-run] [-m <msg>] [--author-name <name>] [--author-email <email>]` | 恢復單檔案（`--file` 需 40 位完整提交 ID）、目錄或整棵樹 |
| `ov snapshot show` | `ov snapshot show <ref> [--path <uri>] [--out-file <file>]` | 檢視提交元資訊或匯出單個檔案快照 |
| `ov snapshot log` | `ov snapshot log [--branch main] [--limit 20] [--offset 0] [--paths <uri,...>]` | 按時間倒序檢視提交歷史 |
| `ov snapshot diff` | `ov snapshot diff <uri> [--from <ref>] --to <ref>` | 對比單檔案在兩個快照間的差異 |
| `ov snapshot diff-paths` | `ov snapshot diff-paths --paths <dir-uri,...> [--from <ref>] --to <ref> [--offset 0] [--limit 100]` | 列出目錄下兩快照間變更的原始檔（`limit` `1`–`1000`） |
| `ov snapshot ignore-get` / `ignore-set` / `ignore-delete` | `ov snapshot ignore-get`<br>`ov snapshot ignore-set (--content <text> \| --file <path>)`<br>`ov snapshot ignore-delete` | 管理帳號 `.ovgitignore` 規則 |

### `ov export`、`ov backup`、`ov import` 與 `ov restore`

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov export` | `ov export <uri> [output] [--include-vectors] [--max-part-size [256MB]] [--max-download-mbps 20] [--wait true\|false]` | 將指定 URI 匯出為 `.ovpack` 單檔案或分片目錄（`--wait true` 時須傳 `output`） |
| `ov backup` | `ov backup [output] [--include-vectors] [--max-part-size [256MB]] [--max-download-mbps 20] [--wait true\|false]` | 將所有公開作用域備份為僅用於恢復的 `.ovpack` |
| `ov import` | `ov import <path> <target-uri> [--on-conflict fail\|overwrite\|skip] [--vector-mode auto\|recompute\|require] [--wait true\|false]` | 將 `.ovpack`、分片目錄或 `manifest.json` 匯入 `<target-uri>` |
| `ov restore` | `ov restore <path> [--on-conflict fail\|overwrite\|skip] [--vector-mode auto\|recompute\|require] [--wait true\|false]` | 將備份 `.ovpack` 恢復至原始公開作用域根目錄 |

## 任務與 Watch 訂閱

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov wait` | `ov wait` | 等待所有佇列中的非同步處理完成 |
| `ov task status` | `ov task status <task-id>` | 查詢非同步任務狀態與結果（支援 `--sudo`） |
| `ov task cancel` | `ov task cancel <task-id>` | 請求取消執行中或排隊中的任務 |
| `ov task list` | `ov task list [--task-type <type>] [--status pending\|running\|cancelling\|completed\|failed\|cancelled]` | 列出跟蹤中的任務（支援 `--sudo`） |
| `ov task watch ls` | `ov task watch ls [--active-only]` | 列出自動重新整理 Watch 訂閱 |
| `ov task watch show` / `rm` / `pause` / `resume` / `trigger` | `ov task watch <action> <task-id\|to-uri>` | 檢視、刪除、暫停、恢復或立即觸發 Watch |
| `ov task watch update` | `ov task watch update <task-id\|to-uri> [--interval <min>] [--active true\|false] [--reason <text>] [--instruction <text>]` | 更新 Watch 可變欄位（至少傳一個選項） |

## 訪問控制、隱私與租戶管理

### `ov acl`

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov acl get` | `ov acl get <uri>` | 檢視 URI 的生效 ACL 與模式 |
| `ov acl set` | `ov acl set <uri> [--entry <spec>]... [--acl-mode inherit\|restricted]` | 整體設定 ACL 條目與模式 |
| `ov acl grant` | `ov acl grant <uri> --principal <principal> --level <level>` | 為主體授予許可權 |
| `ov acl revoke` | `ov acl revoke <uri> --principal <principal>` | 撤銷主體的直接授權 |
| `ov acl rm` | `ov acl rm <uri>` | 移除 URI 上的顯式 ACL 覆蓋 |

### `ov privacy`

管理帶版本的隱私憑據，並在執行本地命令時自動對輸出脫敏。

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov privacy categories` / `list` | `ov privacy categories`<br>`ov privacy list <category>` | 列出隱私分類或分類下的目標 |
| `ov privacy tree` | `ov privacy tree [--category <cat>] [--references]` | 樹形展示當前目標與欄位名（不暴露值） |
| `ov privacy get` | `ov privacy get <category> <target-key>` | 檢視當前生效目標後設資料 |
| `ov privacy reference` | `ov privacy reference <category> <target-key> [field]` | 輸出繫結歸屬者的 <code v-pre>{{ov_privacy:...}}</code> 引用（不暴露值） |
| `ov privacy resolve` | `ov privacy resolve (<reference\|uri> \| <category> <target-key> <field>)` | 解析並返回單個生效欄位的值供即時使用 |
| `ov privacy run` | `ov privacy run [--env NAME=ref]... [--env-file <path>]... -- <command> [args...]` | 解析 <code v-pre>{{ov_privacy:...}}</code> 注入子程序並脫敏 stdout/stderr（設 `OPENVIKING_PRIVACY_RUN_STRICT=1` 停用引數展開） |
| `ov privacy upsert` | `ov privacy upsert <category> <target-key> (--values-json <json> \| --values-file <path> \| --field k=v...) [--change-reason <text>] [--labels-json <json>]` | 新增或更新帶版本的隱私目標（`--key` 為 `--field` 相容別名） |
| `ov privacy versions` / `version` / `activate` | `ov privacy versions <cat> <key>`<br>`ov privacy version\|activate <cat> <key> <ver>` | 列出版本、檢視指定版本或啟用歷史版本 |
| `ov privacy delete` | `ov privacy delete (<ref\|uri> \| <cat> <key> [field]) [--yes]` | 刪除目標或刪除單個當前生效欄位 |
| `ov privacy scan` | `ov privacy scan --uri <uri> [--fix] [--node-limit 1000]` | 掃描已持久化內容中的已登記隱私值（`--fix` 改寫無歧義命中） |

### `ov admin`

按許可權要求使用 ROOT（`ov --sudo admin ...`）或本帳號 ADMIN 憑據。

| 分組 | 命令 |
|---|---|
| 帳號（ROOT） | `ov admin create-account <account-id> --admin <user-id> [--seed <seed>] [--user-config-json <json>]`<br>`ov admin list-accounts [--name <pattern>] [--limit <n>] [--page 1]`<br>`ov admin delete-account <account-id>`<br>`ov admin set-account-settings <account-id> --acl-enabled <true\|false>` |
| 使用者 | `ov admin register-user <account-id> <user-id> [--role admin\|user\|global] [--seed <seed>] [--user-config-json <json>]`<br>`ov admin list-users <account-id> [--name <pattern>] [--role <role>] [--limit <n>] [--page 1] [--reveal-api-keys]`<br>`ov admin set-role <account-id> <user-id> <admin\|user>`<br>`ov admin regenerate-key <account-id> <user-id> [--seed <seed>]`（輪換自身金鑰時同步更新當前 `ovcli.conf`）<br>`ov admin remove-user <account-id> <user-id>` |
| 使用者組 | `ov admin create-group <account-id> <group-id>`<br>`ov admin list-groups <account-id>`<br>`ov admin list-group-members <account-id> <group-id>`<br>`ov admin add-group-member <account-id> <group-id> <user-id>`<br>`ov admin remove-group-member <account-id> <group-id> <user-id>`<br>`ov admin delete-group <account-id> <group-id>` |
| 檔案凍結 | `ov admin freeze-file <account-id> <user-id> <path>`（每帳號最多 10 個路徑）<br>`ov admin unfreeze-file <account-id> <user-id> <path>`<br>`ov admin frozen-file-status <account-id> <user-id> <path>` |

## 健康檢查、系統與觀測

| 命令 | 語法與主要選項 | 用途 |
|---|---|---|
| `ov health` | `ov health` | 快速健康檢查 |
| `ov status` | `ov status [--verbose]` | 檢視服務端各元件狀態（`--verbose` 展開完整表格） |
| `ov system` | `ov system health \| status \| wait`<br>`ov system consistency <uri>`<br>`ov system crypto init-key [-f/--output-file ~/.openviking/master.key]` | 系統狀態、檔案系統與向量庫一致性校驗、本地 32 位元組加密根金鑰初始化（支援 `--sudo`） |
| `ov observer` | `ov observer queue \| vikingdb \| models \| retrieval \| filesystem (fs) \| system` | 檢視佇列、向量庫、模型、檢索、檔案系統與系統執行指標 |

## 相關文件

- [CLI 配置與多環境管理](./cli-config.md)
- [`openviking-server` CLI 參考](./openviking-server.md)
- [客戶端配置（`ovcli.conf`）](../config/client.md)
- [CLI 入門](../../getting-started/cli.md)
