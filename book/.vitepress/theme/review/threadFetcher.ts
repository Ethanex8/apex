/**
 * Purpose: Fetch and normalize GitHub GraphQL review threads, REST fallback pull threads, issue comments, and review summaries.
 * Usage: Imported by `githubClient.ts` (`fetchPrThreads`) and tested independently with mocked `FetchLike` stubs.
 * Invariants: Authenticated viewers paginate GraphQL `reviewThreads` with monotonic cursor checks; anonymous viewers fall back cleanly to REST; `apex-preview-state` overrides fold deterministically by timestamp.
 */

import {
  apiRequest,
  fetchPaginatedRest,
  formatGitHubPermissionError,
  GITHUB_API,
  GRAPHQL_PAGE_SIZE,
  requireValidRepoAndPr,
  REST_PER_PAGE,
  type FetchLike,
} from './githubHttp.ts'
import {
  parseAgentAttribution,
  parsePreviewLocationMarker,
  PREVIEW_BOT_MARKER,
  PREVIEW_STATE_RE,
} from './markerCodec.ts'
import { PR_CONVERSATION_PATH, PR_SUMMARY_PATH } from './overlayHelpers.ts'
import type {
  RemoteReviewThread,
  RemoteThreadComment,
  ReviewThreadSource,
} from './types.ts'

const MAX_GRAPHQL_PAGES = 50
const DEFAULT_AUTHOR_LOGIN = 'ghost'

const REVIEW_THREADS_GQL = `
query($owner: String!, $name: String!, $pr: Int!, $after: String) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $pr) {
      reviewThreads(first: ${GRAPHQL_PAGE_SIZE}, after: $after) {
        pageInfo {
          hasNextPage
          endCursor
        }
        nodes {
          id
          isResolved
          isOutdated
          path
          line
          startLine
          originalLine
          originalStartLine
          comments(first: ${GRAPHQL_PAGE_SIZE}) {
            pageInfo {
              hasNextPage
            }
            nodes {
              databaseId
              body
              createdAt
              url
              author {
                login
                avatarUrl
              }
            }
          }
        }
      }
    }
  }
}
`.trim()

/** GraphQL pull request review thread node shape returned by `REVIEW_THREADS_GQL`. */
interface GqlThreadNode {
  id: string
  isResolved: boolean
  isOutdated: boolean
  path: string
  line: number | null
  startLine: number | null
  originalLine: number | null
  originalStartLine?: number | null
  comments?: {
    pageInfo?: { hasNextPage?: boolean }
    nodes?: Array<{
      databaseId?: number | null
      body?: string
      createdAt?: string
      url?: string
      author?: { login?: string; avatarUrl?: string } | null
    }>
  }
}

/** GitHub REST pull request review comment shape. */
interface RestPullComment {
  id: number
  in_reply_to_id?: number | null
  path?: string
  line?: number | null
  start_line?: number | null
  original_line?: number | null
  original_start_line?: number | null
  body?: string
  created_at?: string
  html_url?: string
  user?: { login?: string; avatar_url?: string } | null
}

/** GitHub REST issue-conversation comment shape. */
interface RestIssueComment {
  id: number
  body?: string
  created_at?: string
  updated_at?: string
  html_url?: string
  user?: { login?: string; avatar_url?: string; type?: string } | null
}

/** GitHub REST pull-request review summary shape. */
interface RestPrReview {
  id: number
  state?: string
  body?: string
  submitted_at?: string
  html_url?: string
  user?: { login?: string; avatar_url?: string; type?: string } | null
}

/** Latest parsed `apex-preview-state` override associated with a thread root comment ID. */
interface PreviewStateOverride {
  resolved: boolean
  timestampMs: number
}

