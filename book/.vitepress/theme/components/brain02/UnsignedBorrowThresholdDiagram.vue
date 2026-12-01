<!--
  Purpose: Scaled 33-bit integer number-line diagram for unsigned comparison (SLTU = ~carry_out)
           showing Σ₃₃ = 2^32 + (a - b) across [0, 2^33] plus a zoomed 2^32 ± 8 boundary inset.
  Usage:   Embedded as <UnsignedBorrowThresholdDiagram /> in Chapter 2 Section 3.
  Outputs: Presets, mobile-first readout strip, and scaled number-line SVG with zoomed boundary inset.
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
  { label: '0 vs 0x8000_0000', a: 0, b: 0x8000_0000 },
  { label: '0xFFFF_FFFF vs 0', a: 0xffff_ffff, b: 0 },
]

const selectedIdx = ref<number>(0)
const active = computed(() => presets[selectedIdx.value])

function fmtHex32(val: number): string {
  const s = (val >>> 0).toString(16).toUpperCase().padStart(8, '0')
  return `0x${s.slice(0, 4)}_${s.slice(4)}`
}

function fmtHex33(val: number): string {
  const top = Math.floor(val / 4294967296)
  const low = (val % 4294967296) >>> 0
  const s = low.toString(16).toUpperCase().padStart(8, '0')
  return `0x${top}_${s.slice(0, 4)}_${s.slice(4)}`
}

