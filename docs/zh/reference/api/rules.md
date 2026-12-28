---
description: 編譯與檢索上下文規則（Beta）的 HTTP API 參考。
status: beta
---

# 規則 API（Beta）

本頁提供將強約束編譯為持久 Rule 及按任務上下文召回適用 active 規則的 HTTP 與 Python HTTP SDK 契約。[CLI](../cli/ov.md#ov-compile) 支援規則編譯，TypeScript 與 Go SDK 暫無專用規則方法。所有操作作用於當前認證使用者的規則庫 `viking://user/<user_id>/memories/rules/`，遵循[標準響應格式](overview.md)。

## 端點總覽

| 方法 | 路徑 | 狀態碼 | 用途 |
|---|---|---|---|
| `POST` | `/api/v1/compile` | `202 Accepted` | 提交規則指令或文本來源進行後臺編譯 |
| `POST` | `/api/v1/rules/search` | `200 OK` | 按任務上下文召回適用的 active 規則 |

## 規則介面

### 編譯規則

`POST /api/v1/compile` · 許可權：`USER / ADMIN`

提交非同步規則編譯任務（`202 Accepted`），從指令或來源材料中提煉強約束並在當前使用者的 `active` 與 `paused` 規則集合上規劃變更。需要可用的 Compiler 模型（預設複用服務端 VLM，可通過 `rules.compiler` 覆蓋）；普通會話提交不會觸發編譯。

將 `to` 設為當前使用者的規則根目錄（`viking://~/memories/rules` 或 `viking://user/<user_id>/memories/rules`），不傳 `skill`、`args` 和 `compile_name`。每次受理都會建立獨立任務。攜帶 `Idempotency-Key` 時返回 HTTP 400（`INVALID_ARGUMENT`），不建立任務。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `to` | Body | string | 是 | — | 當前使用者的規則根目錄 `viking://~/memories/rules` |
| `instruction` | Body | `string \| null` | 條件必填 | `null` | 規則正文或明確變更指令（≤ 64,000 字元；無 `from` 時去空白後不可為空） |
| `from` | Body | `array` | 條件必填 | `[]` | 最多 16 個可解析文本來源（與 `instruction` 至少提供一項；拒絕多模態媒體；Python SDK 支援在 `options["sources"]` 傳入 `viking://`、URL 或本地路徑字串） |

HTTP `from[]` 每項採用以下三種形式之一：
- 已有資源：`"viking://resources/standards"` 或 `{"resource_uri": "viking://resources/standards"}`
- 新遠端來源：`{"path": "https://example.com/standards.md"}`（欄位見[資源與 Watch API](resources.md)）
- 新本地來源：`{"temp_file_id": "upload-id", "source_name": "standards.md"}`（先呼叫 `POST /api/v1/resources/temp_upload` 上傳，目錄須先打包為 ZIP）

編譯器規劃的變更操作（無按 ID 直接修改或恢復 archived 規則的公開介面）：`NEW`、`UPDATE`、`REPLACE`（歸檔舊規則）、`NOOP`、`UNCERTAIN`/`REJECT`、`PAUSE`、`RESTORE` 與 `ARCHIVE`（須在 `instruction` 中明確授權）。

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/compile \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"to":"viking://~/memories/rules","instruction":"倉庫宣告開源時，必須提供完整的專案許可證文本。"}'
```

**返回示例**（`202 Accepted`）

```json
{
  "status": "ok",
  "result": {
    "task_id": "rule_compile_example",
    "task_type": "rule_compile",
    "status": "pending",
    "resource_id": "viking://user/alice/memories/rules",
    "stage": "queued",
    "result": null,
    "error": null
  }
}
```

輪詢 `GET /api/v1/tasks/{task_id}`（見[系統與任務 API](system-and-ops.md)）直至 `result.status` 變為 `"completed"`（並處理 `"failed"`/`"cancelled"`），若存在 `write_result.task_id` 須待其索引完成後再搜尋：

```json
{
  "status": "ok",
  "result": {
    "task_id": "rule_compile_example",
    "task_type": "rule_compile",
    "status": "completed",
    "result": {
      "rules_root": "viking://user/alice/memories/rules",
      "source_uris": [],
      "plan_reason": "建立專案許可證要求。",
      "batch_count": 1,
      "operations": [
        {
          "operation": "NEW",
          "atomic_id": "project-license",
          "uri": "viking://user/alice/memories/rules/repository-license/project-license.md"
        }
      ],
      "written_uris": [
        "viking://user/alice/memories/rules/repository-license/abstract.md",
        "viking://user/alice/memories/rules/repository-license/project-license.md"
      ],
      "write_result": {"task_id": "write_example"}
    },
    "error": null
  }
}
```

**返回欄位說明**：初始返回後臺任務記錄（`task_id`、`task_type`、`status`、`resource_id`、`stage`）。完成後的 `task.result` 包含 `rules_root`、`source_uris`、`plan_reason`、`batch_count`、`operations[]`、`written_uris[]` 與 `write_result`。常見錯誤：`400 INVALID_ARGUMENT`（缺少輸入、超長文本、未知欄位、多模態媒體來源）；後臺失敗記錄在 `task.error`，錯誤碼為 `RULE_COMPILE_FAILED`。
**SDK**：Python `client.rule_compile(instruction=..., options={"sources": ...})` · TypeScript 暫不支援 · Go 暫不支援

### 檢索適用規則

`POST /api/v1/rules/search` · 許可權：`USER / ADMIN`

先語義召回 Scenario 並過濾無關場景，再返回命中的 active Rule 完整正文（`200 OK`）。須待編譯及索引任務完成後以同一使用者身份查詢；公開介面不提供 `limit`、`scenario_limit` 或 `target_uri`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `task_context` | Body | `string` | 是 | — | 非空任務目標、物件、計劃動作與已知事實（≤ 64,000 字元） |
| `rule_probability_threshold` | Body | `number` | 否 | `0.65` | 閉區間 `[0, 1]` 命中閾值（Python SDK 傳在 `options`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/rules/search \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"task_context":"核查倉庫許可證：README 宣告開源，下一步檢查 LICENSE 正文。","rule_probability_threshold":0.65}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "rules": [],
    "scenarios": [],
    "rendered": "# Applicable OpenViking Rules\n...\nMatched 0 active Rule(s).",
    "scenario_selection": null,
    "delivery": {"complete": true, "rule_count": 0, "rendered_chars": 730}
  }
}
```

