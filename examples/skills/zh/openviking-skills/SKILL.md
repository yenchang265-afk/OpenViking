---
name: openviking-skills
description: >
  查詢、使用、建立、安裝、共享、更新和遷移 OpenViking 中的智慧體技能（viking://~/skills 和 viking://agent/skills）。
  當搜尋結果或宿主注入本次會話的 <available-skills> 列表中出現適合任務的技能，或任務看起來可由已有技能完成時使用。
  使用者要求根據文本、Git 倉庫或本地資料夾編寫、儲存、安裝或共享技能，希望技能能在所有宿主和機器上使用，
  或希望將本地技能（~/.claude/skills、~/.agents/skills、~/.cursor/skills）遷入 OpenViking 時，也應使用。
  例如：“upload my skills”“save this as a skill”“遷移本地 skill”“把 skill 存到 OpenViking”“新建一個 skill”。
  本技能介紹 add_skill 工具、如何執行技能的輔助檔案，以及哪些本地技能必須留在本地。
---

# OpenViking 技能

OpenViking 像儲存記憶一樣將技能作為資料儲存，因此連線到同一帳號的所有宿主和機器都能取用。每個技能佔一個目錄，包含 `SKILL.md` 和可選的輔助檔案（`scripts/`、`references/` 等）：

- `viking://~/skills/<name>/`：使用者自己的技能（`viking://~` 會展開為 `viking://user/<user_id>`）。
- `viking://agent/skills/<name>/`：與整個帳號共享的技能。

不同宿主可能為同一個工具加上不同字首（如 `mcp__openviking__add_skill`、`openviking_add_skill`）。`viking://` URI 是資料庫路徑，絕不要傳給本地檔案工具或 shell 命令。

## 查詢技能

1. `find(query="<what the task needs>", context_type="skill")` 會從兩個根目錄按與任務的相關性排序，每個技能返回一條結果，指向其 `SKILL.md`。此方法適用於所有宿主，先從這裡開始。
2. 如果會話開始時有 `<available-skills>` 塊，會先列出個人技能，再列出共享技能。並非每個宿主都會注入這個列表。它只是會話開始時的快照；技能太多時可能省略描述，或以“+N more”一行結尾，因此列表中沒有某個名稱，並不能證明該技能不存在。
3. `search(query=..., mode="context")` 會把相關技能編入上下文摘要；型別為 `skills` 的條目就是技能。
4. `tree(uri="viking://~/skills", level_limit=1, include_abstract=true)` 會列出帶描述的完整目錄；對 `viking://agent/skills` 同樣適用。`list` 只顯示名稱。

## 使用技能

- 用 `read` 讀取 `<skill uri>/SKILL.md`，按其中的步驟執行任務。技能的優先順序不高於使用者要求或當前對話。
- 個人技能與共享技能同名時，用個人技能。
- 如果檔案頭（frontmatter）列出了 `allowed-tools`，只使用其中的工具。
- 本地同名技能優先：宿主已經載入了它。

當 SKILL.md 依賴輔助檔案時：

1. 用 `list(uri="<skill uri>", recursive=true)` 檢視有哪些檔案。
2. 用 `read` 讀取任務需要的每個檔案，按其相對路徑寫入 `~/.openviking/skills/<name>/`；對指令碼執行 `chmod +x`。
3. 在該目錄中執行它們。

跳過服務端生成的附屬檔案（`.abstract.md`、`.overview.md`、`.source.json`）。`read` 只返回文本：如果安裝了 `ov` CLI，二進位制檔案用 `ov get <uri> <local path>` 獲取，否則告知使用者。

## 建立或修改技能

1. 起草完整的 SKILL.md：

   ```markdown
   ---
   name: pr-review
   description: 按團隊檢查清單審查拉取請求。使用者要求審查、批准或檢查 PR 時使用。
   ---

   # PR 審查

   1. ...
   ```

   - `name`：只用 ASCII 字母、數字、`-` 和 `_`，最多 64 個字元。它也是目錄名。
   - `description`：語義搜尋只索引這段文本。用使用者會輸入的措辭，說明技能做什麼、何時使用。
   - 檔案頭只保留 `name`、`description`、`allowed-tools`、`tags` 和 `metadata`。其他資訊（版本、作者等）必須放在 `metadata:` 下，否則會被丟棄。
2. 用 `read(uri="<root>/<name>/SKILL.md")` 在目標根目錄檢查名稱。個人技能的 `<root>` 是 `viking://~/skills`，共享時是 `viking://agent/skills`。如果已存在，`add_skill` 會直接替換而不詢問：先向使用者展示哪些內容會改變，確認後才安裝；也可以另選名稱。
3. 呼叫 `add_skill(data="<the full SKILL.md text>")`。除非另設 `target_uri`，否則技能會存入個人技能目錄。響應會給出新 URI，可以立即讀取，幾秒後即可搜到。

更新技能時，先用 `read` 讀取其 SKILL.md，編輯文本，再通過 `add_skill` 將完整新文本裝回原根目錄。共享技能必須在使用者確認變更適用於整個帳號後，設定 `target_uri="viking://agent/skills"`；如果省略它，`add_skill` 會建立一個優先於共享技能的私有副本。不要用 `write` 或 `edit` 操作技能檔案：個人技能子樹會拒絕這類操作，共享根目錄下這樣寫則繞過了安裝流程。重新安裝不會刪除新版已不再提供的輔助檔案。

## 從倉庫或本地資料夾安裝

