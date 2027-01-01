# OpenViking example skills / OpenViking 示例技能

Choose [English (`en/`)](en/) or [繁體中文 (`zh/`)](zh/), then select the skill directory you want. Each locale contains a complete package, including its references and scripts. The two translations use the same skill name; install **one locale** for each name, not the parent directory containing both.

從英文或繁體中文目錄選擇具體技能。兩個語言版本的技能名相同，安裝時請選擇一份，不要同時匯入整個雙語目錄。

For example, from the repository root / 例如，在倉庫根目錄執行：

```bash
ov skills validate --strict examples/skills/en/literature-library
ov skills add examples/skills/en/literature-library --wait
# To use Chinese instead / 如需中文，改為：
# ov skills add examples/skills/zh/literature-library --wait
```
