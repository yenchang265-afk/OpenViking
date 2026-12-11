export default {
  platformBots: '{{platform}} bots',
  platformIntegrationHint:
    'Bring Viking answers into everyday team conversations',
  searchBotsPlaceholder: 'Search bots…',
  associatedUser: 'Linked User: {{user}}',
  groupCount: 'Groups',
  questionsLast7Days: 'Questions in 7 days',
  statisticsUnavailable: 'Statistics unavailable',
  botActions: 'Manage {{name}}',
  managementTitle: 'VikingBot management',
  managementHint:
    'Manage account bot channels, application credentials, and platform conversation history.',
  workbenchUnavailable:
    'VikingBot is unavailable. Ask the server administrator to check that it is enabled and configured.',
  operationFailed:
    'The operation could not be completed. Please retry. Details:',
  viewSetup: 'View configuration',
  chooseBotChannel: 'Choose a platform for your bot.',
  searchBots: 'Search bots or runtime users',
  botCount: '{{count}} bots',
  noMatchingBots: 'No bots match your filters.',
  channelFilter: 'Channel',
  addBot: 'Add bot',
  botsHint: 'Manage your bots and filter by channel.',
  connectedBots: 'Connected bots',
  noConnectedBots: 'No bots yet. Select “Add bot” to get started.',
  dingtalk: 'DingTalk',

  runtimeUser: 'Run as user',
  selectUser: 'Select a user',
  runtimeUserHint:
    'Select an ordinary user in this account. The bot uses their resource and memory permissions. Credentials are bound by the server; no API key copying is needed.',
  userUnavailable: 'Credential unavailable',
  noUsers: 'No ordinary users yet. Create a user, then refresh this list.',
  manageUsers: 'Manage users',

  title: 'VikingBot',
  conversations: 'Conversations',
  channels: 'Bots',
  intro:
    'Talk to VikingBot here, or connect it to your team’s messaging platform.',
  newChat: 'New conversation',
  web: 'Web',
  all: 'All',
  search: 'Search conversations',
  empty: 'Start a conversation',
  emptyHint:
    'Ask questions, explore resources, and continue your Web conversations using the current user identity.',
  manageBots: 'Manage bots',
  enable: 'Enable VikingBot to begin',
  enableHint:
    'Ask your administrator to start Business Context Platform with Bot support and configure a conversation model.',
  modelHint: 'VikingBot inherits the root vlm model configuration by default.',
  retry: 'Retry',
  loading: 'Loading…',
  error: 'Something went wrong: {{error}}',
  comingSoon: 'Coming soon',
  adminOnly:
    'Only the server administrator can manage connections and view platform history.',
  webReady:
    'Web conversations use your current Business Context Platform identity.',
  manageHint:
    'Connect an application once, then add its bot to multiple groups.',
  back: 'Back',
  deleteConnection: 'Delete connection',
  deleteConnectionHint:
    'Delete the connection for “{{title}}”? This stops the bot connection and permanently removes its Studio chat history. The platform app and group messages remain unchanged.',
  deleteFailed: 'Deletion failed: {{error}}',
  cancelDelete: 'Cancel',
  deletingConnection: 'Deleting…',
  confirmDeleteConnection: 'Delete',
  continueSetup: 'Continue setup',
  pause: 'Pause',
  resume: 'Resume',
  state: { connected: 'Connected', connecting: 'Connecting', paused: 'Paused' },
  historyHint:
    'Only messages received since this connection was set up are shown. This is not the complete group history.',
  readonly:
    'This conversation comes from a messaging platform. Continue chatting there.',
  unknownSender: 'Group member',
  noHistory: 'No received messages yet',
  earlier: 'Load earlier messages',
  delivery: {
    received: 'Received',
    sent: 'Accepted by platform',
    send_failed: 'Sending failed',
  },
  connectionError: 'Bot service is unavailable. Check the service and retry.',
  lastReceived: 'Last received',
  lastSent: 'Last successful reply',
  telegram: {
    label: 'Telegram',
    add: 'Add Telegram bot',
    summary: 'Allowed users only',
    setupTitle: 'Connect a Telegram bot',
    setupHint:
      'Create a bot with @BotFather, then paste its token here. The bot uses long polling, so no public URL is needed.',
    connectedTitle: 'Telegram bot',
    connectedHint:
      'Open a chat with the bot and send it a message to try it out.',
    close: 'Close',
    token: 'Bot token',
    tokenPlaceholder: '123456789:AA…',
    allowFrom: 'Allowed Telegram users',
    allowFromPlaceholder: '@alice, 123456789',
    allowFromHint:
      'Only these users can talk to the bot. Enter Telegram user IDs or @usernames, separated by commas or new lines. Messages from anyone else are ignored.',
    instructions: 'How to create a Telegram bot',
    step1: 'Open @BotFather in Telegram and send /newbot.',
    step2: 'Choose a display name and a username that ends in “bot”.',
    step3: 'Copy the token BotFather replies with and paste it above.',
    step4:
      'To use the bot in a group, add it to the group. By default Telegram only delivers commands, @mentions and replies to bots.',
    openBotFather: 'Open @BotFather',
    connect: 'Connect',
    connecting: 'Connecting…',
    openChat: 'Open @{{username}} in Telegram',
    allowedUsers: 'Allowed users',
    save: 'Save',
    saving: 'Saving…',
    cancel: 'Cancel',
    rotate: 'Replace token',
    rotateHint:
      'Paste a new token for the same bot, for example after revoking the old one in @BotFather.',
    saveToken: 'Save token',
  },
} as const
