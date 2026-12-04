/**
 * Purpose: Dispatch batched PR reviews, fallback file/conversation comments, thread replies, and GraphQL/marker resolve toggles.
 * Usage: Imported by `githubClient.ts` (`submitBatchedReview`, `replyToThread`, `setThreadResolved`).
 * Invariants: Inline review drafts submit atomically with explicit diff anchors; invalid drafts record per-draft failure outcomes without aborting valid siblings; unowned issue/review threads fall back from 403/404 edits to `apex-preview-state` overrides cleanly.
 */

import {
  apiRequest,
  formatGitHubPermissionError,
  GITHUB_API,
  requirePositiveCommentId,
  requireValidRepoAndPr,
  type FetchLike,
} from './githubHttp.ts'
import {
  buildPreviewLocMarker,
  buildPreviewReplyMarker,
  buildPreviewStateMarker,
  formatPreviewLocationBody,
  toggleResolvedMarker,
} from './markerCodec.ts'
import type {
  DraftComment,
  DraftReplyTarget,
  DraftResolveTarget,
  PrReviewMeta,
  RemoteReviewThread,
  ReviewSubmitEvent,
  SubmitBatchResult,
  SubmitDraftOutcome,
} from './types.ts'

const EDIT_FORBIDDEN_OR_MISSING_RE = /^(403|404)\b/

const RESOLVE_THREAD_GQL = `
mutation($threadId: ID!) {
  resolveReviewThread(input: { threadId: $threadId }) {
    thread { id isResolved }
  }
}
`.trim()

const UNRESOLVE_THREAD_GQL = `
mutation($threadId: ID!) {
  unresolveReviewThread(input: { threadId: $threadId }) {
    thread { id isResolved }
  }
}
`.trim()

/** Typed buckets produced by validating and partitioning queued review drafts before submission. */
interface PartitionedReviewDrafts {
  outcomes: SubmitDraftOutcome[]
  inlineDrafts: DraftComment[]
  fileDrafts: DraftComment[]
  issueDrafts: DraftComment[]
  replyDrafts: Array<{ draft: DraftComment; target: DraftReplyTarget }>
  resolveDrafts: Array<{ draft: DraftComment; target: DraftResolveTarget }>
}

/** Validate draft preconditions per channel and partition queued drafts without aborting valid siblings. */
function partitionReviewDrafts(drafts: DraftComment[]): PartitionedReviewDrafts {
  const outcomes: SubmitDraftOutcome[] = []
  const inlineDrafts: DraftComment[] = []
  const fileDrafts: DraftComment[] = []
  const issueDrafts: DraftComment[] = []
  const replyDrafts: Array<{ draft: DraftComment; target: DraftReplyTarget }> = []
  const resolveDrafts: Array<{ draft: DraftComment; target: DraftResolveTarget }> = []
  for (const d of drafts) {
    if (d.kind === 'resolve') {
      const target = (d as { resolveTarget?: DraftResolveTarget }).resolveTarget
      if (target) resolveDrafts.push({ draft: d, target })
      else outcomes.push({ draftId: d.id, ok: false, error: 'Resolve draft missing target metadata.' })
      continue
    }
    if (typeof d.body !== 'string' || !d.body.trim()) {
      outcomes.push({ draftId: d.id, ok: false, error: 'Comment body cannot be empty.' })
      continue
    }
    if (d.kind === 'reply') {
      const target = (d as { replyTarget?: DraftReplyTarget }).replyTarget
      if (target) replyDrafts.push({ draft: d, target })
      else outcomes.push({ draftId: d.id, ok: false, error: 'Reply draft missing target metadata.' })
    } else if (d.mode === 'inline') {
      if (!d.path?.trim() || !Number.isInteger(d.apiLine) || d.apiLine < 1) {
        outcomes.push({ draftId: d.id, ok: false, error: 'Inline draft requires a valid file path and positive line.' })
      } else {
        inlineDrafts.push(d)
      }
    } else if (d.mode === 'file') {
      if (!d.path?.trim()) {
        outcomes.push({ draftId: d.id, ok: false, error: 'File draft requires a non-empty file path.' })
      } else {
        fileDrafts.push(d)
      }
    } else if (d.mode === 'issue') {
      issueDrafts.push(d)
    } else {
      outcomes.push({ draftId: d.id, ok: false, error: `Unsupported draft mode: ${String(d.mode)}` })
    }
  }
  return { outcomes, inlineDrafts, fileDrafts, issueDrafts, replyDrafts, resolveDrafts }
}

