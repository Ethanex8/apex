/**
 * Purpose: Unit tests for `useReviewAuth`, `useReviewDrafts`, and `useReviewDocSync` composables using injected storage, timers, and DOM stubs.
 * Usage: Executed via `node --test book/.vitepress/theme/review/composables.test.mts`.
 * Invariants: Exercises token restore/eviction/transient errors, stale seq guards, draft persistence/migration, and DOM observer/scroll sync lifecycle cleanly.
 */

import assert from 'node:assert/strict'
import { computed, ref } from 'vue'
import test from 'node:test'
import { buildTopLevelTarget } from './overlayHelpers.ts'
import { createReviewAuth, type ReviewStorageLike } from './useReviewAuth.ts'
import { createReviewDocSync } from './useReviewDocSync.ts'
import { createReviewDrafts } from './useReviewDrafts.ts'
import { makeDraft, makeMeta, TEST_CHAPTER_PATH, TEST_INLINE_LINE, TEST_PAT, TEST_PR_NUMBER, TEST_REPO } from './reviewFixtures.mts'
import type { RemoteReviewThread } from './types.ts'

/** Create an in-memory Web Storage stub backed by a `Map<string, string>`. */
function makeMemoryStorage(): ReviewStorageLike & { map: Map<string, string> } {
  const map = new Map<string, string>()
  return {
    map,
    getItem: (key) => map.get(key) ?? null,
    setItem: (key, value) => {
      map.set(key, value)
    },
    removeItem: (key) => {
      map.delete(key)
    },
  }
}

test('createReviewAuth restores saved tokens, handles transient errors, and evicts revoked 401/403 tokens', async () => {
  const local = makeMemoryStorage()
  const session = makeMemoryStorage()
  const authKey = `apex-pr-review-auth:${TEST_REPO}`
  local.setItem(authKey, JSON.stringify({ token: TEST_PAT, persistLocal: true }))

  let connectedCount = 0
  const okAuth = createReviewAuth({
    repo: TEST_REPO,
    storage: { local, session },
    verifyToken: async () => ({ login: 'Ethanex8', avatarUrl: 'https://a/1.png' }),
    onConnected: () => {
      connectedCount += 1
    },
  })
  await okAuth.restoreAuth()
  assert.equal(okAuth.auth.value.login, 'Ethanex8')

  const transientAuth = createReviewAuth({
    repo: TEST_REPO,
    storage: { local, session },
    verifyToken: async () => {
      throw new Error('503 Service Unavailable')
    },
  })
  await transientAuth.restoreAuth()
  assert.equal(transientAuth.auth.value.token, TEST_PAT)
  assert.match(transientAuth.authError.value, /Could not verify saved GitHub token yet/i)

  const revokedAuth = createReviewAuth({
    repo: TEST_REPO,
    storage: { local, session },
    verifyToken: async () => {
      throw new Error('401: Bad credentials')
    },
  })
  await revokedAuth.restoreAuth()
  assert.equal(revokedAuth.auth.value.token, '')
  assert.equal(local.getItem(authKey), null)

  okAuth.tokenInput.value = `  ${TEST_PAT}  `
  okAuth.persistLocalToggle.value = true
  await okAuth.connectToken()
  assert.equal(connectedCount, 1)
  assert.equal(Boolean(local.getItem(authKey)), true)
  assert.equal(session.getItem(authKey), null)

  okAuth.tokenInput.value = TEST_PAT
  okAuth.persistLocalToggle.value = false
  await okAuth.connectToken()
  assert.equal(Boolean(session.getItem(authKey)), true)
  assert.equal(local.getItem(authKey), null)
})

test('createReviewAuth clears errors on forgetToken, surfaces rejected verifyToken, and discards stale unmounted results', async () => {
  const local = makeMemoryStorage()
  const session = makeMemoryStorage()
  let rejectVerify!: (err: Error) => void

  const errCtl = createReviewAuth({
    repo: TEST_REPO,
    storage: { local, session },
    verifyToken: () => new Promise((_r, rej) => { rejectVerify = rej }),
  })
  errCtl.tokenInput.value = TEST_PAT
  const failing = errCtl.connectToken()
  rejectVerify(new Error('403 Forbidden'))
  await failing
  assert.equal(errCtl.authError.value, '403 Forbidden')
  errCtl.forgetToken()
  assert.equal(errCtl.authError.value, '')

  let resolveStale!: (v: { login: string; avatarUrl: string }) => void
  const staleCtl = createReviewAuth({
    repo: TEST_REPO,
    storage: { local, session },
    verifyToken: () => new Promise((r) => { resolveStale = r }),
  })
  staleCtl.tokenInput.value = TEST_PAT
  const inFlight = staleCtl.connectToken()
  staleCtl.markUnmounted()
  resolveStale({ login: 'Unmounted', avatarUrl: '' })
  await inFlight
  assert.equal(staleCtl.auth.value.token, '')
  assert.equal(staleCtl.authBusy.value, true)
})

