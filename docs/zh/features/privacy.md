---
description: 使用 OpenViking 隱私配置管理版本化敏感憑據、在 Skill 與 Session 寫入時自動脫敏為佔位符、安全注入子程序以及掃描修復存量明文。
---

# 隱私脫敏與憑據管理

**隱私配置（Privacy）** 將 API Key、Token 等敏感值從 Skill、Session 與上下文正文中剝離出來：憑據按版本存放在使用者私有的 `viking://~/privacy/{category}/{target_key}/` 空間，正文只保留規範佔位符，需要時按許可權還原或安全注入子程序。

底層匹配引擎與信封加密邊界見[安全與隱私](../concepts/security-and-privacy.md)；完整 HTTP 介面見[隱私配置 API](../reference/api/privacy.md)。

> 隱私脫敏解決的是“正文不落明文、可按版本集中替換”的問題，**不等同於落盤加密**；如需儲存層密文保護，請同時啟用靜態資料加密（見[加密與公網訪問](../operate/security/encryption-and-proxy.md)）。

## 登記與管理版本化憑據

即使自動脫敏處於預設關閉（`mode=off`），也可以隨時使用 `ov privacy` 管理憑據。每次 `upsert` 寫入傳入 `values` 的完整快照並生成新版本：

```bash
# 登記或更新個人憑據（支援 --field / --values-json / --values-file）
ov privacy upsert credential github-prod \
  --field api_key=ghp_example_token_123456 \
  --change-reason "rotate prod PAT"

# 樹形檢視目標與規範引用（不暴露明文）
ov privacy tree --category credential --references
ov privacy reference credential github-prod api_key

# 列出歷史版本並按需回退啟用（僅更新 OpenViking 儲存，不會輪換外部服務金鑰）
ov privacy versions credential github-prod
ov privacy activate credential github-prod 1
```

規範引用格式為 <code v-pre>{{ov_privacy:&lt;owner&gt;:viking://~/privacy/&lt;category&gt;/&lt;target_key&gt;#/values/&lt;field&gt;}}</code>。

## 解析值與安全執行子程序

- **顯式解析單個欄位**（不受 `mode` 和 `restore` 開關限制）：
  ```bash
  ov privacy resolve credential github-prod api_key
  ```
- **注入環境變數執行命令並自動脫敏輸出**：`ov privacy run` 在子程序啟動前解析引用，同時對子程序的 `stdout` / `stderr` 執行脫敏，防止金鑰洩漏到終端或 Agent 對話上下文中（設定 `OPENVIKING_PRIVACY_RUN_STRICT=1` 可禁止命令列引數展開）：
  ```bash
  ov privacy run \
    --env GITHUB_TOKEN='{{ov_privacy:alice:viking://~/privacy/credential/github-prod#/values/api_key}}' \
    -- gh api user
  ```

## 開啟自動脫敏與讀取還原

自動脫敏預設關閉（`mode=off`），讀取還原預設開啟（`restore=true`）。可通過使用者設定或服務端預設配置 `server.user_config_defaults.privacy` 按需開啟：

| `mode` | 自動發現新敏感值 | 匹配已登記敏感值 |
| --- | --- | --- |
| `off`（預設） | 關閉 | 關閉 |
| `registered` | 關閉 | Skill、Session |
| `auto`（推薦） | Skill、Session | Skill、Session |
| `auto_strict` | Skill、Session | Skill、Session、普通檔案寫入、資源匯入與預設讀取 |

- 內建檢測器覆蓋常見雲平臺、模型商、程式碼託管字首 Token、JWT、私鑰與 OpenViking 自身金鑰；無固定格式的密碼或自定義金鑰可登記到 `credential` 或通過 `custom_rules` 補充，特定值可用 `never_mask` 排除。
- 開啟 `restore=true` 後，使用 `raw=true` 讀取 Skill 或 Session 會在返回結果中按當前生效版本還原佔位符（不改寫底層檔案）；指向其他使用者或缺失值的佔位符保持原樣。

## 掃描與修復存量內容

開啟隱私保護後，可掃描已有目錄中是否殘留已登記的敏感明文，並在確認無誤後通過 `--fix` 原地替換為規範佔位符：

```bash
# 僅掃描報告命中位置
ov privacy scan --uri viking://~/memories

# 將無歧義命中自動替換為規範佔位符
ov privacy scan --uri viking://~/memories --fix
```

## 相關文件

- [安全與隱私](../concepts/security-and-privacy.md) — 脫敏匹配引擎、Skill/Session 還原鏈路與靜態資料加密
- [隱私配置 API](../reference/api/privacy.md) — 版本管理、欄位解析、存量掃描與封存介面
- [加密與公網訪問](../operate/security/encryption-and-proxy.md) — 儲存層信封加密與 KMS 配置
- [即時上下文](live-context.md) — MCP Header 與查詢憑據自動提取至 Privacy 空間
