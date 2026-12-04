/**
 * Purpose: Low-level GitHub REST/GraphQL transport, slug/ID validation, pagination, PAT verification, and PR head polling.
 * Usage: Imported by `threadFetcher.ts`, `reviewSubmitter.ts`, `githubClient.ts`, and tested via injected `FetchLike` stubs.
 * Invariants: Slugs, PR numbers, comment IDs, and REST pagination parameters fail fast before issuing requests; non-2xx errors expand Fine-Grained PAT permission diagnostics cleanly.
 */

export const GITHUB_API = 'https://api.github.com'
export const REST_PER_PAGE = 100
export const MAX_REST_PAGES = 50
export const GRAPHQL_PAGE_SIZE = 100
const VALID_SLUG_SEGMENT_RE = /^[A-Za-z0-9_.-]+$/

/** Fetch function signature accepted by all network entrypoints for deterministic test injection. */
export type FetchLike = typeof fetch

/** Permission-formatting context classifying which GitHub PAT scopes an API operation requires. */
export type GitHubErrorContext = 'read' | 'rest_write' | 'graphql_resolve'

/** Expand opaque GitHub Fine-Grained PAT permission errors into actionable scope instructions. */
export function formatGitHubPermissionError(
  message: string,
  context: GitHubErrorContext,
): string {
  if (!/resource not accessible by personal access token/i.test(message)) {
    return message
  }
  if (context === 'graphql_resolve') {
    return (
      'Resource not accessible by personal access token. ' +
      'GitHub requires a Fine-Grained PAT with BOTH "Pull requests: Read and write" ' +
      'and "Contents: Read and write" to resolve or reopen inline threads via GraphQL. ' +
      'Open Settings to update your token.'
    )
  }
  return (
    'Resource not accessible by personal access token. ' +
    'Verify in Settings that your Fine-Grained PAT targets this repo with ' +
    '"Pull requests: Read and write", "Contents: Read and write", and "Issues: Read and write".'
  )
}

/** Validate a single owner or repository name slug segment without permitting traversal tokens. */
function isValidSlugSegment(segment: string): boolean {
  return segment !== '.' && segment !== '..' && VALID_SLUG_SEGMENT_RE.test(segment)
}

/** Validate and split an `"owner/repo"` slug without permitting empty, traversal, or query-bearing segments. */
export function splitRepoSlug(repo: string): [string, string] {
  const parts = repo.trim().split('/')
  if (
    parts.length !== 2 ||
    !isValidSlugSegment(parts[0]) ||
    !isValidSlugSegment(parts[1])
  ) {
    throw new Error(`Invalid repository slug "${repo}" (expected "owner/repo").`)
  }
  return [parts[0], parts[1]]
}

/** Fail fast on invalid repository slugs or non-positive PR numbers before issuing requests. */
export function requireValidRepoAndPr(repo: string, prNumber: number): [string, string] {
  if (!Number.isInteger(prNumber) || prNumber <= 0) {
    throw new Error(`Invalid pull request number: ${String(prNumber)}`)
  }
  return splitRepoSlug(repo)
}

/** Validate a positive integer comment database ID before targeting REST comment endpoints. */
export function requirePositiveCommentId(rootCommentId: number): number {
  if (!Number.isInteger(rootCommentId) || rootCommentId <= 0) {
    throw new Error(`Invalid comment root ID: ${String(rootCommentId)}.`)
  }
  return rootCommentId
}

/** Normalize optional fetch headers into a plain mutable string map for GitHub REST/GraphQL requests. */
function buildRequestHeaders(init: RequestInit, token: string): Record<string, string> {
  const extraHeaders: Record<string, string> =
    init.headers instanceof Headers || Array.isArray(init.headers)
      ? Object.fromEntries(new Headers(init.headers).entries())
      : { ...(init.headers as Record<string, string> | undefined) }
  const headers: Record<string, string> = {
    Accept: 'application/vnd.github+json',
    'X-GitHub-Api-Version': '2022-11-28',
    ...extraHeaders,
  }
  const cleanedToken = token.trim()
  if (cleanedToken) {
    headers.Authorization = `Bearer ${cleanedToken}`
  }
  if (init.body && !headers['Content-Type'] && !headers['content-type']) {
    headers['Content-Type'] = 'application/json'
  }
  return headers
}

