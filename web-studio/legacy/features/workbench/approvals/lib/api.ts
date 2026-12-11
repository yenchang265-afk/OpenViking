import { getOvResult, ovClient } from '#legacy/shared/api/ov-client/index'

export type ApprovalStatus =
  | 'pending'
  | 'approved'
  | 'committing'
  | 'committed'
  | 'commit_failed'
  | 'rejected'
  | 'withdrawn'
  | 'expired'

export type ApprovalRecord = {
  id: string
  submitter_user_id: string
  kind: string
  origin: string
  source_name: string
  requested_target: string
  byte_size: number
  file_count: number
  status: ApprovalStatus
  created_at: string
  expires_at: string
  task_id?: string
  privacy_summary?: Record<string, unknown>
  decided_by?: string
  decided_at?: string | null
  decision_note?: string
  result_root_uri?: string
  error?: string
  warnings?: string[]
}

export type ApprovalPage = {
  items: ApprovalRecord[]
  next_cursor?: string | null
}

export type ApprovalTreeEntry = {
  path: string
  is_dir: boolean
  size: number | null
}

export type ApprovalTree = {
  entries: ApprovalTreeEntry[]
  truncated: boolean
}

export type ApprovalPreview = {
  path: string
  binary: boolean
  truncated: boolean
  content: string | null
}

export type ApprovalListQuery = {
  status?: ApprovalStatus | ''
  submitter?: string
  cursor?: string
  limit?: number
}

export type BatchResult = {
  results: Array<{
    id: string
    status?: ApprovalStatus
    error?: { code: string; message: string }
  }>
}

const BASE = '/api/v1/approvals'

function itemUrl(id: string, suffix = ''): string {
  return `${BASE}/${encodeURIComponent(id)}${suffix}`
}

function compactQuery(query: ApprovalListQuery): Record<string, string> {
  const params: Record<string, string> = {}
  if (query.status) params.status = query.status
  if (query.submitter?.trim()) params.submitter = query.submitter.trim()
  if (query.cursor) params.cursor = query.cursor
  if (query.limit) params.limit = String(query.limit)
  return params
}

export function listApprovals(
  query: ApprovalListQuery,
  signal?: AbortSignal,
): Promise<ApprovalPage> {
  return getOvResult<ApprovalPage>(
    ovClient.client.get({ url: BASE, query: compactQuery(query), signal }),
  )
}

export function fetchApprovalSummary(
  signal?: AbortSignal,
): Promise<{ pending: number }> {
  return getOvResult<{ pending: number }>(
    ovClient.client.get({ url: `${BASE}/summary`, signal }),
  )
}

export function fetchApprovalTree(
  id: string,
  signal?: AbortSignal,
): Promise<ApprovalTree> {
  return getOvResult<ApprovalTree>(
    ovClient.client.get({ url: itemUrl(id, '/tree'), signal }),
  )
}

export function fetchApprovalPreview(
  id: string,
  path: string,
  signal?: AbortSignal,
): Promise<ApprovalPreview> {
  return getOvResult<ApprovalPreview>(
    ovClient.client.get({
      url: itemUrl(id, '/content'),
      query: { path },
      signal,
    }),
  )
}

export type ApproveInput = { note?: string; to?: string; tags?: string[] }

export function approveUpload(
  id: string,
  input: ApproveInput = {},
): Promise<ApprovalRecord> {
  const body: ApproveInput = {}
  if (input.note?.trim()) body.note = input.note.trim()
  if (input.to?.trim()) body.to = input.to.trim()
  if (input.tags) body.tags = input.tags
  return getOvResult<ApprovalRecord>(
    ovClient.client.post({
      url: itemUrl(id, '/approve'),
      headers: { 'Content-Type': 'application/json' },
      body,
    }),
  )
}

export function rejectUpload(
  id: string,
  note: string,
): Promise<ApprovalRecord> {
  return getOvResult<ApprovalRecord>(
    ovClient.client.post({
      url: itemUrl(id, '/reject'),
      headers: { 'Content-Type': 'application/json' },
      body: { note: note.trim() },
    }),
  )
}

export function withdrawUpload(id: string): Promise<ApprovalRecord> {
  return getOvResult<ApprovalRecord>(
    ovClient.client.post({ url: itemUrl(id, '/withdraw') }),
  )
}

export function retryCommit(id: string): Promise<ApprovalRecord> {
  return getOvResult<ApprovalRecord>(
    ovClient.client.post({ url: itemUrl(id, '/retry') }),
  )
}

export function decideBatch(
  ids: string[],
  action: 'approve' | 'reject',
  note = '',
): Promise<BatchResult> {
  return getOvResult<BatchResult>(
    ovClient.client.post({
      url: `${BASE}/batch`,
      headers: { 'Content-Type': 'application/json' },
      body: { ids, action, note: note.trim() },
    }),
  )
}

/** Approval decisions are made by ADMIN and ROOT; everyone else submits. */
export function isApproverRole(role: string | null | undefined): boolean {
  return role === 'admin' || role === 'root'
}

/** Statuses after which nothing else will happen to a record. */
export function isSettled(status: ApprovalStatus): boolean {
  return (
    status === 'committed' ||
    status === 'rejected' ||
    status === 'withdrawn' ||
    status === 'expired'
  )
}

/** A commit is still running (or queued) after an approval. */
export function isCommitInFlight(status: ApprovalStatus): boolean {
  return status === 'approved' || status === 'committing'
}
