---
description: 使用 ov compile memory 在 OpenViking 服務端程序內就地對已有記憶執行去重、合併、拆分與精簡，並瞭解寫入邊界與安全保證。
---

# 記憶整理

隨著長期會話積累，`memories/` 下可能出現同一物件的重複條目、分散在不同檔案中的事實或冗餘表達。**`ov compile memory`** 直接在 OpenViking 服務端程序內對**已有記憶**執行就地去重、合併、拆分與精簡——**無需安裝或啟動 VikingBot / Compile Runtime**。

> 與 Skill 編譯不同，`ov compile create` 不支援 `skill="memory"`——記憶整理始終是一次性就地執行，且不接受 `--from`。

## 執行記憶整理

```bash
# 整理當前使用者 memories 根目錄下全部已啟用型別（--to 預設 viking://~/memories）
ov compile memory \
  --instruction "整理已有記憶，保留獨立事實，不要合併不同物件"

# 限定到單個記憶型別目錄（如 entities、preferences）並顯式指出別名
ov compile memory \
  --to viking://user/<user_id>/memories/entities \
  --instruction "阿珍就是陳靜嫻，請合併並保留所有獨立事實"
```

提交後返回後臺任務 ID，通過 `ov task status <task_id>` 輪詢完成狀態。

## 範圍與安全邊界

- **作用範圍**：`--to` 接受 `memories` 根目錄（存在時包含 `profile.md`）或單個記憶型別目錄（如 `.../memories/entities`）。靜態指令 `soul.md`、已停用/未註冊型別以及 `peers/*/memories` 預設不納入；整理 Peer 記憶需顯式將 `--to` 指向該 Peer 的記憶根目錄。
- **嚴格寫入邊界**：所有顯式新建、更新、改名、刪除、替換與顯式連結都必須落在 `--to` 範圍內，越界會在落盤前整批拒絕（為維護引用完整性自動更新相鄰型別的 links/backlinks 仍被允許）。
- **保守合併與事實保留**：不憑空新增事實，僅合併明顯同一身份的物件；模型無法自動推斷的別名應通過 `--instruction` 顯式說明。改名會先寫新 URI、遷移 links/backlinks 再刪除舊 URI（體現在 `adds` + `deletes`）；目標 URI 已存在時報衝突而不靜默覆蓋。
- **依賴原始訊息的型別**：整理過程不讀取原始對話訊息，因此不能新建依賴訊息的記憶型別（含內建 `events`、`trajectories`），但允許在存在合法替代時刪除既有條目。

## 檢查結果與部分成功處理

任務完成後返回每個記憶型別的檔案 URI 變更清單（`adds`、`updates`、`deletes`）、計數、`trace_id` 與 `errors`：

```json
{
  "memory_type": "entities",
  "trace_id": "tr_01abc",
  "adds": [],
  "updates": ["viking://user/xiaomei/memories/entities/person/陳靜嫻.md"],
  "deletes": ["viking://user/xiaomei/memories/entities/person/阿珍.md"],
  "total_adds": 0,
  "total_updates": 1,
  "total_deletes": 1,
  "errors": []
}
```

> 部分成功時任務狀態仍可能標記為 `completed`，失敗項記錄在 `errors` 陣列中——呼叫方和自動化指令碼務必同時檢查 `errors`。

## 相關文件

- [上下文編譯](context-compilation.md) — Skill 編譯機制、命名配置與沙箱環境
- [知識編譯場景](compile-workflows.md) — LLM Wiki、知識圖譜、日報與知識蒸餾
- [記憶與會話](memory-and-sessions.md) — 會話記憶提取、User/Peer 作用域與 `memory_diff.json` 審計
- [快照與版本管理](snapshots.md) — 在大規模整理前提交快照以便比對和回滾
