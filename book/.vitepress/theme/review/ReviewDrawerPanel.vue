<!--
  Purpose: Slide-over PR review drawer managing pending drafts, filtered remote threads, and GitHub review submission.
  Usage: Mounted inside `<Teleport to="body">` in `PrReviewOverlay.vue`.
  Invariants: Preserves staged draft editing, scope toggling (`page` / `all`), inline thread replies, and `ReviewSetupView` settings switch.
-->
<script setup lang="ts">
import ReviewSetupView from './ReviewSetupView.vue'
import ReviewThreadCommentList from './ReviewThreadCommentList.vue'
import {
  draftModePresentation,
  draftPathButtonLabel,
  draftPrScopeLabel,
  resolveActionButtonLabel,
  shortSha,
} from './reviewPresentation'
import { isJumpableThreadPath } from './sourceMapper'
import type {
  AuthState,
  DraftComment,
  PrReviewMeta,
  RemoteReviewThread,
} from './types'

const TOKEN_ERROR_RE = /personal access token|403|401/i

defineProps<{
  open: boolean
  view: 'main' | 'setup'
  meta: PrReviewMeta
  auth: AuthState
  tokenInput: string
  persistLocalToggle: boolean
  authBusy: boolean
  authError: string
  showGutter: boolean
  isPreviewStale: boolean
  remoteHeadSha: string
  submitNotice: string
  submitError: string
  submitBatchSummary: string
  submitBusy: boolean
  drafts: DraftComment[]
  threads: RemoteReviewThread[]
  totalOpenThreadCount: number
  showResolved: boolean
  threadsLoading: boolean
  threadScope: 'page' | 'all'
  threadsError: string
  inlineReplyThreadId: string | null
  inlineReplyBody: string
  expandedCommentKeys: Set<string>
  queuedRepliesFor: (threadId: string) => DraftComment[]
  queuedResolveFor: (threadId: string) => DraftComment | undefined
  effectiveThreadResolved: (thread: RemoteReviewThread) => boolean
  threadStatusLabel: (thread: RemoteReviewThread, showOutdated?: boolean) => string
}>()

const emit = defineEmits<{
  close: []
  'update:view': [view: 'main' | 'setup']
  'update:tokenInput': [value: string]
  'update:persistLocalToggle': [value: boolean]
  'update:showGutter': [value: boolean]
  'update:showResolved': [value: boolean]
  'update:threadScope': [scope: 'page' | 'all']
  'update:inlineReplyThreadId': [threadId: string | null]
  'update:inlineReplyBody': [value: string]
  'update:draftBody': [draftId: string, body: string]
  connect: []
  forget: []
  reloadPage: []
  openTopLevelComposer: []
  removeDraft: [draftId: string]
  refreshThreads: []
  jump: [repoPath: string, line: number | null]
  cardClick: [event: MouseEvent, repoPath: string, line: number | null]
  toggleExpand: [threadId: string, commentId: number]
  stageInlineReply: [thread: RemoteReviewThread]
  toggleResolve: [thread: RemoteReviewThread]
  submitReview: []
}>()

/** Forward draft body textarea edits upward keyed by `draftId`. */
function onDraftBodyInput(draftId: string, event: Event): void {
  const el = event.target as HTMLTextAreaElement
  emit('update:draftBody', draftId, el.value)
}

/** Forward inline reply textarea edits upward cleanly. */
function onInlineReplyInput(event: Event): void {
  const el = event.target as HTMLTextAreaElement
  emit('update:inlineReplyBody', el.value)
}

/** Forward `Resolved` checkbox filter toggles upward cleanly. */
function onShowResolvedChange(event: Event): void {
  const el = event.target as HTMLInputElement
  emit('update:showResolved', el.checked)
}
</script>

