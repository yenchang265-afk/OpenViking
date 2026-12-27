---
description: 長期記憶儲存結構、記憶提取變更審計、規則入口及 Agent 進化查詢的 HTTP API 參考。
---

# 記憶與 Agent 進化 API

長期記憶由[會話提交](sessions.md)觸發記憶提取，存放在當前認證使用者的規範 URI `viking://user/{user_id}/memories/` 下（基於 URI 的介面同樣接受個人目錄別名 `viking://~/memories/`；支援 Peer 的記憶型別也存放在 `viking://user/{user_id}/peers/{peer_id}/memories/` 下），直接讀寫與檢索分別通過[內容 API](content.md)、[檔案系統與 WebDAV API](filesystem.md) 和[檢索 API](retrieval.md)完成。

鑑權、標準響應格式和錯誤碼見 [HTTP API 與 SDK 約定](overview.md)；操作指南與架構說明見 [記憶與會話指南](../../features/memory-and-sessions.md) 與 [上下文提取](../../concepts/extraction.md)。

## 端點總覽

| 方法 | 路徑 | 許可權 | 說明 |
|---|---|---|---|
| `POST` | `/api/v1/compile` | `USER / ADMIN` | 提交後臺規則編譯任務（[規則 API](rules.md)） |
| `POST` | `/api/v1/rules/search` | `USER / ADMIN` | 檢索適用於當前任務的 active 規則（[規則 API](rules.md)） |
| `GET` | `/api/v1/agent-evolution/experiences/trajectories?experience_uri={experience_uri}` | `USER / ADMIN` | 分頁列出顯式讀取過指定 Experience 的軌跡 |
| `GET` | `/api/v1/agent-evolution/experiences/outcomes?experience_uri={experience_uri}` | `USER / ADMIN` | 統計關聯軌跡的結果分佈 |

## 記憶儲存與提取變更審計

內建 Self 記憶分類（實際提取範圍取決於 `memory_policy`、Agent 進化配置與部署模板；帳號級記憶模板管理介面見[管理 API](admin.md)）：

| 分類 | 規範 Self 路徑 | 說明 |
|---|---|---|
| `profile` | `viking://user/{user_id}/memories/profile.md` | 使用者個人資訊 |
| `preferences` | `viking://user/{user_id}/memories/preferences/` | 按主題分類的使用者偏好 |
| `entities` | `viking://user/{user_id}/memories/entities/` | 重要實體（人物、專案等） |
| `events` | `viking://user/{user_id}/memories/events/` | 重要事件 |
| `cases` | `viking://user/{user_id}/memories/cases/` | 可訓練、可評估的任務案例 |
| `trajectories` | `viking://user/{user_id}/memories/trajectories/` | 從 Agent 任務軌跡提煉的可複用操作契約 |
| `experiences` | `viking://user/{user_id}/memories/experiences/` | 可複用的執行經驗 |
| `tools` | `viking://user/{user_id}/memories/tools/` | 工具使用知識（預設關閉） |
| `skills` | `viking://user/{user_id}/memories/skills/` | 技能工作流知識（預設關閉） |

- `memories/soul.md` 存放靜態 Agent 指令，建立工作區時按預設正文初始化（老使用者在下次 Self 記憶提取時缺失則自動補齊）。通過[內容 API](content.md)直接編輯，不參與會話提交的自動記憶提取或合併，已有 `soul.md`/`identity.md` 保持不變。
- `POST /api/v1/sessions/{session_id}/commit` 的 Phase 2 長期記憶提取完成後，服務端會在歸檔目錄寫入 `<archive_uri>/memory_diff.json`（無變更時也會寫入全零計數結構），可通過[內容 API](content.md)讀取：

```json
{
  "archive_uri": "viking://user/alice/sessions/a1b2c3d4/history/archive_001",
  "extracted_at": "2026-04-21T10:00:00Z",
  "operations": {
    "adds": [{"uri": "viking://user/alice/memories/profile.md", "memory_type": "profile", "after": "後端工程師，主力語言 Go。"}],
    "updates": [{"uri": "viking://user/alice/memories/preferences/style.md", "memory_type": "preferences", "before": "簡潔", "after": "簡潔分點回復"}],
    "deletes": [{"uri": "viking://user/alice/memories/preferences/old.md", "memory_type": "preferences", "deleted_content": "舊偏好記錄"}]
  },
  "skipped_operations": [{"memory_type": "events", "page_id": 101, "reason_code": "invalid_ranges", "reason": "無法解析出有效的事件範圍"}],
  "summary": {"total_adds": 1, "total_updates": 1, "total_deletes": 1, "total_skipped": 1}
}
```

