/**
 * Purpose: Standalone Node unit tests covering DOM source mapping, layout geometry, pure overlay helpers, presentation formatters, and Vue SFC template compilation.
 * Usage: Executed via `node --test book/.vitepress/theme/review/layoutAndHelpers.test.mts`.
 * Invariants: Every test validates a cohesive pure contract with zero network calls; SFC compilation verifies zero unresolved `_ctx` template bindings across all theme `.vue` components.
 */

import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { compileScript, compileTemplate, parse } from '@vue/compiler-sfc'
import { createMarkdownRenderer } from 'vitepress'
import { sourceLineMapPlugin } from '../../plugins/sourceLineMap.mts'
import {
  computeBlockAnnotationLayout,
  computeThreadChipPosition,
} from './annotationLayout.ts'
import {
  canAutoRefreshThreads,
  clampSelectionPopover,
  createReplyDraft,
  createResolveDraft,
  effectiveThreadResolved,
  formatLineLabel,
  isAnnotatableBlock,
  isValidDraftComment,
  mapRepoPathToRoute,
  modeBadgeLabel,
  parseStoredDrafts,
  SUMMARY_TRUNCATE_CHARS,
  summarizeComment,
  summarizeSubmitBatch,
  threadStatusLabel,
} from './overlayHelpers.ts'
import {
  draftModePresentation,
  draftPathButtonLabel,
  draftPrScopeLabel,
  formatShortDate,
  resolveActionButtonLabel,
  shortSha,
} from './reviewPresentation.ts'
import {
  makeDraft,
  makeMeta,
  makeResolveDraft,
  makeValidCommentDraft,
  TEST_CHAPTER_FULL,
  TEST_CHAPTER_PATH,
  TEST_CHAPTER_ROUTE,
  TEST_PR_NUMBER,
  TEST_REPO,
} from './reviewFixtures.mts'
import {
  buildGitHubDiffUrl,
  classifyTargetMode,
  detectBlockKind,
  findAnchorElementForLine,
  isJumpableThreadPath,
  isRangeInAddedDiff,
  normalizeQuote,
  parseElementLineSpan,
  resolveBlockTarget,
  resolveSelectionTarget,
  shouldTriggerJumpOnClick,
} from './sourceMapper.ts'
import type { RemoteReviewThread } from './types.ts'

const REPO_ROOT = path.resolve(import.meta.dirname, '../../../..')

// Layout viewport and clearance constants matching `annotationLayout.ts` and `overlayHelpers.ts`.
const DESKTOP_WIDTH_PX = 1280
const MOBILE_WIDTH_PX = 390
const DOC_MARGIN_LEFT_PX = 24
const DESKTOP_DOC_LEFT_PX = 320
const LIST_MARKER_LEFT_PX = 44
const GUTTER_WIDTH_PX = 3
const MIN_BLOCK_HEIGHT_PX = 12
const BLOCK_BUTTON_WIDTH_PX = 20
const VIEWPORT_EDGE_PAD_PX = 8
const NARROW_WIDTH_PX = 120

// Auto-refresh polling cooldown test timestamps (ms).
const INITIAL_FETCH_MS = 5_000
const SHORT_RETRY_MS = 10_000
const AFTER_AUTH_COOLDOWN_MS = 21_000
const AFTER_ANON_COOLDOWN_MS = 70_000

const SHORT_BODY = 'Check sign bit.'
const TRUNCATED_PREFIX_CHARS = SUMMARY_TRUNCATE_CHARS - 1
const LONG_BODY = 'x'.repeat(SUMMARY_TRUNCATE_CHARS + 16)
const LONG_BODY_EXPECTED_RE = new RegExp(`^x{${TRUNCATED_PREFIX_CHARS}}…$`)

