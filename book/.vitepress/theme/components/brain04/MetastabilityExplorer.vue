<!--
  Purpose: Interactive metastability potential-hill, exponential resolution trajectory
           v(t) = v_0 * exp(t / tau), and 1-FF vs. 2-FF MTBF calculator.
  Usage:   Embedded as <MetastabilityExplorer /> in Chapter 3 Section 1.
  Outputs: Presets, sliders for f_clk, f_data, and resolution margin t_res, MTBF strip, and SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

interface MetaPreset {
  label: string
  fClkMHz: number
  fDataMHz: number
  tResNs: number
  stages: 1 | 2
}

const TAU_NS = 0.25
const TW_NS = 0.08
const SECS_PER_YEAR = 365.25 * 24 * 3600

const fClkMHz = ref<number>(50)
const fDataMHz = ref<number>(0.115)
const tResNs = ref<number>(18.5)
const stages = ref<1 | 2>(2)

const PRESETS: MetaPreset[] = [
  { label: '50 MHz · 2-FF Safe (t_res = 18.5 ns)', fClkMHz: 50, fDataMHz: 0.115, tResNs: 18.5, stages: 2 },
  { label: '50 MHz · 1-FF Hazard (t_res = 4.0 ns)', fClkMHz: 50, fDataMHz: 1.0, tResNs: 4.0, stages: 1 },
  { label: '100 MHz · 2-FF High-Rate (2 Mbps)', fClkMHz: 100, fDataMHz: 2.0, tResNs: 8.5, stages: 2 },
]

function applyPreset(p: MetaPreset): void {
  fClkMHz.value = p.fClkMHz
  fDataMHz.value = p.fDataMHz
  tResNs.value = p.tResNs
  stages.value = p.stages
}

const maxTwoFfTRes = computed(() => Math.min(20.0, Math.max(2.0, Number((1000 / fClkMHz.value - 1.5).toFixed(1)))))
const effectiveTRes = computed(() =>
  stages.value === 2 ? Math.min(tResNs.value, maxTwoFfTRes.value) : Math.min(tResNs.value, 5.0),
)

const mtbfSeconds = computed(() => {
  const fClk = fClkMHz.value * 1e6
  const fData = fDataMHz.value * 1e6
  const tW = TW_NS * 1e-9
  return Math.exp(effectiveTRes.value / TAU_NS) / (fClk * fData * tW)
})

const mtbfText = computed(() => {
  const s = mtbfSeconds.value
  if (s < 1) return `${(s * 1000).toFixed(1)} ms`
  if (s < 3600) return `${s.toFixed(1)} s`
  const years = s / SECS_PER_YEAR
  if (years < 1e6) return `${years.toExponential(2)} yr`
  return `${years.toExponential(1)} yr`
})

const isSafe = computed(() => mtbfSeconds.value > SECS_PER_YEAR * 1e6)
const tResMarkerX = computed(() => 370 + (effectiveTRes.value / 20.0) * 260)
const mtbfGaugeWidth = computed(() => {
  const minExp = -3
  const maxExp = 32
  const logS = Math.log10(Math.max(1e-3, mtbfSeconds.value))
  const norm = Math.min(1, Math.max(0.03, (logS - minExp) / (maxExp - minExp)))
  return Number((norm * 244).toFixed(1))
})

