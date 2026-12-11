import { Link } from '@tanstack/react-router'
import { ArrowRight, Coins, Database, Gauge, Search, Zap } from 'lucide-react'
import type { ComponentType, ReactNode } from 'react'
import { useEffect, useRef } from 'react'

import { formatHitRate } from '#legacy/shared/lib/cache-stats'
import type { CacheStats } from '#legacy/shared/lib/cache-stats'
import { Skeleton } from '#legacy/shared/ui/skeleton'

import {
  DetailRow,
  Panel,
  StaleNotice,
} from '#legacy/features/workbench/home/components/panel'
import { asNumber, formatNumber } from '#legacy/features/workbench/home/lib/format'
import type {
  ContextCounts,
  HomeT,
  RetrievalCounts,
  TokenCounts,
  TokensPerMinute,
} from '#legacy/features/workbench/home/types/dashboard'

function parseDisplayNumber(value: string): number | null {
  const normalized = value.replace(/,/g, '').trim()
  if (!normalized) return null
  const numeric = Number(normalized)
  return Number.isFinite(numeric) ? numeric : null
}

function easeOutCubic(value: number): number {
  return 1 - Math.pow(1 - value, 3)
}

export function MetricPanel({
  children,
  description,
  errorHint,
  icon: Icon,
  isError,
  isLoading,
  staleMessage,
  subtitle,
  title,
  value,
}: {
  children?: ReactNode
  description: string
  /** Shown under the dash on error when no page-level banner explains it. */
  errorHint?: string
  icon: ComponentType<{ className?: string }>
  isError?: boolean
  isLoading?: boolean
  staleMessage?: string
  subtitle?: string
  title: string
  value: string
}) {
  const valueRef = useRef<HTMLSpanElement>(null)
  const previousValueRef = useRef<string | null>(null)

  useEffect(() => {
    if (isLoading || isError) return
    const el = valueRef.current
    if (!el) return

    const target = parseDisplayNumber(value)
    if (
      target === null ||
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      el.textContent = value
      previousValueRef.current = value
      return
    }

    if (previousValueRef.current === value) {
      el.textContent = value
      return
    }

    const current =
      previousValueRef.current === null
        ? 0
        : (parseDisplayNumber(previousValueRef.current) ?? target)
    previousValueRef.current = value

    const startedAt = performance.now()
    const duration = 700
    let frame = 0

    const tick = (now: number) => {
      const progress = Math.min(1, (now - startedAt) / duration)
      const next = current + (target - current) * easeOutCubic(progress)
      el.textContent = formatNumber(Math.round(next))
      if (progress < 1) {
        frame = requestAnimationFrame(tick)
      } else {
        el.textContent = value
      }
    }

    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [isError, isLoading, value])

  return (
    <Panel className="flex min-h-[168px] flex-col p-4 sm:p-5">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="truncate text-sm font-semibold tracking-normal text-muted-foreground">
              {title}
            </h2>
            {subtitle ? (
              <p className="mt-0.5 truncate text-xs text-muted-foreground">
                {subtitle}
              </p>
            ) : null}
            <p className="sr-only">{description}</p>
          </div>
          <span className="flex size-7 shrink-0 items-center justify-center text-muted-foreground">
            <Icon className="size-4" />
          </span>
        </div>

        {isLoading ? (
          <Skeleton className="mt-4 h-10 w-24" />
        ) : isError ? (
          <>
            <div className="mt-4 text-4xl font-bold leading-none text-muted-foreground">
              —
            </div>
            {errorHint ? (
              <p className="mt-2 text-xs text-destructive">{errorHint}</p>
            ) : null}
          </>
        ) : (
          <div className="mt-4 wrap-anywhere text-4xl font-bold leading-none tracking-normal tabular-nums text-foreground">
            <span ref={valueRef}>{value}</span>
          </div>
        )}
        {staleMessage && !isLoading && !isError ? (
          <div className="mt-2">
            <StaleNotice message={staleMessage} />
          </div>
        ) : null}
      </div>

      {children && !isLoading && !isError ? (
        <div className="mt-4 grid grid-cols-[repeat(auto-fit,minmax(140px,1fr))] gap-x-5 gap-y-1">
          {children}
        </div>
      ) : null}
    </Panel>
  )
}

export function ContextDataPanel({
  data,
  disabled,
  disabledMessage,
  isError,
  isLoading,
  staleMessage,
  t,
}: {
  data: ContextCounts | undefined
  disabled: boolean
  disabledMessage: string
  isError: boolean
  isLoading: boolean
  staleMessage?: string
  t: HomeT
}) {
  const total = asNumber(data?.total)
  return (
    <MetricPanel
      description={t('contextData.description')}
      icon={Database}
      isError={isError}
      isLoading={isLoading}
      staleMessage={staleMessage}
      title={t('contextData.title')}
      value={disabled ? '—' : formatNumber(total)}
    >
      {disabled ? (
        <p className="text-xs text-muted-foreground">{disabledMessage}</p>
      ) : (
        <>
          <DetailRow
            label={t('contextData.files')}
            value={formatNumber(data?.files)}
          />
          <DetailRow
            label={t('contextData.skills')}
            value={formatNumber(data?.skills)}
          />
          <DetailRow
            label={t('contextData.memories')}
            value={formatNumber(data?.memories)}
          />
        </>
      )}
    </MetricPanel>
  )
}

export function TodayTokensPanel({
  data,
  disabled,
  disabledMessage,
  isError,
  isLoading,
  staleMessage,
  t,
}: {
  data: TokenCounts | undefined
  disabled: boolean
  disabledMessage: string
  isError: boolean
  isLoading: boolean
  staleMessage?: string
  t: HomeT
}) {
  const total = asNumber(data?.total)
  return (
    <MetricPanel
      description={t('todayTokens.description')}
      icon={Coins}
      isError={isError}
      isLoading={isLoading}
      staleMessage={staleMessage}
      title={t('todayTokens.title')}
      value={disabled ? '—' : formatNumber(total)}
    >
      {disabled ? (
        <p className="text-xs text-muted-foreground">{disabledMessage}</p>
      ) : (
        <>
          <DetailRow
            label={t('todayTokens.vlmInput')}
            value={formatNumber(data?.vlm_input)}
          />
          <DetailRow
            label={t('todayTokens.vlmOutput')}
            value={formatNumber(data?.vlm_output)}
          />
          <DetailRow
            label={t('todayTokens.embeddingInput')}
            value={formatNumber(data?.embedding_input)}
          />
          <DetailRow
            label={t('todayTokens.botInput')}
            value={formatNumber(data?.bot_input)}
          />
          <DetailRow
            label={t('todayTokens.botOutput')}
            value={formatNumber(data?.bot_output)}
          />
        </>
      )}
    </MetricPanel>
  )
}

export function TokensPerMinutePanel({
  data,
  disabled,
  disabledMessage,
  isError,
  isLoading,
  staleMessage,
  t,
}: {
  data: TokensPerMinute | undefined
  disabled: boolean
  disabledMessage: string
  isError: boolean
  isLoading: boolean
  staleMessage?: string
  t: HomeT
}) {
  const total = asNumber(data?.total)
  const windowMinutes = asNumber(data?.window_minutes)
  return (
    <MetricPanel
      description={t('tokensPerMinute.description', {
        minutes: windowMinutes,
      })}
      icon={Gauge}
      isError={isError}
      isLoading={isLoading}
      staleMessage={staleMessage}
      subtitle={
        windowMinutes > 0 && !disabled
          ? t('tokensPerMinute.window', { minutes: windowMinutes })
          : undefined
      }
      title={t('tokensPerMinute.title')}
      value={disabled ? '—' : formatNumber(total)}
    >
      {disabled ? (
        <p className="text-xs text-muted-foreground">{disabledMessage}</p>
      ) : (
        <>
          <DetailRow
            label={t('tokensPerMinute.vlmInput')}
            value={formatNumber(data?.vlm_input)}
          />
          <DetailRow
            label={t('tokensPerMinute.vlmOutput')}
            value={formatNumber(data?.vlm_output)}
          />
          <DetailRow
            label={t('tokensPerMinute.embeddingInput')}
            value={formatNumber(data?.embedding_input)}
          />
          <DetailRow
            label={t('tokensPerMinute.botInput')}
            value={formatNumber(data?.bot_input)}
          />
          <DetailRow
            label={t('tokensPerMinute.botOutput')}
            value={formatNumber(data?.bot_output)}
          />
        </>
      )}
    </MetricPanel>
  )
}

export function TodayRetrievalsPanel({
  data,
  disabled,
  disabledMessage,
  isError,
  isLoading,
  staleMessage,
  t,
}: {
  data: RetrievalCounts | undefined
  disabled: boolean
  disabledMessage: string
  isError: boolean
  isLoading: boolean
  staleMessage?: string
  t: HomeT
}) {
  const total = asNumber(data?.total)
  return (
    <MetricPanel
      description={t('todayRetrievals.description')}
      icon={Search}
      isError={isError}
      isLoading={isLoading}
      staleMessage={staleMessage}
      title={t('todayRetrievals.title')}
      value={disabled ? '—' : formatNumber(total)}
    >
      {disabled ? (
        <p className="text-xs text-muted-foreground">{disabledMessage}</p>
      ) : (
        <>
          <DetailRow
            label={t('todayRetrievals.find')}
            value={formatNumber(data?.find)}
          />
          <DetailRow
            label={t('todayRetrievals.search')}
            value={formatNumber(data?.search)}
          />
        </>
      )}
    </MetricPanel>
  )
}

export function CacheHitRatePanel({ data, t }: { data: CacheStats; t: HomeT }) {
  return (
    <MetricPanel
      description={t('cacheHitRate.description')}
      icon={Zap}
      title={t('cacheHitRate.title')}
      value={formatHitRate(data.hitRate)}
    >
      <DetailRow
        label={t('cacheHitRate.hits')}
        value={formatNumber(data.hits)}
      />
      <DetailRow
        label={t('cacheHitRate.misses')}
        value={formatNumber(data.misses)}
      />
      <DetailRow
        label={t('cacheHitRate.bypasses')}
        value={formatNumber(data.bypasses)}
      />
      <Link
        to="/monitoring"
        search={{ tab: 'cache' }}
        className="flex min-h-8 items-center gap-1 py-1.5 text-xs font-medium text-primary hover:underline"
      >
        {t('cacheHitRate.details')}
        <ArrowRight className="size-3" />
      </Link>
    </MetricPanel>
  )
}
