---
description: 配置火山引擎 KMS、Local 或 HashiCorp Vault 靜態加密、Argon2id API Key 雜湊，以及通過 Caddy 或 nginx 開放公網 HTTPS 訪問。
---

# 加密與公網訪問

將 OpenViking 開放到共享網路或公網前，應同時落實儲存靜態加密與 1933 埠前的 HTTPS 反向代理。加密原理與金鑰體系架構見[安全與隱私概念](../../concepts/security-and-privacy.md)。

## 靜態資料加密與 API Key 雜湊

OpenViking 在 RAGFS 層按帳號使用獨立 AES-GCM 金鑰透明加密新寫入檔案，同時向後相容讀取歷史明文檔案。

在[主備儲存](../storage/storage-and-cache.md)中：開啟全域 `encryption.enabled: true` 時主後端必須加密，各備後端可獨立控制自身的 `encryption.enabled`，V2 多寫後設資料存放在底層主後端且不經過 `EncryptionWrappedFS`。

### 檔案加密與 API Key 雜湊對比

兩項能力相互獨立：

| 加密層 | 配置項 | 演算法 | 可逆 | 預設值 |
| --- | --- | --- | --- | --- |
| 檔案儲存層 | `encryption.enabled` | AES-GCM | 是 | `false` |
| API Key 欄位層 | `encryption.api_key_hashing.enabled` | Argon2id | 否 | `false` |

啟用 `encryption.api_key_hashing.enabled: true` 後，服務端不再儲存明文 Key（`ov admin list-users` 僅顯示 `key_prefix`，完整 Key 僅在建立使用者或輪換時展示一次）；未啟用時可通過 `ov admin list-users --reveal-api-keys` 檢視完整 Key。

### 選擇金鑰提供方

| 提供方 | 適用場景 | 說明 |
| --- | --- | --- |
| `volcengine_kms` | 火山引擎生產部署（推薦） | 雲託管 AES-256 金鑰 + 本地密文根金鑰快取 |
| `local` | 開發環境 / 單節點 | 簡單直接；需自行管理 `0600` 許可權與異地備份 |
| `vault` | 其他多雲 / 自建 KMS | HashiCorp Vault Transit + KV（服務端需安裝 `hvac`） |

#### 火山引擎 KMS 模式（推薦）

