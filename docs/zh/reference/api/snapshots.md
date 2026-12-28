---
description: 版本快照提交、歷史查詢、差異對比、正向恢復與 .ovgitignore 規則的 HTTP 與 SDK 介面參考。
---

# 快照 API

管理帳號級 `viking://` 檔案樹的不可變 Git 快照。快照僅儲存檔案內容版本；未提交或被排除的檔案、ACL 和向量索引不儲存歷史版本。

- **引用與 OID**：`commit_oid` 為 40 位小寫十六進位制 SHA-1；多數介面支援縮寫字首、分支名（預設 `main`）或標籤。
- **範圍與 ACL**：`USER` 和 `ADMIN` 必須顯式傳入範圍引數（`paths`、`project_dir` 或 `path`）；不帶範圍的整帳號操作僅限本地 `ROOT` 模式。目錄級操作會對整個範圍預先鑑權，任一子節點無權則整次失敗且不暴露無權 URI。
- **介面約定**：JSON 響應遵循[HTTP API 與 SDK 約定](overview.md)中的標準響應格式。完整流程與併發說明見[快照指南](../../features/snapshots.md)。

## 快照操作

### 提交快照

`POST /api/v1/snapshot/commit` · 許可權：`USER / ADMIN / ROOT`（需 `paths` 的 `read` 許可權）

將當前工作區狀態儲存為不可變快照。區域性提交保留 `paths` 之外的上次快照內容；刪除檔案或目錄後，需傳入該 URI 或其父目錄以記錄刪除（空目錄不被記錄）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `message` | Body | `string` | 是 | — | 提交說明 |
| `paths` | Body | `string[]` | 否 | `null` | `viking://` 檔案或目錄 URI；`USER`/`ADMIN` 必填（`null` = 整帳號，僅限 `ROOT`；`[]` = 空集合） |
| `branch` | Body | `string` | 否 | `"main"` | 要推進的分支 |
| `author_name` | Body | `string` | 否 | `null` | 覆蓋提交者名稱（預設 `viking-bot`） |
| `author_email` | Body | `string` | 否 | `null` | 覆蓋提交者郵箱 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/snapshot/commit \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"message":"v1 initial import","paths":["viking://resources/docs"]}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "result": "created",
    "commit_oid": "3f2a1b9c4d5e6f70819293a4b5c6d7e8f9a0b1c2",
    "changed": 3,
    "ignored": 1
  }
}
```

**返回欄位**：`result` 為 `"created"`（含變更路徑數 `changed` 與 `.ovgitignore` 跳過數 `ignored`；分支首次提交即使 `changed: 0` 也返回 `"created"`），無變更時為 `"noop"`（返回當前 HEAD `commit_oid` 與 `ignored`，不含 `changed`）。常見錯誤：`400 INVALID_ARGUMENT`（未知欄位或 `.ovgitignore` 語法非法）、`403 PERMISSION_DENIED`。

**SDK**：Python `client.snapshot.commit(message=..., paths=..., branch=..., author_name=..., author_email=...)` · TypeScript `client.gitCommit(options)` · Go `—`

### 恢復快照

`POST /api/v1/snapshot/restore` · 許可權：`USER / ADMIN / ROOT`（需被改/刪檔案或父目錄的 `write` 許可權）

正向恢復目錄子樹（`source_commit` + `project_dir`）或單個檔案（`path` + `restore_commit_id`），兩種模式互斥。將差異寫回工作區並在恢復前 `HEAD` 之上生成新提交，不改寫歷史；既有節點保留當前 ACL，新恢復節點繼承父目錄 ACL 且不額外授予 `manage`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `source_commit` | Body | `string` | 條件必填 | — | 目錄模式：來源提交 OID（或字首）、分支名或標籤 |
| `project_dir` | Body | `string` | 條件必填 | `null` | 目錄模式：要恢復的子目錄 URI；`USER`/`ADMIN` 必填（`null` = 整帳號，僅限 `ROOT`） |
| `branch` | Body | `string` | 否 | `"main"` | 目錄模式：要推進的分支 |
| `message` | Body | `string` | 否 | `null` | 目錄模式：提交說明（省略時自動生成） |
| `author_name` | Body | `string` | 否 | `null` | 目錄模式：覆蓋提交者名稱 |
| `author_email` | Body | `string` | 否 | `null` | 目錄模式：覆蓋提交者郵箱 |
| `path` | Body | `string` | 條件必填 | — | 單檔案模式：檔案 `viking://` URI（同時作為歷史路徑，不追蹤重新命名） |
| `restore_commit_id` | Body | `string` | 條件必填 | — | 單檔案模式：40 位小寫十六進位制來源提交 OID |
| `current_commit_id` | Body | `string` | 否 | `null` | 單檔案模式：`main` 上預期最新提交 OID；不匹配或存在未提交改動返回 `409 CONFLICT`（`VERSION_CONFLICT`） |
| `dry_run` | Body | `boolean` | 否 | `false` | 通用：僅校驗並返回計劃差異，不寫入或提交 |

