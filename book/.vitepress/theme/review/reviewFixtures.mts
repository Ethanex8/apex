/**
 * Purpose: Shared deterministic GitHub HTTP stubs and domain fixtures for the `book/.vitepress/theme/review` Node test suites.
 * Usage: Imported by `layoutAndHelpers.test.mts`, `githubClient.test.mts`, and `composables.test.mts`.
 * Invariants: Zero live network access or external state mutations; all IDs, cursors, timestamps, and paths use explicit named constants.
 */

import { createDraftComment } from './overlayHelpers.ts'
import type { FetchLike } from './githubClient.ts'
import type { DraftComment, PrReviewMeta } from './types.ts'

export const TEST_REPO = 'Ethanex8/apex'
export const TEST_PR_NUMBER = 42
export const TEST_HEAD_SHA = '2222222'
export const TEST_PAT = 'pat_test_123'
export const TEST_CHAPTER_PATH = 'systems/brain/chapters/01_isa.md'
export const TEST_CHAPTER_ROUTE = '/brain/01_isa_and_binary_arithmetic'
export const TEST_CHAPTER_FULL = 'systems/brain/chapters/01_isa_and_binary_arithmetic.md'
export const TEST_TIMESTAMP = '2026-11-24T00:00:00Z'
export const TEST_INLINE_COMMENT_ID = 101
export const TEST_FILE_COMMENT_ID = 200
export const TEST_BOT_BANNER_ID = 300
export const TEST_ISSUE_COMMENT_ID = 301
export const TEST_REVIEW_COMMENT_ID = 501
export const TEST_INLINE_LINE = 14
export const TEST_FILE_LINE = 31
export const TEST_ISSUE_LINE = 8
export const TEST_PAGE2_CURSOR = 'C1'
export const TEST_PAGE2_THREAD_ID = 'T2'
export const TEST_PAGE2_LINE = 18

/** Recorded HTTP request metadata captured by `makeGitHubStub` for contract assertions. */
export interface RecordedCall {
  url: string
  method: string
  body: unknown
  auth: string | null
}

/** Build a deterministic sample PR review metadata fixture spanning two diff hunks. */
export function makeMeta(): PrReviewMeta {
  return {
    enabled: true,
    repo: TEST_REPO,
    prNumber: TEST_PR_NUMBER,
    baseSha: '1111111',
    headSha: TEST_HEAD_SHA,
    prUrl: `https://github.com/${TEST_REPO}/pull/${TEST_PR_NUMBER}`,
    files: {
      [TEST_CHAPTER_PATH]: {
        commentable: [
          [10, 25],
          [50, 60],
        ],
        added: [[12, 20]],
      },
    },
  }
}

/** Construct a reusable valid `DraftComment` fixture without repeating boilerplate fields. */
export function makeDraft(overrides: Partial<DraftComment> & { id: string; body: string }): DraftComment {
  return {
    kind: 'comment',
    path: TEST_CHAPTER_PATH,
    startLine: TEST_INLINE_LINE,
    endLine: TEST_INLINE_LINE,
    apiStartLine: TEST_INLINE_LINE,
    apiLine: TEST_INLINE_LINE,
    mode: 'inline',
    quote: 'Sentence A.',
    sectionTitle: 'Sec 1',
    blockKind: 'Paragraph',
    createdAt: TEST_TIMESTAMP,
    ...overrides,
  }
}

/** Construct a reusable issue-target `DraftComment` fixture for top-level / VISION drafts. */
export function makeValidCommentDraft(): DraftComment {
  return createDraftComment(
    {
      path: 'VISION.md',
      startLine: 3,
      endLine: 3,
      apiStartLine: 3,
      apiLine: 3,
      mode: 'issue',
      quote: '',
      sectionTitle: 'Goal',
      blockKind: 'Paragraph',
    },
    'Check alignment',
  )
}

