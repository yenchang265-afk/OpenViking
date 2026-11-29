import type {
  OvDisabledResult,
  OvMaybeDisabled,
  PaginatedResult,
} from '../../common'

export type ConsoleContextCounts = {
  files?: number
  memories?: number
  skills?: number
  total?: number
}

/** `bot_*` counts model calls made by VikingBot (chat and Compile). */
export type ConsoleTokenCounts = {
  bot_input?: number
  bot_output?: number
  embedding_input?: number
  total?: number
  vlm_input?: number
  vlm_output?: number
}

export type ConsoleTokensPerMinute = ConsoleTokenCounts & {
  window_minutes?: number
}

export type ConsoleRetrievalCounts = {
  find?: number
  search?: number
  total?: number
}

export type ConsoleDashboardSummaryResult = OvMaybeDisabled & {
  context_counts?: ConsoleContextCounts
  today_retrievals?: ConsoleRetrievalCounts
  today_tokens?: ConsoleTokenCounts
  tokens_per_minute?: ConsoleTokensPerMinute
}

export type ConsoleSeriesBucket = 'day' | '4h' | (string & {})

export type ConsoleSeriesQuery = {
  bucket?: ConsoleSeriesBucket
  end_date: string
  start_date: string
  timezone?: string | null
}

export type ConsoleDashboardSummaryQuery = {
  timezone?: string | null
}

export type ConsoleSeriesResult<TItem> = OvMaybeDisabled & {
  bucket?: string
  end_date?: string
  items?: TItem[]
  start_date?: string
}

export type ConsoleTokenSeriesItem = {
  bot_input?: number
  bot_output?: number
  date?: string
  embedding_input?: number
  total?: number
  vlm_input?: number
  vlm_output?: number
}

export type ConsoleTokenSeriesResult =
  ConsoleSeriesResult<ConsoleTokenSeriesItem>

export type ConsoleTokenRateWindow = '1h' | '6h' | '24h' | '7d'

/** Token counts in the TPM trend; `rerank` is rerank input plus output. */
export type ConsoleTokenRateCounts = ConsoleTokenCounts & {
  rerank?: number
}

/** Average tokens per minute within one bucket, plus its busiest minute. */
export type ConsoleTokenRateItem = ConsoleTokenRateCounts & {
  peak_total?: number
  start?: string
}

export type ConsoleTokenRatePeak = ConsoleTokenRateCounts & {
  minute?: string
}

export type ConsoleTokenRateResult = OvMaybeDisabled & {
  average_total?: number
  bucket_minutes?: number
  end?: string
  items?: ConsoleTokenRateItem[]
  peak?: ConsoleTokenRatePeak | null
  start?: string
  window?: ConsoleTokenRateWindow
}

/** Model calls per minute by source; per-second rates are these / 60. */
export type ConsoleModelRequestCounts = {
  bot?: number
  embedding?: number
  rerank?: number
  total?: number
  vlm?: number
}

/** Average calls per minute within one bucket, plus its busiest minute. */
export type ConsoleModelRequestRateItem = ConsoleModelRequestCounts & {
  peak_total?: number
  start?: string
}

export type ConsoleModelRequestRatePeak = ConsoleModelRequestCounts & {
  minute?: string
}

export type ConsoleModelRequestRateResult = OvMaybeDisabled & {
  average_total?: number
  /** Mean calls per elapsed minute of the window, per source. */
  averages?: Omit<ConsoleModelRequestCounts, 'total'>
  bucket_minutes?: number
  end?: string
  items?: ConsoleModelRequestRateItem[]
  peak?: ConsoleModelRequestRatePeak | null
  start?: string
  window?: ConsoleTokenRateWindow
}

export type ConsoleContextCommitItem = {
  add_resource?: number
  add_skill?: number
  date?: string
  hour?: number
  session_add_message?: number
  session_commit?: number
  total?: number
}

export type ConsoleContextCommitsResult =
  ConsoleSeriesResult<ConsoleContextCommitItem>

export type ConsoleAuditLogItem = {
  account_id?: string | null
  api_type?: string
  created_at?: string
  duration_ms?: number
  error_code?: string | null
  error_details?: Record<string, unknown> | null
  error_message?: string | null
  method?: string
  request_id?: string | null
  route?: string
  status_code?: number
  user_id?: string | null
}

export type ConsoleAuditResult = OvMaybeDisabled &
  PaginatedResult<ConsoleAuditLogItem> & {
    success_rate?: number
  }

export type ConsoleAuditQuery = {
  api_type?: string[] | null
  page?: number
  page_size?: number
  request_id?: string | null
  status?: string[] | null
}

/** Cache lookups since server start; `hit_rate` is null before the first lookup. */
export type ConsoleCacheLookupCounts = {
  hit_rate?: number | null
  hits?: number
  misses?: number
}

export type ConsoleCacheKindStats = ConsoleCacheLookupCounts & {
  kind?: 'query' | (string & {})
}

export type ConsoleCacheOperation =
  | 'read'
  | 'stat'
  | 'read_dir'
  | 'tree'
  | 'glob'
  | 'grep'
  | (string & {})

export type ConsoleCacheOperationStats = ConsoleCacheLookupCounts & {
  bypasses?: number
  operation?: ConsoleCacheOperation
}

/** CacheFS counters; `enabled` is false when no mount is wrapped by CacheFS. */
export type ConsoleCacheStatsResult = OvMaybeDisabled &
  ConsoleCacheLookupCounts & {
    backend_saved?: number
    bypasses?: number
    bytes_from_backend?: number
    bytes_from_cache?: number
    errors?: number
    kinds?: ConsoleCacheKindStats[]
    lookups?: number
    operations?: ConsoleCacheOperationStats[]
  }

export type ConsoleDisabledResult = OvDisabledResult

export type ConsoleRequestHealthWindow = '1h' | '24h'

/** Nearest-rank percentiles in milliseconds; null when no request matched. */
export type ConsoleLatencySummary = {
  p50: number
  p95: number
}

/**
 * Error and latency summary of recent audited requests. Audit retention is
 * capped per account, so `since` (oldest row read) may be later than the
 * window start on a busy account.
 */
export type ConsoleRequestHealthResult = OvMaybeDisabled & {
  client_errors?: number
  error_rate?: number
  latency_ms?: ConsoleLatencySummary | null
  retrieval?: {
    count?: number
    latency_ms?: ConsoleLatencySummary | null
  }
  sample_size?: number
  server_errors?: number
  since?: string | null
  window?: ConsoleRequestHealthWindow
}
