---
description: 版本化使用者隱私配置、規範引用、欄位解析、存量掃描與文本封存的 HTTP API 參考。
---

# 隱私配置 API

在當前使用者空間內，按 `category + target_key` 管理帶版本歷史的敏感配置（如 API Key、憑據等）。

- **可用性**：不依賴[使用者配置](admin.md)中的自動隱私開關（即使 `privacy.mode` 為 `off` 也可正常管理）。
- **值可見性**：讀值介面返回實際明文；`/tree` 與 `/fields` 永不返回值。示例中的 `***` 僅為佔位符，不代表介面自動脫敏。
- **版本與併發**：寫入與當前版本相同的 `values` 會複用當前版本，不新建快照。啟用版本僅修改 OpenViking 儲存，不會替外部服務輪換憑據。對同一 `(user, category, target_key)` 的併發修改立即返回 `409 CONFLICT`，不等待鎖釋放也不自動重試。
- **規範引用與約定**：服務端輸出的規範引用始終不含空格：<code v-pre>{{ov_privacy:&lt;owner&gt;:viking://~/privacy/&lt;category&gt;/&lt;target_key&gt;#/values/&lt;field&gt;}}</code>（解析時接受外層雙花括號內側緊鄰空格或 Tab 並自動規範化）。所有介面均返回[HTTP API 與 SDK 約定](overview.md)定義的標準響應格式。CLI 用法見 [CLI 命令參考](../cli/ov.md)，概念說明見[安全與隱私](../../concepts/security-and-privacy.md)。

## 目錄與後設資料查詢

### 列出配置分類

`GET /api/v1/privacy-configs` · 許可權：已認證使用者

列出當前使用者已有持久化配置的分類名稱（自動登記後包含 `auto`）。

**請求引數**：無。

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/privacy-configs \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": ["credential", "session", "skill"]
}
```

**返回欄位**：包含至少一個已存目標的分類名稱陣列。
**SDK**：僅 HTTP API。

### 查詢隱私配置樹

`GET /api/v1/privacy-configs/tree` · 許可權：已認證使用者

樹形列出當前使用者的活躍目標、活躍版本號與欄位後設資料，不返回明文值或歷史版本。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Query | string | 否 | `null` | 僅返回指定分類的樹形後設資料 |

**請求示例**

```bash
curl -X GET "http://localhost:1933/api/v1/privacy-configs/tree?category=credential" \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "owner_user_id": "alice",
    "categories": [
      {
        "category": "credential",
        "targets": [
          {
            "target_key": "github-prod",
            "version": 2,
            "description": "Production GitHub PAT",
            "fields": [
              {
                "field": "api_key",
                "configured": true,
                "reference": "{{ov_privacy:alice:viking://~/privacy/credential/github-prod#/values/api_key}}"
              }
            ]
          }
        ]
      }
    ]
  }
}
```

**返回欄位**：`owner_user_id` 當前使用者 ID；`categories[].targets[]` 含 `target_key`、活躍 `version`、可選 `description`（僅提取自 `labels.description`）與 `fields[]`（`field`、`configured`——僅值為 `null` 或 `""` 時為 `false`——與規範引用 `reference`）。非法 `category` 返回 `400 INVALID_ARGUMENT`。
**SDK**：僅 HTTP API。

### 列出分類下目標

`GET /api/v1/privacy-configs/{category}` · 許可權：已認證使用者

列出指定分類下的所有 `target_key`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 隱私配置分類名 |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/privacy-configs/credential \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": ["github-prod"]
}
```

**返回欄位**：`target_key` 字串陣列（分類下無目標時返回空陣列）。
**SDK**：僅 HTTP API。

### 列出活躍欄位後設資料

`GET /api/v1/privacy-configs/{category}/{target_key}/fields` · 許可權：已認證使用者

