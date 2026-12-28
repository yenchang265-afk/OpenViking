---
description: "把 OpenViking 接入你的 LangChain 或 LangGraph Agent 作為上下文後端。獨立整合包提供"
---

# LangChain / LangGraph

把 OpenViking 接入你的 LangChain 或 LangGraph Agent 作為上下文後端。獨立整合包提供
retriever、chat history、context wrapper、agent tools、LangGraph store 和 middleware，
統一連線 OpenViking HTTP 服務。

## 安裝

```bash
pip install langchain-openviking                 # LangChain 介面卡
pip install "langchain-openviking[langgraph]"    # LangGraph middleware
```

該整合獨立於 OpenViking server 釋出。從 v0.5.0 之後的下一個服務端版本開始，
舊的 `openviking.integrations.langchain` 名稱空間將移除，不提供相容轉發模組；
v0.5.0 仍保留該路徑。請安裝獨立包，並改用 `langchain_openviking` 匯入，
詳見[升級與遷移說明](../operate/deployment/upgrade.md)。

## 連線

```python
from langchain_openviking import create_openviking_tools

tools = create_openviking_tools(
    url="http://localhost:1933",
    api_key="...",
    profile="agent",
)
```

省略 `url` 時，介面卡會使用 OpenViking CLI 配置中的 HTTP 連線資訊。Embedding 和 VLM
在 OpenViking 側配置，不在你的應用中。

### 非同步應用

Retriever、context wrapper、chat history、session recorder 和 LangGraph
middleware 都支援原生非同步路徑。通過 URL 配置時，介面卡會自動建立非同步 OpenViking HTTP
client：

```python
docs = await retriever.ainvoke("使用者之前做了什麼決定？")
result = await chain.ainvoke(
    {"messages": [...]},
    config={"configurable": {"session_id": "support-thread-1"}},
)
```

非同步介面卡支援兩種 client 模式：

| 配置 | 非同步介面 | 所有權 |
|------|----------|--------|
| `client=` 或 `async_client=` | 原樣返回注入的 client | 呼叫方 |
| `url=`，或省略 | 每個 event loop 一個支援恢復的 HTTP handle | Adapter |

長期執行的應用可以初始化一個由呼叫方管理的非同步 client，並在同一 event loop
內的多個介面卡之間複用：

```python
from openviking_sdk import AsyncHTTPClient
from langchain_openviking import OpenVikingRetriever

client = AsyncHTTPClient(url="http://localhost:1933", api_key="...")
await client.initialize()
try:
    retriever = OpenVikingRetriever(async_client=client)
    docs = await retriever.ainvoke("部署決定")
finally:
    await client.close()
```

注入的非同步 client 會繫結到初始化它的 event loop。不要跨 event loop 共享同一個
注入非同步 client；應為每個 loop 分別建立並管理 client。注入的同步 client 仍可安全地
用於非同步 adapter 方法，因為呼叫會在 worker thread 中執行。

`OpenVikingChatMessageHistory` 提供 `aget_messages()`、`aadd_messages()` 和
`aclear()`；`OpenVikingSessionRecorder` 提供 `arecord()`、`aflush()` 和
`aclose()`。非同步 LangGraph 執行會自動選擇 `awrap_model_call()` 和
`aafter_agent()`。同一 adapter 首次被併發呼叫時，每個 event loop 只會建立一個內部
HTTP client。通過 `with_openviking_context()` 執行的每次 runnable 呼叫都獨立持有
本次寫入所需的 history 快照、peer 身份和召回上下文引用。因此，同一 session 的呼叫
可以併發執行，不會因為
退出時再次讀取即時 history 而丟失訊息；未消費完的 stream 也不會佔用 session 級
lifecycle lock。只有最終的 append-and-commit 步驟會被序列化：async 寫入在每個
event loop 內按 session 序列執行，sync 寫入則會跨執行緒按 session 序列執行。

如果 recorder 已確認部分寫入後任務被取消，`arecord()` 會重新丟擲原始
`asyncio.CancelledError`。可將該異常或外層的 `asyncio.TimeoutError` 傳給
`get_openviking_cancellation_progress()`，在重試前讀取已確認寫入的訊息字首或待
commit 狀態，避免重複寫入。保留原始取消異常也會保留 `asyncio.wait_for()` 和
`asyncio.timeout()` 的標準超時行為。

