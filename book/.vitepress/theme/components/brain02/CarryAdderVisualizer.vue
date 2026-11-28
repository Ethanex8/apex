<!--
  Purpose: Interactive 4-bit SVG comparison between linear Ripple-Carry addition and parallel
           Generate/Propagate Carry-Lookahead addition with bit toggles and carry presets.
  Usage:   Embedded as <CarryAdderVisualizer /> in Chapter 2 Section 2.
  Outputs: Synchronized 4-column Ripple-Carry and Carry-Lookahead SVG schematics showing live
           G_i, P_i, carry wires, gate-delay depth, and wrapped 4-bit sum.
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
  { label: 'Generate + Kill (7 + 2)', a: 0b0111, b: 0b0010 },
  { label: 'No Carry Ripple (5 + 2)', a: 0b0101, b: 0b0010 },
]

const aVal = ref<number>(presets[0].a)
const bVal = ref<number>(presets[0].b)

/** Load a preset operand pair into the 4-bit adders. */
function applyPreset(preset: AdderPreset): void {
  aVal.value = preset.a
  bVal.value = preset.b
}

/** Toggle one bit (`0..3`) of operand `'a'` or `'b'`. */
function toggleBit(which: 'a' | 'b', bit: number): void {
  if (which === 'a') {
    aVal.value = (aVal.value ^ (1 << bit)) & NIBBLE_MASK
  } else {
    bVal.value = (bVal.value ^ (1 << bit)) & NIBBLE_MASK
  }
}

interface BitCol {
  bit: number
  x: number
  a: number
  b: number
  g: number
  p: number
  cIn: number
  cOut: number
  sum: number
}

const COL_X: Record<number, number> = {
  3: 170,
  2: 310,
  1: 450,
  0: 590,
}

const cols = computed<BitCol[]>(() => {
  const result: BitCol[] = []
  let carry = 0
  for (let bit = 0; bit < BIT_WIDTH; bit++) {
    const a = (aVal.value >> bit) & 1
    const b = (bVal.value >> bit) & 1
    const g = a & b
    const p = a ^ b
    const cOut = g | (p & carry)
    const sum = p ^ carry
    result.push({ bit, x: COL_X[bit], a, b, g, p, cIn: carry, cOut, sum })
    carry = cOut
  }
  return result.reverse()
})

const rippleChainLen = computed<number>(() => {
  let longest = 0
  let cur = 0
  for (let bit = 0; bit < BIT_WIDTH; bit++) {
    const a = (aVal.value >> bit) & 1
    const b = (bVal.value >> bit) & 1
    const g = a & b
    const p = a ^ b
    if (g) {
      cur = 1
    } else if (p && cur > 0) {
      cur += 1
    } else {
      cur = 0
    }
    if (cur > longest) {
      longest = cur
    }
  }
  return longest
})