按欄位名排序列出目標當前生效版本的欄位名、`configured` 狀態與規範引用，不返回明文值。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 隱私配置分類 |
| `target_key` | Path | string | 是 | - | 隱私配置目標鍵 |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/privacy-configs/credential/github-prod/fields \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "owner_user_id": "alice",
    "category": "credential",
    "target_key": "github-prod",
    "version": 2,
    "fields": [
      {
        "field": "api_key",
        "configured": true,
        "reference": "{{ov_privacy:alice:viking://~/privacy/credential/github-prod#/values/api_key}}"
      }
    ]
  }
}
```

**返回欄位**：`owner_user_id`、`category`、`target_key`、當前 `version` 與 `fields[]`（`field`、`configured`、`reference`）。目標不存在返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP API。

## 讀取與解析配置值

### 獲取當前生效配置

`GET /api/v1/privacy-configs/{category}/{target_key}` · 許可權：已認證使用者

獲取目標的後設資料（`meta`）與當前生效版本快照（`current`，含儲存的明文值）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 隱私配置分類 |
| `target_key` | Path | string | 是 | - | 隱私配置目標鍵 |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/privacy-configs/credential/github-prod \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "meta": {
      "category": "credential",
      "target_key": "github-prod",
      "active_version": 2,
      "latest_version": 2,
      "created_at": "2026-04-21T10:00:00+08:00",
      "updated_at": "2026-04-27T10:00:00+08:00",
      "updated_by": "alice",
      "last_accessed_at": "2026-04-27T10:00:00+08:00",
      "labels": {"env": "prod"}
    },
    "current": {
      "version": 2,
      "category": "credential",
      "target_key": "github-prod",
      "values": {"api_key": "***"},
      "created_at": "2026-04-27T10:00:00+08:00",
      "created_by": "alice",
      "change_reason": "rotate key"
    }
  }
}
```

**返回欄位**：`meta`（`active_version`、`latest_version`、時間戳、`updated_by`、`labels`）；`current`（`version`、明文鍵值表 `values`、`created_at`、`created_by`、`change_reason`）。目標不存在返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP API。

### 獲取單欄位引用或明文值

`GET /api/v1/privacy-configs/{category}/{target_key}/field?field={field}` · 許可權：已認證使用者

獲取當前生效版本中單個欄位的規範引用與配置狀態；傳入 `reveal=true` 時顯式返回該單欄位明文值。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 隱私配置分類 |
| `target_key` | Path | string | 是 | - | 隱私配置目標鍵 |
| `field` | Query | string | 是 | - | 當前 `values` 中的欄位名（非空） |
| `reveal` | Query | boolean | 否 | `false` | 設為 `true` 時在響應中附帶該欄位的 `value` |

**請求示例**

```bash
curl -X GET "http://localhost:1933/api/v1/privacy-configs/credential/github-prod/field?field=api_key&reveal=false" \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "owner_user_id": "alice",
    "category": "credential",
    "target_key": "github-prod",
    "field": "api_key",
    "version": 2,
    "configured": true,
    "reference": "{{ov_privacy:alice:viking://~/privacy/credential/github-prod#/values/api_key}}"
  }
}
```

**返回欄位**：`owner_user_id`、`category`、`target_key`、`field`、`version`、`configured`、`reference`；僅 `reveal=true` 時附帶 `value`（絕不返回同目標其他欄位）。目標或欄位不存在返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP API。

### 按選擇器解析單欄位值

`POST /api/v1/privacy-configs/resolve` · 許可權：已認證使用者

