---
description: 使用類 Unix 檔案系統操作瀏覽、讀寫、移動、打標與重建索引 viking:// 目錄樹，並瞭解許可權可見性與受管路徑邊界。
---

# 檔案系統

OpenViking 將所有資源、記憶、技能、規則與會話統一組織在 `viking://` 虛擬檔案系統中，提供類 Unix 的目錄瀏覽、正文讀寫、移動複製、標籤管理與路徑匹配能力。

完整 HTTP/SDK 引數與 WebDAV 掛載介面見[檔案系統與 WebDAV API](../reference/api/filesystem.md)和[內容 API](../reference/api/content.md)；URI 名稱空間規範見 [Viking URI](../concepts/viking-uri.md)。

## 目錄瀏覽與分層讀取

Agent 與使用者通常按 **目錄結構 → 摘要/概覽（L0/L1）→ 正文（L2）** 的順序漸進式讀取上下文：

```bash
# 列出目錄子項，可按名稱/修改時間排序或按標籤過濾
ov ls viking://resources/ --sort-by name --include-tags

# 檢視多級目錄樹（可附帶 L0 摘要或僅列目錄）
ov tree viking://resources/docs --level-limit 3 --include-abstract

# 檢視後設資料、有效許可權 access 與向量記錄計數
ov stat viking://resources/docs/api.md

# 按層級讀取目錄摘要、概覽或檔案正文
ov abstract viking://resources/docs/
ov overview viking://resources/docs/
ov read viking://resources/docs/api.md --offset 0 --limit 200
```

如需在多目錄下按檔名或文本模式精確查詢，可使用 `ov glob` 與 `ov grep`：

```bash
ov glob "**/*.md" -u viking://resources/docs
ov grep "rate_limit" -u viking://resources/docs --tags team=backend
```

## 建立、寫入、複製與移動

檔案系統變更操作在路徑鎖保護下寫入 RAGFS，並按需觸發非同步語義佇列與向量索引重新整理（見[上下文提取](../concepts/extraction.md)）：

```bash
# 建立目錄（可附初始 L0 描述與目錄級 ACL）
ov mkdir viking://resources/project-x --description "Project X 設計與介面資料"

# 直接寫入或追加檔案正文，可選附帶標籤與同步等待索引完成
ov write viking://resources/project-x/notes.md \
  --content "# 釋出說明\n\n本週完成許可權收斂。" \
  --tags team=core,env=prod --wait

# 複製、移動/重新命名與刪除
ov cp viking://resources/project-x/notes.md viking://resources/archive/notes.md
ov mv viking://resources/project-x/notes.md viking://resources/project-x/release-notes.md
ov rm viking://resources/archive/notes.md --wait
```

寫操作關鍵行為：
- **直接寫已有 L0/L1**：通過 `write` 更新已有 `.abstract.md` 或 `.overview.md` 正文時，僅重建對應向量，不重跑語義生成；編輯 L0 會自動標記為 `maintenance: manual` 以防後續自動重新整理覆蓋（見[上下文模型](../concepts/context-model.md)）。
- **複製語義**：`cp` 連同已有向量記錄一起復制並非同步重新整理目標父目錄摘要；單檔案複製覆蓋同名目標，目錄複製合併並保留目標獨有檔案。

## 標籤管理與索引重建

除目錄層級外，可以為檔案或目錄打上 `k=v` 顯式標籤，用於 `ls`、`tree`、`grep`、`glob`、`find` 和 `search` 過濾：

```bash
# 讀取擴充套件屬性或更新標籤（支援 replace / append / clear）
ov attrs set-tags viking://resources/project-x --tags team=core,stage=beta --recursive
ov attrs get viking://resources/project-x

# 手動重建向量，或連同目錄 L0/L1 語義一併重建
ov reindex viking://resources/project-x --mode vectors_only --wait
ov reindex viking://resources/project-x --mode semantic_and_vectors --wait
```

## 許可權可見性與受管路徑邊界

- **有效許可權 `access`**：`ls`、`tree` 和 `stat` 返回呼叫方對每個條目的有效許可權（`denied`、`container`、`read`、`write`、`manage`）。在共享 `viking://resources/` 下，無權讀取的直接子項僅以佔位項返回（`access: "denied"`）；`container` 表示僅可穿過該目錄到達獲授權的後代子目錄。
- **受管只讀目錄**：`viking://system` 對普通角色與帳號 `ADMIN` 只讀；託管 MCP 工具目錄（`viking://~/tools`、`viking://agent/tools`）和標準 Skill 路徑禁止用普通 `mkdir`、`rm`、`cp`、`mv` 修改，請分別使用 `ov mcps` 與 `ov skills` 管理。
- **可選 WebDAV 訪問**：如需將 `viking://resources` 掛載到本地檔案管理器，可按[檔案系統與 WebDAV API](../reference/api/filesystem.md)中的 WebDAV 小節配置。

## 相關文件

- [Viking URI](../concepts/viking-uri.md) — 作用域劃分、`~` 個人別名與目錄規範
- [上下文提取](../concepts/extraction.md) — FS 寫入如何觸發語義佇列與向量化
- [快照與版本管理](snapshots.md) — 對目錄變更提交快照、比對差異與恢復
- [訪問控制與知識共享](access-control.md) — 共享目錄 ACL 與跨目錄釋出複製
- [檔案系統與 WebDAV API](../reference/api/filesystem.md) — 完整 HTTP 與多語言 SDK 契約
