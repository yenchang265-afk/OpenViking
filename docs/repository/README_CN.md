> 本倉庫為 `yenchang265-afk/OpenViking` 分支。支援的提供程式、原始碼安裝方式與上游套件差異，請參閱[分支相容性](../zh/reference/config/fork.md)。

<div align="center">

<a href="https://openviking.ai/" target="_blank">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/volcengine/OpenViking/main/docs/images/readme-logo-dark.png">
    <img alt="OpenViking" src="https://raw.githubusercontent.com/volcengine/OpenViking/main/docs/images/readme-logo-light.png" width="300" height="56">
  </picture>
</a>

### AI 智慧體的上下文資料庫

[English](../../README.md) / 中文 / [日本語](README_JA.md)

<a href="https://www.openviking.ai">官網</a> · <a href="https://studio.openviking.ai">線上體驗</a> · <a href="https://openviking.ai/superagent?lang=zh&amp;utm_source=github&amp;utm_medium=referral&amp;utm_campaign=readme">SuperAgent</a> · <a href="https://github.com/volcengine/OpenViking">GitHub</a> · <a href="https://github.com/volcengine/OpenViking/issues">問題反饋</a> · <a href="https://docs.openviking.ai/">文件</a> · <a href="https://blog.openviking.ai/">部落格</a>

<p>
  <a href="https://github.com/volcengine/OpenViking/releases"><img src="https://img.shields.io/github/v/release/volcengine/OpenViking?color=369eff&labelColor=black&logo=github&style=flat-square" alt="release"></a>
  <a href="https://github.com/volcengine/OpenViking"><img src="https://img.shields.io/github/stars/volcengine/OpenViking?labelColor&style=flat-square&color=ffcb47" alt="stars"></a>
  <a href="https://github.com/volcengine/OpenViking/issues"><img src="https://img.shields.io/github/issues/volcengine/OpenViking?labelColor=black&style=flat-square&color=ff80eb" alt="issues"></a>
  <a href="https://github.com/volcengine/OpenViking/graphs/contributors"><img src="https://img.shields.io/github/contributors/volcengine/OpenViking?color=c4f042&labelColor=black&style=flat-square" alt="contributors"></a>
  <a href="https://github.com/volcengine/OpenViking/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-AGPLv3-white?labelColor=black&style=flat-square" alt="license"></a>
  <a href="https://github.com/volcengine/OpenViking/commits/main"><img src="https://img.shields.io/github/last-commit/volcengine/OpenViking?color=c4f042&labelColor=black&style=flat-square" alt="last commit"></a>
</p>

<p>
  <a href="https://railway.com/deploy/openviking"><img src="https://railway.com/button.svg" alt="Deploy on Railway" height="30"></a>
</p>

<p>
  <a href="https://docs.openviking.ai/zh/about-us#微信群"><img src="../images/community/wechat.svg" width="18" height="18" alt="微信">&nbsp;微信</a> ·
  <a href="https://discord.com/invite/eHvx8E9XF3"><img src="../images/community/discord.svg" width="18" height="18" alt="Discord">&nbsp;Discord</a> ·
  <a href="https://x.com/openvikingai"><picture><source media="(prefers-color-scheme: dark)" srcset="../images/community/x-dark.svg"><img src="../images/community/x.svg" width="16" height="16" alt="X"></picture>&nbsp;X</a>
</p>

<a href="https://trendshift.io/repositories/19668" target="_blank"><img src="https://trendshift.io/api/badge/repositories/19668" alt="volcengine%2FOpenViking | Trendshift" style="width: 250px; height: 55px;" width="250" height="55"/></a>

</div>

***

## OpenViking 是什麼

OpenViking 是面向 AI 智慧體的開源上下文資料庫——用一個檔案系統裝下 Agent 所知道的一切：知識、記憶和技能。

大多數 Agent 記憶是個黑盒：文本進去，向量出來，沒人看得到裡面到底存了什麼。OpenViking 換一種做法，把上下文組織成 `viking://` 虛擬檔案系統。Agent 像操作檔案一樣用 `ls`、`tree`、`read`、`write`、`grep` 瀏覽和修改；你也可以隨時開啟目錄，檢視和編輯 Agent 記住的內容。每個目錄都帶有自動生成的摘要，Agent 先掃摘要，再決定讀哪些內容。

