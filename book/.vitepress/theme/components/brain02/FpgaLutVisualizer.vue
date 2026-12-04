<!--
  Purpose: Interactive Gowin GW2A 4-input Look-Up Table (LUT4) visualizer demonstrating how
           16 configuration SRAM bits feed a 4-stage binary tree of 15 2-to-1 multiplexers so
           functions spanning 6T to 24T CMOS compile to one uniform 4-MUX lookup pass.
  Usage:   Embedded as <FpgaLutVisualizer /> in Chapter 2 Section 2.
  Outputs: Function selector, tree/block view toggle, BitToggleRow for I3..I0, mobile result strip, and >=9.5pt SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import BitToggleRow from '../symbols/BitToggleRow.vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

type LutFunc = 'AND' | 'XOR' | 'MUX2' | 'XOR3'
type ViewMode = 'tree' | 'block'

interface LutSpec {
  id: LutFunc
  label: string
  cmosCount: string
  formula: string
  evalFn: (i3: number, i2: number, i1: number, i0: number) => number
}

const SPECS: LutSpec[] = [
  {
    id: 'AND',
    label: '2-Input AND',
    cmosCount: '6T CMOS',
    formula: 'F = I1 ∧ I0',
    evalFn: (_i3, _i2, i1, i0) => i1 & i0,
  },
  {
    id: 'XOR',
    label: '2-Input XOR',
    cmosCount: '12T CMOS',
    formula: 'F = I1 ⊕ I0',
    evalFn: (_i3, _i2, i1, i0) => i1 ^ i0,
  },
  {
    id: 'MUX2',
    label: '2-to-1 MUX',
    cmosCount: '12T CMOS',
    formula: 'F = I2 ? I1 : I0',
    evalFn: (_i3, i2, i1, i0) => (i2 ? i1 : i0),
  },
  {
    id: 'XOR3',
    label: '3-Input Odd Parity',
    cmosCount: '24T CMOS',
    formula: 'F = I2 ⊕ I1 ⊕ I0',
    evalFn: (_i3, i2, i1, i0) => i2 ^ i1 ^ i0,
  },
]

const selectedId = ref<LutFunc>('MUX2')
const viewMode = ref<ViewMode>('tree')
const inputs = ref<number>(0b0110)

const activeSpec = computed<LutSpec>(() => SPECS.find((s) => s.id === selectedId.value) ?? SPECS[0])

const i0Bit = computed(() => (inputs.value >> 0) & 1)
const i1Bit = computed(() => (inputs.value >> 1) & 1)
const i2Bit = computed(() => (inputs.value >> 2) & 1)
const i3Bit = computed(() => (inputs.value >> 3) & 1)

const rows = computed(() => {
  const list = []
  for (let addr = 0; addr < 16; addr++) {
    const i3 = (addr >> 3) & 1
    const i2 = (addr >> 2) & 1
    const i1 = (addr >> 1) & 1
    const i0 = (addr >> 0) & 1
    const bitVal = activeSpec.value.evalFn(i3, i2, i1, i0)
    const rowY = 26 + addr * 18
    list.push({
      addr,
      bin: addr.toString(2).padStart(4, '0'),
      bitVal,
      active: addr === inputs.value,
      rowY,
      centerY: rowY + 7.5,
    })
  }
  return list
})

const activeRow = computed(() => rows.value[inputs.value] ?? rows.value[0])
const outBit = computed<number>(() => activeRow.value.bitVal)

// Stage 1 (8 MUX2s controlled by I0): narrows 16 SRAM bits to 8
const stage1 = computed(() => {
  const sel = i0Bit.value
  const activeIdx = inputs.value >> 1
  return Array.from({ length: 8 }, (_, k) => {
    const top = rows.value[2 * k]
    const bot = rows.value[2 * k + 1]
    const val = sel ? bot.bitVal : top.bitVal
    const y = 31 + k * 36
    const h = 26
    return {
      k,
      x: 178,
      y,
      w: 30,
      h,
      midY: y + h / 2,
      in0Y: y + h * 0.28,
      in1Y: y + h * 0.72,
      topRowY: top.centerY,
      botRowY: bot.centerY,
      val,
      isOnPath: k === activeIdx,
    }
  })
})

