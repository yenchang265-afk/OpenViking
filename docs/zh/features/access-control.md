---
description: 為帳號啟用資源 ACL、管理使用者與使用者組對 viking://resources/ 的許可權，並安全完成團隊內與跨團隊知識共享。
---

# 訪問控制與知識共享

訪問控制列表（ACL）用於控制同一帳號內哪些使用者或使用者組可以讀取、寫入或管理共享資料（`viking://resources/...`）。個人記憶、私有資料與 Peer 目錄始終保持使用者隔離邊界，不支援配置共享資料 ACL；如需分享其中經驗，由所有者整理後釋出到已授權的共享目錄。

許可權繼承與目錄移動語義見[多租戶與訪問控制概念](../concepts/multi-tenant-and-access.md)，完整 HTTP/SDK 介面見[管理與 ACL API](../reference/api/acl.md)。

## 共享方式選擇

| 場景 | 推薦方式 |
| --- | --- |
| 同一帳號內共享資料 | 釋出到 `viking://resources/...`，通過 ACL 授權 `user:<id>` 或 `group:<id>` |
| 同一帳號內共享個人經驗 | 所有者從個人記憶整理為可讀文件，釋出到 `viking://resources/...` |
| 跨帳號交付知識 | 來源方交付已確認內容或匯出包；目標方使用自身憑據匯入並設定目標 ACL |
| 多人持續共建團隊記憶 | 由應用/Agent 工作流編排篩選、釋出與更新（不支援自動合併不同使用者的私有記憶） |

## 前置條件

先完成[租戶、使用者與 Peer 隔離](tenancy-and-peers.md)（需先啟用[身份認證配置](../operate/security/authentication.md)），準備好團隊管理員（`acme-admin`）和普通使用者（`acme-alice`、`acme-bob`）的 CLI 連線。帳號管理員對共享資料保留隱式 `manage` 許可權，驗證 ACL 限制時請使用普通 `USER` 身份。

## 1. 開啟帳號 ACL

帳號 ACL 檢查預設**關閉**，單獨寫入許可權條目不會自動開啟開關。由帳號 `ADMIN`（或 `ROOT`）通過 Admin API 開啟：

```bash
export OV_URL="http://127.0.0.1:1933"
read -r -s ADMIN_KEY

curl -sS -X PATCH "$OV_URL/api/v1/admin/accounts/acme/configuration" \
  -H "X-API-Key: $ADMIN_KEY" \
  -H "Content-Type: application/json" \
  -d '{"settings":{"acl":{"enabled":true}}}'
# 確認返回 result.settings.acl.enabled 為 true

unset ADMIN_KEY
```

## 2. 建立受限共享目錄

預設情況下，`viking://resources/` 對當前帳號全員授予 `manage`，子目錄繼承父目錄許可權。通過 `acl_mode: "restricted"` 截斷繼承並顯式指定成員許可權：

```bash
ov config switch acme-admin
ov mkdir viking://resources/team-knowledge \
  --acl '{"acl_mode":"restricted","entries":[{"principal":"user:alice","level":"manage"},{"principal":"user:bob","level":"read"}]}'
```

| 許可權級別 | 允許的操作 |
| --- | --- |
| `read` | 讀取、列目錄與檢索（`ls`、`read`、`find`、`search`） |
| `write` | 包含 `read`，以及寫入、建立、刪除或移動檔案 |
| `manage` | 包含 `write`，以及管理 ACL、刪除或移動目錄 |

隨時檢查目錄直接授權與生效許可權：

```bash
ov acl get viking://resources/team-knowledge
```

## 3. 調整授權、撤銷與使用者組許可權

對該目錄擁有 `manage` 許可權的成員（本例為 Alice）可增刪或調整許可權：

```bash
ov config switch acme-alice

# 授予 Bob 寫入許可權
ov acl grant viking://resources/team-knowledge --principal user:bob --level write

# 降回只讀
ov acl grant viking://resources/team-knowledge --principal user:bob --level read

# 撤銷 Bob 的直接授權
ov acl revoke viking://resources/team-knowledge --principal user:bob
```

許可權生效要點：

