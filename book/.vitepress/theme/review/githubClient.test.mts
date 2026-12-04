/**
 * Purpose: Standalone Node unit tests for GitHub HTTP transport, preview marker codec, thread fetching, and batched review submission.
 * Usage: Executed via `node --test book/.vitepress/theme/review/githubClient.test.mts`.
 * Invariants: Every test exercises one clear transport/codec/submission contract with injected `FetchLike` stubs and zero live HTTP traffic.
 */

import assert from 'node:assert/strict'
import test from 'node:test'
import {
  fetchPaginatedRest,
  fetchPrHeadInfo,
  fetchPrThreads,
  formatGitHubPermissionError,
  formatMarkdownBundle,
  formatPreviewLocationBody,
  parseAgentAttribution,
  parsePreviewLocationMarker,
  replyToThread,
  setThreadResolved,
  submitBatchedReview,
  verifyGitHubToken,
  type FetchLike,
} from './githubClient.ts'
import {
  makeDraft,
  makeGitHubStub,
  makeMeta,
  makeResolveDraft,
  TEST_BOT_BANNER_ID,
  TEST_CHAPTER_PATH,
  TEST_FILE_LINE,
  TEST_HEAD_SHA,
  TEST_INLINE_COMMENT_ID,
  TEST_INLINE_LINE,
  TEST_ISSUE_COMMENT_ID,
  TEST_ISSUE_LINE,
  TEST_PAGE2_CURSOR,
  TEST_PAGE2_LINE,
  TEST_PAGE2_THREAD_ID,
  TEST_PAT,
  TEST_PR_NUMBER,
  TEST_REPO,
  TEST_REVIEW_COMMENT_ID,
  TEST_TIMESTAMP,
} from './reviewFixtures.mts'
import type { DraftComment } from './types.ts'

test('verifyGitHubToken and fetchPrHeadInfo authenticate, cache-bust, and reject malformed responses', async () => {
  const { calls, mockFetch } = makeGitHubStub()
  const user = await verifyGitHubToken(TEST_PAT, mockFetch)
  assert.equal(user.login, 'Ethanex8')
  assert.equal(calls[0].auth, `Bearer ${TEST_PAT}`)
  await assert.rejects(verifyGitHubToken('   ', async () => new Response('{}')), /cannot be empty/i)
  await assert.rejects(verifyGitHubToken(TEST_PAT, async () => new Response('<html>bad</html>', { status: 200 })), /Invalid JSON response from GitHub \(200\)/)
  await assert.rejects(verifyGitHubToken(TEST_PAT, async () => new Response('null', { status: 200 })), /expected JSON object or array/i)
  await assert.rejects(verifyGitHubToken(TEST_PAT, async () => new Response('<html>Gateway Error</html>', { status: 502 })), /502: GitHub API error \(502\)/)

  const headInfo = await fetchPrHeadInfo(TEST_REPO, TEST_PR_NUMBER, TEST_PAT, async (input) => {
    assert.match(String(input), new RegExp(`/pulls/${TEST_PR_NUMBER}\\?_t=\\d+$`))
    return new Response(JSON.stringify({ head: { sha: 'deadbeef1234' }, state: 'open' }), { status: 200 })
  })
  assert.deepEqual(headInfo, { headSha: 'deadbeef1234', state: 'open' })
  await assert.rejects(fetchPrHeadInfo(TEST_REPO, TEST_PR_NUMBER, TEST_PAT, async () => new Response('{"head":{}}', { status: 200 })), /omitted head SHA or state/i)
})

