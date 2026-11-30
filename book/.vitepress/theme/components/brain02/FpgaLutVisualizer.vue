<!--
  Purpose: Interactive Gowin GW2A 4-input Look-Up Table (LUT4) visualizer demonstrating how
           functions with varying CMOS transistor counts occupy one identical 16-bit SRAM LUT4.
  Usage:   Embedded as <FpgaLutVisualizer /> in Chapter 2 Section 1.
  Outputs: Function selector, BitToggleRow for I3..I0, mobile result strip, and >=9.5pt SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import BitToggleRow from '../symbols/BitToggleRow.vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

type LutFunc = 'AND' | 'XOR' | 'MUX2' | 'XOR3'

interface LutSpec {
  id: LutFunc
  label: string
  cmosCount: string
  formula: string
  evalFn: (i3: number, i2: number, i1: number, i0: number) => number
}

const SPECS: LutSpec[] = [
  {
    id: 'AND',
    label: '2-Input AND',
    cmosCount: '6T CMOS',
    formula: 'F = I1 · I0',
    evalFn: (_i3, _i2, i1, i0) => i1 & i0,
  },
  {
    id: 'XOR',
    label: '2-Input XOR',
    cmosCount: '12T CMOS',
    formula: 'F = I1 ⊕ I0',
    evalFn: (_i3, _i2, i1, i0) => i1 ^ i0,
  },
  {
    id: 'MUX2',
    label: '2-to-1 MUX',
    cmosCount: '12T CMOS',
    formula: 'F = I2 ? I1 : I0',
    evalFn: (_i3, i2, i1, i0) => (i2 ? i1 : i0),
  },
  {
    id: 'XOR3',
    label: '3-Input Odd Parity',
    cmosCount: '24T CMOS',
    formula: 'F = I2 ⊕ I1 ⊕ I0',
    evalFn: (_i3, i2, i1, i0) => i2 ^ i1 ^ i0,
  },
]

const selectedId = ref<LutFunc>('MUX2')
const inputs = ref<number>(0b0110)

const activeSpec = computed<LutSpec>(() => SPECS.find((s) => s.id === selectedId.value) ?? SPECS[0])

const rows = computed(() => {
  const list = []
  for (let addr = 0; addr < 16; addr++) {
    const i3 = (addr >> 3) & 1
    const i2 = (addr >> 2) & 1
    const i1 = (addr >> 1) & 1
    const i0 = (addr >> 0) & 1
    const bitVal = activeSpec.value.evalFn(i3, i2, i1, i0)
    const rowY = 30 + addr * 17
    list.push({
      addr,
      bin: addr.toString(2).padStart(4, '0'),
      bitVal,
      active: addr === inputs.value,
      rowY,
    })
  }
  return list
})

const activeRow = computed(() => rows.value[inputs.value] ?? rows.value[0])
const outBit = computed<number>(() => activeRow.value.bitVal)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Gowin GW2A 4-Input Look-Up Table (LUT4) SRAM Cell</div>
    </div>
    <div class="hw-widget-subtitle">
      Switch logic functions and toggle address inputs I3..I0 to compare custom CMOS transistor counts against uniform LUT4 lookup
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Function:</span>
      <button
        v-for="s in SPECS"
        :key="s.id"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedId === s.id }"
        @click="selectedId = s.id"
      >
        {{ s.label }}
      </button>
    </div>

    <div style="margin-bottom: 8px">
      <BitToggleRow v-model="inputs" label="Addr:" bit-prefix="I" accent-color="var(--hw-sig-ctrl)" />
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-ctrl)">Row {{ inputs }} (0b{{ inputs.toString(2).padStart(4, '0') }})</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">Output F = {{ outBit }}</span>
      <span style="color: var(--vp-c-text-2)">{{ activeSpec.cmosCount }} → 1 × LUT4</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace all 16 SRAM rows into the 16:1 selector MUX</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 318"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="Single-column 16-row FPGA LUT4 SRAM memory bank feeding a 16-to-1 multiplexer addressed by I3..I0"
      >
        <HwSvgDefs prefix="lut" />

        <text x="90" y="18" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">
          16-Bit SRAM Config Memory
        </text>
        <text x="365" y="18" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">
          16-to-1 Address MUX
        </text>

        <g v-for="r in rows" :key="`cell-${r.addr}`">
          <rect
            x="24"
            :y="r.rowY"
            width="132"
            height="15"
            rx="3"
            :fill="r.active ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="r.active ? 1.6 : 0.9"
          />
          <text
            x="34"
            :y="r.rowY + 11"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            :fill="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
          >
            {{ r.bin }}:
          </text>
          <text
            x="144"
            :y="r.rowY + 11"
            text-anchor="end"
            font-size="10"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'"
          >
            {{ r.bitVal }}
          </text>
          <line
            x1="156"
            :y1="r.rowY + 7.5"
            x2="316"
            :y2="52 + r.addr * 14"
            :stroke="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="r.active ? 2.1 : 0.9"
            :opacity="r.active ? 1 : 0.65"
          />
        </g>

        <circle cx="156" :cy="activeRow.rowY + 7.5" r="3.5" fill="var(--hw-sig-active)" />

        <!-- 16:1 Multiplexer Trapezoid -->
        <polygon
          points="318,40 412,78 412,240 318,278"
          fill="var(--vp-c-bg)"
          stroke="var(--hw-sig-active)"
          stroke-width="1.8"
        />
        <text x="365" y="152" text-anchor="middle" font-size="12" font-weight="700" fill="var(--hw-sig-active)">LUT4</text>
        <text x="365" y="170" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">16:1 MUX</text>

        <!-- Address Select Line I3..I0 -->
        <line x1="365" y1="296" x2="365" y2="262" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" marker-end="url(#lut-arrow-ctrl)" />
        <text x="365" y="311" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          Inputs I3..I0 = 0b{{ inputs.toString(2).padStart(4, '0') }}
        </text>

        <!-- Output Wire F -->
        <line x1="412" y1="159" x2="468" y2="159" stroke="var(--hw-sig-active)" stroke-width="2" marker-end="url(#lut-arrow-active)" />

        <!-- Right Info Box -->
        <rect x="472" y="64" width="194" height="190" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="569" y="90" text-anchor="middle" font-size="12" font-weight="700" fill="var(--hw-sig-active)">
          Output F = {{ outBit }}
        </text>
        <text x="569" y="110" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ activeSpec.formula }}
        </text>
        <line x1="486" y1="124" x2="652" y2="124" stroke="var(--vp-c-divider)" />
        <text x="486" y="148" font-size="10" fill="var(--vp-c-text-2)">Custom CMOS:</text>
        <text x="652" y="148" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          {{ activeSpec.cmosCount }}
        </text>
        <text x="486" y="174" font-size="10" fill="var(--vp-c-text-2)">GW2A Fabric:</text>
        <text x="652" y="174" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          1 × LUT4
        </text>
        <text x="569" y="206" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          Any ≤ 4-input function
        </text>
        <text x="569" y="222" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          uses one SRAM lookup.
        </text>
        <text x="569" y="238" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          5..8 in: MUX2_LUT5..8
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Every truth table up to four inputs takes one 16-bit SRAM block with identical lookup time regardless of transistor count.
    </div>
  </div>
</template>
