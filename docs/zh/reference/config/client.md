---
description: 客戶端配置檔案（ovcli.conf）、Agent 記憶外掛配置、工作區配置層與工作區 Peer 規則的完整欄位參考。
---

# 客戶端配置（`ovcli.conf`）

`ovcli.conf` 是 `ov` CLI 與 Python HTTP SDK 共用的客戶端配置檔案，用於儲存服務端連線、鑑權身份、命令預設行為和上傳過濾規則。

> **完整 JSON Schema**：[`ovcli.conf.schema.json`](/schemas/ovcli.conf.schema.json)（由 `OVCLIConfig` 自動匯出並受 CI 校驗）。請通過編輯器的 `json.schemas` 關聯，不要在 `ovcli.conf` 內聯寫入 `"$schema"`（嚴格校驗器會拒絕未知頂層欄位）。

採用共享配置載入器的 Agent 記憶外掛也會讀取 `ovcli.conf` 中的 `plugin` 段、倉庫級工作區配置檔案以及 `OPENVIKING_*` 環境變數，以控制召回、會話捕獲和診斷。各宿主支援範圍見[Agent 整合](../../agents/overview.md)。

可使用 `ov config` 管理 CLI 連線配置，使用 `ov config show` 檢視脫敏後的當前配置。編輯或重新命名配置時會保留 `plugin` 等額外頂層欄位；切換配置時，若目標配置未定義 `plugin`，則保留當前生效檔案中已有的外掛配置。多環境管理與環境變數優先順序詳見[CLI 配置與多環境管理](../cli/cli-config.md)。

預設路徑：

```text
~/.openviking/ovcli.conf
```

通過環境變數指定其他檔案：

```bash
export OPENVIKING_CLI_CONFIG_FILE=/path/to/ovcli.conf
```

## 完整示例

```json
{
  "url": "https://openviking.example.com",
  "api_key": "<user-or-admin-key>",
  "root_api_key": "<root-key>",
  "actor_peer_id": "agent:research-assistant",
  "timeout": 60,
  "output": "table",
  "echo_command": true,
  "show_progress": false,
  "verbose": false,
  "profile": false,
  "upload": {
    "ignore_dirs": "node_modules,.cache,dist",
    "include": "*.md,*.pdf",
    "exclude": "*.tmp,*.log"
  },
  "extra_headers": {
    "X-Tenant": "acme"
  },
  "gateway_token": "<gateway-token>",
  "plugin": {
    "recallCompress": "off"
  }
}
```

按需填寫即可；本地 `dev` 模式通常只需要 `url`。trusted 部署另按[身份認證](../../operate/security/authentication.md)配置 `account`、`user` 及對應憑據；在 `api_key` 模式下，服務端按金鑰推斷身份並忽略 `account` 和 `user`。

## 連線與鑑權

<table class="ov-grouped-table">
  <thead>
    <tr><th>分組</th><th>欄位</th><th>預設值</th><th>作用</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-group" rowspan="3">連線與路由</td>
      <td class="ov-key"><code>url</code></td>
      <td class="ov-def"><code>127.0.0.1:1933</code></td>
      <td>OpenViking 服務端 HTTP(S) 地址</td>
    </tr>
    <tr>
      <td class="ov-key"><code>extra_headers</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>每個請求附加的自定義 HTTP 請求頭（相容舊別名 <code>extra_header</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>gateway_token</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>閘道器鑑權挑戰重試時傳送的 <code>X-Gateway-Token</code></td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="6">金鑰與身份</td>
      <td class="ov-key"><code>api_key</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>普通資料操作使用的 user/admin key</td>
    </tr>
    <tr>
      <td class="ov-key"><code>root_api_key</code></td>
      <td class="ov-def"><code>null</code></td>
      <td><code>ov --sudo</code> 管理操作使用的 root key（須與 <code>ov.conf</code> 中 <code>server.root_api_key</code> 一致）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>account</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>trusted 部署使用的帳號身份頭（<code>X-OpenViking-Account</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>user</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>trusted 部署使用的使用者身份頭（<code>X-OpenViking-User</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>actor_peer_id</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>預設 Actor Peer 標識頭（<code>X-OpenViking-Actor-Peer</code>）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>agent_id</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>舊版相容別名；新配置請用 <code>actor_peer_id</code>，不可同時設定</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="4">LDAP / OIDC</td>
      <td class="ov-key"><code>auth_mode</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>可選客戶端認證模式：<code>"api_key"</code>、<code>"ldap"</code>、<code>"oidc"</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>ldap_username</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>LDAP 認證使用者名稱</td>
    </tr>
    <tr>
      <td class="ov-key"><code>ldap_password</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>LDAP 認證密碼</td>
    </tr>
    <tr>
      <td class="ov-key"><code>oidc_token</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>OIDC Bearer 令牌</td>
    </tr>
  </tbody>
