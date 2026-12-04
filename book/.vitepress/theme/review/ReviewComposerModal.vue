<!--
  Purpose: Modal dialog for drafting a new inline, file-level, or top-level PR review comment.
  Usage: Mounted in `PrReviewOverlay.vue` when `composerTarget` is non-null.
  Invariants: Preserves keyboard `Cmd/Ctrl+Enter` staging shortcut, quote preview box, and API routing badge.
-->
<script setup lang="ts">
import { formatLineLabel, modeBadgeLabel } from './overlayHelpers'
import type { CommentTarget } from './types'

defineProps<{
  target: CommentTarget | null
  modelValue: string
  prNumber: number
  error: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
  close: []
  submit: []
}>()

/** Forward textarea edits cleanly upward without mutating props in place. */
function onBodyInput(event: Event): void {
  const el = event.target as HTMLTextAreaElement
  emit('update:modelValue', el.value)
}
</script>

<template>
  <div
    v-if="target"
    class="apex-review-ui apex-modal-backdrop"
    @click.self="emit('close')"
    @wheel.self.prevent
    @touchmove.self.prevent
  >
    <div class="apex-modal-card" role="dialog" aria-label="Draft PR comment">
      <div class="apex-meta-row">
        <span class="apex-mono-path">
          {{ target.path ? `${target.path}:${formatLineLabel(target.startLine, target.endLine)}` : `PR #${prNumber}` }}
        </span>
        <span
          class="apex-mode-badge"
          :class="{ 'is-warn': target.mode !== 'inline' && Boolean(target.path) }"
        >
          {{ !target.path ? 'Top-level PR comment' : modeBadgeLabel(target.mode) }}
        </span>
      </div>

      <blockquote v-if="target.quote" class="apex-quote-box">
        {{ target.quote }}
      </blockquote>

      <textarea
        :value="modelValue"
        rows="4"
        class="apex-textarea"
        :placeholder="target.path ? 'Write your inline review comment...' : 'Write a top-level PR comment...'"
        @input="onBodyInput"
        @keydown.meta.enter.prevent="emit('submit')"
        @keydown.ctrl.enter.prevent="emit('submit')"
      />

      <div v-if="error" class="apex-error-banner">{{ error }}</div>

      <div style="display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 8px">
        <button type="button" class="apex-rev-btn" @click="emit('close')">
          Cancel
        </button>
        <button
          type="button"
          class="apex-rev-btn is-primary"
          @click="emit('submit')"
        >
          Add
        </button>
      </div>
    </div>
  </div>
</template>
