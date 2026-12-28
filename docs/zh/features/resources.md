---
description: 將文件和程式碼倉庫匯入 OpenViking，規範 Resource 目錄組織，配置 Watch 自動重新整理，並用 OpenViking Assets 宣告式同步多倉知識庫。
---

# 資源匯入與組織

OpenViking 將文件、網站、程式碼倉庫、資料集和編譯產出的知識庫統一作為 **Resource** 管理在 `viking://` 空間下。本指南涵蓋四項核心實踐：

1. 匯入資源並驗證語義檢索、原文讀取與來源核對。
2. 按可見範圍與分類約定組織 Resource 目錄，避免多 Agent 重複建目錄。
3. 使用 Watch 持續重新整理會變化的遠端來源。
4. 使用 OpenViking Assets 以宣告式 YAML 復現和同步多倉知識庫。

支援的檔案格式、完整 HTTP/SDK 引數、Watch 介面與 Assets 解析協議見[資源與內容 API](../reference/api/resources.md) 和[快照、OVPack 與 Assets API](../reference/api/ovpack.md)。

## 前置條件

- **OpenViking 服務與 CLI**：按[快速開始](../getting-started/quickstart.md)完成連線配置，當前帳號需具備目標目錄的寫入和讀取許可權。
- **模型配置**：資源處理、語義索引和回答生成會呼叫已配置的 Embedding 與 VLM 模型。
- **可選 Agent（`ov chat`）**：如需用 VikingBot 驗證端到端回答，按 [VikingBot](../agents/vikingbot.md) 啟用並連線同一 OpenViking 服務。

## 匯入並驗證資源

建議先用四份虛構的“燈塔專案”樣例走完 **匯入 → 檢索 → 讀原文 → 回答 → 核對來源** 閉環，再換成業務資料。

### 1. 匯入目錄

下載並解壓[燈塔專案資料包](/quickstart/lighthouse-zh-v1.zip)，匯入獨立演示路徑。`--wait` 會等待解析與索引完成：

```bash
unzip lighthouse-zh-v1.zip
ov add-resource ./lighthouse-zh --to viking://resources/onboarding-zh-v1 --wait
ov tree viking://resources/onboarding-zh-v1
```

每份 Markdown 會處理為同名子目錄：

```text
viking://resources/onboarding-zh-v1/
├── project/project.md
├── feedback/feedback.md
├── meeting/meeting.md
└── limits/limits.md
```

若 `--wait` 超時，用返回的 `task_id` 執行 `ov task status <task_id>` 查詢進度（見[系統與運維 API](../reference/api/system-and-ops.md)）。任務達到 `completed` 前，不要把空檢索結果誤判為匯入失敗。

### 2. 檢索、讀原文並核對回答

將檢索範圍限定到剛匯入的目錄，再根據命中 URI 開啟原文核對依據：

```bash
ov find "燈塔專案怎樣收集反饋，開始試點前要準備什麼？" \
  --uri viking://resources/onboarding-zh-v1

ov read viking://resources/onboarding-zh-v1/project/project.md
ov read viking://resources/onboarding-zh-v1/meeting/meeting.md
ov read viking://resources/onboarding-zh-v1/feedback/feedback.md
```

用 VikingBot 驗證端到端有據回答：

```bash
ov chat --session lighthouse-resources-v1 -m "請只使用 viking://resources/onboarding-zh-v1 的資料，先進行語義檢索，再讀取相關原文，依次回答：反饋由誰在什麼時候匯出？試點開始前要準備什麼？試點何時結束、預算多少？每項結論列出完整來源 URI，資料未說明的內容請標為尚未確定。"
```

對照原文核對回答事實與來源：

| 問題型別 | 問題 | 預期事實 | 來源 |
| --- | --- | --- | --- |
| 單份資料 | 誰在什麼時候匯出反饋？ | 試點管理員每週五匯出，並交給專案負責人 | `feedback/feedback.md` |
| 多份資料 | 試點開始前要準備什麼？ | 離線安裝包、本地儲存目錄、反饋登記模板、一次離線匯出演練 | `project/project.md`、`meeting/meeting.md` |
| 尚無答案 | 試點何時結束、預算多少？ | 兩項均尚未確定 | `meeting/meeting.md` |

### 3. 新增與更新引數約定

