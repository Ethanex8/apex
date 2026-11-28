<!--
  Purpose: Interactive 8-bit 3-stage logarithmic barrel shifter SVG schematic demonstrating
           bit-reversal reuse for SLL and arithmetic sign-fill propagation for SRA.
  Usage:   Embedded as <BarrelShifterVisualizer /> in Chapter 2 Section 4.
  Outputs: Interactive mode (SLL/SRL/SRA), shamt (0..7) selector, bit toggles, and SVG
           crossbar + 3-stage (>>1, >>2, >>4) multiplexer cascade.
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

/** Toggle bit `bit` (`0..7`) of the 8-bit input operand. */
function toggleBit(bit: number): void {
  inputByte.value = (inputByte.value ^ (1 << bit)) & 0xff
}

/** Reverse Bits 7..0 of an 8-bit value. */
function reverseBits8(val: number): number {
  let out = 0
  for (let i = 0; i < 8; i++) {
    if ((val >> i) & 1) {
      out |= 1 << (7 - i)
    }
  }
  return out
}

/** Format an 8-bit number as grouped binary `xxxx_xxxx`. */
function bin8(val: number): string {
  const raw = (val & 0xff).toString(2).padStart(8, '0')
  return `${raw.slice(0, 4)}_${raw.slice(4)}`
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
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Three-Stage Logarithmic Barrel Shifter (8-Bit Model)</div>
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

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace the bit-reversal and 3-stage MUX cascade</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 280"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="8-bit reversible 3-stage logarithmic barrel shifter showing bit-reversal, shift-by-1/2/4 stages, and fill bit"
      >
        <defs>
          <marker id="bs-arr-on" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-brand-1)" />
          </marker>
          <marker id="bs-arr-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
        </defs>

        <!-- Fill bit rail across top -->
        <rect x="195" y="10" width="310" height="32" rx="6" fill="var(--vp-c-bg)" :stroke="trace.fillBit ? 'var(--hw-amber)' : 'var(--vp-c-divider)'" />
        <text x="350" y="30" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="trace.fillBit ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">
          fill_bit = {{ trace.fillBit }} ({{ mode === 'SRA' ? `sign bit a[7] = ${trace.signBit}` : 'zero fill' }})
        </text>
        <line x1="252" y1="42" x2="252" y2="74" :stroke="trace.b0 ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'" stroke-dasharray="3,2" />
        <line x1="352" y1="42" x2="352" y2="74" :stroke="trace.b1 ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'" stroke-dasharray="3,2" />
        <line x1="452" y1="42" x2="452" y2="74" :stroke="trace.b2 ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'" stroke-dasharray="3,2" />

        <!-- Input Box -->
        <rect x="8" y="80" width="90" height="110" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-green)" stroke-width="1.4" />
        <text x="53" y="102" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-green)">Input a</text>
        <text x="53" y="122" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Bits 7..0</text>
        <text x="53" y="148" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ bin8(inputByte) }}
        </text>
        <text x="53" y="170" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          0x{{ inputByte.toString(16).toUpperCase().padStart(2, '0') }}
        </text>

        <!-- Input Reversal -->
        <line x1="98" y1="135" x2="112" y2="135" stroke="var(--vp-c-brand-1)" stroke-width="1.5" marker-end="url(#bs-arr-on)" />
        <rect
          x="116"
          y="74"
          width="74"
          height="122"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="trace.isLeft ? 'var(--hw-amber)' : 'var(--vp-c-divider)'"
          :stroke-width="trace.isLeft ? 1.8 : 1.1"
        />
        <text x="153" y="96" text-anchor="middle" font-size="9.5" font-weight="700" :fill="trace.isLeft ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">
          {{ trace.isLeft ? 'Reverse' : 'Pass' }}
        </text>
        <text x="153" y="114" text-anchor="middle" font-size="9" fill="var(--vp-c-text-2)">
          {{ trace.isLeft ? 'a[7-i]' : 'a[i]' }}
        </text>
        <text x="153" y="146" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ bin8(trace.shiftIn) }}
        </text>
        <text x="153" y="174" text-anchor="middle" font-size="8.5" fill="var(--vp-c-text-2)">8 MUXes</text>

        <!-- Stage 0: >> 1 -->
        <line x1="190" y1="135" x2="210" y2="135" stroke="var(--vp-c-brand-1)" stroke-width="1.5" marker-end="url(#bs-arr-on)" />
        <rect
          x="212"
          y="74"
          width="80"
          height="122"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="trace.b0 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="trace.b0 ? 1.8 : 1.1"
        />
        <text x="252" y="96" text-anchor="middle" font-size="10" font-weight="700" :fill="trace.b0 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-2)'">
          Stage 0 (&gt;&gt; 1)
        </text>
        <text x="252" y="116" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" :fill="trace.b0 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-2)'">
          shamt[0] = {{ trace.b0 }}
        </text>
        <text x="252" y="146" text-anchor="middle" font-size="9" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          s0={{ bin8(trace.s0) }}
        </text>
        <text x="252" y="174" text-anchor="middle" font-size="8.5" fill="var(--vp-c-text-2)">
          {{ trace.b0 ? 'shifted 1' : 'bypassed' }}
        </text>

        <!-- Stage 1: >> 2 -->
        <line x1="292" y1="135" x2="310" y2="135" stroke="var(--vp-c-brand-1)" stroke-width="1.5" marker-end="url(#bs-arr-on)" />
        <rect
          x="312"
          y="74"
          width="80"
          height="122"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="trace.b1 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="trace.b1 ? 1.8 : 1.1"
        />
        <text x="352" y="96" text-anchor="middle" font-size="10" font-weight="700" :fill="trace.b1 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-2)'">
          Stage 1 (&gt;&gt; 2)
        </text>
        <text x="352" y="116" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" :fill="trace.b1 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-2)'">
          shamt[1] = {{ trace.b1 }}
        </text>
        <text x="352" y="146" text-anchor="middle" font-size="9" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          s1={{ bin8(trace.s1) }}
        </text>
        <text x="352" y="174" text-anchor="middle" font-size="8.5" fill="var(--vp-c-text-2)">
          {{ trace.b1 ? 'shifted 2' : 'bypassed' }}
        </text>

        <!-- Stage 2: >> 4 -->
        <line x1="392" y1="135" x2="410" y2="135" stroke="var(--vp-c-brand-1)" stroke-width="1.5" marker-end="url(#bs-arr-on)" />
        <rect
          x="412"
          y="74"
          width="80"
          height="122"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="trace.b2 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="trace.b2 ? 1.8 : 1.1"
        />
        <text x="452" y="96" text-anchor="middle" font-size="10" font-weight="700" :fill="trace.b2 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-2)'">
          Stage 2 (&gt;&gt; 4)
        </text>
        <text x="452" y="116" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" :fill="trace.b2 ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-2)'">
          shamt[2] = {{ trace.b2 }}
        </text>
        <text x="452" y="146" text-anchor="middle" font-size="9" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          s2={{ bin8(trace.s2) }}
        </text>
        <text x="452" y="174" text-anchor="middle" font-size="8.5" fill="var(--vp-c-text-2)">
          {{ trace.b2 ? 'shifted 4' : 'bypassed' }}
        </text>

        <!-- Output Reversal -->
        <line x1="492" y1="135" x2="510" y2="135" stroke="var(--vp-c-brand-1)" stroke-width="1.5" marker-end="url(#bs-arr-on)" />
        <rect
          x="512"
          y="74"
          width="74"
          height="122"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="trace.isLeft ? 'var(--hw-amber)' : 'var(--vp-c-divider)'"
          :stroke-width="trace.isLeft ? 1.8 : 1.1"
        />
        <text x="549" y="96" text-anchor="middle" font-size="9.5" font-weight="700" :fill="trace.isLeft ? 'var(--hw-amber)' : 'var(--vp-c-text-2)'">
          {{ trace.isLeft ? 'Un-Rev' : 'Pass' }}
        </text>
        <text x="549" y="114" text-anchor="middle" font-size="9" fill="var(--vp-c-text-2)">
          {{ trace.isLeft ? 's2[7-i]' : 's2[i]' }}
        </text>
        <text x="549" y="146" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ bin8(trace.shiftOut) }}
        </text>
        <text x="549" y="174" text-anchor="middle" font-size="8.5" fill="var(--vp-c-text-2)">8 MUXes</text>

        <!-- Output Box -->
        <line x1="586" y1="135" x2="600" y2="135" stroke="var(--vp-c-brand-1)" stroke-width="1.5" marker-end="url(#bs-arr-on)" />
        <rect x="602" y="80" width="90" height="110" rx="7" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.8" />
        <text x="647" y="102" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-brand-1)">shift_out</text>
        <text x="647" y="122" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Bits 7..0</text>
        <text x="647" y="148" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          {{ bin8(trace.shiftOut) }}
        </text>
        <text x="647" y="170" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          0x{{ trace.shiftOut.toString(16).toUpperCase().padStart(2, '0') }}
        </text>

        <!-- Summary Footer -->
        <rect x="8" y="218" width="684" height="50" rx="7" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="350" y="238" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          shamt = {{ shamt }} = ({{ trace.b2 }} &lt;&lt; 2) | ({{ trace.b1 }} &lt;&lt; 1) | ({{ trace.b0 }} &lt;&lt; 0)
        </text>
        <text x="350" y="256" text-anchor="middle" font-size="10" fill="var(--vp-c-text-2)">
          32-bit hardware scales this cascade to 5 shift stages (160 MUXes + 64 reversal MUXes) instead of 992 per direction.
        </text>
      </svg>
    </div>
  </div>
</template>
