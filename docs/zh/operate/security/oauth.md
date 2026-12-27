---
description: 為 Claude.ai、Claude Desktop、ChatGPT、Cursor 等 MCP 與 OAuth 客戶端啟用原生 OAuth 2.1（PKCE 與動態客戶端註冊）。
---

# MCP 客戶端 OAuth 2.1

OpenViking 基於 `mcp.server.auth` 提供原生 OAuth 2.1 授權，支援 RFC 8414/9728 後設資料發現、動態客戶端註冊（RFC 7591）與 PKCE（S256）。使用者在 Web Studio 中確認授權，客戶端獲取不透明的 access token 和 refresh token；原有的 API Key 認證繼續並行可用。

## 前置條件與生產啟用

1. 先按[身份認證與租戶管理](authentication.md)啟用 **API Key 模式**並建立已註冊的 User 或 Admin Key。OAuth 授權依賴已註冊的個人 Key，開啟 OAuth 不會自動建立帳號或使用者。
2. 配置**公網 HTTPS**（OAuth 2.1 與 MCP SDK 對非 localhost issuer 強制要求 HTTPS，見[加密與公網訪問](encryption-and-proxy.md)）。
3. 在 `~/.openviking/ov.conf` 中啟用 OAuth：
   ```json
   {
     "oauth": {
       "enabled": true
     }
   }
   ```
4. 在 Compose 的 `.env`（或服務端環境變數）中設定 `OPENVIKING_PUBLIC_BASE_URL=https://ov.your-domain.com`，並執行 `docker compose up -d` 使環境變數生效（僅執行 `docker compose restart` 不會過載 `.env`）。
5. 在客戶端輸入 `https://ov.your-domain.com/mcp`，按提示在 Studio 中貼上 User/Admin API Key 登入，並在 `/studio/oauth/consent` 點選**授權**（英文介面為 **Authorize**）。

> 注意：拆分部署 `server.roles` 時，啟用 OAuth 要求所有角色同進程執行，以保證刪除帳號或使用者時同步清理 OAuth 狀態。

## 授權流程

授權確認頁面預設內嵌在同源的 Web Studio 中：

```text
1.  MCP 客戶端  POST /mcp                                    -> 401 + WWW-Authenticate
2.  MCP 客戶端  GET  /.well-known/oauth-protected-resource   (RFC 9728)
3.  MCP 客戶端  GET  /.well-known/oauth-authorization-server (RFC 8414)
4.  MCP 客戶端  POST /register                               動態客戶端註冊 (RFC 7591)
5.  MCP 客戶端  GET  /authorize?...                          (瀏覽器重定向)
6.  服務端      ->   /studio/oauth/consent?pending=<id>
                     (請求 /api/v1/auth/oauth/pending/<id> 展示 client_name/redirect_host/scopes)
7.  使用者        在 Studio 中點選“授權”（Authorize），或通過 IdentityPicker 臨時換用其他 API Key
8.  Studio      POST /api/v1/auth/oauth-verify               (Authorization: Bearer <api-key>)
                服務端將呼叫方的 (account_id, user_id, role) 繫結至 pending 請求。
9.  Studio      輪詢 /oauth/authorize/page/status            -> 攜帶 code 跳回客戶端 redirect_uri
10. MCP 客戶端  POST /token (PKCE S256)                      -> access_token (ovat_...) + refresh_token (ovrt_...)
11. MCP 客戶端  POST /mcp (Authorization: Bearer ovat_...)   -> 呼叫 MCP 工具
```

**跨裝置授權回退：** 若當前裝置無法開啟 Studio（如無瀏覽器 CLI 客戶端），點選授權頁的**在另一臺裝置上授權**（英文介面為 **Use another device**）進入 `/oauth/authorize/page` 獲取 6 位大寫 `display_code`，再到另一臺已登入 Studio 的裝置訪問 `/studio/oauth/verify`（或點選側邊欄底部的 **OAuth 驗證**）輸入確認。

## 本地聯調（HTTP，僅限 `127.0.0.1`）

