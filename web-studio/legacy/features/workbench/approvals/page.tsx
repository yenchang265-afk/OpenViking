import { RefreshCwIcon } from 'lucide-react'
import * as React from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'

import { ApprovalDetailSheet } from '#legacy/features/workbench/approvals/components/approval-detail-sheet'
import { ApprovalFiltersBar } from '#legacy/features/workbench/approvals/components/approval-filters'
import { ApprovalTable } from '#legacy/features/workbench/approvals/components/approval-table'
import type {
  DecisionKind,
  DecisionValues,
} from '#legacy/features/workbench/approvals/components/decision-dialog'
import { DecisionDialog } from '#legacy/features/workbench/approvals/components/decision-dialog'
import type {
  ApprovalFilters,
  ApprovalsScope,
} from '#legacy/features/workbench/approvals/hooks/use-approvals'
import {
  useApprovalAction,
  useApprovalIdentity,
  useApprovalList,
  useBatchDecision,
} from '#legacy/features/workbench/approvals/hooks/use-approvals'
import { isOvClientError } from '#legacy/shared/api/ov-client/index'
import { Button } from '#legacy/shared/ui/button'
import { Tabs, TabsList, TabsTrigger } from '#legacy/shared/ui/tabs'

const DEFAULT_FILTERS: ApprovalFilters = { status: 'pending', submitter: '' }

type Pending =
  | { mode: 'single'; kind: DecisionKind; id: string; submitter: string }
  | { mode: 'bulk'; kind: 'approve' | 'reject'; ids: string[] }

function errorMessage(error: unknown, fallback: string): string {
  return isOvClientError(error) || error instanceof Error
    ? `${fallback}: ${error.message}`
    : fallback
}