/** Normalize raw comment body metadata (`apex-preview-*` + agent attribution) into a `RemoteThreadComment`. */
function buildThreadComment(params: {
  id: number
  authorLogin?: string | null
  avatarUrl?: string | null
  cleanedBody: string
  createdAt?: string | null
  url?: string | null
}): RemoteThreadComment {
  const agentAttr = parseAgentAttribution(params.cleanedBody)
  return {
    id: params.id,
    author: params.authorLogin ?? DEFAULT_AUTHOR_LOGIN,
    avatarUrl: params.avatarUrl ?? '',
    isAgent: agentAttr.isAgent,
    body: agentAttr.cleanedBody,
    createdAt: params.createdAt ?? '',
    url: params.url ?? '',
  }
}

/** Convert a single GraphQL `reviewThreads` node into a unified `RemoteReviewThread`. */
function normalizeGraphQlThreadNode(node: GqlThreadNode): RemoteReviewThread | null {
  if (node.comments?.pageInfo?.hasNextPage) {
    throw new Error(
      `GraphQL thread ${node.id} exceeds ${GRAPHQL_PAGE_SIZE} comments; cannot load truncated thread safely.`,
    )
  }
  const rawComments = node.comments?.nodes ?? []
  if (rawComments.length === 0) return null
  const gqlLine = node.line ?? null
  const gqlOrigLine = node.originalLine ?? null
  const parsedRoot = parsePreviewLocationMarker(rawComments[0].body ?? '')
  const effectiveLine = gqlLine ?? gqlOrigLine ?? parsedRoot.line
  const comments: RemoteThreadComment[] = rawComments.map((c, idx) => {
    if (typeof c.databaseId !== 'number' || !Number.isInteger(c.databaseId) || c.databaseId <= 0) {
      throw new Error(`GraphQL thread ${node.id} contained comment missing valid databaseId.`)
    }
    const cleaned =
      idx === 0
        ? parsedRoot.cleanedBody
        : parsePreviewLocationMarker(c.body ?? '').cleanedBody
    return buildThreadComment({
      id: c.databaseId,
      authorLogin: c.author?.login,
      avatarUrl: c.author?.avatarUrl,
      cleanedBody: cleaned,
      createdAt: c.createdAt,
      url: c.url,
    })
  })
  // GitHub GraphQL sets both `line` and `originalLine` to null for file-level (`subject_type: 'file'`) threads.
  const source: ReviewThreadSource = gqlLine === null && gqlOrigLine === null ? 'file' : 'inline'
  return {
    id: node.id,
    rootCommentId: comments[0].id,
    path: node.path || parsedRoot.path || '',
    line: effectiveLine,
    startLine: node.startLine ?? node.originalStartLine ?? parsedRoot.startLine,
    isResolved: Boolean(node.isResolved),
    isOutdated: Boolean(node.isOutdated),
    canResolve: true,
    source,
    url: comments[0].url,
    comments,
  }
}

/** Paginate all GraphQL review threads for an authenticated viewer, enforcing cursor progress and page bounds. */
async function fetchGraphQlThreads(
  repo: string,
  prNumber: number,
  token: string,
  fetcher: FetchLike,
): Promise<RemoteReviewThread[]> {
  const [owner, name] = requireValidRepoAndPr(repo, prNumber)
  const threads: RemoteReviewThread[] = []
  let cursor: string | null = null

  for (let page = 0; page < MAX_GRAPHQL_PAGES; page += 1) {
    const payload = await apiRequest<{
      data?: {
        repository?: {
          pullRequest?: {
            reviewThreads?: {
              pageInfo?: { hasNextPage?: boolean; endCursor?: string | null }
              nodes?: GqlThreadNode[]
            }
          }
        }
      }
      errors?: Array<{ message?: string }>
    }>(
      `${GITHUB_API}/graphql`,
      {
        method: 'POST',
        body: JSON.stringify({
          query: REVIEW_THREADS_GQL,
          variables: { owner, name, pr: prNumber, after: cursor },
        }),
      },
      token,
      fetcher,
      'read',
    )
    if (payload.errors?.length) {
      const combined = payload.errors.map((e) => e.message ?? '').join('; ')
      throw new Error(formatGitHubPermissionError(combined, 'read'))
    }
    const conn = payload.data?.repository?.pullRequest?.reviewThreads
    if (!conn) {
      throw new Error(`GitHub GraphQL response missing pullRequest/reviewThreads for ${owner}/${name}#${prNumber}.`)
    }
    for (const node of conn.nodes ?? []) {
      const normalized = normalizeGraphQlThreadNode(node)
      if (normalized) threads.push(normalized)
    }
    if (!conn.pageInfo?.hasNextPage) return threads
    const nextCursor = conn.pageInfo.endCursor ?? null
    if (!nextCursor) {
      throw new Error('GraphQL reviewThreads pagination returned hasNextPage=true with empty endCursor.')
    }
    if (nextCursor === cursor) {
      throw new Error(`GraphQL reviewThreads pagination stalled on repeated endCursor "${cursor}".`)
    }
    cursor = nextCursor
  }

  throw new Error(`Exceeded maximum GraphQL pagination limit (${MAX_GRAPHQL_PAGES} pages) for ${owner}/${name}#${prNumber}.`)
}

