<!--
  Purpose: Interactive register-to-register clock period timing budget explorer demonstrating
           setup-time slack (T_clk >= t_pcq + t_pd + t_setup) and clock-independent hold-time
           margin (t_ccq + t_cd >= t_hold).
  Usage:   Embedded as <ClockTimingBudgetVisualizer /> in Chapter 2 Section 6.
  Outputs: Presets, sliders for T_clk/t_pd/t_cd, mobile-first slack strip, and launch-to-capture SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

const T_PCQ = 0.8
const T_CCQ = 0.3
const T_SETUP = 0.7
const T_HOLD = 0.6

const tClk = ref<number>(20.0)
const tPd = ref<number>(12.5)
const tCd = ref<number>(1.2)

interface TimingPreset {
  label: string
  clk: number
  pd: number
  cd: number
}

const PRESETS: TimingPreset[] = [
  { label: '50 MHz Healthy (20 ns)', clk: 20.0, pd: 12.5, cd: 1.2 },
  { label: '100 MHz Setup Violation', clk: 10.0, pd: 12.5, cd: 1.2 },
  { label: 'Hold Violation (Slow 50 MHz)', clk: 20.0, pd: 8.0, cd: 0.1 },
  { label: 'Tight 50 MHz Margin', clk: 20.0, pd: 18.0, cd: 0.4 },
]

function applyPreset(p: TimingPreset): void {
  tClk.value = p.clk
  tPd.value = p.pd
  tCd.value = p.cd
}

const arrivalMax = computed(() => Number((T_PCQ + tPd.value).toFixed(2)))
const setupReq = computed(() => Number((tClk.value - T_SETUP).toFixed(2)))
const setupSlack = computed(() => Number((setupReq.value - arrivalMax.value).toFixed(2)))
const arrivalMin = computed(() => Number((T_CCQ + tCd.value).toFixed(2)))
const holdMargin = computed(() => Number((arrivalMin.value - T_HOLD).toFixed(2)))
const setupOk = computed(() => setupSlack.value >= 0)
const holdOk = computed(() => holdMargin.value >= 0)

