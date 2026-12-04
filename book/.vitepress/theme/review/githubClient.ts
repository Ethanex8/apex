/**
 * Purpose: Thin public facade re-exporting GitHub transport, marker codec, thread fetching, and review submission entrypoints.
 * Usage: Imported by `useReviewAuth.ts`, `useReviewDrafts.ts`, `PrReviewOverlay.vue`, and `githubClient.test.mts`.
 * Invariants: Zero implementation logic lives here; every exported function preserves its exact runtime contract across submodules.
 */

export {
  fetchPaginatedRest,
  fetchPrHeadInfo,
  formatGitHubPermissionError,
  verifyGitHubToken,
  type FetchLike,
  type GitHubErrorContext,
} from './githubHttp.ts'
export {
  formatMarkdownBundle,
  formatPreviewLocationBody,
  parseAgentAttribution,
  parsePreviewLocationMarker,
} from './markerCodec.ts'
export { fetchPrThreads } from './threadFetcher.ts'
export {
  replyToThread,
  setThreadResolved,
  submitBatchedReview,
} from './reviewSubmitter.ts'
