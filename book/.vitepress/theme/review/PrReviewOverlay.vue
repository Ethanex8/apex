<!--
  Purpose: Client-side GitHub PR review overlay orchestrating diff gutters, text-selection comments, and threaded drawer controls.
  Usage: Mounted globally via the custom VitePress theme (`book/.vitepress/theme/index.ts`) when `PR_REVIEW_META.enabled` is true.
  Invariants: Preserves staged localStorage drafts across navigations, throttles background refreshes even on fetch errors, and clears all timers/observers on unmount.
-->
<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useData, useRoute, useRouter, withBase } from 'vitepress'
import prReviewMeta from 'virtual:apex-pr-review'
import ReviewComposerModal from './ReviewComposerModal.vue'
import ReviewDocMarkers from './ReviewDocMarkers.vue'
import ReviewDrawerPanel from './ReviewDrawerPanel.vue'
import ReviewThreadModal from './ReviewThreadModal.vue'
import { fetchPrHeadInfo, fetchPrThreads } from './githubClient'
import {
  buildTopLevelTarget,
  canAutoRefreshThreads,
  mapRepoPathToRoute,
  PR_CONVERSATION_PATH,
  PR_SUMMARY_PATH,
} from './overlayHelpers'
import {
  buildGitHubDiffUrl,
  isJumpableThreadPath,
  resolveBlockTarget,
  shouldTriggerJumpOnClick,
} from './sourceMapper'
import { createReviewAuth } from './useReviewAuth'
import { createReviewDocSync } from './useReviewDocSync'
import { createReviewDrafts } from './useReviewDrafts'
import type { CommentTarget, RemoteReviewThread } from './types'
import './review.css'

const { page } = useData()
const route = useRoute()
const router = useRouter()
const meta = prReviewMeta

const showGutter = ref(true)
const showResolved = ref(false)
const threads = ref<RemoteReviewThread[]>([])
const threadsLoading = ref(false)
const threadsLoadedOnce = ref(false)
const threadsError = ref('')
const remoteHeadSha = ref('')
const drawerOpen = ref(false)
const drawerView = ref<'main' | 'setup'>('main')
const threadScope = ref<'page' | 'all'>('page')
const composerTarget = ref<CommentTarget | null>(null)
const composerBody = ref('')
const composerError = ref('')
const activeThread = ref<RemoteReviewThread | null>(null)
const activeThreadDiffUrl = ref('')
const replyBody = ref('')
const inlineReplyThreadId = ref<string | null>(null)
const inlineReplyBody = ref('')
const expandedCommentKeys = ref<Set<string>>(new Set())
const threadActionError = ref('')

let lastRefreshAt = 0
let refreshSeq = 0
let isComponentUnmounted = false

const currentRepoPath = computed(() => {
  const raw = (page.value as { repoSourcePath?: string }).repoSourcePath
  return typeof raw === 'string' ? raw : ''
})

const isPreviewStale = computed(() =>
  Boolean(remoteHeadSha.value && remoteHeadSha.value !== meta.headSha),
)

const pageThreads = computed(() =>
  threads.value.filter(
    (t) => t.path === currentRepoPath.value && (showResolved.value || !t.isResolved),
  ),
)

const filteredDrawerThreads = computed(() => {
  const base =
    threadScope.value === 'page'
      ? threads.value.filter(
          (t) =>
            t.path === currentRepoPath.value ||
            t.path === PR_SUMMARY_PATH ||
            t.path === PR_CONVERSATION_PATH,
        )
      : threads.value
  return showResolved.value ? base : base.filter((t) => !t.isResolved)
})

const openPageThreadCount = computed(
  () => threads.value.filter((t) => t.path === currentRepoPath.value && !t.isResolved).length,
)
const totalOpenThreadCount = computed(() => threads.value.filter((t) => !t.isResolved).length)

const authCtl = createReviewAuth({
  repo: meta.repo,
  onConnected: async () => {
    drawerView.value = 'main'
    await refreshThreads()
  },
  onDisconnected: () => {
    void refreshThreads()
  },
})

const draftsCtl = createReviewDrafts({
  meta,
  onLayoutChanged: () => docSync.scheduleMeasure(),
  onSubmitted: () => refreshThreads(),
  onClearExternalErrors: () => {
    threadActionError.value = ''
    threadsError.value = ''
  },
})

const docSync = createReviewDocSync({
  meta,
  currentRepoPath,
  pageThreads,
  showGutter,
  effectiveThreadResolved: draftsCtl.effectiveThreadResolved,
  onAutoRefresh: maybeAutoRefreshThreads,
})

