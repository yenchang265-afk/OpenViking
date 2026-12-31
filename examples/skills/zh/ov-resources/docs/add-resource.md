# 匯入資源（`ov add-resource`）

`ov add-resource` 將外部資源匯入 OpenViking 的上下文資料庫。預設寫入帳號共享資源目錄 `viking://resources/`，也可以指定當前使用者或特定互動物件（peer）的資源根目錄。

## 支援的來源

| 型別 | 示例 |
|---|---|
| 本地檔案 | `./docs/api.md`、`./team_building.jpg`、`/User/volcengine/Documents/profile.pdf` |
| 本地目錄 | `/User/volcengine/Photo/Travels/2026/` |
| ZIP 壓縮包 | `./docs-of-project.zip`（在服務端解壓） |
| URL | `https://example.com/guide.md`、`https://arxiv.org/pdf/2602.09540` |
| Git 倉庫 | `https://github.com/volcengine/OpenViking`、`git@code.xxxx.org:viking/viking.git` |

## 基本用法

```bash
# 從 URL 匯入
ov add-resource https://github.com/volcengine/OpenViking
ov add-resource https://arxiv.org/pdf/2602.09540

# 從本地檔案匯入
ov add-resource ./docs/api-spec.md
ov add-resource ./team_building.jpg
ov add-resource /User/volcengine/Documents/project.docx

# 從本地目錄匯入
ov add-resource /User/volcengine/Photo/Travels/2026/ --include "*.jpg,*.jpeg,*.png"

# 從 ZIP 壓縮包匯入
ov add-resource ./docs-of-project.zip
```

## 目標位置

資源預設寫入共享目錄 `viking://resources/`。可以用 `--to` 或 `--parent` 指定其他位置：

```bash
# 指定完整目標 URI（目標須不存在）
ov add-resource ./docs --to "viking://resources/2026/2026-01-01/"

# 放入已有父目錄
ov add-resource ./docs --parent "viking://resources/docs/"

# 放入當前使用者的私有資源目錄
ov add-resource ./docs --parent "viking://~/resources/docs/"

# 放入指定互動物件的私有資源目錄
ov add-resource ./docs --parent "viking://user/alice/peers/web-visitor-alice/resources/docs/"

# 父目錄不存在時自動建立
ov add-resource ./docs --parent-auto-create "viking://resources/docs/2026/05/07"
ov add-resource ./docs -p "viking://resources/docs/{calendar:today}"
```

`viking://~/resources/...` 是主目錄別名，會根據當前認證使用者展開為 `viking://user/{user_id}/resources/...`。不再接受省略使用者 ID 的寫法 `viking://user/resources/...`；錯誤資訊會提示改用 `viking://~/...`。`peer_id` 必須是 `web-visitor-alice` 這樣的安全單段識別符號；包含 `:`、`+`、`.`、`..` 或路徑分隔符的值會被拒絕。

## 控制非同步處理

語義處理非同步執行。要等待處理完成，請使用 `--wait`：

```bash
# 等待完成
ov add-resource ./docs --wait

# 提交後直接返回（預設）
ov add-resource ./docs
```

`wait=false` 時，非 Git 來源在上傳、解析和收尾完成後返回；Git 來源則在預檢後返回。可用返回的 `task_id` 呼叫 `GET /api/v1/tasks/{task_id}`，或使用 `ov observer queue` 跟蹤進度。

## 定時重新整理（`--watch-interval`）

建立監視任務，定期重新匯入資源：

```bash
# 每 60 分鐘重新整理一次，繫結到固定 URI
ov add-resource https://github.com/volcengine/OpenViking \
  --to "viking://resources/repos/OpenViking" \
  --watch-interval 60

# 每 30 分鐘重新整理一次，繫結到匯入時返回的 root_uri
ov add-resource https://example.com/spec.md --watch-interval 30

# 取消對同一目標的監視
ov add-resource https://github.com/volcengine/OpenViking \
  --to "viking://resources/repos/OpenViking" \
  --watch-interval 0
```

`--watch-interval` 的單位為分鐘。`> 0` 表示建立或更新；`<= 0` 表示取消。長期監視建議用 `--to` 指定穩定的目標 URI。

## 過濾選項

```bash
# 僅匯入匹配的檔案
ov add-resource ./project --include "*.py,*.md"

# 排除匹配的檔案
ov add-resource ./project --exclude "*.tmp,*.log"

# 忽略指定名稱的目錄
ov add-resource ./project --ignore-dirs "node_modules,target,.git"

# 保留目錄結構
ov add-resource ./project --preserve-structure
```

掃描本地目錄時，會按標準 Git 語義應用 `.gitignore` 規則。還可通過 `ignore_dirs`、`include` 和 `exclude` 進一步限定匯入範圍。

## CLI 輸出

預設表格格式：

```
Note: Resource is being processed in the background.
Use 'ov wait' to wait for completion, or 'ov observer queue' to check status.
status       success
root_uri     viking://resources/01-overview
task_id      uuid-xxx
```

JSON 格式（`-o json`）：

```json
{
  "status": "success",
  "root_uri": "viking://resources/01-overview",
  "task_id": "uuid-xxx"
}
```

使用 `--wait` 時，響應包含 `queue_status`，列出 `pending`、`processing` 和 `completed` 的數量。

## 主要引數

| 引數 | 說明 |
|---|---|
| `--to` | 完整目標 URI（與 `--parent` 互斥） |
| `--parent` / `-p` | 父目錄 URI |
| `--parent-auto-create` | 父目錄不存在時自動建立 |
| `--reason` | 新增資源的原因（實驗性） |
| `--instruction` | 處理指令（實驗性） |
| `--wait` | 等待語義處理完成再返回 |
| `--strict` | 使用嚴格模式 |
| `--ignore-dirs` | 要忽略的目錄名，以逗號分隔 |
| `--include` | 要包含的檔案模式（glob） |
| `--exclude` | 要排除的檔案模式（glob） |
| `--watch-interval` | 定時重新整理間隔，單位為分鐘 |

## 注意事項

- `path` 與 `temp_file_id` 互斥。
- `to` 與 `parent` 互斥。
- `to` 指向已有資源時，會觸發增量更新。
- 對於 `wait=false` 的 Git 倉庫，OpenViking 會驗證倉庫、解析目標 URI、預留 `root_uri` 後立即返回。克隆、解析和收尾在後臺繼續進行。
- 如需直接建立或更新純文本，使用 `ov write`，而不是 `add_resource`。
