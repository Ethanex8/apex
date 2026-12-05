<!--
  Purpose: Interactive state-transition diagram for the full-duplex 5-state RX engine and
           4-state TX engine inside uart.sv, including glitch abort and RX_WAIT_IDLE lock.
  Usage:   Embedded as <UartFsmDiagram /> in Chapter 3 Section 4.
  Outputs: Toggle between RX and TX FSMs, clickable states with invariant strip, and SVG graph.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

type FsmEngine = 'rx' | 'tx'
const engine = ref<FsmEngine>('rx')
const selectedState = ref<string>('RX_START')

const RX_NOTES: Record<string, string> = {
  RX_IDLE: 'Waits for !rx_sync (falling Start edge); clears rx_os_cnt and rx_os_acc immediately.',
  RX_START: 'On rx_os_tick when rx_os_cnt == 7 (0.5 T_bit): if rx_sync == 1 abort glitch -> RX_IDLE; else arm RX_DATA.',
  RX_DATA: 'Every 16 rx_os_tick pulses (rx_os_cnt == 15) shifts {rx_sync, rx_shift[7:1]} LSB-first until rx_bit_idx == 7.',
  RX_STOP: 'On rx_os_tick when rx_os_cnt == 15: if rx_sync == 1 push RX FIFO -> RX_IDLE; else pulse rx_frame_err -> RX_WAIT_IDLE.',
  RX_WAIT_IDLE: 'Holds until broken low cable releases (rx_sync == 1) so break noise spawns zero phantom bytes.',
}

const TX_NOTES: Record<string, string> = {
  TX_IDLE: 'Drives tx_pin = 1; when !tx_empty pops tx_head into tx_shift and drives Start bit 0.',
  TX_START: 'Holds tx_pin = 0 for exactly eff_bauddiv clock cycles before entering TX_DATA.',
  TX_DATA: 'Shifts tx_shift[0] onto tx_pin every eff_bauddiv cycles for all 8 LSB-first data bits.',
  TX_STOP: 'Drives Stop bit tx_pin = 1 for eff_bauddiv cycles; returns to TX_IDLE on completion.',
}

function switchEngine(next: FsmEngine): void {
  engine.value = next
  selectedState.value = next === 'rx' ? 'RX_START' : 'TX_IDLE'
}

