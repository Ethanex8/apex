<!--
  Purpose: Gowin GW2A N-bit FPGA Adder Mapping visualizer showing how 4 adder bits pack into two
           Configurable Logic Sections (CLS0 = Bits 0..1, CLS1 = Bits 2..3) inside one CFU tile:
           parallel switch-matrix input delivery, per-bit LUT4 (P_i, G_i), hardwired horizontal
           carry spine, local Sum XOR, optional Reg0/Reg1 flip-flops, Bit-0 Init, and Exit Slice.
  Usage:   Embedded as <FpgaCarryChainVisualizer /> in Chapter 3 Section 1.
  Outputs: Interactive CIN[0], register-output toggle, bit toggles, and CFU/CLS mapped SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import BitToggleRow from '../symbols/BitToggleRow.vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

const cInZero = ref<number>(0)
const registeredOut = ref<boolean>(false)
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
      clsIdx: bit >> 1,
      laneIdx: bit & 1,
      ai,
      bi,
      pi,
      gi,
      cIn: carry,
      cOut,
      sum,
      x: [498, 376, 240, 118][bit], // Bit 3..2 in CLS1 (left), Bit 1..0 in CLS0 (right)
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
      <div class="hw-widget-title">Mapping a 4-Bit Adder onto Gowin FPGA Logic Tiles (CFU / CLS0–CLS1)</div>
    </div>
    <div class="hw-widget-subtitle">
      Toggle CIN[0], operand bits, and output DFFs to trace 2 bits per CLS (6 bits per CFU) from LUT4 Pᵢ/Gᵢ through the copper carry spine and Sum XOR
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
        <span class="hw-bit-toggle-label" style="margin-left: 8px">Tile Output:</span>
        <button type="button" class="hw-btn hw-mono" :class="{ active: !registeredOut }" @click="registeredOut = false">
          Combinational (F0/F1)
        </button>
        <button type="button" class="hw-btn hw-mono" :class="{ active: registeredOut }" @click="registeredOut = true">
          Pipelined (Reg0/Reg1)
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

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect CFU/CLS tile grouping, LUT4 Pᵢ/Gᵢ, carry MUXes, Sum XORs, and Reg0/Reg1</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 318"
        class="hw-svg-diagram"
        style="min-width: 610px"
        role="img"
        aria-label="4-bit FPGA adder mapped onto two Gowin Configurable Logic Sections CLS0 and CLS1 inside one CFU tile, with parallel switch-matrix inputs, LUT4 P and G logic, copper carry spine, Sum XOR gates, optional Reg0 and Reg1 flip-flops, and carry-out exit slice"
      >
        <HwSvgDefs prefix="fg" />

        <!-- Parallel Switch-Matrix Input Track (Top) -->
        <rect x="114" y="8" width="496" height="24" rx="5" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="362" y="24" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Switch-Matrix Input Tracks: a[3:0] and b[3:0] Delivered in Parallel
        </text>

        <!-- Outer CFU Tile Container -->
        <rect x="106" y="40" width="512" height="232" rx="10" fill="none" stroke="var(--vp-c-divider)" stroke-width="1.3" stroke-dasharray="5 3" />

        <!-- CLS1 Group Frame (Bits 3..2) -->
        <rect x="112" y="62" width="242" height="202" rx="8" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-active)" stroke-width="1.3" />

        <!-- CLS0 Group Frame (Bits 1..0) -->
        <rect x="368" y="62" width="242" height="202" rx="8" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-active)" stroke-width="1.3" />

        <!-- MSB Exit Slice (outside CLS1 left) -->
        <rect
          x="10"
          y="108"
          width="86"
          height="96"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="cells.finalCarry ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          stroke-width="1.5"
        />
        <text x="53" y="128" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Exit Slice</text>
        <text x="53" y="144" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">(a=0, b=0)</text>
        <text
          x="53"
          y="168"
          text-anchor="middle"
          font-size="11"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="cells.finalCarry ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-1)'"
        >
          c₄={{ cells.finalCarry }}
        </text>
        <text x="53" y="188" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">Exit route</text>
        <line
          x1="53"
          y1="204"
          x2="53"
          y2="278"
          :stroke="cells.finalCarry ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          stroke-width="1.6"
          :marker-end="cells.finalCarry ? 'url(#fg-arrow-ctrl)' : 'url(#fg-arrow-muted)'"
        />

        <!-- 4 Bit Lanes inside CLS0 & CLS1 -->
        <g v-for="s in cells.slices" :key="`fg-slice-${s.bit}`">
          <line
            :x1="s.x + 54"
            y1="32"
            :x2="s.x + 54"
            y2="82"
            stroke="var(--hw-sig-active)"
            stroke-width="1.5"
            marker-end="url(#fg-arrow-active)"
          />

          <rect
            :x="s.x"
            y="84"
            width="108"
            height="172"
            rx="6"
            fill="var(--vp-c-bg)"
            :stroke="s.cOut ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
            :stroke-width="s.cOut ? 1.6 : 1"
          />

          <!-- LUT4 Box -->
          <rect :x="s.x + 6" y="90" width="96" height="44" rx="4" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
          <text :x="s.x + 54" y="103" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">
            LUT4_{{ s.laneIdx }} (Bit {{ s.bit }})
          </text>
          <text :x="s.x + 54" y="117" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            P{{ s.bit }}={{ s.ai }}⊕{{ s.bi }}={{ s.pi }}
          </text>
          <text :x="s.x + 54" y="130" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
            G{{ s.bit }}={{ s.ai }}∧{{ s.bi }}={{ s.gi }}
          </text>

          <!-- Wires from LUT4 into Carry MUX + Sum XOR -->
          <line :x1="s.x + 52" y1="134" :x2="s.x + 52" y2="144" stroke="var(--hw-sig-ctrl)" stroke-width="1.3" />
          <path :d="`M ${s.x + 84} 134 L ${s.x + 84} 148 L ${s.x + 76} 148`" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.3" />
          <path :d="`M ${s.x + 11} 134 L ${s.x + 11} 192 L ${s.x + 28} 192`" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.3" />

          <!-- Incoming Carry Tap -->
          <path
            :d="`M ${s.x + 108} 157 L ${s.x + 100} 157 L ${s.x + 100} 164 L ${s.x + 76} 164`"
            fill="none"
            :stroke="s.cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cIn ? 1.8 : 1.2"
          />
          <circle :cx="s.x + 92" cy="164" r="2.3" :fill="s.cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'" />
          <path
            :d="`M ${s.x + 92} 164 L ${s.x + 92} 180 L ${s.x + 17} 180 L ${s.x + 17} 204 L ${s.x + 28} 204`"
            fill="none"
            :stroke="s.cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cIn ? 1.5 : 1.1"
          />

          <!-- Carry MUX2 -->
          <LogicGateSymbol
            type="MUX2"
            :x="s.x + 24"
            :y="139"
            :width="52"
            :height="36"
            :flip-x="true"
            :stroke="s.cOut ? 'var(--hw-sig-carry)' : 'var(--hw-sig-active)'"
            :in-labels="['0:G', '1:C']"
            :label="`c${s.bit + 1}`"
          />

          <!-- Sum XOR -->
          <LogicGateSymbol
            type="XOR"
            :x="s.x + 24"
            :y="186"
            :width="38"
            :height="24"
            stroke="var(--hw-sig-active)"
          />
          <text :x="s.x + 68" y="201" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
            s={{ s.sum }}
          </text>

          <!-- Dual Output Stage: Both Bypass F0/F1 AND Flip-Flop Reg0/Reg1 Visible -->
          <line :x1="s.x + 62" y1="198" :x2="s.x + 62" y2="212" stroke="var(--hw-sig-active)" stroke-width="1.3" />
          <path :d="`M ${s.x + 62} 212 L ${s.x + 28} 212 L ${s.x + 28} 220`" fill="none" :stroke="!registeredOut ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'" stroke-width="1.2" />
          <path :d="`M ${s.x + 62} 212 L ${s.x + 74} 212 L ${s.x + 74} 220`" fill="none" :stroke="registeredOut ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'" stroke-width="1.2" />

          <rect
            :x="s.x + 8"
            y="220"
            width="40"
            height="22"
            rx="3"
            :fill="!registeredOut ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
            :stroke="!registeredOut ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="!registeredOut ? 1.4 : 0.9"
          />
          <text
            :x="s.x + 28"
            y="235"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="!registeredOut ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          >
            F{{ s.laneIdx }}
          </text>

          <rect
            :x="s.x + 52"
            y="220"
            width="48"
            height="22"
            rx="3"
            :fill="registeredOut ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
            :stroke="registeredOut ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'"
            :stroke-width="registeredOut ? 1.4 : 0.9"
          />
          <text
            :x="s.x + 76"
            y="235"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="registeredOut ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          >
            Reg{{ s.laneIdx }}
          </text>

          <line
            :x1="!registeredOut ? s.x + 28 : s.x + 76"
            y1="242"
            :x2="s.x + 54"
            y2="278"
            :stroke="registeredOut ? 'var(--hw-sig-state)' : 'var(--hw-sig-active)'"
            stroke-width="1.5"
            :marker-end="registeredOut ? 'url(#fg-arrow-state)' : 'url(#fg-arrow-active)'"
          />

          <!-- Dedicated Horizontal Carry Spine Wire -->
          <line
            :x1="s.x + 24"
            y1="157"
            :x2="s.bit === 3 ? 98 : s.bit === 2 ? 228 : s.bit === 1 ? 350 : s.x - 14"
            y2="157"
            :stroke="s.cOut ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
            :stroke-width="s.cOut ? 2.4 : 1.3"
            :marker-end="s.cOut ? 'url(#fg-arrow-ctrl)' : 'url(#fg-arrow-muted)'"
          />
        </g>

        <!-- Bit-0 Carry-In Initialization Feed -->
        <line
          x1="644"
          y1="157"
          x2="606"
          y2="157"
          :stroke="cells.cInInit ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          :stroke-width="cells.cInInit ? 2.4 : 1.4"
          :marker-end="cells.cInInit ? 'url(#fg-arrow-ctrl)' : 'url(#fg-arrow-muted)'"
        />
        <text x="650" y="146" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          Bit-0 Init
        </text>
        <text x="650" y="161" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          CIN[0]={{ cells.cInInit }}
        </text>
        <text x="650" y="176" font-size="9.5" fill="var(--vp-c-text-2)">
          (0 or is_sub)
        </text>

        <!-- CLS1 & CLS0 Opaque Header Pills (drawn after operand drop lines) -->
        <rect x="122" y="65" width="222" height="15" rx="3" fill="var(--vp-c-bg-soft)" />
        <text x="233" y="76" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">
          CLS1 (Bits 3..2: 2 LUT4 + 2 Reg + 2b ALU)
        </text>
        <rect x="378" y="65" width="222" height="15" rx="3" fill="var(--vp-c-bg-soft)" />
        <text x="489" y="76" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">
          CLS0 (Bits 1..0: 2 LUT4 + 2 Reg + 2b ALU)
        </text>

        <!-- CFU Tile Header Pill (drawn after operand drop lines so arrows pass cleanly behind) -->
        <rect x="116" y="42" width="492" height="16" rx="4" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1" />
        <text x="362" y="53" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          1 Gowin CFU Tile (CLS0–CLS1 of CLS0–CLS2 shown; CLS2 adds Bits 5..4)
        </text>

        <!-- Switch-Matrix Output Track (Bottom) -->
        <rect x="20" y="282" width="700" height="28" rx="5" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.2" />
        <text x="370" y="300" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          Switch-Matrix Output Bus: c₄ Exit + sum[3..0] ({{ registeredOut ? 'Registered Q0/Q1' : 'Combinational F0/F1' }})
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Each CLS packs two adder bits using LUT4_0/LUT4_1 for Pᵢ/Gᵢ, a hardwired 2-bit carry spine, local Sum XOR gates, and optional Reg0/Reg1 registers—keeping all 6 bits inside one CFU free of switch-matrix hops.
    </div>
  </div>
</template>
