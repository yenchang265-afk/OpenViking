# 監視任務管理（`ov task watch`）

通過 `ov add-resource --watch-interval` 匯入資源時，可以建立監視任務，讓資源定時重新整理。使用 `ov task watch` 的 CLI 子命令管理這些任務。

## 核心概念

- **建立**：執行 `ov add-resource` 時設定 `watch_interval > 0`，可建立或更新監視任務。
- **繫結目標**：指定 `--to` 時，任務繫結到該 URI；否則繫結到匯入後返回的 `root_uri`。
- **排程**：`WatchScheduler` 每 60 秒檢查一次到期任務。
- **暫停與恢復**：`is_active` 和 `watch_interval` 相互獨立；暫停任務不會丟失重新整理間隔。

## 子命令

### `ov task watch ls`：列出監視任務

```bash
# 只列出啟用的任務
ov task watch ls --active-only

# 列出全部任務，包括已暫停的任務
ov task watch ls
```

### `ov task watch show`：檢視單個任務

```bash
ov task watch show viking://resources/guide.md
ov task watch show <task_id>
```

命令會自動判斷查詢引數的型別：以 `viking://` 開頭時按 URI 查詢，否則按任務 ID 查詢。

### `ov task watch pause`：暫停任務，保留重新整理間隔

```bash
ov task watch pause viking://resources/guide.md
```

將 `is_active=false`，保留 `watch_interval`。

### `ov task watch resume`：恢復已暫停的任務

```bash
ov task watch resume viking://resources/guide.md
```

設定 `is_active=true`。

### `ov task watch update`：更新任務引數

```bash
# 修改重新整理間隔
ov task watch update viking://resources/guide.md --interval 30

# 更新新增原因和處理指令
ov task watch update viking://resources/guide.md \
  --reason "Updated docs" \
  --instruction "Focus on API changes"
```

可更新的選項：`--interval`、`--active` / `--no-active`、`--reason`、`--instruction`。

### `ov task watch trigger`：立即觸發重新整理

```bash
ov task watch trigger viking://resources/guide.md
```

命令立即返回，資源在後臺重新匯入。

### `ov task watch rm`：移除監視任務

```bash
ov task watch rm viking://resources/guide.md
```

## 任務生命週期速查

| 操作 | 命令 |
|---|---|
| 建立或更新 | `ov add-resource <source> --to <uri> --watch-interval <minutes>` |
| 列出任務 | `ov task watch ls [--active-only]` |
| 檢視任務 | `ov task watch show <key>` |
| 暫停 | `ov task watch pause <key>` |
| 恢復 | `ov task watch resume <key>` |
| 調整重新整理間隔 | `ov task watch update <key> --interval <minutes>` |
| 立即觸發 | `ov task watch trigger <key>` |
| 移除 | `ov task watch rm <key>` |
| 通過 add-resource 取消 | `ov add-resource <source> --to <uri> --watch-interval 0` |

`key` 可以是 `viking://` URI 或任務 ID。
