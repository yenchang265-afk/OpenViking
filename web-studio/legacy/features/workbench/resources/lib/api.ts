import {
  deleteFs,
  deleteResources,
  getContentAbstract,
  getContentOverview,
  getContentRead,
  getFsLs,
  getFsStat,
  getFsTree,
  getOvResult,
  normalizeOvClientError,
  ovClient,
  postContentReindex,
  postContentWrite,
  postFsMkdir,
  postFsMv,
  postResourcesCp,
  postResourcesMv,
} from '#legacy/shared/api/ov-client/index'
import {
  fetchFind,
  fetchFindAllTypes,
  fetchSearch,
} from '#legacy/shared/api/retrieval'
import type {
  ContentReadResult,
  ContentWriteResult,
} from '@ov-server/api/v1/content'
import type {
  FSListResult,
  FSStatResult,
  FSTreeResult,
} from '@ov-server/api/v1/fs'

import {
  fileNameFromUri,
  formatModTime,
  normalizeDirUri,
  normalizeFsEntries,
  normalizeReadContent,
} from '#legacy/shared/lib/viking-fs'
import type {
  VikingApiError,
  VikingFsEntry,
  VikingListQueryOptions,
  VikingListResult,
  VikingReadQueryOptions,
  VikingReadResult,
  VikingTreeQueryOptions,
  VikingTreeResult,
} from '#legacy/shared/types/viking-fs'

function toVikingApiError(error: unknown): VikingApiError {
  const normalized = normalizeOvClientError(error)
  return {
    code: normalized.code,
    message: normalized.message,
    statusCode: normalized.statusCode,
    details: normalized.details,
  }
}

