# 認證

選擇認證模式後，配置服務端身份來源，再用對應憑證連線客戶端。大多數部署推薦使用 API Key 模式；配置非空 root key 後，未指定認證模式時會自動選擇 API Key。

## 選擇認證模式

| 認證模式 | 是什麼？ | 適合誰？ |
|---------|----------|---------|
| **API Key** | OpenViking 自己管理使用者和金鑰 | 小團隊、獨立部署 |
| **OIDC** | 對接企業單點登入（Okta/Auth0/Keycloak/Azure AD 等） | 企業 SSO 整合 |
| **LDAP** | 對接企業使用者目錄（Windows AD/OpenLDAP） | 已有企業目錄服務 |
| **Trusted** | 上游閘道器/反向代理斷言身份 | 部署在受信任內網/閘道器後 |
| **Dev** | 無認證，僅本地開發 | 本地開發，不接入公網 |

### 決策樹

已有單點登入服務選 OIDC，已有企業目錄選 LDAP；由閘道器驗證並注入身份時選 Trusted。沒有這些上游服務時，使用 API Key 管理帳號和憑證。

未顯式設定 `auth_mode` 時，有非空 `root_api_key` 會選用 `api_key`，未配置則選用 `dev`。空字串 `root_api_key` 無效。

---

## 快速開始

### 方案一：API Key

配置 `root_api_key`，啟動後用它建立 account 和首個管理員。日常資料操作使用返回的 user/admin key。

```json
{
  "server": {
    "auth_mode": "api_key",
    "root_api_key": "your-secret-root-key-here"
  }
}
```

啟動伺服器：
```bash
openviking-server
```

用 API 管理使用者：
```bash
# 建立帳號 + 管理員
curl -X POST http://localhost:1933/api/v1/admin/accounts \
  -H "X-API-Key: your-secret-root-key-here" \
  -H "Content-Type: application/json" \
  -d '{"account_id": "my-team", "admin_user_id": "alice"}'
```

建立帳號後，儲存響應中的 `user_key`，將它用於 CLI、SDK 和資料 API。root key 不用於租戶資料讀寫。

User key 採用三段式格式 `base64url(account).base64url(user).base64url(secret)`。服務端只接受該格式；裸金鑰或其他格式一律以 `401 Invalid API key` 拒絕。

### 方案二：OIDC（企業 SSO）

OIDC 和 LDAP 需要可選認證依賴。在執行服務端的 Python 環境中安裝：

```bash
uv pip install "openviking[auth]"
```

**最小配置（不需要 mapping）：**

```json
{
  "server": {
    "auth_mode": "oidc",
    "oidc": {
      "issuer": "https://your-company.okta.com",
      "audience": "openviking"
    }
  }
}
```

預設自動使用：
- `account_id` → 所有使用者在同一組織（"default"）
- `user_id` → 使用 OIDC 標準欄位 `sub`
- `role` → 預設為 `user`

