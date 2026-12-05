<!--
  Purpose: Interactive dual-panel schematic and timing waveform contrasting a transparent level-sensitive
           D latch against a rising-edge master-slave D flip-flop across four clock phases.
  Usage:   Embedded as <LatchVsFlipFlopDiagram /> in Chapter 1 Section 2 alongside <CmosLatchFlipFlopDiagram />.
  Outputs: Step controls, pre/post-edge state strip, and gate-level/timing SVG waveforms.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

interface StepSpec {
  id: number
  label: string
  clk: 0 | 1
  d: 0 | 1
  edgeLabel: string
  latchQPrev: 0 | 1
  latchQNext: 0 | 1
  ffQPrev: 0 | 1
  ffQNext: 0 | 1
  note: string
}

const STEPS: StepSpec[] = [
  {
    id: 0,
    label: '1. clk = 0, D = 0 (Hold)',
    clk: 0,
    d: 0,
    edgeLabel: 'CLK LOW',
    latchQPrev: 0,
    latchQNext: 0,
    ffQPrev: 0,
    ffQNext: 0,
    note: 'Both elements hold Q = 0 while clk stays LOW.',
  },
  {
    id: 1,
    label: '2. clk = 0, D -> 1 (Pre-Edge)',
    clk: 0,
    d: 1,
    edgeLabel: 'PRE-EDGE',
    latchQPrev: 0,
    latchQNext: 0,
    ffQPrev: 0,
    ffQNext: 0,
    note: 'D rises to 1 before the clock tick: the closed D latch ignores D, while the flip-flop master captures D=1 behind a closed slave.',
  },
  {
    id: 2,
    label: '3. clk 0->1 (Rising Edge)',
    clk: 1,
    d: 1,
    edgeLabel: 'POSEDGE',
    latchQPrev: 0,
    latchQNext: 1,
    ffQPrev: 0,
    ffQNext: 1,
    note: 'Rising edge publishes D = 1 into both Q outputs.',
  },
  {
    id: 3,
    label: '4. clk = 1, D -> 0 (High Phase)',
    clk: 1,
    d: 0,
    edgeLabel: 'CLK HIGH',
    latchQPrev: 1,
    latchQNext: 0,
    ffQPrev: 1,
    ffQNext: 1,
    note: 'D drops to 0 while clk = 1: the transparent D latch leaks D -> Q = 0, while the master-slave flip-flop isolates Q = 1.',
  },
]

