<!--
  Purpose: Focused physics visual for Chapter 3 Section 1.1 showing the bistable potential energy
           hill around V_M and exponential voltage escape curves v(t) = v_0 * exp(t / tau).
  Usage:   Embedded as <MetastableHillDiagram /> in Chapter 3 Section 1.1.
  Outputs: Two-panel SVG with interactive initial-offset selector highlighting escape speed.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

type OffsetChoice = 'all' | 'large' | 'tiny' | 'neg'
const focus = ref<OffsetChoice>('all')

const curvePoints = computed(() => {
  const pts1: string[] = []
  const pts2: string[] = []
  const pts3: string[] = []
  for (let i = 0; i <= 40; i++) {
    const t = (i / 40) * 6.0
    const x = 372 + (t / 6.0) * 256
    const yFast = 114 - Math.min(1, 0.28 * Math.exp(t / 1.1)) * 56
    const ySlow = 114 - Math.min(1, 0.03 * Math.exp(t / 1.1)) * 56
    const yZero = 114 + Math.min(1, 0.14 * Math.exp(t / 1.1)) * 56
    pts1.push(`${x.toFixed(1)},${yFast.toFixed(1)}`)
    pts2.push(`${x.toFixed(1)},${ySlow.toFixed(1)}`)
    pts3.push(`${x.toFixed(1)},${yZero.toFixed(1)}`)
  }
  return { fast: pts1.join(' '), slow: pts2.join(' '), zero: pts3.join(' ') }
})

const noteText = computed(() => {
  if (focus.value === 'large') return 'Larger +v_0 diverges rapidly toward V_DD.'
  if (focus.value === 'tiny') return 'Halving |v_0| adds tau * ln(2): tiny perturbations linger longest near V_M.'
  if (focus.value === 'neg') return 'Negative initial offset -v_0 escapes downward toward logic 0 (0 V) symmetrically.'
  return 'Any non-zero thermal offset v_0 grows exponentially until hitting 0 V or V_DD.'
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Bistable Metastability Hill &amp; Exponential Escape Curves</div>
    </div>
    <div class="hw-widget-subtitle">
      Highlight an initial perturbation v_0 around the balance point V_M to compare exponential resolution trajectories
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
      <button type="button" class="hw-btn" :class="{ active: focus === 'all' }" @click="focus = 'all'">All Trajectories</button>
      <button type="button" class="hw-btn" :class="{ active: focus === 'large' }" @click="focus = 'large'">Large +v_0</button>
      <button type="button" class="hw-btn" :class="{ active: focus === 'tiny' }" @click="focus = 'tiny'">Tiny +v_0 (Slow)</button>
      <button type="button" class="hw-btn" :class="{ active: focus === 'neg' }" @click="focus = 'neg'">Negative -v_0</button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span>{{ noteText }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect energy landscape and trajectories</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 660 206"
        class="hw-svg-diagram"
        style="min-width: 520px"
        role="img"
        aria-label="Bistable energy landscape hill and exponential voltage divergence trajectories around threshold V_M"
      >
        <HwSvgDefs prefix="mhill" />
        <rect x="4" y="4" width="652" height="198" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Left panel: Bistable hill -->
        <text x="155" y="26" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">Bistable Latch Energy Landscape</text>
        <path d="M 38 150 Q 82 150 112 96 Q 155 24 198 96 Q 228 150 272 150" fill="none" stroke="var(--hw-sig-active)" stroke-width="2.4" />
        <circle cx="155" cy="57" r="7" fill="var(--hw-sig-critical)" />
        <text x="155" y="44" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-critical)">Metastable Peak (V_M)</text>
        <text x="58" y="168" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">Logic 0</text>
        <text x="252" y="168" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">Logic 1</text>
        <text x="155" y="188" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">Cross-coupled inverters balance at V_M</text>

        <line x1="312" y1="18" x2="312" y2="188" stroke="var(--vp-c-divider)" stroke-width="1" />

        <!-- Right panel: Exponential escape -->
        <text x="488" y="26" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">Escape v(t) = v_0 * exp(t / tau) around V_M</text>
        <line x1="366" y1="54" x2="634" y2="54" stroke="var(--hw-sig-b)" stroke-width="1" stroke-dasharray="4 3" />
        <line x1="366" y1="114" x2="634" y2="114" stroke="var(--vp-c-text-3)" stroke-width="1" stroke-dasharray="3 3" />
        <line x1="366" y1="174" x2="634" y2="174" stroke="var(--hw-sig-a)" stroke-width="1" stroke-dasharray="4 3" />

        <text x="358" y="58" text-anchor="end" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">V_DD</text>
        <text x="358" y="118" text-anchor="end" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">V_M</text>
        <text x="358" y="178" text-anchor="end" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">0 V</text>

        <polyline
          :points="curvePoints.fast"
          fill="none"
          stroke="var(--hw-sig-b)"
          stroke-width="2.2"
          :opacity="focus === 'all' || focus === 'large' ? 1 : 0.2"
        />
        <polyline
          :points="curvePoints.slow"
          fill="none"
          stroke="var(--hw-sig-ctrl)"
          stroke-width="2.2"
          stroke-dasharray="5 3"
          :opacity="focus === 'all' || focus === 'tiny' ? 1 : 0.2"
        />
        <polyline
          :points="curvePoints.zero"
          fill="none"
          stroke="var(--hw-sig-a)"
          stroke-width="2.2"
          :opacity="focus === 'all' || focus === 'neg' ? 1 : 0.2"
        />

        <text x="632" y="75" text-anchor="end" font-size="10" fill="var(--hw-sig-b)">Large +v_0 (fast)</text>
        <text x="488" y="106" font-size="10" fill="var(--hw-sig-ctrl)">Tiny +v_0 lingers</text>
        <text x="488" y="156" font-size="10" fill="var(--hw-sig-a)">Negative -v_0 -> 0 V</text>
        <text x="500" y="191" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">Halving |v_0| adds +tau * ln(2) escape time</text>
      </svg>
    </div>
  </div>
</template>
