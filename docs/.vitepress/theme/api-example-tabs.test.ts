import assert from 'node:assert/strict'
import test from 'node:test'

import {
  exampleLanguage,
  responseExample,
  isApiReferencePath,
  isSharedSectionLabel,
  preferredLanguage,
  shouldSynchronizeExampleTabs
} from './api-example-tabs.ts'
import { absoluteLlmsTxtUrl, hasPageLlmsTxt, pageLlmsTxtPath } from './llms-txt.ts'

test('hides llms.txt actions on index pages without generated artifacts', () => {
  assert.equal(hasPageLlmsTxt('index.md'), false)
  assert.equal(hasPageLlmsTxt('en/index.md'), false)
  assert.equal(hasPageLlmsTxt('zh/index.md'), false)
  assert.equal(hasPageLlmsTxt('en/reference/api/overview.md'), true)
})

test('builds the absolute per-page llms.txt link copied by the page action', () => {
  const path = pageLlmsTxtPath('zh/guides/03-cli-config.md')
  assert.equal(path, '/zh/guides/03-cli-config/llms.txt')
  assert.equal(
    absoluteLlmsTxtUrl(`/OpenViking${path}`, 'https://docs.openviking.net'),
    'https://docs.openviking.net/OpenViking/zh/guides/03-cli-config/llms.txt'
  )
})

test('recognizes language headings with punctuation and qualifiers', () => {
  assert.equal(exampleLanguage('HTTP API：')?.key, 'http')
  assert.equal(exampleLanguage('CLI (subcommands of resources)')?.key, 'cli')
})

test('recognizes transport and result response variants', () => {
  assert.deepEqual(responseExample('HTTP API 響應 (JSON, `wait=true`)'), {
    key: 'response-http', label: 'HTTP (wait=true)', kind: 'response'
  })
  assert.equal(responseExample('CLI 響應 (JSON 格式，使用 -o json)')?.label, 'CLI JSON')
  assert.equal(responseExample('Response (Directory)')?.label, 'Directory')
  assert.equal(responseExample('響應（Memory）')?.label, 'Memory')
  assert.equal(responseExample('非同步響應（`wait=false`）')?.key, 'response-async')
})

test('keeps localized response variant keys distinct', () => {
  const file = responseExample('響應（檔案）')
  const directory = responseExample('響應（目錄）')
  const importing = responseExample('響應示例（資源匯入進行中）')
  const completed = responseExample('響應示例（完成）')

  assert.equal(file?.key, 'response-檔案')
  assert.equal(directory?.key, 'response-目錄')
  assert.notEqual(file?.key, directory?.key)
  assert.notEqual(importing?.key, completed?.key)
})

test('synchronizes language tabs without resetting response tabs', () => {
  assert.equal(shouldSynchronizeExampleTabs('language'), true)
  assert.equal(shouldSynchronizeExampleTabs('response'), false)
  assert.equal(shouldSynchronizeExampleTabs(undefined), false)
})

test('recognizes response and note variants as shared sections', () => {
  for (const label of [
    'Response',
    'Response Examples',
    'Result fields',
    'Error Response',
    'CLI override flags',
    'MCP (agent control plane)',
    'Notes:',
    '返回欄位說明',
    '說明：'
  ]) {
    assert.equal(isSharedSectionLabel(label), true, label)
  }
  for (const label of [
    'Python SDK (Embedded / HTTP)',
    'TypeScript SDK',
    'Go SDK',
    'HTTP API',
    'CLI (via ovcli.conf)',
    'Response (File)',
    'HTTP API Response (JSON)',
    '響應（applied）',
    '響應示例（完成）'
  ]) {
    assert.equal(isSharedSectionLabel(label), false, label)
  }
  for (const label of [
    'Basic Search',
    'Image Search',
    'Search with Target URI Limitation',
    '基礎搜尋',
    '圖片搜尋',
    '使用 Target URI 限定搜尋範圍'
  ]) {
    assert.equal(isSharedSectionLabel(label), false, label)
  }
})

test('limits enhancement to localized API reference pages', () => {
  assert.equal(isApiReferencePath('/en/reference/api/filesystem'), true)
  assert.equal(isApiReferencePath('/zh/reference/api/skills'), true)
  assert.equal(isApiReferencePath('/OpenViking/en/reference/api/snapshots'), true)
  assert.equal(isApiReferencePath('/en/operate/security/authentication'), false)
})

test('keeps one initial language across all groups', () => {
  assert.equal(preferredLanguage(null, undefined, 'typescript'), 'typescript')
  assert.equal(preferredLanguage(null, 'typescript', 'python'), 'typescript')
  assert.equal(preferredLanguage('go', 'typescript', 'python'), 'go')
})
