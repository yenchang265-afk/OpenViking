---
description: 記錄並提交會話、管理 User 與 Peer 記憶作用域、通過 Agent Evolution 追蹤經驗複用、檢查 memory_diff.json 審計記錄，以及按需開啟 Working Memory。
---

# 記憶與會話

OpenViking 會話用於記錄對話訊息，並在提交（commit）後提取值得保留的長期記憶（偏好、專案背景、事實與工作經驗），避免每次新開會話都重複交代上下文。

| 場景 | 適合保留的資訊 | 後續用途 |
| --- | --- | --- |
| 個性化回答 | 常用語言、摘要格式、表達偏好 | 無需重複說明即可按偏好組織回答 |
| 專案協作 | 專案背景、既有決定、檔案命名規範 | 在新會話中無縫銜接專案工作 |
| 經驗複用 | 排障思路、有效做法與注意事項 | 遇到類似問題時自動召回歷史經驗 |

記憶分類與提取機制見[上下文提取](../concepts/extraction.md)與[上下文模型](../concepts/context-model.md)；完整會話管理與記憶增刪改查介面見[會話與記憶 API](../reference/api/sessions.md)。

## 前置條件

- **服務、CLI 與 Agent**：按[快速開始](../getting-started/quickstart.md)連線服務；如需通過 `ov chat` 驗證召回，啟用 [VikingBot](../agents/vikingbot.md)。
- **同一使用者身份**：CLI 與 Agent 必須連線**同一服務且使用同一使用者身份**，新會話才能訪問前面寫入的記憶。
- **模型可用**：服務端需配置可用的記憶提取（VLM）和 Embedding 模型。建議用獨立演示帳號體驗，方便後續清理。

## 會話生命週期：記錄、提交、檢視與召回

下面以虛構的“Cape 演示專案”走完 **建立會話 → 寫入訊息 → 提交 → 檢視生成記憶 → 新會話召回** 閉環。

### 1. 記錄並提交會話

使用 `--no-auto-commit` 建立會話以手動控制提交時機，寫入專案評審約定後提交：

```bash
ov session new --session-id cape-docs-a --no-auto-commit

ov session add-message cape-docs-a --role user --content "這是虛構的 Cape 演示專案。我們每次評審只討論兩項風險，摘要使用中文三條要點，交付檔案統一命名為 cape-review.csv。以後準備 Cape 演示專案評審時請遵循這些約定。"

ov session commit cape-docs-a
```

記下返回的 `task_id` 與 `archive_uri`。返回 `accepted` 表示訊息已歸檔且記憶提取已入隊後臺處理，此時尚未完成生成。

### 2. 檢視生成的記憶

輪詢任務直至狀態變為 `completed`（若為 `failed` 或 `cancelled`，先檢視報錯原因）：

```bash
ov task status <task_id>
```

讀取歸檔目錄下的 `memory_diff.json`，從 `operations.adds` 或 `operations.updates` 中複製記憶 URI 檢視正文：

```bash
ov read "<archive_uri>/memory_diff.json"
ov read "<記憶 URI>"
```

確認正文保留了三項約定：每次評審兩項風險、三條中文摘要要點、交付檔名 `cape-review.csv`。具體檔名和分類隨提取策略變化，以實際返回 URI 為準。如需直接修改、刪除或列舉記憶，可在 Studio 中操作或呼叫[會話與記憶 API](../reference/api/memory.md)。

### 3. 在新會話中召回

使用同一身份開啟新會話，只提供專案名與任務，不再重複約定：

```bash
ov chat --session cape-docs-b -m "請檢索已儲存的 Cape 演示專案記憶，按專案約定準備下一次評審提綱，並說明建議的交付檔名。請引用使用的記憶 URI。"
```

結合工具呼叫輸出或 Bot 日誌逐段核對：

| 環節 | 核對重點 |
| --- | --- |
| 儲存 | `memory_diff.json` 記錄了變更，記憶正文包含三項約定 |
| 召回 | 檢索工具返回了對應記憶 URI 與內容 |
| 使用 | 提綱留出兩項風險、三條中文摘要要點和 `cape-review.csv`，並引用召回 URI |

再開啟一個無關會話，檢查無關任務不會混入 Cape 演示專案格式：

```bash
ov chat --session cape-docs-c -m "17 加 25 等於多少？"
```

回答應聚焦於 `42`，無需帶入專案評審規範。

### 4. 常見問題排查