test('createReviewDrafts handles full-success batches, partial failures, uniform DraftStageResult, and busy re-entrancy', async () => {
  const storage = makeMemoryStorage()
  const meta = makeMeta()
  const draftKey = `apex-pr-review-drafts:${meta.repo}#${meta.prNumber}`
  storage.setItem(draftKey, JSON.stringify({ drafts: [makeDraft({ id: 'keep-failed', body: 'Failing draft' })], summaryBody: 'Legacy note' }))

  let refreshCalls = 0
  const ctl = createReviewDrafts({
    meta,
    storage,
    submitBatch: async (_m, list) => ({
      outcomes: list.map((d) =>
        d.id === 'keep-failed' ? { draftId: d.id, ok: false, error: 'Hunk outdated' } : { draftId: d.id, ok: true },
      ),
      summaryOk: true,
    }),
    onSubmitted: () => { refreshCalls += 1 },
  })
  ctl.loadDraftState()
  assert.equal(ctl.drafts.value.length, 2)

  const topTarget = buildTopLevelTarget(TEST_PR_NUMBER)
  assert.equal(ctl.queueCommentDraft(topTarget, '   ').ok, false)
  const queued = ctl.queueCommentDraft(topTarget, 'Added note')
  assert.equal(queued.ok, true)

  const thread: RemoteReviewThread = {
    id: 'T1', rootCommentId: 101, path: TEST_CHAPTER_PATH, line: TEST_INLINE_LINE, startLine: null,
    isResolved: false, isOutdated: false, canResolve: true, source: 'inline', url: '',
    comments: [{ id: 101, author: 'Ethanex8', avatarUrl: '', body: 'Note', createdAt: '', url: '' }],
  }
  assert.equal(ctl.stageThreadReply(thread, '   ').ok, false)
  const replyRes = ctl.stageThreadReply(thread, 'Thanks!')
  assert.equal(replyRes.ok, true)
  ctl.removeDraft(replyRes.draftId!)
  ctl.toggleThreadResolved(thread)
  assert.equal(ctl.threadStatusLabel(thread), 'Pending Resolve')

  assert.equal(await ctl.submitQueuedReview(''), 'needs_auth')
  assert.equal(await ctl.submitQueuedReview(TEST_PAT), 'submitted')
  assert.equal(refreshCalls, 1)
  assert.deepEqual(ctl.drafts.value.map((d) => d.id), ['keep-failed'])

  // Verify 100%-success batch notice + concurrent `busy` re-entrancy rejection.
  let releaseSubmit!: () => void
  const cleanCtl = createReviewDrafts({
    meta,
    storage: makeMemoryStorage(),
    submitBatch: async (_m, list) => {
      await new Promise<void>((r) => { releaseSubmit = r })
      return { outcomes: list.map((d) => ({ draftId: d.id, ok: true })), summaryOk: true }
    },
  })
  cleanCtl.queueCommentDraft(topTarget, 'Clean note')
  const firstRun = cleanCtl.submitQueuedReview(TEST_PAT)
  assert.equal(await cleanCtl.submitQueuedReview(TEST_PAT), 'busy')
  releaseSubmit()
  await firstRun
  assert.match(cleanCtl.submitNotice.value, /Submitted 1 item\(s\)/)
})

