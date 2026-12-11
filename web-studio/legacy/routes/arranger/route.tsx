import { ArrangerPage } from '#legacy/features/workbench/arranger/page'
import type { ArrangerSearch } from '#legacy/features/workbench/arranger/page'
import { createFileRoute } from '@tanstack/react-router'

export const Route = createFileRoute('/arranger')({
  validateSearch: (search: Record<string, unknown>): ArrangerSearch => ({
    selected: typeof search.selected === 'string' ? search.selected : undefined,
    uri: typeof search.uri === 'string' ? search.uri : undefined,
  }),
  component: ArrangerPage,
})
