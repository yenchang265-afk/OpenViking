---
description: 查詢、替換、授予、撤銷與重置共享資源（viking://resources/）ACL 的 HTTP API 參考。
---

# ACL API

查詢和管理 `viking://resources/...` 下共享資源的訪問控制列表（ACL）。

- **前置條件**：帳號級 `acl.enabled` 預設為 `false`。關閉時共享資源沿用名稱空間規則且忽略 ACL；可通過[管理 API](admin.md)的 `PATCH /api/v1/admin/accounts/{account_id}/configuration` 開啟。開啟後，共享根目錄 `viking://resources` 永久授予 `user:* = manage`。
- **許可權與作用域**：所有 `/api/v1/acl` 介面均要求目標 URI 的 `manage` 許可權（否則返回 `403 PERMISSION_DENIED`）；帳號 `ADMIN` 隱式擁有 `manage`。Principal（`user:{id}`、`group:{id}`、`user:*`）限定在資源所屬帳號內，ACL 不跨帳號共享資源。在 `api_key` 模式下，顯式指定的使用者與使用者組必須已在該帳號註冊（未知或跨帳號 principal 返回 `400 INVALID_ARGUMENT`）。
- **約定**：所有介面返回[HTTP API 與 SDK 約定](overview.md)定義的標準響應格式。獨立 ACL 修改要求目標已存在 context 記錄，並非同步同步至索引。繼承模型見[多租戶與訪問控制](../../concepts/multi-tenant-and-access.md)，CLI 命令見 [CLI 命令參考](../cli/ov.md)。

## ACL 操作

### 查詢 ACL

`GET /api/v1/acl?uri={uri}` · 許可權：目標 URI 的 `manage`（`ADMIN` 隱式擁有）

讀取共享資源 URI 的直接、繼承及生效 ACL 條目。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | string | 是 | - | 共享資源 URI（`viking://resources/...`） |

**請求示例**

```bash
curl -X GET "http://localhost:1933/api/v1/acl?uri=viking://resources/project-a" \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/project-a",
    "acl_mode": "restricted",
    "direct_entries": [
      {"principal": "user:bob", "level": "read"}
    ],
    "inherited_entries": [
      {"principal": "user:*", "level": "manage"}
    ],
    "effective_entries": [
      {"principal": "user:bob", "level": "read"}
    ]
  }
}
```

**返回欄位**：`uri` 規範化後的資源 URI；`acl_mode`（`"inherit"` 合併直接與繼承授權，`"restricted"` 僅應用直接授權）；`direct_entries` 直接設定在該 URI 上的授權列表；`inherited_entries` 與 `effective_entries` 由服務端計算且只讀（每項為 `{principal, level}`，`level` 為 `"read"`、`"write"` 或 `"manage"`）。無 `manage` 許可權返回 `403 PERMISSION_DENIED`，目標不存在返回 `404 NOT_FOUND`。
**SDK**：Python `acl_get(uri)` · TypeScript `aclGet(uri)` · Go `ACL(ctx, uri)`

### 設定 ACL

`PUT /api/v1/acl` · 許可權：目標 URI 的 `manage`（`ADMIN` 隱式擁有）

整包替換共享資源的直接 ACL 條目和/或切換 `acl_mode`。`acl_mode` 與 `entries` 至少提供一項。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | string | 是 | - | 共享資源 URI（`viking://resources/...`） |
| `acl_mode` | Body | string | 否 | - | `"inherit"` 或 `"restricted"`；省略保留當前模式 |
| `entries` | Body | array | 否 | - | 替換用直接授權陣列（`{principal, level}`）；傳 `[]` 清空直接授權；省略保留當前條目 |

**請求示例**

```bash
curl -X PUT http://localhost:1933/api/v1/acl \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{
    "uri": "viking://resources/project-a",
    "acl_mode": "restricted",
    "entries": [{"principal": "user:bob", "level": "read"}]
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/project-a",
    "acl_mode": "restricted",
    "direct_entries": [
      {"principal": "user:bob", "level": "read"}
    ],
    "inherited_entries": [
      {"principal": "user:*", "level": "manage"}
    ],
    "effective_entries": [
      {"principal": "user:bob", "level": "read"}
    ]
  }
}
```

**返回欄位**：更新後的 ACL 報告（`uri`、`acl_mode`、`direct_entries`、`inherited_entries`、`effective_entries`）。同一 principal 重複時保留最高許可權等級（`read` < `write` < `manage`）。已刪除 principal 的遺留條目可通過此介面替換或清空移除。兩項均未傳或 principal 非法/未知時返回 `400 INVALID_ARGUMENT`。
**SDK**：Python `acl_set(uri, entries, acl_mode=...)` · TypeScript `aclSet(uri, acl)` · Go `SetACL(ctx, uri, entries, ...)` / `SetACLMode(ctx, uri, aclMode)`

### 授予許可權

`POST /api/v1/acl/grant` · 許可權：目標 URI 的 `manage`（`ADMIN` 隱式擁有）