test('fetchPaginatedRest validates URL params, pages cleanly, and rejects runaway loops', async () => {
  const customPaged = await fetchPaginatedRest<{ id: number }>(
    `https://api.github.com/repos/${TEST_REPO}/issues/1/comments?per_page=2`,
    TEST_PAT,
    async (input) => {
      const url = String(input)
      if (!/[?&]page=/.test(url)) return new Response(JSON.stringify([{ id: 1 }, { id: 2 }]), { status: 200 })
      if (/[?&]page=2\b/.test(url)) return new Response(JSON.stringify([{ id: 3 }]), { status: 200 })
      return new Response('[]', { status: 200 })
    },
  )
  assert.deepEqual(customPaged.map((x) => x.id), [1, 2, 3])
  await assert.rejects(fetchPaginatedRest(`https://api.github.com/repos/${TEST_REPO}/issues/1/comments?page=2`, TEST_PAT), /must not specify page=/i)
  await assert.rejects(fetchPaginatedRest(`https://api.github.com/repos/${TEST_REPO}/issues/1/comments?per_page=abc`, TEST_PAT), /Invalid per_page limit/i)
  await assert.rejects(fetchPaginatedRest(`https://api.github.com/repos/${TEST_REPO}/issues/1/comments?per_page=200`, TEST_PAT), /Invalid per_page limit/i)
  await assert.rejects(
    fetchPaginatedRest(`https://api.github.com/repos/${TEST_REPO}/issues/1/comments?per_page=1`, TEST_PAT, async () => new Response(JSON.stringify([{ id: 1 }]), { status: 200 })),
    /Exceeded maximum pagination limit/i,
  )
})

test('fetchPrThreads paginates GraphQL cursor C1 and falls back cleanly to anonymous REST', async () => {
  const { calls, mockFetch } = makeGitHubStub()
  const authThreads = await fetchPrThreads(TEST_REPO, TEST_PR_NUMBER, TEST_PAT, mockFetch)
  const gqlCalls = calls.filter((c) => c.url.endsWith('/graphql'))
  assert.equal(gqlCalls.length, 2)
  assert.equal((gqlCalls[1].body as { variables: { after: string | null } }).variables.after, TEST_PAGE2_CURSOR)
  assert.equal(authThreads.length, 4)
  assert.equal(authThreads[1].id, TEST_PAGE2_THREAD_ID)
  assert.equal(authThreads[1].line, TEST_PAGE2_LINE)
  assert.equal(authThreads.find((t) => t.source === 'issue')?.line, TEST_ISSUE_LINE)

  const anon = makeGitHubStub()
  const anonThreads = await fetchPrThreads(TEST_REPO, TEST_PR_NUMBER, '', anon.mockFetch)
  assert.equal(anon.calls.some((c) => c.url.endsWith('/graphql')), false)
  assert.equal(anonThreads.length, 3)
  assert.equal(anonThreads[0].source, 'file')
  assert.equal(anonThreads[0].line, TEST_FILE_LINE)
  assert.equal(anonThreads[0].comments.length, 2)
})

