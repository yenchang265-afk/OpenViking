# @openviking/react

[English](README.md) / 中文

面向 [OpenViking](https://github.com/volcengine/OpenViking) 上下文資料庫的 React 19 業務元件與即用型區塊庫。

## 安裝

```bash
pnpm add react@^19 react-dom@^19 @openviking/react @arco-design/web-react@^2.66.15
```

使用 TypeScript 時一併安裝 `@types/react@^19` 與 `@types/react-dom@^19`，保持 `react` 與 `react-dom` 主版本一致。

在應用入口一次性載入 Arco React 19 介面卡；若宿主尚未引入自定義 Arco 主題包，再引入一份預設 Arco 樣式，隨後按需引入元件或區塊對應的 CSS：

```ts
import '@arco-design/web-react/es/_util/react-19-adapter';
// 僅在宿主尚未載入任何 Arco 主題包時引入；已有自定義 Arco 主題時請省略此行
import '@arco-design/web-react/dist/css/arco.css';
```

> **TypeScript 嚴格模式**：`@openviking/react` 公開的各 `style.css` 子路徑均附帶精確型別宣告，啟用 `noUncheckedSideEffectImports` 時無需編寫通配 CSS 宣告。若專案未啟用 `vite/client`，只需在本地 `.d.ts` 補充 `declare module '@arco-design/web-react/dist/css/arco.css';`。

## 快速開始

### 1. 業務元件（資料由宿主管理）

引入元件及其獨立樣式，併為目錄樹或滾動面板指定容器高度：

```tsx
import { useState } from 'react';
import {
  FileTree,
  toFileTreeRows,
} from '@openviking/react/components/file-tree';
import '@openviking/react/components/file-tree/style.css';

const rows = toFileTreeRows([
  {
    uri: 'viking://resources',
    name: 'resources',
    children: [{ uri: 'viking://resources/intro.md', name: 'intro.md' }],
  },
]);

export function TreeDemo() {
  const [selectedKey, setSelectedKey] = useState<string>();
  return (
    <div style={{ height: 320 }}>
      <FileTree
        rows={rows}
        selectedKey={selectedKey}
        onRowSelect={(row) => setSelectedKey(row.id)}
      />
    </div>
  );
}
```

### 2. 資料驅動區塊（直連 OpenViking API）

用 `OpenVikingProvider` 提供不含 `/api/v1` 的服務地址與憑證：

```tsx
import { OpenVikingProvider } from '@openviking/react/client';
import { FileBrowser } from '@openviking/react/modules/file-browser';
import '@openviking/react/modules/file-browser/style.css';

export function BrowserDemo({ apiKey }: { apiKey: string }) {
  return (
    <OpenVikingProvider baseUrl="https://ov.example.com" apiKey={apiKey}>
      <div style={{ height: 600 }}>
        <FileBrowser />
      </div>
    </OpenVikingProvider>
  );
}
```

### 3. 國際化與暗色模式

- **語言切換**：元件庫內建獨立 i18next 例項（預設 `'zh'`），不會影響宿主自己的 `i18next`。在應用入口或切換語言時呼叫 `@openviking/react/i18n` 匯出的 `initI18n('zh' | 'en')`。
- **暗色模式**：元件讀取 `--ov-ui-color-*` 變數並跟隨 `<html>` 上的 `.dark`。未掛載 `OpenVikingThemeProvider` 時元件庫不會修改 `html` 或 `body`；可使用 `@openviking/react/theme` 匯出的 `OpenVikingThemeProvider` 統一管理 `.dark`，或在宿主自行切換 `<html>` 的 `.dark` 與 `<body>` 的 `arco-theme="dark"`。

```ts
import { initI18n } from '@openviking/react/i18n';

initI18n('zh');
```

## 選型指南

| 使用場景                           | 推薦入口                                                 | 職責邊界                                                        |
| ---------------------------------- | -------------------------------------------------------- | --------------------------------------------------------------- |
| 完整檔案瀏覽、檢索、預覽與內建看板 | `FileBrowser`（`modules/file-browser`）                  | 內建介面拉取、目錄樹、預覽、ACL 許可權管理、Wiki 衝突與經驗看板 |
| 託管式 AI 對話 + 命令列終端        | `Console`（`modules/console`）                           | 支援原生或自定義 `chatOptions.service` 與命令模式               |
| 庫 / 空間 / 使用者作用域切換       | `ScopeCascade`（`modules/scope-cascade`）                | 傳 `loaders` 自動聯動，或傳 `levels` 由宿主受控                 |
| 獨立目錄樹 / 預覽 / 對話 / 命令列  | `FileTree`、`FilePreview`、`VikingBot`、`CommandConsole` | 純檢視業務元件，資料與請求完全由宿主控制                        |
| 窄佈局 URI 路徑摺疊與錯誤態展示    | `MiddleEllipsisPath`、`ErrorContent`                     | 內建無障礙鍵盤支援與詳情摺疊                                    |

## 公開匯出

所有 JavaScript 入口均為 ESM，且不會隱式引入 CSS。請按實際使用的入口引入對應樣式，或引入 `@openviking/react/style.css` 載入整包樣式。

| 匯入路徑                                                 | 匯出內容                                                                                                       | 對應樣式                                                                                  |
| -------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `@openviking/react`                                      | `FileTree`、`CommandConsole`、`AgentConnect`、`VikingBot`、`FileBrowser`、`Console` 及主 `*Props`              | `@openviking/react/style.css`                                                             |
| `@openviking/react/components/file-tree`                 | `FileTree`、`toFileTreeRows`、`FILE_TREE_ROW_ATTRIBUTE` 及行/控制代碼/文案型別                                 | `@openviking/react/components/file-tree/style.css`                                        |
| `@openviking/react/components/file-preview`              | `FilePreview` 及頁籤/操作/編輯/控制代碼型別（內建常見文件格式與 STEP/STP 3D 預覽，其他 CAD/3D 歸宿主擴充套件） | `@openviking/react/components/file-preview/style.css`                                     |
| `@openviking/react/components/viking-bot`                | `VikingBot`、`VikingBotComposer` 及訊息/會話/草稿型別                                                          | `@openviking/react/components/viking-bot/style.css`                                       |
| `@openviking/react/components/viking-bot/interaction`    | `VikingBotInteraction` 獨立確認/澄清表單                                                                       | `@openviking/react/components/viking-bot/interaction/style.css`                           |
| `@openviking/react/components/command-console`           | `CommandConsole` 及記錄/命令目錄/快捷命令型別                                                                  | `@openviking/react/components/command-console/style.css`                                  |
| `@openviking/react/components/agent-connect`             | `AgentConnect`、`AgentConnectTabId`、`AgentConnectItem`、`AgentConnectProps`                                   | `@openviking/react/components/agent-connect/style.css`                                    |
| `@openviking/react/components/error-content`             | `ErrorContent`（`default`、`compact`、`inline`、`inline-card`）                                                | `@openviking/react/components/error-content/style.css`                                    |
| `@openviking/react/components/middle-ellipsis-path`      | `MiddleEllipsisPath`、`MiddleEllipsisPathProps`、`MiddleEllipsisPathTooltipOptions`                            | `@openviking/react/components/middle-ellipsis-path/style.css`                             |
| `@openviking/react/modules/file-browser`                 | `FileBrowser`、`FileBrowserHandle` 及 ACL/導航/插槽/經驗資料來源型別                                           | `@openviking/react/modules/file-browser/style.css`                                        |
| `@openviking/react/modules/file-browser/wiki-metadata`   | Wiki 後設資料輔助方法（`splitWikiMetadata`、`joinWikiBodyAndFooter`、`removeWikiFooterSeparator`）             | —                                                                                         |
| `@openviking/react/modules/console`                      | `Console`、`ConsoleActivationPanel`、`TaskNoticeCenter`、`ConsoleChatService` 與任務/對話輔助函式              | `@openviking/react/modules/console/style.css`（單用啟用卡用 `activation-card/style.css`） |
| `@openviking/react/modules/console/stacked-notification` | `StackedNotification` 共享堆疊通知元件                                                                         | `@openviking/react/modules/console/stacked-notification/style.css`                        |
| `@openviking/react/modules/scope-cascade`                | `ScopeCascade` 及級聯選項/載入器/選擇型別                                                                      | `@openviking/react/modules/scope-cascade/style.css`                                       |
| `@openviking/react/client`                               | `OpenVikingProvider`、`createOvClient`、`OvClientError`、`markRequestErrorReported`                            | —                                                                                         |
| `@openviking/react/i18n`                                 | `initI18n`、`getI18n`                                                                                          | —                                                                                         |
| `@openviking/react/theme`                                | `OpenVikingThemeProvider`、`OpenVikingThemeProviderProps`                                                      | —                                                                                         |
| `@openviking/react/icons`                                | 共享 SVG 圖示元件與 `getFileTypeIcon`                                                                          | —                                                                                         |

也支援按大類引入 `@openviking/react/components/style.css` 或 `@openviking/react/modules/style.css`。

## 介面約定

- **受控配對**：輸入值使用 `value` / `onChange`，選擇態使用 `selectedKey` 配合 `onRowSelect`（`FileTree`）或 `onSelectionChange`（`AgentConnect`），頁籤使用 `activeKey` / `onActiveChange`。
- **插槽分離**：結構性替換（如 `emptyFallback`、`errorFallback`、`rowTrailing`、`toolbar`）統一歸入 `slots`；接收上下文的元件插槽請保持引用穩定。
- **IDE 懸浮示例**：滑鼠懸停在任意公開元件上即可檢視含匯入與樣式的獨立 `@example` TSX 示例。
- **交付狀態保護（`Console`）**：自定義 `chatOptions.service` 在服務端確認收到訊息後呼叫 `onAccepted`；若無法確認是否送達，請丟擲 `code: 'BOT_DELIVERY_UNKNOWN'` 的 `Error`，元件會保留歷史並避免靜默重複傳送。

## 文件

- [快速開始](https://github.com/volcengine/OpenViking/blob/main/frontend/docs/docs/zh/guide/getting-started.mdx)
- [國際化](https://github.com/volcengine/OpenViking/blob/main/frontend/docs/docs/zh/guide/i18n.mdx)
- [業務元件](https://github.com/volcengine/OpenViking/blob/main/frontend/docs/docs/zh/components/index.mdx)
- [區塊](https://github.com/volcengine/OpenViking/blob/main/frontend/docs/docs/zh/modules/index.mdx)
- [請求客戶端](https://github.com/volcengine/OpenViking/blob/main/frontend/packages/react/src/client/README_CN.md)

## 許可證

`@openviking/react` 使用 AGPL-3.0-only 許可證，與 OpenViking 倉庫一致（[LICENSE](https://github.com/volcengine/OpenViking/blob/main/LICENSE)）。適配自 Arco Design（MIT）的基礎控制元件宣告隨包附於 `LICENSE.arco-design`；圖示來源與授權（含 Apache-2.0 檔案型別圖示）見 [`packages/icons`](https://github.com/volcengine/OpenViking/blob/main/frontend/packages/icons/README.md)。
