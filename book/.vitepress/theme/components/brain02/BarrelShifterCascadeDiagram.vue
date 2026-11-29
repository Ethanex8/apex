<!--
  Purpose: Spatial 5-stage power-of-two barrel shifter cascade diagram showing how shamt = b[4:0]
           decomposes any 0..31 shift into 5 stages of 32 parallel 2:1 multiplexers (160 total vs 992).
  Usage:   Embedded as <BarrelShifterCascadeDiagram /> in Chapter 2 Section 4.2.
  Outputs: Interactive shamt (0..31) selector showing active shift-by-1/2/4/8/16 stages and total shift distance.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

const shamt = ref<number>(13) // 8 + 4 + 1

const STAGES = [
  { idx: 0, weight: 1, x: 112 },
  { idx: 1, weight: 2, x: 224 },
  { idx: 2, weight: 4, x: 336 },
  { idx: 3, weight: 8, x: 448 },
  { idx: 4, weight: 16, x: 560 },
]

const stageRows = computed(() =>
  STAGES.map((st) => ({
    ...st,
    active: ((shamt.value >> st.idx) & 1) === 1,
  })),
)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Five-Stage Power-of-Two Shifter Cascade (160 Total 2:1 MUXes)</div>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; align-items: center">
      <span class="hw-label" style="margin: 0">shamt[4:0]:</span>
      <button
        v-for="k in [0, 1, 5, 13, 21, 31]"
        :key="`cas-${k}`"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: shamt === k }"
        @click="shamt = k"
      >
        {{ k }} (0b{{ k.toString(2).padStart(5, '0') }})
      </button>
      <span class="hw-label" style="margin: 0 0 0 8px">Toggle Bits 4..0:</span>
      <button
        v-for="bit in [4, 3, 2, 1, 0]"
        :key="`cas-b-${bit}`"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: ((shamt >> bit) & 1) === 1 }"
        @click="shamt = (shamt ^ (1 << bit)) & 31"
      >
        b[{{ bit }}]={{ (shamt >> bit) & 1 }}
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace the 5 binary power-of-two shift stages</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 184"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="Five sequential multiplexer stages controlled by shamt bits 0 through 4 shifting by 1, 2, 4, 8, and 16 bits"
      >
        <defs>
          <marker id="cas-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-brand-1)" />
          </marker>
          <marker id="cas-arr-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
          <marker id="cas-arr-muted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-text-3)" />
          </marker>
        </defs>

        <!-- Input Wire Bundle -->
        <rect x="14" y="48" width="76" height="66" rx="6" fill="var(--vp-c-bg)" stroke="var(--hw-green)" stroke-width="1.4" />
        <text x="52" y="75" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-green)">Input Word</text>
        <text x="52" y="94" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Bits 31..0</text>
        <line x1="90" y1="81" x2="108" y2="81" stroke="var(--vp-c-brand-1)" stroke-width="2" marker-end="url(#cas-arr)" />

        <g v-for="st in stageRows" :key="`st-${st.idx}`">
          <rect
            :x="st.x"
            y="28"
            width="92"
            height="104"
            rx="7"
            :fill="st.active ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="st.active ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
            :stroke-width="st.active ? 1.8 : 1.1"
          />
          <text :x="st.x + 46" y="48" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
            Stage {{ st.idx }}
          </text>
          <text :x="st.x + 46" y="65" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            32 x 2:1 MUX
          </text>
          <!-- Bypass vs Shifted Wire inside stage box -->
          <line :x1="st.x + 12" y1="84" :x2="st.x + 80" y2="84" :stroke="!st.active ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'" :stroke-width="!st.active ? 2 : 1" />
          <line :x1="st.x + 12" y1="98" :x2="st.x + 80" y2="112" :stroke="st.active ? 'var(--hw-amber)' : 'var(--vp-c-divider)'" :stroke-width="st.active ? 2.2 : 1" />
          <text :x="st.x + 46" y="124" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="st.active ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'">
            {{ st.active ? `Shift >> ${st.weight}` : 'Bypass (+0)' }}
          </text>

          <!-- Control line from shamt bit -->
          <line :x1="st.x + 46" y1="152" :x2="st.x + 46" y2="136" :stroke="st.active ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'" stroke-width="1.5" :marker-end="st.active ? 'url(#cas-arr-amber)' : 'url(#cas-arr-muted)'" />
          <text :x="st.x + 46" y="168" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="st.active ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">
            shamt[{{ st.idx }}]={{ st.active ? 1 : 0 }}
          </text>

          <!-- Bus wire to next stage -->
          <line
            :x1="st.x + 92"
            y1="81"
            :x2="st.idx === 4 ? 668 : st.x + 108"
            y2="81"
            stroke="var(--vp-c-brand-1)"
            stroke-width="2"
            marker-end="url(#cas-arr)"
          />
        </g>

        <text x="676" y="64" text-anchor="end" font-size="10" font-weight="700" fill="var(--vp-c-brand-1)">Out</text>
        <text x="688" y="102" text-anchor="end" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          &gt;&gt; {{ shamt }}
        </text>
      </svg>
    </div>
  </div>
</template>