/** Install minimal global browser/observer shims cleanly inside a try/finally test scope. */
function installDocSyncEnv() {
  const g = globalThis as Record<string, unknown>
  const saved = {
    window: g.window, document: g.document, IntersectionObserver: g.IntersectionObserver,
    MutationObserver: g.MutationObserver, ResizeObserver: g.ResizeObserver, HTMLDetailsElement: g.HTMLDetailsElement,
  }
  const winListeners = new Map<string, Set<() => void>>()
  const docListeners = new Map<string, Set<() => void>>()
  const detailsEl = { open: false, parentElement: null }
  const blockEl = {
    tagName: 'P',
    dataset: { srcLine: '14', srcEnd: '14' },
    classList: { add: () => undefined, remove: () => undefined },
    scrollIntoView: () => undefined,
    parentElement: detailsEl,
    closest: () => null,
    querySelector: () => null,
    getBoundingClientRect: () => ({ top: 100, left: 320, right: 920, height: 40, width: 600 }),
  }
  const docRoot = {
    contains: () => true,
    getBoundingClientRect: () => ({ left: 320 }),
    querySelectorAll: () => [blockEl],
  }
  let ioCb: ((entries: Array<{ target: unknown; isIntersecting: boolean }>) => void) | null = null
  let moCb: (() => void) | null = null
  let roCb: (() => void) | null = null
  g.HTMLDetailsElement = class {}
  Object.setPrototypeOf(detailsEl, (g.HTMLDetailsElement as { prototype: object }).prototype)
  g.IntersectionObserver = class {
    constructor(cb: typeof ioCb) { ioCb = cb }
    observe() { /* no-op */ }
    disconnect() { /* no-op */ }
  }
  g.MutationObserver = class { constructor(cb: () => void) { moCb = cb } observe() { /* no-op */ } disconnect() { /* no-op */ } }
  g.ResizeObserver = class { constructor(cb: () => void) { roCb = cb } observe() { /* no-op */ } disconnect() { /* no-op */ } }
  g.window = {
    innerWidth: 1280, scrollX: 0, scrollY: 50,
    requestAnimationFrame: (cb: () => void) => { cb(); return 1 },
    cancelAnimationFrame: () => undefined,
    setTimeout: (cb: () => void) => { cb(); return 1 },
    clearTimeout: () => undefined,
    addEventListener: (k: string, fn: () => void) => winListeners.set(k, (winListeners.get(k) ?? new Set()).add(fn)),
    removeEventListener: (k: string, fn: () => void) => winListeners.get(k)?.delete(fn),
    getSelection: () => null,
  }
  g.document = {
    visibilityState: 'visible',
    documentElement: { clientWidth: 1280, style: { overflow: '' } },
    body: { style: { overflow: '' } },
    querySelector: (s: string) => (s === '.vp-doc' ? docRoot : null),
    addEventListener: (k: string, fn: () => void) => docListeners.set(k, (docListeners.get(k) ?? new Set()).add(fn)),
    removeEventListener: (k: string, fn: () => void) => docListeners.get(k)?.delete(fn),
  }
  return {
    blockEl, detailsEl, winListeners, docListeners,
    triggerIntersect: (isIntersecting: boolean) => ioCb?.([{ target: blockEl, isIntersecting }]),
    triggerMutation: () => moCb?.(),
    triggerResize: () => roCb?.(),
    restore: () => Object.assign(g, saved),
  }
}

test('createReviewDocSync measures visible diff blocks, locks body scroll, jumps to lines, and cleans up on unmount', () => {
  const env = installDocSyncEnv()
  try {
    let refreshes = 0
    const docSync = createReviewDocSync({
      meta: makeMeta(),
      currentRepoPath: computed(() => TEST_CHAPTER_PATH),
      pageThreads: computed(() => [
        { id: 'T1', rootCommentId: 101, path: TEST_CHAPTER_PATH, line: 14, startLine: null, isResolved: false, isOutdated: false, canResolve: true, source: 'inline', url: '', comments: [] },
      ]),
      showGutter: ref(true),
      effectiveThreadResolved: () => false,
      onAutoRefresh: () => { refreshes += 1 },
    })
    docSync.mountDomListeners()
    docSync.attachDocObservers()
    env.triggerIntersect(true)
    assert.equal(docSync.gutterMarks.value.length, 1)
    assert.equal(docSync.blockAddButtons.value.length, 1)
    assert.equal(docSync.threadMarkers.value.length, 1)

    env.triggerIntersect(false)
    assert.equal(docSync.gutterMarks.value.length, 0)
    env.triggerMutation()
    env.triggerResize()

    docSync.syncBodyScrollLock(true)
    assert.equal((globalThis as { document: { body: { style: { overflow: string } } } }).document.body.style.overflow, 'hidden')
    docSync.scheduleRouteScroll(14)
    assert.equal(env.detailsEl.open, true)
    docSync.cancelRouteScroll()
    docSync.clearSelection()

    for (const fn of env.winListeners.get('focus') ?? []) fn()
    for (const fn of env.winListeners.get('resize') ?? []) fn()
    for (const fn of env.docListeners.get('selectionchange') ?? []) fn()
    assert.equal(refreshes, 1)

    docSync.unmountDomListeners()
    assert.equal((env.winListeners.get('focus')?.size ?? 0), 0)
  } finally {
    env.restore()
  }
})