</table>

### API Key 選擇

| 配置方式 | 普通命令 | `ov --sudo` |
|---|---|---|
| 僅配置 `api_key` | 使用 user/admin key | 不可用 |
| 僅配置 `root_api_key` 並配 `account`、`user` | trusted 模式使用 root key 與顯式身份；`api_key` 模式拒絕訪問租戶資料 | 使用 root key |
| 同時配置 `api_key` 和 `root_api_key` | 使用 `api_key` | 使用 `root_api_key` |
| 均未配置 | 僅適用於未鑑權的本地 `dev` 服務 | 不可用 |

[服務端配置](./server.md) 中的 `server.root_api_key` 是服務端校驗的根憑據；CLI 管理該服務時，`ovcli.conf` 中的 `root_api_key` 須與之保持一致。

## 命令列為

<table class="ov-grouped-table">
  <thead>
    <tr><th>欄位</th><th>預設值</th><th>作用</th></tr>
  </thead>
  <tbody>
    <tr><td class="ov-key"><code>timeout</code></td><td class="ov-def"><code>60</code>（秒）</td><td>HTTP 請求超時（<code>&gt; 0</code>）</td></tr>
    <tr><td class="ov-key"><code>output</code></td><td class="ov-def"><code>"table"</code></td><td>預設 CLI 輸出格式（<code>"table"</code> / <code>"json"</code>），<code>-o</code> 可單次覆蓋</td></tr>
    <tr><td class="ov-key"><code>echo_command</code></td><td class="ov-def"><code>true</code></td><td>是否回顯 <code>find</code>、<code>search</code>、<code>ls</code> 等命令的實際請求引數</td></tr>
    <tr><td class="ov-key"><code>show_progress</code></td><td class="ov-def"><code>false</code></td><td>上傳時是否預設顯示進度條</td></tr>
    <tr><td class="ov-key"><code>verbose</code></td><td class="ov-def"><code>false</code></td><td>上傳時是否預設列印診斷資訊</td></tr>
    <tr><td class="ov-key"><code>profile</code></td><td class="ov-def"><code>false</code></td><td>是否預設附帶 <code>profile=1</code> 引數（需服務端啟用 <code>server.profile_enabled</code>）</td></tr>
  </tbody>
</table>

命令列選項（`-o/--output`、`--profile`、`--progress`、`--no-progress`、`-v/--verbose`）在本次執行時優先於配置檔案。

## 上傳過濾

```json
{
  "upload": {
    "ignore_dirs": "node_modules,.cache,dist",
    "include": "*.md,*.pdf",
    "exclude": "*.tmp,*.log"
  }
}
```

<table class="ov-grouped-table">
  <thead>
    <tr><th>模組</th><th>欄位</th><th>預設值</th><th>作用</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-group" rowspan="4"><code>upload</code></td>
      <td class="ov-key"><code>ignore_dirs</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>逗號分隔目錄名，本地目錄上傳時忽略</td>
    </tr>
    <tr>
      <td class="ov-key"><code>include</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>逗號分隔 glob，僅上傳匹配的檔案</td>
    </tr>
    <tr>
      <td class="ov-key"><code>exclude</code></td>
      <td class="ov-def"><code>null</code></td>
      <td>逗號分隔 glob，排除匹配的檔案</td>
    </tr>
    <tr>
      <td class="ov-key"><code>mode</code></td>
      <td class="ov-def"><code>null</code></td>
      <td><code>"local"</code> / <code>"shared"</code>（僅 Python HTTP SDK；Rust <code>ov</code> CLI 需設 <code>OPENVIKING_UPLOAD_MODE=shared</code>）</td>
    </tr>
  </tbody>
</table>

本地目錄上傳同樣遵循 `.gitignore`。命令列 `--ignore-dirs`、`--include`、`--exclude` 會與配置檔案中的規則累加合併。

