<!--
  Purpose: Complete Gowin GW2A N-bit FPGA Adder visualizer contrasting general LUT4 switch-matrix
           routing against the full cooperating FPGA slice column: Switch Matrix input tracks ->
           per-slice LUT4 (P_i, G_i) -> Bit-0 CIN[0] entry -> Dedicated Copper Carry Spine
           (COUT = P_i ? CIN : G_i) + Dedicated XOR Sum Gates (sum[i] = P_i ^ CIN) -> Exit Carry
           Slice -> Switch Matrix output bus, with quantitative comparison.
  Usage:   Embedded as <FpgaCarryChainVisualizer /> in Chapter 2 Section 2.4.
  Outputs: Carry-in toggle (c0 = 0 / 1), 4-bit operand toggles (Bits 3..0), and end-to-end
           FPGA column diagram including LUTs, carry spine, XOR sum column, boundary slices, and timing.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

const cInZero = ref<number>(0)
const aVal = ref<number>(0b1111)
const bVal = ref<number>(0b0001)

function toggleBit(which: 'a' | 'b', bit: number): void {
  if (which === 'a') aVal.value = (aVal.value ^ (1 << bit)) & 0x0f
  else bVal.value = (bVal.value ^ (1 << bit)) & 0x0f
}

const cells = computed(() => {
  let carry = cInZero.value & 1
  const list = []
  for (let bit = 0; bit < 4; bit++) {
    const ai = (aVal.value >> bit) & 1
    const bi = (bVal.value >> bit) & 1
    const pi = ai ^ bi
    const gi = ai & bi
    const cOut = pi ? carry : gi
    const sum = pi ^ carry
    list.push({
      bit,
      ai,
      bi,
      pi,
      gi,
      cIn: carry,
      cOut,
      sum,
      x: [484, 360, 236, 112][bit], // Bit 3 on left .. Bit 0 on right
    })
    carry = cOut
  }
  return {
    cInInit: cInZero.value & 1,
    finalCarry: carry,
    slices: list.reverse(),
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Complete N-Bit Adder on Gowin FPGA Fabric: Switch Matrix, LUTs, Carry Spine &amp; XOR Sums</div>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; align-items: center">
      <span class="hw-label" style="margin: 0">Carry In:</span>
      <button type="button" class="hw-btn hw-mono" :class="{ active: cInZero === 0 }" @click="cInZero = 0">
        CIN[0] = 0
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: cInZero === 1 }" @click="cInZero = 1">
        CIN[0] = 1
      </button>

      <span class="hw-label" style="margin: 0 0 0 8px">a (Bits 3..0):</span>
      <button
        v-for="bit in [3, 2, 1, 0]"
        :key="`fg-a-${bit}`"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: ((aVal >> bit) & 1) === 1 }"
        @click="toggleBit('a', bit)"
      >
        {{ (aVal >> bit) & 1 }}
      </button>

      <span class="hw-label" style="margin: 0 0 0 8px">b (Bits 3..0):</span>
      <button
        v-for="bit in [3, 2, 1, 0]"
        :key="`fg-b-${bit}`"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: ((bVal >> bit) & 1) === 1 }"
        @click="toggleBit('b', bit)"
      >
        {{ (bVal >> bit) & 1 }}
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect switch-matrix buses, per-slice LUTs, copper carry spine, and exit slice</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 338"
        class="hw-svg-diagram"
        style="min-width: 590px"
        role="img"
        aria-label="Complete N-bit FPGA adder contrasting slow LUT switch-matrix routing against parallel switch-matrix input delivery, per-slice LUT4 P/G logic, dedicated copper carry spine, dedicated XOR sum gates, and MSB carry-out exit slice"
      >
        <defs>
          <marker id="fg-arr-on" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
          <marker id="fg-arr-muted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-text-3)" />
          </marker>
          <marker id="fg-arr-brand" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-brand-1)" />
          </marker>
        </defs>

        <!-- Top Strip: LUT Lookahead Over Programmable Switch Matrix (Slow) -->
        <rect x="12" y="8" width="716" height="72" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="24" y="26" font-size="10.5" font-weight="700" fill="var(--vp-c-text-2)">
          1. General Programmable Routing (32-Bit Lookahead Forced Through 6+ Inter-Tile Switch-Matrix Hops)
        </text>
        <rect x="24" y="36" width="88" height="30" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="68" y="55" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">LUT4 Tile A</text>
        <path d="M 112 51 L 160 51 L 160 40 L 210 40 L 210 51 L 252 51" fill="none" stroke="var(--hw-red)" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#fg-arr-muted)" />
        <rect x="256" y="36" width="108" height="30" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-red)" stroke-dasharray="3,2" />
        <text x="310" y="55" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--hw-red)">Switch Matrix</text>
        <path d="M 364 51 L 414 51 L 414 62 L 460 62 L 460 51 L 502 51" fill="none" stroke="var(--hw-red)" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#fg-arr-muted)" />
        <rect x="506" y="36" width="88" height="30" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="550" y="55" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">LUT4 Tile B</text>
        <text x="664" y="48" text-anchor="middle" font-size="8.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-red)">
          ~ns per hop
        </text>
        <text x="664" y="62" text-anchor="middle" font-size="8" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          (slow wiring)
        </text>

        <!-- Bottom Strip: Full N-Bit FPGA Adder Column -->
        <rect x="12" y="90" width="716" height="238" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.5" />
        <text x="24" y="109" font-size="10.5" font-weight="700" fill="var(--vp-c-brand-1)">
          2. Full Gowin FPGA Adder: Parallel Switch-Matrix I/O + Per-Slice LUT4 + Copper Carry Spine + XOR Sums
        </text>

        <!-- Parallel Switch-Matrix Input Bus (Top of Slices) -->
        <rect x="112" y="118" width="480" height="22" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="352" y="133" text-anchor="middle" font-size="9" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Switch-Matrix Input Tracks: Operands a and b (Bits 3..0) Delivered in Parallel
        </text>

        <!-- MSB Exit Slice (Captures final COUT onto general fabric routing) -->
        <rect x="14" y="170" width="80" height="78" rx="6" fill="var(--vp-c-bg-soft)" :stroke="cells.finalCarry ? 'var(--hw-amber)' : 'var(--vp-c-divider)'" stroke-width="1.4" />
        <text x="54" y="188" text-anchor="middle" font-size="8.5" font-weight="700" fill="var(--vp-c-text-1)">Exit Slice</text>
        <text x="54" y="201" text-anchor="middle" font-size="8" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">(a=0, b=0)</text>
        <text x="54" y="220" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="cells.finalCarry ? 'var(--hw-amber)' : 'var(--vp-c-text-1)'">
          c4={{ cells.finalCarry }}
        </text>
        <text x="54" y="236" text-anchor="middle" font-size="7.5" fill="var(--vp-c-text-2)">Switch Out</text>
        <line x1="54" y1="248" x2="54" y2="290" :stroke="cells.finalCarry ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'" stroke-width="1.4" :marker-end="cells.finalCarry ? 'url(#fg-arr-on)' : 'url(#fg-arr-muted)'" />

        <!-- 4 Cascaded Gowin Carry Slices -->
        <g v-for="s in cells.slices" :key="`fg-slice-${s.bit}`">
          <!-- Input drop wire from Switch-Matrix Input Bus -->
          <line :x1="s.x + 54" y1="140" :x2="s.x + 54" y2="152" stroke="var(--vp-c-brand-1)" stroke-width="1.4" marker-end="url(#fg-arr-brand)" />

          <rect
            :x="s.x"
            y="154"
            width="108"
            height="124"
            rx="7"
            fill="var(--vp-c-bg)"
            :stroke="s.cOut ? 'var(--hw-amber)' : 'var(--vp-c-divider)'"
            :stroke-width="s.cOut ? 1.8 : 1.1"
          />
          <text :x="s.x + 54" y="168" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-brand-1)">
            ALU Slice {{ s.bit }}
          </text>
          <!-- Dual-Function LUT block -->
          <rect :x="s.x + 7" y="173" width="94" height="30" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
          <text :x="s.x + 54" y="185" text-anchor="middle" font-size="8" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            LUT P{{ s.bit }}={{ s.ai }}^{{ s.bi }}={{ s.pi }}
          </text>
          <text :x="s.x + 54" y="198" text-anchor="middle" font-size="8" font-family="var(--vp-font-family-mono)" fill="var(--hw-green)">
            G{{ s.bit }}={{ s.ai }}&amp;{{ s.bi }}={{ s.gi }}
          </text>

          <!-- Internal LUT P_i/G_i -> MUX2 (select + G pin) & P_i -> XOR top input -->
          <line :x1="s.x + 54" y1="203" :x2="s.x + 54" y2="211" stroke="var(--vp-c-brand-1)" stroke-width="1.2" />
          <path :d="`M ${s.x + 84} 203 L ${s.x + 84} 217 L ${s.x + 76} 217`" fill="none" stroke="var(--hw-green)" stroke-width="1.2" />
          <path :d="`M ${s.x + 12} 203 L ${s.x + 12} 254 L ${s.x + 33} 254`" fill="none" stroke="var(--vp-c-brand-1)" stroke-width="1.2" />

          <!-- Incoming CIN right-edge tap -> BOTH MUX2 bottom-right pin (y=232) AND XOR bottom pin (y=264) -->
          <path
            :d="`M ${s.x + 108} 225 L ${s.x + 92} 225 L ${s.x + 92} 232 L ${s.x + 76} 232`"
            fill="none"
            :stroke="s.cIn ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cIn ? 1.8 : 1.2"
          />
          <circle :cx="s.x + 92" cy="232" r="2.2" :fill="s.cIn ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'" />
          <path
            :d="`M ${s.x + 92} 232 L ${s.x + 92} 245 L ${s.x + 18} 245 L ${s.x + 18} 264 L ${s.x + 33} 264`"
            fill="none"
            :stroke="s.cIn ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cIn ? 1.4 : 1.1"
          />

          <!-- Mirrored Right-to-Left Carry MUX on Copper Spine -->
          <LogicGateSymbol
            type="MUX2"
            :x="s.x + 26"
            :y="208"
            :width="50"
            :height="34"
            :flip-x="true"
            :stroke="s.cOut ? 'var(--hw-amber)' : 'var(--vp-c-brand-1)'"
            :in-labels="['G', 'C']"
            :label="`c${s.bit + 1}`"
          />

          <!-- Dedicated Local XOR Sum Gate (wired from P_i + CIN and out to bottom bus) -->
          <LogicGateSymbol
            type="XOR"
            :x="s.x + 28"
            :y="248"
            :width="38"
            :height="22"
            stroke="var(--vp-c-brand-1)"
          />
          <polyline
            :points="`${s.x + 66},259 ${s.x + 71},259 ${s.x + 71},275 ${s.x + 54},275`"
            fill="none"
            stroke="var(--vp-c-brand-1)"
            stroke-width="1.3"
          />
          <text :x="s.x + 75" y="262" font-size="8.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
            s={{ s.sum }}
          </text>

          <!-- Output drop wire into Switch-Matrix Output Bus -->
          <line :x1="s.x + 54" y1="275" :x2="s.x + 54" y2="290" stroke="var(--vp-c-brand-1)" stroke-width="1.4" marker-end="url(#fg-arr-brand)" />

          <!-- Dedicated Copper Carry Spine Wire (MUX narrow left exit -> next slice right CIN edge or Exit Slice) -->
          <line
            :x1="s.x + 26"
            y1="225"
            :x2="s.bit === 3 ? 96 : s.x - 16"
            y2="225"
            :stroke="s.cOut ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cOut ? 2.4 : 1.3"
            :marker-end="s.cOut ? 'url(#fg-arr-on)' : 'url(#fg-arr-muted)'"
          />
        </g>

        <!-- Bit-0 Carry-In Initialization Feed -->
        <line
          x1="636"
          y1="225"
          x2="594"
          y2="225"
          :stroke="cells.cInInit ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          :stroke-width="cells.cInInit ? 2.4 : 1.4"
          :marker-end="cells.cInInit ? 'url(#fg-arr-on)' : 'url(#fg-arr-muted)'"
        />
        <text x="642" y="217" font-size="9" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          Bit 0 Init
        </text>
        <text x="642" y="231" font-size="9" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          CIN[0]={{ cells.cInInit }}
        </text>
        <text x="642" y="244" font-size="8" fill="var(--vp-c-text-2)">
          (0 or c_in)
        </text>

        <!-- Switch-Matrix Output Bus (Bottom) + Concrete Timing Comparison -->
        <rect x="20" y="292" width="700" height="28" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-green)" stroke-width="1.2" />
        <text x="370" y="310" text-anchor="middle" font-size="8.8" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-green)">
          Switch-Matrix Bus: 32 x ~0.1 ns copper carry (~3.2 ns) + 2 boundary hops &lt; 6+ switch hops (~6-12 ns)
        </text>
      </svg>
    </div>
  </div>
</template>
