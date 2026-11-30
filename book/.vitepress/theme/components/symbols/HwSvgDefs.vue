<!-- Shared SVG arrowhead <defs> using unique per-widget prefixes and semantic CSS tokens. -->
<script setup lang="ts">
withDefaults(
  defineProps<{
    prefix: string
  }>(),
  {},
)
</script>

<template>
  <defs>
    <marker
      :id="`${prefix}-arrow-active`"
      viewBox="0 0 10 10"
      refX="8.5"
      refY="5"
      markerWidth="5.5"
      markerHeight="5.5"
      orient="auto-start-reverse"
    >
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="var(--hw-sig-active)" />
    </marker>
    <marker
      :id="`${prefix}-arrow-a`"
      viewBox="0 0 10 10"
      refX="8.5"
      refY="5"
      markerWidth="5.5"
      markerHeight="5.5"
      orient="auto-start-reverse"
    >
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="var(--hw-sig-a)" />
    </marker>
    <marker
      :id="`${prefix}-arrow-b`"
      viewBox="0 0 10 10"
      refX="8.5"
      refY="5"
      markerWidth="5.5"
      markerHeight="5.5"
      orient="auto-start-reverse"
    >
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="var(--hw-sig-b)" />
    </marker>
    <marker
      :id="`${prefix}-arrow-ctrl`"
      viewBox="0 0 10 10"
      refX="8.5"
      refY="5"
      markerWidth="5.5"
      markerHeight="5.5"
      orient="auto-start-reverse"
    >
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="var(--hw-sig-ctrl)" />
    </marker>
    <marker
      :id="`${prefix}-arrow-critical`"
      viewBox="0 0 10 10"
      refX="8.5"
      refY="5"
      markerWidth="5.5"
      markerHeight="5.5"
      orient="auto-start-reverse"
    >
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="var(--hw-sig-critical)" />
    </marker>
    <marker
      :id="`${prefix}-arrow-state`"
      viewBox="0 0 10 10"
      refX="8.5"
      refY="5"
      markerWidth="5.5"
      markerHeight="5.5"
      orient="auto-start-reverse"
    >
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="var(--hw-sig-state)" />
    </marker>
    <marker
      :id="`${prefix}-arrow-muted`"
      viewBox="0 0 10 10"
      refX="8.5"
      refY="5"
      markerWidth="5.5"
      markerHeight="5.5"
      orient="auto-start-reverse"
    >
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="var(--vp-c-text-3)" />
    </marker>
  </defs>
</template>
