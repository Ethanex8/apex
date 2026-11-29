<!--
  Purpose: Focused 4-bit Ripple-Carry Adder visualizer highlighting right-to-left serial carry propagation.
  Usage:   Embedded as <RippleCarryVisualizer /> in Chapter 2 Section 2.2.
  Outputs: Interactive presets, bit toggles (Bits 3..0), and SVG schematic of FA0..FA3 carry ripple.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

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
  { label: 'No Ripple (5 + 2)', a: 0b0101, b: 0b0010 },
]

const aVal = ref<number>(presets[0].a)
const bVal = ref<number>(presets[0].b)

function applyPreset(preset: AdderPreset): void {
  aVal.value = preset.a
  bVal.value = preset.b
}

function toggleBit(which: 'a' | 'b', bit: number): void {
  if (which === 'a') {
    aVal.value = (aVal.value ^ (1 << bit)) & NIBBLE_MASK
  } else {
    bVal.value = (bVal.value ^ (1 << bit)) & NIBBLE_MASK
  }
}

const COL_X: Record<number, number> = {
  3: 172,
  2: 312,
  1: 452,
  0: 592,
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
  let carryStage = 0
  let longestChain = 0
  let curChain = 0
  let maxDelay = 1
  for (let bit = 0; bit < BIT_WIDTH; bit++) {
    const a = (aVal.value >> bit) & 1
    const b = (bVal.value >> bit) & 1
    const sumReady = carryStage + 1
    if (sumReady > maxDelay) maxDelay = sumReady
    const cOutReady = (a & b) ? 1 : ((a ^ b) && carryStage > 0 ? carryStage + 1 : 0)
    if (cOutReady > maxDelay) maxDelay = cOutReady
    if (a & b) curChain = 1
    else if ((a ^ b) && curChain > 0) curChain += 1
    else curChain = 0
    if (curChain > longestChain) longestChain = curChain
    carryStage = cOutReady
  }
  return { longestChain, maxDelay }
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

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px">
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

    <div style="display: flex; flex-wrap: wrap; gap: 14px; margin-bottom: 10px; align-items: center">
      <div style="display: flex; align-items: center; gap: 6px">
        <span class="hw-label" style="margin: 0">a (Bits 3..0):</span>
        <button
          v-for="bit in [3, 2, 1, 0]"
          :key="`rc-a-${bit}`"
          type="button"
          class="hw-btn hw-mono"
          :class="{ active: ((aVal >> bit) & 1) === 1 }"
          @click="toggleBit('a', bit)"
        >
          {{ (aVal >> bit) & 1 }}
        </button>
      </div>
      <div style="display: flex; align-items: center; gap: 6px">
        <span class="hw-label" style="margin: 0">b (Bits 3..0):</span>
        <button
          v-for="bit in [3, 2, 1, 0]"
          :key="`rc-b-${bit}`"
          type="button"
          class="hw-btn hw-mono"
          :class="{ active: ((bVal >> bit) & 1) === 1 }"
          @click="toggleBit('b', bit)"
        >
          {{ (bVal >> bit) & 1 }}
        </button>
      </div>
      <span class="hw-mono" style="font-size: 12.5px; color: var(--vp-c-text-2)">
        {{ aVal }} + {{ bVal }} = {{ totalSum }} (carry_out={{ carryOut }}, sum={{ sumLow4 }})
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect full adders FA3..FA0</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 176"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="4-bit ripple-carry chain wiring c_out from Bit i into c_in of Bit i+1"
      >
        <defs>
          <marker id="rc-arr-on" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-brand-1)" />
          </marker>
          <marker id="rc-arr-off" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-text-3)" />
          </marker>
        </defs>

        <text x="16" y="22" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          Bits 3..0 Serial Carry Wire
        </text>
        <text x="684" y="22" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          Critical path: {{ timing.maxDelay }} x t_FA (active carry stages: {{ timing.longestChain }}/4)
        </text>

        <!-- Final Carry Out on left -->
        <rect
          x="16"
          y="58"
          width="82"
          height="64"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="carryOut ? 'var(--hw-amber)' : 'var(--vp-c-divider)'"
          stroke-width="1.6"
        />
        <text x="57" y="80" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">Carry Out</text>
        <text x="57" y="104" text-anchor="middle" font-size="13" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="carryOut ? 'var(--hw-amber)' : 'var(--vp-c-text-1)'">
          c4 = {{ carryOut }}
        </text>

        <g v-for="col in cols" :key="`rc-fa-${col.bit}`">
          <rect
            :x="col.x - 42"
            y="42"
            width="92"
            height="96"
            rx="8"
            fill="var(--vp-c-bg)"
            :stroke="col.cOut ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
            :stroke-width="col.cOut ? 1.8 : 1.1"
          />
          <text :x="col.x + 4" y="61" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-brand-1)">
            FA{{ col.bit }} (Bit {{ col.bit }})
          </text>
          <text :x="col.x + 4" y="79" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            a={{ col.a }} b={{ col.b }}
          </text>
          <text :x="col.x + 4" y="96" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            c_in={{ col.cIn }}
          </text>
          <text :x="col.x + 4" y="122" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            s{{ col.bit }} = {{ col.sum }}
          </text>

          <!-- Carry arrow right-to-left -->
          <line
            :x1="col.x - 42"
            y1="90"
            :x2="col.bit === 3 ? 102 : col.x - 90"
            y2="90"
            :stroke="col.cOut ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
            :stroke-width="col.cOut ? 2.4 : 1.2"
            :marker-end="col.cOut ? 'url(#rc-arr-on)' : 'url(#rc-arr-off)'"
          />
          <text
            :x="col.bit === 3 ? 116 : col.x - 66"
            y="82"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="col.cOut ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          >
            c{{ col.bit + 1 }}={{ col.cOut }}
          </text>
        </g>

        <text x="642" y="156" text-anchor="end" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          c_in = c0 = 0
        </text>
      </svg>
    </div>
  </div>
</template>
