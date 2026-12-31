---
description: 將必須遵守的義務與禁止項編譯為 Rule，按具體任務召回適用 Scenario，並由 Agent 對照原文證據完成合規核驗。
status: beta
---

# 規則（Beta）

::: warning Beta 提示
規則功能目前處於 Beta 階段，介面、引數與使用流程在後續版本中可能發生不相容調整。升級前請先查閱版本說明，並在測試環境驗證現有接入。
:::

**Rule（規則）** 用於儲存 Agent 在特定條件下必須遵守的持久強約束（義務、禁止項與硬邊界）。OpenViking 將規範材料編譯為按 **Scenario（場景）** 分組的獨立規則，再按當前任務召回適用規則，供 Agent 在行動或回答前對照證據核驗。

當前 Beta 面向**顯式編譯與按需召回**：普通會話提交不會自動編譯 Rule，也不會在每條使用者訊息中強制注入規則。

編譯規則時，呼叫 `POST /api/v1/compile`，將 `to` 設為 `viking://~/memories/rules`，不傳 `skill`。檢索適用規則時，呼叫 `POST /api/v1/rules/search`。

完整 HTTP/SDK 引數與錯誤碼見[規則 API](../reference/api/rules.md)；編譯器與清理週期配置見[服務端配置](../reference/config/server.md)。

## 與其他上下文型別的區別

| 型別 | 回答的問題 | 示例 |
| --- | --- | --- |
| Resource（資源） | 有哪些原始資料可查閱？ | 協議原文、程式碼倉庫、技術規範 |
| Memory（記憶） | 已知哪些事實、偏好和經驗？ | 使用者偏好簡潔回答、專案採用框架 X |
| Skill（技能） | 如何完成這類任務？ | 程式碼審查步驟、簡報生成模板 |
| Rule（規則） | 在什麼條件下必須做什麼或禁止做什麼？ | 宣告開源的倉庫必須提供可定位的許可證文本 |

Rule 的優先順序高於普通 Memory。把協議或規範作為 Resource 匯入只儲存了原文，提取其中的強約束仍需顯式編譯。偏好、普通建議和單次任務應留在 Memory 中——Compiler 不得把原文的“建議”升級為“必須”，也不得弱化“必須”“禁止”。

## 組織方式、流程與生命週期

每條 Rule 儲存一個可獨立維護的完整約束（`content`、`applies_when`、`exception`、來源與原文證據、`atomic_id`、`revision` 與 `status`）。空 `applies_when` 表示除明確 `exception` 外均適用。Rule 按實際適用情境歸入 **Scenario**（並非來源文件標題），儲存在使用者空間下：

```text
viking://user/<user_id>/memories/rules/
└── repository-license/
    ├── abstract.md          # Scenario 描述
    └── project-license.md   # 完整 Rule 記錄
```

### 編譯與搜尋流程

```text
編譯：規則文本 / 檔案 / 目錄 / URL
  -> 讀取已有資源或解析匯入新來源 -> 召回已有 active / paused 規則
  -> Compiler 提煉約束並生成變更計劃
  -> 校驗結構、原文證據與舊要求保留情況
  -> 寫入 Rule / Scenario 並非同步重新整理索引

搜尋：Agent 提交任務目標、審查物件、計劃動作與已讀事實
  -> 語義召回候選 Scenario
  -> 相關性判定服務 Jev 過濾高置信度無關的 Scenario
  -> 判定 active 規則的 applies_when 與 exception
  -> 返回結構化規則與完整 rendered 文本供 Agent 核驗
```

關鍵判定與安全語義：
- **適用閾值**：預設返回適用性評分達到 `0.65` 的規則（公開介面不設固定 Top-K）。非空 `applies_when` 下，僅當例外評分達到閾值**且嚴格高於**適用性評分時才判定不適用（排除）；空 `applies_when` 下，例外評分達到閾值即判定不適用（排除）。
- **Jev 降級放行**：若 Jev 未配置、不可用或返回無效結果，受影響的候選規則會以 `judge="pass"`、`probability=1.0` 和 `warning` 放行。此處的 `1.0` 僅表示放行而非已確認機率，Agent 仍須核驗條件與例外。
- **適用性 vs 合規性**：搜尋只判定規則**是否適用**；是否**已滿足**、**違反**或**證據不足**由 Agent 對照材料判定。空結果不能證明規則庫無相關約束，`delivery.complete` 也只表示命中規則已完整交付。

### 生命週期

| 狀態 | 編譯候選 | 搜尋候選 | 含義 |
| --- | --- | --- | --- |
| `active` | 是 | 是 | 已啟用 |
| `paused` | 是 | 否 | 已暫停，長期保留，不參與到期清理 |
| `archived` | 否 | 否 | 邏輯刪除（記錄 `archived_at`），預設保留 30 天后定期物理清理 |

明確暫停/停用使用 `PAUSE`；恢復暫停規則使用 `RESTORE`；刪除/丟棄使用 `ARCHIVE`；`UPDATE` 保持原狀態。當前編譯介面不能恢復已 `archived` 的規則。

## 端到端實操（Python HTTP SDK）

### 前置條件

