<!--
  Purpose: Advance-organizer architecture schematic of the asynchronous clock-domain
           boundary, 2-FF synchronizers, 16x oversampling RX, TX shifter, 16-byte FIFOs,
           and MMIO register interface in `uart.sv` and `uart_echo_top.sv`.
  Usage:   Embedded as <UartSystemOverviewDiagram /> in Chapter 3 intro.
  Outputs: Interactive mode selector highlighting Data Path, Reset Bridge, or MMIO Control.
-->
<script setup lang="ts">
import { ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

type HighlightMode = 'all' | 'cdc' | 'rx' | 'tx'
const mode = ref<HighlightMode>('all')

function dim(target: HighlightMode): number {
  return mode.value === 'all' || mode.value === target ? 1 : 0.28
}
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">End-to-End Synchronized UART Architecture</div>
    </div>
    <div class="hw-widget-subtitle">
      Filter signal paths across the asynchronous boundary, 16x oversampling receiver, circular FIFOs, and CPU MMIO bus
    </div>

    <div class="hw-preset-pills" style="margin-bottom: 10px">
      <button type="button" class="hw-btn" :class="{ active: mode === 'all' }" @click="mode = 'all'">All Paths</button>
      <button type="button" class="hw-btn" :class="{ active: mode === 'cdc' }" @click="mode = 'cdc'">CDC &amp; Reset Boundary</button>
      <button type="button" class="hw-btn" :class="{ active: mode === 'rx' }" @click="mode = 'rx'">16x RX Path</button>
      <button type="button" class="hw-btn" :class="{ active: mode === 'tx' }" @click="mode = 'tx'">8N1 TX Path</button>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the full UART architecture</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 264"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="Synchronized UART architecture diagram showing CDC reset bridge, 2-FF rx_pin synchronizer, 16x RX FSM, TX FSM, circular FIFOs, and MMIO bus"
      >
        <HwSvgDefs prefix="uso" />
        <rect x="4" y="4" width="692" height="256" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Async boundary line -->
        <line x1="168" y1="18" x2="168" y2="246" stroke="var(--hw-sig-critical)" stroke-width="1.6" stroke-dasharray="6 4" />
        <text x="86" y="26" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-critical)">Async External Pins</text>
        <text x="434" y="26" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">Synchronous clk Domain</text>

        <!-- Reset Bridge path -->
        <g :style="{ opacity: dim('cdc') }">
          <rect x="18" y="46" width="128" height="44" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-critical)" stroke-width="1.5" />
          <text x="82" y="65" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">ext_rst_n</text>
          <text x="82" y="81" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">Async pushbutton</text>

          <rect x="190" y="46" width="132" height="44" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" />
          <text x="256" y="64" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">cdc_sync (RST)</text>
          <text x="256" y="80" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">2-FF Reset Bridge</text>

          <line x1="146" y1="68" x2="188" y2="68" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" :marker-end="`url(#uso-arrow-ctrl)`" />
          <line x1="322" y1="68" x2="462" y2="68" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" :marker-end="`url(#uso-arrow-ctrl)`" />
          <text x="392" y="60" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">sync_rst_n</text>
          <rect x="466" y="48" width="112" height="40" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-ctrl)" stroke-width="1.4" stroke-dasharray="4 3" />
          <text x="522" y="65" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">Sync Reset Bus</text>
          <text x="522" y="79" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">RX, TX &amp; FIFOs</text>
        </g>

        <!-- RX Path -->
        <g :style="{ opacity: Math.max(dim('rx'), mode === 'cdc' ? 1 : 0) }">
          <rect x="18" y="112" width="128" height="48" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-a)" stroke-width="1.5" />
          <text x="82" y="132" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">rx_pin</text>
          <text x="82" y="149" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">Remote 8N1 serial</text>

          <rect x="190" y="112" width="132" height="48" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-a)" stroke-width="1.6" />
          <text x="256" y="131" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">cdc_sync (RX)</text>
          <text x="256" y="148" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">2-FF (RESET_VAL=1)</text>
          <line x1="146" y1="136" x2="188" y2="136" stroke="var(--hw-sig-a)" stroke-width="1.8" :marker-end="`url(#uso-arrow-a)`" />
        </g>

        <g :style="{ opacity: dim('rx') }">
          <rect x="346" y="112" width="118" height="48" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-a)" stroke-width="1.6" />
          <text x="405" y="131" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">16x RX Engine</text>
          <text x="405" y="148" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">Bresenham + FSM</text>

          <rect x="488" y="112" width="90" height="48" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-state)" stroke-width="1.6" />
          <text x="533" y="131" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">RX FIFO</text>
          <text x="533" y="148" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">16 x 8-bit</text>

          <line x1="322" y1="136" x2="344" y2="136" stroke="var(--hw-sig-a)" stroke-width="1.8" :marker-end="`url(#uso-arrow-a)`" />
          <line x1="464" y1="136" x2="486" y2="136" stroke="var(--hw-sig-a)" stroke-width="1.8" :marker-end="`url(#uso-arrow-a)`" />
        </g>

        <!-- TX Path -->
        <g :style="{ opacity: dim('tx') }">
          <rect x="18" y="182" width="128" height="48" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-b)" stroke-width="1.5" />
          <text x="82" y="202" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">tx_pin</text>
          <text x="82" y="219" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">Glitch-free output</text>

          <rect x="346" y="182" width="118" height="48" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-b)" stroke-width="1.6" />
          <text x="405" y="201" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">8N1 TX Shifter</text>
          <text x="405" y="218" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">1 bit / bauddiv</text>

          <rect x="488" y="182" width="90" height="48" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-state)" stroke-width="1.6" />
          <text x="533" y="201" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">TX FIFO</text>
          <text x="533" y="218" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">16 x 8-bit</text>

          <line x1="488" y1="206" x2="466" y2="206" stroke="var(--hw-sig-b)" stroke-width="1.8" :marker-end="`url(#uso-arrow-b)`" />
          <line x1="346" y1="206" x2="148" y2="206" stroke="var(--hw-sig-b)" stroke-width="1.8" :marker-end="`url(#uso-arrow-b)`" />
        </g>

        <!-- MMIO Bus Interface -->
        <rect x="602" y="46" width="80" height="184" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-active)" stroke-width="1.7" />
        <text x="642" y="88" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">MMIO Bus</text>
        <text x="642" y="114" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">TXDATA</text>
        <text x="642" y="134" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">RXDATA</text>
        <text x="642" y="154" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">STATUS</text>
        <text x="642" y="174" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">BAUDDIV</text>

        <line x1="578" y1="136" x2="600" y2="136" stroke="var(--hw-sig-a)" stroke-width="1.8" :style="{ opacity: dim('rx') }" :marker-end="`url(#uso-arrow-a)`" />
        <line x1="602" y1="206" x2="580" y2="206" stroke="var(--hw-sig-b)" stroke-width="1.8" :style="{ opacity: dim('tx') }" :marker-end="`url(#uso-arrow-b)`" />
      </svg>
    </div>
  </div>
</template>
