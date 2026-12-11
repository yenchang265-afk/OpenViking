import en from './locales/en'
import zhTW from './locales/zh-TW'

export const defaultLanguage = 'en' as const

export const resources = {
  en,
  'zh-TW': zhTW,
} as const

export type SupportedLanguage = keyof typeof resources

export const supportedLanguages = Object.keys(resources) as SupportedLanguage[]

export function isSupportedLanguage(
  language: string,
): language is SupportedLanguage {
  return (supportedLanguages as readonly string[]).includes(language)
}

export function normalizeLanguage(language: string): string {
  const trimmed = language.trim()
  const primary = trimmed.toLowerCase().split(/[-_]/)[0]
  if (primary === 'zh') return 'zh-TW'
  if (primary === 'en') return 'en'
  return trimmed
}
