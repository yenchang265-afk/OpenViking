---
description: "介紹 OpenViking SuperAgent 的日常運維：常用管理命令、基於軟鏈的無痛升級與自動回滾、開機自啟、多例項隔離、本地控制台、備用 Runtime 故障切換及排障清單。"
---

# 運維

SuperAgent 在本機以常駐守護程序執行，所有版本檔案、配置與內建 PM2 狀態集中在 `~/.ov-superagent/` 下，與你本機已有的 Node、PM2 和專案倉庫互相隔離。

## 常用命令 {#commands}

```bash
ovsa status                         # 檢視所有例項的線上狀態與渠道健康
ovsa logs [例項]                    # 跟蹤指定例項即時日誌
ovsa start|stop|restart [例項|console]
ovsa upgrade <例項>|all             # 升級例項或全部例項，加 --wait 跟蹤到完成
ovsa job <job-id>                   # 檢視交給控制台執行的重啟 / 升級任務進度
ovsa setup                          # 新建、編輯或刪除例項
ovsa login <渠道> [例項]            # 憑證過期或改密碼後重新授權
ovsa autostart enable|disable       # 開啟或關閉開機自啟
ovsa --lang zh|en                   # 切換命令列介面語言
```

`ovsa restart` 與 `ovsa upgrade` 會交由後臺的控制台程序非同步執行，終端命令本身很快返回；需要同步觀察結果時加上 `--wait`。重啟或升級完成後，主人會在主渠道私聊裡收到通知及當前版本號；如執行失敗，也會收到具體原因與重試指令（即便由例項自己在 Shell 裡觸發重啟，同樣會發出通知）。

全域配置檔案預設為 `~/.ov-superagent/config.json`。直接改動原始碼倉庫不會影響已安裝執行的服務，需要釋出新版本後通過 `ovsa upgrade` 更新。

## 升級和回滾 {#upgrade-and-rollback}

```bash
ovsa upgrade primary
ovsa upgrade all --wait
```

![版本目錄結構、無痛升級與啟動失敗自動回滾：左側展示 ~/.ov-superagent 下的 releases、current 軟鏈、rollback 指標、config.json 與隔離 pm2 目錄；右側展示下載校驗、元件自檢、切換軟鏈、逐例項重啟以及啟動失敗自動回滾到上一版本的流程](/superagent/21-upgrade-rollback-topology.zh.svg)

在 macOS / Linux 上，升級由控制台程序自動完成：拉取最新發布的版本包、校驗 SHA-256 與檔案大小、驗證隨包附帶的 Node、Pi 和 `ovsa` 可執行無誤後，將 `~/.ov-superagent/current` 切到新版本，同時把上一個版本保留在 `~/.ov-superagent/rollback`。隨後按例項逐個重啟；如果某個例項啟動失敗，自動回滾到 `rollback` 指向的舊版本。整套過程在使用者機器上不執行 `npm ci`，也不依賴 git。

Windows 走預覽版通道，由隨版本附帶的 PowerShell 安裝指令碼完成同樣的校驗與切換，例項啟動失敗時整體退回上一版本。

如需手動回滾到上一版本：

```bash
# macOS / Linux
ln -sfn "$(readlink ~/.ov-superagent/rollback)" ~/.ov-superagent/current && ovsa restart
```

Windows 上按 `~\.ov-superagent\rollback` 裡記錄的版本號重新執行安裝指令碼：

```powershell
& ([scriptblock]::Create((irm https://ovrelease.tos-cn-beijing.volces.com/superagent/install.ps1))) -Version <version> -NoSetup
ovsa restart
```

## 開機自啟 {#autostart}

```bash
ovsa autostart enable
```

不同平臺均以普通使用者許可權配置自啟，不需要 root 或管理員許可權：Linux 使用使用者級 systemd 單元，macOS 使用 LaunchAgent，Windows 在當前使用者的啟動資料夾寫入啟動指令碼。在 Linux 伺服器上若希望退出 SSH 登入會話後例項繼續常駐，額外執行一次 `loginctl enable-linger`。執行 `ovsa setup` 時若檢測到尚未開啟自啟，嚮導也會主動提示開啟。

## 多個例項 {#multiple-instances}

一臺機器可以同時執行多個角色不同的例項，例如用 `primary` 在內部研發群當協作同事，再起一個 `qa` 例項專門負責外部產品答疑。最省事的做法是再次執行 `ovsa setup` 並選擇“新建”。

每個例項各自獨立維護 ID、監聽埠、資料目錄、工作區、OpenViking 配置與使用者身份，以及（使用飛書時）各自的飛書應用，彼此互不干擾；它們只共享同一份安裝版本、控制台程序與內建 PM2。如果手動編輯了 `config.json` 裡的 `agents` 列表，儲存後執行 `ovsa start <新例項>` 和 `ovsa restart web` 讓新例項和控制台同時生效。

