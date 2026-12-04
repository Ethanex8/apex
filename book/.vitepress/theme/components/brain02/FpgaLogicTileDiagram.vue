<!--
  Purpose: Interactive Gowin GW2A Configurable Logic Tile (CFU = CLS0..CLS3) schematic showing
           how LUT4 cells, intra-tile MUX2_LUT5..8 merges, hardwired carry logic, optional
           1-bit storage registers, and SRAM-controlled bypass multiplexers cooperate inside one tile.
  Usage:   Embedded as <FpgaLogicTileDiagram /> in Chapter 2 Section 2.
  Outputs: Mode buttons, mobile-first status strip, zoomed CLS0 schematic + 4-CLS CFU map.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

type TileMode = 'comb' | 'reg' | 'merge5' | 'carry'

interface ModeSpec {
  id: TileMode
  label: string
  pathSummary: string
  configSummary: string
}

const MODES: ModeSpec[] = [
  {
    id: 'comb',
    label: '4-In Combinational',
    pathSummary: 'LUT4_0 → Bypass MUX (sel=0) → Output F0',
    configSummary: '1 LUT4 active · 0 registers · 0 switch-matrix hops',
  },
  {
    id: 'reg',
    label: 'Registered Output',
    pathSummary: 'LUT4_0 → 1-bit Reg0 (rising clk) → Bypass MUX (sel=1) → Q0',
    configSummary: '1 LUT4 + 1 register paired locally · 0 switch-matrix hops',
  },
  {
    id: 'merge5',
    label: '5-In Merge (MUX2_LUT5)',
    pathSummary: 'LUT4_0 + LUT4_1 → intra-CLS MUX2_LUT5 (sel=I4) → F_LUT5',
    configSummary: '2 LUT4s + MUX2_LUT5 combined inside CLS0 · 0 SM hops',
  },
  {
    id: 'carry',
    label: 'Carry-Chain Slice',
    pathSummary: 'CIN → Hardwired Carry MUX → COUT',
    configSummary: 'LUT4_0 feeds Carry MUX · dedicated metal spine to next CLS',
  },
]