// Stage 2 (4 MUX2s controlled by I1): narrows 8 wires to 4
const stage2 = computed(() => {
  const sel = i1Bit.value
  const activeIdx = inputs.value >> 2
  return Array.from({ length: 4 }, (_, j) => {
    const top = stage1.value[2 * j]
    const bot = stage1.value[2 * j + 1]
    const val = sel ? bot.val : top.val
    const y = 44 + j * 72
    const h = 36
    return {
      j,
      x: 256,
      y,
      w: 34,
      h,
      midY: y + h / 2,
      in0Y: y + h * 0.28,
      in1Y: y + h * 0.72,
      topSrcY: top.midY,
      botSrcY: bot.midY,
      topSrcX: top.x + top.w,
      val,
      isOnPath: j === activeIdx,
    }
  })
})

// Stage 3 (2 MUX2s controlled by I2): narrows 4 wires to 2
const stage3 = computed(() => {
  const sel = i2Bit.value
  const activeIdx = inputs.value >> 3
  return Array.from({ length: 2 }, (_, m) => {
    const top = stage2.value[2 * m]
    const bot = stage2.value[2 * m + 1]
    const val = sel ? bot.val : top.val
    const y = 72 + m * 144
    const h = 52
    return {
      m,
      x: 342,
      y,
      w: 38,
      h,
      midY: y + h / 2,
      in0Y: y + h * 0.28,
      in1Y: y + h * 0.72,
      topSrcY: top.midY,
      botSrcY: bot.midY,
      topSrcX: top.x + top.w,
      val,
      isOnPath: m === activeIdx,
    }
  })
})

