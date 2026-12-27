---
description: 新增、列出、讀取、審計、檢索、校驗、更新和刪除 Agent 技能（Skills）的 HTTP API 與 SDK 參考。
---

# 技能 API

OpenViking 負責儲存、索引、檢索和管理 Skill 包（任務指令與輔助檔案）；啟用、工具許可權與執行由消費方 Agent 或 Harness 負責。通用內容/檔案系統寫入和快照恢復不能繞過本 API 修改技能包。

技能存放在當前認證使用者的私有根 `viking://user/{user_id}/skills/`（個人目錄別名 `viking://~/skills/`）或帳號共享根 `viking://agent/skills/`。新增目標優先順序：請求 `target_uri` → 使用者 `add_targets.skill_uri` → 服務端 `user_config_defaults.add_targets.skill_uri` → 使用者私有根。不支援無 uid 的 `viking://user/skills/` 及 peer-scoped skill 根。

`SKILL.md` 編寫規範與使用流程見 [技能與 Agent 進化指南](../../features/skills.md)；鑑權、SDK 初始化、標準響應格式和錯誤碼見 [HTTP API 與 SDK 約定](overview.md)。

## 端點總覽

| 方法 | 路徑 | 許可權 | 說明 |
|---|---|---|---|
| `POST` | `/api/v1/skills` | `USER / ADMIN` | 安裝技能或預覽集合（`list_only=true`） |
| `GET` | `/api/v1/skills` | `USER / ADMIN` | 列出私有與共享根下已安裝技能 |
| `GET` | `/api/v1/skills/{skill_name}` | `USER / ADMIN` | 讀取分級內容、檔案清單、來源或完整性雜湊 |
| `PUT` | `/api/v1/skills/{skill_name}` | `USER / ADMIN` | 整包替換技能或按 Git 來源重新整理 |
| `DELETE` | `/api/v1/skills/{skill_name}` | `USER / ADMIN` | 遞迴刪除技能包及關聯隱私配置 |
| `POST` | `/api/v1/skills/find` | `USER / ADMIN` | 按技能包歸併的語義檢索 |
| `POST` | `/api/v1/skills/validate` | `USER / ADMIN` | 校驗結構化資料或 `SKILL.md` 文本 |
| `GET` | `/api/v1/skills/{skill_name}/audit` | `USER / ADMIN` | 查詢歸屬人與追加式修改時間線 |

## 技能包管理

### 新增技能

`POST /api/v1/skills` · 許可權：`USER / ADMIN`