Adapter 不會關閉呼叫方注入的 client。對於 adapter 自行建立的 client，應按實際使用的元件呼叫
`await retriever.aclose()`、`await assembler.aclose()`、
`await middleware.aclose()`、`await history.aclose()` 或
`await recorder.aclose()`。如果 async 操作完成後誤呼叫同步
`recorder.close()`，該方法會丟擲異常並保持 recorder 可用，以便後續
`await recorder.aclose()` 仍能釋放全部資源。
如果條件允許，應在關閉 event loop 前關閉 HTTP-backed adapter；原始 loop 已結束後的
清理屬於 best-effort。

`with_openviking_context()` 返回 `OpenVikingContextRunnable`。它兼容 LangChain 的
`RunnableWithMessageHistory`，並負責管理其建立的 context 和 recording adapter。
它會在多次呼叫之間複用按 event loop 隔離的 client，同時繼續隔離每次呼叫的 history、
peer 身份和召回引用。推薦使用託管生命週期：

```python
async with with_openviking_context(runnable, url="http://localhost:1933") as chain:
    result = await chain.ainvoke(
        {"messages": [...]},
        config={"configurable": {"session_id": "support-thread-1"}},
    )
```

同步呼叫使用 `with ...`，也可以顯式呼叫 `close()` 或 `await aclose()`。不要在正在執行的
event loop 中呼叫 `close()`，此時應使用 `aclose()`。注入的 client 仍由呼叫方管理。

LCEL 組合會返回普通的 `RunnableSequence`，不會暴露 OpenViking 的 close 方法。應保留
託管 wrapper，並在其生命週期內完成組合：

```python
async with with_openviking_context(runnable, url="http://localhost:1933") as managed:
    chain = managed | another_step
    result = await chain.ainvoke(...)
```

## Peer 身份

傳入 `actor_peer_id` 可以在檔案系統和檢索操作中過濾當前使用者的 peer 集合。session message capture 仍可使用 `peer_id` 表達每條訊息的說話人歸屬。

```python
retriever = OpenVikingRetriever(
    url="http://localhost:1933",
    actor_peer_id="assistant-a",
)

chain = with_openviking_context(
    runnable,
    session_id="support-thread-1",
    actor_peer_id="assistant-a",
)
```

動態執行時，`with_openviking_context()` 預設仍會讀取 `config["configurable"]["peer_id"]`，用於 captured message 的歸屬：

```python
chain.invoke(
    {"messages": [...]},
    config={"configurable": {"session_id": "support-thread-1", "peer_id": "assistant-a"}},
)
```

### 併發 Agent 的執行時 Actor Peer

`OpenVikingContextMiddleware` 可以在複用繫結憑證的 HTTP client 時，從每次
LangGraph 執行中解析當前 actor peer：

```python
from langchain_openviking import OpenVikingContextMiddleware


def resolve_actor_peer(_state, runtime):
    context = runtime.context or {}
    return context.get("actor_peer_id")


middleware = OpenVikingContextMiddleware(
    url="http://localhost:1933",
    api_key="user-api-key",
    actor_peer_resolver=resolve_actor_peer,
)
```

解析出的 actor peer 會作用於召回和捕獲期間發出的 OpenViking HTTP 請求。併發執行
互相隔離，middleware 的捕獲進度也會按 actor peer、session 和 message peer 共同
隔離。OpenViking 的 Session 介面仍然以 user 為作用域，不會使用 actor-peer header
標記訊息歸屬；如果捕獲的訊息也需要歸屬於同一個邏輯 peer，應同時設定
`peer_id_resolver`。擁有獨立歷史的不同 peer 也應解析為不同的 session ID。未傳入
`actor_peer_resolver` 時，現有固定 client 行為保持不變。

該 resolver 不能改變 OpenViking account 或 user；這些身份繼續由 API Key 或 OAuth
憑證決定。因此，多使用者應用必須先選擇繫結對應使用者憑證的 client，再呼叫 middleware。
Actor peer 只能從已經認證、由服務端控制的 runtime 欄位中解析；不要信任 model state
或客戶端可控的 configurable 值。執行時 actor-peer 解析僅支援 HTTP-backed
middleware。注入的自定義 client 必須設定
`supports_request_actor_peer = True`，並遵循 `openviking_sdk` 的 actor-peer
作用域。在已有環境中啟用該能力前，應同時升級 `openviking-sdk` 和 `openviking`。

## 選哪個介面卡？

