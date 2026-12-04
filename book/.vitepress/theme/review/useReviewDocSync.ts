/**
 * Purpose: Manage browser DOM observers, margin annotation geometry, text-selection popover placement, and scroll jumps for the PR overlay.
 * Usage: Instantiated once inside `PrReviewOverlay.vue` and unit-tested cleanly in `composables.test.mts`.
 * Invariants: Layout updates coalesce onto `requestAnimationFrame`; selection detection debounces touch/mouse stabilization; unmount guards cancel pending callbacks and disconnect every observer cleanly.
 */

import { ref, type ComputedRef, type Ref } from 'vue'
import {
  computeBlockAnnotationLayout,
  computeThreadChipPosition,
} from './annotationLayout.ts'
import {
  clampSelectionPopover,
  COMPACT_DOC_MAX_WIDTH,
  isAnnotatableBlock,
  MOBILE_VIEWPORT_MAX_WIDTH,
} from './overlayHelpers.ts'
import {
  findAnchorElementForLine,
  isRangeInAddedDiff,
  parseElementLineSpan,
  resolveSelectionTarget,
} from './sourceMapper.ts'
import type {
  CommentTarget,
  PrReviewMeta,
  RemoteReviewThread,
} from './types.ts'

const SELECTION_DEBOUNCE_MS = 110
const JUMP_HIGHLIGHT_MS = 2200
const ROUTE_SCROLL_DELAY_MS = 120
const BLOCK_OBSERVER_ROOT_MARGIN = '250px 0px'

/** Document-relative CSS pixel span for one added-diff margin gutter bar. */
export interface GutterMark {
  key: string
  top: number
  left: number
  height: number
}

/** Document-relative floating thread badge anchoring one or more PR review threads to a block. */
export interface ThreadMarkerGroup {
  key: string
  top: number
  left: number
  line: number | null
  allResolved: boolean
  threads: RemoteReviewThread[]
}

/** Document-relative hover/margin `+` trigger attached to an annotatable block. */
export interface BlockAddButton {
  key: string
  top: number
  left: number
  line: number
  el: HTMLElement
}

/** Dependency injection hooks for `createReviewDocSync`. */
export interface ReviewDocSyncOptions {
  meta: PrReviewMeta
  currentRepoPath: ComputedRef<string>
  pageThreads: ComputedRef<RemoteReviewThread[]>
  showGutter: Ref<boolean>
  effectiveThreadResolved: (thread: RemoteReviewThread) => boolean
  onAutoRefresh: () => void
}

/** Public reactive state and DOM synchronization lifecycle methods returned by `createReviewDocSync`. */
export interface ReviewDocSyncController {
  isMobile: Ref<boolean>
  gutterMarks: Ref<GutterMark[]>
  threadMarkers: Ref<ThreadMarkerGroup[]>
  blockAddButtons: Ref<BlockAddButton[]>
  selectionTarget: Ref<CommentTarget | null>
  selectionRect: Ref<{ x: number; y: number } | null>
  pendingScrollLine: Ref<number | null>
  clearSelection(): void
  syncBodyScrollLock(locked: boolean): void
  attachDocObservers(): void
  scheduleMeasure(): void
  scrollToSourceLine(line: number | null): void
  scheduleRouteScroll(line: number): void
  cancelRouteScroll(): void
  mountDomListeners(): void
  unmountDomListeners(): void
}

/** Mutable browser timer, observer, and viewport listener handles scoped to a mounted overlay instance. */
interface DocSyncRuntime {
  visibleBlocks: Set<HTMLElement>
  isUnmounted: boolean
  selectionTimer: number | null
  layoutRaf: number | null
  jumpHighlightTimer: number | null
  routeScrollTimer: number | null
  highlightedEl: HTMLElement | null
  docObserver: MutationObserver | null
  docResizeObserver: ResizeObserver | null
  blockIntersectionObserver: IntersectionObserver | null
  onViewportResize?: () => void
  onMeasureResize?: () => void
  onFocus?: () => void
  onSelection?: () => void
}

/** Reactive refs owned by `createReviewDocSync` and mutated cleanly via module helpers. */
interface DocSyncRefs {
  isMobile: Ref<boolean>
  gutterMarks: Ref<GutterMark[]>
  threadMarkers: Ref<ThreadMarkerGroup[]>
  blockAddButtons: Ref<BlockAddButton[]>
  selectionTarget: Ref<CommentTarget | null>
  selectionRect: Ref<{ x: number; y: number } | null>
}

