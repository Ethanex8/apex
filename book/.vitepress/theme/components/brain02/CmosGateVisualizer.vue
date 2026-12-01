<!--
  Purpose: Interactive CMOS transistor switch and RC capacitor visualizer comparing inverting
           primitives (NOT, NAND with variable fan-in k=2..4, NOR) against composite AND.
  Usage:   Embedded as <CmosGateVisualizer /> in Chapter 2 Section 1.
  Outputs: Gate & fan-in controls, mobile-first result strip, pMOS/nMOS schematic with Y output,
           V_DD/0 V capacitor label, and RC scaling telemetry.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import MosfetSymbol from '../symbols/MosfetSymbol.vue'

type GateKind = 'NOT' | 'NAND' | 'NOR' | 'AND'

const gate = ref<GateKind>('NAND')
const fanIn = ref<2 | 3 | 4>(2)
const inBits = ref<number[]>([1, 1, 1, 1])

function toggleInput(idx: number): void {
  const copy = [...inBits.value]
  copy[idx] = copy[idx] ^ 1
  inBits.value = copy
}

const activeFanIn = computed(() => (gate.value === 'NAND' ? fanIn.value : gate.value === 'NOT' ? 1 : 2))

const state = computed(() => {
  const a = inBits.value[0]
  const b = inBits.value[1]
  if (gate.value === 'NOT') {
    return {
      transistors: 2,
      seriesR: '1R',
      nodeCap: '2 C_d',
      delayProduct: '2 R C_d',
      outVal: a ^ 1,
      isPrimitive: true,
      note: 'One pMOS on top and one nMOS on bottom invert input A in one stage.',
    }
  }
  if (gate.value === 'NAND') {
    const k = fanIn.value
    const activeSlice = inBits.value.slice(0, k)
    const allOne = activeSlice.every((v) => v === 1)
    return {
      transistors: 2 * k,
      seriesR: `${k}R pull-down`,
      nodeCap: `${k + 1} C_d`,
      delayProduct: `${k * (k + 1)} R C_d`,
      outVal: allOne ? 0 : 1,
      isPrimitive: true,
      note: `With fan-in k = ${k}, ${k} parallel pMOS drains share node Y while ${k} series nMOS pull-downs stack resistance (${k}R × ${k + 1} C_d = ${k * (k + 1)} R C_d).`,
    }
  }
  if (gate.value === 'NOR') {
    return {
      transistors: 4,
      seriesR: '2R pull-up',
      nodeCap: '3 C_d',
      delayProduct: '6 R C_d',
      outVal: (a | b) ^ 1,
      isPrimitive: true,
      note: 'NOR flips NAND: series pMOS pull-ups drive 2R while parallel nMOS drains load node Y.',
    }
  }
  return {
    transistors: 6,
    seriesR: '2R + 1R (2 stages)',
    nodeCap: '3 C_d | 2 C_d',
    delayProduct: 'sum of 2 stages',
    outVal: a & b,
    isPrimitive: false,
    note: 'Non-inverting AND chains a 4-transistor NAND stage and a 2-transistor inverter, paying the delay of two stages.',
  }
})

const pAOn = computed(() => inBits.value[0] === 0)
const pBOn = computed(() => inBits.value[1] === 0)
const nAOn = computed(() => inBits.value[0] === 1)
const nBOn = computed(() => inBits.value[1] === 1)
const midNandOut = computed(() => (inBits.value[0] & inBits.value[1]) ^ 1)

const nandCols = computed(() => {
  const k = fanIn.value
  const labels = ['A', 'B', 'C', 'D'].slice(0, k)
  const xs = k === 2 ? [142, 234] : k === 3 ? [116, 188, 260] : [96, 158, 220, 282]
  const nStepY = k === 2 ? [136, 190] : k === 3 ? [132, 180, 228] : [132, 180, 228, 276]
  const nAllOn = inBits.value.slice(0, k).every((v) => v === 1)
  return { k, labels, xs, nStepY, nAllOn }
})