安裝一個或多個 Skill 包（`list_only=true` 時僅預覽可發現的技能），並排隊執行整包摘要與索引（主目錄 L0 來自後設資料、L1 來自 `SKILL.md`，輔助檔案與子目錄進入摘要和向量流程；巢狀 `SKILL.md` 視為附件）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `data` | Body | any | 條件必填 | `null` | 內聯 `SKILL.md` 文本、結構化物件（`name`、`description`、`content`）、MCP Tool 物件（含 `inputSchema`，自動轉換且 `_` → `-`）或 Git / GitHub tree URL；與 `temp_file_id` 二選一，裸 HTTP 拒絕宿主機本地路徑且不自動解析 `.json` 檔案 |
| `temp_file_id` | Body | string | 條件必填 | `null` | 通過 `POST /api/v1/resources/temp_upload` 上傳本地 `SKILL.md` 或目錄 ZIP 得到的 ID（與 `data` 同傳時優先消費臨時上傳） |
| `target_uri` | Body | string | 否 | 按優先順序解析 | 目標 skills 根（`viking://~/skills` 或 `viking://agent/skills`）；拒絕 `to`/`parent`/`root_uri` |
| `skills` | Body | string[] | 否 | `[]` | 從目錄或 Git 集合按子目錄名篩選技能（`[]` 或 `["*"]` 安裝全部） |
| `as_item` | Body | bool | 否 | `false` | 首次安裝時將 Skill 目錄宣告為 [Item](retrieval.md#item-search-preview) |
| `list_only` | Body | bool | 否 | `false` | 僅預覽檔案、目錄或 Git 來源中可發現的技能而不安裝（返回 `skills[]` 與 `total`） |
| `source_metadata` | Body | object | 否 | 自動生成 | 寫入 `.source.json` 的來源跟蹤資訊（區別於 frontmatter `metadata`） |
| `wait` | Body | bool | 否 | `false` | 阻塞等待後臺摘要與索引完成（返回 `queue_status`）；建議改為輪詢 `task_id` |
| `timeout` | Body | float | 否 | `null` | 已廢棄：相容保留並忽略；請在 HTTP 客戶端配置超時 |
| `telemetry` | Body | bool \| object | 否 | `false` | 是否返回操作遙測摘要 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/skills \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"data": {"name": "search-web", "description": "Search the web", "content": "# search-web\n\nSearch current web sources."}, "target_uri": "viking://~/skills"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "status": "success",
    "root_uri": "viking://user/alice/skills/search-web",
    "uri": "viking://user/alice/skills/search-web",
    "name": "search-web",
    "auxiliary_files": 2,
    "task_id": "tsk_01j9x"
  }
}
```

**返回欄位**：單個安裝返回 `status`、`root_uri`、`uri`、`name`、`auxiliary_files` 與 `task_id`，須輪詢 `GET /api/v1/tasks/{task_id}`（[後臺任務 API](system-and-ops.md)）至 `completed` 並顯式處理 `failed`/`cancelled`。多技能安裝返回非原子的 `{"installed": [...], "total": N}`；`list_only=true` 返回 `{"skills": [{"name", "description", "path"}], "total": N}`。注意：`SKILL.md` frontmatter 使用連字元 `allowed-tools`，API 摘要返回 `allowed_tools`（`[]` 無法區分未宣告與顯式空列表，執行前應讀取完整 `SKILL.md`）。Python 與 Node.js SDK 會自動通過 `temp_upload` 上傳本地路徑（僅分散式共享臨時儲存需要 `upload_mode=shared`），並將 `skills`/`list_only`/`source_metadata` 放入 `options["extra"]`（TS 為 `extra`，Go 為 `Extra`）。常見錯誤：`400 INVALID_ARGUMENT` / `INVALID_URI`（未知欄位、本地路徑、目標非法）、`500 PROCESSING_ERROR`。
**SDK**：Python `client.add_skill(data, wait=False, options=...)` · TypeScript `client.addSkill(data, options)` · Go `client.AddSkill(ctx, data, opts)`

### 列出技能

`GET /api/v1/skills` · 許可權：`USER / ADMIN`

列出指定根下的已安裝技能；省略 `target_uri` 時合併私有根與帳號共享根，不合並同名技能。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `node_limit` | Query | int | 否 | `1000` | 每個技能根最大掃描目錄條目數（`<= 0` 回退為 `1000`） |
| `target_uri` | Query | string | 否 | `null` | 指定技能根（省略時合併 `viking://user/{user_id}/skills` 與 `viking://agent/skills`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/skills?node_limit=1000" -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "root_uris": ["viking://user/alice/skills", "viking://agent/skills"],
    "skills": [
      {
        "type": "skill",
        "name": "search-web",
        "uri": "viking://user/alice/skills/search-web",
        "root_uri": "viking://user/alice/skills/search-web",
        "skill_md_uri": "viking://user/alice/skills/search-web/SKILL.md",
        "description": "Search the web",
        "tags": ["web"],
        "allowed_tools": [],
        "owner_user_id": "alice",
        "created_by": "alice",
        "created_at": "2026-04-20T09:00:00Z",
        "updated_by": "alice",
        "updated_at": "2026-04-20T09:00:00Z",
        "current_revision": "9f86d081884c7d659a2feaa0c55ad015"
      }
    ],
    "total": 1
  }
}
```

**返回欄位**：省略 `target_uri` 時返回 `root_uris[]`，指定時返回單個 `root_uri`；跨作用域同名技能通過 `root_uri` 區分。歸屬與變更摘要欄位（`owner_user_id`、`created_by`/`created_at`、`updated_by`/`updated_at`、`current_revision`）在無歷史記錄的舊技能中為 `null`。常見錯誤：`400 INVALID_URI` / `INVALID_ARGUMENT`。
**SDK**：Python `client.list_skills(node_limit=1000, target_uri=...)` · TypeScript `client.listSkills(options)` · Go `client.ListSkills(ctx, opts)`

### 獲取技能詳情

`GET /api/v1/skills/{skill_name}` · 許可權：`USER / ADMIN`

讀取單個技能的後設資料及可選 L0/L1/L2 內容、遞迴檔案清單、來源資訊、完整性雜湊和變更歷史。查詢順序為：先 `target_uri`（若指定），再私有根，再共享根（存在同名技能時請核對返回的 `root_uri`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `skill_name` | Path | string | 是 | — | 技能名稱 |
| `target_uri` | Query | string | 否 | `null` | 優先查詢的 skills 根（未命中時回退至私有與共享根；亦支援系統示例根） |
| `level` | Query | int | 否 | `null` | `0` abstract、`1` overview、`2` `SKILL.md`；省略返回全部三層 |
| `include_content` | Query | bool | 否 | `null` | `true` 返回 `content` 與 `content_sha256`；`false` 在省略 `level` 時隱藏正文（`level=2` 始終返回正文） |
| `include_files` | Query | bool | 否 | `true` | 返回遞迴檔案與目錄清單（`name`、`path`、`uri`、`is_dir`、`kind`） |
| `include_integrity` | Query | bool | 否 | `false` | 樹鎖內一致性快照（需配合 `include_files=true`）：附帶 `revision`、`files[].size`、`files[].sha256`、`visible_content_sha256`、`stored_content_sha256`（不含 `.source.json`）。上限：512 條目、單檔案 16 MiB、總計 64 MiB、併發 8。僅 HTTP 與 Python SDK 暴露 |
| `include_source` | Query | bool | 否 | `false` | 返回 `.source.json` 來源資訊（無記錄時 `source.tracked=false`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/skills/search-web?include_content=true&include_files=true&include_integrity=true" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "type": "skill",
    "name": "search-web",
    "uri": "viking://user/alice/skills/search-web",
    "root_uri": "viking://user/alice/skills/search-web",
    "skill_md_uri": "viking://user/alice/skills/search-web/SKILL.md",
    "description": "Search the web",
    "tags": ["web"],
    "allowed_tools": [],
    "abstract": "name: search-web\ndescription: Search the web",
    "overview": "# search-web\n\nSearch current web sources.",
    "content": "---\nname: search-web\ndescription: Search the web\n---\n\n# search-web",
    "content_sha256": "e3b0c44298fc1c149afbf4c8996fb924",
    "revision": "a4f8b92c71d0e5c1f32ab89014cdef01",
    "files": [
      {"name": "SKILL.md", "uri": "viking://user/alice/skills/search-web/SKILL.md", "path": "SKILL.md", "is_dir": false, "kind": "definition", "size": 74, "sha256": "e3b0c44298fc1c149afbf4c8996fb924"}
    ],
    "owner_user_id": "alice",
    "created_by": "alice",
    "created_at": "2026-04-20T09:00:00Z",
    "updated_by": "alice",
    "updated_at": "2026-04-20T09:00:00Z",
    "current_revision": "9f86d081884c7d659a2feaa0c55ad015",
    "history": []
  }
}
```

