import { ChevronDown, ChevronUp, FileIcon } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'

import type { ResourceUploadTask } from '#legacy/features/workbench/resources/hooks/use-resource-upload'
import { formatFileSize } from '#legacy/features/workbench/resources/lib/upload'
import { cn } from '#legacy/shared/lib/utils'
import { Badge } from '#legacy/shared/ui/badge'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '#legacy/shared/ui/dialog'
import { isCancellableUpload } from '#legacy/features/workbench/resources/lib/resource-upload-tasks'
import { Button } from '#legacy/shared/ui/button'

function TaskStatusBadge({
  status,
  progress,
}: Pick<ResourceUploadTask, 'status' | 'progress'>) {
  const { t } = useTranslation('resources')

  if (status === 'success') {
    return (
      <Badge
        data-task-status
        variant="secondary"
        className="bg-emerald-500/12 text-emerald-400"
      >
        {t('processingTasks.status.success')}
      </Badge>
    )
  }

  if (status === 'pending_approval') {
    return (
      <Badge
        data-task-status
        variant="secondary"
        className="bg-amber-500/12 text-amber-500"
      >
        {t('processingTasks.status.pendingApproval')}
      </Badge>
    )
  }

  if (status === 'failed') {
    return (
      <Badge
        data-task-status
        variant="secondary"
        className="bg-rose-500/12 text-destructive"
      >
        {t('processingTasks.status.failed')}
      </Badge>
    )
  }

  if (status === 'cancelled') {
    return (
      <Badge
        data-task-status
        variant="secondary"
        className="text-muted-foreground"
      >
        {t('processingTasks.status.cancelled')}
      </Badge>
    )
  }

  // Waiting for earlier files in the queue; nothing sent yet.
  if (status === 'pending') {
    return (
      <Badge
        data-task-status
        variant="secondary"
        className="text-muted-foreground"
      >
        {t('processingTasks.status.pending')}
      </Badge>
    )
  }

  // Sending data from this tab; the import has not started yet.
  if (status === 'uploading') {
    return (
      <Badge
        data-task-status
        variant="secondary"
        className="bg-sky-500/12 text-sky-400 tabular-nums"
      >
        {typeof progress === 'number'
          ? t('processingTasks.status.uploadingProgress', { progress })
          : t('processingTasks.status.uploading')}
      </Badge>
    )
  }

  return (
    <Badge
      data-task-status
      variant="secondary"
      className="bg-amber-500/12 text-amber-300"
    >
      {t('processingTasks.status.processing')}
    </Badge>
  )
}

type UploadTaskDialogProps = {
  open: boolean
  onOpenChange: (open: boolean) => void
  tasks: ResourceUploadTask[]
  /** Offers a cancel button for local uploads still queued or sending data. */
  onCancelTask?: (taskId: string) => void
}

