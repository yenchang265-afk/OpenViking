import { describe, expect, it } from 'vitest'

import { draftToPolicy } from '#legacy/features/admin/account-configuration/approval-policy'
import {
  DEFAULT_APPROVAL_POLICY,
  normalizeApprovalPolicy,
  parseUserList,
} from '#legacy/features/admin/account-configuration/approval-policy-api'

const draft = {
  enabled: true,
  scope: 'non_admin' as const,
  exemptUsers: 'alice, bob alice',
  allowSelfApproval: false,
  ttlDays: '7',
  maxPendingGb: '5',
}

describe('approval policy form', () => {
  it('converts a valid draft', () => {
    expect(draftToPolicy(draft)).toEqual({
      enabled: true,
      scope: 'non_admin',
      exempt_users: ['alice', 'bob'],
      allow_self_approval: false,
      ttl_days: 7,
      max_pending_bytes: 5 * 1024 ** 3,
    })
  })

  it.each([
    { ttlDays: '0' },
    { ttlDays: '91' },
    { ttlDays: '2.5' },
    { maxPendingGb: '0' },
    { maxPendingGb: 'abc' },
  ])('rejects out-of-range values %o', (patch) => {
    expect(draftToPolicy({ ...draft, ...patch })).toBeNull()
  })

  it('fills defaults for an unset section', () => {
    expect(
      normalizeApprovalPolicy({ account_id: 'acct', settings: {} }),
    ).toEqual({
      accountId: 'acct',
      policy: DEFAULT_APPROVAL_POLICY,
    })
  })

  it('parses user lists', () => {
    expect(parseUserList(' a,b\nc  a ')).toEqual(['a', 'b', 'c'])
    expect(parseUserList('')).toEqual([])
  })
})