**返回欄位**：`files[].kind` 取值為 `"definition"`、`"summary"`、`"auxiliary"` 或 `"directory"`。只要返回 `content` 就附帶 `content_sha256`；`revision` 為排序後完整性清單的雜湊（並非 Git commit）。常見錯誤：`404 NOT_FOUND`、`400 INVALID_ARGUMENT`（`level` 或名稱非法）、`429 RESOURCE_EXHAUSTED`（完整性清單超限）。
**SDK**：Python `client.get_skill(skill_name, ...)` · TypeScript `client.getSkill(name, options)` · Go `client.GetSkill(ctx, skillName, opts)`

### 更新技能

`PUT /api/v1/skills/{skill_name}` · 許可權：`USER / ADMIN`

整包替換現有技能（非重新命名或區域性 patch，新內容 `name` 須與 `skill_name` 一致且包含所有需保留的輔助檔案），或按已記錄的 Git 來源重新整理。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `skill_name` | Path | string | 是 | — | 已有技能名稱（須與替換內容中的 `name` 一致） |
| `data` | Body | any | 條件必填 | `null` | 替換用的內聯 `SKILL.md`、結構化/MCP 物件或 Git URL；與 `temp_file_id`、`from_source=true` 三選一 |
| `temp_file_id` | Body | string | 條件必填 | `null` | 通過 `POST /api/v1/resources/temp_upload` 上傳的替換包 ID |
| `from_source` | Body | bool | 條件必填 | `false` | 按 `.source.json` 中記錄的 Git 倉庫、ref 和子目錄重新拉取（不可與 `data` 或 `temp_file_id` 同時使用） |
| `target_uri` | Body | string | 否 | `null` | 優先查詢的 skills 根（與「獲取技能詳情」共用私有 → 共享回退順序） |
| `source_metadata` | Body | object | 否 | 自動生成 | 寫入 `.source.json` 的更新後來源資訊 |
| `wait` | Body | bool | 否 | `false` | 等待後臺摘要與索引完成；建議改為輪詢 `task_id` |
| `timeout` | Body | float | 否 | `null` | 已廢棄：相容保留並忽略 |
| `telemetry` | Body | bool \| object | 否 | `false` | 是否返回操作遙測摘要 |

