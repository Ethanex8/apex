<!--
  Purpose: Focused 4-bit Ripple-Carry Adder visualizer highlighting right-to-left serial carry propagation.
  Usage:   Embedded as <RippleCarryVisualizer /> in Chapter 2 Section 2.
  Outputs: Collapsible presets, BitToggleRow (a/b Bits 3..0), mobile result strip, and FA3..FA0
           schematic with top a_i/b_i pins, explicit c0 entry arrow, and bottom s_i outputs.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import BitToggleRow from '../symbols/BitToggleRow.vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

const BIT_WIDTH = 4
const NIBBLE_MASK = 0x0f

interface AdderPreset {
  label: string
  a: number
  b: number
}

const presets: AdderPreset[] = [
  { label: 'Worst-Case Ripple (15 + 1)', a: 0b1111, b: 0b0001 },
  { label: 'Half Ripple (7 + 1)', a: 0b0111, b: 0b0001 },
  { label: 'Mid-Chain Carry (7 + 2)', a: 0b0111, b: 0b0010 },
  { label: 'Equal-Bit Halt (12 + 12)', a: 0b1100, b: 0b1100 },
]

const aVal = ref<number>(presets[0].a)
const bVal = ref<number>(presets[0].b)
const selectedPresetIdx = computed({
  get: () => presets.findIndex((p) => p.a === aVal.value && p.b === bVal.value),
  set: (idx: number) => {
    if (idx >= 0 && idx < presets.length) {
      aVal.value = presets[idx].a
      bVal.value = presets[idx].b
    }
  },
})

function applyPreset(preset: AdderPreset): void {
  aVal.value = preset.a
  bVal.value = preset.b
}

const COL_X: Record<number, number> = {
  3: 172,
  2: 306,
  1: 440,
  0: 574,
}

const cols = computed(() => {
  const result = []
  let carry = 0
  for (let bit = 0; bit < BIT_WIDTH; bit++) {
    const a = (aVal.value >> bit) & 1
    const b = (bVal.value >> bit) & 1
    const cOut = (a & b) | ((a ^ b) & carry)
    const sum = a ^ b ^ carry
    result.push({ bit, x: COL_X[bit], a, b, cIn: carry, cOut, sum })
    carry = cOut
  }
  return result.reverse()
})

const timing = computed(() => {
  let carryReady = 0
  let longestPropChain = 0
  let curChain = 0
  let maxDelay = 1
  for (let bit = 0; bit < BIT_WIDTH; bit++) {
    const a = (aVal.value >> bit) & 1
    const b = (bVal.value >> bit) & 1
    const p = a ^ b
    const sumReady = carryReady + 1
    if (sumReady > maxDelay) maxDelay = sumReady
    // A column with P_i = 0 resolves c_{i+1} immediately in 1 gate stage; P_i = 1 forwards prior carry timing (rising or falling).
    const cOutReady = p ? carryReady + 1 : 1
    if (cOutReady > maxDelay) maxDelay = cOutReady
    curChain = p ? curChain + 1 : a & b ? 1 : 0
    if (curChain > longestPropChain) longestPropChain = curChain
    carryReady = cOutReady
  }
  return { longestChain: longestPropChain, maxDelay }
})