/** Collect document-relative gutter bars and `+` trigger coordinates for visible diff blocks. */
function collectVisibleBlockAnnotations(
  docRoot: Element,
  visibleBlocks: Set<HTMLElement>,
  repoPath: string,
  meta: PrReviewMeta,
  showGutter: boolean,
  docLeft: number,
  scrollX: number,
  scrollY: number,
  docWidth: number,
  compactMode: boolean,
): { gutters: GutterMark[]; buttons: BlockAddButton[] } {
  const gutters: GutterMark[] = []
  const buttons: BlockAddButton[] = []
  let idx = 0

  for (const el of visibleBlocks) {
    // Prune nodes detached by VitePress client-side navigation before measuring geometry.
    if (!docRoot.contains(el)) {
      visibleBlocks.delete(el)
      continue
    }
    const rect = el.getBoundingClientRect()
    if (rect.width <= 0 || rect.height <= 0) continue

    const parsedSpan = parseElementLineSpan(el)
    if (!parsedSpan) continue
    const [startLine, endLine] = parsedSpan

    const coords = computeBlockAnnotationLayout(
      rect,
      docLeft,
      scrollX,
      scrollY,
      docWidth,
      compactMode,
    )

    if (showGutter && isRangeInAddedDiff(repoPath, startLine, endLine, meta.files)) {
      gutters.push({
        key: `g:${idx}:${startLine}`,
        top: coords.gutterTop,
        left: coords.gutterLeft,
        height: coords.gutterHeight,
      })
    }

    buttons.push({
      key: `b:${idx}:${startLine}`,
      top: coords.buttonTop,
      left: coords.buttonLeft,
      line: startLine,
      el,
    })
    idx += 1
  }

  return { gutters, buttons }
}

/** Group remote PR review threads by anchored block element and compute floating chip coordinates. */
function collectThreadMarkersForDoc(
  docRoot: Element,
  pageThreads: RemoteReviewThread[],
  scrollX: number,
  scrollY: number,
  docWidth: number,
  isThreadResolved: (thread: RemoteReviewThread) => boolean,
): ThreadMarkerGroup[] {
  const anchorGroups = new Map<
    HTMLElement,
    { line: number | null; items: RemoteReviewThread[] }
  >()
  for (const thread of pageThreads) {
    const anchor = findAnchorElementForLine(docRoot, thread.line)
    if (!anchor) continue
    const existing = anchorGroups.get(anchor)
    if (existing) {
      existing.items.push(thread)
    } else {
      anchorGroups.set(anchor, { line: thread.line, items: [thread] })
    }
  }

  const markers: ThreadMarkerGroup[] = []
  let tIdx = 0
  for (const [el, group] of anchorGroups.entries()) {
    const rect = el.getBoundingClientRect()
    if (rect.width <= 0 || rect.height <= 0) continue
    const pos = computeThreadChipPosition(rect, scrollX, scrollY, docWidth)
    markers.push({
      key: `tm:${tIdx}:${group.items[0].id}`,
      top: pos.top,
      left: pos.left,
      line: group.line,
      allResolved: group.items.every((item) => isThreadResolved(item)),
      threads: group.items,
    })
    tIdx += 1
  }
  return markers
}

/** Synchronize document scroll lock cleanly across modal and drawer overlays. */
function applyBodyScrollLock(locked: boolean): void {
  if (typeof document === 'undefined') return
  const val = locked ? 'hidden' : ''
  document.documentElement.style.overflow = val
  document.body.style.overflow = val
}

