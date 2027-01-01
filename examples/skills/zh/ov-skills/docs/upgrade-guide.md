# 遷移指南：從通用命令切換到 `ov skills`

`ov add-skill` 與 `ov skills add` 是同一命令，接受相同的選項，因此原有指令碼可以繼續使用。

## 通用命令與 `ov skills` 對照

| 場景 | 通用命令 | `ov skills` 命令 |
|---|---|---|
| 從 GitHub tree 安裝 | 執行 `git clone <repo>`，再手動上傳 | `ov skills add https://github.com/anthropics/skills/tree/main/skills/algorithmic-art` |
| 列舉已安裝技能 | `ov ls viking://~/skills` | `ov skills list` |
| 搜尋技能 | 用通用的 `ov find` 搜尋所有上下文 | `ov skills find "video generation"` |
| 檢視技能內容 | `ov read viking://~/skills/video-generate/SKILL.md` | `ov skills show video-generate` |
| 檢視附件 | `ov tree viking://~/skills/video-generate` | `ov skills show video-generate --files` |
| 更新技能 | 手動重新上傳 | `ov skills update video-generate` |
| 刪除技能 | `ov rm viking://~/skills/video-generate --recursive` | `ov skills remove video-generate` |
| 校驗技能格式 | 無專用命令 | `ov skills validate ./skills/my-skill` |

## 主要區別

1. **統一名稱空間**：`ov skills` 操作的是個人技能根目錄 `viking://~/skills` 和帳號共享技能根目錄 `viking://agent/skills`，而非通用資源樹。`list` 和 `find` 覆蓋兩個根目錄；`-p` 可以限定在一個根目錄內操作。
2. **來源跟蹤**：通過 `ov skills add` 安裝的技能會在 `.source.json` 中記錄來源；從 Git 安裝的技能可以用 `ov skills update` 重新整理。
3. **分層檢視**：`ov skills show` 支援 `-L 0/1/2`，分別檢視摘要、概覽或完整內容。
4. **支援 GitHub tree**：可以從 `https://github.com/.../tree/...` URL 直接安裝，無須手動克隆。
5. **清理範圍**：`ov skills remove` 還會刪除技能的隱私配置，而 `ov rm` 只會刪除技能目錄。
