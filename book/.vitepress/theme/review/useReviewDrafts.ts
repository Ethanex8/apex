/**
 * Purpose: Reactive draft staging, localStorage persistence, and atomic batched review submission composable.
 * Usage: Instantiated once inside `PrReviewOverlay.vue` and tested directly under `node --test` via injected storage/submitter stubs.
 * Invariants: Legacy `summaryBody` entries migrate automatically on load; partial batch failures preserve only failed drafts; sibling staging helpers return uniform `DraftStageResult` contracts.
 */

import { computed, ref, type ComputedRef, type Ref } from 'vue'
import { submitBatchedReview } from './githubClient.ts'
import {
  createDraftComment,
  createReplyDraft,
  createResolveDraft,
  effectiveThreadResolved as resolveEffectiveThreadState,
  findQueuedResolve,
  parseStoredDrafts,
  summarizeSubmitBatch,
  threadStatusLabel as computeThreadStatusLabel,
} from './overlayHelpers.ts'
import type { ReviewStorageLike } from './useReviewAuth.ts'
import type {
  CommentTarget,
  DraftComment,
  PrReviewMeta,
  RemoteReviewThread,
} from './types.ts'

/** Uniform result contract returned by `queueCommentDraft` and `stageThreadReply`. */
export interface DraftStageResult {
  ok: boolean
  draftId?: string
  error?: string
}

/** Dependency injection hooks for `createReviewDrafts`. */
export interface ReviewDraftsOptions {
  /** PR review metadata scoping draft persistence keys and batch targets. */
  meta: PrReviewMeta
  /** Optional browser/in-memory storage backend (defaults to `window.localStorage`). */
  storage?: ReviewStorageLike | null
  /** Optional batched submitter entrypoint (defaults to `submitBatchedReview`). */
  submitBatch?: typeof submitBatchedReview
  /** Callback invoked when drafts change layout annotations (e.g., resolve/reopen toggles). */
  onLayoutChanged?: () => void
  /** Callback invoked after a batch submission settles to refresh remote PR threads. */
  onSubmitted?: () => Promise<void> | void
  /** Callback clearing external thread/fetch error banners alongside draft errors. */
  onClearExternalErrors?: () => void
}

/** Public reactive state and mutation actions exposed by `createReviewDrafts`. */
export interface ReviewDraftsController {
  drafts: Ref<DraftComment[]>
  submitBusy: Ref<boolean>
  submitNotice: Ref<string>
  submitError: Ref<string>
  submitBatchSummary: ComputedRef<string>
  loadDraftState(): void
  saveDraftState(): void
  queueCommentDraft(target: CommentTarget, rawBody: string): DraftStageResult
  removeDraft(id: string): void
  stageThreadReply(thread: RemoteReviewThread, rawBody: string): DraftStageResult
  toggleThreadResolved(thread: RemoteReviewThread): void
  queuedRepliesFor(threadId: string): DraftComment[]
  queuedResolveFor(threadId: string): DraftComment | undefined
  effectiveThreadResolved(thread: RemoteReviewThread): boolean
  threadStatusLabel(thread: RemoteReviewThread, showOutdated?: boolean): string
  submitQueuedReview(token: string): Promise<'submitted' | 'needs_auth' | 'empty' | 'busy'>
}

/** Resolve browser `localStorage` safely, returning `null` during SSR. */
function defaultLocalStorage(): ReviewStorageLike | null {
  if (typeof window === 'undefined') return null
  try {
    return window.localStorage
  } catch {
    return null
  }
}

/** Persist queued drafts to `storage`, ignoring browser quota or privacy errors. */
function persistDraftList(
  storage: ReviewStorageLike | null,
  storageKey: string,
  drafts: DraftComment[],
): void {
  if (!storage) return
  try {
    storage.setItem(storageKey, JSON.stringify({ drafts }))
  } catch {
    // Ignore storage access errors.
  }
}

/** Restore queued drafts from `storage`, persisting upgraded JSON when legacy `summaryBody` fields migrate. */
function restoreDraftList(
  storage: ReviewStorageLike | null,
  storageKey: string,
  prNumber: number,
  drafts: Ref<DraftComment[]>,
): void {
  if (!storage) return
  try {
    const raw = storage.getItem(storageKey)
    const { drafts: restored, migrated } = parseStoredDrafts(raw, prNumber)
    drafts.value = restored
    if (migrated) persistDraftList(storage, storageKey, restored)
  } catch {
    // Ignore storage access errors.
  }
}

/** Partition batch submission results into failed-draft error messages or success counts. */
function formatSubmitOutcomeFeedback(
  prNumber: number,
  draftsBefore: DraftComment[],
  outcomes: Array<{ draftId: string; ok: boolean; error?: string }>,
  summaryOk: boolean,
  summaryError?: string,
): { remaining: DraftComment[]; notice: string; error: string } {
  const failedIds = new Set(outcomes.filter((o) => !o.ok).map((o) => o.draftId))
  const succeededIds = new Set(outcomes.filter((o) => o.ok).map((o) => o.draftId))
  const remaining = draftsBefore.filter((d) => !succeededIds.has(d.id))
  if (failedIds.size === 0 && summaryOk) {
    return {
      remaining,
      notice: `Submitted ${succeededIds.size} item(s) to PR #${prNumber}.`,
      error: '',
    }
  }
  const firstErr = summaryError ?? outcomes.find((o) => !o.ok)?.error ?? 'Submission failed'
  return { remaining, notice: '', error: firstErr }
}