- 一個邏輯來源只保留一個穩定根目錄，寫入前可用 `ov ls` 或 `ov stat` 檢查目標是否已存在。
- 新增來源優先使用 `parent` 指定父目錄；同步固定來源或需要直接指定目錄名時再使用精確 `to`。
- 預期父目錄尚不存在時，CLI 傳 `--parent-auto-create`，SDK/API 傳 `create_parent=true`（MCP 的 `parent` 會自動建目錄）。
- `reason` 說明新增意圖與用途；`tags` 僅在請求或策略明確要求時傳入。
- 帳號管理員可通過 `user_config_defaults.add_targets.resource_uri` 配置預設寫入目錄，身份級 `add_targets.resource_uri` 可覆蓋預設值；顯式傳入的 `to` 或 `parent` 始終優先。

## 組織 Resource 目錄

目錄結構決定可見範圍、檢索邊界和協作方式。以下約定**僅適用於 Resource**，不要套用到 `memories/`（由記憶 Schema 組織）或 `skills/`（通過 `add_skill` / `ov add-skill` 安裝）。

### 可見範圍

| 位置 | 可見範圍 | 用途 |
| --- | --- | --- |
| `viking://resources/` | 當前帳號共享 | 多個身份共同使用的資料，細粒度許可權由 ACL 控制 |
| `viking://~/resources/` | 當前認證身份私有 | 個人或單個 Agent 獨立使用的資料 |
| `viking://~/peers/<peer>/resources/` | 當前身份下的指定 peer | 與穩定互動物件關聯的資料 |

OpenViking 中的 `user` 是經過認證的上下文所有者（人、Agent、應用或服務），`viking://~` 始終指向當前請求身份自己的空間。`account_id` 本身就是團隊邊界，無需再套 `teams/<team>/`。切勿把密碼、Token 或私鑰作為普通 Resource 上傳。

### 常用目錄約定

按需建立以下分類目錄即可，既可直接放在 Resource 根目錄下，也可放在可選協作容器 `projects/<project>/` 下（僅在專案名穩定且多身份共享時使用，不替代帳號或 ACL 許可權控制）。統一命名可防止不同 Agent 建出 `doc`、`docs`、`documents`、`pdfs` 等同義目錄：

| 目錄 | 內容 | 邊界 |
| --- | --- | --- |
| `repos/` | 完整程式碼倉庫 | 保留倉庫內部結構，不按程式語言拆分 |
| `docs/` | 手冊、規範、Office 文件、論文、文件快照 | 復現程式碼放 `repos/`，資料集放 `datasets/` |
| `sites/` | 按 URL、域名或 Feed 匯入/重新整理的網頁樹 | 單個離線文件放 `docs/` |
| `wiki/` | 經歸納、去重、重組並建索引的知識庫 | LLM Wiki 等 `ov compile` 穩定輸出；原始來源保留在原目錄 |
| `datasets/` | 表格、語料、評測集、結構化歸檔、點雲/GIS 觀測資料 | 批次結構化與分析資料 |
| `media/` | 供直接觀看或收聽的圖片、音訊、影片成品 | 可編輯原始檔和工程產物放 `artifacts/` |
| `artifacts/` | 非文件工程產物（圖紙、CAD、3D 模型、場景、模板、品牌素材） | 暫未支援的格式可通過物件儲存 Connector 儲存 |
| `items/` | 按商品、產品、SKU 等業務物件組織的實體集合 | 批量表格放 `datasets/` |
| `people/` | 按人物、客戶、聯絡人組織的實體集合 | 可見性與敏感資訊仍由 user 空間、帳號和 ACL 控制 |
| `inbox/` | 當前身份尚未歸類的 Resource | 僅建議放在 `viking://~/resources/` |
| `projects/<project>/` | 專案協作容器 | 可選，在其下繼續複用上述分類目錄 |

- **實體集合**：按領域命名（如 `items/`、`people/`、`companies/`）。使用商業版 VikingDB 時，可用 `as_item=true` 宣告實體目錄，通過[檢索 API](../reference/api/retrieval.md) 按單個實體返回。
- **時間序列資料**：日報、郵件歸檔等在分類目錄下按日期分層，不要按日期建分類。URI 支援服務端路徑變數，如 `viking://resources/docs/{calendar:ym}/` 會解析為 `docs/2026/05/`（常用變數：`{calendar:today}`、`{calendar:ym}`、`{calendar:yq}`、`{calendar:yw}`），詳見 [Viking URI](../concepts/viking-uri.md)。
- **格式支援**：目錄名不代表解析支援；PDF、Office 之外，3D STEP/STP、CAD DWG、音影片等重型格式推薦接入 [Understanding API](understanding-api.md)，能解析 43 種多模態檔案並保留結構化細節。純文本、Markdown、程式碼等走內建 parser。完整格式列表見[資源與內容 API](../reference/api/resources.md)。