**請求示例**

```bash
curl -X PUT http://localhost:1933/api/v1/skills/search-web \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"data": {"name": "search-web", "description": "Search the web", "content": "# search-web\n\nUpdated instructions."}}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "status": "success",
    "action": "update",
    "root_uri": "viking://user/alice/skills/search-web",
    "uri": "viking://user/alice/skills/search-web",
    "name": "search-web",
    "auxiliary_files": 0,
    "task_id": "tsk_01j9y"
  }
}
```

**返回欄位**：與「新增技能」響應結構一致並附 `"action": "update"`；輪詢 `GET /api/v1/tasks/{task_id}` 至 `completed` 並處理 `failed`/`cancelled`。開始寫入後失敗不自動回滾舊版本（`SKILL.md` 與 `.source.json` 會保留至原地覆寫以便重試）。SDK 中將 `from_source` 傳入 `options["extra"]`（TS 為 `extra`，Go 為 `Extra`）。常見錯誤：`404 NOT_FOUND`、`400 INVALID_ARGUMENT`（名稱不一致、缺少 Git 來源、來源引數衝突）。
**SDK**：Python `client.update_skill(skill_name, data, ...)` · TypeScript `client.updateSkill(name, data, options)` · Go `client.UpdateSkill(ctx, skillName, data, opts)`

### 刪除技能

`DELETE /api/v1/skills/{skill_name}` · 許可權：`USER / ADMIN`

遞迴刪除解析到的技能包，向持久審計時間線追加 `delete` 事件，並移除關聯的 Skill 隱私配置。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `skill_name` | Path | string | 是 | — | 要刪除的技能名稱 |
| `target_uri` | Query | string | 否 | `null` | 優先查詢的 skills 根（與「獲取技能詳情」共用私有 → 共享回退順序） |

**請求示例**