| 現象 | 排查方式 |
| --- | --- |
| 提交返回 `skipped` | 沒有可歸檔的新訊息；用 `ov session get cape-docs-a` 檢查訊息狀態 |
| 任務失敗或長時間未完成 | 檢視 `ov task status <task_id>` 報錯、模型連通性與服務端記憶配置 |
| 未生成預期記憶 | 核對原訊息、`memory_diff.json` 與生效策略（相同資訊可能已存在） |
| 新會話未召回已儲存記憶 | 確認 CLI 與 Agent 的服務地址、使用者身份、記憶範圍一致且檢索工具可用 |
| 已召回但回答未使用 | 檢查工具返回與提示詞，要求 Agent 依據召回記憶修訂回答 |

體驗結束後，可根據 `memory_diff.json` 在 Studio 中定位並清理演示記憶（若本次更新了已有記憶，先確認內容再修改或刪除）。

## User 與 Peer 記憶作用域

OpenViking 的記憶按兩級作用域隔離（帳號與使用者隔離模型詳見[租戶、使用者與 Peer 隔離](tenancy-and-peers.md)）：

| 作用域 | 儲存路徑 | 用途 |
| --- | --- | --- |
| **使用者記憶（Self）** | `viking://~/memories/...`（展開為 `viking://user/{user_id}/memories/...`） | 當前認證使用者自身的畫像、偏好、實體、事件與經驗 |
| **Peer 記憶** | `viking://~/peers/{peer_id}/memories/...` | 同一使用者下針對特定穩定協作物件（如外部聯絡人、評審 Agent、子專案角色）的獨立記憶 |

為特定 Peer 記錄並提取記憶時，在會話策略中啟用 `peer` 提取，並在訊息上攜帶 `--peer-id`：

```bash
curl -sS -X POST "$OV_URL/api/v1/sessions" \
  -H "X-API-Key: $ALICE_KEY" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"peer-review-a","auto_commit_policy":null,"memory_policy":{"self":{"enabled":false},"peer":{"enabled":true},"memory_types":["preferences"]}}'

ov session add-message peer-review-a --role user --peer-id review-agent \
  --content "評審建議請按問題、影響、建議三列表格整理。"
ov session commit peer-review-a
```

後續檢索或瀏覽時，可通過 `--actor-peer-id <peer_id>` 將該請求的 Peer 檢視限定到單個物件（訪問其他 Peer 將被拒絕；使用者自身記憶與共享資料仍按原許可權可見）。

## 通過 Agent Evolution 追蹤經驗複用

當會話策略啟用 `experiences`（且 `agent_evolution.enabled` 開啟）併產出至少一個任務案例（`case`）時，系統會自動沉澱可複用的**經驗記憶（Experience）**（`viking://~/memories/experiences/...`）與任務**軌跡（Trajectory）**。

通過 HTTP Agent Evolution 介面（引數詳見[記憶與 Agent 進化 API](../reference/api/memory.md)）可追蹤某條經驗被顯式讀取後的應用軌跡與結果分佈：

- `GET /api/v1/agent-evolution/experiences/trajectories?experience_uri=...`：分頁列出當前使用者空間中成功讀取該經驗的軌跡（支援 UTC `start_date` / `end_date` 過濾）。
- `GET /api/v1/agent-evolution/experiences/outcomes?experience_uri=...`：按 `success`、`failure`、`partial`、`unknown`、`unfinished` 五類統計結果分佈。

關鍵邊界：
- 僅當外掛通過會話 `add-message` 記錄了一次成功的 OpenViking `read`，且該次 `session commit` 產出軌跡時才會建立關聯；Hook 自動召回**不計入**顯式讀取。
- 讀取關聯只表示軌跡曾讀過該經驗，並不證明 Agent 一定遵循了它或結果由它導致。
- 舊版本建立且尚未重建索引的軌跡不含結果標籤，不會計入結果分佈統計。

## 儲存結構與審計記錄（`memory_diff.json`）

會話資料按標準目錄存放在使用者空間下（訪問本人會話請使用 `viking://~/sessions/{session_id}` 或完整規範 URI；舊寫法 `viking://user/sessions/{session_id}` 與 `viking://session/{session_id}` 均已被拒絕）：

```text
viking://user/{user_id}/sessions/{session_id}/
├── messages.jsonl            # 當前未歸檔訊息
├── .abstract.md              # 會話 L0 摘要（開啟 Working Memory 時生成）
├── .overview.md              # 會話 L1 概覽（開啟 Working Memory 時生成）
├── history/
│   ├── archive_001/
│   │   ├── messages.jsonl    # 階段 1 寫入
│   │   ├── .abstract.md      # 階段 2 寫入（開啟 Working Memory 時）
│   │   ├── .overview.md      # 階段 2 寫入（開啟 Working Memory 時）
│   │   ├── memory_diff.json  # 階段 2 寫入（記憶變更審計日誌）
│   │   └── .done             # 階段 2 完成標記
│   └── archive_NNN/
└── tools/
    └── {tool_id}/tool.json
```

