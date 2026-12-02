<!--
  Purpose: Interactive 8N1 UART serial frame waveform builder showing Idle, Start (0),
           LSB-first D0..D7 data bits, and Stop (1) bit slots.
  Usage:   Embedded as <UartFrameExplorer /> in Chapter 3 Section 3.
  Outputs: Byte presets, individual D0..D7 bit toggles, hex/ASCII readout, and 8N1 SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

const byteVal = ref<number>(0x41)

interface FramePreset {
  label: string
  val: number
}

const PRESETS: FramePreset[] = [
  { label: "'A' (0x41)", val: 0x41 },
  { label: "'U' (0x55)", val: 0x55 },
  { label: '0xAA', val: 0xaa },
  { label: '0x00', val: 0x00 },
  { label: '0xFF', val: 0xff },
]

function toggleBit(bitIdx: number): void {
  byteVal.value = byteVal.value ^ (1 << bitIdx)
}

interface SlotInfo {
  label: string
  sub: string
  level: 0 | 1
  color: string
  x: number
}

const slots = computed<SlotInfo[]>(() => {
  const out: SlotInfo[] = [
    { label: 'Idle', sub: '1', level: 1, color: 'var(--vp-c-text-3)', x: 24 },
    { label: 'Start', sub: '0', level: 0, color: 'var(--hw-sig-critical)', x: 76 },
  ]
  for (let i = 0; i < 8; i++) {
    const bit = ((byteVal.value >> i) & 1) as 0 | 1
    out.push({
      label: `D${i}`,
      sub: String(bit),
      level: bit,
      color: 'var(--hw-sig-active)',
      x: 128 + i * 52,
    })
  }
  out.push({ label: 'Stop', sub: '1', level: 1, color: 'var(--hw-sig-a)', x: 544 })
  out.push({ label: 'Idle', sub: '1', level: 1, color: 'var(--vp-c-text-3)', x: 596 })
  return out
})

const waveformPoints = computed(() => {
  const yHi = 58
  const yLo = 114
  const pts: string[] = []
  let prevY = yHi
  for (const s of slots.value) {
    const y = s.level === 1 ? yHi : yLo
    if (pts.length > 0 && y !== prevY) {
      pts.push(`${s.x},${prevY}`)
    }
    pts.push(`${s.x},${y}`)
    pts.push(`${s.x + 52},${y}`)
    prevY = y
  }
  return pts.join(' ')
})

const asciiLabel = computed(() => {
  if (byteVal.value >= 0x20 && byteVal.value <= 0x7e) {
    return `'${String.fromCharCode(byteVal.value)}'`
  }
  return 'Control'
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">8N1 Serial Frame Waveform Explorer (LSB-First)</div>
    </div>
    <div class="hw-widget-subtitle">
      Select a byte preset or toggle D0..D7 bits to inspect the exact 10-bit wire waveform sent least-significant bit first
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
      <button
        v-for="p in PRESETS"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: byteVal === p.val }"
        @click="byteVal = p.val"
      >
        {{ p.label }}
      </button>
    </div>

    <div class="hw-bit-toggle-group hw-mono" style="margin-bottom: 8px">
      <span class="hw-bit-toggle-label">Toggle:</span>
      <div class="hw-bit-toggle-chips">
        <button
          v-for="bitIdx in [7, 6, 5, 4, 3, 2, 1, 0]"
          :key="bitIdx"
          type="button"
          class="hw-btn hw-bit-chip"
          :class="{ active: ((byteVal >> bitIdx) & 1) === 1 }"
          @click="toggleBit(bitIdx)"
        >
          D{{ bitIdx }}={{ (byteVal >> bitIdx) & 1 }}
        </button>
      </div>
    </div>

    <div class="hw-result-strip hw-mono">
      <span>Hex: <strong>0x{{ byteVal.toString(16).toUpperCase().padStart(2, '0') }}</strong></span>
      <span>Binary: <strong>0b{{ byteVal.toString(2).padStart(8, '0') }}</strong></span>
      <span>ASCII: <strong>{{ asciiLabel }}</strong></span>
      <span style="color: var(--hw-sig-a); font-weight: 700">Wire Order: Start(0) -> D0..D7 -> Stop(1)</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect all 10 frame slots</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 672 162"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="8N1 UART serial frame waveform showing Idle, Start, D0 through D7, and Stop slots"
      >
        <rect x="4" y="4" width="664" height="154" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Slot dividers and labels -->
        <g v-for="s in slots" :key="s.x">
          <line :x1="s.x" y1="22" :x2="s.x" y2="144" stroke="var(--vp-c-divider)" stroke-width="1" stroke-dasharray="3 3" />
          <text :x="s.x + 26" y="34" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="s.color">
            {{ s.label }}
          </text>
          <text :x="s.x + 26" y="138" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            {{ s.sub }}
          </text>
        </g>

        <!-- Waveform -->
        <polyline :points="waveformPoints" fill="none" stroke="var(--hw-sig-active)" stroke-width="2.6" stroke-linejoin="round" />
      </svg>
    </div>
  </div>
</template>
