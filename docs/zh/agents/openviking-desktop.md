---
description: OpenViking 官方桌面端應用，將上下文工作臺、本地目錄同步、多 Agent 接入管理、即時召回追蹤與資產同步整合在同一介面。
---

# OpenViking Desktop

OpenViking Desktop 是 OpenViking 的桌面端應用，把上下文工作臺、多 Agent 接入管理與即時執行動態整合在一個介面裡。

它不會替代各程式設計 Agent 本身的整合，而是複用同一套 OpenViking 配置，幫你管理服務連線與知識庫內容、一鍵接入本機或遠端開發機上的多個 Agent、批次同步歷史會話與本地資產，並直觀核對每一輪對話中的記憶召回與提煉結果。如果更習慣在終端操作，也可以在 macOS、Linux 或 Windows 上用[統一安裝器](./overview.md#install-the-plugins)完成接入。

OpenViking Desktop 支援 macOS（Apple Silicon / Intel）、Windows（x64）與 Linux（x64 / arm64），提供簡體中文與 English 介面及淺色/深色/跟隨系統主題，內建自動更新，可在 **設定** 中隨時切換。

## 下載

頁面開啟後會自動拉取最新發布版本；也可以直接使用下方對應平臺的安裝包。

<DesktopDownloads>

| 平臺 | 架構 | 下載（v1.0.47） |
|------|------|-----------------|
| macOS | Apple Silicon（arm64） | [下載 DMG](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/darwin-arm64/OpenViking-1.0.47-mac-arm64.dmg) |
| macOS | Intel（x64） | [下載 DMG](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/darwin-x64/OpenViking-1.0.47-mac-x64.dmg) |
| Windows | x64 | [下載安裝程式（.exe）](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/win32-x64/OpenViking-1.0.47-win-x64.exe) |
| Linux | x64 | [下載 AppImage](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/linux-x64/OpenViking-1.0.47-linux-x86_64.AppImage) · [下載 .deb](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/linux-x64/OpenViking-1.0.47-linux-amd64.deb) |
| Linux | arm64 | [下載 AppImage](https://lf3-cdn-tos.bytegoofy.com/obj/tron-demo/7717986537966672170/619557828/1.0.47/linux-arm64/OpenViking-1.0.47-linux-arm64.AppImage) |

</DesktopDownloads>

## 開始使用

1. 下載並啟動與你平臺和架構匹配的安裝包。
2. 首次啟動向導中選擇介面語言與外觀主題。
3. 連線 OpenViking 服務：支援使用 OpenViking 郵箱帳號登入託管工作臺，或填寫服務地址與 API Key 連線自託管 OpenViking 服務（也可直接匯入本機已有的 `~/.openviking/ovcli.conf`），並支援儲存多個連線隨時切換。
4. 在 **Agent** 頁面檢視自動發現的本機或遠端 SSH 機器上的 AI 工具，一鍵安裝或更新對應整合，然後按提示重啟 Agent。
5. 使用左側導航在 **工作臺**、**動態** 和 **Agent** 之間切換，瀏覽上下文、核對召回與提交記錄並同步本地資產。

## 上下文工作臺與本地目錄同步

**工作臺** 提供與 OpenViking 一致的虛擬檔案系統檢視，你可以直接瀏覽 `user`、`agent`、`resources`、`system` 目錄，線上預覽和編輯文件內容，並在頂欄隨時切換服務連線、帳號與使用者作用域。

- 支援匯入本地檔案與目錄到知識庫，並可繫結本地目錄監聽變化自動同步；
- 右側面板整合 **VikingBot** 與內建 **OpenViking CLI 終端**，可圍繞當前目錄直接問答或執行 `add-resource`、`add-memory`、`find` 等常用命令。

![OpenViking Desktop 工作臺介面](../../images/openviking-desktop/workspace-zh.webp)

## 統一 Agent 接入與資產同步

**Agent** 頁面自動檢測本機（及已配置的遠端 SSH 開發機）上安裝的程式設計工具與智慧體，涵蓋 Claude Code、Codex、Cursor、TRAE / TRAE CN、Antigravity、OpenCode、GitHub Copilot、pi Coding Agent、DeepSeek Harness、OpenViking CLI 等。

- 一鍵完成外掛、Hook 或 MCP 接入與配置同步，檢查當前安裝狀態和版本更新；
- 按 Agent 分頁管理本地 **會話**、**記憶**、**技能（`SKILL.md`）** 以及各工具專屬的工程指令與規則檔案（如 Codex 的 `AGENTS.md`、Claude Code 的 `.claude/rules` 與自定義命令、Antigravity 工作流等）；
- 按當前連線與作用域隔離同步狀態，支援單條同步、勾選近 7 天批次同步或一鍵全量同步。

![OpenViking Desktop 的 Agent 接入與資產管理頁面](../../images/openviking-desktop/agent-hub-zh.webp)

各 Agent 的具體生命週期 Hook、MCP 工具與自動召回行為，仍以對應的整合文件為準。

## 即時動態與記憶影響追蹤

**動態** 頁面採用雙欄鏈路檢視：左側展示 Agent 的對話輪次，中間展示 Hook 與 OpenViking API 的呼叫軌跡，右側呈現 OpenViking 記憶引擎的實際命中與提煉結果。

- 檢視每次提問前 `UserPromptSubmit` 召回了哪些記憶與知識資源、注入了多少上下文；
- 檢視會話結束或壓縮前是否觸發 `commit`，以及歸檔提煉涉及的記憶型別（使用者畫像 Profile、實體、事件、偏好、案例、軌跡經驗）；
- 適合用來確認外掛接入是否真實生效，並快速定位配置、Hook 或連線問題。

![OpenViking Desktop 的動態與記憶召回追蹤頁面](../../images/openviking-desktop/activity-zh.webp)

## 本地資料與隱私

為展示接入狀態、會話軌跡與本地資產，OpenViking Desktop 會讀取本機（或你顯式新增的遠端 SSH 機器上）對應 Agent 的配置、日誌與記憶檔案。OpenViking Desktop 會對其自身連線儲存中儲存的 API Key 副本進行本地加密；但當你將 API Key 連線同步到 Agent 或 CLI 時，同時會在本機或所選 SSH 機器的 `~/.openviking/ovcli.conf` 中以明文 JSON 欄位寫入該 Key，供 CLI 與 Agent 外掛讀取。請妥善保護 `~/.openviking/ovcli.conf` 的檔案許可權，在共享檔案或備份目錄時注意排除該配置檔案。只有當你主動執行同步或使用服務端能力時，選中內容才會傳送到當前啟用的 OpenViking 服務。同步前請確認目標服務地址，並檢查待同步內容是否包含敏感資訊。

## 相關文件

- [整合能力參考](./plugin-development.md)
- [選擇 Agent 接入方式](./overview.md)
- [Claude Code 外掛](./claude-code.md)
- [Codex 外掛](./codex.md)
- [Cursor 整合](./cursor.md)
- [TRAE 整合](./trae.md)
- [Antigravity 整合](./antigravity.md)
- [OpenCode 外掛](./opencode.md)
