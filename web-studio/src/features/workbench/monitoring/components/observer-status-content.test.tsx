// @vitest-environment jsdom

import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ObserverStatusContent } from '#/features/workbench/monitoring/components/observer-status-content'

const translations: Record<string, string> = {
  'detail.columns.contextType': '上下文型別',
  'detail.columns.count': '次數',
  'detail.columns.metric': '指標',
  'detail.columns.operation': '操作',
  'detail.columns.queries': '查詢次數',
  'detail.columns.value': '數值',
  'detail.metrics.totalOperations': '操作總數',
  'detail.values.unknown': '未知',
}

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => translations[key] ?? key,
  }),
}))

afterEach(cleanup)

describe('ObserverStatusContent', () => {
  it('renders localized labels from adjacent observer tables', () => {
    render(
      <ObserverStatusContent
        status={`
+-----------+-------+
| Operation | Count |
+-----------+-------+
| read      | 12    |
+-----------+-------+
+------------------+-------+
| Metric           | Value |
+------------------+-------+
| Total Operations | 12    |
+------------------+-------+
+--------------+---------+
| Context Type | Queries |
+--------------+---------+
| unknown      | 8       |
+--------------+---------+
`}
      />,
    )

    expect(screen.getByRole('columnheader', { name: '指標' })).toBeTruthy()
    expect(screen.getByText('操作總數')).toBeTruthy()
    expect(
      screen.getByRole('columnheader', { name: '上下文型別' }),
    ).toBeTruthy()
    expect(screen.getByText('未知')).toBeTruthy()
    expect(screen.queryByText('Metric')).toBeNull()
    expect(screen.queryByText('unknown')).toBeNull()
  })
})
