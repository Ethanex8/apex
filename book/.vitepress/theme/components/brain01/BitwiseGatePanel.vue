<!--
  Purpose: Interactive 4-gate schematic (AND, OR, XOR, NOT) using shared LogicGateSymbol primitives
           to illustrate fixed-width bitwise rules on 4-bit binary operands without forward notation.
  Usage:   Embedded as <BitwiseGatePanel /> in Chapter 1 Section 2.1.
  Outputs: Mobile-first 4-bit binary result strip, shared BitToggleRow inputs, and 4 gate symbols.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import BitToggleRow from '../symbols/BitToggleRow.vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

type GateOp = 'AND' | 'OR' | 'XOR' | 'NOT'

const aBits = ref(0b1011)
const bBits = ref(0b0011)
const selectedOp = ref<GateOp>('AND')

function bin4(val: number): string {
  return (val & 0xf).toString(2).padStart(4, '0')
}

const andOut = computed(() => (aBits.value & bBits.value) & 0xf)
const orOut = computed(() => (aBits.value | bBits.value) & 0xf)
const xorOut = computed(() => (aBits.value ^ bBits.value) & 0xf)
const notOut = computed(() => (~aBits.value) & 0xf)

const activeOut = computed(() => {
  if (selectedOp.value === 'AND') return andOut.value
  if (selectedOp.value === 'OR') return orOut.value
  if (selectedOp.value === 'XOR') return xorOut.value
  return notOut.value
})

const activeRule = computed(() => {
  if (selectedOp.value === 'AND') {
    return `${bin4(aBits.value)} & ${bin4(bBits.value)} = ${bin4(andOut.value)}: clears wires where mask bᵢ equals 0.`
  }
  if (selectedOp.value === 'OR') {
    return `${bin4(aBits.value)} | ${bin4(bBits.value)} = ${bin4(orOut.value)}: sets wires where either input equals 1.`
  }
  if (selectedOp.value === 'XOR') {
    return `${bin4(aBits.value)} ^ ${bin4(bBits.value)} = ${bin4(xorOut.value)}: flips wires where mask bᵢ equals 1.`
  }
  return `(~${bin4(aBits.value)}) masked to 4 bits = ${bin4(notOut.value)}: stripping upper bits keeps 4-bit inversion non-negative.`
})

