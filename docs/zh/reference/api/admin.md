---
description: 多租戶帳號、使用者、使用者組、凍結檔案、執行時配置、記憶模板、服務端重啟與指標清單的 HTTP API 參考。
---

# 管理 API

管理多租戶帳號、使用者、使用者組、凍結檔案規則、執行時配置、帳號記憶模板、服務端重啟與離線指標清單。

- **認證**：同時適用於 `api_key` 與 `trusted` 模式。在 `api_key` 模式下，呼叫方角色始終由所攜帶的 API Key 推導；在 `trusted` 模式下，向 `/api/v1/admin/*` 攜帶 `server.root_api_key` 即按 `ROOT` 授權，省略身份頭或確保其與 URL 目標一致即可。
- **約定**：除特別註明外，所有介面均返回[HTTP API 與 SDK 約定](overview.md)定義的標準響應格式。CLI 命令見 [CLI 命令參考](../cli/ov.md)。

## 端點總覽

| 模組 | 路徑字首 | 端點 |
|---|---|---|
| [帳號管理](#帳號管理) | `/api/v1/admin/accounts` | [`POST` 建立](#建立帳號) · [`GET` 列出](#列出帳號) · [`GET` 查詢](#查詢帳號) · [`DELETE` 刪除](#刪除帳號) |
| [使用者管理](#使用者管理) | `/api/v1/admin/accounts/{account_id}/users`、`/api/v1/user-settings/add-locations` | [`POST` 註冊](#註冊使用者) · [`GET` 列出](#列出使用者) · [`GET` 查詢](#查詢使用者) · [`DELETE` 移除](#移除使用者) · [`PUT` 修改角色](#修改使用者角色) · [`POST` 輪換金鑰](#重新生成使用者-api-key) · [`GET` 查詢配置](#查詢使用者配置) · [`PATCH` 更新配置](#更新使用者配置) · [`GET` 新增目標（已棄用）](#查詢個人新增目標-已棄用) · [`PATCH` 更新新增目標（已棄用）](#更新個人新增目標-已棄用) · [`DELETE` 清除新增目標（已棄用）](#清除個人新增目標覆蓋-已棄用) |
| [使用者組](#使用者組) | `/api/v1/admin/accounts/{account_id}/groups` | [`POST` 建立](#建立使用者組) · [`GET` 列出](#列出使用者組) · [`DELETE` 刪除](#刪除使用者組) · [`GET` 列出成員](#列出使用者組成員) · [`PUT` 新增成員](#新增使用者組成員) · [`DELETE` 移除成員](#移除使用者組成員) |
| [凍結檔案](#凍結檔案) | `/api/v1/admin/accounts/{account_id}/users/{user_id}/frozen-file` | [`GET` 查詢狀態](#查詢凍結檔案狀態) · [`PUT` 凍結/解凍](#凍結或解凍檔案) |
| [執行時配置](#執行時配置) | `/api/v1/admin/configuration`、`/api/v1/admin/accounts/{account_id}/configuration` | [`GET` 叢集配置](#查詢叢集配置) · [`PATCH` 更新叢集配置](#更新叢集配置) · [`GET` 帳號配置](#查詢帳號配置) · [`PATCH` 更新帳號配置](#更新帳號配置) · [`POST` 測試模型](#測試草稿模型連通性) · [`GET` Agent Evolution（已棄用）](#查詢-agent-evolution-開關-已棄用) · [`PUT` Agent Evolution（已棄用）](#設定-agent-evolution-開關-已棄用) · [`GET` 舊版帳號配置（已棄用）](#查詢舊版帳號配置-已棄用) · [`PATCH` 舊版帳號配置（已棄用）](#更新舊版帳號配置-已棄用) |
| [記憶模板](#記憶模板) | `/api/v1/admin/accounts/{account_id}/memory-templates` | [`GET` 列出](#列出記憶模板) · [`GET` 查詢](#查詢單個記憶模板) · [`PUT` 更新](#更新記憶模板) · [`DELETE` 重置](#重置記憶模板) |
| [系統管理與指標清單](#系統管理與指標清單) | `/api/v1/admin/restart`、`/api/v1/admin/metric-inventory`、`/api/v1/admin/migrate` | [`POST` 重啟服務端](#重啟服務端) · [`GET` 匯出指標清單](#匯出指標清單) · [`POST` 預留遷移](#預留遷移端點) |

## 角色與許可權

| 角色 | 範圍 |
|---|---|
| `ROOT` | 系統管理員（`server.root_api_key`），擁有全部帳號的完整許可權 |
| `ADMIN` | 帳號管理員，管理本帳號的資源及非 `GLOBAL` 使用者 |
| `USER` | 普通使用者，可管理自身配置與自身個人 API Key |
| `GLOBAL` | 帳號範圍的資料面身份（通常供 Agent 使用）；僅支援建立期指定，僅 `ROOT` 可管理，其他角色僅可在列表中感知其存在 |

| 能力 | ROOT | ADMIN（本帳號） | USER | GLOBAL |
|---|---|---|---|---|
| 建立、列出、查詢、刪除帳號 | 是 | 否 | 否 | 否 |
| 註冊/移除使用者、管理使用者組與凍結檔案 | 是 | 是（非 GLOBAL） | 否 | 否 |
| 列出使用者 / 感知 GLOBAL 存在 | 是 | 是 | 是（本帳號） | 僅自身 |
| 變更角色（`user` <-> `admin`） | 是 | 是（非 GLOBAL） | 否 | 否 |
| 建立/刪除/輪換/調整 GLOBAL 身份使用者組 | 是 | 否 | 否 | 否 |
| 讀寫使用者配置 | 是 | 是（非 GLOBAL） | 僅自身 | 否 |
| 重新生成使用者 API Key（僅 `api_key` 模式） | 是 | 是（非 GLOBAL） | 僅自身（個人金鑰） | 否 |
| 叢集配置、模型連通測試、服務端重啟、指標清單 | 是 | 否 | 否 | 否 |
| 帳號配置與帳號記憶模板 | 是 | 是（非基礎設施段） | 否 | 否 |

## 帳號管理

### 建立帳號

`POST /api/v1/admin/accounts` · 許可權：`ROOT`

建立新帳號工作空間及其首個 `admin` 使用者。初始 `settings` 在建立儲存目錄前完成校驗，校驗失敗不殘留半成品。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Body | string | 是 | - | 唯一帳號 ID（檔案儲存後端 `<= 255` UTF-8 位元組） |
| `admin_user_id` | Body | string | 是 | - | 首個 `admin` 使用者 ID（`<= 255` 字元） |
| `seed` | Body | string | 否 | `null` | 確定性 API Key 種子（`sha256(user_id + "\0" + seed)`）；省略時隨機生成；`trusted` 模式下不使用 |
| `user_config` | Body | object | 否 | `null` | 首個管理員初始配置（`add_targets`、`memory_policy`、`privacy`、`team_compile_status`） |
| `settings` | Body | object | 否 | `null` | 帳號初始執行時配置（僅 `ROOT`）；建立期 `vectordb` 與 `embedding` 模型身份欄位只能在此提交 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/admin/accounts \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-key>" \
  -d '{
    "account_id": "acme",
    "admin_user_id": "alice"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "admin_user_id": "alice",
    "user_key": "7f3a9c1e..."
  }
}
```

**返回欄位**：`account_id`、`admin_user_id` 與 `user_key`（`trusted` 模式省略 `user_key`）。`account_id` 已存在返回 `409 ALREADY_EXISTS`，ID 或配置非法返回 `400 INVALID_ARGUMENT`。
**SDK**：Python `admin_create_account` · TypeScript `adminCreateAccount` · Go `AdminCreateAccount`、`AdminCreateAccountWithOptions`（建立期 `settings` 僅支援 HTTP）

### 列出帳號

`GET /api/v1/admin/accounts` · 許可權：`ROOT`

按建立順序列出已註冊帳號，支援萬用字元、子串篩選與分頁。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `name` | Query | string | 否 | `null` | 按 `account_id` 萬用字元過濾（支援 `*` 和 `?`） |
| `query` | Query | string | 否 | `null` | 按 `account_id` 不區分大小寫子串過濾 |
| `limit` | Query | integer | 否 | `null` | 每頁條數（`>= 1`）；省略返回全部匹配項 |
| `page` | Query | integer | 否 | `1` | 從 1 開始的頁碼（需配合 `limit` 使用） |

**請求示例**

```bash
curl -X GET "http://localhost:1933/api/v1/admin/accounts?name=*acme*&limit=50&page=1" \
  -H "X-API-Key: <root-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": [
    {
      "account_id": "default",
      "created_at": "2026-02-12T10:00:00Z",
      "user_count": 1,
      "status": "active"
    },
    {
      "account_id": "acme",
      "created_at": "2026-02-13T08:00:00Z",
      "user_count": 2,
      "status": "active"
    }
  ]
}
```

**返回欄位**：帳號摘要陣列（`account_id`、`created_at`、`user_count`、`status`：`"active"` 或 `"deleting"`；刪除中附帶 `task_id`）。永不返回憑據。
**SDK**：Python `admin_list_accounts` · TypeScript `adminListAccounts` · Go `AdminListAccounts`、`AdminListAccountsWithOptions`

### 查詢帳號

`GET /api/v1/admin/accounts/{account_id}` · 許可權：`ROOT`

O(1) 無憑據單帳號存在性與後設資料查詢。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 要查詢的帳號 ID |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/accounts/acme \
  -H "X-API-Key: <root-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "created_at": "2026-10-20T03:00:00Z",
    "user_count": 2,
    "status": "active"
  }
}
```

**返回欄位**：`account_id`、`created_at`、`user_count`、`status`（`"active"` | `"deleting"`），僅 `status` 為 `"deleting"` 時附帶 `task_id`。永不返回 `api_key`、`user_key`、`key_prefix` 或 `seed`。不存在返回 `404 NOT_FOUND`。
**SDK**：Python `admin_get_account` · TypeScript `adminGetAccount` · Go `AdminGetAccount`

### 刪除帳號

`DELETE /api/v1/admin/accounts/{account_id}` · 許可權：`ROOT`

不可逆撤銷帳號（立即寫入刪除屏障並拒絕其所有憑據與普通請求），並提交持久化非同步清理任務清除其使用者、向量、授權與儲存。返回 HTTP `202 Accepted`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 要刪除的帳號 ID |

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/admin/accounts/acme \
  -H "X-API-Key: <root-key>"
```

**返回示例**（`202 Accepted`）

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "status": "deleting",
    "task_id": "550e8400-e29b-41d4-a716-446655440000"
  }
}
```

**返回欄位**：`account_id`、`status`（`"deleting"`）與 `task_id`。以 `ROOT` 輪詢 `GET /api/v1/tasks/{task_id}` 直至 `completed` 或 `failed`。清理期間重複呼叫返回同一任務；失敗後再次呼叫建立重試任務。未達 `completed` 前不可重建同名帳號；遠端向量索引完成後可能仍有短暫同步延遲。
**SDK**：Python `admin_delete_account` · TypeScript `adminDeleteAccount` · Go `AdminDeleteAccount`

## 使用者管理

### 註冊使用者

`POST /api/v1/admin/accounts/{account_id}/users` · 許可權：`ROOT`、`ADMIN`

在指定帳號下注冊新使用者，初始化個人目錄，並可選寫入初始使用者配置。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 目標帳號 ID（`ADMIN` 僅限本帳號） |
| `user_id` | Body | string | 是 | - | 帳號內唯一使用者 ID（`<= 255` 字元） |
| `role` | Body | string | 否 | `"user"` | `"user"` 或 `"admin"`（`ROOT`/`ADMIN`）；`"global"` 僅限 `ROOT`；禁止 `"root"` |
| `seed` | Body | string | 否 | `null` | 確定性 API Key 種子（`sha256(user_id + "\0" + seed)`）；`trusted` 模式不使用 |
| `user_config` | Body | object | 否 | `null` | 初始配置（`add_targets`、`memory_policy`、`privacy`、`team_compile_status`） |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/admin/accounts/acme/users \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{
    "user_id": "bob",
    "role": "user"
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "user_id": "bob",
    "user_key": "d91f5b2a..."
  }
}
```

**返回欄位**：`account_id`、`user_id` 與 `user_key`（`trusted` 模式省略 `user_key`）。非 `ROOT` 跨帳號或建立 `"global"` 返回 `403 PERMISSION_DENIED`，重名返回 `409 ALREADY_EXISTS`。
**SDK**：Python `admin_register_user` · TypeScript `adminRegisterUser` · Go `AdminRegisterUser`、`AdminRegisterUserWithOptions`

### 列出使用者

`GET /api/v1/admin/accounts/{account_id}/users` · 許可權：`ROOT`、`ADMIN`、`USER`

按建立順序列出帳號下的活躍使用者。已進入刪除流程的使用者立即隱身。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN`/`USER` 僅限本帳號） |
| `name` | Query | string | 否 | `null` | 按 `user_id` 萬用字元過濾（`*` 和 `?`） |
| `role` | Query | string | 否 | `null` | 按角色精確過濾（`user`、`admin`、`global`） |
| `query` | Query | string | 否 | `null` | 去除首尾空白後的不區分大小寫 `user_id` 子串匹配 |
| `limit` | Query | integer | 否 | `null` | 每頁條數（`>= 1`）；省略返回全部匹配項 |
| `page` | Query | integer | 否 | `1` | 從 1 開始的頁碼（需配合 `limit`） |
| `include_credentials` | Query | boolean | 否 | `true` | `true` 按角色返回金鑰/字首；`false` 僅返回 `api_key_available` 不含金鑰與字首 |
| `include_summary` | Query | boolean | 否 | `false` | `true` 將響應包裝為 `{users, total, account_total, manager_count, key_count}` |

**請求示例**

```bash
curl -X GET "http://localhost:1933/api/v1/admin/accounts/acme/users?role=admin&limit=50&page=1" \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": [
    {
      "user_id": "alice",
      "role": "admin",
      "api_key": "acme:alice:7f3a9c1e..."
    }
  ]
}
```

**返回欄位**：預設返回使用者陣列（`user_id`、`role` 與按角色過濾後的憑據欄位）。`include_credentials=true` 時，`ROOT` 獲得明文 `api_key`；`ADMIN` 獲得自身明文 `api_key`、其他使用者的打碼 `key_prefix`（保留 secret 末 4 位）及 `GLOBAL` 的 `api_key_available`；僅通過個人 API Key 認證的 `USER` 可見自身金鑰；`trusted` 模式省略憑據。`include_credentials=false` 時返回 `{user_id, role, api_key_available}`（`USER` 僅自身行含可用狀態）。`include_summary=true` 時返回 `{users, total, account_total, manager_count, key_count}`（`USER` 省略 `key_count`）。
**SDK**：Python `admin_list_users` · TypeScript `adminListUsers` · Go `AdminListUsers`、`AdminListUsersWithOptions`

### 查詢使用者

`GET /api/v1/admin/accounts/{account_id}/users/{user_id}` · 許可權：`ROOT`、`ADMIN`

O(1) 無憑據單使用者成員關係查詢。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `user_id` | Path | string | 是 | - | 要查詢的使用者 ID |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/accounts/acme/users/alice \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "user_id": "alice",
    "role": "admin"
  }
}
```

**返回欄位**：僅包含 `user_id` 與 `role`（永不返回 `api_key` 或 `key_prefix`）。不存在返回 `404 NOT_FOUND`，`ADMIN` 跨帳號查詢返回 `403 PERMISSION_DENIED`。
**SDK**：Python `admin_get_user` · TypeScript `adminGetUser` · Go `AdminGetUser`

### 移除使用者

`DELETE /api/v1/admin/accounts/{account_id}/users/{user_id}` · 許可權：`ROOT`、`ADMIN`

立即吊銷使用者 API Key、從“列出使用者”中隱藏該使用者，並提交持久化非同步清理任務清除其名下資料、凍結規則、使用者組成員關係與編譯記錄。返回 HTTP `202 Accepted`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `user_id` | Path | string | 是 | - | 要移除的使用者 ID（移除 `GLOBAL` 僅限 `ROOT`） |

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/admin/accounts/acme/users/bob \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**（`202 Accepted`）

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "user_id": "bob",
    "status": "deleting",
    "task_id": "660f9511-f3ac-52e5-b827-557766551111"
  }
}
```

**返回欄位**：`account_id`、`user_id`、`status`（`"deleting"`）與 `task_id`。輪詢 `GET /api/v1/tasks/{task_id}` 直至 `completed` 或 `failed`。不可刪除帳號的最後一個 `admin` 使用者。
**SDK**：Python `admin_remove_user` · TypeScript `adminRemoveUser` · Go `AdminRemoveUser`

### 修改使用者角色

`PUT /api/v1/admin/accounts/{account_id}/users/{user_id}/role` · 許可權：`ROOT`、`ADMIN`

在 `"user"` 與 `"admin"` 之間升降級使用者角色。`GLOBAL` 身份不可變更角色，須刪除重建。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `user_id` | Path | string | 是 | - | 目標使用者 ID |
| `role` | Body | string | 是 | - | `"user"` 或 `"admin"`（不區分大小寫，儲存與返回統一小寫） |

**請求示例**

```bash
curl -X PUT http://localhost:1933/api/v1/admin/accounts/acme/users/bob/role \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{"role": "admin"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "user_id": "bob",
    "role": "admin"
  }
}
```

**返回欄位**：`account_id`、`user_id` 與小寫 `role`。角色非法或目標為 `GLOBAL` 返回 `400 INVALID_ARGUMENT`，非 `ROOT` 操作 `GLOBAL` 或跨帳號返回 `403 PERMISSION_DENIED`。
**SDK**：Python `admin_set_role` · TypeScript `adminSetRole` · Go `AdminSetRole`

### 重新生成使用者 API Key

`POST /api/v1/admin/accounts/{account_id}/users/{user_id}/key` · 許可權：`ROOT`、`ADMIN`、`USER`（自身）

為使用者生成並持久化新的 API Key，舊金鑰立即失效（複用相同 `seed` 除外）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN`/`USER` 僅限本帳號） |
| `user_id` | Path | string | 是 | - | 目標使用者 ID（`USER` 僅限自身；`GLOBAL` 僅限 `ROOT`） |
| `seed` | Body | string | 否 | `null` | 可選確定性種子（`sha256(user_id + "\0" + seed)`）；省略時隨機生成 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/admin/accounts/acme/users/bob/key \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "user_key": "e82d4e0f..."
  }
}
```

**返回欄位**：新簽發的 `user_key`。`USER` 自助輪換必須通過個人 API Key 認證（OAuth/OIDC/LDAP/trusted 返回 `403 PERMISSION_DENIED`）。`trusted` 模式下，`ROOT`/`ADMIN` 返回 `412 FAILED_PRECONDITION`，`USER` 返回 `403 PERMISSION_DENIED`。
**SDK**：Python `admin_regenerate_key` · TypeScript `adminRegenerateKey` · Go `AdminRegenerateKey`、`AdminRegenerateKeyWithOptions`

### 查詢使用者配置

`GET /api/v1/admin/accounts/{account_id}/users/{user_id}/settings` · 許可權：`ROOT`、`ADMIN`、`USER`（自身）

讀取使用者生效的 `add_targets`、展開後的 `memory_policy`、生效的 `privacy` 與 `team_compile_status`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN`/`USER` 僅限本帳號） |
| `user_id` | Path | string | 是 | - | 目標使用者 ID（`USER` 僅限自身；`GLOBAL` 僅限 `ROOT`） |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/accounts/acme/users/bob/settings \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "user_id": "bob",
    "team_compile_status": "closed",
    "add_targets": {
      "resource_uri": "viking://user/bob/resources/project-a",
      "skill_uri": "viking://user/bob/skills"
    },
    "memory_policy": {
      "self": {"enabled": true},
      "peer": {"enabled": true},
      "working_memory": {"enabled": false},
      "memory_types": ["cases", "entities", "events", "experiences", "preferences", "profile", "trajectories"]
    },
    "privacy": {
      "mode": "auto",
      "restore": true,
      "custom_rules": [],
      "never_mask": []
    }
  }
}
```

**返回欄位**：解析 `viking://~` 後的生效 `add_targets`（使用者與服務端預設均未設定時為 `null`）、展開後的 `memory_policy`、生效 `privacy` 及 `team_compile_status`。
**SDK**：僅 HTTP API。

### 更新使用者配置

`PATCH /api/v1/admin/accounts/{account_id}/users/{user_id}/settings` · 許可權：`ROOT`、`ADMIN`、`USER`（自身）

無需重啟，對使用者配置執行三態稀疏更新。省略的欄位保持不變，傳入 `null` 清除該層覆蓋並恢復繼承預設值。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID |
| `user_id` | Path | string | 是 | - | 目標使用者 ID（`USER` 僅限自身；`GLOBAL` 僅限 `ROOT`） |
| `add_targets` | Body | object \| null | 否 | - | `resource_uri` 須位於 `viking://resources`、`viking://~/resources` 或 `viking://~/peers/{peer_id}/resources` 下；`skill_uri` 須為 `viking://~/skills` 或 `viking://agent/skills`；`null` 清除覆蓋 |
| `memory_policy` | Body | object \| null | 否 | - | 控制 `memory_types`（`experiences` 自動展開為 `cases`、`trajectories`、`experiences`）；`null` 清除覆蓋；`{}` 表示顯式空策略 |
| `privacy` | Body | object \| null | 否 | - | `mode`（`off`\|`registered`\|`auto`\|`auto_strict`，預設 `off`）、`restore`（bool，預設 `true`）、`custom_rules`（唯一 `id` + `prefix`/`min_length` 或 Rust `regex`）、`never_mask`（精確字串列表）；陣列整體替換；`null` 清除覆蓋 |
| `team_compile_status` | Body | string | 否 | `"closed"` | `"open"`、`"closed"` 或 `"suspend"` |

**請求示例**

```bash
curl -X PATCH http://localhost:1933/api/v1/admin/accounts/acme/users/bob/settings \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{
    "add_targets": {"resource_uri": "viking://~/resources/project-a"},
    "privacy": {"mode": "auto"}
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "user_id": "bob",
    "team_compile_status": "closed",
    "add_targets": {
      "resource_uri": "viking://user/bob/resources/project-a",
      "skill_uri": null
    },
    "memory_policy": {
      "self": {"enabled": true},
      "peer": {"enabled": true},
      "working_memory": {"enabled": false},
      "memory_types": ["cases", "entities", "events", "experiences", "preferences", "profile", "trajectories"]
    },
    "ttl": null,
    "privacy": {
      "mode": "auto",
      "restore": true,
      "custom_rules": [],
      "never_mask": []
    }
  }
}
```

**返回欄位**：更新後的生效使用者配置（與“查詢使用者配置”一致）。傳入未知欄位返回 `400 INVALID_ARGUMENT`。
**SDK**：僅 HTTP API。

### 查詢個人新增目標（已棄用）

`GET /api/v1/user-settings/add-locations` · 許可權：已認證使用者

已棄用相容端點，返回當前使用者的 `add_targets` 顯式覆蓋與生效 URI。請遷移至 `GET /api/v1/admin/accounts/{account_id}/users/{user_id}/settings`。

**請求引數**：無。

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/user-settings/add-locations \
  -H "X-API-Key: <user-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "override": {"resource_uri": "viking://~/resources/project-a", "skill_uri": null},
    "effective": {"resource_uri": "viking://user/bob/resources/project-a", "skill_uri": null}
  }
}
```

**返回欄位**：`override` 使用者顯式設定；`effective` 解析後的生效 URI。
**SDK**：僅 HTTP API。

### 更新個人新增目標（已棄用）

`PATCH /api/v1/user-settings/add-locations` · 許可權：已認證使用者

已棄用相容端點，更新當前使用者的 `add_targets`。請遷移至 `PATCH /api/v1/admin/accounts/{account_id}/users/{user_id}/settings`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `resource_uri` | Body | string \| null | 否 | - | 資源匯入預設目標 URI |
| `skill_uri` | Body | string \| null | 否 | - | Skill 匯入預設目標 URI |

**請求示例**

```bash
curl -X PATCH http://localhost:1933/api/v1/user-settings/add-locations \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <user-key>" \
  -d '{"resource_uri": "viking://~/resources/project-a"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "override": {"resource_uri": "viking://~/resources/project-a", "skill_uri": null},
    "effective": {"resource_uri": "viking://user/bob/resources/project-a", "skill_uri": null}
  }
}
```

**返回欄位**：更新後的 `override` 與 `effective` 物件。
**SDK**：僅 HTTP API。

### 清除個人新增目標覆蓋（已棄用）

`DELETE /api/v1/user-settings/add-locations` · 許可權：已認證使用者

已棄用相容端點，清除當前使用者的全部 `add_targets` 覆蓋。請遷移至 `PATCH /api/v1/admin/accounts/{account_id}/users/{user_id}/settings` 並傳 `{"add_targets": null}`。

**請求引數**：無。

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/user-settings/add-locations \
  -H "X-API-Key: <user-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "override": {"resource_uri": null, "skill_uri": null},
    "effective": {"resource_uri": null, "skill_uri": null}
  }
}
```