<template>
  <div
    v-if="open"
    class="apex-review-ui apex-drawer-backdrop"
    @click.self="emit('close')"
    @wheel.self.prevent
    @touchmove.self.prevent
  >
    <aside class="apex-drawer-panel" aria-label="PR Inline Review Drawer">
      <div class="apex-drawer-header">
        <div>
          <strong>Review</strong>
          <div class="apex-mono-path" style="color: var(--vp-c-text-2)">
            PR #{{ meta.prNumber }} · {{ shortSha(meta.headSha) }}
          </div>
        </div>
        <div style="display: flex; gap: 6px">
          <button
            type="button"
            class="apex-rev-btn"
            :class="{ 'is-active': view === 'setup' }"
            :title="auth.login ? `GitHub token & settings (connected as @${auth.login})` : 'GitHub token & review settings'"
            @click="emit('update:view', view === 'setup' ? 'main' : 'setup')"
          >
            {{ view === 'setup' ? '← Review' : 'Settings' }}
          </button>
          <a
            :href="meta.prUrl"
            target="_blank"
            rel="noreferrer"
            class="apex-rev-btn"
            style="text-decoration: none"
          >
            PR ↗
          </a>
          <button type="button" class="apex-rev-btn" @click="emit('close')">
            ✕
          </button>
        </div>
      </div>

      <template v-if="view === 'main'">
        <div class="apex-drawer-body">
          <div
            v-if="isPreviewStale"
            class="apex-status-banner"
            style="display: flex; align-items: center; justify-content: space-between; gap: 8px"
          >
            <span>
              PR updated to <code>{{ shortSha(remoteHeadSha) }}</code> (this preview is
              <code>{{ shortSha(meta.headSha) }}</code>). Reload once deploy completes; drafts stay saved.
            </span>
            <button type="button" class="apex-rev-btn" @click="emit('reloadPage')">
              Reload
            </button>
          </div>
          <div v-if="submitNotice" class="apex-status-banner">{{ submitNotice }}</div>
          <div v-if="submitError" class="apex-error-banner" style="display: flex; flex-direction: column; gap: 6px; align-items: flex-start">
            <span>{{ submitError }}</span>
            <button
              v-if="TOKEN_ERROR_RE.test(submitError)"
              type="button"
              class="apex-rev-btn"
              @click="emit('update:view', 'setup')"
            >
              Open Token Settings
            </button>
          </div>

          <div class="apex-section-heading">
            <span>Pending Drafts ({{ drafts.length }})</span>
            <button
              type="button"
              class="apex-rev-btn"
              style="text-transform: none; letter-spacing: 0; font-weight: 500"
              @click="emit('openTopLevelComposer')"
            >
              + PR Comment
            </button>
          </div>

          <div v-if="drafts.length === 0" class="apex-card">
            <div style="font-size: 13px; color: var(--vp-c-text-2)">
              Highlight any sentence, click <strong>+</strong> beside any block, or use <strong>+ PR Comment</strong> to queue drafts.
            </div>
          </div>

          <div v-for="d in drafts" :key="d.id" class="apex-card">
            <div class="apex-meta-row">
              <button
                v-if="isJumpableThreadPath(d.path)"
                type="button"
                class="apex-rev-btn"
                @click="emit('jump', d.path, d.startLine)"
              >
                {{ draftPathButtonLabel(d) }}
              </button>
              <span v-else class="apex-mono-path">
                {{ draftPrScopeLabel(d, meta.prNumber) }}
              </span>
              <button type="button" class="apex-rev-btn" @click="emit('removeDraft', d.id)">
                Delete
              </button>
            </div>
            <blockquote
              v-if="d.quote"
              class="apex-quote-box"
              :class="{ 'is-jumpable': isJumpableThreadPath(d.path) }"
              :title="isJumpableThreadPath(d.path) ? `Click to go to ${d.path}:L${d.startLine}` : undefined"
              @click="emit('cardClick', $event, d.path, d.startLine)"
            >
              {{ d.quote }}
            </blockquote>
            <textarea
              v-if="d.kind !== 'resolve'"
              :value="d.body"
              rows="2"
              class="apex-textarea"
              @input="onDraftBodyInput(d.id, $event)"
            />
            <span
              class="apex-mode-badge"
              :class="{
                'is-ok': draftModePresentation(d).isOk,
                'is-warn': draftModePresentation(d).isWarn,
              }"
            >
              {{ draftModePresentation(d).label }}
            </span>
          </div>

          <div class="apex-section-heading" style="margin-top: 8px">
            <span>PR Threads ({{ totalOpenThreadCount }} open)</span>
            <div style="display: flex; gap: 6px; align-items: center; text-transform: none; letter-spacing: 0">
              <label style="font-size: 12px; font-weight: 500; display: flex; align-items: center; gap: 4px; cursor: pointer">
                <input :checked="showResolved" type="checkbox" @change="onShowResolvedChange" />
                Resolved
              </label>
              <button type="button" class="apex-rev-btn" :disabled="threadsLoading" @click="emit('refreshThreads')">
                {{ threadsLoading ? '…' : 'Refresh' }}
              </button>
            </div>
          </div>

          <div style="display: flex; gap: 6px">
            <button
              type="button"
              class="apex-rev-btn"
              :class="{ 'is-active': threadScope === 'page' }"
              @click="emit('update:threadScope', 'page')"
            >
              This page
            </button>
            <button
              type="button"
              class="apex-rev-btn"
              :class="{ 'is-active': threadScope === 'all' }"
              @click="emit('update:threadScope', 'all')"
            >
              All PR files
            </button>
          </div>

          <div v-if="threadsError" class="apex-error-banner">{{ threadsError }}</div>

          <div v-if="threads.length === 0" class="apex-card">
            <div style="font-size: 13px; color: var(--vp-c-text-2)">
              No matching PR threads.
            </div>
          </div>

          <div v-for="t in threads" :key="t.id" class="apex-card">
            <div class="apex-meta-row">
              <button
                v-if="isJumpableThreadPath(t.path)"
                type="button"
                class="apex-rev-btn"
                @click="emit('jump', t.path, t.line)"
              >
                {{ t.path.split('/').pop() }}<template v-if="t.line">:L{{ t.line }}</template>
              </button>
              <span v-else class="apex-mono-path">
                {{ t.path || `PR #${meta.prNumber}` }}
              </span>
              <span class="apex-mode-badge" :class="effectiveThreadResolved(t) ? 'is-ok' : 'is-warn'">
                {{ threadStatusLabel(t) }}
              </span>
            </div>

            <ReviewThreadCommentList
              :thread="t"
              :queued-replies="queuedRepliesFor(t.id)"
              :expanded-comment-keys="expandedCommentKeys"
              :compact-body="true"
              @toggle-expand="(tid, cid) => emit('toggleExpand', tid, cid)"
              @remove-draft="(id) => emit('removeDraft', id)"
              @card-click="(ev, p, l) => emit('cardClick', ev, p, l)"
            />

            <div v-if="inlineReplyThreadId === t.id" style="display: flex; flex-direction: column; gap: 6px">
              <textarea
                :value="inlineReplyBody"
                rows="2"
                class="apex-textarea"
                placeholder="Stage a reply draft..."
                @input="onInlineReplyInput"
                @keydown.meta.enter.prevent="emit('stageInlineReply', t)"
                @keydown.ctrl.enter.prevent="emit('stageInlineReply', t)"
              />
              <div style="display: flex; justify-content: flex-end; gap: 6px">
                <button
                  type="button"
                  class="apex-rev-btn"
                  @click="emit('update:inlineReplyThreadId', null); emit('update:inlineReplyBody', '')"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  class="apex-rev-btn is-primary"
                  :disabled="!inlineReplyBody.trim()"
                  @click="emit('stageInlineReply', t)"
                >
                  Add Reply
                </button>
              </div>
            </div>

            <div class="apex-meta-row">
              <span>{{ t.comments.length }} comment(s)</span>
              <div style="display: flex; gap: 6px">
                <button
                  v-if="inlineReplyThreadId !== t.id"
                  type="button"
                  class="apex-rev-btn"
                  @click="emit('update:inlineReplyThreadId', t.id); emit('update:inlineReplyBody', '')"
                >
                  Reply
                </button>
                <button
                  v-if="t.canResolve"
                  type="button"
                  class="apex-rev-btn"
                  @click="emit('toggleResolve', t)"
                >
                  {{ resolveActionButtonLabel(t.isResolved, Boolean(queuedResolveFor(t.id)), true) }}
                </button>
              </div>
            </div>
          </div>
        </div>

        <div class="apex-drawer-footer">
          <div v-if="submitBatchSummary" class="apex-batch-summary">{{ submitBatchSummary }}</div>
          <div style="display: flex; gap: 8px; justify-content: flex-end">
            <button
              type="button"
              class="apex-rev-btn is-primary"
              :disabled="submitBusy || (Boolean(auth.token) && drafts.length === 0)"
              @click="emit('submitReview')"
            >
              {{ submitBusy ? 'Submitting…' : auth.token ? (drafts.length > 0 ? `Submit (${drafts.length})` : 'Submit') : 'Connect & Submit' }}
            </button>
          </div>
        </div>
      </template>

      <ReviewSetupView
        v-else
        :repo="meta.repo"
        :auth="auth"
        :token-input="tokenInput"
        :persist-local-toggle="persistLocalToggle"
        :auth-busy="authBusy"
        :auth-error="authError"
        :show-gutter="showGutter"
        @update:token-input="(v) => emit('update:tokenInput', v)"
        @update:persist-local-toggle="(v) => emit('update:persistLocalToggle', v)"
        @update:show-gutter="(v) => emit('update:showGutter', v)"
        @connect="emit('connect')"
        @forget="emit('forget')"
      />
    </aside>
  </div>
</template>
