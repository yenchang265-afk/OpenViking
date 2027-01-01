# 常用資源管理命令示例

## 新增資源

```bash
# 本地檔案
ov add-resource ./docs/api.md

# 按過濾條件匯入本地目錄
ov add-resource ./project --include "*.py,*.md" --ignore-dirs "node_modules"

# 從 URL 匯入
ov add-resource https://example.com/guide.md

# 匯入 Git 倉庫並定時重新整理
ov add-resource https://github.com/volcengine/OpenViking \
  --to "viking://resources/repos/OpenViking" \
  --watch-interval 60

# 匯入到指定位置並等待處理完成
ov add-resource ./docs --to "viking://resources/docs/" --wait

# 自動建立父目錄
ov add-resource ./guide.md -p "viking://resources/docs/{calendar:today}"
```

## 瀏覽資源

```bash
# 列出頂層資源
ov ls viking://resources/

# 遞迴列出目錄內容
ov ls viking://resources/my-project/ --recursive

# 按限定深度檢視目錄樹
ov tree viking://resources/my-project/ --level-limit 3

# 只列出路徑
ov ls viking://resources/ --simple

# 檢視檔案狀態
ov stat viking://resources/docs/api.md
```

## 讀取內容

```bash
# 讀取全文
ov read viking://resources/docs/api.md

# 指定讀取的行範圍
ov read viking://resources/docs/api.md --offset 10 --limit 20

# 讀取目錄摘要
ov abstract viking://resources/docs/

# 讀取目錄概覽
ov overview viking://resources/docs/
```

## 寫入內容

```bash
# 替換已有檔案
ov write viking://resources/docs/api.md \
  --content "# Updated\n\nNew content." \
  --wait

# 建立新檔案
ov write viking://resources/docs/new.md \
  --content "# New doc" \
  --mode create

# 向已有檔案追加內容
ov write viking://resources/docs/notes.md \
  --content "\nNew line." \
  --mode append
```

## 管理目錄

```bash
# 建立目錄
ov mkdir viking://resources/new-project/

# 建立目錄並新增說明
ov mkdir viking://resources/new-project/ --description "Project docs"

# 移動目錄
ov mv viking://resources/old-name/ viking://resources/new-name/

# 刪除檔案
ov rm viking://resources/docs/old.md

# 遞迴刪除目錄
ov rm viking://resources/old-project/ --recursive
```

## 按內容或路徑搜尋資源

```bash
# 搜尋檔案內容
ov grep "TODO" --uri viking://resources/ --ignore-case

# 按 glob 模式查詢檔案
ov glob "**/*.md" --uri viking://resources/
ov glob "**/*.py" --uri viking://resources/
```

## 管理監視任務

```bash
# 列出啟用的任務
ov task watch ls --active-only

# 檢視任務詳情
ov task watch show viking://resources/guide.md

# 暫停或恢復
ov task watch pause viking://resources/guide.md
ov task watch resume viking://resources/guide.md

# 調整重新整理間隔
ov task watch update viking://resources/guide.md --interval 30

# 立即觸發重新整理
ov task watch trigger viking://resources/guide.md

# 移除監視任務
ov task watch rm viking://resources/guide.md

# 通過 add-resource 取消監視
ov add-resource https://example.com/guide.md \
  --to "viking://resources/guide.md" \
  --watch-interval 0
```

## OVPack 操作

```bash
# 匯出
ov export viking://resources/my-project/ ./backups/my-project.ovpack

# 匯入
ov import ./backups/my-project.ovpack viking://resources/imported/

# 備份所有公共作用域
ov backup ./backups/openviking.ovpack

# 從備份恢復
ov restore ./backups/openviking.ovpack --on-conflict overwrite
```

## 按語義搜尋資源

```bash
# 在全部上下文中按語義查詢
ov find "how to handle API rate limits"

# 在指定範圍內查詢
ov find "authentication flow" --uri "viking://resources/my-project"

# 按時間過濾
ov find "invoice" --after 7d --time-field created_at

# 只查找 L0 摘要
ov find "overview" --level 0

# 結合會話上下文搜尋
ov search "best practices" --session-id abc123

# 通過意圖分析搜尋
ov search "how to implement OAuth 2.0"

# 組合使用：先搜尋，再讀取概覽和全文
ov find "authentication" --uri "viking://resources/project-A"
ov overview viking://resources/project-A/backend
ov read viking://resources/project-A/backend/auth.md
```