在[火山引擎 KMS 控制台](https://console.volcengine.com/kms)建立 `AES_256` 對稱金鑰，併為 Access Key 僅授予該金鑰的 `kms:Encrypt` 與 `kms:Decrypt` 許可權：

```json
{
  "encryption": {
    "enabled": true,
    "provider": "volcengine_kms",
    "volcengine_kms": {
      "key_id": "d926aa0d-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
      "region": "cn-beijing",
      "access_key": "${VOLCENGINE_ACCESS_KEY}",
      "secret_key": "${VOLCENGINE_SECRET_KEY}",
      "endpoint": null,
      "key_file": "~/.openviking/openviking-volcengine-root-key.enc"
    },
    "api_key_hashing": {
      "enabled": true
    }
  }
}
```

#### Local 模式

生成根金鑰檔案（設定 `chmod 600` 並在程式碼倉庫外妥善備份；也可用 64 位十六進位制 `local.root_key` 替代 `key_file`，二者互斥）：

```bash
ov system crypto init-key --output-file ~/.openviking/master.key
```

```json
{
  "encryption": {
    "enabled": true,
    "provider": "local",
    "local": { "key_file": "~/.openviking/master.key" },
    "api_key_hashing": { "enabled": true }
  }
}
```

#### HashiCorp Vault 模式

安裝 `hvac` 並預建 Transit 金鑰（`aes256-gcm96`）與 KV 引擎，授予 token 對目標 Transit 金鑰的 `read`/`encrypt`/`decrypt` 及 KV 路徑的讀寫許可權：

```json
{
  "encryption": {
    "enabled": true,
    "provider": "vault",
    "vault": {
      "address": "https://vault.example.com:8200",
      "token": "${VAULT_TOKEN}",
      "mount_point": "transit",
      "kv_mount_point": "secret",
      "kv_version": 2,
      "root_key_name": "openviking-root-key",
      "encrypted_root_key_key": "openviking-encrypted-root-key"
    }
  }
}
```

### 驗證加密與存量資料遷移

API 讀取始終返回解密後的明文，驗證是否加密需直接檢查物理儲存檔案頭部是否以魔數 `OVE1`（`4f 56 45 31`）開頭：

```bash
hexdump -C ./data/agfs/your-file | head -1
# 加密檔案示例：00000000  4f 56 45 31 ... |OVE1...|
```

隨後重啟服務並通過 API 讀回同一檔案，確認服務重啟後可正常過載金鑰並解密。

**存量明文加密或切換金鑰提供方：** 就地開啟加密或更換金鑰提供方不會重加密舊檔案。正確流程為：停止寫入 → `ov backup` 匯出邏輯備份 → 啟動指向**全新空儲存**的加密環境並建立帳號 → 確認目標無業務資料後執行 `ov restore <file.ovpack> --on-conflict overwrite`（詳見[備份與恢復](../storage/backup-and-restore.md)）。

**切勿通過生成新根金鑰修復無法讀取的舊密文**——務必保留原始根金鑰、提供方配置、Vault Transit + KV 條目，或 KMS 金鑰與本地 `key_file`。

---

## 公網訪問、反向代理與 TLS

OpenViking 在 1933 埠統一提供 REST API、MCP、OAuth、`.well-known/*`、Web Studio（`/studio`）以及內嵌上下文 API（`/context`）。OAuth 2.1 MCP 客戶端（Claude.ai、Claude Desktop、ChatGPT、Cursor）強制要求公網 HTTPS，生產環境亦應全程啟用 TLS。

### 1. 先啟用認證，再開放反代

TLS 與 `OPENVIKING_PUBLIC_BASE_URL` **不會**替代認證。切勿把 `dev` 模式掛到公網反代後，勿讓反代自動注入 `root_api_key`，也勿向不受信任的呼叫方暴露 `trusted` 後端。對外開放前在公網域名上驗證訪問控制是否生效：

```bash
# 預期返回 401（絕不能返回 200）
curl -sS -o /dev/null -w '%{http_code}\n' \
  'https://ov.your-domain.com/api/v1/fs/ls?uri=viking://resources'

# 使用繫結租戶的 User/Admin Key，預期返回 200
curl -sS -o /dev/null -w '%{http_code}\n' \
  -H "X-API-Key: $OPENVIKING_API_KEY" \
  'https://ov.your-domain.com/api/v1/fs/ls?uri=viking://resources'
```

### 2. 方式 A：Compose 自帶 Caddy 自動 HTTPS（推薦）

1. 在 `docker-compose.yml` 同目錄建立 `.env`：
   ```dotenv
   OPENVIKING_PUBLIC_BASE_URL=https://ov.your-domain.com
   OV_ACME_EMAIL=admin@your-domain.com
   ```
2. 在 `Caddyfile` 中新增域名塊（自動覆蓋 `/studio`、`/mcp` 與 `/context`）：
   ```caddyfile
   {$OPENVIKING_PUBLIC_BASE_URL} {
       reverse_proxy openviking:{$OPENVIKING_SERVER_PORT:1933}
       tls {$OV_ACME_EMAIL} {
           key_type p384
       }
   }
   ```
3. 在 `docker-compose.yml` 中取消 Caddy `80:80`、`443:443` 及 `caddy_data`/`caddy_config` 卷的註釋；移除或僅對 `127.0.0.1` 繫結 `1933` 與舊 `1934` 埠，然後執行 `docker compose up -d`。
4. 驗證 `https://ov.your-domain.com/health`、`/.well-known/oauth-authorization-server`（開啟 OAuth 時）及 `/studio`。

### 3. 方式 B：自有 nginx、宿主機 Caddy 或 CDN

務必關閉響應緩衝，避免阻塞 MCP 與閘道器的流式輸出：

```nginx
server {
    listen 443 ssl;
    http2 on;  # nginx < 1.25.1 改用 `listen 443 ssl http2;`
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

使用 Cloudflare 或其他 CDN 時，應配置校驗證書的 HTTPS 源站或私有源站隧道、限制源站只接受代理訪問、設定 `OPENVIKING_PUBLIC_BASE_URL`，並確認已放行流式響應，且配置了足夠的長請求超時與檔案上傳體積上限。

### 4. 公網 URL 解析順序與舊版 `:1934` 埠

反向代理後統一在服務端環境（Compose 寫在 `.env` 並 `docker compose up -d`）配置 `OPENVIKING_PUBLIC_BASE_URL="https://ov.your-domain.com"`：

- **OAuth origin / `WWW-Authenticate`：** `OPENVIKING_PUBLIC_BASE_URL` → `oauth.issuer` → `X-Forwarded-Proto` + `X-Forwarded-Host` → `Host`。（授權服務 issuer 在啟動時按“環境變數 → `oauth.issuer` → `http://127.0.0.1:1933`”順序確定；若同時配置 `oauth.issuer` 請保持一致。）
- **MCP 上傳 URL：** `OPENVIKING_PUBLIC_BASE_URL` → `server.public_base_url` → 轉發頭 → `Host` → 監聽地址。
- **舊埠 `:1934`：** 僅用於相容早期 Compose 入口；1933 埠現已承載含 `/context` 在內的所有介面，新部署可直接移除 `1934` 對映。

### 5. TLS 演算法與後量子（PQC）檢查

TLS 由入口反代/CDN 終結，建議定期核對兩項 TLS 生態演進要求：

- **2027-03-15 前淘汰 ECDSA P-256 CA 鏈：** Chrome 與 Edge 將停止信任證書鏈中任意一層含 P-256 CA 金鑰的站點。站點證書推薦使用 P-384（`key_type p384`）或 RSA-3072，並檢查完整證書鏈：
  ```bash
  openssl s_client -connect ov.your-domain.com:443 -showcerts </dev/null 2>/dev/null \
    | awk '/BEGIN CERT/{i++} /BEGIN CERT/,/END CERT/{print > ("/tmp/ov-cert" i ".pem")}'
  for c in /tmp/ov-cert*.pem; do
    echo "== $c $(openssl x509 -in "$c" -noout -subject)"
    openssl x509 -in "$c" -noout -text | grep -A1 "Public Key Algorithm"
  done
  ```
- **啟用 ML-KEM 混合金鑰交換（`X25519MLKEM768`）：** 防範針對長週期 Agent 記憶的“先截獲後解密”攻擊；Compose 自帶 Caddy 固定到 `caddy:2.10` 及以上即預設開啟。

## 相關文件

- [安全與隱私概念](../../concepts/security-and-privacy.md)
- [身份認證與租戶管理](authentication.md) 與 [MCP 客戶端 OAuth 2.1](oauth.md)
- [閘道器運維](../../agents/gateway/operations.md)
- [備份與恢復](../storage/backup-and-restore.md)
