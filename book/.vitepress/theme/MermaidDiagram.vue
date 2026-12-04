<script lang="ts">
let nextDiagramSeq = 0
let renderQueue: Promise<void> = Promise.resolve()
</script>

<script setup lang="ts">
/**
 * Purpose: Client-only Mermaid diagram renderer reacting to dark/light theme toggles and prop changes.
 * Usage: Emitted by `lineTransclusionPlugin` for ```mermaid fenced blocks as `<MermaidDiagram code="..." />`.
 * Invariants: Module-level `nextDiagramSeq` and `renderQueue` prevent ID collisions and concurrent global-state races across multiple diagrams on one page.
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useData } from 'vitepress'

const MERMAID_FONT_FAMILY =
  'Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'

const props = defineProps<{
  code: string
}>()

const { isDark } = useData()
const isHtmlDark = ref(false)
const effectiveDark = computed(() => isDark.value || isHtmlDark.value)
const svgHtml = ref<string>('')
const errorMsg = ref<string>('')
let classObserver: MutationObserver | null = null
let activeRenderSeq = 0
let isUnmounted = false

/** Lazy-load Mermaid on client, apply active theme variables, and render SVG safely with module-level queue + sequence cancellation. */
function renderChart(): void {
  if (typeof window === 'undefined' || isUnmounted) return
  const renderSeq = ++activeRenderSeq
  const dark = effectiveDark.value
  const codeSnapshot = props.code
  renderQueue = renderQueue
    .catch(() => undefined)
    .then(async () => {
      if (isUnmounted || renderSeq !== activeRenderSeq) return
      try {
        // Lazy-load Mermaid on the client only so SSR/Node test imports remain lightweight.
        const mermaidMod = await import('mermaid')
        if (isUnmounted || renderSeq !== activeRenderSeq) return
        const mermaid = mermaidMod.default
        mermaid.initialize({
          startOnLoad: false,
          theme: dark ? 'dark' : 'neutral',
          securityLevel: 'strict',
          fontFamily: MERMAID_FONT_FAMILY,
          themeVariables: {
            fontSize: '14px',
            fontFamily: MERMAID_FONT_FAMILY,
          },
          flowchart: {
            useMaxWidth: true,
            htmlLabels: true,
            padding: 18,
            nodeSpacing: 32,
            rankSpacing: 38,
          },
          sequence: {
            useMaxWidth: true,
            diagramMarginX: 12,
            diagramMarginY: 10,
            actorMargin: 28,
            width: 125,
            boxMargin: 6,
            noteMargin: 6,
            messageMargin: 26,
          },
        })
        const decoded = decodeURIComponent(codeSnapshot)
        const id = `mermaid-${++nextDiagramSeq}`
        const { svg } = await mermaid.render(id, decoded)
        if (isUnmounted || renderSeq !== activeRenderSeq) return
        svgHtml.value = svg
        errorMsg.value = ''
      } catch (err) {
        if (isUnmounted || renderSeq !== activeRenderSeq) return
        errorMsg.value = err instanceof Error ? err.message : String(err)
      }
    })
}

onMounted(() => {
  isHtmlDark.value = document.documentElement.classList.contains('dark')
  classObserver = new MutationObserver(() => {
    isHtmlDark.value = document.documentElement.classList.contains('dark')
  })
  classObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
  renderChart()
})

onBeforeUnmount(() => {
  isUnmounted = true
  classObserver?.disconnect()
  classObserver = null
})

watch([effectiveDark, () => props.code], () => {
  renderChart()
})
</script>

<template>
  <div class="mermaid-book-figure">
    <div v-if="errorMsg" class="mermaid-error">{{ errorMsg }}</div>
    <div v-else class="mermaid-svg-wrap" v-html="svgHtml"></div>
  </div>
</template>
