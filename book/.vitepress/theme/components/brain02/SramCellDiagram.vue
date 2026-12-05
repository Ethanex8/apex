<!--
  Purpose: Interactive 6-transistor CMOS SRAM bitcell schematic illustrating Hold, Read, Write 0,
           and Write 1 operations across Wordline (WL) access nMOS transistors and complementary Bitlines (BL, ~BL).
  Usage:   Embedded as <SramCellDiagram /> in Chapter 1 Section 3.
  Outputs: Operation mode buttons, live node voltages (Q, ~Q, BL, ~BL, WL), and 6T MOSFET SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import MosfetSymbol from '../symbols/MosfetSymbol.vue'

type SramOp = 'hold1' | 'read1' | 'write0' | 'write1'

interface OpSpec {
  id: SramOp
  label: string
  wl: 0 | 1
  q: 0 | 1
  blText: string
  blnText: string
  accessOn: boolean
  summary: string
  caption: string
}

const OPS: OpSpec[] = [
  {
    id: 'hold1',
    label: 'Hold (Q=1)',
    wl: 0,
    q: 1,
    blText: 'Idle',
    blnText: 'Idle',
    accessOn: false,
    summary: 'WL=0: Access transistors M5/M6 OFF · Inverter pair locks Q=1, ~Q=0',
    caption: 'With Wordline WL=0, M5 and M6 disconnect the bitcell from the bitlines so M1–M4 hold Q=1 indefinitely with near-zero static current.',
  },
  {
    id: 'read1',
    label: 'Read (Q=1)',
    wl: 1,
    q: 1,
    blText: 'V_DD (1)',
    blnText: 'V_DD -> drops',
    accessOn: true,
    summary: 'WL=1: Precharge BL=~BL=V_DD · M4 pulls ~BL down while M1 keeps Q=1',
    caption: 'To read without disturbing Q=1, precharge both bitlines to V_DD and raise WL=1: strong pull-down M4 sinks ~BL slightly toward 0 V so the sense amplifier detects BL > ~BL.',
  },
  {
    id: 'write0',
    label: 'Write 0',
    wl: 1,
    q: 0,
    blText: 'Driven 0 V',
    blnText: 'Driven V_DD',
    accessOn: true,
    summary: 'WL=1: Write driver forces BL=0 V, ~BL=V_DD · Overpowers M1 to flip Q=0',
    caption: 'To overwrite Q=1 with 0, strong peripheral write drivers force BL=0 V and ~BL=V_DD: access nMOS M5 overpowers weak pMOS pull-up M1, flipping Q to 0 and ~Q to 1.',
  },
  {
    id: 'write1',
    label: 'Write 1',
    wl: 1,
    q: 1,
    blText: 'Driven V_DD',
    blnText: 'Driven 0 V',
    accessOn: true,
    summary: 'WL=1: Write driver forces BL=V_DD, ~BL=0 V · Overpowers M2 to flip Q=1',
    caption: 'To write 1, the write driver pulls ~BL to 0 V and BL to V_DD: access nMOS M6 pulls node ~Q down against weak pMOS M2, snapping Q to 1.',
  },
]

