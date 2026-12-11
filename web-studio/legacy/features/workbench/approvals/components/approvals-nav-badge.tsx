import { useTranslation } from 'react-i18next'

import { useApprovalSummary } from '#legacy/features/workbench/approvals/hooks/use-approvals'
import { formatNumber } from '#legacy/i18n/format'
import { SidebarMenuBadge } from '#legacy/shared/ui/sidebar'

/** Pending uploads: the account queue for approvers, own items otherwise. */
export function ApprovalsNavBadge() {
  const { t } = useTranslation('approvals')
  const summary = useApprovalSummary()
  const count = summary.data?.pending ?? 0
  if (count <= 0) return null
  return (
    <SidebarMenuBadge aria-label={t('badge', { count })}>
      {count > 99 ? '99+' : formatNumber(count)}
    </SidebarMenuBadge>
  )
}
