---
description: 使用 ovadmin 與 Operator 在自有 Kubernetes 叢集中部署、驗收、升級和排查企業私有化 VikingDB 與 OpenViking。
---

# 企業私有化部署

<p><VPButton text="聯絡我們獲取部署物料" href="https://github.com/volcengine/OpenViking/blob/main/docs/repository/README_CN.md#%E5%95%86%E4%B8%9A%E7%89%88%E6%9C%AC" /></p>

使用企業私有交付包（`ovadmin` + Operator）在自有 Kubernetes 叢集安裝和運維 VikingDB 與 OpenViking。開源版部署見[自建服務部署](self-hosted.md)。

```text
同步映象 → ovadmin init config & 節點打標 → 部署 VikingDB + 啟用 License → 部署 OpenViking Workspace → P0 冒煙驗收
```

## 前置條件與叢集約束

| 專案 | 要求 |
| --- | --- |
| **OS / K8s / 工具** | Linux（預設 `x86_64`）；K8s 1.24+；Helm 3.x（不支援 Helm 4）；`kubectl` 偏差 ≤ 1 個 minor |
| **Profile 與容量** | `standalone`（演示）或 `cluster`（驗收，參考起點 ≥ 3 節點 32C/256G/2T）；部署前核算 `vdb.yaml` 所有元件 `replicas × requests`（`dry-run` 不校驗容量） |
| **單叢集獨佔** | CRD、Operator 與 webhook（`vikingdb-license-guard.openviking.ai`、`managed-workload.openviking.ai`）為叢集級；後者 `failurePolicy: Fail` 會校驗同叢集內**所有** Helm 工作負載，多套環境須分叢集 |
| **外部依賴（`cluster`）** | MySQL 8.0（5.7+）、Redis 6.2.x、Kafka 3.x、ZooKeeper 3.7.2、HDFS 3.3.x（HA）、HBase 2.5.x（細則見隨包 `viking-docs/基礎元件配置要求.md`） |

> `OpenVikingWorkspace.spec.vectordb.dimension` 不自動覆蓋 `embedding.dense.dimension`，兩處須分別核對。

## 1. 獲取物料並同步映象