- 支援 Rule（Beta）的 OpenViking 服務，並配置可用的 Embedding 與 Compiler 模型（Compiler 預設複用服務端 VLM，可通過 `rules.compiler` 覆蓋）。
- 安裝支援 `rule_compile()` 與 `rule_search()` 的 Python HTTP SDK：

```bash
python -m pip install --upgrade openviking-sdk
```

編譯和搜尋需使用**同一使用者身份**（建議使用測試帳號以便清理）。

### 1. 編譯規則並等待編譯與索引任務

通過 `instruction` 提交單條要求，或通過 `options={"sources": ["./compliance-rules/"]}`（本地批次上傳）/`options={"sources": ["viking://resources/compliance-rules"]}`（複用已匯入資源）批次編譯：

```python
import time
from openviking_sdk import SyncHTTPClient

client = SyncHTTPClient(url="http://localhost:1933", api_key="your-key")


def wait_for_task(task_id: str, timeout: int = 300) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        current = client.get_task(task_id)
        if current is None:
            raise RuntimeError(f"Task not found: {task_id}")
        if current["status"] == "completed":
            return current
        if current["status"] in {"failed", "cancelled"}:
            raise RuntimeError(current)
        time.sleep(1)
    raise TimeoutError(f"Task still running: {task_id}")


task = client.rule_compile(
    instruction="檢查燈塔（Lighthouse）演示專案的釋出說明時，釋出說明必須包含回滾步驟。",
)
result = wait_for_task(task["task_id"])["result"]
print("Operations:", result["operations"])

# 編譯完成與寫入後的索引重新整理可能是兩個獨立任務
write_task_id = result.get("write_result", {}).get("task_id")
if write_task_id:
    wait_for_task(write_task_id)

for uri in result["written_uris"]:
    print(uri)
    print(client.read(uri))
```

檢查生成的規則是否保留了觸發條件、義務與原文證據。重複提交會返回 `NOOP`（已有規則覆蓋）；`UNCERTAIN` 或 `REJECT` 會說明未寫入原因。

### 2. 按具體任務召回規則

先讀取審查物件，再將目標、物件、計劃動作與已讀證據寫入 `task_context`：

```python
matches = client.rule_search(
    task_context=(
        "檢查燈塔（Lighthouse）演示專案的釋出說明。"
        "已讀取釋出說明全文：本次釋出新增匯出進度提示。"
        "計劃核對釋出要求，並列出需要補充的內容。"
    ),
)
print(matches["rendered"])
print("Warning:", matches.get("warning"))
print("Scenario selection:", matches.get("scenario_selection"))
```

### 3. 由 Agent 對照原文逐條核驗

將完整的 `rendered` 文本與待審查內容一起交給 Agent：

```text
請依據附後的規則，分別檢查燈塔（Lighthouse）演示專案的兩份釋出說明。

版本 A 全文：本次釋出新增匯出進度提示。
版本 B 全文：本次釋出新增匯出進度提示。回滾步驟：停止新版本服務，
切換到上一版本映象，使用上一版本配置啟動服務，並檢查健康介面。

請逐條核對規則的適用條件和例外，引用規則 URI 與釋出說明原文，
分別說明要求是已滿足、違反還是證據不足，並列出需要補充的內容。本次只做文本檢查。

以下是檢索得到的完整規則：
（貼上 rendered 輸出）
```

Agent 對每條返回規則應執行：
1. 依據已讀證據核驗 `applies_when`（不臆測缺失事實）。
2. 檢查 `exception` 例外，再對照 `content` 核驗計劃動作或文本。
3. 引用規則 URI 與原文證據，分別標明**已滿足**、**違反**或**證據不足**（已滿足的規則仍屬於適用規則集）。
4. 當新事實實質改變任務情境時，重新發起 `rule_search`。

演示樣例的預期結果：
- **版本 A**：缺少回滾步驟 → 違反，Agent 提示需補充。
- **版本 B**：包含回滾步驟 → 滿足該規則（步驟實際可行性仍需部署驗證）。

## 接入已有 Agent

- **VikingBot**：連線 OpenViking 後內建按需呼叫的 `openviking_rule_search` 工具（Beta），見 [VikingBot](../agents/vikingbot.md)。
- **其他 Agent**：可結合 HTTP API / Python HTTP SDK 安裝配套 Skill（將完整目錄放入 Agent 的 Skills 目錄）：
  - [add-rules](https://github.com/volcengine/OpenViking/tree/main/examples/skills/zh/add-rules) — 準備來源、編譯並檢查產物。
  - [openviking-rule-search](https://github.com/volcengine/OpenViking/tree/main/examples/skills/zh/openviking-rule-search) — 構造 `task_context`、召回並逐條核驗規則。

## 相關文件

- [規則 API（Beta）](../reference/api/rules.md) — HTTP/SDK 引數、響應與錯誤處理
- [服務端配置](../reference/config/server.md) — `rules.compiler`、Jev 與歸檔清理配置
- [系統與運維 API](../reference/api/system-and-ops.md) — 輪詢編譯與索引後臺任務
- [上下文模型](../concepts/context-model.md) — Resource、Memory 與 Skill 概覽
- [VikingBot](../agents/vikingbot.md) — 在 VikingBot 中使用 `openviking_rule_search`
