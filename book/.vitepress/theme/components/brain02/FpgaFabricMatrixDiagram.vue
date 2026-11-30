<!--
  Purpose: Architectural map of the Gowin GW2A FPGA showing the 2D Configurable Logic Tile grid,
           programmable routing Switch Matrix, hardened Block RAM / DSP / PLL clock blocks, and
           perimeter I/O ring, contrasting intra-tile local routing against inter-tile matrix hops.
  Usage:   Embedded as <FpgaFabricMatrixDiagram /> in Chapter 2 Section 1.3.
  Outputs: Interactive routing-path selector comparing zero-hop intra-tile local wiring against
           programmable switch-matrix routing between distant logic tiles.
-->
<script setup lang="ts">
import { ref } from 'vue'

type RouteMode = 'local' | 'matrix'

const routeMode = ref<RouteMode>('matrix')
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Gowin GW2A FPGA Architecture: Logic Tiles, Switch Matrix &amp; Hardened Blocks</div>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; align-items: center">
      <span class="hw-label" style="margin: 0">Signal Path:</span>
      <button
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: routeMode === 'matrix' }"
        @click="routeMode = 'matrix'"
      >
        Inter-Tile Switch-Matrix Route (Multi-Hop)
      </button>
      <button
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: routeMode === 'local' }"
        @click="routeMode = 'local'"
      >
        Intra-Tile Local Merge (MUX2_LUT5 / Carry)
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the FPGA switch matrix, logic tiles, and I/O ring</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 318"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="FPGA chip architecture with perimeter I/O ring, configurable logic tiles, programmable routing switch matrix, Block RAM, DSP multipliers, and PLL clock spine"
      >
        <defs>
          <marker id="fpga-arr-red" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
          <marker id="fpga-arr-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-green)" />
          </marker>
        </defs>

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
        <rect x="40" y="50" width="74" height="104" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-purple)" stroke-width="1.4" />
        <text x="77" y="92" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-purple)">Block RAM</text>
        <text x="77" y="108" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">SRAM Arrays</text>
        <text x="77" y="122" text-anchor="middle" font-size="8" fill="var(--vp-c-text-3)">(Kilobit Mem)</text>

        <rect x="40" y="166" width="74" height="102" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-cyan)" stroke-width="1.4" />
        <text x="77" y="206" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-cyan)">18x18 Mult</text>
        <text x="77" y="222" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Multipliers</text>
        <text x="77" y="236" text-anchor="middle" font-size="8" fill="var(--vp-c-text-3)">(Arithmetic)</text>

        <!-- Routing Channels (Horizontal & Vertical Tracks) -->
        <line x1="126" y1="158" x2="508" y2="158" stroke="var(--vp-c-divider)" stroke-width="5" />
        <line x1="258" y1="50" x2="258" y2="268" stroke="var(--vp-c-divider)" stroke-width="5" />
        <line x1="388" y1="50" x2="388" y2="268" stroke="var(--vp-c-divider)" stroke-width="5" />

        <!-- Logic Tile Grid (2 rows x 3 cols) -->
        <rect
          x="134"
          y="52"
          width="106"
          height="86"
          rx="6"
          :fill="routeMode === 'matrix' ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="routeMode === 'matrix' ? 'var(--hw-amber)' : 'var(--vp-c-brand-1)'"
          :stroke-width="routeMode === 'matrix' ? 1.8 : 1.2"
        />
        <text x="187" y="70" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-brand-1)">Logic Tile (0,1)</text>
        <text x="187" y="88" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">LUT4 + MUX2</text>
        <text x="187" y="104" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Carry + Reg</text>

        <rect x="274" y="52" width="98" height="86" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="323" y="70" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">Logic Tile (1,1)</text>
        <text x="323" y="90" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">LUT4 + Carry</text>
        <text x="323" y="106" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">1-Bit Registers</text>

        <rect x="404" y="52" width="100" height="86" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="454" y="70" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">Logic Tile (2,1)</text>
        <text x="454" y="90" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">LUT4 + Carry</text>
        <text x="454" y="106" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">1-Bit Registers</text>

        <rect x="134" y="178" width="106" height="86" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="187" y="196" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">Logic Tile (0,0)</text>
        <text x="187" y="216" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">LUT4 + Carry</text>
        <text x="187" y="232" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">1-Bit Registers</text>

        <rect x="274" y="178" width="98" height="86" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="323" y="196" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">Logic Tile (1,0)</text>
        <text x="323" y="216" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">LUT4 + Carry</text>
        <text x="323" y="232" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">1-Bit Registers</text>

        <rect
          x="404"
          y="178"
          width="100"
          height="86"
          rx="6"
          :fill="routeMode === 'matrix' ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
          :stroke="routeMode === 'matrix' ? 'var(--hw-amber)' : 'var(--vp-c-divider)'"
          :stroke-width="routeMode === 'matrix' ? 1.8 : 1"
        />
        <text x="454" y="196" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">Logic Tile (2,0)</text>
        <text x="454" y="216" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">LUT4 + Carry</text>
        <text x="454" y="232" text-anchor="middle" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">1-Bit Registers</text>

        <!-- Programmable Switch Matrix Boxes at Channel Intersections -->
        <rect
          x="240"
          y="141"
          width="36"
          height="34"
          rx="5"
          fill="var(--vp-c-bg)"
          :stroke="routeMode === 'matrix' ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          :stroke-width="routeMode === 'matrix' ? 2 : 1.3"
        />
        <text x="258" y="162" text-anchor="middle" font-size="9" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="routeMode === 'matrix' ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">SM</text>

        <rect
          x="370"
          y="141"
          width="36"
          height="34"
          rx="5"
          fill="var(--vp-c-bg)"
          :stroke="routeMode === 'matrix' ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          :stroke-width="routeMode === 'matrix' ? 2 : 1.3"
        />
        <text x="388" y="162" text-anchor="middle" font-size="9" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="routeMode === 'matrix' ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">SM</text>

        <!-- Active Signal Path Overlay -->
        <path
          v-if="routeMode === 'matrix'"
          d="M 240 120 L 258 120 L 258 141 M 276 158 L 370 158 M 388 175 L 388 210 L 401 210"
          fill="none"
          stroke="var(--hw-amber)"
          stroke-width="2.4"
          marker-end="url(#fpga-arr-red)"
        />
        <path
          v-else
          d="M 152 120 L 220 120"
          fill="none"
          stroke="var(--hw-green)"
          stroke-width="2.6"
          marker-end="url(#fpga-arr-green)"
        />

        <!-- Zoomed Single Logic Tile Legend Panel (Right) -->
        <rect x="520" y="50" width="180" height="218" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-brand-1)" stroke-width="1.5" />
        <text x="610" y="70" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-brand-1)">
          Inside Each Logic Tile
        </text>
        <rect x="532" y="80" width="156" height="40" rx="5" fill="var(--vp-c-bg)" stroke="var(--hw-green)" stroke-width="1.2" />
        <text x="610" y="96" text-anchor="middle" font-size="9" font-weight="700" fill="var(--vp-c-text-1)">2 x LUT4 + MUX2_LUT5</text>
        <text x="610" y="111" text-anchor="middle" font-size="8" font-family="var(--vp-font-family-mono)" fill="var(--hw-green)">5..8-input local merge</text>

        <rect x="532" y="128" width="156" height="38" rx="5" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="610" y="144" text-anchor="middle" font-size="9" font-weight="700" fill="var(--vp-c-text-1)">Hardwired Carry Slice</text>
        <text x="610" y="158" text-anchor="middle" font-size="8" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Direct intra-tile carry wire</text>

        <rect x="532" y="174" width="156" height="38" rx="5" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" />
        <text x="610" y="190" text-anchor="middle" font-size="9" font-weight="700" fill="var(--vp-c-text-1)">Clocked 1-Bit Registers</text>
        <text x="610" y="204" text-anchor="middle" font-size="8" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Sequential 1-bit storage</text>

        <text x="610" y="232" text-anchor="middle" font-size="8.5" font-weight="700" fill="var(--hw-amber)">
          SM = Programmable Switch Matrix
        </text>
        <text x="610" y="248" text-anchor="middle" font-size="8" font-family="var(--vp-font-family-mono)" :fill="routeMode === 'matrix' ? 'var(--hw-amber)' : 'var(--hw-green)'">
          {{ routeMode === 'matrix' ? 'Route: 2 SM hops + track RC' : 'Route: 0 SM hops (intra-tile)' }}
        </text>
      </svg>
    </div>

    <div style="margin-top: 8px; font-size: 12.5px; color: var(--vp-c-text-2)">
      <span v-if="routeMode === 'matrix'">
        Moving signals between distant tiles crosses programmable SRAM pass-transistors inside each <strong>Switch Matrix (SM)</strong> box, adding multi-nanosecond interconnect delay.
      </span>
      <span v-else>
        Pairing neighboring <code>LUT4</code> cells through dedicated intra-tile wires (<code>MUX2_LUT5..8</code> or direct intra-tile carry wires) avoids slow switch-matrix hops completely.
      </span>
    </div>
  </div>
</template>
