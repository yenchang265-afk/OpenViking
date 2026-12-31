---
description: OpenViking 服務端、閘道器、SDK 與 Agent 外掛的安全升級檢查單與近期不相容變更遷移說明。
---

# 升級與遷移指南

本頁提供通用的安全升級流程，以及近期版本中需要人工介入的遷移事項。完整逐版本更新記錄請直接查閱 [GitHub Releases](https://github.com/volcengine/OpenViking/releases)；企業私有化 `ovadmin`/Operator 升級見[企業私有化部署](private-deployment.md)。

## 安全升級檢查單

升級任何自建部署前，按以下順序操作：

1. **停止寫入並排空後臺佇列：** 暫停外部寫入、Watch 與批次匯入，等待後臺任務排空：
   ```bash
   ov system wait
   ov status
   ```
2. **完成可恢復備份：** 用 `ov backup` 匯出租戶資料（見[備份與恢復](../storage/backup-and-restore.md)），並快照 workspace 卷、外部資料庫、`ov.conf` 及本地加密金鑰。
3. **核對版本變更：** 對照目標版本的 [GitHub Releases](https://github.com/volcengine/OpenViking/releases) 與下文近期遷移項，確認配置欄位或外掛最低版本要求。
4. **升級服務端與客戶端：**
   ```bash
   # Python / CLI
   pip install --upgrade openviking openviking-sdk
   npm install -g @openviking/cli

   # Docker（保留已有 /app/.openviking 掛載卷）
   docker stop openviking && docker pull ghcr.io/volcengine/openviking:latest && docker rm openviking
   # 使用原有掛載與引數重新執行 docker run
   ```
5. **健康檢查與業務驗收：** 執行 `openviking-server doctor`，確認 `GET /health` 與 `GET /ready` 正常，抽檢存量帳號的讀取與檢索，並按需單獨升級 Agent 外掛。

## 近期關鍵變更與遷移

### 使用 HTTP Task Service 的 Compile 升級 {#compile-http-task-service}

當 `storage.meta_store.provider="http"` 時，請按以下順序升級。舊版 Task Service 可能拒絕帶有 `sync_status` 的請求並返回 HTTP 422，或讓配置中的最近任務狀態停留在 `queued`。

1. **檢查遠端儲存。** 確認 Task Service 能儲存和返回配置中的 `last_task_id`、`last_task_status` 及執行記錄中的 `meta.token_usage`。使用 SQL 時，按服務端的升級說明補齊缺失列。存量配置未記錄的值可為 `NULL`，無需回填歷史任務。
2. **升級所有 Task Service 例項。** `POST /api/v1/inner/tasks/compile/runs/update` 需要支援布林欄位 `sync_status`，預設值為 `true`。更新成功且包含 `status` 時，只有 `task_id` 與配置的 `last_task_id` 一致才同步狀態。傳 `false` 時只更新執行記錄。
3. **升級 OpenViking 並驗證。** 執行一次已儲存的 Compile 配置，確認配置的 `last_task_id` 指向本次執行，且 `last_task_status` 與該執行的最終狀態一致。

### Working Memory 預設關閉遷移 {#working-memory-migration}

新版預設關閉 Working Memory（`working_memory.enabled=false`；commit 仍儲存原文並提取長期記憶，僅跳過歸檔 `overview` 與 checkpoint 摘要）：

- **已持久化策略與在途佇列**：舊版序列化會省略 `WM=true`，升級後缺少該欄位的策略一律按 `false` 解析（如需保留請在 Studio 或策略 API 中顯式開啟）。新佇列快照帶 `memory_policy_version: 1`；無版本號的舊佇列快照在恢復時仍沿用 `WM=true`，如需升級後零摘要生成請先排空佇列。
- **單獨升級 Agent 外掛**：升級 Python 包不會更新已安裝的宿主外掛副本。更新並重啟對應外掛後再切回客戶端原生歷史（舊版 takeover 外掛不相容新預設值；pi / OpenClaw 需服務端確認 `effective_enable_working_memory: true` 才會使用摘要）。
- **歷史檢視與匯出遷移**：關閉 WM 後，`GET /sessions/{id}/archives/{archive_id}` 返回原始 `messages`（`overview: ""`）；對於宿主側已無完整記錄的舊託管會話，先停寫並用[歷史匯出工具](https://github.com/volcengine/OpenViking/blob/main/examples/session-history-export/README.md)匯出。重新開啟 WM 僅對後續 commit 生效，回滾前保留備份。

### 其他近期不相容變更速查

| 變更項 | 影響與必做操作 |
| --- | --- |
| **Compile 定時排程時區** | 每日、每週計劃從北京時間（UTC+8）改為使用 UTC，按小時間隔執行的計劃不受影響。服務端會自動換算升級前已開啟的計劃，保持實際觸發時間不變。升級前已暫停的計劃無法自動識別原時區。重新開啟時，請將原計劃換算為 UTC 並顯式提交 `update_schedule`。每週計劃換算後若跨天，還需調整 `weekday`。原樣回傳舊計劃會使實際執行時間推遲 8 小時。 |
| **火山引擎 KMS `key_file`** | `encryption.volcengine_kms.key_file` 現對服務端和閘道器均生效；配置了自定義路徑時，升級前需將原有 `~/.openviking/openviking-volcengine-root-key.enc` 移至該路徑，否則拒絕啟動。 |
| **Watch API 語義** | 帶 `watch_interval > 0` 重新匯入不再更新或恢復已有 Watch（衝突返回 `409`）；請改用 `PATCH /api/v1/watches/{task_id}` 或先刪後建，Connector 共享目標統一按 `task_id` 管理。 |
| **OpenViking 上下文 API（原名 OpenViking 閘道器）** | 地址字首改為 `/context`；`/gateway` 將在不久後刪除，請將客戶端改用 `/context`。按路徑分流的反代須轉發 `/context`，上傳和下載連結已改用該字首。金鑰、命令與配置名不變。 |
| **OpenViking 上下文 API 配置** | `session_ttl_seconds`（預設 `86400`）取代 `session_ttl_days`；每輪迴復後立即寫 OpenViking，告警需適配 `capture_issues: {"failed": n}`；未配置 `disabled_tools` 時預設啟用全部工具；檔案日誌改按小時輪轉（`requests.jsonl.YYYY-MM-DD_HH`）。 |
| **OpenViking 上下文 API 管理金鑰** | 影響在 v0.5.1–v0.6.0 上以 `api_key` 模式開啟上下文 API 且未設管理金鑰的部署。模型請求與已簽發金鑰不受影響，但修改或測試上游、拉取模型列表、修改上下文配置、匯入 VLM 配置會返回 `403 management_key_not_configured`。請設定 `gateway.management_key` 或 `OPENVIKING_GATEWAY_MANAGEMENT_KEY`（至少 32 字元）並重啟，隨後檢查現有上游與上下文配置：此前帳號內任意使用者都能修改，且記錄不含修改人。 |
| **LangChain / LangGraph** | 服務端已移除 `openviking.integrations.langchain`；請安裝 `langchain-openviking` 並改用 `langchain_openviking` 匯入字首（推薦 `with_openviking_memory(..., history_factory=...)` 配合宿主原生歷史）。 |
| **編碼 Agent 外掛與 pi 擴充套件** | Claude Code / Codex 外掛合併為 `examples/agent-hook-plugin` v1.0（Codex 升級後需重新信任 hooks）；工作區 Peer 預設改用 `git` 派生（沿用目錄請設 `peer.source: "cwd"`）；pi 擴充套件 0.4.0 改為 `openviking_*` 服務端 MCP 工具並拒絕 Root Key。 |

## 相關文件

- [自建服務部署](self-hosted.md) 與 [企業私有化部署](private-deployment.md)
- [備份與恢復運維手冊](../storage/backup-and-restore.md)
- [加密與公網訪問](../security/encryption-and-proxy.md)