/** Construct a reusable resolve/reopen `DraftComment` fixture. */
export function makeResolveDraft(
  id: string,
  resolved: boolean,
  source: 'inline' | 'issue' = 'inline',
  rawRootBody?: string,
): DraftComment {
  const isIssue = source === 'issue'
  return makeDraft({
    id,
    kind: 'resolve',
    path: isIssue ? '' : TEST_CHAPTER_PATH,
    startLine: isIssue ? 1 : TEST_INLINE_LINE,
    endLine: isIssue ? 1 : TEST_INLINE_LINE,
    apiStartLine: isIssue ? 1 : TEST_INLINE_LINE,
    apiLine: isIssue ? 1 : TEST_INLINE_LINE,
    mode: isIssue ? 'issue' : 'inline',
    quote: isIssue ? 'General note' : 'Clarify bit slice.',
    sectionTitle: resolved ? 'Resolve thread' : 'Reopen thread',
    blockKind: resolved ? 'Resolve' : 'Reopen',
    body: resolved ? 'Resolve thread' : 'Reopen thread',
    resolveTarget: {
      threadId: isIssue ? `ISSUE_${TEST_BOT_BANNER_ID}` : 'PRRT_1',
      rootCommentId: isIssue ? TEST_BOT_BANNER_ID : TEST_INLINE_COMMENT_ID,
      source,
      path: isIssue ? '' : TEST_CHAPTER_PATH,
      line: isIssue ? null : TEST_INLINE_LINE,
      resolved,
      rawRootBody,
    },
  })
}

/** Build a single GraphQL PR review thread fixture node. */
export function makeGraphqlThreadNode(id: string, line: number, commentId: number) {
  return {
    id,
    isResolved: false,
    isOutdated: false,
    path: TEST_CHAPTER_PATH,
    line,
    startLine: null,
    originalLine: line,
    comments: {
      nodes: [
        {
          databaseId: commentId,
          body: 'Clarify bit slice.',
          createdAt: TEST_TIMESTAMP,
          url: `https://github.com/${TEST_REPO}/pull/${TEST_PR_NUMBER}#discussion_r${commentId}`,
          author: { login: 'Ethanex8', avatarUrl: '' },
        },
      ],
    },
  }
}

/** Handle `/graphql` pagination and resolve/unresolve thread mutations deterministically. */
function mockGraphqlRoute(body: unknown): Response {
  const gqlBody = body as { query: string; variables: Record<string, unknown> }
  if (/\bunresolveReviewThread\b/.test(gqlBody.query)) {
    return new Response(
      JSON.stringify({ data: { unresolveReviewThread: { thread: { id: 'T1', isResolved: false } } } }),
      { status: 200 },
    )
  }
  if (/\bresolveReviewThread\b/.test(gqlBody.query)) {
    return new Response(
      JSON.stringify({ data: { resolveReviewThread: { thread: { id: 'T1', isResolved: true } } } }),
      { status: 200 },
    )
  }
  if (!gqlBody.variables.after) {
    return new Response(
      JSON.stringify({
        data: {
          repository: {
            pullRequest: {
              reviewThreads: {
                pageInfo: { hasNextPage: true, endCursor: TEST_PAGE2_CURSOR },
                nodes: [makeGraphqlThreadNode('T1', TEST_INLINE_LINE, TEST_INLINE_COMMENT_ID)],
              },
            },
          },
        },
      }),
      { status: 200 },
    )
  }
  return new Response(
    JSON.stringify({
      data: {
        repository: {
          pullRequest: {
            reviewThreads: {
              pageInfo: { hasNextPage: false, endCursor: null },
              nodes: [makeGraphqlThreadNode(TEST_PAGE2_THREAD_ID, TEST_PAGE2_LINE, 102)],
            },
          },
        },
      },
    }),
    { status: 200 },
  )
}