export function UploadTaskDialog({
  open,
  onOpenChange,
  tasks,
  onCancelTask,
}: UploadTaskDialogProps) {
  const { t } = useTranslation('resources')
  const [expandedTaskIds, setExpandedTaskIds] = useState<Set<string>>(new Set())

  const sortedTasks = useMemo(
    () => [...tasks].sort((a, b) => b.createdAt - a.createdAt),
    [tasks],
  )

  const toggleTask = (taskId: string) => {
    setExpandedTaskIds((prev) => {
      const next = new Set(prev)
      if (next.has(taskId)) {
        next.delete(taskId)
      } else {
        next.add(taskId)
      }
      return next
    })
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[min(80vh,640px)] gap-0 overflow-hidden p-0 sm:max-w-3xl">
        <DialogHeader className="border-b px-4 py-5 pr-14 sm:px-6 sm:pr-16">
          <DialogTitle className="truncate text-xl">
            {t('processingTasks.title')}
          </DialogTitle>
        </DialogHeader>

        <div className="max-h-[calc(min(80vh,640px)-5.5rem)] overflow-y-auto px-4 py-5 sm:px-6">
          {sortedTasks.length === 0 ? (
            <div className="flex min-h-40 items-center justify-center text-sm text-muted-foreground">
              {t('processingTasks.empty')}
            </div>
          ) : (
            <div className="overflow-hidden rounded-lg border border-border/60 bg-muted/10">
              <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 border-b border-border/60 px-3 py-3 text-xs font-medium text-muted-foreground sm:grid-cols-[minmax(0,1fr)_140px_96px] sm:gap-4 sm:px-4">
                <div>{t('processingTasks.columns.fileName')}</div>
                <div>{t('processingTasks.columns.status')}</div>
                <div className="hidden sm:block">
                  {t('processingTasks.columns.size')}
                </div>
              </div>

              <div>
                {sortedTasks.map((task) => {
                  const isFailed = task.status === 'failed'
                  const isExpanded = expandedTaskIds.has(task.id)
                  const hasDetail =
                    isFailed &&
                    (task.errorCode || task.errorMessage || task.errorDetail)
                  const fileSizeLabel =
                    typeof task.fileSize === 'number'
                      ? formatFileSize(task.fileSize)
                      : '-'

                  return (
                    <div
                      key={task.id}
                      data-task-row
                      className="border-b border-border/50 last:border-b-0"
                    >
                      <div
                        className={cn(
                          'grid grid-cols-[minmax(0,1fr)_auto] gap-3 px-3 py-3 text-sm sm:grid-cols-[minmax(0,1fr)_140px_96px] sm:gap-4 sm:px-4',
                          isFailed && 'bg-rose-500/6',
                        )}
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <FileIcon className="size-4 shrink-0 text-muted-foreground" />
                            <span className="truncate font-medium">
                              {task.fileName}
                            </span>
                          </div>
                          {/* The size column is hidden on narrow screens. */}
                          <div className="mt-0.5 pl-6 text-xs text-muted-foreground sm:hidden">
                            {fileSizeLabel}
                          </div>
                        </div>

                        <div className="flex items-center gap-2">
                          <TaskStatusBadge
                            status={task.status}
                            progress={task.progress}
                          />
                          {onCancelTask && isCancellableUpload(task) ? (
                            <Button
                              type="button"
                              variant="ghost"
                              size="xs"
                              onClick={() => onCancelTask(task.id)}
                              aria-label={t('processingTasks.cancelAria', {
                                name: task.fileName,
                              })}
                            >
                              {t('processingTasks.cancel')}
                            </Button>
                          ) : null}
                          {hasDetail ? (
                            <button
                              type="button"
                              className="inline-flex items-center text-muted-foreground transition-colors hover:text-foreground"
                              onClick={() => toggleTask(task.id)}
                              aria-label={t('processingTasks.toggleError')}
                            >
                              {isExpanded ? (
                                <ChevronUp className="size-4" />
                              ) : (
                                <ChevronDown className="size-4" />
                              )}
                            </button>
                          ) : null}
                        </div>

                        <div className="hidden items-center text-muted-foreground sm:flex">
                          {fileSizeLabel}
                        </div>
                      </div>

                      {hasDetail && isExpanded ? (
                        <div className="space-y-1 break-words border-t border-border/40 bg-rose-500/6 px-3 py-3 text-sm sm:px-10">
                          {task.errorCode ? (
                            <div className="font-mono text-foreground">
                              {task.errorCode}
                            </div>
                          ) : null}
                          {task.errorMessage ? (
                            <div className="text-foreground">
                              {task.errorMessage}
                            </div>
                          ) : null}
                          {task.errorDetail &&
                          task.errorDetail !== task.errorMessage ? (
                            <div className="font-mono text-xs text-foreground">
                              {task.errorDetail}
                            </div>
                          ) : null}
                        </div>
                      ) : null}
                    </div>
                  )
                })}
              </div>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}
