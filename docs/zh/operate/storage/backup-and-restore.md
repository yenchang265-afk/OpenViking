---
description: 面向維護視窗的 OVPack v3 帳號備份、校驗下載與隔離恢復演練標準運維手冊。
---

# 備份與恢復運維手冊（OVPack）

本手冊用於生產維護視窗內執行單帳號 OVPack v3 備份與隔離恢復演練。歸檔格式、打包範圍與 CLI 選項見 [OVPack 匯入匯出](../../features/ovpack.md) 與 [OVPack API](../../reference/api/ovpack.md)。

> **執行順序**：停寫 → 排空佇列 → 一致性檢查 → 服務端非同步打包 → 恢復源寫入 → 下載並校驗 SHA-256 → 隔離目標演練恢復（僅前 4 步需要停寫）。

## 1. 準備與停寫排空

- 使用單使用者源帳號 **`ADMIN` 金鑰**（API Key 模式下 `ROOT` 不可呼叫租戶 pack API；下載階段須保持同一身份），且另行備份帳號/API Key 註冊資訊、`ov.conf` 與加密根金鑰。普通 OVPack 已包含 MCP 登錄檔、tool 檔案、已持久化的 Privacy 憑據與完整掛載記錄，歸檔為明文。
- 在**所有例項**暫停寫入方（watch、定時 reindex、session commit、SDK/CLI 寫入、MCP 註冊與掛載、Privacy 修改），**保留 worker 執行**以排空已受理的在途任務：

```bash
ov system wait
ov observer queue
ov task list --status pending
ov task list --status running
```

確認佇列 pending/running 均為零且無未處理失敗任務後再繼續（超視窗截止時間直接中止並恢復業務，切勿帶髒狀態備份）。

## 2. 備份前一致性檢查

對共享與個人索引子樹檢查完整性（個人子樹需切換至對應使用者金鑰檢查，備份與下載保持 `ADMIN` 身份）：

```bash
ov system consistency viking://resources/my-project
OPENVIKING_CLI_CONFIG_FILE=./source-alice.ovcli.conf \
  ov system consistency viking://user/alice/memories
```

要求 `ok=true` 且無缺失記錄；如有缺失先執行 `ov reindex <uri> --mode vectors_only --force` 修復並重新排空。

## 3. 生成服務端歸檔並恢復源寫入

非同步提交帶稠密向量的分片備份（`--wait false` 不傳本地路徑），輪詢直至 `status=completed` 且 `error=null`：

```bash
ov backup --include-vectors --max-part-size 256MB --wait false
export OV_PACK_TASK_ID='<returned-task-id>'
ov task status "$OV_PACK_TASK_ID"
```

確認任務完成且全部 `parts` 就緒後**立即恢復源端業務寫入**（歸檔期間若發生源寫入則廢棄該歸檔重跑）。

## 4. 下載並校驗 SHA-256

使用**原提交身份在任務完成後 24 小時內**下載 `manifest.json` 及各分片並校驗雜湊（避免為下載再次觸發 `ov backup`）：

```bash
curl -fsS "$OV_BASE_URL/api/v1/tasks/$OV_PACK_TASK_ID" \
  -H "X-API-Key: $OV_API_KEY" > ./task-status.json

# 讀取 manifest.download_path 與 parts[].download_path，限速下載（如 --limit-rate 20000000）
# 並用 shasum -a 256 逐檔案比對返回的 sha256 欄位
```

## 5. 在隔離目標演練恢復

準備獨立單使用者帳號/例項，管理員使用源端相同的 `user_id`，並配置一致的 Embedding。恢復不自動建立帳號或簽發原 API Key。確認目標僅有空 scope 根目錄後用 `--vector-mode require` 非同步恢復（拒絕靜默重算）：

```bash
OPENVIKING_CLI_CONFIG_FILE=./restore.ovcli.conf \
  ov restore ./backups/openviking \
  --on-conflict overwrite --vector-mode require --wait false

OPENVIKING_CLI_CONFIG_FILE=./restore.ovcli.conf ov task status '<restore-task-id>'
```

任務 `completed` 後完成驗收：
1. 抽檢正文、標籤、檢索結果，並以目標使用者新金鑰執行 `ov system consistency` 確認 `ok=true`；
2. 用 `ov mcps list`、`ov mcps mounts` 核對登錄檔與掛載狀態，並抽檢一個可用節點的實際執行結果。恢復過程本身不呼叫遠端 MCP，源端已有孤立記錄或 `REVIEW` 狀態會保留。

登錄檔及掛載 JSONL 只存於第一分片，大小計入該片預算。舊普通包沒有 `backup_files` 清單時不會恢復或清空這兩類資料，完整恢復需重新備份。恢復依次完成檔案、登錄檔與掛載資料庫，三者沒有全域事務；空 JSONL 同樣覆蓋清理目標舊記錄。

## 故障處理速查

| 現象 | 處理動作 |
| --- | --- |
| 排空超時或有未完成任務 | 中止備份，清理積壓後另約視窗 |
| 歸檔期間發生源寫入 | 廢棄本次歸檔，重新停寫重跑 |
| 下載返 `412` / `404` | `412` 任務未完成繼續等待；`404` 核對提交身份或是否超出 24 小時保留期 |
| SHA-256 不匹配 | 保留期內重新下載該分片，丟棄損壞檔案 |
| 隔離恢復失敗或超時 | 保持目標停寫，確認原任務已停止，用同一歸檔 `--on-conflict overwrite` 重試 |

## 相關文件

- [OVPack 匯入匯出](../../features/ovpack.md) · [OVPack 與 Assets API](../../reference/api/ovpack.md) · [升級與遷移指南](../deployment/upgrade.md)
