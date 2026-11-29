<!--
  Purpose: Interactive Gowin GW2A FPGA Dedicated Carry Spine visualizer contrasting slow general
           programmable LUT switch-matrix routing against adjacent hardwired carry cells (Bits 3..0).
  Usage:   Embedded as <FpgaCarryChainVisualizer /> in Chapter 2 Section 2.4.
  Outputs: Carry-in toggle (c0 = 0 / 1), 4-bit operand toggles (Bits 3..0), and spatial FPGA
           tile schematic showing LUT P_i / G_i evaluation, carry MUX, and CIN -> COUT spine.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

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
      x: [494, 360, 226, 92][bit], // Bit 3 on left .. Bit 0 on right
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
      <div class="hw-widget-title">Gowin GW2A FPGA Fabric: General LUT Routing Versus Dedicated Carry Spine</div>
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

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace the dedicated copper carry spine across FPGA slices</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 720 288"
        class="hw-svg-diagram"
        style="min-width: 570px"
        role="img"
        aria-label="Comparison of slow general FPGA switch-matrix hops versus adjacent Gowin carry cells linked by a dedicated copper carry spine"
      >
        <defs>
          <marker id="fg-arr-on" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
          <marker id="fg-arr-muted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-text-3)" />
          </marker>
        </defs>

        <!-- Top Strip: General LUT Switch-Matrix Routing (Slow) -->
        <rect x="12" y="10" width="696" height="68" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="24" y="29" font-size="11" font-weight="700" fill="var(--vp-c-text-2)">
          1. General Programmable Routing (Multi-Hop Switch Matrices Between Distant LUT4 Tiles)
        </text>
        <rect x="28" y="38" width="94" height="28" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="75" y="56" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">LUT4 Tile A</text>
        <path d="M 122 52 L 182 52 L 182 42 L 245 42 L 245 52 L 298 52" fill="none" stroke="var(--hw-red)" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#fg-arr-muted)" />
        <rect x="302" y="38" width="114" height="28" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-red)" stroke-dasharray="3,2" />
        <text x="359" y="56" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--hw-red)">Switch Matrix</text>
        <path d="M 416 52 L 474 52 L 474 62 L 534 62 L 534 52 L 586 52" fill="none" stroke="var(--hw-red)" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#fg-arr-muted)" />
        <rect x="590" y="38" width="98" height="28" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="639" y="56" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">LUT4 Tile B</text>

        <!-- Bottom Strip: Dedicated Gowin Carry Spine (Fast) -->
        <rect x="12" y="88" width="696" height="190" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.5" />
        <text x="24" y="108" font-size="11" font-weight="700" fill="var(--vp-c-brand-1)">
          2. Dedicated Gowin Carry Spine (Cascaded ALU Carry Primitives; Bits 3..0 Shown)
        </text>

        <!-- Carry Out sink on far left -->
        <rect x="20" y="140" width="56" height="68" rx="6" fill="var(--vp-c-bg-soft)" :stroke="cells.finalCarry ? 'var(--hw-amber)' : 'var(--vp-c-divider)'" stroke-width="1.4" />
        <text x="48" y="162" text-anchor="middle" font-size="8.5" font-weight="700" fill="var(--vp-c-text-2)">Carry Out</text>
        <text x="48" y="186" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="cells.finalCarry ? 'var(--hw-amber)' : 'var(--vp-c-text-1)'">
          c4={{ cells.finalCarry }}
        </text>

        <!-- 4 Cascaded Gowin Carry Slices -->
        <g v-for="s in cells.slices" :key="`fg-slice-${s.bit}`">
          <rect
            :x="s.x"
            y="120"
            width="114"
            height="146"
            rx="7"
            fill="var(--vp-c-bg)"
            :stroke="s.cOut ? 'var(--hw-amber)' : 'var(--vp-c-divider)'"
            :stroke-width="s.cOut ? 1.8 : 1.1"
          />
          <text :x="s.x + 57" y="136" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-brand-1)">
            Carry Slice {{ s.bit }}
          </text>
          <!-- LUT sub-block computing P_i and G_i -->
          <rect :x="s.x + 8" y="142" width="98" height="36" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
          <text :x="s.x + 57" y="156" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            P{{ s.bit }}={{ s.ai }}^{{ s.bi }}={{ s.pi }}
          </text>
          <text :x="s.x + 57" y="170" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-green)">
            G{{ s.bit }}={{ s.ai }}&amp;{{ s.bi }}={{ s.gi }}
          </text>

          <!-- Fast Carry MUX Box inside Carry Slice -->
          <rect
            :x="s.x + 8"
            y="186"
            width="98"
            height="40"
            rx="4"
            fill="var(--vp-c-bg)"
            :stroke="s.cOut ? 'var(--hw-amber)' : 'var(--vp-c-brand-1)'"
            stroke-width="1.2"
          />
          <text :x="s.x + 57" y="201" text-anchor="middle" font-size="8.5" font-weight="700" fill="var(--hw-amber)">
            Carry MUX (COUT)
          </text>
          <text :x="s.x + 57" y="217" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            P?CIN({{ s.cIn }}):G={{ s.cOut }}
          </text>

          <!-- Local XOR output -->
          <text :x="s.x + 57" y="246" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
            sum[{{ s.bit }}]={{ s.pi }}^{{ s.cIn }}={{ s.sum }}
          </text>
          <text :x="s.x + 57" y="260" text-anchor="middle" font-size="8" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            a={{ s.ai }}, b={{ s.bi }}
          </text>

          <!-- Dedicated Direct Copper Spine Wire (COUT -> CIN) -->
          <line
            :x1="s.x"
            y1="206"
            :x2="s.bit === 3 ? 80 : s.x - 16"
            y2="206"
            :stroke="s.cOut ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cOut ? 2.8 : 1.5"
            :marker-end="s.cOut ? 'url(#fg-arr-on)' : 'url(#fg-arr-muted)'"
          />
        </g>

        <!-- CIN[0] feed clearly positioned right of Bit-0 box (x=608) inside viewBox 720 -->
        <line x1="652" y1="206" x2="612" y2="206" stroke="var(--hw-amber)" stroke-width="2.4" marker-end="url(#fg-arr-on)" />
        <text x="658" y="203" text-anchor="start" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          CIN[0]={{ cells.cInInit }}
        </text>
        <text x="658" y="218" text-anchor="start" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          (c0)
        </text>
      </svg>
    </div>

    <div style="margin-top: 8px; font-size: 12.5px; color: var(--vp-c-text-2)">
      Direct copper carry wires (<code class="hw-mono">COUT -&gt; CIN</code>) chain adjacent Gowin carry slices with zero switch-matrix hops.
    </div>
  </div>
</template>