test('sourceLineMapPlugin emits exact block line attrs, sentence wbr offsets, and widget wrappers', async () => {
  const md = await createMarkdownRenderer(REPO_ROOT, {
    math: true,
    lineNumbers: true,
    config: (instance) => {
      sourceLineMapPlugin(instance)
    },
  })

  const src = [
    '# Title',
    '',
    'Sentence one.',
    'Sentence two.',
    'Sentence three.',
    '',
    '<UnsignedClockRing />',
    '',
    '<details><summary>Sol</summary>',
    '',
    'Answer line.',
    '',
    '</details>',
    '',
    '$$',
    'a = 1',
    '$$',
    '',
    '```python',
    'x = 1',
    '```',
  ].join('\n')
  const html = md.render(src)
  assert.match(html, /<h1[^>]*data-src-line="1" data-src-end="1"/)
  assert.match(html, /<p data-src-line="3" data-src-end="5">/)
  assert.match(html, /<wbr data-apex-line="3">Sentence one\./)
  assert.match(html, /<wbr data-apex-line="4">Sentence two\./)
  assert.match(html, /<wbr data-apex-line="5">Sentence three\./)
  assert.match(html, /<div class="apex-review-block apex-review-widget" data-src-line="7" data-src-end="7">\s*<UnsignedClockRing \/>/)
  assert.match(html, /<details data-src-line="9" data-src-end="9"><summary>Sol<\/summary>/)
  assert.match(html, /<div class="apex-review-block apex-review-math" data-src-line="15" data-src-end="17">/)
  assert.match(html, /<div class="apex-review-block" data-src-line="19" data-src-end="21">/)
})

test('classifyTargetMode handles inline hunks, reversed/enclosing bounds, file fallback, and NaN lines', () => {
  const meta = makeMeta()
  assert.deepEqual(classifyTargetMode(TEST_CHAPTER_PATH, 12, 15, meta.files), { mode: 'inline', apiStartLine: 12, apiLine: 15 })
  assert.deepEqual(classifyTargetMode(TEST_CHAPTER_PATH, 8, 12, meta.files), { mode: 'inline', apiStartLine: 10, apiLine: 12 })
  assert.deepEqual(classifyTargetMode(TEST_CHAPTER_PATH, 23, 28, meta.files), { mode: 'inline', apiStartLine: 23, apiLine: 25 })
  assert.deepEqual(classifyTargetMode(TEST_CHAPTER_PATH, 20, 12, meta.files), { mode: 'inline', apiStartLine: 12, apiLine: 20 })
  assert.deepEqual(classifyTargetMode(TEST_CHAPTER_PATH, 8, 28, meta.files), { mode: 'inline', apiStartLine: 10, apiLine: 25 })
  assert.deepEqual(classifyTargetMode(TEST_CHAPTER_PATH, 30, 32, meta.files), { mode: 'file', apiStartLine: 30, apiLine: 32 })
  assert.deepEqual(classifyTargetMode('VISION.md', Number.NaN, Number.NaN, meta.files), { mode: 'issue', apiStartLine: 1, apiLine: 1 })
})

test('sourceMapper added-diff check, quote normalization, and GitHub SHA-256 URLs match contracts', async () => {
  const meta = makeMeta()
  assert.equal(isRangeInAddedDiff(TEST_CHAPTER_PATH, 19, 22, meta.files), true)
  assert.equal(isRangeInAddedDiff(TEST_CHAPTER_PATH, 22, 19, meta.files), true)
  assert.equal(isRangeInAddedDiff(TEST_CHAPTER_PATH, 50, 55, meta.files), false)
  assert.equal(isRangeInAddedDiff('UNKNOWN.md', 1, 5, meta.files), false)
  assert.equal(normalizeQuote('  hello   world  '), 'hello world')
  assert.equal(normalizeQuote('abcdefghij', 6), 'abcde…')
  assert.equal(normalizeQuote('abc', 0), '')

  const visionHash = createHash('sha256').update('VISION.md').digest('hex')
  assert.equal(await buildGitHubDiffUrl(TEST_REPO, TEST_PR_NUMBER, 'VISION.md', 12), `https://github.com/${TEST_REPO}/pull/${TEST_PR_NUMBER}/files#diff-${visionHash}R12`)
  assert.equal(await buildGitHubDiffUrl(TEST_REPO, TEST_PR_NUMBER, 'VISION.md', 12.5), `https://github.com/${TEST_REPO}/pull/${TEST_PR_NUMBER}/files#diff-${visionHash}`)
  assert.equal(await buildGitHubDiffUrl(TEST_REPO, TEST_PR_NUMBER, 'VISION.md', null), `https://github.com/${TEST_REPO}/pull/${TEST_PR_NUMBER}/files#diff-${visionHash}`)
})

