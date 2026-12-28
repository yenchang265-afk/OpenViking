---
description: 使用帳號（Account）、使用者（User）、角色與 Peer 作用域在多團隊和多協作物件之間隔離資料、會話與記憶。
---

# 租戶、使用者與 Peer 隔離

OpenViking 原生按 **帳號（Account）→ 使用者（User）→ Peer** 三層劃分資料邊界，既支援多團隊共享同一套服務部署，也支援同一使用者在面對不同協作物件或子 Agent 時隔離記憶與資料。

服務端認證模式（API Key、OIDC、LDAP、Trusted）配置見[身份認證配置](../operate/security/authentication.md)；帳號內目錄共享授權見[訪問控制與知識共享](access-control.md)；隔離架構細節見[多租戶與訪問控制](../concepts/multi-tenant-and-access.md)。

## 三層隔離與角色模型

<TenantHierarchyDiagram />

| 概念 | 作用域 | 隔離方式與典型路徑 |
| --- | --- | --- |
| **帳號（Account）** | 團隊或業務租戶 | 嚴格邏輯隔離；不同帳號可使用相同 `viking://resources/...` 路徑而互不可見 |
| **使用者（User）** | 帳號內的資料所有者 | 個人空間位於 `viking://user/<user>/`（別名 `viking://~/`），含 `memories/`、`resources/`、`skills/`、`peers/`、`sessions/` |
| **Peer** | 當前使用者下的穩定協作物件 | 位於 `viking://user/<user>/peers/<peer_id>/`（別名 `viking://~/peers/<peer_id>/`），不建立獨立使用者或憑據 |

| 角色 | 作用範圍 | 許可權 |
| --- | --- | --- |
| `ROOT` | 平臺級 | 帳號生命週期管理與系統運維操作；`api_key` 模式下不可訪問租戶資料 API |
| `ADMIN` | 所屬帳號 | 個人空間、本帳號使用者與使用者組管理、共享區 `viking://resources/` 隱式管理權 |
| `USER` | 所屬帳號 | 個人空間與經 ACL 授權的共享資源 |
| `GLOBAL` | 所屬帳號 | 僅由 `ROOT` 建立、輪換與銷燬的帳號級資料面身份（不可與其他角色互轉） |

## 建立帳號、使用者與使用者組

開啟服務端認證後（見[身份認證配置](../operate/security/authentication.md)），平臺管理員通過 Root Key 建立團隊帳號及首個 `ADMIN`，再由團隊管理員註冊普通成員與使用者組：

```bash
# 平臺管理員（ROOT）建立帳號 acme 與首個管理員 team-admin
ov --sudo admin create-account acme --admin team-admin

# 團隊管理員（ADMIN）註冊普通使用者並建立使用者組
ov admin register-user acme alice --role user
ov admin register-user acme bob --role user
ov admin create-group acme eng
ov admin add-group-member acme eng alice
```

切換不同身份連線後驗證隔離效果：

```bash
ov config switch acme-alice
ov health -o json       # 核對 account_id=acme, user_id=alice, role=user
ov ls viking://~/       # 展開為 viking://user/alice/
```

隔離效果：
- `alice` 無法訪問 `viking://user/bob/...`，也看不到其他帳號（如 `beta`）的 `viking://resources/...`。
- ACL 使用者組成員在服務端按次即時解析到 `RequestContext.group_ids`，增減成員無需重籤 API Key。

## 使用者下的 Peer 作用域隔離

**Peer** 適合在同一使用者空間內區分多個穩定的協作物件（例如群聊中的不同同事、外部客戶或特定評審 Agent）。`peer_id` 應保持為不含 `/` 的穩定單段標識。

### 1. 請求級檢視限定（`actor_peer_id`）

通過 `--actor-peer-id`（或 SDK / HTTP 對應引數）可將本次請求的 Peer 檢視嚴格限定到單個物件：

```bash
ov --actor-peer-id review-agent ls viking://~/peers
ov --actor-peer-id review-agent find "評審建議使用什麼格式？" \
  --uri viking://~/peers/review-agent/resources
```

限定後，該請求訪問 `viking://~/peers/` 下其他 Peer 路徑會被直接拒絕；使用者自身記憶與獲授權的共享資料仍按原許可權可見。

### 2. 訊息級 Peer 記憶提取（`peer_id`）

在會話策略中開啟 `peer` 記憶提取，並在追加訊息時標記 `--peer-id`，即可將對話中的偏好與事實定向沉澱到 `viking://~/peers/<peer_id>/memories/`：

```bash
curl -sS -X POST "$OV_URL/api/v1/sessions" \
  -H "X-API-Key: $ALICE_KEY" \
  -H "Content-Type: application/json" \
  -d '{"session_id":"peer-review-a","auto_commit_policy":null,"memory_policy":{"self":{"enabled":false},"peer":{"enabled":true},"memory_types":["preferences"]}}'

ov session add-message peer-review-a --role user --peer-id review-agent \
  --content "評審建議請按問題、影響、建議三列表格整理。"
ov session commit peer-review-a
```

> **安全邊界**：Peer 用於同一使用者下的邏輯分組與受控檢視。面向外部參與者時，必須由可信後端或閘道器強制注入 `actor_peer_id`——持有完整 User Key 的客戶端可以省略或改寫該引數；如需不可繞過的強隔離，請分配獨立 User。

## 相關文件

- [記憶與會話](memory-and-sessions.md) — User 與 Peer 記憶提取、召回與審計
- [訪問控制與知識共享](access-control.md) — 帳號內共享目錄 ACL 與使用者組授權
- [身份認證配置](../operate/security/authentication.md) — 啟用 API Key、OIDC、LDAP 與 Trusted 模式
- [多租戶與訪問控制](../concepts/multi-tenant-and-access.md) — 身份解析、路徑重寫與繼承模型
- [管理 API](../reference/api/admin.md) — 帳號、使用者、使用者組與金鑰輪換介面
