# `ov skills` 常用命令

`list`、`find` 和 `show` 接受 `-p`/`--uri <root>`；`add`、`update` 和 `remove` 接受 `-p`/`--parent-auto-create <root>`。根目錄可以是 `viking://~/skills`（個人）或 `viking://agent/skills`（帳號內共享）。所有命令都接受全域選項 `-o json` 來輸出 JSON。

## 列舉技能

```bash
# 列出已安裝的所有技能（個人和共享根目錄）
ov skills list

# 僅列出帳號內共享的技能
ov skills list -p viking://agent/skills

# 限制條目數（預設 1000）
ov skills list -n 50

# 以 JSON 格式列出
ov skills list -o json
```

## 查詢技能

```bash
# 在已安裝技能中執行語義檢索
ov skills find "video generation"

# 搜尋並只返回摘要（L0）
ov skills find "video generation" --level 0

# 指定結果數量上限（預設 10）和分數閾值
ov skills find "API design" -n 5 --threshold 0.3

# 僅搜尋個人技能
ov skills find "API design" -p viking://~/skills
```

## 新增技能

### 來自本地目錄

```bash
# 新增技能目錄（必須包含 SKILL.md）
ov skills add ./skills/my-skill

# 新增後等待處理完成
ov skills add ./skills/my-skill --wait

# 將技能設為帳號內共享，而非個人私有
ov skills add ./skills/my-skill -p viking://agent/skills

# 列出目錄中可用的技能，但不安裝
ov skills add ./skills --list

# 安裝目錄中的指定技能（--skill 匹配技能目錄名，即 --list 輸出中的 `path`）
ov skills add ./skills --skill my-skill,another-skill --yes

# 安裝目錄中的全部技能
ov skills add ./skills --skill "*" --yes
```

### 來自本地 SKILL.md 檔案

```bash
ov skills add ./skills/my-skill/SKILL.md
```

### 來自 Git 倉庫

```bash
ov skills add https://github.com/org/repo.git
```

### 來自 GitHub tree URL

```bash
# 從 GitHub tree 安裝單個技能
ov skills add https://github.com/anthropics/skills/tree/main/skills/algorithmic-art

# 從技能集合中安裝指定技能
ov skills add https://github.com/anthropics/skills/tree/main/skills --skill brand-guidelines

# 列出 GitHub tree 中可用的技能，但不安裝
ov skills add https://github.com/anthropics/skills/tree/main/skills --list
```

### 來自原始文本

將 SKILL.md 文本本身作為來源，放在 `--` 之後，以免開頭的 `---` 被解析為選項。其他選項均放在 `--` 之前。

```bash
ov skills add --wait -- "$(cat <<'MD'
---
name: my-inline-skill
description: A skill defined inline
---
# My Skill
Skill content here.
MD
)"
```

## 檢視技能

```bash
# 檢視完整技能內容（預設：L0 + L1 + L2）
ov skills show video-generate

# 僅顯示摘要（L0）
ov skills show video-generate --level 0

# 僅顯示概覽（L1）
ov skills show video-generate --level 1

# 僅顯示完整 SKILL.md（L2）
ov skills show video-generate --level 2

# 檢視附件
ov skills show video-generate --files

# 檢視來源資訊
ov skills show video-generate --source

# 組合使用選項
ov skills show video-generate --files --source

# 以 JSON 格式檢視共享副本
ov skills show video-generate -p viking://agent/skills --format json
```

## 更新技能

```bash
# 更新指定技能（要求確認）
ov skills update video-generate

# 不彈出確認提示地更新多個技能
ov skills update video-generate image-generate --yes

# 更新所有已安裝技能（要求確認）
ov skills update

# 不彈出確認提示地更新全部技能
ov skills update --yes

# 等待處理完成
ov skills update video-generate --wait --yes

# 更新共享副本
ov skills update video-generate -p viking://agent/skills --yes
```

### 不同來源的更新行為

| 來源型別 | 更新行為 |
|---|---|
| Git | 重新克隆所記錄的倉庫並重新處理 |
| 本地路徑 / API / 原始文本 | 不會從記錄的來源自動重新整理。指定技能名更新時，互動終端會提示輸入本地路徑或 Git URL；沒有互動終端則失敗。不指定技能名執行 `ov skills update` 時，這些技能會歸入 `skipped` |

## 移除技能

```bash
# 移除指定技能（要求確認）
ov skills remove video-generate

# 不彈出確認提示地移除
ov skills remove video-generate --yes

# 移除共享副本
ov skills remove video-generate -p viking://agent/skills --yes

# 互動選擇（不傳名稱；需要終端）
ov skills remove

# 移除全部技能（破壞性操作，先確認）
ov skills remove --all
```

## 校驗技能

```bash
# 校驗技能目錄
ov skills validate ./skills/my-skill

# 校驗單個 SKILL.md 檔案
ov skills validate ./skills/my-skill/SKILL.md

# 嚴格校驗（名稱與目錄不匹配等警告視為錯誤）
ov skills validate ./skills/my-skill --strict
```

### 校驗規則

| 檢查項 | 嚴格模式 | 普通模式 |
|---|---|---|
| 缺少 `name` | 錯誤 | 錯誤 |
| 缺少 `description` | 錯誤 | 錯誤 |
| YAML 前置後設資料無效 | 錯誤 | 錯誤 |
| 名稱與目錄不匹配 | 錯誤 | 警告 |
| 名稱超過 64 個字元 | 錯誤 | 警告 |
| 名稱含非法字元 | 錯誤 | 警告 |
| 描述超過 1024 個字元 | 錯誤 | 警告 |
| 正文超過 500 行 | 警告 | — |