```bash
curl -X DELETE "http://localhost:1933/api/v1/skills/old-skill" -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "name": "old-skill",
    "uri": "viking://user/alice/skills/old-skill",
    "root_uri": "viking://user/alice/skills/old-skill",
    "owner_user_id": "alice",
    "created_by": "alice",
    "created_at": "2026-04-20T09:00:00Z",
    "updated_by": "alice",
    "updated_at": "2026-04-21T10:15:00Z",
    "current_revision": null,
    "estimated_deleted_count": 4,
    "privacy_deleted": false
  }
}
```

**返回欄位**：`name`、`uri`、`root_uri`、最新歸屬摘要（`current_revision: null`）、可選 `estimated_deleted_count`（提交刪除的向量記錄數，不代表索引立即不可見）與 `privacy_deleted`。常見錯誤：`404 NOT_FOUND`、`400 INVALID_ARGUMENT`。
**SDK**：Python `client.delete_skill(skill_name, target_uri=...)` · TypeScript `client.deleteSkill(name, targetUri)` · Go `client.DeleteSkill(ctx, skillName, opts...)`

## 檢索、校驗與審計

### 搜尋技能

`POST /api/v1/skills/find` · 許可權：`USER / ADMIN`

在技能包範圍內執行語義檢索，按完整 `root_uri` 歸併命中並以各包最高分排序（範圍、層級與許可權過濾在歸併前生效）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `query` | Body | string | 是 | — | 語義檢索文本 |
| `limit` | Body | int | 否 | `10` | 合併作用域後最多返回的不同技能數量 |
| `score_threshold` | Body | float \| `null` | 否 | `null` | 最低相關性分數（省略沿用檢索預設值） |
| `level` | Body | int[] \| `null` | 否 | `null` | 允許匹配的層級列表，如 `[0]` 或 `[2]`（省略搜尋全部層級） |
| `target_uri` | Body | string \| `null` | 否 | `null` | 檢索範圍（省略分別檢索私有與共享根併合並） |
| `telemetry` | Body | bool \| object | 否 | `false` | 是否返回操作遙測摘要 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/skills/find \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"query": "search the internet", "limit": 5}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "root_uris": ["viking://user/alice/skills", "viking://agent/skills"],
    "skills": [
      {
        "type": "skill",
        "name": "search-web",
        "uri": "viking://user/alice/skills/search-web/.abstract.md",
        "root_uri": "viking://user/alice/skills/search-web",
        "skill_md_uri": "viking://user/alice/skills/search-web/SKILL.md",
        "description": "Search the web",
        "tags": ["web"],
        "allowed_tools": [],
        "score": 0.87,
        "match_reason": "semantic",
        "level": 0,
        "abstract": "name: search-web\ndescription: Search the web"
      }
    ],
    "total": 1
  }
}
```

**返回欄位**：`uri` 與 `level` 指向實際最高分命中（`.abstract.md`、`.overview.md` 或具體檔案），`root_uri` 與 `skill_md_uri` 指向技能包根和 `SKILL.md`（區別於 MCP `find(context_type="skill")` 將命中改寫為 `SKILL.md`；專用 `skills/find` 不接受 `read_content`）。`total` 為返回陣列長度，不同作用域的同名技能保持獨立。常見錯誤：`400 INVALID_ARGUMENT` / `INVALID_URI`。
**SDK**：Python `client.find_skills(query, ...)` · TypeScript `client.findSkills(query, options)` · Go `client.FindSkills(ctx, query, opts)`

### 校驗技能

`POST /api/v1/skills/validate` · 許可權：`USER / ADMIN`

按 Agent Skills 格式規則校驗結構化技能資料或完整 `SKILL.md` 文本，不執行安裝也不檢查可執行依賴。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `data` | Body | any | 是 | — | 結構化物件或完整 `SKILL.md` 文本（SDK 不會自動上傳本地檔案路徑） |
| `strict` | Body | bool | 否 | `false` | 將名稱/目錄不一致、名稱字元或長度不合規及描述超 1,024 字元的 warning 升級為 error；正文超 500 行仍保持 warning |
| `source_path` | Body | string | 否 | `null` | 可選報告標識（不會從服務端檔案系統讀取） |
| `skill_dir_name` | Body | string | 否 | `null` | 期望目錄名，用於與 `name` 比對 |
| `target_uri` | Body | string | 否 | `null` | 相容保留，校驗階段不使用 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/skills/validate \
  -H "Content-Type: application/json" -H "X-API-Key: your-key" \
  -d '{"data": {"name": "search-web", "description": ""}, "strict": false}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "valid": false,
    "strict": false,
    "name": "search-web",
    "description": "",
    "tags": [],
    "allowed_tools": [],
    "body_lines": 0,
    "errors": [{"rule": "description_required", "message": "description is required", "field": "description"}],
    "warnings": []
  }
}
```

