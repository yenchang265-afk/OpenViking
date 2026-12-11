// @vitest-environment jsdom

import type { PropsWithChildren } from 'react'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import type {
  HomeT,
  ModelRequestRate,
} from '#legacy/features/workbench/home/types/dashboard'
import { formatRate, RpmTrendPanel } from './rpm-trend-panel'

vi.mock('recharts', () => ({
  Area: ({ dataKey }: { dataKey: string }) => (
    <g data-testid={`area-${dataKey}`} />
  ),
  CartesianGrid: () => null,
  ComposedChart: ({
    children,
    data,
  }: PropsWithChildren<{ data: Array<Record<string, unknown>> }>) => (
    <svg data-first-vlm={String(data[0]?.vlm)}>{children}</svg>
  ),
  Line: ({ dataKey }: { dataKey: string }) => (
    <g data-testid={`line-${dataKey}`} />
  ),
  ResponsiveContainer: ({ children }: PropsWithChildren) => <>{children}</>,
  Tooltip: () => null,
  XAxis: () => null,
  YAxis: () => null,
}))

afterEach(cleanup)

const t = ((key: string) => key) as HomeT

const data: ModelRequestRate = {
  average_total: 90,
  averages: { bot: 0, embedding: 60, rerank: 6, vlm: 24 },
  bucket_minutes: 5,
  items: [
    {
      bot: 0,
      embedding: 60,
      peak_total: 300,
      rerank: 6,
      start: '2026-05-12T10:20:00+00:00',
      total: 90,
      vlm: 24,
    },
  ],
  peak: {
    bot: 0,
    embedding: 240,
    minute: '2026-05-12T10:21:00+00:00',
    rerank: 0,
    total: 300,
    vlm: 60,
  },
  window: '24h',
}

function renderPanel(props: Partial<Parameters<typeof RpmTrendPanel>[0]> = {}) {
  const onWindowChange = vi.fn()
  render(
    <RpmTrendPanel
      data={data}
      isError={false}
      isLoading={false}
      onWindowChange={onWindowChange}
      t={t}
      window="24h"
      {...props}
    />,
  )
  return onWindowChange
}

it('shows peak, average and per-model requests per minute', () => {
  renderPanel()
  expect(screen.getByText('300')).toBeTruthy()
  expect(screen.getByText('90')).toBeTruthy()
  // The per-model tiles render before the chart legend, which repeats labels.
  const [tile] = screen.getAllByText('rpmTrend.models.embedding')
  expect(tile.parentElement?.querySelector('dd')?.textContent).toBe('60')
})

it('plots each model as its own series', async () => {
  renderPanel()
  for (const key of ['vlm', 'embedding', 'rerank', 'bot']) {
    expect(await screen.findByTestId(`area-${key}`)).toBeTruthy()
  }
  expect(screen.getByTestId('line-peak_total')).toBeTruthy()
})

it('converts every value to requests per second', async () => {
  renderPanel()
  fireEvent.click(screen.getByRole('button', { name: 'rpmTrend.units.rps' }))
  expect(
    screen
      .getByRole('button', { name: 'rpmTrend.units.rps' })
      .getAttribute('aria-pressed'),
  ).toBe('true')
  expect(screen.getByText('5')).toBeTruthy() // peak 300 / 60
  expect(screen.getByText('1.5')).toBeTruthy() // average 90 / 60
  expect(screen.getByText('rpmTrend.peakRps')).toBeTruthy()
  const chart = (await screen.findByTestId('area-vlm')).closest('svg')
  expect(chart?.getAttribute('data-first-vlm')).toBe('0.4') // 24 / 60
})

it('keeps low request rates visible instead of rounding them to zero', () => {
  expect(formatRate(0.2 / 60)).toBe('0.00333')
  expect(formatRate(0.033)).toBe('0.033')
  expect(formatRate(1234.56)).toBe('1,234.6')
})

it('switches the window from the toggle', () => {
  const onWindowChange = renderPanel()
  fireEvent.click(screen.getByRole('button', { name: 'tpmTrend.windows.1h' }))
  expect(onWindowChange).toHaveBeenCalledWith('1h')
})

it('explains when the window has no calls yet', () => {
  renderPanel({ data: { ...data, items: [], peak: null } })
  expect(screen.getByText('rpmTrend.empty')).toBeTruthy()
})

it('shows the unavailable message when usage is disabled', () => {
  renderPanel({ data: { enabled: false }, disabledMessage: 'off' })
  expect(screen.getByText('off')).toBeTruthy()
})

it('flags data left over from a failed refresh', () => {
  renderPanel({ staleMessage: 'stale' })
  expect(screen.getByRole('status').textContent).toBe('stale')
})