test('detectBlockKind and findAnchorElementForLine classify blocks and select tightest valid anchors', () => {
  const makeBlock = (tagName: string, cls = '', matchSelector = '') => ({
    tagName,
    classList: { contains: (c: string) => c === cls },
    querySelector: (sel: string) => (matchSelector && sel.includes(matchSelector) ? {} : null),
  }) as unknown as HTMLElement
  assert.equal(detectBlockKind(makeBlock('H2')), 'Heading')
  assert.equal(detectBlockKind(makeBlock('DIV', 'apex-review-widget')), 'Interactive Widget')
  assert.equal(detectBlockKind(makeBlock('DIV', 'apex-review-math')), 'Equation')
  assert.equal(detectBlockKind(makeBlock('DIV', '', '.mermaid-book-figure')), 'Mermaid Diagram')
  assert.equal(detectBlockKind(makeBlock('DIV', '', 'pre.vp-code')), 'Code Block')

  const makeNode = (srcLine: string, srcEnd: string, occluded = false) => ({
    dataset: { srcLine, srcEnd },
    closest: () => (occluded ? {} : null),
  })
  const badEl = makeNode('bad', '20')
  const zeroEl = makeNode('0', '20')
  const negEl = makeNode('-1', '20')
  const occludedEl = makeNode('14', '14', true)
  const gapEl = makeNode('8', '')
  const wideEl = makeNode('10', '20')
  const exactEl = makeNode('12', '15')
  const docRoot = { querySelectorAll: () => [badEl, zeroEl, negEl, occludedEl, gapEl, wideEl, exactEl] } as unknown as Element
  assert.equal(findAnchorElementForLine(docRoot, 14), exactEl)
  assert.equal(findAnchorElementForLine(docRoot, 8), gapEl)
  assert.equal(findAnchorElementForLine(docRoot, 18), wideEl)
  assert.equal(findAnchorElementForLine(docRoot, 12.5), badEl)
  assert.equal(findAnchorElementForLine(docRoot, null), badEl)
})

