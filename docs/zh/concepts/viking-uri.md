---
description: 理解 Viking URI 語法、公開與內部作用域、個人目錄別名（~）、目錄結構、確定性檔案 ID 與日曆路徑變數。
---

# Viking URI

OpenViking 中的所有檔案與目錄均通過 `viking://` URI 統一定址。一致的 URI 規範讓 Agent、CLI、SDK 和許可權規則能夠用同一套路徑引用資源、記憶、技能與會話。

## 格式與作用域

```text
viking://{scope}/{path}
```

- **scheme**：固定為 `viking`
- **scope**：頂級名稱空間（`resources`、`user`、`agent` 為公開作用域；`queue`、`temp`、`upload` 為內部作用域）
- **path**：作用域內的層級路徑

| 作用域 | 用途 | 生命週期 | 可見性 |
| --- | --- | --- | --- |
| `resources` | 帳號共享參考資源與客觀知識 | 長期 | 帳號全域（支援[資源 ACL](multi-tenant-and-access.md) 細化） |
| `user` | 使用者私有的記憶、資源、技能、Peer 與會話 | 長期 / 會話週期 | 當前使用者 |
| `agent` | 帳號共享的技能與工具定義（`endpoints`、`payments` 為規劃目錄） | 長期 | 帳號全域 |
| `queue`、`temp`、`upload` | 處理佇列、解析臨時空間與上傳暫存 | 臨時 | 僅內部使用 |

公開 API 與 CLI 操作接受 `resources`、`user`、`agent` 三個公開作用域以及根路徑 `viking://`。內部作用域（`queue`、`temp`、`upload`）不能作為公開 URI 引數直接訪問。

## 個人目錄別名（`~`）

`~` 是由服務端解析的當前認證使用者個人目錄別名：`viking://~` 會展開為 `viking://user/{user_id}`，`viking://~/memories/note.md` 會展開為 `viking://user/{user_id}/memories/note.md`。

核心解析規則：

- **各接入入口通用**：REST API、`ov` CLI、SDK 和 MCP 中所有接受公開作用域 URI 的入口均支援。
- **僅在路徑首段生效**：只有位於路徑首段的 `~` 會被展開；`viking://resources/~/x` 和 `viking://user/alice/~/x` 中的 `~` 均按普通路徑名處理。
- **輸出與持久化始終使用規範 URI**：介面響應始終返回展開後的規範 URI，向量記錄和 Watch 鍵等持久化資料也僅儲存規範 URI。
- **依賴請求身份**：包括 `root` 在內的所有角色均使用當前請求的有效 `user_id` 展開；缺乏請求上下文的場景（內部儲存路徑、後臺任務）會直接拒絕 `~` 而不會猜測使用者。
- **取代已移除的舊版簡寫**：不再接受省略 `user_id` 的舊版路徑（`viking://user/memories/...`、`resources`、`skills`、`peers`、`privacy`、`sessions`）及 `viking://session/{session_id}`。請求命中舊版簡寫時會在介面邊界被拒絕，並提示改用 `viking://~/...`；`viking://user/` 本身表示所有使用者空間的容器（使用 User Key 列出時僅可見自己的空間）。

`{user_id}` 和 `{peer_id}` 等身份路徑段必須是合法的單段標識（如 `alice` 或 `web-visitor-alice`）。

## 規範目錄結構

```text
viking://
├── resources/                          # 帳號共享資源（支援 ACL）
│   └── {project}/
│       ├── .abstract.md                # L0 目錄摘要
│       ├── .overview.md                # L1 目錄概覽
│       └── {files...}                  # L2 完整正文
│
├── user/
│   └── {user_id}/                      # 個人目錄簡寫：viking://~/
│       ├── memories/                   # 使用者記憶
│       │   ├── profile.md
│       │   ├── preferences/
│       │   ├── entities/
│       │   ├── events/
│       │   ├── cases/
│       │   ├── trajectories/
│       │   └── experiences/
│       ├── resources/                  # 使用者私有資源
│       ├── skills/                     # 使用者私有技能
│       ├── peers/
│       │   └── {peer_id}/
│       │       ├── memories/           # 針對特定 Peer 的記憶
│       │       └── resources/          # 歸屬該 Peer 的資源
│       └── sessions/
│           └── {session_id}/
│               ├── .abstract.md
│               ├── .overview.md
│               ├── .meta.json
│               ├── messages.jsonl
│               ├── tools/
│               └── history/
│
└── agent/                              # 帳號共享能力目錄（無 Agent ID 身份層）
    ├── skills/                         # 共享技能定義
    ├── tools/                          # 共享 MCP 工具定義
    ├── endpoints/                      # 規劃中（A2A、ANP 等）
    └── payments/                       # 規劃中（AP2 等）
```

