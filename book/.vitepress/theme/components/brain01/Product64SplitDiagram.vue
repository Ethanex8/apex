<!--
  Purpose: Single 64-bit aligned product bar comparing divergent upper 32 bits (mulh/mulhsu/mulhu)
           against shared lower 32 bits (mul) with zero premature H/L/P algebra symbols.
  Usage:   Embedded as <Product64SplitDiagram /> in Chapter 1 Section 4.5.
  Outputs: Interactive instruction toggle, mobile result strip, and 64-bit aligned Bits 63..0 strip.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

interface MulCase {
  op: 'mulh' | 'mulhsu' | 'mulhu'
  modes: string
  exactExpr: string
  hiHex: string
  color: string
  note: string
}

const cases: MulCase[] = [
  {
    op: 'mulh',
    modes: 'Signed S₃₂ × Signed S₃₂',
    exactExpr: '(−1) × (−2³¹) = +2³¹',
    hiHex: '0x0000_0000',
    color: 'var(--hw-sig-active)',
    note: 'Both operands sign-extend cleanly: +2³¹ fits purely in Bit 31 (lower half = 0x8000_0000), leaving upper half 0x0000_0000.',
  },
  {
    op: 'mulhsu',
    modes: 'Signed S₃₂ × Unsigned U₃₂',
    exactExpr: '(−1) × (+2³¹) = −2³¹',
    hiHex: '0xFFFF_FFFF',
    color: 'var(--hw-sig-b)',
    note: 'Negative −2³¹ sign-extends across Bits 63..32 as 0xFFFF_FFFF while keeping Bits 31..0 = 0x8000_0000 unchanged.',
  },
  {
    op: 'mulhu',
    modes: 'Unsigned U₃₂ × Unsigned U₃₂',
    exactExpr: '(2³² − 1) × (2³¹) = 2⁶³ − 2³¹',
    hiHex: '0x7FFF_FFFF',
    color: 'var(--hw-sig-ctrl)',
    note: 'Both MSB corrections carry 2³² factors into Bits 63..32 (= 0x7FFF_FFFF), while Bits 31..0 stay invariant at 0x8000_0000.',
  },
]

const selectedOp = ref<'mulh' | 'mulhsu' | 'mulhu'>('mulhsu')
const active = computed(() => cases.find((c) => c.op === selectedOp.value) ?? cases[0])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title"><span>64-Bit Product Bar: Divergent Bits 63..32 vs. Shared <code class="hw-mono">mul</code> (Bits 31..0)</span></div>
    </div>
    <p class="hw-widget-subtitle">
      Toggle between <code class="hw-mono">mulh</code>, <code class="hw-mono">mulhsu</code>, and <code class="hw-mono">mulhu</code> on <code class="hw-mono">rs1 = 0xFFFF_FFFF</code> × <code class="hw-mono">rs2 = 0x8000_0000</code> to compare upper halves against shared <code class="hw-mono">mul</code>.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700" :style="{ color: active.color }">
        {{ active.op }} → {{ active.hiHex }}
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-a)">
        mul → 0x8000_0000
      </span>
      <span class="hw-mono" style="color: var(--vp-c-text-2)">
        {{ active.exactExpr }}
      </span>
    </div>

    <div class="hw-preset-pills" style="margin-bottom: 10px">
      <button
        v-for="c in cases"
        :key="c.op"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedOp === c.op }"
        @click="selectedOp = c.op"
      >
        {{ c.op }} ({{ c.modes }})
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to inspect all 64 bits of the product</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 184"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="Aligned 64-bit product bar split at Bit 32/31 seam showing mode-dependent upper half Bits 63..32 and invariant lower half Bits 31..0"
      >
        <HwSvgDefs prefix="ch1-prod64" />

        <!-- Input Operands -->
        <rect x="12" y="8" width="314" height="38" rx="6" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="169" y="24" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          rs1 = 0xFFFF_FFFF
        </text>
        <text x="169" y="40" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          S₃₂ = −1 · U₃₂ = 2³² − 1
        </text>

        <rect x="354" y="8" width="314" height="38" rx="6" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="511" y="24" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          rs2 = 0x8000_0000
        </text>
        <text x="511" y="40" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          S₃₂ = −2³¹ · U₃₂ = +2³¹
        </text>

        <!-- Single 64-bit aligned product bar -->
        <line x1="340" y1="62" x2="340" y2="152" stroke="var(--vp-c-text-2)" stroke-width="1.6" stroke-dasharray="4 3" />
        <text x="340" y="60" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">
          Bit 32 | Bit 31 Seam
        </text>

        <rect
          x="12"
          y="74"
          width="320"
          height="64"
          rx="8"
          fill="var(--vp-c-brand-soft)"
          :stroke="active.color"
          stroke-width="2"
        />
        <text x="172" y="92" text-anchor="middle" font-size="10" font-weight="700" :fill="active.color">
          Bits 63..32 — {{ active.op }} Upper 32 Bits
        </text>
        <text x="172" y="114" text-anchor="middle" font-size="14" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="active.color">
          {{ active.hiHex }}
        </text>
        <text x="172" y="130" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          Sign corrections carry 2³² factors here
        </text>

        <rect
          x="348"
          y="74"
          width="320"
          height="64"
          rx="8"
          fill="var(--vp-c-bg)"
          stroke="var(--hw-sig-a)"
          stroke-width="2"
        />
        <text x="508" y="92" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-a)">
          Bits 31..0 — Shared mul Lower 32 Bits
        </text>
        <text x="508" y="114" text-anchor="middle" font-size="14" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          0x8000_0000
        </text>
        <text x="508" y="130" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          Identical across mulh, mulhsu, and mulhu
        </text>

        <text x="340" y="172" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
          Full 64-bit product = {{ active.exactExpr }} → {{ active.hiHex }}_8000_0000
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">{{ active.note }}</p>
  </div>
</template>