## 規則（Beta）

編譯生成的行為約束以 Markdown 儲存在 `viking://user/{user_id}/memories/rules/` 下。完整生命週期操作（`NEW`/`UPDATE`/`REPLACE`/`PAUSE`/`RESTORE`/`ARCHIVE`）與裁判降級說明見 [規則 API（Beta）](rules.md)。

### 編譯規則

`POST /api/v1/compile` · 許可權：`USER / ADMIN`

提交規則指令或可解析文本的來源材料進行後臺編譯；普通會話提交不會觸發規則編譯。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `to` | Body | string | 是 | — | 當前使用者的規則根目錄 `viking://~/memories/rules` |
| `instruction` | Body | string | 條件必填 | `null` | 規則正文或明確生命週期指令（≤ 64,000 字元；`from` 為空時去空白後不可為空） |
| `from` | Body | array | 條件必填 | `[]` | 最多 16 個可解析文本來源（`"viking://resources/standards"`、`{"resource_uri": ...}`、`{"path": ...}` 或 `{"temp_file_id": ..., "source_name": ...}`）；與 `instruction` 至少提供一項 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/compile \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"to":"viking://~/memories/rules","instruction": "刪除檔案前必須徵求確認。", "from": []}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "task_id": "rul_01j9x",
    "task_type": "rule_compile",
    "status": "pending",
    "resource_id": "viking://user/alice/memories/rules",
    "result": null,
    "error": null
  }
}
```

**返回欄位**：返回 HTTP `202 Accepted` 與 `rul_` 後臺任務記錄。輪詢 `GET /api/v1/tasks/{task_id}`（[後臺任務 API](system-and-ops.md)）至 `completed`（並顯式處理 `failed`/`cancelled`），若存在 `result.write_result.task_id` 須等其索引完成後再搜尋。常見錯誤：結構或長度非法及多餘欄位返回 `400 INVALID_ARGUMENT`；後臺失敗記錄在 `task.error`（`RULE_COMPILE_FAILED`）。
**SDK**：Python `client.rule_compile(instruction=..., options=...)` · TypeScript — · Go —

### 檢索適用規則

`POST /api/v1/rules/search` · 許可權：`USER / ADMIN`

語義召回 Scenario 並過濾無關場景，返回命中的 active Rule 完整儲存正文。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_context` | Body | string | 是 | — | 非空任務目標、物件、計劃動作與已知事實（1–64,000 字元） |
| `rule_probability_threshold` | Body | float | 否 | `0.65` | 閉區間 `[0, 1]` 適用機率閾值 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/rules/search \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"task_context": "從工作區刪除一個生成的檔案。", "rule_probability_threshold": 0.65}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "rules": [
      {"atomic_id": "confirm-delete", "revision": 1, "scenario_id": "file-deletion", "probability": 0.92, "uri": "viking://user/alice/memories/rules/file-deletion/confirm-delete.md", "content": "# 刪除檔案前確認\n\n刪除檔案前必須徵求確認。"}
    ],
    "scenarios": ["file-deletion"],
    "rendered": "# Applicable OpenViking Rules\n...",
    "delivery": {"complete": true, "rule_count": 1, "rendered_chars": 214},
    "scenario_selection": null
  }
}
```

**返回欄位**：`rules[]`（`atomic_id`、`revision`、`scenario_id`、`probability`、`uri` 與完整 `content`）、`scenarios[]`、`rendered`、`delivery`（`complete`、`rule_count`、`rendered_chars`）、`scenario_selection` 及可選 `judge`/`warning`。常見錯誤：空白/超長 `task_context`、閾值越界或多餘欄位返回 `400 INVALID_ARGUMENT`。
**SDK**：Python `client.rule_search(task_context, options=...)` · TypeScript — · Go —

## Agent 進化

查詢範圍限於當前認證使用者名稱空間內的 Experience 與 Trajectory。關聯前提：客戶端須通過 `POST /api/v1/sessions/{session_id}/messages` 記錄一次成功的 OpenViking `read`，且該會話提交成功提取出 Trajectory（自動召回或 hook 注入不計為顯式讀取；讀取僅建立關聯，不證明因果關係）。

### 查詢 Experience 應用軌跡

`GET /api/v1/agent-evolution/experiences/trajectories?experience_uri={experience_uri}` · 許可權：`USER / ADMIN`

分頁列出由顯式讀取過指定 Experience 的會話提交所產出的 Trajectory。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `experience_uri` | Query | string | 是 | — | 當前使用者名稱空間內的 Experience 檔案 URI（接受個人目錄別名 `viking://~/memories/experiences/...`） |
| `limit` | Query | int | 否 | `50` | 單頁數量（`1`–`1000`） |
| `offset` | Query | int | 否 | `0` | 從零開始的結果偏移量（`>= 0`） |
| `start_date` | Query | string | 否 | `null` | Trajectory 建立日期下界，閉區間（UTC `YYYY-MM-DD`） |
| `end_date` | Query | string | 否 | `null` | Trajectory 建立日期上界，閉區間（UTC `YYYY-MM-DD`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/agent-evolution/experiences/trajectories?experience_uri=viking://user/default/memories/experiences/exchange.md&limit=50&offset=0&start_date=2026-08-01&end_date=2026-08-10" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "experience_uri": "viking://user/default/memories/experiences/exchange.md",
    "items": [
      {
        "uri": "viking://user/default/memories/trajectories/exchange_20260805020000.md",
        "name": "exchange_20260805020000.md",
        "description": "處理換貨請求",
        "created_at": "2026-08-05T02:00:00Z",
        "updated_at": "2026-08-05T02:00:00Z"
      }
    ],
    "total": 1,
    "limit": 50,
    "offset": 0,
    "has_more": false
  }
}
```

**返回欄位**：`items[]` 僅返回索引中實際存在的欄位（`uri`、`name`、`description`、`created_at`、`updated_at`）；`total` 統計關聯 Trajectory 數量（非 `read` 次數）；`has_more` 指示是否存在下一頁。常見錯誤：`400 INVALID_URI` / `INVALID_ARGUMENT`、`403 PERMISSION_DENIED`。
**SDK**：僅 HTTP（無 Python / TypeScript / Go 封裝）

### 查詢 Experience 結果分佈

`GET /api/v1/agent-evolution/experiences/outcomes?experience_uri={experience_uri}` · 許可權：`USER / ADMIN`

通過精確標量標籤聚合統計關聯 Trajectory 在五種結果分桶下的數量（無需逐個讀取 Trajectory 檔案）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `experience_uri` | Query | string | 是 | — | 當前使用者名稱空間內的 Experience 檔案 URI |
| `start_date` | Query | string | 否 | `null` | Trajectory 建立日期下界，閉區間（UTC `YYYY-MM-DD`） |
| `end_date` | Query | string | 否 | `null` | Trajectory 建立日期上界，閉區間（UTC `YYYY-MM-DD`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/agent-evolution/experiences/outcomes?experience_uri=viking://user/default/memories/experiences/exchange.md&start_date=2026-08-01&end_date=2026-08-10" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "experience_uri": "viking://user/default/memories/experiences/exchange.md",
    "outcome_distribution": [
      {"outcome": "success", "count": 4},
      {"outcome": "failure", "count": 1},
      {"outcome": "partial", "count": 0},
      {"outcome": "unknown", "count": 0},
      {"outcome": "unfinished", "count": 0}
    ]
  }
}
```

**返回欄位**：`outcome_distribution[]` 固定返回全部五個分桶（`success`、`failure`、`partial`、`unknown`、`unfinished`）。舊版建立且尚未重新索引的 Trajectory 不含 outcome 標籤，不計入統計。常見錯誤：`400 INVALID_URI` / `INVALID_ARGUMENT`、`403 PERMISSION_DENIED`。
**SDK**：僅 HTTP（無 Python / TypeScript / Go 封裝）

## 相關文件

- [會話 API](sessions.md)
- [檢索 API](retrieval.md)
- [規則 API（Beta）](rules.md)
- [內容 API](content.md)
- [管理 API](admin.md)
- [記憶與會話指南](../../features/memory-and-sessions.md)
