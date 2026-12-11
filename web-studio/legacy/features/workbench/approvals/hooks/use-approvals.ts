import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import { useAppConnection } from '#legacy/features/connection/hooks/use-app-connection'
import {
  approveUpload,
  decideBatch,
  fetchApprovalSummary,
  isApproverRole,
  listApprovals,
  rejectUpload,
  retryCommit,
  withdrawUpload,
} from '#legacy/features/workbench/approvals/lib/api'
import type {
  ApprovalRecord,
  ApprovalStatus,
  ApproveInput,
} from '#legacy/features/workbench/approvals/lib/api'

const PAGE_SIZE = 50
// Approved items commit in the background; poll while any is in flight.
const IN_FLIGHT_REFRESH_MS = 3_000
const IDLE_REFRESH_MS = 30_000

export type ApprovalsScope = 'queue' | 'mine'

export interface ApprovalFilters {
  status: ApprovalStatus | ''
  submitter: string
}

export function useApprovalIdentity() {
  const {
    connection,
    connectionRole,
    identityScopeKey,
    isConnectionRoleLoading,
  } = useAppConnection()
  return {
    userId: connection.userId,
    scopeKey: identityScopeKey,
    isApprover: isApproverRole(connectionRole),
    ready: !isConnectionRoleLoading && connectionRole !== 'unknown',
  }
}

export function useApprovalList(
  scope: ApprovalsScope,
  filters: ApprovalFilters,
) {
  const identity = useApprovalIdentity()
  const submitter =
    scope === 'mine' ? identity.userId : filters.submitter.trim() || undefined
  const query = useInfiniteQuery({
    enabled: identity.ready,
    queryKey: [
      'approvals',
      identity.scopeKey,
      scope,
      filters.status,
      submitter,
    ],
    initialPageParam: '',
    queryFn: ({ pageParam, signal }) =>
      listApprovals(
        {
          status: filters.status,
          submitter,
          cursor: pageParam || undefined,
          limit: PAGE_SIZE,
        },
        signal,
      ),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    refetchInterval: (state) => {
      const pages = state.state.data?.pages ?? []
      const inFlight = pages.some((page) =>
        page.items.some(
          (item) => item.status === 'approved' || item.status === 'committing',
        ),
      )
      return inFlight ? IN_FLIGHT_REFRESH_MS : IDLE_REFRESH_MS
    },
  })
  const items: ApprovalRecord[] =
    query.data?.pages.flatMap((p) => p.items) ?? []
  return { ...query, items }
}

/** Pending count for the sidebar badge (own items for non-approvers). */
export function useApprovalSummary(enabled = true) {
  const identity = useApprovalIdentity()
  return useQuery({
    enabled: enabled && identity.ready,
    queryKey: ['approvals-summary', identity.scopeKey],
    queryFn: ({ signal }) => fetchApprovalSummary(signal),
    refetchInterval: IDLE_REFRESH_MS,
    staleTime: 10_000,
  })
}

export type ApprovalAction =
  | { kind: 'approve'; id: string; input: ApproveInput }
  | { kind: 'reject'; id: string; note: string }
  | { kind: 'withdraw'; id: string }
  | { kind: 'retry'; id: string }

function runAction(action: ApprovalAction): Promise<ApprovalRecord> {
  switch (action.kind) {
    case 'approve':
      return approveUpload(action.id, action.input)
    case 'reject':
      return rejectUpload(action.id, action.note)
    case 'withdraw':
      return withdrawUpload(action.id)
    case 'retry':
      return retryCommit(action.id)
  }
}

export function useApprovalAction() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: runAction,
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ['approvals'] })
      void queryClient.invalidateQueries({ queryKey: ['approvals-summary'] })
    },
  })
}

export function useBatchDecision() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: {
      ids: string[]
      action: 'approve' | 'reject'
      note: string
    }) => decideBatch(input.ids, input.action, input.note),
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ['approvals'] })
      void queryClient.invalidateQueries({ queryKey: ['approvals-summary'] })
    },
  })
}
