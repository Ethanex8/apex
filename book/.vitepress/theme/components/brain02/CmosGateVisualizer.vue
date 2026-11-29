<!--
  Purpose: Interactive CMOS transistor switch and RC capacitor visualizer comparing inverting
           primitives (NOT, NAND, NOR) against composite gates (AND) and fan-in scaling.
  Usage:   Embedded as <CmosGateVisualizer /> in Chapter 2 Section 1.
  Outputs: Gate-type selector, A/B input toggles, live pMOS pull-up vs. nMOS pull-down
           conducting paths, aligned parallel-plate load capacitor, and fan-in RC summary.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

type GateKind = 'NOT' | 'NAND' | 'NOR' | 'AND'

const gate = ref<GateKind>('NAND')
const inA = ref<number>(1)
const inB = ref<number>(1)

interface GateStats {
  transistors: number
  seriesR: string
  nodeCap: string
  outVal: number
  isPrimitive: boolean
  note: string
}

const state = computed<GateStats>(() => {
  const a = inA.value & 1
  const b = inB.value & 1
  if (gate.value === 'NOT') {
    return {
      transistors: 2,
      seriesR: '1R worst-case path',
      nodeCap: '2 C_d (1 pMOS + 1 nMOS)',
      outVal: a ^ 1,
      isPrimitive: true,
      note: 'A single pMOS on top and nMOS on bottom invert input A across one transistor stage.',
    }
  }
  if (gate.value === 'NAND') {
    return {
      transistors: 4,
      seriesR: '2R pull-down stack',
      nodeCap: '3 C_d (2 pMOS + 1 nMOS)',
      outVal: (a & b) ^ 1,
      isPrimitive: true,
      note: 'Parallel pMOS pull-ups add drain capacitance at out; series nMOS stacks 2R pull-down resistance when A=1, B=1.',
    }
  }
  if (gate.value === 'NOR') {
    return {
      transistors: 4,
      seriesR: '2R pull-up stack',
      nodeCap: '3 C_d (1 pMOS + 2 nMOS)',
      outVal: (a | b) ^ 1,
      isPrimitive: true,
      note: 'NOR swaps the stack to the top: series pMOS pull-ups drive 2R while parallel nMOS drains load out.',
    }
  }
  return {
    transistors: 6,
    seriesR: 'st.1: 2R | st.2: 1R',
    nodeCap: 'st.1: 3 C_d | st.2: 2 C_d',
    outVal: a & b,
    isPrimitive: false,
    note: 'Non-inverting AND chains a 4T NAND stage plus a 2T NOT inverter, summing the switching RC delays of two sequential stages.',
  }
})

