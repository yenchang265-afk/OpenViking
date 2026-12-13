# @openviking/sdk

OpenViking 的輕量級 JavaScript/TypeScript HTTP SDK，面向 Node.js 18+，沒有執行時依賴。

```bash
npm install @openviking/sdk
```

```ts
import { OpenVikingClient } from "@openviking/sdk";

const client = new OpenVikingClient({
  baseUrl: "http://127.0.0.1:1933",
  apiKey: "your-key",
});

const results = await client.search("部署文件", {
  targetUri: "viking://resources",
  limit: 10,
});
```

如需將 OpenViking 日誌與單個業務請求串聯，可從共享 client 派生請求級檢視：

```ts
const requestClient = client.withOptions({
  requestId: businessRequestId,
});

const results = await requestClient.search("部署文件");
```

該檢視會在所有 OpenViking 呼叫中傳送 `X-Request-ID`。它與基礎 client 共享
transport，不修改基礎 client，因此併發請求可以安全使用不同的 ID。
省略 `requestId`，或傳入空串、純空白時，不設定請求級覆蓋，並保留基礎 client
上已配置的 `X-Request-ID`。

SDK 與 Python `openviking-sdk`、Go SDK 使用相同的 HTTP API、身份請求頭、響應信封和錯誤碼，覆蓋資源與技能、MCP Server 與即時上下文、檔案系統與內容、資源關係、檢索、會話、OVPack、快照、任務、Watch、Observer 狀態和租戶管理介面。

Node.js 中存在的本地檔案路徑會自動上傳，目錄會先壓縮後上傳；其他字串會作為 URL 或服務端路徑傳送。

`client.grep(uri, pattern)` 保留每條命中的 `size`，表示解密後完整檔案的位元組數。大小未知時為 `null`，舊版服務可能省略欄位，可據此選擇全文或區域性讀取。

如果只希望入庫並生成向量、不走 VLM 語義理解，可以給 `addResource` 傳 `processingMode: "vectors_only"`。該模式會寫入/同步資源樹並向量化當前檔案，但不會生成或重新整理 `.abstract.md` / `.overview.md`。

```ts
const task = await client.addResource("./docs/guide.md", {
  to: "viking://resources/guide",
  processingMode: "vectors_only",
});
console.log(task.task_id);
```

通過 `client.getTask(task.task_id as string)` 查詢匯入狀態，任務為 `completed` 後再檢索匯入內容。

事件記憶 tags 可設定為 session 預設值、後續更新，也可在單次 commit 時覆蓋。向 `commitSession` 傳 `[]` 表示本次顯式跳過 session 預設 tags。

```ts
await client.createSession({
  sessionId: "s1",
  memoryExtractionConfig: {
    events: { tags: ["team=search", "channel=web"] },
  },
});
await client.createSession({ sessionId: "manual", autoCommitPolicy: null });
await client.updateSessionConfig("s1", {
  autoCommitPolicy: { message_count_threshold: 25 },
  memoryExtractionConfig: {
    events: { tags: ["team=search", "channel=app"] },
  },
});
await client.updateSessionConfig("s1", { autoCommitPolicy: null });
await client.commitSession("s1", {
  keepRecentCount: 0,
  eventTags: ["team=search", "channel=web"],
});
await client.commitSession("s1", { keepRecentCount: 0, eventTags: [] });
```

使用共享臨時儲存的部署可設定 `uploadMode: "shared"`；服務端也接受 `"local"`（預設值）。

## MCP Server 與即時上下文

```ts
await client.addMCP(
  "weather",
  "https://mcp.example.com/api",
  { Authorization: "Bearer token" },
  { targetUri: "viking://agent/tools" },
);
// 工具摘要和索引預設在後臺繼續處理。
// 需要等待完成時，將 { wait: true } 作為第四個引數傳入。
const tools = await client.findMCPTools("當前天氣", 5);
const mounted = await client.mountMCPTool(
  "viking://agent/tools/weather/current.json",
  "viking://resources/arranger/beijing-weather.md",
  "北京天氣",
  {
    description: "北京區域的即時天氣。",
    timeoutSeconds: 60,
    arguments: { city: "Beijing" },
    tags: ["project=weather", "kind=live-context"],
    wait: true,
  },
);
const batchMounted = await client.batchMountMCPTools(
  [
    {
      toolUri: "viking://agent/tools/weather/current.json",
      nodeUri: "viking://resources/arranger/shanghai-weather.md",
      title: "上海天氣",
      arguments: { city: "Shanghai" },
    },
  ],
  { wait: true },
);
await client.batchUnmountMCPTools(
  ["viking://resources/arranger/shanghai-weather.md"],
  { wait: true },
);
const syncResult = await client.syncMCP("weather", {
  targetUri: "viking://agent/tools",
});
console.log(syncResult.changes, syncResult.affected_mounts);
```

客戶端還提供 `removeMCP`、`listMCPs`、`validateMCP`、`getMCP`、
`getMCPStatus`、`invokeMCPTool`、`batchMountMCPTools`、`unmountMCPTool`、
`batchUnmountMCPTools` 和 `listMCPMounts`。

註冊預設寫入 `viking://~/tools`。帳號共享 Server 需傳
`targetUri: "viking://agent/tools"`。`listMCPs` 和 `findMCPTools`
未指定路徑時合併兩個空間，其他名稱型操作預設使用使用者空間。

OVPack 匯出和備份與 Python、Go SDK 契約一致：內容會流式寫入 Node.js 本地檔案，並返回最終檔案路徑。

```ts
const packPath = await client.exportOVPack(
  "viking://resources/docs",
  "./backups",
);
await client.importOVPack(packPath, "viking://resources", {
  onConflict: "overwrite",
  vectorMode: "auto",
});
```

## 釋出

推送 `typescript-sdk@0.1.0` 格式的 tag 會自動釋出對應版本，也可以從 GitHub Actions 手動觸發同一 workflow。首次釋出使用具備 `@openviking` scope 許可權的倉庫 `NPM_TOKEN`；包建立後，需要在 npm 為倉庫 `volcengine/OpenViking` 和 workflow `typescript-sdk-release.yml` 配置 Trusted Publisher，後續釋出即可像 `@openviking/cli` 一樣使用 OIDC。
