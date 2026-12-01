<!--
  Purpose: Interactive byte-lane and natural-alignment diagram tracing 0x1122_80FF in little-endian memory.
  Usage:   Embedded as <LittleEndianByteLanes /> in Chapter 1 Section 5.4.
  Outputs: Byte-slot mapping (+0..+3), lb/lbu/lh/lhu/lw load selector, and alignment check readout.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

type LoadOp = 'lb' | 'lbu' | 'lh' | 'lhu' | 'lw'

const ops: { id: LoadOp; label: string; width: 1 | 2 | 4 }[] = [
  { id: 'lb', label: 'lb (signed 1B)', width: 1 },
  { id: 'lbu', label: 'lbu (unsigned 1B)', width: 1 },
  { id: 'lh', label: 'lh (signed 2B)', width: 2 },
  { id: 'lhu', label: 'lhu (unsigned 2B)', width: 2 },
  { id: 'lw', label: 'lw (4B word)', width: 4 },
]

const lanes = [
  { offset: 0, addr: '0x1000_0000', hex: '0xFF', val: 0xff, bits: 'Bits 7..0', bitRangeX: 525, exitX: 503, enterX: 113 },
  { offset: 1, addr: '0x1000_0001', hex: '0x80', val: 0x80, bits: 'Bits 15..8', bitRangeX: 395, exitX: 383, enterX: 253 },
  { offset: 2, addr: '0x1000_0002', hex: '0x22', val: 0x22, bits: 'Bits 23..16', bitRangeX: 265, exitX: 277, enterX: 407 },
  { offset: 3, addr: '0x1000_0003', hex: '0x11', val: 0x11, bits: 'Bits 31..24', bitRangeX: 135, exitX: 157, enterX: 547 },
]

const selectedOp = ref<LoadOp>('lb')
const selectedOffset = ref<number>(1)

function hex32(val: number): string {
  const u = val >>> 0
  return `0x${u.toString(16).toUpperCase().padStart(8, '0').replace(/(.{4})(.{4})/, '$1_$2')}`
}

const activeOp = computed(() => ops.find((o) => o.id === selectedOp.value) ?? ops[0])

