<!--
  Purpose: IEEE flip-flop schematic diagram of cdc_sync in Data Sync mode, Reset Bridge mode,
           and why per-wire 2-FF synchronization breaks raw multi-bit buses via skew.
  Usage:   Embedded as <SynchronizerTopologyDiagram /> in Chapter 3 Section 2.
  Outputs: Interactive mode buttons, live invariant strip, and IEEE FF SVG schematic.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

type SyncMode = 'data' | 'reset' | 'multibit'
const mode = ref<SyncMode>('data')

const summary = computed(() => {
  if (mode.value === 'data') {
    return {
      cfg: 'RESET_VAL = 1 | d_async = rx_pin',
      rule: 'Zero gates between sync_pipe[0] and sync_pipe[1]',
      verdict: 'SAFE FOR SINGLE-BIT WIRE',
      ok: true,
    }
  }
  if (mode.value === 'reset') {
    return {
      cfg: "RESET_VAL = 0 | d_async = 1'b1",
      rule: 'Async negedge rst_n clears both FFs; sync release shifts 1 -> Q',
      verdict: 'SAFE ASYNC-ASSERT RESET BRIDGE',
      ok: true,
    }
  }
  return {
    cfg: 'Raw 2-bit counter 01 -> 10 across 2 parallel FF chains',
    rule: 'Skew lets bit[1] arrive in cycle k while bit[0] waits until k+1',
    verdict: 'CORRUPTION: SPURIOUS 11 CODE',
    ok: false,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Two-Flip-Flop Synchronizer &amp; Multi-Bit Skew Schematic</div>
    </div>
    <div class="hw-widget-subtitle">
      Compare single-bit 2-FF isolation, reset-bridge wiring, and multi-bit bus skew across clock domains
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
      <button type="button" class="hw-btn" :class="{ active: mode === 'data' }" @click="mode = 'data'">2-FF Data Sync (rx_pin)</button>
      <button type="button" class="hw-btn" :class="{ active: mode === 'reset' }" @click="mode = 'reset'">2-FF Reset Bridge</button>
      <button type="button" class="hw-btn" :class="{ active: mode === 'multibit' }" @click="mode = 'multibit'">Multi-Bit Bus Hazard</button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span>{{ summary.cfg }}</span>
      <span>{{ summary.rule }}</span>
      <span :style="{ color: summary.ok ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)', fontWeight: 700 }">
        {{ summary.verdict }}
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect flip-flop schematic</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 660 202"
        class="hw-svg-diagram"
        style="min-width: 520px"
        role="img"
        aria-label="IEEE D flip-flop schematic for 2-FF synchronizer, reset bridge, and multi-bit skew hazard"
      >
        <HwSvgDefs prefix="sync" />
        <rect x="4" y="4" width="652" height="194" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <template v-if="mode !== 'multibit'">
          <!-- async_reg tile box -->
          <rect
            x="212"
            y="24"
            width="284"
            height="136"
            rx="8"
            fill="var(--vp-c-bg-soft)"
            stroke="var(--hw-sig-ctrl)"
            stroke-width="1.4"
            stroke-dasharray="5 4"
          />
          <text x="354" y="42" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
            async_reg + keep (single tile)
          </text>

          <!-- Async input vs reset-bridge 1'b1 -->
          <template v-if="mode === 'data'">
            <text x="24" y="79" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">d_async</text>
            <text x="24" y="94" font-size="9.5" fill="var(--vp-c-text-2)">(rx_pin)</text>
            <line x1="88" y1="82" x2="232" y2="82" stroke="var(--hw-sig-critical)" stroke-width="2" marker-end="url(#sync-arrow-critical)" />
          </template>
          <template v-else>
            <text x="172" y="79" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">1'b1</text>
            <line x1="202" y1="76" x2="232" y2="76" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#sync-arrow-a)" />
          </template>

          <!-- Domain split line -->
          <line
            x1="142"
            y1="22"
            x2="142"
            :y2="mode === 'reset' ? 186 : 132"
            stroke="var(--hw-sig-critical)"
            stroke-width="1.4"
            stroke-dasharray="4 4"
          />
          <text x="134" y="34" text-anchor="end" font-size="9.5" font-weight="700" fill="var(--hw-sig-critical)">Async</text>
          <text x="148" y="34" text-anchor="start" font-size="9.5" font-weight="700" fill="var(--hw-sig-b)">clk Domain</text>

          <!-- Stage 0 FF (IEEE symbol) -->
          <rect x="234" y="60" width="76" height="72" rx="4" fill="var(--vp-c-bg)" stroke="var(--hw-sig-a)" stroke-width="1.8" />
          <polygon points="234,112 246,118 234,124" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.5" />
          <text x="242" y="86" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">D</text>
          <text x="302" y="86" text-anchor="end" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">Q</text>
          <text x="272" y="102" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">sync[0]</text>
          <text x="272" y="126" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            {{ mode === 'data' ? 'PRE_N' : 'CLR_N' }}
          </text>

          <!-- Inter-stage pure copper wire -->
          <line x1="310" y1="82" x2="394" y2="82" stroke="var(--hw-sig-ctrl)" stroke-width="2.2" marker-end="url(#sync-arrow-ctrl)" />
          <text x="352" y="72" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-ctrl)">0 gates!</text>
          <text x="352" y="98" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">full t_res</text>

          <!-- Stage 1 FF (IEEE symbol) -->
          <rect x="396" y="60" width="76" height="72" rx="4" fill="var(--vp-c-bg)" stroke="var(--hw-sig-b)" stroke-width="1.8" />
          <polygon points="396,112 408,118 396,124" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.5" />
          <text x="404" y="86" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">D</text>
          <text x="464" y="86" text-anchor="end" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">Q</text>
          <text x="434" y="102" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">sync[1]</text>
          <text x="434" y="126" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            {{ mode === 'data' ? 'PRE_N' : 'CLR_N' }}
          </text>

          <!-- Synchronous output -->
          <line x1="472" y1="82" x2="554" y2="82" stroke="var(--hw-sig-a)" stroke-width="2.2" marker-end="url(#sync-arrow-a)" />
          <text x="562" y="80" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
            {{ mode === 'data' ? 'q_sync' : 'sync_rst_n' }}
          </text>
          <text x="562" y="96" font-size="9.5" fill="var(--vp-c-text-2)">
            {{ mode === 'data' ? '(to RX FSM)' : '(core reset)' }}
          </text>

          <!-- Shared clk (inside clk Domain) and reset lines -->
          <text x="172" y="152" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">clk</text>
          <polyline points="196,148 218,148 218,118 234,118" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.5" />
          <polyline points="218,148 382,148 382,118 396,118" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.5" />

          <text
            :x="mode === 'reset' ? 24 : 136"
            y="178"
            font-size="10"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="mode === 'reset' ? 'var(--hw-sig-critical)' : 'var(--hw-sig-ctrl)'"
          >
            {{ mode === 'data' ? 'sync_rst_n' : 'ext_rst_n (async)' }}
          </text>
          <polyline
            :points="mode === 'reset' ? '140,174 272,174 272,132' : '202,174 272,174 272,132'"
            fill="none"
            :stroke="mode === 'reset' ? 'var(--hw-sig-critical)' : 'var(--hw-sig-ctrl)'"
            stroke-width="1.5"
          />
          <polyline
            points="272,174 434,174 434,132"
            fill="none"
            :stroke="mode === 'reset' ? 'var(--hw-sig-critical)' : 'var(--hw-sig-ctrl)'"
            stroke-width="1.5"
          />
        </template>

        <template v-else>
          <!-- Multi-bit skew failure visualization -->
          <text x="110" y="34" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">Source: 01 -> 10</text>
          <text x="280" y="34" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">Independent 2-FF Lanes</text>
          <text x="500" y="34" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-critical)">Observed Cycle k Output</text>

          <!-- Lane 1 -->
          <text x="34" y="76" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">bit[1]: 0 -> 1</text>
          <line x1="138" y1="72" x2="200" y2="72" stroke="var(--hw-sig-b)" stroke-width="2" marker-end="url(#sync-arrow-b)" />
          <rect x="204" y="50" width="144" height="44" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-b)" stroke-width="1.5" />
          <text x="276" y="69" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">2-FF Chain</text>
          <text x="276" y="84" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">fast -> 1 @ k</text>
          <line x1="348" y1="72" x2="418" y2="72" stroke="var(--hw-sig-b)" stroke-width="2" marker-end="url(#sync-arrow-b)" />

          <!-- Lane 0 -->
          <text x="34" y="132" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">bit[0]: 1 -> 0</text>
          <line x1="138" y1="128" x2="200" y2="128" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#sync-arrow-a)" />
          <rect x="204" y="106" width="144" height="44" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" />
          <text x="276" y="125" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">2-FF Chain</text>
          <text x="276" y="140" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">skewed -> 1 @ k</text>
          <line x1="348" y1="128" x2="418" y2="128" stroke="var(--hw-sig-ctrl)" stroke-width="2" marker-end="url(#sync-arrow-ctrl)" />

          <!-- Corrupt output box -->
          <rect x="422" y="56" width="188" height="90" rx="8" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-critical)" stroke-width="1.8" />
          <text x="516" y="88" text-anchor="middle" font-size="16" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">2'b11</text>
          <text x="516" y="110" text-anchor="middle" font-size="10" fill="var(--hw-sig-critical)">Neither 01 nor 10!</text>
          <text x="516" y="130" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">Requires Gray code or async FIFO</text>

          <text x="330" y="178" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
            Never synchronize multi-bit binary vectors with parallel 2-FF chains
          </text>
        </template>
      </svg>
    </div>
  </div>
</template>
