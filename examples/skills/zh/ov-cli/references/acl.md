# 共享資源許可權

對 `viking://resources/` 下的共享資源，執行 `ov acl get "$uri"`。讀取完整 ACL 需要該資源的 `manage` 許可權，帳號管理員預設擁有此許可權。如果 ACL 未啟用或訪問被拒絕，說明情況並停止操作。區分直接授權、繼承授權和最終生效的許可權。

為使用者或組更改許可權時，使用已確認的 ID，例如 `user:bob` 或 `group:editors`。如果 ID 缺失或指代不明，詢問確切 ID，等使用者答覆後再更改許可權。

按請求選擇以下一種操作：

- **授予或更改一個主體的許可權** — `ov acl grant "$uri" --principal user:bob --level read` 替換 Bob 的直接許可權級別，保留其他條目。如果 Bob 已有 `write` 或 `manage` 許可權，就已滿足讓他讀取的要求。只有明確要求降權時才降低級別。
- **撤銷一項直接授權** — `ov acl revoke "$uri" --principal user:bob`。繼承、組或萬用字元授予的許可權可能仍然有效。
- **更改繼承方式** — `ov acl set "$uri" --acl-mode restricted` 保留直接授權，排除繼承許可權。若要包含父級授權，使用 `inherit`。
- **替換直接授權列表** — `ov acl set "$uri" --entry user:bob=read --entry group:editors=write` 替換整個直接授權列表。只有明確知道所需的完整列表時才使用。
- **重置許可權** — `ov acl rm "$uri"` 清除直接授權並恢復繼承，不刪除資源。

更改後，再次執行 `ov acl get "$uri"` 核對結果。僅有一條直接 `read` 授權並不能證明使用者只有讀取許可權：組、萬用字元或管理員身份可能賦予更高許可權。若不確定使用者是否要求替換授權列表或重置繼承，先問清楚再修改。