**請求示例**

```bash
curl -X POST http://localhost:1933/api/v1/snapshot/restore \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-key" \
  -d '{"project_dir":"viking://resources/docs","source_commit":"3f2a1b9c","message":"restore to v1"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "result": "applied",
    "new_commit_oid": "c3d4e5f60718293a4b5c6d7e8f9a0b1c2d3e4f50",
    "source_commit": "3f2a1b9c4d5e6f70819293a4b5c6d7e8f9a0b1c2",
    "parent_commit": "9a0b1c2d3e4f5061728394a5b6c7d8e9f0a1b2c3",
    "written": 1,
    "deleted": 1,
    "unchanged": 1,
    "written_paths": ["resources/docs/guide.md"],
    "deleted_paths": ["resources/docs/old.md"],
    "task_id": "snapshot_restore_reindex-001"
  }
}
```

**返回欄位**：目錄模式返回 `"applied"`（附帶 `task_id`，通過 `GET /api/v1/tasks/{task_id}` 輪詢至 `completed` 並處理 `failed`/`cancelled` 以跟蹤後臺向量重建）、`"noop"`（`head`、`source`）或 `"dry_run"`（`head`、`source` 與相對 `project_dir` 的 `diff.{to_write,to_delete,unchanged}`）。單檔案模式返回 `{"uri", "snapshot_id", "result"}`（`"created"`、`"noop"` 或 `"dry_run"`；未傳 `current_commit_id` 的 dry-run 中 `snapshot_id` 為 `null`）。常見錯誤：`400 INVALID_ARGUMENT`、`403 PERMISSION_DENIED`、`404 NOT_FOUND`、`409 CONFLICT`（CAS 或 `VERSION_CONFLICT`）、`RESTORE_WRITEBACK_PARTIAL`（HEAD 已推進但部分回寫失敗，詳見 `error.details`）。

**SDK**：Python `client.snapshot.restore(source_commit=..., project_dir=..., branch=..., dry_run=..., message=...)`（目錄模式） · TypeScript `client.gitRestore(options)` · Go `—`

## 歷史查詢與檢視

### 查詢提交日誌

`GET /api/v1/snapshot/log` · 許可權：`USER / ADMIN / ROOT`（需 `paths` 的 `read` 許可權）

沿首個父提交（`parents[0]`）從新到舊回溯提交歷史。路徑過濾與去重在 `offset`/`limit` 之前執行；若 `ov.conf` 啟用 `git.snapshot.log` 路徑歷史索引則直接查索引，否則無索引過濾最多檢查 1,000 條候選提交，頁未湊齊且仍有更早歷史時返回 `400 INVALID_ARGUMENT`。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `branch` | Query | `string` | 否 | `"main"` | 起始分支名或提交 OID |
| `limit` | Query | `integer` | 否 | `20` | 最大返回條數（`1`–`500`） |
| `offset` | Query | `integer` | 否 | `0` | 跳過的匹配提交數（非負整數） |
| `paths` | Query | `string[]` | 否 | `null` | 重複傳入 `viking://` URI（最多 32 條、每條最多 64 級）；`USER`/`ADMIN` 必填 |

**請求示例**

```bash
curl -G "http://localhost:1933/api/v1/snapshot/log" \
  --data-urlencode "branch=main" \
  --data-urlencode "limit=10" \
  --data-urlencode "offset=0" \
  --data-urlencode "paths=viking://resources/a.md" \
  --data-urlencode "paths=viking://resources/docs" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": [
    {
      "oid": "9a0b1c2d3e4f5061728394a5b6c7d8e9f0a1b2c3",
      "tree": "11223344556677889900aabbccddeeff00112233",
      "parents": ["3f2a1b9c4d5e6f70819293a4b5c6d7e8f9a0b1c2"],
      "author": {
        "name": "viking-bot",
        "email": "bot@openviking.local",
        "time_seconds": 1750300000,
        "tz_offset_seconds": 28800
      },
      "committer": {
        "name": "viking-bot",
        "email": "bot@openviking.local",
        "time_seconds": 1750300000,
        "tz_offset_seconds": 28800
      },
      "message": "v2 update"
    }
  ]
}
```