通過繫結屬主的規範引用或欄位級隱私 URI 顯式讀取單個活躍欄位的明文值。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `selector` | Body | string | 是 | - | 規範引用、`viking://~/privacy/...#/values/...` 或 `viking://user/{user_id}/privacy/...#/values/...`（1–2,048 字元） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/privacy-configs/resolve \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{
    "selector": "{{ov_privacy:alice:viking://~/privacy/credential/github-prod#/values/api_key}}"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "owner_user_id": "alice",
    "category": "credential",
    "target_key": "github-prod",
    "field": "api_key",
    "version": 2,
    "configured": true,
    "reference": "{{ov_privacy:alice:viking://~/privacy/credential/github-prod#/values/api_key}}",
    "value": "***"
  }
}
```

**返回欄位**：與“獲取單欄位引用或明文值”相同且包含 `value`。顯式 owner 與當前身份不一致返回 `403 PERMISSION_DENIED`，格式非法返回 `400 INVALID_ARGUMENT`，目標或欄位不存在返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP API。

## 寫入與刪除配置

### 整包寫入配置

`POST /api/v1/privacy-configs/{category}/{target_key}` · 許可權：已認證使用者

整包替換目標的 `values` 對映並激活新版本。未傳入的鍵在新快照中移除；與當前版本完全一致時複用當前版本。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 目標分類（`auto` 返回 `400 INVALID_ARGUMENT`） |
| `target_key` | Path | string | 是 | - | 目標標識 |
| `values` | Body | object | 是 | - | 新快照的完整鍵值表 |
| `change_reason` | Body | string | 否 | `""` | 變更說明（最多 1,024 個字元） |
| `labels` | Body | object | 否 | `null` | 後設資料標籤（`labels.description` 會在 `/tree` 中展示） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/privacy-configs/credential/github-prod \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{
    "values": {"api_key": "ghp_secret", "base_url": "https://api.github.com"},
    "change_reason": "rotate key",
    "labels": {"env": "prod"}
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "version": 2,
    "category": "credential",
    "target_key": "github-prod",
    "values": {"api_key": "***", "base_url": "https://api.github.com"},
    "created_at": "2026-04-27T10:00:00+08:00",
    "created_by": "alice",
    "change_reason": "rotate key"
  }
}
```

**返回欄位**：新/當前版本快照（`version`、`category`、`target_key`、`values`、`created_at`、`created_by`、`change_reason`，`credential` 分類可能附帶 `warnings`）。**引用複製寫入**：若頂層字串整串是呼叫者自己 `credential` 或 `auto` 分類中某欄位的規範引用，服務端會複製該欄位當前值（來源在 `auto` 時寫入成功後刪除原條目，來源在 `credential` 時保留），並將響應 `values` 中的每個欄位替換為各自的新規範引用，避免回顯明文；嵌在長字串中的引用、跨使用者/其他分類或不存在目標的引用返回 `400 INVALID_ARGUMENT`，巢狀在物件或陣列中的引用原樣儲存。併發寫入返回 `409 CONFLICT`。
**SDK**：僅 HTTP API。

### 區域性合併更新配置

`PATCH /api/v1/privacy-configs/{category}/{target_key}` · 許可權：已認證使用者

在目標寫鎖保護下原子合併 `values` 至當前生效配置，保留未提及欄位；目標不存在時自動建立版本 `1`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 目標分類（`auto` 返回 `400 INVALID_ARGUMENT`） |
| `target_key` | Path | string | 是 | - | 目標標識 |
| `values` | Body | object | 是 | - | 待合併進當前 `values` 的區域性欄位 |
| `change_reason` | Body | string | 否 | `""` | 變更說明（最多 1,024 個字元） |
| `labels` | Body | object | 否 | `null` | 後設資料標籤 |

**請求示例**

```bash
curl -X PATCH http://localhost:1933/api/v1/privacy-configs/credential/github-prod \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{
    "values": {"api_key": "{{ov_privacy:alice:viking://~/privacy/auto/github-k3j2m8#/values/token}}"},
    "change_reason": "promote auto token"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "version": 3,
    "category": "credential",
    "target_key": "github-prod",
    "values": {
      "api_key": "{{ov_privacy:alice:viking://~/privacy/credential/github-prod#/values/api_key}}",
      "base_url": "{{ov_privacy:alice:viking://~/privacy/credential/github-prod#/values/base_url}}"
    },
    "created_at": "2026-04-27T10:05:00+08:00",
    "created_by": "alice",
    "change_reason": "promote auto token"
  }
}
```

**返回欄位**：新/當前版本快照。與“整包寫入配置”遵循相同的引用複製與 `auto` 轉正規則（請求含引用時響應 `values` 全部返回規範引用）。寫鎖衝突返回 `409 CONFLICT`。
**SDK**：僅 HTTP API。

### 刪除配置目標

`DELETE /api/v1/privacy-configs/{category}/{target_key}` · 許可權：已認證使用者

