import { ApprovalsRoute } from '#legacy/features/workbench/approvals/page'
import { createFileRoute } from '@tanstack/react-router'

export const Route = createFileRoute('/approvals')({
  component: ApprovalsRoute,
})
