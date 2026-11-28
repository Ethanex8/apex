<!--
  Purpose: Interactive SVG datapath diagram illustrating how a single 33-bit adder/subtractor
           computes SUB, SLTU (~carry_out), and SLT (sum[31] ^ signed_overflow).
  Usage:   Embedded as <AluComparatorDiagram /> in Chapter 2 Section 3.
  Outputs: Interactive preset selector, operation mode toggle, and SVG flag trace showing
           N, V, C, zero, and final 32-bit comparison/subtraction result.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

type CmpMode = 'SLT' | 'SLTU' | 'SUB'

interface CmpPreset {
  label: string
  a: number
  b: number
  note: string
}

const presets: CmpPreset[] = [
  {
    label: 'INT32_MIN vs +1',
    a: 0x8000_0000,
    b: 0x0000_0001,
    note: 'Signed subtraction wraps positive (N=0), but overflow (V=1) flips N ^ V = 1 so INT32_MIN < 1 holds.',
  },
  {
    label: '0 vs INT32_MIN',
    a: 0x0000_0000,
    b: 0x8000_0000,
    note: '0 - (-2^31) wraps back to 0x8000_0000 (N=1), yet V=1 cancels N so SLT reports 0 < -2^31 is False (0).',
  },
  {
    label: '-1 vs +5',
    a: 0xffff_ffff,
    b: 0x0000_0005,
    note: 'Same bit pattern 0xFFFF_FFFF means -1 (< 5) under SLT=1, yet 4,294,967,295 (> 5) under SLTU=0.',
  },
  {
    label: 'INT32_MAX vs -1',
    a: 0x7fff_ffff,
    b: 0xffff_ffff,
    note: 'Signed max > -1 (SLT=0 via V=1), whereas unsigned 0x7FFF_FFFF < 0xFFFF_FFFF (SLTU=1 via carry_out=0).',
  },
  {
    label: 'Equal (42 vs 42)',
    a: 42,
    b: 42,
    note: 'Equal operands yield sum=0, zero=1, carry_out=1 (no borrow), so both SLT and SLTU output 0.',
  },
]

const selectedPresetIdx = ref<number>(0)
const mode = ref<CmpMode>('SLT')

const activePreset = computed<CmpPreset>(() => presets[selectedPresetIdx.value])

function hex32(val: number): string {
  const u = val >>> 0
  return `0x${u.toString(16).toUpperCase().padStart(8, '0').replace(/(.{4})(.{4})/, '$1_$2')}`
}

function toSigned32(val: number): number {
  return val | 0
}

