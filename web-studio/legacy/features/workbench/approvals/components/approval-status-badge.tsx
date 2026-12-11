import { useTranslation } from 'react-i18next'

import type { ApprovalStatus } from '#legacy/features/workbench/approvals/lib/api'
import { cn } from '#legacy/shared/lib/utils'
import { Badge } from '#legacy/shared/ui/badge'

const TONES: Record<ApprovalStatus, string> = {
  pending: 'bg-amber-500/12 text-amber-500',
  approved: 'bg-sky-500/12 text-sky-400',
  committing: 'bg-sky-500/12 text-sky-400',
  committed: 'bg-emerald-500/12 text-emerald-400',
  commit_failed: 'bg-rose-500/12 text-destructive',
  rejected: 'bg-rose-500/12 text-destructive',
  withdrawn: 'text-muted-foreground',
  expired: 'text-muted-foreground',
}

export interface ApprovalStatusBadgeProps {
  status: ApprovalStatus
  className?: string
}

export function ApprovalStatusBadge({
  status,
  className,
}: ApprovalStatusBadgeProps) {
  const { t } = useTranslation('approvals')
  return (
    <Badge
      variant="secondary"
      data-approval-status={status}
      className={cn(TONES[status], className)}
    >
      {t(`status.${status}`)}
    </Badge>
  )
}
