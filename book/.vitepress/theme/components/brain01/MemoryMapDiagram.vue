<!--
  Purpose: Interactive System-on-Chip memory-map diagram and power-of-two prefix-decode comparator
           using zero forward CSR/timer jargon and clean HTML superscripts.
  Usage:   Embedded as <MemoryMapDiagram /> in Chapter 1 Section 5.3.
  Outputs: Log-scaled address-space map with unmapped fault gaps and prefix comparator readout.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

interface RegionItem {
  id: string
  name: string
  range: string
  capacity: string
  shiftK: number
  prefixExpr: string
  prefixShort: string
  access: string
  sampleAddr: string
  sampleOffset: string
  fault: boolean
  y: number
  h: number
  color: string
}

const regions: RegionItem[] = [
  {
    id: 'rom',
    name: 'Boot ROM',
    range: '0x0000_0000 .. 0x0000_3FFF',
    capacity: '16 KB (2¹⁴)',
    shiftK: 14,
    prefixExpr: '(addr >> 14) == 0x00000',
    prefixShort: '== 0x00000',
    access: 'Read-Only',
    sampleAddr: '0x0000_0120',
    sampleOffset: '0x0120',
    fault: false,
    y: 26,
    h: 22,
    color: 'var(--hw-sig-active)',
  },
  {
    id: 'gap1',
    name: 'Unmapped Gap',
    range: '0x0000_4000 .. 0x0FFF_FFFF',
    capacity: '~256 MB unmapped',
    shiftK: 0,
    prefixExpr: 'Unmapped → MemoryAccessFault',
    prefixShort: '—',
    access: 'Access Fault',
    sampleAddr: '0x0000_4000',
    sampleOffset: 'Trap',
    fault: true,
    y: 52,
    h: 18,
    color: 'var(--hw-sig-critical)',
  },
  {
    id: 'bram',
    name: 'On-Chip BRAM',
    range: '0x1000_0000 .. 0x1000_FFFF',
    capacity: '64 KB (2¹⁶)',
    shiftK: 16,
    prefixExpr: '(addr >> 16) == 0x1000',
    prefixShort: '== 0x1000',
    access: 'Read / Write',
    sampleAddr: '0x1000_1234',
    sampleOffset: '0x1234',
    fault: false,
    y: 74,
    h: 24,
    color: 'var(--hw-sig-a)',
  },
  {
    id: 'qspi',
    name: 'QSPI Flash',
    range: '0x2000_0000 .. 0x20FF_FFFF',
    capacity: '16 MB (2²⁴)',
    shiftK: 24,
    prefixExpr: '(addr >> 24) == 0x20',
    prefixShort: '== 0x20',
    access: 'Read-Only',
    sampleAddr: '0x2001_0040',
    sampleOffset: '0x01_0040',
    fault: false,
    y: 102,
    h: 30,
    color: 'var(--hw-sig-b)',
  },
  {
    id: 'sdram',
    name: 'External SDRAM',
    range: '0x4000_0000 .. 0x41FF_FFFF',
    capacity: '32 MB (2²⁵)',
    shiftK: 25,
    prefixExpr: '(addr >> 25) == 0x20',
    prefixShort: '== 0x20 (7b)',
    access: 'Read / Write',
    sampleAddr: '0x4100_0080',
    sampleOffset: '0x100_0080',
    fault: false,
    y: 136,
    h: 34,
    color: 'var(--hw-sig-state)',
  },
  {
    id: 'clint',
    name: 'CLINT Timer',
    range: '0x8000_0000 .. 0x8000_FFFF',
    capacity: '64 KB (2¹⁶)',
    shiftK: 16,
    prefixExpr: '(addr >> 16) == 0x8000',
    prefixShort: '== 0x8000',
    access: '4B MMIO',
    sampleAddr: '0x8000_0008',
    sampleOffset: '0x0008 (timer)',
    fault: false,
    y: 174,
    h: 22,
    color: 'var(--hw-sig-ctrl)',
  },
  {
    id: 'uart',
    name: 'UART0 Serial',
    range: '0x8001_0000 .. 0x8001_FFFF',
    capacity: '64 KB (2¹⁶)',
    shiftK: 16,
    prefixExpr: '(addr >> 16) == 0x8001',
    prefixShort: '== 0x8001',
    access: '1/4B MMIO',
    sampleAddr: '0x8001_0008',
    sampleOffset: '0x0008 (status)',
    fault: false,
    y: 200,
    h: 22,
    color: 'var(--hw-sig-ctrl)',
  },
  {
    id: 'stubs',
    name: 'MMIO Stubs',
    range: '0x8002_0000 .. 0x8006_FFFF',
    capacity: '5 × 64 KB MMIO',
    shiftK: 16,
    prefixExpr: '(addr >> 16) in 0x8002..0x8006',
    prefixShort: 'in 8002..8006',
    access: '1/2/4B R/W',
    sampleAddr: '0x8002_0000',
    sampleOffset: '0x0000 (stub 0)',
    fault: false,
    y: 226,
    h: 22,
    color: 'var(--hw-sig-ctrl)',
  },
  {
    id: 'gap2',
    name: 'High Unmapped',
    range: '0x8007_0000 .. 0xFFFF_FFFF',
    capacity: '~2 GB unmapped',
    shiftK: 0,
    prefixExpr: 'Unmapped → MemoryAccessFault',
    prefixShort: '—',
    access: 'Access Fault',
    sampleAddr: '0x9000_0000',
    sampleOffset: 'Trap',
    fault: true,
    y: 252,
    h: 18,
    color: 'var(--hw-sig-critical)',
  },
]

