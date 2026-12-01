<!--
  Purpose: Parallel 8-bit logical vs. arithmetic right-shift schematic feeding kept bits from shared input
           and selecting vacated upper-bit fill (0 vs. b7) through a 2-to-1 multiplexer.
  Usage:   Embedded as <RightShiftComparator /> in Chapter 1 Section 4.2.
  Outputs: Mobile result strip, bit-toggle/distance controls, and parallel srl/sra wire schematic.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import BitToggleRow from '../symbols/BitToggleRow.vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

interface ShiftPreset {
  label: string
  u8: number
}

const presets: ShiftPreset[] = [
  { label: '0xFB (−5 / 251)', u8: 0xfb },
  { label: '0x80 (−128 / 128)', u8: 0x80 },
  { label: '0x2D (+45 / 45)', u8: 0x2d },
  { label: '0x0B (+11)', u8: 0x0b },
]

const inputU8 = ref<number>(0xfb)
const shiftK = ref<number>(1)

function toS8(u: number): number {
  const b = u & 0xff
  return b >= 128 ? b - 256 : b
}

function fmtSigned(s: number): string {
  return s > 0 ? `+${s}` : `${s}`
}

function bitOf(val: number, b: number): number {
  return (val >>> b) & 1
}

function bitX(b: number): number {
  return 130 + (7 - b) * 48
}

const signBit = computed(() => bitOf(inputU8.value, 7))
const inputS8 = computed(() => toS8(inputU8.value))
const logOutU8 = computed(() => (inputU8.value & 0xff) >>> shiftK.value)
const logOutS8 = computed(() => toS8(logOutU8.value))
const arithOutS8 = computed(() => inputS8.value >> shiftK.value)
const arithOutU8 = computed(() => arithOutS8.value & 0xff)
const droppedMask = computed(() => (1 << shiftK.value) - 1)
const droppedRem = computed(() => inputU8.value & droppedMask.value)

const droppedBits = computed(() => {
  const res: { bit: number; val: number }[] = []
  for (let b = shiftK.value - 1; b >= 0; b -= 1) {
    res.push({ bit: b, val: bitOf(inputU8.value, b) })
  }
  return res
})

const keptBits = computed(() => {
  const res: { src: number; dst: number; val: number }[] = []
  for (let dst = 7 - shiftK.value; dst >= 0; dst -= 1) {
    const src = dst + shiftK.value
    res.push({ src, dst, val: bitOf(inputU8.value, src) })
  }
  return res
})

