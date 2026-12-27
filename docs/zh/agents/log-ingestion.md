---
description: 使用 openviking-server ingest 離線回填或持續監聽本地 Agent 對話日誌並匯入 OpenViking 會話，無需修改原 Agent。
---

# 本地 Agent 日誌匯入

`openviking-server ingest` 讀取本地 Agent 對話日誌，將訊息匯入 OpenViking 會話並提交觸發記憶提取。支援一次性歷史回填和持續增量監聽，無需改動對應 Agent 或安裝外掛。

命令執行在日誌所在機器上，通過 SDK 連線本地或遠端 OpenViking 服務。

原始碼：[`openviking/ingest`](https://github.com/volcengine/OpenViking/tree/main/openviking/ingest)

## 預設關閉

該功能預設關閉（總開關與各 harness 開關均為 `false`），必須顯式開啟：

- 總開關 `ingest.enabled` 預設為 `false`。
- 每個 harness 的 `enabled` 預設為 `false`，未列出的 harness 不會被掃描。
- 存量回填需手動執行，並支援 `--dry-run`（僅統計、不寫入）與 `--since`（限定時間視窗）先行驗證範圍。

## 支援的 Harness

> 這裡的 harness 指 Claude Code、Codex 等整套 Agent 應用，區別於 OpenViking 的 tool（工具呼叫）概念。

| Harness | 狀態 | 預設日誌路徑 | 說明 |
|---|---|---|---|
| `claude_code` | 支援 | `~/.claude/projects/*/*.jsonl` | 僅追加寫入的（append-only）JSONL，位元組偏移游標 |
| `codex` | 支援 | `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl` | 僅追加寫入的 JSONL |
| `workbuddy` | 支援 | `~/.workbuddy/projects/*/*.jsonl` | 僅追加寫入的 JSONL；剝離注入的系統提醒，僅保留 `<user_query>` |
| `hermes` | 支援 | `~/.hermes/sessions/*.jsonl` | 群聊 Agent，user peer 取原始使用者名稱 |
| `openclaw` | 支援 | `~/.openclaw/agents/*/sessions/*.jsonl` | 群聊 Agent，user peer 取原始使用者名稱 |
| `opencode` | 實驗性 | `~/.local/share/opencode/opencode.db` | SQLite 按 `(time, id)` 輪詢；不支援舊版檔案儲存 |
| `mimo` | 實驗性 | `~/.local/share/mimocode/mimocode.db` | SQLite 按 `(time, id)` 輪詢；跳過 `part.synthetic` 文本與 `agent_id != main` |
| `cursor` | 暫緩 | `~/Library/Application Support/Cursor/User/**/state.vscdb` | 無文件且隨版本頻繁變動的 KV 二進位制資料，暫未實現 |

## 在 `ov.conf` 中啟用

先在執行 `openviking-server ingest` 的同一 shell 中匯出連線變數（配置載入器會展開 `$VAR` 引用，未設定的變數會保留為字面字串）。認證部署請使用租戶繫結的 User 或 Admin API Key：

```bash
export OPENVIKING_URL="http://localhost:1933"
export OPENVIKING_API_KEY=""  # 僅用於本地 dev；認證部署請填寫 User/Admin Key。
```

在 `ov.conf` 中新增 `ingest` 配置段（完整欄位見[服務端配置](../reference/config/server.md)）：

```json
{
  "ingest": {
    "enabled": true,
    "server_url": "$OPENVIKING_URL",
    "api_key": "$OPENVIKING_API_KEY",
    "account": "default",
    "user": "default",
    "harnesses": {
      "claude_code": { "enabled": true, "mode": "both" },
      "codex": { "enabled": true, "mode": "backfill" },
      "workbuddy": { "enabled": true, "mode": "both" },
      "opencode": { "enabled": false, "mode": "watch", "experimental": true },
      "mimo": { "enabled": false, "mode": "watch", "experimental": true },
      "hermes": { "enabled": false, "mode": "both", "user_field": "sender" },
      "openclaw": { "enabled": false, "mode": "both", "user_field": "sender" }
    }
  }
}
```

常用配置項：

- `mode`：`off` | `backfill`（一次性回填）| `watch`（持續監聽增量）| `both`。
- `paths`：覆蓋預設掃描路徑（可配置多個）。
- `user_field`：群聊 harness 中存放原始使用者名稱的欄位名，用作 user 側 `peer_id`。
- `commit`：提交策略，含 `commit_token_threshold`、`commit_idle_seconds`、`keep_recent_count`。
- 環境變數覆蓋：`OPENVIKING_INGEST_ENABLED`、`OPENVIKING_INGEST_SERVER_URL`、`OPENVIKING_INGEST_API_KEY`。`server_url` 留空時依次回退至 `OPENVIKING_URL` 與 `http://localhost:1933`。

## 常用命令

```bash
# 檢視已註冊 harness 及其生效配置
openviking-server ingest list-sources

# 先預演（dry-run）：僅統計將回填的會話和訊息數，不寫入
openviking-server ingest backfill --dry-run

# 僅回填指定 harness 在某日期之後啟動的會話
openviking-server ingest backfill --harness claude_code --since 2026-06-01

# 正式回填全部已啟用 harness
openviking-server ingest backfill

# 持續監聽新增日誌並增量重放（前臺阻塞）
openviking-server ingest watch --harness claude_code

# 按各 harness 配置的 mode 執行（先回填再監聽）
openviking-server ingest run

# 檢視游標匯入進度
openviking-server ingest status
```

`--reset` 會在重放前刪除並重建對應 OpenViking 會話，但不會刪除此前已抽取的長期記憶。正常重跑會從持久化游標續傳，並依據服務端訊息數核對中斷批次。請保留游標庫，避免多程序同時重放或其他寫入方併發修改同一會話，切換服務或使用者時勿沿用同一游標庫。

## `peer_id` 生成規則

每條匯入訊息都附帶 `peer_id`，用於分別建立人類與模型畫像：

- **assistant 輪次**：`{harness}/{model}`（provider 有效（非空且非預設值）時為 `{harness}/{provider}/{model}`），如 `claude_code/claude-opus-4-8`。
- **user 輪次**：單使用者開發型 harness（`claude_code`、`codex`、`opencode`）取會話工作目錄所在 Git 倉庫的 `user.email` / `user.name`，無 Git 倉庫時回退為 `ingest.user`；群聊 harness（`hermes`、`openclaw`）取 `user_field` 指定的原始使用者名稱。

包含非 ASCII 字元（如中文或混合文字）的標識會編碼為無碰撞的 `ext-<base64>` 形式；`ext-` 名稱空間為編碼身份保留，清理後規範化為 `ext-` 字首的 ASCII 標識也會被編碼。OpenViking 不會為舊版可能存在命名衝突的目錄自動建立別名，遷移存量資料前需由運維人員確認歸屬。

## 工作原理

每個 harness 介面卡將原始日誌規範化為標準訊息，由重放器執行 `ensure_session → 批次追加（每批 ≤ 100 條）→ commit`。會話 ID 確定且冪等：`import__{harness}__{native_session_id}`。記憶抽取僅在服務端收到 **commit** 時觸發。

- **Backfill**：列舉全部會話，從游標讀至末尾後逐會話提交一次。
- **Watch**：採用定時輪詢與持久化游標（`~/.openviking/ingest/state.db`），JSONL 使用位元組偏移游標（相容半行、截斷與輪轉），SQLite 使用只讀且相容 WAL 的 `(time, id)` 游標，在休眠或重啟後自動續傳與恢復。

## 成本與隱私

- 每次提交都會觸發服務端 LLM 記憶抽取。建議先 `--dry-run`、用 `--since` 收窄範圍並分批啟用 harness。
- 本地日誌可能包含憑據或敏感檔案內容，匯入前請確認 `server_url` 指向受信任的部署。
- 預設匯入僅保留 user/assistant 文本，不保留工具呼叫輸入輸出。如需即時召回與結構化工具捕獲，請改用執行時外掛（[程式設計 Agent 整合](overview.md)或[Agent 框架與擴充套件](overview.md)）。

## 相關文件

- [選擇 Agent 接入方式](overview.md)
- [外掛架構與開發規範](plugin-development.md)
- [服務端配置](../reference/config/server.md)