/** Submit all staged drafts against `submitBatch`, retaining failed entries cleanly for retry. */
async function executeSubmitBatch(
  options: ReviewDraftsOptions,
  storage: ReviewStorageLike | null,
  storageKey: string,
  submitBatch: typeof submitBatchedReview,
  refs: {
    drafts: Ref<DraftComment[]>
    submitBusy: Ref<boolean>
    submitNotice: Ref<string>
    submitError: Ref<string>
  },
  token: string,
): Promise<'submitted' | 'needs_auth' | 'empty' | 'busy'> {
  if (refs.submitBusy.value) return 'busy'
  if (!token.trim()) return 'needs_auth'
  if (refs.drafts.value.length === 0) {
    refs.submitError.value = 'Add at least one draft comment before submitting.'
    return 'empty'
  }
  refs.submitBusy.value = true
  refs.submitError.value = ''
  refs.submitNotice.value = ''
  try {
    const result = await submitBatch(options.meta, refs.drafts.value, '', 'COMMENT', token)
    const feedback = formatSubmitOutcomeFeedback(
      options.meta.prNumber,
      refs.drafts.value,
      result.outcomes,
      result.summaryOk,
      result.summaryError,
    )
    refs.drafts.value = feedback.remaining
    refs.submitNotice.value = feedback.notice
    refs.submitError.value = feedback.error
    persistDraftList(storage, storageKey, refs.drafts.value)
    await options.onSubmitted?.()
    return 'submitted'
  } catch (err) {
    refs.submitError.value = err instanceof Error ? err.message : 'Review submission failed'
    return 'submitted'
  } finally {
    refs.submitBusy.value = false
  }
}

/** Toggle a resolve or reopen draft on `thread`, returning the updated notice string. */
function toggleResolveEntry(
  thread: RemoteReviewThread,
  drafts: DraftComment[],
): { nextDrafts: DraftComment[]; notice: string } {
  const existing = findQueuedResolve(thread.id, drafts)
  if (existing) {
    return {
      nextDrafts: drafts.filter((d) => d.id !== existing.id),
      notice: `Cancelled staged ${existing.resolveTarget?.resolved ? 'resolve' : 'reopen'}.`,
    }
  }
  const draft = createResolveDraft(thread)
  return {
    nextDrafts: [...drafts, draft],
    notice: `Staged ${draft.resolveTarget?.resolved ? 'resolve' : 'reopen'}. Click Submit in the drawer when ready.`,
  }
}

/** Create reactive draft staging and submission state cleanly decoupled from the overlay component. */
export function createReviewDrafts(options: ReviewDraftsOptions): ReviewDraftsController {
  const storageKey = `apex-pr-review-drafts:${options.meta.repo}#${options.meta.prNumber}`
  const storage = options.storage !== undefined ? options.storage : defaultLocalStorage()
  const submitBatch = options.submitBatch ?? submitBatchedReview

  const drafts = ref<DraftComment[]>([])
  const submitBusy = ref(false)
  const submitNotice = ref('')
  const submitError = ref('')
  const submitBatchSummary = computed(() => summarizeSubmitBatch(drafts.value))

  const clearErrors = (): void => {
    submitError.value = ''
    options.onClearExternalErrors?.()
  }
  const saveDraftState = (): void => persistDraftList(storage, storageKey, drafts.value)

  return {
    drafts,
    submitBusy,
    submitNotice,
    submitError,
    submitBatchSummary,
    loadDraftState: () => restoreDraftList(storage, storageKey, options.meta.prNumber, drafts),
    saveDraftState,
    queueCommentDraft: (target, rawBody) => {
      const text = rawBody.trim()
      if (!text) return { ok: false, error: 'Write a comment before adding.' }
      const draft = createDraftComment(target, text)
      drafts.value.push(draft)
      saveDraftState()
      clearErrors()
      submitNotice.value = target.path
        ? `Queued comment at ${target.path}:${target.startLine}`
        : 'Queued top-level PR comment draft.'
      return { ok: true, draftId: draft.id }
    },
    removeDraft: (id) => {
      drafts.value = drafts.value.filter((d) => d.id !== id)
      saveDraftState()
      clearErrors()
      options.onLayoutChanged?.()
    },
    stageThreadReply: (thread, rawBody) => {
      const trimmed = rawBody.trim()
      if (!trimmed) return { ok: false, error: 'Write a reply before adding.' }
      const draft = createReplyDraft(thread, trimmed)
      drafts.value.push(draft)
      saveDraftState()
      clearErrors()
      submitNotice.value = `Staged reply to @${draft.replyTarget?.author ?? 'reviewer'}. Click Submit in the drawer when ready to send.`
      return { ok: true, draftId: draft.id }
    },
    toggleThreadResolved: (thread) => {
      if (!thread.canResolve) return
      clearErrors()
      const { nextDrafts, notice } = toggleResolveEntry(thread, drafts.value)
      drafts.value = nextDrafts
      saveDraftState()
      submitNotice.value = notice
      options.onLayoutChanged?.()
    },
    queuedRepliesFor: (threadId) =>
      drafts.value.filter((d) => d.kind === 'reply' && d.replyTarget?.threadId === threadId),
    queuedResolveFor: (threadId) => findQueuedResolve(threadId, drafts.value),
    effectiveThreadResolved: (thread) => resolveEffectiveThreadState(thread, drafts.value),
    threadStatusLabel: (thread, showOutdated = false) =>
      computeThreadStatusLabel(thread, drafts.value, showOutdated),
    submitQueuedReview: (token) =>
      executeSubmitBatch(
        options,
        storage,
        storageKey,
        submitBatch,
        { drafts, submitBusy, submitNotice, submitError },
        token,
      ),
  }
}
