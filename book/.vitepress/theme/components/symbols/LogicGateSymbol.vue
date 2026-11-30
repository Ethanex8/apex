<!-- Shared IEEE/ANSI distinctive-shape SVG schematic primitives for logic gates and 2:1 MUX trapezoids. -->
<script setup lang="ts">
import { computed } from 'vue'

export type LogicGateKind = 'NOT' | 'AND' | 'NAND' | 'OR' | 'NOR' | 'XOR' | 'MUX2'

const props = withDefaults(
  defineProps<{
    type: LogicGateKind
    x: number
    y: number
    width?: number
    height?: number
    stroke?: string
    fill?: string
    strokeWidth?: number
    label?: string
    labelColor?: string
    inLabels?: [string, string] | []
    selectLabel?: string
    flipX?: boolean
  }>(),
  {
    width: 46,
    height: 32,
    stroke: 'var(--vp-c-brand-1)',
    fill: 'var(--vp-c-bg)',
    strokeWidth: 1.6,
    label: '',
    labelColor: '',
    inLabels: () => [],
    selectLabel: '',
    flipX: false,
  },
)

const BUBBLE_R = 3.6
const hasBubble = computed(
  () => props.type === 'NOT' || props.type === 'NAND' || props.type === 'NOR',
)
const bodyW = computed(() => (hasBubble.value ? Math.max(16, props.width - 7) : props.width))
const midY = computed(() => props.y + props.height / 2)

const bodyPath = computed(() => {
  const { x, y, height: h, type } = props
  const w = bodyW.value

  if (type === 'NOT') {
    return `M ${x} ${y} L ${x + w} ${y + h / 2} L ${x} ${y + h} Z`
  }

  if (type === 'AND' || type === 'NAND') {
    const ry = h / 2
    const rx = Math.min(ry, w * 0.56)
    const straightX = x + w - rx
    return `M ${x} ${y} L ${straightX} ${y} A ${rx} ${ry} 0 0 1 ${straightX} ${y + h} L ${x} ${y + h} Z`
  }

  if (type === 'OR' || type === 'NOR') {
    const backCurveX = x + w * 0.28
    return [
      `M ${x} ${y}`,
      `C ${x + w * 0.56} ${y} ${x + w * 0.86} ${y + h * 0.22} ${x + w} ${y + h / 2}`,
      `C ${x + w * 0.86} ${y + h * 0.78} ${x + w * 0.56} ${y + h} ${x} ${y + h}`,
      `Q ${backCurveX} ${y + h / 2} ${x} ${y}`,
      'Z',
    ].join(' ')
  }

  if (type === 'XOR') {
    const sx = x + 6
    const sw = Math.max(16, w - 6)
    const backCurveX = sx + sw * 0.28
    return [
      `M ${sx} ${y}`,
      `C ${sx + sw * 0.56} ${y} ${sx + sw * 0.86} ${y + h * 0.22} ${sx + sw} ${y + h / 2}`,
      `C ${sx + sw * 0.86} ${y + h * 0.78} ${sx + sw * 0.56} ${y + h} ${sx} ${y + h}`,
      `Q ${backCurveX} ${y + h / 2} ${sx} ${y}`,
      'Z',
    ].join(' ')
  }

  // MUX2 trapezoid
  return `M ${x} ${y} L ${x + w} ${y + h * 0.18} L ${x + w} ${y + h * 0.82} L ${x} ${y + h} Z`
})

const xorExtraArc = computed(() => {
  if (props.type !== 'XOR') return ''
  const { x, y, height: h } = props
  const sw = Math.max(16, bodyW.value - 6)
  return `M ${x} ${y} Q ${x + sw * 0.28} ${y + h / 2} ${x} ${y + h}`
})

const labelCenterX = computed(() => {
  if (props.type === 'NOT') return props.x + (props.flipX ? bodyW.value * 0.64 : bodyW.value * 0.36)
  if (props.type === 'OR' || props.type === 'NOR') return props.x + bodyW.value * 0.52
  if (props.type === 'XOR') return props.x + (props.flipX ? (bodyW.value - 6) * 0.48 : 6 + (bodyW.value - 6) * 0.52)
  return props.x + bodyW.value * 0.5
})

const shapeTransform = computed(() =>
  props.flipX ? `translate(${2 * props.x + props.width}, 0) scale(-1, 1)` : undefined,
)
</script>

<template>
  <g :data-gate-type="type">
    <g :transform="shapeTransform">
      <path
        v-if="xorExtraArc"
        :d="xorExtraArc"
        fill="none"
        :stroke="stroke"
        :stroke-width="strokeWidth"
        stroke-linecap="round"
      />
      <path
        :d="bodyPath"
        :fill="fill"
        :stroke="stroke"
        :stroke-width="strokeWidth"
        stroke-linejoin="round"
      />
      <circle
        v-if="hasBubble"
        :cx="x + bodyW + BUBBLE_R"
        :cy="midY"
        :r="BUBBLE_R"
        fill="var(--vp-c-bg)"
        :stroke="stroke"
        :stroke-width="strokeWidth"
      />
    </g>

    <!-- Optional input pin tags (e.g., 0 / 1 on MUX2) -->
    <template v-if="inLabels.length === 2">
      <text
        :x="flipX ? x + width - 6 : x + 6"
        :y="y + height * 0.28 + 3"
        :text-anchor="flipX ? 'end' : 'start'"
        font-size="8.5"
        font-weight="700"
        font-family="var(--vp-font-family-mono)"
        fill="var(--vp-c-text-2)"
      >
        {{ inLabels[0] }}
      </text>
      <text
        :x="flipX ? x + width - 6 : x + 6"
        :y="y + height * 0.72 + 3"
        :text-anchor="flipX ? 'end' : 'start'"
        font-size="8.5"
        font-weight="700"
        font-family="var(--vp-font-family-mono)"
        fill="var(--vp-c-text-2)"
      >
        {{ inLabels[1] }}
      </text>
    </template>

    <text
      v-if="label"
      :x="labelCenterX"
      :y="midY + 3.5"
      text-anchor="middle"
      font-size="9"
      font-weight="700"
      font-family="var(--vp-font-family-mono)"
      :fill="labelColor || stroke"
    >
      {{ label }}
    </text>

    <text
      v-if="selectLabel"
      :x="x + width / 2"
      :y="y + height - 4"
      text-anchor="middle"
      font-size="8"
      font-weight="700"
      font-family="var(--vp-font-family-mono)"
      fill="var(--hw-amber)"
    >
      {{ selectLabel }}
    </text>
  </g>
</template>