| 我想… | 用這個 |
|-------|--------|
| 為 RAG 檢索相關上下文 | `OpenVikingRetriever` |
| 包裝 runnable，自動召回 + 捕獲 + 按策略 commit | `with_openviking_context()` |
| 給 agent 暴露顯式記憶工具 | `create_openviking_tools()` |
| 儲存跨執行緒的持久化狀態 | `OpenVikingStore` |
| 在 LangGraph 中以 middleware 注入上下文 | `OpenVikingContextMiddleware` |
| 用 OpenViking 儲存 LangChain 聊天記錄 | `OpenVikingChatMessageHistory` |
| 在自定義生命週期中記錄呼叫方選定的 LangChain 訊息 | `OpenVikingSessionRecorder` |

## 快速示例

### Retriever

```python
from langchain_openviking import OpenVikingRetriever

retriever = OpenVikingRetriever(url="http://localhost:1933", api_key="...")
docs = retriever.invoke("使用者之前對部署方案做了什麼決定？")
```

### Context backend

```python
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableLambda
from langchain_openviking import with_openviking_context

with with_openviking_context(
    RunnableLambda(lambda msgs: AIMessage(content="...")),
    url="http://localhost:1933",
    api_key="...",
) as chain:
    result = chain.invoke(
        [HumanMessage(content="Remember that I prefer short answers")],
        config={"configurable": {"session_id": "support-thread-1"}},
    )
```

### Agent tools

```python
from langchain_openviking import create_openviking_tools

tools = create_openviking_tools(url="http://localhost:1933", profile="agent")
# 包括：viking_find, viking_search, viking_browse, viking_read,
#       viking_grep, viking_store, viking_add_resource 等
```

### LangGraph store

```python
from langchain_openviking import OpenVikingStore

store = OpenVikingStore(url="http://localhost:1933", api_key="...")
store.put(("users", "ada"), "preferences", {"color": "azure"})
items = store.search(("users",), query="azure", limit=3)
store.put(("users", "ada"), "preferences", None)  # 值為 None 表示刪除該條目
store.close()
```

同步使用後呼叫 `close()`，非同步使用後呼叫 `await store.aclose()`；也可使用
`with OpenVikingStore(...) as store` 或 `async with` 自動清理。
清理僅釋放 Store 內部建立的客戶端，注入的客戶端仍由呼叫方管理。
關閉未使用的 Store 不會建立客戶端，關閉後不可複用。
清理會等待正在執行的後端請求結束，再釋放內部建立的客戶端。
非同步程式碼應使用 `aclose()`，避免等待過程阻塞事件迴圈。
在 Store 後端呼叫內部呼叫 `close()` 或 `aclose()` 會丟擲 `RuntimeError`；
繼承該活動呼叫上下文的回呼或任務也受此約束。被拒絕的關閉嘗試會保持 Store 未關閉，
應在原呼叫完成後再關閉。

按 LangGraph `BaseStore` 約定，傳入 `None` 作為值表示刪除該條目，等價於 `delete()`。
刪除不存在的鍵不會產生任何影響。

`put()` 會在修改記錄前校驗名稱空間。其他刪除錯誤會向呼叫方丟擲。
記錄和搜尋索引檔案分別刪除；如果只完成其中一步，請解決報告的錯誤後重試，以完成清理。

讀取記錄時，僅記錄不存在才返回 `None`；許可權、後端和 JSON 解析錯誤會向呼叫方丟擲，
`put()` 不會在讀取失敗後覆蓋記錄。
索引建立僅在明確返回目標已存在時改用替換寫入；其他索引寫入錯誤向呼叫方傳播。
JSON 記錄先於索引投影寫入，因此投影失敗時儲存值可能已更新；兩次寫入不是事務操作。

`list_namespaces(prefix=("users", "*"))` 中的每個 `*` 匹配一層名稱空間，
也適用於 `viking://~/peers/support/memories/langgraph_store` 這樣的 peer 主目錄別名。

`search()` 支援 `filter={"metadata": {"color": "blue"}}` 這樣的巢狀 JSON 篩選。
篩選中的 `eq`、`ne`、`gt`、`gte`、`lt`、`lte` 和 `in` 在所有巢狀層級均為保留的運算子別名。
使用 `index=["items[*].text"]` 可以只索引陣列中的指定欄位，同時保留完整的儲存值。
已有條目的索引會在再次寫入該條目時更新。

空欄位列表（`index=[]`）與 `index=False` 一樣移除索引投影，構造時的預設值也遵循此規則；
完整值仍可通過 `get()` 和非語義搜尋讀取。

