---
description: 配置 OpenViking 服務端認證模式（API Key、OIDC、LDAP、Trusted、Dev）或註冊自定義認證外掛。
---

# 身份認證配置

OpenViking Server 校驗呼叫方憑據並解析租戶身份（`account_id`、`user_id`、`role`）。Account / User / Peer 業務用法與角色隔離見[租戶、使用者與 Peer 隔離](../../features/tenancy-and-peers.md)。

## 認證模式總覽

| 模式 | `server.auth_mode` | 憑據來源 | 適用場景 |
| --- | --- | --- | --- |
| **API Key**（推薦） | `api_key` | Root Key + 三段式 User/Admin Key | 標準自建多租戶部署 |
| **OIDC** | `oidc` | 外部 IdP 簽發 JWT（Okta/Auth0/Keycloak/Azure AD） | 企業 SSO |
| **LDAP** | `ldap` | 企業 LDAP / AD（HTTP Basic Auth） | 現有企業目錄 |
| **Trusted** | `trusted` | `X-OpenViking-Account`/`User` + `root_api_key` | 受信任閘道器/內網之後 |
| **Dev** | `dev` | 無認證（固定 `ROOT`、`default`/`default`） | 僅本機迴環開發 |

- 省略 `auth_mode` 時，配置非空 `root_api_key` 自動選 `api_key`，否則進入 `dev`（`root_api_key: ""` 非法；`dev` 禁止繫結非迴環地址）。匿名 `GET /health` 始終無需憑據。

## API Key 模式（推薦）

生成 Root Key（`python3 -c 'import secrets; print("ovrk_" + secrets.token_hex(32))'`）並寫入 `ov.conf` 重啟：

```json
{
  "server": {
    "host": "127.0.0.1",
    "auth_mode": "api_key",
    "root_api_key": "your-secret-root-key"
  }
}
```

用 Root Key 建立團隊帳號與首個 `ADMIN`，再由團隊管理員註冊普通使用者（見[管理 API](../../reference/api/admin.md)）：

```bash
curl -sS -X POST "$OV_URL/api/v1/admin/accounts" \
  -H "X-API-Key: $ROOT_KEY" -H "Content-Type: application/json" \
  -d '{"account_id":"acme","admin_user_id":"team-admin"}'

ov admin register-user acme alice --role user
```

- User/Admin Key 固定三段式 `base64url(account).base64url(user).base64url(secret)`（支援 `X-API-Key` 或 `Authorization: Bearer`；客戶端配置見[客戶端配置](../../reference/config/client.md)）。
- `api_key` 模式下拒絕 `X-OpenViking-Account`/`User` 頭；`ROOT` 不可訪問租戶資料 API，`ov --sudo` 僅用於 `admin`/`system`/`reindex`；ACL 使用者組成員每次請求即時解析，無需重籤 Key。

## OIDC 認證

安裝可選依賴 `uv pip install "openviking[auth]"`，在 `ov.conf` 配置 `auth_mode: "oidc"`（`issuer` 須與 JWT `iss` 完全一致，含末尾 `/`；`jwks_uri` 預設自動發現）：

```json
{
  "server": {
    "auth_mode": "oidc",
    "oidc": {
      "issuer": "https://your-oidc-provider.com/",
      "client_id": "your-client-id",
      "audience": "openviking",
      "identity": {
        "account_id": { "mode": "organization", "source": "claim", "claim": "tenant_id", "prefix": "org-", "fallback": "default-org" },
        "user_id": { "source": "claim", "claim": "sub", "prefix": "user-" },
        "role": { "source": "claim", "claim": "openviking_role", "mapping": { "admin": "admin", "developer": "user" }, "default": "user" }
      }
    }
  }
}
```

- **嚴格 ID 校驗**：對映結果原樣校驗（僅 `a-zA-Z0-9_.@-`、不得為 `.`/`..`、最多一個 `@`、`account_id` 不得以 `_` 開頭），非法返 `401`。若 `sub` 含 `|`（如 Auth0），由 IdP 簽發專用 claim 對映；進階 `source` 支援 `composite`、`regex` 與多欄位 `claims`。客戶端帶 `Authorization: Bearer <token>` 請求。

## LDAP 認證

安裝 `openviking[auth]`，推薦 Search Bind（配置 `bind_dn`），Direct Bind 可配 `user_dn_pattern`：

```json
{
  "server": {
    "auth_mode": "ldap",
    "ldap": {
      "host": "ldap.example.com",
      "port": 636,
      "use_ssl": true,
      "bind_dn": "cn=openviking,dc=example,dc=com",
      "bind_password": "${LDAP_BIND_PASSWORD}",
      "base_dn": "dc=example,dc=com",
      "user_search_filter": "(uid=%s)",
      "identity": {
        "account_id": { "mode": "team", "source": "dn_attribute", "attribute": "ou", "prefix": "team-", "fallback": "default" },
        "user_id": { "source": "attribute", "attribute": "uid", "normalize": "lowercase" },
        "role": { "source": "group_membership", "group_mapping": { "cn=openviking-admins,ou=groups,dc=example,dc=com": "admin" }, "default": "user" }
      }
    }
  }
}
```

客戶端使用 HTTP Basic Auth，或在 `0600` 許可權的 `ovcli.conf` 配置 `"auth_mode": "ldap"`、`ldap_username` 與 `ldap_password`（生產務必用 HTTPS）。

## Trusted 模式

將認證委託給受信任閘道器/反代，**無論是否繫結迴環都須配非空 `root_api_key`**：

```bash
curl http://127.0.0.1:1933/api/v1/fs/ls?uri=viking:// \
  -H "X-API-Key: $ROOT_KEY" \
  -H "X-OpenViking-Account: acme" \
  -H "X-OpenViking-User: alice"
```

- 不生成個人 Key（重置 Key 返 `412`）；角色優先取 `X-OpenViking-Role: user|admin`（禁止 `root`），否則查已註冊角色（預設 `USER`）。
- 出現的身份預設每 5 分鐘非同步登記到帳號目錄（設 `server.trusted_identity_flush_interval_seconds: 0` 關閉）。

## 自定義認證外掛與角色

所有內建模式基於 `AuthPlugin` 實現，可繼承並 `@register_auth_plugin` 擴充套件自定義身份源（支援 `resolve_identity`、`validate_config`、`initialize`、`get_request_context_checks`）；自定義角色通過 `Role.register("operator", allowed_token_roles={Role.ADMIN, Role.USER})` 顯式宣告令牌白名單。

## 故障排查

| 現象 | 原因與處理 |
| --- | --- |
| 監聽 `0.0.0.0` 拒絕啟動 | `dev` 模式僅限迴環；顯式配置 `api_key`/`oidc`/`ldap`/`trusted` |
| Root Key 調資料 API 失敗 | `api_key` 模式下 `ROOT` 無租戶繫結，改用 User/Admin Key |
| OIDC 返回 `401` | 核對 `issuer` 末尾 `/`、JWKS 連通性、過期時間與對映 ID 非法字元（如 `\|`） |
| LDAP 失敗 | 用 `ldapsearch` 核對 `636` LDAPS / `389` StartTLS、`bind_dn` 與過濾條件 |
| CLI 除錯 | 執行 `ov config validate` 或 `RUST_LOG=debug ov ls viking://` |

## 相關文件

- [租戶、使用者與 Peer 隔離](../../features/tenancy-and-peers.md) · [訪問控制與知識共享](../../features/access-control.md)
- [MCP 客戶端 OAuth 2.1](oauth.md) · [加密與公網訪問](encryption-and-proxy.md) · [管理 API](../../reference/api/admin.md)