### 名稱空間邊界

- **共享與私有資源**：`viking://resources/...` 為帳號共享區，支援按目錄或檔案配置 [ACL](multi-tenant-and-access.md)；`viking://user/{user_id}/resources/...` 為個人私有區，需移動到共享區才能對外分享。
- **使用者路徑訪問邊界**：即使持有 `ADMIN` 金鑰，也只能訪問自己的 `viking://user/{user_id}/...`；`ROOT` 可跨使用者讀取，但 `api_key` 模式下 `ROOT` 金鑰不能直接呼叫資料 API。
- **`agent` 共享語義**：`viking://agent/...` 是帳號級公共目錄，不包含 Agent ID 身份層，也不受 `actor_peer_id` 過濾，跨帳號保持嚴格隔離；Peer 專屬資料統一放在 `viking://user/{user_id}/peers/{peer_id}/...`。
- **資源與技能分離**：把 `SKILL.md` 作為普通檔案上傳到 `viking://resources/` 不會註冊為技能，必須通過 Skill API 或 CLI 安裝至 `viking://~/skills/` 或 `viking://agent/skills/`。

## 確定性檔案 ID 與特殊檔案

每個常規檔案（L2）都會自動生成確定性 `id`（計算規則為 `md5(f"{account_id}:{uri}")`），作為向量索引記錄的主鍵並在 `stat()` 中返回：

- 呼叫方可憑 `id` 直接關聯對應的向量記錄，無需額外查詢。
- 移動或重新命名檔案會改變 `id`（URI 遷移時向量記錄同步重建主鍵）。
- 目錄不暴露單一 `id`，因為一個目錄在 L0/L1 語義層可能對應多條記錄。

目錄中可能包含三類系統特殊檔案：

| 特殊檔案 | 用途 |
| --- | --- |
| `.abstract.md` | L0 目錄摘要（預設正文上限 256 字元） |
| `.overview.md` | L1 目錄概覽（預設正文上限 4,000 字元） |
| `.meta.json` | 結構化後設資料（例如會話元資訊） |

## 服務端路徑變數

Viking URI 支援 `{namespace:key}` 模板語法，由**服務端**在請求執行時動態渲染（CLI/SDK 原樣透傳）。內建的 `calendar` 名稱空間適合按時間歸檔日誌、郵件、日報和快照：

| 變數 | 說明 | 示例（`2026-05-07`） |
| --- | --- | --- |
| `{calendar:today}` | 當天日期路徑 | `2026/05/07` |
| `{calendar:yesterday}` | 昨天日期路徑 | `2026/05/06` |
| `{calendar:tomorrow}` | 明天日期路徑 | `2026/05/08` |
| `{calendar:year}` | 四位年份 | `2026` |
| `{calendar:month}` | 補零月份 | `05` |
| `{calendar:day}` | 補零日期 | `07` |
| `{calendar:ym}` | 年/月 | `2026/05` |
| `{calendar:quarter}` | 季度（`Q1`–`Q4`） | `Q2` |
| `{calendar:yq}` | 年/季度 | `2026/Q2` |
| `{calendar:week}` | 補零 ISO 週數 | `19` |
| `{calendar:yw}` | 年/ISO 周 | `2026/w19` |

服務端渲染示例：

```text
viking://resources/emails/{calendar:today}/inbox      → viking://resources/emails/2026/05/07/inbox
viking://resources/logs/{calendar:yesterday}/app.log  → viking://resources/logs/2026/05/06/app.log
viking://resources/reports/{calendar:ym}/summary.pdf  → viking://resources/reports/2026/05/summary.pdf
```

習慣上目錄 URI 使用尾部斜槓（`viking://resources/docs/`），檔案 URI 不加尾部斜槓（`viking://resources/docs/api.md`）。具體的檔案系統讀寫與檢索介面見[檔案系統 API](../reference/api/filesystem.md)。

## 相關文件

- [上下文模型](context-model.md) — 四類上下文與 L0/L1/L2 目錄伴隨檔案
- [架構與儲存](architecture.md) — VikingFS 到 RAGFS 與向量索引的對映
- [多租戶與訪問控制](multi-tenant-and-access.md) — 帳號（Account）、使用者（User）、Peer 隔離與資源 ACL
- [記憶與會話指南](../features/memory-and-sessions.md) — 會話目錄結構與記憶審計記錄