每次歸檔後臺處理完成後都會寫入 `memory_diff.json`（讀取前應確認對應 `task_id` 已完成）：

```json
{
  "archive_uri": "viking://user/alice/sessions/chat_001/history/archive_001",
  "extracted_at": "2026-04-21T10:00:00Z",
  "operations": {
    "adds": [
      {
        "uri": "viking://user/alice/memories/profile.md",
        "memory_type": "profile",
        "after": "新建立的檔案內容"
      }
    ],
    "updates": [
      {
        "uri": "viking://user/alice/memories/entities/project.md",
        "memory_type": "entities",
        "before": "修改前的檔案內容",
        "after": "修改後的檔案內容"
      }
    ],
    "deletes": [
      {
        "uri": "viking://user/alice/memories/entities/old.md",
        "memory_type": "entities",
        "deleted_content": "被刪除的檔案內容"
      }
    ]
  },
  "skipped_operations": [
    {
      "memory_type": "events",
      "page_id": 101,
      "reason_code": "invalid_ranges",
      "reason": "無法解析出有效的事件範圍"
    }
  ],
  "summary": {
    "total_adds": 1,
    "total_updates": 1,
    "total_deletes": 1,
    "total_skipped": 1
  }
}
```

| 欄位 | 含義 |
| --- | --- |
| `operations.adds` | 新增的記憶檔案（僅含 `after`） |
| `operations.updates` | 修改的記憶檔案（含 `before` 和 `after`）；無實際變化的更新不計入，但正文未變而後設資料變化時仍可能記錄 |
| `operations.deletes` | 刪除的記憶檔案（含 `deleted_content`） |
| `skipped_operations` | 因校驗或策略跳過的候選操作及固定的錯誤碼 `reason_code`（不產生檔案變更） |
| `summary` | 各類操作計數（無變更且無跳過時仍寫入全零結構） |

## Working Memory（預設關閉，按需開啟）

OpenViking 預設設定 `working_memory.enabled=false`。在此預設值下，commit **仍會儲存原始訊息並排程長期記憶抽取**——該開關**不影響**長期記憶、召回、使用者畫像或工具，僅跳過生成歸檔 `overview` 與 checkpoint 摘要。

- **按次開啟**：呼叫 `POST /api/v1/sessions/{id}/commit` 時傳入布林值 `enable_working_memory: true`（僅覆蓋本次 commit，不改動其他策略欄位；響應返回 `effective_enable_working_memory`）。
- **按策略開啟**：在 Studio 或會話/使用者策略 API 中顯式開啟 `working_memory.enabled`。

各整合預設行為：

| 整合 | 預設行為 | 顯式開啟方式 |
| --- | --- | --- |
| Claude Code、Codex / TraeCode CLI、OpenCode | 使用宿主原生歷史，不自動注入歸檔 | `resumeArchiveInject: true`（僅補充注入已有歸檔，不觸發摘要生成） |
| pi 官方擴充套件 | 使用 pi 原生壓縮 | `takeoverEnabled: true` |
| OpenClaw | `contextManagementMode: "native"` | `contextManagementMode: "openviking"` |
| VikingBot | `session_context_enabled: true`（顯式請求 WM） | 設為 `false` 切回本地模式 |
| LangChain / LangGraph | 中介軟體預設 `include_session_context=False`（推薦搭配 `history_factory` 捕獲原生歷史） | 舊版 OpenViking 歷史介面卡需顯式開啟 WM |

> 從舊版本升級、排空在途佇列、匯出舊託管會話歷史或回滾注意事項，見[升級與遷移指南](../operate/deployment/upgrade.md#working-memory-migration)。

## 相關文件

- [上下文提取](../concepts/extraction.md) — 會話兩階段提交、V3 記憶提取與 Agent Evolution 機制
- [上下文模型](../concepts/context-model.md) — 內建記憶型別、`soul.md` 與 L0/L1/L2 分層
- [會話與記憶 API](../reference/api/sessions.md) — commit、歸檔、上下文與記憶管理介面
- [檢索](retrieval.md) — 路徑範圍限定、標籤過濾、時間衰減與上下文組裝檢索
- [外掛開發與能力對照](../agents/plugin-development.md) — 各整合外掛的捕獲、提交與召回能力
- [VikingBot](../agents/vikingbot.md) — 會話上下文模式與 CLI 對話配置
