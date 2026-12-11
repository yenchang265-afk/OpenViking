import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import { ApprovalFiles } from '#legacy/features/workbench/approvals/components/approval-files'
import { ApprovalStatusBadge } from '#legacy/features/workbench/approvals/components/approval-status-badge'
import { formatWhen } from '#legacy/features/workbench/approvals/components/approval-table'
import type { DecisionKind } from '#legacy/features/workbench/approvals/components/decision-dialog'
import type { ApprovalRecord } from '#legacy/features/workbench/approvals/lib/api'
import { formatFileSize } from '#legacy/features/workbench/resources/lib/upload'
import { Button } from '#legacy/shared/ui/button'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from '#legacy/shared/ui/sheet'

export interface ApprovalDetailSheetProps {
  record: ApprovalRecord | null
  scopeKey: string
  currentUserId: string
  isApprover: boolean
  busy: boolean
  onClose: () => void
  onDecide: (kind: DecisionKind) => void
  onRetry: () => void
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-0.5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="min-w-0 break-words text-sm">{children}</dd>
    </div>
  )
}

export function ApprovalDetailSheet({
  record,
  scopeKey,
  currentUserId,
  isApprover,
  busy,
  onClose,
  onDecide,
  onRetry,
}: ApprovalDetailSheetProps) {
  const { t } = useTranslation('approvals')
  const isOwn = record?.submitter_user_id === currentUserId
  const pending = record?.status === 'pending'
  const canDecide = Boolean(record) && isApprover && !isOwn
  const showSelfNote = isApprover && isOwn && pending

  return (
    <Sheet
      open={record !== null}
      onOpenChange={(open) => (!open ? onClose() : undefined)}
    >
      <SheetContent className="gap-0 data-[side=right]:sm:max-w-2xl">
        <SheetHeader className="border-b px-6 py-5">
          <div className="flex items-center gap-2 pr-10">
            <SheetTitle className="truncate text-lg">
              {record?.source_name || t('detail.title')}
            </SheetTitle>
            {record ? <ApprovalStatusBadge status={record.status} /> : null}
          </div>
          <SheetDescription className="pr-10">
            {record
              ? t('detail.submittedBy', { user: record.submitter_user_id })
              : null}
          </SheetDescription>
        </SheetHeader>

        {record ? (
          <div className="grid min-h-0 flex-1 content-start gap-6 overflow-y-auto px-6 py-5">
            <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Field label={t('detail.target')}>
                <span className="font-mono text-xs">
                  {record.requested_target || t('autoTarget')}
                </span>
              </Field>
              {record.result_root_uri ? (
                <Field label={t('detail.result')}>
                  <span className="font-mono text-xs">
                    {record.result_root_uri}
                  </span>
                </Field>
              ) : null}
              <Field label={t('columns.size')}>
                {formatFileSize(record.byte_size)} ·{' '}
                {t('files', { count: record.file_count })}
              </Field>
              <Field label={t('detail.origin')}>{record.origin}</Field>
              <Field label={t('detail.submittedAt')}>
                {formatWhen(record.created_at)}
              </Field>
              {pending ? (
                <Field label={t('detail.expiresAt')}>
                  {formatWhen(record.expires_at)}
                </Field>
              ) : null}
              {record.decided_by ? (
                <Field label={t('detail.decision')}>
                  {t('detail.decidedBy', {
                    user: record.decided_by,
                    time: formatWhen(record.decided_at),
                  })}
                </Field>
              ) : null}
              {record.decision_note ? (
                <Field label={t('detail.note')}>{record.decision_note}</Field>
              ) : null}
            </dl>

            {record.error ? (
              <p
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive"
              >
                <span className="font-medium">{t('detail.error')}: </span>
                {record.error}
              </p>
            ) : null}
            {record.warnings?.length ? (
              <div className="grid gap-1">
                <h3 className="text-sm font-medium">{t('detail.warnings')}</h3>
                <ul className="list-disc pl-5 text-sm text-muted-foreground">
                  {record.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            <section className="grid gap-2">
              <h3 className="text-sm font-medium">{t('detail.files')}</h3>
              <ApprovalFiles approvalId={record.id} scopeKey={scopeKey} />
            </section>
          </div>
        ) : null}

        {record ? (
          <SheetFooter className="flex-row flex-wrap justify-end gap-2 border-t px-6 py-4">
            {showSelfNote ? (
              <p className="mr-auto self-center text-xs text-muted-foreground">
                {t('actions.selfDecision')}
              </p>
            ) : null}
            {pending && isOwn ? (
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => onDecide('withdraw')}
              >
                {t('actions.withdraw')}
              </Button>
            ) : null}
            {pending && canDecide ? (
              <>
                <Button
                  variant="destructive"
                  disabled={busy}
                  onClick={() => onDecide('reject')}
                >
                  {t('actions.reject')}
                </Button>
                <Button disabled={busy} onClick={() => onDecide('approve')}>
                  {t('actions.approve')}
                </Button>
              </>
            ) : null}
            {record.status === 'commit_failed' && canDecide ? (
              <Button disabled={busy} onClick={onRetry}>
                {t('actions.retry')}
              </Button>
            ) : null}
          </SheetFooter>
        ) : null}
      </SheetContent>
    </Sheet>
  )
}