test('computeBlockAnnotationLayout keeps gutter bars clear of list markers and clamps min height', () => {
  const mobilePara = computeBlockAnnotationLayout({ top: 100, left: DOC_MARGIN_LEFT_PX, right: 366, height: 40 }, DOC_MARGIN_LEFT_PX, 0, 500, MOBILE_WIDTH_PX, true)
  assert.equal(mobilePara.gutterLeft, 14)

  const mobileListItem = computeBlockAnnotationLayout({ top: 160, left: LIST_MARKER_LEFT_PX, right: 366, height: 80 }, DOC_MARGIN_LEFT_PX, 0, 500, MOBILE_WIDTH_PX, true)
  assert.equal(mobileListItem.gutterLeft, 14)
  assert.equal(mobileListItem.gutterLeft + GUTTER_WIDTH_PX <= DOC_MARGIN_LEFT_PX, true)
  assert.equal(mobileListItem.gutterTop, 660)
  assert.equal(mobileListItem.buttonLeft, 344)

  const mobileCode = computeBlockAnnotationLayout({ top: 260, left: 0, right: MOBILE_WIDTH_PX, height: 60 }, DOC_MARGIN_LEFT_PX, 0, 0, MOBILE_WIDTH_PX, true)
  assert.equal(mobileCode.gutterLeft, GUTTER_WIDTH_PX)

  const desktopListItem = computeBlockAnnotationLayout({ top: 120, left: 340, right: 940, height: 90 }, DESKTOP_DOC_LEFT_PX, 0, 100, DESKTOP_WIDTH_PX, false)
  assert.equal(desktopListItem.gutterLeft, 310)
  assert.equal(desktopListItem.buttonLeft, 286)
  assert.equal(desktopListItem.buttonLeft + BLOCK_BUTTON_WIDTH_PX < desktopListItem.gutterLeft, true)

  const collapsed = computeBlockAnnotationLayout({ top: 0, left: DOC_MARGIN_LEFT_PX, right: 20, height: 10 }, DOC_MARGIN_LEFT_PX, 0, 0, 0, true)
  assert.equal(collapsed.buttonLeft, VIEWPORT_EDGE_PAD_PX)
  assert.equal(collapsed.buttonTop, 4)
  assert.equal(collapsed.gutterTop, 0)
  assert.equal(collapsed.gutterHeight, MIN_BLOCK_HEIGHT_PX)
})

test('computeThreadChipPosition and clampSelectionPopover handle narrow/desktop bounds and jumps cleanly', () => {
  assert.deepEqual(computeThreadChipPosition({ top: 120, left: DESKTOP_DOC_LEFT_PX, right: 940, height: 40 }, 0, 50, DESKTOP_WIDTH_PX), { top: 172, left: 948 })
  assert.deepEqual(computeThreadChipPosition({ top: 120, left: LIST_MARKER_LEFT_PX, right: 366, height: 40 }, 0, 50, MOBILE_WIDTH_PX), { top: 158, left: 274 })

  const topScrolledChip = computeThreadChipPosition({ top: 4, left: DOC_MARGIN_LEFT_PX, right: 366, height: 30 }, 0, 0, MOBILE_WIDTH_PX)
  assert.equal(topScrolledChip.top, 0)
  assert.equal(topScrolledChip.left >= VIEWPORT_EDGE_PAD_PX, true)

  assert.deepEqual(clampSelectionPopover({ left: 0, top: 20, bottom: 38, width: 10 }, NARROW_WIDTH_PX), { x: 60, y: 74 })
  assert.deepEqual(clampSelectionPopover({ left: 300, top: 72, bottom: 90, width: 100 }, DESKTOP_WIDTH_PX), { x: 350, y: 126 })
  assert.deepEqual(clampSelectionPopover({ left: 1250, top: 200, bottom: 220, width: 40 }, DESKTOP_WIDTH_PX), { x: 1190, y: 192 })

  assert.equal(isJumpableThreadPath(TEST_CHAPTER_PATH), true)
  assert.equal(isJumpableThreadPath('PR Summary'), false)
  assert.equal(shouldTriggerJumpOnClick({ closest: () => null }, ''), true)
  assert.equal(shouldTriggerJumpOnClick({ closest: () => null }, 'copied text'), false)
  assert.equal(shouldTriggerJumpOnClick({ closest: (sel) => (sel.includes('button') ? {} : null) }, ''), false)
})

