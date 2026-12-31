---
description: 使用 OVPack v3 匯出、匯入和跨服務遷移上下文子樹或全帳號資料，複用稠密向量快照並安全處理覆蓋衝突。
---

# OVPack 匯入匯出

**OVPack**（v3）是 OpenViking 用於遷移與備份 `viking://` 目錄樹的歸檔格式：標準 ZIP 包內含業務檔案、L0/L1 伴隨檔案、可遷移標量、可選稠密向量快照與帶 SHA-256 校驗和的 manifest。

生產維護視窗備份演練見[備份與恢復運維手冊](../operate/storage/backup-and-restore.md)；HTTP 與 SDK 簽名見[OVPack 與 Assets API](../reference/api/ovpack.md)。

> **安全提示**：匯出包始終為**明文 ZIP**（不受服務端靜態加密保護），且包含使用者檔案與 privacy 配置，請獨立保護歸檔儲存與傳輸。

## 許可權與打包範圍

要求服務端開啟 API Key 認證（`server.auth_mode: "api_key"` 且配置 `root_api_key`）。

| 命令 | 呼叫許可權 | 打包範圍 |
| --- | --- | --- |
| `ov export` / `ov import` | `USER` 或 `ADMIN`（源讀 + 目標父目錄寫） | 單個目錄根：`viking://resources/...`、`viking://user/...` 或 `viking://agent/...` |
| `ov backup` / `ov restore` | 僅單使用者帳號的 `ROOT` 或 `ADMIN` | `resources`、全部 `user/{id}`（含 sessions）、`agent`、MCP 登錄檔與即時上下文掛載記錄 |

範圍邊界：
- **不包含**：執行態檔案（`temp`/`queue`/`upload`/鎖/watch 控制檔案）、帳號與 API Key 登錄檔、路徑 ACL（恢復沿用目標 ACL）、快照 Git 歷史。
- **僅支援 OVPack v3**：v2 或舊版無 manifest 包須在舊環境重新匯出為 v3。
- **Session 恢復**：隨 `viking://user/{user_id}/sessions/{session_id}` 遷移，匯入僅恢復檔案狀態，不觸發向量化。

## 子目錄匯出與跨服務遷移

`ov import` 的第二個引數是**目標父目錄**（源與目標 scope 必須一致；頂級 scope 包須匯入 `viking://`）：

```bash
# 從服務 A 匯出
OPENVIKING_CLI_CONFIG_FILE=./ov-a.conf \
  ov export viking://resources/project-x ./project-x.ovpack

# 匯入到服務 B（--vector-mode recompute 相容不同 Embedding 模型）
OPENVIKING_CLI_CONFIG_FILE=./ov-b.conf ov mkdir viking://resources/imported
OPENVIKING_CLI_CONFIG_FILE=./ov-b.conf \
  ov import ./project-x.ovpack viking://resources/imported \
  --on-conflict fail --vector-mode recompute

# 等待索引完成並驗證檢索
OPENVIKING_CLI_CONFIG_FILE=./ov-b.conf ov wait
OPENVIKING_CLI_CONFIG_FILE=./ov-b.conf ov find "關鍵結論" --uri viking://resources/imported/project-x
```

結構化目錄須匯入對應父目錄（如 `viking://user/alice/memories` → `viking://user/alice/`），避免路徑段重複。

`ov export` / `ov import` 暫不支援即時上下文遷移：節點檔案按普通檔案處理，不遷移掛載記錄。需要保留即時上下文掛載關係時，請使用 `ov backup` / `ov restore`。

## 稠密向量快照與一致性檢查

預設匯出不含向量，目標端自動重算。若兩端使用**完全一致的純稠密（dense）Embedding 配置**（provider、model、維度與引數相同），可攜帶向量快照加速冷遷移（Hybrid 索引不支援）：

```bash
ov system consistency viking://resources/project-x   # 匯出前核對索引完整性
ov export viking://resources/project-x ./project-x.ovpack --include-vectors
ov import ./project-x.ovpack viking://resources/imported --vector-mode auto
```

| `--vector-mode` | 行為 |
| --- | --- |
| `auto`（預設） | 有相容 dense 快照直接恢復，否則重算 |
| `recompute` | 忽略包內向量，始終重算 |
| `require` | 強制使用相容 dense 快照；缺失或不相容直接報錯 |

## 全帳號備份、分片與恢復

全帳號遷移必須使用 `ov backup` / `ov restore`（超過單檔案上限 `pack.max_single_file_bytes` 預設 256MB 時傳 `--max-part-size` 分片；下載預設限速 `20` MB/s，`--max-download-mbps 0` 不限速）：

```bash
ov backup ./backups/acme --max-part-size 256MB --max-download-mbps 20
ov restore ./backups/acme --on-conflict overwrite
```