test('fetchPrThreads isolates review/issue IDs, handles overrides, outdated spans, and pagination faults', async () => {
  const page1Inline = Array.from({ length: 100 }, (_, i) => ({
    id: 1000 + i, path: TEST_CHAPTER_PATH, line: 10, original_line: 10, body: `Comment ${i}`, user: { login: 'u' },
  }))
  const page2Inline = [
    { id: 1000, in_reply_to_id: 1000, path: TEST_CHAPTER_PATH, body: 'Reply', user: { login: 'u' } },
    { id: 2000, path: TEST_CHAPTER_PATH, line: null, body: 'File\n<!-- apex-preview-loc: path=systems/brain/chapters/01_isa.md line=5 -->', user: { login: 'u' } },
  ]
  const multiPageRest = await fetchPrThreads(TEST_REPO, TEST_PR_NUMBER, '', async (input) => {
    const url = String(input)
    if (url.includes(`/pulls/${TEST_PR_NUMBER}/comments`)) {
      return new Response(JSON.stringify(url.includes('page=2') ? page2Inline : page1Inline), { status: 200 })
    }
    if (url.includes(`/pulls/${TEST_PR_NUMBER}/reviews`)) {
      return new Response(JSON.stringify([{ id: 777, state: 'COMMENTED', body: 'Review #777', user: { login: 'h', type: 'User' } }]), { status: 200 })
    }
    if (url.includes(`/issues/${TEST_PR_NUMBER}/comments`)) {
      return new Response(JSON.stringify([
        { id: 777, body: 'Issue #777', user: { login: 'h', type: 'User' } },
        { id: 888, body: 'Orphan\n<!-- apex-preview-reply-to: 99999 -->', user: { login: 'h', type: 'User' } },
      ]), { status: 200 })
    }
    return new Response('[]', { status: 200 })
  })
  assert.equal(multiPageRest.some((t) => t.id === 'review:777'), true)
  assert.equal(multiPageRest.some((t) => t.id === 'issue:777'), true)
  assert.equal(multiPageRest.some((t) => t.id === 'issue:888'), true)
  assert.equal(multiPageRest.find((t) => t.id === 'rest:2000')?.source, 'file')

  const blankTokenCalls: string[] = []
  await fetchPrThreads(TEST_REPO, TEST_PR_NUMBER, '   ', async (input) => {
    blankTokenCalls.push(String(input))
    return new Response('[]', { status: 200 })
  })
  assert.equal(blankTokenCalls.some((u) => u.endsWith('/graphql')), false)

  await assert.rejects(fetchPrThreads(TEST_REPO, 0, TEST_PAT), /Invalid pull request number/i)
  await assert.rejects(fetchPrThreads('../..', TEST_PR_NUMBER, TEST_PAT), /Invalid repository slug/i)
  await assert.rejects(fetchPrThreads('owner/repo?x=1', TEST_PR_NUMBER, TEST_PAT), /Invalid repository slug/i)
  await assert.rejects(
    fetchPrThreads(TEST_REPO, TEST_PR_NUMBER, TEST_PAT, async (input) =>
      String(input).endsWith('/graphql')
        ? new Response('{"data":{"repository":{"pullRequest":null}}}', { status: 200 })
        : new Response('[]', { status: 200 }),
    ),
    /missing pullRequest\/reviewThreads/i,
  )
  await assert.rejects(
    fetchPrThreads(TEST_REPO, TEST_PR_NUMBER, TEST_PAT, async (input) =>
      String(input).endsWith('/graphql')
        ? new Response(JSON.stringify({ data: { repository: { pullRequest: { reviewThreads: { pageInfo: { hasNextPage: true, endCursor: 'SAME' }, nodes: [] } } } } }), { status: 200 })
        : new Response('[]', { status: 200 }),
    ),
    /stalled on repeated endCursor/i,
  )
})

test('fetchPrThreads recovers outdated startLine spans and respects newer root edit timestamps over overrides', async () => {
  const threads = await fetchPrThreads(TEST_REPO, TEST_PR_NUMBER, TEST_PAT, async (input) => {
    const url = String(input)
    if (url.endsWith('/graphql')) {
      return new Response(
        JSON.stringify({
          data: {
            repository: {
              pullRequest: {
                reviewThreads: {
                  pageInfo: { hasNextPage: false, endCursor: null },
                  nodes: [
                    {
                      id: 'T_OUTDATED',
                      isResolved: false,
                      isOutdated: true,
                      path: TEST_CHAPTER_PATH,
                      line: null,
                      startLine: null,
                      originalLine: 19,
                      originalStartLine: 15,
                      comments: { nodes: [{ databaseId: 66, body: 'Outdated', createdAt: TEST_TIMESTAMP, url: '', author: { login: 'h', avatarUrl: '' } }] },
                    },
                  ],
                },
              },
            },
          },
        }),
        { status: 200 },
      )
    }
    if (url.includes(`/issues/${TEST_PR_NUMBER}/comments`)) {
      return new Response(
        JSON.stringify([
          { id: 90, body: 'Author reopened', created_at: '2026-11-25T01:00:00Z', updated_at: '2026-11-25T03:00:00Z', user: { login: 'h', type: 'User' } },
          { id: 91, body: '<!-- apex-preview-state: root=90 resolved=1 -->', created_at: '2026-11-25T02:00:00Z', user: { login: 'other', type: 'User' } },
        ]),
        { status: 200 },
      )
    }
    return new Response('[]', { status: 200 })
  })
  assert.equal(threads.find((t) => t.id === 'T_OUTDATED')?.startLine, 15)
  assert.equal(threads.find((t) => t.id === 'issue:90')?.isResolved, false)
})