## 外掛配置

記憶外掛的預設項寫在 `plugin` 段下。直接掛在 `plugin` 下的鍵對所有采用共享載入器的外掛生效；以宿主名命名的巢狀物件（如 `claude_code`、`codex`、`opencode`）只覆蓋對應宿主。

```json
{
  "url": "https://openviking.example.com",
  "api_key": "<user-or-admin-key>",
  "plugin": {
    "recallCompress": "off",
    "bypassSessionPatterns": ["/tmp/**", "**/scratch/**"],
    "claude_code": {
      "captureAssistantTurns": false
    }
  }
}
```

許多外掛項都有對應的 `OPENVIKING_*` 環境變數（例如 `OPENVIKING_RECALL_LIMIT` 對應 `recallLimit`、`OPENVIKING_CAPTURE_ASSISTANT_TURNS` 對應 `captureAssistantTurns`、`OPENVIKING_BYPASS_SESSION` 對應 `plugin.bypassSession`）。請勿將環境變數名直接寫成 JSON 鍵。列表類選項（`bypassSessionPatterns`、`recallQueryFilters`、`captureFilters`）在 JSON 中為陣列、在環境變數中為逗號分隔字串，含字面逗號的值必須寫在 JSON 陣列中。

優先順序從高到低：環境變數 → [工作區各層](#工作區配置) → `plugin.<harness>` → `plugin` → `ov.conf` 舊版按宿主分塊 → 內建預設值。獨立啟動的 hook 每次觸發都會重新讀盤；常駐外掛和環境變數改動需重啟宿主 Agent。執行 `ov-memory-doctor` 可檢視最終解析值並提示拼寫錯誤的鍵名。各宿主支援項見[外掛開發與能力參考](../../agents/plugin-development.md)。

### 提交配置

基於共享載入器的記憶外掛在宿主壓縮上下文前和會話結束時提交會話；中間過程由服務端按自動提交策略觸發，策略在會話首次寫入前設定：

| 配置項 | 環境變數 | 預設值 | 作用 |
|---|---|---|---|
| `commitTokenThreshold` | `OPENVIKING_COMMIT_TOKEN_THRESHOLD` | `100000` | 待提交 token 達到該閾值時由服務端提交 |
| `commitIdleSeconds` | `OPENVIKING_COMMIT_IDLE_SECONDS` | `1800` | 會話空閒達到該秒數後由服務端提交（`0` 關閉；小於 `300` 按 `300` 計；需服務端開啟 `memory.session_auto_commit.enabled`） |
| `autoCommitOnCompact` | `OPENVIKING_AUTO_COMMIT_ON_COMPACT` | `true` | 宿主壓縮上下文前提交 |

閾值與空閒自動提交需要 OpenViking 服務端 `0.4.14+`（更低版本僅在壓縮前與會話結束時提交）。共享載入器外掛不再讀取 `commitTurnThreshold` 和 `commitKeepRecentCount`（OpenClaw 保留各自的 `commitKeepRecentCount`）。所有外掛的 `recallCompress` 預設均為 `"off"`，需啟用召回摘要時設為 `"auto"`。

## 工作區配置

倉庫可自帶外掛配置，使專案的記憶行為隨程式碼簽出流轉。工作區根目錄下可放兩個檔案，另有一層本機登錄檔：

```text
<repo-root>/.openviking/config.json         # 提交到倉庫，團隊共享
<repo-root>/.openviking/config.local.json   # 本地私有，不提交
~/.openviking/workspaces/<slot>.json        # 本機登錄檔，每個工作區一個檔案
```

工作區根目錄為向上查詢最先命中的含 `.git`、`.openviking/config.json` 或 `.openviking/config.local.json` 的目錄；`$HOME` 與檔案系統根目錄永不被視作工作區根。三者皆無的目錄不是工作區，沒有配置層、沒有登錄檔條目，也不派生專屬 peer。登錄檔 `<slot>` 名由根目錄名與完整路徑雜湊拼接而成，同一機器上的多份 clone 互不衝突。僅採用共享載入器的記憶外掛讀取這些層，`ov` 命令不讀取。

### 優先順序

從高到低：

| 層 | 生效範圍 |
|---|---|
| `OPENVIKING_*` 環境變數 | 當前程序 |
| `~/.openviking/workspaces/<slot>.json` | 本機上的該工作區 |
| `<repo-root>/.openviking/config.local.json` | 本地這份簽出，私有 |
| `<repo-root>/.openviking/config.json` | 整個倉庫，隨程式碼提交 |
| `ovcli.conf` [`plugin.<harness>`](#外掛配置) | 本機的單個宿主 |
| `ovcli.conf` `plugin` | 本機的全部宿主 |
| `ov.conf` 宿主段 | 舊部署相容層 |
| 內建預設值 | 兜底預設 |

高層標量覆蓋低層；列表跨層取並集，若首元素為 `"!reset"` 則清空低層配置項（例如 `["!reset", "*/scratch/*"]`）。登錄檔檔案不通過命令寫入，可按 `ov-memory-doctor` 列印的路徑手工建立，使用相同 schema（`version: 1`）。

### Schema

必須宣告 `version: 1`，其他版本號的檔案會被跳過並告警。

```json
{
  "version": 1,
  "peer": { "source": "git" },
  "recall": { "peer_scope": "actor", "max_items": 20 },
  "capture": { "commit_token_threshold": 100000 },
  "labels": { "team": "search" }
}
```

<table class="ov-grouped-table">
  <thead>
    <tr><th>模組</th><th>配置項</th><th>取值與說明</th></tr>
  </thead>
  <tbody>
    <tr>
      <td class="ov-group" rowspan="2"><code>peer</code></td>
      <td class="ov-key"><code>source</code></td>
      <td><code>"git"</code> / <code>"cwd"</code> / <code>"none"</code> / 模板或模板列表：工作區 peer 推導規則（預設僅 Git 倉庫生成）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>id</code></td>
      <td>字串：顯式固定 peer，優先於 <code>peer.source</code></td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="5"><code>recall</code></td>
      <td class="ov-key"><code>enabled</code></td>
      <td>boolean：是否啟用召回</td>
    </tr>
    <tr>
      <td class="ov-key"><code>peer_scope</code></td>
      <td><code>"all"</code>（掃描其他 peer 並按類降分）或 <code>"actor"</code>（僅使用者級與當前工作區 peer）</td>
    </tr>
    <tr>
      <td class="ov-key"><code>dedup_turns</code></td>
      <td>integer（<code>0</code>–<code>20</code>）：召回結果與最近多少輪對話去重</td>
    </tr>
    <tr>
      <td class="ov-key"><code>max_items</code></td>
      <td>integer（<code>1</code>–<code>50</code>）：召回最大條數</td>
    </tr>
    <tr>
      <td class="ov-key"><code>score_threshold</code></td>
      <td>number（<code>0</code>–<code>1</code>）：召回最低相關度分數</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="2"><code>capture</code></td>
      <td class="ov-key"><code>enabled</code></td>
      <td>boolean：是否啟用會話捕獲</td>
    </tr>
    <tr>
      <td class="ov-key"><code>commit_token_threshold</code></td>
      <td>integer（<code>1000</code>–<code>1000000</code>）：服務端提交會話的待提交 token 閾值</td>
    </tr>
    <tr>
      <td class="ov-group" rowspan="3">其他</td>
      <td class="ov-key"><code>bypass.session_patterns</code></td>
      <td>glob 陣列：命中會話 ID 或工作目錄時跳過召回與捕獲</td>
    </tr>
    <tr>
      <td class="ov-key"><code>usage.view</code> / <code>output</code></td>
      <td>Codex OV-Usage 摘要欄：<code>summary</code>/<code>expanded</code>/<code>off</code> 及 <code>auto</code>/<code>terminal</code>/<code>desktop</code></td>
    </tr>
    <tr>
      <td class="ov-key"><code>labels</code></td>
      <td>object：供人閱讀的後設資料，外掛不讀取</td>
    </tr>
  </tbody>
</table>

越界數值會被限制到最近邊界並告警，無法識別的列舉值與未知鍵會被忽略。

### 工作區 Peer

peer 是使用者空間下的路徑字首——`viking://user/<you>/peers/<peer>/memories`——用於聚合單個專案的記憶。預設僅 Git 倉庫生成 peer：優先使用歸一化後的 `origin` URL，其次為倉庫根路徑。非 Git 目錄不傳送 peer，記憶直接落入使用者級空間 `viking://user/<you>/memories`，避免一次性任務目錄產生大量空 peer。

規則由 `peer.source` 控制（環境變數寫作 `OPENVIKING_PEER_SOURCE`，`ovcli.conf` 中寫作 `plugin.peerSource` 或 `plugin.<harness>.peerSource`）。

遠端身份僅取 `origin`（不回退到 `upstream`，也不使用 root-commit SHA，以免 fork 衝突或淺克隆漂移）。無 `origin` 的本地 Git 倉庫使用倉庫根路徑；若需跨倉庫共享記憶或在移動目錄後保持身份不變，請顯式設定 `peer.id`。

#### 讓一個目錄擁有獨立記憶

在該目錄下建立 `.openviking/config.json`：

```json
{"version": 1, "peer": {"id": "my-project"}}
```

若無更高優先順序的 peer 設定或巢狀工作區覆蓋，無論該目錄是否為 Git 倉庫，其下及子目錄捕獲的記憶均寫入 peer `my-project`。該 ID 與路徑無關，移動目錄、改名或換機後仍保持一致；連線同一服務端、同一帳號和使用者的多個目錄填寫相同 `peer.id` 即可有意共享記憶。

其他設定方式（優先順序從高到低）：

| 位置 | 效果 |
|---|---|
| `OPENVIKING_PEER_ID=my-project` | 單程序指定 peer；憑據固定讀取 `ovcli.conf` 時忽略，宿主顯式傳入的 peer 優先 |
| `.openviking/config.json` 的 `peer.id` | 指定當前工作區 peer（推薦；私有設定寫進 `config.local.json`） |
| 同文件的 `peer.source` | 按規則推導（`"cwd"` 用路徑，`"team-{dir}"` 用模板） |
| `ovcli.conf` 的 `plugin.peerSource` 或 `OPENVIKING_PEER_SOURCE` | 本機全域預設；設為 `"cwd"` 可全域恢復舊版路徑行為 |

| `peer.source` | 含義 |
|---|---|
| `"git"` | 預設值。歸一化後的 `origin` URL，否則取倉庫根路徑，等價於 `["{git_remote}", "{git_root}"]`。倉庫外不傳送任何 peer，也不加字首。 |
| `"cwd"` | 工作目錄中所有非字母數字字元替換為 `-`，與早期版本逐位元組一致 |
| `"none"` | 不傳送任何 peer（等同於 `OPENVIKING_WORKSPACE_PEER=0`） |
| 模板 / 模板列表 | 如 `"git-{git_remote}"` 或 `["{git_remote}", "team-{dir}"]`，按順序嘗試，變數為空時順延至下一項 |

| 變數 | 取值 | 何時為空 |
|---|---|---|
| `{git_remote}` | 歸一化後的 `origin`，形如 `github.com-org-repo` | 不在 Git 倉庫中，或倉庫沒有 `origin` |
| `{git_root}` | 倉庫根路徑，所有非字母數字字元替換為 `-` | 不在 Git 倉庫中（子目錄放 `.openviking/config.json` 仍保持倉庫根路徑） |
| `{cwd}` | 工作目錄路徑，所有非字母數字字元替換為 `-` | 不會為空，但不在任何預設推導鏈中，僅顯式指定時使用 |
| `{dir}` | 工作區根目錄名（倉庫根或包含 `.openviking/config.json` 的目錄） | 目錄不是工作區 |
| `{harness}` | 當前 Agent 名稱（`claude-code`、`codebuddy`、`codex`、`dsh`、`opencode`、`pi`、`cursor`、`trae`、`trae-cn`、`zcode`、`qoder`、`copilot`、`mcode`、`antigravity`） | 不會為空，但 MCP 代理不參與推導，純代理讀路徑無法解析該變數 |

推導過程直接讀取 Git 後設資料檔案（不依賴 `PATH` 中的 `git` 命令），將同一倉庫的 SSH 與 HTTPS 地址歸一化為同一標識，且不會把 URL 中的內嵌 token 帶入 peer ID。

#### 按場景選擇

| 場景 | 做法 |
|---|---|
| 帶 `origin` 的倉庫 | 無需配置；所有 clone、worktree 與子目錄自動共享一個 peer |
| Fork 倉庫 | 因 `origin` 不同預設與上游隔離；如需合併，在兩邊寫相同 `peer.id` |
| 無 remote 的本地倉庫 | 預設用倉庫根路徑（換機即變）；長期專案建議顯式設定 `peer.id` |
| 長期使用的非 Git 目錄 | 建立 `.openviking/config.json` 並寫入 `peer.id` |
| Monorepo 中子專案獨立記憶 | 在子專案放 `.openviking/config.json` 並設 `peer.source: "{git_remote}-{dir}"` |
| 一次性任務目錄 | 無需配置，記憶寫入使用者級空間 |
| 同一倉庫下按 Agent 隔離記憶 | 顯式設定 `peer.source: "{git_remote}-{harness}"` |
| 多個目錄共享一份記憶 | 各目錄寫入相同 `peer.id` |
| 不做專案隔離 | 設定 `peer.source: "none"`（或 `OPENVIKING_WORKSPACE_PEER=0`） |

### 召回隔離

`peer.source` 決定寫入位置，`recall.peer_scope` 決定召回範圍（`ovcli.conf` 中寫作 `plugin.recallPeerScope`，環境變數為 `OPENVIKING_RECALL_PEER_SCOPE`）。peer 僅是路徑字首，並非租戶邊界。

| `recall.peer_scope` | 召回行為 |
|---|---|
| `"all"`（預設） | 使用者級記憶與本工作區 peer 全權重參與，同時掃描同用戶的其他 peer 並按服務端 `other_peer_penalty` 降分（預設 events/entities 扣 `0.1`，preferences/experiences/resources/skills 扣 `0.02`） |
| `"actor"` | 僅讀使用者級記憶和本工作區 peer，並額外查一次按舊版 cwd 規則推導的 peer，確保升級前記憶不丟失 |

切換至 `"git"` 預設規則無需遷移資料。若服務端版本過舊不識別 `peer_scope`，外掛會記錄一次降級併發出告警，而非靜默放寬範圍。

### 工作區檔案不能設定的內容

由於 hook 非互動執行，工作區檔案在結構上限制以下內容：

- 無論出現在哪一層，連線與憑據類鍵（`url`、`api_key`、`root_api_key`、`account`、`user`、`extra_headers` 等）都會被剝離並告警；資料發往哪個服務端始終僅由 `ovcli.conf` 與環境變數決定。
- 工作區檔案不會展開 `${VAR}`。

請收窄 `.gitignore`，確保 `.openviking/config.json` 可以提交而臨時目錄和私有檔案被忽略：

```text
.openviking/media/
.openviking/downloads/
.openviking/config.local.json
```

`ov-memory-doctor` 會列出所有工作區級覆蓋項，並在檢測到整目錄 `.openviking/` 忽略規則時發出警告。

## 環境變數與多環境配置

在容器或雲環境中，`ovcli.conf` 支援在 `url`、`api_key` 與 `root_api_key` 中使用整欄位環境變數引用：

```json
{
  "url": "${OPENVIKING_URL}",
  "api_key": "${OPENVIKING_API_KEY}"
}
```

引用必須佔據整個欄位值（`url` 須解析為不含憑據、查詢引數和 fragment 的 HTTP(S) 基礎地址；金鑰不能含首尾空白）。CLI 僅按當前命令所需欄位惰性解析，缺失或為空時按變數名報錯並保留檔案中的引用（可用 `ov config validate` 校驗；若其他客戶端共用預設 `~/.openviking/ovcli.conf`，建議放入獨立檔案並通過 `OPENVIKING_CLI_CONFIG_FILE` 指定）。

常用 Agent 外掛環境變數覆蓋項（優先順序最高，修改後須重啟宿主）：`OPENVIKING_AUTO_RECALL`（`1`/`0`，預設 `1`，開關每輪自動召回）、`OPENVIKING_AUTO_CAPTURE`（`1`/`0`，預設 `1`，開關自動捕獲）與 `OPENVIKING_DEBUG_LOG`（除錯日誌檔案路徑，排查外掛不生效時配合 `ov-memory-doctor` 使用）。

CLI 環境變數全表、命名配置檔案（`~/.openviking/ovcli.conf.<name>`）以及指令碼化 `ov config` 命令見[CLI 配置與多環境管理](../cli/cli-config.md)。互動式入門流程見[CLI 入門](../../getting-started/cli.md)。