**返回欄位**：清空後的 `override` 與重新解析的 `effective` URI。
**SDK**：僅 HTTP API。

### 查詢或設定使用者 MCP 工具

ROOT 與 ADMIN 可以選擇使用者可用的 `/mcp` 工具。ADMIN 可管理所屬帳號內的非 GLOBAL
使用者。USER 只能讀取自己的設定，不能修改。

```http
GET /api/v1/admin/accounts/{account_id}/users/{user_id}/mcp-tools
PUT /api/v1/admin/accounts/{account_id}/users/{user_id}/mcp-tools
Content-Type: application/json

{"allowed_tools": ["find", "read", "list", "tree"]}
```

CLI：

```bash
ov admin get-mcp-tools acme bob
ov admin set-mcp-tools acme bob --tools find,read,list,tree
ov admin set-mcp-tools acme bob --all    # 移除限制
ov admin set-mcp-tools acme bob --none   # 封鎖所有工具
```

`allowed_tools: null` 表示可使用所有工具，包含日後版本新增的工具。清單表示只允許其中的工具；
`[]` 表示不允許任何工具。未知工具名稱會回傳 `400`。回應包含已儲存的 `allowed_tools`
以及 `available_tools` 目錄（`name`、`description`、`read_only`）。

受限使用者的 MCP `tools/list` 只會回傳允許的工具，呼叫其他工具的 `tools/call` 會回傳 MCP
工具錯誤。未驗證的探索請求與 ROOT 一律看到完整清單。掛載到 OpenViking 的外部 MCP 伺服器
透過 `find_mcp_tools` 與 `invoke_mcp_tool` 存取，因此允許或拒絕這兩個工具即可控制它們。
此允許清單只作用於 `/mcp` 端點，不會改變 REST API 權限。

