---
description: 使用 ov compile 建立命名編譯配置、推進增量基線、配置 Direct 或 OpenSandbox 執行環境，並將資源與會話持續編譯為結構化知識或就地整理記憶。
---

# 上下文編譯

`ov compile` 讀取 OpenViking 中的文件、筆記、網頁或會話歸檔，按指定 Skill 將零散資料編譯為結構化、可檢索、可溯源的產物並寫回 OpenViking；也可以不經過外部 Runtime，直接在程序內就地整理已有記憶。

<CompileOverviewDiagram />

| 編譯路徑 | 執行方式 | 典型產物 | 詳情指南 |
| --- | --- | --- | --- |
| **Skill 知識編譯** | Compile Runtime（VikingBot）+ 命名配置 + 增量基線 | LLM Wiki、知識圖譜、日報、跨庫知識蒸餾 | [知識編譯場景](compile-workflows.md) |
| **團隊經驗編譯** | `GLOBAL` 角色 + `GLOBAL_POLICY.md` 授權 + `context_quotas.json` | 帳號共享團隊經驗（`viking://resources/team-experiences/`） | [團隊經驗編譯](team-experiences.md) |
| **記憶整理（`memory`）** | 服務端程序內一次性就地執行（無需 VikingBot） | `memories/` 去重、合併、拆分與精簡 | [記憶整理](memory-consolidation.md) |

完整 HTTP 介面、定時計劃與任務欄位見[Agent 與 Bot API](../reference/api/agents-and-bot.md) 和[系統與運維 API](../reference/api/system-and-ops.md)。

## 前置條件

- **Skill 編譯模式**：需要已配置 Compile Runtime 的 OpenViking 服務（本地安裝 `openviking[bot]` 並通過 `--with-bot` 啟動，詳見[快速開始](../getting-started/quickstart.md)與 [VikingBot](../agents/vikingbot.md)）。
- **記憶整理模式**：直接在服務端程序內執行，無需啟用 VikingBot。
- **CLI 與連線**：`ov` CLI 已配置連線（`~/.openviking/ovcli.conf` 或 `OPENVIKING_CLI_CONFIG_FILE`）。

## 命名配置與增量執行

通過 `--from`（可重複或逗號分隔）、`--to`（不存在時自動建立）、`--skill` 與可選 `--instruction` / `--args` 建立命名配置，後續按名稱增量觸發或配置定時執行：

```bash
ov compile create --compile-name research-summary \
  --from viking://resources/research \
  --to viking://resources/research-wiki \
  --skill viking://agent/skills/llm-wiki \
  --instruction "面向團隊檢索整理成 Wiki，保留每條結論的完整 viking:// 出處"

ov compile --compile-name research-summary
```

在 `--args` 中設定 `is_full_mode` 為 `true`，可強制本次執行全量編譯。

```bash
ov compile --compile-name research-summary --args '{"is_full_mode":true}'
```

提交後立即返回 `cmp_...` 任務 ID，可查詢狀態、更新配置或取消任務：

```bash
ov task status <cmp_task_id>
ov task cancel <cmp_task_id>
ov compile list
ov compile update research-summary --auto-update true
```

關鍵執行機制：
- **增量基線**：首次執行全量編譯，後續成功執行推進手動與定時共享的增量基線；定時計劃可通過 `ov compile update --update-schedule` 或 `/api/v1/compile/create` 的 `args` 配置。
- **命名規則**：`compile_name` 必填、區分大小寫、在同一帳號的當前使用者內唯一，支援漢字、ASCII 字母、數字、`_` 和 `-`（純 ASCII 最長 64 字元，含漢字最長 32 字元，首字元不能為 `-`）。建立配置時，`compile_name` 中的空格會轉換為下劃線（`_`）並返回規範化後的名稱，同時準備並標記輸出目錄但不立即執行編譯。直接傳 `--from/--to/--skill` 的一次性寫法已棄用，仍執行單次全量編譯。
- **併發修改保護**：`ov compile update` 自動攜帶 `revision`（`expected_revision`），防止併發修改互相覆蓋。
- **圖片來源處理**：圖片源在編譯階段直接複用入庫索引生成的 VLM 摘要（引用仍指向原始圖片 URI）；缺少索引、摘要為空或生成失敗、格式不受支援以及位於 `FILE_ONLY` 名稱空間的圖片會被跳過並記錄到任務告警。
- **Studio 與冪等重試**：Web Studio 提供 `/compile`、`/compile/new` 與 `/compile/tasks/<task_id>`。列表游標由程序內金鑰簽名（重啟失效，跨副本不可複用）。HTTP 重試複用相同 `Idempotency-Key` 與引數（引數變化返回 `409`；完成/取消記錄保留 24 小時，失敗記錄保留 7 天）。更換 Compile 儲存後端或調整 `bot.compile.worker_concurrency` 見[服務端配置](../reference/config/server.md)。

