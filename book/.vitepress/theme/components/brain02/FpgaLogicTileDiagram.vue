<!--
  Purpose: Complete interactive Gowin GW2A Configurable Function Unit (CFU) and zoomed CLS0 slice schematic
           showing both LUT4s, both 1-bit registers (Reg0 & Reg1 with CLK/CE/SR), both bypass MUXes,
           MUX2_LUT5 merge, paired 2-bit ALU/carry chain, and 4-CLS CFU packaging (8 LUT4 + 6 Reg).
  Usage:   Embedded as <FpgaLogicTileDiagram /> in Chapter 1 Section 4.
  Outputs: 5 operating mode presets, mobile-first status strip, and complete >=9.5pt SVG schematic.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

type TileMode = 'comb' | 'reg' | 'merge5' | 'carry' | 'lutram'

interface ModeSpec {
  id: TileMode
  label: string
  pathSummary: string
  configSummary: string
}

const MODES: ModeSpec[] = [
  {
    id: 'comb',
    label: '2x Combinational',
    pathSummary: 'LUT4_0 -> Bypass MUX0 (sel=0) -> F0  |  LUT4_1 -> Bypass MUX1 (sel=0) -> F1',
    configSummary: '2 independent 4-input functions in CLS0 · Reg0/Reg1 bypassed · 0 SM hops',
  },
  {
    id: 'reg',
    label: 'Registered (Reg0 + Reg1)',
    pathSummary: 'LUT4_0 -> Reg0 (CLK/CE/SR) -> Q0  |  LUT4_1 -> Reg1 (CLK/CE/SR) -> Q1',
    configSummary: 'Both 1-bit flip-flops active on rising clk · shared CE/SR controls',
  },
  {
    id: 'merge5',
    label: '5-In Merge (MUX2_LUT5)',
    pathSummary: 'LUT4_0 + LUT4_1 -> intra-CLS MUX2_LUT5 (sel=I4) -> F_LUT5',
    configSummary: '2 LUT4s + MUX2_LUT5 build any 5-input function inside CLS0 · 0 SM hops',
  },
  {
    id: 'carry',
    label: '2-Bit ALU Carry Mode',
    pathSummary: 'CIN -> Carry0/XOR0 (s0) -> c_mid -> Carry1/XOR1 (s1) -> COUT',
    configSummary: 'CLS0 computes 2 adder bits (P=propagate, G=generate, Ch. 3) · 6 bits/CFU',
  },
  {
    id: 'lutram',
    label: 'Distributed LUT-RAM',
    pathSummary: 'LUT4 SRAM rows repurposed as writable 16x4 RAM16SDP4 (async F0/F1 read)',
    configSummary: 'CLS0–CLS1 (4 LUT4s) form a 16x4 write-clocked, combinational-read bank',
  },
]