const pAOn = computed(() => inA.value === 0)
const pBOn = computed(() => inB.value === 0)
const nAOn = computed(() => inA.value === 1)
const nBOn = computed(() => inB.value === 1)
const midNandOut = computed(() => (inA.value & inB.value) ^ 1)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">CMOS Pull-Up / Pull-Down Switches and RC Load Visualizer</div>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; align-items: center">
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

      <span class="hw-label" style="margin: 0 0 0 10px">Inputs:</span>
      <button type="button" class="hw-btn hw-mono" :class="{ active: inA === 1 }" @click="inA = inA ^ 1">
        A = {{ inA }}
      </button>
      <button v-if="gate !== 'NOT'" type="button" class="hw-btn hw-mono" :class="{ active: inB === 1 }" @click="inB = inB ^ 1">
        B = {{ inB }}
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect transistor switches and load capacitor</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 712 250"
        class="hw-svg-diagram"
        style="min-width: 550px"
        role="img"
        aria-label="CMOS pull-up pMOS network, pull-down nMOS network, and output RC load capacitor"
      >
        <!-- Power & Ground Rails -->
        <line x1="60" y1="22" x2="466" y2="22" stroke="var(--hw-amber)" stroke-width="2.2" />
        <text x="52" y="26" text-anchor="end" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          V_DD (1)
        </text>
        <line x1="60" y1="224" x2="466" y2="224" stroke="var(--vp-c-text-2)" stroke-width="2.2" />
        <text x="52" y="228" text-anchor="end" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          GND (0)
        </text>

        <!-- Mode 1: NOT Gate -->
        <g v-if="gate === 'NOT'">
          <line x1="210" y1="22" x2="210" y2="118" :stroke="pAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="pAOn ? 2.6 : 1.4" />
          <rect x="174" y="48" width="72" height="44" rx="7" fill="var(--vp-c-bg)" :stroke="pAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="pAOn ? 2 : 1.2" />
          <circle cx="168" cy="70" r="4.5" fill="var(--vp-c-bg)" :stroke="pAOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'" stroke-width="1.5" />
          <text x="210" y="67" text-anchor="middle" font-size="10" font-weight="700" :fill="pAOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">pMOS (A)</text>
          <text x="210" y="83" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ pAOn ? 'ON' : 'OFF' }}</text>

          <line x1="210" y1="118" x2="210" y2="224" :stroke="nAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="nAOn ? 2.6 : 1.4" />
          <rect x="174" y="144" width="72" height="44" rx="7" fill="var(--vp-c-bg)" :stroke="nAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="nAOn ? 2 : 1.2" />
          <text x="210" y="163" text-anchor="middle" font-size="10" font-weight="700" :fill="nAOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">nMOS (A)</text>
          <text x="210" y="179" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ nAOn ? 'ON' : 'OFF' }}</text>

          <line x1="210" y1="118" x2="394" y2="118" stroke="var(--vp-c-brand-1)" stroke-width="2.4" />
          <circle cx="210" cy="118" r="4" fill="var(--vp-c-brand-1)" />
        </g>

        <!-- Mode 2 & 4: NAND and AND (NAND + NOT) -->
        <g v-else-if="gate === 'NAND' || gate === 'AND'">
          <!-- Parallel pMOS pull-ups -->
          <line x1="142" y1="22" x2="142" y2="108" :stroke="pAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="pAOn ? 2.4 : 1.3" />
          <line x1="234" y1="22" x2="234" y2="108" :stroke="pBOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="pBOn ? 2.4 : 1.3" />
          <line x1="142" y1="108" x2="234" y2="108" stroke="var(--vp-c-brand-1)" stroke-width="2" />

          <rect x="106" y="42" width="72" height="40" rx="6" fill="var(--vp-c-bg)" :stroke="pAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="pAOn ? 1.9 : 1.1" />
          <circle cx="101" cy="62" r="4" fill="var(--vp-c-bg)" :stroke="pAOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'" stroke-width="1.4" />
          <text x="142" y="59" text-anchor="middle" font-size="9.5" font-weight="700" :fill="pAOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">pMOS (A)</text>
          <text x="142" y="74" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ pAOn ? 'ON' : 'OFF' }}</text>

          <rect x="198" y="42" width="72" height="40" rx="6" fill="var(--vp-c-bg)" :stroke="pBOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="pBOn ? 1.9 : 1.1" />
          <circle cx="193" cy="62" r="4" fill="var(--vp-c-bg)" :stroke="pBOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'" stroke-width="1.4" />
          <text x="234" y="59" text-anchor="middle" font-size="9.5" font-weight="700" :fill="pBOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">pMOS (B)</text>
          <text x="234" y="74" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ pBOn ? 'ON' : 'OFF' }}</text>

          <!-- Series nMOS pull-downs -->
          <line x1="188" y1="108" x2="188" y2="224" :stroke="nAOn && nBOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="nAOn && nBOn ? 2.4 : 1.3" />
          <rect x="152" y="122" width="72" height="36" rx="6" fill="var(--vp-c-bg)" :stroke="nAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="nAOn ? 1.9 : 1.1" />
          <text x="188" y="137" text-anchor="middle" font-size="9.5" font-weight="700" :fill="nAOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">nMOS (A)</text>
          <text x="188" y="151" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ nAOn ? 'ON' : 'OFF' }}</text>

          <rect x="152" y="172" width="72" height="36" rx="6" fill="var(--vp-c-bg)" :stroke="nBOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="nBOn ? 1.9 : 1.1" />
          <text x="188" y="187" text-anchor="middle" font-size="9.5" font-weight="700" :fill="nBOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">nMOS (B)</text>
          <text x="188" y="201" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ nBOn ? 'ON' : 'OFF' }}</text>

          <circle cx="188" cy="108" r="4" fill="var(--vp-c-brand-1)" />
          <template v-if="gate === 'NAND'">
            <polyline points="188,108 394,108 394,118" fill="none" stroke="var(--vp-c-brand-1)" stroke-width="2.4" />
          </template>
          <template v-else>
            <!-- Cleanly routed Stage-1 -> Stage-2 gate input rail -->
            <line x1="188" y1="108" x2="318" y2="108" stroke="var(--vp-c-brand-1)" stroke-width="2" />
            <text x="278" y="122" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
              ~(A &amp; B)={{ midNandOut }}
            </text>
            <polyline points="318,108 318,65 322,65" fill="none" stroke="var(--vp-c-brand-1)" stroke-width="1.6" />
            <polyline points="318,108 318,169 327,169" fill="none" stroke="var(--vp-c-brand-1)" stroke-width="1.6" />

            <line x1="360" y1="22" x2="360" y2="118" :stroke="midNandOut === 0 ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="midNandOut === 0 ? 2.4 : 1.3" />
            <rect x="327" y="46" width="66" height="38" rx="6" fill="var(--vp-c-bg)" :stroke="midNandOut === 0 ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="midNandOut === 0 ? 1.9 : 1.1" />
            <circle cx="322" cy="65" r="4" fill="var(--vp-c-bg)" :stroke="midNandOut === 0 ? 'var(--hw-green)' : 'var(--vp-c-text-2)'" stroke-width="1.4" />
            <text x="360" y="63" text-anchor="middle" font-size="9" font-weight="700" :fill="midNandOut === 0 ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">Stage 2</text>
            <text x="360" y="77" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">pMOS</text>

            <line x1="360" y1="118" x2="360" y2="224" :stroke="midNandOut === 1 ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="midNandOut === 1 ? 2.4 : 1.3" />
            <rect x="327" y="150" width="66" height="38" rx="6" fill="var(--vp-c-bg)" :stroke="midNandOut === 1 ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="midNandOut === 1 ? 1.9 : 1.1" />
            <text x="360" y="167" text-anchor="middle" font-size="9" font-weight="700" :fill="midNandOut === 1 ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">Stage 2</text>
            <text x="360" y="181" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">nMOS</text>
            <circle cx="360" cy="118" r="4" fill="var(--vp-c-brand-1)" />
            <line x1="360" y1="118" x2="394" y2="118" stroke="var(--vp-c-brand-1)" stroke-width="2.4" />
          </template>
        </g>

        <!-- Mode 3: NOR Gate -->
        <g v-else>
          <line x1="188" y1="22" x2="188" y2="128" :stroke="pAOn && pBOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="pAOn && pBOn ? 2.4 : 1.3" />
          <rect x="152" y="34" width="72" height="36" rx="6" fill="var(--vp-c-bg)" :stroke="pAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="pAOn ? 1.9 : 1.1" />
          <circle cx="147" cy="52" r="4" fill="var(--vp-c-bg)" :stroke="pAOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'" stroke-width="1.4" />
          <text x="188" y="50" text-anchor="middle" font-size="9.5" font-weight="700" :fill="pAOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">pMOS (A)</text>
          <text x="188" y="63" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ pAOn ? 'ON' : 'OFF' }}</text>

          <rect x="152" y="82" width="72" height="36" rx="6" fill="var(--vp-c-bg)" :stroke="pBOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="pBOn ? 1.9 : 1.1" />
          <circle cx="147" cy="100" r="4" fill="var(--vp-c-bg)" :stroke="pBOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'" stroke-width="1.4" />
          <text x="188" y="98" text-anchor="middle" font-size="9.5" font-weight="700" :fill="pBOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">pMOS (B)</text>
          <text x="188" y="111" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ pBOn ? 'ON' : 'OFF' }}</text>

          <line x1="142" y1="128" x2="234" y2="128" stroke="var(--vp-c-brand-1)" stroke-width="2" />
          <line x1="142" y1="128" x2="142" y2="224" :stroke="nAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="nAOn ? 2.4 : 1.3" />
          <line x1="234" y1="128" x2="234" y2="224" :stroke="nBOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="nBOn ? 2.4 : 1.3" />

          <rect x="106" y="154" width="72" height="40" rx="6" fill="var(--vp-c-bg)" :stroke="nAOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="nAOn ? 1.9 : 1.1" />
          <text x="142" y="172" text-anchor="middle" font-size="9.5" font-weight="700" :fill="nAOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">nMOS (A)</text>
          <text x="142" y="186" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ nAOn ? 'ON' : 'OFF' }}</text>

          <rect x="198" y="154" width="72" height="40" rx="6" fill="var(--vp-c-bg)" :stroke="nBOn ? 'var(--hw-green)' : 'var(--vp-c-divider)'" :stroke-width="nBOn ? 1.9 : 1.1" />
          <text x="234" y="172" text-anchor="middle" font-size="9.5" font-weight="700" :fill="nBOn ? 'var(--hw-green)' : 'var(--vp-c-text-2)'">nMOS (B)</text>
          <text x="234" y="186" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ nBOn ? 'ON' : 'OFF' }}</text>

          <circle cx="188" cy="128" r="4" fill="var(--vp-c-brand-1)" />
          <polyline points="188,128 394,128 394,118" fill="none" stroke="var(--vp-c-brand-1)" stroke-width="2.4" />
        </g>

        <!-- Output Node & Load Capacitor C_load -->
        <circle cx="394" cy="118" r="4" fill="var(--vp-c-brand-1)" />
        <line x1="394" y1="118" x2="412" y2="118" stroke="var(--vp-c-brand-1)" stroke-width="2.2" />
        <line x1="412" y1="118" x2="412" y2="152" stroke="var(--vp-c-brand-1)" stroke-width="2" />
        <line x1="398" y1="152" x2="426" y2="152" :stroke="state.outVal ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'" stroke-width="3" />
        <line x1="398" y1="164" x2="426" y2="164" stroke="var(--vp-c-text-2)" stroke-width="3" />
        <line x1="412" y1="164" x2="412" y2="224" stroke="var(--vp-c-text-2)" stroke-width="2" />
        <text x="434" y="156" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="state.outVal ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">
          C_load
        </text>
        <text x="434" y="170" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          ({{ state.outVal ? 'High' : '0 V' }})
        </text>

        <!-- Summary / RC Telemetry Panel -->
        <rect x="492" y="22" width="210" height="202" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.6" />
        <text x="597" y="46" text-anchor="middle" font-size="12" font-weight="700" fill="var(--vp-c-brand-1)">
          {{ gate }} Output = {{ state.outVal }}
        </text>
        <text x="597" y="66" text-anchor="middle" font-size="10" font-weight="700" :fill="state.isPrimitive ? 'var(--hw-green)' : 'var(--hw-amber)'">
          {{ state.isPrimitive ? 'Single Inverting Stage' : 'Composite (2 Stages)' }}
        </text>
        <line x1="506" y1="78" x2="688" y2="78" stroke="var(--vp-c-divider)" />
        <text x="506" y="100" font-size="10" fill="var(--vp-c-text-2)">Transistors:</text>
        <text x="688" y="100" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ state.transistors }}T
        </text>
        <text x="506" y="124" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
          {{ state.isPrimitive ? 'Series Path R:' : 'Per-Stage Path R:' }}
        </text>
        <text x="506" y="140" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ state.seriesR }}
        </text>
        <text x="506" y="168" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
          {{ state.isPrimitive ? 'Output Drains C_total:' : 'Per-Stage Drains C:' }}
        </text>
        <text x="506" y="184" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ state.nodeCap }}
        </text>
        <text x="506" y="210" font-size="9.5" fill="var(--hw-purple)">
          {{ state.isPrimitive ? 'Delay ~ R_total x C_total' : 'Delay ~ R1 C1 + R2 C2 (sum of stages)' }}
        </text>
      </svg>
    </div>

    <div style="margin-top: 8px; font-size: 12.5px; color: var(--vp-c-text-2)">
      {{ state.note }}
    </div>
  </div>
</template>