test('overlayHelpers route mapper, label formatters, block filter, and auto-refresh cooldown enforce contracts', () => {
  assert.equal(mapRepoPathToRoute('book/index.md'), '/')
  assert.equal(mapRepoPathToRoute('VISION.md'), '/vision')
  assert.equal(mapRepoPathToRoute(TEST_CHAPTER_FULL), TEST_CHAPTER_ROUTE)
  assert.equal(mapRepoPathToRoute('systems/brain/README.md'), null)

  assert.equal(formatLineLabel(12, 12), 'L12')
  assert.equal(formatLineLabel(12, 18), 'L12–L18')
  assert.equal(modeBadgeLabel('inline'), 'Native inline PR thread')
  assert.equal(modeBadgeLabel('file'), 'File-level PR thread (outside hunk)')
  assert.equal(modeBadgeLabel('issue'), 'PR conversation comment (unchanged file)')
  assert.equal(summarizeComment({ id: 1, author: 'a', avatarUrl: '', body: SHORT_BODY, createdAt: '', url: '' }), SHORT_BODY)
  assert.match(summarizeComment({ id: 1, author: 'a', avatarUrl: '', body: LONG_BODY, createdAt: '', url: '' }), LONG_BODY_EXPECTED_RE)

  assert.equal(isAnnotatableBlock({ closest: () => ({}), tagName: 'P', querySelector: () => null }), false)
  assert.equal(isAnnotatableBlock({ closest: () => null, tagName: 'TR', querySelector: () => null }), false)
  assert.equal(isAnnotatableBlock({ closest: () => null, tagName: 'LI', querySelector: () => ({}) }), false)
  assert.equal(isAnnotatableBlock({ closest: () => null, tagName: 'LI', querySelector: () => null }), true)

  assert.equal(canAutoRefreshThreads(true, false, 0, SHORT_RETRY_MS, false), false)
  assert.equal(canAutoRefreshThreads(false, false, 0, SHORT_RETRY_MS, false), true)
  assert.equal(canAutoRefreshThreads(false, false, INITIAL_FETCH_MS, SHORT_RETRY_MS, false), false)
  assert.equal(canAutoRefreshThreads(false, false, INITIAL_FETCH_MS, AFTER_ANON_COOLDOWN_MS, false), true)
  assert.equal(canAutoRefreshThreads(false, true, INITIAL_FETCH_MS, SHORT_RETRY_MS, true), false)
  assert.equal(canAutoRefreshThreads(false, true, INITIAL_FETCH_MS, AFTER_AUTH_COOLDOWN_MS, true), true)
})

test('isValidDraftComment accepts valid comment/reply/resolve drafts and rejects corrupt fields', () => {
  const validDraft = makeValidCommentDraft()
  const thread: RemoteReviewThread = {
    id: 'T9',
    rootCommentId: 90,
    path: 'VISION.md',
    line: 8,
    startLine: 8,
    isResolved: false,
    isOutdated: false,
    canResolve: true,
    source: 'inline',
    url: '',
    comments: [{ id: 90, author: 'Ethanex8', avatarUrl: '', body: 'Note', createdAt: '', url: '' }],
  }
  assert.equal(isValidDraftComment(validDraft), true)
  assert.equal(isValidDraftComment(createReplyDraft(thread, 'Fixed')), true)
  assert.equal(isValidDraftComment(createResolveDraft({ ...thread, line: null, comments: [] })), true)
  assert.equal(isValidDraftComment(null), false)
  assert.equal(isValidDraftComment([]), false)
  assert.equal(isValidDraftComment({ ...validDraft, id: '' }), false)
  assert.equal(isValidDraftComment({ ...validDraft, body: '   ' }), false)
  assert.equal(isValidDraftComment({ ...validDraft, mode: 'inline', path: '' }), false)
  assert.equal(isValidDraftComment({ ...validDraft, mode: 'unknown' }), false)
  assert.equal(isValidDraftComment({ ...validDraft, startLine: 0 }), false)
  assert.equal(isValidDraftComment({ ...validDraft, startLine: 5, endLine: 4 }), false)
  assert.equal(isValidDraftComment({ ...validDraft, apiStartLine: 5, apiLine: 4 }), false)
  assert.equal(isValidDraftComment({ ...validDraft, kind: 'bogus' }), false)
  assert.equal(isValidDraftComment({ ...validDraft, kind: 'reply', replyTarget: { threadId: '', rootCommentId: 1, source: 'inline', path: 'VISION.md', line: 8, author: 'a' } }), false)
  assert.equal(isValidDraftComment({ ...validDraft, kind: 'resolve', resolveTarget: { threadId: 'T1', rootCommentId: 1, source: 'inline', path: 'VISION.md', line: 8 } }), false)
  assert.equal(isValidDraftComment({ ...validDraft, kind: 'resolve', body: '', resolveTarget: { threadId: 'T1', rootCommentId: 1, source: 'inline', path: 'VISION.md', line: 8, resolved: true, hasStateOverride: true } }), true)
})