const totalSum = computed<number>(() => aVal.value + bVal.value)
const sumLow4 = computed<number>(() => totalSum.value & NIBBLE_MASK)
const carryOut = computed<number>(() => (totalSum.value >> BIT_WIDTH) & 1)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">4-Bit Ripple-Carry Versus Carry-Lookahead Addition</div>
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
          :key="`a-${bit}`"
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
          :key="`b-${bit}`"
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

    <div class="hw-mobile-scroll-hint">Swipe horizontally to compare Ripple-Carry vs. Carry-Lookahead stages</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 310"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="Comparison of 4-bit sequential ripple-carry chain versus parallel generate-propagate carry-lookahead addition"
      >
        <defs>
          <marker id="ca-arr-on" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-brand-1)" />
          </marker>
          <marker id="ca-arr-off" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-text-3)" />
          </marker>
        </defs>

        <!-- Row 1: Ripple-Carry Chain -->
        <rect x="8" y="8" width="684" height="128" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="20" y="28" font-size="11.5" font-weight="700" fill="var(--vp-c-text-1)">
          1. Ripple-Carry Chain (Serial Right-to-Left, O(N) Delay)
        </text>
        <text x="680" y="28" text-anchor="end" font-size="10.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          Active ripple stages: {{ rippleChainLen }} / 4
        </text>

        <!-- Carry-out sink on far left -->
        <rect
          x="20"
          y="54"
          width="72"
          height="52"
          rx="6"
          fill="var(--vp-c-bg-soft)"
          :stroke="carryOut ? 'var(--hw-amber)' : 'var(--vp-c-divider)'"
          stroke-width="1.5"
        />
        <text x="56" y="75" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">Carry Out</text>
        <text x="56" y="96" text-anchor="middle" font-size="13" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="carryOut ? 'var(--hw-amber)' : 'var(--vp-c-text-1)'">
          C4 = {{ carryOut }}
        </text>

        <g v-for="col in cols" :key="`rc-${col.bit}`">
          <rect
            :x="col.x - 46"
            y="46"
            width="92"
            height="72"
            rx="7"
            fill="var(--vp-c-bg-soft)"
            :stroke="col.cOut ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
            stroke-width="1.4"
          />
          <text :x="col.x" y="63" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
            Full Adder {{ col.bit }}
          </text>
          <text :x="col.x" y="80" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            a={{ col.a }} b={{ col.b }} cin={{ col.cIn }}
          </text>
          <text :x="col.x" y="101" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
            s{{ col.bit }} = {{ col.sum }}
          </text>

          <!-- Carry arrow to left neighbor or Carry Out -->
          <line
            :x1="col.x - 46"
            y1="80"
            :x2="col.bit === 3 ? 96 : col.x - 92"
            y2="80"
            :stroke="col.cOut ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
            :stroke-width="col.cOut ? 2.2 : 1.2"
            :marker-end="col.cOut ? 'url(#ca-arr-on)' : 'url(#ca-arr-off)'"
          />
        </g>

        <!-- Row 2: Parallel Carry-Lookahead -->
        <rect x="8" y="148" width="684" height="154" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="20" y="168" font-size="11.5" font-weight="700" fill="var(--vp-c-text-1)">
          2. Carry-Lookahead Network (Parallel G / P Signals, O(log N) Delay)
        </text>
        <text x="680" y="168" text-anchor="end" font-size="10.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-green)">
          G=a&amp;b (Generate), P=a^b (Propagate)
        </text>

        <g v-for="col in cols" :key="`cla-${col.bit}`">
          <rect
            :x="col.x - 46"
            y="180"
            width="92"
            height="42"
            rx="6"
            fill="var(--vp-c-bg-soft)"
            :stroke="col.g ? 'var(--hw-amber)' : col.p ? 'var(--hw-green)' : 'var(--vp-c-divider)'"
            stroke-width="1.3"
          />
          <text :x="col.x" y="197" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="col.g ? 'var(--hw-amber)' : col.p ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">
            G{{ col.bit }}={{ col.g }} · P{{ col.bit }}={{ col.p }}
          </text>
          <text :x="col.x" y="213" text-anchor="middle" font-size="9" fill="var(--vp-c-text-2)">
            {{ col.g ? 'Generates 1' : col.p ? 'Passes c_in' : 'Kills carry' }}
          </text>
          <line
            :x1="col.x"
            y1="222"
            :x2="col.x"
            y2="242"
            stroke="var(--vp-c-brand-1)"
            stroke-width="1.4"
          />
        </g>

        <!-- Parallel Lookahead Equation Bar -->
        <rect x="20" y="242" width="660" height="48" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-brand-1)" stroke-width="1.4" />
        <text x="350" y="261" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-brand-1)">
          Lookahead Tree Computes All Carries Simultaneously in Constant Depth
        </text>
        <text x="350" y="279" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          C1={{ cols[3].cOut }} · C2={{ cols[2].cOut }} · C3={{ cols[1].cOut }} · C4={{ carryOut }}   |   Sum = {{ sumLow4.toString(2).padStart(4, '0') }} ({{ sumLow4 }})
        </text>
      </svg>
    </div>
  </div>
</template>
