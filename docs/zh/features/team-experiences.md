---
description: 使用 GLOBAL 角色、使用者級 GLOBAL_POLICY.md 授權邊界、ov compile 增量編譯與系統級 context_quotas.json，將團隊成員的個人經驗安全沉澱並納入全員自動召回。
---

# 團隊經驗編譯

OpenViking 預設將每個成員的經驗記憶嚴格隔離在個人空間（`viking://user/<user_id>/memories/experiences/`）。通過 **`GLOBAL` 角色 + `GLOBAL_POLICY.md` 授權 + `ov compile` + `context_quotas.json`**，團隊可以在不暴露任何個人隱私與原始對話的前提下，把成員沉澱的有效經驗持續編譯為共享知識，並自動接入全員的 Agent 召回：

```text
成員個人空間（受 GLOBAL_POLICY.md 授權控制）
  ├─ viking://user/alice/memories/experiences/   （允許讀取）
  ├─ viking://user/bob/memories/experiences/     （允許讀取）
  └─ privacy/ · sessions/                        （硬性禁止，永不開放）
         │
         ▼  GLOBAL 身份執行 ov compile（增量 / 定時）
帳號共享目錄：viking://resources/team-experiences/
         │
         ▼  管理員配置 viking://system/strategy/search/context_quotas.json
全員 search --mode context 自動召回 team_experiences 桶
```

## 1. 使用者級授權邊界：`GLOBAL_POLICY.md`

跨成員讀取完全受每個使用者根目錄下的 `viking://~/GLOBAL_POLICY.md` 控制（開啟 `user_config_defaults.preset_global_policy` 時初始化自動生成）。檔案採用 YAML Frontmatter 定義機器執行的訪問規則，正文寫明給 Global Agent 的使用邊界：

```markdown
---
type: global-access-policy
schema_version: 1
default: deny
rules:
  - effect: allow
    path: memories/experiences
    recursive: true
  - effect: allow
    path: peers
    recursive: true
---

# 給 Global Agent 的留言

- 可以：整理為團隊經驗，在團隊問答中作為依據
- 不可以：用於績效評估或人事決策；分享到團隊空間以外；用於訓練模型
```

強制安全規則（由服務端與 Rust 策略引擎強制執行）：
- **預設拒絕（Fail-Closed）**：`GLOBAL_POLICY.md` 缺失、格式錯誤或 Schema 版本不受支援時，一律拒絕 `GLOBAL` 訪問該使用者資料。
- **硬性保護目錄**：`privacy/` 與 `sessions/` 屬於受保護根目錄，即使策略檔案出現相關條目也永不允許 `GLOBAL` 讀取。
- **個人完全可控**：成員可隨時編輯自己的 `viking://~/GLOBAL_POLICY.md` 收窄或關閉授權（例如僅保留 `default: deny`）。

## 2. 準備 `GLOBAL` 身份與團隊編譯目錄

`GLOBAL` 是僅由平臺 `ROOT` 建立、輪換和銷燬的帳號級資料面身份（不能與其他角色互轉），專門用於跨使用者讀取獲授權資料並寫入團隊共享產物：

```bash
# 平臺管理員（ROOT）為帳號 acme 建立 GLOBAL 身份並儲存返回的專用 Key
ov --sudo admin register-user acme team-compiler --role global
```

- 如需存放團隊級編譯規範或配置草稿，帳號 `ADMIN` 與 `ROOT` 可直接讀寫 `viking://system/compile/global/...`（按帳號隔離，對普通 `USER` 和 `GLOBAL` 只讀）。
- 團隊管理員提前準備共享輸出目錄（如 `viking://resources/team-experiences`），並按需通過[訪問控制與知識共享](access-control.md)配置可見範圍。

## 3. 用 `GLOBAL` 身份增量編譯團隊經驗

切換到 `GLOBAL` 身份連線後，安裝或指定用於提煉經驗的編譯 Skill（如 `knowledge-distillation`、`llm-wiki` 或自定義團隊經驗 Skill），建立命名編譯配置並開啟增量/定時更新：

```bash
# 切換到 GLOBAL 身份 CLI 連線
ov config switch acme-global

# 建立團隊經驗增量編譯配置，輸出到帳號共享目錄
ov compile create --compile-name team-experiences \
  --from viking://user/alice/memories/experiences,viking://user/bob/memories/experiences \
  --to viking://resources/team-experiences \
  --skill viking://agent/skills/knowledge-distillation \
  --instruction "跨成員提煉可複用的排障經驗、架構約定與最佳實踐，去除個人資訊與未確認討論，保留出處 URI"

# 觸發首次全量編譯（後續執行自動走增量基線）
ov compile --compile-name team-experiences

# 如服務端啟用了定時排程器（compile_api.scheduler_enabled=true），可按日/周自動更新
ov compile update team-experiences \
  --auto-update true \
  --update-schedule '{"frequency":"daily","hour":2,"minute":0}'
```

- 在管理場景中，`GLOBAL` 身份可通過 `args.owner_user_id` 指定配置歸屬（普通使用者傳入會返回 `403`）；帳號 `ADMIN` 可通過 `ov compile list --scope account` 檢視全帳號下的編譯配置。

## 4. 配置 `context_quotas.json` 接入全員自動召回

編譯產物寫入 `viking://resources/team-experiences/` 後，帳號 `ADMIN`（或 `ROOT`）可在 `viking://system/strategy/search/context_quotas.json` 中為 `search --mode context` 宣告自定義配額桶，讓全員每次 Agent 對話都自動召回團隊經驗：

```bash
ov write viking://system/strategy/search/context_quotas.json --content '{
  "default": {
    "events": { "uri": ["viking://~/memories/events"], "limit": 3 },
    "entities": { "uri": ["viking://~/memories/entities"], "limit": 2 },
    "preferences": { "uri": ["viking://~/memories/preferences"], "limit": 1 },
    "experiences": { "uri": ["viking://~/memories/experiences"], "limit": 1 },
    "team_experiences": {
      "uri": ["viking://resources/team-experiences/"],
      "limit": 3,
      "min_score": 0.2
    },
    "resources": { "uri": ["viking://resources/"], "limit": 2 },
    "skills": { "uri": ["viking://~/skills/", "viking://agent/skills/"], "limit": 2 }
  }
}'
```

- 寫入後服務端自動使當前帳號的配額快取失效（預設 TTL 30 秒），全員下次 `search --mode context` 請求立即生效。完整欄位限制與優先順序見[上下文組裝與召回調優](context-assembly.md#system-context-quotas)。

## 相關文件

- [上下文編譯](context-compilation.md) — 命名配置、增量基線、沙箱執行與定時排程
- [知識編譯場景](compile-workflows.md) — LLM Wiki、知識圖譜、日報與知識蒸餾 Skill 用法
- [上下文組裝與召回調優](context-assembly.md) — `context_quotas.json` 規則與 Token 預算配額
- [租戶、使用者與 Peer 隔離](tenancy-and-peers.md) — `ROOT` / `ADMIN` / `USER` / `GLOBAL` 角色邊界
- [記憶與會話](memory-and-sessions.md) — 成員經驗記憶（`experiences`）提取與 Agent Evolution
