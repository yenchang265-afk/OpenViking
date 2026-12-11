import i18n from '#legacy/i18n/core'

export function asRecord(v: unknown): Record<string, unknown> {
  return v !== null && typeof v === 'object' && !Array.isArray(v)
    ? (v as Record<string, unknown>)
    : {}
}

export function asArray(v: unknown): unknown[] {
  return Array.isArray(v) ? v : []
}

export function asNumber(v: unknown): number {
  return typeof v === 'number' && Number.isFinite(v) ? v : 0
}

export function asString(v: unknown): string {
  return typeof v === 'string' ? v : ''
}

export function formatNumber(value: unknown): string {
  return asNumber(value).toLocaleString(i18n.resolvedLanguage ?? i18n.language)
}

/** Format a 0–1 ratio as a percentage with at most one decimal, e.g. "2.5%". */
export function formatPercent(ratio: unknown): string {
  return new Intl.NumberFormat(i18n.resolvedLanguage ?? i18n.language, {
    maximumFractionDigits: 1,
    style: 'percent',
  }).format(asNumber(ratio))
}

export function parseDateKey(value: string | undefined): Date {
  const fallback = new Date()
  if (!value) return fallback
  const [year, month, day] = value.split('-').map(Number)
  if (!year || !month || !day) return fallback
  return new Date(year, month - 1, day)
}

export function getViewerTimezone(): string {
  // Falls back to UTC when Intl is unavailable or returns an empty string
  // (e.g. very old Safari, jest jsdom edge cases).
  try {
    // eslint-disable-next-line studio-i18n/explicit-locale -- Read the browser timezone; no date is displayed.
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
  } catch {
    return 'UTC'
  }
}

function formatDateInTimezone(d: Date, timeZone: string): string {
  // `en-CA` produces YYYY-MM-DD, which matches the backend `date` query
  // parameter shape exactly.
  return new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(d)
}

export function getLastDaysRange(
  days: number,
  timeZone?: string,
): {
  endDate: string
  startDate: string
} {
  const tz = timeZone ?? getViewerTimezone()
  const endDate = formatDateInTimezone(new Date(), tz)
  // Use UTC only for calendar arithmetic on the viewer's date, not elapsed time.
  const earlier = new Date(`${endDate}T00:00:00Z`)
  earlier.setUTCDate(earlier.getUTCDate() - (days - 1))
  return {
    endDate,
    startDate: earlier.toISOString().slice(0, 10),
  }
}

/** The range a series response covers, falling back to the requested days. */
export function getSeriesRange(
  data: { end_date?: string; start_date?: string } | undefined,
  days: number,
): { endDate: string; startDate: string } {
  if (data?.start_date && data.end_date) {
    return { endDate: data.end_date, startDate: data.start_date }
  }
  return getLastDaysRange(days)
}

/** Format two YYYY-MM-DD keys as a localized range, e.g. "Oct 14 – 27, 2026". */
export function formatDateRange(startDate: string, endDate: string): string {
  const formatter = new Intl.DateTimeFormat(
    i18n.resolvedLanguage ?? i18n.language,
    { day: 'numeric', month: 'short', year: 'numeric' },
  )
  return formatter.formatRange(parseDateKey(startDate), parseDateKey(endDate))
}

export function formatShortDate(value: string): string {
  if (!value) return '--'
  const date = new Date(`${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleDateString(i18n.resolvedLanguage ?? i18n.language, {
    day: '2-digit',
    month: '2-digit',
  })
}

/** Format a UTC instant as a viewer-local time, with the date when asked. */
export function formatTpmTime(value: string, withDate: boolean): string {
  const date = new Date(value)
  if (!value || Number.isNaN(date.getTime())) return value
  return date.toLocaleString(i18n.resolvedLanguage ?? i18n.language, {
    ...(withDate ? { day: '2-digit', month: '2-digit' } : {}),
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function isDisabledPayload(value: unknown): boolean {
  return asRecord(value).enabled === false
}