export function ApprovalsRoute() {
  const { t } = useTranslation('approvals')
  const identity = useApprovalIdentity()
  const [scope, setScope] = React.useState<ApprovalsScope>('queue')
  const effectiveScope: ApprovalsScope = identity.isApprover ? scope : 'mine'
  const [filters, setFilters] = React.useState<ApprovalFilters>(DEFAULT_FILTERS)
  const [selected, setSelected] = React.useState<ReadonlySet<string>>(new Set())
  const [openId, setOpenId] = React.useState<string | null>(null)
  const [pending, setPending] = React.useState<Pending | null>(null)

  const list = useApprovalList(effectiveScope, filters)
  const action = useApprovalAction()
  const batch = useBatchDecision()
  const openRecord = list.items.find((item) => item.id === openId) ?? null
  const selectable = identity.isApprover && effectiveScope === 'queue'

  React.useEffect(() => {
    setSelected(new Set())
  }, [effectiveScope, filters])

  function toggle(id: string, checked: boolean) {
    setSelected((prev) => {
      const next = new Set(prev)
      if (checked) next.add(id)
      else next.delete(id)
      return next
    })
  }

  function toggleAll(checked: boolean) {
    setSelected(
      checked
        ? new Set(
            list.items.filter((i) => i.status === 'pending').map((i) => i.id),
          )
        : new Set(),
    )
  }

  async function confirm(values: DecisionValues) {
    if (!pending) return
    try {
      if (pending.mode === 'bulk') {
        const result = await batch.mutateAsync({
          ids: pending.ids,
          action: pending.kind,
          note: values.note,
        })
        const failed = result.results.filter((r) => r.error).length
        const total = result.results.length
        toast.success(t('bulk.done', { succeeded: total - failed, total }))
        if (failed) toast.error(t('bulk.partial', { failed }))
        setSelected(new Set())
      } else {
        const done =
          pending.kind === 'approve'
            ? { kind: 'approve' as const, id: pending.id, input: values }
            : pending.kind === 'reject'
              ? { kind: 'reject' as const, id: pending.id, note: values.note }
              : { kind: 'withdraw' as const, id: pending.id }
        await action.mutateAsync(done)
        toast.success(
          t(
            pending.kind === 'approve'
              ? 'actions.approved'
              : pending.kind === 'reject'
                ? 'actions.rejected'
                : 'actions.withdrawn',
          ),
        )
      }
      setPending(null)
    } catch (error) {
      toast.error(errorMessage(error, t('actions.failed')))
    }
  }

  async function retry(id: string) {
    try {
      await action.mutateAsync({ kind: 'retry', id })
      toast.success(t('actions.retried'))
    } catch (error) {
      toast.error(errorMessage(error, t('actions.failed')))
    }
  }

  const emptyKey = list.items.length
    ? null
    : filters.status !== 'pending' || filters.submitter
      ? 'empty.filtered'
      : effectiveScope === 'queue'
        ? 'empty.queue'
        : 'empty.mine'

  return (
    <div className="flex w-full min-w-0 flex-col gap-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="grid gap-1">
          <h1 className="text-xl font-semibold">{t('title')}</h1>
          <p className="text-sm text-muted-foreground">
            {identity.isApprover ? t('description') : t('descriptionSubmitter')}
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          disabled={list.isFetching}
          onClick={() => void list.refetch()}
        >
          <RefreshCwIcon
            className={list.isFetching ? 'animate-spin' : undefined}
          />
          {t('refresh')}
        </Button>
      </header>

      {identity.isApprover ? (
        <Tabs
          value={scope}
          onValueChange={(value) => setScope(value as ApprovalsScope)}
        >
          <TabsList variant="line">
            <TabsTrigger value="queue">{t('tabs.queue')}</TabsTrigger>
            <TabsTrigger value="mine">{t('tabs.mine')}</TabsTrigger>
          </TabsList>
        </Tabs>
      ) : null}

      <ApprovalFiltersBar
        filters={filters}
        showSubmitter={effectiveScope === 'queue'}
        onChange={setFilters}
      />

      {selectable && selected.size > 0 ? (
        <div
          role="region"
          aria-label={t('bulk.selected', { count: selected.size })}
          className="flex flex-wrap items-center gap-2 rounded-md border bg-muted/30 px-3 py-2 text-sm"
        >
          <span className="mr-auto">
            {t('bulk.selected', { count: selected.size })}
          </span>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setSelected(new Set())}
          >
            {t('bulk.clear')}
          </Button>
          <Button
            size="sm"
            variant="destructive"
            onClick={() =>
              setPending({ mode: 'bulk', kind: 'reject', ids: [...selected] })
            }
          >
            {t('bulk.reject')}
          </Button>
          <Button
            size="sm"
            onClick={() =>
              setPending({ mode: 'bulk', kind: 'approve', ids: [...selected] })
            }
          >
            {t('bulk.approve')}
          </Button>
        </div>
      ) : null}

      {list.isError ? (
        <div
          role="alert"
          className="flex items-center justify-between gap-2 rounded-md border border-destructive/30 px-3 py-2 text-sm text-destructive"
        >
          {t('loadFailed')}
          <Button
            size="xs"
            variant="outline"
            onClick={() => void list.refetch()}
          >
            {t('retry')}
          </Button>
        </div>
      ) : list.isLoading ? (
        <p role="status" className="text-sm text-muted-foreground">
          {t('detail.loading')}
        </p>
      ) : emptyKey ? (
        <p
          role="status"
          className="rounded-md border border-dashed px-4 py-10 text-center text-sm text-muted-foreground"
        >
          {t(emptyKey)}
        </p>
      ) : (
        <div className="overflow-x-auto rounded-md border">
          <ApprovalTable
            items={list.items}
            selectable={selectable}
            selected={selected}
            showSubmitter={effectiveScope === 'queue'}
            onToggle={toggle}
            onToggleAll={toggleAll}
            onOpen={(record) => setOpenId(record.id)}
          />
        </div>
      )}

      {list.hasNextPage ? (
        <Button
          variant="outline"
          className="self-center"
          disabled={list.isFetchingNextPage}
          onClick={() => void list.fetchNextPage()}
        >
          {t('loadMore')}
        </Button>
      ) : null}

      <ApprovalDetailSheet
        record={openRecord}
        scopeKey={identity.scopeKey}
        currentUserId={identity.userId}
        isApprover={identity.isApprover}
        busy={action.isPending}
        onClose={() => setOpenId(null)}
        onDecide={(kind) =>
          openRecord &&
          setPending({
            mode: 'single',
            kind,
            id: openRecord.id,
            submitter: openRecord.submitter_user_id,
          })
        }
        onRetry={() => openRecord && void retry(openRecord.id)}
      />

      <DecisionDialog
        kind={pending?.kind ?? null}
        submitter={pending?.mode === 'single' ? pending.submitter : ''}
        allowTarget={pending?.mode === 'single'}
        pending={action.isPending || batch.isPending}
        onCancel={() => setPending(null)}
        onConfirm={(values) => void confirm(values)}
      />
    </div>
  )
}