允許清單儲存在帳號設定區段 `mcp_tools.users`，只有 ROOT 與 ADMIN 可以寫入。刪除使用者時會一併移除其設定，
之後以相同 ID 建立的使用者不受限制。Studio 在
使用者頁面的 **MCP 工具** 欄位中編輯。

### 清理使用者預設摘要

使用者的預設目錄（`memories/*`、`peers`、`privacy`、`resources`、`sessions`、`skills`、`tools`）
及其 `.abstract.md` / `.overview.md` 由程式碼直接提供，新使用者只會儲存根目錄摘要與 `memories/soul.md`。
在此之前建立的使用者，每個預設目錄都存有一份預設摘要；此端點會移除這些已儲存的副本。

- 需要 ROOT 或該帳號的 ADMIN；只有 ROOT 能操作 GLOBAL 身分。使用者沒有已儲存的主目錄時回傳 `404`；不要求是已註冊成員，因此服務自身的預設身分也能清理。
- 只移除內容仍與內建文字相同的摘要，以及因此變空的預設目錄；修改過的摘要、使用者根目錄摘要與其他內容都會保留。
- 讀取結果不變：同樣的摘要文字不必儲存也會提供。向量記錄保留不動。
- 執行期間持有該使用者目錄樹的 lease，對該使用者的寫入會等它完成。
- `dry_run=true` 只回報數量，不做刪除。

