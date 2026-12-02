<!--
  Purpose: Interactive dual-panel schematic and timing waveform contrasting a level-sensitive
           D latch against a rising-edge master-slave D flip-flop across pre-edge, edge, and
           high-clock phases.
  Usage:   Embedded as <LatchVsFlipFlopDiagram /> in Chapter 2 Section 6.
  Outputs: Step controls, pre/post-edge state strip, and side-by-side SVG circuits + waveforms.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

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
    note: 'D rises to 1 before the clock tick; neither output changes yet.',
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
    note: 'Rising edge captures D = 1 into both Q outputs.',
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
    note: 'D drops to 0 while clk = 1: the transparent D latch leaks D -> Q = 0, while the flip-flop isolates Q = 1.',
  },
]

const activeStep = ref<number>(3)
const step = computed<StepSpec>(() => STEPS[activeStep.value])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Level-Sensitive D Latch vs. Rising-Edge D Flip-Flop</div>
    </div>
    <div class="hw-widget-subtitle">
      Step through the four clock phases to compare transparent level-sensitive tracking against strict rising-edge capture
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
      <!-- PANEL 1: D LATCH -->
      <svg
        viewBox="0 0 320 218"
        class="hw-svg-diagram"
        role="img"
        aria-label="Level-sensitive D latch schematic and waveform showing transparent window when clk is 1"
      >
        <HwSvgDefs prefix="lff1" />
        <rect x="4" y="4" width="312" height="210" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="160" y="23" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--vp-c-text-1)">
          D Latch (Transparent While clk = 1)
        </text>

        <!-- D wire -->
        <text x="20" y="57" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          D = {{ step.d }}
        </text>
        <line
          x1="60"
          y1="53"
          x2="112"
          y2="53"
          :stroke="step.d ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="step.d ? 'url(#lff1-arrow-a)' : 'url(#lff1-arrow-muted)'"
        />

        <!-- clk wire -->
        <text x="20" y="95" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          clk = {{ step.clk }}
        </text>
        <line
          x1="68"
          y1="91"
          x2="112"
          y2="91"
          :stroke="step.clk ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="step.clk ? 'url(#lff1-arrow-ctrl)' : 'url(#lff1-arrow-muted)'"
        />

        <!-- Latch Box -->
        <rect
          x="116"
          y="38"
          width="92"
          height="68"
          rx="6"
          fill="var(--vp-c-bg-soft)"
          :stroke="step.clk ? 'var(--hw-sig-critical)' : 'var(--vp-c-divider)'"
          stroke-width="1.8"
        />
        <text x="162" y="64" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          D Latch
        </text>
        <text
          x="162"
          y="82"
          text-anchor="middle"
          font-size="9.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="step.clk ? 'var(--hw-sig-critical)' : 'var(--vp-c-text-2)'"
        >
          {{ step.clk ? 'TRANSPARENT' : 'HOLDING' }}
        </text>

        <!-- Output Q wire -->
        <line
          x1="208"
          y1="66"
          x2="254"
          y2="66"
          :stroke="step.latchQNext ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="step.latchQNext ? 'url(#lff1-arrow-state)' : 'url(#lff1-arrow-muted)'"
        />
        <text x="260" y="70" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Q={{ step.latchQNext }}
        </text>

        <!-- Mini Waveform -->
        <text x="22" y="130" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">clk</text>
        <path d="M 52 132 L 172 132 L 172 118 L 292 118" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" />

        <text x="22" y="156" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">D</text>
        <path d="M 52 158 L 112 158 L 112 144 L 232 144 L 232 158 L 292 158" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.8" />

        <text x="22" y="182" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">Q</text>
        <path d="M 52 184 L 172 184 L 172 170 L 232 170 L 232 184 L 292 184" fill="none" stroke="var(--hw-sig-critical)" stroke-width="2" />

        <!-- Active Phase Cursor -->
        <rect
          :x="52 + activeStep * 60"
          y="114"
          width="60"
          height="74"
          fill="var(--vp-c-brand-soft)"
          stroke="var(--vp-c-brand-1)"
          stroke-width="1.2"
          rx="3"
        />
        <text x="160" y="205" text-anchor="middle" font-size="9.5" font-weight="600" :fill="activeStep === 3 ? 'var(--hw-sig-critical)' : 'var(--vp-c-text-2)'">
          {{ activeStep === 3 ? 'Leaks D=0 change mid-high phase' : `Before: Q=${step.latchQPrev} -> After: Q=${step.latchQNext}` }}
        </text>
      </svg>

      <!-- PANEL 2: MASTER-SLAVE D FLIP-FLOP -->
      <svg
        viewBox="0 0 320 218"
        class="hw-svg-diagram"
        role="img"
        aria-label="Master-slave D flip-flop schematic and waveform capturing D strictly on rising clock edge"
      >
        <HwSvgDefs prefix="lff2" />
        <rect x="4" y="4" width="312" height="210" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />
        <text x="160" y="23" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--vp-c-text-1)">
          D Flip-Flop (Rising Edge Only)
        </text>

        <!-- D wire -->
        <text x="20" y="57" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          D = {{ step.d }}
        </text>
        <line
          x1="60"
          y1="53"
          x2="112"
          y2="53"
          :stroke="step.d ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="step.d ? 'url(#lff2-arrow-a)' : 'url(#lff2-arrow-muted)'"
        />

        <!-- clk wire -->
        <text x="20" y="95" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          clk = {{ step.clk }}
        </text>
        <line
          x1="68"
          y1="91"
          x2="112"
          y2="91"
          :stroke="step.clk ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="step.clk ? 'url(#lff2-arrow-ctrl)' : 'url(#lff2-arrow-muted)'"
        />

        <!-- Flip-Flop Box with edge clock triangle -->
        <rect
          x="116"
          y="38"
          width="92"
          height="68"
          rx="6"
          fill="var(--vp-c-bg-soft)"
          stroke="var(--hw-sig-state)"
          stroke-width="1.8"
        />
        <polygon points="116,85 126,91 116,97" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" />
        <text x="164" y="64" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          D Flip-Flop
        </text>
        <text x="164" y="82" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">
          {{ activeStep === 2 ? 'SAMPLE D' : 'ISOLATED' }}
        </text>

        <!-- Output Q wire -->
        <line
          x1="208"
          y1="66"
          x2="254"
          y2="66"
          :stroke="step.ffQNext ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          stroke-width="2"
          :marker-end="step.ffQNext ? 'url(#lff2-arrow-state)' : 'url(#lff2-arrow-muted)'"
        />
        <text x="260" y="70" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Q={{ step.ffQNext }}
        </text>

        <!-- Mini Waveform -->
        <text x="22" y="130" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">clk</text>
        <path d="M 52 132 L 172 132 L 172 118 L 292 118" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" />

        <text x="22" y="156" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">D</text>
        <path d="M 52 158 L 112 158 L 112 144 L 232 144 L 232 158 L 292 158" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.8" />

        <text x="22" y="182" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">Q</text>
        <path d="M 52 184 L 172 184 L 172 170 L 292 170" fill="none" stroke="var(--hw-sig-state)" stroke-width="2" />

        <!-- Active Phase Cursor -->
        <rect
          :x="52 + activeStep * 60"
          y="114"
          width="60"
          height="74"
          fill="var(--vp-c-brand-soft)"
          stroke="var(--vp-c-brand-1)"
          stroke-width="1.2"
          rx="3"
        />
        <text x="160" y="205" text-anchor="middle" font-size="9.5" font-weight="600" fill="var(--hw-sig-state)">
          {{ `Before: Q=${step.ffQPrev} -> After: Q=${step.ffQNext}` }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">{{ step.note }}</div>
  </div>
</template>
