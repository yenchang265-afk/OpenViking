import { useTranslation } from 'react-i18next'

import { ApprovalStatusBadge } from '#legacy/features/workbench/approvals/components/approval-status-badge'
import type { ApprovalRecord } from '#legacy/features/workbench/approvals/lib/api'
import { formatFileSize } from '#legacy/features/workbench/resources/lib/upload'
import { formatDateTime } from '#legacy/i18n/format'
import { Checkbox } from '#legacy/shared/ui/checkbox'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '#legacy/shared/ui/table'

export interface ApprovalTableProps {
  items: ApprovalRecord[]
  selectable: boolean
  selected: ReadonlySet<string>
  showSubmitter: boolean
  onToggle: (id: string, checked: boolean) => void
  onToggleAll: (checked: boolean) => void
  onOpen: (record: ApprovalRecord) => void
}

export function formatWhen(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? '—'
    : formatDateTime(date, { dateStyle: 'medium', timeStyle: 'short' })
}

export function ApprovalTable({
  items,
  selectable,
  selected,
  showSubmitter,
  onToggle,
  onToggleAll,
  onOpen,
}: ApprovalTableProps) {
  const { t } = useTranslation('approvals')
  const pendingIds = items
    .filter((i) => i.status === 'pending')
    .map((i) => i.id)
  const allSelected =
    pendingIds.length > 0 && pendingIds.every((id) => selected.has(id))

  return (
    <Table>
      <TableHeader>
        <TableRow>
          {selectable ? (
            <TableHead className="w-10">
              <Checkbox
                aria-label={t('columns.select')}
                checked={allSelected}
                disabled={pendingIds.length === 0}
                onCheckedChange={(checked) => onToggleAll(checked === true)}
              />
            </TableHead>
          ) : null}
          <TableHead>{t('columns.source')}</TableHead>
          {showSubmitter ? (
            <TableHead>{t('columns.submitter')}</TableHead>
          ) : null}
          <TableHead className="hidden lg:table-cell">
            {t('columns.target')}
          </TableHead>
          <TableHead className="hidden md:table-cell">
            {t('columns.size')}
          </TableHead>
          <TableHead className="hidden md:table-cell">
            {t('columns.submitted')}
          </TableHead>
          <TableHead>{t('columns.status')}</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((item) => (
          <TableRow
            key={item.id}
            data-state={selected.has(item.id) ? 'selected' : undefined}
          >
            {selectable ? (
              <TableCell>
                <Checkbox
                  aria-label={t('columns.select')}
                  checked={selected.has(item.id)}
                  disabled={item.status !== 'pending'}
                  onCheckedChange={(checked) =>
                    onToggle(item.id, checked === true)
                  }
                />
              </TableCell>
            ) : null}
            <TableCell className="max-w-64">
              <button
                type="button"
                className="block max-w-full truncate text-left font-medium underline-offset-4 hover:underline focus-visible:underline focus-visible:outline-none"
                onClick={() => onOpen(item)}
              >
                {item.source_name || item.id}
              </button>
              <span className="text-xs text-muted-foreground">
                {t('files', { count: item.file_count })}
              </span>
            </TableCell>
            {showSubmitter ? (
              <TableCell className="text-sm">
                {item.submitter_user_id}
              </TableCell>
            ) : null}
            <TableCell className="hidden max-w-72 truncate font-mono text-xs text-muted-foreground lg:table-cell">
              {item.result_root_uri || item.requested_target || t('autoTarget')}
            </TableCell>
            <TableCell className="hidden text-sm tabular-nums md:table-cell">
              {formatFileSize(item.byte_size)}
            </TableCell>
            <TableCell className="hidden text-sm text-muted-foreground md:table-cell">
              {formatWhen(item.created_at)}
            </TableCell>
            <TableCell>
              <ApprovalStatusBadge status={item.status} />
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