const mode = ref<TileMode>('reg')
const activeSpec = computed<ModeSpec>(() => MODES.find((m) => m.id === mode.value) ?? MODES[0])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Gowin GW2A Configurable Logic Tile (CFU and Complete CLS0 Slice)</div>
    </div>
    <div class="hw-widget-subtitle">
      Switch modes to trace both LUT4s, both 1-bit flip-flops (Reg0 and Reg1), both bypass MUXes, MUX2_LUT5, and paired 2-bit ALU carry logic
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Tile Mode:</span>
      <button
        v-for="m in MODES"
        :key="m.id"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: mode === m.id }"
        @click="mode = m.id"
      >
        {{ m.label }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-active); font-weight: 700">{{ activeSpec.pathSummary }}</span>
      <span style="color: var(--vp-c-text-2)">{{ activeSpec.configSummary }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect both symmetric lanes (LUT4_0/Reg0 and LUT4_1/Reg1), carry pair, and CFU strip</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 392"
        class="hw-svg-diagram"
        style="min-width: 610px"
        role="img"
        aria-label="Complete Gowin Configurable Logic Section CLS0 showing two LUT4 cells, MUX2_LUT5, Reg0 and Reg1 flip-flops with CLK/CE/SR, two bypass MUXes, paired 2-bit ALU carry chain, and 4-CLS CFU packaging"
      >
        <HwSvgDefs prefix="tile" />

        <!-- Outer Zoomed CLS0 Frame -->
        <rect x="112" y="10" width="514" height="278" rx="9" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="126" y="28" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">
          Zoomed Section: CLS0 (Symmetric Dual-Lane Slice)
        </text>
        <text x="614" y="28" text-anchor="end" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          2 LUT4 + 2 Reg + 2-Bit Carry
        </text>

        <!-- Left Local Input Crossbar (CRU) -->
        <rect x="12" y="38" width="84" height="238" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.3" />
        <text x="54" y="56" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Input Mux</text>
        <text x="54" y="80" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">A0..D0</text>
        <text x="54" y="128" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">I4 (sel)</text>
        <text x="54" y="176" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">A1..D1</text>
        <text x="54" y="216" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">CLK/CE/SR</text>
        <text x="54" y="254" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-carry)">CIN (in)</text>

        <!-- Input Wires into LUT4_0 and LUT4_1 -->
        <line x1="96" y1="76" x2="134" y2="76" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#tile-arrow-a)" />
        <line x1="96" y1="172" x2="134" y2="172" stroke="var(--hw-sig-a)" stroke-width="2" marker-end="url(#tile-arrow-a)" />

        <!-- Shared CLK/CE/SR bus feeding BOTH Reg0 and Reg1 -->
        <polyline
          points="96,212 372,212 372,96 392,96"
          fill="none"
          :stroke="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'reg' ? 1.8 : 1.1"
        />
        <line
          x1="372"
          y1="196"
          x2="392"
          y2="196"
          :stroke="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'reg' ? 1.8 : 1.1"
        />
        <circle cx="372" cy="196" r="2.6" :fill="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" />

        <!-- LANE 0 (TOP): LUT4_0 -->
        <rect
          x="138"
          y="46"
          width="100"
          height="54"
          rx="6"
          :fill="mode === 'lutram' ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          stroke="var(--hw-sig-active)"
          stroke-width="1.8"
        />
        <text x="188" y="69" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">LUT4_0</text>
        <text x="188" y="87" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ mode === 'lutram' ? '16x1 RAM' : mode === 'carry' ? 'P0, G0' : '16b SRAM' }}
        </text>

        <!-- LANE 1 (BOTTOM): LUT4_1 -->
        <rect
          x="138"
          y="146"
          width="100"
          height="54"
          rx="6"
          :fill="mode === 'lutram' ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          stroke="var(--hw-sig-active)"
          stroke-width="1.8"
        />
        <text x="188" y="169" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">LUT4_1</text>
        <text x="188" y="187" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ mode === 'lutram' ? '16x1 RAM' : mode === 'carry' ? 'P1, G1' : '16b SRAM' }}
        </text>

        <!-- Intra-Tile MUX2_LUT5 -->
        <polyline
          points="238,84 260,84 260,111 282,111"
          fill="none"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'merge5' ? 2.2 : 1.1"
        />
        <polyline
          points="238,162 260,162 260,131 282,131"
          fill="none"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'merge5' ? 2.2 : 1.1"
        />
        <polyline
          points="96,124 303,124 303,139"
          fill="none"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'merge5' ? 1.6 : 1"
          stroke-dasharray="3 2"
        />
        <LogicGateSymbol
          type="MUX2"
          :x="282"
          :y="101"
          :width="42"
          :height="40"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'merge5' ? 1.9 : 1.2"
          label="LUT5"
        />
        <line
          x1="324"
          y1="121"
          x2="636"
          y2="121"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'merge5' ? 2.2 : 1"
          :marker-end="mode === 'merge5' ? 'url(#tile-arrow-active)' : undefined"
        />

        <!-- LANE 0 BYPASS + REG0 + MUX0 -->
        <line
          x1="238"
          y1="66"
          x2="360"
          y2="66"
          :stroke="mode === 'comb' || mode === 'reg' || mode === 'lutram' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'comb' || mode === 'reg' || mode === 'lutram' ? 2.1 : 1.1"
        />
        <polyline
          points="360,66 360,52 518,52"
          fill="none"
          :stroke="mode === 'comb' || mode === 'lutram' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'comb' || mode === 'lutram' ? 2.2 : 1.1"
        />
        <polyline
          points="360,66 360,80 392,80"
          fill="none"
          :stroke="mode === 'reg' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'reg' ? 2.1 : 1.1"
        />
        <rect
          x="394"
          y="64"
          width="74"
          height="42"
          rx="5"
          :fill="mode === 'reg' ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
          :stroke="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'reg' ? 1.8 : 1.1"
        />
        <text x="431" y="81" text-anchor="middle" font-size="10" font-weight="700" :fill="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-text-2)'">1b Reg0</text>
        <text x="433" y="97" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">CE/SR</text>
        <polyline points="394,91 402,96 394,101" fill="none" stroke="var(--hw-sig-state)" stroke-width="1.3" />
        <line x1="468" y1="84" x2="518" y2="84" :stroke="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'" :stroke-width="mode === 'reg' ? 2.1 : 1.1" />
        <LogicGateSymbol
          type="MUX2"
          :x="518"
          :y="46"
          :width="42"
          :height="44"
          :stroke="mode === 'comb' || mode === 'reg' || mode === 'lutram' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'comb' || mode === 'reg' ? 1.9 : 1.2"
          :in-labels="['0', '1']"
          :select-label="mode === 'reg' ? 'Q0' : 'F0'"
          :select-below="true"
        />
        <line
          x1="560"
          y1="68"
          x2="636"
          y2="68"
          :stroke="mode === 'comb' || mode === 'lutram' ? 'var(--hw-sig-active)' : mode === 'reg' ? 'var(--hw-sig-state)' : mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode !== 'merge5' ? 2.2 : 1.1"
          :marker-end="mode === 'reg' ? 'url(#tile-arrow-state)' : mode === 'carry' ? 'url(#tile-arrow-ctrl)' : mode !== 'merge5' ? 'url(#tile-arrow-active)' : undefined"
        />

        <!-- LANE 1 BYPASS + REG1 + MUX1 (SECOND FLIP-FLOP FULLY WIRED!) -->
        <line
          x1="238"
          y1="170"
          x2="360"
          y2="170"
          :stroke="mode === 'comb' || mode === 'reg' || mode === 'lutram' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'comb' || mode === 'reg' || mode === 'lutram' ? 2.1 : 1.1"
        />
        <polyline
          points="360,170 360,152 518,152"
          fill="none"
          :stroke="mode === 'comb' || mode === 'lutram' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'comb' || mode === 'lutram' ? 2.2 : 1.1"
        />
        <polyline
          points="360,170 360,180 392,180"
          fill="none"
          :stroke="mode === 'reg' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'reg' ? 2.1 : 1.1"
        />
        <rect
          x="394"
          y="164"
          width="74"
          height="42"
          rx="5"
          :fill="mode === 'reg' ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
          :stroke="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'reg' ? 1.8 : 1.1"
        />
        <text x="431" y="181" text-anchor="middle" font-size="10" font-weight="700" :fill="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-text-2)'">1b Reg1</text>
        <text x="433" y="197" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">CE/SR</text>
        <polyline points="394,191 402,196 394,201" fill="none" stroke="var(--hw-sig-state)" stroke-width="1.3" />
        <line x1="468" y1="184" x2="518" y2="184" :stroke="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'" :stroke-width="mode === 'reg' ? 2.1 : 1.1" />
        <LogicGateSymbol
          type="MUX2"
          :x="518"
          :y="146"
          :width="42"
          :height="44"
          :stroke="mode === 'comb' || mode === 'reg' || mode === 'lutram' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'comb' || mode === 'reg' ? 1.9 : 1.2"
          :in-labels="['0', '1']"
          :select-label="mode === 'reg' ? 'Q1' : 'F1'"
          :select-below="true"
        />
        <line
          x1="560"
          y1="168"
          x2="636"
          y2="168"
          :stroke="mode === 'comb' || mode === 'lutram' ? 'var(--hw-sig-active)' : mode === 'reg' ? 'var(--hw-sig-state)' : mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode !== 'merge5' ? 2.2 : 1.1"
          :marker-end="mode === 'reg' ? 'url(#tile-arrow-state)' : mode === 'carry' ? 'url(#tile-arrow-ctrl)' : mode !== 'merge5' ? 'url(#tile-arrow-active)' : undefined"
        />

        <!-- PAIRED 2-BIT HARDWIRED ALU / CARRY CHAIN (ALU0 -> ALU1) -->
        <rect
          x="138"
          y="220"
          width="468"
          height="70"
          rx="6"
          :fill="mode === 'carry' ? 'var(--vp-c-bg-soft)' : 'var(--vp-c-bg)'"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          stroke-width="1.6"
        />
        <text x="148" y="238" font-size="9.5" font-weight="700" :fill="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'">
          2-Bit Carry:
        </text>

        <!-- Explicit LUT4_0 (P0, G0) and LUT4_1 (P1, G1) tap wires into Carry/XOR in carry mode -->
        <template v-if="mode === 'carry'">
          <polyline
            points="210,100 210,113 248,113 248,248"
            fill="none"
            stroke="var(--hw-sig-active)"
            stroke-width="1.4"
            stroke-dasharray="3 2"
          />
          <polyline
            points="248,229 286,229"
            fill="none"
            stroke="var(--hw-sig-active)"
            stroke-width="1.3"
          />
          <polyline
            points="188,200 188,214 374,214 374,248"
            fill="none"
            stroke="var(--hw-sig-active)"
            stroke-width="1.4"
            stroke-dasharray="3 2"
          />
          <polyline
            points="374,229 412,229"
            fill="none"
            stroke="var(--hw-sig-active)"
            stroke-width="1.3"
          />
          <polyline
            points="198,100 198,117 124,117 124,256 222,256"
            fill="none"
            stroke="var(--hw-sig-a)"
            stroke-width="1.3"
          />
          <polyline
            points="344,214 344,256 352,256"
            fill="none"
            stroke="var(--hw-sig-a)"
            stroke-width="1.3"
          />
        </template>

        <line
          x1="96"
          y1="268"
          x2="222"
          y2="268"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'carry' ? 2.1 : 1.1"
        />
        <LogicGateSymbol
          type="MUX2"
          :x="222"
          :y="246"
          :width="52"
          :height="40"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          :in-labels="['G0', 'CI']"
          label="Cy0"
        />
        <polyline
          points="212,268 212,238 286,238"
          fill="none"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'carry' ? 1.4 : 1"
        />
        <LogicGateSymbol
          type="XOR"
          :x="284"
          :y="224"
          :width="36"
          :height="22"
          :stroke="mode === 'carry' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          label="s0"
        />
        <line
          x1="274"
          y1="266"
          x2="352"
          y2="266"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'carry' ? 2.1 : 1.1"
        />
        <text x="334" y="259" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" :fill="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'">c1</text>
        <polyline
          points="342,266 342,238 412,238"
          fill="none"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'carry' ? 1.4 : 1"
        />
        <LogicGateSymbol
          type="MUX2"
          :x="352"
          :y="246"
          :width="52"
          :height="40"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          :in-labels="['G1', 'c1']"
          label="Cy1"
        />
        <LogicGateSymbol
          type="XOR"
          :x="410"
          :y="224"
          :width="36"
          :height="22"
          :stroke="mode === 'carry' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          label="s1"
        />
        <!-- Sum outputs s0/s1 routed upward into MUX0/MUX1 / F0/F1 in carry mode -->
        <polyline
          v-if="mode === 'carry'"
          points="320,235 330,235 330,40 500,40 500,52 518,52"
          fill="none"
          stroke="var(--hw-sig-carry)"
          stroke-width="1.5"
          stroke-dasharray="3 2"
        />
        <polyline
          v-if="mode === 'carry'"
          points="446,235 486,235 486,152 518,152"
          fill="none"
          stroke="var(--hw-sig-carry)"
          stroke-width="1.5"
          stroke-dasharray="3 2"
        />
        <line
          x1="404"
          y1="266"
          x2="636"
          y2="266"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'carry' ? 2.3 : 1.1"
          :marker-end="mode === 'carry' ? 'url(#tile-arrow-ctrl)' : undefined"
        />
        <text x="538" y="283" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" :fill="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'">
          Dedicated COUT to CLS1
        </text>

        <!-- Right Output Bus -->
        <rect x="640" y="38" width="88" height="238" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.3" />
        <text x="684" y="56" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Outputs</text>
        <text x="684" y="74" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--hw-sig-active)'">
          {{ mode === 'reg' ? 'Q0 (Reg0)' : mode === 'carry' ? 's0 (F0/Q0)' : 'F0 / Q0' }}
        </text>
        <text x="684" y="125" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'">
          F_LUT5
        </text>
        <text x="684" y="172" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--hw-sig-active)'">
          {{ mode === 'reg' ? 'Q1 (Reg1)' : mode === 'carry' ? 's1 (F1/Q1)' : 'F1 / Q1' }}
        </text>
        <text x="684" y="254" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'">
          COUT
        </text>

        <!-- Bottom Full CFU Packaging Strip -->
        <rect x="12" y="302" width="716" height="80" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.3" />
        <text x="26" y="320" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
          Complete Gowin GW2A Logic Tile (CFU) = 4 Sections -> 8 LUT4 + 6 Reg + 6-Bit Carry + MUX2_LUT5..8
        </text>

        <rect x="26" y="330" width="166" height="40" rx="5" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="109" y="346" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">CLS0 (Zoomed Above)</text>
        <text x="109" y="361" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">2 LUT4 + 2 Reg + 2b ALU</text>

        <rect x="200" y="330" width="166" height="40" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="283" y="346" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">CLS1</text>
        <text x="283" y="361" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2 LUT4 + 2 Reg + 2b ALU</text>

        <rect x="374" y="330" width="166" height="40" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="457" y="346" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">CLS2</text>
        <text x="457" y="361" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2 LUT4 + 2 Reg + 2b ALU</text>

        <rect x="548" y="330" width="166" height="40" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="631" y="346" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">CLS3 (Logic Only)</text>
        <text x="631" y="361" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2 LUT4 (no Reg/ALU)</text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Each GW2A Configurable Function Unit (CFU) pairs two LUT4s, two clock-enabled flip-flops (Reg0 and Reg1), two bypass MUXes, and a 2-bit carry/XOR ALU chain inside CLS0–CLS2, plus two combinational LUT4s in CLS3.
    </div>
  </div>
</template>