```
POST /api/v1/admin/accounts/{account_id}/users/{user_id}/prune-preset-summaries?dry_run=true
```

```bash
curl -X POST "http://localhost:1933/api/v1/admin/accounts/acme/users/bob/prune-preset-summaries?dry_run=true" \
  -H "X-API-Key: <root-or-admin-key>"
```

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "user_id": "bob",
    "dry_run": true,
    "removed_files": 26,
    "removed_dirs": 12,
    "kept_files": 0
  }
}
```

若要清理整個帳號的使用者，先以 `GET /api/v1/admin/accounts/{account_id}/users` 列出使用者，再逐一呼叫此端點。

### 清理帳號預設摘要

帳號的預設目錄（`agent/skills`、`agent/endpoints`、`agent/tools`、`agent/payments`、`resources/assets`）
同樣由程式碼直接提供，新帳號只會儲存 `viking://agent` 與 `viking://resources` 根目錄摘要。此端點會移除舊帳號
已儲存的預設副本。規則與 `prune_preset_summaries` 相同：只移除未修改的預設摘要，以及因此變空的預設目錄；
根目錄摘要與其他內容都會保留，讀取結果不變，向量記錄保留，每個根目錄在其目錄樹的 lease 下清理。

內建系統資產（`viking://system/memory/memory_templates/builtin` 下的記憶模板與
`viking://system/compile/example-skills` 下的範例技能）在帳號的 `viking://agent` 根目錄初始化後同樣由映像檔直接提供，
系統資產同步也不再把它們複製進帳號。同一次呼叫會移除內容仍與封裝檔案完全相同的已儲存副本，以及因此變空的封裝目錄；
修改過的副本計入 `kept_files`。固定的系統目錄會保留。這部分在 `viking://system` 目錄樹的 lease 下執行。

已儲存的副本（不論是否修改過）只會覆蓋封裝檔案到下一次系統資產同步為止（建立帳號、伺服器啟動時同步預設帳號，或封裝版本變更時），
同步會移除所有封裝資產的已儲存副本，正如過去會覆寫它們。因此刪除內建資產不會讓它消失，封裝檔案會重新顯示。
`viking://agent` 根目錄尚未初始化的帳號會保留已儲存的副本，因為映像檔不會在那裡提供資產。

- 需要 ROOT 或該帳號的 ADMIN。帳號不存在時回傳 `404`。
- `dry_run=true` 只回報數量，不做刪除。

```bash
curl -X POST "http://localhost:1933/api/v1/admin/accounts/acme/prune-preset-summaries?dry_run=true" \
  -H "X-API-Key: <root-or-admin-key>"
```

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "dry_run": true,
    "removed_files": 25,
    "removed_dirs": 10,
    "kept_files": 0
  }
}
```

## 使用者組

使用者組歸屬於單個帳號，不支援巢狀，用於通過單個 ACL principal（`group:{group_id}`）向多個同帳號使用者授權。`group_id` 遵循 `user_id` 識別符號規則。成員變更從下一次請求生效且不重寫 ACL；刪除使用者自動清理其全部組成員關係。僅 `ROOT` 可增刪 `GLOBAL` 成員或刪除包含 `GLOBAL` 成員的使用者組。

### 建立使用者組

`POST /api/v1/admin/accounts/{account_id}/groups` · 許可權：`ROOT`、`ADMIN`

在帳號下建立一個空使用者組。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `group_id` | Body | string | 是 | - | 帳號內唯一使用者組 ID |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/admin/accounts/acme/groups \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{"group_id": "engineering"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "group_id": "engineering",
    "member_count": 0
  }
}
```