預設對映要求 `sub` 符合 OpenViking 的 ID 規則。Auth0 等提供方的 `sub` 包含 `|` 時，需要顯式配置專用身份欄位，見下方 [身份校驗與特殊字元](#身份校驗與特殊字元)。

啟動後用有效的 OIDC token 請求資料介面，驗證身份對映和訪問許可權；匿名 `/health` 成功只證明服務可訪問。

**進階配置（需要隔離團隊時）：**
參考下方 [Identity Mapping](#identity-mapping-是什麼) 和進階 Mapping 示例。

### 方案三：LDAP（企業目錄）

**最小配置（搜尋繫結模式）：**

```json
{
  "server": {
    "auth_mode": "ldap",
    "ldap": {
      "host": "ldap.your-company.com",
      "port": 636,
      "use_ssl": true,
      "bind_dn": "cn=openviking,dc=your-company,dc=com",
      "bind_password": "${LDAP_PASSWORD}",
      "base_dn": "dc=your-company,dc=com",
      "user_search_filter": "(uid=%s)"
    }
  }
}
```

預設自動使用：
- `account_id` → 所有使用者在同一組織（"default"）
- `user_id` → 使用 LDAP 字段 `uid`
- `role` → 預設為 `user`

---

## 身份與對映

### OIDC 是什麼？

OIDC (OpenID Connect) 是業界標準的單點登入協議。

| 術語 | 說明 |
|------|------|
| **Issuer** | OIDC 提供商的 URL（如 `https://your-company.okta.com`） |
| **Claims** | Token 裡包含的使用者資訊（如 `sub` = 使用者ID，`email` = 郵箱） |
| **JWKS** | 用於驗證 Token 簽名的金鑰集（自動從 Issuer 發現） |
| **Audience** | 可選，驗證 Token 是發給誰的 |

### LDAP 是什麼？

LDAP (Lightweight Directory Access Protocol) 是企業使用者目錄的標準協議。

| 術語 | 說明 |
|------|------|
| **DN** | 唯一標識物件的路徑（如 `uid=alice,ou=users,dc=example,dc=com`） |
| **Base DN** | 搜尋使用者的根節點（如 `dc=example,dc=com`） |
| **Bind DN** | 連線 LDAP 用的服務帳號 |
| **Attribute** | 使用者屬性（如 `uid`, `email`, `memberOf`） |

### Identity Mapping 是什麼？

簡單說：**把外部身份源的欄位對映到 OpenViking 的身份上。**

```
外部身份源       →       Mapping 規則       →       OpenViking 身份
─────────────────────────────────────────────────────────────────────
OIDC Claims: {
  "sub": "user123",          →      claim="sub"        →  user_id = "user123"
  "department": "eng",       →      claim="department" →  account_id = "eng"
  "role": "admin"            →      mapping={"admin":"admin"} → role = "admin"
}
```

支持的模式：
- **Organization**：所有使用者在同一組織（預設）
- **Team**：按部門/團隊隔離（從外部欄位提取）

---

## 完整配置參考

### OIDC 完整配置

`issuer` 必須與身份提供方簽發的令牌中的 `iss` 完全一致，包括末尾的 `/`。

```json
{
  "server": {
    "auth_mode": "oidc",
    "oidc": {
      "issuer": "https://your-company.okta.com",
      "client_id": "0oabc123def456",
      "client_secret": "${OIDC_CLIENT_SECRET}",
      "audience": "openviking",
      "jwks_uri": "https://your-company.okta.com/oauth2/v1/keys",
      "token_location": "header",
      "token_header_name": "Authorization",
      "token_header_prefix": "Bearer ",
      "identity": {
        "account_id": {
          "mode": "organization",
          "source": "claim",
          "claim": "tenant_id",
          "prefix": "org-",
          "fallback": "default-org"
        },
        "user_id": {
          "source": "claim",
          "claim": "sub",
          "prefix": "user-"
        },
        "role": {
          "source": "claim",
          "claim": "role",
          "mapping": {
            "administrator": "admin",
            "developer": "user",
            "viewer": "user"
          },
          "default": "user"
        }
      }
    }
  }
}
```

### 身份校驗與特殊字元

OIDC 按管理員配置完成對映後，原樣校驗 `account_id` 和 `user_id`，不再自動替換字元。ID 不能為空，只能包含英文字母、數字、`_`、`.`、`@` 和 `-`，不能是 `.` 或 `..`，且最多包含一個 `@`；`account_id` 還不能以 `_` 開頭。不符合規則時返回 HTTP 401（`UNAUTHENTICATED`），錯誤資訊指出身份對映失敗。

例如預設對映下，`sub=alice_prod` 仍是使用者 `alice_prod`；`sub=alice|prod` 會被拒絕，不會再改成 `alice_prod`。

Auth0 的 `auth0|123` 等編號不能直接作為 OpenViking 使用者 ID。部署管理員可以讓公司登入系統提供另一個符合規則的使用者編號，再告訴 OpenViking 讀取哪個欄位。下面以使用者張三為例。

**先配置登入系統。** 給張三分配穩定、唯一的編號 `u_1001`，並讓登入系統在簽發登入憑證（Token）時帶上它。憑證中的相關內容如下：

```json
{
  "sub": "auth0|123",
  "openviking_user_id": "u_1001"
}
```

這裡的 `openviking_user_id` 是示例欄位名，`u_1001` 是張三的使用者編號；其他使用者應有各自不同的編號。

**再配置 OpenViking。** 在 `ov.conf` 中將 `server.oidc.identity.user_id` 配置為：

```json
{
  "source": "claim",
  "claim": "openviking_user_id"
}
```

`source: claim` 表示從登入憑證中取值，`claim: openviking_user_id` 表示讀取名為 `openviking_user_id` 的欄位。實際欄位名以登入系統簽發的內容為準，兩邊必須一致；只改 `ov.conf` 不會生成該欄位，欄位缺失時認證失敗。

張三登入後，客戶端把憑證原樣交給 OpenViking。OpenViking 驗證簽名，再讀出 `u_1001`，以使用者 `u_1001` 的身份處理請求。客戶端不能修改簽名欄位，也不能通過請求頭另選身份。

選用的使用者欄位不能由普通使用者自行修改，管理員須保證它在對應 OpenViking 帳戶內穩定且唯一。服務端只校驗 ID 格式，不檢查自定義對映是否唯一；小寫轉換、正則擷取或共用使用者 fallback 都可能把不同使用者合併。帳戶對映可以有意將多個使用者分到同一帳戶，但不能合併本應隔離的租戶。

**升級影響：** 已移除將不支援的字元自動替換為 `_` 的行為。原本合法的 ID 和資料路徑保持不變；依賴自動替換的使用者，需要管理員核驗資料歸屬後，再將專用欄位對映到原本的本地 ID。改變對映後的 ID 會改變資料名稱空間，OpenViking 不會自動重新命名或遷移舊資料。

### LDAP 完整配置

```json
{
  "server": {
    "auth_mode": "ldap",
    "ldap": {
      "host": "ldap.your-company.com",
      "port": 636,
      "use_ssl": true,
      "use_starttls": false,
      "bind_dn": "cn=openviking,dc=your-company,dc=com",
      "bind_password": "${LDAP_PASSWORD}",
      "base_dn": "dc=your-company,dc=com",
      "user_search_filter": "(uid=%s)",
      "user_search_base": "ou=users,dc=your-company,dc=com",
      "username_attribute": "uid",
      "email_attribute": "mail",
      "name_attribute": "cn",
      "user_dn_pattern": "uid=%s,ou=users,dc=your-company,dc=com",
      "identity": {
        "account_id": {
          "mode": "team",
          "source": "dn_attribute",
          "attribute": "ou",
          "prefix": "team-",
          "fallback": "default"
        },
        "user_id": {
          "source": "attribute",
          "attribute": "uid",
          "normalize": "lowercase"
        },
        "role": {
          "source": "group_membership",
          "group_mapping": {
            "cn=openviking-admins,ou=groups,dc=your-company,dc=com": "admin",
            "cn=openviking-users,ou=groups,dc=your-company,dc=com": "user"
          },
          "default": "user"
        }
      }
    }
  }
}
```

### 進階 Mapping 示例

#### 1. 正則提取

從郵箱裡提取使用者名稱：
```json
{
  "user_id": {
    "source": "claim",
    "claim": "email",
    "regex": "^([^@]+)@",
    "regex_group": 1
  }
}
```
輸入：`alice@example.com` → 輸出：`alice`

#### 2. 多字段回退

嘗試多個欄位，第一個有值的生效：
```json
{
  "user_id": {
    "source": "claim",
    "claims": ["username", "email", "sub"]
  }
}
```

使用者欄位全部缺失時應拒絕認證，不要回退到共用的 `guest` 使用者。管理員仍須保證不同來源的欄位值不會把不同使用者對映到同一身份。

#### 3. 組合欄位

把 Tenant ID 和 Department 拼起來：
```json
{
  "account_id": {
    "source": "composite",
    "parts": [
      {"source": "claim", "claim": "tenant_id"},
      {"literal": "-"},
      {"source": "claim", "claim": "department"}
    ]
  }
}
```
輸入：`tenant_id="acme"`, `department="eng"` → 輸出：`acme-eng`

---

## 故障排除

### OIDC 常見問題

#### 問題 1：「找不到 issuer」

```
❌ oidc_issuer_configured: Issuer is not configured
```

**解決方法：**
- 檢查 URL 是否有協議（`https://`）
- 確認 URL 是否可以訪問：
  ```bash
  curl https://your-company.okta.com/.well-known/openid-configuration
  ```

#### 問題 2：「無法獲取 JWKS」

```
⚠️ oidc_jwks_accessible: Failed to fetch JWKS: ...
```

**解決方法：**
- 檢查網路連線
- 可能是防火牆問題，嘗試手動配置 `jwks_uri`

#### 問題 3：「Token 驗證失敗」

**診斷步驟：**
1. 檢查 Token 格式是否正確
2. 檢視日誌，確認 `iss` 匹配配置
3. 如果是過期 Token，這是正常的，需要重新登入

---

### LDAP 常見問題

#### 問題 1：「無法連線 LDAP」

```
⚠️ ldap_connection: Failed to connect to LDAP: Connect timeout
```

**解決方法：**
- 檢查伺服器地址和埠
- 確認 `use_ssl` 設定正確：
  - LDAPS (SSL) 通常端口 636
  - 普通 LDAP 通常端口 389
  - 可以用 `ldapsearch` 測試：
    ```bash
    ldapsearch -x -H ldaps://ldap.your-company.com:636 -b "dc=your-company,dc=com"
    ```

#### 問題 2：「Bind 失敗」

```
⚠️ ldap_connection: Bind failed: Invalid credentials
```

**解決方法：**
- 檢查 `bind_dn` 和 `bind_password`
- 確認 Bind 帳號在 LDAP 中存在

#### 問題 3：「找不到使用者」

```
❌ 搜尋結果為空
```

**解決方法：**
- 檢查 `user_search_filter` 是否正確
- 檢查 `base_dn` 是否正確
- 嘗試用 `ldapsearch` 手動測試：
  ```bash
  ldapsearch -x -H ldaps://ldap.your-company.com:636 -D "cn=openviking,dc=your-company,dc=com" -W -b "dc=your-company,dc=com" "(uid=alice)"
  ```

---

### 通用除錯技巧

1. **啟用 Debug 日誌**（啟動時看到更多細節）
2. **先看健康檢查**（啟動時自動執行）
3. **檢查配置格式**（JSON 是否有效）
4. **檢視日誌**（重點看錯誤資訊前面的內容）

---

## 自定義認證外掛

需要接入其他身份源時，可以實現並註冊自定義認證外掛。

服務端採用外掛化認證架構。每種 `auth_mode` 對應一個 `AuthPlugin` 實現。內建外掛（`dev`, `api_key`, `trusted`, `oidc`, `ldap`）會自動註冊；第三方外掛可通過繼承 `AuthPlugin` 並在啟動前註冊來擴充。

### 插件接口（`openviking.server.auth.plugin.AuthPlugin`）

| 方法 | 用途 |
|------|------|
| `resolve_identity(request, api_key, x_openviking_account, x_openviking_user)` | 將憑據解析為 `ResolvedIdentity` |
| `validate_config(config)` | 在啟動時校驗 `ServerConfig`；遇到致命錯誤應呼叫 `sys.exit(1)` |
| `initialize(app, service, config)` | 在 `app.state` 上初始化執行時狀態（如 `APIKeyManager`） |
| `get_request_context_checks(path, identity)` | 可選的認證後路徑/身份檢查 |
| `can_skip_api_key_for_bot_proxy()` | Bot 代理是否可以跳過 API Key 校驗（如 `dev` 模式） |

### 註冊自定義外掛示例

```python
from openviking.server.auth.plugin import AuthPlugin
from openviking.server.auth.registry import register_auth_plugin
from openviking.server.identity import ResolvedIdentity, Role

@register_auth_plugin
class CustomAuthPlugin(AuthPlugin):
    auth_mode = "custom"

    async def resolve_identity(self, request, *, api_key=None, x_openviking_account=None, x_openviking_user=None):
        # 自定義認證邏輯...
        return ResolvedIdentity(role=Role.USER, account_id="...", user_id="...")

    def validate_config(self, config):
        pass

    async def initialize(self, app, service, config):
        pass
```

然後在 `ov.conf` 中設定 `server.auth_mode = "custom"`。

### 自定義角色

內建的 `Role` 類支援動態註冊自定義角色，並通過顯式允許表維護 token 降權檢查：

```python
from openviking.server.identity import Role

# 該角色只接受自身角色的 token
Role.register("reviewer")

# 若自定義角色需要接受更低角色的 token，顯式宣告允許範圍
Role.register("operator", allowed_token_roles={Role.ADMIN, Role.USER})
```

已註冊的角色始終可以攜帶自身角色的 token；`allowed_token_roles` 只用於擴大允許範圍。降權檢查使用允許表，不再比較數值 rank，因此不會繼承 ADMIN 的介面許可權。`require_role()` 和 `require_auth_role()` 按角色名檢查，路由需要明確允許該自定義角色。`rank` 引數僅為相容舊呼叫而保留，已不再參與授權判斷。

---

## Gateway JWT 宣告橋接（MCP）

MCP 客戶端位於已驗證 JWT 的 gateway 之後時，`api_key` 模式可直接從該 JWT 的宣告（claim）取得 account 與 user，而不需要個人 API Key。個人 API Key、OAuth 與 Studio 照常運作；在設定的路徑上，JWT 優先（見下文）。

> **安全提醒：** 服務端讀取宣告時**不驗證 JWT 簽章**。僅在以下條件全部成立時啟用：(1) gateway 驗證每個 JWT（簽章與 `exp`）；(2) gateway 依自身紀錄設定 account 與 user 宣告，絕不採用客戶端輸入；(3) 服務端只能經由 gateway 存取。任何能直接連到服務端的人，都能在設定的路徑上任意指定 account 與 user。

```json
{
  "server": {
    "auth_mode": "api_key",
    "root_api_key": "your-secret-root-key",
    "jwt_claim_bridge": {
      "enabled": true,
      "token_header": "Authorization",
      "token_prefix": "Bearer ",
      "paths": ["/mcp"],
      "identity": {
        "account_id": { "source": "claim", "claim": "tenant_id" },
        "user_id": { "source": "claim", "claim": "sub" }
      }
    }
  }
}
```

| 欄位 | 預設值 | 說明 |
|------|--------|------|
| `enabled` | `false` | 啟用橋接 |
| `token_header` | `Authorization` | 攜帶 JWT 的 header |
| `token_prefix` | `"Bearer "` | 從 header 值移除的前綴；原始 token 用 `""` |
| `paths` | `["/mcp"]` | 接受 JWT 宣告的路徑（含子路徑）。若服務端設定了 root path，會先移除再比對。 |
| `identity.account_id` | —（必填） | `{ "claim": "<名稱>" }`：攜帶 account ID 的宣告 |
| `identity.user_id` | `{ "claim": "sub" }` | 攜帶 user ID 的宣告 |

每個對映只接受 `claim`、可選的 `"source": "claim"`，以及可選的 `"normalize": "lowercase"`。與 OIDC identity mapping 不同，`fallback`、`regex`、`mapping`、`prefix`、`composite` 與固定值都會在啟動時被拒絕：它們都可能讓缺少預期宣告的 token 對映到某個既有使用者。`jwt_claim_bridge` 中的未知欄位同樣會被拒絕。

請求處理方式：

1. 在設定的路徑上，若 header 值的第一段可解碼為 JSON 格式的 JWT header，就視為 JWT；其他值（包括 OpenViking API Key 或 OAuth access token）走一般認證。
2. Token header 只能出現一次；帶有多份的請求會被拒絕，避免 gateway 以附加而非取代的方式轉發時被繞過。
3. JWT 必須指定簽章 `alg`（不可為 `none`），並帶有有限且尚未過期的數值 `exp`。不提供時鐘誤差容忍。
4. 兩個宣告都必須是非空字串且為合法識別碼；不合法的值直接拒絕，不會改寫。
5. 使用者必須已存在（在 Studio 或透過 Admin API 建立），且不在刪除中。未知的 account 或 user 會被拒絕。
6. 呼叫者一律取得 `USER` 角色，即使已註冊的使用者是 `ADMIN`。Group 與 ACL 照常從帳號儲存取得。`X-OpenViking-Account` / `X-OpenViking-User` header 會被忽略。

在設定的路徑上，JWT 優先於 `X-API-Key`。若 JWT 無法使用（過期、未知使用者等），即使請求同時帶有合法 API Key 也會被拒絕；不會回退。

注意事項：

- 在 `/mcp` 上，被拒絕的請求仍可進行匿名 MCP discovery（`initialize`、`tools/list`）；每個工具呼叫都回傳 `401`。啟用 OAuth 時，該 `401` 會帶有 OAuth discovery header，部分客戶端可能因此提示 OAuth 登入。
- 輪換或撤銷使用者的 API Key 不會阻擋 JWT 存取；請刪除該使用者，或在 gateway 封鎖。
- JWT 不是 OpenViking 憑證，因此不會被儲存或轉發。需要 OpenViking API Key 的功能會提示需要金鑰：Scheduled Compile、Connector 匯入（例如透過 MCP `add_resource`）與 Connector 憑證解析。
- `GLOBAL` 角色的使用者無法使用橋接。
- 橋接只在 `api_key` 模式下運作；其他模式會阻止啟動。

---

## 內建認證模式詳情

### Trusted 模式

Trusted 模式只管理使用者身份和角色。建立帳號（包括首個管理員）和建立使用者都不生成個人金鑰、雜湊或金鑰索引；重置個人金鑰返回 HTTP 412（`FAILED_PRECONDITION`）。Studio 可選擇沒有個人金鑰的使用者；Bot 使用部署配置的 root key 認證，並單獨傳遞使用者身份。已有個人金鑰不會被自動刪除，也不用於 trusted 認證。

trusted 模式的普通資料面請求無需預先註冊 user 或建立 user API Key。服務端會非同步批次註冊
該 account/user，使其最終出現在既有 account/user 管理介面中（預設五分鐘刷盤）。註冊不會
建立 user API Key，也不會修改 group 或已有 user 的角色。設定
`server.trusted_identity_flush_interval_seconds` 為 `0` 可完全關閉註冊能力；
`/api/v1/admin/*` 請求不會被註冊。

```bash
# 建立工作區 + 首個 admin
curl -X POST http://localhost:1933/api/v1/admin/accounts \
  -H "X-API-Key: your-secret-root-key-here" \
  -H "Content-Type: application/json" \
  -d '{"account_id": "acme", "admin_user_id": "alice"}'
# 返回: {"result": {"account_id": "acme", "admin_user_id": "alice", "user_key": "..."}}

# 註冊普通使用者（ROOT 或 ADMIN 均可）
curl -X POST http://localhost:1933/api/v1/admin/accounts/acme/users \
  -H "X-API-Key: your-secret-root-key-here" \
  -H "Content-Type: application/json" \
  -d '{"user_id": "bob", "role": "user"}'
# 返回: {"result": {"account_id": "acme", "user_id": "bob", "user_key": "..."}}
```

ACL 使用者組是例外：組和成員通過 [Admin API](../api/08-admin.md#使用者組) 維護，成員必須是當前 account 已註冊的使用者。客戶端不能通過 header 或 token claim 宣告組；服務端認證使用者後查詢組登錄檔，並把結果寫入本次請求的 `RequestContext.group_ids`。

受信部署也可以通過受信閘道器呼叫 Admin API，目前支援兩種方式：

- 攜帶受信部署自身的 `root_api_key`。對於 `/api/v1/admin/*`，服務端校驗該 key 後會將請求視為 ROOT。
- 如果 Admin 路由指向具體 account/user，也可以同時攜帶 `X-OpenViking-Account` + `X-OpenViking-User`。這些 header 必須與目標 URL 匹配，並會保留為請求身份；授權仍來自受信 `root_api_key`。

角色更新 API 僅用於身份管理變更操作，支援在 USER 與 ADMIN 之間切換，包括提升和降級。ROOT 可操作任意帳戶，ADMIN 僅限本帳戶。Trusted Admin API 的管理許可權來自已校驗的部署 root key，無需也不支援建立 ROOT 使用者。GLOBAL 身份只能由 ROOT 建立、銷燬、輪換和修改；任何身份（包括 ROOT）都不能將現有角色與 GLOBAL 相互轉換，需要銷燬後重建。ADMIN 和 USER 只能感知其存在，不能將其作為角色變更、金鑰輪換或使用者組操作的目標。

配置了 root key 的 Trusted 部署可直接呼叫上面的 Admin API，無需先切換到 API Key 模式或註冊閘道器管理員。

## 客戶端使用

OpenViking 支援兩種方式傳遞 API Key：

**X-API-Key 請求頭**

```bash
curl http://localhost:1933/api/v1/fs/ls?uri=viking:// \
  -H "X-API-Key: <user-key>"
```

**Authorization: Bearer 請求頭**

```bash
curl http://localhost:1933/api/v1/fs/ls?uri=viking:// \
  -H "Authorization: Bearer <user-key>"
```

**Python SDK（HTTP）**

```python
import openviking_sdk as ov

client = ov.SyncHTTPClient(
    url="http://localhost:1933",
    api_key="<user-key>",
)
```

**CLI（通過 ovcli.conf）**

```json
{
  "url": "http://localhost:1933",
  "api_key": "<user-key>"
}
```

API Key 模式下，服務端從 user/admin key 解析 account 和 user，不接受用身份請求頭切換使用者。Trusted 模式下的資料請求需要明確提供 account 和 user。

**CLI 請求**

```bash
ov ls viking://
```

### 使用 --sudo 和 Root API Key

CLI 支援在 `ovcli.conf` 中同時配置 `api_key`（用於普通使用者操作）和 `root_api_key`（用於管理員操作）：

```json
{
  "url": "http://localhost:1933",
  "api_key": "<user-key>",
  "root_api_key": "<root-key>"
}
```

當需要執行管理員命令（`admin`、`system`、`reindex`）時，使用 `--sudo` 標誌提升許可權：

```bash
# 列出所有帳戶（需要 root 許可權）
ov --sudo admin list-accounts

# 重新索引內容
ov --sudo reindex viking://

# 系統命令
ov --sudo system status
```

`--sudo` 標誌：
- 僅適用於管理員命令：`admin`、`system`、`reindex`
- 用於非管理員命令時會報錯
- `ovcli.conf` 中未配置 `root_api_key` 時會報錯
- 請求時使用 `root_api_key` 替代 `api_key`

### 租戶資料訪問

租戶級資料 API（如 `ls`、`find`、resources、sessions 等）在 `api_key`
模式下必須使用綁定了 account/user 的 key。這個 key 可以是 `USER` key，也可以是
`ADMIN` key；`ADMIN` key 會以它自己的 user 身份訪問資料，不能通過
`X-OpenViking-Account` / `X-OpenViking-User` 切換身份。

ACL 檢查還會使用服務端解析的 account 內使用者組。成員變更從下一次請求生效，不需要簽發新 API Key，也不會修改資源 ACL。

`ROOT` key 沒有繫結租戶 user，因此在 `api_key` 模式下不能訪問租戶級資料 API。
如果部署需要由上游閘道器斷言 `account` / `user`，請使用 `trusted` 模式，而不是在
root key 請求上攜帶身份 header。

**ovcli.conf**

```json
{
  "url": "http://localhost:1933",
  "auth_mode": "trusted",
  "api_key": "your-trusted-server-key",
  "account": "acme",
  "user": "alice"
}
```

## Trusted 模式

Trusted 模式使用 root API key 驗證上游，再從每個請求顯式攜帶的身份請求頭解析使用者，不查詢 user key：

```json
{
  "server": {
    "auth_mode": "trusted",
    "root_api_key": "your-secret-root-key",
    "host": "127.0.0.1"
  }
}
```

`server.root_api_key` 缺失、為空或僅含空白時拒絕啟動，localhost 也不例外。資料請求必須提供 `X-OpenViking-Account`、`X-OpenViking-User` 和匹配的 API Key，以驗證上游閘道器。匿名 `/health` 存活探測仍可使用。

角色預設從已註冊使用者查詢，未註冊時為 USER。配置並驗證 root key 後，上游可用 `X-OpenViking-Role: user` 或 `admin` 斷言角色，不接受 `root`。Admin API 的 ROOT 授權來自部署 root key。

### Dev 模式

當 `auth_mode = "dev"`（或未配置 `root_api_key` 時自動推導）時，認證停用，請求使用 ROOT 身份；未提供身份請求頭時，account 和 user 均為 `default`。Dev 模式只允許監聽 `127.0.0.1`、`localhost` 或 `::1`，監聽其他地址會拒絕啟動。

```json
{
  "server": {
    "host": "127.0.0.1"
  }
}
```

> 預設 `host` 為 `127.0.0.1`。監聽網路地址前，選擇並配置 API Key、OIDC、LDAP 或受保護的 Trusted 部署。

---

## CLI 配置 LDAP 認證

OpenViking CLI (`ov`) 支援通過 LDAP 進行認證。配置完成後，所有 CLI 命令會自動使用 LDAP 憑據。

### 配置方式

#### 1. 配置檔案方式（推薦）

編輯 `~/.openviking/ovcli.conf` 檔案，新增 LDAP 認證配置：

```json
{
    "url": "http://localhost:1933",
    "auth_mode": "ldap",
    "ldap_username": "alice",
    "ldap_password": "your-ldap-password"
}
```

**配置項說明：**

| 配置項 | 必需 | 說明 |
|--------|------|------|
| `url` | 是 | OpenViking 伺服器地址 |
| `auth_mode` | 是 | 認證模式，設定為 `"ldap"` 啟用 LDAP |
| `ldap_username` | 是 | LDAP 使用者名稱（UID） |
| `ldap_password` | 是 | LDAP 密碼；缺少此欄位時 CLI 不傳送 Basic Auth |

#### 2. 混合配置

用 `OPENVIKING_CLI_CONFIG_FILE` 選擇另一份完整配置檔案。`ov` 不讀取 `OPENVIKING_URL` 或 `OPENVIKING_ACCOUNT` 作為連線覆蓋值（`ov chat` 例外，它用 `OPENVIKING_URL` 拼出 bot endpoint）；這些變數屬於 Agent 外掛配置。

### 使用 CLI

配置完成後，所有 CLI 命令會自動使用 LDAP 認證：

```bash
# 列出資源
ov ls viking://

# 讀取資源
ov read viking://resources/example.md

# 寫入資源
ov write viking://resources/test.md --content "Hello LDAP!"
```

### 構建 Rust CLI（如需更新）

如果修改了 Rust CLI 原始碼，需要重新構建：

```bash
make build-cli
```

構建後的二進位制檔案位於 `openviking/bin/ov`。

### 切換認證模式

編輯 `~/.openviking/ovcli.conf`，修改 `auth_mode` 為 `"api_key"` 或刪除該欄位即可切換認證模式。

### 安全建議

1. **限制配置檔案訪問**：當前 CLI 從配置檔案讀取 LDAP 密碼。只允許當前使用者讀取，避擴音交到倉庫或寫入共享日誌
2. **使用 HTTPS**：生產環境中確保伺服器使用 HTTPS 連線
3. **最小許可權**：使用普通使用者帳戶進行日常操作，管理員帳戶僅用於管理任務
4. **定期輪換密碼**：遵循組織的密碼安全策略

### 故障排查

**"Missing LDAP credentials" 錯誤：**
- 檢查 `auth_mode` 是否設定為 `"ldap"`
- 確認 `ldap_username` 和 `ldap_password` 配置正確

**"LDAP authentication failed" 錯誤：**
- 驗證 LDAP 使用者名稱和密碼是否正確
- 檢查 LDAP 伺服器是否可訪問
- 檢視伺服器端日誌獲取詳細錯誤資訊

**"Permission denied" 錯誤：**
- 確認使用者 LDAP 組是否對映到正確的 OpenViking 角色
- 檢查操作是否需要管理員許可權
- 聯絡系統管理員確認許可權配置

**除錯模式：**
```bash
# 啟用詳細日誌
RUST_LOG=debug ov ls viking://

# 檢查配置
ov config validate
```

---

## 相關文件

- [多租戶](../concepts/11-multi-tenant.md) - 多租戶能力、共享邊界與接入實踐
- [資源訪問控制（ACL）](../concepts/15-acl.md) - account 內資源許可權
- [配置](01-configuration.md) - 配置檔案說明
- [服務部署](03-deployment.md) - 服務部署
- [API 概覽](../api/01-overview.md) - API 參考

---

## Admin API 參考

| 方法 | 端點 | 角色 | 說明 |
|------|------|------|------|
| POST | `/api/v1/admin/accounts` | ROOT | 建立工作區 + 首個 admin |
| GET | `/api/v1/admin/accounts` | ROOT | 列出所有工作區 |
| DELETE | `/api/v1/admin/accounts/{id}` | ROOT | 刪除工作區 |
| POST | `/api/v1/admin/accounts/{id}/users` | ROOT, ADMIN | 註冊使用者 |
| GET | `/api/v1/admin/accounts/{id}/users` | ROOT, ADMIN, USER | 列出使用者；ADMIN/USER 僅限本帳戶 |
| DELETE | `/api/v1/admin/accounts/{id}/users/{uid}` | ROOT, ADMIN | 移除使用者 |
| PUT | `/api/v1/admin/accounts/{id}/users/{uid}/role` | ROOT, ADMIN | 身份管理變更：切換 USER/ADMIN；ADMIN 僅限本帳戶 |
| POST | `/api/v1/admin/accounts/{id}/users/{uid}/key` | ROOT, ADMIN, USER | 重新生成 user key；USER 僅能使用個人 API Key 認證輪換自身金鑰 |
