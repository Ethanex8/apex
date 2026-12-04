/**
 * Purpose: Pure display label formatters and location-summary helpers shared across review drawer and modal SFCs.
 * Usage: Imported by `ReviewDrawerPanel.vue`, `ReviewThreadModal.vue`, `ReviewThreadCommentList.vue`, and unit tests.
 * Invariants: Zero DOM or Vue reactivity coupling; keeps multi-branch formatting expressions out of SFC templates.
 */

import { formatLineLabel, modeBadgeLabel } from './overlayHelpers.ts'
import type { DraftComment } from './types.ts'

export const SHORT_SHA_LEN = 7
const ISO_DATE_PREFIX_LEN = 10

/** Format a short commit SHA badge slice (7 hex characters). */
export function shortSha(sha: string): string {
  return sha.slice(0, SHORT_SHA_LEN)
}

/** Extract a compact `YYYY-MM-DD` display date from an ISO timestamp string. */
export function formatShortDate(createdAt: string): string {
  return createdAt ? createdAt.slice(0, ISO_DATE_PREFIX_LEN) : ''
}

/** Format a file-scoped header or button label for a draft item inside the drawer list. */
export function draftPathButtonLabel(draft: DraftComment): string {
  const baseName = draft.path.split('/').pop() ?? draft.path
  if (draft.kind === 'resolve' && draft.resolveTarget) {
    const verb = draft.resolveTarget.resolved ? 'Resolve' : 'Reopen'
    const linePart = draft.resolveTarget.line ? `:L${draft.resolveTarget.line}` : ''
    return `${verb} · ${baseName}${linePart}`
  }
  if (draft.kind === 'reply' && draft.replyTarget) {
    const linePart = draft.replyTarget.line ? `:L${draft.replyTarget.line}` : ''
    return `Reply · ${baseName}${linePart}`
  }
  return `${baseName}:${formatLineLabel(draft.startLine, draft.endLine)}`
}

/** Format the resolve/reopen toggle button label consistently for drawer cards and thread modals. */
export function resolveActionButtonLabel(
  isResolved: boolean,
  hasQueuedResolve: boolean,
  compact = false,
): string {
  if (hasQueuedResolve) {
    return isResolved ? 'Undo Reopen' : 'Undo Resolve'
  }
  if (compact) {
    return isResolved ? 'Reopen' : 'Resolve'
  }
  return isResolved ? 'Reopen Thread' : 'Resolve Thread'
}

/** Format a non-file PR conversation header label for a draft item inside the drawer list. */
export function draftPrScopeLabel(draft: DraftComment, prNumber: number): string {
  const scope = draft.path || `PR #${prNumber}`
  if (draft.kind === 'resolve' && draft.resolveTarget) {
    const verb = draft.resolveTarget.resolved ? 'Resolve' : 'Reopen'
    return `${verb} · ${scope}`
  }
  if (draft.kind === 'reply' && draft.replyTarget) {
    return `Reply to @${draft.replyTarget.author}`
  }
  return scope
}

/** Format the status badge text and warning highlight state for a queued draft item. */
export function draftModePresentation(draft: DraftComment): {
  label: string
  isOk: boolean
  isWarn: boolean
} {
  if (draft.kind === 'resolve' && draft.resolveTarget) {
    return {
      label: draft.resolveTarget.resolved ? 'Staged Resolve' : 'Staged Reopen',
      isOk: Boolean(draft.resolveTarget.resolved),
      isWarn: !draft.resolveTarget.resolved,
    }
  }
  if (draft.kind === 'reply' && draft.replyTarget) {
    return {
      label: `Reply to @${draft.replyTarget.author}`,
      isOk: false,
      isWarn: false,
    }
  }
  if (!draft.path) {
    return {
      label: 'Top-level PR comment',
      isOk: false,
      isWarn: false,
    }
  }
  return {
    label: modeBadgeLabel(draft.mode),
    isOk: false,
    isWarn: draft.mode !== 'inline',
  }
}
