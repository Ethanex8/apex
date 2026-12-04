<!--
  Purpose: Render added-diff margin gutter bars, per-block `+` comment triggers, floating thread chips, and text-selection pills.
  Usage: Mounted inside `<Teleport to="body">` in `PrReviewOverlay.vue`.
  Invariants: Preserves exact `.apex-review-ui` selectors and CSS classes from `review.css` without owning observer or storage side effects.
-->
<script setup lang="ts">
import { formatLineLabel } from './overlayHelpers'
import type {
  BlockAddButton,
  GutterMark,
  ThreadMarkerGroup,
} from './useReviewDocSync'
import type { CommentTarget, RemoteReviewThread } from './types'

defineProps<{
  gutterMarks: GutterMark[]
  blockAddButtons: BlockAddButton[]
  threadMarkers: ThreadMarkerGroup[]
  selectionTarget: CommentTarget | null
  selectionRect: { x: number; y: number } | null
  isMobile: boolean
}>()

const emit = defineEmits<{
  openBlock: [el: HTMLElement]
  openThread: [thread: RemoteReviewThread]
  openComposer: [target: CommentTarget]
  dismissSelection: []
}>()
</script>

<template>
  <div class="apex-review-ui apex-doc-markers" aria-hidden="false">
    <div
      v-for="g in gutterMarks"
      :key="g.key"
      class="apex-gutter-bar"
      :style="{ top: `${g.top}px`, left: `${g.left}px`, height: `${g.height}px` }"
      title="Modified in this PR"
    />

    <button
      v-for="btn in blockAddButtons"
      :key="btn.key"
      type="button"
      class="apex-block-add-btn"
      :style="{ top: `${btn.top}px`, left: `${btn.left}px` }"
      :data-src-btn-line="btn.line"
      :title="`Add comment at L${btn.line}`"
      :aria-label="`Add comment at line ${btn.line}`"
      @click="emit('openBlock', btn.el)"
    >
      +
    </button>

    <button
      v-for="tm in threadMarkers"
      :key="tm.key"
      type="button"
      class="apex-thread-chip"
      :class="{ 'is-resolved': tm.allResolved }"
      :style="{ top: `${tm.top}px`, left: `${tm.left}px` }"
      @click="emit('openThread', tm.threads[0])"
    >
      <span>{{ tm.allResolved ? '✓' : '💬' }}</span>
      <span>{{ tm.threads.length }}</span>
      <span v-if="tm.line">· L{{ tm.line }}</span>
    </button>
  </div>

  <button
    v-if="selectionTarget && selectionRect && !isMobile"
    type="button"
    class="apex-review-ui apex-selection-pill"
    :style="{ left: `${selectionRect.x}px`, top: `${selectionRect.y}px` }"
    @mousedown.prevent
    @click="emit('openComposer', selectionTarget)"
  >
    💬 Comment ({{ formatLineLabel(selectionTarget.startLine, selectionTarget.endLine) }})
  </button>

  <div
    v-if="selectionTarget && isMobile"
    class="apex-review-ui apex-mobile-selection-bar"
  >
    <span class="apex-mono-path">
      {{ formatLineLabel(selectionTarget.startLine, selectionTarget.endLine) }} · {{ selectionTarget.blockKind }}
    </span>
    <div style="display: flex; gap: 6px">
      <button
        type="button"
        class="apex-rev-btn"
        @click="emit('dismissSelection')"
      >
        Dismiss
      </button>
      <button
        type="button"
        class="apex-rev-btn is-primary"
        @click="emit('openComposer', selectionTarget)"
      >
        Comment
      </button>
    </div>
  </div>
</template>