/** Format a thrown network or validation error consistently into a failed `SubmitDraftOutcome`. */
function toFailedOutcome(draftId: string, err: unknown): SubmitDraftOutcome {
  return {
    draftId,
    ok: false,
    error: err instanceof Error ? err.message : String(err),
  }
}

/** Execute a single queued draft network call and capture its per-draft outcome cleanly. */
async function executeDraftTask(
  draftId: string,
  work: () => Promise<void>,
): Promise<SubmitDraftOutcome> {
  try {
    await work()
    return { draftId, ok: true }
  } catch (err) {
    return toFailedOutcome(draftId, err)
  }
}

/** Format a queued file-level or issue-level draft body with optional pinned location markers. */
function buildFallbackDraftBody(draft: DraftComment): string {
  return draft.path
    ? formatPreviewLocationBody(
        draft.body,
        draft.path,
        draft.startLine,
        draft.endLine,
        draft.quote,
        draft.sectionTitle,
      )
    : draft.body.trim()
}

/** Submit all inline comments plus any PR summary review verdict in one atomic GitHub PR review request. */
async function submitInlineReviewBatch(
  repoSlug: string,
  meta: PrReviewMeta,
  inlineDrafts: DraftComment[],
  trimmedSummary: string,
  event: ReviewSubmitEvent,
  token: string,
  fetcher: FetchLike,
): Promise<{ outcomes: SubmitDraftOutcome[]; summaryOk: boolean; summaryError?: string }> {
  if (inlineDrafts.length === 0 && trimmedSummary.length === 0 && event === 'COMMENT') {
    return { outcomes: [], summaryOk: true }
  }
  const payload: Record<string, unknown> = {
    event,
    body: trimmedSummary,
  }
  if (inlineDrafts.length > 0) {
    payload.commit_id = meta.headSha
    payload.comments = inlineDrafts.map((d) => {
      const entry: Record<string, unknown> = {
        path: d.path,
        line: d.apiLine,
        side: 'RIGHT',
        body: d.body.trim(),
      }
      // GitHub rejects `start_line` equal to `line` or `<= 0`; only emit span fields for valid multi-line ranges.
      if (Number.isInteger(d.apiStartLine) && d.apiStartLine >= 1 && d.apiStartLine < d.apiLine) {
        entry.start_line = d.apiStartLine
        entry.start_side = 'RIGHT'
      }
      return entry
    })
  }
  try {
    await apiRequest(
      `${GITHUB_API}/repos/${repoSlug}/pulls/${meta.prNumber}/reviews`,
      { method: 'POST', body: JSON.stringify(payload) },
      token,
      fetcher,
    )
    return {
      outcomes: inlineDrafts.map((d) => ({ draftId: d.id, ok: true })),
      summaryOk: true,
    }
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err)
    return {
      outcomes: inlineDrafts.map((d) => ({ draftId: d.id, ok: false, error: msg })),
      summaryOk: false,
      summaryError: msg,
    }
  }
}

/** Post queued file-level and conversation-fallback comment drafts sequentially, returning per-draft outcomes. */
async function submitFallbackCommentDrafts(
  repoSlug: string,
  meta: PrReviewMeta,
  fileDrafts: DraftComment[],
  issueDrafts: DraftComment[],
  token: string,
  fetcher: FetchLike,
): Promise<SubmitDraftOutcome[]> {
  const outcomes: SubmitDraftOutcome[] = []
  for (const d of fileDrafts) {
    outcomes.push(
      await executeDraftTask(d.id, async () => {
        await apiRequest(
          `${GITHUB_API}/repos/${repoSlug}/pulls/${meta.prNumber}/comments`,
          {
            method: 'POST',
            body: JSON.stringify({
              commit_id: meta.headSha,
              path: d.path,
              subject_type: 'file',
              body: buildFallbackDraftBody(d),
            }),
          },
          token,
          fetcher,
        )
      }),
    )
  }
  for (const d of issueDrafts) {
    outcomes.push(
      await executeDraftTask(d.id, async () => {
        await apiRequest(
          `${GITHUB_API}/repos/${repoSlug}/issues/${meta.prNumber}/comments`,
          { method: 'POST', body: JSON.stringify({ body: buildFallbackDraftBody(d) }) },
          token,
          fetcher,
        )
      }),
    )
  }
  return outcomes
}