刪除目標的當前快照、後設資料及全部歷史版本。操作冪等：目標不存在時返回 `deleted: false`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 隱私配置分類 |
| `target_key` | Path | string | 是 | - | 隱私配置目標鍵 |

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/privacy-configs/credential/github-prod \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "category": "credential",
    "target_key": "github-prod",
    "deleted": true
  }
}
```

**返回欄位**：`category`、`target_key` 與 `deleted`（已刪除為 `true`，原不存在為 `false`）。併發寫入衝突返回 `409 CONFLICT`。
**SDK**：僅 HTTP API。

### 刪除單個配置欄位

`DELETE /api/v1/privacy-configs/{category}/{target_key}/field?field={field}` · 許可權：已認證使用者

從當前生效配置中刪除一個欄位。若仍有剩餘欄位，則釋出不含該欄位的新活躍快照並保留歷史版本；刪除最後一個欄位時一併刪除整個目標及全部歷史。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 隱私配置分類 |
| `target_key` | Path | string | 是 | - | 隱私配置目標鍵 |
| `field` | Query | string | 是 | - | 要從當前 `values` 中移除的欄位名 |

**請求示例**

```bash
curl -X DELETE "http://localhost:1933/api/v1/privacy-configs/credential/github-prod/field?field=base_url" \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "owner_user_id": "alice",
    "category": "credential",
    "target_key": "github-prod",
    "field": "base_url",
    "deleted": true,
    "scope": "field",
    "target_deleted": false,
    "active_version": 4
  }
}
```

**返回欄位**：`scope`（`"field"`）、`deleted`（`true`）、`target_deleted`（刪除末欄位並清空整個目標時為 `true`）、`active_version`（新活躍版本號；整個目標被刪除時為 `null`）。目標或欄位不存在返回 `404 NOT_FOUND`，併發衝突返回 `409 CONFLICT`。
**SDK**：僅 HTTP API。

### 按選擇器刪除配置

`DELETE /api/v1/privacy-configs/selector` · 許可權：已認證使用者

通過目標 URI、欄位 URI 或規範引用刪除整個目標或單個活躍欄位。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `selector` | Body | string | 是 | - | 目標 URI（`viking://~/privacy/...`）、欄位 URI（`...#/values/{field}`）或規範引用（1–2,048 字元） |

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/privacy-configs/selector \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{
    "selector": "viking://~/privacy/credential/github-prod#/values/api_key"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "owner_user_id": "alice",
    "category": "credential",
    "target_key": "github-prod",
    "field": "api_key",
    "deleted": true,
    "scope": "field",
    "target_deleted": true,
    "active_version": null
  }
}
```

**返回欄位**：欄位選擇器返回 `scope: "field"`、`field`、`deleted`、`target_deleted` 與 `active_version`（欄位不存在返回 `404 NOT_FOUND`）；目標選擇器返回 `owner_user_id`、`category`、`target_key`、`deleted`（不存在時 `false`）與 `scope: "target"`。屬主不匹配返回 `403 PERMISSION_DENIED`，格式非法返回 `400 INVALID_ARGUMENT`。
**SDK**：僅 HTTP API。

## 版本管理

### 列出版本歷史

`GET /api/v1/privacy-configs/{category}/{target_key}/versions` · 許可權：已認證使用者

列出目標已儲存的全部版本號。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 隱私配置分類 |
| `target_key` | Path | string | 是 | - | 隱私配置目標鍵 |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/privacy-configs/credential/github-prod/versions \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": [1, 2, 3]
}
```

**返回欄位**：升序排列的整數版本號陣列。目標不存在返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP API。

### 獲取指定版本快照

`GET /api/v1/privacy-configs/{category}/{target_key}/versions/{version}` · 許可權：已認證使用者