從[商業版本](https://github.com/volcengine/OpenViking/blob/main/docs/repository/README_CN.md#%E5%95%86%E4%B8%9A%E7%89%88%E6%9C%AC)獲取交付包與試用 License（`bin/ovadmin`、`viking-docs/`、`vikinglist`）：

```bash
export VIKING_HOME=/opt/viking-deploy CONFIG_DIR=/opt/viking-deploy/conf MATERIAL_DIR=/opt/viking-deploy/materials
export IMAGE_REGISTRY='<registry.example.com/team/viking>' PATH="${VIKING_HOME}/bin:${PATH}"

ovadmin material download --listfile "${VIKING_HOME}/vikinglist" --output-dir "${MATERIAL_DIR}"
ovadmin material import-registry --repo-dir "${MATERIAL_DIR}/repo" --registry "${IMAGE_REGISTRY}"
ovadmin material check-registry --listfile "${VIKING_HOME}/vikinglist" --image-registry "${IMAGE_REGISTRY}"
```

- 無 Docker 時用 `skopeo login` + `--skopeo-bin`；不自動建倉的 Registry（如 ECR）先 `--dry-run` 預建倉。
- **Flyway 初始化映象**不在 `vikinglist` 中，需另行同步（`apecloud/mysql:8.0.39`、`apecloud/kafka:3.8.1-debian-12-r2`、`apecloud/hbase-hmaster:v2.5.6-1.0.0`）或在 `vdb.yaml` 的 `spec.global.flywayInitImages` 指定。

## 2. 生成配置、節點打標與 HDFS 許可權

```bash
ovadmin init config --dir "${CONFIG_DIR}" --profile cluster \
  --image-registry "${IMAGE_REGISTRY}" --image-pull-secret viking-registry-secret \
  --openviking-storage-class '<storage-class-name>'

# 節點打標（cluster 至少 2 個 online + 1 個 offline）
kubectl label node '<node-name>' nodeLevel=online --overwrite
kubectl label node '<offline-node-name>' nodeLevel=offline --overwrite
```

核對 `vdb.yaml` 關鍵項：補齊 `spec.middleware.hdfs.configMapName`；未裝 `viking-infra` 時設 `spec.observability.oneAgent.enabled: false`；`spec.tbase` 不渲染 `tolerations`，帶汙點節點須用 `spec.tbase.nodeSelector` 規避。

授予 `fermat` 容器 `root` 對 HDFS `/home/vikingdb_data` 寫許可權（否則索引停在 `INIT`），並執行預檢與 Secret 初始化：

```bash
hdfs dfs -setfacl -R -m user:root:rwx,default:user:root:rwx,default:user:hadoop:rwx /home/vikingdb_data
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" check
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" init secret --all-namespaces
```

## 3. 部署 VikingDB 與啟用 License

```bash
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" setup apply --module vikingdb --dir "${CONFIG_DIR}" --dry-run
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" setup apply --module vikingdb --dir "${CONFIG_DIR}" --yes
```

二選一啟用 License（不可混用），啟用後重跑 `setup apply`：

```bash
# 離線 License（.vlic 須由當前叢集 fingerprint.json 簽發）
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" license fingerprint --system-namespace viking-system --out fingerprint.json
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" license import --system-namespace viking-system --file '<license.vlic>'

# 線上 License（一次性啟用碼，切勿落盤或留日誌）
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" license activate --system-namespace viking-system \
  --code '<activation-code>' --endpoint 'https://<license-endpoint>' --yes
```

驗證 Ready 與 VikingDB P0 冒煙：

```bash
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" cluster get vikingdb
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" doctor
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" check smoketest --target vdb --p0
```

## 4. 部署 OpenViking Workspace 與 P0 驗收

將模型配置寫入 `ov.conf.secret`（含 `embedding.dense` 與 `vlm`，見[服務端配置](../../reference/config/server.md)）並建立 Secret 後刪明文：

```bash
kubectl -n vikingdb create secret generic openviking-secrets \
  --from-file=ov.conf.secret=ov.conf.secret --dry-run=client -o yaml | kubectl apply -f -
rm -f ov.conf.secret

ovadmin -c "${CONFIG_DIR}/ovadmin.conf" setup apply --module openviking --dir "${CONFIG_DIR}" --yes
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" workspace create "${WORKSPACE_NAME}" \
  --namespace vikingdb --image '<runtime-image>' \
  --conf-template '<configmap-template>' --conf-secret openviking-secrets --wait
```

生成客戶端配置並驗收（配置合併順序：`ConfigMap Template → Secret Template → Workspace CR`；修改須改源模板後 `workspace restart`）：

```bash
export OV_CLIENT_CONF="${CONFIG_DIR}/${WORKSPACE_NAME}.ovcli.conf"
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" workspace gen-conf "${WORKSPACE_NAME}" --output "${OV_CLIENT_CONF}"
chmod 600 "${OV_CLIENT_CONF}"
ovadmin -c "${CONFIG_DIR}/ovadmin.conf" check smoketest --target openviking --p0 --openviking-conf "${OV_CLIENT_CONF}"
ov admin register-user default '<user-id>' --sudo   # 將生成的 Root Key 移到 root_api_key，User Key 填回 api_key
```

> 驗收標準：節點/Pod/CR 全部 `Ready`、`check-registry` 無缺映象、`license status` 為 `Active`、`doctor` 與 VikingDB/OpenViking 雙 P0 均通過。

## 升級與常見故障排查

- **變更與升級**：模型憑據改模板後 `workspace restart`；VikingDB 變更改 `vdb.yaml` 後 `--dry-run` 再 `setup apply`；大版本升級先記錄基線並備份資料與外部基礎設施，在新目錄 `init config` 遷入配置按隨包 `Viking升級說明.md` 執行（**映象降級不保證資料相容**）。

| 現象 | 處理方式 |
| --- | --- |
| `ImagePullBackOff` / 映象校驗失敗 | 核對字首、交付 tag、同步結果與 pull Secret |
| `tbase-api` / `tbase-scan` `Pending` | 用 `spec.tbase.nodeSelector` 排程至無汙點節點（不渲染 `tolerations`） |
| `namespaces "viking-infra" not found` | 設 `spec.observability.oneAgent.enabled: false` |
| License 非 Active / `checksum mismatch` | 按當前叢集 fingerprint 重籤 `.vlic`，或線上 `license renew <叢集名> --yes` |
| 索引停在 `INIT`（`VectorDBReady=False`） | 查 fermat 日誌並授予 `root` 對 HDFS `/home/vikingdb_data` 寫許可權 |
| 修改 Deployment 被 webhook 拒絕 | 改 `vdb.yaml` 走 `setup apply`，勿直接改受管工作負載 |
| `/tmp/openviking-operator-install.yaml: permission denied` | 指定 `TMPDIR=<自有目錄>` 重新執行 |
| Root Key 讀資料失敗 / 模型修改未生效 | 改用 User/Admin Key；改模板後執行 `workspace restart` |

## 相關文件

- [自建服務部署](self-hosted.md) · [升級與遷移指南](upgrade.md) · [備份與恢復運維手冊](../storage/backup-and-restore.md)
