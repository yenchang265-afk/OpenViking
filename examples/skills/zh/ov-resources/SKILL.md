---
name: ov-resources
description: 在 OpenViking 中新增、管理、瀏覽、搜尋、修改或移除資源時使用。當用戶明確要求管理資源、搜尋上下文，提到 `ov add-resource`、`ov task watch`、`ov export`、`ov import`、`ov backup`、`ov restore`、`ov ls`、`ov tree`、`ov read`、`ov write`、`ov mkdir`、`ov rm`、`ov mv`、`ov find`、`ov search`、`ov grep`、`ov glob`，或智慧體需要檢視、搜尋或整理 `viking://resources/` 名稱空間時，載入本技能。
compatibility: 已通過 `~/.openviking/ovcli.conf` 配置 OpenViking CLI
version: 1.0.0
last_updated: 2026-06-08
---

# OpenViking（OV）資源管理

`ov` 的資源命令用於匯入外部知識、操作檔案系統、通過監視任務定時重新整理資源，以及用 ovpack 匯入、匯出、備份和恢復資料。

## 目標

指導智慧體正確呼叫資源和檔案系統命令，不靠猜測選擇引數、解釋 URI 或判斷處理狀態。

## 何時使用

- 使用者明確要求執行資源操作：`ov add-resource`、`ov task watch`、`ov export`、`ov import`、`ov backup`、`ov restore`。
- 使用者要求瀏覽、讀取、寫入、建立、移動或刪除 `viking://resources/` 下的檔案。
- 使用者要求搜尋上下文：`ov find`、`ov search`、`ov grep`、`ov glob`。
- 智慧體需要列出、檢視或搜尋資源樹以獲取上下文。

## 輸入

| 名稱 | 是否必需 | 說明 |
|---|---|---|
| `subcommand` | 是 | 資源命令：`add-resource`、`task watch`、`export`、`import`、`backup`、`restore`；檔案系統命令：`ls`、`tree`、`read`、`write`、`mkdir`、`rm`、`mv`、`grep`、`glob`；搜尋命令：`find`、`search` |
| `target` | 視命令而定 | 檔案路徑、URL、Viking URI 或查詢字串 |
| `flags` | 否 | 對應命令的選項，如 `--wait`、`--to`、`--parent`、`--recursive`、`--watch-interval` |

## 操作步驟

1. 確認使用者意圖，選擇對應的 `ov <subcommand>`。
2. 確定操作目標（本地路徑、URL 或 Viking URI）。
3. 選用合適的引數構造命令。
4. 執行命令並報告結果。

## 許可權與注意事項

- 從外部 URL 執行 `ov add-resource` 可能下載不可信內容；若使用者提供的 URL 不可信，先核實來源。
- `ov rm --recursive` 會遞迴刪除內容；操作大型目錄前先向使用者確認。
- `ov export`、`ov import`、`ov backup` 和 `ov restore` 需要 ROOT 或 ADMIN 許可權。
- `ov write` 會原地替換檔案內容，不保留舊版本。

## 輸出

- 將 CLI 的輸出直接返回給使用者。
- 如有錯誤，報告錯誤並說明建議的修復方式和相關引數。

## 驗證

- `add-resource` 後，使用 `ov ls` 或 `ov tree` 確認新資源出現在預期 URI 下。
- `rm` 後，使用 `ov ls` 確認已刪除的路徑不再出現。
- `write` 後，使用 `ov read` 確認讀到的是新內容。
- `ov import` 或 `ov restore` 後，使用 `ov tree` 確認匯入的目錄結構。

## 使用邊界

- 只使用使用者提供的路徑或 URL，不要自行編造。
- 未經使用者明確確認，不要對 `viking://resources/` 這類範圍廣的路徑執行 `ov rm --recursive`。
- 不要將 `ov add-skill` 或 `ov skills` 當作資源命令；技能管理由 `ov-skills` 負責。
- 不要將 `ov add-memory` 當作資源命令；本技能不涉及記憶管理。

## 配套資料

- `docs/add-resource.md`：資源匯入、來源型別和非同步處理。
- `docs/filesystem.md`：檔案系統命令參考（ls、tree、read、write、mkdir、rm、mv、grep、glob）。
- `docs/search.md`：語義搜尋（`ov find`、`ov search`）及組合檢索策略。
- `docs/watch-management.md`：監視任務的建立、暫停、恢復、觸發、更新和移除。
- `docs/ovpack.md`：ovpack 的匯出、匯入、備份和恢復。
- `examples/commands.md`：按場景整理的常用命令示例。