要停用並移除某個例項，在 `ovsa setup` 中選擇“刪除”（預設選項為取消，防止誤操作）。刪除只會移除配置項和執行程序，工作區程式碼、聊天記錄、憑證、OpenViking 記憶和各平臺上的機器人本身都會完整保留。

![多例項隔離、本地控制台與備用 Runtime 故障切換：左上對比 primary 與 qa 雙例項的隔離邊界；右上展示本地控制台 :3737 的各功能檢視與遠端安全訪問方式；底部展示主 Runtime 故障時自動切換 fallbackRuntime 重試及 3+1 後臺併發槽配置](/superagent/22-multi-instance-and-failover.zh.svg)

## 本地控制台 {#console}

在瀏覽器開啟 `http://127.0.0.1:3737`，可以在一個介面檢視本機所有例項的執行細節：

- **狀態**：展示與 `/status` 一致的核心資訊，加上健康檢查結果與各個渠道的線上狀態。
- **會話**：按渠道、群聊和話題回放收發記錄；點開任意一條訊息可檢視 Router 的判斷依據、採取的動作、分派給了哪個 Worker 以及最終如何送出。
- **任務**：檢視每個後臺 Worker 任務的時間線、交付結果與執行會話。
- **活動軌跡**：逐輪檢查輸入內容、模型思考過程、工具呼叫明細與實際回覆。
- **記憶**：檢視對話同步到 OpenViking 的進度、收錄的郵件和會議紀要、`SOUL.md` 讀取來源，以及每條訊息附帶的偏好和檢索結果。
- **定時器**與**設定**：直接在網頁管理定時器，執行與 `ovsa setup` 相同的配置嚮導，或啟停、重啟、升級例項。

控制台預設僅監聽本機 `127.0.0.1`。部署在遠端雲主機上時，推薦通過 SSH 埠轉發訪問：

```bash
ssh -L 3737:127.0.0.1:3737 <伺服器>
```

在無法使用 SSH 的環境裡，可執行 `ovsa console auth` 為控制台配置 API Key，配置後控制台會監聽所有網絡卡並在訪問時校驗 Key。該 Key 通過明文 HTTP 傳輸，跨不可信網路訪問時務必放在 TLS 反向代理之後。

## Runtime、模型和後臺任務 {#runtime-and-workers}

在主人的私聊中可以隨時調整執行引擎和模型：

- **`/runtime`**：檢視本機可啟動的 Runtime 並切換；切換後新會話自動從 OpenViking 讀取近期對話，被打斷的未完成訊息會轉交新引擎繼續處理，無需重發。在飛書 `/runtime` 卡片上可以把前臺回訊息和後臺幹活分別指定為不同的 Runtime 與模型。
- **`/model`、`/effort`**：調整當前 Runtime 的模型和推理強度，從下一輪生效，不重建當前會話。

後臺 Worker 預設提供 **3 個常規併發槽**和 **1 個專供已有任務追問的預留槽**，可通過 `config.json` 裡 `env` 下的 `OV_SUPERAGENT_WORKER_SLOTS` 與 `OV_SUPERAGENT_WORKER_RESERVED_SLOTS` 調整（對所有例項生效）。每個 Worker 是獨立的 CLI 程序，併發數應結合模型介面限流、機器記憶體和 CPU 餘量設定。排程、目錄回收與限流切換機制見 [Router 與 Worker 排程架構](./router-and-workers.md)。

當主模型服務發生網路錯誤、超時、限流或上游故障時，可配置自動切到備用 Runtime 重試一次，並在預設 10 分鐘後切回主 Runtime：

```json
{
  "primaryRuntime": "claude",
  "fallbackRuntime": "codex",
  "fallbackReturnAfterMs": 600000
}
```

## 排障 {#troubleshooting}

| 現象 | 排查步驟 |
| --- | --- |
| 發訊息完全沒反應 | 先跑 `ovsa status` 看例項是否線上；再請求 `curl http://127.0.0.1:3737/ready`（返回 200 表示至少一個渠道正常執行，`degraded` 會列出出錯渠道）；最後看 `ovsa logs <例項>` |
| 群訊息沒有叫醒它 | 在私聊傳送 `/status`，核對該群當前的叫醒檔位，以及過去 24 小時僅記作上下文的訊息數 |
| 應該回復卻沒有回覆 | 開啟本地控制台的“會話”頁點開那條訊息，直接檢視 Router 的決策結果和理由 |
| 渠道憑證過期 | 執行 `ovsa login <渠道>` 重新授權 |
| Runtime 無法啟動 | 檢查對應 CLI 是否已登入且版本滿足要求，見 [安裝與配置](./install.md#prerequisites) |
| 模型呼叫報錯 | SuperAgent 會在原對話引用該訊息並回復包含真實錯誤的提示，不會靜默吞掉訊息 |

SuperAgent 使用隨包附帶的 PM2，狀態目錄位於 `~/.ov-superagent/pm2`，與你本機自行安裝的 PM2 互不干擾。