**返回欄位**：`result` 為提交後設資料物件陣列（`oid`、`tree`、`parents`、`author`、`committer`、`message`）。常見錯誤：`400 INVALID_ARGUMENT`（觸發 1,000 條無索引掃描上限或引數非法）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`（分支為空或不存在）。

**SDK**：Python `client.snapshot.log(branch=..., limit=..., offset=..., paths=...)` · TypeScript `client.gitLog(branch, limit, paths, offset)` · Go `—`

### 查詢單檔案版本列表

`GET /api/v1/snapshot/versions?uri={uri}` · 許可權：`USER / ADMIN / ROOT`（需 `uri` 的 `read` 許可權）

在 `main` 分支上按游標分頁返回修改過指定單檔案的原生 Git 提交歷史，由新到舊排列。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `uri` | Query | `string` | 是 | — | 檔案 `viking://` URI |
| `limit` | Query | `integer` | 否 | `20` | 每頁條數（`1`–`100`） |
| `before_snapshot` | Query | `string` | 否 | `null` | 上一頁返回的 `next_before_snapshot`（40 位小寫十六進位制提交 OID） |

**請求示例**

```bash
curl -G "http://localhost:1933/api/v1/snapshot/versions" \
  --data-urlencode "uri=viking://resources/docs/guide.md" \
  --data-urlencode "limit=20" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "uri": "viking://resources/docs/guide.md",
    "versions": [
      {
        "oid": "54c71fb7bf134b71a9b7ed604c21f5b412345678",
        "tree": "11223344556677889900aabbccddeeff00112233",
        "parents": ["3f2a1b9c4d5e6f70819293a4b5c6d7e8f9a0b1c2"],
        "author": {
          "name": "viking-bot",
          "email": "bot@openviking.local",
          "time_seconds": 1750300000,
          "tz_offset_seconds": 28800
        },
        "committer": {
          "name": "viking-bot",
          "email": "bot@openviking.local",
          "time_seconds": 1750300000,
          "tz_offset_seconds": 28800
        },
        "message": "content write"
      }
    ],
    "next_before_snapshot": null
  }
}
```

**返回欄位**：`uri`（檔案規範 URI）、`versions`（原生提交後設資料列表）、`next_before_snapshot`（下一頁游標 OID，無更多資料時為 `null`）。常見錯誤：`400 INVALID_ARGUMENT`（`before_snapshot` 不屬於該檔案歷史）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `—` · TypeScript `—` · Go `—`

### 檢視提交或檔案

`GET /api/v1/snapshot/show?target_ref={target_ref}` · 許可權：`USER / ADMIN / ROOT`（需 `path` 的 `read` 許可權；省略 `path` 僅限 `ROOT`）

省略 `path` 時返回提交後設資料 JSON（僅限本地 `ROOT`）；傳入 `path` 時返回該快照中檔案的原始位元組流（`Content-Type: application/octet-stream`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `target_ref` | Query | `string` | 是 | — | 提交 OID（或字首）、分支名或標籤 |
| `path` | Query | `string` | 否 | `null` | 單檔案 `viking://` URI；`USER`/`ADMIN` 必填 |
| `raw` | Query | `boolean` | 否 | `true` | 返回原始儲存內容（含記憶欄位）；傳 `false` 去除記憶尾部欄位（要求 UTF-8） |

**請求示例**

```bash
curl -G "http://localhost:1933/api/v1/snapshot/show" \
  --data-urlencode "target_ref=3f2a1b9c" \
  --data-urlencode "path=viking://resources/docs/guide.md" \
  -H "X-API-Key: your-key"
```

**返回示例**（省略 `path` 時返回提交後設資料 JSON；提供 `path` 時返回原始位元組流與 `X-Snapshot-*` 響應頭）

```json
{
  "status": "ok",
  "result": {
    "oid": "3f2a1b9c4d5e6f70819293a4b5c6d7e8f9a0b1c2",
    "tree": "00112233445566778899aabbccddeeff00112233",
    "parents": [],
    "author": {
      "name": "viking-bot",
      "email": "bot@openviking.local",
      "time_seconds": 1750299000,
      "tz_offset_seconds": 28800
    },
    "committer": {
      "name": "viking-bot",
      "email": "bot@openviking.local",
      "time_seconds": 1750299000,
      "tz_offset_seconds": 28800
    },
    "message": "v1 initial import"
  }
}
```

