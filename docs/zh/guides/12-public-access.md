# 公網訪問與反向代理

OpenViking 預設在 1933 埠對外提供 REST API、MCP、OAuth、`.well-known/*`
以及 Web Studio (`/studio`)。本指南講怎麼把它放到公網 HTTPS 域名後面。

> **為什麼需要 HTTPS**：OAuth 2.1 / MCP SDK 對非 localhost 的 issuer
> **強制要求 HTTPS** —— Claude.ai、Claude Desktop、ChatGPT、Cursor 等 OAuth
> MCP 客戶端沒有 TLS 拒絕連線，會報 "Issuer URL must be HTTPS"。
> 僅 API Key 鑑權的客戶端（含 Claude Code `--header` 直連）在 HTTP 下也能
> 工作，但生產環境仍建議上 TLS。

前提：有公網域名、80 + 443 埠可達、DNS 已指向。

## 先配置認證，再開放反向代理

釋出任何路由前都要配置認證，即使上游只監聽 `127.0.0.1`。反向代理會讓這個本地服務可從公網訪問。預設 `dev` 模式以 ROOT 身份接受請求；TLS 和 `OPENVIKING_PUBLIC_BASE_URL` 都不會增加身份認證。

使用 API Key 認證時，將下面的配置合併到 `ov.conf`，用金鑰替換佔位值，然後重啟服務：

```json
{
  "server": {
    "auth_mode": "api_key",
    "root_api_key": "<your-secret-root-key>"
  }
}
```

root key 僅用於管理操作，例如通過 [Admin API](04-authentication.md) 建立 account 和首個管理員。租戶資料 API 使用返回的 user/admin key。不要把 root key 放進公開的瀏覽器客戶端，也不要讓反向代理為所有請求自動附加 root key。後端埠應保持私有，讓客戶端通過預期的 HTTPS 入口訪問。

允許使用者接入前，在公網 URL 上驗證：

```bash
# 上述 API Key 配置下預期為 401，不能成功返回目錄列表。
curl -sS -o /dev/null -w '%{http_code}\n' \
  'https://ov.your-domain.com/api/v1/fs/ls?uri=viking://resources'

# 先將 OPENVIKING_API_KEY 設定為繫結租戶身份的 user/admin key。預期為 200。
curl -sS -o /dev/null -w '%{http_code}\n' \
  -H "X-API-Key: $OPENVIKING_API_KEY" \
  'https://ov.your-domain.com/api/v1/fs/ls?uri=viking://resources'

# health 刻意不要求認證；這裡的 200 不能證明訪問控制已生效。
curl -sS https://ov.your-domain.com/health
```

如果使用 OIDC 或可信身份閘道器，應遵循對應模式的 [認證要求](04-authentication.md)，並驗證未認證的資料請求會被拒絕。不要讓可自行填寫身份請求頭的呼叫者直接訪問 `trusted` 後端。

<a id="新增-https公網訪問"></a>

## 方式 A：用自帶 Caddy 自動簽發 Let's Encrypt 證書（推薦）

`docker compose up` 預設帶一個 Caddy 反代容器。給它追加一個域名塊即可讓
443 埠跑起來。

### 1. 建立 `.env`

```dotenv
OPENVIKING_PUBLIC_BASE_URL=https://ov.your-domain.com
OV_ACME_EMAIL=admin@your-domain.com   # 可選；推薦用於 Let's Encrypt
```

`OPENVIKING_PUBLIC_BASE_URL` 同時被 OpenViking 容器（釋出在 OAuth 後設資料和
`WWW-Authenticate` 頭中）和 Caddy（作為 HTTPS 站點地址）讀取。

### 2. 在 `Caddyfile` 追加域名塊

```caddyfile
{$OPENVIKING_PUBLIC_BASE_URL} {
    reverse_proxy openviking:{$OPENVIKING_SERVER_PORT:1933}
    # 站點證書使用 ECDSA P-384 金鑰，避開正被 Web PKI 淘汰的 P-256；
    # 需要繫結 ACME 註冊郵箱時寫成單行：tls {$OV_ACME_EMAIL} { key_type p384 }
    tls {
        key_type p384
    }
}
```

