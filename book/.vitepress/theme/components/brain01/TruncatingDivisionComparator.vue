<!--
  Purpose: Number-line comparator showing exact rational quotient dot a/b alongside RISC-V
           truncation toward zero vs. Python floor division toward negative infinity.
  Usage:   Embedded as <TruncatingDivisionComparator /> in Chapter 1 Section 4.6.
  Outputs: Mobile result strip, sign-combination buttons, and labeled real-quotient number line.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

interface DivPreset {
  label: string
  n: number
  d: number
  note: string
}

const presets: DivPreset[] = [
  {
    label: '−7 ÷ +3 (Opposite Signs)',
    n: -7,
    d: 3,
    note: 'Exact quotient ≈ −2.33: hardware truncates right toward 0 (−2, rem −1), whereas Python floors left toward −∞ (−3, rem +2).',
  },
  {
    label: '+7 ÷ −3 (Negative Divisor)',
    n: 7,
    d: -3,
    note: 'Exact quotient ≈ −2.33: hardware keeps dividend sign on remainder (+1), whereas Python keeps divisor sign (−2).',
  },
  {
    label: '−7 ÷ −3 (Both Negative)',
    n: -7,
    d: -3,
    note: 'Exact quotient ≈ +2.33: both rules agree on quotient +2 and remainder −1 because exact quotient is positive.',
  },
  {
    label: '+7 ÷ +3 (Both Positive)',
    n: 7,
    d: 3,
    note: 'Exact quotient ≈ +2.33: both rules agree on quotient +2 and remainder +1.',
  },
]

const selectedIdx = ref<number>(0)
const active = computed(() => presets[selectedIdx.value])

const calc = computed(() => {
  const { n, d } = active.value
  const exact = n / d
  const hwQ = Math.trunc(exact)
  const hwR = n - hwQ * d
  const pyQ = Math.floor(exact)
  const pyR = n - pyQ * d

  const toX = (val: number) => 280 + val * 62
  const clampX = (x: number, pad = 92) => Math.min(560 - pad, Math.max(pad, x))
  return {
    exactStr: exact > 0 ? `+${exact.toFixed(2)}` : exact.toFixed(2),
    exactX: toX(exact),
    hwQ,
    hwR,
    hwX: toX(hwQ),
    hwLabelX: clampX(toX(hwQ), 96),
    pyQ,
    pyR,
    pyX: toX(pyQ),
    pyLabelX: clampX(toX(pyQ), 96),
    agree: hwQ === pyQ,
    n,
    d,
    ticks: [-4, -3, -2, -1, 0, 1, 2, 3, 4].map((t) => ({ val: t, x: toX(t) })),
  }
})

function fmtSigned(v: number): string {
  return v > 0 ? `+${v}` : `${v}`
}
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Hardware Truncation Toward Zero vs. Python Floor Division</div>
    </div>
    <p class="hw-widget-subtitle">
      Select any dividend/divisor sign combination to compare where the exact rational <code class="hw-mono">a / b</code> dot lands against RISC-V <code class="hw-mono">div</code> and Python <code class="hw-mono">//</code>.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-ctrl)">
        Exact {{ calc.n }} ÷ {{ calc.d }} ≈ {{ calc.exactStr }}
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-active)">
        RISC-V div={{ fmtSigned(calc.hwQ) }}, rem={{ fmtSigned(calc.hwR) }}
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-critical)">
        Python //={{ fmtSigned(calc.pyQ) }}, %={{ fmtSigned(calc.pyR) }}
      </span>
    </div>

    <div class="hw-preset-pills" style="margin-bottom: 10px">
      <button
        v-for="(p, idx) in presets"
        :key="p.label"
        type="button"
        class="hw-btn"
        :class="{ active: selectedIdx === idx }"
        @click="selectedIdx = idx"
      >
        {{ p.label }}
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to inspect the full number line</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 560 166"
        class="hw-svg-diagram"
        style="min-width: 440px"
        role="img"
        aria-label="Number line comparing labeled exact quotient dot against hardware truncation toward zero and Python floor division"
      >
        <HwSvgDefs prefix="ch1-div" />

        <line x1="280" y1="12" x2="280" y2="70" stroke="var(--vp-c-divider)" stroke-width="1.8" stroke-dasharray="4 3" />
        <line x1="280" y1="112" x2="280" y2="152" stroke="var(--vp-c-divider)" stroke-width="1.8" stroke-dasharray="4 3" />
        <line x1="22" y1="80" x2="538" y2="80" stroke="var(--vp-c-text-2)" stroke-width="2" />

        <g v-for="t in calc.ticks" :key="t.val">
          <line :x1="t.x" y1="74" :x2="t.x" y2="86" stroke="var(--vp-c-text-2)" stroke-width="1.5" />
          <text
            :x="t.x"
            y="102"
            text-anchor="middle"
            font-size="12"
            font-family="var(--vp-font-family-mono)"
            :font-weight="t.val === 0 ? '800' : '600'"
            :fill="t.val === 0 ? 'var(--vp-c-text-1)' : 'var(--vp-c-text-2)'"
          >
            {{ t.val }}
          </text>
        </g>

        <line :x1="calc.exactX" y1="38" :x2="calc.exactX" y2="124" stroke="var(--hw-sig-ctrl)" stroke-width="1.4" stroke-dasharray="3 2" />
        <line :x1="calc.hwX" y1="38" :x2="calc.hwX" y2="74" stroke="var(--hw-sig-active)" stroke-width="1.4" stroke-dasharray="3 2" />
        <line :x1="calc.pyX" y1="108" :x2="calc.pyX" y2="124" stroke="var(--hw-sig-critical)" stroke-width="1.4" stroke-dasharray="3 2" />

        <line :x1="calc.exactX" y1="38" :x2="calc.hwX" y2="38" stroke="var(--hw-sig-active)" stroke-width="2.6" marker-end="url(#ch1-div-arrow-active)" />
        <circle :cx="calc.hwX" cy="80" r="5.5" fill="var(--hw-sig-active)" />
        <text :x="calc.hwLabelX" y="23" text-anchor="middle" font-size="12" font-weight="700" fill="var(--hw-sig-active)">
          RISC-V div = {{ fmtSigned(calc.hwQ) }} (rem {{ fmtSigned(calc.hwR) }})
        </text>

        <line :x1="calc.exactX" y1="124" :x2="calc.pyX" y2="124" stroke="var(--hw-sig-critical)" stroke-width="2.6" marker-end="url(#ch1-div-arrow-critical)" />
        <circle :cx="calc.pyX" cy="80" r="5.5" :fill="calc.agree ? 'var(--hw-sig-active)' : 'var(--hw-sig-critical)'" />
        <text :x="calc.pyLabelX" y="148" text-anchor="middle" font-size="12" font-weight="700" fill="var(--hw-sig-critical)">
          Python // = {{ fmtSigned(calc.pyQ) }} (% = {{ fmtSigned(calc.pyR) }})
        </text>

        <!-- Labeled exact real-number quotient dot -->
        <circle :cx="calc.exactX" cy="80" r="5.5" fill="var(--hw-sig-ctrl)" stroke="var(--vp-c-bg)" stroke-width="1.5" />
        <rect :x="calc.exactX - 24" y="54" width="48" height="17" rx="4" fill="var(--vp-c-bg)" stroke="var(--hw-sig-ctrl)" stroke-width="1" />
        <text :x="calc.exactX" y="66" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          {{ calc.exactStr }}
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">{{ active.note }}</p>
  </div>
</template>