const selectedId = ref<string>('bram')
const showDecoder = ref<boolean>(true)

const active = computed(() => regions.find((r) => r.id === selectedId.value) ?? regions[2])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">SoC 32-Bit Memory Map and Prefix-Decode Comparator</div>
    </div>
    <p class="hw-widget-subtitle">
      Select any memory or peripheral window to inspect its aligned power-of-two capacity, unmapped fault gaps, and upper-prefix equality match.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700" :style="{ color: active.color }">
        {{ active.name }}: {{ active.range }}
      </span>
      <span class="hw-mono" style="color: var(--vp-c-text-2)">
        {{ active.capacity }} · {{ active.access }}
      </span>
      <span class="hw-mono" style="font-weight: 700" :style="{ color: active.fault ? 'var(--hw-sig-critical)' : 'var(--hw-sig-active)' }">
        {{ active.prefixExpr }}
      </span>
    </div>

    <div style="display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: 10px">
      <select v-model="selectedId" class="hw-preset-select" aria-label="Select SoC memory region">
        <option v-for="r in regions" :key="r.id" :value="r.id">{{ r.name }} ({{ r.range }})</option>
      </select>
      <div class="hw-preset-pills is-collapsible" style="flex: 1">
        <button
          v-for="r in regions"
          :key="r.id"
          type="button"
          class="hw-btn"
          :class="{ active: selectedId === r.id }"
          @click="selectedId = r.id"
        >
          {{ r.name }}
        </button>
      </div>
      <button type="button" class="hw-btn" :class="{ active: showDecoder }" @click="showDecoder = !showDecoder">
        {{ showDecoder ? 'Hide Prefix Decoder' : 'Show Prefix Decoder' }}
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to inspect all memory regions and the prefix comparator</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 704 294"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="Log-scaled 32-bit SoC memory map from Boot ROM through SDRAM and CLINT/UART0/MMIO Stubs alongside upper-prefix comparator"
      >
        <HwSvgDefs prefix="ch1-memmap" />

        <text x="190" y="16" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">
          4 GB Address Space (Log-Scaled Regions)
        </text>
        <text v-if="showDecoder" x="542" y="16" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">
          Power-of-Two Prefix Comparator (Zero Subtractor)
        </text>

        <!-- Vertical Address Space Bars -->
        <g v-for="r in regions" :key="`bar-${r.id}`" style="cursor: pointer" @click="selectedId = r.id">
          <rect
            x="12"
            :y="r.y"
            width="362"
            :height="r.h"
            rx="5"
            :fill="selectedId === r.id ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="selectedId === r.id ? r.color : 'var(--vp-c-divider)'"
            :stroke-width="selectedId === r.id ? 2 : 1.1"
            :stroke-dasharray="r.fault ? '4 2' : undefined"
          />
          <text
            x="22"
            :y="r.y + r.h / 2 + 3.5"
            font-size="9.5"
            font-weight="700"
            :fill="r.fault ? 'var(--hw-sig-critical)' : r.color"
          >
            {{ r.name }}
          </text>
          <text
            x="118"
            :y="r.y + r.h / 2 + 3.5"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-1)"
          >
            {{ r.range }}
          </text>
          <text
            x="366"
            :y="r.y + r.h / 2 + 3.5"
            text-anchor="end"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-2)"
          >
            {{ r.access }}
          </text>
        </g>

        <!-- Connector to Prefix Comparator -->
        <template v-if="showDecoder">
          <path
            :d="`M 374 ${active.y + active.h / 2} L 392 ${active.y + active.h / 2} L 392 126 L 404 126`"
            fill="none"
            :stroke="active.color"
            stroke-width="2"
            :marker-end="active.fault ? 'url(#ch1-memmap-arrow-critical)' : 'url(#ch1-memmap-arrow-active)'"
          />

          <rect x="410" y="34" width="284" height="232" rx="8" fill="var(--vp-c-bg)" :stroke="active.color" stroke-width="1.5" />
          <text x="552" y="54" text-anchor="middle" font-size="11" font-weight="700" :fill="active.color">
            {{ active.name }} Decode Check
          </text>

          <rect x="422" y="66" width="260" height="40" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.1" />
          <text x="552" y="82" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">
            Example Bus Address (Bits 31..0)
          </text>
          <text x="552" y="99" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            {{ active.sampleAddr }}
          </text>

          <template v-if="!active.fault">
            <!-- Prefix Box (width=124) -->
            <rect x="422" y="120" width="124" height="58" rx="6" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-active)" stroke-width="1.3" />
            <text x="484" y="137" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">
              Prefix (31..{{ active.shiftK }})
            </text>
            <text x="484" y="155" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
              {{ active.prefixShort }}
            </text>
            <text x="484" y="170" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
              {{ active.id === 'stubs' ? '5 aligned windows' : 'Equality match' }}
            </text>

            <!-- Offset Box (width=128) -->
            <rect x="554" y="120" width="128" height="58" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-a)" stroke-width="1.3" />
            <text x="618" y="137" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-a)">
              Offset ({{ active.shiftK - 1 }}..0)
            </text>
            <text x="618" y="155" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
              {{ active.sampleOffset }}
            </text>
            <text x="618" y="170" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
              Direct byte index
            </text>

            <rect x="422" y="192" width="260" height="56" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.1" />
            <text x="552" y="213" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
              Hit Without Magnitude Subtractor
            </text>
            <text x="552" y="232" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
              {{ active.capacity }} keeps upper address prefix constant.
            </text>
          </template>

          <template v-else>
            <rect x="422" y="122" width="260" height="126" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-critical)" stroke-width="1.4" />
            <text x="552" y="160" text-anchor="middle" font-size="11.5" font-weight="700" fill="var(--hw-sig-critical)">
              No Prefix Match → Bus Fault
            </text>
            <text x="552" y="186" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
              Raises MemoryAccessFault trap
            </text>
            <text x="552" y="208" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
              No device responds at {{ active.sampleAddr }}.
            </text>
          </template>
        </template>

        <text x="352" y="286" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
          Every gap between mapped windows raises MemoryAccessFault instead of silently aliasing onto neighbors.
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">
      Because each region covers 2<sup>K</sup> bytes aligned at B = m · 2<sup>K</sup>, prefix decoding compares upper address bits directly while indexing the window with the low K bits.
    </p>
  </div>
</template>