開啟 OpenViking 閘道器（`gateway.enabled: true`）後，模型 API 和閘道器管理 API 也在 Server 埠的 `/gateway` 下，這條反代配置同樣覆蓋它們，不需要額外的上游或按路徑分流。

### 3. 取消 `docker-compose.yml` 中的 HTTPS 註釋

三處：

```yaml
# caddy.ports 裡取消註釋：
- "80:80"
- "443:443"

# caddy.volumes 裡取消註釋：
- caddy_data:/data
- caddy_config:/config

# 檔案末尾取消註釋：
volumes:
  caddy_data:
  caddy_config:
```

只通過代理提供公網入口時，刪除 OpenViking 的宿主機埠對映，或繫結到 `127.0.0.1`。舊的 `1934:1934` 對映也應刪除或僅繫結 localhost。Caddy 仍可通過 Compose 網路訪問 `openviking:1933`。

### 4. 啟動

```bash
docker compose up -d
```

Caddy 會為配置的域名申請並續期證書，簽發失敗時檢視 Caddy 日誌。按請求觸發簽發需要單獨配置，見 [Caddy 自動 HTTPS](https://caddyserver.com/docs/automatic-https)。

### 5. 驗證

```bash
curl https://ov.your-domain.com/health
# {"status": "ok"}

# OAuth 後設資料（如果 oauth.enabled = true）：
curl https://ov.your-domain.com/.well-known/oauth-authorization-server

# 瀏覽器訪問 Studio：
open https://ov.your-domain.com/studio
```

## 方式 B：用你自己的反向代理

已經有 nginx / Traefik / Envoy / Cloudflare 在做 TLS 終止時，直接把上游指向
OV 服務的 1933 埠。

### nginx

示例假設 nginx 與 OpenViking 在同一宿主機。超時值需按最長請求調整；關閉響應緩衝可及時傳遞 MCP 流式響應，見 [nginx 代理緩衝](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)。

```nginx
server {
    listen 443 ssl;
    http2 on;  # nginx < 1.25.1：刪除此行，改用 `listen 443 ssl http2;`
    server_name ov.your-domain.com;

    ssl_certificate     /etc/letsencrypt/live/ov.your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/ov.your-domain.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:1933;
        proxy_http_version 1.1;
        proxy_buffering off;
        proxy_read_timeout 300s;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host  $host;
    }
}

server {
    listen 80;
    server_name ov.your-domain.com;
    return 301 https://$host$request_uri;
}
```

### Caddy（宿主機執行，不走 compose）

```caddyfile
ov.your-domain.com {
    reverse_proxy 127.0.0.1:1933
}
```

### Cloudflare / CDN

配置驗證證書的 HTTPS 源站或私有源站隧道，限制源站只接受代理訪問。設定 `OPENVIKING_PUBLIC_BASE_URL=https://ov.your-domain.com`，轉發公網 host/protocol 請求頭，並核對代理能否保留流式響應、允許所需請求時長和上傳大小。

## TLS 演算法與後量子（PQC）就緒檢查

OpenViking 服務端本身不終結 TLS，公網 HTTPS 的演算法選擇完全取決於入口處的反代 / CDN。2026 年 12 月起生態正在加速後量子遷移，兩個時間點需要注意：

- **2026-12**：Chrome 124+ 已預設使用 X25519MLKEM768 混合金鑰交換（TLS 1.3 + QUIC），企業退避策略將在 Chrome 146 移除；NSA 建議根信任金鑰最低 RSA-3072 或 P-384。
- **2027-03-15**：Chrome 與 Edge 將**停止信任證書鏈中含有 ECDSA P-256 CA 金鑰的站點**（鏈上任意一層命中即受影響，與站點證書本身是否有效無關），受影響站點會看到整頁警告。約 27.5% 新簽發證書的鏈中含 P-256 CA 金鑰，不能預設自己不受影響。

兩項檢查：

```bash
# 1. 檢查完整證書鏈：任何一層出現 "id-ecPublicKey" + "prime256v1" 都需要在
#    2027-03-15 前更換證書（換到不含 P-256 CA 金鑰的鏈）。
openssl s_client -connect ov.your-domain.com:443 -showcerts </dev/null 2>/dev/null \
  | awk '/BEGIN CERT/{i++} /BEGIN CERT/,/END CERT/{print > ("/tmp/ov-cert" i ".pem")}'
for c in /tmp/ov-cert*.pem; do
  echo "== $c $(openssl x509 -in "$c" -noout -subject)"
  openssl x509 -in "$c" -noout -text | grep -A1 "Public Key Algorithm"
done

# 2. 確認入口啟用 ML-KEM 混合金鑰交換（防先儲存後解密）。
#    Compose 自帶 Caddy 時：映象固定為 caddy:2.10 及以上即預設開啟。
docker exec openviking-caddy caddy version
#    瀏覽器側可直接訪問 https://pq.cloudflareresearch.com/ 檢視協商結果。
```

要點：

- 站點證書（leaf）建議使用 P-384 或 RSA-3072 金鑰，即上方 Caddyfile 示例中 `tls` 塊內的 `key_type p384`（注意 `key_type` 必須寫在 `tls` 塊或全域選項塊內，不能作為站點塊一級指令）；自動續期不要回退到 P-256 證書鏈。
- X25519MLKEM768 只解決傳輸層機密性，**不能**修復證書鏈信任問題，兩者都要檢查。
- P-384 是過渡方案而非後量子保護；Merkle Tree Certificates 等後量子證書方案預計 2027 年初起可用。
- OpenViking 儲存的 Agent 記憶與上下文屬於長生命週期敏感資料，正是"先儲存、後解密"攻擊的目標，公網入口開啟 ML-KEM 混合金鑰交換可以顯著降低該風險。

## 告訴服務端公網 URL

OAuth 後設資料和 `WWW-Authenticate` 頭需要包含公網 origin。OAuth 地址輔助函式的解析順序（**優先順序從高到低**）：

1. `OPENVIKING_PUBLIC_BASE_URL` 環境變數
2. `ov.conf` 裡的 `oauth.issuer`
3. `X-Forwarded-Proto` + `X-Forwarded-Host` 請求頭
4. 請求的 `Host` 頭

授權伺服器的 issuer 在啟動時確定：環境變數 → `oauth.issuer` → `http://127.0.0.1:1933`，轉發請求頭不會改變它。受保護資源後設資料的 `authorization_servers` 優先使用顯式配置的 `oauth.issuer`，即使已設定環境變數。

MCP 上傳 URL 的順序是：環境變數 → `server.public_base_url` → 轉發 host/protocol → `Host` → 監聽地址回退。統一設定環境變數可讓兩者使用同一地址；若同時設定 `oauth.issuer`，保持 origin 一致。

使用反向代理時，在服務端程序環境中設定選項 1：

```bash
export OPENVIKING_PUBLIC_BASE_URL="https://ov.your-domain.com"
```

Compose 部署應修改 `.env` 並執行 `docker compose up -d`，在其他 shell 中執行 `export` 不會更新已有容器。只配置 OAuth issuer 時也可以使用 `ov.conf`：

```jsonc
{
  "oauth": {
    "enabled": true,
    "issuer": "https://ov.your-domain.com"
  }
}
```

<a id="相容備註-1934-單上游反代"></a>

## 相容說明：`:1934` 代理

自帶 Caddy 的相容埠 1934 把所有路徑轉發到 `openviking:{$OPENVIKING_SERVER_PORT:1933}`。開啟 OpenViking 閘道器後，1933 埠同時提供 OpenViking 的普通介面，以及 `/gateway` 下的模型 API、工具上傳和閘道器管理 API，不再需要單獨的閘道器容器、1935 埠或按路徑分流的規則。

已有書籤或客戶端還在用 1934 時可以保留它，用不到就刪掉埠對映。公網客戶端請走 HTTPS 入口。


## 相關文件

- [部署指南](03-deployment.md) — Docker、systemd、Kubernetes
- [OAuth 指南](11-oauth.md) — OAuth 2.1 配置與客戶端接入
- [認證](04-authentication.md) — API Key 管理
- [OpenViking 閘道器部署與運維](22-gateway-operations.md) — 閘道器的部署、路由和反向代理要求
