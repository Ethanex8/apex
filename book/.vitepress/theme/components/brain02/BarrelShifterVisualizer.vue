<!--
  Purpose: Spatial 8-lane bit-wire schematic demonstrating reversible shared barrel shifting:
           crossing bit-reversal wires for SLL, multi-lane shift stages (>>1, >>2, >>4), and
           vacated upper-lane fill_bit injection for SRL vs. SRA.
  Usage:   Embedded as <BarrelShifterVisualizer /> in Chapter 2 Section 4.
  Outputs: Mode toggle (defaulting to SLL to spotlight bit reversal), presets, BitToggleRow,
           mobile-visible result strip, and layered SVG where dots render above wires.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import BitToggleRow from '../symbols/BitToggleRow.vue'

type ShiftOp = 'SLL' | 'SRL' | 'SRA'

interface BytePreset {
  label: string
  val: number
}

const presets: BytePreset[] = [
  { label: '0x03 (0000_0011)', val: 0b0000_0011 },
  { label: '0xB5 (1011_0101)', val: 0b1011_0101 },
  { label: '0x81 (1000_0001)', val: 0b1000_0001 },
]

const mode = ref<ShiftOp>('SLL')
const inputByte = ref<number>(presets[0].val)
const shamt = ref<number>(2)

function reverseBits8(val: number): number {
  let out = 0
  for (let i = 0; i < 8; i++) {
    if ((val >> i) & 1) out |= 1 << (7 - i)
  }
  return out
}

function bin8(val: number): string {
  const raw = (val & 0xff).toString(2).padStart(8, '0')
  return `${raw.slice(0, 4)}_${raw.slice(4)}`
}

function laneY(bitIdx: number): number {
  return 68 + (7 - bitIdx) * 24
}

