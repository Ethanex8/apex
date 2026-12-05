<!-- Shared IEEE/ANSI distinctive-shape SVG schematic primitives for gates, MUXes, and arithmetic blocks. -->
<script setup lang="ts">
import { computed } from 'vue'

export type LogicGateKind = 'NOT' | 'AND' | 'NAND' | 'OR' | 'NOR' | 'XOR' | 'MUX2' | 'MUX' | 'ADDER' | 'MULT'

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
    inLabels?: string[]
    selectLabel?: string
    selectWire?: boolean
    selectBelow?: boolean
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
    selectWire: false,
    selectBelow: false,
    flipX: false,
  },
)

const BUBBLE_R = 3.6
const hasBubble = computed(
  () => props.type === 'NOT' || props.type === 'NAND' || props.type === 'NOR',
)
const isMux = computed(() => props.type === 'MUX2' || props.type === 'MUX')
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

  if (type === 'ADDER') {
    return `M ${x} ${y} L ${x + w} ${y + h * 0.14} L ${x + w} ${y + h * 0.86} L ${x} ${y + h} L ${x} ${y + h * 0.62} L ${x + w * 0.18} ${y + h * 0.5} L ${x} ${y + h * 0.38} Z`
  }

  if (type === 'MULT') {
    const cx = x + w / 2
    const cy = y + h / 2
    const r = Math.min(w, h) / 2
    return `M ${cx - r} ${cy} A ${r} ${r} 0 1 0 ${cx + r} ${cy} A ${r} ${r} 0 1 0 ${cx - r} ${cy} Z`
  }

  // MUX2 / MUX trapezoid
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
  if (props.type === 'ADDER') return props.x + bodyW.value * 0.56
  return props.x + bodyW.value * 0.5
})

const shapeTransform = computed(() =>
  props.flipX ? `translate(${2 * props.x + props.width}, 0) scale(-1, 1)` : undefined,
)

const inPositions = computed(() => {
  const n = props.inLabels.length
  if (n < 2) return []
  return props.inLabels.map((txt, idx) => {
    const frac = n === 2 ? (idx === 0 ? 0.28 : 0.72) : (idx + 0.75) / (n + 0.5)
    return { txt, y: props.y + props.height * frac + 3 }
  })
})
</script>

<template>
  <g :data-gate-type="type">
    <line
      v-if="isMux && selectWire"
      :x1="x + width / 2"
      :y1="y + height + 16"
      :x2="x + width / 2"
      :y2="y + height * 0.91"
      stroke="var(--hw-sig-ctrl)"
      stroke-width="1.6"
    />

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

    <template v-if="inPositions.length >= 2">
      <text
        v-for="(pin, idx) in inPositions"
        :key="idx"
        :x="flipX ? x + width - 6 : x + 6"
        :y="pin.y"
        :text-anchor="flipX ? 'end' : 'start'"
        font-size="9.5"
        font-weight="700"
        font-family="var(--vp-font-family-mono)"
        fill="var(--vp-c-text-2)"
      >
        {{ pin.txt }}
      </text>
    </template>

    <text
      v-if="label"
      :x="labelCenterX"
      :y="midY + 3.5"
      text-anchor="middle"
      font-size="9.5"
      font-weight="700"
      font-family="var(--vp-font-family-mono)"
      :fill="labelColor || stroke"
    >
      {{ label }}
    </text>

    <text
      v-if="selectLabel"
      :x="x + width / 2"
      :y="selectWire ? y + height + 26 : selectBelow ? y + height + 10 : y + height - 4"
      text-anchor="middle"
      font-size="9.5"
      font-weight="700"
      font-family="var(--vp-font-family-mono)"
      fill="var(--hw-sig-ctrl)"
    >
      {{ selectLabel }}
    </text>
  </g>
</template>
