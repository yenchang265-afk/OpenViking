import * as React from 'react'
import { useTranslation } from 'react-i18next'

import { Button } from '#legacy/shared/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '#legacy/shared/ui/dialog'
import { Input } from '#legacy/shared/ui/input'
import { Label } from '#legacy/shared/ui/label'
import { Textarea } from '#legacy/shared/ui/textarea'

export type DecisionKind = 'approve' | 'reject' | 'withdraw'

export interface DecisionValues {
  note: string
  to: string
}

export interface DecisionDialogProps {
  kind: DecisionKind | null
  submitter: string
  /** Bulk decisions cannot change the storage location. */
  allowTarget: boolean
  pending: boolean
  onCancel: () => void
  onConfirm: (values: DecisionValues) => void
}

const MAX_NOTE = 2000

export function DecisionDialog({
  kind,
  submitter,
  allowTarget,
  pending,
  onCancel,
  onConfirm,
}: DecisionDialogProps) {
  const { t } = useTranslation('approvals')
  const id = React.useId()
  const [note, setNote] = React.useState('')
  const [to, setTo] = React.useState('')

  React.useEffect(() => {
    if (kind) {
      setNote('')
      setTo('')
    }
  }, [kind])

  const noteRequired = kind === 'reject'
  const canSubmit = !pending && (!noteRequired || note.trim().length > 0)

  return (
    <Dialog
      open={kind !== null}
      onOpenChange={(open) => {
        if (!open && !pending) onCancel()
      }}
    >
      <DialogContent>
        <form
          className="grid gap-4"
          onSubmit={(event) => {
            event.preventDefault()
            if (canSubmit) onConfirm({ note, to })
          }}
        >
          <DialogHeader>
            <DialogTitle>{kind ? t(`actions.${kind}Title`) : null}</DialogTitle>
            <DialogDescription>
              {kind
                ? t(`actions.${kind}Description`, { user: submitter })
                : null}
            </DialogDescription>
          </DialogHeader>

          {kind === 'approve' && allowTarget ? (
            <div className="grid gap-1.5">
              <Label htmlFor={`${id}-to`}>{t('actions.targetOverride')}</Label>
              <Input
                id={`${id}-to`}
                value={to}
                placeholder={t('actions.targetPlaceholder')}
                className="font-mono text-xs"
                onChange={(event) => setTo(event.target.value)}
              />
              <p className="text-xs text-muted-foreground">
                {t('actions.targetHint')}
              </p>
            </div>
          ) : null}

          {kind !== 'withdraw' ? (
            <div className="grid gap-1.5">
              <Label htmlFor={`${id}-note`}>{t('actions.note')}</Label>
              <Textarea
                id={`${id}-note`}
                value={note}
                maxLength={MAX_NOTE}
                required={noteRequired}
                aria-required={noteRequired}
                placeholder={
                  noteRequired
                    ? t('actions.noteRequired')
                    : t('actions.notePlaceholder')
                }
                onChange={(event) => setNote(event.target.value)}
              />
            </div>
          ) : null}

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={pending}
              onClick={onCancel}
            >
              {t('actions.cancel')}
            </Button>
            <Button
              type="submit"
              variant={kind === 'approve' ? 'default' : 'destructive'}
              disabled={!canSubmit}
            >
              {kind ? t(`actions.${kind}`) : null}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