/** Dispatch queued thread replies and resolve/reopen actions sequentially, returning per-draft outcomes. */
async function submitFollowUpDrafts(
  repoSlug: string,
  prNumber: number,
  replyDrafts: Array<{ draft: DraftComment; target: DraftReplyTarget }>,
  resolveDrafts: Array<{ draft: DraftComment; target: DraftResolveTarget }>,
  token: string,
  fetcher: FetchLike,
): Promise<SubmitDraftOutcome[]> {
  const outcomes: SubmitDraftOutcome[] = []
  for (const { draft, target } of replyDrafts) {
    const targetThread: RemoteReviewThread = {
      id: target.threadId,
      rootCommentId: target.rootCommentId,
      path: target.path,
      line: target.line,
      startLine: null,
      isResolved: false,
      isOutdated: false,
      canResolve: false,
      source: target.source,
      url: '',
      comments: [],
    }
    outcomes.push(
      await executeDraftTask(draft.id, () =>
        replyToThread(repoSlug, prNumber, targetThread, draft.body, token, fetcher),
      ),
    )
  }
  for (const { draft, target } of resolveDrafts) {
    // Seed pre-transition `isResolved` opposite to the requested state; `url`/`comments` are unused by `setThreadResolved`.
    const targetThread: RemoteReviewThread = {
      id: target.threadId,
      rootCommentId: target.rootCommentId,
      path: target.path,
      line: target.line,
      startLine: null,
      isResolved: !target.resolved,
      isOutdated: false,
      canResolve: true,
      hasStateOverride: target.hasStateOverride,
      source: target.source,
      url: '',
      rawRootBody: target.rawRootBody,
      comments: [],
    }
    outcomes.push(
      await executeDraftTask(draft.id, async () => {
        await setThreadResolved(repoSlug, prNumber, targetThread, target.resolved, token, fetcher)
      }),
    )
  }
  return outcomes
}

/**
 * Submits queued drafts as an atomic GitHub PR review (inline hunks) plus file-level
 * and issue-comment fallbacks, returning explicit per-draft and overall summary outcomes.
 */
export async function submitBatchedReview(
  meta: PrReviewMeta,
  drafts: DraftComment[],
  summaryBody: string,
  event: ReviewSubmitEvent = 'COMMENT',
  token: string,
  fetcher: FetchLike = fetch,
): Promise<SubmitBatchResult> {
  const [owner, name] = requireValidRepoAndPr(meta.repo, meta.prNumber)
  const repoSlug = `${owner}/${name}`
  const partitioned = partitionReviewDrafts(drafts)
  const inlineResult = await submitInlineReviewBatch(
    repoSlug,
    meta,
    partitioned.inlineDrafts,
    summaryBody.trim(),
    event,
    token,
    fetcher,
  )
  const fallbackOutcomes = await submitFallbackCommentDrafts(
    repoSlug,
    meta,
    partitioned.fileDrafts,
    partitioned.issueDrafts,
    token,
    fetcher,
  )
  const followUpOutcomes = await submitFollowUpDrafts(
    repoSlug,
    meta.prNumber,
    partitioned.replyDrafts,
    partitioned.resolveDrafts,
    token,
    fetcher,
  )
  return {
    outcomes: [
      ...partitioned.outcomes,
      ...inlineResult.outcomes,
      ...fallbackOutcomes,
      ...followUpOutcomes,
    ],
    summaryOk: inlineResult.summaryOk,
    summaryError: inlineResult.summaryError,
  }
}

/** Post a reply to an inline, file-level, issue-conversation, or PR-review-summary thread. */
export async function replyToThread(
  repo: string,
  prNumber: number,
  thread: RemoteReviewThread,
  body: string,
  token: string,
  fetcher: FetchLike = fetch,
): Promise<void> {
  const [owner, name] = requireValidRepoAndPr(repo, prNumber)
  const rootId = requirePositiveCommentId(thread.rootCommentId)
  const trimmed = body.trim()
  if (!trimmed) {
    throw new Error('Reply body cannot be empty.')
  }
  if (thread.source === 'inline' || thread.source === 'file') {
    await apiRequest(
      `${GITHUB_API}/repos/${owner}/${name}/pulls/${prNumber}/comments/${rootId}/replies`,
      { method: 'POST', body: JSON.stringify({ body: trimmed }) },
      token,
      fetcher,
    )
    return
  }

  const locMarker =
    thread.path && thread.line ? `\n${buildPreviewLocMarker(thread.path, String(thread.line))}` : ''
  await apiRequest(
    `${GITHUB_API}/repos/${owner}/${name}/issues/${prNumber}/comments`,
    {
      method: 'POST',
      body: JSON.stringify({
        body: `${trimmed}\n\n${buildPreviewReplyMarker(rootId)}${locMarker}`,
      }),
    },
    token,
    fetcher,
  )
}

