import { lazy, Suspense, useState } from 'react'

import { Skeleton } from '#legacy/shared/ui/skeleton'
import { cn } from '#legacy/shared/lib/utils'
import i18n from '#legacy/i18n/core'

import { TOKEN_COLORS } from '#legacy/features/workbench/home/constants/dashboard'
import type {
  HomeT,
  ModelRequestRate,
  TokenRateWindow,
} from '#legacy/features/workbench/home/types/dashboard'
import {
  formatTpmTime,
  isDisabledPayload,
} from '#legacy/features/workbench/home/lib/format'
import {
  MODEL_REQUEST_SOURCES,
  normalizeModelRequestRate,
} from '#legacy/features/workbench/home/lib/normalize'
import type { ModelRequestSource } from '#legacy/features/workbench/home/lib/normalize'
import { EmptyState, Panel, SectionHeading, StaleNotice } from './panel'
import { TPM_WINDOWS } from './tpm-trend-panel'
import type { TrendSeries } from './tpm-trend-chart'

const TpmTrendChart = lazy(() =>
  import('./tpm-trend-chart').then((module) => ({
    default: module.TpmTrendChart,
  })),
)

export type RateUnit = 'rpm' | 'rps'
const RATE_UNITS: RateUnit[] = ['rpm', 'rps']

const MODEL_COLORS: Record<ModelRequestSource, string> = {
  bot: TOKEN_COLORS.botInput,
  embedding: TOKEN_COLORS.embedding,
  rerank: TOKEN_COLORS.rerank,
  vlm: TOKEN_COLORS.input,
}

const SERIES: TrendSeries[] = MODEL_REQUEST_SOURCES.map((key) => ({
  color: MODEL_COLORS[key],
  key,
  label: `rpmTrend.models.${key}`,
}))

/** Scale a per-minute rate to the selected unit; formatting does the rounding. */
function toUnit(perMinute: number, unit: RateUnit): number {
  return unit === 'rps' ? perMinute / 60 : perMinute
}

/**
 * Keep low rates readable: values under 10 show up to three significant
 * digits (0.2 RPM is 0.00333 RPS), larger ones at most one decimal.
 */
export function formatRate(value: number): string {
  const locale = i18n.resolvedLanguage ?? i18n.language
  const options: Intl.NumberFormatOptions =
    Math.abs(value) >= 10
      ? { maximumFractionDigits: 1 }
      : { maximumSignificantDigits: 3 }
  return new Intl.NumberFormat(locale, options).format(value)
}

function Toggle<T extends string>({
  label,
  labelFor,
  onChange,
  options,
  value,
}: {
  label: string
  labelFor: (option: T) => string
  onChange: (option: T) => void
  options: readonly T[]
  value: T
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="inline-flex shrink-0 rounded-lg border border-border/70 p-0.5"
    >
      {options.map((option) => (
        <button
          key={option}
          type="button"
          aria-pressed={option === value}
          onClick={() => onChange(option)}
          className={cn(
            'min-h-8 rounded-md px-3 text-xs font-medium tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring',
            option === value
              ? 'bg-muted text-foreground'
              : 'text-muted-foreground hover:text-foreground',
          )}
        >
          {labelFor(option)}
        </button>
      ))}
    </div>
  )
}

