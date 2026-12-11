# VikingBot

[English](README.md) / 中文

展示宿主提供的會話訊息，並提供輸入區和待確認互動區：傳送、停止、開啟資源等操作通過回撥交給宿主，元件不發起請求。

`VikingBotConfirmation.onCancel` 顯示共用標題欄的關閉控制元件，點選後向宿主上報取消；提交期間關閉控制元件保持停用。

- 公開入口：`@openviking/react/components/viking-bot` 和 `@openviking/react/components/viking-bot/interaction`，樣式 `@openviking/react/components/viking-bot/style.css`
- 元件入口保留 `DEFAULT_LABELS` 相容舊接入；呼叫 `getDefaultLabels()` 讀取當前語言的預設文案。
- 文件：[元件文件](../../../../../docs/docs/zh/components/viking-bot.mdx)