const cards = computed(() => [
  {
    op: 'AND' as GateOp,
    x: 10,
    expr: 'a & b',
    val: andOut.value,
    binary: true,
    note: 'Clear where b = 0',
  },
  {
    op: 'OR' as GateOp,
    x: 180,
    expr: 'a | b',
    val: orOut.value,
    binary: true,
    note: 'Set where either is 1',
  },
  {
    op: 'XOR' as GateOp,
    x: 350,
    expr: 'a ^ b',
    val: xorOut.value,
    binary: true,
    note: 'Toggle where b = 1',
  },
  {
    op: 'NOT' as GateOp,
    x: 520,
    expr: '~a (4-bit)',
    val: notOut.value,
    binary: false,
    note: 'Flip all 4 wires',
  },
])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Fixed-Width 4-Bit Logic Gates (AND, OR, XOR, NOT)</div>
    </div>
    <p class="hw-widget-subtitle">
      Toggle 4-bit inputs <code class="hw-mono">a</code> and <code class="hw-mono">b</code> (Bits 3..0) or select a gate to compare parallel wire outputs.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-a)">
        a = {{ bin4(aBits) }}
      </span>
      <span v-if="selectedOp !== 'NOT'" class="hw-mono" style="font-weight: 700; color: var(--hw-sig-b)">
        b = {{ bin4(bBits) }}
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-active)">
        {{ selectedOp }} → {{ bin4(activeOut) }}
      </span>
    </div>

    <div style="display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px">
      <BitToggleRow v-model="aBits" label="Input A" bit-prefix="a" accent-color="var(--hw-sig-a)" />
      <BitToggleRow v-model="bBits" label="Input B" bit-prefix="b" accent-color="var(--hw-sig-b)" />
      <div class="hw-preset-pills">
        <button
          v-for="c in cards"
          :key="`btn-${c.op}`"
          type="button"
          class="hw-btn hw-mono"
          :class="{ active: selectedOp === c.op }"
          @click="selectedOp = c.op"
        >
          {{ c.op }} ({{ c.expr }})
        </button>
      </div>
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to compare all four bitwise logic gates</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 184"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="Parallel 4-bit hardware gate panel showing standard symbols for AND, OR, XOR, and NOT across Bits 3..0"
      >
        <HwSvgDefs prefix="ch1-gates" />

        <g
          v-for="card in cards"
          :key="card.op"
          style="cursor: pointer"
          @click="selectedOp = card.op"
        >
          <rect
            :x="card.x"
            y="8"
            width="152"
            height="148"
            rx="8"
            :fill="selectedOp === card.op ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="selectedOp === card.op ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="selectedOp === card.op ? 1.8 : 1.2"
          />

          <text
            :x="card.x + 76"
            y="26"
            text-anchor="middle"
            font-size="11"
            font-weight="700"
            :fill="selectedOp === card.op ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'"
          >
            {{ card.op }} ({{ card.expr }})
          </text>

          <!-- Input A wire -->
          <line
            :x1="card.x + 12"
            :y1="card.binary ? 56 : 70"
            :x2="card.x + 56"
            :y2="card.binary ? 56 : 70"
            stroke="var(--hw-sig-a)"
            stroke-width="2"
          />
          <text
            :x="card.x + 33"
            :y="card.binary ? 50 : 62"
            text-anchor="middle"
            font-size="10"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            fill="var(--hw-sig-a)"
          >
            {{ bin4(aBits) }}
          </text>

          <!-- Input B wire (binary gates) -->
          <template v-if="card.binary">
            <line
              :x1="card.x + 12"
              y1="82"
              :x2="card.x + 56"
              y2="82"
              stroke="var(--hw-sig-b)"
              stroke-width="2"
            />
            <text
              :x="card.x + 33"
              y="96"
              text-anchor="middle"
              font-size="10"
              font-weight="700"
              font-family="var(--vp-font-family-mono)"
              fill="var(--hw-sig-b)"
            >
              {{ bin4(bBits) }}
            </text>
          </template>
          <text
            v-else
            :x="card.x + 31"
            y="96"
            text-anchor="middle"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-2)"
          >
            4b mask
          </text>

          <LogicGateSymbol
            :type="card.op"
            :x="card.x + 56"
            :y="48"
            :width="44"
            :height="42"
            :stroke="selectedOp === card.op ? 'var(--hw-sig-active)' : 'var(--vp-c-brand-1)'"
          />

          <!-- Output wire -->
          <line
            :x1="card.x + 100"
            y1="69"
            :x2="card.x + 140"
            y2="69"
            stroke="var(--hw-sig-active)"
            stroke-width="2"
            marker-end="url(#ch1-gates-arrow-active)"
          />

          <!-- 4-bit binary result pill -->
          <rect
            :x="card.x + 22"
            y="108"
            width="108"
            height="24"
            rx="5"
            fill="var(--vp-c-bg)"
            :stroke="selectedOp === card.op ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            stroke-width="1.2"
          />
          <text
            :x="card.x + 76"
            y="124"
            text-anchor="middle"
            font-size="11.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-1)"
          >
            {{ bin4(card.val) }}
          </text>

          <text
            :x="card.x + 76"
            y="147"
            text-anchor="middle"
            font-size="9.5"
            fill="var(--vp-c-text-2)"
          >
            {{ card.note }}
          </text>
        </g>

        <text x="340" y="174" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
          Each gate operates on Bits 3..0 in parallel during one hardware step.
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">{{ activeRule }}</p>
  </div>
</template>
