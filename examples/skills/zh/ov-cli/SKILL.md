---
name: ov-cli
description: "管理 Compile 配置、執行歷史及變更檔案，查詢 Privacy 欄位引用和憑證，管理 Watch 訂閱、共享資源許可權（ACL）或檢視服務狀態時，優先使用 OpenViking CLI（`ov`）。有關 CLI 的問題，以及宿主未提供的操作，也使用本技能。常規搜尋、檔案操作、記憶管理和任務跟蹤優先使用已有的 MCP 工具。"
---

# OpenViking CLI

使用宿主提供的命令執行工具或 shell，以已配置的身份執行 `ov`。OpenViking 的 `find_mcp_tools` 只搜尋已註冊的外部工具。不要在命令、日誌或對話中暴露 API 金鑰和環境變數的值。需要結構化輸出時使用 `ov -o json ...`。訪問被拒絕時，不得切換身份繞過限制。

輸入明確時，直接執行文件中的命令。遇到未知選項或語法錯誤時，檢視對應子命令的幫助，例如 `ov snapshot log --help`。用 `ov --help` 檢視其他命令組。

## 任務指南

只打開與當前任務有關的指南。以下路徑均相對於本檔案。

- [Compile](references/compile.md) — 用 `ov compile get <name>` 檢視已儲存的任務。要檢視某次執行的變更，先執行 `ov compile runs list <name>`，再執行 `ov compile runs outputs <name> <task-id>`。建立、更新或啟動任務前先閱讀指南。
- [Privacy](references/privacy.md) — 用 `ov privacy list <category>` 列出目標。需要欄位引用時，用 `ov privacy reference <category> <target-key> <field>` 獲取引用，不要解析其值。切勿開啟 `current.json`。欄位查詢、更新和憑證使用方法見指南。
- [ACL](references/acl.md) — 用 `ov acl get <uri>` 檢視共享資源許可權。更改許可權用 `ov acl`，不要寫入檔案內容。
- **非同步任務** — 用 `ov task list` 查詢任務 ID，用 `ov task status <task-id>` 檢視進度。使用者要求取消時，執行 `ov task cancel <task-id>`，然後再次查詢狀態。狀態為 `cancelling` 表示任務仍在停止中。
- **Watch** — 用 `ov task watch ls` 列出自動重新整理訂閱。用 `ov task watch pause <task-or-uri>` 暫停更新，或用 `ov task watch rm <task-or-uri>` 取消訂閱。兩種操作都會保留資源。
- **服務狀態** — 執行 `ov -o json system status`，報告服務是否已經初始化。
