<!--
  Purpose: Interactive 16x oversampling eye diagram demonstrating start-edge alignment,
           center-bit sampling ticks, and accumulated timing drift across a 10-bit 8N1 frame.
  Usage:   Embedded as <OversamplingDriftVisualizer /> in Chapter 3 Section 3.
  Outputs: Drift presets, -6% to +6% drift slider, margin readout strip, and 10-bit SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

const driftPct = ref<number>(0.0)

interface DriftPreset {
  label: string
  pct: number
}

const PRESETS: DriftPreset[] = [
  { label: '0.0% Ideal', pct: 0.0 },
  { label: '-3.5% Slow Remote', pct: -3.5 },
  { label: '+3.5% Fast Remote', pct: 3.5 },
  { label: '+5.5% Over Limit', pct: 5.5 },
]

// Remote transmitter fractional frequency error delta = (f_tx - f_rx) / f_rx:
// receiver samples at (k + 0.5) / f_rx = (k + 0.5) * (1 + delta) * T_tx in transmitter bit units.
const driftFactor = computed(() => 1 + driftPct.value / 100)
const stopSampleBit = computed(() => 9.5 * driftFactor.value)
const MAX_SAFE_DRIFT_PCT = (7 / 152) * 100
const QUANT_HALF_BIT = 1 / 16
const stopMarginBits = computed(() => {
  const worstErr = Math.abs(stopSampleBit.value - 9.5) + QUANT_HALF_BIT
  return Number((0.5 - worstErr).toFixed(3))
})
const frameValid = computed(() => Math.abs(driftPct.value) < MAX_SAFE_DRIFT_PCT)

const X0 = 42
const BIT_W = 58
const QUANT_PX = BIT_W * QUANT_HALF_BIT

interface SampleMark {
  name: string
  x: number
  ok: boolean
}

const sampleMarks = computed<SampleMark[]>(() => {
  const names = ['S', '0', '1', '2', '3', '4', '5', '6', '7', 'P']
  return names.map((name, idx) => {
    const tNom = (idx + 0.5) * driftFactor.value
    const ok = tNom - QUANT_HALF_BIT > idx && tNom + QUANT_HALF_BIT < idx + 1
    return { name, x: X0 + tNom * BIT_W, ok }
  })
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">16x Oversampling &amp; Frame Clock-Drift Margin Visualizer</div>
    </div>
    <div class="hw-widget-subtitle">
      Sweep remote transmitter frequency error to watch receiver sample points and +/-1/16 T_bit quantization bands shift inside +/-4.61% (7/152)
    </div>

    <div class="hw-preset-pills" style="margin-bottom: 8px">
      <button
        v-for="p in PRESETS"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: driftPct === p.pct }"
        @click="driftPct = p.pct"
      >
        {{ p.label }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span>Remote Rate Error: <strong>{{ driftPct >= 0 ? `+${driftPct.toFixed(1)}` : driftPct.toFixed(1) }}%</strong></span>
      <span>Stop Sample Center: <strong>{{ stopSampleBit.toFixed(3) }} T_bit</strong></span>
      <span :style="{ color: frameValid ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)', fontWeight: 700 }">
        Worst-Case Stop Margin: {{ stopMarginBits >= 0 ? `+${stopMarginBits}` : stopMarginBits }} T_bit ({{ frameValid ? 'VALID' : 'BIT SLIP' }})
      </span>
    </div>

    <label class="hw-card hw-mono" style="display: flex; flex-direction: column; gap: 4px; font-size: 12px; margin-bottom: 10px">
      <span>Remote Transmitter Offset Relative to Receiver: <strong>{{ driftPct >= 0 ? `+${driftPct.toFixed(1)}` : driftPct.toFixed(1) }}%</strong></span>
      <input v-model.number="driftPct" type="range" min="-6.0" max="6.0" step="0.5" />
    </label>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect all 10 frame bit windows</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 660 174"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="Ten-bit 8N1 serial eye diagram showing sample ticks and +/-1/16 quantization bands shifting under clock drift"
      >
        <rect x="4" y="4" width="652" height="166" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <g v-for="idx in 10" :key="idx">
          <rect
            :x="X0 + (idx - 1) * BIT_W"
            y="42"
            :width="BIT_W - 2"
            height="68"
            rx="4"
            fill="var(--vp-c-bg-soft)"
            :stroke="idx === 1 ? 'var(--hw-sig-critical)' : idx === 10 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
            stroke-width="1.3"
          />
          <text
            :x="X0 + (idx - 1) * BIT_W + (BIT_W - 2) / 2"
            y="30"
            text-anchor="middle"
            font-size="10.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-1)"
          >
            {{ idx === 1 ? 'Start' : idx === 10 ? 'Stop' : `D${idx - 2}` }}
          </text>
          <line
            :x1="X0 + (idx - 1) * BIT_W + (BIT_W - 2) / 2"
            y1="44"
            :x2="X0 + (idx - 1) * BIT_W + (BIT_W - 2) / 2"
            y2="108"
            stroke="var(--vp-c-divider)"
            stroke-width="1"
            stroke-dasharray="3 3"
          />
        </g>

        <!-- Shifted receiver sample arrows + +/- 1/16 T_bit quantization bands -->
        <g v-for="m in sampleMarks" :key="m.name">
          <rect
            :x="m.x - QUANT_PX"
            y="50"
            :width="QUANT_PX * 2"
            height="56"
            rx="2"
            :fill="m.ok ? 'var(--hw-sig-active)' : 'var(--hw-sig-critical)'"
            opacity="0.18"
          />
          <line
            :x1="m.x"
            y1="52"
            :x2="m.x"
            y2="122"
            :stroke="m.ok ? 'var(--hw-sig-active)' : 'var(--hw-sig-critical)'"
            stroke-width="2.2"
          />
          <circle
            :cx="m.x"
            cy="76"
            r="4.5"
            :fill="m.ok ? 'var(--hw-sig-active)' : 'var(--hw-sig-critical)'"
          />
          <text
            :x="m.x"
            y="138"
            text-anchor="middle"
            font-size="10"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="m.ok ? 'var(--hw-sig-active)' : 'var(--hw-sig-critical)'"
          >
            {{ m.name }}
          </text>
        </g>

        <text x="330" y="158" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
          Shaded bands show +/-1/16 T_bit start quantization; frame holds until band crosses edge (+/-4.61%)
        </text>
      </svg>
    </div>
  </div>
</template>