/** Fetch pull request inline and file-level threads via anonymous REST fallback when unauthenticated. */
async function fetchRestPullThreads(
  repo: string,
  prNumber: number,
  fetcher: FetchLike,
): Promise<RemoteReviewThread[]> {
  const [owner, name] = requireValidRepoAndPr(repo, prNumber)
  // Cache-bust REST pull-comment reads so recently pushed/resolved comments appear immediately.
  const raw = await fetchPaginatedRest<RestPullComment>(
    `${GITHUB_API}/repos/${owner}/${name}/pulls/${prNumber}/comments?per_page=${REST_PER_PAGE}&_t=${Date.now()}`,
    '',
    fetcher,
  )
  const buckets = new Map<number, RestPullComment[]>()
  for (const item of raw) {
    const rootId = item.in_reply_to_id ?? item.id
    const list = buckets.get(rootId) ?? []
    list.push(item)
    buckets.set(rootId, list)
  }

  const threads: RemoteReviewThread[] = []
  for (const [rootId, items] of buckets.entries()) {
    items.sort((a, b) => a.id - b.id)
    const root = items[0]
    const rootLine = root.line ?? null
    const rootOrigLine = root.original_line ?? null
    const parsedRoot = parsePreviewLocationMarker(root.body ?? '')
    const effectiveLine = rootLine ?? rootOrigLine ?? parsedRoot.line
    // GitHub clears `line` when a diff hunk moves while keeping `original_line`; both null marks file-level comments.
    const isOutdated = rootLine === null && rootOrigLine !== null
    const source: ReviewThreadSource = rootLine === null && rootOrigLine === null ? 'file' : 'inline'
    threads.push({
      id: `rest:${rootId}`,
      rootCommentId: rootId,
      path: root.path || parsedRoot.path || '',
      line: effectiveLine,
      startLine: root.start_line ?? root.original_start_line ?? parsedRoot.startLine,
      isResolved: false,
      isOutdated,
      canResolve: false,
      source,
      url: root.html_url ?? '',
      comments: items.map((c, idx) =>
        buildThreadComment({
          id: c.id,
          authorLogin: c.user?.login,
          avatarUrl: c.user?.avatar_url,
          cleanedBody:
            idx === 0
              ? parsedRoot.cleanedBody
              : parsePreviewLocationMarker(c.body ?? '').cleanedBody,
          createdAt: c.created_at,
          url: c.html_url,
        }),
      ),
    })
  }
  return threads
}

/** Parse an ISO timestamp string to epoch milliseconds, returning `0` when absent or invalid. */
function parseTimestampMs(raw?: string): number {
  if (!raw) return 0
  const ms = Date.parse(raw)
  return Number.isFinite(ms) ? ms : 0
}