### LangGraph middleware

```python
from langchain_openviking import OpenVikingContextMiddleware

middleware = OpenVikingContextMiddleware(
    url="http://localhost:1933",
    api_key="...",
    capture_on_after_agent=True,
)
```

中介軟體會將召回上下文新增到當前使用者訊息的副本中，再傳送給模型；系統指令和已儲存的
對話訊息保持不變。同一輪工具呼叫複用召回結果，新的使用者訊息會重新召回。

使用 LangGraph checkpointer 時，中介軟體會在內部圖狀態中儲存完整召回文本，供後續輪次或
重啟後隨原訊息重放，從而保留一致的提示詞字首，便於模型服務複用快取。實際快取命中取決於
模型服務。每個 session/peer 範圍最多保留 500 條記錄，並遵循應用的 checkpoint 保留策略。
尚未寫入 OpenViking 的結構化上下文引用也會儲存到 checkpoint，直到對應的助手訊息被確認寫入，
因此工具呼叫中斷後恢復時仍能保留召回來源。

### Session recorder

當應用已經自行管理會話生命週期，只需要複用 OpenViking 持久化能力時，可使用 recorder：

```python
from langchain_openviking import (
    OpenVikingPartialWriteError,
    OpenVikingSessionRecorder,
)

recorder = OpenVikingSessionRecorder(url="http://localhost:1933", api_key="...")
try:
    recorder.record("support-thread-1", messages, peer_id="assistant-a")
except OpenVikingPartialWriteError as exc:
    recorder.record(
        "support-thread-1",
        messages[exc.input_messages_consumed :],
        peer_id="assistant-a",
    )
recorder.flush("support-thread-1")
recorder.close()
```

向 `record()` 或 `arecord()` 傳入 `commit_policy=` 可僅覆蓋本次呼叫的策略，
不改變 recorder 的預設值。`None` 使用預設策略；`OpenVikingCommitPolicy(mode="never")`
禁止本次寫入後的新 commit，但仍會重試之前失敗的 commit。`history.clear()` 和 `aclear()`
會在刪除或重建失敗時丟擲異常；重建失敗時舊 session 已被刪除，待確認的上下文引用不會被確認。

`record()` 只寫入呼叫方傳入的訊息；它會過濾框架控制訊息、按服務端限制分批寫入，並應用已配置的
commit 策略。如果後續批次或寫入後的 commit 失敗，`OpenVikingPartialWriteError` 會報告已經
確認寫入的輸入字首，呼叫方可僅重試尚未寫入的字尾；空字尾會安全地重試待完成的 commit。
傳入 `context_parts` 時，僅在 `exc.context_attached` 為 false 時重傳。`flush()` 僅在 session
存在待提交內容時強制 commit。`close()` 後 recorder 不可複用；由呼叫方注入的 client
仍歸呼叫方管理。

非同步生命週期使用對應的 `await recorder.arecord(...)`、
`await recorder.aflush(...)` 和 `await recorder.aclose()`。不要用
`recorder.close()` 結束非同步生命週期。

## 執行示例

倉庫內提供了可直接執行的最小示例，使用記憶體測試客戶端，無需模型憑證：

```bash
uv run --project integrations/frameworks/langchain --extra langgraph python integrations/frameworks/langchain/examples/langchain/rag/quick_app.py
uv run --project integrations/frameworks/langchain --extra langgraph python integrations/frameworks/langchain/examples/langchain/context-backend/quick_app.py
uv run --project integrations/frameworks/langchain --extra langgraph python integrations/frameworks/langchain/examples/langchain/message-history/quick_app.py
uv run --project integrations/frameworks/langchain --extra langgraph python integrations/frameworks/langchain/examples/langgraph/agent/quick_app.py
uv run --project integrations/frameworks/langchain --extra langgraph python integrations/frameworks/langchain/examples/langgraph/middleware/quick_app.py
```

連線真實 OpenViking 服務和 OpenAI 相容模型的示例見 [live LangGraph app](https://github.com/volcengine/OpenViking/blob/main/integrations/frameworks/langchain/examples/langgraph/agent/live_app.py)。

## 參見

- [整合能力參考](plugin-development.md)
- [integrations/frameworks/langchain/examples/](https://github.com/volcengine/OpenViking/tree/main/integrations/frameworks/langchain/examples) — 上面所有示例的完整原始碼
- [MCP 客戶端](mcp.md) — 非 SDK 方式的 MCP 整合
