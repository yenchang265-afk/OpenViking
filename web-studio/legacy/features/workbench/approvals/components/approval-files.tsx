import { useQuery } from '@tanstack/react-query'
import { FileTextIcon, LoaderCircleIcon } from 'lucide-react'
import * as React from 'react'
import { useTranslation } from 'react-i18next'

import {
  fetchApprovalPreview,
  fetchApprovalTree,
} from '#legacy/features/workbench/approvals/lib/api'
import { formatFileSize } from '#legacy/features/workbench/resources/lib/upload'
import { cn } from '#legacy/shared/lib/utils'

export interface ApprovalFilesProps {
  approvalId: string
  scopeKey: string
}

export function ApprovalFiles({ approvalId, scopeKey }: ApprovalFilesProps) {
  const { t } = useTranslation('approvals')
  const [selected, setSelected] = React.useState<string | null>(null)

  const tree = useQuery({
    queryKey: ['approval-tree', scopeKey, approvalId],
    queryFn: ({ signal }) => fetchApprovalTree(approvalId, signal),
  })
  const files = (tree.data?.entries ?? []).filter((entry) => !entry.is_dir)

  React.useEffect(() => {
    setSelected(null)
  }, [approvalId])

  const preview = useQuery({
    enabled: selected !== null,
    queryKey: ['approval-preview', scopeKey, approvalId, selected],
    queryFn: ({ signal }) =>
      fetchApprovalPreview(approvalId, selected ?? '', signal),
  })

  if (tree.isLoading) {
    return (
      <p
        role="status"
        className="flex items-center gap-2 text-sm text-muted-foreground"
      >
        <LoaderCircleIcon className="size-4 animate-spin" />
        {t('detail.loading')}
      </p>
    )
  }
  if (files.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">{t('detail.noFiles')}</p>
    )
  }

  return (
    <div className="grid gap-3">
      <ul
        className="max-h-48 overflow-y-auto rounded-md border"
        aria-label={t('detail.files')}
      >
        {files.map((file) => (
          <li key={file.path}>
            <button
              type="button"
              aria-pressed={selected === file.path}
              className={cn(
                'flex w-full items-center gap-2 px-3 py-1.5 text-left text-sm hover:bg-muted focus-visible:bg-muted focus-visible:outline-none',
                selected === file.path && 'bg-muted',
              )}
              onClick={() => setSelected(file.path)}
            >
              <FileTextIcon className="size-3.5 shrink-0 text-muted-foreground" />
              <span className="min-w-0 flex-1 truncate font-mono text-xs">
                {file.path}
              </span>
              <span className="text-xs text-muted-foreground tabular-nums">
                {formatFileSize(file.size ?? 0)}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {tree.data?.truncated ? (
        <p className="text-xs text-muted-foreground">
          {t('detail.filesTruncated', { count: tree.data.entries.length })}
        </p>
      ) : null}

      <section aria-label={t('detail.preview')} className="grid gap-1.5">
        {selected === null ? (
          <p className="text-sm text-muted-foreground">
            {t('detail.previewHint')}
          </p>
        ) : preview.isLoading ? (
          <p role="status" className="text-sm text-muted-foreground">
            {t('detail.loading')}
          </p>
        ) : preview.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {t('detail.previewFailed')}
          </p>
        ) : preview.data?.binary ? (
          <p className="text-sm text-muted-foreground">
            {t('detail.previewBinary')}
          </p>
        ) : (
          <>
            <pre className="max-h-96 overflow-auto rounded-md border bg-muted/40 p-3 font-mono text-xs leading-5 whitespace-pre-wrap break-words">
              {preview.data?.content}
            </pre>
            {preview.data?.truncated ? (
              <p className="text-xs text-muted-foreground">
                {t('detail.previewTruncated')}
              </p>
            ) : null}
          </>
        )}
      </section>
    </div>
  )
}