/** Handle pull-request REST endpoints (`/comments`, `/reviews`). */
function mockPullReviewRoutes(url: string, method: string): Response | null {
  if (url.includes(`/pulls/${TEST_PR_NUMBER}/comments?per_page=100`)) {
    return new Response(
      JSON.stringify([
        {
          id: TEST_FILE_COMMENT_ID,
          path: TEST_CHAPTER_PATH,
          line: null,
          original_line: null,
          body: `File comment.\n\n<!-- apex-preview-loc: path=${TEST_CHAPTER_PATH} line=${TEST_FILE_LINE} -->`,
          user: { login: 'Ethanex8' },
        },
        { id: 201, in_reply_to_id: TEST_FILE_COMMENT_ID, path: TEST_CHAPTER_PATH, body: 'Reply here', user: { login: 'bot' } },
      ]),
      { status: 200 },
    )
  }
  if (url.includes(`/pulls/${TEST_PR_NUMBER}/reviews?per_page=100`)) {
    return new Response(
      JSON.stringify([
        {
          id: 400,
          state: 'COMMENTED',
          body: 'Overall summary note.',
          submitted_at: '2026-11-24T01:00:00Z',
          html_url: `https://github.com/${TEST_REPO}/pull/${TEST_PR_NUMBER}#pullrequestreview-400`,
          user: { login: 'Ethanex8', type: 'User' },
        },
      ]),
      { status: 200 },
    )
  }
  if (
    method === 'POST' &&
    (url.endsWith(`/pulls/${TEST_PR_NUMBER}/reviews`) ||
      url.endsWith(`/pulls/${TEST_PR_NUMBER}/comments`) ||
      url.endsWith(`/comments/${TEST_INLINE_COMMENT_ID}/replies`))
  ) {
    return new Response(JSON.stringify({ id: 901 }), { status: 201 })
  }
  return null
}

/** Handle issue comment GET/POST/PATCH endpoints including bot banners and reply markers. */
function mockIssueRoutes(url: string, method: string): Response | null {
  if (url.includes(`/issues/${TEST_PR_NUMBER}/comments`)) {
    if (method === 'GET') {
      return new Response(
        JSON.stringify([
          { id: TEST_BOT_BANNER_ID, body: '<!-- apex-book-preview -->\nPreview bot', user: { login: 'github-actions[bot]', type: 'Bot' } },
          { id: TEST_ISSUE_COMMENT_ID, body: `Check typo.\n\n<!-- apex-preview-loc: path=VISION.md line=${TEST_ISSUE_LINE} -->`, user: { login: 'Ethanex8', type: 'User' } },
          { id: 303, body: `Fixed typo.\n\n<!-- apex-preview-reply-to: ${TEST_ISSUE_COMMENT_ID} -->`, user: { login: 'Ethanex8', type: 'User' } },
        ]),
        { status: 200 },
      )
    }
    if (method === 'POST') return new Response(JSON.stringify({ id: 302 }), { status: 201 })
  }
  if (
    (url.includes(`/issues/comments/${TEST_ISSUE_COMMENT_ID}`) ||
      url.includes(`/issues/comments/${TEST_BOT_BANNER_ID}`)) &&
    method === 'PATCH'
  ) {
    return new Response(JSON.stringify({ id: TEST_ISSUE_COMMENT_ID }), { status: 200 })
  }
  return null
}

/** Build a fail-fast mock GitHub API `fetch` stub recording every outgoing call. */
export function makeGitHubStub(): { calls: RecordedCall[]; mockFetch: FetchLike } {
  const calls: RecordedCall[] = []
  const mockFetch: FetchLike = async (input, init) => {
    const url = typeof input === 'string' ? input : input.toString()
    const method = init?.method ?? 'GET'
    const headers = (init?.headers ?? {}) as Record<string, string>
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : null
    calls.push({ url, method, body, auth: headers.Authorization ?? null })

    if (url.endsWith('/user')) {
      return new Response(JSON.stringify({ login: 'Ethanex8', avatar_url: 'https://a/1.png' }), { status: 200 })
    }
    if (url.endsWith('/graphql')) return mockGraphqlRoute(body)
    const pullRes = mockPullReviewRoutes(url, method)
    if (pullRes) return pullRes
    const issueRes = mockIssueRoutes(url, method)
    if (issueRes) return issueRes
    return new Response(JSON.stringify({ message: `Unmocked ${method} ${url}` }), { status: 404 })
  }
  return { calls, mockFetch }
}