- 許可權索引更新可能存在數秒延遲；撤銷後若立即驗證仍可讀，可間隔 2 秒重查。
- `ov acl revoke` 僅移除當前節點上的直接授權條目；來自父目錄或使用者組的許可權仍會生效，且不會刪除使用者已下載的副本。
- **使用者組授權：** 協作規模較大時，管理員可通過[管理與 ACL API](../reference/api/admin.md)建立帳號內使用者組，並將目錄授權給 `group:<group_id>`。成員變更從下一次請求生效，無需重籤 API Key 或修改目錄 ACL。

## 4. 帳號內釋出與共享知識

釋出後的共享資料獨立維護，不隨個人記憶自動同步。若上一步撤銷了 Bob 許可權，先恢復其 `read` 許可權，再按內容來源選擇釋出方式。

### 方式 A：服務端直接複製個人資料

若文件已在 Alice 個人資料目錄（`viking://~/resources/...`），無需下載即可直接在服務端複製（需源路徑 `read` 與目標路徑 `write`/`manage` 許可權）：

```bash
ov config switch acme-alice

# 複製單檔案
ov mkdir viking://resources/team-knowledge/cape-review
ov cp viking://~/resources/cape-review/cape-review.md \
  viking://resources/team-knowledge/cape-review/cape-review.md -o json

# 或將整個目錄複製到已存在的父目錄
ov cp -r viking://~/resources/cape-review \
  viking://resources/team-knowledge/cape-review -o json
```

服務端複製會連同已有向量記錄一起復制，並非同步重新整理目標父目錄摘要（響應中的 `semantic_status` 為 `queued` 或 `failed` 並附 `semantic_error`）。複製生成獨立副本，後續修改互不同步；單檔案複製會覆蓋同名目標，目錄複製會合並並保留目標獨有檔案，詳見[檔案系統 API](../reference/api/filesystem.md)。

### 方式 B：整理個人記憶並匯入本地草稿

1. **檢索並整理（Alice）：**
   ```bash
   ov config switch acme-alice
   ov find "Cape 專案的評審約定" --uri viking://~/memories
   ov read "<記憶 URI>"
   ```
   核對後整理為獨立 Markdown（`cape-review.md`），僅保留已確認事實及 Bob 有權訪問的引用（勿把私有記憶 URI 直接暴露給外部讀者）。
2. **匯入到受控共享目錄（Alice）：**
   ```bash
   ov add-resource ./cape-review.md \
     --to viking://resources/team-knowledge/cape-review --wait
   ov tree viking://resources/team-knowledge/cape-review
   ```
3. **驗證檢索與許可權邊界（Bob）：**
   ```bash
   ov config switch acme-bob
   ov find "Cape 專案評審應採用什麼格式？" \
     --uri viking://resources/team-knowledge/cape-review
   ov read "<共享正文 URI>"
   ```
   確認 Bob 可檢索並讀取該文件，同時在只讀許可權下無法寫入 `team-knowledge`，也無法訪問 `viking://user/alice/...`。
4. **維護後續更新（Alice）：**
   服務端複製的資料可再次執行 `ov cp`；本地匯入的資料可通過 `replace` 原地更新並保留目錄 ACL：
   ```bash
   ov config switch acme-alice
   ov write "<共享正文 URI>" --from-file ./cape-review.md --mode replace --wait
   ```

## 5. 跨帳號交付知識

ACL 嚴格限定在單個帳號內，`acme` 無法直接授權 `beta` 的使用者。跨團隊交付步驟：

1. 通過團隊約定渠道將確認後的檔案（或通過 [OVPack 匯入匯出](ovpack.md) 生成的匯出包）交給目標團隊維護人。
2. 在 `beta` 中開啟 ACL、建立受限目錄，並由 `beta` 成員以自己的憑據匯入：
   ```bash
   ov config switch beta-admin
   ov add-resource ./cape-review.md \
     --to viking://resources/team-knowledge/cape-review --wait
   ```

不同帳號各自維護獨立副本。若多個小組需長期共同維護同一份資料，建議放在同一個帳號內，通過使用者組與 ACL 劃定邊界。

## 相關文件

- [身份認證配置](../operate/security/authentication.md)
- [租戶、使用者與 Peer 隔離](tenancy-and-peers.md)
- [多租戶與訪問控制概念](../concepts/multi-tenant-and-access.md)
- [管理與 ACL API 參考](../reference/api/acl.md)
- [OVPack 匯入匯出](ovpack.md)