讀取指定歷史或當前版本的完整快照（含 `values` 明文值）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 隱私配置分類 |
| `target_key` | Path | string | 是 | - | 隱私配置目標鍵 |
| `version` | Path | integer | 是 | - | 要讀取的版本號 |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/privacy-configs/credential/github-prod/versions/1 \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "version": 1,
    "category": "credential",
    "target_key": "github-prod",
    "values": {"api_key": "***"},
    "created_at": "2026-04-21T10:00:00+08:00",
    "created_by": "alice",
    "change_reason": "initial setup"
  }
}
```

**返回欄位**：版本快照物件（`version`、`category`、`target_key`、`values`、`created_at`、`created_by`、`change_reason`）。目標或版本不存在返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP API。

### 啟用指定版本

`POST /api/v1/privacy-configs/{category}/{target_key}/activate` · 許可權：已認證使用者

將目標的當前生效指標切換到已有歷史版本（回滾或前滾），不建立新快照。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `category` | Path | string | 是 | - | 隱私配置分類 |
| `target_key` | Path | string | 是 | - | 隱私配置目標鍵 |
| `version` | Body | integer | 是 | - | 要啟用的已有版本號 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/privacy-configs/credential/github-prod/activate \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{"version": 1}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "version": 1,
    "category": "credential",
    "target_key": "github-prod",
    "values": {"api_key": "***"},
    "created_at": "2026-04-21T10:00:00+08:00",
    "created_by": "alice",
    "change_reason": "initial setup"
  }
}
```

**返回欄位**：被啟用的版本快照。僅更新 OpenViking 儲存，不會輪換外部服務憑據。目標或版本不存在返回 `404 NOT_FOUND`，寫鎖衝突返回 `409 CONFLICT`。
**SDK**：僅 HTTP API。

## 掃描與封存

### 掃描存量內容

`POST /api/v1/privacy-configs/scan` · 許可權：已認證使用者

顯式掃描單個已持久化檔案或目錄中是否包含當前使用者已登記的敏感值。預設執行 dry-run 且不返回命中明文；傳 `fix=true` 時替換命中值並非同步重新整理語義/向量索引。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | string | 是 | - | 單個已持久化檔案或目錄 URI（1–2,048 字元，拒絕全域 scope 掃描） |
| `fix` | Body | boolean | 否 | `false` | `false` 為 dry-run；`true` 執行替換並觸發非同步重建索引 |
| `node_limit` | Body | integer | 否 | `1000` | 最大遍歷節點數（`1`–`1000`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/privacy-configs/scan \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{
    "uri": "viking://~/resources/project-a",
    "fix": false,
    "node_limit": 1000
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://user/alice/resources/project-a",
    "enumerated_files": 12,
    "scanned_files": 12,
    "scanned_bytes": 48200,
    "matched_files": 1,
    "repaired_files": 0,
    "dry_run": true,
    "truncated": false,
    "fix_truncated": false,
    "stop_reason": null,
    "skipped_files": {},
    "limits": {
      "max_nodes": 1000,
      "max_file_bytes": 1048576,
      "max_total_bytes": 16777216,
      "max_replacements_per_file": 1000,
      "max_reference_details_per_file": 32,
      "max_repaired_files": 100,
      "max_duration_seconds": 60.0,
      "files_per_second": 20.0,
      "max_concurrent_scans_per_process": 1
    },
    "matches": [
      {
        "uri": "viking://user/alice/resources/project-a/deploy.md",
        "occurrences": 1,
        "references": [
          "{{ov_privacy:alice:viking://~/privacy/credential/github-prod#/values/api_key}}"
        ],
        "references_truncated": false,
        "ambiguous": [],
        "ambiguous_truncated": false,
        "fixable": true,
        "fixed": false
      }
    ],
    "reindex": []
  }
}
```

**返回欄位**：掃描計數、`dry_run`、`truncated`/`fix_truncated`/`stop_reason`、`skipped_files`、生效配額 `limits`、按檔案彙總的 `matches` 及非同步 `reindex` 任務。**配額與歧義**：每程序同時僅允許 1 個掃描（併發請求返回 `429 RESOURCE_EXHAUSTED`）、20 檔案/秒、單檔案 `<= 1 MiB`、總輸入 `<= 16 MiB`、單檔案 1,000 次替換、每檔案 32 條引用詳情、單次最多修復 100 個檔案、60 秒預算。同值對映多個欄位時寫入 `ambiguous`（預設按固定順序選取可還原引用；設定 `OPENVIKING_PRIVACY_AMBIGUOUS_STRICT=1` 拒絕歧義匹配）。
**SDK**：僅 HTTP API。

### 封存文本

`POST /api/v1/privacy-configs/seal` · 許可權：已認證使用者

將呼叫方文本中已登記的 `credential` 與 `auto` 值（包含各目標的歷史版本；`credential` 優先於 `auto`，當前值優先於舊值）替換為規範引用，不受使用者 `privacy.mode` 影響。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `texts` | Body | array | 是 | - | 1–1,024 項文本陣列，UTF-8 總量 `<= 16 MiB` |
| `texts[].text` | Body | string | 是 | - | 待封存文本 |
| `texts[].enroll` | Body | boolean | 否 | `false` | 為 `true` 時將內建規則或 `custom_rules` 識別出的未登記 token 冪等寫入 `auto/<rule>-<suffix>`（欄位 `token`，標籤 `{"ov.rule": "<rule>"}`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/privacy-configs/seal \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{
    "texts": [
      {"text": "Token: ghp_exampletoken123", "enroll": true},
      {"text": "plain output"}
    ]
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "revision": "4f0c...-9a1b...",
    "texts": [
      {
        "text": "Token: {{ov_privacy:alice:viking://~/privacy/auto/github-k3j2m8#/values/token}}",
        "replaced": [
          {
            "start": 7,
            "end": 27,
            "reference": "{{ov_privacy:alice:viking://~/privacy/auto/github-k3j2m8#/values/token}}",
            "created": true,
            "temporary": true
          }
        ]
      },
      null
    ]
  }
}
```

