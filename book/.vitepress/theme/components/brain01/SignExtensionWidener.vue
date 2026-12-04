<!--
  Purpose: Responsive dual-panel wire schematic comparing 4-to-8-bit zero extension vs. sign extension
           so both panels display cleanly side-by-side on desktop and stack vertically on mobile.
  Usage:   Embedded as <SignExtensionWidener /> in Chapter 1 Section 3.4.
  Outputs: Mobile-first result strip, shared BitToggleRow, and two self-fitting SVG wire panels.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { fmtHexByte, signExtend } from '../../lib/bitFormat.ts'
import BitToggleRow from '../symbols/BitToggleRow.vue'

const bits4 = ref<number>(0b1011)

const presets = [
  { label: '+5 (0101)', val: 0b0101 },
  { label: '−5 (1011)', val: 0b1011 },
  { label: '−1 (1111)', val: 0b1111 },
  { label: '−8 (1000)', val: 0b1000 },
  { label: '+7 (0111)', val: 0b0111 },
]

const signBit = computed(() => (bits4.value >> 3) & 1)
const u4 = computed(() => bits4.value & 0xf)
const s4 = computed(() => signExtend(u4.value, 4))

const zextBits = computed(() =>
  Array.from({ length: 8 }, (_, idx) => {
    const bitIdx = 7 - idx
    return bitIdx >= 4 ? 0 : (bits4.value >> bitIdx) & 1
  }),
)

const sextBits = computed(() =>
  Array.from({ length: 8 }, (_, idx) => {
    const bitIdx = 7 - idx
    return bitIdx >= 4 ? signBit.value : (bits4.value >> bitIdx) & 1
  }),
)

const zextU8 = computed(() => u4.value)
const sextU8 = computed(() => signExtend(u4.value, 4) & 0xff)
const sextS8 = computed(() => s4.value)

/** Format a small signed integer with explicit `+` prefix when positive. */
function fmtSigned(v: number): string {
  return v > 0 ? `+${v}` : `${v}`
}

