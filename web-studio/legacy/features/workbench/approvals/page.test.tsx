// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type * as ApprovalsApi from '#legacy/features/workbench/approvals/lib/api'
import type { ApprovalRecord } from '#legacy/features/workbench/approvals/lib/api'

import { ApprovalsRoute } from '#legacy/features/workbench/approvals/page'

const { connection, listApprovals, fetchApprovalTree } = vi.hoisted(() => ({
  connection: { role: 'admin', userId: 'boss' },
  listApprovals: vi.fn(),
  fetchApprovalTree: vi.fn(),
}))

vi.mock('#legacy/features/connection/hooks/use-app-connection', () => ({
  useAppConnection: () => ({
    connection: { accountId: 'acct', userId: connection.userId },
    connectionRole: connection.role,
    identityScopeKey: `acct:${connection.userId}`,
    isConnectionRoleLoading: false,
  }),
}))
vi.mock('#legacy/features/workbench/approvals/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof ApprovalsApi>()),
  listApprovals,
  fetchApprovalTree,
}))
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string, values?: Record<string, unknown>) =>
      values && 'user' in values ? `${key}:${String(values.user)}` : key,
  }),
}))

function record(overrides: Partial<ApprovalRecord> = {}): ApprovalRecord {
  return {
    id: 'a'.repeat(32),
    submitter_user_id: 'alice',
    kind: 'resource',
    origin: 'api',
    source_name: 'q4-report.pdf',
    requested_target: '',
    byte_size: 2048,
    file_count: 3,
    status: 'pending',
    created_at: '2026-11-30T08:00:00+00:00',
    expires_at: '2026-12-07T08:00:00+00:00',
    ...overrides,
  }
}

function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <ApprovalsRoute />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  listApprovals.mockReset()
  fetchApprovalTree.mockReset()
  fetchApprovalTree.mockResolvedValue({ entries: [], truncated: false })
})
afterEach(cleanup)

describe('ApprovalsRoute', () => {
  it('shows the review queue with decisions for approvers', async () => {
    connection.role = 'admin'
    connection.userId = 'boss'
    listApprovals.mockResolvedValue({ items: [record()], next_cursor: null })

    renderPage()

    expect(await screen.findByText('q4-report.pdf')).toBeTruthy()
    expect(screen.getByText('tabs.queue')).toBeTruthy()
    expect(listApprovals).toHaveBeenCalledWith(
      expect.objectContaining({ status: 'pending', submitter: undefined }),
      expect.anything(),
    )

    fireEvent.click(screen.getByText('q4-report.pdf'))
    expect(await screen.findByText('actions.approve')).toBeTruthy()
    expect(screen.getByText('actions.reject')).toBeTruthy()
    expect(screen.queryByText('actions.withdraw')).toBeNull()
  })

  it('limits submitters to their own uploads without tabs or decisions', async () => {
    connection.role = 'user'
    connection.userId = 'alice'
    listApprovals.mockResolvedValue({ items: [record()], next_cursor: null })

    renderPage()

    expect(await screen.findByText('q4-report.pdf')).toBeTruthy()
    expect(screen.queryByText('tabs.queue')).toBeNull()
    expect(listApprovals).toHaveBeenCalledWith(
      expect.objectContaining({ submitter: 'alice' }),
      expect.anything(),
    )

    fireEvent.click(screen.getByText('q4-report.pdf'))
    expect(await screen.findByText('actions.withdraw')).toBeTruthy()
    expect(screen.queryByText('actions.approve')).toBeNull()
  })

  it('tells admins they cannot decide their own upload', async () => {
    connection.role = 'admin'
    connection.userId = 'alice'
    listApprovals.mockResolvedValue({ items: [record()], next_cursor: null })

    renderPage()
    fireEvent.click(await screen.findByText('q4-report.pdf'))

    expect(await screen.findByText('actions.selfDecision')).toBeTruthy()
    expect(screen.queryByText('actions.approve')).toBeNull()
  })

  it('shows an empty queue message', async () => {
    connection.role = 'admin'
    connection.userId = 'boss'
    listApprovals.mockResolvedValue({ items: [], next_cursor: null })

    renderPage()

    await waitFor(() => expect(screen.getByText('empty.queue')).toBeTruthy())
  })
})
