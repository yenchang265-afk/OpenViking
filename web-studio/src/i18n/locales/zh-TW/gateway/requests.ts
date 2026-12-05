const requests = {
  cost: {
    label: '估算費用',
    estimate: '估算 {{value}}',
    partial: '部分',
    partialHint: '部分呼叫缺少價格或用量；估算僅包含已計價的用量。',
    includesSummary: '含壓縮摘要呼叫。',
    unavailable: '無法估算：缺少價格或用量，或呼叫使用訂閱帳號。',
  },
  description:
    '經過閘道器的模型請求，以及每次請求中記憶的處理情況。這裡只記錄後設資料，不儲存提示詞、回覆或記憶內容。',
  filters: {
    label: '顯示',
    all: '全部',
    messages: '新訊息',
    tools: '工具步驟',
    issues: '異常',
    kind: '請求型別',
    allKinds: '全部型別',
    search: '搜尋模型、對話或金鑰',
    clear: '清除篩選',
  },
  scope: '篩選和搜尋只覆蓋最近 {{count}} 條記錄。',
  refreshFailed: '列表重新整理失敗：{{message}}',
  loadFailed: '無法載入請求日誌',
  empty: {
    title: '還沒有請求',
    description: '客戶端通過閘道器發出模型請求後，記錄會顯示在這裡。',
    action: '接入客戶端',
  },
  noMatch: {
    title: '沒有匹配的請求',
    description: '換個篩選條件或搜尋詞試試。',
  },
  pagination: {
    summary: '共 {{total}} 條，第 {{page}} / {{pageCount}} 頁',
  },
  table: {
    time: '時間',
    type: '型別',
    model: '模型',
    status: '狀態',
    tokens: 'Token',
    memory: '記憶',
    saving: '儲存',
    issue: '異常',
    details: '詳情',
  },
  tokens: {
    input: '輸入 {{value}}',
    cached: '快取 {{value}}',
    output: '輸出 {{value}}',
  },
  memory: {
    recalled_one: '補充了 {{count}} 條記憶，用時 {{duration}}',
    recalled_other: '補充了 {{count}} 條記憶，用時 {{duration}}',
    replayed_one: '此前 {{count}} 條訊息補充的記憶仍保留在歷史中',
    replayed_other: '此前 {{count}} 條訊息補充的記憶仍保留在歷史中',
    recallFailed: '召回失敗',
  },
  failover: {
    badge: '已轉移',
    from: '轉移自',
    transition: '從 {{name}}（{{reason}}）轉移',
    reasons: {
      upstream_unreachable: '連線失敗',
      upstream_disconnected: '連線斷開',
    },
  },
  sealing: {
    label: '金鑰封存',
    badgeSealed: '已封存 {{value}}',
    badgeEnrolled: '新登記 {{value}}',
    badgeUnsealed: '已啟封 {{value}}',
    sealed_one: '封存 {{value}} 段文本',
    sealed_other: '封存 {{value}} 段文本',
    enrolled_one: '新登記 {{value}} 個值',
    enrolled_other: '新登記 {{value}} 個值',
    unsealed_one: '啟封 {{value}} 個引用',
    unsealed_other: '啟封 {{value}} 個引用',
    nothing: '已開啟，本次請求沒有封存任何內容',
    calls_one: '呼叫封存介面 {{value}} 次',
    calls_other: '呼叫封存介面 {{value}} 次',
    cacheHits_one: '快取命中 {{value}} 次',
    cacheHits_other: '快取命中 {{value}} 次',
    time: '封存耗時 {{duration}}',
    failures: {
      secret_seal_failed: {
        label: '封存失敗',
        happened:
          '已開啟封存金鑰，但這個請求沒能封存：Business Context Platform 低於 0.5.7 或不可達，或者封存呼叫失敗、超時，或需要登記超過 1024 個新值。閘道器以 HTTP 503 拒絕了請求，未封存的內容沒有發給模型。',
        streamed:
          '回覆已經開始流式輸出時，為 Business Context Platform 工具發起的後續模型呼叫沒能封存：Business Context Platform 不可達，或者封存呼叫失敗、超時，或需要登記超過 1024 個新值。流以錯誤事件結束，狀態碼仍是上游返回的。這次後續呼叫沒有發給模型。',
        action:
          '升級 Business Context Platform 或恢復與它的連線，或者減少單個請求的內容；也可以在上下文配置中關閉封存金鑰。',
      },
      secret_seal_invalid_request: {
        label: '無法封存',
        happened:
          '已開啟封存金鑰，但這個請求本身無法封存：某段文本過大，請求體經過壓縮或無法解析，或者工具呼叫無法啟封（在閘道器不認識的介面上帶工具定義、使用舊版 functions，或帶 background: true 的 Responses 請求）。閘道器以 HTTP 400 拒絕了請求，未封存的內容沒有發給模型。',
        streamed:
          '回覆已經開始流式輸出時，為 Business Context Platform 工具發起的後續模型呼叫無法封存：其中某段文本（例如工具結果）過大。流以錯誤事件結束，狀態碼仍是上游返回的。這次後續呼叫沒有發給模型。',
        action:
          '減少單個請求的內容，傳送未壓縮的合法 JSON，在支援的介面上使用 tools 且不帶 background；也可以在上下文配置中關閉封存金鑰。',
      },
      secret_unseal_failed: {
        label: '啟封失敗',
        happened:
          '回覆中工具呼叫裡的引用無法解析，或者回復無法讀取，客戶端收到的是 HTTP 502，而不是工具呼叫。',
        streamed:
          '回覆已經開始流式輸出時，其中的工具呼叫無法啟封，所以流以錯誤事件結束，沒有交出工具呼叫；狀態碼仍是上游返回的。',
        action: '檢查 Business Context Platform 是否可達，或者在上下文配置中關閉封存金鑰。',
      },
    },
  },
  details: {
    show: '展開詳情',
    hide: '收起詳情',
    time: '時間',
    requestId: '請求 ID',
    copyRequestId: '複製請求 ID',
    conversation: '對話',
    copyConversation: '複製對話 ID',
    anonymous: '客戶端沒有傳送對話 ID，閘道器根據歷史訊息識別這段對話。',
    protocol: '協議',
    upstream: '上游',
    upstreamDeleted: '已刪除的上游',
    key: '閘道器金鑰',
    keyRevoked: '已吊銷的金鑰',
    duration: '耗時',
    durationHint: '從把請求發給模型到回覆結束',
    tokens: 'Token',
    tokenLine:
      '輸入 {{input}} · 快取命中 {{cached}} · 快取寫入 {{cacheWrite}} · 輸出 {{output}}',
    noUsage: '上游沒有返回 Token 用量',
    firstCall: '首次模型呼叫',
    toolCalls_one:
      '使用 Business Context Platform 工具之後的呼叫（{{count}} 次）',
    toolCalls_other:
      '使用 Business Context Platform 工具之後的呼叫（{{count}} 次）',
    cache: '提示詞快取',
    cacheEligible: '長度足夠，可以快取（至少 {{min}} Token）',
    cacheIneligible: '長度不足，無法快取（需要 {{min}} Token）',
    recall: '召回',
    recallResult_one: '{{count}} 條，用時 {{duration}}',
    recallResult_other: '{{count}} 條，用時 {{duration}}',
    context: '上下文視窗',
    contextUsage: '約 {{tokens}} / {{window}} Token（{{percent}}）',
    compactionApplied: '傳送時較早的歷史已被替換',
    compactionWritten: '生成了約 {{tokens}} Token 的摘要，用時 {{duration}}',
    compactionFailed: '壓縮失敗（{{reason}}），已傳送完整歷史',
    compactionBackoff: '最近壓縮失敗，這次跳過壓縮，沒有生成新摘要',
    compactionStillOver: '摘要已保留，但用量仍達到壓縮時機（{{reason}}）',
    window: '第 {{number}} 個視窗，由模型管理',
    windowReset: '模型開啟了新視窗',
    saving: '儲存到 Business Context Platform',
    savedMessages_one: '寫入了 {{count}} 條訊息',
    savedMessages_other: '寫入了 {{count}} 條訊息',
    openvikingSession: 'Business Context Platform 工作階段',
    copyOpenvikingSession: '複製 Business Context Platform 工作階段 ID',
    tools: 'Business Context Platform 工具',
    toolsSkipped: '未提供：{{reason}}',
    toolRounds:
      '輪數 {{rounds}} · 額外模型呼叫 {{calls}} 次 · 約增加 {{tokens}} Token',
    contextOverride: 'X-OpenViking-Context 中傳入的配置項',
    whatHappened: '發生了什麼',
    whatToDo: '如何處理',
    httpError: '上游返回了 HTTP {{status}}，客戶端收到了這個錯誤。',
    httpErrorAction:
      '檢查上游的 API Key、模型名稱和限流設定，或者測試一下這個上游。',
  },
  resync: {
    action: '重新同步對話…',
    hint: '為這段對話開啟新的 Business Context Platform 工作階段，下一輪結束時把完整歷史寫入新工作階段。需要一份乾淨的對話副本時使用。',
    keyRevoked: '這段對話使用的閘道器金鑰已被吊銷，無法重新同步。',
    title: '為這段對話開啟新的 Business Context Platform 工作階段？',
    description:
      '這段對話的下一輪結束時，閘道器會把完整歷史寫入新工作階段。已儲存的內容仍留在舊工作階段中，因此 Business Context Platform 可能會重複提取部分記憶。',
    confirm: '重新同步',
    done: '這段對話會在下一輪結束時重新儲存。',
  },
}

export default requests