/** Collect the newest `apex-preview-state` resolution override comment per root comment ID. */
function collectPreviewStateOverrides(
  issueComments: RestIssueComment[],
): Map<number, PreviewStateOverride> {
  const stateMap = new Map<number, PreviewStateOverride>()
  for (const item of issueComments) {
    const m = PREVIEW_STATE_RE.exec(item.body ?? '')
    if (m) {
      const rootId = Number.parseInt(m[1], 10)
      const ts = parseTimestampMs(item.updated_at ?? item.created_at)
      const prev = stateMap.get(rootId)
      if (!prev || ts >= prev.timestampMs) {
        stateMap.set(rootId, { resolved: m[2] === '1', timestampMs: ts })
      }
    }
  }
  return stateMap
}

/** Resolve effective thread status: newer or equal-timestamp override markers take precedence over root edits. */
function resolveThreadState(
  override: PreviewStateOverride | undefined,
  rootUpdatedAt: string | undefined,
  bodyResolved: boolean,
): boolean {
  if (!override) return bodyResolved
  const rootMs = parseTimestampMs(rootUpdatedAt)
  return override.timestampMs >= rootMs ? override.resolved : bodyResolved
}

/** Build top-level PR review summary threads from non-pending, human-authored PR reviews. */
function buildReviewSummaryThreads(
  rawReviews: RestPrReview[],
  stateOverrides: Map<number, PreviewStateOverride>,
  canResolve: boolean,
): Map<number, RemoteReviewThread> {
  const reviewThreads = new Map<number, RemoteReviewThread>()
  for (const rev of rawReviews) {
    const rawBody = rev.body ?? ''
    if (!rawBody.trim() || rev.state?.toUpperCase() === 'PENDING') continue
    if (rev.user?.type?.toLowerCase() === 'bot') continue
    const parsed = parsePreviewLocationMarker(rawBody)
    if (!parsed.cleanedBody) continue
    const override = stateOverrides.get(rev.id)
    reviewThreads.set(rev.id, {
      id: `review:${rev.id}`,
      rootCommentId: rev.id,
      path: PR_SUMMARY_PATH,
      line: null,
      startLine: null,
      isResolved: resolveThreadState(override, rev.submitted_at, parsed.isResolved),
      isOutdated: false,
      canResolve,
      hasStateOverride: Boolean(override),
      source: 'review',
      url: rev.html_url ?? '',
      rawRootBody: rawBody,
      comments: [
        buildThreadComment({
          id: rev.id,
          authorLogin: rev.user?.login,
          avatarUrl: rev.user?.avatar_url,
          cleanedBody: parsed.cleanedBody,
          createdAt: rev.submitted_at,
          url: rev.html_url,
        }),
      ],
    })
  }
  return reviewThreads
}

/** Partition issue comments into root conversation threads and reply buckets keyed by `replyToId`. */
function collectIssueAndReplyThreads(
  rawIssues: RestIssueComment[],
  stateOverrides: Map<number, PreviewStateOverride>,
  canResolve: boolean,
): {
  issueThreads: Map<number, RemoteReviewThread>
  repliesByRootId: Map<number, RemoteReviewThread[]>
} {
  const issueThreads = new Map<number, RemoteReviewThread>()
  const repliesByRootId = new Map<number, RemoteReviewThread[]>()
  for (const item of rawIssues) {
    const rawBody = item.body ?? ''
    if (!rawBody || rawBody.includes(PREVIEW_BOT_MARKER)) continue
    if (PREVIEW_STATE_RE.test(rawBody)) continue
    if (item.user?.type?.toLowerCase() === 'bot') continue
    const parsed = parsePreviewLocationMarker(rawBody)
    if (!parsed.cleanedBody) continue
    const override = stateOverrides.get(item.id)
    const threadEntry: RemoteReviewThread = {
      id: `issue:${item.id}`,
      rootCommentId: item.id,
      path: parsed.path ?? PR_CONVERSATION_PATH,
      line: parsed.line,
      startLine: parsed.startLine,
      isResolved: resolveThreadState(override, item.updated_at ?? item.created_at, parsed.isResolved),
      isOutdated: false,
      canResolve,
      hasStateOverride: Boolean(override),
      source: 'issue',
      url: item.html_url ?? '',
      rawRootBody: rawBody,
      comments: [
        buildThreadComment({
          id: item.id,
          authorLogin: item.user?.login,
          avatarUrl: item.user?.avatar_url,
          cleanedBody: parsed.cleanedBody,
          createdAt: item.created_at,
          url: item.html_url,
        }),
      ],
    }
    if (parsed.replyToId) {
      const bucket = repliesByRootId.get(parsed.replyToId) ?? []
      bucket.push(threadEntry)
      repliesByRootId.set(parsed.replyToId, bucket)
    } else {
      issueThreads.set(item.id, threadEntry)
    }
  }
  return { issueThreads, repliesByRootId }
}