test('parseStoredDrafts, status helpers, batch summary, and presentation formatters behave deterministically', () => {
  const validDraft = makeValidCommentDraft()
  assert.deepEqual(parseStoredDrafts(null, TEST_PR_NUMBER), { drafts: [], migrated: false })
  assert.deepEqual(parseStoredDrafts('{bad-json', TEST_PR_NUMBER), { drafts: [], migrated: false })
  const migrated = parseStoredDrafts(JSON.stringify({ drafts: [validDraft, { invalid: true }], summaryBody: 'Legacy overall note' }), TEST_PR_NUMBER)
  assert.equal(migrated.migrated, true)
  assert.equal(migrated.drafts.length, 2)

  const openThread: RemoteReviewThread = {
    id: 'T9',
    rootCommentId: 90,
    path: 'VISION.md',
    line: 8,
    startLine: 8,
    isResolved: false,
    isOutdated: true,
    canResolve: true,
    source: 'review',
    url: '',
    comments: [{ id: 90, author: ' ', avatarUrl: '', body: 'Note', createdAt: '', url: '' }],
  }
  const replyDraft = createReplyDraft(openThread, 'Fixed')
  assert.equal(replyDraft.replyTarget?.author, 'reviewer')
  const resolveDraft = createResolveDraft(openThread)
  assert.equal(effectiveThreadResolved(openThread, [resolveDraft]), true)
  assert.equal(threadStatusLabel(openThread, [], true), 'Outdated')
  assert.equal(threadStatusLabel(openThread, [resolveDraft]), 'Pending Resolve')

  assert.equal(summarizeSubmitBatch([]), '')
  assert.equal(summarizeSubmitBatch([makeDraft({ id: 'a', body: 'ok' })]), '1 batched PR review (1 inline comment)')
  assert.equal(
    summarizeSubmitBatch([makeDraft({ id: 'a', body: 'ok' }), makeDraft({ id: 'b', mode: 'issue', body: 'top' })]),
    '1 batched PR review (1 inline) + 1 follow-up action',
  )

  assert.equal(shortSha('abcdef123456'), 'abcdef1')
  assert.equal(formatShortDate('2026-12-03T10:20:30Z'), '2026-12-03')
  assert.equal(formatShortDate(''), '')
  const fileResolveDraft = createResolveDraft({ ...openThread, source: 'inline', line: null })
  const fileReplyDraft = createReplyDraft({ ...openThread, source: 'inline', line: null }, 'File reply')
  assert.equal(draftPathButtonLabel(makeDraft({ id: 'd1', startLine: 4, endLine: 6, body: 'hi' })), '01_isa.md:L4–L6')
  assert.equal(draftPathButtonLabel(replyDraft), 'Reply · VISION.md:L8')
  assert.equal(draftPathButtonLabel(fileReplyDraft), 'Reply · VISION.md')
  assert.equal(draftPathButtonLabel(fileResolveDraft), 'Resolve · VISION.md')
  assert.equal(draftPrScopeLabel(makeDraft({ id: 'top', path: '', mode: 'issue', body: 'x' }), TEST_PR_NUMBER), `PR #${TEST_PR_NUMBER}`)
  assert.equal(draftPrScopeLabel(makeDraft({ id: 'sum', path: 'PR Summary', mode: 'issue', body: 'x' }), TEST_PR_NUMBER), 'PR Summary')
  assert.equal(draftPrScopeLabel(replyDraft, TEST_PR_NUMBER), 'Reply to @reviewer')
  assert.equal(draftPrScopeLabel(makeResolveDraft('r1', false, 'issue'), TEST_PR_NUMBER), `Reopen · PR #${TEST_PR_NUMBER}`)
  assert.equal(resolveActionButtonLabel(false, false, false), 'Resolve Thread')
  assert.equal(resolveActionButtonLabel(true, false, true), 'Reopen')
  assert.equal(resolveActionButtonLabel(true, true, true), 'Undo Reopen')
  assert.equal(resolveActionButtonLabel(false, true, false), 'Undo Resolve')
  assert.deepEqual(parseElementLineSpan({ dataset: { srcLine: '0', srcEnd: '5' } }), null)
  assert.deepEqual(parseElementLineSpan({ dataset: { srcLine: '12', srcEnd: '9' } }), [12, 12])
  assert.deepEqual(draftModePresentation(makeDraft({ id: 'd2', mode: 'file', body: 'x' })), { label: 'File-level PR thread (outside hunk)', isOk: false, isWarn: true })
  assert.deepEqual(draftModePresentation(makeDraft({ id: 'top2', path: '', mode: 'issue', body: 'x' })), { label: 'Top-level PR comment', isOk: false, isWarn: false })
  assert.deepEqual(draftModePresentation(replyDraft), { label: 'Reply to @reviewer', isOk: false, isWarn: false })
  assert.deepEqual(draftModePresentation(resolveDraft), { label: 'Staged Resolve', isOk: true, isWarn: false })
})

