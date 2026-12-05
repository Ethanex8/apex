<!--
  Purpose: Interactive Gowin GW2A register-file synthesis schematic contrasting duplicated 2R1W
           RAM16SDP4 distributed LUT-RAM banks (regfile.sv) against a single-port 1RW synchronous
           6T BSRAM tile.
  Usage:   Embedded as <MemoryArrayDiagram /> in Chapter 2 Section 4.
  Outputs: Architecture mode switcher, rs1/rs2 index selectors, live depth-bank readout, and SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

type PortMode = '2r1w' | '1rw'

interface RegSample {
  idx: number
  label: string
  hex: string
}

const REG_SAMPLES: RegSample[] = [
  { idx: 3, label: 'x3 (lo 0..15)', hex: '0x0000_00A5' },
  { idx: 11, label: 'x11 (lo 0..15)', hex: '0x1000_003C' },
  { idx: 19, label: 'x19 (hi 16..31)', hex: '0x0000_00F1' },
  { idx: 27, label: 'x27 (hi 16..31)', hex: '0xFFFF_FF09' },
]

const BSRAM_NIBBLES = ['0xA', '0x3', '0xF', '0x9'] as const

const mode = ref<PortMode>('2r1w')
const rs1Choice = ref<number>(0)
const rs2Choice = ref<number>(2)
const rowAddr = ref<number>(2)

