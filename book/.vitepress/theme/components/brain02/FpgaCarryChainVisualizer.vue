<!--
  Purpose: Gowin GW2A N-bit FPGA Carry-Chain Adder visualizer showing parallel switch-matrix input delivery,
           per-slice LUT4 (P_i, G_i), Bit-0 CIN[0], dedicated copper carry spine with P_i-selected MUX,
           local XOR sum gates, and MSB carry-out exit slice.
  Usage:   Embedded as <FpgaCarryChainVisualizer /> in Chapter 2 Section 2.
  Outputs: Interactive CIN[0] and bit toggles, mobile-first sum readout, and >=9.5pt schematic.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import BitToggleRow from '../symbols/BitToggleRow.vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

const cInZero = ref<number>(0)
const aVal = ref<number>(0b1111)
const bVal = ref<number>(0b0001)

const cells = computed(() => {
  let carry = cInZero.value & 1
  const list = []
  let sum4 = 0
  for (let bit = 0; bit < 4; bit++) {
    const ai = (aVal.value >> bit) & 1
    const bi = (bVal.value >> bit) & 1
    const pi = ai ^ bi
    const gi = ai & bi
    const cOut = pi ? carry : gi
    const sum = pi ^ carry
    sum4 |= sum << bit
    list.push({
      bit,
      ai,
      bi,
      pi,
      gi,
      cIn: carry,
      cOut,
      sum,
      x: [484, 360, 236, 112][bit], // Bit 3 left .. Bit 0 right
    })
    carry = cOut
  }
  return {
    cInInit: cInZero.value & 1,
    finalCarry: carry,
    sum4,
    slices: list.reverse(),
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Gowin FPGA Carry-Chain Adder (Bits 3..0 Slices + Exit Slice)</div>
    </div>
    <div class="hw-widget-subtitle">
      Toggle CIN[0] and input bits to trace local Pᵢ/Gᵢ LUT outputs across the copper carry spine and XOR sum column
    </div>

    <div style="display: flex; flex-direction: column; gap: 6px; margin-bottom: 8px">
      <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center">
        <span class="hw-bit-toggle-label">Carry In:</span>
        <button type="button" class="hw-btn hw-mono hw-bit-chip" :class="{ active: cInZero === 0 }" @click="cInZero = 0">
          CIN[0]=0
        </button>
        <button type="button" class="hw-btn hw-mono hw-bit-chip" :class="{ active: cInZero === 1 }" @click="cInZero = 1">
          CIN[0]=1
        </button>
      </div>
      <BitToggleRow v-model="aVal" label="a (3..0):" bit-prefix="a" accent-color="var(--hw-sig-a)" />
      <BitToggleRow v-model="bVal" label="b (3..0):" bit-prefix="b" accent-color="var(--hw-sig-b)" />
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-a)">a={{ aVal }}</span>
      <span>+</span>
      <span style="color: var(--hw-sig-b)">b={{ bVal }}</span>
      <span>+ {{ cells.cInInit }}</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">
        = sum {{ cells.sum4 }} (0b{{ cells.sum4.toString(2).padStart(4, '0') }})
      </span>
      <span style="color: var(--hw-sig-carry); font-weight: 700">c₄={{ cells.finalCarry }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect switch-matrix buses, LUT4 Pᵢ/Gᵢ, carry MUXes, and exit slice</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 274"
        class="hw-svg-diagram"
        style="min-width: 590px"
        role="img"
        aria-label="4-slice Gowin FPGA carry chain with parallel switch-matrix input delivery, per-slice LUT4 P and G outputs, copper carry MUX spine, XOR sum gates, and carry-out exit slice"
      >
        <HwSvgDefs prefix="fg" />

        <!-- Parallel Switch-Matrix Input Track (Top) -->
        <rect x="112" y="10" width="480" height="24" rx="5" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="352" y="26" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Switch-Matrix Input Tracks: a and b (Bits 3..0) Delivered in Parallel
        </text>

        <!-- MSB Exit Slice -->
        <rect
          x="12"
          y="74"
          width="84"
          height="92"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="cells.finalCarry ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          stroke-width="1.5"
        />
        <text x="54" y="94" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Exit Slice</text>
        <text x="54" y="110" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">(a=0, b=0)</text>
        <text
          x="54"
          y="134"
          text-anchor="middle"
          font-size="11"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="cells.finalCarry ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-1)'"
        >
          c₄={{ cells.finalCarry }}
        </text>
        <text x="54" y="154" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">Exit route</text>
        <line
          x1="54"
          y1="166"
          x2="54"
          y2="226"
          :stroke="cells.finalCarry ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          stroke-width="1.5"
          :marker-end="cells.finalCarry ? 'url(#fg-arrow-ctrl)' : 'url(#fg-arrow-muted)'"
        />

        <!-- 4 Cascaded Gowin Carry Slices -->
        <g v-for="s in cells.slices" :key="`fg-slice-${s.bit}`">
          <line x1="54" y1="34" x2="54" y2="34" stroke="none" />
          <line
            :x1="s.x + 54"
            y1="34"
            :x2="s.x + 54"
            y2="46"
            stroke="var(--hw-sig-active)"
            stroke-width="1.5"
            marker-end="url(#fg-arrow-active)"
          />

          <rect
            :x="s.x"
            y="48"
            width="108"
            height="156"
            rx="7"
            fill="var(--vp-c-bg)"
            :stroke="s.cOut ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
            :stroke-width="s.cOut ? 1.8 : 1.1"
          />
          <text :x="s.x + 54" y="64" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-active)">
            Carry Slice {{ s.bit }}
          </text>

          <!-- LUT P_i / G_i Box -->
          <rect :x="s.x + 6" y="70" width="96" height="36" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
          <text :x="s.x + 54" y="85" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            P{{ s.bit }}={{ s.ai }}⊕{{ s.bi }}={{ s.pi }}
          </text>
          <text :x="s.x + 54" y="100" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
            G{{ s.bit }}={{ s.ai }}∧{{ s.bi }}={{ s.gi }}
          </text>

          <!-- Internal LUT wires: P_i to MUX select + XOR; G_i to MUX 0 pin -->
          <line :x1="s.x + 52" y1="106" :x2="s.x + 52" y2="118" stroke="var(--hw-sig-ctrl)" stroke-width="1.3" />
          <text :x="s.x + 48" y="114" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
            P{{ s.bit }}
          </text>
          <path :d="`M ${s.x + 86} 106 L ${s.x + 86} 123 L ${s.x + 76} 123`" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.3" />
          <path :d="`M ${s.x + 11} 106 L ${s.x + 11} 170 L ${s.x + 31} 170`" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.3" />

          <!-- Incoming CIN right-edge tap -> MUX 1 pin AND XOR bottom pin -->
          <path
            :d="`M ${s.x + 108} 132 L ${s.x + 102} 132 L ${s.x + 102} 139 L ${s.x + 76} 139`"
            fill="none"
            :stroke="s.cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cIn ? 1.8 : 1.2"
          />
          <circle :cx="s.x + 92" cy="139" r="2.4" :fill="s.cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'" />
          <path
            :d="`M ${s.x + 92} 139 L ${s.x + 92} 156 L ${s.x + 17} 156 L ${s.x + 17} 181 L ${s.x + 31} 181`"
            fill="none"
            :stroke="s.cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cIn ? 1.5 : 1.1"
          />

          <!-- Mirrored Right-to-Left Carry MUX on Copper Spine with 0:G and 1:C pins -->
          <LogicGateSymbol
            type="MUX2"
            :x="s.x + 24"
            :y="114"
            :width="52"
            :height="36"
            :flip-x="true"
            :stroke="s.cOut ? 'var(--hw-sig-carry)' : 'var(--hw-sig-active)'"
            :in-labels="['0:G', '1:C']"
            :label="`c${s.bit + 1}`"
          />

          <!-- Dedicated Local XOR Sum Gate -->
          <LogicGateSymbol
            type="XOR"
            :x="s.x + 26"
            :y="164"
            :width="38"
            :height="24"
            stroke="var(--hw-sig-active)"
          />
          <polyline
            :points="`${s.x + 64},176 ${s.x + 70},176 ${s.x + 70},204`"
            fill="none"
            stroke="var(--hw-sig-active)"
            stroke-width="1.3"
          />
          <text :x="s.x + 74" y="180" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
            s={{ s.sum }}
          </text>

          <!-- Output drop wire into Switch-Matrix Output Track -->
          <line
            :x1="s.x + 70"
            y1="204"
            :x2="s.x + 70"
            y2="226"
            stroke="var(--hw-sig-active)"
            stroke-width="1.5"
            marker-end="url(#fg-arrow-active)"
          />

          <!-- Dedicated Copper Carry Spine Wire -->
          <line
            :x1="s.x + 24"
            y1="132"
            :x2="s.bit === 3 ? 98 : s.x - 16"
            y2="132"
            :stroke="s.cOut ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cOut ? 2.4 : 1.3"
            :marker-end="s.cOut ? 'url(#fg-arrow-ctrl)' : 'url(#fg-arrow-muted)'"
          />
        </g>

        <!-- Bit-0 Carry-In Initialization Feed -->
        <line
          x1="636"
          y1="132"
          x2="594"
          y2="132"
          :stroke="cells.cInInit ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          :stroke-width="cells.cInInit ? 2.4 : 1.4"
          :marker-end="cells.cInInit ? 'url(#fg-arrow-ctrl)' : 'url(#fg-arrow-muted)'"
        />
        <text x="642" y="122" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          Bit-0 Init
        </text>
        <text x="642" y="137" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          CIN[0]={{ cells.cInInit }}
        </text>
        <text x="642" y="152" font-size="9.5" fill="var(--vp-c-text-2)">
          (0 or c_in)
        </text>

        <!-- Switch-Matrix Output Track (Bottom) -->
        <rect x="20" y="230" width="700" height="28" rx="5" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.2" />
        <text x="370" y="248" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          Switch-Matrix Output Bus: c₄ Exit + sum[3..0]
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Boundary operand entry and sum exit pay two switch-matrix hops total, while 32 copper carry hops cost tens of picoseconds each—far faster than 6+ switch-matrix hops in a multi-level LUT tree.
    </div>
  </div>
</template>
