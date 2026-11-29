<!--
  Purpose: Spatial 8-lane bit-wire schematic demonstrating reversible shared barrel shifting:
           crossing bit-reversal wires for SLL, shifted multi-lane hops (>>1, >>2, >>4), and
           vacated upper-lane fill_bit injection for SRL vs. SRA.
  Usage:   Embedded as <BarrelShifterVisualizer /> in Chapter 2 Section 4.2.
  Outputs: Interactive SLL/SRL/SRA toggle, presets, bit toggles, shamt (0..7), and full 8-lane
           SVG wire schematic showing every bit lane from Input Bits 7..0 to Output Bits 7..0.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

type ShiftOp = 'SLL' | 'SRL' | 'SRA'

interface BytePreset {
  label: string
  val: number
}

const presets: BytePreset[] = [
  { label: '0xB5 (1011_0101)', val: 0b1011_0101 },
  { label: '0x53 (0101_0011)', val: 0b0101_0011 },
  { label: '0x81 (1000_0001)', val: 0b1000_0001 },
]

const mode = ref<ShiftOp>('SRA')
const inputByte = ref<number>(presets[0].val)
const shamt = ref<number>(3)

function toggleBit(bit: number): void {
  inputByte.value = (inputByte.value ^ (1 << bit)) & 0xff
}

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

