<!--
  Purpose: Architectural map of the Gowin GW2A FPGA showing the 2D Configurable Logic Tile grid,
           programmable routing Switch Matrix, hardened Block RAM / DSP / clock blocks, and
           perimeter I/O ring, contrasting intra-tile local routing against inter-tile matrix hops.
  Usage:   Embedded as <FpgaFabricMatrixDiagram /> in Chapter 2 Section 1.
  Outputs: Route selector, mobile-first status strip, uniform tile labels, and >=9.5pt SVG schematic.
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
      <div class="hw-widget-title">Gowin GW2A FPGA Architecture (Tiles, Switch Matrix &amp; Hardened Blocks)</div>
    </div>
    <div class="hw-widget-subtitle">
      Compare an inter-tile switch-matrix route against a direct intra-tile local merge inside one Logic Tile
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
        {{ routeMode === 'matrix' ? 'Route: 2 Switch-Matrix (SM) hops + track RC' : 'Route: 0 SM hops (intra-tile MUX2 / carry)' }}
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the FPGA switch matrix, logic tiles, and I/O ring</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 318"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="FPGA chip architecture with perimeter I/O ring, uniform configurable logic tiles, switch matrix, Block RAM, multipliers, and clock spine"
      >
        <HwSvgDefs prefix="fpga" />

        <!-- Perimeter I/O Ring -->
        <rect x="10" y="10" width="720" height="298" rx="10" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.5" />
        <text x="370" y="28" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-2)">
          Perimeter Programmable I/O Banks (Board Pin Buffers)
        </text>
        <text x="370" y="298" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">
          Perimeter Programmable I/O Banks + Global Clock-Synthesis Spine
        </text>

        <!-- Inner Silicon Die Core -->
        <rect x="28" y="38" width="684" height="242" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Hardened Block RAM & Multiplier Columns on Left -->
        <rect x="40" y="50" width="80" height="104" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-b)" stroke-width="1.4" />
        <text x="80" y="92" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-b)">Block RAM</text>
        <text x="80" y="109" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Kilobit Mem</text>

        <rect x="40" y="166" width="80" height="102" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-state)" stroke-width="1.4" />
        <text x="80" y="208" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-state)">18×18 Mult</text>
        <text x="80" y="225" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Hardened Mult</text>

        <!-- Routing Channels -->
        <line x1="132" y1="158" x2="508" y2="158" stroke="var(--vp-c-divider)" stroke-width="5" />
        <line x1="258" y1="50" x2="258" y2="268" stroke="var(--vp-c-divider)" stroke-width="5" />
        <line x1="388" y1="50" x2="388" y2="268" stroke="var(--vp-c-divider)" stroke-width="5" />

        <!-- Uniform Configurable Logic Tile Grid (2 rows x 3 cols) -->
        <g
          v-for="tile in [
            { x: 136, y: 52, w: 104, label: '(0,1)', hi: true },
            { x: 274, y: 52, w: 98, label: '(1,1)', hi: false },
            { x: 404, y: 52, w: 100, label: '(2,1)', hi: false },
            { x: 136, y: 178, w: 104, label: '(0,0)', hi: false },
            { x: 274, y: 178, w: 98, label: '(1,0)', hi: false },
            { x: 404, y: 178, w: 100, label: '(2,0)', hi: true },
          ]"
          :key="tile.label"
        >
          <rect
            :x="tile.x"
            :y="tile.y"
            :width="tile.w"
            height="86"
            rx="6"
            :fill="routeMode === 'matrix' && tile.hi ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
            :stroke="routeMode === 'matrix' && tile.hi ? 'var(--hw-sig-ctrl)' : routeMode === 'local' && tile.label === '(0,1)' ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
            :stroke-width="routeMode === 'matrix' && tile.hi ? 1.8 : routeMode === 'local' && tile.label === '(0,1)' ? 1.8 : 1"
          />
          <text
            :x="tile.x + tile.w / 2"
            :y="tile.y + 18"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            :fill="tile.hi ? 'var(--vp-c-text-1)' : 'var(--vp-c-text-2)'"
          >
            Tile {{ tile.label }}
          </text>
          <text
            :x="tile.x + tile.w / 2"
            :y="tile.y + 40"
            text-anchor="middle"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-2)"
          >
            LUT4 + Carry
          </text>
          <text
            :x="tile.x + tile.w / 2"
            :y="tile.y + 58"
            text-anchor="middle"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-2)"
          >
            1-Bit Reg
          </text>
        </g>

        <!-- Programmable Switch Matrix Junctions -->
        <rect
          x="240"
          y="141"
          width="36"
          height="34"
          rx="5"
          fill="var(--vp-c-bg)"
          :stroke="routeMode === 'matrix' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          :stroke-width="routeMode === 'matrix' ? 2 : 1.3"
        />
        <text x="258" y="162" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="routeMode === 'matrix' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">SM</text>

        <rect
          x="370"
          y="141"
          width="36"
          height="34"
          rx="5"
          fill="var(--vp-c-bg)"
          :stroke="routeMode === 'matrix' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          :stroke-width="routeMode === 'matrix' ? 2 : 1.3"
        />
        <text x="388" y="162" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="routeMode === 'matrix' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">SM</text>

        <!-- Active Signal Path Overlay -->
        <path
          v-if="routeMode === 'matrix'"
          d="M 240 120 L 258 120 L 258 141 M 276 158 L 370 158 M 388 175 L 388 210 L 401 210"
          fill="none"
          stroke="var(--hw-sig-ctrl)"
          stroke-width="2.4"
          marker-end="url(#fpga-arrow-ctrl)"
        />
        <path
          v-else
          d="M 152 122 L 222 122"
          fill="none"
          stroke="var(--hw-sig-a)"
          stroke-width="2.6"
          marker-end="url(#fpga-arrow-a)"
        />

        <!-- Zoomed Single Logic Tile Legend Panel (Right) -->
        <rect x="516" y="50" width="186" height="218" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-active)" stroke-width="1.5" />
        <text x="609" y="70" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">
          Inside Each Logic Tile
        </text>
        <rect x="526" y="80" width="166" height="44" rx="5" fill="var(--vp-c-bg)" stroke="var(--hw-sig-a)" stroke-width="1.2" />
        <text x="609" y="98" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">LUT4 + MUX2_LUT5..8</text>
        <text x="609" y="114" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">5..8-in local merge</text>

        <rect x="526" y="132" width="166" height="42" rx="5" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="609" y="150" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">Hardwired Carry Slice</text>
        <text x="609" y="166" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Intra-tile carry wire</text>

        <rect x="526" y="182" width="166" height="42" rx="5" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="609" y="200" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">Clocked 1-Bit Reg</text>
        <text x="609" y="216" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Sequential 1-bit cell</text>

        <text x="609" y="246" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-ctrl)">
          SM = Switch Matrix
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      <span v-if="routeMode === 'matrix'">
        Moving signals between distant tiles crosses programmable SRAM switches inside each Switch Matrix (SM), adding roughly 0.3–0.6 ns per hop (multi-nanosecond across long routes).
      </span>
      <span v-else>
        Pairing neighboring LUT4 cells through dedicated intra-tile wires (MUX2_LUT5..8 or direct carry wiring) avoids slow switch-matrix hops completely.
      </span>
    </div>
  </div>
</template>
