<!--
  Purpose: Spatial 33-bit integer threshold schematic for unsigned comparison (SLTU = ~carry_out)
           showing S_33 = a + ~b + 1 = 2^32 + (a - b) splitting cleanly across threshold 2^32.
  Usage:   Embedded as <UnsignedBorrowThresholdDiagram /> in Chapter 2 Section 3.2.
  Outputs: Interactive unsigned operand presets showing exact S_33 position relative to 2^32,
           Bit 32 carry_out value, and resulting lt_unsigned borrow flag.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

interface ThresholdPreset {
  label: string
  a: number
  b: number
}

const presets: ThresholdPreset[] = [
  { label: '0 vs 1 (Borrow)', a: 0, b: 1 },
  { label: '5 vs 5 (Equal)', a: 5, b: 5 },
  { label: '12 vs 5 (No Borrow)', a: 12, b: 5 },
  { label: '3 vs 9 (Borrow)', a: 3, b: 9 },
]

const selectedIdx = ref<number>(0)
const active = computed(() => presets[selectedIdx.value])

const calc = computed(() => {
  const a = active.value.a >>> 0
  const b = active.value.b >>> 0
  const bInv = (~b) >>> 0
  const diff = a - b
  const s33 = 4294967296 + diff // 2^32 + (a - b)
  const carryOut = diff >= 0 ? 1 : 0
  const ltUnsigned = carryOut ^ 1
  // Normalized marker x within [108, 608] centered around threshold x=358 (2^32)
  const clampedOffset = Math.max(-180, Math.min(180, diff * 18))
  const markerX = 358 + clampedOffset
  return {
    a,
    b,
    bInvHex: `0x${bInv.toString(16).toUpperCase().padStart(8, '0')}`,
    diff,
    s33Label: diff === 0 ? '2^32' : diff > 0 ? `2^32 + ${diff}` : `2^32 - ${Math.abs(diff)}`,
    s33Hex: `0x${s33.toString(16).toUpperCase().padStart(9, '0')}`,
    carryOut,
    ltUnsigned,
    markerX,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Unsigned Comparison Threshold: S33 = 2^32 + (a - b) Split at Bit 32</div>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px">
      <button
        v-for="(p, idx) in presets"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedIdx === idx }"
        @click="selectedIdx = idx"
      >
        {{ p.label }}
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to view the 33-bit threshold number line</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 206"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="33-bit sum S33 number line showing carry_out = 0 below 2^32 and carry_out = 1 at or above 2^32"
      >
        <!-- Left Zone: [1, 2^32 - 1] (a < b, Borrow) -->
        <rect
          x="36"
          y="54"
          width="322"
          height="58"
          rx="6"
          :fill="calc.carryOut === 0 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="calc.carryOut === 0 ? 'var(--hw-amber)' : 'var(--vp-c-divider)'"
          :stroke-width="calc.carryOut === 0 ? 1.8 : 1"
        />
        <text x="197" y="76" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-amber)">
          Borrow Zone: a &lt; b (S33 &lt; 2^32)
        </text>
        <text x="197" y="96" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Bit 32 (carry_out) = 0  =&gt;  lt_unsigned = 1
        </text>

        <!-- Right Zone: [2^32, 2^33 - 1] (a >= b, No Borrow) -->
        <rect
          x="358"
          y="54"
          width="306"
          height="58"
          rx="6"
          :fill="calc.carryOut === 1 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="calc.carryOut === 1 ? 'var(--hw-green)' : 'var(--vp-c-divider)'"
          :stroke-width="calc.carryOut === 1 ? 1.8 : 1"
        />
        <text x="511" y="76" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-green)">
          No-Borrow Zone: a &gt;= b (S33 &gt;= 2^32)
        </text>
        <text x="511" y="96" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Bit 32 (carry_out) = 1  =&gt;  lt_unsigned = 0
        </text>

        <!-- Threshold Divider Line 2^32 -->
        <line x1="358" y1="36" x2="358" y2="128" stroke="var(--vp-c-brand-1)" stroke-width="2" stroke-dasharray="4,2" />
        <text x="358" y="28" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          Threshold = 2^32 (0x1_0000_0000)
        </text>
        <text x="36" y="132" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Min = 1</text>
        <text x="664" y="132" text-anchor="end" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          Max = 2^33 - 1
        </text>

        <!-- Active Value Pin -->
        <circle :cx="calc.markerX" cy="112" r="5" :fill="calc.carryOut === 0 ? 'var(--hw-amber)' : 'var(--hw-green)'" />
        <line
          :x1="calc.markerX"
          y1="117"
          :x2="calc.markerX"
          y2="146"
          :stroke="calc.carryOut === 0 ? 'var(--hw-amber)' : 'var(--hw-green)'"
          stroke-width="2"
        />

        <!-- Readout Footer Card -->
        <rect x="36" y="148" width="628" height="46" rx="6" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="350" y="167" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          a={{ calc.a }} + ~b({{ calc.bInvHex }}) + 1 = {{ calc.s33Label }} ({{ calc.s33Hex }})
        </text>
        <text
          x="350"
          y="184"
          text-anchor="middle"
          font-size="10"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="calc.carryOut === 0 ? 'var(--hw-amber)' : 'var(--hw-green)'"
        >
          Bit 32 carry_out = {{ calc.carryOut }}  |  SLTU (lt_unsigned = ~carry_out) = {{ calc.ltUnsigned }}
        </text>
      </svg>
    </div>
  </div>
</template>