test('all theme Vue SFC templates compile with zero unresolved _ctx script bindings', () => {
  const themeDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
  const vueFiles = fs
    .readdirSync(themeDir, { recursive: true })
    .filter((rel) => String(rel).endsWith('.vue'))
    .map((rel) => path.join(themeDir, String(rel)))
    .sort()

  assert.ok(vueFiles.length >= 1, 'Expected at least one .vue file under book/.vitepress/theme')
  for (const file of vueFiles) {
    const source = fs.readFileSync(file, 'utf8')
    const { descriptor, errors } = parse(source, { filename: file })
    assert.deepEqual(errors, [], `SFC parse errors in ${file}`)
    if (!descriptor.template) continue

    const bindingMetadata =
      descriptor.script || descriptor.scriptSetup
        ? compileScript(descriptor, { id: file }).bindings
        : {}
    const compiledTemplate = compileTemplate({
      source: descriptor.template.content,
      filename: file,
      id: file,
      compilerOptions: {
        bindingMetadata,
        mode: 'function',
      },
    })
    assert.deepEqual(compiledTemplate.errors, [], `Template compile errors in ${file}`)
    const unresolvedCtx = [
      ...new Set(
        [...compiledTemplate.code.matchAll(/_ctx\.([A-Za-z_$][A-Za-z0-9_$]*)/g)].map((m) => m[1]),
      ),
    ]
    assert.deepEqual(unresolvedCtx, [], `Unresolved template bindings in ${file}: ${unresolvedCtx.join(', ')}`)
  }
})