const resultState = computed(() => {
  const op = activeOp.value
  const off = selectedOffset.value
  const width = op.width
  const aligned = (off & (width - 1)) === 0

  if (!aligned) {
    return {
      aligned: false,
      rdHex: 'TRAP',
      decText: `Load Misaligned Trap (addr & ${width - 1} = ${off & (width - 1)} ≠ 0)`,
      activeOffsets: [off],
    }
  }

  let raw = 0
  const activeOffsets: number[] = []
  for (let i = 0; i < width; i += 1) {
    const byteVal = lanes[off + i].val
    raw |= byteVal << (8 * i)
    activeOffsets.push(off + i)
  }

  let widened = raw >>> 0
  let signedMode = false
  if (op.id === 'lb') {
    widened = ((raw & 0x80) !== 0 ? (raw | 0xffff_ff00) : raw) >>> 0
    signedMode = true
  } else if (op.id === 'lh') {
    widened = ((raw & 0x8000) !== 0 ? (raw | 0xffff_0000) : raw) >>> 0
    signedMode = true
  } else if (op.id === 'lw') {
    signedMode = true
  }

  const sVal = widened | 0
  const uVal = widened >>> 0
  const decText = signedMode ? `${sVal} (signed) · ${uVal} (unsigned)` : `${uVal} (zero-extended)`
  return {
    aligned: true,
    rdHex: hex32(widened),
    decText,
    activeOffsets,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title"><span>Little-Endian Byte Lanes &amp; Natural Alignment (<code class="hw-mono">0x1122_80FF</code>)</span></div>
    </div>
    <p class="hw-widget-subtitle">
      Select a load instruction and byte offset (+0..+3) to trace little-endian byte extraction, sign/zero extension, and natural alignment traps.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-active)">
        {{ selectedOp }} x5, {{ selectedOffset }}(x1)
      </span>
      <span class="hw-mono" style="font-weight: 700" :style="{ color: resultState.aligned ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)' }">
        → x5 = {{ resultState.rdHex }}
      </span>
      <span class="hw-mono" style="color: var(--vp-c-text-2)">
        {{ resultState.decText }}
      </span>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px">
      <button
        v-for="op in ops"
        :key="op.id"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedOp === op.id }"
        @click="selectedOp = op.id"
      >
        {{ op.label }}
      </button>
      <span style="width: 10px" />
      <button
        v-for="off in [0, 1, 2, 3]"
        :key="`off-${off}`"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedOffset === off }"
        @click="selectedOffset = off"
      >
        offset +{{ off }}
      </button>
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to inspect all 32-bit word and byte-address lanes</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 250"
        class="hw-svg-diagram"
        style="min-width: 550px"
        role="img"
        aria-label="Little-endian mapping of 32-bit word 0x1122_80FF from Bits 31..0 onto byte addresses +0 through +3"
      >
        <HwSvgDefs prefix="ch1-endian" />

        <!-- TOP: 32-bit Word (MSB left -> Bit 0 right) -->
        <text x="340" y="18" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-text-1)">
          32-Bit Word in Memory: 0x1122_80FF (Bit 31 left → Bit 0 right)
        </text>

        <g v-for="lane in [...lanes].reverse()" :key="`word-${lane.offset}`">
          <rect
            :x="lane.bitRangeX - 58"
            y="26"
            width="116"
            height="42"
            rx="6"
            fill="var(--vp-c-bg)"
            :stroke="resultState.activeOffsets.includes(lane.offset) ? (resultState.aligned ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)') : 'var(--vp-c-divider)'"
            :stroke-width="resultState.activeOffsets.includes(lane.offset) ? 1.8 : 1.2"
          />
          <text :x="lane.bitRangeX" y="42" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">
            {{ lane.bits }}
          </text>
          <text :x="lane.bitRangeX" y="59" text-anchor="middle" font-size="12" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            {{ lane.hex }}
          </text>
        </g>

        <!-- Orthogonal routing wires with distinct staggered channels (active lanes drawn last) -->
        <g
          v-for="lane in [...lanes].sort((a, b) => Number(resultState.activeOffsets.includes(a.offset)) - Number(resultState.activeOffsets.includes(b.offset)))"
          :key="`map-${lane.offset}`"
        >
          <path
            :d="`M ${lane.exitX} 68 L ${lane.exitX} ${79 + lane.offset * 7} L ${lane.enterX} ${79 + lane.offset * 7} L ${lane.enterX} 115`"
            fill="none"
            :stroke="resultState.activeOffsets.includes(lane.offset) ? (resultState.aligned ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)') : 'var(--vp-c-text-3)'"
            :stroke-width="resultState.activeOffsets.includes(lane.offset) ? 2.2 : 1.3"
            :marker-end="resultState.activeOffsets.includes(lane.offset) ? (resultState.aligned ? 'url(#ch1-endian-arrow-a)' : 'url(#ch1-endian-arrow-critical)') : 'url(#ch1-endian-arrow-muted)'"
          />
        </g>

        <!-- MIDDLE-BOTTOM: Contiguous Byte Memory Addresses (+0..+3) -->
        <g
          v-for="lane in lanes"
          :key="`mem-${lane.offset}`"
          style="cursor: pointer"
          @click="selectedOffset = lane.offset"
        >
          <rect
            :x="77 + lane.offset * 130"
            y="118"
            width="116"
            height="58"
            rx="6"
            :fill="resultState.activeOffsets.includes(lane.offset) ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="resultState.activeOffsets.includes(lane.offset) ? (resultState.aligned ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)') : 'var(--vp-c-divider)'"
            :stroke-width="resultState.activeOffsets.includes(lane.offset) ? 2 : 1.2"
          />
          <text :x="135 + lane.offset * 130" y="135" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-active)">
            Offset +{{ lane.offset }}
          </text>
          <text :x="135 + lane.offset * 130" y="152" text-anchor="middle" font-size="12.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            {{ lane.hex }}
          </text>
          <text :x="135 + lane.offset * 130" y="168" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            {{ lane.addr }}
          </text>
        </g>

        <!-- Clean label below boxes (zero wire crossing) -->
        <text x="340" y="194" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-active)">
          Memory Byte Slots (Lowest Byte Address Holds Least Significant Bits 7..0)
        </text>

        <!-- Result bar -->
        <rect
          x="77"
          y="206"
          width="506"
          height="32"
          rx="6"
          fill="var(--vp-c-bg)"
          :stroke="resultState.aligned ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'"
          stroke-width="1.4"
        />
        <text
          x="330"
          y="226"
          text-anchor="middle"
          font-size="10.5"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="resultState.aligned ? 'var(--hw-sig-a)' : 'var(--hw-sig-critical)'"
        >
          {{ resultState.aligned ? `${selectedOp} x5, ${selectedOffset}(x1) → x5 = ${resultState.rdHex} (${resultState.decText})` : resultState.decText }}
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">
      Try <code class="hw-mono">lb</code> vs. <code class="hw-mono">lbu</code> at offset +1 (<code class="hw-mono">0x80</code>): <code class="hw-mono">lb</code> copies Bit 7 into <code class="hw-mono">0xFFFF_FF80</code> (−128), while <code class="hw-mono">lbu</code> zero-extends to <code class="hw-mono">0x0000_0080</code> (128); halfword/word loads at odd offsets trap on alignment first.
    </p>
  </div>
</template>