const gndY = computed(() => (gate.value === 'NAND' && fanIn.value === 4 ? 304 : gate.value === 'NAND' && fanIn.value === 3 ? 256 : 224))
const svgH = computed(() => gndY.value + 26)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">CMOS Pull-Up / Pull-Down Switches and Fan-In RC Load</div>
    </div>
    <div class="hw-widget-subtitle">
      Select a gate (or sweep NAND fan-in k = 2..4) and toggle inputs to inspect conducting paths and output RC delay
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Gate:</span>
      <button
        v-for="g in (['NOT', 'NAND', 'NOR', 'AND'] as const)"
        :key="g"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: gate === g }"
        @click="gate = g"
      >
        {{ g }}
      </button>

      <template v-if="gate === 'NAND'">
        <span class="hw-label" style="margin: 0 0 0 8px">Fan-in k:</span>
        <button
          v-for="k in ([2, 3, 4] as const)"
          :key="`fk-${k}`"
          type="button"
          class="hw-btn hw-mono"
          :class="{ active: fanIn === k }"
          @click="fanIn = k"
        >
          {{ k }}
        </button>
      </template>

      <span class="hw-label" style="margin: 0 0 0 8px">Inputs:</span>
      <button
        v-for="idx in activeFanIn"
        :key="`in-${idx}`"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: inBits[idx - 1] === 1 }"
        @click="toggleInput(idx - 1)"
      >
        {{ ['A', 'B', 'C', 'D'][idx - 1] }}={{ inBits[idx - 1] }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-active); font-weight: 700">Y = {{ state.outVal }} ({{ state.outVal ? 'V_DD' : '0 V' }})</span>
      <span style="color: var(--vp-c-text-2)">{{ state.transistors }}T</span>
      <span style="color: var(--hw-sig-ctrl)">R_total={{ state.seriesR }}, C_total={{ state.nodeCap }} → {{ state.delayProduct }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect transistor switches, node Y, and load capacitor</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        :viewBox="`0 0 712 ${svgH}`"
        class="hw-svg-diagram"
        style="min-width: 550px"
        role="img"
        aria-label="CMOS pull-up pMOS network, pull-down nMOS stack with configurable fan-in, node Y, and RC load capacitor"
      >
        <!-- Power & Ground Rails -->
        <line x1="60" y1="22" x2="466" y2="22" stroke="var(--hw-sig-ctrl)" stroke-width="2.2" />
        <text x="52" y="26" text-anchor="end" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          V_DD (1)
        </text>
        <line x1="60" :y1="gndY" x2="466" :y2="gndY" stroke="var(--vp-c-text-2)" stroke-width="2.2" />
        <text x="52" :y="gndY + 4" text-anchor="end" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          GND (0)
        </text>

        <!-- Mode 1: NOT Gate -->
        <g v-if="gate === 'NOT'">
          <line x1="210" y1="22" x2="210" y2="46" :stroke="pAOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="pAOn ? 2.6 : 1.4" />
          <line x1="210" y1="94" x2="210" y2="118" :stroke="pAOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="pAOn ? 2.6 : 1.4" />
          <MosfetSymbol kind="pmos" :x="210" :y="70" :active="pAOn" :gate-len="38" gate-label="A" :state-text="pAOn ? 'ON' : 'OFF'" />

          <line x1="210" y1="118" x2="210" y2="146" :stroke="nAOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="nAOn ? 2.6 : 1.4" />
          <line x1="210" y1="194" x2="210" :y2="gndY" :stroke="nAOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="nAOn ? 2.6 : 1.4" />
          <MosfetSymbol kind="nmos" :x="210" :y="170" :active="nAOn" :gate-len="38" gate-label="A" :state-text="nAOn ? 'ON' : 'OFF'" />

          <line x1="210" y1="118" x2="394" y2="118" stroke="var(--hw-sig-active)" stroke-width="2.4" />
          <circle cx="210" cy="118" r="4" fill="var(--hw-sig-active)" />
        </g>

        <!-- Mode 2: k-Input NAND Gate (k = 2..4) -->
        <g v-else-if="gate === 'NAND'">
          <template v-for="(x, idx) in nandCols.xs" :key="`p-${idx}`">
            <line
              :x1="x"
              y1="22"
              :x2="x"
              y2="41"
              :stroke="inBits[idx] === 0 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
              :stroke-width="inBits[idx] === 0 ? 2.4 : 1.3"
            />
            <line
              :x1="x"
              y1="89"
              :x2="x"
              y2="104"
              :stroke="inBits[idx] === 0 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
              :stroke-width="inBits[idx] === 0 ? 2.4 : 1.3"
            />
            <MosfetSymbol
              kind="pmos"
              :x="x"
              :y="65"
              :active="inBits[idx] === 0"
              :gate-len="nandCols.k >= 3 ? 20 : 28"
              :gate-label="nandCols.labels[idx]"
              :state-text="nandCols.k <= 2 ? (inBits[idx] === 0 ? 'ON' : 'OFF') : ''"
            />
          </template>
          <line :x1="nandCols.xs[0]" y1="104" :x2="394" y2="104" stroke="var(--hw-sig-active)" stroke-width="2" />
          <line x1="394" y1="104" x2="394" y2="118" stroke="var(--hw-sig-active)" stroke-width="2.2" />

          <!-- Vertical Series nMOS Stack (k transistors, wired strictly outside each [ny-24, ny+24] channel box) -->
          <line
            x1="188"
            y1="104"
            x2="188"
            :y2="nandCols.nStepY[0] - 24"
            :stroke="nandCols.nAllOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
            :stroke-width="nandCols.nAllOn ? 2.4 : 1.3"
          />
          <line
            v-if="nandCols.k === 2"
            x1="188"
            y1="160"
            x2="188"
            y2="166"
            :stroke="nandCols.nAllOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
            :stroke-width="nandCols.nAllOn ? 2.4 : 1.3"
          />
          <line
            x1="188"
            :y1="nandCols.nStepY[nandCols.nStepY.length - 1] + 24"
            x2="188"
            :y2="gndY"
            :stroke="nandCols.nAllOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
            :stroke-width="nandCols.nAllOn ? 2.4 : 1.3"
          />
          <MosfetSymbol
            v-for="(ny, idx) in nandCols.nStepY"
            :key="`n-${idx}`"
            kind="nmos"
            :x="188"
            :y="ny"
            :active="inBits[idx] === 1"
            :gate-len="28"
            :gate-label="nandCols.labels[idx]"
            :state-text="inBits[idx] === 1 ? 'ON' : 'OFF'"
          />
          <circle cx="188" cy="104" r="4" fill="var(--hw-sig-active)" />
        </g>

        <!-- Mode 4: Composite AND (2T + 4T) -->
        <g v-else-if="gate === 'AND'">
          <line x1="142" y1="22" x2="142" y2="41" :stroke="pAOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="pAOn ? 2.4 : 1.3" />
          <line x1="142" y1="89" x2="142" y2="108" :stroke="pAOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="pAOn ? 2.4 : 1.3" />
          <line x1="234" y1="22" x2="234" y2="41" :stroke="pBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="pBOn ? 2.4 : 1.3" />
          <line x1="234" y1="89" x2="234" y2="108" :stroke="pBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="pBOn ? 2.4 : 1.3" />
          <line x1="142" y1="108" x2="234" y2="108" stroke="var(--hw-sig-active)" stroke-width="2" />

          <MosfetSymbol kind="pmos" :x="142" :y="65" :active="pAOn" :gate-len="30" gate-label="A" :state-text="pAOn ? 'ON' : 'OFF'" />
          <MosfetSymbol kind="pmos" :x="234" :y="65" :active="pBOn" :gate-len="28" gate-label="B" :state-text="pBOn ? 'ON' : 'OFF'" />

          <line x1="188" y1="108" x2="188" y2="112" :stroke="nAOn && nBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="nAOn && nBOn ? 2.4 : 1.3" />
          <line x1="188" y1="160" x2="188" y2="166" :stroke="nAOn && nBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="nAOn && nBOn ? 2.4 : 1.3" />
          <line x1="188" y1="214" x2="188" :y2="gndY" :stroke="nAOn && nBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="nAOn && nBOn ? 2.4 : 1.3" />
          <MosfetSymbol kind="nmos" :x="188" :y="136" :active="nAOn" :gate-len="32" gate-label="A" :state-text="nAOn ? 'ON' : 'OFF'" />
          <MosfetSymbol kind="nmos" :x="188" :y="190" :active="nBOn" :gate-len="32" gate-label="B" :state-text="nBOn ? 'ON' : 'OFF'" />
          <circle cx="188" cy="108" r="4" fill="var(--hw-sig-active)" />

          <line x1="188" y1="108" x2="312" y2="108" stroke="var(--hw-sig-active)" stroke-width="2" />
          <text x="268" y="123" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            ~(A &amp; B)={{ midNandOut }}
          </text>
          <polyline points="312,108 312,65 326,65" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.6" />
          <polyline points="312,108 312,170 326,170" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.6" />

          <line x1="360" y1="22" x2="360" y2="41" :stroke="midNandOut === 0 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="midNandOut === 0 ? 2.4 : 1.3" />
          <line x1="360" y1="89" x2="360" y2="118" :stroke="midNandOut === 0 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="midNandOut === 0 ? 2.4 : 1.3" />
          <MosfetSymbol kind="pmos" :x="360" :y="65" :active="midNandOut === 0" :gate-len="34" />

          <line x1="360" y1="118" x2="360" y2="146" :stroke="midNandOut === 1 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="midNandOut === 1 ? 2.4 : 1.3" />
          <line x1="360" y1="194" x2="360" :y2="gndY" :stroke="midNandOut === 1 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="midNandOut === 1 ? 2.4 : 1.3" />
          <MosfetSymbol kind="nmos" :x="360" :y="170" :active="midNandOut === 1" :gate-len="34" />

          <text x="368" y="40" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">Stage 2</text>
          <circle cx="360" cy="118" r="4" fill="var(--hw-sig-active)" />
          <line x1="360" y1="118" x2="394" y2="118" stroke="var(--hw-sig-active)" stroke-width="2.4" />
        </g>

        <!-- Mode 3: NOR Gate -->
        <g v-else>
          <line x1="188" y1="22" x2="188" y2="26" :stroke="pAOn && pBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="pAOn && pBOn ? 2.4 : 1.3" />
          <line x1="188" y1="74" x2="188" y2="78" :stroke="pAOn && pBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="pAOn && pBOn ? 2.4 : 1.3" />
          <line x1="188" y1="126" x2="188" y2="128" :stroke="pAOn && pBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="pAOn && pBOn ? 2.4 : 1.3" />
          <MosfetSymbol kind="pmos" :x="188" :y="50" :active="pAOn" :gate-len="32" gate-label="A" :state-text="pAOn ? 'ON' : 'OFF'" />
          <MosfetSymbol kind="pmos" :x="188" :y="102" :active="pBOn" :gate-len="32" gate-label="B" :state-text="pBOn ? 'ON' : 'OFF'" />

          <line x1="142" y1="128" x2="234" y2="128" stroke="var(--hw-sig-active)" stroke-width="2" />
          <line x1="142" y1="128" x2="142" y2="152" :stroke="nAOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="nAOn ? 2.4 : 1.3" />
          <line x1="142" y1="200" x2="142" :y2="gndY" :stroke="nAOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="nAOn ? 2.4 : 1.3" />
          <line x1="234" y1="128" x2="234" y2="152" :stroke="nBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="nBOn ? 2.4 : 1.3" />
          <line x1="234" y1="200" x2="234" :y2="gndY" :stroke="nBOn ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'" :stroke-width="nBOn ? 2.4 : 1.3" />

          <MosfetSymbol kind="nmos" :x="142" :y="176" :active="nAOn" :gate-len="30" gate-label="A" :state-text="nAOn ? 'ON' : 'OFF'" />
          <MosfetSymbol kind="nmos" :x="234" :y="176" :active="nBOn" :gate-len="28" gate-label="B" :state-text="nBOn ? 'ON' : 'OFF'" />

          <circle cx="188" cy="128" r="4" fill="var(--hw-sig-active)" />
          <polyline points="188,128 394,128 394,118" fill="none" stroke="var(--hw-sig-active)" stroke-width="2.4" />
        </g>

        <!-- Output Node Y & Load Capacitor C_load -->
        <circle cx="394" cy="118" r="4" fill="var(--hw-sig-active)" />
        <line x1="394" y1="118" x2="438" y2="118" stroke="var(--hw-sig-active)" stroke-width="2.2" />
        <text x="444" y="122" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          Y={{ state.outVal }}
        </text>

        <line x1="412" y1="118" x2="412" y2="152" stroke="var(--hw-sig-active)" stroke-width="2" />
        <line x1="398" y1="152" x2="426" y2="152" :stroke="state.outVal ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'" stroke-width="3" />
        <line x1="398" y1="164" x2="426" y2="164" stroke="var(--vp-c-text-2)" stroke-width="3" />
        <line x1="412" y1="164" x2="412" :y2="gndY" stroke="var(--vp-c-text-2)" stroke-width="2" />
        <text x="434" y="156" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="state.outVal ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          C_load
        </text>
        <text x="434" y="170" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          ({{ state.outVal ? 'V_DD' : '0 V' }})
        </text>

        <!-- Compact Telemetry Card -->
        <rect x="494" y="22" width="208" height="202" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="598" y="46" text-anchor="middle" font-size="12" font-weight="700" fill="var(--hw-sig-active)">
          {{ gate }}{{ gate === 'NAND' && fanIn > 2 ? ` (${fanIn}-in)` : '' }}: Y = {{ state.outVal }}
        </text>
        <text x="598" y="66" text-anchor="middle" font-size="10" font-weight="700" :fill="state.isPrimitive ? 'var(--hw-sig-a)' : 'var(--hw-sig-ctrl)'">
          {{ state.isPrimitive ? 'Single Inverting Stage' : 'Composite (2 Stages)' }}
        </text>
        <line x1="508" y1="78" x2="688" y2="78" stroke="var(--vp-c-divider)" />
        <text x="508" y="100" font-size="10" fill="var(--vp-c-text-2)">Transistors:</text>
        <text x="688" y="100" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ state.transistors }}T
        </text>
        <text x="508" y="124" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Path R_total:</text>
        <text x="508" y="140" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ state.seriesR }}
        </text>
        <text x="508" y="166" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Node Drains C_total:</text>
        <text x="508" y="182" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ state.nodeCap }}
        </text>
        <text x="508" y="208" font-size="9.5" font-weight="700" fill="var(--hw-sig-b)">
          Delay ~ {{ state.delayProduct }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      {{ state.note }}
    </div>
  </div>
</template>
