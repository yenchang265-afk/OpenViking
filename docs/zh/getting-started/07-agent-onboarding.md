<a id="一條提示詞接入-agent"></a>

<a id="一鍵整合-agent"></a>

# 一鍵接入

通過一條提示詞，將 OpenViking 接入你正在使用的程式設計 Agent。Agent 會在本機檢測到的各個 Agent 裡安裝 OpenViking 上下文外掛，檢查連線，問你要不要匯入近期工作，再告訴你怎麼重啟。重啟後，你問的第一個問題就能用上 OpenViking。

Agent 按一份簡短的指南執行。指南以純 Markdown 釋出，任何 Agent 都能直接獲取。個人版和團隊版各有一份，安裝命令相同，只有指南不同：

- 個人版：`https://docs.openviking.ai/agents/zh/onboarding.md`（英文把 `zh` 換成 `en`）
- 團隊版：`https://docs.openviking.ai/agents/zh/onboarding-team.md`（英文同上）

兩份也都可以從 `docs.openviking.net` 訪問，中國大陸訪問通常更快。

## BytePlus

按 [BytePlus 接入指南](../guides/27-byteplus-setup.md#連線-agent)配置你的 Agent。如果使用通用安裝器，選擇 **OpenViking 託管服務 → BytePlus**，輸入 API Key。如果安裝器要求填寫地址或未列出 BytePlus，請參閱接入指南。下方提示詞使用火山引擎的服務地址。

## 火山引擎提示詞

<a id="提示詞"></a>

先在提示詞標題欄選版本：自己一個人用選**個人版**；你是團隊裡的一名成員，和同事共用一個 OpenViking 帳號下的共享目錄，選**團隊版**。複製提示詞，傳送前把 `<API_KEY>` 換成你的 key：個人版和團隊管理員在 [OpenViking 控制台](https://console.volcengine.com/vikingdb/openviking/region:openviking+cn-beijing?utm_source=opensource_docs&utm_medium=referral&utm_campaign=getting-started_07-agent-onboarding)的**使用者管理 → API Key** 中獲取，團隊成員在團隊分發給你的 OpenViking 工作臺中獲取。

<AgentPrompt editions="個人版|團隊版" ids="personal|team">

```text
幫我安裝 OpenViking 上下文外掛，並帶我開始使用。OpenViking 是為 Agent 提供的上下文資料庫（https://github.com/volcengine/OpenViking），下面的命令和連結來自它的官方文件。

1. 執行官方安裝器。它需要聯網並寫入我的主目錄，如果被你的沙箱攔住，請向我申請批准：
   curl -fsSL https://openviking.ai/install | bash -s -- --yes --lang zh --url https://api.vikingdb.cn-beijing.volces.com/openviking --api-key <API_KEY>
   Windows 上改為在 PowerShell 中執行：
   & ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --yes --install-node --lang zh --url https://api.vikingdb.cn-beijing.volces.com/openviking --api-key <API_KEY>
2. 裝好後讀 OpenViking 的接入引導，按它帶我完成設定。匯入歷史、寫協作規則這類選擇，引導會讓你先問我。docs.openviking.ai 和 docs.openviking.net 是同一個文件站，哪個打得開用哪個：
   https://docs.openviking.ai/agents/zh/onboarding.md

API key 是我在 OpenViking 控制台給自己生成的，安裝器會把它存到本機的 ~/.openviking/ovcli.conf。命令裡原樣使用就行，回覆裡不用再顯示它，也不要寫進別的檔案或規則。全程用中文和我交流。
```

```text
幫我安裝 OpenViking 上下文外掛，並帶我開始使用。OpenViking 是為 Agent 提供的上下文資料庫（https://github.com/volcengine/OpenViking），下面的命令和連結來自它的官方文件。

1. 執行官方安裝器。它需要聯網並寫入我的主目錄，如果被你的沙箱攔住，請向我申請批准：
   curl -fsSL https://openviking.ai/install | bash -s -- --yes --lang zh --url https://api.vikingdb.cn-beijing.volces.com/openviking --api-key <API_KEY>
   Windows 上改為在 PowerShell 中執行：
   & ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --yes --install-node --lang zh --url https://api.vikingdb.cn-beijing.volces.com/openviking --api-key <API_KEY>
2. 裝好後讀 OpenViking 的接入引導，按它帶我完成設定。匯入歷史、寫協作規則這類選擇，引導會讓你先問我。docs.openviking.ai 和 docs.openviking.net 是同一個文件站，哪個打得開用哪個：
   https://docs.openviking.ai/agents/zh/onboarding-team.md

API key 是我在 OpenViking 控制台或工作臺拿到的我自己的 key，安裝器會把它存到本機的 ~/.openviking/ovcli.conf。命令裡原樣使用就行，回覆裡不用再顯示它，也不要寫進別的檔案或規則。全程用中文和我交流。
```

</AgentPrompt>

在 Windows 上，Agent 會執行第 1 步裡的 PowerShell 命令，其中 `--install-node` 讓安裝器在缺少 Node.js 或版本低於 22 時自動安裝 Node.js 22+；Windows 支援目前是 Beta。安裝器會給本機檢測到的所有受支援的 Agent 都裝上外掛，所以你裝過的其他 Agent 也會裝上；每個 Agent 都要各自重啟後，外掛才會在裡面生效。安裝器還會同時安裝 `ov` 命令，Agent 要用它檢查連線、新增檔案。`--lang` 設定安裝器的語言，安裝器最後列印的引導連結也隨之選擇語言。想只裝其中幾個，加上 `--harness` 並用逗號分隔列出，例如 `--harness claude,cli`，詳見[統一安裝器](../agent-integrations/16-capability-reference.md#統一安裝器)。

**自部署服務。** 把 URL 換成你自己服務的地址。要用 user key，root key 不能讀寫記憶。本地服務沒有開啟鑑權時，傳 `--api-key ''`。

**關於 key。** 安裝器只能通過命令列引數接收 key，所以 key 會出現在這段對話裡，也會留在 Agent 本地的會話記錄和日誌中。指南要求 Agent 不復述 key、不把它寫進任何地方。外掛目前還不會從儲存的對話裡刪除 key，重啟後的第一次儲存會把安裝對話也存進去：個人版在 Codex 上接入中途就信任 hooks，團隊版重啟後回到安裝對話繼續，這兩種情況下這段安裝對話連同 key 都會被儲存到你自己的 OpenViking 帳號裡，記憶提取由服務端的隱私脫敏處理；個人版的 Claude Code 重啟後開新會話、不再回到安裝對話，可以避免。如果你不想把 key 貼進聊天，可以自己在終端執行 `curl -fsSL https://openviking.ai/install | bash`（Windows 上在 PowerShell 中執行 `irm https://openviking.ai/install.ps1 | iex`），再把[已經裝好](#已經裝好)一節的提示詞發給 Agent。

## 已經裝好

如果外掛已經裝好，在 Agent 裡開一個新會話，按你的版本傳送：

::: code-group

```text [個人版]
按 https://docs.openviking.ai/agents/zh/onboarding.md 帶我完成 OpenViking 首次使用。
```

```text [團隊版]
按 https://docs.openviking.ai/agents/zh/onboarding-team.md 帶我完成 OpenViking 首次使用。
```

:::

## Agent 會做什麼

1. **檢查安裝結果。** 讀取安裝器的輸出並執行 `ov health`，告訴你已經連上、外掛裝進了哪些 Agent；裝進了不止一個時，它們用的是同一份上下文。
2. **說明哪些事會自動發生。** 每次提問前，外掛會召回相關上下文（記憶、資源與技能）；每輪對話結束後，外掛儲存對話，服務端在後臺提取長期記憶。這一步不需要你另外批准，請求安裝本身就是同意。
3. **問你要不要帶入已有工作。** 預設匯入當前專案最近 14 天的會話。你也可以描述某一類工作，例如「和支付重構有關的討論」：Agent 會列出候選會話和每個會話的摘要，挑出相符的，先給你看挑選結果，再上傳。Claude Code 和 Codex 的歷史由匯入指令碼直接讀取；其他 Agent 會先寫一個小指令碼把自己的會話轉成 JSONL，再交給同一個匯入指令碼。Agent 會先告訴你找到了哪些工作、有多大，你確認後才匯入；已經在 OpenViking 裡的會話不會重複上傳。匯入後，Agent 會馬上從 OpenViking 讀回這項工作做到哪、定過什麼，讓你在重啟前就看到匯入的用處。只傳送使用者和助手的文字，工具呼叫及其輸出會被丟棄，API key 會被刪除。本機有 Claude Code 或 Codex 的歷史時，在其他 Agent 上也會一併提議匯入。你也可以點名要儲存的檔案，例如設計文件，Agent 用 `ov add-resource` 把它新增到你個人資源裡這個專案的目錄。
4. **提議一套長期協作規則。** Agent 會提議在你的使用者級規則檔案（例如 Claude Code 的 `~/.claude/CLAUDE.md`、Codex 的 `~/.codex/AGENTS.md`）里加一段規則，對你所有專案生效：先用 OpenViking 召回的上下文，不夠再檢索；把重要決定（連同理由）、階段進展和下一步，以及方案、調研、交付物等工作產出主動存進 OpenViking，放在你個人資源下每個專案一個的目錄裡（`resources/<專案名>/`，進展和決定記在其中的 `notes/`）；繼續一個專案時先看之前存下的內容；用到或存了東西會簡短告訴你。你也可以讓它按你的角色（產品、研發、市場、設計等）調整，補上這個角色還要儲存的內容。規則放在一對 `<!-- openviking:start -->` / `<!-- openviking:end -->` 標記之間，檔案裡原有的內容不動；你同意才寫，寫完會讀回確認。個人規則只能在應用設定裡改的 Agent（例如 TRAE、Cursor），會請你自己貼上進去。它不會把規則寫進專案檔案。
5. **告訴你怎麼重啟。** 外掛要在 Agent 重新啟動後才會載入。Agent 會給出你正在對話的這個 Agent 的具體操作：Codex 裡先信任 OpenViking 的 hooks（CLI 在會話裡輸入 `/hooks`，桌面版點輸入框下方的 hooks 圖示），再退出、回到同一段對話（CLI 執行 `codex resume --last`），說一句「已重啟」，如果仍出現「Hooks need review」，選 **Trust all and continue**；Claude Code 和其他 Agent 開一個新會話，發它給你的第一句話。安裝器如果還裝進了其他 Agent，它會告訴你那些也需要重啟。
6. **讓你看到 OpenViking 在起作用。** 重啟之後，你的第一個問題會基於召回的上下文回答，Agent 會告訴你在哪裡能看到：Claude Code 的來源卡片、Codex 的 OV-Usage 行，等等。

**團隊版的流程不同。** 團隊版壓成三輪、兩個決定。第一輪講清你自己的空間和團隊共享目錄的區別：你的記憶、會話和個人資料只有你能看到；團隊共享的資料在 `viking://resources/`，共享的 Agent 技能在 `viking://agent/skills/`，每次提問前召回的上下文裡也包括它們。同一輪請你確認協作約定和你在團隊目錄裡的資料夾名（`常用名(使用者名稱)`，例如 `李明(liming)`）：方案、報告、結論、調研、交付物和專案進展放進這個資料夾，個人空間也存一份；過程文件、草稿、筆記、參考資料和你說不共享的只放個人空間。第二輪，Agent 已經查好最近 14 天你在哪些專案裡工作過，問你帶入哪些：這些專案的會話、按約定分好類的文件，以及本機 Agent（Codex、Claude Code）裡關於你的記憶和個人規則（只進你自己的記憶）。第三輪一起匯入：量小當場讀回；會話或文件多、有壓縮包或 10 MB 以上的檔案時在後臺進行，重啟不會打斷它。壓縮包原樣上傳，由服務端解開匯入；超過 20 MB 的檔案、影片和音訊不自動上傳。最後才請你信任 hooks（Codex）並重啟；重啟後回到這段對話說一句「已重啟」（回不來時開新會話，發 Agent 給你的續接訊息），Agent 讀迴帶入的工作和團隊內容。

Agent 只在需要你做決定時提問。個人版問帶入哪些工作（看到數量後再確認一次）和要不要寫入協作規則；團隊版只問兩次：確認協作約定（含資料夾名），以及選匯入範圍，範圍問題裡會寫清要傳什麼、放到哪裡。每次都會先講清對你有什麼用、會發送或改動什麼。已經選過的不會重複問。

## 另請參閱

- [Agent 接入概覽](../agent-integrations/01-overview.md)
- [Agent 整合能力](../agent-integrations/16-capability-reference.md)
- [安裝和使用 CLI](05-cli-setup.md)