// Y positions for bit lanes 7 (top) down to 0 (bottom)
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

  // Build crossing wires for Stage 0 (>>1), Stage 1 (>>2), Stage 2 (>>4)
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
        srcY: 42, // strictly below column headers (y=16) and flush on fill_bit rail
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
      <span class="hw-label" style="margin: 0 0 0 10px">Presets:</span>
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

    <div style="display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 10px; align-items: center">
      <div style="display: flex; align-items: center; gap: 4px">
        <span class="hw-label" style="margin: 0">a (Bits 7..0):</span>
        <button
          v-for="bit in [7, 6, 5, 4, 3, 2, 1, 0]"
          :key="`bs-${bit}`"
          type="button"
          class="hw-btn hw-mono"
          style="padding: 3px 7px"
          :class="{ active: ((inputByte >> bit) & 1) === 1 }"
          @click="toggleBit(bit)"
        >
          {{ (inputByte >> bit) & 1 }}
        </button>
      </div>
      <div style="display: flex; flex-wrap: wrap; align-items: center; gap: 4px">
        <span class="hw-label" style="margin: 0; white-space: nowrap">shamt (Bits 2..0):</span>
        <button
          v-for="k in 8"
          :key="`sh-${k - 1}`"
          type="button"
          class="hw-btn hw-mono"
          style="padding: 3px 8px"
          :class="{ active: shamt === k - 1 }"
          @click="shamt = k - 1"
        >
          {{ k - 1 }}
        </button>
      </div>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to follow all 8 bit wires across reversal and shift stages</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 264"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="8-lane spatial barrel shifter schematic showing bit-reversal crossovers for SLL, >>1/>>2/>>4 lane shifts, and fill_bit injection"
      >
        <!-- Column Headers strictly above y=24 -->
        <text x="48" y="16" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-green)">a (7..0)</text>
        <text x="115" y="16" text-anchor="middle" font-size="9" font-weight="700" :fill="trace.isLeft ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">
          {{ trace.isLeft ? 'Rev In' : 'Pass' }}
        </text>
        <text x="200" y="16" text-anchor="middle" font-size="9" font-weight="700" :fill="trace.b0 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'">
          &gt;&gt;1 (b0={{ trace.b0 }})
        </text>
        <text x="305" y="16" text-anchor="middle" font-size="9" font-weight="700" :fill="trace.b1 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'">
          &gt;&gt;2 (b1={{ trace.b1 }})
        </text>
        <text x="415" y="16" text-anchor="middle" font-size="9" font-weight="700" :fill="trace.b2 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'">
          &gt;&gt;4 (b2={{ trace.b2 }})
        </text>
        <text x="530" y="16" text-anchor="middle" font-size="9" font-weight="700" :fill="trace.isLeft ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">
          {{ trace.isLeft ? 'Rev Out' : 'Pass' }}
        </text>
        <text x="646" y="16" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-brand-1)">shift_out</text>

        <!-- fill_bit Rail at y=42 cleanly below column headers -->
        <text x="350" y="34" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="trace.fillBit ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">
          fill_bit = {{ trace.fillBit }} ({{ mode === 'SRA' ? `sign bit a[7]=${trace.signBit}` : 'zero fill' }})
        </text>
        <line x1="156" y1="42" x2="484" y2="42" :stroke="trace.fillBit ? 'var(--hw-amber)' : 'var(--vp-c-divider)'" stroke-width="2" stroke-dasharray="4,2" />

        <!-- Lane Labels & Nodes -->
        <g v-for="bit in trace.lanes" :key="`ln-${bit}`">
          <text x="14" :y="laneY(bit) + 3" font-size="8.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            [{{ bit }}]
          </text>
          <text x="46" :y="laneY(bit) + 3" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            {{ (inputByte >> bit) & 1 }}
          </text>
          <circle cx="72" :cy="laneY(bit)" r="3" fill="var(--hw-green)" />
          <circle cx="156" :cy="laneY(bit)" r="2.8" fill="var(--vp-c-text-2)" />
          <circle cx="244" :cy="laneY(bit)" r="2.8" fill="var(--vp-c-text-2)" />
          <circle cx="366" :cy="laneY(bit)" r="2.8" fill="var(--vp-c-text-2)" />
          <circle cx="484" :cy="laneY(bit)" r="2.8" fill="var(--vp-c-text-2)" />
          <circle cx="576" :cy="laneY(bit)" r="3" fill="var(--vp-c-brand-1)" />
          <text x="646" :y="laneY(bit) + 3" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
            [{{ bit }}]={{ (trace.shiftOut >> bit) & 1 }}
          </text>
        </g>

        <!-- Reversal Crossing Wires (x: 72 -> 156) -->
        <line
          v-for="w in trace.revWires"
          :key="`rw-${w.srcBit}`"
          x1="72"
          :y1="w.srcY"
          x2="156"
          :y2="w.destY"
          :stroke="trace.isLeft ? (w.bitVal ? 'var(--hw-amber)' : 'var(--vp-c-text-3)') : (w.bitVal ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)')"
          :stroke-width="w.bitVal ? 1.8 : 1"
        />

        <!-- Stage 0 >>1 Wires (x: 156 -> 244) -->
        <line
          v-for="w in trace.stage0Wires"
          :key="`s0w-${w.destBit}`"
          :x1="w.isFill ? 200 : 156"
          :y1="w.srcY"
          x2="244"
          :y2="w.destY"
          :stroke="w.isFill ? 'var(--hw-amber)' : w.bitVal ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="w.isFill || w.bitVal ? 1.8 : 1"
          :stroke-dasharray="w.isFill ? '3,2' : undefined"
        />

        <!-- Stage 1 >>2 Wires (x: 244 -> 366) -->
        <line
          v-for="w in trace.stage1Wires"
          :key="`s1w-${w.destBit}`"
          :x1="w.isFill ? 305 : 244"
          :y1="w.srcY"
          x2="366"
          :y2="w.destY"
          :stroke="w.isFill ? 'var(--hw-amber)' : w.bitVal ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="w.isFill || w.bitVal ? 1.8 : 1"
          :stroke-dasharray="w.isFill ? '3,2' : undefined"
        />

        <!-- Stage 2 >>4 Wires (x: 366 -> 484) -->
        <line
          v-for="w in trace.stage2Wires"
          :key="`s2w-${w.destBit}`"
          :x1="w.isFill ? 425 : 366"
          :y1="w.srcY"
          x2="484"
          :y2="w.destY"
          :stroke="w.isFill ? 'var(--hw-amber)' : w.bitVal ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="w.isFill || w.bitVal ? 1.8 : 1"
          :stroke-dasharray="w.isFill ? '3,2' : undefined"
        />

        <!-- Output Reversal Crossing Wires (x: 484 -> 576) -->
        <line
          v-for="w in trace.unrevWires"
          :key="`uw-${w.srcBit}`"
          x1="484"
          :y1="w.srcY"
          x2="576"
          :y2="w.destY"
          :stroke="trace.isLeft ? (w.bitVal ? 'var(--hw-amber)' : 'var(--vp-c-text-3)') : (w.bitVal ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)')"
          :stroke-width="w.bitVal ? 1.8 : 1"
        />
      </svg>
    </div>

    <div class="hw-mono" style="margin-top: 8px; font-size: 12px; color: var(--vp-c-text-2)">
      shift_in={{ bin8(trace.shiftIn) }} -&gt; stage0={{ bin8(trace.s0) }} -&gt; stage1={{ bin8(trace.s1) }} -&gt; stage2={{ bin8(trace.s2) }} -&gt; shift_out={{ bin8(trace.shiftOut) }}
    </div>
  </div>
</template>
