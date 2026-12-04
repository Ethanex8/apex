<!--
  Purpose: Shared thread message history and staged reply list rendered inside both the floating thread modal and slide-over drawer.
  Usage: Imported by `ReviewThreadModal.vue` and `ReviewDrawerPanel.vue`.
  Invariants: Older messages collapse cleanly by default while the newest message stays expanded; jump clicks ignore nested buttons and selections.
-->
<script setup lang="ts">
import { summarizeComment } from './overlayHelpers'
import { formatShortDate } from './reviewPresentation'
import { isJumpableThreadPath } from './sourceMapper'
import type { DraftComment, RemoteReviewThread } from './types'

const props = withDefaults(
  defineProps<{
    thread: RemoteReviewThread
    queuedReplies: DraftComment[]
    expandedCommentKeys: Set<string>
    compactBody?: boolean
  }>(),
  { compactBody: false },
)

const emit = defineEmits<{
  toggleExpand: [threadId: string, commentId: number]
  removeDraft: [draftId: string]
  cardClick: [event: MouseEvent, repoPath: string, line: number | null]
}>()

/** Return true when `commentId` (newest entry or explicitly toggled open) is expanded. */
function isCommentExpanded(commentId: number, idx: number, total: number): boolean {
  if (idx >= total - 1) return true
  return props.expandedCommentKeys.has(`${props.thread.id}:${commentId}`)
}
</script>

<template>
  <template v-for="(msg, mIdx) in thread.comments" :key="msg.id">
    <button
      v-if="!isCommentExpanded(msg.id, mIdx, thread.comments.length)"
      type="button"
      class="apex-collapsed-msg"
      @click="emit('toggleExpand', thread.id, msg.id)"
    >
      <span>▸</span>
      <span :class="{ 'apex-agent-badge': msg.isAgent }" :style="msg.isAgent ? undefined : { fontWeight: 700 }" :title="msg.isAgent ? `Posted via @${msg.author}` : undefined">
        {{ msg.isAgent ? '🤖 Antigravity' : `@${msg.author}` }}
      </span>
      <span class="apex-collapsed-snippet">{{ summarizeComment(msg) }}</span>
    </button>
    <div
      v-else
      class="apex-expanded-msg"
      :class="{ 'is-jumpable': isJumpableThreadPath(thread.path) }"
      :title="isJumpableThreadPath(thread.path) ? `Click to go to ${thread.path}${thread.line ? `:L${thread.line}` : ''}` : undefined"
      @click="emit('cardClick', $event, thread.path, thread.line)"
    >
      <div class="apex-meta-row">
        <span :class="{ 'apex-agent-badge': msg.isAgent }" :style="msg.isAgent ? undefined : { fontWeight: 700 }" :title="msg.isAgent ? `Posted via @${msg.author}` : undefined">
          {{ msg.isAgent ? '🤖 Antigravity' : `@${msg.author}` }}
        </span>
        <div :style="{ display: 'flex', gap: compactBody ? '6px' : '8px', alignItems: 'center' }">
          <span>{{ formatShortDate(msg.createdAt) }}</span>
          <button
            v-if="mIdx < thread.comments.length - 1"
            type="button"
            class="apex-rev-btn"
            style="padding: 1px 6px; font-size: 11px"
            @click="emit('toggleExpand', thread.id, msg.id)"
          >
            Collapse
          </button>
        </div>
      </div>
      <div class="apex-msg-body" :class="{ 'is-compact': compactBody }">
        {{ msg.body }}
      </div>
    </div>
  </template>

  <div
    v-for="qr in queuedReplies"
    :key="qr.id"
    class="apex-expanded-msg"
    style="border-style: dashed; border-color: var(--vp-c-brand-1)"
  >
    <div class="apex-meta-row">
      <strong>Staged reply draft</strong>
      <button
        type="button"
        class="apex-rev-btn"
        style="padding: 1px 6px; font-size: 11px"
        @click="emit('removeDraft', qr.id)"
      >
        Remove
      </button>
    </div>
    <div class="apex-msg-body" :class="{ 'is-compact': compactBody }">
      {{ qr.body }}
    </div>
  </div>
</template>