/** Execute GraphQL `resolveReviewThread` or `unresolveReviewThread` and validate boolean confirmation. */
async function setGraphQlThreadResolved(
  threadId: string,
  resolved: boolean,
  token: string,
  fetcher: FetchLike,
): Promise<boolean> {
  const query = resolved ? RESOLVE_THREAD_GQL : UNRESOLVE_THREAD_GQL
  const payload = await apiRequest<{
    data?: {
      resolveReviewThread?: { thread?: { isResolved?: boolean } }
      unresolveReviewThread?: { thread?: { isResolved?: boolean } }
    }
    errors?: Array<{ message?: string }>
  }>(
    `${GITHUB_API}/graphql`,
    { method: 'POST', body: JSON.stringify({ query, variables: { threadId } }) },
    token,
    fetcher,
  )
  if (payload.errors?.length) {
    const combined = payload.errors.map((e) => e.message ?? '').join('; ')
    throw new Error(formatGitHubPermissionError(combined, 'graphql_resolve'))
  }
  const threadState = resolved
    ? payload.data?.resolveReviewThread?.thread?.isResolved
    : payload.data?.unresolveReviewThread?.thread?.isResolved
  if (typeof threadState !== 'boolean') {
    throw new Error('GitHub GraphQL response omitted updated thread resolution state.')
  }
  return threadState
}

/** Post a durable `apex-preview-state` fallback comment when direct root-body marker edits cannot resolve cleanly. */
async function postPreviewStateOverride(
  owner: string,
  name: string,
  prNumber: number,
  rootCommentId: number,
  resolved: boolean,
  token: string,
  fetcher: FetchLike,
): Promise<void> {
  await apiRequest(
    `${GITHUB_API}/repos/${owner}/${name}/issues/${prNumber}/comments`,
    {
      method: 'POST',
      body: JSON.stringify({ body: buildPreviewStateMarker(rootCommentId, resolved) }),
    },
    token,
    fetcher,
  )
}

/** Attempt an author-owned `PATCH` or `PUT` resolved-marker edit, returning `false` only on `403`/`404`. */
async function tryUpdateResolvedRootMarker(
  url: string,
  method: 'PATCH' | 'PUT',
  rawRootBody: string,
  resolved: boolean,
  token: string,
  fetcher: FetchLike,
): Promise<boolean> {
  try {
    await apiRequest(
      url,
      { method, body: JSON.stringify({ body: toggleResolvedMarker(rawRootBody, resolved) }) },
      token,
      fetcher,
    )
    return true
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err)
    if (!EDIT_FORBIDDEN_OR_MISSING_RE.test(msg)) throw err
    return false
  }
}

/** Resolve or reopen a GraphQL, issue-conversation, or PR-review thread and return the new state. */
export async function setThreadResolved(
  repo: string,
  prNumber: number,
  thread: RemoteReviewThread,
  resolved: boolean,
  token: string,
  fetcher: FetchLike = fetch,
): Promise<boolean> {
  const [owner, name] = requireValidRepoAndPr(repo, prNumber)
  if (thread.source === 'inline' || thread.source === 'file') {
    if (!thread.id.trim()) {
      throw new Error('Thread ID cannot be empty for GraphQL thread resolution.')
    }
    return setGraphQlThreadResolved(thread.id, resolved, token, fetcher)
  }
  const rootId = requirePositiveCommentId(thread.rootCommentId)

  if (thread.source === 'issue' && thread.rawRootBody !== undefined) {
    const updated = await tryUpdateResolvedRootMarker(
      `${GITHUB_API}/repos/${owner}/${name}/issues/comments/${rootId}`,
      'PATCH',
      thread.rawRootBody,
      resolved,
      token,
      fetcher,
    )
    // Even after a successful root edit, emit a fresh state comment when an earlier override exists so timestamps supersede it.
    if (updated && !thread.hasStateOverride) return resolved
  }

  if (thread.source === 'review' && thread.rawRootBody !== undefined) {
    const updated = await tryUpdateResolvedRootMarker(
      `${GITHUB_API}/repos/${owner}/${name}/pulls/${prNumber}/reviews/${rootId}`,
      'PUT',
      thread.rawRootBody,
      resolved,
      token,
      fetcher,
    )
    // Review PUT responses lack an updated_at override check; supersede any prior state marker deterministically.
    if (updated && !thread.hasStateOverride) return resolved
  }

  await postPreviewStateOverride(owner, name, prNumber, rootId, resolved, token, fetcher)
  return resolved
}