### Agent 歸檔規則

讓 Agent 自動歸檔資源時，建議明確以下約束：

1. 先區分 Resource、Memory 和 Skill。
2. 沿用目標空間既有目錄佈局；存在 `RESOURCE_POLICY.md` 時優先遵循。
3. 有明確共享專案時放入 `projects/<project>/`，否則按來源或形態歸檔。
4. 可見範圍不明確時，寫入 `viking://~/resources/inbox/` 並回報最終 URI。
5. 目標已存在同一邏輯來源或共享範圍存疑時，先確認再寫入。

## 使用 Watch 持續重新整理遠端來源

對於會持續變化的遠端來源（如 Git 倉庫或網頁），應使用 **Watch** 而非手動重複匯入副本。傳入 `--watch-interval <分鐘>` 即可在服務端註冊定時重新整理任務（`0` 表示關閉自動重新整理）：

```bash
ov add-resource https://github.com/volcengine/OpenViking \
  --to viking://resources/repos/openviking \
  --watch-interval 60
```

檢視、暫停、恢復、手動觸發或刪除 Watch 任務見[資源與內容 API](../reference/api/resources.md)。

## 使用 OpenViking Assets 宣告式同步多倉

> 實驗性功能：`openviking-assets/1` 協議與命令列選項後續可能調整。

**OpenViking Assets** 用便於程式碼評審的 YAML 宣告知識庫的資源構成。它不替代 `add_resource` 和 Watch，而是在其上增加宣告、校驗和逐項編排層：

| 能力 | 適用場景 |
| --- | --- |
| `ov add-resource <source>` | 單次命令式新增或更新一個資源 |
| OpenViking Assets | 宣告一組資源的預期構成，便於評審、共享和重複同步 |
| [OVPack](ovpack.md) | 匯出/匯入已生成的資料快照（內容與可選索引） |

核心包含三個物件：

- **Manifest**：實際執行的檔案，可在 `catalog:` 中內聯定義資產，或用 `assets:` 從共享 Catalog 按名挑選。
- **Catalog**（可選）：團隊共享的資產全集（預設 `catalog.yaml`），供多個 Manifest 複用。
- **State**（`<manifest-file>.state.json`）：本地狀態檔案，記錄每個 `asset_id` 對應的 `resource_uri`、`task_id` 和執行結果。建議將 `*.state.json` 加入 `.gitignore`，且不要併發執行同一 Manifest。

### 編寫並校驗 Manifest

單檔案形態直接在 `catalog:` 下定義資產（v1 僅支援 `connector: git`）：

```yaml
protocol: openviking-assets/1

defaults:
  git:
    auth_ref: team-git
    watch_interval: 60

catalog:
  - name: openviking
    connector: git
    description: OpenViking 主倉庫
    params:
      repo_url: https://github.com/volcengine/OpenViking
      branch: main

  - name: requests
    connector: git
    description: Requests HTTP 客戶端原始碼
    watch_interval: 0
    params:
      repo_url: https://github.com/psf/requests
      branch: main

assets: [openviking] # 可選；省略時執行 catalog 中全部資產
```

多 Manifest 共享資產時，將 `protocol`、`defaults`、`catalog` 移入 `catalog.yaml`，各 Manifest 僅寫 `assets: [openviking, requests]`（可通過 `--args catalog:<file>` 指定路徑）。

關鍵協議規則：
- `params.branch` 與 `params.commit`（完整 40 位十六進位制 SHA）互斥；固定版本時設 `params.commit` 並配 `watch_interval: 0`。
- `to` 指定精確目標 URI，若該資產已有 State 對映則必須一致；本次選中的多個資產不能共用同一目標。
- `asset_id` 由 `connector + 規範化倉庫地址（locator） + ref` 計算，重新命名 `name` 保持原對映，變更倉庫/分支/commit 會生成新身份。
- 服務端嚴格校驗：未知欄位、重名、不支援的連接器、非空 `include` 或不安全的 clone URL（`-` 開頭、含控制字元或 `ext::`/`fd::` remote-helper）都會令整次解析失敗。

