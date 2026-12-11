import { getOvResult, ovClient } from '#legacy/shared/api/ov-client/index'

export type ApprovalScope = 'non_admin' | 'all'

export interface ApprovalPolicy {
  enabled: boolean
  scope: ApprovalScope
  exempt_users: string[]
  allow_self_approval: boolean
  ttl_days: number
  max_pending_bytes: number
}

export interface ApprovalPolicyStatus {
  accountId?: string
  policy: ApprovalPolicy
}

export const DEFAULT_APPROVAL_POLICY: ApprovalPolicy = {
  enabled: false,
  scope: 'non_admin',
  exempt_users: [],
  allow_self_approval: false,
  ttl_days: 7,
  max_pending_bytes: 5 * 1024 ** 3,
}

type ConfigurationResult = {
  account_id?: string
  settings?: { approval?: Partial<ApprovalPolicy> | null }
}

function configurationUrl(accountId: string): string {
  return `/api/v1/admin/accounts/${encodeURIComponent(accountId)}/configuration`
}

export function normalizeApprovalPolicy(
  result: ConfigurationResult,
): ApprovalPolicyStatus {
  const stored = result.settings?.approval ?? {}
  return {
    accountId:
      typeof result.account_id === 'string' ? result.account_id : undefined,
    policy: { ...DEFAULT_APPROVAL_POLICY, ...stored },
  }
}

export async function fetchApprovalPolicy(
  accountId: string,
  signal?: AbortSignal,
): Promise<ApprovalPolicyStatus> {
  const result = await getOvResult<ConfigurationResult>(
    ovClient.client.get({ signal, url: configurationUrl(accountId) }),
  )
  return normalizeApprovalPolicy(result)
}

export async function saveApprovalPolicy(
  accountId: string,
  policy: ApprovalPolicy,
): Promise<ApprovalPolicyStatus> {
  const result = await getOvResult<ConfigurationResult>(
    ovClient.client.patch({
      url: configurationUrl(accountId),
      body: { settings: { approval: policy } },
    }),
  )
  return normalizeApprovalPolicy(result)
}

/** Parse "alice, bob  carol" into unique, trimmed user IDs. */
export function parseUserList(value: string): string[] {
  return [
    ...new Set(
      value
        .split(/[\s,]+/)
        .map((v) => v.trim())
        .filter(Boolean),
    ),
  ]
}