**返回欄位**：`group_id` 與 `member_count`（`0`）。組名已存在返回 `409 ALREADY_EXISTS`。
**SDK**：Python `admin_create_group` · Go `AdminCreateGroup`

### 列出使用者組

`GET /api/v1/admin/accounts/{account_id}/groups` · 許可權：`ROOT`、`ADMIN`

列出帳號下的所有使用者組及其成員數量。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/accounts/acme/groups \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": [
    {
      "group_id": "engineering",
      "member_count": 2
    }
  ]
}
```

**返回欄位**：`{group_id, member_count}` 物件陣列。
**SDK**：Python `admin_list_groups` · Go `AdminListGroups`

### 刪除使用者組

`DELETE /api/v1/admin/accounts/{account_id}/groups/{group_id}` · 許可權：`ROOT`、`ADMIN`

刪除使用者組（無論是否為空）及其全部成員關係，保留成員使用者及其憑據。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `group_id` | Path | string | 是 | - | 要刪除的使用者組 ID（含 `GLOBAL` 成員的組僅 `ROOT` 可刪除） |

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/admin/accounts/acme/groups/engineering \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "deleted": true
  }
}
```

**返回欄位**：`deleted`（`true`）。不重寫現有資源 ACL。使用者組不存在返回 `404 NOT_FOUND`。
**SDK**：Python `admin_delete_group` · Go `AdminDeleteGroup`

### 列出使用者組成員

`GET /api/v1/admin/accounts/{account_id}/groups/{group_id}/members` · 許可權：`ROOT`、`ADMIN`

列出指定使用者組內的所有使用者 ID。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `group_id` | Path | string | 是 | - | 使用者組 ID |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/accounts/acme/groups/engineering/members \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "group_id": "engineering",
    "members": ["alice", "bob"]
  }
}
```

**返回欄位**：`group_id` 與 `members`（使用者 ID 陣列）。使用者組不存在返回 `404 NOT_FOUND`。
**SDK**：Python `admin_list_group_members` · Go `AdminListGroupMembers`

### 新增使用者組成員

`PUT /api/v1/admin/accounts/{account_id}/groups/{group_id}/members` · 許可權：`ROOT`、`ADMIN`

原子新增 1–1,000 個已有同帳號使用者至使用者組。已在組內的使用者自動跳過。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `group_id` | Path | string | 是 | - | 使用者組 ID |
| `user_ids` | Body | array | 是 | - | 1–1,000 個在 `account_id` 已註冊的非空使用者 ID（含 `GLOBAL` 需 `ROOT`） |

**請求示例**

```bash
curl -X PUT http://localhost:1933/api/v1/admin/accounts/acme/groups/engineering/members \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{"user_ids": ["alice", "bob"]}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "added": true
  }
}
```

**返回欄位**：`added`（`true`）。組或任一使用者不存在返回 `404 NOT_FOUND`。
**SDK**：Python `admin_add_group_member`（單使用者） · Go `AdminAddGroupMember`（單使用者）

### 移除使用者組成員

`DELETE /api/v1/admin/accounts/{account_id}/groups/{group_id}/members` · 許可權：`ROOT`、`ADMIN`

從使用者組原子移除 1–1,000 個使用者 ID。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `group_id` | Path | string | 是 | - | 使用者組 ID |
| `user_ids` | Body | array | 是 | - | 1–1,000 個待移除的非空使用者 ID（含 `GLOBAL` 需 `ROOT`） |

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/admin/accounts/acme/groups/engineering/members \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{"user_ids": ["bob"]}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "removed": true
  }
}
```

**返回欄位**：`removed`（實際移除了至少一條成員關係時為 `true`，否則為 `false`）。
**SDK**：Python `admin_remove_group_member`（單使用者） · Go `AdminRemoveGroupMember`（單使用者）

## 凍結檔案

為每個普通 `USER` 身份（包括以 `USER` 執行的 Agent）維護最多 **10** 條持久化防寫路徑。操作僅訪問授權後設資料，不讀取也不暴露檔案內容。凍結會阻止寫入、追加、刪除、移動、覆蓋、刪除/移動祖先目錄、相交複製、後臺寫入與快照恢復（獨立於 `stat.isLocked`，`bypass_acl` 與租約均不可繞過；被拒絕的寫操作返回 `403 PERMISSION_DENIED` 且 `details.reason = "admin_file_frozen"`；讀取不受影響）。`path` 相對於使用者根目錄，區分大小寫，採用嚴格字面路徑語法（禁止萬用字元、URI、編碼轉義、`..` 及內部儲存檔名，單段 `<= 255` 位元組）。

### 查詢凍結檔案狀態

`GET /api/v1/admin/accounts/{account_id}/users/{user_id}/frozen-file?path={path}` · 許可權：`ROOT`、`ADMIN`

檢查 `path` 是否在目標使用者的凍結檔案列表中。目標檔案可尚不存在。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `user_id` | Path | string | 是 | - | 目標使用者 ID（非 `ROOT` 不可操作 `GLOBAL`） |
| `path` | Query | string | 是 | - | 相對於使用者根目錄的嚴格字面路徑 |

**請求示例**

```bash
curl -X GET "http://localhost:1933/api/v1/admin/accounts/acme/users/agent-a/frozen-file?path=skills/example/SKILL.md" \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "user_id": "agent-a",
    "path": "skills/example/SKILL.md",
    "frozen": true
  }
}
```

**返回欄位**：`account_id`、`user_id`、`path` 與 `frozen`（僅反映是否在凍結列表中，不暴露檔案是否存在或內容）。
**SDK**：僅 HTTP API。

### 凍結或解凍檔案

`PUT /api/v1/admin/accounts/{account_id}/users/{user_id}/frozen-file` · 許可權：`ROOT`、`ADMIN`

冪等地向用戶凍結列表新增或移除一條路徑。新增凍結僅允許 `USER` 目標（上限 10 條）；角色變更後仍可解凍，刪除使用者時一併清除所有凍結規則。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `user_id` | Path | string | 是 | - | 目標使用者 ID（非 `ROOT` 不可操作 `GLOBAL`） |
| `path` | Body | string | 是 | - | 相對於使用者根目錄的嚴格字面路徑 |
| `frozen` | Body | boolean | 是 | - | `true` 凍結，`false` 解凍（嚴格布林值） |

**請求示例**

```bash
curl -X PUT http://localhost:1933/api/v1/admin/accounts/acme/users/agent-a/frozen-file \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{
    "path": "skills/example/SKILL.md",
    "frozen": true
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "user_id": "agent-a",
    "path": "skills/example/SKILL.md",
    "frozen": true
  }
}
```

**返回欄位**：`account_id`、`user_id`、`path` 與更新後的 `frozen` 狀態。路徑非法或超出 10 條上限返回 `400 INVALID_ARGUMENT`。
**SDK**：僅 HTTP API。

## 執行時配置

執行時配置 PATCH 均在 `{"settings": {...}}` 上採用三態語義：缺失鍵保持不變，`null` 清除該層覆蓋，具體值執行更新；物件遞迴合併，陣列整體替換，`{}` 保留為顯式空物件。未知路徑或非執行時欄位返回 `400 INVALID_ARGUMENT`。叢集執行時面當前開放 `agent_evolution`（及 `ttl`），其餘叢集配置段均為啟動期只讀。

**帳號 `settings` 配置面**：