// Stage 4 (1 MUX2 controlled by I3): selects final F
const stage4 = computed(() => {
  const sel = i3Bit.value
  const top = stage3.value[0]
  const bot = stage3.value[1]
  const val = sel ? bot.val : top.val
  const y = 132
  const h = 76
  return {
    x: 432,
    y,
    w: 42,
    h,
    midY: y + h / 2,
    in0Y: y + h * 0.28,
    in1Y: y + h * 0.72,
    topSrcY: top.midY,
    botSrcY: bot.midY,
    topSrcX: top.x + top.w,
    val,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Gowin GW2A 4-Input Look-Up Table (LUT4) SRAM &amp; 2:1 MUX Tree</div>
    </div>
    <div class="hw-widget-subtitle">
      Switch logic functions and toggle I3..I0 to trace the active SRAM row through the 15-MUX binary tree (4 stages)
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Function:</span>
      <button
        v-for="s in SPECS"
        :key="s.id"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedId === s.id }"
        @click="selectedId = s.id"
      >
        {{ s.label }}
      </button>

      <span class="hw-label" style="margin: 0 0 0 8px">View:</span>
      <button
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: viewMode === 'tree' }"
        @click="viewMode = 'tree'"
      >
        4-Stage 2:1 MUX Tree
      </button>
      <button
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: viewMode === 'block' }"
        @click="viewMode = 'block'"
      >
        16:1 Block
      </button>
    </div>

    <div style="margin-bottom: 8px">
      <BitToggleRow v-model="inputs" label="Addr:" bit-prefix="I" accent-color="var(--hw-sig-ctrl)" />
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-ctrl)">Row {{ inputs }} (0b{{ inputs.toString(2).padStart(4, '0') }})</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">Output F = {{ outBit }}</span>
      <span style="color: var(--vp-c-text-2)">{{ activeSpec.cmosCount }} → 1 × LUT4 (16 SRAM + 15 MUX2)</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace the 16 SRAM cells through the 4-stage 2:1 MUX tree</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        v-if="viewMode === 'tree'"
        viewBox="0 0 740 356"
        class="hw-svg-diagram"
        style="min-width: 600px"
        role="img"
        aria-label="16-bit SRAM cells feeding a 4-stage binary tree of 15 2-to-1 multiplexers controlled by I0, I1, I2, and I3"
      >
        <HwSvgDefs prefix="lut-tree" />

        <!-- Column Titles -->
        <text x="82" y="16" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">
          16-Bit Config SRAM
        </text>
        <text x="193" y="16" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          8× MUX (I0)
        </text>
        <text x="273" y="16" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          4× MUX (I1)
        </text>
        <text x="361" y="16" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          2× MUX (I2)
        </text>
        <text x="453" y="16" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          1× MUX (I3)
        </text>

        <!-- 16 SRAM Cells -->
        <g v-for="r in rows" :key="`sram-${r.addr}`">
          <rect
            x="16"
            :y="r.rowY"
            width="130"
            height="15"
            rx="3"
            :fill="r.active ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="r.active ? 1.6 : 0.9"
          />
          <text
            x="24"
            :y="r.rowY + 11"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            :fill="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
          >
            {{ r.bin }}:
          </text>
          <text
            x="136"
            :y="r.rowY + 11"
            text-anchor="end"
            font-size="10"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'"
          >
            {{ r.bitVal }}
          </text>
        </g>

        <!-- Stage 1: 8 MUX2s (select = I0) -->
        <g v-for="m in stage1" :key="`s1-${m.k}`">
          <polyline
            :points="`146,${m.topRowY} 162,${m.topRowY} 162,${m.in0Y} ${m.x},${m.in0Y}`"
            fill="none"
            :stroke="m.isOnPath && i0Bit === 0 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="m.isOnPath && i0Bit === 0 ? 2.2 : 1"
          />
          <polyline
            :points="`146,${m.botRowY} 162,${m.botRowY} 162,${m.in1Y} ${m.x},${m.in1Y}`"
            fill="none"
            :stroke="m.isOnPath && i0Bit === 1 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="m.isOnPath && i0Bit === 1 ? 2.2 : 1"
          />
          <LogicGateSymbol
            type="MUX2"
            :x="m.x"
            :y="m.y"
            :width="m.w"
            :height="m.h"
            :stroke="m.isOnPath ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
            :stroke-width="m.isOnPath ? 1.8 : 1.1"
            :label="String(m.val)"
            :label-color="m.isOnPath ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
          />
        </g>

        <!-- Stage 2: 4 MUX2s (select = I1) -->
        <g v-for="m in stage2" :key="`s2-${m.j}`">
          <polyline
            :points="`${m.topSrcX},${m.topSrcY} ${m.x - 16},${m.topSrcY} ${m.x - 16},${m.in0Y} ${m.x},${m.in0Y}`"
            fill="none"
            :stroke="m.isOnPath && i1Bit === 0 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="m.isOnPath && i1Bit === 0 ? 2.2 : 1"
          />
          <polyline
            :points="`${m.topSrcX},${m.botSrcY} ${m.x - 16},${m.botSrcY} ${m.x - 16},${m.in1Y} ${m.x},${m.in1Y}`"
            fill="none"
            :stroke="m.isOnPath && i1Bit === 1 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="m.isOnPath && i1Bit === 1 ? 2.2 : 1"
          />
          <LogicGateSymbol
            type="MUX2"
            :x="m.x"
            :y="m.y"
            :width="m.w"
            :height="m.h"
            :stroke="m.isOnPath ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
            :stroke-width="m.isOnPath ? 1.8 : 1.1"
            :label="String(m.val)"
            :label-color="m.isOnPath ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
          />
        </g>

        <!-- Stage 3: 2 MUX2s (select = I2) -->
        <g v-for="m in stage3" :key="`s3-${m.m}`">
          <polyline
            :points="`${m.topSrcX},${m.topSrcY} ${m.x - 18},${m.topSrcY} ${m.x - 18},${m.in0Y} ${m.x},${m.in0Y}`"
            fill="none"
            :stroke="m.isOnPath && i2Bit === 0 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="m.isOnPath && i2Bit === 0 ? 2.2 : 1"
          />
          <polyline
            :points="`${m.topSrcX},${m.botSrcY} ${m.x - 18},${m.botSrcY} ${m.x - 18},${m.in1Y} ${m.x},${m.in1Y}`"
            fill="none"
            :stroke="m.isOnPath && i2Bit === 1 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="m.isOnPath && i2Bit === 1 ? 2.2 : 1"
          />
          <LogicGateSymbol
            type="MUX2"
            :x="m.x"
            :y="m.y"
            :width="m.w"
            :height="m.h"
            :stroke="m.isOnPath ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
            :stroke-width="m.isOnPath ? 1.8 : 1.1"
            :label="String(m.val)"
            :label-color="m.isOnPath ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
          />
        </g>

        <!-- Stage 4: Final 2:1 MUX (select = I3) -->
        <polyline
          :points="`${stage4.topSrcX},${stage4.topSrcY} ${stage4.x - 20},${stage4.topSrcY} ${stage4.x - 20},${stage4.in0Y} ${stage4.x},${stage4.in0Y}`"
          fill="none"
          :stroke="i3Bit === 0 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="i3Bit === 0 ? 2.4 : 1"
        />
        <polyline
          :points="`${stage4.topSrcX},${stage4.botSrcY} ${stage4.x - 20},${stage4.botSrcY} ${stage4.x - 20},${stage4.in1Y} ${stage4.x},${stage4.in1Y}`"
          fill="none"
          :stroke="i3Bit === 1 ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="i3Bit === 1 ? 2.4 : 1"
        />
        <LogicGateSymbol
          type="MUX2"
          :x="stage4.x"
          :y="stage4.y"
          :width="stage4.w"
          :height="stage4.h"
          stroke="var(--hw-sig-active)"
          :stroke-width="2"
          :label="`F=${stage4.val}`"
          label-color="var(--hw-sig-active)"
        />

        <!-- Bottom Select Lines I0..I3 -->
        <line x1="193" y1="330" x2="193" y2="309" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" marker-end="url(#lut-tree-arrow-ctrl)" />
        <text x="193" y="346" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          I0={{ i0Bit }}
        </text>

        <line x1="273" y1="330" x2="273" y2="296" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" marker-end="url(#lut-tree-arrow-ctrl)" />
        <text x="273" y="346" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          I1={{ i1Bit }}
        </text>

        <line x1="361" y1="330" x2="361" y2="270" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" marker-end="url(#lut-tree-arrow-ctrl)" />
        <text x="361" y="346" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          I2={{ i2Bit }}
        </text>

        <line x1="453" y1="330" x2="453" y2="210" stroke="var(--hw-sig-ctrl)" stroke-width="1.5" marker-end="url(#lut-tree-arrow-ctrl)" />
        <text x="453" y="346" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          I3={{ i3Bit }}
        </text>

        <!-- Output Arrow F -->
        <line x1="474" y1="170" x2="520" y2="170" stroke="var(--hw-sig-active)" stroke-width="2.2" marker-end="url(#lut-tree-arrow-active)" />

        <!-- Right Summary Card -->
        <rect x="526" y="64" width="200" height="214" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="626" y="90" text-anchor="middle" font-size="12" font-weight="700" fill="var(--hw-sig-active)">
          Output F = {{ outBit }}
        </text>
        <text x="626" y="110" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ activeSpec.formula }}
        </text>
        <line x1="540" y1="124" x2="712" y2="124" stroke="var(--vp-c-divider)" />
        <text x="540" y="148" font-size="10" fill="var(--vp-c-text-2)">Custom CMOS:</text>
        <text x="712" y="148" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          {{ activeSpec.cmosCount }}
        </text>
        <text x="540" y="172" font-size="10" fill="var(--vp-c-text-2)">GW2A LUT4:</text>
        <text x="712" y="172" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          4 MUX2 stages
        </text>
        <text x="540" y="196" font-size="10" fill="var(--vp-c-text-2)">Tree Size:</text>
        <text x="712" y="196" text-anchor="end" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          16 SRAM + 15 MUX
        </text>
        <line x1="540" y1="210" x2="712" y2="210" stroke="var(--vp-c-divider)" />
        <text x="626" y="232" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          Every ≤ 4-input gate traverses
        </text>
        <text x="626" y="248" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          the same 4 MUX stages.
        </text>
        <text x="626" y="266" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          5..8 in: MUX2_LUT5..8
        </text>
      </svg>

      <svg
        v-else
        viewBox="0 0 680 318"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="Single-column 16-row FPGA LUT4 SRAM memory bank feeding a 16-to-1 multiplexer addressed by I3..I0"
      >
        <HwSvgDefs prefix="lut" />

        <text x="90" y="18" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">
          16-Bit SRAM Config Memory
        </text>
        <text x="365" y="18" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">
          16-to-1 Address MUX
        </text>

        <g v-for="r in rows" :key="`cell-${r.addr}`">
          <rect
            x="24"
            :y="r.rowY + 4"
            width="132"
            height="15"
            rx="3"
            :fill="r.active ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="r.active ? 1.6 : 0.9"
          />
          <text
            x="34"
            :y="r.rowY + 15"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            :fill="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
          >
            {{ r.bin }}:
          </text>
          <text
            x="144"
            :y="r.rowY + 15"
            text-anchor="end"
            font-size="10"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'"
          >
            {{ r.bitVal }}
          </text>
          <line
            x1="156"
            :y1="r.rowY + 11.5"
            x2="316"
            :y2="52 + r.addr * 14"
            :stroke="r.active ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="r.active ? 2.1 : 0.9"
            :opacity="r.active ? 1 : 0.65"
          />
        </g>

        <circle cx="156" :cy="activeRow.rowY + 11.5" r="3.5" fill="var(--hw-sig-active)" />

        <!-- 16:1 Multiplexer Trapezoid -->
        <polygon
          points="318,40 412,78 412,240 318,278"
          fill="var(--vp-c-bg)"
          stroke="var(--hw-sig-active)"
          stroke-width="1.8"
        />
        <text x="365" y="152" text-anchor="middle" font-size="12" font-weight="700" fill="var(--hw-sig-active)">LUT4</text>
        <text x="365" y="170" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">16:1 MUX</text>

        <!-- Address Select Line I3..I0 -->
        <line x1="365" y1="296" x2="365" y2="262" stroke="var(--hw-sig-ctrl)" stroke-width="1.8" marker-end="url(#lut-arrow-ctrl)" />
        <text x="365" y="311" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          Inputs I3..I0 = 0b{{ inputs.toString(2).padStart(4, '0') }}
        </text>

        <!-- Output Wire F -->
        <line x1="412" y1="159" x2="468" y2="159" stroke="var(--hw-sig-active)" stroke-width="2" marker-end="url(#lut-arrow-active)" />

        <!-- Right Info Box -->
        <rect x="472" y="64" width="194" height="190" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="569" y="90" text-anchor="middle" font-size="12" font-weight="700" fill="var(--hw-sig-active)">
          Output F = {{ outBit }}
        </text>
        <text x="569" y="110" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ activeSpec.formula }}
        </text>
        <line x1="486" y1="124" x2="652" y2="124" stroke="var(--vp-c-divider)" />
        <text x="486" y="148" font-size="10" fill="var(--vp-c-text-2)">Custom CMOS:</text>
        <text x="652" y="148" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          {{ activeSpec.cmosCount }}
        </text>
        <text x="486" y="174" font-size="10" fill="var(--vp-c-text-2)">GW2A Fabric:</text>
        <text x="652" y="174" text-anchor="end" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-a)">
          1 × LUT4
        </text>
        <text x="569" y="206" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          Any ≤ 4-input function
        </text>
        <text x="569" y="222" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">
          uses one SRAM lookup.
        </text>
        <text x="569" y="238" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-b)">
          5..8 in: MUX2_LUT5..8
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Each 16-bit LUT4 unfolds into 15 two-input multiplexers arranged in 4 stages, giving every ≤ 4-input Boolean gate uniform 4-MUX lookup latency.
    </div>
  </div>
</template>