const X_START = 76
const X_SPAN = 500
const scaleMaxNs = computed(() => Math.max(tClk.value + 2.5, arrivalMax.value + 1.5, 22))
function xOf(ns: number): number {
  return X_START + (ns / scaleMaxNs.value) * X_SPAN
}
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Clock Period Setup Slack vs. Clock-Independent Hold Margin</div>
    </div>
    <div class="hw-widget-subtitle">
      Adjust clock period T_clk, propagation delay t_pd, and contamination delay t_cd (with t_pcq = 0.8 ns, t_ccq = 0.3 ns, t_setup = 0.7 ns, t_hold = 0.6 ns)
    </div>

    <div class="hw-preset-pills" style="margin-bottom: 8px">
      <button
        v-for="p in PRESETS"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: tClk === p.clk && tPd === p.pd && tCd === p.cd }"
        @click="applyPreset(p)"
      >
        {{ p.label }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span :style="{ color: setupOk ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)', fontWeight: 700 }">
        Setup Slack: {{ setupSlack >= 0 ? `+${setupSlack}` : setupSlack }} ns ({{ setupOk ? 'PASS' : 'SETUP FAIL' }})
      </span>
      <span :style="{ color: holdOk ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)', fontWeight: 700 }">
        Hold Margin: {{ holdMargin >= 0 ? `+${holdMargin}` : holdMargin }} ns ({{ holdOk ? 'PASS' : 'HOLD FAIL' }})
      </span>
      <span style="color: var(--vp-c-text-2)">
        f_clk = {{ (1000 / tClk).toFixed(1) }} MHz
      </span>
    </div>

    <div class="hw-grid-2" style="margin-bottom: 10px">
      <label class="hw-card hw-mono" style="display: flex; flex-direction: column; gap: 4px; font-size: 12px">
        <span>Clock Period T_clk: <strong>{{ tClk.toFixed(1) }} ns</strong></span>
        <input v-model.number="tClk" type="range" min="8" max="25" step="0.5" />
      </label>
      <label class="hw-card hw-mono" style="display: flex; flex-direction: column; gap: 4px; font-size: 12px">
        <span>Max Logic Delay t_pd: <strong>{{ tPd.toFixed(1) }} ns</strong> · Min t_cd: <strong>{{ tCd.toFixed(1) }} ns</strong></span>
        <div style="display: flex; gap: 8px">
          <input v-model.number="tPd" type="range" min="2" max="20" step="0.5" style="flex: 1" />
          <input v-model.number="tCd" type="range" min="0.1" max="2.0" step="0.1" style="width: 110px" />
        </div>
      </label>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect launch-to-capture timing windows</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 660 226"
        class="hw-svg-diagram"
        style="min-width: 520px"
        role="img"
        aria-label="Register-to-register launch and capture timing diagram showing hold window and setup deadline"
      >
        <HwSvgDefs prefix="ctb" />
        <rect x="4" y="4" width="652" height="218" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Top Circuit Schematic -->
        <rect x="64" y="20" width="76" height="44" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-state)" stroke-width="1.6" />
        <polygon points="64,50 73,55 64,60" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.4" />
        <text x="102" y="40" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">Launch FF1</text>
        <text x="102" y="54" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">t_pcq={{ T_PCQ }}</text>

        <line x1="140" y1="40" x2="226" y2="40" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#ctb-arrow-a)" />
        <rect x="230" y="18" width="180" height="48" rx="10" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-a)" stroke-width="1.6" />
        <text x="320" y="38" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">Combinational Cloud</text>
        <text x="320" y="54" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          t_cd={{ tCd.toFixed(1) }} ns · t_pd={{ tPd.toFixed(1) }} ns
        </text>

        <line x1="410" y1="40" x2="496" y2="40" :stroke="setupOk && holdOk ? 'var(--hw-sig-active)' : 'var(--hw-sig-critical)'" stroke-width="2" :marker-end="setupOk && holdOk ? 'url(#ctb-arrow-active)' : 'url(#ctb-arrow-critical)'" />
        <rect x="500" y="20" width="84" height="44" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-state)" stroke-width="1.6" />
        <polygon points="500,50 509,55 500,60" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.4" />
        <text x="542" y="40" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">Capture FF2</text>
        <text x="542" y="54" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">D2 settled</text>

        <!-- Timeline Ruler -->
        <line x1="76" y1="100" x2="620" y2="100" stroke="var(--vp-c-divider)" stroke-width="1.5" />
        <!-- t = 0 tick -->
        <line :x1="xOf(0)" y1="88" :x2="xOf(0)" y2="188" stroke="var(--hw-sig-ctrl)" stroke-width="2" />
        <text :x="xOf(0)" y="84" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">0 ns (Tick 0)</text>

        <!-- t = T_clk tick -->
        <line :x1="xOf(tClk)" y1="88" :x2="xOf(tClk)" y2="188" stroke="var(--hw-sig-ctrl)" stroke-width="2" />
        <text :x="xOf(tClk)" y="84" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">T_clk={{ tClk.toFixed(1) }} ns</text>

        <!-- Hold Window [0, T_HOLD] -->
        <rect
          :x="xOf(0)"
          y="108"
          :width="Math.max(4, xOf(T_HOLD) - xOf(0))"
          height="32"
          :fill="holdOk ? 'rgba(180, 83, 9, 0.16)' : 'rgba(185, 28, 28, 0.28)'"
          :stroke="holdOk ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-critical)'"
          stroke-width="1.4"
        />
        <text
          :x="xOf(T_HOLD) + 4"
          :y="xOf(setupReq) - xOf(T_HOLD) < 165 ? 119 : 128"
          font-size="9.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="holdOk ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-critical)'"
        >
          Hold [0..{{ T_HOLD }}]
        </text>

        <!-- Setup Window [T_clk - T_SETUP, T_clk] -->
        <rect
          :x="xOf(setupReq)"
          y="108"
          :width="Math.max(4, xOf(tClk) - xOf(setupReq))"
          height="32"
          :fill="setupOk ? 'rgba(180, 83, 9, 0.16)' : 'rgba(185, 28, 28, 0.28)'"
          :stroke="setupOk ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-critical)'"
          stroke-width="1.4"
        />
        <text
          :x="xOf(setupReq) - 6"
          :y="xOf(setupReq) - xOf(T_HOLD) < 165 ? 136 : 128"
          text-anchor="end"
          font-size="9.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="setupOk ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-critical)'"
        >
          Setup Window
        </text>

        <!-- Data Path Arrival Band [arrivalMin, arrivalMax] -->
        <text x="16" y="168" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">D2 Path</text>
        <!-- Contamination bar (earliest possible change) -->
        <line :x1="xOf(0)" y1="164" :x2="xOf(arrivalMin)" y2="164" :stroke="holdOk ? 'var(--hw-sig-state)' : 'var(--hw-sig-critical)'" stroke-width="3" />
        <!-- Transition uncertainty window -->
        <rect
          :x="xOf(arrivalMin)"
          y="152"
          :width="Math.max(6, xOf(arrivalMax) - xOf(arrivalMin))"
          height="24"
          rx="4"
          :fill="setupOk && holdOk ? 'rgba(4, 120, 87, 0.18)' : 'rgba(185, 28, 28, 0.24)'"
          :stroke="setupOk && holdOk ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'"
          stroke-width="1.6"
        />
        <text
          :x="xOf(arrivalMax) - xOf(arrivalMin) >= 76 ? (xOf(arrivalMin) + xOf(arrivalMax)) / 2 : xOf(arrivalMax) + 6"
          y="168"
          :text-anchor="xOf(arrivalMax) - xOf(arrivalMin) >= 76 ? 'middle' : 'start'"
          font-size="9.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          fill="var(--vp-c-text-1)"
        >
          {{ `${arrivalMin}..${arrivalMax} ns` }}
        </text>

        <text x="330" y="206" text-anchor="middle" font-size="10" font-weight="600" :fill="setupOk && holdOk ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'">
          {{
            !holdOk
              ? `HOLD VIOLATION: new D2 arrives at ${arrivalMin} ns before old sample finishes holding (${T_HOLD} ns); slowing T_clk cannot fix this!`
              : !setupOk
                ? `SETUP VIOLATION: D2 settles at ${arrivalMax} ns past deadline ${setupReq} ns (increase T_clk or shorten logic)`
                : `VALID CAPTURE: old data held to ${arrivalMin} ns >= ${T_HOLD} ns, new data settled by ${arrivalMax} ns <= ${setupReq} ns`
          }}
        </text>
      </svg>
    </div>
  </div>
</template>