<a href="https://studio.openviking.ai" target="_blank" rel="noopener noreferrer">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../images/studio-filesystem-dark.png">
    <img src="../images/studio-filesystem.png" alt="OpenViking Studio 檔案系統：瀏覽個人記憶與資源">
  </picture>
</a>

[線上體驗 OpenViking Studio](https://studio.openviking.ai)，無需安裝。 [自行部署 Web Studio](../../web-studio/README_CN.md)。

## 為什麼用 OpenViking

- **一個檔案系統，裝下知識、記憶和技能。** 資源存放文件和程式碼，記憶保留使用者偏好與經驗，技能定義任務的執行方式——不只是抽取出來的"記憶條目"，而是完整上下文，每一項都有 `viking://` URI 供瀏覽和檢索。→ [Viking URI](https://docs.openviking.ai/zh/concepts/viking-uri) · [上下文型別](https://docs.openviking.ai/zh/concepts/context-model)
- **在目錄裡檢索，而不是在整個索引裡撈。** 把語義檢索限定在某個專案或記憶子樹內，而不是掃描一個扁平的向量池。`find` 直接執行查詢，`search` 結合會話上下文規劃檢索。→ [檢索機制](https://docs.openviking.ai/zh/concepts/retrieval)
- **先看摘要，再讀原文。** 自動生成的目錄摘要（L0）和概覽（L1）幫助 Agent 判斷相關性，再決定是否讀取全文（L2）。→ [上下文分層](https://docs.openviking.ai/zh/concepts/context-model)
- **會話沉澱為可讀的檔案。** 提交會話後，對話被歸檔，記憶被提取為可檢視、可編輯、可合併的 Markdown。啟用 VikingBot 後，`ov compile` 還能把資料整理成 Wiki、知識圖譜或報告。→ [上下文提取](https://docs.openviking.ai/zh/concepts/extraction) · [上下文編譯](https://docs.openviking.ai/zh/features/context-compilation)

[架構](https://docs.openviking.ai/zh/concepts/architecture) · [設計思路](https://blog.openviking.ai/post/openviking-context-database/)

```
viking://
├── resources/              # 資源：專案文件、程式碼庫、網頁等
│   └── my_project/
│       ├── docs/
│       │   ├── api/
│       │   └── tutorials/
│       └── src/
└── user/
    └── {user_id}/
        ├── memories/
        │   └── preferences/
        │       ├── writing_style
        │       └── coding_habits
        ├── resources/
        │   └── private_project/
        ├── skills/
        │   ├── search_code
        │   └── analyze_data
        └── peers/
            └── web-visitor-alice/
```

三個載入層級：

- **L0（摘要）**：一句話總結，用來快速判斷相關性。
- **L1（概覽）**：核心資訊和使用場景，供規劃階段決策。
- **L2（詳情）**：完整原始資料，只在需要時讀取。

經過語義處理的目錄帶有 L0/L1 摘要，Agent 可以先判斷相關性，再讀取全文：

```
viking://resources/my_project/
├── .abstract.md           # L0：約 100 tokens——快速判斷相關性
├── .overview.md           # L1：約 2k tokens——結構和要點
└── docs/
    ├── .abstract.md
    ├── .overview.md
    └── api/
        ├── auth.md         # L2：完整內容，按需載入
        └── endpoints.md
```

## 評測結果

[DolphinBench](https://dolphinbench.ai/leaderboard/) 是辦公場景的 Agent 記憶評測。3 個模擬使用者各有約 50 萬 token 帶日期的聊天、郵件和文件歷史，600 道題每道都要 Agent 用記住的東西，在郵件、日曆、文件、聊天等模擬應用裡把事辦對：發給誰、約哪天、寫什麼。判分只看 Agent 實際呼叫的應用操作；每道題都經過認證，帶上相關歷史能通過、不帶就做不對。

下面每組執行都用同一個 Agent（Hermes Agent 0.21.0）、同一個模型（GPT 5.6 Luna）和官方評分程式，只換記憶層。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/dolphinbench-dark.svg">
  <img alt="DolphinBench, Hermes Agent 0.21.0 + GPT 5.6 Luna, tasks passed out of 600: OpenViking 475 (79.2%, median 33.6 s); Mem0 (open source) 424 (37.7 s); Hindsight 417 (55.3 s); Honcho 411 (44.7 s); Hermes built-in memory 394 (44.4 s); Supermemory 355 (52.7 s)." src="../images/dolphinbench-light.svg">
</picture>

- OpenViking 做對 **475 / 600 道（79.2%）**，比 Hermes 自帶記憶（394 道，65.7%）多 81 道。
- 每題耗時中位數 **33.6 秒**，是這組裡最短的。

其他方案的成績來自 DolphinBench [官方執行記錄](https://github.com/mem0ai/dolphinbench/tree/main/results)。OpenViking 的完整執行記錄（配置、回答、工具呼叫和判分）已[提交給 DolphinBench](https://github.com/mem0ai/dolphinbench/pull/15)，尚待合入官方榜單。

此前在 LoCoMo 和 tau2-bench 上的結果見[評測報告](https://blog.openviking.ai/post/openviking-benchmark-results/)。自己執行評測，請從 [RAG 與 Memory 評測指南](../../benchmark/README_zh.md)開始。

## 快速開始

先準備一個 OpenViking 服務；已經有服務的話，直接跳到[接入你的 Agent](#接入你的-agent)。自部署需要 uv、Python 3.11.5+，以及一個提供 embedding 模型和 VLM 的模型服務。

<details open>
<summary><strong>讓 agent 幫你部署</strong></summary>

```text
按這份文件，幫我安裝並啟動 OpenViking Server：

https://docs.openviking.ai/zh/agents/onboarding

模型提供商、模型、workspace 目錄，以及服務要不要對其他機器開放，都先問我，
不要猜。向我要模型的 API key 時，告訴我不想把它貼進對話的話可以怎麼給你；
不要複述。

服務啟動後，告訴我服務地址，以及有沒有開鑑權。
```

agent 會先問你用哪家模型服務，以及它的 API key。

</details>

<details>
<summary><strong>自己動手部署</strong></summary>

安裝 OpenViking 並執行配置嚮導，在嚮導裡配置模型：

```bash
uv tool install openviking --upgrade && openviking-server init
```

`init` 將配置寫入 `~/.openviking/ov.conf`，支援火山引擎、OpenAI、Codex OAuth、Kimi、GLM 和本地 Ollama 等選項，詳見[配置指南](https://docs.openviking.ai/zh/reference/config/server)。服務在前臺執行，終端不要關。

</details>

<details>
<summary><strong>使用 OpenViking Service（火山引擎託管）</strong></summary>

同一個 OpenViking 服務，由火山引擎替你執行。前 50 個檔案免費。在[火山引擎產品頁](https://www.volcengine.com/product/openviking-service?utm_source=github&utm_medium=referral&utm_campaign=readme)開通後，到控制台的「使用者管理 → API Key」建立一個 API key。在嚮導中選擇 Volcengine 後，服務地址會自動設定。手動配置時，請使用 `https://api.vikingdb.cn-beijing.volces.com/openviking`。

</details>

<details>
<summary><strong>使用 OpenViking Service（BytePlus 託管）</strong></summary>

[BytePlus](https://openviking.ai/byteplus?utm_source=github&utm_medium=referral&utm_campaign=readme) 在亞太地區（柔佛）託管 OpenViking。在配置嚮導中輸入例項的 API Key。選擇 BytePlus 後，服務地址會自動設定。CLI 與 Agent 接入方法見 [BytePlus 接入指南](https://docs.openviking.ai/zh/operate/deployment/cloud-providers?utm_source=github&utm_medium=referral&utm_campaign=readme)。

</details>

### 用 CLI 試一試

`openviking` 安裝包包含 `ov` CLI。服務執行時，匯入程式碼庫並檢索：

```bash
ov status
ov add-resource https://github.com/volcengine/OpenViking
# 將 TASK_ID 替換為返回的 task_id；重複查詢，直到狀態為 completed
ov task status TASK_ID
ov ls viking://resources/
ov tree viking://resources/volcengine -L 2
ov find "what is openviking"
ov grep "openviking" --uri viking://resources/volcengine/OpenViking/docs/zh
```

`ov find` 返回匹配的上下文及其 URI，可繼續檢視內容。客戶端配置（`ov config`）、CLI 獨立安裝和索引維護，見 [CLI 安裝](https://docs.openviking.ai/zh/getting-started/cli)。

構建自己的應用，可使用 [Python](../../sdk/python/README_CN.md)、[Go](../../sdk/go/README_CN.md)、[TypeScript](../../sdk/typescript/README_CN.md) SDK 或 [HTTP API](https://docs.openviking.ai/zh/reference/api/overview)。

## 接入你的 Agent

把 coding agent 接入 OpenViking，跨會話共享上下文。OpenViking 外掛安裝指令碼支援 Claude Code、Codex、Cursor、TRAE、OpenCode 等，會自動檢測本機裝了哪些。

<details open>
<summary><strong>讓 agent 幫你安裝</strong></summary>

```text
幫我安裝 OpenViking 上下文外掛，並帶我開始使用。OpenViking 是為 Agent 提供的上下文資料庫（https://github.com/volcengine/OpenViking），下面的命令和連結來自它的官方文件。

1. 執行官方安裝器。它需要聯網、寫入我的主目錄，缺少 Node.js 時還會安裝它，如果被你的沙箱攔住，請向我申請批准：
   curl -fsSL https://openviking.ai/install | bash -s -- --yes --with-dependencies --lang zh --url <SERVER_URL> --api-key <API_KEY>
   Windows 上改為在 PowerShell 中執行：
   & ([scriptblock]::Create((irm https://openviking.ai/install.ps1))) --yes --with-dependencies --lang zh --url <SERVER_URL> --api-key <API_KEY>
2. 裝好後讀 OpenViking 的接入引導，按它帶我完成設定。匯入歷史、寫協作規則這類選擇，引導會讓你先問我。docs.openviking.ai 和 docs.openviking.net 是同一個文件站，哪個打得開用哪個：
   https://docs.openviking.ai/agents/zh/onboarding.md

API key 是我在這個服務上給自己生成的 user key，安裝器會把它存到本機的 ~/.openviking/ovcli.conf。命令裡原樣使用就行，回覆裡不用再顯示它，也不要寫進別的檔案或規則。全程用中文和我交流。
```

傳送前把 `<SERVER_URL>` 換成你的服務地址，把 `<API_KEY>` 換成 user key，root key 讀寫不了記憶。服務沒開鑑權的話，傳 `--api-key ''`。

</details>

<details>
<summary><strong>自己在終端安裝</strong></summary>

執行安裝指令碼，按提示勾選工具、選擇服務。託管例項選擇「OpenViking 託管服務」，再選擇「BytePlus」或「Volcengine」。本機服務選擇「自建 / 本地」，其他服務選擇「自定義 URL」。舊版安裝器連線 BytePlus 時使用「自定義 URL」。開了鑑權的話，填 user key，不是 root key。

```bash
curl -fsSL https://openviking.ai/install | bash
# AI agent 如不確定是否執行，可先閱讀指令碼頭部，其中寫明瞭它會做什麼、如何核實。
```

Windows 上（Beta）在 PowerShell 中執行：

```powershell
irm https://openviking.ai/install.ps1 | iex
```

</details>

裝完後重啟 agent。指令碼結尾會列出每個工具的後續步驟，例如：

```text
  Claude Code
    下一步： 重啟 Claude Code
    ⋮
    驗證： 在會話中執行 /openviking-memory:ov
```

Codex 首次啟動會停在 `Hooks need review`，選 `Trust all and continue`。

試一下：讓它記住你的一個偏好，過一會兒開個新會話再問。記憶在後臺整理，剛說完查不到是正常的。

安裝指令碼需要 Node.js 18+（Windows 上為 22+），缺少時會先詢問再安裝；加上 `--with-dependencies` 則不詢問，直接安裝。只有這一步可能需要管理員許可權，僅限 Linux 和沒有 Homebrew 的 Mac（[詳情](https://docs.openviking.ai/zh/agents/overview#missing-dependencies)）。macOS 和 Linux 上還需要 curl；Windows 上用系統自帶的 PowerShell 即可執行，不需要 WSL 或 Git for Windows。

各整合的接入文件：

<table>
<tbody>
<tr>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/claude-code"><img src="../images/integrations/logos/claude-code.png" width="32" height="32" alt=""><br><strong>Claude</strong></a><br>
<sub>Hooks&nbsp;+&nbsp;MCP</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/codex"><picture><source media="(prefers-color-scheme: dark)" srcset="../images/integrations/logos/openai-dark.svg"><img src="../images/integrations/logos/openai.svg" width="32" height="32" alt=""></picture><br><strong>Codex</strong></a><br>
<sub>Hooks&nbsp;+&nbsp;MCP</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/cursor"><img src="../images/integrations/logos/cursor.png" width="32" height="32" alt=""><br><strong>Cursor</strong></a><br>
<sub>Hooks&nbsp;+&nbsp;MCP</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/trae"><img src="../images/integrations/logos/trae.png" width="32" height="32" alt=""><br><strong>TRAE</strong></a><br>
<sub>Hooks&nbsp;+&nbsp;MCP</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/openclaw"><img src="../images/integrations/logos/openclaw.png" width="32" height="32" alt=""><br><strong>OpenClaw</strong></a><br>
<sub>上下文引擎</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/hermes"><img src="../images/integrations/logos/hermes-agent.png" width="32" height="32" alt=""><br><strong>Hermes</strong></a><br>
<sub>內建記憶</sub>
</td>
</tr>
</tbody>
<tbody>
<tr>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/opencode"><img src="../images/integrations/logos/opencode.png" width="32" height="32" alt=""><br><strong>OpenCode</strong></a><br>
<sub>Plugin&nbsp;+&nbsp;MCP</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/pi"><picture><source media="(prefers-color-scheme: dark)" srcset="../images/integrations/logos/pi-dark.svg"><img src="../images/integrations/logos/pi.svg" width="32" height="32" alt=""></picture><br><strong>pi</strong></a><br>
<sub>原生擴充套件</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="../images/agents/zh/deerflow-memory-manager.md"><picture><source media="(prefers-color-scheme: dark)" srcset="../images/integrations/logos/deerflow-dark.svg"><img src="../images/integrations/logos/deerflow.svg" width="32" height="32" alt=""></picture><br><strong>DeerFlow</strong></a><br>
<sub>Plugin&nbsp;+&nbsp;MCP</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/dsh"><picture><source media="(prefers-color-scheme: dark)" srcset="../images/integrations/logos/dsh-dark.svg"><img src="../images/integrations/logos/dsh.svg" width="32" height="32" alt=""></picture><br><strong>DSH</strong></a><br>
<sub>Plugin&nbsp;+&nbsp;MCP</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="../images/agents/zh/doubao-work.md"><img src="../images/integrations/logos/doubao-work.png" width="32" height="32" alt=""><br><strong>豆包工作</strong></a><br>
<sub>連接器</sub>
</td>
<td align="center" valign="bottom" width="16%">
<a href="https://docs.openviking.ai/zh/agents/langchain-langgraph"><img src="../images/integrations/logos/langchain.svg" width="32" height="32" alt=""><br><strong>LangChain</strong></a><br>
<sub>工具&nbsp;+&nbsp;儲存</sub>
</td>
</tr>
</tbody>
</table>

**通用接入**

<table>
<tr>
<td align="center" valign="bottom" width="50%">
<a href="https://docs.openviking.ai/zh/agents/plugin-development"><img src="../images/integrations/logos/agent-plugins.svg" width="32" height="32" alt=""><br><strong>Agent&nbsp;Plugins&nbsp;1.0</strong></a>
</td>
<td align="center" valign="bottom" width="50%">
<a href="https://docs.openviking.ai/zh/agents/mcp"><img src="../images/integrations/logos/mcp.svg" width="32" height="32" alt=""><br><strong>MCP&nbsp;客&#8288;戶&#8288;端</strong></a>
</td>
</tr>
</table>

詳細接入方式請參考 [Integrations](https://openviking.ai/integrations)。

框架應用請參考 [LangChain/LangGraph 和 Microsoft Agent Framework 整合包](../../integrations/frameworks/README.md)，其中也介紹瞭如何新增其他框架介面卡。

## OpenViking Desktop

OpenViking Desktop 是面向 macOS、Windows 與 Linux 的桌面端應用，將上下文工作臺、本地目錄同步、多 Agent 接入、會話召回追蹤與本地記憶/技能同步整合在同一介面。詳細說明與最新版本見 [OpenViking Desktop 文件](https://docs.openviking.ai/zh/agents/openviking-desktop)。

下載（v1.0.47）：

- [macOS Apple Silicon 版（arm64）](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/darwin-arm64/OpenViking-1.0.47-mac-arm64.dmg)
- [macOS Intel 版（x64）](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/darwin-x64/OpenViking-1.0.47-mac-x64.dmg)
- [Windows 版（x64）](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/win32-x64/OpenViking-1.0.47-win-x64.exe)
- [Linux 版（x64 AppImage）](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/linux-x64/OpenViking-1.0.47-linux-x86_64.AppImage) · [Linux 版（x64 .deb）](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/linux-x64/OpenViking-1.0.47-linux-amd64.deb)
- [Linux 版（arm64 AppImage）](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/linux-arm64/OpenViking-1.0.47-linux-arm64.AppImage)

## OpenViking SuperAgent

**記得住團隊的事，也懂得何時開口。** OpenViking SuperAgent 把你自己電腦或雲主機上的 Agent（Claude Code、Codex 等）接進團隊群聊。每個群、每個渠道里聊過的事都記進同一份 OpenViking，沒人 @ 也會在有用時開口；重活交給你的 Agent，它用本機的檔案和工具幹完，再把結果發回來。

<a href="https://openviking.ai/superagent?lang=zh&amp;utm_source=github&amp;utm_medium=referral&amp;utm_campaign=readme"><picture><source media="(prefers-color-scheme: dark)" srcset="../images/superagent-overview-dark.png"><img src="../images/superagent-overview.png" alt="聊天和郵件接入你本機或雲主機上的 SuperAgent。它的主會話和 worker 會話都跑在你自己的 Agent（Claude Code、Codex 等）上，使用工作區工具；OpenViking 提供本地或遠端的知識與記憶。" width="100%" /></picture></a>

**[到官網看使用場景 →](https://openviking.ai/superagent?lang=zh&utm_source=github&utm_medium=referral&utm_campaign=readme)** · [安裝（macOS、Linux、Windows）](../../superagent/install.md) · [文件](../../superagent/README.md) · 需要本地或遠端的 OpenViking 服務。

## VikingBot

VikingBot 是構建在 OpenViking 之上的 AI 智慧體框架：

```bash
pip install "openviking[bot]"
openviking-server --with-bot
ov chat   # 在另一個終端執行
```

官方 Docker 映象內建 VikingBot，預設隨伺服器和控制台 UI 一起啟動。詳情見 [VikingBot 指南](https://docs.openviking.ai/zh/agents/vikingbot)。

## 生產部署

開源伺服器採用 [AGPLv3](../../LICENSE)，可在自己的環境部署，無需啟用碼。見[伺服器配置](https://docs.openviking.ai/zh/getting-started/quickstart)和 [Docker 與部署指南](https://docs.openviking.ai/zh/operate/deployment/self-hosted)。

伺服器支援[帳號與使用者隔離](https://docs.openviking.ai/zh/concepts/multi-tenant-and-access)，並可按需啟用[資源 ACL](https://docs.openviking.ai/zh/concepts/multi-tenant-and-access)。開放非本機訪問前，需配置[身份認證](https://docs.openviking.ai/zh/operate/security/authentication)。

## 商業版本

<table>
<tr>
<td width="50%" valign="top">

<img src="../images/commercial-saas.png" alt="商業化 SaaS 版" width="100%" />

<h3>☁️ 商業化 SaaS 版</h3>
<p>由<a href="https://www.volcengine.com/product/openviking-service?utm_source=github&amp;utm_medium=referral&amp;utm_campaign=readme">火山引擎</a>託管和運維，提供個人版、企業版，以及開源部署的遷移工具。套餐與額度見<a href="https://docs.volcengine.com/docs/84313/2374478">服務文件</a>。<a href="https://openviking.ai/byteplus?utm_source=github&amp;utm_medium=referral&amp;utm_campaign=readme">BytePlus</a> 在亞太地區（柔佛）託管 OpenViking。</p>

</td>
<td width="50%" valign="top">

<img src="../images/commercial-self-hosted.png" alt="私有化部署版" width="100%" />

<h3>🏢 私有化部署版</h3>
<p>部署在自己的雲帳號 / VPC（BYOC）或離線環境中，提供分散式部署和官方技術支援，通過啟用碼啟用。<a href="https://docs.google.com/forms/d/e/1FAIpQLScQqwsm7fvKdjtNiW5rWNXJjoHPtedVzLsKSMJgObtsj2_udA/viewform">諮詢私有化部署</a>。</p>

</td>
</tr>
</table>

## 研究

**讓 Agent 的記憶隨互動演化。** VikingMem 以事件驅動長期記憶的提取、更新與整合，讓有狀態 Agent 在持續互動中積累可複用的經驗。OpenViking 開源了其中的部分核心能力。

> **VikingMem: A Memory Base Management System for Stateful LLM-based Applications**<br>
> Jiajie Fu, Junwen Chen, Mengzhao Wang, Aoxiang He, Maojia Sheng, Xiangyu Ke, Yifan Zhu, and Yunjun Gao.<br>
> arXiv:2605.29640, 2026。已於 2026 年 9 月在 VLDB 2026 完成演講。<br>
> 📄 [在 arXiv 閱讀論文](https://arxiv.org/abs/2605.29640) · [閱讀 PDF](https://arxiv.org/pdf/2605.29640)

**讓目錄結構成為檢索上下文。** 這篇論文為 OpenViking 的目錄語義檢索提供形式化基礎、索引設計與實驗驗證。論文定義了目錄範圍查詢與結構維護操作，並提出 TrieHI，OpenViking 已將其整合，用於在向量排序前確定目錄檢索範圍。檔案系統範式由此貫穿組織與檢索：Agent 可以在專案或記憶子樹內查詢證據、保留周邊上下文，並隨知識演化調整目錄結構。

> **Directory-Aware Query and Maintenance in Vector Databases**<br>
> Mengzhao Wang, Zheng Gong, Jingpei Hu, Jiajie Fu, Maojia Sheng, Junwen Chen, and Yifan Zhu.<br>
> arXiv:2606.16903, 2026。已被 ICDE 接收。<br>
> 📄 [在 arXiv 閱讀論文](https://arxiv.org/abs/2606.16903) · [閱讀 PDF](https://arxiv.org/pdf/2606.16903)

**用更少的 Token 找齊回答所需的證據。** VikingRAG 將語義檢索與文件結構結合，按證據缺口展開相關目錄片段，核心機制已整合到 OpenViking。論文進一步研究檢索軌跡複用與按需升級多輪檢索，在保持回答質量的同時減少重複探索。

> **VikingRAG: Accurate and Token-efficient Retrieval-augmented Generation over Structured Documents**<br>
> Peiyuan Gao, Gaoyuan Zhang, Haojie Qin, Yahui Sun, Qianyi Zhang, Yunhao Zhang, Zeyu Wang, and Wei Lu.<br>
> arXiv:2609.11390, 2026。投遞中。<br>
> 📄 [在 arXiv 閱讀論文](https://arxiv.org/abs/2609.11390) · [閱讀 PDF](https://arxiv.org/pdf/2609.11390)

## 合作伙伴

- [deer-flow](https://github.com/bytedance/deer-flow) - 開源的長週期 SuperAgent 框架
- [NoKV](https://github.com/NoKV-Lab/NoKV) - AI 原生的分散式檔案系統
- [loopx](https://github.com/huangruiteng/loopx) - 輕量級迴圈工程狀態核心
- [Hermes Agent](https://github.com/NousResearch/hermes-agent) - 與使用者共同成長的智慧體
- [NVIDIA cuVS](https://github.com/NVIDIA/cuvs) - GPU 加速的向量搜尋與聚類庫

合作提議請[提交 issue](https://github.com/volcengine/OpenViking/issues)。

## 社群與貢獻

- **文件**：[docs.openviking.ai](https://docs.openviking.ai/) · [FAQ](https://docs.openviking.ai/zh/operate/observability/faq)
- **部落格**：[blog.openviking.ai](https://blog.openviking.ai/)
- **團隊**：[關於我們](https://docs.openviking.ai/zh/about-us)
- **交流**：<a href="https://docs.openviking.ai/zh/about-us#微信群"><img src="../images/community/wechat.svg" width="18" height="18" alt="微信">&nbsp;微信</a> · <a href="https://discord.com/invite/eHvx8E9XF3"><img src="../images/community/discord.svg" width="18" height="18" alt="Discord">&nbsp;Discord</a> · <a href="https://x.com/openvikingai"><picture><source media="(prefers-color-scheme: dark)" srcset="../images/community/x-dark.svg"><img src="../images/community/x.svg" width="16" height="16" alt="X"></picture>&nbsp;X</a>
- **貢獻**：修 bug、加新功能都歡迎——見 [CONTRIBUTING_CN.md](CONTRIBUTING_CN.md)

<a href="https://github.com/volcengine/OpenViking/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=volcengine/OpenViking&amp;columns=15&amp;max=120" alt="OpenViking contributors" />
</a>

## 安全與隱私

漏洞報告方式和受支援的版本，見 [SECURITY.md](../../SECURITY.md)

## 許可證

OpenViking 各元件採用不同的許可證（完整目錄對映見 [LICENSING.md](../../LICENSING.md)）：

- **主專案（服務端、前端、VikingBot）**：AGPLv3——詳見 [LICENSE](../../LICENSE)
- **SDK（`sdk/python`、`sdk/typescript`、`sdk/go`）**：Apache 2.0——詳見 [sdk/python/LICENSE](../../sdk/python/LICENSE)、[sdk/typescript/LICENSE](../../sdk/typescript/LICENSE) 和 [sdk/go/LICENSE](../../sdk/go/LICENSE)
- **CLI（`crates/ov\_cli`、`npm/cli`）**：Apache 2.0——詳見 [crates/ov_cli/LICENSE](../../crates/ov_cli/LICENSE) 和 [npm/cli/LICENSE](../../npm/cli/LICENSE)
- **RAGFS（`crates/ragfs`、`crates/ragfs-python`）**：Apache 2.0——詳見 [crates/ragfs/LICENSE](../../crates/ragfs/LICENSE) 和 [crates/ragfs-python/LICENSE](../../crates/ragfs-python/LICENSE)
- **外掛與示例（`agent-plugins`、`examples`）**：Apache 2.0——詳見 [agent-plugins/LICENSE](../../agent-plugins/LICENSE) 和 [examples/LICENSE](../../examples/LICENSE)。`examples/hermes-plugin` 中的 Hermes 外掛保留其 [MIT 許可證](../../examples/hermes-plugin/LICENSE)。
- **框架整合（`integrations/frameworks`）**：LangChain/LangGraph 介面卡採用 Apache 2.0，Microsoft Agent Framework 介面卡採用 MIT，詳見各包的 `LICENSE`；可執行示例採用 Apache 2.0。
- **third\_party**：各三方專案保留其原有協議