### 預檢與應用

執行前先做 `dry_run` 預檢，確認許可權和計劃後再正式應用：

```bash
ov add-resource --manifest manifest.yaml --args dry_run:true
ov add-resource --manifest manifest.yaml --wait
```

`dry_run:true` 會讓服務端校驗協議、在本地解析 `auth_ref`、由服務端執行只讀 `git ls-remote` 許可權預檢並輸出 create/sync 計劃，不克隆倉庫也不寫 State。使用 `params.commit` 時，預檢只校驗 HEAD 訪問許可權，實際匯入時才校驗該 SHA。

配合 `-m, --manifest <file>` 的常用引數：
- `--args dry_run:true` / `--args skip_failed:true` / `--args catalog:<file>`（也接受完整 JSON，如 `--args '{"dry_run": true}'`）。
- `--watch-interval <分鐘>` 統一覆蓋更新週期（優先順序：CLI `--watch-interval` > 單資產 `watch_interval` > `defaults.git.watch_interval` > `0`）。
- `--wait` 等待每個資產後臺處理完成。

任一倉庫許可權預檢失敗都會立即以原始錯誤碼（如 `PERMISSION_DENIED`）退出，不提交任何資產、不寫 State（`skip_failed` 不跳過預檢）。進入逐資產執行後預設遇錯即停（fail-fast）；傳入 `skip_failed:true` 會繼續處理後續資產，但存在失敗時仍以非零狀態退出。

### 憑據與 State 規則

Manifest 只儲存 `auth_ref` 別名，切勿寫入明文 token。CLI 預設從 `~/.openviking/openviking_assets_credentials.yaml` 讀取憑據（可用 `OPENVIKING_ASSETS_CREDENTIALS_FILE` 覆蓋）：

```yaml
credentials:
  team-git:
    username: oauth2
    token: replace-with-your-token
```

- 原生 Git 憑據別名僅支援扁平的 `username` 與 `token`。若服務端已配置 SSH key 或其他訪問許可權，可省略 `auth_ref`。
- `watch_interval > 0` 時，服務端會將繫結倉庫的 HTTPS token 寫入私有 Watch 狀態（`viking://resources/.watch_tasks.json`）。生產環境應啟用 TLS 與 VikingFS 靜態加密、關閉請求體診斷轉儲（dump），並在 PAT 過期後重建 Watch。
- 從 `assets:` 中移除的資產會被報告為 **孤立資產（orphan）**，不會自動刪除對應資源或 State 條目；新身份宣告的 `to` 若匹配唯一既有 State 條目，將接管該目標並按新身份同步。

完整共享 Catalog 示例見倉庫 [`examples/openviking-assets`](https://github.com/volcengine/OpenViking/tree/main/examples/openviking-assets)。

## 常見問題

| 現象 | 排查方向 |
| --- | --- |
| 匯入目錄缺少檔案 | 核對本地源目錄內容，並用 `ov task status <task_id>` 檢查解析或模型報錯 |
| 檢索無相關命中 | 確認後臺任務已完成且 `--uri` 與匯入目錄一致 |
| CLI 可讀取但 Agent 無權訪問 | 檢查兩者連線的服務地址、帳號與目錄 ACL 許可權 |
| 檢索命中但回答遺漏資訊 | 檢視 Agent 實際讀取了哪些 URI，要求補讀遺漏來源 |
| Assets 預檢報 `PERMISSION_DENIED` | 檢查本地憑據檔案中的 `auth_ref` 以及服務端能否對該倉庫執行 `git ls-remote` |

## 相關文件

- [資源與內容 API](../reference/api/resources.md) — 支援格式、`add_resource` 與 Watch 介面
- [快照、OVPack 與 Assets API](../reference/api/ovpack.md) — `/api/v1/openviking-assets/resolve` 契約
- [檢索](retrieval.md) — 路徑字首索引、Tag 過濾、BM25 關鍵詞檢索與上下文組裝
- [上下文編譯](context-compilation.md) — 將已匯入資源編譯為 Wiki、知識圖譜或日報
- [OVPack 匯入匯出](ovpack.md) — 跨環境遷移現有上下文快照