## 管線如何執行 Skill

系統內建 Skill 與使用者自定義 Skill 走完全同一套編譯管線，無需在 `SKILL.md` 中宣告特殊 frontmatter：

- **主題聚類與分片**：當輸入總規模超出單分片預算時，規劃階段僅按主題對原始文件聚類分片，不預設產出目錄、檔名或頁面型別；worker 直接按 Skill 及附帶檔案（如 `references/OKF_CONFIG.yaml`）自行落盤。
- **Map、Shuffle 與 Reduce**：每個分片由獨立 worker 寫出草稿；存在多分片或目標目錄已有內容需要整合時，Shuffle 先按路徑/標題確定性預合併，再按主題歸組跨分片草稿，交給持有完整 Skill 的 Reduce worker 合併。
- **根索引與連結修復**：需要根索引 `index.md` 時，管線在所有階段完成後根據實際產出頁面統一生成（帶子目錄時按目錄分組，平鋪在根目錄時按 `type` 分組），並在釋出前修復層級算錯的相對 Markdown 連結、記錄無法解析的斷鏈告警。
- **通用短代號引用加速**：對 Wiki 目標，所有 Skill 預設均可使用 `[[sN]]` 短代號引用輸入來源；管線在程序內將其展開為完整連結並整理 `## Sources` 節，未使用短代號的頁面原樣透傳。

worker 可以在頁面旁寫一個 `result.json`，管線會把其中 `skipped` 記錄到任務告警裡，且不會發布它。worker 預設沒有 shell；若自定義 Skill 需要執行指令碼，需開啟 `bot.sandbox.allow_compile_exec = true`（Direct 同時保持 `allow_exec = true`）。內建 LLM Wiki Skill 只有在提供 shell 的執行時裡由單個 agent 執行整個編譯時，才會用到 `scripts/write_wiki.py`。

## 常見問題

| 現象 | 排查方向 |
| --- | --- |
| Compile Runtime 不可用 | 確認已安裝 `openviking[bot]` 並啟用 `--with-bot` / Compile Runtime 配置 |
| 找不到來源或 Skill | 檢查 URI 拼寫、讀許可權及前置匯入任務是否已完成 |
| Skill 指令碼無法執行 | 開啟 `bot.sandbox.allow_compile_exec`（Direct 還需開啟 `bot.sandbox.backends.direct.allow_exec`）才會給 worker 提供 `exec` 工具；單個 agent 執行整個編譯時，檢查執行時是否提供 shell |
| 正文缺少引用或遺漏要點 | 檢查讀取記錄，更新配置中的 `--instruction`，明確引用要求。按名稱執行時傳入 `--args '{"is_full_mode":true}'`，重新處理全部來源。 |

## 相關文件

- [知識編譯場景](compile-workflows.md) — LLM Wiki、知識圖譜、日報與跨庫知識蒸餾實操
- [團隊經驗編譯](team-experiences.md) — `GLOBAL` 角色、`GLOBAL_POLICY.md` 與 `context_quotas.json` 全員召回閉環
- [記憶整理](memory-consolidation.md) — 使用 `ov compile memory` 程序內就地整理已有記憶
- [技能管理](skills.md) — 編寫與安裝自定義編譯 Skill
- [Agent 與 Bot API](../reference/api/agents-and-bot.md) — Compile 建立、執行與定時計劃介面
- [服務端配置](../reference/config/server.md) — Compile 儲存、併發與沙箱配置