**返回欄位說明**：`rules[]`（`atomic_id`、`revision`、`scenario_id`、`probability`、`uri` 及完整儲存 Markdown `content`）、`scenarios[]`（進入規則載入階段的 Scenario ID 列表）、`rendered`（供 Agent 使用的應用步驟與完整規則塊，零命中時仍返回）、`delivery`（`complete`、`rule_count`、`rendered_chars`；`complete: true` 僅表示未截斷，不代表全庫召回）、`scenario_selection`（`object | null`），以及可選 `judge`（`"jev_noul"` 或 `"pass"`）與 `warning`（Jev 未配置或失敗時放行候選並返回 `probability: 1.0` 與 `warning`）。空結果不構成合規結論；請顯式處理讀取或請求錯誤，切勿視作無規則。常見錯誤：`400 INVALID_ARGUMENT`（空白或超長文本、閾值越界、多餘欄位）。
**SDK**：Python `client.rule_search(task_context, options={"rule_probability_threshold": ...})` · TypeScript 暫不支援 · Go 暫不支援

## 相關文件

- [規則指南（Beta）](../../features/rules.md)
- [系統狀態、任務與可觀測 API](system-and-ops.md)
- [服務端配置](../config/server.md)
- [HTTP API 與 SDK 約定](overview.md)