const op = ref<SramOp>('read1')
const spec = computed(() => OPS.find((o) => o.id === op.value) ?? OPS[0])
const qn = computed(() => spec.value.q ^ 1)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Six-Transistor (6T) CMOS SRAM Bitcell</div>
    </div>
    <div class="hw-widget-subtitle">
      Switch between Hold, Read, Write 0, and Write 1 to inspect Wordline (WL) access transistors and Bitline (BL / ~BL) charge flow
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Operation:</span>
      <button
        v-for="item in OPS"
        :key="item.id"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: op === item.id }"
        @click="op = item.id"
      >
        {{ item.label }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span :style="{ color: spec.wl ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)', fontWeight: 700 }">
        WL = {{ spec.wl }}
      </span>
      <span style="color: var(--hw-sig-state); font-weight: 700">
        Stored Q = {{ spec.q }}, ~Q = {{ qn }}
      </span>
      <span style="color: var(--hw-sig-active)">{{ spec.summary }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the 6T CMOS bitcell, Wordline WL, and Bitlines BL / ~BL</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 278"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="Six-transistor CMOS SRAM cell showing M1-M4 cross-coupled inverters and M5-M6 wordline access transistors connected to BL and ~BL"
      >
        <HwSvgDefs prefix="sram" />
        <rect x="8" y="8" width="724" height="262" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Wordline WL Top Control Rail -->
        <line
          x1="76"
          y1="28"
          x2="664"
          y2="28"
          :stroke="spec.wl ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          stroke-width="2.2"
        />
        <text x="66" y="32" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="spec.wl ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          WL={{ spec.wl }}
        </text>
        <text x="370" y="21" text-anchor="middle" font-size="9.5" font-weight="700" :fill="spec.wl ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          Row Wordline (selects entire row of cells)
        </text>

        <!-- Vertical Bitline BL (left) -->
        <line
          x1="76"
          y1="48"
          x2="76"
          y2="246"
          :stroke="op === 'write0' ? 'var(--hw-sig-critical)' : 'var(--hw-sig-a)'"
          stroke-width="2.4"
        />
        <text x="76" y="262" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          BL ({{ spec.blText }})
        </text>

        <!-- Vertical Bitline ~BL (right) -->
        <line
          x1="664"
          y1="48"
          x2="664"
          y2="246"
          :stroke="op === 'write1' ? 'var(--hw-sig-critical)' : 'var(--hw-sig-b)'"
          stroke-width="2.4"
        />
        <text x="664" y="262" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          ~BL ({{ spec.blnText }})
        </text>

        <!-- Access Transistor M5 (left, rotated horizontally at x=140, y=144) -->
        <g transform="rotate(90, 140, 144)">
          <MosfetSymbol kind="nmos" :x="140" :y="144" :active="spec.accessOn" gate-side="left" :gate-len="24" />
        </g>
        <line x1="140" y1="28" x2="140" y2="120" :stroke="spec.wl ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />
        <line x1="76" y1="144" x2="116" y2="144" stroke="var(--hw-sig-a)" stroke-width="2" />
        <line x1="164" y1="144" x2="264" y2="144" :stroke="spec.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="2" />
        <text x="140" y="170" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="spec.accessOn ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          M5 ({{ spec.accessOn ? 'ON' : 'OFF' }})
        </text>

        <!-- Access Transistor M6 (right, rotated horizontally at x=600, y=144) -->
        <g transform="rotate(90, 600, 144)">
          <MosfetSymbol kind="nmos" :x="600" :y="144" :active="spec.accessOn" gate-side="left" :gate-len="24" />
        </g>
        <line x1="600" y1="28" x2="600" y2="120" :stroke="spec.wl ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />
        <line x1="476" y1="144" x2="576" y2="144" :stroke="qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="2" />
        <line x1="624" y1="144" x2="664" y2="144" stroke="var(--hw-sig-b)" stroke-width="2" />
        <text x="600" y="170" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="spec.accessOn ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          M6 ({{ spec.accessOn ? 'ON' : 'OFF' }})
        </text>

        <!-- Central 4T Cross-Coupled Inverter Core Frame -->
        <rect x="206" y="48" width="328" height="196" rx="8" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <line x1="234" y1="68" x2="506" y2="68" stroke="var(--hw-sig-ctrl)" stroke-width="2" />
        <text x="370" y="61" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">V_DD</text>
        <line x1="234" y1="226" x2="506" y2="226" stroke="var(--vp-c-text-2)" stroke-width="2" />
        <text x="370" y="239" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">0 V (GND)</text>

        <!-- Left Inverter (M1 pMOS, M3 nMOS -> drives Q) -->
        <MosfetSymbol kind="pmos" :x="264" :y="102" :active="qn === 0" gate-side="right" :gate-len="24" />
        <MosfetSymbol kind="nmos" :x="264" :y="186" :active="qn === 1" gate-side="right" :gate-len="24" />
        <line x1="264" y1="68" x2="264" y2="78" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" />
        <line x1="264" y1="126" x2="264" y2="162" :stroke="spec.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="2" />
        <line x1="264" y1="210" x2="264" y2="226" stroke="var(--vp-c-text-2)" stroke-width="1.5" />
        <line x1="288" y1="102" x2="288" y2="186" :stroke="qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />
        <text x="234" y="106" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">M1</text>
        <text x="234" y="190" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">M3</text>

        <!-- Right Inverter (M2 pMOS, M4 nMOS -> drives ~Q) -->
        <MosfetSymbol kind="pmos" :x="476" :y="102" :active="spec.q === 0" gate-side="left" :gate-len="24" />
        <MosfetSymbol kind="nmos" :x="476" :y="186" :active="spec.q === 1" gate-side="left" :gate-len="24" />
        <line x1="476" y1="68" x2="476" y2="78" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" />
        <line x1="476" y1="126" x2="476" y2="162" :stroke="qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" stroke-width="2" />
        <line x1="476" y1="210" x2="476" y2="226" stroke="var(--vp-c-text-2)" stroke-width="1.5" />
        <line x1="452" y1="102" x2="452" y2="186" :stroke="spec.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="1.6" />
        <text x="494" y="106" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">M2</text>
        <text x="494" y="190" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">M4</text>

        <!-- Cross-coupling between Q and ~Q -->
        <circle cx="264" cy="144" r="3.2" :fill="spec.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" />
        <polyline
          points="264,144 344,144 396,120 452,120"
          fill="none"
          :stroke="spec.q ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
        />
        <text x="256" y="135" text-anchor="end" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">
          Q={{ spec.q }}
        </text>

        <circle cx="476" cy="144" r="3.2" :fill="qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" />
        <polyline
          points="476,144 396,144 344,168 288,168"
          fill="none"
          :stroke="qn ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'"
          stroke-width="1.8"
        />
        <text x="484" y="135" text-anchor="start" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          ~Q={{ qn }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">{{ spec.caption }}</div>
  </div>
</template>
