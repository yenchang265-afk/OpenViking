import { beforeEach, describe, expect, it, vi } from 'vitest'

import {
  approveUpload,
  decideBatch,
  isApproverRole,
  isCommitInFlight,
  isSettled,
  listApprovals,
  rejectUpload,
} from '#legacy/features/workbench/approvals/lib/api'

const { post, get } = vi.hoisted(() => ({ post: vi.fn(), get: vi.fn() }))
vi.mock('#legacy/shared/api/ov-client/index', () => ({
  getOvResult: (value: unknown) => value,
  ovClient: { client: { post, get } },
}))

beforeEach(() => {
  post.mockReset()
  get.mockReset()
})

describe('approvals api', () => {
  it('sends only the approval overrides that were filled in', async () => {
    await approveUpload('a1', { note: '  ok  ', to: '  ', tags: ['q4'] })

    expect(post).toHaveBeenCalledWith(
      expect.objectContaining({
        url: '/api/v1/approvals/a1/approve',
        body: { note: 'ok', tags: ['q4'] },
      }),
    )
  })

  it('trims the rejection note', async () => {
    await rejectUpload('a1', '  not ours ')
    expect(post.mock.calls[0][0].body).toEqual({ note: 'not ours' })
  })

  it('drops empty list filters', async () => {
    await listApprovals({ status: '', submitter: '  ', limit: 50 })
    expect(get.mock.calls[0][0].query).toEqual({ limit: '50' })
  })

  it('encodes ids in item urls', async () => {
    await approveUpload('a/b')
    expect(post.mock.calls[0][0].url).toBe('/api/v1/approvals/a%2Fb/approve')
  })

  it('posts batch decisions', async () => {
    await decideBatch(['a', 'b'], 'reject', ' dup ')
    expect(post.mock.calls[0][0].body).toEqual({
      ids: ['a', 'b'],
      action: 'reject',
      note: 'dup',
    })
  })
})

describe('approval helpers', () => {
  it('treats only admin and root as approvers', () => {
    expect(isApproverRole('admin')).toBe(true)
    expect(isApproverRole('root')).toBe(true)
    expect(isApproverRole('user')).toBe(false)
    expect(isApproverRole(undefined)).toBe(false)
  })

  it('classifies statuses', () => {
    expect(isSettled('committed')).toBe(true)
    expect(isSettled('pending')).toBe(false)
    expect(isCommitInFlight('committing')).toBe(true)
    expect(isCommitInFlight('commit_failed')).toBe(false)
  })
})
