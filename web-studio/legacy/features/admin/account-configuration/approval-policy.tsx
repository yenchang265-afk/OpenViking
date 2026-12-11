import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ShieldCheckIcon } from 'lucide-react'
import * as React from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import {
  fetchApprovalPolicy,
  parseUserList,
  saveApprovalPolicy,
} from '#legacy/features/admin/account-configuration/approval-policy-api'
import type {
  ApprovalPolicy,
  ApprovalScope,
} from '#legacy/features/admin/account-configuration/approval-policy-api'
import { useAppConnection } from '#legacy/features/connection/hooks/use-app-connection'
import { isOvClientError } from '#legacy/shared/api/ov-client/index'
import { Button } from '#legacy/shared/ui/button'
import { Input } from '#legacy/shared/ui/input'
import { Label } from '#legacy/shared/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '#legacy/shared/ui/select'
import { Switch } from '#legacy/shared/ui/switch'

const GIB = 1024 ** 3

interface Draft {
  enabled: boolean
  scope: ApprovalScope
  exemptUsers: string
  allowSelfApproval: boolean
  ttlDays: string
  maxPendingGb: string
}

function toDraft(policy: ApprovalPolicy): Draft {
  return {
    enabled: policy.enabled,
    scope: policy.scope,
    exemptUsers: policy.exempt_users.join(', '),
    allowSelfApproval: policy.allow_self_approval,
    ttlDays: String(policy.ttl_days),
    maxPendingGb: String(
      Math.round((policy.max_pending_bytes / GIB) * 100) / 100,
    ),
  }
}

/** Returns the policy, or null when a number is out of range. */
export function draftToPolicy(draft: Draft): ApprovalPolicy | null {
  const ttl = Number(draft.ttlDays)
  const gb = Number(draft.maxPendingGb)
  if (!Number.isInteger(ttl) || ttl < 1 || ttl > 90) return null
  if (!Number.isFinite(gb) || gb <= 0) return null
  return {
    enabled: draft.enabled,
    scope: draft.scope,
    exempt_users: parseUserList(draft.exemptUsers),
    allow_self_approval: draft.allowSelfApproval,
    ttl_days: ttl,
    max_pending_bytes: Math.round(gb * GIB),
  }
}

/** ADMIN/ROOT form for the Account's `approval` configuration section. */
export function ApprovalPolicySection() {
  const { t } = useTranslation('approvals')
  const id = React.useId()
  const {
    connection,
    connectionRole,
    identityScopeKey,
    isConnectionRoleLoading,
    studioMode,
  } = useAppConnection()
  const queryClient = useQueryClient()
  const canManage =
    studioMode === 'management' &&
    !isConnectionRoleLoading &&
    (connectionRole === 'admin' || connectionRole === 'root')
  const queryKey = ['approval-policy', identityScopeKey]

  const status = useQuery({
    enabled: canManage && Boolean(connection.accountId),
    queryKey,
    queryFn: ({ signal }) => fetchApprovalPolicy(connection.accountId, signal),
  })
  const [draft, setDraft] = React.useState<Draft | null>(null)
  React.useEffect(() => {
    if (status.data) setDraft(toDraft(status.data.policy))
  }, [status.data])

  const save = useMutation({
    mutationFn: (policy: ApprovalPolicy) =>
      saveApprovalPolicy(connection.accountId, policy),
    onSuccess: (result) => {
      queryClient.setQueryData(queryKey, result)
      toast.success(t('policy.saved'))
    },
    onError: (error) =>
      toast.error(
        isOvClientError(error) || error instanceof Error
          ? `${t('policy.saveFailed')}: ${error.message}`
          : t('policy.saveFailed'),
      ),
  })

  if (!canManage) return null
  if (status.isError) {
    return (
      <p role="alert" className="border-t px-6 py-5 text-sm text-destructive">
        {t('policy.loadFailed')}
      </p>
    )
  }
  if (!draft) return null

  const policy = draftToPolicy(draft)
  const update = (patch: Partial<Draft>) => setDraft({ ...draft, ...patch })

  return (
    <form
      className="grid gap-4 border-t border-border/60 px-6 py-5"
      onSubmit={(event) => {
        event.preventDefault()
        if (policy) save.mutate(policy)
      }}
    >
      <div className="flex min-h-9 items-center justify-between gap-3">
        <span className="flex items-center gap-2.5 text-sm font-medium">
          <ShieldCheckIcon className="size-4 shrink-0 text-muted-foreground" />
          {t('policy.title')}
        </span>
        <Switch
          aria-label={t('policy.enabled')}
          checked={draft.enabled}
          onCheckedChange={(checked) => update({ enabled: checked })}
        />
      </div>
      <p className="-mt-3 text-xs leading-5 text-muted-foreground">
        {t('policy.description')}
      </p>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="grid gap-1.5">
          <Label htmlFor={`${id}-scope`}>{t('policy.scope')}</Label>
          <Select
            value={draft.scope}
            onValueChange={(value) =>
              value && update({ scope: value as ApprovalScope })
            }
          >
            <SelectTrigger id={`${id}-scope`} className="w-full">
              <SelectValue>
                {draft.scope === 'all'
                  ? t('policy.scopeAll')
                  : t('policy.scopeNonAdmin')}
              </SelectValue>
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="non_admin">
                {t('policy.scopeNonAdmin')}
              </SelectItem>
              <SelectItem value="all">{t('policy.scopeAll')}</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor={`${id}-ttl`}>{t('policy.ttlDays')}</Label>
          <Input
            id={`${id}-ttl`}
            type="number"
            min={1}
            max={90}
            value={draft.ttlDays}
            aria-invalid={!policy}
            onChange={(event) => update({ ttlDays: event.target.value })}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor={`${id}-quota`}>{t('policy.maxPendingGb')}</Label>
          <Input
            id={`${id}-quota`}
            type="number"
            min={0.01}
            step={0.01}
            value={draft.maxPendingGb}
            aria-invalid={!policy}
            onChange={(event) => update({ maxPendingGb: event.target.value })}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor={`${id}-exempt`}>{t('policy.exemptUsers')}</Label>
          <Input
            id={`${id}-exempt`}
            value={draft.exemptUsers}
            aria-describedby={`${id}-exempt-hint`}
            onChange={(event) => update({ exemptUsers: event.target.value })}
          />
          <p id={`${id}-exempt-hint`} className="text-xs text-muted-foreground">
            {t('policy.exemptUsersHint')}
          </p>
        </div>
      </div>

      <label className="flex items-center justify-between gap-3 text-sm">
        {t('policy.allowSelfApproval')}
        <Switch
          checked={draft.allowSelfApproval}
          onCheckedChange={(checked) => update({ allowSelfApproval: checked })}
        />
      </label>

      <div className="flex items-center justify-end gap-3">
        {!policy ? (
          <p role="alert" className="mr-auto text-xs text-destructive">
            {t('policy.invalid')}
          </p>
        ) : null}
        <Button type="submit" size="sm" disabled={!policy || save.isPending}>
          {t('policy.save')}
        </Button>
      </div>
    </form>
  )
}