| 配置段 | 許可權 | 生命週期 | 欄位與回退規則 |
|---|---|---|---|
| `acl` | `ROOT`、`ADMIN` | 動態 | `enabled`（bool，預設 `false`，不回退叢集） |
| `output_language_override` | `ROOT`、`ADMIN` | 動態 | string（`null` 使用叢集，`""` 自動檢測） |
| `memory` | `ROOT`、`ADMIN` | 動態 | `extraction_enabled`（bool，段內預設 `true`；缺失/`null` 使用叢集） |
| `agent_evolution` | `ROOT`、`ADMIN` | 動態 | `enabled`（bool，預設 `false`；整段缺失時相容回退叢集） |
| `github` | `ROOT`、`ADMIN` | 動態 | `token`（string，預設 `""`，不回退叢集） |
| `feishu` | `ROOT`、`ADMIN` | 動態 | `app_id`、`app_secret`、`max_rows_per_sheet`、`max_records_per_table`、`download_images`、`request_timeout`（`domain` 始終由叢集管理；整段缺失使用叢集） |
| `parser_api` | 僅 `ROOT` | 動態 | 非空白 `api_key`（缺失時使用叢集金鑰） |
| `vlm`、`query_planner` | 僅 `ROOT` | 動態 | 必填 `model` 與非空 `credentials[]`（`provider`：`volcengine`\|`openai`\|`azure`\|`kimi`\|`glm`\|`litellm`\|`openai-codex`；可選 `id`、`model`、`api_key`、`api_base`、`api_version`、`forward_api_key`、`extra_headers`、不含 `stream` 的 `extra_request_body`、`reasoning_effort`、`keepalive_expiry`、`max_tokens`），可選 `timeout`。優先順序：帳號 `query_planner` -> 帳號 `vlm` -> 叢集 `query_planner` -> 叢集 `vlm` |
| `embedding` | 僅 `ROOT` | 混合 | **建立期**（`POST /api/v1/admin/accounts`）：模式存在性（`dense`/`sparse`/`hybrid`，`hybrid` 互斥）、`text_source`（`content_only`/`summary_first`）、`max_input_tokens`（`>= 100`）、模式 `model`/`dimension`/`input`/`query_param`/`document_param`/`version`。**動態**：`max_concurrent`、`max_retries`、`circuit_breaker.*`、模式 `credentials[]`（按序容災，每項獨立滿足 provider 鑑權）、`failback_timeout_seconds`、`failback_request_count` |
| `vectordb` | 僅 `ROOT` | **建立期** | 僅支援遠端後端（`http`、`volcengine`、`vikingdb`）：`backend`、`name`、`url`（`http` 必填）、`project`（預設 `default`）、`index_name`、`distance_metric`（`cosine`/`l2`/`ip`）、`dimension`（須與有效 Embedding 一致）、`sparse_weight`，以及 `volcengine.*` 或 `vikingdb.*`（`host`、`headers`） |

### 查詢叢集配置

`GET /api/v1/admin/configuration` · 許可權：`ROOT`

讀取叢集層顯式執行時 `settings`，或傳 `source=file` 讀取啟動配置檔案 `ov.conf`、版本號、覆蓋列表及重啟狀態（附 `Cache-Control: no-store`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `source` | Query | string | 否 | `"runtime"` | `"runtime"`（持久化叢集執行時覆蓋）或 `"file"`（啟動 `ov.conf`） |
| `account_id` | Query | string | 否 | `null` | 可選帳號 ID（僅 `source=file` 時用於填充 `overrides.account`） |

**請求示例**

```bash
curl -X GET "http://localhost:1933/api/v1/admin/configuration?source=runtime" \
  -H "X-API-Key: <root-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "settings": {
      "agent_evolution": {
        "enabled": true
      }
    }
  }
}
```

**返回欄位**：`source=runtime` 返回顯式叢集覆蓋 `settings`。`source=file` 返回 `content`、`models`、`form_readonly`（含 `$` 或 `%VAR%` 環境變數引用時為 `true`）、`revision`、`file_path`、`writable`、`restart_required`、`overrides`（`{cluster, account}`）及 `restart`（`{supported, instance_id, restarting, rolled_back}`）。讀取 `ov.conf` 失敗返回 `412 FAILED_PRECONDITION`。
**SDK**：僅 HTTP API。

### 更新叢集配置

`PATCH /api/v1/admin/configuration` · 許可權：`ROOT`

對叢集執行時 `settings` 執行三態更新（`source=runtime`），或在檔案模式（`source=file`）下預覽（`dry_run=true`）或儲存（`dry_run=false`）啟動檔案 `ov.conf`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `source` | Query | string | 否 | `"runtime"` | `"runtime"` 或 `"file"` |
| `dry_run` | Query | boolean | 否 | `false` | 校驗並預覽草稿而不落盤（需配合 `source=file` 與 `content`） |
| `settings` | Body | object | 否 | `{}` | 執行時更新內容（`source=runtime`），或 `source=file&dry_run=true` 時的模型表單修改 |
| `content` | Body | string | 否 | `null` | 完整 `ov.conf` 文本（`source=file` 必填；`source=runtime` 禁止） |
| `revision` | Body | string | 否 | `null` | 上次 `GET ...?source=file` 返回的 `revision`（檔案儲存必填） |

**請求示例**

```bash
curl -X PATCH http://localhost:1933/api/v1/admin/configuration \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-key>" \
  -d '{"settings": {"agent_evolution": {"enabled": true}}}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "settings": {
      "agent_evolution": {
        "enabled": true
      }
    }
  }
}
```

**返回欄位**：`source=runtime` 返回更新後的 `settings`。`source=file` 儲存返回 `{"revision": "...", "restart_required": true}`（`dry_run=true` 返回 `{"content", "models", "form_readonly"}`）並帶 `Cache-Control: no-store`。版本過期或配置非法返回 `400 INVALID_ARGUMENT`，正在重啟或檔案不可寫返回 `412 FAILED_PRECONDITION`。
**SDK**：僅 HTTP API。

### 查詢帳號配置

`GET /api/v1/admin/accounts/{account_id}/configuration` · 許可權：`ROOT`、`ADMIN`

讀取帳號顯式執行時 `settings` 與生效的 `agent_evolution.enabled` 開關；傳入可選 `path` 時額外計算該使用者路徑的有效 TTL 策略。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `path` | Query | string | 否 | `null` | 可選 TTL 根路徑 URI（`viking://user/{user_id}/...`）用於查詢生效 TTL |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/accounts/acme/configuration \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "settings": {
      "acl": {"enabled": true},
      "agent_evolution": {"enabled": false}
    }
  }
}
```

**返回欄位**：`account_id` 與 `settings`（`ADMIN` 響應自動過濾僅 `ROOT` 配置段：`vlm`、`query_planner`、`embedding`、`vectordb`、`parser_api`）。傳入 `path` 時附帶 `user_ttl`、`path` 與 `effective_policy`（天數或 `"disabled"`）。帳號不存在返回 `404 NOT_FOUND`。
**SDK**：僅 HTTP API。

### 更新帳號配置

`PATCH /api/v1/admin/accounts/{account_id}/configuration` · 許可權：`ROOT`、`ADMIN`

對帳號動態執行時 `settings` 執行三態更新。寫入前聯合校驗生效的 `embedding`/`vectordb` 組合；不自動遷移歷史向量，執行期異常絕不回退至其他帳號或叢集 VectorDB。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `settings` | Body | object | 是 | - | 針對上述帳號 `settings` 配置面的三態補丁 |

**請求示例**

```bash
curl -X PATCH http://localhost:1933/api/v1/admin/accounts/acme/configuration \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{
    "settings": {
      "acl": {"enabled": true},
      "agent_evolution": {"enabled": true}
    }
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "settings": {
      "acl": {"enabled": true},
      "agent_evolution": {"enabled": true}
    }
  }
}
```

**返回欄位**：`account_id` 與更新後的 `settings`（`ADMIN` 過濾僅 `ROOT` 段）。`ADMIN` 觸及僅 `ROOT` 段（含 `null`）返回 `403 PERMISSION_DENIED`，修改建立期 `vectordb` 或 `embedding` 模型身份欄位返回 `400 INVALID_ARGUMENT`。
**SDK**：僅 HTTP API。

### 測試草稿模型連通性

`POST /api/v1/admin/configuration/test-model` · 許可權：`ROOT`

探測草稿 `vlm` 或 `embedding` 憑據與端點連通性，不儲存也不釋出。始終返回 `Cache-Control: no-store`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `kind` | Body | string | 是 | - | `"vlm"` 或 `"embedding"` |
| `config` | Body | object | 是 | - | 待測草稿 provider 憑據/端點欄位 |
| `fallback` | Body | object | 否 | `{}` | 為省略的非敏感欄位提供預設值的現有生效配置 |
| `thinking` | Body | boolean | 否 | `null` | VLM 探測時的 thinking 模式覆蓋 |
| `mode` | Body | string | 否 | `"dense"` | Embedding 模式：`"dense"`、`"sparse"` 或 `"hybrid"` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/admin/configuration/test-model \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-key>" \
  -d '{
    "kind": "vlm",
    "config": {"provider": "openai", "api_key": "draft-key"},
    "fallback": {"model": "gpt-4.1"}
  }'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "ok": true,
    "ms": 120
  }
}
```

