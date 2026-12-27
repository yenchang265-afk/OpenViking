---
description: 理解 OpenViking 基於信封加密的靜態資料加密、三層金鑰架構，以及 Skill 與 Session 的隱私配置自動脫敏和讀取還原機制。
---

# 安全與隱私

<script setup>
import EncryptionFlowDiagram from '../../.vitepress/theme/components/EncryptionFlowDiagram.vue'
import KeyHierarchyDiagram from '../../.vitepress/theme/components/KeyHierarchyDiagram.vue'
</script>

OpenViking 提供兩層互補的資料保護機制：**靜態資料加密（信封加密）** 負責在儲存層按租戶隔離並加密檔案；**隱私配置與自動脫敏**負責將敏感憑據從 Skill 與 Session 正文中剝離為佔位符，並按需在讀取時還原。

## 靜態資料加密

啟用加密後，RAGFS 在檔案落盤前執行加密、在授權讀取時透明解密。客戶端 API 保持不變：授權讀取仍返回明文，金鑰不可用或密文校驗失敗會返回錯誤，未攜帶加密頭的歷史明文檔案仍可直接讀取（不會自動遷移加密）。

### 三層金鑰架構

OpenViking 採用三層信封加密（Envelope Encryption）體系：

<KeyHierarchyDiagram />

| 層級 | 作用域 | 作用 |
| --- | --- | --- |
| **Root Key（根金鑰）** | 每例項 1 個 | 系統主金鑰，用於派生全部帳號金鑰 |
| **Account Key（帳號金鑰）** | 每帳號 1 個 | 由 Root Key 與 `account_id` 經 HKDF-SHA256 獨立派生，實現租戶金鑰隔離 |
| **File Key（檔案金鑰）** | 每次寫入 1 個 | 一次性隨機 AES-256-GCM 金鑰，加密檔案內容後由 Account Key 封裝 |

三種金鑰提供方負責在啟動時載入或解封 Root Key（日常檔案讀寫不會呼叫 KMS 派生帳號金鑰）：

| 金鑰提供方 | 適用場景 | Root Key 儲存方式 |
| --- | --- | --- |
| `volcengine_kms` | 火山引擎雲部署（生產推薦） | 經火山引擎 KMS 加密後存入本地 `key_file` |
| `local` | 開發環境、單節點部署 | 本地金鑰檔案（如 `~/.openviking/master.key`） |
| `vault` | 其他多雲 / 自建 KMS | 經 HashiCorp Vault Transit 加密後存入 Vault KV |

金鑰初始化命令與完整配置見[加密與公網代理指南](../operate/security/encryption-and-proxy.md)及[服務端配置](../reference/config/server.md)。

### 讀寫加密流程

啟動階段解封 Root Key 後，由 RAGFS `EncryptionWrappedFS` 透明處理受保護後端的檔案讀寫：

<EncryptionFlowDiagram mode="write" />

1. 用 Root Key 與 `account_id` 經 HKDF-SHA256 派生 Account Key（執行時可記憶體快取）。
2. 生成本次寫入專屬的隨機 File Key 與 nonce。
3. 使用 File Key 對內容做 AES-256-GCM 加密，並用 Account Key 封裝 File Key。
4. 按 `OVE1` 封裝格式落盤（4 位元組魔數 `OVE1`、1 位元組版本 `0x01`、1 位元組提供方標識、封裝後的 File Key、nonce 與密文）。

<EncryptionFlowDiagram mode="read" />

讀取時，以 `OVE1` 開頭的檔案會先由 Account Key 解封 File Key 再做認證解密；不帶 `OVE1` 頭的舊檔案按明文返回。帳號 A 的金鑰無法解密帳號 B 的密文。

### 加密邊界與注意事項

- **僅覆蓋已啟用的檔案後端**：不會自動加密獨立向量庫（向量記錄可能包含摘要和記憶正文）、執行日誌或匯出的 OVPack 檔案。
- **逐後端核查**：主備多寫模式下的備份後端（backup）可單獨關閉加密，部署時需逐一確認每個儲存後端的加密配置。
- **不自動重加密存量明文**：開啟加密僅保護後續寫入，存量明文需單獨遷移或重寫。
- **縱深防禦而非替代鑑權**：獨立帳號金鑰用於補充租戶訪問控制，不能替代身份認證與儲存許可權管理。

## 隱私配置與自動脫敏

隱私配置將 API Key、Token 等敏感值從 Skill 和 Session 內容中分離出來：敏感值按版本儲存在使用者空間的隱私配置中，正文僅保留佔位符，讀取時按需還原。該機制**不等同於儲存加密**，需要落盤加密時應與靜態資料加密配合使用。

### 儲存結構與版本語義

隱私配置位於使用者空間內，按 `category`（`skill`、`session` 或 `credential`）和 `target_key`（技能名、會話 ID 或如 `github`/`database` 等憑據名）組織：

```text
viking://user/{user_id}/privacy/{category}/{target_key}/
├── .meta.json          # active_version、latest_version、labels
├── current.json        # 當前生效的完整 values 快照
└── history/
    ├── version_1.json
    └── version_2.json
```

