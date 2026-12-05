<!--
  Purpose: Interactive CMOS transistor and gate-level schematic of SR latches, CMOS transmission-gate
           D latches, and CMOS master-slave rising-edge D flip-flops.
  Usage:   Embedded as <CmosLatchFlipFlopDiagram /> in Chapter 1 Section 2.
  Outputs: 3-tab selector (SR Latch, CMOS D Latch, Master-Slave DFF), live interactive inputs/clock
           phases, mobile-first state strip, and transistor/gate SVG schematics.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'
import MosfetSymbol from '../symbols/MosfetSymbol.vue'

type TabKind = 'sr' | 'dlatch' | 'dff'

const tab = ref<TabKind>('dlatch')

// Tab 1: SR NOR Latch state
const srS = ref<0 | 1>(1)
const srR = ref<0 | 1>(0)
const srStoredQ = ref<0 | 1>(1)

function setSrPreset(s: 0 | 1, r: 0 | 1): void {
  srS.value = s
  srR.value = r
  if (s === 1 && r === 0) srStoredQ.value = 1
  else if (s === 0 && r === 1) srStoredQ.value = 0
}

const srOutputs = computed(() => {
  if (srS.value === 1 && srR.value === 1) {
    return { q: 0, qn: 0, mode: 'FORBIDDEN (S=R=1 breaks Q != ~Q)', forbidden: true }
  }
  if (srS.value === 1 && srR.value === 0) {
    return { q: 1, qn: 0, mode: 'SET (top NOR=1, bottom NOR=0)', forbidden: false }
  }
  if (srS.value === 0 && srR.value === 1) {
    return { q: 0, qn: 1, mode: 'RESET (top NOR=0, bottom NOR=1)', forbidden: false }
  }
  return {
    q: srStoredQ.value,
    qn: srStoredQ.value ^ 1,
    mode: `HOLD (cross-coupled feedback retains Q=${srStoredQ.value})`,
    forbidden: false,
  }
})

// Tab 2: CMOS Transmission-Gate D Latch
const latchClk = ref<0 | 1>(1)
const latchD = ref<0 | 1>(1)
const latchStored = ref<0 | 1>(1)

function toggleLatchClk(): void {
  if (latchClk.value === 0) {
    latchClk.value = 1
    latchStored.value = latchD.value
  } else {
    latchClk.value = 0
  }
}

function toggleLatchD(): void {
  latchD.value = latchD.value === 1 ? 0 : 1
  if (latchClk.value === 1) {
    latchStored.value = latchD.value
  }
}

const latchState = computed(() => {
  const transparent = latchClk.value === 1
  const q = transparent ? latchD.value : latchStored.value
  const qn = q ^ 1
  return {
    transparent,
    x: q,
    qn,
    q,
    t1On: transparent,
    t2On: !transparent,
    note: transparent
      ? 'clk=1 turns input pass gate T1 ON and feedback gate T2 OFF: D drives internal node X and Q directly.'
      : 'clk=0 turns T1 OFF (isolating D) and T2 ON: Inv1 + Inv2 lock Q in a closed CMOS bistable loop.',
  }
})

// Tab 3: Master-Slave CMOS D Flip-Flop (4 clock phases)
interface DffPhase {
  id: number
  label: string
  clk: 0 | 1
  d: 0 | 1
  qm: 0 | 1
  q: 0 | 1
  masterSample: boolean
  slaveTransparent: boolean
  caption: string
}