**返回欄位**：傳入 `path` 時返回 `Content-Type: application/octet-stream` 與響應頭 `X-Snapshot-Oid`（blob OID）、`X-Snapshot-Size`（正文位元組數）、`X-Snapshot-Commit-Oid`（40 位完整提交 OID）及 `X-Snapshot-Time-Seconds`（`committer.time_seconds`）。路徑缺失時返回 `404 NOT_FOUND`，`error.details` 為 `{"type": "git_blob", "reason": "path_not_found", "deleted_file": true|false}`（`parents[0]` 存在該檔案時為 `true`）。常見錯誤：`400 INVALID_ARGUMENT`（非 UTF-8 內容傳 `raw=false`）、`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.snapshot.show(target_ref, path=...)`（傳入 `path` 時返回 `{"oid", "size", "bytes"}`） · TypeScript `client.gitShow(targetRef, path)` · Go `—`

### 對比單檔案差異

`GET /api/v1/snapshot/diff?path={uri}&to={ref}` · 許可權：`USER / ADMIN / ROOT`（需 `path` 的 `read` 許可權）

計算單個 UTF-8 檔案在兩個快照之間的 unified diff。省略 `from` 時將舊版本視為空檔案。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `path` | Query | `string` | 是 | — | 檔案 `viking://` URI |
| `to` | Query | `string` | 是 | — | 目標提交 OID、分支名或標籤（SDK 引數名為 `to_ref`） |
| `from` | Query | `string` | 否 | `null` | 基準提交 OID、分支名或標籤（SDK 引數名為 `from_ref`）；省略視為空檔案 |
| `raw` | Query | `boolean` | 否 | `true` | 對比原始儲存內容（含記憶欄位）；`false` 去除記憶尾部欄位 |

**請求示例**

```bash
curl -G "http://localhost:1933/api/v1/snapshot/diff" \
  --data-urlencode "path=viking://resources/docs/guide.md" \
  --data-urlencode "from=3f2a1b9c" \
  --data-urlencode "to=9a0b1c2d" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "path": "viking://resources/docs/guide.md",
    "from_commit": "3f2a1b9c4d5e6f70819293a4b5c6d7e8f9a0b1c2",
    "to_commit": "9a0b1c2d3e4f5061728394a5b6c7d8e9f0a1b2c3",
    "change_type": "modified",
    "diff_text": "--- a/guide.md\n+++ b/guide.md\n@@ -1 +1 @@\n-old\n+new\n"
  }
}
```

**返回欄位**：`change_type` 為 `added`、`deleted`、`modified` 或 `unchanged`；`diff_text` 為 unified diff 文本。上限：單側 10 MiB / 100,000 行，輸出 20 MiB，超限返回 `413`/`429 RESOURCE_EXHAUSTED` 而不截斷。其他常見錯誤：`403 PERMISSION_DENIED`、`404 NOT_FOUND`。

**SDK**：Python `client.snapshot.diff(path, to_ref=..., from_ref=...)` · TypeScript `client.gitDiff(path, toRef, fromRef)` · Go `—`

### 分頁查詢變更路徑

`GET /api/v1/snapshot/diff-paths?paths={uri}&to={ref}` · 許可權：`USER / ADMIN / ROOT`（需 `paths` 及所有變化檔案的 `read` 許可權）

按 URI 順序分頁列出一個或多個目錄在兩個快照間發生變更的原始檔，自動排除派生檔案（`.abstract.md`、`.overview.md`、`.relations.json`）。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `paths` | Query | `string[]` | 是 | — | 目錄 `viking://` URI；多目錄重複傳入該引數 |
| `to` | Query | `string` | 是 | — | 目標快照引用（SDK 引數名為 `to_ref`） |
| `from` | Query | `string` | 否 | `null` | 基準快照引用（SDK 引數名為 `from_ref`）；省略視為空樹 |
| `offset` | Query | `integer` | 否 | `0` | 非負起始偏移量 |
| `limit` | Query | `integer` | 否 | `100` | 每頁條數（`1`–`1000`） |

**請求示例**

