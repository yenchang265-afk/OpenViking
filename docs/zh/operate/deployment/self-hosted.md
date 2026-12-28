---
description: 選擇部署路徑、核對部署前檢查單，並通過 Python、systemd、Docker、Helm 或拆分服務角色自建 OpenViking。
---

# 自建服務部署

已有服務地址與 API Key 的使用者請直接前往 [CLI 入門](../../getting-started/cli.md) 或 [Web Studio](../../getting-started/studio.md)。本頁面向負責自建和運維 OpenViking 服務端的人員。

## 選擇部署路徑

| 部署目標 | 推薦方式 | 入口 |
| --- | --- | --- |
| 本機體驗 | Python / CLI | [快速開始](../../getting-started/quickstart.md) |
| 雲託管服務 | [火山引擎託管 OpenViking](https://www.volcengine.com/product/openviking-service?utm_source=opensource_docs&utm_medium=referral&utm_campaign=guides_00-overview) / [BytePlus](cloud-providers.md) | [開通雲服務](../../getting-started/quickstart.md#開通或啟動服務) → [CLI 入門](../../getting-started/cli.md) |
| 自建共享服務 | Python / systemd / Docker / 開源 Helm | 本頁 → [身份認證](../security/authentication.md) → [加密與反代](../security/encryption-and-proxy.md) |
| 企業私有化 | Kubernetes + Operator + `ovadmin` | [企業私有化部署](private-deployment.md) |

## 部署前檢查單

| 檢查項 | 核對要點 |
| --- | --- |
| **模型連通與維度** | Embedding 實際輸出維度須與 `embedding.dense.dimension` 及向量庫一致；確認 `api_base` 路徑（`/v1` 或 `/api/v3`）並從實際執行網路驗證連通性；更換 Embedding 模型須重建索引 |
| **持久化與容量** | 規劃 workspace 持久化路徑、磁碟容量（原始檔案 + 向量 + 快照）與[備份流程](../storage/backup-and-restore.md) |
| **認證與公網安全** | 非迴環繫結須開啟 `api_key`/`oidc`/`ldap`/`trusted`，前置 HTTPS 反向代理 |

## Python 與 systemd 部署

```bash
openviking-server init       # 互動式生成 ~/.openviking/ov.conf
openviking-server doctor     # 校驗配置、模型連通性與鑑權
openviking-server            # 啟動服務（預設 127.0.0.1:1933）
```

常用引數：`--config`、`--host`、`--port`、`--roles`（`api,queue_worker,scheduler`）、`--workers`。最小非迴環配置片段（保留已有 `vlm` / `embedding`，完整欄位見[服務端配置](../../reference/config/server.md)）：

```json
{
  "server": { "host": "0.0.0.0", "port": 1933, "root_api_key": "your-secret-root-key", "cors_origins": ["*"] },
  "storage": { "workspace": "./data", "agfs": { "backend": "local" }, "vectordb": { "backend": "local" } }
}
```

Linux **systemd**（`/etc/systemd/system/openviking.service`，替換可執行路徑並確保 `openviking` 使用者擁有配置與 workspace 許可權）：

```ini
[Unit]
Description=OpenViking HTTP Server
After=network.target

[Service]
Type=simple
User=openviking
WorkingDirectory=/var/lib/openviking
ExecStart=/path/to/bin/openviking-server
Restart=always
RestartSec=5
Environment="OPENVIKING_CONFIG_FILE=/etc/openviking/ov.conf"

[Install]
WantedBy=multi-user.target
```

執行 `sudo systemctl daemon-reload && sudo systemctl enable --now openviking.service`。

## Docker、Compose、PaaS 與 Helm

官方映象：`ghcr.io/volcengine/openviking:latest`（國內源：`openviking-cn-beijing.cr.volces.com/volcengine/openviking:latest`）。容器工作目錄為 `/app/.openviking`，單卷掛載即可持久化配置與預設 `./data`：

```bash
docker run -d --name openviking -p 1933:1933 \
  -v ~/.openviking:/app/.openviking --restart unless-stopped \
  ghcr.io/volcengine/openviking:latest
```

- **預設元件**：容器同時啟動 Server + Web Studio（`/studio`，繫結 `0.0.0.0:1933`，**必須配置認證**）與 VikingBot；僅跑 Server 加 `-e OPENVIKING_WITH_BOT=0`（API Key 模式下 VikingBot 須配 User/Admin Key，不可用 Root Key）。
- **無宿主機掛載（PaaS / [Railway](https://railway.com/deploy/openviking)）**：可通過 `-e OPENVIKING_CONF_CONTENT="$(cat ov.conf)"` 注入初始配置，或在容器等待期間執行 `docker exec -it openviking openviking-server init`。
- **Docker Compose**：倉庫根目錄執行 `docker compose up -d`（API `1933`、Studio `/studio`、上下文 API `/context/v1`）。
- **開源 Helm Chart**（詳見 [Helm README](https://github.com/volcengine/OpenViking/blob/main/deploy/helm/README.md)）：

```bash
helm install openviking ./deploy/helm/openviking \
  --set-string config.server.root_api_key="YOUR_ROOT_API_KEY" \
  --set-string config.embedding.dense.api_key="YOUR_API_KEY" \
  --set-string config.vlm.api_key="YOUR_API_KEY"
```

## 服務角色拆分與多例項部署

`--roles` 支援按需拆分 `api`（HTTP/MCP/Studio）、`queue_worker`（非同步佇列消費）和 `scheduler`（Watch/Compile/空閒提交/清理掃描）：

```bash
openviking-server --config ov.conf --roles api
openviking-server --config ov.conf --roles queue_worker --workers 2
openviking-server --config ov.conf --roles scheduler
```

| 場景 | 關鍵約束 |
| --- | --- |
| **OAuth / 嵌入 Gateway** | 要求全部角色同進程執行，以保證刪帳號/使用者時狀態清理完整 |
| **Skill Compile（VikingBot）** | 要求 `api` + `queue_worker` 同進程，或兩側配置共享 `compile_api.base_url` |
| **本地向量後端（`local`/`cuvs`）** | 通過 `.openviking.lock` 獨佔 workspace，**不支援多副本**（放 NAS 也不安全） |
| **多副本共享部署** | 須使用遠端向量後端（`volcengine`/`vikingdb`/`pgvector`/`http`），設 `server.temp_upload.default_mode: "shared"`；AGFS 放 NAS 設 `backend: "local_to_nas"`；各例項配獨立本地 SQLite `queuefs`/`usage_audit` 路徑或改用 [PostgreSQL QueueFS / PathLock](../storage/storage-and-cache.md) |

## 健康檢查與驗證

| 端點 | 認證 | 用途 |
| --- | --- | --- |
| `GET /health` | 否 | K8s `livenessProbe`（存活檢查，不驗模型憑據） |
| `GET /ready` | 否 | K8s `readinessProbe`（檢查 AGFS、VectorDB、APIKeyManager、Embedding、Ollama） |

```bash
curl http://localhost:1933/health && curl http://localhost:1933/ready
curl http://localhost:1933/api/v1/fs/ls?uri=viking:// -H "X-API-Key: your-user-key"
```

## 相關文件

- [服務端配置](../../reference/config/server.md) · [身份認證](../security/authentication.md) · [加密與公網訪問](../security/encryption-and-proxy.md)
- [向量後端](../storage/vector-backends.md) · [儲存、快取與佇列](../storage/storage-and-cache.md) · [監控與排障](../observability/monitoring.md) · [升級與遷移](upgrade.md)