/** Recompute visible `[data-src-line]` elements with IntersectionObserver and trigger `onMeasure` when changed. */
function observeBlocksForDoc(runtime: DocSyncRuntime, onMeasure: () => void): void {
  runtime.blockIntersectionObserver?.disconnect()
  if (typeof document === 'undefined' || runtime.isUnmounted) {
    runtime.visibleBlocks.clear()
    return
  }
  const docRoot = document.querySelector('.vp-doc')
  if (!docRoot) {
    runtime.visibleBlocks.clear()
    return
  }
  for (const existing of runtime.visibleBlocks) {
    if (!docRoot.contains(existing)) runtime.visibleBlocks.delete(existing)
  }
  const blocks = Array.from(
    docRoot.querySelectorAll<HTMLElement>('[data-src-line]'),
  ).filter(isAnnotatableBlock)

  if (typeof IntersectionObserver === 'undefined') {
    for (const b of blocks) runtime.visibleBlocks.add(b)
    onMeasure()
    return
  }
  runtime.blockIntersectionObserver = new IntersectionObserver(
    (entries) => {
      if (runtime.isUnmounted) return
      let changed = false
      for (const entry of entries) {
        const el = entry.target as HTMLElement
        if (entry.isIntersecting) {
          if (addIfAbsent(runtime.visibleBlocks, el)) changed = true
        } else if (runtime.visibleBlocks.delete(el)) {
          changed = true
        }
      }
      if (changed) onMeasure()
    },
    { rootMargin: BLOCK_OBSERVER_ROOT_MARGIN },
  )
  for (const el of blocks) runtime.blockIntersectionObserver.observe(el)
}

/** Add `el` to `set` if absent and return `true` when membership changed. */
function addIfAbsent(set: Set<HTMLElement>, el: HTMLElement): boolean {
  if (set.has(el)) return false
  set.add(el)
  return true
}

/** Resolve active text selection into `selectionTarget` and `selectionRect`, clearing when collapsed or empty. */
function syncSelectionTarget(
  options: ReviewDocSyncOptions,
  runtime: DocSyncRuntime,
  refs: Pick<DocSyncRefs, 'selectionTarget' | 'selectionRect'>,
): void {
  if (runtime.isUnmounted || typeof window === 'undefined') return
  const docRoot = document.querySelector('.vp-doc')
  const sel = window.getSelection()
  const target = resolveSelectionTarget(
    sel,
    docRoot,
    options.currentRepoPath.value,
    options.meta.files,
  )
  if (!target || !sel || sel.rangeCount === 0) {
    refs.selectionTarget.value = null
    refs.selectionRect.value = null
    return
  }
  const rect = sel.getRangeAt(0).getBoundingClientRect()
  // Selection ranges on wrapped spans can have positive height or width alone; only discard completely empty rects.
  if (rect.width <= 0 && rect.height <= 0) {
    refs.selectionTarget.value = null
    refs.selectionRect.value = null
    return
  }
  refs.selectionTarget.value = target
  refs.selectionRect.value = clampSelectionPopover(rect, window.innerWidth)
}

/** Expand enclosing `<details>`, scroll smoothly to `line`, and pulse a temporary highlight outline. */
function jumpAndHighlightLine(runtime: DocSyncRuntime, line: number | null): void {
  if (runtime.isUnmounted || typeof document === 'undefined') return
  const docRoot = document.querySelector('.vp-doc')
  if (!docRoot) return
  const el = findAnchorElementForLine(docRoot, line)
  if (!el) return
  let cur: HTMLElement | null = el
  while (cur) {
    if (cur instanceof HTMLDetailsElement) cur.open = true
    cur = cur.parentElement
  }
  runtime.highlightedEl?.classList.remove('apex-jump-highlight')
  if (runtime.jumpHighlightTimer !== null) window.clearTimeout(runtime.jumpHighlightTimer)
  runtime.highlightedEl = el
  el.classList.add('apex-jump-highlight')
  el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  runtime.jumpHighlightTimer = window.setTimeout(() => {
    runtime.highlightedEl?.classList.remove('apex-jump-highlight')
    runtime.highlightedEl = null
    runtime.jumpHighlightTimer = null
  }, JUMP_HIGHLIGHT_MS)
}

