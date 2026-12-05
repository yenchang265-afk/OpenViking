# MCP 客戶端

支援 [MCP](https://modelcontextprotocol.io/) Streamable HTTP 的客戶端可直接連線 OpenViking 的 `/mcp` 端點。僅支援 stdio 的客戶端可使用 [Agent Plugins 包](./15-agent-plugins.md)中的代理。

## 快速配置

以下示例適用於接受 `mcpServers` 和自定義請求頭的客戶端。其他客戶端按下方對應說明配置：

```json
{
  "mcpServers": {
    "openviking": {
      "url": "https://your-server.com/mcp",
      "headers": {
        "Authorization": "Bearer your-api-key-here"
      }
    }
  }
}
```

服務執行在 `dev` 模式時無需認證，應僅監聽本機迴環地址。認證模式下，即使從本機訪問也需要憑據。

## 各平臺注意事項

### Claude Code

Claude Code 需要額外指定 `"type": "http"`，通過命令列新增：

```bash
claude mcp add --transport http openviking \
  https://your-server.com/mcp \
  --header "Authorization: Bearer your-api-key-here"
```

加 `--scope user` 使配置全局生效。

> 如果你需要免工具呼叫的自動召回與自動捕獲，請使用 [Claude Code 外掛](./02-claude-code.md)。

### Trae / Cursor

在客戶端的 MCP 配置中新增上述服務 URL 和 API Key。

### ChatGPT

通過開發者模式建立自定義 App，再完成 OAuth 授權，見 [OAuth 指南](../guides/11-oauth.md#chatgpt-codex-plus-enterprise)。

### Codex

Codex 請使用 [Codex 外掛](./04-codex.md)。外掛通過 manifest 提供 stdio MCP 代理，並讓 MCP 與生命週期 hooks 共用同一套憑據配置。

### OpenCode

在 `~/.config/opencode/opencode.json` 中使用 OpenCode 原生 `mcp` 配置：

```json
{
  "mcp": {
    "openviking": {
      "type": "remote",
      "url": "https://your-server.com/mcp",
      "enabled": true,
      "oauth": false,
      "headers": {
        "Authorization": "Bearer your-api-key-here"
      }
    }
  }
}
```

### Claude Desktop / Claude.ai (OAuth)

託管的遠端連接器流程使用 OpenViking 原生 OAuth；在授權頁填寫已有的 OpenViking User/Admin Key。Claude Desktop 的本地 stdio 配置是另一種接入方式。

在服務端啟用 `oauth.enabled` 並配置 HTTPS 後，讓客戶端連線 `https://your-server.com/mcp`，在瀏覽器中完成授權。

HTTPS 配置、部署模板和完整授權流程詳見 [OAuth 2.1 指南](../guides/11-oauth.md) 和 [公網訪問指南](../guides/12-public-access.md)。

## 可用工具

連線後，OpenViking 會提供檢索、記憶、資源、watch 和檔案系統工具。完整工具清單、引數、漸進式檔案上傳和進階配置見 [MCP 整合指南](../guides/06-mcp-integration.md#可用的-mcp-工具)。

## 給模型的使用說明

MCP 工具只有在模型呼叫時才會執行，直連 MCP 時不會自動召回，也不會自動儲存。把下面這段文本加入客戶端的系統提示詞、自定義指令或規則檔案（`AGENTS.md`、`CLAUDE.md`、Cursor rules），模型就會在動手前先召回、在回覆前先儲存。

只在沒有安裝 OpenViking 外掛的客戶端裡使用。[外掛](./01-overview.md)已經會自動召回和儲存，再加這段文本會讓模型重複儲存。載入 [Agent Plugins 包](./15-agent-plugins.md)的客戶端會從其中的 `openviking-memory` 技能得到這些規則。

```markdown
## OpenViking

OpenViking (OV) is this user's context database: memories (profile, preferences, people, past decisions and lessons), resources (documents and team knowledge) and skills, addressed by `viking://` URIs. You reach it only through the OpenViking tools. No plugin runs here: nothing is recalled or saved for you automatically, so ignore any OV skill text saying context is injected or the conversation is captured for you.

Recall
- For a request that may depend on what the user or their team has said, decided or done before (messages, scheduling, reports, people, incidents, team process, project conventions, past decisions), first call OpenViking's `search` with `mode="context"` and the user's message verbatim as `query`. Don't shorten it into keywords: that drops the user's preferences from the results. On the first such request in a conversation, also read `viking://~/memories/profile.md` in the same turn; it says who the user is and who they work with. Use what comes back and follow stored preferences exactly.
- If you need an exact detail (ID, command, error code, number) that the result only summarizes, use OpenViking's `read` on the cited URI or its `grep` for the literal string.
- You can skip OV for a request that clearly stands on its own (arithmetic, general knowledge, small talk).
- If OV has nothing relevant, carry on with the conversation and your other tools; don't present a guess as something remembered. `viking://` URIs are not local paths: open them only with the OpenViking tools.

Save — you are the only thing that saves
- Save first, then answer. Before you write your reply, check: did the user state something that will still matter in a future conversation? If so, call OpenViking's `remember` once with that information in the user's words (who/what/when), even if they didn't ask you to remember: a changed schedule or routine, a preference or rule, a decision, a lesson or pitfall (what went wrong and the fix), a person's role or ID. Then give your complete answer in your final message; never end with only a note that you saved.
- Don't save secrets or credentials, chit-chat, one-off questions or calculations, or drafts you wrote.
- When the user gives you a document, file or link to keep, ingest it with OpenViking's `add_resource` (for a local file, follow the upload instruction it returns).
- If the `ov` CLI is installed, it does what the tools can't, such as export and backup (`ov export`). Check `ov <command> --help` before using a command.
```

這段文本要求服務端 0.4.16 及以上，才有 `search` 的 `mode="context"` 和 `viking://~` 別名。與外掛相比，每次需要召回的請求會多一輪工具往返，因為外掛在模型開始推理前就已完成召回。

## 故障排查

| 現象 | 修復 |
|------|------|
| 連線被拒絕 | 確認 `openviking-server` 正在執行：`curl http://localhost:1933/health` |
| 認證錯誤 | 檢查客戶端是否使用有效的 user/admin key。見 [鑑權指南](../guides/04-authentication.md) |

## 參見

- [整合能力參考](./16-capability-reference.md)
- [MCP 整合指南](../guides/06-mcp-integration.md) — 工具引數、漸進式上傳、`OPENVIKING_PUBLIC_BASE_URL`
- [OAuth 2.1 指南](../guides/11-oauth.md) — 用於 Claude Desktop、Claude.ai、Cursor
- [MCP 規範](https://modelcontextprotocol.io/)