const DFF_PHASES: DffPhase[] = [
  {
    id: 0,
    label: '1. clk=0, D=0',
    clk: 0,
    d: 0,
    qm: 0,
    q: 0,
    masterSample: true,
    slaveTransparent: false,
    caption: 'clk=0: Master T1 is ON (Q_m tracks D=0), while Slave T3 is OFF so Q stays isolated at 0.',
  },
  {
    id: 1,
    label: '2. clk=0, D->1',
    clk: 0,
    d: 1,
    qm: 1,
    q: 0,
    masterSample: true,
    slaveTransparent: false,
    caption: 'Pre-edge (clk=0): D rises to 1 and updates Master Q_m=1; Slave T3 stays OFF so Q holds 0.',
  },
  {
    id: 2,
    label: '3. clk 0->1 (Edge)',
    clk: 1,
    d: 1,
    qm: 1,
    q: 1,
    masterSample: false,
    slaveTransparent: true,
    caption: 'Rising edge (clk=1): Master T1 snaps OFF (locking Q_m=1 via T2), and Slave T3 opens to publish Q=1.',
  },
  {
    id: 3,
    label: '4. clk=1, D->0',
    clk: 1,
    d: 0,
    qm: 1,
    q: 1,
    masterSample: false,
    slaveTransparent: true,
    caption: 'High phase (clk=1): D drops to 0, but Master T1 is OFF so Q_m=1 and Q=1 stay immune until the next rising edge.',
  },
]