/** Fetch PR threads and head SHA with monotonic request sequencing to discard stale responses. */
async function refreshThreads(): Promise<void> {
  const seq = ++refreshSeq
  threadsLoading.value = true
  threadsError.value = ''
  try {
    const [fetchedThreads, headInfo] = await Promise.all([
      fetchPrThreads(meta.repo, meta.prNumber, authCtl.auth.value.token),
      fetchPrHeadInfo(meta.repo, meta.prNumber, authCtl.auth.value.token),
    ])
    if (seq !== refreshSeq || isComponentUnmounted) return
    threads.value = fetchedThreads
    if (headInfo?.headSha) remoteHeadSha.value = headInfo.headSha
    threadsLoadedOnce.value = true
    if (activeThread.value) {
      activeThread.value = threads.value.find((t) => t.id === activeThread.value?.id) ?? null
    }
  } catch (err) {
    if (seq !== refreshSeq || isComponentUnmounted) return
    threadsError.value = err instanceof Error ? err.message : 'Failed to load PR threads'
  } finally {
    if (seq === refreshSeq && !isComponentUnmounted) {
      lastRefreshAt = Date.now()
      threadsLoading.value = false
      docSync.scheduleMeasure()
    }
  }
}

/** Trigger a background thread refresh only when cooldown bounds permit. */
function maybeAutoRefreshThreads(): void {
  if (
    canAutoRefreshThreads(
      threadsLoading.value,
      threadsLoadedOnce.value,
      lastRefreshAt,
      Date.now(),
      Boolean(authCtl.auth.value.token),
    )
  ) {
    void refreshThreads()
  }
}

