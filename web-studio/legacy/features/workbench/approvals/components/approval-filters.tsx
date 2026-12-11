import * as React from 'react'
import { useTranslation } from 'react-i18next'

import type { ApprovalFilters } from '#legacy/features/workbench/approvals/hooks/use-approvals'
import type { ApprovalStatus } from '#legacy/features/workbench/approvals/lib/api'
import { Input } from '#legacy/shared/ui/input'
import { Label } from '#legacy/shared/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '#legacy/shared/ui/select'

const STATUSES: readonly ApprovalStatus[] = [
  'pending',
  'approved',
  'committing',
  'committed',
  'commit_failed',
  'rejected',
  'withdrawn',
  'expired',
]
const ALL = 'all'

export interface ApprovalFiltersBarProps {
  filters: ApprovalFilters
  showSubmitter: boolean
  onChange: (filters: ApprovalFilters) => void
}

export function ApprovalFiltersBar({
  filters,
  showSubmitter,
  onChange,
}: ApprovalFiltersBarProps) {
  const { t } = useTranslation('approvals')
  const id = React.useId()
  const [submitter, setSubmitter] = React.useState(filters.submitter)

  React.useEffect(() => {
    setSubmitter(filters.submitter)
  }, [filters.submitter])

  const statusValue = filters.status || ALL

  return (
    <form
      className="flex flex-wrap items-end gap-3"
      onSubmit={(event) => {
        event.preventDefault()
        onChange({ ...filters, submitter: submitter.trim() })
      }}
    >
      <div className="grid gap-1.5">
        <Label htmlFor={`${id}-status`}>{t('filters.status')}</Label>
        <Select
          value={statusValue}
          onValueChange={(value) =>
            onChange({
              ...filters,
              status: !value || value === ALL ? '' : (value as ApprovalStatus),
            })
          }
        >
          <SelectTrigger id={`${id}-status`} className="w-48">
            <SelectValue>
              {statusValue === ALL
                ? t('filters.all')
                : t(`status.${statusValue}`)}
            </SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>{t('filters.all')}</SelectItem>
            {STATUSES.map((status) => (
              <SelectItem key={status} value={status}>
                {t(`status.${status}`)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      {showSubmitter ? (
        <div className="grid gap-1.5">
          <Label htmlFor={`${id}-submitter`}>{t('filters.submitter')}</Label>
          <Input
            id={`${id}-submitter`}
            value={submitter}
            className="w-56"
            placeholder={t('filters.submitterPlaceholder')}
            onChange={(event) => setSubmitter(event.target.value)}
            onBlur={() => onChange({ ...filters, submitter: submitter.trim() })}
          />
        </div>
      ) : null}
    </form>
  )
}
