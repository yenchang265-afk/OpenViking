---
description: 理解 OpenViking 的多租戶身份模型（帳號、使用者、Peer 與角色）、認證模式以及層次化資源訪問控制（ACL）。
---

# 多租戶與訪問控制

單個 OpenViking Server 通過帳號（`account`）與使用者（`user`）兩層身份邊界隔離與共享資料，並在 `viking://resources/` 共享區提供可選的**資源訪問控制（ACL）**，滿足多團隊隔離與團隊內精細授權需求。

## 身份模型與角色

### 身份層級

- **`account_id`（租戶邊界）**：最外層隔離單元，對應工作區、團隊或客戶。不同帳號之間的全部資料（`resources`、`user`、`agent`、`sessions`）預設嚴格隔離，底層儲存路徑自動帶有 `/local/{account_id}/...` 字首。
- **`user_id`（使用者邊界）**：帳號內的使用者隔離邊界，隔離記憶、私有資源、私有技能與會話。即便是 `ADMIN`，呼叫資料介面時也只能訪問自己的使用者空間。
- **`peer_id`（使用者內子範圍）**：標識當前使用者下的互動物件（`viking://user/{user_id}/peers/{peer_id}/...`），絕不建立新租戶也不改變使用者身份。設定 `X-OpenViking-Actor-Peer: <peer_id>`（或 SDK/CLI 的 `actor_peer_id`）可將 `peers/` 目錄的檔案操作與檢索限定到該單個 Peer，但不改變使用者自有記憶、私有/共享資源、技能與會話歸屬。身份路徑段須為合法的單段標識（如 `web-visitor-alice`）。

### 角色

| 角色 | 作用域 | 核心許可權 |
| --- | --- | --- |
| `ROOT` | 全域 | 建立/刪除帳號、管理使用者與系統運維；在 `api_key` 模式下未繫結租戶使用者，**不能**呼叫租戶級資料 API |
| `ADMIN` | 單個帳號 | 管理本帳號內的使用者與金鑰；對 `viking://resources/...` 隱式擁有 `manage`；以自身使用者身份呼叫資料 API |
| `USER` | 單個帳號 | 訪問本人 user/peer/session 資料及本帳號內被授權的共享資源與共享技能 |

## 認證模式

| 模式 | 配置 | 身份來源 | 說明 |
| --- | --- | --- | --- |
| `api_key` | `server.auth_mode = "api_key"` + `root_api_key` | Root Key 或 User/Admin Key | 服務端直接從金鑰解析出 `account_id`、`user_id` 與角色；該模式下不要傳遞 `X-OpenViking-Account` / `X-OpenViking-User` |
| `trusted` | `server.auth_mode = "trusted"` | 上游受信網關注入 `X-OpenViking-Account` 與 `X-OpenViking-User` | 配置並校驗通過 `root_api_key` 時，上游可通過 `X-OpenViking-Role` 宣告 `user` 或 `admin` 角色；宣告 `X-OpenViking-Role: root` 會被拒絕 |
| 開發模式 | `auth_mode = "api_key"` 且未設 `root_api_key` | 固定為 `default/default`（`ROOT`） | 僅允許繫結 localhost，**不能**當作正式單租戶生產模式 |

### 常見整合選型

| 場景 | 推薦模式 |
| --- | --- |
| 單例項繫結單一使用者（如 OpenClaw 外掛） | User API Key（由服務端從金鑰解析出身份，可選配置 `peer_prefix` 作為執行時標籤） |
| 多使用者閘道器或機器人服務（如 VikingBot） | 按使用者配置獨立連線（`api_key_type: "user"`）或由受信入口走 `trusted` 身份透傳（`api_key_type: "root"`） |
| 上游統一認證 / API 閘道器 | `trusted` 模式並由網關注入身份頭 |
| 本機單人快速體驗 | 本機開發模式 |

共享同一個 User Key 的多名聊天參與者仍屬於同一個 OpenViking 使用者；`actor_peer_id` 只限定 `peers/` 目錄的訪問範圍，不會將該使用者的個人記憶或共享資源按參與者彼此隔離。

## 共享與隔離邊界

<TenantHierarchyDiagram />

| 資料空間 | 跨帳號共享 | 帳號內共享 | 預設隔離邊界 |
| --- | --- | --- | --- |
| 共享資源（`viking://resources`） | 否 | 預設共享，可通過 ACL 收緊 | 帳號 / ACL |
| 使用者資源（`viking://user/{user_id}/resources`） | 否 | 否（需移入 `viking://resources` 才能共享） | 使用者 |
| Peer 資源（`viking://user/{user_id}/peers/{peer_id}/resources`） | 否 | 否 | 使用者 / Peer |
| 記憶（`~/memories`、`peers/.../memories`） | 否 | 否 | 使用者 / Peer |
| 私有技能（`viking://user/{user_id}/skills`） | 否 | 否 | 使用者 |
| 共享技能（`viking://agent/skills`） | 否 | 是（受許可權約束） | 帳號 |
| 會話（`viking://user/{user_id}/sessions`） | 否 | 否 | 使用者 / 會話 |

檔案系統操作與語義檢索共享同一套租戶、屬主、Actor Peer 與 ACL 過濾規則，保證 **“能搜到什麼”與“能讀到什麼”始終一致**。

## 資源訪問控制（ACL）