/** Map 0-indexed bit position (`7..0`) to horizontal SVG column center coordinate. */
function laneX(bitPos: number): number {
  return 28 + (7 - bitPos) * 36
}
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Zero Extension vs. Sign Extension Wire Copying (4-Bit → 8-Bit)</div>
    </div>
    <p class="hw-widget-subtitle">
      Toggle the 4-bit input (Bits 3..0) to see why grounding upper bits preserves unsigned <code class="hw-mono">U₄</code>, whereas copying Bit 3 preserves signed <code class="hw-mono">S₄</code>.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--vp-c-text-1)">
        4-Bit: U₄={{ u4 }} · S₄={{ fmtSigned(s4) }}
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-ctrl)">
        Zero-Ext → {{ fmtHexByte(zextU8) }} (U₈={{ zextU8 }}, S₈={{ fmtSigned(zextU8) }})
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-a)">
        Sign-Ext → {{ fmtHexByte(sextU8) }} (S₈={{ fmtSigned(sextS8) }})
      </span>
    </div>

    <div style="display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px">
      <div class="hw-preset-pills">
        <button
          v-for="p in presets"
          :key="p.label"
          type="button"
          class="hw-btn hw-mono"
          :class="{ active: bits4 === p.val }"
          @click="bits4 = p.val"
        >
          {{ p.label }}
        </button>
      </div>
      <BitToggleRow v-model="bits4" label="Input v" bit-prefix="b" accent-color="var(--hw-sig-active)" />
    </div>

    <!-- Responsive 2-panel grid: side-by-side on desktop, stacked cleanly on mobile so Sign Extension stays visible -->
    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 12px">
      <!-- PANEL 1: ZERO EXTENSION -->
      <svg
        viewBox="0 0 308 214"
        class="hw-svg-diagram"
        role="img"
        aria-label="Zero extension wiring tying upper Bits 7..4 to constant 0"
      >
        <rect x="4" y="4" width="300" height="206" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="154" y="24" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">
          Zero Extension (Bits 7..4 = 0)
        </text>

        <rect x="14" y="36" width="128" height="24" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="78" y="52" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          Constant 0 Rail
        </text>
        <line
          v-for="b in [7, 6, 5, 4]"
          :key="`zr-${b}`"
          :x1="laneX(b)"
          y1="60"
          :x2="laneX(b)"
          y2="112"
          stroke="var(--vp-c-text-3)"
          stroke-width="1.8"
          stroke-dasharray="3 2"
        />

        <g v-for="b in [3, 2, 1, 0]" :key="`z-in-${b}`">
          <rect :x="laneX(b) - 13" y="36" width="26" height="24" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
          <text :x="laneX(b)" y="52" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            {{ (bits4 >> b) & 1 }}
          </text>
          <line :x1="laneX(b)" y1="60" :x2="laneX(b)" y2="112" stroke="var(--vp-c-text-2)" stroke-width="2" />
        </g>

        <g v-for="(val, idx) in zextBits" :key="`z-out-${idx}`">
          <rect
            :x="laneX(7 - idx) - 13"
            y="114"
            width="26"
            height="28"
            rx="5"
            :fill="idx < 4 ? 'var(--vp-c-bg-soft)' : 'var(--vp-c-bg)'"
            :stroke="idx < 4 ? 'var(--vp-c-text-3)' : 'var(--hw-sig-active)'"
            stroke-width="1.4"
          />
          <text :x="laneX(7 - idx)" y="133" text-anchor="middle" font-size="12" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="idx < 4 ? 'var(--vp-c-text-2)' : 'var(--vp-c-text-1)'">
            {{ val }}
          </text>
          <text :x="laneX(7 - idx)" y="156" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            b{{ 7 - idx }}
          </text>
        </g>

        <text x="154" y="179" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          U₈ = {{ zextU8 }} ({{ fmtHexByte(zextU8) }}) · S₈ = {{ fmtSigned(zextU8) }}
        </text>
        <text x="154" y="198" text-anchor="middle" font-size="10" font-weight="600" :fill="signBit ? 'var(--hw-sig-critical)' : 'var(--hw-sig-a)'">
          {{ signBit ? 'Preserves U₄, shifts negative S₄ by +16' : 'Non-negative: preserves both U₄ and S₄' }}
        </text>
      </svg>

      <!-- PANEL 2: SIGN EXTENSION -->
      <svg
        viewBox="0 0 308 214"
        class="hw-svg-diagram"
        role="img"
        aria-label="Sign extension wiring copying Bit 3 passively into upper Bits 7..4"
      >
        <rect x="4" y="4" width="300" height="206" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.4" />
        <text x="154" y="24" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">
          Sign Extension (Copy Bit 3 = {{ signBit }})
        </text>

        <path
          :d="`M ${laneX(3)} 60 L ${laneX(3)} 86 L ${laneX(7)} 86 L ${laneX(7)} 112 M ${laneX(6)} 86 L ${laneX(6)} 112 M ${laneX(5)} 86 L ${laneX(5)} 112 M ${laneX(4)} 86 L ${laneX(4)} 112`"
          fill="none"
          :stroke="signBit ? 'var(--hw-sig-active)' : 'var(--hw-sig-a)'"
          stroke-width="2.2"
          stroke-linejoin="round"
        />
        <circle :cx="laneX(3)" cy="86" r="4" :fill="signBit ? 'var(--hw-sig-active)' : 'var(--hw-sig-a)'" />
        <text x="86" y="78" text-anchor="middle" font-size="9.5" font-weight="700" :fill="signBit ? 'var(--hw-sig-active)' : 'var(--hw-sig-a)'">
          Wire copy b₃ = {{ signBit }}
        </text>

        <g v-for="b in [3, 2, 1, 0]" :key="`s-in-${b}`">
          <rect
            :x="laneX(b) - 13"
            y="36"
            width="26"
            height="24"
            rx="5"
            :fill="b === 3 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
            :stroke="b === 3 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="b === 3 ? 1.8 : 1.2"
          />
          <text :x="laneX(b)" y="52" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="b === 3 ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'">
            {{ (bits4 >> b) & 1 }}
          </text>
          <line :x1="laneX(b)" y1="60" :x2="laneX(b)" y2="112" :stroke="b === 3 ? (signBit ? 'var(--hw-sig-active)' : 'var(--hw-sig-a)') : 'var(--vp-c-text-2)'" stroke-width="2" />
        </g>

        <g v-for="(val, idx) in sextBits" :key="`s-out-${idx}`">
          <rect
            :x="laneX(7 - idx) - 13"
            y="114"
            width="26"
            height="28"
            rx="5"
            :fill="idx < 4 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="idx < 4 ? (signBit ? 'var(--hw-sig-active)' : 'var(--hw-sig-a)') : 'var(--vp-c-divider)'"
            stroke-width="1.4"
          />
          <text :x="laneX(7 - idx)" y="133" text-anchor="middle" font-size="12" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="idx < 4 ? (signBit ? 'var(--hw-sig-active)' : 'var(--hw-sig-a)') : 'var(--vp-c-text-1)'">
            {{ val }}
          </text>
          <text :x="laneX(7 - idx)" y="156" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            b{{ 7 - idx }}
          </text>
        </g>

        <text x="154" y="179" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          S₈ = {{ fmtSigned(sextS8) }} ({{ fmtHexByte(sextU8) }}) · U₈ = {{ sextU8 }}
        </text>
        <text x="154" y="198" text-anchor="middle" font-size="10" font-weight="600" fill="var(--hw-sig-a)">
          Preserves signed S₄ = {{ fmtSigned(s4) }} across all widths
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">
      Widening requires zero gates—just passive wire splits tying Bits 7..4 either to 0 for unsigned <code class="hw-mono">U₈ = U₄</code> or to sign wire <code class="hw-mono">b₃</code> for signed <code class="hw-mono">S₈ = S₄</code>.
    </p>
  </div>
</template>