- **`upsert` 語義**：每次寫入以傳入的 `values` 作為**完整快照**（非區域性補丁，省略的舊鍵不會保留在新版本中）。若 `values` 與當前版本完全一致則不新建版本；有變化則新建並立即啟用。
- **`activate` 語義**：將指定歷史版本寫回 `current.json` 並更新 `active_version`。該操作僅切換 OpenViking 使用的值，不會輪換或撤銷外部服務中的金鑰。

### 脫敏模式與敏感值識別

自動脫敏預設關閉（`mode=off`），佔位符還原預設開啟（`restore=true`）。可通過使用者設定（settings）配置 `privacy`，或通過 `server.user_config_defaults.privacy` 指定全域預設值（使用者級設定優先）：

| `mode` | 自動發現新敏感值的範圍 | 匹配已登記敏感值的範圍 |
| --- | --- | --- |
| `off`（預設） | 關閉 | 關閉 |
| `registered` | 關閉 | Skill、Session |
| `auto`（推薦） | Skill、Session | Skill、Session |
| `auto_strict` | Skill、Session | Skill、Session、普通檔案寫入、資源匯入與預設讀取 |

關鍵識別與匹配規則：

- **`restore` 獨立生效**：開啟時，對 Skill 和 Session 傳入 `raw=true` 讀取會嘗試還原佔位符（`ov privacy resolve` 不受 `mode` 和 `restore` 限制）。
- **內建與自定義檢測器**：內建憑據格式檢測器覆蓋 OpenViking 自身金鑰（User Key、`ovrk_` Root Key、`ovgw_`/`ovgm_` 閘道器金鑰、OAuth Token）、火山引擎與方舟金鑰、JWT、私鑰以及源自 [Betterleaks](https://github.com/betterleaks/betterleaks) 規則集的常見雲平臺/模型商/程式碼託管字首 Token。無固定格式憑據（密碼、無 `ovrk_` 字首的舊 Root Key、無字首金鑰）不會被自動發現，需登記到 `credential` 或通過 `custom_rules` 新增規則；特定值可通過 `never_mask` 排除。
- **匹配引擎（`PrivacySanitizer`）**：不憑欄位名猜測敏感性；只有當前生效（active）且長度不少於 6 個 Unicode 字元的字串值會參與全文子串替換（更短的值仍可儲存並顯式呼叫 `resolve` 讀取）。個人 `credential` 優先於當前 Skill/Session 中符合憑據格式的值；匹配遵循詞邊界規則（ASCII 字元緊貼中文等文字時仍視作獨立詞），底層基於 RAGFS 的 Rust Aho-Corasick 實現並在 PyO3 掃描時釋放 GIL，按使用者快取匹配表（本地變更立即失效，多 Worker 間的同步以 3,600 秒 TTL 兜底）。

### Skill 與 Session 的脫敏與還原鏈路

| 物件 | 寫入脫敏鏈路 | 讀取還原鏈路（`raw=true` 且 `restore=true`） |
| --- | --- | --- |
| **Skill**（`add_skill`） | 僅掃描 `SKILL.md` 正文（預設規則檢測，可設 `OPENVIKING_SKILL_PRIVACY_EXTRACTION_METHOD=vlm` 切換為模型抽取），保留 `name`/`description` 後設資料，不會掃描附帶的其他附件檔案；命中片段替換為 <code>&#123;&#123;ov_privacy:skill:&#123;skill_name&#125;:&#123;field_name&#125;&#125;&#125;</code>。更新技能時會合並新發現的欄位，並保留原有欄位與歷史版本。 | 按路徑字尾 `/skills/{name}/SKILL.md` 匹配。已存在且非空的值會直接替換；當該技能存在 `current` 配置且出現未解析佔位符或未被正文引用的配置項時，在末尾追加 `[Privacy Config Notice]`（`Missing config` / `Configured but not referenced in content`）。 |
| **Session**（`add_message`） | 在工具輸出外接和訊息落盤前，掃描 `TextPart`、`ContextPart` 摘要以及 `ToolPart` 輸入輸出中的巢狀字串。優先替換為已登記的個人 `credential` 佔位符（如 <code>&#123;&#123;ov_privacy:alice:viking://~/privacy/credential/github#/values/pat&#125;&#125;</code>），否則替換為 <code>&#123;&#123;ov_privacy:session:&#123;session_id&#125;:&#123;field_name&#125;&#125;&#125;</code>。 | 匹配 `messages.jsonl`、`history/archive_*/messages.jsonl` 與 `tool-results/{id}/output.txt`。當佔位符完整佔據工具輸入的整個欄位值時，按原始 JSON 型別還原；缺失值、指向其他使用者或跨會話的佔位符保持原樣。 |

讀取還原僅作用於返回結果，不改寫儲存檔案。由於佔位符動態指向 `current.json`，輪換欄位值或切換歷史版本後，後續讀取歷史記錄也會即時應用最新生效值。

## 相關文件

- [加密與公網代理指南](../operate/security/encryption-and-proxy.md) — 火山引擎 KMS、Local 與 Vault 配置步驟
- [多租戶與訪問控制](multi-tenant-and-access.md) — 帳號、使用者與 ACL 隔離模型
- [管理與 ACL API](../reference/api/privacy.md) — 隱私配置與使用者設定介面
- [架構與儲存](architecture.md) — 雙層 RAGFS 與向量儲存邊界