const calc = computed(() => {
  const a = active.value.a >>> 0
  const b = active.value.b >>> 0
  const bInv = (~b) >>> 0
  const diff = a - b
  const TWO32 = 4294967296
  const s33 = TWO32 + diff // [1, 2^33 - 1]
  const carryOut = diff >= 0 ? 1 : 0
  const ltUnsigned = carryOut ^ 1
  // Axis spans [0, 2^33] horizontally across x in [50, 650] with 2^32 at exact center x=350.
  const frac = s33 / (2 * TWO32)
  const markerX = Math.max(56, Math.min(644, 50 + frac * 600))
  // Zoomed inset covers [2^32 - 8, 2^32 + 8] across x in [230, 470] (15 px per integer step).
  const inZoomRange = diff >= -8 && diff <= 8
  const zoomX = inZoomRange ? 350 + diff * 15 : diff < -8 ? 230 : 470
  const zoomLabel =
    diff === 0
      ? 'Σ₃₃ = 2³² (on boundary)'
      : diff > 0
        ? diff <= 8
          ? `Σ₃₃ = 2³² + ${diff}`
          : 'out right (> 2³² + 8) ▶'
        : diff >= -8
          ? `Σ₃₃ = 2³² − ${Math.abs(diff)}`
          : '◀ out left (< 2³² − 8)'
  return {
    a,
    b,
    bInvHex: fmtHex32(bInv),
    diff,
    s33Label: diff === 0 ? '2³²' : diff > 0 ? `2³² + ${diff}` : `2³² − ${Math.abs(diff)}`,
    s33Hex: fmtHex33(s33),
    carryOut,
    ltUnsigned,
    markerX,
    inZoomRange,
    zoomX,
    zoomLabel,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Unsigned Comparison Threshold (Bit 32 Carry Out)</div>
    </div>
    <div class="hw-widget-subtitle">
      Compare pairs across [0, 2³³] and the zoomed 2³² ± 8 window to see Σ₃₃ = 2³² + (a − b) cross 2³²
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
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

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--vp-c-text-1)">Σ₃₃ = {{ calc.s33Label }} ({{ calc.s33Hex }})</span>
      <span :style="{ color: calc.carryOut === 0 ? 'var(--hw-sig-carry)' : 'var(--hw-sig-a)', fontWeight: 700 }">
        carry_out={{ calc.carryOut }} → lt_unsigned={{ calc.ltUnsigned }}
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to view the scaled 33-bit number line</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 236"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="Scaled 33-bit number line from 0 to 2^33 with center threshold tick at 2^32 and zoomed boundary inset"
      >
        <!-- Zone Highlights above Number Line -->
        <rect
          x="50"
          y="38"
          width="300"
          height="50"
          rx="6"
          :fill="calc.carryOut === 0 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="calc.carryOut === 0 ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="calc.carryOut === 0 ? 1.8 : 1"
        />
        <text x="200" y="58" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-carry)">
          Borrow Zone: a &lt; b (Σ₃₃ &lt; 2³²)
        </text>
        <text x="200" y="76" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Bit 32 = 0 ⇒ lt_unsigned = 1
        </text>

        <rect
          x="350"
          y="38"
          width="300"
          height="50"
          rx="6"
          :fill="calc.carryOut === 1 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="calc.carryOut === 1 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
          :stroke-width="calc.carryOut === 1 ? 1.8 : 1"
        />
        <text x="500" y="58" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-a)">
          No-Borrow Zone: a ≥ b (Σ₃₃ ≥ 2³²)
        </text>
        <text x="500" y="76" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Bit 32 = 1 ⇒ lt_unsigned = 0
        </text>

        <!-- True Number-Line Axis + Ticks at 0, 2^31, 2^32, 3*2^31, 2^33 -->
        <line x1="50" y1="112" x2="650" y2="112" stroke="var(--vp-c-text-2)" stroke-width="2" />
        <line x1="50" y1="104" x2="50" y2="120" stroke="var(--vp-c-text-2)" stroke-width="1.8" />
        <line x1="200" y1="107" x2="200" y2="117" stroke="var(--vp-c-text-3)" stroke-width="1.4" />
        <line x1="350" y1="26" x2="350" y2="122" stroke="var(--hw-sig-active)" stroke-width="2" stroke-dasharray="4,2" />
        <line x1="500" y1="107" x2="500" y2="117" stroke="var(--vp-c-text-3)" stroke-width="1.4" />
        <line x1="650" y1="104" x2="650" y2="120" stroke="var(--vp-c-text-2)" stroke-width="1.8" />

        <text x="350" y="20" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          Threshold 2³² (0x1_0000_0000)
        </text>
        <text x="50" y="137" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">0</text>
        <text x="200" y="137" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2³¹</text>
        <text x="350" y="137" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">2³²</text>
        <text x="500" y="137" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">3·2³¹</text>
        <text x="650" y="137" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2³³</text>

        <!-- Scaled Value Marker on Axis -->
        <circle :cx="calc.markerX" cy="112" r="5.5" :fill="calc.carryOut === 0 ? 'var(--hw-sig-carry)' : 'var(--hw-sig-a)'" stroke="var(--vp-c-bg)" stroke-width="1.2" />
        <text
          :x="calc.markerX"
          y="155"
          text-anchor="middle"
          font-size="9.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="calc.carryOut === 0 ? 'var(--hw-sig-carry)' : 'var(--hw-sig-a)'"
        >
          Σ₃₃ = {{ calc.s33Hex }}
        </text>

        <!-- Magnifier connectors + Zoomed 2^32 ± 8 Boundary Inset -->
        <line x1="344" y1="160" x2="150" y2="176" stroke="var(--vp-c-divider)" stroke-width="1" stroke-dasharray="3,2" />
        <line x1="356" y1="160" x2="550" y2="176" stroke="var(--vp-c-divider)" stroke-width="1" stroke-dasharray="3,2" />
        <rect x="150" y="176" width="400" height="54" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="160" y="209" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">
          Zoom (±8)
        </text>
        <line x1="230" y1="206" x2="470" y2="206" stroke="var(--vp-c-text-2)" stroke-width="1.6" />
        <line x1="230" y1="201" x2="230" y2="211" stroke="var(--vp-c-text-3)" stroke-width="1.4" />
        <line x1="350" y1="196" x2="350" y2="214" stroke="var(--hw-sig-active)" stroke-width="1.8" stroke-dasharray="3,2" />
        <line x1="470" y1="201" x2="470" y2="211" stroke="var(--vp-c-text-3)" stroke-width="1.4" />
        <text x="230" y="191" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2³²−8</text>
        <text x="350" y="191" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">2³²</text>
        <text x="470" y="191" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2³²+8</text>
        <circle
          :cx="calc.zoomX"
          cy="206"
          r="5"
          :fill="calc.carryOut === 0 ? 'var(--hw-sig-carry)' : 'var(--hw-sig-a)'"
          stroke="var(--vp-c-bg)"
          stroke-width="1.2"
        />
        <text
          :x="calc.zoomX"
          y="223"
          text-anchor="middle"
          font-size="9.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="calc.carryOut === 0 ? 'var(--hw-sig-carry)' : 'var(--hw-sig-a)'"
        >
          {{ calc.zoomLabel }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption hw-mono">
      a={{ calc.a }} + ~b({{ calc.bInvHex }}) + 1 = {{ calc.s33Label }} → carry_out={{ calc.carryOut }}, lt_unsigned={{ calc.ltUnsigned }}.
    </div>
  </div>
</template>