**返回欄位**：`ok`（布林）、成功時返回耗時 `ms`（毫秒），失敗時返回已脫敏的錯誤 `code`。
**SDK**：僅 HTTP API。

### 查詢 Agent Evolution 開關（已棄用）

`GET /api/v1/admin/agent-evolution` · 許可權：`ROOT`、`ADMIN`

已棄用相容端點，讀取生效的 Agent Evolution 開關（`ROOT` 作用於預設帳號，`ADMIN` 作用於本帳號）。請遷移至 `GET /api/v1/admin/accounts/{account_id}/configuration`。

**請求引數**：無。

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/agent-evolution \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "enabled": false,
    "account_id": "default"
  }
}
```

**返回欄位**：`enabled`（布林）與實際目標 `account_id`。
**SDK**：僅 HTTP API。

### 設定 Agent Evolution 開關（已棄用）

`PUT /api/v1/admin/agent-evolution` · 許可權：`ROOT`、`ADMIN`

已棄用相容端點，更新 Agent Evolution 開關。請遷移至 `PATCH /api/v1/admin/accounts/{account_id}/configuration`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `enabled` | Body | boolean | 是 | - | 開啟或關閉 Agent Evolution |

**請求示例**

```bash
curl -X PUT http://localhost:1933/api/v1/admin/agent-evolution \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{"enabled": true}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "enabled": true,
    "account_id": "default"
  }
}
```

**返回欄位**：更新後的 `enabled` 與 `account_id`。
**SDK**：僅 HTTP API。

### 查詢舊版帳號配置（已棄用）

`GET /api/v1/admin/accounts/{account_id}/settings` · 許可權：`ROOT`、`ADMIN`

已棄用相容端點，返回舊版 `agent_evolution` 與 `acl` 生效檢視及顯式覆蓋。請遷移至 `GET /api/v1/admin/accounts/{account_id}/configuration`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/accounts/acme/settings \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "settings": {
      "agent_evolution": {"enabled": true},
      "acl": {"enabled": false}
    },
    "overrides": {
      "agent_evolution": {"enabled": true}
    }
  }
}
```

**返回欄位**：`account_id`、生效 `settings`（`agent_evolution`、`acl`）及顯式 `overrides`。
**SDK**：僅 HTTP API。

### 更新舊版帳號配置（已棄用）

`PATCH /api/v1/admin/accounts/{account_id}/settings` · 許可權：`ROOT`、`ADMIN`

已棄用相容端點，更新舊版 `agent_evolution` 與 `acl` 開關（缺失或 `null` 不修改；空物件 `acl: {}` 表示 `enabled: false`）。請遷移至 `PATCH /api/v1/admin/accounts/{account_id}/configuration`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `agent_evolution` | Body | object | 否 | `null` | `{"enabled": bool}` |
| `acl` | Body | object | 否 | `null` | `{"enabled": bool}`（傳 `{}` 時預設為 `false`） |

**請求示例**

```bash
curl -X PATCH http://localhost:1933/api/v1/admin/accounts/acme/settings \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{"acl": {"enabled": true}}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "settings": {
      "agent_evolution": {"enabled": false},
      "acl": {"enabled": true}
    },
    "overrides": {
      "acl": {"enabled": true}
    }
  }
}
```

**返回欄位**：更新後的 `account_id`、生效 `settings` 與顯式 `overrides`。
**SDK**：僅 HTTP API。

### Studio 功能開關

Studio 透過 `GET /api/v1/studio/features` 讀取介面開關，任何已認證使用者都可呼叫。
ROOT 透過 `PATCH /api/v1/admin/studio/features` 修改開關，只需傳送要變更的項目。
開關儲存在 Cluster 執行時配置（`studio_features`）中，響應返回完整的生效值。
多數開關隱藏 Studio 頁面；`remoteResources` 隱藏新增資源時的遠端資源選項，並同時關閉只匯入遠端資源的定時同步（`watches`）。
`watches` 自身的儲存值會保留，重新開啟 `remoteResources` 後再次生效。
開關只影響 Studio，資源 API 仍接受遠端網址。

```http
GET /api/v1/studio/features
PATCH /api/v1/admin/studio/features
```

## 記憶模板

按帳號自定義記憶抽取說明與 `events` Markdown 正文渲染模板（`ROOT` 或本帳號 `ADMIN`）。其餘記憶型別與 schema 屬性始終鎖定為部署預設值。

| `memory_type` | 可編輯路徑 |
|---|---|
| `profile` | `description`、`fields.content.description` |
| `events` | `description`、`fields.event_name.description`、`fields.summary.description`、`content_template` |
| `preferences` | `description`、`fields.topic.description`、`fields.content.description` |
| `entities` | `description`、`fields.category.description`、`fields.name.description`、`fields.content.description` |

**上限與 Jinja 沙箱**：序列化 YAML `<= 1 MiB`；每條 `description` `<= 50,000` 個 Unicode 碼點；`content_template` `<= 64 KiB` UTF-8、`<= 2,048` 個 AST 節點、渲染輸出 `<= 1 MiB`。說明僅暴露 `language`；自定義 `events.content_template` 僅暴露 `event_name`、`goal`、`summary`、`ranges`、`no_conversation_source` 及只讀 `extract_context` 輔助方法（`get_event_content`、`get_resource_event_content`、`get_first_message_time_from_ranges`、`get_first_message_time_with_weekday_from_ranges`、`get_year`、`get_month`、`get_day`），受限 Jinja 支援 `if/elif/else`、`set`、非巢狀 `for`（`<= 32` 項）、`.upper()/.lower()/.strip()`、`| upper/lower/trim/default` 及 `defined/undefined/none/string` 測試。與部署預設 `content_template` 逐位元組一致時沿用部署渲染器。

### 列出記憶模板

`GET /api/v1/admin/accounts/{account_id}/memory-templates` · 許可權：`ROOT`、`ADMIN`

