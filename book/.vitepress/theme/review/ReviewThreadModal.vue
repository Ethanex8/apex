<!--
  Purpose: Floating thread reader dialog showing thread context, message history, upstream GitHub diff link, reply box, and resolve toggle.
  Usage: Mounted in `PrReviewOverlay.vue` when `activeThread` is selected from a margin thread chip.
  Invariants: Preserves `Go to <file>` jump button, GitHub PR diff external link, and staged reply/resolve draft actions.
-->
<script setup lang="ts">
import ReviewThreadCommentList from './ReviewThreadCommentList.vue'
import { resolveActionButtonLabel } from './reviewPresentation'
import { isJumpableThreadPath } from './sourceMapper'
import type { DraftComment, RemoteReviewThread } from './types'

defineProps<{
  thread: RemoteReviewThread | null
  diffUrl: string
  resolved: boolean
  statusLabel: string
  hasQueuedResolve: boolean
  queuedReplies: DraftComment[]
  expandedCommentKeys: Set<string>
  replyBody: string
  actionError: string
}>()

const emit = defineEmits<{
  close: []
  jump: [repoPath: string, line: number | null]
  toggleExpand: [threadId: string, commentId: number]
  removeDraft: [draftId: string]
  cardClick: [event: MouseEvent, repoPath: string, line: number | null]
  'update:replyBody': [value: string]
  stageReply: []
  toggleResolve: [thread: RemoteReviewThread]
}>()

/** Forward reply textarea updates upward cleanly without mutating props. */
function onReplyInput(event: Event): void {
  const el = event.target as HTMLTextAreaElement
  emit('update:replyBody', el.value)
}
</script>

<template>
  <div
    v-if="thread"
    class="apex-review-ui apex-modal-backdrop"
    @click.self="emit('close')"
    @wheel.self.prevent
    @touchmove.self.prevent
  >
    <div class="apex-modal-card" role="dialog" aria-label="PR Review Thread">
      <div class="apex-meta-row">
        <button
          v-if="isJumpableThreadPath(thread.path)"
          type="button"
          class="apex-rev-btn"
          :title="`Jump to ${thread.path}${thread.line ? `:L${thread.line}` : ''}`"
          @click="emit('jump', thread.path, thread.line)"
        >
          Go to {{ thread.path.split('/').pop() }}<template v-if="thread.line">:L{{ thread.line }}</template>
        </button>
        <span v-else class="apex-mono-path">
          {{ thread.path }}<template v-if="thread.line">:L{{ thread.line }}</template>
        </span>
        <div style="display: flex; gap: 6px; align-items: center">
          <span
            class="apex-mode-badge"
            :class="resolved ? 'is-ok' : 'is-warn'"
          >
            {{ statusLabel }}
          </span>
          <a
            v-if="diffUrl"
            :href="diffUrl"
            target="_blank"
            rel="noreferrer"
            class="apex-rev-btn"
            style="text-decoration: none"
          >
            GitHub ↗
          </a>
        </div>
      </div>

      <ReviewThreadCommentList
        :thread="thread"
        :queued-replies="queuedReplies"
        :expanded-comment-keys="expandedCommentKeys"
        @toggle-expand="(tid, cid) => emit('toggleExpand', tid, cid)"
        @remove-draft="(id) => emit('removeDraft', id)"
        @card-click="(ev, p, l) => emit('cardClick', ev, p, l)"
      />

      <div v-if="actionError" class="apex-error-banner">{{ actionError }}</div>

      <textarea
        :value="replyBody"
        rows="3"
        class="apex-textarea"
        placeholder="Stage a reply draft on this thread..."
        @input="onReplyInput"
        @keydown.meta.enter.prevent="emit('stageReply')"
        @keydown.ctrl.enter.prevent="emit('stageReply')"
      />
      <div style="display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px">
        <button
          v-if="thread.canResolve"
          type="button"
          class="apex-rev-btn"
          @click="emit('toggleResolve', thread)"
        >
          {{ resolveActionButtonLabel(thread.isResolved, hasQueuedResolve) }}
        </button>
        <span v-else />
        <div style="display: flex; gap: 8px">
          <button type="button" class="apex-rev-btn" @click="emit('close')">
            Close
          </button>
          <button
            type="button"
            class="apex-rev-btn is-primary"
            :disabled="!replyBody.trim()"
            @click="emit('stageReply')"
          >
            Add Reply
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