const trace = computed(() => {
  const isLeft = mode.value === 'SLL'
  const signBit = (inputByte.value >> 7) & 1
  const fillBit = mode.value === 'SRA' ? signBit : 0
  const shiftIn = isLeft ? reverseBits8(inputByte.value) : inputByte.value

  const b0 = (shamt.value >> 0) & 1
  const b1 = (shamt.value >> 1) & 1
  const b2 = (shamt.value >> 2) & 1

  const fill1 = fillBit ? 0x80 : 0x00
  const fill2 = fillBit ? 0xc0 : 0x00
  const fill4 = fillBit ? 0xf0 : 0x00

  const s0 = b0 ? ((shiftIn >> 1) | fill1) & 0xff : shiftIn
  const s1 = b1 ? ((s0 >> 2) | fill2) & 0xff : s0
  const s2 = b2 ? ((s1 >> 4) | fill4) & 0xff : s1
  const shiftOut = isLeft ? reverseBits8(s2) : s2

  const lanes = [7, 6, 5, 4, 3, 2, 1, 0]

  const buildStageWires = (activeBit: number, dist: number, srcWord: number) =>
    lanes.map((destBit) => {
      if (!activeBit) {
        return {
          destBit,
          srcY: laneY(destBit),
          destY: laneY(destBit),
          isFill: false,
          bitVal: (srcWord >> destBit) & 1,
        }
      }
      const srcBit = destBit + dist
      if (srcBit < 8) {
        return {
          destBit,
          srcY: laneY(srcBit),
          destY: laneY(destBit),
          isFill: false,
          bitVal: (srcWord >> srcBit) & 1,
        }
      }
      return {
        destBit,
        srcY: 42,
        destY: laneY(destBit),
        isFill: true,
        bitVal: fillBit,
      }
    })

  return {
    isLeft,
    signBit,
    fillBit,
    shiftIn,
    b0,
    b1,
    b2,
    s0,
    s1,
    s2,
    shiftOut,
    lanes,
    revWires: lanes.map((bit) => ({
      srcBit: bit,
      srcY: laneY(bit),
      destY: laneY(isLeft ? 7 - bit : bit),
      bitVal: (inputByte.value >> bit) & 1,
    })),
    unrevWires: lanes.map((bit) => ({
      srcBit: bit,
      srcY: laneY(bit),
      destY: laneY(isLeft ? 7 - bit : bit),
      bitVal: (s2 >> bit) & 1,
    })),
    stage0Wires: buildStageWires(b0, 1, shiftIn),
    stage1Wires: buildStageWires(b1, 2, s0),
    stage2Wires: buildStageWires(b2, 4, s1),
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Reversible 8-Lane Shared Barrel Shifter Wire Schematic</div>
    </div>
    <div class="hw-widget-subtitle">
      Switch between SLL, SRL, and SRA to compare outer reversal crossovers against the shared right-shift stages
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Mode:</span>
      <button
        v-for="m in (['SLL', 'SRL', 'SRA'] as const)"
        :key="m"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: mode === m }"
        @click="mode = m"
      >
        {{ m }}
      </button>
      <span class="hw-label" style="margin: 0 0 0 8px">Presets:</span>
      <button
        v-for="p in presets"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: inputByte === p.val }"
        @click="inputByte = p.val"
      >
        {{ p.label }}
      </button>
    </div>

    <div style="display: flex; flex-direction: column; gap: 6px; margin-bottom: 8px">
      <BitToggleRow v-model="inputByte" label="a (7..0):" :width="8" bit-prefix="a" accent-color="var(--hw-sig-a)" />
      <div style="display: flex; flex-wrap: wrap; align-items: center; gap: 4px">
        <span class="hw-bit-toggle-label">shamt:</span>
        <button
          v-for="k in 8"
          :key="`sh-${k - 1}`"
          type="button"
          class="hw-btn hw-mono hw-bit-chip"
          :class="{ active: shamt === k - 1 }"
          @click="shamt = k - 1"
        >
          {{ k - 1 }}
        </button>
      </div>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-a)">a={{ bin8(inputByte) }}</span>
      <span style="color: var(--hw-sig-ctrl)">is_left={{ trace.isLeft ? 1 : 0 }}, fill={{ trace.fillBit }}</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">shift_out={{ bin8(trace.shiftOut) }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to follow all 8 bit wires across reversal and shift stages</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 264"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="8-lane spatial barrel shifter schematic showing bit-reversal crossovers for SLL, right-shift stages, and fill_bit injection"
      >
        <!-- Column Headers -->
        <text x="48" y="16" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-a)">a (7..0)</text>
        <text x="115" y="16" text-anchor="middle" font-size="9.5" font-weight="700" :fill="trace.isLeft ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          {{ trace.isLeft ? 'Rev In' : 'Pass' }}
        </text>
        <text x="200" y="16" text-anchor="middle" font-size="9.5" font-weight="700" :fill="trace.b0 ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'">
          &gt;&gt;1 (b0={{ trace.b0 }})
        </text>
        <text x="305" y="16" text-anchor="middle" font-size="9.5" font-weight="700" :fill="trace.b1 ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'">
          &gt;&gt;2 (b1={{ trace.b1 }})
        </text>
        <text x="415" y="16" text-anchor="middle" font-size="9.5" font-weight="700" :fill="trace.b2 ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'">
          &gt;&gt;4 (b2={{ trace.b2 }})
        </text>
        <text x="530" y="16" text-anchor="middle" font-size="9.5" font-weight="700" :fill="trace.isLeft ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          {{ trace.isLeft ? 'Rev Out' : 'Pass' }}
        </text>
        <text x="646" y="16" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">shift_out</text>

        <!-- fill_bit Rail -->
        <text x="350" y="34" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="trace.fillBit ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-2)'">
          fill_bit = {{ trace.fillBit }} ({{ mode === 'SRA' ? `sign bit a[7]=${trace.signBit}` : 'zero fill' }})
        </text>
        <line x1="156" y1="42" x2="484" y2="42" :stroke="trace.fillBit ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-divider)'" stroke-width="2" stroke-dasharray="4,2" />

        <!-- Draw Wires FIRST so terminal node dots always sit cleanly on top (proper z-order) -->
        <line
          v-for="w in trace.revWires"
          :key="`rw-${w.srcBit}`"
          x1="72"
          :y1="w.srcY"
          x2="156"
          :y2="w.destY"
          :stroke="trace.isLeft ? (w.bitVal ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)') : (w.bitVal ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)')"
          :stroke-width="w.bitVal ? 1.8 : 1.1"
        />

        <line
          v-for="w in trace.stage0Wires"
          :key="`s0w-${w.destBit}`"
          :x1="w.isFill ? 200 : 156"
          :y1="w.srcY"
          x2="244"
          :y2="w.destY"
          :stroke="w.isFill ? 'var(--hw-sig-ctrl)' : w.bitVal ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="w.isFill || w.bitVal ? 1.8 : 1.1"
          :stroke-dasharray="w.isFill ? '3,2' : undefined"
        />

        <line
          v-for="w in trace.stage1Wires"
          :key="`s1w-${w.destBit}`"
          :x1="w.isFill ? 305 : 244"
          :y1="w.srcY"
          x2="366"
          :y2="w.destY"
          :stroke="w.isFill ? 'var(--hw-sig-ctrl)' : w.bitVal ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="w.isFill || w.bitVal ? 1.8 : 1.1"
          :stroke-dasharray="w.isFill ? '3,2' : undefined"
        />

        <line
          v-for="w in trace.stage2Wires"
          :key="`s2w-${w.destBit}`"
          :x1="w.isFill ? 425 : 366"
          :y1="w.srcY"
          x2="484"
          :y2="w.destY"
          :stroke="w.isFill ? 'var(--hw-sig-ctrl)' : w.bitVal ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="w.isFill || w.bitVal ? 1.8 : 1.1"
          :stroke-dasharray="w.isFill ? '3,2' : undefined"
        />

        <line
          v-for="w in trace.unrevWires"
          :key="`uw-${w.srcBit}`"
          x1="484"
          :y1="w.srcY"
          x2="576"
          :y2="w.destY"
          :stroke="trace.isLeft ? (w.bitVal ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)') : (w.bitVal ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)')"
          :stroke-width="w.bitVal ? 1.8 : 1.1"
        />

        <!-- Lane Labels & Terminal Dots drawn LAST above all wires -->
        <g v-for="bit in trace.lanes" :key="`ln-${bit}`">
          <text x="12" :y="laneY(bit) + 3" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            [{{ bit }}]
          </text>
          <text x="48" :y="laneY(bit) + 3" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            {{ (inputByte >> bit) & 1 }}
          </text>
          <circle cx="72" :cy="laneY(bit)" r="3.4" fill="var(--hw-sig-a)" stroke="var(--vp-c-bg)" stroke-width="0.8" />
          <circle cx="156" :cy="laneY(bit)" r="3.1" fill="var(--vp-c-text-2)" stroke="var(--vp-c-bg)" stroke-width="0.8" />
          <circle cx="244" :cy="laneY(bit)" r="3.1" fill="var(--vp-c-text-2)" stroke="var(--vp-c-bg)" stroke-width="0.8" />
          <circle cx="366" :cy="laneY(bit)" r="3.1" fill="var(--vp-c-text-2)" stroke="var(--vp-c-bg)" stroke-width="0.8" />
          <circle cx="484" :cy="laneY(bit)" r="3.1" fill="var(--vp-c-text-2)" stroke="var(--vp-c-bg)" stroke-width="0.8" />
          <circle cx="576" :cy="laneY(bit)" r="3.4" fill="var(--hw-sig-active)" stroke="var(--vp-c-bg)" stroke-width="0.8" />
          <text x="646" :y="laneY(bit) + 3" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
            [{{ bit }}]={{ (trace.shiftOut >> bit) & 1 }}
          </text>
        </g>
      </svg>
    </div>

    <div class="hw-widget-caption hw-mono">
      shift_in={{ bin8(trace.shiftIn) }} → stage0={{ bin8(trace.s0) }} → stage1={{ bin8(trace.s1) }} → stage2={{ bin8(trace.s2) }} → shift_out={{ bin8(trace.shiftOut) }}
    </div>
  </div>
</template>
