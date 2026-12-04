<!--
  Purpose: Whole-chip architectural map of the Gowin GW2A-LV18 FPGA showing the 2,592-tile
           Configurable Logic Tile (CFU) grid, Switch Matrices (SM), Connection Boxes (CB),
           46 Block SRAMs (103.5 KB), 48 hardened 18x18 DSP multipliers, 4 PLLs + global clock
           spine, and 8 perimeter I/O banks.
  Usage:   Embedded as <FpgaFabricMatrixDiagram /> in Chapter 2 Section 2.
  Outputs: Route selector, mobile-first status strip, verified GW2A-LV18 counts, and >=9.5pt SVG.
-->
<script setup lang="ts">
import { ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

type RouteMode = 'local' | 'matrix'

const routeMode = ref<RouteMode>('matrix')
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Gowin GW2A-LV18 Whole-Chip Floorplan &amp; Hardened Silicon</div>
    </div>
    <div class="hw-widget-subtitle">
      Compare an inter-tile switch-matrix route against a direct intra-tile local merge across the chip floorplan
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Signal Path:</span>
      <button
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: routeMode === 'matrix' }"
        @click="routeMode = 'matrix'"
      >
        Inter-Tile Switch-Matrix Route
      </button>
      <button
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: routeMode === 'local' }"
        @click="routeMode = 'local'"
      >
        Intra-Tile Local Merge
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span :style="{ color: routeMode === 'matrix' ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-a)', fontWeight: 700 }">
        {{ routeMode === 'matrix' ? 'Route: 2 Switch-Matrix (SM) hops + Connection Box (CB) taps' : 'Route: 0 SM hops (intra-tile MUX2 / carry spine)' }}
      </span>
      <span style="color: var(--vp-c-text-2)">20,736 LUT4 · 15,552 DFF · 103.5 KB BSRAM · 48 DSP</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the GW2A-LV18 floorplan, BSRAM, DSP, PLLs, and I/O ring</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 330"
        class="hw-svg-diagram"
        style="min-width: 590px"
        role="img"
        aria-label="Gowin GW2A-LV18 FPGA chip floorplan showing 8 perimeter I/O banks, 4 PLLs and global clock spine, 46 Block SRAMs, 48 18x18 DSP multipliers, 2592 logic tiles, connection boxes, and switch matrices"
      >
        <HwSvgDefs prefix="fpga" />

        <!-- Perimeter I/O Ring (8 Banks) -->
        <rect x="10" y="10" width="720" height="310" rx="10" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.5" />
        <text x="370" y="28" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-2)">
          8 Perimeter Programmable I/O Banks (1.2 V–3.3 V Pin Buffers &amp; Pad Registers)
        </text>
        <text x="370" y="310" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-state)">
          4× PLL + Low-Skew Global Clock Spine (Shared Simultaneous clk to All 15,552 DFFs)
        </text>

        <!-- Inner Silicon Die Core -->
        <rect x="28" y="38" width="684" height="252" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Hardened Block RAM & Multiplier Columns on Left -->
        <rect x="38" y="50" width="90" height="106" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-b)" stroke-width="1.4" />
        <text x="83" y="88" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-b)">46× BSRAM</text>
        <text x="83" y="105" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">18 Kb each</text>
        <text x="83" y="121" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">103.5 KB</text>

        <rect x="38" y="168" width="90" height="106" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-state)" stroke-width="1.4" />
        <text x="83" y="206" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-state)">48× DSP</text>
        <text x="83" y="223" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">18×18 Mult</text>
        <text x="83" y="239" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">Hardened</text>

        <!-- Routing Channels -->
        <line x1="138" y1="162" x2="508" y2="162" stroke="var(--vp-c-divider)" stroke-width="5" />
        <line x1="262" y1="50" x2="262" y2="274" stroke="var(--vp-c-divider)" stroke-width="5" />
        <line x1="390" y1="50" x2="390" y2="274" stroke="var(--vp-c-divider)" stroke-width="5" />

        <!-- Uniform Configurable Logic Tile Grid (2 rows x 3 cols) -->
        <g
          v-for="tile in [
            { x: 142, y: 52, w: 102, label: '(0,1)', hi: true },
            { x: 278, y: 52, w: 96, label: '(1,1)', hi: false },
            { x: 406, y: 52, w: 98, label: '(2,1)', hi: false },
            { x: 142, y: 182, w: 102, label: '(0,0)', hi: false },
            { x: 278, y: 182, w: 96, label: '(1,0)', hi: false },
            { x: 406, y: 182, w: 98, label: '(2,0)', hi: true },
          ]"
          :key="tile.label"
        >
          <rect
            :x="tile.x"
            :y="tile.y"
            :width="tile.w"
            height="90"
            rx="6"
            :fill="routeMode === 'matrix' && tile.hi ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
            :stroke="routeMode === 'matrix' && tile.hi ? 'var(--hw-sig-ctrl)' : routeMode === 'local' && tile.label === '(0,1)' ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
            :stroke-width="routeMode === 'matrix' && tile.hi ? 1.8 : routeMode === 'local' && tile.label === '(0,1)' ? 1.8 : 1"
          />
          <text
            :x="tile.x + tile.w / 2"
            :y="tile.y + 19"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            :fill="tile.hi ? 'var(--vp-c-text-1)' : 'var(--vp-c-text-2)'"
          >
            Tile {{ tile.label }}
          </text>
          <text
            :x="tile.x + tile.w / 2"
            :y="tile.y + 42"
            text-anchor="middle"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-2)"
          >
            8× LUT4 + Cy
          </text>
          <text
            :x="tile.x + tile.w / 2"
            :y="tile.y + 60"
            text-anchor="middle"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-2)"
          >
            6× 1-Bit Reg
          </text>
        </g>

        <!-- Connection Box (CB) Tap Markers -->
        <rect x="234" y="114" width="22" height="14" rx="3" fill="var(--vp-c-bg)" stroke="var(--vp-c-text-3)" />
        <text x="245" y="124" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">CB</text>
        <rect x="394" y="206" width="22" height="14" rx="3" fill="var(--vp-c-bg)" stroke="var(--vp-c-text-3)" />
        <text x="405" y="216" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">CB</text>

        <!-- Programmable Switch Matrix Junctions -->
        <rect
          x="244"
          y="145"
          width="36"
          height="34"
          rx="5"
          fill="var(--vp-c-bg)"
          :stroke="routeMode === 'matrix' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          :stroke-width="routeMode === 'matrix' ? 2 : 1.3"
        />
        <text x="262" y="166" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="routeMode === 'matrix' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">SM</text>

        <rect
          x="372"
          y="145"
          width="36"
          height="34"
          rx="5"
          fill="var(--vp-c-bg)"
          :stroke="routeMode === 'matrix' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          :stroke-width="routeMode === 'matrix' ? 2 : 1.3"
        />
        <text x="390" y="166" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="routeMode === 'matrix' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">SM</text>

        <!-- Active Signal Path Overlay -->
        <path
          v-if="routeMode === 'matrix'"
          d="M 256 121 L 262 121 L 262 145 M 280 162 L 372 162 M 390 179 L 390 213 L 394 213"
          fill="none"
          stroke="var(--hw-sig-ctrl)"
          stroke-width="2.4"
          marker-end="url(#fpga-arrow-ctrl)"
        />
        <path
          v-else
          d="M 156 124 L 228 124"
          fill="none"
          stroke="var(--hw-sig-a)"
          stroke-width="2.6"
          marker-end="url(#fpga-arrow-a)"
        />

        <!-- Zoomed Single Logic Tile Summary Panel (Right) -->
        <rect x="516" y="50" width="186" height="224" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-active)" stroke-width="1.5" />
        <text x="609" y="70" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">
          GW2A-LV18 Totals
        </text>
        <rect x="526" y="80" width="166" height="44" rx="5" fill="var(--vp-c-bg)" stroke="var(--hw-sig-a)" stroke-width="1.2" />
        <text x="609" y="98" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">2,592 Logic Tiles (CFU)</text>
        <text x="609" y="114" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">20,736 LUT4 · 15,552 Reg</text>

        <rect x="526" y="132" width="166" height="42" rx="5" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="609" y="150" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">Hardened Memory &amp; DSP</text>
        <text x="609" y="166" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">103.5 KB BSRAM · 48 Mult</text>

        <rect x="526" y="182" width="166" height="42" rx="5" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="609" y="200" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">Clocking &amp; I/O Ring</text>
        <text x="609" y="216" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">4 PLLs · 8 I/O Banks</text>

        <text x="609" y="244" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-ctrl)">
          CB = Connection Box
        </text>
        <text x="609" y="260" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-ctrl)">
          SM = Switch Matrix
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      The GW2A-LV18 surrounds 2,592 programmable logic tiles with hardened Block SRAM, 18×18 DSP multipliers, global PLL clock spines, and 8 perimeter I/O banks inside one routing fabric.
    </div>
  </div>
</template>