普通 `backup` 和 `backup --full` 中每個帳號的資料包均儲存 MCP 註冊資訊及全部即時上下文掛載記錄（包括孤立記錄）。全部登錄檔合併為 `_ovpack/mcps.json`：`agent` 儲存共享登錄檔，`user/{user_id}` 儲存各使用者私有登錄檔，每項保留完整的 `version`、`servers` 等欄位。沒有登錄檔時寫入 `{}`。掛載記錄位於 `_ovpack/live_context_nodes.jsonl`，manifest 的 `backup_files` 清單儲存檔案路徑、大小和 SHA-256。分片時這些內部檔案只放在第一片，計入分片大小預算；超出第一片預算則報錯。

全量備份的 `full-dump.json` 升級為 v3，僅儲存帳號身份、設定與檔案清單。舊版全量備份、檔案條目內嵌掛載記錄和舊的登錄檔分檔案格式均不再接受，請重新備份。全量恢復先校驗所有帳號的後設資料，其中登錄檔 owner 按備份中的使用者名稱單校驗，通過後才開始寫入。已刪除使用者路徑下的歷史掛載記錄在備份和恢復時均原樣保留，不重新建立這些使用者或其私有登錄檔。全量恢復保留目標獨有使用者的私有登錄檔，普通恢復仍替換整個登錄檔集合。

`restore` 保留 `user_id`、`created_at`、`input_revision`、引數及 Privacy 引用，不連線遠端 MCP，不按目標工具重建掛載記錄。tool 檔案和已持久化的 Privacy 憑據隨業務檔案恢復；外部憑據服務與遠端 MCP 服務本身不在備份範圍內。源端已有的工具缺失、節點缺失或 `REVIEW` 狀態不會被自動修復。

恢復到 API Key 認證服務：Root Key 不可直接調租戶 pack 介面。先建立單使用者目標帳號，管理員的 `user_id` 必須與源端一致，再用其 Admin Key 執行 `ov restore --on-conflict overwrite`；帳號與 API Key 不自動恢復。

備份與恢復期間須暫停所有寫入，包括 MCP 註冊、掛載與 Privacy 修改。恢復先完成業務檔案，再替換登錄檔檔案集合，最後在 SQLite 事務內替換掛載記錄。空 JSONL 會清除目標舊記錄；舊普通包未宣告 `backup_files` 時沿用檔案恢復行為，不清空登錄檔與掛載記錄。檔案、登錄檔與資料庫之間沒有全域事務，失敗後保持停寫，用同一歸檔 `overwrite` 重試。

## 衝突策略與校驗

| `--on-conflict` | `ov import` | `ov restore` |
| --- | --- | --- |
| `fail`（預設） | 目標已存在報 `409 CONFLICT` | scope 根、非空登錄檔或掛載記錄存在即拒絕 |
| `overwrite` | 替換已有目錄並重建索引 | 替換檔案及附屬資料，並**刪除宣告 scope 內包中不存在的目標獨有路徑** |
| `skip` | 跳過整個 root（不逐檔案合併） | 有衝突即整次跳過 |

- **寫前整包校驗**：修改目標前自動驗證單根、路徑安全、manifest v3、逐檔案 SHA-256 及向量相容性。備份恢復還會驗證內部備份檔案、登錄檔結構與 owner、JSONL 記錄；重複節點 URI 直接報錯。
- **無自動回滾**：覆蓋重要資料前務必先備份；寫入中途失敗或取消可用同一包以 `--on-conflict overwrite` 重跑補齊。任務完成前標記 `target_may_be_partial: true`，待後臺索引徹底完成才算結束。
- **標量保留**：`type`、`context_type`、`level`、`name`、`description`、`tags`、`abstract` 保留；執行態 ID/時間戳/歸屬欄位在目標端重建。

## 常見錯誤

| 錯誤 | 處理方式 |
| --- | --- |
| `Missing ovpack manifest` / `Unsupported ovpack format_version` | 在舊環境重新匯出為 OVPack v3 |
| `sha256 does not match manifest` | 包已損壞或被篡改，重新匯出 |
| `source scope does not match target scope` | 匯入到同 scope 父目錄（頂級包匯入 `viking://`） |
| `Backup ovpack packages must be restored` | 改用 `ov restore` 而非 `ov import` |
| `incomplete OpenViking vector index snapshot` | 跑 `ov system consistency <uri>` 補齊索引 |
| `dense vector snapshot is incompatible` | 改用 `--vector-mode recompute` 或統一 Embedding 配置 |

## 相關文件

- [備份與恢復運維手冊](../operate/storage/backup-and-restore.md) · [OVPack 與 Assets API](../reference/api/ovpack.md)
- [快照與版本管理](snapshots.md) · [身份認證配置](../operate/security/authentication.md)