const curvePoints = computed(() => {
  const ptsFast: string[] = []
  const ptsSlow: string[] = []
  for (let i = 0; i <= 50; i++) {
    const t = (i / 50) * 20.0
    const x = 370 + (t / 20.0) * 260
    const yFast = 152 - Math.min(1, 0.25 * Math.exp(t / 1.4)) * 96
    const ySlow = 152 - Math.min(1, 0.045 * Math.exp(t / 2.2)) * 96
    ptsFast.push(`${x.toFixed(1)},${yFast.toFixed(1)}`)
    ptsSlow.push(`${x.toFixed(1)},${ySlow.toFixed(1)}`)
  }
  return { fast: ptsFast.join(' '), slow: ptsSlow.join(' ') }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Synchronizer Reliability &amp; MTBF Scaling Explorer</div>
    </div>
    <div class="hw-widget-subtitle">
      Vary clock rate f_clk, toggle rate f_data, margin t_res, and 1-FF vs. 2-FF stages to drive MTBF across decades (tau = 0.25 ns, T_W = 80 ps)
    </div>

    <div class="hw-preset-pills" style="margin-bottom: 8px">
      <button
        v-for="p in PRESETS"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: fClkMHz === p.fClkMHz && fDataMHz === p.fDataMHz && tResNs === p.tResNs && stages === p.stages }"
        @click="applyPreset(p)"
      >
        {{ p.label }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span>Stages: <strong>{{ stages }}-FF</strong></span>
      <span>t_res: <strong>{{ effectiveTRes.toFixed(1) }} ns</strong></span>
      <span :style="{ color: isSafe ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)', fontWeight: 700 }">
        MTBF: {{ mtbfText }} ({{ isSafe ? 'SAFE' : 'FAILURE RISK' }})
      </span>
    </div>

    <div class="hw-grid-2" style="margin-bottom: 10px">
      <label class="hw-card hw-mono" style="display: flex; flex-direction: column; gap: 4px; font-size: 12px">
        <span>Clock f_clk: <strong>{{ fClkMHz }} MHz</strong> · Data f_data: <strong>{{ fDataMHz }} MHz</strong></span>
        <div style="display: flex; gap: 8px">
          <input v-model.number="fClkMHz" type="range" min="10" max="150" step="5" style="flex: 1" />
          <input v-model.number="fDataMHz" type="range" min="0.1" max="5.0" step="0.1" style="flex: 1" />
        </div>
      </label>
      <label class="hw-card hw-mono" style="display: flex; flex-direction: column; gap: 4px; font-size: 12px">
        <span>
          Margin t_res: <strong>{{ effectiveTRes.toFixed(1) }} ns</strong>
          <span> ({{ stages }}-FF max {{ stages === 1 ? '5.0' : maxTwoFfTRes.toFixed(1) }} ns)</span> · Stages:
          <button type="button" class="hw-btn hw-bit-chip" :class="{ active: stages === 1 }" @click="stages = 1">1-FF</button>
          <button type="button" class="hw-btn hw-bit-chip" :class="{ active: stages === 2 }" @click="stages = 2">2-FF</button>
        </span>
        <input v-model.number="tResNs" type="range" min="2" :max="stages === 1 ? 5 : maxTwoFfTRes" step="0.5" />
      </label>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the MTBF gauge and 20 ns margin window</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 660 206"
        class="hw-svg-diagram"
        style="min-width: 520px"
        role="img"
        aria-label="Logarithmic MTBF reliability bar and 0 to 20 nanosecond resolution margin plot showing safe vs unresolved capture"
      >
        <HwSvgDefs prefix="meta" />
        <rect x="4" y="4" width="652" height="198" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Left panel: Logarithmic MTBF Reliability Gauge -->
        <text x="155" y="28" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">Logarithmic MTBF Scale</text>
        <rect x="30" y="72" width="244" height="22" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <rect
          x="30"
          y="72"
          :width="mtbfGaugeWidth"
          height="22"
          rx="4"
          :fill="isSafe ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'"
          opacity="0.82"
        />
        <line x1="103" y1="64" x2="103" y2="102" stroke="var(--vp-c-text-3)" stroke-width="1.2" stroke-dasharray="3 2" />
        <line x1="145" y1="64" x2="145" y2="102" stroke="var(--hw-sig-a)" stroke-width="1.2" stroke-dasharray="3 2" />
        <line x1="176" y1="64" x2="176" y2="102" stroke="var(--hw-sig-b)" stroke-width="1.2" stroke-dasharray="3 2" />

        <text x="30" y="114" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">1 ms</text>
        <text x="103" y="114" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">1 yr</text>
        <text x="145" y="56" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">1 Myr</text>
        <text x="200" y="114" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">Cosmos age</text>
        <text x="274" y="56" text-anchor="end" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">10^25 yr</text>

        <rect x="28" y="132" width="248" height="36" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1" />
        <text x="152" y="154" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="isSafe ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'">
          MTBF = {{ mtbfText }}
        </text>
        <text x="152" y="188" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          Entry rate: {{ Math.round(fClkMHz * fDataMHz * 80).toLocaleString() }} s^-1 | exp({{ (effectiveTRes / TAU_NS).toFixed(0) }})
        </text>

        <line x1="306" y1="18" x2="306" y2="188" stroke="var(--vp-c-divider)" stroke-width="1" />

        <!-- Right panel: 0..20 ns Resolution Margin Window -->
        <text x="488" y="28" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">Available Margin t_res (0..20 ns)</text>
        <rect
          x="370"
          y="50"
          :width="Math.max(4, tResMarkerX - 370)"
          height="106"
          :fill="isSafe ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'"
          opacity="0.08"
        />
        <line x1="366" y1="56" x2="634" y2="56" stroke="var(--hw-sig-b)" stroke-width="1" stroke-dasharray="4 3" />
        <line x1="366" y1="152" x2="634" y2="152" stroke="var(--vp-c-text-3)" stroke-width="1" stroke-dasharray="3 3" />

        <line
          :x1="tResMarkerX"
          y1="44"
          :x2="tResMarkerX"
          y2="162"
          :stroke="isSafe ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'"
          stroke-width="2"
          stroke-dasharray="4 3"
        />

        <text x="358" y="60" text-anchor="end" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">V_DD</text>
        <text x="358" y="156" text-anchor="end" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">V_M</text>

        <polyline :points="curvePoints.fast" fill="none" stroke="var(--hw-sig-b)" stroke-width="2" />
        <polyline :points="curvePoints.slow" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="2.2" stroke-dasharray="5 3" />

        <text x="424" y="72" font-size="9.5" fill="var(--hw-sig-b)">Fast escape</text>
        <text x="488" y="116" font-size="9.5" fill="var(--hw-sig-ctrl)">Slow lingering |v(t)|</text>

        <text x="370" y="172" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-3)">0</text>
        <text x="500" y="172" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-3)">10 ns</text>
        <text x="630" y="172" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-3)">20 ns</text>

        <text x="498" y="190" text-anchor="middle" font-size="10" font-weight="700" :fill="isSafe ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'">
          Capture edge @ t_res = {{ effectiveTRes.toFixed(1) }} ns ({{ !isSafe ? (effectiveTRes < 6 ? 'unresolved tail!' : 'below 1 Myr MTBF target') : 'well settled' }})
        </text>
      </svg>
    </div>
  </div>
</template>