const activeStep = ref<number>(3)
const step = computed<StepSpec>(() => STEPS[activeStep.value])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Level-Sensitive D Latch vs. Rising-Edge D Flip-Flop Timing</div>
    </div>
    <div class="hw-widget-subtitle">
      Step through the four clock phases to compare transparent high-phase leakage against strict rising-edge isolation
    </div>

    <div class="hw-preset-pills" style="margin-bottom: 8px">
      <button
        v-for="s in STEPS"
        :key="s.id"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: activeStep === s.id }"
        @click="activeStep = s.id"
      >
        {{ s.label }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-ctrl); font-weight: 700">
        Phase: {{ step.edgeLabel }} (clk={{ step.clk }}, D={{ step.d }})
      </span>
      <span :style="{ color: step.latchQNext !== step.ffQNext ? 'var(--hw-sig-critical)' : 'var(--hw-sig-a)', fontWeight: 700 }">
        D-Latch: {{ step.latchQPrev }} -> {{ step.latchQNext }}
      </span>
      <span style="color: var(--hw-sig-state); font-weight: 700">
        D-Flip-Flop: {{ step.ffQPrev }} -> {{ step.ffQNext }}
      </span>
    </div>

    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 12px">
      <!-- PANEL 1: D LATCH TIMING -->
      <svg
        viewBox="0 0 320 226"
        class="hw-svg-diagram"
        role="img"
        aria-label="Level-sensitive D latch feedback MUX symbol and waveform showing transparent window when clk is 1"
      >
        <HwSvgDefs prefix="lff1" />
        <rect x="4" y="4" width="312" height="218" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="160" y="23" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--vp-c-text-1)">
          D Latch (Transparent While clk = 1)
        </text>

        <text x="18" y="54" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          D={{ step.d }}
        </text>
        <line x1="56" y1="50" x2="122" y2="50" :stroke="step.d ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="2" />

        <!-- MUX-based Latch Feedback Loop -->
        <LogicGateSymbol
          type="MUX2"
          :x="122"
          :y="38"
          :width="44"
          :height="48"
          :stroke="step.clk ? 'var(--hw-sig-critical)' : 'var(--vp-c-text-2)'"
          :in-labels="['1:D', '0:Q']"
          :select-label="`clk=${step.clk}`"
          :select-below="true"
        />
        <line
          x1="166"
          y1="62"
          x2="254"
          y2="62"
          :stroke="step.latchQNext ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="step.latchQNext ? 'url(#lff1-arrow-state)' : 'url(#lff1-arrow-muted)'"
        />
        <polyline
          points="220,62 220,106 106,106 106,74 122,74"
          fill="none"
          :stroke="!step.clk && step.latchQNext ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="1.5"
        />
        <text x="260" y="66" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Q={{ step.latchQNext }}
        </text>

        <!-- Mini Waveform -->
        <text x="22" y="138" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">clk</text>
        <path d="M 52 140 L 172 140 L 172 126 L 292 126" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" />

        <text x="22" y="164" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">D</text>
        <path d="M 52 166 L 112 166 L 112 152 L 232 152 L 232 166 L 292 166" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.8" />

        <text x="22" y="190" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">Q</text>
        <path d="M 52 192 L 172 192 L 172 178 L 232 178 L 232 192 L 292 192" fill="none" stroke="var(--hw-sig-critical)" stroke-width="2" />

        <rect
          :x="52 + activeStep * 60"
          y="122"
          width="60"
          height="74"
          fill="var(--vp-c-brand-soft)"
          stroke="var(--vp-c-brand-1)"
          stroke-width="1.2"
          rx="3"
        />
        <text x="160" y="213" text-anchor="middle" font-size="9.5" font-weight="600" :fill="activeStep === 3 ? 'var(--hw-sig-critical)' : 'var(--vp-c-text-2)'">
          {{ activeStep === 3 ? 'Leaks D=0 change mid-high phase' : `Before: Q=${step.latchQPrev} -> After: Q=${step.latchQNext}` }}
        </text>
      </svg>

      <!-- PANEL 2: MASTER-SLAVE D FLIP-FLOP TIMING -->
      <svg
        viewBox="0 0 320 226"
        class="hw-svg-diagram"
        role="img"
        aria-label="Master-slave D flip-flop standard symbol and waveform capturing D strictly on rising clock edge"
      >
        <HwSvgDefs prefix="lff2" />
        <rect x="4" y="4" width="312" height="218" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="160" y="23" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--vp-c-text-1)">
          D Flip-Flop (Rising Edge Only)
        </text>

        <text x="18" y="54" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          D={{ step.d }}
        </text>
        <line x1="56" y1="50" x2="96" y2="50" :stroke="step.d ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" stroke-width="2" />

        <text x="18" y="96" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          clk={{ step.clk }}
        </text>
        <line x1="56" y1="92" x2="96" y2="92" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" />

        <!-- Master-Slave Paired Latches inside IEEE DFF symbol -->
        <rect x="96" y="36" width="144" height="66" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-state)" stroke-width="1.8" />
        <polygon points="96,86 105,92 96,98" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" />
        <rect x="108" y="42" width="54" height="34" rx="4" fill="var(--vp-c-bg)" :stroke="!step.clk ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" stroke-width="1.3" />
        <text x="135" y="58" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-b)">Master</text>
        <text x="135" y="71" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ !step.clk ? 'OPEN' : 'HOLD' }}</text>

        <line x1="162" y1="59" x2="176" y2="59" stroke="var(--hw-sig-b)" stroke-width="1.5" />

        <rect x="176" y="42" width="54" height="34" rx="4" fill="var(--vp-c-bg)" :stroke="step.clk ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'" stroke-width="1.3" />
        <text x="203" y="58" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-state)">Slave</text>
        <text x="203" y="71" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">{{ step.clk ? 'OPEN' : 'HOLD' }}</text>
        <text x="172" y="92" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          ~clk | clk
        </text>

        <line
          x1="240"
          y1="62"
          x2="262"
          y2="62"
          :stroke="step.ffQNext ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="step.ffQNext ? 'url(#lff2-arrow-state)' : 'url(#lff2-arrow-muted)'"
        />
        <text x="266" y="66" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Q={{ step.ffQNext }}
        </text>

        <!-- Mini Waveform -->
        <text x="22" y="138" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">clk</text>
        <path d="M 52 140 L 172 140 L 172 126 L 292 126" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" />

        <text x="22" y="164" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">D</text>
        <path d="M 52 166 L 112 166 L 112 152 L 232 152 L 232 166 L 292 166" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.8" />

        <text x="22" y="190" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">Q</text>
        <path d="M 52 192 L 172 192 L 172 178 L 292 178" fill="none" stroke="var(--hw-sig-state)" stroke-width="2" />

        <rect
          :x="52 + activeStep * 60"
          y="122"
          width="60"
          height="74"
          fill="var(--vp-c-brand-soft)"
          stroke="var(--vp-c-brand-1)"
          stroke-width="1.2"
          rx="3"
        />
        <text x="160" y="213" text-anchor="middle" font-size="9.5" font-weight="600" fill="var(--hw-sig-state)">
          {{ `Before: Q=${step.ffQPrev} -> After: Q=${step.ffQNext}` }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">{{ step.note }}</div>
  </div>
</template>