const rs1Reg = computed(() => REG_SAMPLES[rs1Choice.value] ?? REG_SAMPLES[0])
const rs2Reg = computed(() => REG_SAMPLES[rs2Choice.value] ?? REG_SAMPLES[2])
const rs1Hi = computed(() => (rs1Reg.value.idx >= 16 ? 1 : 0))
const rs2Hi = computed(() => (rs2Reg.value.idx >= 16 ? 1 : 0))
const activeNibble = computed(() => BSRAM_NIBBLES[rowAddr.value] ?? BSRAM_NIBBLES[0])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Gowin Duplicated 2R1W LUT-RAM (RAM16SDP4) vs. Single-Port 1RW BSRAM</div>
    </div>
    <div class="hw-widget-subtitle">
      Compare how regfile.sv broadcasts one write port across two 16-primitive RAM16SDP4 banks (0-cycle reads) vs. a single-port 1-cycle 6T BSRAM tile
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; align-items: center">
      <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center">
        <span class="hw-label" style="margin: 0">Primitive:</span>
        <button type="button" class="hw-btn hw-mono" :class="{ active: mode === '2r1w' }" @click="mode = '2r1w'">
          Duplicated 2R1W LUT-RAM (regfile.sv)
        </button>
        <button type="button" class="hw-btn hw-mono" :class="{ active: mode === '1rw' }" @click="mode = '1rw'">
          Single-Port 1RW BSRAM
        </button>
      </div>

      <template v-if="mode === '2r1w'">
        <div style="display: flex; flex-wrap: wrap; gap: 4px; align-items: center">
          <span class="hw-label" style="margin: 0">rs1:</span>
          <button
            v-for="(r, i) in REG_SAMPLES"
            :key="`rs1-${r.idx}`"
            type="button"
            class="hw-btn hw-mono"
            :class="{ active: rs1Choice === i }"
            @click="rs1Choice = i"
          >
            x{{ r.idx }}
          </button>
        </div>
        <div style="display: flex; flex-wrap: wrap; gap: 4px; align-items: center">
          <span class="hw-label" style="margin: 0">rs2:</span>
          <button
            v-for="(r, i) in REG_SAMPLES"
            :key="`rs2-${r.idx}`"
            type="button"
            class="hw-btn hw-mono"
            :class="{ active: rs2Choice === i }"
            @click="rs2Choice = i"
          >
            x{{ r.idx }}
          </button>
        </div>
      </template>

      <template v-else>
        <div style="display: flex; flex-wrap: wrap; gap: 4px; align-items: center">
          <span class="hw-label" style="margin: 0">Row Addr:</span>
          <button
            v-for="r in [0, 1, 2, 3]"
            :key="r"
            type="button"
            class="hw-btn hw-mono"
            :class="{ active: rowAddr === r }"
            @click="rowAddr = r"
          >
            {{ r.toString(2).padStart(2, '0') }} ({{ r }})
          </button>
        </div>
      </template>
    </div>

    <div class="hw-result-strip hw-mono">
      <template v-if="mode === '2r1w'">
        <span style="color: var(--hw-sig-a); font-weight: 700">
          Bank A (rs1=x{{ rs1Reg.idx }}, depth {{ rs1Hi }}): rdata1={{ rs1Reg.hex }}
        </span>
        <span style="color: var(--hw-sig-b); font-weight: 700">
          Bank B (rs2=x{{ rs2Reg.idx }}, depth {{ rs2Hi }}): rdata2={{ rs2Reg.hex }}
        </span>
        <span style="color: var(--hw-sig-ctrl)">32 × RAM16SDP4 (1W1R) · 0-cycle read</span>
      </template>
      <template v-else>
        <span style="color: var(--hw-sig-ctrl); font-weight: 700">
          WL[{{ rowAddr }}]=1 (rows {{ [0, 1, 2, 3].filter((r) => r !== rowAddr).join(',') }}=0)
        </span>
        <span style="color: var(--hw-sig-active); font-weight: 700">
          4-bit slice Q = {{ activeNibble }} (registered on posedge clk · 1-cycle latency)
        </span>
      </template>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the duplicated LUT-RAM banks or BSRAM array</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        v-if="mode === '2r1w'"
        viewBox="0 0 740 262"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="Duplicated 2R1W Gowin RAM16SDP4 register file architecture with shared write broadcast into rs1 and rs2 read banks and 2-to-1 depth multiplexers"
      >
        <HwSvgDefs prefix="marr" />
        <rect x="8" y="8" width="724" height="246" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Shared Write Port on Left -->
        <rect x="22" y="72" width="142" height="118" rx="8" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-ctrl)" stroke-width="1.7" />
        <text x="93" y="94" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-ctrl)">Shared Write Port</text>
        <text x="93" y="114" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">we &amp;&amp; (rd != 0)</text>
        <text x="93" y="132" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">rd[4:0], wdata[31:0]</text>
        <text x="93" y="152" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">posedge clk</text>
        <text x="93" y="172" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">No bulk rst_n</text>

        <!-- Broadcast fan-out from Shared Write Port to Bank A and Bank B -->
        <polyline points="164,131 190,131 190,74 218,74" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="2" marker-end="url(#marr-arrow-ctrl)" />
        <polyline points="190,131 190,188 218,188" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="2" marker-end="url(#marr-arrow-ctrl)" />
        <circle cx="190" cy="131" r="3" fill="var(--hw-sig-ctrl)" />

        <!-- BANK A (rs1): Two 16-entry x 32b RAM16SDP4 tiers (16 primitives) -->
        <rect x="222" y="22" width="234" height="104" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-a)" stroke-width="1.6" />
        <text x="339" y="40" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-a)">
          Bank A (rs1) · 16 × RAM16SDP4 (1W1R)
        </text>
        <rect
          x="236"
          y="48"
          width="206"
          height="30"
          rx="5"
          :fill="rs1Hi === 0 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="rs1Hi === 0 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
          :stroke-width="rs1Hi === 0 ? 1.8 : 1.1"
        />
        <text x="339" y="67" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Depth 0 (x0..x15): 8 × 16×4 slices
        </text>
        <rect
          x="236"
          y="86"
          width="206"
          height="30"
          rx="5"
          :fill="rs1Hi === 1 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="rs1Hi === 1 ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
          :stroke-width="rs1Hi === 1 ? 1.8 : 1.1"
        />
        <text x="339" y="105" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Depth 1 (x16..x31): 8 × 16×4 slices
        </text>

        <!-- Bank A -> 2-to-1 Depth Mux -> rdata1 -->
        <line x1="442" y1="63" x2="500" y2="63" :stroke="rs1Hi === 0 ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" :stroke-width="rs1Hi === 0 ? 2 : 1.2" />
        <line x1="442" y1="95" x2="500" y2="95" :stroke="rs1Hi === 1 ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'" :stroke-width="rs1Hi === 1 ? 2 : 1.2" />
        <LogicGateSymbol
          type="MUX2"
          :x="500"
          :y="54"
          :width="44"
          :height="50"
          label="LUT5"
          :in-labels="['0', '1']"
          :select-label="`rs1[4]=${rs1Hi}`"
          :select-wire="true"
          stroke="var(--hw-sig-a)"
        />
        <line x1="544" y1="79" x2="594" y2="79" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#marr-arrow-a)" />
        <rect x="598" y="54" width="120" height="50" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-a)" stroke-width="1.6" />
        <text x="658" y="74" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          rdata1 (x{{ rs1Reg.idx }})
        </text>
        <text x="658" y="92" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ rs1Reg.hex }}
        </text>

        <!-- BANK B (rs2): Two 16-entry x 32b RAM16SDP4 tiers (16 primitives) -->
        <rect x="222" y="138" width="234" height="104" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-b)" stroke-width="1.6" />
        <text x="339" y="156" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-b)">
          Bank B (rs2) · 16 × RAM16SDP4 (1W1R)
        </text>
        <rect
          x="236"
          y="164"
          width="206"
          height="30"
          rx="5"
          :fill="rs2Hi === 0 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="rs2Hi === 0 ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'"
          :stroke-width="rs2Hi === 0 ? 1.8 : 1.1"
        />
        <text x="339" y="183" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Depth 0 (x0..x15): 8 × 16×4 slices
        </text>
        <rect
          x="236"
          y="202"
          width="206"
          height="30"
          rx="5"
          :fill="rs2Hi === 1 ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="rs2Hi === 1 ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'"
          :stroke-width="rs2Hi === 1 ? 1.8 : 1.1"
        />
        <text x="339" y="221" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Depth 1 (x16..x31): 8 × 16×4 slices
        </text>

        <!-- Bank B -> 2-to-1 Depth Mux -> rdata2 -->
        <line x1="442" y1="179" x2="500" y2="179" :stroke="rs2Hi === 0 ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" :stroke-width="rs2Hi === 0 ? 2 : 1.2" />
        <line x1="442" y1="211" x2="500" y2="211" :stroke="rs2Hi === 1 ? 'var(--hw-sig-b)' : 'var(--vp-c-text-3)'" :stroke-width="rs2Hi === 1 ? 2 : 1.2" />
        <LogicGateSymbol
          type="MUX2"
          :x="500"
          :y="170"
          :width="44"
          :height="50"
          label="LUT5"
          :in-labels="['0', '1']"
          :select-label="`rs2[4]=${rs2Hi}`"
          :select-wire="true"
          stroke="var(--hw-sig-b)"
        />
        <line x1="544" y1="195" x2="594" y2="195" stroke="var(--hw-sig-b)" stroke-width="2" marker-end="url(#marr-arrow-b)" />
        <rect x="598" y="170" width="120" height="50" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-b)" stroke-width="1.6" />
        <text x="658" y="190" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          rdata2 (x{{ rs2Reg.idx }})
        </text>
        <text x="658" y="208" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ rs2Reg.hex }}
        </text>
      </svg>

      <!-- Single-Port 1RW Hardened 6T BSRAM Contrast Schematic -->
      <svg
        v-else
        viewBox="0 0 740 262"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="Single-port 1RW hardened 6T BSRAM array with 2-to-4 row decoder, labeled BL and inverted BL bitlines, sense amplifiers, and registered 1-cycle output flip-flop"
      >
        <HwSvgDefs prefix="marr-bsram" />
        <rect x="8" y="8" width="724" height="246" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Address Input & 2-to-4 Row Decoder -->
        <text x="48" y="106" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          addr[1:0]
        </text>
        <text x="48" y="122" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          = {{ rowAddr.toString(2).padStart(2, '0') }}
        </text>
        <line x1="82" y1="113" x2="108" y2="113" stroke="var(--hw-sig-ctrl)" stroke-width="2" marker-end="url(#marr-bsram-arrow-ctrl)" />

        <rect x="112" y="34" width="94" height="148" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" />
        <text x="159" y="56" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">2-to-4 Row</text>
        <text x="159" y="70" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Decoder</text>
        <text x="159" y="94" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">One-hot WL</text>

        <!-- Labeled BL / ~BL bitline columns -->
        <g v-for="col in [0, 1, 2, 3]" :key="`col-${col}`">
          <text :x="278 + col * 58" y="28" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            BL{{ 3 - col }}/~BL{{ 3 - col }}
          </text>
          <line :x1="272 + col * 58" y1="36" :x2="272 + col * 58" y2="190" stroke="var(--hw-sig-a)" stroke-width="1.8" />
          <line :x1="284 + col * 58" y1="36" :x2="284 + col * 58" y2="190" stroke="var(--hw-sig-b)" stroke-width="1.4" stroke-dasharray="3 2" />
        </g>

        <!-- 4 Wordline rows x 4 6T bitcells -->
        <g v-for="r in [0, 1, 2, 3]" :key="`row-${r}`">
          <line
            x1="206"
            :y1="52 + r * 34"
            x2="492"
            :y2="52 + r * 34"
            :stroke="r === rowAddr ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'"
            :stroke-width="r === rowAddr ? 2.4 : 1.1"
          />
          <text
            x="212"
            :y="46 + r * 34"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            :font-weight="r === rowAddr ? '700' : '400'"
            :fill="r === rowAddr ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'"
          >
            WL{{ r }}={{ r === rowAddr ? 1 : 0 }}
          </text>
          <g v-for="col in [0, 1, 2, 3]" :key="`cell-${r}-${col}`">
            <rect
              :x="257 + col * 58"
              :y="40 + r * 34"
              width="42"
              height="24"
              rx="4"
              :fill="r === rowAddr ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
              :stroke="r === rowAddr ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
              :stroke-width="r === rowAddr ? 1.8 : 1"
            />
            <text
              :x="278 + col * 58"
              :y="55 + r * 34"
              text-anchor="middle"
              font-size="9.5"
              font-weight="700"
              font-family="var(--vp-font-family-mono)"
              :fill="r === rowAddr ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
            >
              6T
            </text>
          </g>
        </g>

        <!-- Sense Amplifiers + Write Drivers -->
        <rect x="252" y="192" width="230" height="46" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="367" y="212" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-active)">
          Sense Amplifiers + Write Drivers
        </text>
        <text x="367" y="228" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          1RW Port · Row {{ rowAddr }} → 4-bit slice {{ activeNibble }}
        </text>

        <!-- Sense Amp -> Synchronous Output Register (1-Cycle BSRAM Read) -->
        <line x1="482" y1="215" x2="540" y2="215" stroke="var(--hw-sig-active)" stroke-width="2" marker-end="url(#marr-bsram-arrow-active)" />
        <rect x="544" y="162" width="166" height="76" rx="8" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-state)" stroke-width="1.7" />
        <polygon points="544,218 553,223 544,228" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.4" />
        <text x="627" y="182" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-state)">Output Register (FF)</text>
        <text x="627" y="200" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Q = {{ activeNibble }} (1 cycle)
        </text>
        <text x="627" y="220" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          posedge clk · 1 word/cycle
        </text>
      </svg>
    </div>

    <p class="hw-widget-caption">
      {{
        mode === '2r1w'
          ? 'Broadcasting one write port into two 16-primitive RAM16SDP4 banks gives regfile.sv two simultaneous 0-cycle reads without adding multi-port SRAM area overhead.'
          : 'Hardened 6T BSRAM packs kilobytes densely along shared BL/~BL bitlines, but its single port and output register add 1 clock cycle of read latency.'
      }}
    </p>
  </div>
</template>