**返回欄位**：校驗不通過仍返回 HTTP `200` 與 `status: "ok"`、`valid: false`，並在 `errors[]` 與 `warnings[]` 中列出 `{rule, message, field}`。缺少名稱/描述或無效 YAML 始終為 error。常見錯誤：`400 INVALID_ARGUMENT`（未知頂層請求欄位）。
**SDK**：Python `client.validate_skill(data, ...)` · TypeScript `client.validateSkill(data, options)` · Go `client.ValidateSkill(ctx, data, opts)`

### 查詢技能審計記錄

`GET /api/v1/skills/{skill_name}/audit` · 許可權：`USER / ADMIN`

讀取技能的持久歸屬記錄（`owner_user_id=created_by`，後續更新不覆蓋）以及追加式的建立/更新/刪除時間線（刪除後仍保留）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `skill_name` | Path | string | 是 | — | 技能名稱 |
| `target_uri` | Query | string | 否 | `null` | 指定技能根（省略時先查私有根再查共享根） |
| `limit` | Query | int | 否 | `50` | 最多返回的最近事件數（`1`–`1000`） |

**請求示例**

```bash
curl "http://localhost:1933/api/v1/skills/search-web/audit?target_uri=viking://agent/skills&limit=50" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "version": 1,
    "root_uri": "viking://agent/skills/search-web",
    "owner_user_id": "alice",
    "created_by": "alice",
    "created_at": "2026-04-20T09:00:00Z",
    "updated_by": "bob",
    "updated_at": "2026-04-21T10:00:00Z",
    "current_revision": "c1d2e3f4a5b60718293a4b5c6d7e8f90",
    "deleted": false,
    "events": [
      {
        "event_id": "evt_01j9z",
        "operation": "update",
        "actor_user_id": "bob",
        "occurred_at": "2026-04-21T10:00:00Z",
        "before_hash": "9f86d081884c7d659a2feaa0c55ad015",
        "after_hash": "c1d2e3f4a5b60718293a4b5c6d7e8f90",
        "request_id": "req_01j9z"
      }
    ]
  }
}
```

**返回欄位**：`events[]` 返回最新 `limit` 條記錄，包含 `operation`（`"create"` \| `"update"` \| `"delete"`）、`actor_user_id`、`occurred_at`、`before_hash`、`after_hash`（刪除事件為 `null`；雜湊不含後臺生成的 `.abstract.md`/`.overview.md`）與 `request_id`。常見錯誤：`400 INVALID_ARGUMENT`（`limit` 超出 `1`–`1000`）、`404 NOT_FOUND`（無審計歷史記錄）。
**SDK**：僅 HTTP（無 Python / TypeScript / Go 封裝）

## 相關文件

- [技能與 Agent 進化指南](../../features/skills.md)
- [檢索 API](retrieval.md)
- [內容 API](content.md)
- [檔案系統與 WebDAV API](filesystem.md)
- [會話 API](sessions.md)
- [系統狀態、任務與可觀測 API](system-and-ops.md)
- [MCP 整合](../../agents/mcp.md)