```bash
curl -G "http://localhost:1933/api/v1/snapshot/diff-paths" \
  --data-urlencode "paths=viking://resources/docs" \
  --data-urlencode "from=3f2a1b9c" \
  --data-urlencode "to=9a0b1c2d" \
  --data-urlencode "offset=0" \
  --data-urlencode "limit=100" \
  -H "X-API-Key: your-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": {
    "changes": [
      {
        "uri": "viking://resources/docs/guide.md",
        "change_type": "modified"
      }
    ],
    "offset": 0,
    "limit": 100,
    "total": 1,
    "has_more": false,
    "next_offset": null
  }
}
```

**返回欄位**：`changes[].change_type` 為 `added`、`modified` 或 `deleted`。當 `has_more` 為 `true` 時使用相同 `paths` 與引用並傳入 `offset=next_offset` 翻頁（末頁 `next_offset` 為 `null`）。常見錯誤：`403 PERMISSION_DENIED`（任一子節點無權將拒絕整次查詢）、`404 NOT_FOUND`。

**SDK**：Python `client.snapshot.diff_paths(paths, to_ref=..., from_ref=..., offset=..., limit=...)` · TypeScript `—` · Go `—`

## 忽略規則（.ovgitignore）

帳號根目錄下的 `.ovgitignore` 僅在 `commit` 時排除匹配的帳號相對 Git 樹路徑（不影響 `restore`、`show` 或 `log`）。`.ovgitignore` 自身不被排除或向量化。支援常見 glob 與 `#` 註釋；不支援 `!` 取反和反斜槓轉義（在 `commit` 時拒絕）。

### 讀取忽略規則

`GET /api/v1/snapshot/ignore` · 許可權：`ADMIN / ROOT`

讀取當前帳號的 `.ovgitignore` 規則內容；檔案不存在時返回空字串 `""`。

**請求引數**：無。

**請求示例**

```bash
curl http://localhost:1933/api/v1/snapshot/ignore \
  -H "X-API-Key: your-admin-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": "*.log\n.cache/\n"
}
```

**返回欄位**：`result` 為 UTF-8 編碼的 `.ovgitignore` 字串（不存在時為 `""`）。常見錯誤：`403 PERMISSION_DENIED`。

**SDK**：Python `client.snapshot.get_gitignore()` · TypeScript `client.gitGetIgnore()` · Go `—`

### 覆蓋寫入忽略規則

`PUT /api/v1/snapshot/ignore` · 許可權：`ADMIN / ROOT`

覆蓋寫入當前帳號的 `.ovgitignore` 規則。寫入時校驗 64 KiB UTF-8 上限；不支援的語法（`!`、反斜槓轉義）在 `commit` 時校驗。

**請求引數**

| 引數 | 位置 | 型別 | 必填 | 預設值 | 說明 |
|---|---|---|---|---|---|
| `content` | Body | `string` | 是 | — | 完整的 UTF-8 `.ovgitignore` 內容（上限 64 KiB） |

**請求示例**

```bash
curl -X PUT http://localhost:1933/api/v1/snapshot/ignore \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-admin-key" \
  -d '{"content":"*.log\n.cache/\n"}'
```

**返回示例**

```json
{
  "status": "ok",
  "result": null
}
```

**返回欄位**：`result` 為 `null`。常見錯誤：`400 INVALID_ARGUMENT`（超過 64 KiB、非 UTF-8 或未知欄位）、`403 PERMISSION_DENIED`。

**SDK**：Python `client.snapshot.set_gitignore(content=...)` · TypeScript `client.gitSetIgnore(content)` · Go `—`

### 刪除忽略規則

`DELETE /api/v1/snapshot/ignore` · 許可權：`ADMIN / ROOT`

刪除當前帳號的 `.ovgitignore` 檔案。冪等：檔案本不存在時同樣返回成功。

**請求引數**：無。

**請求示例**

```bash
curl -X DELETE http://localhost:1933/api/v1/snapshot/ignore \
  -H "X-API-Key: your-admin-key"
```

**返回示例**

```json
{
  "status": "ok",
  "result": null
}
```

**返回欄位**：`result` 為 `null`。常見錯誤：`403 PERMISSION_DENIED`。

**SDK**：Python `client.snapshot.delete_gitignore()` · TypeScript `client.gitDeleteIgnore()` · Go `—`

## 相關文件

- [快照指南](../../features/snapshots.md)
- [HTTP API 與 SDK 約定](overview.md)
- [後臺任務 API](system-and-ops.md)
- [CLI 命令參考](../cli/ov.md)
