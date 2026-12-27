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
| `ov backup` / `ov restore` | 僅 `ROOT` 或單管理員帳號的 `ADMIN` | 組合打包：`resources`、全部 `user/{id}`（含 sessions）與 `agent` |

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

恢復到 API Key 認證服務：Root Key 不可直接調租戶 pack 介面。新帳號先由 Root 建立帳號及臨時管理員，用其 Admin Key 確認目標僅有空 scope 目錄後執行 `ov restore --on-conflict overwrite`；恢復完成後再按原 `user_id` 註冊其餘成員（簽發新 Key，不復用源金鑰）。

## 衝突策略與校驗

| `--on-conflict` | `ov import` | `ov restore` |
| --- | --- | --- |
| `fail`（預設） | 目標已存在報 `409 CONFLICT` | scope 根存在即拒絕 |
| `overwrite` | 替換已有目錄並重建索引 | 替換同路徑，並**刪除宣告 scope 內包中不存在的目標獨有路徑** |
| `skip` | 跳過整個 root（不逐檔案合併） | scope 存在即跳過 |

- **寫前整包校驗**：修改目標前自動驗證單根、路徑安全、manifest v3、逐檔案 SHA-256 及向量相容性。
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