export async function fetchFsList(
  uri: string,
  options: VikingListQueryOptions = {},
): Promise<VikingListResult> {
  const normalizedUri = normalizeDirUri(uri)

  try {
    const result = await getOvResult<FSListResult>(
      getFsLs({
        query: {
          uri: normalizedUri,
          output: options.output ?? 'agent',
          show_all_hidden: options.showAllHidden ?? true,
          node_limit: options.nodeLimit,
          limit: options.limit,
          abs_limit: options.absLimit,
          recursive: options.recursive,
          simple: options.simple,
          sort_by: options.sortBy ?? 'mtime',
          sort_order: options.sortOrder ?? 'desc',
          // Not in the generated client yet; the server accepts it on /fs/ls.
          ...(options.extraFields?.length
            ? { extra_fields: options.extraFields }
            : {}),
        },
      }),
    )

    return {
      uri: normalizedUri,
      entries: normalizeFsEntries(result, normalizedUri),
    }
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export async function fetchFsTree(
  rootUri: string,
  options: VikingTreeQueryOptions = {},
): Promise<VikingTreeResult> {
  const normalizedRootUri = normalizeDirUri(rootUri)

  try {
    const result = await getOvResult<FSTreeResult>(
      getFsTree({
        query: {
          uri: normalizedRootUri,
          output: options.output ?? 'agent',
          show_all_hidden: options.showAllHidden ?? true,
          node_limit: options.nodeLimit,
          limit: options.limit,
          abs_limit: options.absLimit,
          level_limit: options.levelLimit ?? 3,
        },
      }),
    )

    return {
      rootUri: normalizedRootUri,
      nodes: normalizeFsEntries(result, normalizedRootUri),
    }
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export async function fetchFileContent(
  uri: string,
  options: VikingReadQueryOptions = {},
): Promise<VikingReadResult> {
  const offset = options.offset ?? 0
  const limit = options.limit ?? -1

  try {
    const result = await getOvResult<ContentReadResult>(
      getContentRead({
        query: {
          uri,
          offset,
          limit,
          raw: options.raw,
        } as Parameters<typeof getContentRead>[0]['query'] & { raw?: boolean },
      }),
    )

    const content = normalizeReadContent(result)

    return {
      uri,
      content,
      offset,
      limit,
      truncated: limit >= 0,
    }
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export async function fetchDirectoryLevelContent(
  uri: string,
  level: 'abstract' | 'overview',
): Promise<string> {
  try {
    const request =
      level === 'abstract'
        ? getContentAbstract({ query: { uri: normalizeDirUri(uri) } })
        : getContentOverview({ query: { uri: normalizeDirUri(uri) } })
    const result = await getOvResult<unknown>(request)
    return normalizeReadContent(result)
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export async function fetchDirectorySidecarContent(
  uri: string,
  level: 'abstract' | 'overview',
): Promise<string> {
  const directoryUri = normalizeDirUri(uri)
  if (directoryUri === 'viking://') return ''
  const sidecarUri = `${directoryUri}.${level}.md`
  const result = await fetchFileContent(sidecarUri, {
    limit: -1,
    raw: true,
  })
  return result.content
}

export async function fetchFsStat(
  uri: string,
  options: { throwOnError?: boolean } = {},
): Promise<VikingFsEntry> {
  try {
    const result = await getOvResult<FSStatResult>(
      getFsStat({ query: { uri } }),
    )
    const data = result as Record<string, unknown>
    const rawModTime = data.mod_time ?? data.modTime ?? data.modified_at ?? ''
    return {
      uri,
      name: fileNameFromUri(uri),
      isDir: Boolean(data.is_dir ?? data.isDir ?? uri.endsWith('/')),
      size: String(data.size ?? ''),
      sizeBytes:
        typeof data.size_bytes === 'number'
          ? data.size_bytes
          : typeof data.size === 'number'
            ? data.size
            : null,
      modTime: formatModTime(rawModTime),
      modTimestamp: null,
      abstract: String(data.abstract ?? ''),
      overview: String(data.overview ?? ''),
    }
  } catch (error) {
    // Callers that need to surface read failures (e.g. clicking a missing or
    // unauthorized URI) opt in; the default keeps the lenient synthetic entry.
    if (options.throwOnError) throw toVikingApiError(error)
    return {
      uri,
      name: fileNameFromUri(uri),
      isDir: uri.endsWith('/'),
      size: '',
      sizeBytes: null,
      modTime: '',
      modTimestamp: null,
      abstract: '',
      overview: '',
    }
  }
}

function assertSharedResourceUri(uri: string): void {
  const normalized = uri.replace(/\/$/, '')
  if (!normalized.startsWith('viking://resources/')) {
    // Internal guard: the localized UI prevents this path.
    // eslint-disable-next-line studio-i18n/no-literal-message
    throw new Error('Only shared resources are allowed')
  }
}

export async function transferSharedResource(
  operation: 'copy' | 'move',
  fromUri: string,
  toUri: string,
  isDirectory: boolean,
): Promise<{ semanticStatus?: string }> {
  assertSharedResourceUri(fromUri)
  assertSharedResourceUri(toUri)
  const from = fromUri.replace(/\/$/, '')
  const to = toUri.replace(/\/$/, '')
  try {
    if (operation === 'move') {
      await getOvResult(
        postResourcesMv({ body: { from_uri: from, to_uri: to } }),
      )
      return {}
    }
    const result = await getOvResult<Record<string, unknown>>(
      postResourcesCp({
        body: { from_uri: from, to_uri: to, recursive: isDirectory },
      }),
    )
    return {
      semanticStatus:
        typeof result.semantic_status === 'string'
          ? result.semantic_status
          : undefined,
    }
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export async function deleteSharedResource(
  uri: string,
  isDirectory: boolean,
): Promise<{ semanticStatus?: string }> {
  if (!uri.replace(/\/$/, '').startsWith('viking://resources/')) {
    // Internal guard: the localized UI prevents this path.
    // eslint-disable-next-line studio-i18n/no-literal-message
    throw new Error('Only shared resources can be deleted')
  }
  try {
    const result = await getOvResult<Record<string, unknown>>(
      deleteResources({
        query: { uri, recursive: isDirectory, wait: true },
      }),
    )
    return {
      semanticStatus:
        typeof result.semantic_status === 'string'
          ? result.semantic_status
          : undefined,
    }
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export async function saveFileContent(
  uri: string,
  content: string,
  expectedContent?: string,
): Promise<void> {
  try {
    const digest =
      expectedContent === undefined
        ? undefined
        : await crypto.subtle.digest(
            'SHA-256',
            new TextEncoder().encode(expectedContent),
          )
    const body = {
      uri,
      content,
      mode: 'replace',
      wait: false,
      ...(digest
        ? {
            expected_content_sha256: Array.from(
              new Uint8Array(digest),
              (byte) => byte.toString(16).padStart(2, '0'),
            ).join(''),
          }
        : {}),
    }
    await getOvResult<ContentWriteResult>(postContentWrite({ body }))
  } catch (error) {
    throw toVikingApiError(error)
  }
}

/** Keep documents that reference shared editor assets valid after an asset rename. */
export async function updateResourceImageReferences(
  oldName: string,
  newName: string,
): Promise<void> {
  const { entries } = await fetchFsList('viking://resources', {
    recursive: true,
    absLimit: 10000,
    output: 'original',
  })
  for (const entry of entries) {
    const isDocument = ['.md', '.markdown', '.html', '.htm'].some((ext) =>
      entry.name.toLowerCase().endsWith(ext),
    )
    if (entry.isDir || !isDocument) continue
    const { content } = await fetchFileContent(entry.uri)
    const relative = entry.uri.slice('viking://resources/'.length)
    const maxDepth = Math.max(0, relative.split('/').length - 1)
    let updated = content
    for (let depth = 0; depth <= maxDepth; depth++) {
      const prefix = `${'../'.repeat(depth)}assets/`
      updated = updated
        .split(`${prefix}${oldName}`)
        .join(`${prefix}${encodeURIComponent(newName)}`)
        .split(`${prefix}${encodeURIComponent(oldName)}`)
        .join(`${prefix}${encodeURIComponent(newName)}`)
    }
    updated = updated
      .split(`viking://resources/assets/${oldName}`)
      .join(`viking://resources/assets/${encodeURIComponent(newName)}`)
    if (updated !== content) await saveFileContent(entry.uri, updated, content)
  }
}

export async function removeResource(
  uri: string,
  options: { recursive?: boolean } = {},
): Promise<void> {
  try {
    await getOvResult<unknown>(
      deleteFs({ query: { uri, recursive: options.recursive } }),
    )
  } catch (error) {
    throw toVikingApiError(error)
  }
}

/** Creates an empty text file; fails when `uri` already exists. */
export async function createTextFile(uri: string): Promise<void> {
  try {
    await getOvResult<ContentWriteResult>(
      postContentWrite({
        body: { uri, content: '', mode: 'create', wait: false },
      }),
    )
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export async function createDirectory(uri: string): Promise<void> {
  try {
    await getOvResult<unknown>(postFsMkdir({ body: { uri } }))
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export async function moveResource(
  fromUri: string,
  toUri: string,
): Promise<void> {
  try {
    await getOvResult<unknown>(
      postFsMv({ body: { from_uri: fromUri, to_uri: toUri } }),
    )
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export type ReindexMode = 'vectors_only' | 'semantic_and_vectors'

/** Starts a background reindex of `uri`; resolves with the tracking task id. */
export async function reindexResource(
  uri: string,
  mode: ReindexMode,
): Promise<{ taskId: string }> {
  try {
    const result = await getOvResult<{ task_id?: unknown }>(
      postContentReindex({ body: { uri, mode, wait: false } }),
    )
    return { taskId: typeof result.task_id === 'string' ? result.task_id : '' }
  } catch (error) {
    throw toVikingApiError(error)
  }
}

type FsAttrsResult = {
  attrs?: { created_by?: unknown; updated_by?: unknown }
}

export type ResourceAuthors = { createdBy: string; updatedBy: string }

/** User ids that first uploaded and last changed `uri`; '' when unknown. */
export async function fetchResourceAuthors(
  uri: string,
  signal?: AbortSignal,
): Promise<ResourceAuthors> {
  try {
    const result = await getOvResult<FsAttrsResult>(
      ovClient.client.get({ query: { uri }, signal, url: '/api/v1/fs/attrs' }),
    )
    const { created_by: createdBy, updated_by: updatedBy } = result.attrs ?? {}
    return {
      createdBy: typeof createdBy === 'string' ? createdBy : '',
      updatedBy: typeof updatedBy === 'string' ? updatedBy : '',
    }
  } catch (error) {
    throw toVikingApiError(error)
  }
}

export { fetchFind, fetchFindAllTypes, fetchSearch }