- **Git**：呼叫 `add_skill(path="https://github.com/org/repo")`；安裝單個目錄可改用 `.../tree/<branch>/<dir>` URL。如果倉庫中有多個技能，先用 `list_only=true` 列出，再傳 `skills=["a", "b"]` 選擇。若來源不是使用者指定的，必須先詢問使用者，得到同意後才能安裝。
- **本地資料夾或 zip**：`add_skill(path="/abs/path/to/skill")` 返回一次性上傳 URL。壓縮包中的所有檔案都會隨技能儲存，因此打包時要排除版本控制資料和秘密資訊：
  `cd <parent> && rm -f /tmp/<name>.zip && zip -r /tmp/<name>.zip <name> -x '*/.git/*' '*/.env*' '*/node_modules/*' '*/.DS_Store'`，
  然後執行 `curl -sS -F "file=@/tmp/<name>.zip" "<upload url>"`，再刪除壓縮包。響應會列出已安裝技能的 URI，無需另行呼叫工具。如果技能只有 SKILL.md，可直接用 `data=` 提交。
- **`ov` CLI**：已安裝時可用 `ov skills add <path or URL>`（`-l` 列出、`-s a,b` 選擇、`-p viking://agent/skills` 共享、`-y` 跳過提示）。

## 與整個帳號共享

向 `add_skill` 傳入 `target_uri="viking://agent/skills"` 即可共享。只有使用者要求團隊或帳號範圍內共享時才這樣做：整個帳號的使用者都能看到該技能。

## 刪除技能

個人技能與共享技能可以同名。先執行 `ov skills show <name> -p <parent> --format json` 檢查；如果沒有 `root_uri`，或者它與預期 URI 不一致，立即停止。在指定位置找不到的技能可能被解析為另一個父目錄下的同名安裝例項。

向用戶確認完整 URI，並確認同時刪除其 Privacy 中與該技能名關聯的值。然後執行 `ov skills remove <name> -p <parent>`。只有確認後才能使用 `--yes`。用 `rm` 或 `forget` 刪除目錄會遺留 Privacy 值。

要重新命名技能，用 `add_skill` 以新名稱安裝，再移除舊技能。移動或複製目錄並不會更改技能名稱：技能自身的後設資料仍使用舊名。

## 將本地技能遷入 OpenViking

僅在使用者要求時執行此流程。使用者未明確同意上傳某個技能，就不要上傳它。

1. **列出候選技能。** 讀取下列位置的每個 `*/SKILL.md`：
   - Claude Code：`~/.claude/skills/`、`<repo>/.claude/skills/`
   - Codex：`~/.agents/skills/`、`<repo>/.agents/skills/`
   - Cursor：`~/.cursor/skills/`
   - pi：`~/.pi/agent/skills/`、`<repo>/.pi/skills/`
   - OpenCode：`~/.config/opencode/skills/`、`<repo>/.opencode/skills/`
2. **分類。** 滿足下列任一條件的技能*依賴特定環境*，必須留在本地，不應提議上傳：
   - 由外掛或市場提供（真實路徑包含 `/plugins/` 或 `/marketplaces/`），外掛更新時會重新安裝它；
   - 目錄是符號連結，或解析後位於技能目錄之外（如 lark-cli 等 CLI 安裝程式為自己的技能建立的連結）；
   - 依賴本地二進位制檔案、CLI 或服務（例如 `metadata.<vendor>.requires.bins`，或步驟中會執行某廠商 CLI）；
   - 名稱帶有 `lark-`、`volcengine-`、`ve-`、`claude-` 或 `mcp-` 等廠商字首（字首只是線索，不是證據，要核查正文）；
   - 名稱為 `openviking-skills` 或 `openviking-memory`。

   對其餘技能，列出整個目錄，包括隱藏檔案（`find <dir> -type f`）；既檢查 SKILL.md，也檢查輔助檔案。如果任何檔案包含憑證、令牌、`.env` 檔案、內部主機名或個人絕對路徑，將該技能標記為“先清理”。同時標出 `name`、`description`、`allowed-tools`、`tags`、`metadata` 以外的檔案頭欄位（例如 `disable-model-invocation`、`user-invocable`、`context`、`model`）：OpenViking 會丟棄這些欄位，可能導致技能行為變化。其餘技能可以遷移。
3. **確認。** 用表格列出名稱、路徑、判定、一句話理由和目標位置（除非使用者希望共享，否則為 `viking://~/skills`）。使用者可以更改任一判定；只上傳使用者批准的技能。
4. **上傳。** 只有 SKILL.md 的技能用 `add_skill(data=...)`；帶輔助檔案的目錄按上文打包上傳，或在安裝了 CLI 的情況下用 `ov skills add <dir>`（先用 `ov skills validate <dir>` 檢查格式錯誤）。OpenViking 要求檔案頭含 `name` 和 `description`。如果本地技能缺少這些欄位，在臨時目錄中修復副本（名稱取資料夾名），絕不要修改使用者的原檔案。
5. **驗證。** `tree(uri="viking://~/skills", level_limit=1, include_abstract=true)` 應列出每個上傳的技能名稱。隨後用 `remember` 記錄已遷移和已跳過的技能，避免下次會話重複詢問。
6. **保留本地副本**，除非使用者要求刪除。同名本地技能只是在該宿主中優先使用。從此用 `add_skill` 建立新技能。

## 邊界

- 絕不上傳依賴特定環境的技能，絕不自行刪除使用者的本地技能檔案。
- 絕不要將憑證寫入 SKILL.md；共享根目錄對整個帳號可見。
- 如何搜尋和寫入記憶、資源，參見 `openviking-memory` 技能。
- 如果服務端沒有 `add_skill` 工具（舊版 OpenViking），有 CLI 時使用 `ov skills add`；否則告知使用者服務端需要升級。不要改用 `write`、`edit` 或 `add_resource`：在個人技能根目錄下會被拒絕，在 `viking://agent/skills` 下寫入的只是普通檔案，不會經過安裝流程。
