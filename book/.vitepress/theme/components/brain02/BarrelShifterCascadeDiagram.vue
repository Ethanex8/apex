<!--
  Purpose: Spatial 5-stage power-of-two barrel shifter cascade diagram showing how shamt = b[4:0]
           decomposes any 0..31 shift into 5 stages of 32 parallel 2:1 multiplexers (160 total vs 992).
  Usage:   Embedded as <BarrelShifterCascadeDiagram /> in Chapter 2 Section 4.1.
  Outputs: Interactive shamt (0..31) selector showing active shift-by-1/2/4/8/16 stages and total shift distance.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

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
        <rect x="12" y="48" width="76" height="66" rx="6" fill="var(--vp-c-bg)" stroke="var(--hw-green)" stroke-width="1.4" />
        <text x="50" y="75" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-green)">Input Word</text>
        <text x="50" y="94" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Bits 31..0</text>
        <line x1="88" y1="81" x2="108" y2="81" stroke="var(--vp-c-brand-1)" stroke-width="2" marker-end="url(#cas-arr)" />

        <g v-for="st in stageRows" :key="`st-${st.idx}`">
          <text :x="st.x + 46" y="26" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
            Stage {{ st.idx }}
          </text>

          <!-- Incoming bus splits into Bypass (pin 0) and Shifted >> weight (pin 1) -->
          <circle :cx="st.x + 4" cy="81" r="2.6" fill="var(--vp-c-brand-1)" />
          <path
            :d="`M ${st.x + 4} 81 L ${st.x + 12} 66 L ${st.x + 24} 66`"
            fill="none"
            :stroke="!st.active ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
            :stroke-width="!st.active ? 2 : 1.1"
          />
          <path
            :d="`M ${st.x + 4} 81 L ${st.x + 12} 96 L ${st.x + 24} 96`"
            fill="none"
            :stroke="st.active ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
            :stroke-width="st.active ? 2 : 1.1"
          />

          <LogicGateSymbol
            type="MUX2"
            :x="st.x + 26"
            :y="44"
            :width="52"
            :height="74"
            :stroke="st.active ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
            :fill="st.active ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :label-color="st.active ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-2)'"
            :in-labels="['0', '1']"
            :label="`>>${st.weight}`"
          />
          <text :x="st.x + 58" y="138" text-anchor="start" font-size="8.5" font-family="var(--vp-font-family-mono)" :fill="st.active ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'">
            {{ st.active ? 'shift' : 'bypass' }}
          </text>

          <!-- Control line from shamt bit into MUX2 select base -->
          <line :x1="st.x + 52" y1="154" :x2="st.x + 52" y2="112" :stroke="st.active ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'" stroke-width="1.4" :marker-end="st.active ? 'url(#cas-arr-amber)' : 'url(#cas-arr-muted)'" />
          <text :x="st.x + 52" y="169" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="st.active ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">
            shamt[{{ st.idx }}]={{ st.active ? 1 : 0 }}
          </text>

          <!-- Bus wire from MUX output to next stage -->
          <line
            :x1="st.x + 78"
            y1="81"
            :x2="st.idx === 4 ? 668 : st.x + 112"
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