const vacatedBits = computed(() => {
  const res: number[] = []
  for (let b = 7; b >= 8 - shiftK.value; b -= 1) {
    res.push(b)
  }
  return res
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">8-Bit Logical vs. Arithmetic Right Shift Wire Rails</div>
    </div>
    <p class="hw-widget-subtitle">
      Adjust shift distance <code class="hw-mono">k</code> or toggle input bits to see both shifts pull the same kept slice from Input <code class="hw-mono">b</code>, while the fill multiplexer selects 0 vs. <code class="hw-mono">b₇</code>.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--vp-c-text-1)">
        In: U₈={{ inputU8 }} · S₈={{ fmtSigned(inputS8) }} (k={{ shiftK }})
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-ctrl)">
        srl → U₈={{ logOutU8 }} (⌊{{ inputU8 }}/{{ 1 << shiftK }}⌋)
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-active)">
        sra → S₈={{ fmtSigned(arithOutS8) }} (⌊{{ inputS8 }}/{{ 1 << shiftK }}⌋)
      </span>
    </div>

    <div style="display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px">
      <div style="display: flex; flex-wrap: wrap; align-items: center; gap: 8px">
        <select v-model.number="inputU8" class="hw-preset-select" aria-label="Select 8-bit shift preset">
          <option v-for="p in presets" :key="p.label" :value="p.u8">{{ p.label }}</option>
        </select>
        <div class="hw-preset-pills is-collapsible" style="flex: 1">
          <button
            v-for="p in presets"
            :key="p.label"
            type="button"
            class="hw-btn hw-mono"
            :class="{ active: inputU8 === p.u8 }"
            @click="inputU8 = p.u8"
          >
            {{ p.label }}
          </button>
        </div>
        <div style="display: flex; align-items: center; gap: 8px">
          <span class="hw-mono" style="font-size: 12px; font-weight: 700; color: var(--vp-c-text-2)">
            k = {{ shiftK }} (÷ 2<sup>{{ shiftK }}</sup> = {{ 1 << shiftK }}):
          </span>
          <input v-model.number="shiftK" type="range" min="0" max="4" step="1" style="width: 110px; accent-color: var(--vp-c-brand-1)" />
        </div>
      </div>
      <BitToggleRow v-model="inputU8" label="Input b" bit-prefix="b" :width="8" accent-color="var(--hw-sig-active)" />
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to inspect kept rails, dropped bits, and fill selector</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 324"
        class="hw-svg-diagram"
        style="min-width: 550px"
        role="img"
        aria-label="Parallel 8-bit right shift diagram where both srl and sra tap Input b directly and only a fill selector differs between 0 and b7"
      >
        <HwSvgDefs prefix="ch1-rshift" />

        <!-- Bit Headers -->
        <text
          v-for="b in [7, 6, 5, 4, 3, 2, 1, 0]"
          :key="`hdr-${b}`"
          :x="bitX(b)"
          y="16"
          text-anchor="middle"
          font-size="9.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="b === 7 ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
        >
          Bit {{ b }}
        </text>

        <!-- ROW 1: SHARED INPUT b -->
        <text x="10" y="42" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">Input b</text>
        <text x="10" y="55" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Bits 7..0</text>

        <g v-for="b in [7, 6, 5, 4, 3, 2, 1, 0]" :key="`src-${b}`">
          <rect
            :x="bitX(b) - 18"
            y="24"
            width="36"
            height="32"
            rx="6"
            :fill="b < shiftK ? 'rgba(217, 119, 6, 0.14)' : b === 7 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="b < shiftK ? 'var(--hw-sig-ctrl)' : b === 7 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            stroke-width="1.5"
          />
          <text
            :x="bitX(b)"
            y="45"
            text-anchor="middle"
            font-size="13.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="b < shiftK ? 'var(--hw-sig-ctrl)' : b === 7 ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'"
          >
            {{ bitOf(inputU8, b) }}
          </text>
        </g>

        <!-- Dropped Remainder Bin -->
        <rect x="518" y="24" width="152" height="58" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-ctrl)" stroke-width="1.4" stroke-dasharray="4 2" />
        <text x="594" y="42" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-ctrl)">
          Dropped Bits
        </text>
        <text x="594" y="58" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ shiftK === 0 ? 'None (rem = 0)' : `${droppedBits.map((d) => d.val).join('')} (rem = ${droppedRem})` }}
        </text>
        <text x="594" y="73" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ shiftK === 0 ? 'k = 0 drops 0 bits' : shiftK === 1 ? 'Bit 0 dropped' : `Bits ${shiftK - 1}..0 dropped` }}
        </text>
        <path
          v-if="shiftK > 0"
          :d="`M ${bitX(0) + 18} 40 L 514 40`"
          fill="none"
          stroke="var(--hw-sig-ctrl)"
          stroke-width="2"
          marker-end="url(#ch1-rshift-arrow-ctrl)"
        />

        <!-- PARALLEL TAP RAILS: Kept bits from Input b directly feed BOTH Logical (srl) and Arith (sra) -->
        <g v-for="item in keptBits" :key="`tap-${item.src}`">
          <path
            :d="`M ${bitX(item.src)} 56 L ${bitX(item.dst)} 110`"
            fill="none"
            stroke="var(--vp-c-text-2)"
            stroke-width="1.5"
            marker-end="url(#ch1-rshift-arrow-muted)"
          />
          <path
            :d="`M ${bitX(item.src)} 56 L ${bitX(item.src)} 68 L ${bitX(item.dst) + 24} 102 L ${bitX(item.dst) + 24} 218 L ${bitX(item.dst) + 8} 218 L ${bitX(item.dst) + 8} 230`"
            fill="none"
            stroke="var(--hw-sig-a)"
            stroke-width="1.4"
            stroke-dasharray="3 2"
            marker-end="url(#ch1-rshift-arrow-a)"
          />
        </g>

        <!-- Zero Fill Rail for Logical Right Shift -->
        <g v-if="shiftK > 0">
          <rect x="10" y="78" width="66" height="22" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
          <text x="43" y="93" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            0-Fill
          </text>
          <path :d="`M 76 89 L ${bitX(8 - shiftK)} 89`" fill="none" stroke="var(--vp-c-text-3)" stroke-width="1.8" stroke-dasharray="3 2" />
          <line
            v-for="vb in vacatedBits"
            :key="`zfill-${vb}`"
            :x1="bitX(vb)"
            y1="89"
            :x2="bitX(vb)"
            y2="112"
            stroke="var(--vp-c-text-3)"
            stroke-width="1.8"
            stroke-dasharray="3 2"
            marker-end="url(#ch1-rshift-arrow-muted)"
          />
        </g>

        <!-- ROW 2: LOGICAL RIGHT SHIFT -->
        <text x="10" y="131" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">Logical (srl)</text>
        <text x="10" y="144" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Fill = 0</text>

        <g v-for="b in [7, 6, 5, 4, 3, 2, 1, 0]" :key="`log-${b}`">
          <rect
            :x="bitX(b) - 18"
            y="115"
            width="36"
            height="32"
            rx="6"
            :fill="b > 7 - shiftK ? 'var(--vp-c-bg-soft)' : 'var(--vp-c-bg)'"
            :stroke="b > 7 - shiftK ? 'var(--vp-c-text-3)' : 'var(--vp-c-divider)'"
            stroke-width="1.4"
          />
          <text
            :x="bitX(b)"
            y="136"
            text-anchor="middle"
            font-size="13.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="b > 7 - shiftK ? 'var(--vp-c-text-2)' : 'var(--vp-c-text-1)'"
          >
            {{ bitOf(logOutU8, b) }}
          </text>
        </g>

        <rect x="518" y="109" width="152" height="44" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="594" y="126" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          U₈ = {{ logOutU8 }} = ⌊{{ inputU8 }}/{{ 1 << shiftK }}⌋
        </text>
        <text
          x="594"
          y="144"
          text-anchor="middle"
          font-size="9.5"
          font-weight="600"
          :fill="signBit && shiftK > 0 ? 'var(--hw-sig-critical)' : 'var(--vp-c-text-2)'"
        >
          {{ signBit && shiftK > 0 ? `S₈ flips to +${logOutS8}!` : `S₈ = ${fmtSigned(logOutS8)}` }}
        </text>

        <!-- Divider -->
        <line x1="10" y1="166" x2="670" y2="166" stroke="var(--vp-c-divider)" stroke-width="1" stroke-dasharray="4 3" />

        <!-- FILL MULTIPLEXER WITH EXPLICIT INPUT WIRES & SELECT WIRE -->
        <g v-if="shiftK > 0">
          <line x1="10" y1="183" x2="28" y2="183" stroke="var(--vp-c-text-3)" stroke-width="1.5" />
          <line x1="10" y1="199" x2="28" y2="199" stroke="var(--hw-sig-active)" stroke-width="1.6" />
          <LogicGateSymbol
            type="MUX2"
            :x="28"
            :y="172"
            :width="70"
            :height="38"
            label="Fill"
            :in-labels="['0', 'b₇']"
            select-label="sra"
            :select-wire="true"
          />
          <path
            :d="`M 98 191 L ${bitX(8 - shiftK)} 191`"
            fill="none"
            stroke="var(--hw-sig-active)"
            stroke-width="2"
          />
          <line
            v-for="vb in vacatedBits"
            :key="`sfill-${vb}`"
            :x1="bitX(vb)"
            y1="191"
            :x2="bitX(vb)"
            y2="231"
            stroke="var(--hw-sig-active)"
            stroke-width="2"
            marker-end="url(#ch1-rshift-arrow-active)"
          />
        </g>

        <!-- ROW 3: ARITHMETIC RIGHT SHIFT -->
        <text x="10" y="254" font-size="11" font-weight="700" fill="var(--hw-sig-active)">Arith. (sra)</text>
        <text x="10" y="268" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Fill = b₇ ({{ signBit }})</text>

        <g v-for="b in [7, 6, 5, 4, 3, 2, 1, 0]" :key="`arith-${b}`">
          <rect
            :x="bitX(b) - 18"
            y="234"
            width="36"
            height="32"
            rx="6"
            :fill="b > 7 - shiftK ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="b > 7 - shiftK ? 'var(--hw-sig-active)' : 'var(--hw-sig-a)'"
            stroke-width="1.5"
          />
          <text
            :x="bitX(b)"
            y="255"
            text-anchor="middle"
            font-size="13.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="b > 7 - shiftK ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'"
          >
            {{ bitOf(arithOutU8, b) }}
          </text>
        </g>

        <rect x="518" y="228" width="152" height="44" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.4" />
        <text x="594" y="245" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          S₈ = {{ fmtSigned(arithOutS8) }} = ⌊{{ inputS8 }}/{{ 1 << shiftK }}⌋
        </text>
        <text x="594" y="263" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          U₈ = {{ arithOutU8 }} (0x{{ arithOutU8.toString(16).toUpperCase().padStart(2, '0') }})
        </text>

        <text x="340" y="308" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
          {{
            shiftK === 0
              ? 'At k = 0, both shifts read Bits 7..0 unchanged.'
              : `Both shifts route Bits 7..${shiftK} from Input b in parallel; only the fill selector (0 vs. b₇) diverges across ${shiftK === 1 ? 'Bit 7' : `Bits 7..${8 - shiftK}`}.`
          }}
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">
      Both <code class="hw-mono">srl</code> and <code class="hw-mono">sra</code> pull kept bits directly from Input <code class="hw-mono">b</code> in parallel—neither feeds the other—while the upper fill selector injects 0 for unsigned floor division or sign bit <code class="hw-mono">b₇</code> for signed floor division.
    </p>
  </div>
</template>