/** Minimal structural DOM fixture verifying `resolveSelectionTarget` and `resolveBlockTarget` without jsdom. */
function installMinimalDomStubs() {
  const prevNode = (globalThis as Record<string, unknown>).Node
  const prevDoc = (globalThis as Record<string, unknown>).document
  const prevHtml = (globalThis as Record<string, unknown>).HTMLElement
  class FakeEl {
    tagName = 'P'
    dataset: Record<string, string> = {}
    parentNode: unknown = null
    textContent = ''
    classList = { contains: (c: string) => this._classes.includes(c) }
    _classes: string[] = []
    _wbrs: Array<{ getAttribute: (k: string) => string | null }> = []
    _titleEl: { textContent: string } | null = null
    constructor(tag = 'P', attrs: Record<string, string> = {}, classes: string[] = []) {
      this.tagName = tag
      this.dataset = attrs
      this._classes = classes
    }
    hasAttribute(k: string) { return k === 'data-src-line' && Boolean(this.dataset.srcLine) }
    closest() { return null }
    compareDocumentPosition() { return 0x04 }
    querySelector(sel: string) {
      if (sel === 'wbr[data-apex-line]') return this._wbrs[0] ?? null
      if (sel === '.hw-widget-title') return this._titleEl
      return null
    }
    querySelectorAll(sel: string) {
      return sel.includes('wbr') ? this._wbrs : []
    }
  }
  const fakeDoc = {
    createRange: () => ({ setStart: () => undefined, collapse: () => undefined, comparePoint: () => -1 }),
    createElement: () => ({
      textContent: 'Selected text',
      appendChild: () => undefined,
      querySelectorAll: () => [],
    }),
  }
  ;(globalThis as Record<string, unknown>).Node = { DOCUMENT_POSITION_FOLLOWING: 4, DOCUMENT_POSITION_CONTAINS: 8 }
  ;(globalThis as Record<string, unknown>).HTMLElement = FakeEl
  ;(globalThis as Record<string, unknown>).document = fakeDoc
  return {
    FakeEl,
    restore: () => {
      ;(globalThis as Record<string, unknown>).Node = prevNode
      ;(globalThis as Record<string, unknown>).document = prevDoc
      ;(globalThis as Record<string, unknown>).HTMLElement = prevHtml
    },
  }
}

test('sourceMapper resolves DOM selections, triple-clicks, block targets, and diff fallback cleanly', async () => {
  const { FakeEl, restore } = installMinimalDomStubs()
  try {
    const heading = new FakeEl('H2')
    heading.textContent = 'Binary Basics'
    const para = new FakeEl('P', { srcLine: '12', srcEnd: '15' })
    para._wbrs = [{ getAttribute: () => '13' }]
    const nextPara = new FakeEl('P', { srcLine: '16', srcEnd: '16' })
    const docRoot = {
      contains: () => true,
      querySelectorAll: () => [heading],
    } as unknown as Element

    const range = {
      commonAncestorContainer: para,
      startContainer: para,
      startOffset: 0,
      endContainer: nextPara,
      endOffset: 0,
      cloneContents: () => ({}),
    }
    const sel = { isCollapsed: false, rangeCount: 1, getRangeAt: () => range } as unknown as Selection
    const selTarget = resolveSelectionTarget(sel, docRoot, TEST_CHAPTER_PATH, makeMeta().files)
    assert.equal(selTarget?.startLine, 13)
    assert.equal(selTarget?.endLine, 15)
    assert.equal(selTarget?.sectionTitle, 'Binary Basics')
    assert.equal(resolveSelectionTarget(null, docRoot, TEST_CHAPTER_PATH, makeMeta().files), null)

    const widget = new FakeEl('DIV', { srcLine: '14', srcEnd: '14' }, ['apex-review-widget'])
    widget._titleEl = { textContent: 'Adder Explorer' }
    const blkTarget = resolveBlockTarget(widget as unknown as HTMLElement, docRoot, TEST_CHAPTER_PATH, makeMeta().files)
    assert.equal(blkTarget?.blockKind, 'Interactive Widget')
    assert.equal(blkTarget?.quote, 'Adder Explorer')
    assert.equal(resolveBlockTarget(widget as unknown as HTMLElement, docRoot, '', makeMeta().files), null)
    assert.equal(await buildGitHubDiffUrl(TEST_REPO, TEST_PR_NUMBER, ''), `https://github.com/${TEST_REPO}/pull/${TEST_PR_NUMBER}/files`)
  } finally {
    restore()
  }
})