const totalSum = computed<number>(() => aVal.value + bVal.value)
const sumLow4 = computed<number>(() => totalSum.value & NIBBLE_MASK)
const carryOut = computed<number>(() => (totalSum.value >> BIT_WIDTH) & 1)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">4-Bit Ripple-Carry Adder Chain (O(N) Serial Carry)</div>
    </div>
    <div class="hw-widget-subtitle">
      Toggle inputs or pick a preset to trace right-to-left carry ripple across full adders FA0 through FA3
    </div>

    <div class="hw-preset-pills is-collapsible" style="margin-bottom: 8px">
      <button
        v-for="p in presets"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: aVal === p.a && bVal === p.b }"
        @click="applyPreset(p)"
      >
        {{ p.label }}
      </button>
    </div>
    <select v-model="selectedPresetIdx" class="hw-preset-select hw-mono" aria-label="Ripple carry preset">
      <option :value="-1">Custom Bit Pattern</option>
      <option v-for="(p, idx) in presets" :key="p.label" :value="idx">{{ p.label }}</option>
    </select>

    <div style="display: flex; flex-direction: column; gap: 6px; margin-bottom: 8px">
      <BitToggleRow v-model="aVal" label="a (3..0):" bit-prefix="a" accent-color="var(--hw-sig-a)" />
      <BitToggleRow v-model="bVal" label="b (3..0):" bit-prefix="b" accent-color="var(--hw-sig-b)" />
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-a)">a={{ aVal }}</span>
      <span>+</span>
      <span style="color: var(--hw-sig-b)">b={{ bVal }}</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">= {{ totalSum }} (c₄={{ carryOut }}, sum={{ sumLow4 }})</span>
      <span style="color: var(--hw-sig-carry)">critical: {{ timing.maxDelay }} × t_FA</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect full adders FA3..FA0</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 198"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="4-bit ripple-carry chain with top a_i and b_i pins, incoming c0 arrow into FA0, serial carry arrows, and bottom s_i outputs"
      >
        <HwSvgDefs prefix="rc" />

        <text x="16" y="20" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          Bits 3..0 Serial Carry Wire
        </text>
        <text x="684" y="20" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-carry)">
          Critical path: {{ timing.maxDelay }} × t_FA (active stages: {{ timing.longestChain }}/4)
        </text>

        <!-- Final Carry Out on left -->
        <rect
          x="16"
          y="78"
          width="82"
          height="58"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="carryOut ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          stroke-width="1.6"
        />
        <text x="57" y="98" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">Carry Out</text>
        <text x="57" y="121" text-anchor="middle" font-size="13" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="carryOut ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-1)'">
          c₄ = {{ carryOut }}
        </text>

        <g v-for="col in cols" :key="`rc-fa-${col.bit}`">
          <!-- Top a_i and b_i input pins -->
          <text :x="col.x - 16" y="43" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
            a{{ col.bit }}={{ col.a }}
          </text>
          <line :x1="col.x - 16" y1="48" :x2="col.x - 16" y2="68" stroke="var(--hw-sig-a)" stroke-width="1.5" marker-end="url(#rc-arrow-a)" />

          <text :x="col.x + 20" y="43" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
            b{{ col.bit }}={{ col.b }}
          </text>
          <line :x1="col.x + 20" y1="48" :x2="col.x + 20" y2="68" stroke="var(--hw-sig-b)" stroke-width="1.5" marker-end="url(#rc-arrow-b)" />

          <!-- FA Cell -->
          <rect
            :x="col.x - 42"
            y="70"
            width="88"
            height="72"
            rx="8"
            fill="var(--vp-c-bg)"
            :stroke="col.cOut ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="col.cOut ? 1.8 : 1.1"
          />
          <text :x="col.x + 2" y="96" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">
            FA{{ col.bit }}
          </text>
          <text :x="col.x + 2" y="114" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            c_in={{ col.cIn }}
          </text>
          <text :x="col.x + 2" y="131" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            Bit {{ col.bit }}
          </text>

          <!-- Bottom s_i output pin -->
          <line :x1="col.x + 2" y1="142" :x2="col.x + 2" y2="165" stroke="var(--hw-sig-active)" stroke-width="1.6" marker-end="url(#rc-arrow-active)" />
          <text :x="col.x + 2" y="182" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
            s{{ col.bit }}={{ col.sum }}
          </text>

          <!-- Carry arrow right-to-left -->
          <line
            :x1="col.x - 42"
            y1="106"
            :x2="col.bit === 3 ? 102 : col.x - 86"
            y2="106"
            :stroke="col.cOut ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
            :stroke-width="col.cOut ? 2.4 : 1.3"
            :marker-end="col.cOut ? 'url(#rc-arrow-ctrl)' : 'url(#rc-arrow-muted)'"
          />
          <text
            :x="col.bit === 3 ? 114 : col.x - 64"
            y="98"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="col.cOut ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          >
            c{{ col.bit + 1 }}={{ col.cOut }}
          </text>
        </g>

        <!-- Explicit incoming c0 arrow into FA0 -->
        <line x1="654" y1="106" x2="624" y2="106" stroke="var(--vp-c-text-3)" stroke-width="1.6" marker-end="url(#rc-arrow-muted)" />
        <text x="660" y="110" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          c₀=0
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Each full adder consumes inputs aᵢ, bᵢ at top and incoming carry cᵢ at right, emitting sᵢ downward and outgoing carry cᵢ₊₁ leftward.
    </div>
  </div>
</template>