**返回欄位**：`revision` 為不透明快取鍵（僅做相等比較，隨 `credential`/`auto`/`never_mask`/`custom_rules` 變更更新）；`texts[i]` 無替換時為 `null`，否則返回 `{text, replaced}`，其中 `start`/`end` 為原文本中不含末端的 Unicode 碼點偏移，`temporary` 位於 `auto` 時為 `true`，`created` 為本次呼叫統計（不可快取）。匹配長度 `>= 6` 字元的字串，排除 `never_mask`，跳過已有 <code v-pre>{{ov_privacy:...}}</code> 片段。將 `auto` 條目規範引用通過“整包寫入配置”或“區域性合併更新配置”寫入正式目標即可改名並清理原條目。**錯誤碼**：項數不在 1–1,024 返回 `400 INVALID_ARGUMENT`；總量超 16 MiB、新登記超 1,024 項（一個都不登記）或總替換超 10,000 次返回 `429 RESOURCE_EXHAUSTED`。出錯絕不原樣返回文本，任何非 `ok` 響應（含 `404`）均應按失敗處理。
**SDK**：僅 HTTP API。

## 校驗與容量限制

違反限制時返回 `400 INVALID_ARGUMENT`，`details` 標明欄位、原因、實際大小與上限，不回顯敏感值正文。

| 專案 | 限制 |
|---|---|
| `category` / `target_key` | 非空、`<= 255` ASCII 字元（`[A-Za-z0-9_.-@]`，禁止 `.`/`..`，`@` 最多 1 個）。不合規的 Session ID 回退為 `_` + 24 位十六進位制 SHA-256（原 ID 記入 `labels.session_id`） |
| 頂層 `values` 欄位數 | `category=session` 最多 1,024 個；其他分類最多 128 個 |
| 欄位名 / 單字串值 | 欄位名 `<= 255` UTF-8 位元組（禁控制字元）；單字串 `<= 64 KiB` UTF-8 |
| 序列化 `values` / 巢狀 | 序列化總量 `<= 1 MiB`；JSON 巢狀 `<= 16` 層；單物件或陣列 `<= 4,096` 項 |
| `labels` / `change_reason` | `labels`：`<= 64` 項且序列化 `<= 64 KiB`；`change_reason`：`<= 1,024` 字元 |

## 相關文件

- [HTTP API 與 SDK 約定](overview.md)
- [管理 API](admin.md)
- [CLI 命令參考](../cli/ov.md)
- [安全與隱私](../../concepts/security-and-privacy.md)
- [Gateway 概覽](../../agents/gateway/overview.md)