/** Measure margin gutter bars, `+` triggers, and thread markers for the active `.vp-doc`. */
function measureDocAnnotations(
  options: ReviewDocSyncOptions,
  runtime: DocSyncRuntime,
  refs: Pick<DocSyncRefs, 'gutterMarks' | 'blockAddButtons' | 'threadMarkers'>,
): void {
  if (runtime.isUnmounted || typeof window === 'undefined') return
  const docRoot = document.querySelector('.vp-doc')
  if (!docRoot || !options.currentRepoPath.value) {
    refs.gutterMarks.value = []
    refs.threadMarkers.value = []
    refs.blockAddButtons.value = []
    return
  }
  const scrollX = window.scrollX
  const scrollY = window.scrollY
  const docWidth = document.documentElement.clientWidth
  const docLeft = docRoot.getBoundingClientRect().left
  const compactMode = docWidth < COMPACT_DOC_MAX_WIDTH

  const { gutters, buttons } = collectVisibleBlockAnnotations(
    docRoot,
    runtime.visibleBlocks,
    options.currentRepoPath.value,
    options.meta,
    options.showGutter.value,
    docLeft,
    scrollX,
    scrollY,
    docWidth,
    compactMode,
  )
  refs.gutterMarks.value = gutters
  refs.blockAddButtons.value = buttons
  refs.threadMarkers.value = collectThreadMarkersForDoc(
    docRoot,
    options.pageThreads.value,
    scrollX,
    scrollY,
    docWidth,
    options.effectiveThreadResolved,
  )
}

/** Schedule an animation-frame annotation re-measurement unless unmounted. */
function scheduleMeasureForRuntime(
  options: ReviewDocSyncOptions,
  runtime: DocSyncRuntime,
  refs: DocSyncRefs,
): void {
  if (runtime.isUnmounted || typeof window === 'undefined') return
  if (runtime.layoutRaf !== null) window.cancelAnimationFrame(runtime.layoutRaf)
  runtime.layoutRaf = window.requestAnimationFrame(() => {
    runtime.layoutRaf = null
    measureDocAnnotations(options, runtime, refs)
  })
}

/** Attach intersection, DOM mutation, and resize observers onto `.vp-doc`. */
function attachObserversForRuntime(
  options: ReviewDocSyncOptions,
  runtime: DocSyncRuntime,
  refs: DocSyncRefs,
): void {
  const onMeasure = (): void => scheduleMeasureForRuntime(options, runtime, refs)
  runtime.docObserver?.disconnect()
  runtime.docResizeObserver?.disconnect()
  observeBlocksForDoc(runtime, onMeasure)
  if (runtime.isUnmounted || typeof document === 'undefined') return
  const docRoot = document.querySelector('.vp-doc')
  if (!docRoot) return
  runtime.docObserver = new MutationObserver(() => {
    observeBlocksForDoc(runtime, onMeasure)
    onMeasure()
  })
  runtime.docObserver.observe(docRoot, { childList: true, subtree: true })
  if (typeof ResizeObserver !== 'undefined') {
    runtime.docResizeObserver = new ResizeObserver(onMeasure)
    runtime.docResizeObserver.observe(docRoot)
  }
}

/** Schedule a delayed scroll jump across a client-side VitePress route transition. */
function scheduleRouteScrollForRuntime(runtime: DocSyncRuntime, line: number): void {
  if (runtime.routeScrollTimer !== null && typeof window !== 'undefined') {
    window.clearTimeout(runtime.routeScrollTimer)
    runtime.routeScrollTimer = null
  }
  if (runtime.isUnmounted || typeof window === 'undefined') return
  applyBodyScrollLock(false)
  // Wait briefly for VitePress client transition layout measurement before scrolling.
  runtime.routeScrollTimer = window.setTimeout(() => {
    runtime.routeScrollTimer = null
    jumpAndHighlightLine(runtime, line)
  }, ROUTE_SCROLL_DELAY_MS)
}

/** Bind passive resize, focus/visibility auto-refresh, and debounced selection listeners. */
function mountListenersForRuntime(
  options: ReviewDocSyncOptions,
  runtime: DocSyncRuntime,
  refs: DocSyncRefs,
): void {
  if (runtime.isUnmounted || typeof window === 'undefined') return
  const onViewportResize = (): void => {
    refs.isMobile.value = window.innerWidth < MOBILE_VIEWPORT_MAX_WIDTH
  }
  const onMeasureResize = (): void => scheduleMeasureForRuntime(options, runtime, refs)
  const onFocus = (): void => {
    if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return
    options.onAutoRefresh()
  }
  const onSelection = (): void => {
    if (runtime.isUnmounted) return
    if (runtime.selectionTimer !== null) window.clearTimeout(runtime.selectionTimer)
    runtime.selectionTimer = window.setTimeout(
      () => syncSelectionTarget(options, runtime, refs),
      SELECTION_DEBOUNCE_MS,
    )
  }
  runtime.onViewportResize = onViewportResize
  runtime.onMeasureResize = onMeasureResize
  runtime.onFocus = onFocus
  runtime.onSelection = onSelection

  onViewportResize()
  window.addEventListener('resize', onViewportResize, { passive: true })
  window.addEventListener('resize', onMeasureResize, { passive: true })
  window.addEventListener('focus', onFocus)
  document.addEventListener('visibilitychange', onFocus)
  document.addEventListener('selectionchange', onSelection)
  document.addEventListener('mouseup', onSelection)
  document.addEventListener('touchend', onSelection)
}

