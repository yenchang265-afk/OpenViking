# 支援的技能來源型別

## 本地目錄

目錄根部必須包含 `SKILL.md`，目錄中的所有檔案都會隨包作為附件上傳。CLI 會將目錄打成 ZIP 包後上傳，因此該路徑必須存在於執行 `ov` 的機器上。

```
./my-skill/
  ├── SKILL.md
  ├── helper.py
  └── templates/
      └── template.txt
```

```bash
ov skills add ./my-skill
```

## 本地 SKILL.md 檔案

只提供一個 `SKILL.md` 檔案時，不會包含附件。

```bash
ov skills add ./my-skill/SKILL.md
```

## Git 倉庫 URL

支援以 `https://`、`http://`、`git@`、`ssh://` 或 `git://` 開頭的 URL。服務端會克隆倉庫，並安裝每個含有 `SKILL.md` 的目錄。如果發現多個技能，`ov skills add` 會要求確認；可先用 `--list` 檢視，再用 `--skill` 選擇。

```bash
ov skills add https://github.com/org/skills-repo.git
ov skills add git@github.com:org/skills-repo.git
```

## GitHub tree URL

GitHub tree URL 支援從單一倉庫（monorepo）中單獨安裝指定技能。

### 單個技能的路徑

URL 路徑直接指向某個技能目錄：

```bash
ov skills add https://github.com/anthropics/skills/tree/main/skills/algorithmic-art
```

這會安裝 `algorithmic-art` 技能。

### 從技能集合中選擇

URL 指向包含多個技能的父目錄。`--skill` 匹配技能目錄名（多個名稱用逗號分隔，用 `"*"` 表示全部）：

```bash
ov skills add https://github.com/anthropics/skills/tree/main/skills --skill brand-guidelines
```

### 含斜槓的分支名

只要技能路徑位於 `skills/...` 下，就支援名稱中含 `/` 的分支：

```bash
ov skills add https://github.com/org/repo/tree/feature/new-ui/skills/my-skill
```

### 預覽可用技能

使用 `--list` 檢視來源中有哪些技能，不執行安裝：

```bash
ov skills add https://github.com/anthropics/skills/tree/main/skills --list
```

## 原始文本

可以將 SKILL.md 文本本身作為來源引數：如果輸入既不是現有本地路徑，也不是 Git URL，就會作為 SKILL.md 內容傳送。把文本放在 `--` 之後，避免開頭的 `---` 被解析為選項；其他選項都放在 `--` 之前：

```bash
ov skills add -- "$(cat <<'EOF'
---
name: inline-skill
description: Created inline
---
# Inline Skill
Content here.
EOF
)"
```

## 來源後設資料

安裝技能時，來源會記錄在 `.source.json` 中（隱藏檔案，不出現在 `--files` 的結果中）：

| 來源型別 | 記錄欄位 |
|---|---|
| Git | `type=git`, `source`, `clone_url`, `ref_name`, `subdir`, `skill_name` |
| 本地 | `type=local`、`source`、`path`、`skill_name` |
| API / 原始文本 | `type=api`、`source`（`inline_content` 或 `temp_upload`）、`operation`、`skill_name` |

只有 Git 來源的後設資料能讓 `ov skills update` 自動重新整理技能。本地路徑和原始文本安裝的技能需要重新提供來源，見 `examples/commands.md` 中的“不同來源的更新行為”。
