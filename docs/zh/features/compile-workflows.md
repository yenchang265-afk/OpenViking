---
description: 使用 OpenViking 內建編譯 Skill 將資源與會話編譯為 LLM Wiki、知識圖譜（含視覺化指令碼）、日報與跨庫知識蒸餾結論。
---

# 知識編譯場景

配置好 Compile Runtime 與沙箱後（見[上下文編譯](context-compilation.md)），更換內建或自定義 Skill 即可產出不同形態的結構化知識庫。以下示例中的 `examples/...` 與 `openviking/...` 路徑預設在 [OpenViking 倉庫](https://github.com/volcengine/OpenViking)根目錄執行；視覺化指令碼需要 Python 3（`wiki_graph.py` 另需 `openviking` Python 包）。

| 內建 Skill | 產物形態 | 適用場景 |
| --- | --- | --- |
| **LLM Wiki** | 互相連結的 Markdown 頁面（`entity/`、`concept/`、`method/`…）+ `index.md` | 人與 Agent 均可檢索、溯源的團隊知識庫 |
| **Knowledge Graph** | `entities/*.md` 節點 + `relations.jsonl` 有向邊表 | 按實體型別與關係遍歷的結構化知識圖譜 |
| **日報（Daily Report）** | 每天一頁 `<YYYY-MM-DD>.md` | 從日誌、會話與會議紀要還原每日產出與決策 |
| **知識蒸餾（Knowledge Distillation）** | 按主題組織的 `<topic>/<conclusion>.md`（預設無 `index.md`） | 跨來源提煉高層發現、趨勢與結構性對比 |

## 1. LLM Wiki

將分散資料整理為以 `index.md` 為導航的互聯 Markdown 知識庫。預設生成 `entity` 和 `concept` 頁，也按條件支援 `method`、`comparison`、`analysis` 及 `summary`（僅在指令明確要求時生成）。

- Skill 原始碼：[llm-wiki](https://github.com/volcengine/OpenViking/tree/main/openviking/system_assets/compile/example-skills/llm-wiki)（也可下載獨立 [Wiki Skill v1](/quickstart/llm-wiki-v1.zip) 配合[資源匯入](resources.md)中的燈塔資料體驗，並對照 [Wiki 正文示例](/quickstart/wiki-output-zh-v1.txt)）。
- 配套指令碼 `scripts/write_wiki.py` 要求執行環境中可用 `python3` 與 `ov write`。

```bash
ov add-skill openviking/system_assets/compile/example-skills/llm-wiki -p viking://agent/skills --wait

ov compile create --compile-name research-wiki \
  --from viking://resources/research \
  --to viking://resources/research-wiki \
  --skill viking://agent/skills/llm-wiki \
  --instruction "面向團隊檢索整理成 Wiki，保留完整 viking:// 出處並標明待確認事項"
ov compile --compile-name research-wiki

# 任務完成後檢視產物
ov tree viking://resources/research-wiki
ov read viking://resources/research-wiki/index.md
```

直接連線 OpenViking 生成互動式 HTML 圖譜（支援同時傳入多個 Wiki URI 並排對照）：

```bash
python examples/compile/graph-show/llm-wiki/wiki_graph.py \
  viking://resources/research-wiki \
  -o research-wiki-graph.html --title "研究知識庫"
```

## 2. Knowledge Graph（知識圖譜）

抽取帶型別的 `entities/<entity-id>.md` 節點與 `relations.jsonl` 有向邊，增量重跑時保留既有節點併合並證據：

```json
{"from": "孫悟空", "relation": "member_of", "label": "屬於", "to": "取經隊伍", "evidence": ["viking://resources/source.md"]}
```

- Skill 原始碼：[knowledge-graph](https://github.com/volcengine/OpenViking/tree/main/examples/compile/ov-compile-skills/knowledge-graph)

```bash
ov add-skill examples/compile/ov-compile-skills/knowledge-graph -p viking://agent/skills --wait

ov compile create --compile-name research-graph \
  --from viking://resources/journal \
  --to viking://resources/journal-kg \
  --skill viking://agent/skills/knowledge-graph \
  --instruction "抽取人物、地點、法寶及其關係，構建可遍歷的知識圖譜"
ov compile --compile-name research-graph
```

`knowledge_graph.py` 讀取本地目錄並在渲染前校驗 JSON 格式、實體 ID 與邊端點有效性。先下載 `entities/*.md` 和 `relations.jsonl` 到新目錄（`ov get` 不會覆蓋已有本地檔案），再生成 HTML：

```bash
SRC="viking://resources/journal-kg"
DST="./journal-kg"
mkdir -p "$DST"
ov ls -r -s "$SRC" | while read -r uri; do
  case "$uri" in
    "$SRC"/entities/*.md|"$SRC"/relations.jsonl) ;;
    *) continue ;;
  esac
  rel="${uri#$SRC/}"
  mkdir -p "$DST/$(dirname "$rel")"
  ov get "$uri" "$DST/$rel"
done

python examples/compile/graph-show/knowledge-graph/knowledge_graph.py \
  ./journal-kg -o journal-kg.html --title "西遊知識圖譜"
```

## 3. 日報（Daily Report）

將帶時間戳的日誌、會話、IM 訊息與會議紀要編譯為每天一頁的 `<YYYY-MM-DD>.md`。在 `--instruction` 中寫明**日期（或範圍）、時區、物件與側重點**。

- Skill 原始碼：[daily-report](https://github.com/volcengine/OpenViking/tree/main/openviking/system_assets/compile/example-skills/daily-report)

```bash
ov add-skill openviking/system_assets/compile/example-skills/daily-report -p viking://agent/skills --wait

ov compile create --compile-name daily-report \
  --from viking://resources/work-logs \
  --to viking://resources/daily-report \
  --skill viking://agent/skills/daily-report \
  --instruction "按 Asia/Shanghai 時區生成 2026-08-18 至 2026-08-20 每天一份日報，聚焦工作產出與決策"
ov compile --compile-name daily-report

ov read viking://resources/daily-report/2026-08-20.md
```

## 4. 知識蒸餾（Knowledge Distillation）

跨一個或多個知識庫提煉按主題組織的結論頁（`<topic>/<conclusion>.md`），保留出處與不確定性。預設不生成 `index.md`（除非指令顯式要求）；可用逗號分隔多個 `--from` 做跨庫對比。

- Skill 原始碼：[knowledge-distillation](https://github.com/volcengine/OpenViking/tree/main/openviking/system_assets/compile/example-skills/knowledge-distillation)

```bash
ov add-skill openviking/system_assets/compile/example-skills/knowledge-distillation -p viking://agent/skills --wait

ov compile create --compile-name finance-comparison \
  --from viking://resources/finance-2024,viking://resources/finance-2025 \
  --to viking://resources/finance-insights \
  --skill viking://agent/skills/knowledge-distillation \
  --instruction "對比兩個年度知識庫，找出營收質量、盈利能力和風險的關鍵變化與驅動因素"
ov compile --compile-name finance-comparison

ov tree viking://resources/finance-insights
```

## 相關文件

- [上下文編譯](context-compilation.md) — 命名配置、增量基線、Direct/OpenSandbox 沙箱與排障
- [記憶整理](memory-consolidation.md) — 使用 `ov compile memory` 就地去重合並已有記憶
- [技能管理](skills.md) — 編寫自定義編譯 Skill
- [資源匯入與組織](resources.md) — 準備待編譯的來源目錄