const evalState = computed(() => {
  const a = activePreset.value.a >>> 0
  const b = activePreset.value.b >>> 0
  const bInv = (~b) >>> 0
  // Use BigInt to keep exact 33rd carry-out bit without 32-bit JS truncation.
  const sum33 = BigInt(a) + BigInt(bInv) + 1n
  const sum = Number(sum33 & 0xffff_ffffn)
  const carryOut = Number((sum33 >> 32n) & 1n)
  const aMsb = (a >>> 31) & 1
  const bMsb = (b >>> 31) & 1
  const nFlag = (sum >>> 31) & 1
  const vFlag = (aMsb ^ bMsb) & (nFlag ^ aMsb)
  const ltSigned = nFlag ^ vFlag
  const ltUnsigned = carryOut ^ 1
  const result = mode.value === 'SLT' ? ltSigned : mode.value === 'SLTU' ? ltUnsigned : sum
  const zero = result === 0 ? 1 : 0
  return {
    a,
    b,
    bInv,
    sum,
    carryOut,
    nFlag,
    vFlag,
    ltSigned,
    ltUnsigned,
    result,
    zero,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Shared 33-Bit Adder/Subtractor and SLT / SLTU Flags</div>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
      <button
        v-for="(p, idx) in presets"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedPresetIdx === idx }"
        @click="selectedPresetIdx = idx"
      >
        {{ p.label }}
      </button>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-bottom: 10px">
      <span class="hw-label" style="margin: 0">Operation:</span>
      <button
        v-for="m in (['SLT', 'SLTU', 'SUB'] as const)"
        :key="m"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: mode === m }"
        @click="mode = m"
      >
        ALU_{{ m }}
      </button>
      <span class="hw-mono" style="font-size: 12px; color: var(--vp-c-text-2); margin-left: 6px">
        signed: {{ toSigned32(evalState.a) }} vs {{ toSigned32(evalState.b) }}
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the 33-bit flag extraction path</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 250"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="33-bit adder/subtractor extracting carry_out for SLTU and sign XOR overflow for SLT"
      >
        <defs>
          <marker id="cmp-arr-brand" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-brand-1)" />
          </marker>
          <marker id="cmp-arr-muted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-text-3)" />
          </marker>
        </defs>

        <!-- Operand A -->
        <rect x="12" y="24" width="142" height="54" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-green)" stroke-width="1.4" />
        <text x="83" y="43" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-green)">a (Bits 31..0)</text>
        <text x="83" y="64" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ hex32(evalState.a) }}
        </text>

        <!-- Operand B & Invert -->
        <rect x="12" y="138" width="142" height="66" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-purple)" stroke-width="1.4" />
        <text x="83" y="156" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-purple)">b (Bits 31..0)</text>
        <text x="83" y="174" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ hex32(evalState.b) }}
        </text>
        <text x="83" y="192" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          ~b = {{ hex32(evalState.bInv) }}
        </text>

        <!-- Wires into 33-bit Adder -->
        <line x1="154" y1="51" x2="212" y2="86" stroke="var(--vp-c-brand-1)" stroke-width="1.6" marker-end="url(#cmp-arr-brand)" />
        <line x1="154" y1="170" x2="212" y2="132" stroke="var(--vp-c-brand-1)" stroke-width="1.6" marker-end="url(#cmp-arr-brand)" />

        <!-- 33-Bit Adder/Subtractor Core -->
        <rect x="216" y="44" width="166" height="140" rx="9" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.8" />
        <text x="299" y="66" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-brand-1)">
          33-Bit Adder (+ c_in=1)
        </text>
        <text x="299" y="86" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {C, sum} = a + ~b + 1
        </text>
        <line x1="228" y1="98" x2="370" y2="98" stroke="var(--vp-c-divider)" />
        <text x="299" y="118" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          sum = {{ hex32(evalState.sum) }}
        </text>
        <text x="299" y="140" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          C (Bit 32) = {{ evalState.carryOut }}
        </text>
        <text x="299" y="158" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--hw-cyan)">
          N (sum[31]) = {{ evalState.nFlag }}
        </text>
        <text x="299" y="174" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--hw-red)">
          V (overflow) = {{ evalState.vFlag }}
        </text>

        <!-- Branch 1: SLTU (~carry_out) -->
        <line
          x1="382"
          y1="72"
          x2="428"
          y2="48"
          :stroke="mode === 'SLTU' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SLTU' ? 2 : 1.2"
          :marker-end="mode === 'SLTU' ? 'url(#cmp-arr-brand)' : 'url(#cmp-arr-muted)'"
        />
        <rect
          x="432"
          y="22"
          width="152"
          height="52"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="mode === 'SLTU' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'SLTU' ? 1.8 : 1"
        />
        <text x="508" y="42" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
          SLTU = ~carry_out
        </text>
        <text x="508" y="61" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          lt_unsigned = {{ evalState.ltUnsigned }}
        </text>

        <!-- Branch 2: SUB (sum) -->
        <line
          x1="382"
          y1="114"
          x2="428"
          y2="114"
          :stroke="mode === 'SUB' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SUB' ? 2 : 1.2"
          :marker-end="mode === 'SUB' ? 'url(#cmp-arr-brand)' : 'url(#cmp-arr-muted)'"
        />
        <rect
          x="432"
          y="88"
          width="152"
          height="52"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="mode === 'SUB' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'SUB' ? 1.8 : 1"
        />
        <text x="508" y="108" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
          SUB (sum[31:0])
        </text>
        <text x="508" y="127" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          {{ hex32(evalState.sum) }}
        </text>

        <!-- Branch 3: SLT (N ^ V) -->
        <line
          x1="382"
          y1="158"
          x2="428"
          y2="180"
          :stroke="mode === 'SLT' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SLT' ? 2 : 1.2"
          :marker-end="mode === 'SLT' ? 'url(#cmp-arr-brand)' : 'url(#cmp-arr-muted)'"
        />
        <rect
          x="432"
          y="154"
          width="152"
          height="52"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="mode === 'SLT' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'SLT' ? 1.8 : 1"
        />
        <text x="508" y="174" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
          SLT = N ^ V
        </text>
        <text x="508" y="193" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          lt_s = {{ evalState.nFlag }} ^ {{ evalState.vFlag }} = {{ evalState.ltSigned }}
        </text>

        <!-- Converging Branch Wires to Final Output Box -->
        <line
          x1="584"
          y1="48"
          x2="610"
          y2="92"
          :stroke="mode === 'SLTU' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SLTU' ? 2 : 1.1"
          :marker-end="mode === 'SLTU' ? 'url(#cmp-arr-brand)' : 'url(#cmp-arr-muted)'"
        />
        <line
          x1="584"
          y1="114"
          x2="610"
          y2="114"
          :stroke="mode === 'SUB' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SUB' ? 2 : 1.1"
          :marker-end="mode === 'SUB' ? 'url(#cmp-arr-brand)' : 'url(#cmp-arr-muted)'"
        />
        <line
          x1="584"
          y1="180"
          x2="610"
          y2="136"
          :stroke="mode === 'SLT' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SLT' ? 2 : 1.1"
          :marker-end="mode === 'SLT' ? 'url(#cmp-arr-brand)' : 'url(#cmp-arr-muted)'"
        />

        <!-- Final Output Box -->
        <rect x="614" y="64" width="76" height="100" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.8" />
        <text x="652" y="86" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">result</text>
        <text x="652" y="110" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          {{ mode === 'SUB' ? hex32(evalState.result).slice(0, 6) : evalState.result }}
        </text>
        <text v-if="mode === 'SUB'" x="652" y="125" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          _{{ hex32(evalState.result).slice(7) }}
        </text>
        <text x="652" y="150" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          zero = {{ evalState.zero }}
        </text>

        <!-- Bottom Explanation Strip -->
        <rect x="12" y="216" width="676" height="26" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" />
        <text x="22" y="233" font-size="10.5" fill="var(--vp-c-text-1)">
          {{ activePreset.note }}
        </text>
      </svg>
    </div>
  </div>
</template>
