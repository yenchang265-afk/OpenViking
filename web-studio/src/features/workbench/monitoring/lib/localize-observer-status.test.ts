import type { TFunction } from 'i18next'
import { describe, expect, it } from 'vitest'

import { localizeObserverStatusBlocks } from '#/features/workbench/monitoring/lib/localize-observer-status'

const translations: Record<string, string> = {
  'detail.columns.contextType': '上下文型別',
  'detail.columns.metric': '指標',
  'detail.columns.queries': '查詢次數',
  'detail.columns.value': '數值',
  'detail.metrics.totalOperations': '操作總數',
  'detail.statusText.mount': '掛載點：{{path}}（外掛：{{plugin}}）',
  'detail.values.total': '合計',
  'detail.values.unknown': '未知',
  'queue.totalRow': '合計',
}

const t = ((key: string, options?: Record<string, unknown>) => {
  let value = translations[key] ?? key
  for (const [name, replacement] of Object.entries(options ?? {})) {
    value = value.replace(`{{${name}}}`, String(replacement))
  }
  return value
}) as TFunction<'monitoringPage'>

describe('localizeObserverStatusBlocks', () => {
  it('localizes registered observer labels and preserves technical values', () => {
    expect(
      localizeObserverStatusBlocks(
        [
          {
            headers: ['Metric', 'Value'],
            kind: 'table',
            rows: [['Total Operations', '12']],
          },
          {
            headers: ['Context Type', 'Queries'],
            kind: 'table',
            rows: [
              ['unknown', '8'],
              ['resource', '4'],
            ],
          },
          {
            kind: 'text',
            value: 'Mount: /local (plugin: localfs)',
          },
        ],
        t,
      ),
    ).toEqual([
      {
        headers: ['指標', '數值'],
        kind: 'table',
        rows: [['操作總數', '12']],
      },
      {
        headers: ['上下文型別', '查詢次數'],
        kind: 'table',
        rows: [
          ['未知', '8'],
          ['resource', '4'],
        ],
      },
      {
        kind: 'text',
        value: '掛載點：/local（外掛：localfs）',
      },
    ])
  })

  it('localizes total rows only in summary columns', () => {
    const [block] = localizeObserverStatusBlocks(
      [
        {
          headers: ['Queue', 'Collection', 'Provider', 'Model', 'Operation'],
          kind: 'table',
          rows: [['TOTAL', 'TOTAL', 'TOTAL', 'TOTAL', 'TOTAL']],
        },
      ],
      t,
    )

    expect(block).toMatchObject({
      rows: [['合計', '合計', 'TOTAL', 'TOTAL', 'TOTAL']],
    })
  })
})