test('submitBatchedReview dispatches inline, file, issue, summary, reply, and resolve drafts accurately', async () => {
  const { calls, mockFetch } = makeGitHubStub()
  const drafts: DraftComment[] = [
    makeDraft({ id: 'd1', body: 'Single line' }),
    makeDraft({ id: 'd2', startLine: 15, endLine: 17, apiStartLine: 15, apiLine: 17, body: 'Multi line' }),
    makeDraft({ id: 'd3', startLine: 30, endLine: 30, apiStartLine: 30, apiLine: 30, mode: 'file', body: 'File fallback' }),
    makeDraft({ id: 'd4', path: 'VISION.md', startLine: 7, endLine: 7, apiStartLine: 7, apiLine: 7, mode: 'issue', body: 'Page note' }),
    makeDraft({ id: 'r1', kind: 'reply', sectionTitle: 'Reply', blockKind: 'reply', body: 'Inline reply', replyTarget: { threadId: 'PRRT_1', rootCommentId: TEST_INLINE_COMMENT_ID, source: 'inline', author: 'Ethanex8', path: TEST_CHAPTER_PATH, line: TEST_INLINE_LINE } }),
    makeResolveDraft('res1', true, 'inline'),
    makeResolveDraft('res2', true, 'issue', 'General note'),
  ]
  const res = await submitBatchedReview(makeMeta(), drafts, 'Overall solid', 'COMMENT', TEST_PAT, mockFetch)
  assert.equal(res.summaryOk, true)
  assert.equal(res.outcomes.every((o) => o.ok), true)

  const reviewCall = calls.find((c) => c.method === 'POST' && c.url.endsWith(`/pulls/${TEST_PR_NUMBER}/reviews`))
  const reviewBody = reviewCall?.body as { commit_id: string; comments: Array<Record<string, unknown>> }
  assert.equal(reviewBody.commit_id, TEST_HEAD_SHA)
  assert.equal('start_line' in reviewBody.comments[0], false)
  assert.equal(reviewBody.comments[1].start_line, 15)

  const summaryStub = makeGitHubStub()
  await submitBatchedReview(makeMeta(), [], 'Only overall note', 'COMMENT', TEST_PAT, summaryStub.mockFetch)
  const summaryPayload = summaryStub.calls.find((c) => c.method === 'POST')?.body as Record<string, unknown>
  assert.equal('commit_id' in summaryPayload, false)
  assert.equal('comments' in summaryPayload, false)

  const patchCall = calls.find((c) => c.method === 'PATCH' && c.url.endsWith(`/issues/comments/${TEST_BOT_BANNER_ID}`))
  assert.match(String((patchCall?.body as { body: string } | undefined)?.body), /<!-- apex-preview-resolved: 1 -->/)
})

test('submitBatchedReview isolates invalid drafts and clamps non-positive apiStartLine cleanly', async () => {
  let postedInline: Record<string, unknown> | null = null
  const mixed = await submitBatchedReview(
    makeMeta(),
    [
      makeDraft({ id: 'bad-inline', mode: 'inline', apiLine: 0, body: 'Zero line' }),
      makeDraft({ id: 'bad-file', mode: 'file', path: '  ', body: 'Missing path' }),
      makeDraft({ id: 'blank', mode: 'inline', body: '   ' }),
      makeDraft({ id: 'ok-clamp', mode: 'inline', apiStartLine: 0, apiLine: 14, body: 'Clamped start' }),
      makeResolveDraft('ok-resolve', true, 'issue', 'Note'),
    ],
    '',
    'COMMENT',
    TEST_PAT,
    async (input, init) => {
      if (String(input).endsWith(`/pulls/${TEST_PR_NUMBER}/reviews`)) {
        postedInline = JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>
      }
      return new Response('{}', { status: 200 })
    },
  )
  assert.deepEqual(mixed.outcomes.map((o) => [o.draftId, o.ok]), [
    ['bad-inline', false],
    ['bad-file', false],
    ['blank', false],
    ['ok-clamp', true],
    ['ok-resolve', true],
  ])
  const sent = (postedInline as { comments?: Array<Record<string, unknown>> } | null)?.comments ?? []
  assert.equal(sent.length, 1)
  assert.equal('start_line' in sent[0], false)
})