/** Tear down every observer, pending timer/rAF handle, DOM listener, and scroll lock on unmount. */
function unmountListenersForRuntime(runtime: DocSyncRuntime): void {
  runtime.isUnmounted = true
  applyBodyScrollLock(false)
  runtime.docObserver?.disconnect()
  runtime.docResizeObserver?.disconnect()
  runtime.blockIntersectionObserver?.disconnect()
  runtime.visibleBlocks.clear()
  if (typeof window !== 'undefined') {
    if (runtime.selectionTimer !== null) window.clearTimeout(runtime.selectionTimer)
    if (runtime.layoutRaf !== null) window.cancelAnimationFrame(runtime.layoutRaf)
    if (runtime.jumpHighlightTimer !== null) window.clearTimeout(runtime.jumpHighlightTimer)
    if (runtime.routeScrollTimer !== null) window.clearTimeout(runtime.routeScrollTimer)
    if (runtime.onViewportResize) window.removeEventListener('resize', runtime.onViewportResize)
    if (runtime.onMeasureResize) window.removeEventListener('resize', runtime.onMeasureResize)
    if (runtime.onFocus) {
      window.removeEventListener('focus', runtime.onFocus)
      document.removeEventListener('visibilitychange', runtime.onFocus)
    }
    if (runtime.onSelection) {
      document.removeEventListener('selectionchange', runtime.onSelection)
      document.removeEventListener('mouseup', runtime.onSelection)
      document.removeEventListener('touchend', runtime.onSelection)
    }
  }
  runtime.highlightedEl?.classList.remove('apex-jump-highlight')
  runtime.highlightedEl = null
}

/** Create reactive DOM geometry, observer, and scroll synchronization state for `PrReviewOverlay.vue`. */
export function createReviewDocSync(
  options: ReviewDocSyncOptions,
): ReviewDocSyncController {
  const refs: DocSyncRefs = {
    isMobile: ref(false),
    gutterMarks: ref<GutterMark[]>([]),
    threadMarkers: ref<ThreadMarkerGroup[]>([]),
    blockAddButtons: ref<BlockAddButton[]>([]),
    selectionTarget: ref<CommentTarget | null>(null),
    selectionRect: ref<{ x: number; y: number } | null>(null),
  }
  const pendingScrollLine = ref<number | null>(null)
  const runtime: DocSyncRuntime = {
    visibleBlocks: new Set(),
    isUnmounted: false,
    selectionTimer: null,
    layoutRaf: null,
    jumpHighlightTimer: null,
    routeScrollTimer: null,
    highlightedEl: null,
    docObserver: null,
    docResizeObserver: null,
    blockIntersectionObserver: null,
  }

  return {
    ...refs,
    pendingScrollLine,
    clearSelection: () => {
      refs.selectionTarget.value = null
      refs.selectionRect.value = null
    },
    syncBodyScrollLock: applyBodyScrollLock,
    scheduleMeasure: () => scheduleMeasureForRuntime(options, runtime, refs),
    attachDocObservers: () => attachObserversForRuntime(options, runtime, refs),
    scrollToSourceLine: (line) => jumpAndHighlightLine(runtime, line),
    cancelRouteScroll: () => {
      if (runtime.routeScrollTimer !== null && typeof window !== 'undefined') {
        window.clearTimeout(runtime.routeScrollTimer)
        runtime.routeScrollTimer = null
      }
    },
    scheduleRouteScroll: (line) => scheduleRouteScrollForRuntime(runtime, line),
    mountDomListeners: () => mountListenersForRuntime(options, runtime, refs),
    unmountDomListeners: () => unmountListenersForRuntime(runtime),
  }
}
