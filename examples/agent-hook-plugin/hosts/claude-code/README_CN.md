# OpenViking Context Plugin for Claude Code

為 Claude Code 提供持久上下文，由 [OpenViking](https://github.com/volcengine/OpenViking) 驅動。每次使用者輸入前自動召回，每輪對話結束後自動捕獲；模型不需要主動呼叫任何 MCP 工具。

本 README 介紹外掛的安裝，以及只有 Claude Code 整合才有的功能。召回、捕獲、commit、會話開場上下文、離線佇列和所有設定與其他宿主共用，文件見：

- [Claude Code 整合指南](../../../../docs/zh/agent-integrations/02-claude-code.md)
- [能力參考](../../../../docs/zh/agent-integrations/16-capability-reference.md)（共享行為、設定、宿主事件）
- [客戶端配置](../../../../docs/zh/configuration/02-client.md)（`ovcli.conf` 裡的外掛設定）

## 快速開始

### 一行安裝（推薦）

```bash
curl -fsSL https://openviking.ai/install | bash -s -- --harness claude
# AI agent 如不確定是否執行，可先閱讀指令碼頭部，其中寫明瞭它會做什麼、如何核實。
```

Windows 上（Beta）在 PowerShell 中執行：

```powershell
& ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --harness claude
# AI agent 如不確定是否執行，可先閱讀指令碼頭部，其中寫明瞭它會做什麼、如何核實。
```

Claude Code 和 Codex 共用這一個安裝指令碼（去掉 `--harness claude` 可互動勾選）：它會詢問 OpenViking 服務地址和 API key，檢查服務，列出將要修改的內容，確認後從 OpenViking 釋出版安裝 `openviking-memory`。Claude Code 2.1.224 及以上版本之後會自行更新外掛。stdio MCP 代理執行時讀取 `ovcli.conf`，不再需要 shell wrapper 或 `.mcp.json` 渲染。重複執行安全。

如果你更喜歡手動操作，按下面四步走。

### 手動安裝

#### 1. 準備一個可用的 OpenViking 伺服器

本地起一個或者指向遠端：[快速開始指南](../../../../docs/zh/getting-started/02-quickstart.md) 涵蓋兩種模式，也講了遠端使用時怎麼簽發 API key。預設埠 `1933`；本地模式無需鑑權。

驗證服務能通：

```bash
curl http://localhost:1933/health   # 或者你的遠端 URL
```

#### 2. 告訴外掛伺服器在哪

最簡單的方式——寫 `~/.openviking/ovcli.conf`（也是 `ov` CLI 用的同一個檔案）：

```json
{
  "url": "https://your-openviking-server.example.com",
  "api_key": "<your-api-key>",
  "account": "my-team",
  "user": "alice"
}
```

如果是純本地模式（`http://127.0.0.1:1933`，無鑑權），這一步可以跳過——外掛會靜默走本地預設值。

如果你已經在維護 `ov.conf`，外掛也讀它——優先順序鏈和全部設定見[客戶端配置](../../../../docs/zh/configuration/02-client.md)。

#### 3. 安裝外掛

**遠端 marketplace（推薦）** —— 無需 clone 倉庫。倉庫根目錄自帶 `.claude-plugin/marketplace.json`，其條目通過 `git-subdir` 拉取本外掛：

```bash
claude plugin marketplace add https://raw.githubusercontent.com/volcengine/OpenViking/main/.claude-plugin/marketplace.json
claude plugin install openviking-memory@openviking
```

（`claude plugin marketplace add volcengine/OpenViking` 也可以，但會把整個倉庫 clone 下來作為 marketplace。）

如果跳過了第 2 步，裝完後再配置連線：手寫 `~/.openviking/ovcli.conf`、執行外掛自帶的交互向導 `node <外掛目錄>/hosts/claude-code/setup.mjs`，或直接跑一行安裝指令碼。

**本地目錄（開發用）** —— 註冊當前 checkout，`scripts/`、`hooks/` 的修改下次 hook 觸發即生效、無需重灌。在 OpenViking 倉庫根目錄：

```bash
claude plugin marketplace add "$(pwd)/examples"
claude plugin install openviking-memory@openviking
```

> 兩條命令預設都裝在 user scope —— 外掛在任何目錄下都生效。這裡**不顯式傳 `--scope user`**，因為老的 Claude Code 2.0.x（比如 2.0.76）不識別這個 flag 會直接報錯。在支援 `--scope` 的新版本上，如果裝完發現落到了 local scope，可以跑一次 `claude plugin enable openviking-memory@openviking --scope user` 提升到 user scope。
>
> 目錄模式注意：移動 / 重新命名 / 刪除原始碼目錄，或 `git checkout` 到不含這些檔案的分支，會立刻讓外掛失效。兩種模式註冊的 marketplace 都叫 `openviking`，外掛 id 恆為 `openviking-memory@openviking`；切換模式時先移除 marketplace 再新增另一個來源（安裝指令碼會自動處理）。

##### 相容模式（Claude Code < 2.0）

`claude plugin` 子命令是 Claude Code 2.0（2025-10）才引入的。再老的版本只有 `claude mcp add` 和 hooks 系統，但仍然能手動接出同樣的功能：

```bash
PLUGIN_DIR="$(pwd)/examples/agent-hook-plugin"

# stdio MCP 代理 —— 自己讀 ovcli.conf / OPENVIKING_*，不再需要拼 header。
claude mcp remove openviking -s user 2>/dev/null
claude mcp add --scope user -e OPENVIKING_HOOK_SOURCE=claude-code openviking -- node "$PLUGIN_DIR/servers/mcp-proxy.mjs"

# 把外掛 hooks 合併進 ~/.claude/settings.json（自動備份）
mkdir -p ~/.claude && [ -f ~/.claude/settings.json ] || echo '{}' > ~/.claude/settings.json
cp -p ~/.claude/settings.json ~/.claude/settings.json.bak.$(date +%s)
sed "s|\${CLAUDE_PLUGIN_ROOT}|$PLUGIN_DIR|g" "$PLUGIN_DIR/hooks/hooks.json" > /tmp/ov-hooks.json
jq --slurpfile h /tmp/ov-hooks.json '.hooks = ((.hooks // {}) * $h[0].hooks)' \
  ~/.claude/settings.json > /tmp/ov-settings.json
jq -e . /tmp/ov-settings.json >/dev/null && mv /tmp/ov-settings.json ~/.claude/settings.json
rm -f /tmp/ov-hooks.json
```

一行安裝指令碼不會做以上配置：檢測到 2.0 之前的版本時，它會跳過 Claude Code 並提示升級。

#### 4. 啟動 Claude Code

```bash
claude
```

如果外掛似乎沒在工作，開 `OPENVIKING_DEBUG=1` 看 `~/.openviking/logs/cc-hooks.log`。

## 驗證

- 在 Claude Code 裡執行 `/openviking-memory:ov`：輸出伺服器、身份、最近一次注入 / 召回和各項開關（`hosts/claude-code/ov-status.mjs`）。
- 伺服器有響應後，輸入框下方的狀態行顯示 `OV ✓`（見 [Statusline 狀態行](#statusline-狀態行)）。
- 執行體檢指令碼（見[故障排除](#故障排除)）。

## Hook 超時

`hooks/hooks.json` 預設值：

| Hook | 超時 | 備註 |
|------|------|------|
| `SessionStart` | `120s` | 充裕，因為 resume / compact 可能拉一個較大的 archive overview |
| `UserPromptSubmit` | `60s` | 給本地壓縮器留出完成時間；其自身超時更短，失敗時可在 hook 截止前安全降級 |
| `PreToolUse` | `5s` | `scripts/uri-guard.mjs claude-code` |
| `PostToolUse`（`Read`） | `5s` | Skill 經驗，預設關閉 |
| `Stop` | `45s` | 捕獲；detach 到後臺，使用者無需等待 |
| `PreCompact` | `30s` | Claude Code 改寫 transcript 之前同步 commit |
| `SessionEnd` | `30s` | 最終 commit；detach |
| `SubagentStop` | `45s` | 子 agent 捕獲並 commit；detach |

## Statusline 狀態行

外掛會在 Claude Code 輸入框下方渲染一行 OpenViking 狀態。安裝指令碼會把它註冊到 `~/.claude/settings.json`（CC 外掛 manifest 不支援 `statusLine` 欄位，必須走這條路）。

示例：

```text
OV ✓ │ Fable 5 · ctx 42% │ ↩ 6 mem · 50ms          注入 6 條記憶；模型 + 上下文佔比
OV ⚠ slow                                  探針超過 1s 預算（伺服器可能在抽風）
OV ✗ offline                               伺服器不可達
OV ⚡ bypass │ Fable 5 · ctx 42%            命中 OPENVIKING_BYPASS_SESSION*
OV ✓ │ ✎ 573/20k · 2 arch                  待提交進度 + 本 session 已歸檔 2 次
OV ✓ │ 🔗 resumed │ +3 today               session 已恢復上下文；今日累計歸檔 3 次
```

`ctx` 百分比復刻 Claude Code 原生上下文指示器（自定義 statusLine 會替換掉原生那條），配色閾值與原生一致：`<70%` 灰、`70–89%` 黃、`≥90%` 紅。不想顯示可設 `OPENVIKING_STATUSLINE_CTX=off`。

完整段位說明 + 個性化 recipe（隱藏段位、改色、與已有 statusline 組合、自定義段位），見 [`STATUSLINE.md`](./STATUSLINE.md)。

資料來源：

- 每個事件之後，hook（`hosts/claude-code/host.mjs`，經由 `state.mjs`）寫快照到 `~/.openviking/state/{last-recall,last-capture,last-session-event,daily-stats}.json`。
- `scripts/statusline.mjs` 讀快照，再加 5 秒共享快取的 `GET /health`。
- 網路呼叫 1s 硬超時；多個 CC session 共享快取避免風暴。

關閉 / 調整：

- `OPENVIKING_STATUSLINE=off` ——不刪註冊，僅靜默。
- `NO_COLOR=1` 或非 TTY ——自動去 ANSI 顏色。
- 徹底解除安裝：`jq 'del(.statusLine)' ~/.claude/settings.json > t && mv t ~/.claude/settings.json`。
- 已有自定義 statusline？安裝時會詢問替換 / 跳過 / 稍後手動 compose。


## 來源卡片

外掛會在每次回答下方加一張卡片，列出這次回答用到的 OpenViking 來源：自動召回加進提示的內容，以及 Claude 自己搜尋、讀取的內容。卡片預設摺疊成一行：

```
OV · 14 sources · 6 past events · 5 work memories · 2 team docs · 1 skill · 1 read in full  [Expand]
```

展開後列出全部來源和 Claude 自己的查詢：

```
OV · 14 sources · … · 1 read in full  [Collapse]
  ◷ 10/3 發版檢查清單補充 · found by Claude · read in full
  ⚙ openviking-release · auto-recalled
  …
Claude's own lookups
  ⌕ Searched “lark-daemon release” · 6 results
  ▤ Read 10/3 發版檢查清單補充
```

- 分組：★ 偏好，◷ 過往事件，◆ 工作記憶（筆記、經驗、你的 agent 的記憶），▤ 團隊文件，⚙ Skill。
- **read in full**：Claude 用 `read`（MCP 工具，或 `ov read`/`cat`/`abstract`/`overview`）打開了這個檔案。只出現在搜尋結果裡的不算。
- 沒用到任何 OpenViking 內容的回答不顯示卡片。
- 用卡片上的按鈕展開或摺疊單張卡片；用 `/openviking-usage expand` 或 `/openviking-usage collapse` 展開或摺疊全部卡片。介面文字只有英文。

**前提。** 卡片是一個 Claude Code hooks 模組（`hooks/hooks.json` 裡的 `modules`，入口 `mods/register.ts`，程式碼在 `mods/usage/`），需要 Claude Code 2.1.286 或更高版本，並啟用 hooks 模組。下面這些情況下，Claude Code 會忽略這個模組，命令 hook 照常執行：

- 版本不支援模組。
- 模組被關閉，例如設定了 `CLAUDE_CODE_ENABLE_FUNCTION_HOOKS=0`，或被灰度開關關閉。

在支援模組、但早於 2.1.286 的版本上，如果開啟了模組，這個模組會因為用到 `session.append` 而載入失敗。Claude Code 會記錄這條錯誤，命令 hook 仍然照常註冊。

**資料。** 模組讀取本外掛 `UserPromptSubmit` hook 返回的 `<openviking-context>` 塊，以及 Claude 發起的 OpenViking MCP 呼叫和 `ov` CLI 呼叫。它不髮網絡請求，不向 OpenViking 寫任何內容。

它在 Claude Code 的外掛儲存裡儲存每次回答的來源 URI、分數、脫敏後的搜尋詞，以及卡片所在對話行的 id 和該行回答文本的雜湊（桌面端靠這個雜湊找到卡片對應的回答），保留最近 20 個會話，所以 `claude --continue` 之後卡片還在。不儲存 shell 命令和提示原文。卡片不會發給 Claude，不消耗 token。

**開發。** `claude plugin test examples/agent-hook-plugin` 會執行 `mods/usage/sources.test.ts` 和 `mods/seal/seal.test.ts`。提示封存的判斷邏輯另用 `node --test` 測試，見 `hosts/claude-code/prompt-seal.test.mjs` 和 `hosts/claude-code/seal-prompt.test.mjs`。用 `claude --plugin-dir examples/agent-hook-plugin` 啟動一次、生成 `.claude-plugin/types/` 後，可以用 `tsc -p examples/agent-hook-plugin/mods/usage`（或 `mods/seal`）做型別檢查。

## 封存金鑰

預設關閉，在你的機器上執行，需要 OpenViking 服務端 0.5.7 或更新版本。`ovcli.conf` 裡有兩個設定，各有一個環境變數覆蓋：

```json
{ "plugin": { "claude_code": { "sealSecrets": true, "enrollToolSecrets": false } } }
```

- `sealSecrets`（`OPENVIKING_SEAL_SECRETS`）開啟封存。
- `enrollToolSecrets`（`OPENVIKING_ENROLL_TOOL_SECRETS`）讓工具結果也帶登記傳送，第一次出現在命令輸出或檔案裡的金鑰也會存下來。`sealSecrets` 關閉時不起作用。

開啟 `sealSecrets` 後，Claude 讀到的是 `{{ov_privacy:…}}` 引用而不是金鑰，工具拿到的是真實值：

- **你的提示。** 每條提示在 Claude Code 發出之前先發到 OpenViking（`POST /api/v1/privacy-configs/seal`）。已經存進 Privacy 的金鑰會換成對應的引用。服務端探測器認得出的 token（內建規則加上你的 `custom_rules`，去掉 `never_mask`）會登記成 `auto` 類別下的新條目，比如 `auto/github-k3j2m8`，同樣換成引用。提示裡含有這類臨時條目時，Claude 會收到一句提示：除非明顯只用一次，先把條目存到正式名字下並寫一句用途說明，之後使用儲存時返回的引用（比如配合 `ov privacy run`），並告訴你存了什麼。斜槓命令和空提示不處理。
- **工具結果。** 工具結果裡的每個字串（Bash 輸出、Read 讀到的檔案、MCP 工具的回答、失敗命令的報錯）在 Claude 讀到之前都會封存。已儲存的金鑰會被替換；新金鑰只在開啟 `enrollToolSecrets` 時登記。會話記錄裡存的是封存後的結果。
- **工具引數。** Claude 在工具呼叫裡寫的引用，會在工具執行前換成真實值，所以命令或檔案拿到的是真正的金鑰，對話裡保留的仍是 Claude 寫的引用。只替換指向你自己 `credential` 或 `auto` 條目的完整引用，並且要服務端能解析出值、這個值再封存回來是同一個引用。含有 `ov privacy` 命令的字串、OpenViking 自己的工具，以及把引數交給模型的工具（`Agent`、`Task`、`SendMessage`、`Workflow`、`Skill`）保留原樣的引用。
- **附加和 `@` 提及的檔案，以及提醒。** Claude Code 為模型注入的文本（提及檔案的內容、工作中發現的 `CLAUDE.md`、各種提醒、其他 hook 的上下文）封存時不登記。會話記錄裡儲存的是 Claude Code 自己的記錄，仍是原文。

執行方式和出錯時的行為：

- **每個會話讀一次。** 外掛每個會話執行一次 `node hosts/claude-code/seal-prompt.mjs`，讀取設定、連線服務端的方式（和其他 hook 相同的 URL 和請求頭），以及服務端能否封存：輔助指令碼從服務端的 `/health` 讀取版本，和外掛自帶的功能表（`lib/server-features.json`）比較，封存需要 0.5.7（`0.5.7.dev44` 這樣的開發版算作 0.5.7）。之後所有封存和解析請求都由 hooks 模組通過 Claude Code 的 HTTP 介面直接發出。改了設定要到新會話才生效（`/clear` 也算新會話）。提示被攔下之後，下一條提示會重新讀取這些內容，所以服務端能封存之後封存就恢復。關閉時，第一次讀取之後不再執行任何東西。
- **無法封存時會攔下。** 包括：服務端版本低於 0.5.7；`/health` 失敗（版本未知）；封存或解析請求失敗（服務端連不上、返回錯誤或格式不對的回答、超時，每次請求 10 秒）；`OPENVIKING_SEAL_SECRETS` 打開了封存，但讀取設定的輔助指令碼沒有給出結果。提示不會發出，Claude Code 會顯示原因（版本問題會寫出要求的版本和實際版本）和怎麼辦：升級服務端或恢復連線，或者關閉 `sealSecrets`。工具結果換成一句說明，告訴 Claude 結果被扣下了（工具已經執行過）；引用解析不了的工具呼叫會被攔下並給出原因；附件換成一句說明。對版本太舊或版本未知的服務端，根本不發封存請求。`OPENVIKING_SEAL_SECRETS=0` 不執行任何東西直接關閉封存，外掛自己的輔助指令碼壞了也能關掉。
- **會話說明**（告訴 Claude 引用是怎麼回事的那段文字）隨 hooks 模組在一個會話裡封存的第一條提示一起發出，壓縮（compact）之後或模組重新載入之後的第一條提示再帶一次。
- **開銷。** 每條提示、每個工具結果、每個注入的附件各一次服務端請求（Claude Code 對每個附件只問一次並記住結果），工具呼叫裡的每個引用再加一次解析和一次校驗。
- **不覆蓋的內容。** 系統提示、斜槓命令引數、skill 正文，以及開啟封存之前寫下的歷史，會原樣到達 Claude。OpenViking 自己的工具按名字裡含 `openviking` 識別：把 OpenViking MCP 伺服器註冊成別的名字時，它的 `privacy_upsert`、`write` 或 `remember` 引數裡的引用會在呼叫前換成真實值。
- **誤報的撤銷。** 刪除這個條目（`ov privacy delete auto <target>`），再把這個值加進 `never_mask`，以後就不會再登記。
- **前提。** 封存是外掛 hooks 模組的一部分（`mods/seal/`），前提和[來源卡片](#來源卡片)相同。Claude Code 不載入這個模組時封存不會執行，所有內容原樣發出。讀取設定需要 Claude Code 的程序介面（CLI 有）。沒有這個介面（或輔助指令碼沒有給出結果）時，不管 `ovcli.conf` 怎麼寫，封存都保持關閉，也不顯示提示；在這類環境裡設定 `OPENVIKING_SEAL_SECRETS=1`，提示會被攔下，並說明讀不到設定。
- 封存相關的設定都不是工作區設定，倉庫裡的 `.openviking/config.json` 改不了它們。

用本地服務端試一下：先存一個值（`ov privacy upsert credential demo --values-json '{"token":"<value>"}'`），開啟 `sealSecrets`，啟動 `claude`，讓它 `echo` 這個值：它讀到的回答裡是 `{{ov_privacy:…}}`。再讓它用這個引用執行 `printf '%s' '{{ov_privacy:…}}' > /tmp/t`：`/tmp/t` 裡是真實值。

## 本地召回壓縮器

`recallCompress` 預設 `off`。設為 `client` 時，召回摘要（digest）通過 `claude -p` 在本地生成（預設 Haiku、low effort，可用 `recallCompressModel` 換模型），token 開銷走你自己的訂閱。設為 `auto` 時，找到可用的 `claude` CLI 就用本地壓縮器，否則用服務端的摘要。壓縮子程序執行時關閉所有 OpenViking hook，不會遞迴；壓縮失敗時回退為未壓縮的上下文塊。見[召回摘要](../../../../docs/zh/agent-integrations/16-capability-reference.md#_3-2-5-recall-digest)。

## Skill 經驗

一個可選的 `PostToolUse` hook，匹配 `Read`（`hosts/claude-code/skill-experience.mjs`）。開啟 `skillExperience`（`OPENVIKING_SKILL_EXPERIENCE`，預設關閉）後，讀取 skills 目錄下的 `SKILL.md` 時，會注入一小段 OpenViking 裡相關的經驗記憶，最多 `skillExperienceLimit` 條（預設 3）。

## 子 agent 捕獲

Claude Code 是唯一捕獲子 agent 的 hook 宿主：`SubagentStop` 時外掛讀取子 agent 的 transcript，捕獲到它自己的會話 `cc-<session_id>__subagent-<agent_id>`，然後 commit。`skipSubagentSessions` 可關閉。見[子 agent](../../../../docs/zh/agent-integrations/16-capability-reference.md#_3-3-5-subagent-session-comparison)。

## 故障排除

先跑內建的體檢指令碼——它會檢查安裝（marketplace、啟用狀態、hooks、MCP 接線）、解析後的配置（哪個檔案生效、API key 脫敏展示）、連線（可達性、鑑權、`/mcp`）和最近的 hook 活動，並給每個問題附上修復建議：

```bash
node "$(jq -r '.plugins["openviking-memory@openviking"][0].installPath' ~/.claude/plugins/installed_plugins.json)/hosts/claude-code/ov-memory-doctor.mjs"
```

也可以直接讓 Claude 檢查外掛：`ov-memory-doctor` skill 會運行同一個指令碼並解讀報告。當 server 與外掛在同一臺機器上（loopback url）時，報告還會多一節 Server health：埠上是否有 server 在監聽、ov.conf 裡只有外掛會讀而 server 會拒絕啟動的鍵、以及 `GET /ready`；其餘 server 端檢查（配置校驗、實際 embedding 探測、native engine、磁碟）仍由 `openviking-server doctor` 負責。

設定 `OPENVIKING_DEBUG=1`，hook 日誌寫到 `~/.openviking/logs/cc-hooks.log`。

## 外掛結構

Claude Code 使用外掛根目錄的預設位置；`hosts/claude-code/` 下是隻有 Claude Code 才有的檔案。

```
agent-hook-plugin/
├── .claude-plugin/plugin.json   # Claude Code 外掛 manifest
├── hooks/hooks.json             # hook 註冊 + hooks 模組
├── .mcp.json                    # MCP 伺服器配置（本地 stdio 代理）
├── commands/ov.md               # /openviking-memory:ov
├── mods/
│   ├── register.ts              # hooks 模組入口
│   ├── seal/                    # 封存金鑰
│   └── usage/                   # 來源卡片
├── scripts/
│   ├── hook.mjs                 # 所有 hook 事件：`hook.mjs <Event> claude-code`
│   ├── uri-guard.mjs            # PreToolUse 守衛
│   └── statusline.mjs           # 狀態行
├── servers/mcp-proxy.mjs        # stdio -> OpenViking /mcp 橋接
├── skills/                      # 自帶的 skill
├── lib/                         # 共享庫和 hook 流程（lib/flow/）
└── hosts/claude-code/
    ├── host.mjs                 # 流程如何讀取 Claude Code 的 payload 和 transcript
    ├── state.mjs                # 狀態行快照
    ├── compressor.mjs           # 本地召回壓縮器
    ├── ov-status.mjs            # /openviking-memory:ov 報告
    ├── ov-memory-doctor.mjs     # 診斷指令碼（ov-memory-doctor skill）
    ├── skill-experience.mjs     # PostToolUse(Read) skill 經驗
    ├── seal-prompt.mjs          # mods/seal 的設定輔助指令碼
    ├── setup.mjs                # 互動式 ovcli.conf 嚮導
    └── STATUSLINE.md            # 狀態行說明
```

## License

Apache-2.0，與 [OpenViking](https://github.com/volcengine/OpenViking) 相同。