test('replyToThread, setThreadResolved, and formatGitHubPermissionError enforce validation and superseding markers', async () => {
  const { calls, mockFetch } = makeGitHubStub()
  const threads = await fetchPrThreads(TEST_REPO, TEST_PR_NUMBER, TEST_PAT, mockFetch)
  const issueThread = threads.find((t) => t.source === 'issue')!

  await replyToThread(TEST_REPO, TEST_PR_NUMBER, issueThread, 'Follow-up!', TEST_PAT, mockFetch)
  const issueReply = calls.find((c) => c.method === 'POST' && c.url.endsWith(`/issues/${TEST_PR_NUMBER}/comments`))
  assert.match(String((issueReply?.body as { body: string } | undefined)?.body), new RegExp(`<!-- apex-preview-reply-to: ${TEST_ISSUE_COMMENT_ID} -->`))

  const overrideCalls: Array<{ method: string; body: string }> = []
  await setThreadResolved(
    TEST_REPO,
    TEST_PR_NUMBER,
    { id: 'issue:90', rootCommentId: 90, path: '', line: null, startLine: null, isResolved: true, isOutdated: false, canResolve: true, hasStateOverride: true, source: 'issue', url: '', rawRootBody: 'Note', comments: [] },
    false,
    TEST_PAT,
    async (_input, init) => {
      overrideCalls.push({ method: String(init?.method), body: String(init?.body ?? '') })
      return new Response('{}', { status: 200 })
    },
  )
  assert.deepEqual(overrideCalls.map((c) => c.method), ['PATCH', 'POST'])
  assert.match(overrideCalls[1].body, /apex-preview-state: root=90 resolved=0/)

  const gql403Fetch: FetchLike = async () => new Response(JSON.stringify({ errors: [{ message: 'Resource not accessible by personal access token' }] }), { status: 200 })
  const gqlErr = await submitBatchedReview(makeMeta(), [makeResolveDraft('res_err', true, 'inline')], '', 'COMMENT', TEST_PAT, gql403Fetch)
  assert.match(gqlErr.outcomes[0].error ?? '', /Contents: Read and write/)

  assert.equal(formatGitHubPermissionError('Not Found', 'read'), 'Not Found')
  await assert.rejects(replyToThread(TEST_REPO, TEST_PR_NUMBER, issueThread, '   ', TEST_PAT), /cannot be empty/i)
  await assert.rejects(setThreadResolved(TEST_REPO, TEST_PR_NUMBER, { ...issueThread, id: '   ', source: 'inline' }, true, TEST_PAT), /Thread ID cannot be empty/i)
  await assert.rejects(setThreadResolved(TEST_REPO, TEST_PR_NUMBER, { ...issueThread, source: 'inline' }, false, TEST_PAT, async () => new Response('{"data":{"unresolveReviewThread":{}}}', { status: 200 })), /omitted updated thread resolution state/i)
})

test('markerCodec parses markers/attributions, formats multi-line blockquotes, and fails fast on invalid paths', () => {
  const parsed = parsePreviewLocationMarker(`Fix\n<!-- apex-preview-loc: path=VISION.md line=10-14 -->\n<!-- apex-preview-resolved: 1 -->\n<!-- apex-preview-reply-to: ${TEST_REVIEW_COMMENT_ID} -->`)
  assert.equal(parsed.startLine, 10)
  assert.equal(parsed.line, 14)
  assert.equal(parsed.isResolved, true)
  assert.equal(parsed.replyToId, TEST_REVIEW_COMMENT_ID)
  assert.equal(parsed.cleanedBody, 'Fix')

  assert.deepEqual(parseAgentAttribution('🤖 **[Antigravity]**\n\nFixed.'), { isAgent: true, cleanedBody: 'Fixed.' })
  assert.deepEqual(parseAgentAttribution('Human note'), { isAgent: false, cleanedBody: 'Human note' })

  const multiQuote = formatPreviewLocationBody('Fix word', TEST_CHAPTER_PATH, 10, 11, 'Line 1\nLine 2', 'Intro')
  assert.match(multiQuote, /\n> Line 1\n> Line 2\n/)
  const bundle = formatMarkdownBundle(makeMeta(), [makeDraft({ id: 'mq', quote: 'Alpha\nBeta', body: 'Check' })], 'Summary')
  assert.match(bundle, /  > Alpha\n  > Beta/)

  assert.throws(() => formatPreviewLocationBody('Fix', 'bad path.md', 1, 2), /Invalid preview location path/i)
  assert.throws(() => formatPreviewLocationBody('Fix', TEST_CHAPTER_PATH, 5, 3), /Invalid preview location line range/i)
  assert.throws(() => formatMarkdownBundle(makeMeta(), [makeDraft({ id: 'r', kind: 'reply', body: 'hi' })], ''), /missing replyTarget/i)
  assert.throws(() => formatMarkdownBundle(makeMeta(), [makeDraft({ id: 's', kind: 'resolve', body: '' })], ''), /missing resolveTarget/i)
})

