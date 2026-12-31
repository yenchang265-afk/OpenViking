# OVPack 匯入、匯出、備份和恢復

OVPack 是用於備份和遷移 OpenViking 資源樹的 `.ovpack` 歸檔格式。這些操作需要 ROOT 或 ADMIN 許可權。

## 匯出（`ov export`）

將指定 URI 下的資源打包為 `.ovpack` 檔案。

```bash
# 匯出資源樹
ov export viking://resources/my-project/ ./exports/my-project.ovpack

# 包含稠密向量快照
ov export viking://resources/my-project/ ./exports/my-project.ovpack --include-vectors
```

ZIP 包將使用者內容存放在 `<root>/files/`，後設資料存放在 `<root>/_ovpack/`：
- `manifest.json`：條目清單，包含 `path`、`size`、`sha256` 和 `content_sha256`。
- `index_records.jsonl`：可遷移的索引標量欄位。
- `dense.f32`：純稠密 float32 向量快照（使用 `--include-vectors` 時生成）。

混合索引不支援匯出向量快照。

## 匯入（`ov import`）

將 `.ovpack` 檔案還原到指定目標位置。

```bash
# 基本匯入
ov import ./exports/my-project.ovpack viking://resources/imported/

# 顯式指定衝突處理策略
ov import ./exports/my-project.ovpack viking://resources/imported/ --on-conflict overwrite

# 要求提供相容的稠密向量快照
ov import ./exports/my-project.ovpack viking://resources/imported/ --vector-mode require
```

衝突處理策略：`fail`（預設）、`overwrite`、`skip`。
向量模式：`auto`（預設）、`recompute`、`require`。

## 備份（`ov backup`）

將所有公共作用域根目錄（`resources`、`user`、`agent`、`session`）備份為僅供恢復使用的 `.ovpack` 檔案。

```bash
ov backup ./backups/openviking.ovpack
ov backup ./backups/openviking.ovpack --include-vectors
```

## 恢復（`ov restore`）

將 `ov backup` 生成的備份包恢復到原公共作用域根目錄。

```bash
ov restore ./backups/openviking.ovpack --on-conflict overwrite
ov restore ./backups/openviking.ovpack --on-conflict overwrite --vector-mode require
```

普通匯入命令不接受備份包。會話檔案會恢復，但不進行向量化。

## 注意事項

- 缺少清單的包會被拒絕。
- 會校驗檔案大小、`sha256` 和 `content_sha256`，以確認內容完整性。
- 匯入時會重新生成執行時欄位（`id`、`uri`、`account_id`、`created_at`、`updated_at`）。
- 頂層作用域包（例如 `viking://resources/`）必須匯入到 `viking://`。