const dffIdx = ref<number>(2)
const dffPhase = computed(() => DFF_PHASES[dffIdx.value] ?? DFF_PHASES[0])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">CMOS and Gate-Level Internals of Latches and Flip-Flops</div>
    </div>
    <div class="hw-widget-subtitle">
      Inspect cross-coupled NOR/inverter feedback, CMOS transmission-gate D latches, and master-slave rising-edge flip-flops
    </div>

    <!-- Tab Selector -->
    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Circuit:</span>
      <button type="button" class="hw-btn hw-mono" :class="{ active: tab === 'sr' }" @click="tab = 'sr'">
        1. SR Latch (NOR + CMOS Loop)
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: tab === 'dlatch' }" @click="tab = 'dlatch'">
        2. CMOS D Latch (Transistors)
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: tab === 'dff' }" @click="tab = 'dff'">
        3. CMOS Master-Slave DFF
      </button>
    </div>

    <!-- Controls per Tab -->
    <div v-if="tab === 'sr'" style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Inputs:</span>
      <button type="button" class="hw-btn hw-mono" :class="{ active: srS === 1 && srR === 0 }" @click="setSrPreset(1, 0)">
        Set (S=1, R=0)
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: srS === 0 && srR === 0 }" @click="setSrPreset(0, 0)">
        Hold (S=0, R=0)
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: srS === 0 && srR === 1 }" @click="setSrPreset(0, 1)">
        Reset (S=0, R=1)
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: srS === 1 && srR === 1 }" @click="setSrPreset(1, 1)">
        Forbidden (S=1, R=1)
      </button>
    </div>

    <div v-else-if="tab === 'dlatch'" style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Controls:</span>
      <button type="button" class="hw-btn hw-mono" :class="{ active: latchClk === 1 }" @click="toggleLatchClk()">
        clk = {{ latchClk }} ({{ latchClk ? 'Transparent' : 'Latched' }})
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: latchD === 1 }" @click="toggleLatchD()">
        D = {{ latchD }}
      </button>
    </div>

    <div v-else style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Clock Phase:</span>
      <button
        v-for="p in DFF_PHASES"
        :key="p.id"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: dffIdx === p.id }"
        @click="dffIdx = p.id"
      >
        {{ p.label }}
      </button>
    </div>

    <!-- Mobile-First Result Strip -->
    <div v-if="tab === 'sr'" class="hw-result-strip hw-mono">
      <span :style="{ color: srOutputs.forbidden ? 'var(--hw-sig-critical)' : 'var(--hw-sig-state)', fontWeight: 700 }">
        Q = {{ srOutputs.q }}, ~Q = {{ srOutputs.qn }}
      </span>
      <span style="color: var(--vp-c-text-2)">{{ srOutputs.mode }}</span>
    </div>

    <div v-else-if="tab === 'dlatch'" class="hw-result-strip hw-mono">
      <span :style="{ color: latchState.transparent ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-state)', fontWeight: 700 }">
        {{ latchState.transparent ? 'T1=ON (D -> Q), T2=OFF' : 'T1=OFF (Isolated), T2=ON (Hold Loop)' }}
      </span>
      <span style="color: var(--hw-sig-active); font-weight: 700">
        X={{ latchState.x }}, ~Q={{ latchState.qn }}, Q={{ latchState.q }}
      </span>
    </div>

    <div v-else class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-ctrl); font-weight: 700">
        clk={{ dffPhase.clk }}, D={{ dffPhase.d }}
      </span>
      <span style="color: var(--hw-sig-b); font-weight: 700">
        Master Q_m={{ dffPhase.qm }} ({{ dffPhase.masterSample ? 'Sampling' : 'Locked' }})
      </span>
      <span style="color: var(--hw-sig-state); font-weight: 700">
        Slave Q={{ dffPhase.q }} ({{ dffPhase.slaveTransparent ? 'Publishing' : 'Isolated' }})
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace transistors, feedback wires, and logic nodes</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <!-- TAB 1 SVG: SR NOR Latch + CMOS Cross-Coupled Inverter Core -->
      <svg
        v-if="tab === 'sr'"
        viewBox="0 0 740 248"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="Cross-coupled NOR SR latch schematic paired with a 4-transistor CMOS bistable inverter loop"
      >
        <HwSvgDefs prefix="sr" />

        <!-- Left Panel: Cross-Coupled NOR SR Latch -->
        <rect x="10" y="10" width="386" height="228" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.3" />
        <text x="203" y="30" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">
          Cross-Coupled NOR SR Latch (8 Transistors)
        </text>

        <!-- R input top -->
        <text x="24" y="69" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          R = {{ srR }}
        </text>
        <line
          x1="72"
          y1="65"
          x2="139"
          y2="65"
          :stroke="srR ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
        />

        <!-- Top NOR drives Q -->
        <LogicGateSymbol
          type="NOR"
          :x="132"
          :y="53"
          :width="66"
          :height="44"
          :stroke="srOutputs.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-2)'"
          label="NOR"
        />
        <line
          x1="198"
          y1="75"
          x2="312"
          y2="75"
          :stroke="srOutputs.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="srOutputs.q ? 'url(#sr-arrow-state)' : 'url(#sr-arrow-muted)'"
        />
        <text x="320" y="79" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">
          Q = {{ srOutputs.q }}
        </text>

        <!-- Bottom NOR drives ~Q -->
        <LogicGateSymbol
          type="NOR"
          :x="132"
          :y="153"
          :width="66"
          :height="44"
          :stroke="srOutputs.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-2)'"
          label="NOR"
        />
        <line
          x1="198"
          y1="175"
          x2="312"
          y2="175"
          :stroke="srOutputs.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="srOutputs.qn ? 'url(#sr-arrow-b)' : 'url(#sr-arrow-muted)'"
        />
        <text x="320" y="179" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          ~Q = {{ srOutputs.qn }}
        </text>

        <!-- S input bottom -->
        <text x="24" y="190" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          S = {{ srS }}
        </text>
        <line
          x1="72"
          y1="186"
          x2="139"
          y2="186"
          :stroke="srS ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
        />

        <!-- Cross-coupled feedback wires -->
        <circle cx="238" cy="75" r="3" :fill="srOutputs.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" />
        <polyline
          points="238,75 238,116 112,136 112,164 139,164"
          fill="none"
          :stroke="srOutputs.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="1.7"
        />
        <circle cx="256" cy="175" r="3" :fill="srOutputs.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" />
        <polyline
          points="256,175 256,134 98,114 98,86 139,86"
          fill="none"
          :stroke="srOutputs.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'"
          stroke-width="1.7"
        />
        <text x="203" y="224" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          Positive feedback holds state whenever S=0, R=0
        </text>

        <!-- Right Panel: 4T CMOS Cross-Coupled Inverter Storage Core -->
        <rect x="410" y="10" width="320" height="228" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.4" />
        <text x="570" y="30" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">
          4T CMOS Inverter Loop (Hold Core)
        </text>

        <!-- VDD & GND rails -->
        <line x1="458" y1="48" x2="684" y2="48" stroke="var(--hw-sig-ctrl)" stroke-width="2" />
        <text x="448" y="52" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">V_DD</text>
        <line x1="458" y1="208" x2="684" y2="208" stroke="var(--vp-c-text-2)" stroke-width="2" />
        <text x="448" y="212" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">0 V</text>

        <!-- Left Inverter (drives ~Q from Q) -->
        <MosfetSymbol kind="pmos" :x="512" :y="84" :active="srOutputs.q === 0" gate-side="left" :gate-len="24" />
        <MosfetSymbol kind="nmos" :x="512" :y="168" :active="srOutputs.q === 1" gate-side="left" :gate-len="24" />
        <line x1="512" y1="48" x2="512" y2="60" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" />
        <line x1="512" y1="108" x2="512" y2="144" :stroke="srOutputs.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.8" />
        <line x1="512" y1="192" x2="512" y2="208" stroke="var(--vp-c-text-2)" stroke-width="1.5" />
        <!-- Left gates tied together -->
        <line x1="488" y1="84" x2="488" y2="168" :stroke="srOutputs.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />

        <!-- Right Inverter (drives Q from ~Q) -->
        <MosfetSymbol kind="pmos" :x="632" :y="84" :active="srOutputs.qn === 0" gate-side="right" :gate-len="24" />
        <MosfetSymbol kind="nmos" :x="632" :y="168" :active="srOutputs.qn === 1" gate-side="right" :gate-len="24" />
        <line x1="632" y1="48" x2="632" y2="60" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" />
        <line x1="632" y1="108" x2="632" y2="144" :stroke="srOutputs.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="1.8" />
        <line x1="632" y1="192" x2="632" y2="208" stroke="var(--vp-c-text-2)" stroke-width="1.5" />
        <line x1="656" y1="84" x2="656" y2="168" :stroke="srOutputs.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />

        <!-- Cross-coupled inverter feedback wires -->
        <circle cx="512" cy="126" r="3" :fill="srOutputs.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" />
        <polyline
          points="512,126 572,126 572,140 670,140 670,126 656,126"
          fill="none"
          :stroke="srOutputs.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'"
          stroke-width="1.6"
        />
        <text x="530" y="120" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          ~Q={{ srOutputs.qn }}
        </text>

        <circle cx="632" cy="116" r="3" :fill="srOutputs.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" />
        <polyline
          points="632,116 572,116 572,102 472,102 472,126 488,126"
          fill="none"
          :stroke="srOutputs.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="1.6"
        />
        <text x="594" y="110" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">
          Q={{ srOutputs.q }}
        </text>

        <text x="570" y="226" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          Core bistable loop reused inside D latches and SRAM cells
        </text>
      </svg>

      <!-- TAB 2 SVG: Full CMOS Transmission-Gate D Latch -->
      <svg
        v-else-if="tab === 'dlatch'"
        viewBox="0 0 740 272"
        class="hw-svg-diagram"
        style="min-width: 600px"
        role="img"
        aria-label="Transistor-level CMOS D latch schematic showing input transmission gate T1, two CMOS inverters Inv1 and Inv2, and feedback transmission gate T2"
      >
        <HwSvgDefs prefix="dl" />
        <rect x="8" y="8" width="724" height="256" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- VDD & GND rails spanning Inv1 & Inv2 (start right of x=226 feedback return) -->
        <line x1="264" y1="30" x2="540" y2="30" stroke="var(--hw-sig-ctrl)" stroke-width="2" />
        <text x="258" y="34" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">V_DD</text>
        <line x1="264" y1="194" x2="540" y2="194" stroke="var(--vp-c-text-2)" stroke-width="2" />
        <text x="258" y="198" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">0 V</text>

        <!-- D Input Wire -->
        <text x="22" y="116" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          D = {{ latchD }}
        </text>
        <line
          x1="68"
          y1="112"
          x2="112"
          y2="112"
          :stroke="latchD ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
        />

        <!-- Transmission Gate T1 (horizontal pass switch at x=112..196, y=112) -->
        <rect
          x="110"
          y="48"
          width="88"
          height="132"
          rx="6"
          fill="var(--vp-c-bg-soft)"
          :stroke="latchState.t1On ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'"
          stroke-width="1.5"
        />
        <text x="154" y="40" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="latchState.t1On ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          T1 ({{ latchState.t1On ? 'ON' : 'OFF' }})
        </text>
        <!-- Top pMOS rotated horizontally (active when ~clk = 0; gate tip at y=68) -->
        <text x="154" y="61" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">~clk={{ latchClk ^ 1 }}</text>
        <g transform="rotate(90, 154, 92)">
          <MosfetSymbol kind="pmos" :x="154" :y="92" :active="latchState.t1On" gate-side="left" :gate-len="24" />
        </g>
        <!-- Bottom nMOS rotated horizontally (active when clk = 1; gate tip at y=164) -->
        <g transform="rotate(90, 154, 140)">
          <MosfetSymbol kind="nmos" :x="154" :y="140" :active="latchState.t1On" gate-side="right" :gate-len="24" />
        </g>
        <text x="154" y="175" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">clk={{ latchClk }}</text>
        <!-- Split wires around T1 -->
        <polyline points="112,112 130,92" fill="none" :stroke="latchD ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <polyline points="112,112 130,140" fill="none" :stroke="latchD ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <polyline points="178,92 196,112" fill="none" :stroke="latchState.t1On && latchD ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <polyline points="178,140 196,112" fill="none" :stroke="latchState.t1On && latchD ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />

        <!-- Node X -> Inv 1 -->
        <line
          x1="196"
          y1="112"
          x2="288"
          y2="112"
          :stroke="latchState.x ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
        />
        <circle cx="226" cy="112" r="3" :fill="latchState.x ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" />
        <text x="226" y="102" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          X={{ latchState.x }}
        </text>

        <!-- CMOS Inverter 1 (drives ~Q at x=312) -->
        <text x="312" y="22" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">CMOS Inv 1</text>
        <MosfetSymbol kind="pmos" :x="312" :y="68" :active="latchState.x === 0" gate-side="left" :gate-len="24" />
        <MosfetSymbol kind="nmos" :x="312" :y="156" :active="latchState.x === 1" gate-side="left" :gate-len="24" />
        <line x1="312" y1="30" x2="312" y2="44" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" />
        <line x1="312" y1="92" x2="312" y2="132" :stroke="latchState.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.8" />
        <line x1="312" y1="180" x2="312" y2="194" stroke="var(--vp-c-text-2)" stroke-width="1.5" />
        <line x1="288" y1="68" x2="288" y2="156" :stroke="latchState.x ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" stroke-width="1.7" />

        <!-- Node ~Q -> Inv 2 -->
        <line
          x1="312"
          y1="112"
          x2="452"
          y2="112"
          :stroke="latchState.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
        />
        <text x="382" y="103" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          ~Q = {{ latchState.qn }}
        </text>

        <!-- CMOS Inverter 2 (drives Q at x=476) -->
        <text x="476" y="22" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">CMOS Inv 2</text>
        <MosfetSymbol kind="pmos" :x="476" :y="68" :active="latchState.qn === 0" gate-side="left" :gate-len="24" />
        <MosfetSymbol kind="nmos" :x="476" :y="156" :active="latchState.qn === 1" gate-side="left" :gate-len="24" />
        <line x1="476" y1="30" x2="476" y2="44" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" />
        <line x1="476" y1="92" x2="476" y2="132" :stroke="latchState.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="1.8" />
        <line x1="476" y1="180" x2="476" y2="194" stroke="var(--vp-c-text-2)" stroke-width="1.5" />
        <line x1="452" y1="68" x2="452" y2="156" :stroke="latchState.qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.7" />

        <!-- Q Output Wire -->
        <line
          x1="476"
          y1="112"
          x2="652"
          y2="112"
          :stroke="latchState.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="2.2"
          :marker-end="latchState.q ? 'url(#dl-arrow-state)' : 'url(#dl-arrow-muted)'"
        />
        <text x="660" y="116" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">
          Q = {{ latchState.q }}
        </text>

        <!-- Feedback Loop & Transmission Gate T2 (at y=224) -->
        <circle cx="574" cy="112" r="3" :fill="latchState.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" />
        <polyline
          points="574,112 574,224 446,224"
          fill="none"
          :stroke="latchState.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
        />
        <rect
          x="358"
          y="198"
          width="88"
          height="52"
          rx="6"
          fill="var(--vp-c-bg-soft)"
          :stroke="latchState.t2On ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'"
          stroke-width="1.5"
        />
        <text x="402" y="216" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="latchState.t2On ? 'var(--hw-sig-state)' : 'var(--vp-c-text-2)'">
          T2 ({{ latchState.t2On ? 'ON' : 'OFF' }})
        </text>
        <text x="402" y="232" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          nMOS:~clk={{ latchClk ^ 1 }}
        </text>
        <text x="402" y="245" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          pMOS:clk={{ latchClk }}
        </text>
        <polyline
          points="358,224 226,224 226,112"
          fill="none"
          :stroke="latchState.t2On && latchState.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
        />
      </svg>

      <!-- TAB 3 SVG: Master-Slave CMOS D Flip-Flop -->
      <svg
        v-else
        viewBox="0 0 740 250"
        class="hw-svg-diagram"
        style="min-width: 600px"
        role="img"
        aria-label="Master-slave CMOS D flip-flop schematic combining a negative-level master latch and positive-level slave latch"
      >
        <HwSvgDefs prefix="dff" />
        <rect x="8" y="8" width="724" height="234" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Master Stage Box -->
        <rect
          x="86"
          y="24"
          width="274"
          height="196"
          rx="8"
          fill="var(--vp-c-bg-soft)"
          :stroke="dffPhase.masterSample ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'"
          stroke-width="1.5"
        />
        <text x="223" y="42" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-b)">
          Master Latch (clk=0 Transparent, clk=1 Hold)
        </text>

        <!-- Slave Stage Box -->
        <rect
          x="398"
          y="24"
          width="274"
          height="196"
          rx="8"
          fill="var(--vp-c-bg-soft)"
          :stroke="dffPhase.slaveTransparent ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'"
          stroke-width="1.5"
        />
        <text x="535" y="42" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-state)">
          Slave Latch (clk=1 Transparent, clk=0 Hold)
        </text>

        <!-- Input D -->
        <text x="20" y="96" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          D={{ dffPhase.d }}
        </text>
        <line x1="58" y1="92" x2="100" y2="92" :stroke="dffPhase.d ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="2" />

        <!-- T1 (Master Input Pass Gate, active clk=0) -->
        <rect x="102" y="66" width="58" height="52" rx="5" fill="var(--vp-c-bg)" :stroke="dffPhase.masterSample ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" stroke-width="1.5" />
        <text x="131" y="86" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="dffPhase.masterSample ? 'var(--hw-sig-b)' : 'var(--vp-c-text-2)'">
          T1 {{ dffPhase.masterSample ? 'ON' : 'OFF' }}
        </text>
        <text x="131" y="101" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">~clk={{ dffPhase.clk ^ 1 }}</text>

        <!-- Master Inv1 -> Inv2 -> Q_m -->
        <line x1="160" y1="92" x2="190" y2="92" :stroke="dffPhase.qm ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.8" />
        <LogicGateSymbol type="NOT" :x="190" :y="74" :width="40" :height="36" stroke="var(--hw-sig-b)" label="I1" />
        <line x1="230" y1="92" x2="262" y2="92" stroke="var(--vp-c-text-2)" stroke-width="1.8" />
        <LogicGateSymbol type="NOT" :x="262" :y="74" :width="40" :height="36" stroke="var(--hw-sig-b)" label="I2" />

        <!-- Master Feedback T2 (active clk=1) -->
        <polyline points="326,92 326,172 284,172" fill="none" :stroke="!dffPhase.masterSample && dffPhase.qm ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />
        <rect x="218" y="150" width="66" height="44" rx="5" fill="var(--vp-c-bg)" :stroke="!dffPhase.masterSample ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" stroke-width="1.5" />
        <text x="251" y="168" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="!dffPhase.masterSample ? 'var(--hw-sig-b)' : 'var(--vp-c-text-2)'">
          T2 {{ !dffPhase.masterSample ? 'ON' : 'OFF' }}
        </text>
        <text x="251" y="183" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">clk={{ dffPhase.clk }}</text>
        <polyline points="218,172 175,172 175,92" fill="none" :stroke="!dffPhase.masterSample && dffPhase.qm ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />

        <!-- Node Q_m Bridge to Slave -->
        <line x1="302" y1="92" x2="414" y2="92" :stroke="dffPhase.qm ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="2" />
        <text x="378" y="82" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          Q_m={{ dffPhase.qm }}
        </text>

        <!-- T3 (Slave Input Pass Gate, active clk=1) -->
        <rect x="414" y="66" width="58" height="52" rx="5" fill="var(--vp-c-bg)" :stroke="dffPhase.slaveTransparent ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'" stroke-width="1.5" />
        <text x="443" y="86" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="dffPhase.slaveTransparent ? 'var(--hw-sig-state)' : 'var(--vp-c-text-2)'">
          T3 {{ dffPhase.slaveTransparent ? 'ON' : 'OFF' }}
        </text>
        <text x="443" y="101" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">clk={{ dffPhase.clk }}</text>

        <!-- Slave Inv3 -> Inv4 -> Q -->
        <line x1="472" y1="92" x2="502" y2="92" :stroke="dffPhase.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="1.8" />
        <LogicGateSymbol type="NOT" :x="502" :y="74" :width="40" :height="36" stroke="var(--hw-sig-state)" label="I3" />
        <line x1="542" y1="92" x2="574" y2="92" stroke="var(--vp-c-text-2)" stroke-width="1.8" />
        <LogicGateSymbol type="NOT" :x="574" :y="74" :width="40" :height="36" stroke="var(--hw-sig-state)" label="I4" />

        <!-- Slave Feedback T4 (active clk=0) -->
        <polyline points="638,92 638,172 596,172" fill="none" :stroke="!dffPhase.slaveTransparent && dffPhase.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />
        <rect x="530" y="150" width="66" height="44" rx="5" fill="var(--vp-c-bg)" :stroke="!dffPhase.slaveTransparent ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'" stroke-width="1.5" />
        <text x="563" y="168" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="!dffPhase.slaveTransparent ? 'var(--hw-sig-state)' : 'var(--vp-c-text-2)'">
          T4 {{ !dffPhase.slaveTransparent ? 'ON' : 'OFF' }}
        </text>
        <text x="563" y="183" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">~clk={{ dffPhase.clk ^ 1 }}</text>
        <polyline points="530,172 487,172 487,92" fill="none" :stroke="!dffPhase.slaveTransparent && dffPhase.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />

        <!-- Output Q -->
        <line
          x1="614"
          y1="92"
          x2="686"
          y2="92"
          :stroke="dffPhase.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="2.2"
          :marker-end="dffPhase.q ? 'url(#dff-arrow-state)' : 'url(#dff-arrow-muted)'"
        />
        <text x="692" y="96" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">
          Q={{ dffPhase.q }}
        </text>

        <!-- Async Reset / Enable annotation -->
        <text x="370" y="234" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          Async reset (CLR_N) swaps I1/I3 for NAND/NOR gates; Clock Enable (CE) gates the clk input with an AND or feedback MUX
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      {{
        tab === 'sr'
          ? 'Cross-coupled NOR gates wrap the 4-transistor CMOS inverter storage loop with explicit Set and Reset controls.'
          : tab === 'dlatch'
            ? latchState.note
            : dffPhase.caption
      }}
    </div>
  </div>
</template>
