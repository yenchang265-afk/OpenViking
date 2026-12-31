# Privacy 憑證

沒有 `ov` 時，只有宿主支援使用已有的密封引用，才能複用它。如果無法查詢或儲存憑證，直接說明。切勿通過讀取 Privacy 檔案來獲取秘密值。

## 查詢並使用欄位

需要欄位引用時，直接執行 `reference`。若不知道目標或欄位名，用 `tree --references` 查詢。如果無法獲得引用，說明情況，不要開啟底層檔案或讀取欄位值。

```sh
ov privacy tree --category credential --references
ov -o json privacy reference credential "$target" "$field"
```

使用 OpenViking 返回的完整 `{{ov_privacy:...}}` 引用。要讓受信任的命令使用欄位而不顯示其值，通過 `--env` 傳入引用。例如，查詢當前通過身份驗證的 GitHub 使用者：

```sh
OPENVIKING_PRIVACY_RUN_STRICT=1 ov privacy run --env GH_TOKEN="$reference" -- gh api user
```

子程序可獲取秘密值，CLI 會遮蔽標準輸出和標準錯誤中與之匹配的值。切勿用 `resolve`、`get`、`version` 或 `activate` 檢視憑證，這些命令可能輸出明文。

如果使用者明確要求檢視某個公開的非敏感值，`ov privacy resolve "$reference"` 僅返回該欄位。只有確定欄位可以安全展示時才執行；不能確定就保留引用。

## 更新指定欄位

使用 `--field` 並提供當前使用者 `credential` 或 `auto` 類別中某個欄位的完整引用。可重複使用 `--field` 合併多個欄位。不要直接傳入秘密值，也不要用裸 URI 作為值。若缺少引用，請使用者私下儲存憑證。

```sh
ov privacy upsert credential "$target" --field "${field:?}=${reference:?}" >/dev/null &&
  ov privacy reference credential "$target" "$field"
```

後續使用目標欄位的引用。服務端複製後可能移除臨時的 `auto` 來源。不要單獨使用 `--values-json` 或 `--values-file` 做區域性更新，因為它們會替換整個目標。不使用引用的寫操作可能輸出已有的秘密值。
