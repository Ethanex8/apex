<!--
  Purpose: Interactive waveform comparing unbridged asynchronous reset release (recovery
           hazard) against a 2-FF async-assert, synchronous-deassert reset bridge.
  Usage:   Embedded as <ResetBridgeTimingDiagram /> in Chapter 3 Section 2.
  Outputs: Toggle between Raw Async Release vs. Reset Bridge and live waveform SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

const useBridge = ref<boolean>(true)
const releasePhase = ref<'near_edge' | 'mid_cycle'>('near_edge')

const hazardActive = computed(() => !useBridge.value && releasePhase.value === 'near_edge')
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Asynchronous Assert vs. Synchronous Reset-Bridge Release</div>
    </div>
    <div class="hw-widget-subtitle">
      Compare raw asynchronous pushbutton release against the two-flip-flop reset bridge across clock edges
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 8px; align-items: center">
      <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center">
        <span class="hw-label" style="margin: 0">Circuit:</span>
        <button type="button" class="hw-btn" :class="{ active: useBridge }" @click="useBridge = true">With 2-FF Reset Bridge</button>
        <button type="button" class="hw-btn" :class="{ active: !useBridge }" @click="useBridge = false">Raw Async Reset</button>
      </div>
      <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center">
        <span class="hw-label" style="margin: 0">Release:</span>
        <button type="button" class="hw-btn" :class="{ active: releasePhase === 'near_edge' }" @click="releasePhase = 'near_edge'">Near Rising Edge</button>
        <button type="button" class="hw-btn" :class="{ active: releasePhase === 'mid_cycle' }" @click="releasePhase = 'mid_cycle'">Mid-Cycle</button>
      </div>
    </div>

    <div class="hw-result-strip hw-mono">
      <span>Assert: <strong>Immediate (0 cycles)</strong></span>
      <span>Deassert: <strong>{{ useBridge ? (releasePhase === 'near_edge' ? 'Synchronous on Edge 5 (3rd edge after release)' : 'Synchronous on Edge 4 (2nd edge)') : 'Unsynchronized pin edge' }}</strong></span>
      <span :style="{ color: hazardActive ? 'var(--hw-sig-critical)' : (!useBridge ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-a)'), fontWeight: 700 }">
        {{ hazardActive ? 'HAZARD: FSM stages split across edges' : (!useBridge ? 'CAUTION: Recovery cleared, glitch-sensitive' : 'SAFE: All FFs wake up together') }}
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect reset waveforms</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 660 206"
        class="hw-svg-diagram"
        style="min-width: 520px"
        role="img"
        aria-label="Waveform comparing raw async reset release recovery hazard against 2-FF reset bridge synchronous release"
      >
        <HwSvgDefs prefix="rbt" />
        <rect x="4" y="4" width="652" height="198" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Clock edge labels -->
        <text x="150" y="18" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-3)">E1</text>
        <text x="240" y="18" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-3)">E2</text>
        <text x="330" y="18" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-3)">E3</text>
        <text x="420" y="18" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-3)">E4</text>
        <text x="510" y="18" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-3)">E5</text>

        <!-- Clock ticks -->
        <text x="20" y="40" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">clk</text>
        <polyline
          points="120,46 150,46 150,26 195,26 195,46 240,46 240,26 285,26 285,46 330,46 330,26 375,26 375,46 420,46 420,26 465,26 465,46 510,46 510,26 555,26 555,46 620,46"
          fill="none"
          stroke="var(--hw-sig-active)"
          stroke-width="1.8"
        />
        <g stroke="var(--vp-c-divider)" stroke-width="1" stroke-dasharray="3 3">
          <line x1="150" y1="24" x2="150" y2="182" />
          <line x1="240" y1="24" x2="240" y2="182" />
          <line x1="330" y1="24" x2="330" y2="182" />
          <line x1="420" y1="24" x2="420" y2="182" />
          <line x1="510" y1="24" x2="510" y2="182" />
        </g>

        <!-- ext_rst_n -->
        <text x="20" y="86" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">ext_rst_n</text>
        <polyline
          :points="releasePhase === 'near_edge'
            ? '120,70 175,70 175,92 326,92 326,70 620,70'
            : '120,70 175,70 175,92 285,92 285,70 620,70'"
          fill="none"
          stroke="var(--hw-sig-critical)"
          stroke-width="2"
        />
        <text
          :x="releasePhase === 'near_edge' ? 326 : 285"
          y="64"
          text-anchor="middle"
          font-size="10"
          fill="var(--hw-sig-critical)"
        >
          {{ releasePhase === 'near_edge' ? 'Releases inside E3 recovery' : 'Mid-cycle release' }}
        </text>

        <!-- Bridge / core reset -->
        <text
          x="20"
          y="132"
          font-size="10.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="useBridge ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'"
        >
          {{ useBridge ? 'sync_rst_n' : 'core_rst_n' }}
        </text>
        <polyline
          v-if="useBridge"
          :points="releasePhase === 'near_edge'
            ? '120,116 175,116 175,138 510,138 510,116 620,116'
            : '120,116 175,116 175,138 420,138 420,116 620,116'"
          fill="none"
          stroke="var(--hw-sig-a)"
          stroke-width="2.2"
        />
        <polyline
          v-else
          :points="releasePhase === 'near_edge'
            ? '120,116 175,116 175,138 326,138 326,116 620,116'
            : '120,116 175,116 175,138 285,138 285,116 620,116'"
          fill="none"
          stroke="var(--hw-sig-critical)"
          stroke-width="2.2"
          stroke-dasharray="5 3"
        />

        <text x="175" y="156" font-size="10" fill="var(--vp-c-text-2)">Async assert drops immediately</text>
        <text
          x="500"
          y="156"
          text-anchor="middle"
          font-size="10"
          font-weight="700"
          :fill="hazardActive ? 'var(--hw-sig-critical)' : (!useBridge ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-a)')"
        >
          {{
            useBridge
              ? (releasePhase === 'near_edge' ? 'Stage 0 misses E3 -> safe wake at E5' : 'Clean 2-cycle wake at E4')
              : (hazardActive ? 'Skewed wake: FF0 @ E3, FF1 @ E4!' : 'Clears E3 recovery, but unbridged')
          }}
        </text>

        <!-- Outcome banner -->
        <rect x="120" y="166" width="500" height="24" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1" />
        <text
          x="370"
          y="182"
          text-anchor="middle"
          font-size="10.5"
          font-weight="700"
          :fill="hazardActive ? 'var(--hw-sig-critical)' : (!useBridge ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-a)')"
        >
          {{
            useBridge
              ? 'cdc_sync guarantees sync_rst_n rises synchronously after posedge clk'
              : (hazardActive
                  ? 'Without cdc_sync, routing skew near Edge 3 splits FSM into illegal states'
                  : 'Mid-cycle release passes today, but external pin bounce still risks Edge skew')
          }}
        </text>
      </svg>
    </div>
  </div>
</template>