test('useReviewAuth and useReviewDrafts tolerate storage failures and null SSR storage cleanly', async () => {
  const brokenStorage: ReviewStorageLike = {
    getItem: () => { throw new Error('SecurityError') },
    setItem: () => { throw new Error('QuotaExceededError') },
    removeItem: () => { throw new Error('SecurityError') },
  }
  const authCtl = createReviewAuth({
    repo: TEST_REPO,
    storage: { local: brokenStorage, session: brokenStorage },
    verifyToken: async () => ({ login: 'Ethanex8', avatarUrl: '' }),
  })
  authCtl.tokenInput.value = '   '
  await authCtl.connectToken()
  assert.match(authCtl.authError.value, /Paste a fine-grained GitHub PAT/i)

  await authCtl.restoreAuth()
  authCtl.tokenInput.value = TEST_PAT
  await authCtl.connectToken()
  assert.equal(authCtl.auth.value.login, 'Ethanex8')

  const sessionStorage = makeMemoryStorage()
  const sessionKey = `apex-pr-review-auth:${TEST_REPO}`
  sessionStorage.setItem(sessionKey, JSON.stringify({ token: TEST_PAT }))
  const sessionAuth = createReviewAuth({
    repo: TEST_REPO,
    storage: { local: makeMemoryStorage(), session: sessionStorage },
    verifyToken: async () => ({ login: 'SessionUser', avatarUrl: '' }),
  })
  await sessionAuth.restoreAuth()
  assert.equal(sessionAuth.persistLocalToggle.value, false)

  const draftsCtl = createReviewDrafts({ meta: makeMeta(), storage: brokenStorage })
  draftsCtl.loadDraftState()
  assert.equal(draftsCtl.queueCommentDraft(buildTopLevelTarget(TEST_PR_NUMBER), 'Safe').ok, true)
  assert.equal(
    draftsCtl.queueCommentDraft(
      { ...buildTopLevelTarget(TEST_PR_NUMBER), path: TEST_CHAPTER_PATH, startLine: 14, endLine: 14, apiStartLine: 14, apiLine: 14, mode: 'inline' },
      'Inline note',
    ).ok,
    true,
  )
  draftsCtl.toggleThreadResolved({ id: 'R1', rootCommentId: 1, path: '', line: null, startLine: null, isResolved: false, isOutdated: false, canResolve: false, source: 'rest' as 'issue', url: '', comments: [] })
  assert.equal(draftsCtl.drafts.value.length, 2)
  const resolvable: RemoteReviewThread = { id: 'T9', rootCommentId: 9, path: TEST_CHAPTER_PATH, line: 14, startLine: null, isResolved: false, isOutdated: false, canResolve: true, source: 'inline', url: '', comments: [] }
  draftsCtl.toggleThreadResolved(resolvable)
  assert.equal(draftsCtl.effectiveThreadResolved(resolvable), true)
  draftsCtl.toggleThreadResolved(resolvable)
  assert.equal(draftsCtl.effectiveThreadResolved(resolvable), false)

  const defaultDrafts = createReviewDrafts({
    meta: makeMeta(),
    submitBatch: async () => { throw new Error('Network timeout') },
  })
  assert.equal(await defaultDrafts.submitQueuedReview(TEST_PAT), 'empty')
  defaultDrafts.queueCommentDraft(buildTopLevelTarget(TEST_PR_NUMBER), 'Retry')
  assert.equal(await defaultDrafts.submitQueuedReview(TEST_PAT), 'submitted')
  assert.equal(defaultDrafts.submitError.value, 'Network timeout')
  const ssrDrafts = createReviewDrafts({ meta: makeMeta(), storage: null })
  ssrDrafts.loadDraftState()
  ssrDrafts.saveDraftState()
  assert.equal(ssrDrafts.drafts.value.length, 0)
})

test('createReviewDocSync handles detached blocks, grouped thread anchors, missing IntersectionObserver, and missing docRoot', () => {
  const env = installDocSyncEnv()
  const g = globalThis as Record<string, unknown>
  try {
    g.IntersectionObserver = undefined
    let containsBlock = true
    const multiDoc = {
      contains: () => containsBlock,
      getBoundingClientRect: () => ({ left: 320 }),
      querySelectorAll: () => [env.blockEl],
    }
    ;(g.document as { querySelector: (s: string) => unknown }).querySelector = (s) => (s === '.vp-doc' ? multiDoc : null)
    const docSync = createReviewDocSync({
      meta: makeMeta(),
      currentRepoPath: computed(() => TEST_CHAPTER_PATH),
      pageThreads: computed(() => [
        { id: 'T1', rootCommentId: 101, path: TEST_CHAPTER_PATH, line: 14, startLine: null, isResolved: false, isOutdated: false, canResolve: true, source: 'inline', url: '', comments: [] },
        { id: 'T2', rootCommentId: 102, path: TEST_CHAPTER_PATH, line: 14, startLine: null, isResolved: true, isOutdated: false, canResolve: true, source: 'inline', url: '', comments: [] },
      ]),
      showGutter: ref(true),
      effectiveThreadResolved: (t) => t.isResolved,
      onAutoRefresh: () => undefined,
    })
    docSync.attachDocObservers()
    assert.equal(docSync.threadMarkers.value[0]?.threads.length, 2)
    containsBlock = false
    docSync.scheduleMeasure()
    assert.equal(docSync.gutterMarks.value.length, 0)
    ;(g.document as { querySelector: (s: string) => unknown }).querySelector = () => null
    docSync.attachDocObservers()
    docSync.scheduleMeasure()
    assert.equal(docSync.blockAddButtons.value.length, 0)
  } finally {
    env.restore()
  }
})