test('githubClient edge guards reject non-array REST pages, missing login, review PUT fallbacks, and inline batch HTTP failures', async () => {
  await assert.rejects(
    fetchPaginatedRest(`https://api.github.com/repos/${TEST_REPO}/issues/1/comments`, TEST_PAT, async () => new Response('{"not":"array"}', { status: 200 })),
    /non-array REST response/i,
  )
  await assert.rejects(
    verifyGitHubToken(TEST_PAT, async () => new Response('{"login":"  "}', { status: 200 })),
    /omitted authenticated login/i,
  )
  await assert.rejects(
    replyToThread(TEST_REPO, TEST_PR_NUMBER, { id: 'i:0', rootCommentId: 0, path: '', line: null, startLine: null, isResolved: false, isOutdated: false, canResolve: true, source: 'issue', url: '', comments: [] }, 'ok', TEST_PAT),
    /Invalid comment root ID/i,
  )
  assert.match(formatGitHubPermissionError('Resource not accessible by personal access token', 'rest_write'), /Issues: Read and write/)

  // Verify `review` PUT resolution falls back to state override on 403/404 and rethrows 500 errors.
  const reviewFallbackCalls: string[] = []
  await setThreadResolved(
    TEST_REPO,
    TEST_PR_NUMBER,
    { id: 'review:77', rootCommentId: 77, path: 'PR Summary', line: null, startLine: null, isResolved: false, isOutdated: false, canResolve: true, source: 'review', url: '', rawRootBody: 'Note', comments: [] },
    true,
    TEST_PAT,
    async (input, init) => {
      reviewFallbackCalls.push(`${String(init?.method)}:${String(input)}`)
      return String(init?.method) === 'PUT'
        ? new Response('{"message":"Forbidden"}', { status: 403 })
        : new Response('{}', { status: 201 })
    },
  )
  assert.equal(reviewFallbackCalls.some((c) => c.startsWith('PUT:')), true)
  assert.equal(reviewFallbackCalls.some((c) => c.startsWith('POST:')), true)
  await assert.rejects(
    setThreadResolved(
      TEST_REPO,
      TEST_PR_NUMBER,
      { id: 'review:77', rootCommentId: 77, path: 'PR Summary', line: null, startLine: null, isResolved: false, isOutdated: false, canResolve: true, source: 'review', url: '', rawRootBody: 'Note', comments: [] },
      true,
      TEST_PAT,
      async () => new Response('{"message":"Boom"}', { status: 500 }),
    ),
    /500: Boom/,
  )

  // Missing reply/resolve target metadata, unsupported draft mode, and inline POST HTTP 500 populate failed outcomes cleanly.
  const edgeBatch = await submitBatchedReview(
    makeMeta(),
    [
      makeDraft({ id: 'no-rep', kind: 'reply', body: 'hi' }),
      makeDraft({ id: 'no-res', kind: 'resolve', body: '' }),
      makeDraft({ id: 'bad-mode', mode: 'bogus' as DraftComment['mode'], body: 'hi' }),
      makeDraft({ id: 'fail-inline', mode: 'inline', body: 'Broken' }),
    ],
    '',
    'COMMENT',
    TEST_PAT,
    async () => new Response('{"message":"Validation Failed"}', { status: 422 }),
  )
  assert.deepEqual(edgeBatch.outcomes.map((o) => o.ok), [false, false, false, false])
  assert.equal(edgeBatch.summaryOk, false)
})