/** Execute a GitHub REST or GraphQL request, enforcing JSON validity and structured permission diagnostics. */
export async function apiRequest<T>(
  url: string,
  init: RequestInit,
  token: string,
  fetcher: FetchLike,
  errorContext?: GitHubErrorContext,
): Promise<T> {
  const headers = buildRequestHeaders(init, token)
  const resp = await fetcher(url, { ...init, headers })
  const text = await resp.text()
  let parsed: unknown = {}
  if (text) {
    try {
      parsed = JSON.parse(text)
    } catch (err) {
      if (resp.ok) {
        throw new Error(
          `Invalid JSON response from GitHub (${resp.status}): ${err instanceof Error ? err.message : String(err)}`,
        )
      }
      // Non-2xx proxy/gateway HTML errors lack JSON; fall back so the HTTP status message still surfaces.
      parsed = {}
    }
    if (resp.ok && (parsed === null || typeof parsed !== 'object')) {
      throw new Error(`Invalid JSON response from GitHub (${resp.status}): expected JSON object or array.`)
    }
  }
  if (!resp.ok) {
    const rawMsg =
      parsed !== null && typeof parsed === 'object' && typeof (parsed as Record<string, unknown>).message === 'string'
        ? ((parsed as Record<string, unknown>).message as string)
        : `GitHub API error (${resp.status})`
    const resolvedCtx: GitHubErrorContext =
      errorContext ?? (init.method && init.method.toUpperCase() !== 'GET' ? 'rest_write' : 'read')
    throw new Error(`${resp.status}: ${formatGitHubPermissionError(rawMsg, resolvedCtx)}`)
  }
  return parsed as T
}

/** Fetch all pages of a GitHub REST list endpoint with strict `per_page` and page-cap guards. */
export async function fetchPaginatedRest<T>(
  baseUrl: string,
  token: string,
  fetcher: FetchLike = fetch,
): Promise<T[]> {
  if (/[?&]page=/.test(baseUrl)) {
    throw new Error(`Paginated REST URL must not specify page= directly: ${baseUrl}`)
  }
  const rawMatch = /[?&]per_page=([^&]*)/.exec(baseUrl)
  const normalizedUrl = rawMatch
    ? baseUrl
    : `${baseUrl}${baseUrl.includes('?') ? '&' : '?'}per_page=${REST_PER_PAGE}`
  const pageLimit = rawMatch
    ? (/^\d+$/.test(rawMatch[1]) ? Number.parseInt(rawMatch[1], 10) : Number.NaN)
    : REST_PER_PAGE
  if (!Number.isInteger(pageLimit) || pageLimit <= 0 || pageLimit > REST_PER_PAGE) {
    throw new Error(`Invalid per_page limit in REST URL (expected 1..${REST_PER_PAGE}): ${baseUrl}`)
  }
  const results: T[] = []
  const sep = normalizedUrl.includes('?') ? '&' : '?'
  for (let page = 1; page <= MAX_REST_PAGES; page += 1) {
    const pagedUrl = page === 1 ? normalizedUrl : `${normalizedUrl}${sep}page=${page}`
    const chunk = await apiRequest<T[]>(pagedUrl, { method: 'GET' }, token, fetcher)
    if (!Array.isArray(chunk)) {
      throw new Error(`Unexpected non-array REST response from ${baseUrl}`)
    }
    results.push(...chunk)
    if (chunk.length < pageLimit) {
      return results
    }
  }
  throw new Error(`Exceeded maximum pagination limit (${MAX_REST_PAGES} pages) fetching ${baseUrl}.`)
}

/** Verify a Personal Access Token against `/user` and return the authenticated account identity. */
export async function verifyGitHubToken(
  token: string,
  fetcher: FetchLike = fetch,
): Promise<{ login: string; avatarUrl: string }> {
  const cleaned = token.trim()
  if (!cleaned) {
    throw new Error('Personal access token cannot be empty.')
  }
  const user = await apiRequest<{ login?: string; avatar_url?: string }>(
    `${GITHUB_API}/user`,
    { method: 'GET' },
    cleaned,
    fetcher,
  )
  const login = typeof user.login === 'string' ? user.login.trim() : ''
  if (!login) {
    throw new Error('GitHub user response omitted authenticated login.')
  }
  return {
    login,
    avatarUrl: user.avatar_url ?? '',
  }
}

/** Fetch live head commit SHA and open/closed state for a pull request without stale CDN caching. */
export async function fetchPrHeadInfo(
  repo: string,
  prNumber: number,
  token = '',
  fetcher: FetchLike = fetch,
): Promise<{ headSha: string; state: string }> {
  const [owner, name] = requireValidRepoAndPr(repo, prNumber)
  // Cache-bust PR polling so quick pushes or closes immediately invalidate browser/CDN caches.
  const pr = await apiRequest<{ head?: { sha?: string }; state?: string }>(
    `${GITHUB_API}/repos/${owner}/${name}/pulls/${prNumber}?_t=${Date.now()}`,
    { method: 'GET' },
    token,
    fetcher,
  )
  const headSha = typeof pr.head?.sha === 'string' ? pr.head.sha.trim() : ''
  const state = typeof pr.state === 'string' ? pr.state.trim() : ''
  if (!headSha || !state) {
    throw new Error(`GitHub PR #${prNumber} response omitted head SHA or state.`)
  }
  return { headSha, state }
}