授予或更新單個 principal 在共享資源上的直接許可權等級，不影響其他直接條目和 `acl_mode`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | string | 是 | - | 共享資源 URI（`viking://resources/...`） |
| `principal` | Body | string | 是 | - | `user:{id}`、`group:{id}` 或 `user:*`（限定於資源所屬帳號） |
| `level` | Body | string | 是 | - | 許可權等級：`"read"`、`"write"` 或 `"manage"` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/acl/grant \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{
    "uri": "viking://resources/project-a",
    "principal": "group:engineering",
    "level": "write"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/project-a",
    "acl_mode": "restricted",
    "direct_entries": [
      {"principal": "user:bob", "level": "read"},
      {"principal": "group:engineering", "level": "write"}
    ],
    "inherited_entries": [
      {"principal": "user:*", "level": "manage"}
    ],
    "effective_entries": [
      {"principal": "user:bob", "level": "read"},
      {"principal": "group:engineering", "level": "write"}
    ]
  }
}
```

**返回欄位**：更新後的 ACL 報告。增量更新在服務端鎖內執行。在 `api_key` 模式下，未知或跨帳號 principal 返回 `400 INVALID_ARGUMENT`。
**SDK**：Python `acl_grant(uri, principal, level)` · TypeScript `aclGrant(uri, principal, level)` · Go `GrantACL(ctx, uri, principal, level)`

### 撤銷許可權

`POST /api/v1/acl/revoke` · 許可權：目標 URI 的 `manage`（`ADMIN` 隱式擁有）

移除單個 principal 在共享資源上的直接授權。在 `inherit` 模式下，該 principal 仍可能從祖先目錄繼承許可權。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Body | string | 是 | - | 共享資源 URI（`viking://resources/...`） |
| `principal` | Body | string | 是 | - | `user:{id}`、`group:{id}` 或 `user:*` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/acl/revoke \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <api-key>" \
  -d '{
    "uri": "viking://resources/project-a",
    "principal": "user:bob"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/project-a",
    "acl_mode": "restricted",
    "direct_entries": [
      {"principal": "group:engineering", "level": "write"}
    ],
    "inherited_entries": [
      {"principal": "user:*", "level": "manage"}
    ],
    "effective_entries": [
      {"principal": "group:engineering", "level": "write"}
    ]
  }
}
```

**返回欄位**：更新後的 ACL 報告，`direct_entries` 中不再包含該 `principal`。在 `api_key` 模式下，未知或跨帳號 principal 返回 `400 INVALID_ARGUMENT`。
**SDK**：Python `acl_revoke(uri, principal)` · TypeScript `aclRevoke(uri, principal)` · Go `RevokeACL(ctx, uri, principal)`

### 重置 ACL

`DELETE /api/v1/acl?uri={uri}` · 許可權：目標 URI 的 `manage`（`ADMIN` 隱式擁有）

清空共享資源的所有直接 ACL 條目，並將 `acl_mode` 恢復為 `"inherit"`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | string | 是 | - | 共享資源 URI（`viking://resources/...`） |

**請求示例**

```bash
curl -X DELETE "http://localhost:1933/api/v1/acl?uri=viking://resources/project-a" \
  -H "X-API-Key: <api-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/project-a",
    "acl_mode": "inherit",
    "direct_entries": [],
    "inherited_entries": [
      {"principal": "user:*", "level": "manage"}
    ],
    "effective_entries": [
      {"principal": "user:*", "level": "manage"}
    ]
  }
}
```

**返回欄位**：重置後的 ACL 報告（`acl_mode: "inherit"`、`direct_entries` 為空、`effective_entries` 與 `inherited_entries` 一致）。同時可清理已刪除 principal 遺留的舊授權。
**SDK**：Python `acl_delete(uri)` · TypeScript `aclDelete(uri)` · Go `DeleteACL(ctx, uri)`

## 建立與寫入時設定 ACL

`POST /api/v1/resources`、`POST /api/v1/fs/mkdir` 與 `POST /api/v1/content/write` 支援在頂層傳入可選 `acl` 物件（與 `tags`、`tag_mode` 並列）：

```json
{
  "acl": {
    "acl_mode": "restricted",
    "entries": [{"principal": "user:bob", "level": "read"}]
  }
}
```

- **許可權校驗**：省略 `acl` 時，新節點直接授權為空並繼承父目錄，已有節點保留原許可權。顯式傳入 `acl` 要求新節點從父目錄繼承 `manage` 或已有節點自身擁有 `manage`，並在內容修改前校驗；僅有 `write` 不能改權，建立者不獲得額外授權。
- **匯入範圍**：資源匯入僅將直接 ACL 寫入最終匯入根節點（子節點繼承，自動建立的中間父目錄不接收直接授權）。相同內容重新匯入仍會應用顯式 `acl` 更新。傳入 `acl` 不會自動開啟帳號 `acl.enabled`，也不會隱式切換為 `restricted`。
- **SDK 引數**：Python 的 `mkdir` 接受 `acl`，`add_resource`/`write` 接受 `options={"acl": ...}`；TypeScript 的 `mkdir` 第 3 個引數及建立 options 接受 `acl`；Go 使用 `ACLSpec`。

## 大小寫不敏感檔案系統說明

在大小寫不敏感的檔案系統上執行 `localfs` 時，ACL 按請求 URI 校驗許可權，但底層檔案系統可能將僅大小寫不同的別名 URI（如 `viking://resources/BOB-PRIVATE/` 或 `.OVERVIEW.md`）解析到同一真實物件。啟用 ACL 時，請將 `localfs` 部署在大小寫敏感的檔案系統上。

## 相關文件

- [HTTP API 與 SDK 約定](overview.md)
- [管理 API](admin.md)
- [資源與 Watch API](resources.md)
- [內容 API](content.md)
- [檔案系統 API](filesystem.md)
- [CLI 命令參考](../cli/ov.md)
- [多租戶與訪問控制](../../concepts/multi-tenant-and-access.md)