export function RpmTrendPanel({
  data,
  disabled: disabledProp,
  disabledMessage,
  isError,
  isLoading,
  isRefreshing = false,
  onWindowChange,
  staleMessage,
  t,
  window,
}: {
  data: ModelRequestRate | undefined
  disabled?: boolean
  disabledMessage?: string
  isError: boolean
  isLoading: boolean
  /** Previous window's data is shown while the selected window loads. */
  isRefreshing?: boolean
  onWindowChange: (window: TokenRateWindow) => void
  staleMessage?: string
  t: HomeT
  window: TokenRateWindow
}) {
  const [unit, setUnit] = useState<RateUnit>('rpm')
  const disabled = Boolean(disabledProp) || isDisabledPayload(data)
  const series = normalizeModelRequestRate(data)
  const items = series.items.map((item) => ({
    ...Object.fromEntries(
      MODEL_REQUEST_SOURCES.map((key) => [key, toUnit(item[key], unit)]),
    ),
    peak_total: toUnit(item.peak_total, unit),
    start: item.start,
    total: toUnit(item.total, unit),
  }))

  return (
    <Panel>
      <SectionHeading
        action={
          <div className="flex flex-wrap gap-2">
            <Toggle
              label={t('rpmTrend.unit')}
              labelFor={(value) => t(`rpmTrend.units.${value}`)}
              onChange={setUnit}
              options={RATE_UNITS}
              value={unit}
            />
            <Toggle
              label={t('rpmTrend.window')}
              labelFor={(value) => t(`tpmTrend.windows.${value}`)}
              onChange={onWindowChange}
              options={TPM_WINDOWS}
              value={window}
            />
          </div>
        }
        description={t('rpmTrend.description')}
        title={t('rpmTrend.title')}
      />

      {isLoading ? (
        <Skeleton className="h-72 w-full" />
      ) : isError ? (
        <EmptyState>{t('requestFailed')}</EmptyState>
      ) : disabled ? (
        <EmptyState>{disabledMessage ?? t('usageDisabled')}</EmptyState>
      ) : !series.peak ? (
        <EmptyState>{t('rpmTrend.empty')}</EmptyState>
      ) : (
        <div
          aria-busy={isRefreshing}
          className={cn(
            'transition-opacity',
            isRefreshing && 'pointer-events-none opacity-50',
          )}
        >
          {staleMessage ? (
            <div className="mb-3">
              <StaleNotice message={staleMessage} />
            </div>
          ) : null}
          <dl className="mb-3 grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-border/60 px-4 py-3">
              <dt className="text-xs text-muted-foreground">
                {t(unit === 'rps' ? 'rpmTrend.peakRps' : 'rpmTrend.peakRpm')}
              </dt>
              <dd className="mt-1 flex flex-wrap items-baseline gap-x-2">
                <span className="text-2xl font-bold tabular-nums">
                  {formatRate(toUnit(series.peak.total, unit))}
                </span>
                <span className="text-xs tabular-nums text-muted-foreground">
                  {formatTpmTime(series.peak.minute, true)}
                </span>
              </dd>
            </div>
            <div className="rounded-xl border border-border/60 px-4 py-3">
              <dt className="text-xs text-muted-foreground">
                {t(
                  unit === 'rps'
                    ? 'rpmTrend.averageRps'
                    : 'rpmTrend.averageRpm',
                )}
              </dt>
              <dd className="mt-1 text-2xl font-bold tabular-nums">
                {formatRate(toUnit(series.averageTotal, unit))}
              </dd>
            </div>
          </dl>
          <dl className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {MODEL_REQUEST_SOURCES.map((key) => (
              <div
                key={key}
                className="rounded-xl border border-border/60 px-3 py-2"
              >
                <dt className="flex items-center gap-2 text-xs text-muted-foreground">
                  <span
                    aria-hidden
                    className="size-2 rounded-full"
                    style={{ backgroundColor: MODEL_COLORS[key] }}
                  />
                  {t(`rpmTrend.models.${key}`)}
                </dt>
                <dd className="mt-0.5 text-lg font-semibold tabular-nums">
                  {formatRate(toUnit(series.averages[key], unit))}
                </dd>
              </div>
            ))}
          </dl>
          <Suspense fallback={<Skeleton className="h-72 w-full" />}>
            <TpmTrendChart
              bucketMinutes={series.bucketMinutes}
              formatValue={formatRate}
              items={items}
              series={SERIES}
              t={t}
            />
          </Suspense>
        </div>
      )}
    </Panel>
  )
}
