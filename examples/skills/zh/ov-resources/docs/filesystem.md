# 檔案系統操作

OpenViking 為 `viking://resources/` 名稱空間提供類似 Unix 的檔案系統操作。

## 讀取操作

### `ov read`：讀取 L2 全文

```bash
ov read viking://resources/docs/api.md
```

只接受檔案 URI。傳入目錄時返回 `INVALID_ARGUMENT`（400），並附帶結構化欄位 `details.expected="file"` 和 `details.actual="directory"`，便於客戶端改用 `ov ls`。

引數：`uri`（必填）、`offset`（起始行號，從 0 開始）、`limit`（讀取行數，-1 表示全部）。

### `ov abstract`：讀取 L0 摘要（約 100 個 token）

```bash
ov abstract viking://resources/docs/
```

僅適用於目錄。

### `ov overview`：讀取 L1 概覽

```bash
ov overview viking://resources/docs/
```

僅適用於目錄。

### `ov ls`：列出目錄內容

```bash
# 列出目錄條目
ov ls viking://resources/

# 只顯示路徑
ov ls viking://resources/ --simple

# 遞迴列舉
ov ls viking://resources/ --recursive
```

引數：`uri`（必填）、`--simple`、`--recursive`、`--show-all-hidden`、`--node-limit`。

條目欄位：`name`、`size`、`mode`、`modTime`、`isDir`、`uri`、`meta`。

### `ov tree`：檢視目錄樹

```bash
ov tree viking://resources/my-project/
```

引數：`uri`（必填）、`--show-all-hidden`、`--node-limit`、`--level-limit`。

### `ov stat`：檢視檔案或目錄狀態

```bash
ov stat viking://resources/docs/api.md
ov stat viking://resources/docs
```

對於目錄，返回 `count`（估算的條目數）。`isLocked` 表示該路徑上是否持有路徑鎖，或其祖先目錄上是否持有 TreeLock。

## 寫入操作

### `ov write`：更新或建立檔案

```bash
ov write viking://resources/docs/api.md \
  --content "# Updated API\n\nFresh content." \
  --wait
```

寫入模式：
- `replace`（預設）：覆蓋已有檔案；檔案不存在時建立。
- `append`：向已有檔案追加內容；檔案不存在時，使用所給內容建立檔案。
- `create`：僅在檔案不存在時建立；檔案已存在則返回 `409 ALREADY_EXISTS`。

無論採用哪種模式，新建檔案都支援 `.md`、`.txt`、`.json`、`.yaml`、`.yml`、`.toml`、`.py`、`.js` 或 `.ts` 字尾。`--wait` 等待語義和向量更新完成再返回。缺少的父目錄會自動建立。

不能直接寫入自動生成的語義檔案：`.abstract.md` 和 `.overview.md`。

### `ov mkdir`：建立目錄

```bash
ov mkdir viking://resources/new-project/
ov mkdir viking://resources/new-project/ --description "API docs directory"
```

`--description` 會將說明寫入 `.abstract.md` 並加入 L0 向量化佇列。

## 刪除和移動操作

### `ov rm`：刪除檔案或目錄

```bash
# 刪除單個檔案
ov rm viking://resources/docs/old.md

# 遞迴刪除目錄
ov rm viking://resources/old-project/ --recursive
```

`rm` 是冪等操作：URI 格式正確但路徑不存在時，刪除仍然成功。無效的 URI 格式會返回 `INVALID_URI`。遞迴刪除會返回 `estimated_deleted_count`。

### `ov mv`：移動檔案或目錄

```bash
ov mv viking://resources/old-name/ viking://resources/new-name/
```

## 搜尋操作

### `ov grep`：用正規表示式搜尋內容

```bash
ov grep "authentication" --uri viking://resources/ --ignore-case
```

引數：`uri`、`pattern`（必填）、`--ignore-case`、`--exclude-uri`、`--node-limit`、`--level-limit`。

響應中的 `matches` 包含 `uri`、`line` 和 `content`。

### `ov glob`：用 glob 模式匹配檔案

```bash
ov glob "**/*.md" --uri viking://resources/
ov glob "**/*.py" --uri viking://resources/
```

引數：`pattern`（必填）、`--uri`、`--node-limit`。

## WebDAV

OpenViking 在 `/webdav/resources` 提供基本的 WebDAV 介面：

- 只開放資源，不開放記憶、技能或會話。
- `PUT` 只接受 UTF-8 文本。
- 支援的方法：`OPTIONS`、`PROPFIND`、`GET`、`HEAD`、`PUT`、`DELETE`、`MKCOL`、`MOVE`。
- 自動生成的語義檔案和內部檔案不可見。
- `PUT` 不會自動建立父集合；請先使用 `MKCOL`。
- 建立或替換檔案會觸發語義內容生成。
