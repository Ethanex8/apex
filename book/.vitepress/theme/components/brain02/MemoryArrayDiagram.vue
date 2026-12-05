<!--
  Purpose: Interactive addressable SRAM memory array schematic showing a row address decoder driving
           wordlines across 6T bitcell rows, column sense/write circuitry, and single-port (1RW)
           vs. dual-port (2R1W duplicated bank) multi-port tradeoffs.
  Usage:   Embedded as <MemoryArrayDiagram /> in Chapter 1 Section 3.
  Outputs: Row address & port-mode selectors, active wordline/bitcell highlighting, and SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

type PortMode = '1rw' | '2r1w'

const mode = ref<PortMode>('1rw')
const rowAddr = ref<number>(2)

const WORDS = ['0xA5', '0x3C', '0xF1', '0x09'] as const
const activeWord = computed(() => WORDS[rowAddr.value] ?? WORDS[0])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Addressable Memory Array and Multi-Port Scaling</div>
    </div>
    <div class="hw-widget-subtitle">
      Select a row address and port mode to trace how a k-to-2^k decoder activates one wordline across shared bitline columns
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Architecture:</span>
      <button type="button" class="hw-btn hw-mono" :class="{ active: mode === '1rw' }" @click="mode = '1rw'">
        Single-Port SRAM (1RW)
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: mode === '2r1w' }" @click="mode = '2r1w'">
        Duplicated 2R1W Register Bank
      </button>

      <span class="hw-label" style="margin: 0 0 0 8px">Row Addr:</span>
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

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-ctrl); font-weight: 700">
        WL[{{ rowAddr }}] = 1 (rows {{ [0, 1, 2, 3].filter((r) => r !== rowAddr).join(',') }} = 0)
      </span>
      <span style="color: var(--hw-sig-active); font-weight: 700">
        {{ mode === '1rw' ? `Data Out = ${activeWord}` : `Port A (addrA=${rowAddr}): ${activeWord} · Port B (addrB=${(rowAddr + 1) % 4}): ${WORDS[(rowAddr + 1) % 4]}` }}
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the row decoder, 4x4 6T SRAM matrix, and column drivers</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 256"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="Addressable 4-row SRAM memory array with 2-to-4 row address decoder, horizontal wordlines, 6T bitcell grid, and sense amplifier column drivers"
      >
        <HwSvgDefs prefix="marr" />
        <rect x="8" y="8" width="724" height="240" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Left Address Input & Row Decoder -->
        <text x="48" y="108" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          addr[1:0]
        </text>
        <text x="48" y="124" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          = {{ rowAddr.toString(2).padStart(2, '0') }}
        </text>
        <line x1="82" y1="115" x2="108" y2="115" stroke="var(--hw-sig-ctrl)" stroke-width="2" marker-end="url(#marr-arrow-ctrl)" />

        <rect x="112" y="34" width="96" height="148" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" />
        <text x="160" y="54" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">2-to-4 Row</text>
        <text x="160" y="68" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">Decoder</text>
        <text x="160" y="92" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          One-hot WL
        </text>

        <!-- Bitline vertical columns (shared across all 4 rows) -->
        <g v-for="col in [0, 1, 2, 3]" :key="`col-${col}`">
          <line
            :x1="274 + col * 58"
            y1="38"
            :x2="274 + col * 58"
            y2="188"
            stroke="var(--hw-sig-a)"
            stroke-width="1.8"
          />
          <line
            :x1="286 + col * 58"
            y1="38"
            :x2="286 + col * 58"
            y2="188"
            stroke="var(--hw-sig-b)"
            stroke-width="1.4"
            stroke-dasharray="3 2"
          />
        </g>

        <!-- 4 Wordline rows x 4 bitcell columns -->
        <g v-for="r in [0, 1, 2, 3]" :key="`row-${r}`">
          <line
            x1="208"
            :y1="52 + r * 34"
            x2="492"
            :y2="52 + r * 34"
            :stroke="r === rowAddr ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'"
            :stroke-width="r === rowAddr ? 2.4 : 1.1"
          />
          <text
            x="228"
            :y="46 + r * 34"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="r === rowAddr ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'"
          >
            WL{{ r }}={{ r === rowAddr ? 1 : 0 }}
          </text>
          <g v-for="col in [0, 1, 2, 3]" :key="`cell-${r}-${col}`">
            <rect
              :x="258 + col * 58"
              :y="40 + r * 34"
              width="44"
              height="24"
              rx="4"
              fill="var(--vp-c-bg)"
            />
            <rect
              :x="258 + col * 58"
              :y="40 + r * 34"
              width="44"
              height="24"
              rx="4"
              :fill="r === rowAddr ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
              :stroke="r === rowAddr ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
              :stroke-width="r === rowAddr ? 1.6 : 1"
            />
            <text
              :x="280 + col * 58"
              :y="56 + r * 34"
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

        <!-- Bottom Sense Amps & Write Drivers -->
        <rect x="248" y="188" width="244" height="44" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-active)" stroke-width="1.5" />
        <text x="370" y="207" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-active)">
          Sense Amplifiers + Write Drivers
        </text>
        <text x="370" y="223" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ mode === '1rw' ? `1RW Bank: Row ${rowAddr} -> ${activeWord}` : `Bank A (1R1W): Row ${rowAddr} -> ${activeWord}` }}
        </text>

        <!-- Right Panel: Port Scaling Comparison -->
        <rect x="512" y="28" width="208" height="206" rx="8" fill="var(--vp-c-bg-soft)" :stroke="mode === '2r1w' ? 'var(--hw-sig-state)' : 'var(--vp-c-divider)'" stroke-width="1.5" />
        <text x="616" y="48" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">
          {{ mode === '1rw' ? 'Single-Port (1RW)' : 'Duplicated 2R1W Banks' }}
        </text>
        <template v-if="mode === '1rw'">
          <text x="616" y="84" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">1 address decoder</text>
          <text x="616" y="104" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">1 BL/~BL pair per bit</text>
          <text x="616" y="128" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">Maximum bit density</text>
          <text x="616" y="148" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">(dense array architecture)</text>
          <text x="616" y="182" text-anchor="middle" font-size="9.5" fill="var(--hw-sig-ctrl)">Only 1 word per cycle:</text>
          <text x="616" y="200" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">cannot read 2 addresses at once</text>
        </template>
        <template v-else>
          <!-- Shared Write Port Top Broadcast -->
          <rect x="520" y="58" width="184" height="22" rx="4" fill="var(--vp-c-bg)" stroke="var(--hw-sig-state)" stroke-width="1.3" />
          <text x="612" y="73" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">
            Write (waddr, wdata)
          </text>
          <path d="M 556 80 L 556 96 L 582 96" fill="none" stroke="var(--hw-sig-state)" stroke-width="1.4" />
          <path d="M 528 80 L 528 141 L 572 141 L 572 156 L 582 156" fill="none" stroke="var(--hw-sig-state)" stroke-width="1.4" />

          <!-- Bank A Read + Write -->
          <text x="536" y="117" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">addrA</text>
          <line x1="569" y1="114" x2="582" y2="114" stroke="var(--hw-sig-a)" stroke-width="1.4" />
          <rect x="582" y="90" width="96" height="44" rx="5" fill="var(--vp-c-bg)" stroke="var(--hw-sig-a)" stroke-width="1.3" />
          <text x="630" y="108" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
            Bank A (1R1W)
          </text>
          <text x="630" y="124" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            Row {{ rowAddr }}={{ activeWord }}
          </text>
          <line x1="678" y1="112" x2="692" y2="112" stroke="var(--hw-sig-a)" stroke-width="1.5" />
          <text x="695" y="115" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">rdA</text>

          <!-- Bank B Read + Write -->
          <text x="536" y="177" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">addrB</text>
          <line x1="569" y1="174" x2="582" y2="174" stroke="var(--hw-sig-b)" stroke-width="1.4" />
          <rect x="582" y="150" width="96" height="44" rx="5" fill="var(--vp-c-bg)" stroke="var(--hw-sig-b)" stroke-width="1.3" />
          <text x="630" y="168" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
            Bank B (1R1W)
          </text>
          <text x="630" y="184" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            Row {{ (rowAddr + 1) % 4 }}={{ WORDS[(rowAddr + 1) % 4] }}
          </text>
          <line x1="678" y1="172" x2="692" y2="172" stroke="var(--hw-sig-b)" stroke-width="1.5" />
          <text x="695" y="175" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">rdB</text>

          <text x="616" y="212" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-state)">
            Shared write updates both banks
          </text>
          <text x="616" y="226" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
            in parallel on rising clk
          </text>
        </template>
      </svg>
    </div>

    <div class="hw-widget-caption">
      {{
        mode === '1rw'
          ? 'Sharing bitlines across rows keeps each 6T cell tiny, while adding extra read ports either balloons each cell with extra access transistors or duplicates the bank.'
          : 'A 2-read, 1-write (2R1W) register bank writes identical data into two parallel 1R1W banks simultaneously so two operands can be read in one cycle.'
      }}
    </div>
  </div>
</template>