const activeNote = computed(() =>
  engine.value === 'rx' ? RX_NOTES[selectedState.value] ?? RX_NOTES.RX_IDLE : TX_NOTES[selectedState.value] ?? TX_NOTES.TX_IDLE,
)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Full-Duplex UART Finite-State Machines (RX &amp; TX)</div>
    </div>
    <div class="hw-widget-subtitle">
      Switch between the independent 5-state Receiver and 4-state Transmitter engines and select any state to inspect its exact guards
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
      <button type="button" class="hw-btn" :class="{ active: engine === 'rx' }" @click="switchEngine('rx')">RX Engine (5 States)</button>
      <button type="button" class="hw-btn" :class="{ active: engine === 'tx' }" @click="switchEngine('tx')">TX Engine (4 States)</button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-b); font-weight: 700">{{ selectedState }}</span>
      <span>{{ activeNote }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect full FSM transitions</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 672 204"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="State transition diagram for UART receiver and transmitter finite state machines"
      >
        <HwSvgDefs prefix="fsm" />
        <rect x="4" y="4" width="664" height="196" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <template v-if="engine === 'rx'">
          <!-- RX transitions -->
          <line x1="118" y1="78" x2="176" y2="78" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#fsm-arrow-a)" />
          <text x="147" y="68" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">!rx_sync</text>

          <line x1="274" y1="78" x2="334" y2="78" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#fsm-arrow-a)" />
          <text x="304" y="68" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">t=7, 0</text>

          <!-- Glitch abort RX_START -> RX_IDLE (routed cleanly below boxes) -->
          <path d="M 216 104 Q 158 134 100 104" fill="none" stroke="var(--hw-sig-critical)" stroke-width="1.8" stroke-dasharray="4 3" marker-end="url(#fsm-arrow-critical)" />
          <text x="158" y="132" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">
            t=7 &amp;&amp; rx_sync (glitch)
          </text>

          <line x1="432" y1="78" x2="494" y2="78" stroke="var(--hw-sig-b)" stroke-width="2" marker-end="url(#fsm-arrow-b)" />
          <text x="463" y="59" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">t=15</text>
          <text x="463" y="70" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">&amp;&amp; idx==7</text>

          <!-- Valid Stop RX_STOP -> RX_IDLE -->
          <path d="M 544 52 Q 297 10 50 52" fill="none" stroke="var(--hw-sig-b)" stroke-width="1.8" marker-end="url(#fsm-arrow-b)" />
          <text x="297" y="22" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
            t=15 &amp;&amp; rx_sync (push FIFO)
          </text>

          <!-- Framing err RX_STOP -> RX_WAIT_IDLE -->
          <line x1="544" y1="102" x2="544" y2="136" stroke="var(--hw-sig-critical)" stroke-width="2" marker-end="url(#fsm-arrow-critical)" />
          <text x="554" y="116" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">t=15 &amp;&amp;</text>
          <text x="554" y="128" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">!rx_sync (err)</text>

          <!-- RX_WAIT_IDLE -> RX_IDLE -->
          <path d="M 484 160 L 70 160 L 70 104" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" marker-end="url(#fsm-arrow-ctrl)" />
          <text x="276" y="152" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
            rx_sync == 1 (cable released high)
          </text>

          <!-- RX State Nodes -->
          <g style="cursor: pointer" @click="selectedState = 'RX_IDLE'">
            <rect x="22" y="54" width="94" height="48" rx="8" fill="var(--vp-c-bg-soft)" :stroke="selectedState === 'RX_IDLE' ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" :stroke-width="selectedState === 'RX_IDLE' ? 2.4 : 1.4" />
            <text x="69" y="82" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">RX_IDLE</text>
          </g>
          <g style="cursor: pointer" @click="selectedState = 'RX_START'">
            <rect x="178" y="54" width="94" height="48" rx="8" fill="var(--vp-c-bg-soft)" :stroke="selectedState === 'RX_START' ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" :stroke-width="selectedState === 'RX_START' ? 2.4 : 1.4" />
            <text x="225" y="82" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">RX_START</text>
          </g>
          <g style="cursor: pointer" @click="selectedState = 'RX_DATA'">
            <rect x="336" y="54" width="94" height="48" rx="8" fill="var(--vp-c-bg-soft)" :stroke="selectedState === 'RX_DATA' ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" :stroke-width="selectedState === 'RX_DATA' ? 2.4 : 1.4" />
            <text x="383" y="82" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">RX_DATA</text>
          </g>
          <g style="cursor: pointer" @click="selectedState = 'RX_STOP'">
            <rect x="496" y="54" width="94" height="48" rx="8" fill="var(--vp-c-bg-soft)" :stroke="selectedState === 'RX_STOP' ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" :stroke-width="selectedState === 'RX_STOP' ? 2.4 : 1.4" />
            <text x="543" y="82" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">RX_STOP</text>
          </g>
          <g style="cursor: pointer" @click="selectedState = 'RX_WAIT_IDLE'">
            <rect x="486" y="138" width="116" height="42" rx="8" fill="var(--vp-c-bg-soft)" :stroke="selectedState === 'RX_WAIT_IDLE' ? 'var(--hw-sig-critical)' : 'var(--vp-c-divider)'" :stroke-width="selectedState === 'RX_WAIT_IDLE' ? 2.4 : 1.4" />
            <text x="544" y="163" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">RX_WAIT_IDLE</text>
          </g>
        </template>

        <template v-else>
          <!-- TX transitions -->
          <line x1="142" y1="88" x2="206" y2="88" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#fsm-arrow-a)" />
          <text x="174" y="76" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">!tx_empty</text>

          <line x1="308" y1="88" x2="372" y2="88" stroke="var(--hw-sig-b)" stroke-width="2" marker-end="url(#fsm-arrow-b)" />
          <text x="340" y="76" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">baud_tick</text>

          <line x1="474" y1="88" x2="538" y2="88" stroke="var(--hw-sig-ctrl)" stroke-width="2" marker-end="url(#fsm-arrow-ctrl)" />
          <text x="506" y="65" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">tick</text>
          <text x="506" y="76" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">&amp;&amp; idx==7</text>

          <path d="M 590 116 L 590 156 L 90 156 L 90 118" fill="none" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#fsm-arrow-a)" />
          <text x="340" y="148" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
            baud_tick (Stop bit complete -> idle high)
          </text>

          <g style="cursor: pointer" @click="selectedState = 'TX_IDLE'">
            <rect x="40" y="62" width="100" height="52" rx="8" fill="var(--vp-c-bg-soft)" :stroke="selectedState === 'TX_IDLE' ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" :stroke-width="selectedState === 'TX_IDLE' ? 2.4 : 1.4" />
            <text x="90" y="92" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">TX_IDLE</text>
          </g>
          <g style="cursor: pointer" @click="selectedState = 'TX_START'">
            <rect x="208" y="62" width="100" height="52" rx="8" fill="var(--vp-c-bg-soft)" :stroke="selectedState === 'TX_START' ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" :stroke-width="selectedState === 'TX_START' ? 2.4 : 1.4" />
            <text x="258" y="92" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">TX_START</text>
          </g>
          <g style="cursor: pointer" @click="selectedState = 'TX_DATA'">
            <rect x="374" y="62" width="100" height="52" rx="8" fill="var(--vp-c-bg-soft)" :stroke="selectedState === 'TX_DATA' ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" :stroke-width="selectedState === 'TX_DATA' ? 2.4 : 1.4" />
            <text x="424" y="92" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">TX_DATA</text>
          </g>
          <g style="cursor: pointer" @click="selectedState = 'TX_STOP'">
            <rect x="540" y="62" width="100" height="52" rx="8" fill="var(--vp-c-bg-soft)" :stroke="selectedState === 'TX_STOP' ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'" :stroke-width="selectedState === 'TX_STOP' ? 2.4 : 1.4" />
            <text x="590" y="92" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">TX_STOP</text>
          </g>
        </template>
      </svg>
    </div>
  </div>
</template>