/** Toggle expanded/collapsed state for one older thread message. */
function toggleCommentExpanded(threadId: string, commentId: number): void {
  const key = `${threadId}:${commentId}`
  const next = new Set(expandedCommentKeys.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  expandedCommentKeys.value = next
}

/** Open the comment composer modal pre-populated with `target`. */
function openComposer(target: CommentTarget): void {
  composerTarget.value = target
  composerBody.value = ''
  composerError.value = ''
  docSync.clearSelection()
}

/** Open the comment composer for a block element's `+` trigger. */
function openComposerForBlock(el: HTMLElement): void {
  if (typeof document === 'undefined') return
  const docRoot = document.querySelector('.vp-doc')
  if (!docRoot) return
  const target = resolveBlockTarget(el, docRoot, currentRepoPath.value, meta.files)
  if (target) openComposer(target)
}

/** Queue composer comment draft when non-empty and reset composer dialog. */
function submitComposerDraft(): void {
  if (!composerTarget.value) return
  const result = draftsCtl.queueCommentDraft(composerTarget.value, composerBody.value)
  if (!result.ok) {
    composerError.value = result.error ?? 'Write a comment before adding.'
    return
  }
  composerTarget.value = null
  composerBody.value = ''
}

/** Update the body of an editable draft inside the pending-drafts list. */
function updateDraftBody(draftId: string, body: string): void {
  const match = draftsCtl.drafts.value.find((d) => d.id === draftId)
  if (match) match.body = body
}

/** Stage a reply draft from the floating thread modal or drawer inline input. */
function stageReplyFrom(thread: RemoteReviewThread, fromDrawer: boolean): void {
  const text = fromDrawer ? inlineReplyBody.value : replyBody.value
  const result = draftsCtl.stageThreadReply(thread, text)
  if (!result.ok) return
  if (fromDrawer) {
    inlineReplyThreadId.value = null
    inlineReplyBody.value = ''
  } else {
    replyBody.value = ''
  }
}

/** Submit all staged drafts or switch drawer to token setup if not authenticated yet. */
async function handleSubmitReview(): Promise<void> {
  const outcome = await draftsCtl.submitQueuedReview(authCtl.auth.value.token)
  if (outcome === 'needs_auth') drawerView.value = 'setup'
}

/** Open the floating thread card and compute a GitHub PR diff link when absent. */
async function openThreadCard(thread: RemoteReviewThread): Promise<void> {
  activeThread.value = thread
  replyBody.value = ''
  threadActionError.value = ''
  activeThreadDiffUrl.value = thread.url || ''
  if (thread.url || !isJumpableThreadPath(thread.path)) return
  try {
    const url = await buildGitHubDiffUrl(meta.repo, meta.prNumber, thread.path, thread.line)
    if (activeThread.value?.id === thread.id) activeThreadDiffUrl.value = url
  } catch (err) {
    if (activeThread.value?.id === thread.id) {
      threadActionError.value = err instanceof Error ? err.message : 'Failed to build GitHub PR diff link'
    }
  }
}

/** Jump to the referenced source line when clicking a comment card outside interactive controls or selections. */
function onCommentCardClick(event: MouseEvent, repoPath: string, line: number | null): void {
  if (!isJumpableThreadPath(repoPath)) return
  const selText = typeof window !== 'undefined' ? (window.getSelection()?.toString() ?? '') : ''
  if (!shouldTriggerJumpOnClick(event.target as Element | null, selText)) return
  void jumpToLocation(repoPath, line)
}

/** Navigate to the textbook route for `repoPath` and scroll to `line`, or open GitHub PR diff in a new tab. */
async function jumpToLocation(repoPath: string, line: number | null): Promise<void> {
  if (typeof window === 'undefined' || !isJumpableThreadPath(repoPath)) return
  const bookRoute = mapRepoPathToRoute(repoPath)
  if (!bookRoute) {
    const popup = window.open('about:blank', '_blank')
    try {
      const url = await buildGitHubDiffUrl(meta.repo, meta.prNumber, repoPath, line)
      if (popup) {
        popup.opener = null
        popup.location.href = url
      } else {
        window.open(url, '_blank', 'noreferrer')
      }
    } catch (err) {
      popup?.close()
      threadActionError.value = err instanceof Error ? err.message : 'Failed to open GitHub PR diff link'
    }
    return
  }
  activeThread.value = null
  drawerOpen.value = false
  docSync.syncBodyScrollLock(false)
  await nextTick()
  if (isComponentUnmounted) return
  if (repoPath === currentRepoPath.value) {
    docSync.scrollToSourceLine(line)
  } else {
    docSync.pendingScrollLine.value = line
    await router.go(withBase(bookRoute))
  }
}

/** Reload current browser page so readers pick up newly deployed preview assets. */
function reloadPreviewPage(): void {
  if (typeof window !== 'undefined') window.location.reload()
}

/** Open the review drawer onto `'main'` and trigger background thread refresh when due. */
function openReviewDrawer(): void {
  drawerOpen.value = true
  drawerView.value = 'main'
  maybeAutoRefreshThreads()
}

watch(
  () => route.path,
  async () => {
    docSync.clearSelection()
    docSync.cancelRouteScroll()
    await nextTick()
    if (isComponentUnmounted) return
    docSync.attachDocObservers()
    docSync.scheduleMeasure()
    if (docSync.pendingScrollLine.value !== null) {
      const targetLine = docSync.pendingScrollLine.value
      docSync.pendingScrollLine.value = null
      docSync.scheduleRouteScroll(targetLine)
    }
  },
)

watch([showGutter, showResolved], () => docSync.scheduleMeasure())
watch(draftsCtl.drafts, () => draftsCtl.saveDraftState(), { deep: true })
watch([drawerOpen, composerTarget, activeThread], ([d, c, t]) =>
  docSync.syncBodyScrollLock(Boolean(d || c || t)),
)

onMounted(async () => {
  if (typeof window === 'undefined') return
  draftsCtl.loadDraftState()
  await nextTick()
  if (isComponentUnmounted) return
  docSync.attachDocObservers()
  docSync.scheduleMeasure()
  docSync.mountDomListeners()
  await authCtl.restoreAuth()
  if (!isComponentUnmounted && authCtl.auth.value.token) {
    await refreshThreads()
  }
})

onUnmounted(() => {
  isComponentUnmounted = true
  authCtl.markUnmounted()
  docSync.unmountDomListeners()
})
</script>

<template>
  <Teleport to="body">
    <ReviewDocMarkers
      :gutter-marks="docSync.gutterMarks.value"
      :block-add-buttons="docSync.blockAddButtons.value"
      :thread-markers="docSync.threadMarkers.value"
      :selection-target="docSync.selectionTarget.value"
      :selection-rect="docSync.selectionRect.value"
      :is-mobile="docSync.isMobile.value"
      @open-block="openComposerForBlock"
      @open-thread="openThreadCard"
      @open-composer="openComposer"
      @dismiss-selection="docSync.clearSelection"
    />

    <div class="apex-review-ui apex-floating-dock" data-testid="apex-pr-dock">
      <button
        type="button"
        class="apex-rev-btn is-pill"
        :class="{ 'is-primary': draftsCtl.drafts.value.length > 0, 'is-active': drawerOpen && draftsCtl.drafts.value.length === 0 }"
        :title="`Open PR #${meta.prNumber} review drawer`"
        @click="openReviewDrawer"
      >
        <span>Review</span>
        <span v-if="draftsCtl.drafts.value.length > 0" class="apex-badge-count">{{ draftsCtl.drafts.value.length }}</span>
        <span v-else-if="openPageThreadCount > 0" class="apex-badge-count is-warn">{{ openPageThreadCount }}</span>
      </button>
    </div>

    <ReviewComposerModal
      :target="composerTarget"
      :model-value="composerBody"
      :pr-number="meta.prNumber"
      :error="composerError"
      @update:model-value="composerBody = $event"
      @close="composerTarget = null"
      @submit="submitComposerDraft"
    />

    <ReviewThreadModal
      :thread="activeThread"
      :diff-url="activeThreadDiffUrl"
      :resolved="activeThread ? draftsCtl.effectiveThreadResolved(activeThread) : false"
      :status-label="activeThread ? draftsCtl.threadStatusLabel(activeThread, true) : ''"
      :has-queued-resolve="Boolean(activeThread && draftsCtl.queuedResolveFor(activeThread.id))"
      :queued-replies="activeThread ? draftsCtl.queuedRepliesFor(activeThread.id) : []"
      :expanded-comment-keys="expandedCommentKeys"
      :reply-body="replyBody"
      :action-error="threadActionError"
      @close="activeThread = null"
      @jump="jumpToLocation"
      @toggle-expand="toggleCommentExpanded"
      @remove-draft="draftsCtl.removeDraft"
      @card-click="onCommentCardClick"
      @update:reply-body="replyBody = $event"
      @stage-reply="activeThread && stageReplyFrom(activeThread, false)"
      @toggle-resolve="draftsCtl.toggleThreadResolved"
    />

    <ReviewDrawerPanel
      :open="drawerOpen"
      :view="drawerView"
      :meta="meta"
      :auth="authCtl.auth.value"
      :token-input="authCtl.tokenInput.value"
      :persist-local-toggle="authCtl.persistLocalToggle.value"
      :auth-busy="authCtl.authBusy.value"
      :auth-error="authCtl.authError.value"
      :show-gutter="showGutter"
      :is-preview-stale="isPreviewStale"
      :remote-head-sha="remoteHeadSha"
      :submit-notice="draftsCtl.submitNotice.value"
      :submit-error="draftsCtl.submitError.value"
      :submit-batch-summary="draftsCtl.submitBatchSummary.value"
      :submit-busy="draftsCtl.submitBusy.value"
      :drafts="draftsCtl.drafts.value"
      :threads="filteredDrawerThreads"
      :total-open-thread-count="totalOpenThreadCount"
      :show-resolved="showResolved"
      :threads-loading="threadsLoading"
      :thread-scope="threadScope"
      :threads-error="threadsError"
      :inline-reply-thread-id="inlineReplyThreadId"
      :inline-reply-body="inlineReplyBody"
      :expanded-comment-keys="expandedCommentKeys"
      :queued-replies-for="draftsCtl.queuedRepliesFor"
      :queued-resolve-for="draftsCtl.queuedResolveFor"
      :effective-thread-resolved="draftsCtl.effectiveThreadResolved"
      :thread-status-label="draftsCtl.threadStatusLabel"
      @close="drawerOpen = false"
      @update:view="drawerView = $event"
      @update:token-input="authCtl.tokenInput.value = $event"
      @update:persist-local-toggle="authCtl.persistLocalToggle.value = $event"
      @update:show-gutter="showGutter = $event"
      @update:show-resolved="showResolved = $event"
      @update:thread-scope="threadScope = $event"
      @update:inline-reply-thread-id="inlineReplyThreadId = $event"
      @update:inline-reply-body="inlineReplyBody = $event"
      @update:draft-body="updateDraftBody"
      @connect="authCtl.connectToken"
      @forget="authCtl.forgetToken"
      @reload-page="reloadPreviewPage"
      @open-top-level-composer="openComposer(buildTopLevelTarget(meta.prNumber))"
      @remove-draft="draftsCtl.removeDraft"
      @refresh-threads="refreshThreads"
      @jump="jumpToLocation"
      @card-click="onCommentCardClick"
      @toggle-expand="toggleCommentExpanded"
      @stage-inline-reply="stageReplyFrom($event, true)"
      @toggle-resolve="draftsCtl.toggleThreadResolved"
      @submit-review="handleSubmitReview"
    />
  </Teleport>
</template>
