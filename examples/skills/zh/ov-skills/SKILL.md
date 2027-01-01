---
name: ov-skills
description: 通過 `ov skills` CLI 管理、安裝、更新、移除或校驗 OpenViking 技能。使用者明確要求管理技能，提到 `ov skills`、`install skill`、`update skill`、`delete skill`、`validate skill`，或智慧體需要查詢 OpenViking 服務端有哪些可用技能時，載入本技能。
compatibility: OpenViking CLI 已通過 `~/.openviking/ovcli.conf` 完成配置
version: 1.1.0
last_updated: 2026-09-18
---

# OpenViking（OV）技能管理

`ov skills` 命令組用於管理 OpenViking 上的智慧體技能：從本地目錄、Git 倉庫、GitHub URL 或原始文本安裝技能；列舉、搜尋、檢視、更新和移除技能；在本地校驗技能格式。`ov add-skill` 與 `ov skills add` 是同一命令，接受相同的選項。

## 目標

指導智慧體在技能管理的各個環節正確呼叫 `ov skills` 子命令，不猜測選項、來源型別或更新行為。

## 載入時機

- 使用者明確要求管理技能，例如 `ov skills ...`、`install skill`、`update skill`、`delete skill`、`remove skill`。
- 使用者要求校驗 SKILL.md 或技能目錄。
- 使用者要求查詢或搜尋已安裝的技能。
- 使用者要求檢視技能的內容、檔案或來源。
- 智慧體需要先了解有哪些可用技能，再從中選擇。

## 輸入

| 名稱 | 是否必填 | 說明 |
|---|---|---|
| `subcommand` | 是 | 可選 `list`（別名 `ls`）、`find`、`add`、`show`、`update`、`remove`（別名 `rm`、`delete`）或 `validate` |
| `argument` | 視子命令而定 | `show`/`update`/`remove` 接受技能名；`find` 接受查詢字串；`add` 接受來源路徑、URL 或 SKILL.md 原始文本；`validate` 接受本地路徑 |
| `root` | 否 | 通過 `-p` 指定技能根 URI：`viking://~/skills`（個人）或 `viking://agent/skills`（帳號內共享）。`add` 預設使用個人根目錄；`list`/`find` 搜尋兩個根目錄；`show`/`update`/`remove` 按名稱查詢時，先找個人副本，再找共享副本 |
| `level` | 否 | `show`/`find` 的 `-L`/`--level`：`0`（摘要）、`1`（概覽）、`2`（完整 SKILL.md） |

## 操作流程

1. 確認使用者想做什麼，選擇對應的 `ov skills <subcommand>`。
2. 使用 `add` 時，確定來源型別（本地目錄、本地檔案、Git URL、GitHub tree URL 或原始文本）。如果來源可能包含多個技能，先執行 `ov skills add <source> --list`，再用 `--skill` 指定要安裝的技能。
3. 只使用 `examples/commands.md` 列出的選項組裝命令。`-p` 在 `list`/`find`/`show` 中的長選項是 `--uri`，在 `add`/`update`/`remove` 中則是 `--parent-auto-create`。需要機器可讀輸出時，加全域選項 `-o json`。
4. 執行命令並報告結果。

## 許可權與確認

- `ov skills add` 可能下載並安裝外部程式碼；使用者提供不受信任的 URL 時，先核實來源。
- `ov skills update` 和 `ov skills remove` 一律要求確認；若來源解析出多個技能，`ov skills add` 也會要求確認。沒有終端時，命令會失敗並提示 `requires confirmation. Pass --yes to skip the prompt.`。先在對話中取得使用者確認，再加 `--yes` 重試。
- `ov skills remove --all` 是破壞性操作，執行前須向用戶確認。
- `ov skills update` 會就地替換技能內容，不保留舊版本。

## 輸出

- 直接向用戶返回 CLI 輸出：預設為表格；加 `-o json` 輸出 JSON（`show` 也接受 `--format json`）。
- 如遇錯誤，報告錯誤並給出修復建議。

## 核驗

- `add` 後，`list` 應包含新技能。若未傳 `--wait`，處理可能仍在後臺進行；用 `ov task status <task_id>` 檢視。
- `remove` 後，`list` 中不應再有被移除的技能。
- `update` 後，`show <name> --level 2` 應顯示更新後的 SKILL.md，`show <name> --source` 應顯示記錄的來源。

## 使用邊界

- 使用使用者提供的技能名或 URL，不要編造。
- 沒有使用者的明確確認，不得執行 `ov skills remove --all`。
- 不要在智慧體的 shell 中不帶技能名執行 `ov skills remove`，因為它會開啟需要終端的互動選擇器。
- 移除技能應使用 `ov skills remove`，而不是 `ov rm`。只有 `ov skills remove` 還會刪除技能的隱私配置。

## 配套資料

- `docs/upgrade-guide.md` — 如何從通用檔案系統命令遷移到 `ov skills`。
- `examples/commands.md` — 按場景列出的常用命令。
- `docs/source-types.md` — 支援的來源格式和 URL 寫法詳解。