/** Attach collected conversation replies to matching issue/review parents, promoting orphan replies to roots. */
function mergeConversationReplies(
  repliesByRootId: Map<number, RemoteReviewThread[]>,
  reviewThreads: Map<number, RemoteReviewThread>,
  issueThreads: Map<number, RemoteReviewThread>,
): RemoteReviewThread[] {
  for (const [rootId, replies] of repliesByRootId.entries()) {
    const parent = issueThreads.get(rootId) ?? reviewThreads.get(rootId)
    if (parent) {
      parent.comments.push(...replies.flatMap((r) => r.comments))
    } else {
      // Promote orphan replies (e.g., deleted root or cross-channel link) instead of silently dropping them.
      for (const orphan of replies) {
        issueThreads.set(orphan.rootCommentId, orphan)
      }
    }
  }
  return [...reviewThreads.values(), ...issueThreads.values()]
}

/** Fetch PR issue comments and review summaries, folding state overrides and cross-channel replies cleanly. */
async function fetchConversationAndReviewThreads(
  repo: string,
  prNumber: number,
  token: string,
  fetcher: FetchLike,
): Promise<RemoteReviewThread[]> {
  const [owner, name] = requireValidRepoAndPr(repo, prNumber)
  // Cache-bust REST reads so fresh replies and state-override comments reflect immediately after submission.
  const bust = Date.now()
  const [rawIssues, rawReviews] = await Promise.all([
    fetchPaginatedRest<RestIssueComment>(
      `${GITHUB_API}/repos/${owner}/${name}/issues/${prNumber}/comments?per_page=${REST_PER_PAGE}&_t=${bust}`,
      token,
      fetcher,
    ),
    fetchPaginatedRest<RestPrReview>(
      `${GITHUB_API}/repos/${owner}/${name}/pulls/${prNumber}/reviews?per_page=${REST_PER_PAGE}&_t=${bust}`,
      token,
      fetcher,
    ),
  ])

  const cleanedToken = token.trim()
  const stateOverrides = collectPreviewStateOverrides(rawIssues)
  const canResolve = Boolean(cleanedToken)
  const reviewThreads = buildReviewSummaryThreads(rawReviews, stateOverrides, canResolve)
  const { issueThreads, repliesByRootId } = collectIssueAndReplyThreads(
    rawIssues,
    stateOverrides,
    canResolve,
  )
  return mergeConversationReplies(repliesByRootId, reviewThreads, issueThreads)
}

/**
 * Fetches inline, file-level, location-tagged issue, and PR review summary threads.
 */
export async function fetchPrThreads(
  repo: string,
  prNumber: number,
  token: string,
  fetcher: FetchLike = fetch,
): Promise<RemoteReviewThread[]> {
  const cleanedToken = token.trim()
  const [reviewThreads, convThreads] = await Promise.all([
    cleanedToken
      ? fetchGraphQlThreads(repo, prNumber, cleanedToken, fetcher)
      : fetchRestPullThreads(repo, prNumber, fetcher),
    fetchConversationAndReviewThreads(repo, prNumber, cleanedToken, fetcher),
  ])
  return [...reviewThreads, ...convThreads]
}