MCP SDK 允許 `http://127.0.0.1` 與 `http://localhost` 免 HTTPS 聯調，適合使用 [MCP Inspector](https://github.com/modelcontextprotocol/inspector) 驗證鏈路（Claude.ai 等線上客戶端仍強制要求公網 HTTPS）：

1. 保持 API Key 模式（不要用無認證 `dev` 模式完成授權），並在 `ov.conf` 新增 `{"oauth": {"enabled": true}}`。
2. 啟動 `openviking-server`（或 `docker compose up -d`）。
3. 訪問 `http://127.0.0.1:1933/studio`，在**連線設定**（英文介面為 **Connection & Identity**）中儲存 User/Admin API Key，再用 MCP Inspector 連線 `http://127.0.0.1:1933/mcp`。

## 接入常見客戶端

- **Claude.ai（Web）與 Claude Desktop：** Settings → Connectors → **Add connector** → 填寫 `https://my.ov/mcp` → 如未登入 Studio 則先貼上 API Key → 核對 `client_name`/`redirect_host` → 點選**授權**（Authorize）。
- **Claude Code：** 支援相同 OAuth 流程，也可直接使用 API Key 註冊：
  ```bash
  claude mcp add --transport http openviking https://my.ov/mcp \
    --header "Authorization: Bearer <api-key>"
  ```
- **ChatGPT（Plus / Enterprise / Codex）：** 在開發者模式中建立自定義 App 並填入 `https://my.ov/mcp`，參見 [OpenAI 官方接入說明](https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt)。Codex 外掛配置見[編碼 Agent 整合](../../agents/overview.md)。
- **Cursor：** 在 MCP 設定中新增 `https://my.ov/mcp`，Cursor 收到 `401` + `WWW-Authenticate: Bearer resource_metadata=...` 後會自動發起 OAuth。

## 使用 `curl` 端到端驗證

需準備 `curl`、`jq`、`openssl` 與 Python 3；將 `OV_OAUTH_ORIGIN` 和 `API_KEY` 替換為實際服務地址與已註冊 User/Admin Key：

```bash
OV_OAUTH_ORIGIN=https://my.ov
CID=$(curl -fsS "$OV_OAUTH_ORIGIN/register" \
  -H "Content-Type: application/json" \
  -d '{"redirect_uris":["http://127.0.0.1:9999/cb"],"client_name":"test","token_endpoint_auth_method":"none"}' \
  | jq -er '.client_id')

VERIFIER=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')
CHALLENGE=$(printf "%s" "$VERIFIER" | openssl dgst -sha256 -binary | openssl base64 -A | tr '+/' '-_' | tr -d '=')
STATE=$(python3 -c 'import secrets; print(secrets.token_urlsafe(16))')
printf '%s\n' "$OV_OAUTH_ORIGIN/authorize?response_type=code&client_id=$CID&redirect_uri=http://127.0.0.1:9999/cb&code_challenge=$CHALLENGE&code_challenge_method=S256&state=$STATE"

# 在瀏覽器開啟上方 URL，在 Studio 確認授權（或將 pending ID 提交到下方介面）：
curl -fsS "$OV_OAUTH_ORIGIN/api/v1/auth/oauth-verify" \
  -H "Authorization: Bearer $API_KEY" -H "Content-Type: application/json" \
  -d '{"pending_id":"<pending-id>","decision":"approve"}'

# 核對回呼 URL 中的 state 與 $STATE 一致，複製 code 並換取 token：
AUTH_CODE='<code-from-callback-url>'
ACCESS_TOKEN=$(curl -fsS "$OV_OAUTH_ORIGIN/token" \
  --data-urlencode "grant_type=authorization_code" \
  --data-urlencode "code=$AUTH_CODE" \
  --data-urlencode "client_id=$CID" \
  --data-urlencode "code_verifier=$VERIFIER" \
  --data-urlencode "redirect_uri=http://127.0.0.1:9999/cb" | jq -er '.access_token')

curl -fsS "$OV_OAUTH_ORIGIN/mcp" \
  -H "Authorization: Bearer $ACCESS_TOKEN" -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","method":"initialize","id":1,"params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"manual-test","version":"1"}}}'

curl -fsS "$OV_OAUTH_ORIGIN/mcp" \
  -H "Authorization: Bearer $ACCESS_TOKEN" -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","method":"notifications/initialized"}'

curl -fsS "$OV_OAUTH_ORIGIN/mcp" \
  -H "Authorization: Bearer $ACCESS_TOKEN" -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","method":"tools/list","id":2}'
```

## 配置項與 Token 模型

`ov.conf` 配置片段：

```jsonc
{
  "oauth": {
    "enabled": false,                     // 預設關閉
    "issuer": null,                       // 可選，如 "https://my.ov"（OPENVIKING_PUBLIC_BASE_URL 優先順序更高）
    "access_token_ttl_seconds": 3600,     // 1 小時
    "refresh_token_ttl_seconds": 2592000, // 30 天
    "auth_code_ttl_seconds": 300,         // 5 分鐘
    "db_filename": "oauth.db"             // 相對 storage.workspace
  }
}
```

| Token | 格式 | 字首 | 預設 TTL | 儲存 |
| --- | --- | --- | --- | --- |
| Access token | `secrets.token_urlsafe(40)` | `ovat_` | 1 小時 | SQLite（SHA-256 索引） |
| Refresh token | `secrets.token_urlsafe(40)` | `ovrt_` | 30 天 | SQLite（SHA-256 索引） |
| Authorization code | `secrets.token_urlsafe(40)` | `ovac_` | 5 分鐘 | SQLite（SHA-256 索引） |
| Display code | 6 位字元（排除 `O`、`0`、`I`、`1`） | — | 10 分鐘 | SQLite（`oauth_pending_authorizations`） |

安全特性：

- 所有 token 均為**不透明令牌**（無需 JWT 簽名金鑰），每次請求按 SHA-256 查庫校驗。
- 每個 token 繫結授權時的 `(account_id, user_id, role)`，並記錄授權 Key 的指紋 `sha256(stored_key_value)`（明文 Key 或 Argon2id 雜湊）。一旦輪換（`regenerate_key`）或刪除使用者（`remove_user`），該使用者名稱下所有 OAuth access/refresh token 在下次請求立即失效（`401`）。
- 後續提升使用者角色不會升級已簽發 token，使用者角色降級後，舊 token 會被拒絕；OAuth token 也不能用來批准新的 OAuth 客戶端。
- `ROOT` Key 與 `trusted` 模式身份無法簽發 OAuth 授權（`/api/v1/auth/oauth-verify` 返回 `400`）。

## 故障排查

| 現象 | 原因與處理 |
| --- | --- |
| Claude.ai 提示 "We couldn't connect" 且無彈窗 | 檢查 `curl -i https://my.ov/.well-known/oauth-protected-resource` 是否返回含 `authorization_servers` 的 JSON；返回 404 時核對 `oauth.enabled = true` 及反代對 `/.well-known/` 的轉發 |
| 報 `Issuer URL must be HTTPS` | 設定 `OPENVIKING_PUBLIC_BASE_URL=https://my.ov` 或 `oauth.issuer` 為 `https://` 地址（僅本機測試可用 `http://127.0.0.1:1933`） |
| 跨裝置驗證報 `Invalid code` | 驗證碼為 6 位大寫字元（不含 `O`/`0`/`I`/`1`），10 分鐘過期 |
| 重新整理一次後再用舊 refresh token 失敗 | Refresh token 為一次性使用；重放舊 token 會弔銷整條令牌鏈（RFC 9700 §4.14），需重新發起授權 |
| `/mcp` 401 缺少 `WWW-Authenticate` 頭 | 確認 `oauth.enabled = true`，執行 `curl -i https://my.ov/mcp -d '{}' -H 'Content-Type: application/json' \| grep -i www-authenticate` 排查 |

## 相關文件

- [加密與公網訪問](encryption-and-proxy.md) — HTTPS、Caddy、nginx 與 `OPENVIKING_PUBLIC_BASE_URL`
- [MCP 整合](../../agents/mcp.md)
- [MCP Authorization 規範](https://modelcontextprotocol.io/specification/2025-03-26/basic/authorization) · [RFC 8414](https://datatracker.ietf.org/doc/html/rfc8414) · [RFC 9728](https://datatracker.ietf.org/doc/html/rfc9728) · [RFC 7591](https://datatracker.ietf.org/doc/html/rfc7591) · [RFC 7636](https://datatracker.ietf.org/doc/html/rfc7636)
