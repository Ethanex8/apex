<!-- Shared SVG schematic primitive for enhancement-mode nMOS and pMOS transistors. -->
<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    kind: 'nmos' | 'pmos'
    x: number
    y: number
    active?: boolean
    gateSide?: 'left' | 'right'
    gateLen?: number
    gateLabel?: string
    stateText?: string
    activeColor?: string
    idleColor?: string
  }>(),
  {
    active: false,
    gateSide: 'left',
    gateLen: 34,
    gateLabel: '',
    stateText: '',
    activeColor: 'var(--hw-green)',
    idleColor: 'var(--vp-c-text-3)',
  },
)

const dir = computed(() => (props.gateSide === 'left' ? -1 : 1))
const strokeColor = computed(() => (props.active ? props.activeColor : props.idleColor))
const channelX = computed(() => props.x + dir.value * 7)
const gatePlateX = computed(() => props.x + dir.value * 13)
const bubbleCx = computed(() => props.x + dir.value * 18.5)
const gateLeadStart = computed(() =>
  props.kind === 'pmos' ? props.x + dir.value * 23 : gatePlateX.value,
)
const gateLeadEnd = computed(() => props.x + dir.value * props.gateLen)
const labelX = computed(() => props.x + dir.value * (props.gateLen + 5))
const badgeX = computed(() => props.x - dir.value * 11)
</script>

<template>
  <g :data-mosfet-kind="kind" :data-mosfet-active="active ? '1' : '0'">
    <!-- Active conduction glow behind channel when transistor conducts -->
    <line
      v-if="active"
      :x1="channelX"
      :y1="y - 12"
      :x2="channelX"
      :y2="y + 12"
      :stroke="activeColor"
      stroke-width="5"
      stroke-linecap="round"
      opacity="0.24"
    />

    <!-- Top and bottom source/drain terminal leads bridging into vertical channel -->
    <path
      :d="`M ${x} ${y - 24} L ${x} ${y - 12} L ${channelX} ${y - 12} M ${channelX} ${y + 12} L ${x} ${y + 12} L ${x} ${y + 24}`"
      fill="none"
      :stroke="strokeColor"
      :stroke-width="active ? 2.2 : 1.5"
      stroke-linecap="round"
      stroke-linejoin="round"
    />

    <!-- Enhancement-mode broken channel segments (solid glow overlay when conducting) -->
    <line
      :x1="channelX"
      :y1="y - 12"
      :x2="channelX"
      :y2="y - 5"
      :stroke="strokeColor"
      :stroke-width="active ? 2.3 : 1.6"
      stroke-linecap="round"
    />
    <line
      :x1="channelX"
      :y1="y - 3"
      :x2="channelX"
      :y2="y + 3"
      :stroke="strokeColor"
      :stroke-width="active ? 2.3 : 1.6"
      stroke-linecap="round"
    />
    <line
      :x1="channelX"
      :y1="y + 5"
      :x2="channelX"
      :y2="y + 12"
      :stroke="strokeColor"
      :stroke-width="active ? 2.3 : 1.6"
      stroke-linecap="round"
    />
    <line
      v-if="active"
      :x1="channelX"
      :y1="y - 12"
      :x2="channelX"
      :y2="y + 12"
      :stroke="activeColor"
      stroke-width="2.2"
      stroke-linecap="round"
    />

    <!-- Insulated gate electrode -->
    <line
      :x1="gatePlateX"
      :y1="y - 10"
      :x2="gatePlateX"
      :y2="y + 10"
      :stroke="strokeColor"
      stroke-width="2.1"
      stroke-linecap="round"
    />

    <!-- pMOS active-low gate inversion bubble -->
    <circle
      v-if="kind === 'pmos'"
      :cx="bubbleCx"
      :cy="y"
      r="4.2"
      fill="var(--vp-c-bg)"
      :stroke="strokeColor"
      stroke-width="1.6"
    />

    <!-- Gate input lead -->
    <line
      :x1="gateLeadStart"
      :y1="y"
      :x2="gateLeadEnd"
      :y2="y"
      :stroke="strokeColor"
      stroke-width="1.6"
      stroke-linecap="round"
    />

    <!-- Gate input label outside lead -->
    <text
      v-if="gateLabel"
      :x="labelX"
      :y="y + 3.5"
      :text-anchor="gateSide === 'left' ? 'end' : 'start'"
      font-size="10.5"
      font-weight="700"
      font-family="var(--vp-font-family-mono)"
      fill="var(--vp-c-text-1)"
    >
      {{ gateLabel }}
    </text>

    <!-- Optional ON/OFF status text opposite gate -->
    <text
      v-if="stateText"
      :x="badgeX"
      :y="y + 3.5"
      :text-anchor="gateSide === 'left' ? 'start' : 'end'"
      font-size="9.5"
      font-weight="700"
      font-family="var(--vp-font-family-mono)"
      :fill="strokeColor"
    >
      {{ stateText }}
    </text>
  </g>
</template>