const mode = ref<TileMode>('comb')
const activeSpec = computed<ModeSpec>(() => MODES.find((m) => m.id === mode.value) ?? MODES[0])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Gowin GW2A Configurable Logic Tile (CFU &amp; Zoomed CLS0 Slice)</div>
    </div>
    <div class="hw-widget-subtitle">
      Switch operating modes to see configuration SRAM bits rewire LUT4s, MUX2_LUT5, carry logic, and 1-bit registers inside one tile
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

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the zoomed CLS0 logic section and 4-CLS CFU packaging</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 344"
        class="hw-svg-diagram"
        style="min-width: 600px"
        role="img"
        aria-label="Zoomed Gowin Configurable Logic Section CLS0 showing two LUT4 cells, MUX2_LUT5 merge, hardwired carry slice, two 1-bit registers, bypass MUXes, and 4-CLS CFU tile summary"
      >
        <HwSvgDefs prefix="tile" />

        <!-- Outer Zoomed CLS0 Frame -->
        <rect x="112" y="10" width="510" height="238" rx="9" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="126" y="28" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">
          Zoomed Section: CLS0 (One of Four Sections Inside a Tile)
        </text>
        <text x="608" y="28" text-anchor="end" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          2 LUT4 + 2 Reg + Carry
        </text>

        <!-- Left Local Input Crossbar -->
        <rect x="14" y="42" width="80" height="178" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.3" />
        <text x="54" y="62" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Input Mux</text>
        <text x="54" y="76" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Local Bus</text>
        <text x="54" y="102" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">A0..D0</text>
        <text x="54" y="132" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">I4 (sel)</text>
        <text x="54" y="164" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">A1..D1</text>
        <text x="54" y="202" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-carry)">CIN (in)</text>

        <!-- Input Wires into CLS0 -->
        <line
          x1="94"
          y1="74"
          x2="136"
          y2="74"
          stroke="var(--hw-sig-a)"
          stroke-width="2"
          marker-end="url(#tile-arrow-a)"
        />
        <line
          x1="94"
          y1="158"
          x2="136"
          y2="158"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'merge5' ? 2 : 1.3"
          :marker-end="mode === 'merge5' ? 'url(#tile-arrow-a)' : 'url(#tile-arrow-muted)'"
        />

        <!-- Top Lane: LUT4_0 -->
        <rect
          x="140"
          y="48"
          width="104"
          height="52"
          rx="6"
          fill="var(--vp-c-bg-soft)"
          stroke="var(--hw-sig-active)"
          stroke-width="1.8"
        />
        <text x="192" y="70" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">LUT4_0</text>
        <text x="192" y="88" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">16b SRAM</text>

        <!-- Bottom Lane: LUT4_1 -->
        <rect
          x="140"
          y="130"
          width="104"
          height="52"
          rx="6"
          :fill="mode === 'merge5' ? 'var(--vp-c-bg-soft)' : 'var(--vp-c-bg)'"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'merge5' ? 1.8 : 1.2"
        />
        <text x="192" y="152" text-anchor="middle" font-size="11" font-weight="700" :fill="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'">
          LUT4_1
        </text>
        <text x="192" y="170" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">16b SRAM</text>

        <!-- Intra-Tile MUX2_LUT5 (between LUT4_0 and LUT4_1) -->
        <polyline
          points="244,74 268,74 268,108 292,108"
          fill="none"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'merge5' ? 2.2 : 1.1"
        />
        <polyline
          points="244,156 268,156 268,128 292,128"
          fill="none"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'merge5' ? 2.2 : 1.1"
        />
        <!-- I4 select wire routed cleanly below LUT4_1 up into bottom of MUX2_LUT5 -->
        <polyline
          points="94,128 126,128 126,189 313,189 313,136"
          fill="none"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'merge5' ? 1.6 : 1"
          stroke-dasharray="3 2"
        />
        <LogicGateSymbol
          type="MUX2"
          :x="292"
          :y="98"
          :width="42"
          :height="40"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'merge5' ? 1.9 : 1.2"
          label="LUT5"
        />
        <text x="322" y="150" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="mode === 'merge5' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'">
          I4
        </text>
        <!-- LUT5 output to output bus -->
        <line
          x1="334"
          y1="118"
          x2="634"
          y2="118"
          :stroke="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'merge5' ? 2.3 : 1"
          :marker-end="mode === 'merge5' ? 'url(#tile-arrow-active)' : undefined"
        />

        <!-- Top Bypass + Reg0 Path (for comb and reg modes) -->
        <line
          x1="244"
          y1="74"
          x2="364"
          y2="74"
          :stroke="mode === 'comb' || mode === 'reg' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'comb' || mode === 'reg' ? 2.3 : 1.1"
        />
        <polyline
          points="364,74 364,58 510,58"
          fill="none"
          :stroke="mode === 'comb' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'comb' ? 2.3 : 1.1"
        />
        <polyline
          points="364,74 364,86 384,86"
          fill="none"
          :stroke="mode === 'reg' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'reg' ? 2.2 : 1.1"
        />

        <!-- 1-Bit Register Reg0 -->
        <rect
          x="386"
          y="70"
          width="66"
          height="42"
          rx="5"
          :fill="mode === 'reg' ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
          :stroke="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'reg' ? 1.8 : 1.1"
        />
        <text x="419" y="88" text-anchor="middle" font-size="10" font-weight="700" :fill="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-text-2)'">
          1b Reg0
        </text>
        <text x="421" y="103" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          clk
        </text>
        <polyline points="386,98 394,103 386,108" fill="none" stroke="var(--hw-sig-state)" stroke-width="1.3" />
        <line x1="452" y1="90" x2="510" y2="90" :stroke="mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'" :stroke-width="mode === 'reg' ? 2.2 : 1.1" />

        <!-- Output Bypass MUX2 -->
        <LogicGateSymbol
          type="MUX2"
          :x="510"
          :y="50"
          :width="42"
          :height="48"
          :stroke="mode === 'comb' || mode === 'reg' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'comb' || mode === 'reg' ? 1.9 : 1.2"
          :in-labels="['0', '1']"
          :select-wire="true"
          :select-label="mode === 'reg' ? 'SRAM=1' : mode === 'comb' ? 'SRAM=0' : 'Bypass'"
        />
        <line
          x1="552"
          y1="74"
          x2="634"
          y2="74"
          :stroke="mode === 'comb' ? 'var(--hw-sig-active)' : mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'comb' || mode === 'reg' ? 2.3 : 1.1"
          :marker-end="mode === 'comb' ? 'url(#tile-arrow-active)' : mode === 'reg' ? 'url(#tile-arrow-state)' : undefined"
        />

        <!-- Hardwired Carry Spine Row (y=196..238) -->
        <rect
          x="140"
          y="196"
          width="464"
          height="42"
          rx="6"
          :fill="mode === 'carry' ? 'var(--vp-c-bg-soft)' : 'var(--vp-c-bg)'"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'carry' ? 1.8 : 1.1"
        />
        <text x="152" y="220" font-size="9.5" font-weight="700" :fill="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'">
          Carry Spine:
        </text>
        <!-- LUT4_0 carry wire routed cleanly at x=254 clear of LUT4_1 and label -->
        <polyline
          points="244,86 254,86 254,208 290,208"
          fill="none"
          :stroke="mode === 'carry' ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'carry' ? 1.8 : 1"
        />
        <polyline
          points="94,202 118,202 118,225 290,225"
          fill="none"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'carry' ? 2.1 : 1.1"
        />
        <LogicGateSymbol
          type="MUX2"
          :x="290"
          :y="200"
          :width="44"
          :height="34"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'carry' ? 1.8 : 1.1"
          :in-labels="['0', '1']"
          label="Cy"
        />
        <line
          x1="334"
          y1="217"
          x2="634"
          y2="217"
          :stroke="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'carry' ? 2.3 : 1.1"
          :marker-end="mode === 'carry' ? 'url(#tile-arrow-ctrl)' : undefined"
        />
        <text x="488" y="211" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" :fill="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'">
          Dedicated metal to next CLS (COUT)
        </text>

        <!-- Right Output Bus -->
        <rect x="638" y="42" width="88" height="196" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.3" />
        <text x="682" y="62" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Outputs</text>
        <text x="682" y="80" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="mode === 'comb' ? 'var(--hw-sig-active)' : mode === 'reg' ? 'var(--hw-sig-state)' : 'var(--vp-c-text-2)'">
          {{ mode === 'reg' ? 'Q0 (Reg)' : 'F0 / Q0' }}
        </text>
        <text x="682" y="122" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="mode === 'merge5' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'">
          F_LUT5
        </text>
        <text x="682" y="164" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          F1 / Q1
        </text>
        <text x="682" y="220" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="mode === 'carry' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'">
          COUT
        </text>

        <!-- Bottom Full CFU Packaging Strip (4 Sections: CLS0..CLS3) -->
        <rect x="14" y="258" width="712" height="76" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.3" />
        <text x="26" y="276" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
          Complete Gowin GW2A Logic Tile (CFU) = 4 Sections → 8 LUT4 + 6 Reg + Carry + MUX2_LUT5..8
        </text>

        <rect x="26" y="286" width="166" height="38" rx="5" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="109" y="302" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">CLS0 (Zoomed Above)</text>
        <text x="109" y="316" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">2 LUT4 + 2 Reg + Cy</text>

        <rect x="200" y="286" width="166" height="38" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="283" y="302" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">CLS1</text>
        <text x="283" y="316" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2 LUT4 + 2 Reg + Cy</text>

        <rect x="374" y="286" width="166" height="38" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="457" y="302" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">CLS2</text>
        <text x="457" y="316" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2 LUT4 + 2 Reg + Cy</text>

        <rect x="548" y="286" width="166" height="38" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="631" y="302" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">CLS3 (Logic Only)</text>
        <text x="631" y="316" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">2 LUT4 (no Reg)</text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Each GW2A Configurable Function Unit (CFU) packs eight LUT4s and six optional 1-bit storage registers into four slices (CLS0–CLS3), pairing local LUT merges and carry logic with zero switch-matrix overhead.
    </div>
  </div>
</template>