ACL 採用協作文件式繼承模型，用於在單個帳號內按目錄或檔案授權。ACL 永遠不跨越帳號邊界，且**僅作用於 `viking://resources/...`**（私有目錄 `viking://user/{user_id}/resources/...` 不接受 ACL）。

### 帳號開關、根規則與隱式管理權

- **帳號總開關（`acl.enabled`）**：預設關閉。關閉時不執行 ACL 鑑權和檢索過濾，但索引寫入仍按規則維護 ACL 後設資料，後續開啟無需遷移歷史資料。
- **不可變根規則**：`viking://resources` 固定為 `user:* = manage`，子節點預設繼承直至遇到 `restricted` 邊界。
- **隱式管理權**：帳號的 `ADMIN` 對所有 `viking://resources/...` 隱式擁有 `manage` 許可權（不寫入 ACL 條目，也無法被撤銷），確保許可權配置失誤時始終能夠由管理員恢復。

### 授權主體（Principal）與許可權級別

| 授權主體（Principal） | 含義 |
| --- | --- |
| `user:{user_id}` | 當前帳號內的特定使用者 |
| `group:{group_id}` | 呼叫方宣告的帳號內使用者組 ID（非巢狀分組；成員變動在下次請求傳入 `RequestContext.group_ids` 時即時生效，無需重寫存量記錄） |
| `user:*` | 當前帳號內任意使用者（不支援 `group:*`） |

許可權級別逐級包含（索引中編碼為 `{mask}:{principal}`）：

| 級別 | 位掩碼 | 允許操作 |
| --- | --- | --- |
| `read` | `1` | `read`、`stat`、`ls`、`tree`、`find`、`search`、`grep`、`glob` |
| `write` | `3` | 包含 `read` + 寫入、建立、`mkdir`、修改 tags |
| `manage` | `7` | 包含 `write` + 刪除/移動檔案或目錄、管理 ACL |

寫入請求鑑權通過後，其派生的非同步解析與語義任務會保留原呼叫者的使用者組身份，並僅在系統內部維護派生語義檔案時顯式繞過 ACL 檢查，而不會將呼叫者提權為 `ADMIN`。

### 繼承規則與 `acl_mode`

每個共享資源節點的有效許可權由下式決定：

```text
effective(node) = direct(node) + (acl_mode(node) == "restricted" ? empty : inherited(node))
```

| `acl_mode` | 行為語義 |
| --- | --- |
| `none` | 尚未寫入顯式 ACL 欄位；開啟 `acl.enabled` 後按根目錄的預設規則繼承計算 |
| `inherit` | 合併當前節點直接授權與父節點有效許可權 |
| `restricted` | 僅應用直接授權；但仍後臺保留並持續重新整理 `inherited(node)`，退出 `restricted` 時立即恢復最新父級許可權 |

核心繼承約束：

- 後代節點繼承的是父節點的**有效許可權**，無法繞過中間節點的 `restricted` 邊界。
- 擁有 `manage` 許可權的使用者可在 `inherit` 與 `restricted` 間切換，但不能設定 `none` 繞過父級許可權。
- 建立內容不會自動賦予建立者額外許可權；未顯式傳入 ACL 時，新節點的直接授權為空，僅繼承父目錄有效許可權。
- 複製與移動**不攜帶源 ACL**：已有目標保留原 ACL，新建目標繼承目標父目錄 ACL，移入個人私有區則清空 ACL。

### 檔案操作與檢索過濾

- **子樹校驗與逐項校驗**：刪除或移動目錄只需驗證該目錄本身的 `manage` 許可權（覆蓋整棵子樹，包括其中的 `restricted` 子節點）。`copy` 會先檢查源目錄下是否存在呼叫者無權讀取的節點，若存在則拒絕整個複製操作。`ls`、`tree` 與批次列舉則會逐項核驗有效 ACL，因為開放目錄下可能巢狀受限子目錄；目錄的 `stat.count` 僅統計當前使用者可見的記錄。
- **索引原生標量過濾**：ACL 欄位（`acl_mode`、`acl_direct_grants`、`acl_inherited_grants`，空列表編碼為 `["none"]`）直接儲存在上下文向量集合中，無需維護獨立的 ACL 集合。重新向量化與普通內容覆蓋寫均會保留已有的直接授權。
- **支援深層定向共享檢索**：檢索引數 `target_uri` 僅用於限定搜尋範圍；即使呼叫者沒有中間目錄的讀取許可權，依然可以搜到深層單獨授權給自己的檔案。
- **最終一致性**：ACL 隨索引更新，每次讀取基於索引返回的單份快照生效，不跨副本阻塞，不保證強一致。

## 相關文件

- [Viking URI](viking-uri.md) — 帳號、使用者、Peer 與共享區規範路徑
- [身份認證指南](../operate/security/authentication.md) — 配置 `api_key`、`trusted` 模式、帳號與金鑰管理
- [租戶、使用者與 Peer 隔離](../features/tenancy-and-peers.md) — 管理帳號、使用者、角色與 Peer 作用域
- [訪問控制指南](../features/access-control.md) — 管理使用者組、目錄授權與受限邊界
- [管理與 ACL API](../reference/api/acl.md) — HTTP、SDK 與 CLI 完整介面
- [安全與隱私](security-and-privacy.md) — 多租戶下的靜態加密與隱私脫敏機制