列出帳號下 4 類可編輯記憶模板的部署 `defaults` 與當前生效 `effective` 配置。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/accounts/acme/memory-templates \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "templates": [
      {
        "memory_type": "profile",
        "status": "system_default",
        "updated_at": null,
        "defaults": {
          "memory_type": "profile",
          "description": "User profile memory.",
          "fields": [{"name": "content", "type": "string", "description": "Durable user profile."}]
        },
        "effective": {
          "memory_type": "profile",
          "description": "User profile memory.",
          "fields": [{"name": "content", "type": "string", "description": "Durable user profile."}]
        }
      }
    ]
  }
}
```

**返回欄位**：`account_id` 與 `templates[]`（每項含 `memory_type`、`status`：`"system_default"` | `"custom"`、UTC `updated_at` 或 `null`、`defaults`、`effective`）。
**SDK**：僅 HTTP API。

### 查詢單個記憶模板

`GET /api/v1/admin/accounts/{account_id}/memory-templates/{memory_type}` · 許可權：`ROOT`、`ADMIN`

讀取單個可編輯記憶模板的部署 `defaults` 與生效 `effective` 配置。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `memory_type` | Path | string | 是 | - | `profile`、`events`、`preferences` 或 `entities` |

**請求示例**

```bash
curl -X GET http://localhost:1933/api/v1/admin/accounts/acme/memory-templates/profile \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "memory_type": "profile",
    "status": "system_default",
    "updated_at": null,
    "defaults": {
      "memory_type": "profile",
      "description": "User profile memory.",
      "fields": [{"name": "content", "type": "string", "description": "Durable user profile."}]
    },
    "effective": {
      "memory_type": "profile",
      "description": "User profile memory.",
      "fields": [{"name": "content", "type": "string", "description": "Durable user profile."}]
    }
  }
}
```

**返回欄位**：`account_id`、`memory_type`、`status`、`updated_at`、`defaults`、`effective`。不支援的 `memory_type` 返回 `400 INVALID_ARGUMENT`。
**SDK**：僅 HTTP API。

### 更新記憶模板

`PUT /api/v1/admin/accounts/{account_id}/memory-templates/{memory_type}` · 許可權：`ROOT`、`ADMIN`

釋出單個記憶模板的帳號級覆蓋。未傳項從**部署預設值**補齊（不繼承上次覆蓋）；需保留既有修改時，先 `GET` 取出 `effective` 編輯後再整體 `PUT`。新模板僅作用於後續開始的抽取，不重寫歷史記憶。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `memory_type` | Path | string | 是 | - | `profile`、`events`、`preferences` 或 `entities` |
| `description` | Body | string | 否 | 預設值 | 非空型別說明（`<= 50,000` 個 Unicode 碼點） |
| `fields` | Body | array | 否 | 預設值 | 按 `name` 匹配已有欄位並更新允許的 `description` |
| `content_template` | Body | string | 否 | 預設值 | Markdown Jinja 正文（僅 `events` 允許，`<= 64 KiB` UTF-8） |

**請求示例**

```bash
curl -X PUT http://localhost:1933/api/v1/admin/accounts/acme/memory-templates/profile \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-or-admin-key>" \
  -d '{"description": "只記住業務相關事實，用簡潔的中文描述。"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "memory_type": "profile",
    "status": "custom",
    "updated_at": "2026-10-20T03:00:00+00:00",
    "defaults": {
      "memory_type": "profile",
      "description": "User profile memory.",
      "fields": [{"name": "content", "type": "string", "description": "Durable user profile."}]
    },
    "effective": {
      "memory_type": "profile",
      "description": "只記住業務相關事實，用簡潔的中文描述。",
      "fields": [{"name": "content", "type": "string", "description": "Durable user profile."}]
    }
  }
}
```

**返回欄位**：已釋出模板狀態（`status: "custom"` 與 UTC `updated_at`；補齊後若與部署預設值完全一致則自動移除覆蓋並返回 `status: "system_default"`、`updated_at: null`）。修改鎖定項、未知鍵或非法 Jinja 返回 `400 INVALID_ARGUMENT` 及 `error.details`（`field`、`reason`、`line`）。
**SDK**：僅 HTTP API。

### 重置記憶模板

`DELETE /api/v1/admin/accounts/{account_id}/memory-templates/{memory_type}` · 許可權：`ROOT`、`ADMIN`

冪等移除帳號對單個記憶模板的覆蓋並恢復部署預設值，不重寫歷史記憶。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Path | string | 是 | - | 帳號 ID（`ADMIN` 僅限本帳號） |
| `memory_type` | Path | string | 是 | - | `profile`、`events`、`preferences` 或 `entities` |

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/admin/accounts/acme/memory-templates/profile \
  -H "X-API-Key: <root-or-admin-key>"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "account_id": "acme",
    "memory_type": "profile",
    "status": "system_default",
    "updated_at": null,
    "defaults": {
      "memory_type": "profile",
      "description": "User profile memory.",
      "fields": [{"name": "content", "type": "string", "description": "Durable user profile."}]
    },
    "effective": {
      "memory_type": "profile",
      "description": "User profile memory.",
      "fields": [{"name": "content", "type": "string", "description": "Durable user profile."}]
    }
  }
}
```

**返回欄位**：恢復後的模板狀態（`status: "system_default"`、`updated_at: null`、`effective` 與 `defaults` 一致）。
**SDK**：僅 HTTP API。

## 系統管理與指標清單

### 重啟服務端

`POST /api/v1/admin/restart` · 許可權：`ROOT`

校驗已儲存的 `ov.conf` 版本後，請求平滑重啟單 worker `openviking-server` CLI 程序。返回 HTTP `202 Accepted` 並帶 `Cache-Control: no-store`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `revision` | Body | string | 是 | - | 由 `GET` 或 `PATCH /api/v1/admin/configuration?source=file` 返回的非空 `revision` |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/admin/restart \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <root-key>" \
  -d '{"revision": "<saved-file-revision>"}'
```

**返回示例**（`202 Accepted`）

```json
{
  "status": "ok",
  "result": {
    "supported": true,
    "instance_id": "srv-01",
    "restarting": true,
    "rolled_back": false
  }
}
```

**返回欄位**：`supported`、`instance_id`、`restarting` 與 `rolled_back`。輪詢 `GET /api/v1/admin/configuration?source=file` 直至 `instance_id` 變化且 `restarting` 為 `false`。新程序啟動失敗自動回滾到上次可執行配置一次（`rolled_back: true`）。非單 worker CLI 啟動模式或檔案不可讀返回 `412 FAILED_PRECONDITION`，版本過期或配置非法返回 `400 INVALID_ARGUMENT`。詳見[服務端配置](../config/server.md)。
**SDK**：僅 HTTP API。

### 匯出指標清單

`GET /api/v1/admin/metric-inventory` · 許可權：`ROOT`

流式匯出 `application/x-ndjson` 離線後設資料清單，包含帳號作用域、使用者標識/角色及檔案/技能/向量後設資料，不含正文、向量值與憑據。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `account_id` | Query | string | 否 | `null` | 精確帳號 ID；省略掃描全部已註冊帳號 |
| `page_size` | Query | integer | 否 | `500` | 內部掃描批大小（`1`–`1000`，不限制總匯出行數） |

**請求示例**

```bash
curl --no-buffer "http://localhost:1933/api/v1/admin/metric-inventory?account_id=acme&page_size=500" \
  -H "X-API-Key: <root-key>"
```

**返回示例**（`application/x-ndjson` — 以下為末尾標記行）

```json
{
  "event_name": "inventory_batch_end",
  "status": "complete",
  "row_count": 42,
  "scan_started_at": 1794268800000,
  "scan_finished_at": 1794268800010,
  "consistency": "scan_window"
}
```

**返回欄位**：每行輸出一個 JSON 物件（不使用標準 `status`/`result` 包裝），`event_name` 依次為 `inventory_scope`、`inventory_user`、`inventory_file`、`inventory_skill`、`inventory_vector_record`，末尾以 `inventory_batch_end` 結束（含 `status`：`"complete"` | `"failed"`、`row_count`、`scan_started_at`、`scan_finished_at` 與 `consistency: "scan_window"`，失敗時省略 `consistency`）。匯出反映掃描時間視窗而非原子快照，消費方須確認末尾 `status: "complete"` 後再替換本地清單。
**SDK**：僅 HTTP API。

### 預留遷移端點

`POST /api/v1/admin/migrate` · 許可權：`ROOT`

為後續遷移功能預留的佔位端點。當前始終拒絕請求，不建立任務也不修改資料。

**請求引數**：無。

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/admin/migrate \
  -H "X-API-Key: <root-key>"
```

**返回示例**（`400 Bad Request`）

```json
{
  "status": "error",
  "error": {
    "code": "INVALID_ARGUMENT",
    "message": "Data migration is not currently supported."
  }
}
```

**返回欄位**：標準錯誤響應（`ROOT` 返回 `400 INVALID_ARGUMENT`，未認證返回 `401`，非 `ROOT` 返回 `403`）。
**SDK**：僅 HTTP API。

## 相關文件

- [HTTP API 與 SDK 約定](overview.md)
- [ACL API](acl.md)
- [隱私配置 API](privacy.md)
- [服務端配置](../config/server.md)
- [CLI 命令參考](../cli/ov.md)
- [認證與多租戶](../../operate/security/authentication.md)
