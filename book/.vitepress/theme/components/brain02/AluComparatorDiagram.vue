<!--
  Purpose: Interactive SVG datapath diagram illustrating how outputs from the 33-bit adder/subtractor
           compute SUB, SLTU (not carry_out), and SLT (sum[31] XOR V).
  Usage:   Embedded as <AluComparatorDiagram /> in Chapter 2 Section 3.
  Outputs: Presets, operation selector, mobile-visible result strip, and clean gate-pin comparison paths.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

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
    note: 'Signed subtraction wraps positive (sum[31] = 0), but overflow (V = 1) flips sum[31] ⊕ V = 1 so INT32_MIN < 1 holds.',
  },
  {
    label: '0 vs INT32_MIN',
    a: 0x0000_0000,
    b: 0x8000_0000,
    note: '0 − (−2³¹) wraps to 0x8000_0000 (sum[31] = 1), yet V = 1 cancels it so SLT reports 0 < −2³¹ is False (0).',
  },
  {
    label: '−1 vs +5',
    a: 0xffff_ffff,
    b: 0x0000_0005,
    note: 'Bit pattern 0xFFFF_FFFF means −1 (< 5) under SLT = 1, yet 4,294,967,295 (> 5) under SLTU = 0.',
  },
  {
    label: 'INT32_MAX vs −1',
    a: 0x7fff_ffff,
    b: 0xffff_ffff,
    note: 'Signed max > −1 (SLT = 0 via V = 1), whereas unsigned 0x7FFF_FFFF < 0xFFFF_FFFF (SLTU = 1 via carry_out = 0).',
  },
  {
    label: 'Equal (42 vs 42)',
    a: 42,
    b: 42,
    note: 'Equal operands yield sum = 0, zero = 1, carry_out = 1 (no borrow), so both SLT and SLTU output 0.',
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
  // Keep exact 33rd carry-out bit without 32-bit JS truncation.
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
      <div class="hw-widget-title">Signed Overflow Correction &amp; Comparison Extractor (SLT, SUB, SLTU)</div>
    </div>
    <div class="hw-widget-subtitle">
      Select an edge pair and operation to trace how flags from the 33-bit subtractor drive SLTU, SUB, and SLT
    </div>

    <div class="hw-preset-pills is-collapsible" style="margin-bottom: 8px">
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
    <select v-model="selectedPresetIdx" class="hw-preset-select hw-mono" aria-label="Comparison preset">
      <option v-for="(p, idx) in presets" :key="p.label" :value="idx">{{ p.label }}</option>
    </select>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-bottom: 8px">
      <span class="hw-label" style="margin: 0">Operation:</span>
      <button
        v-for="m in (['SLT', 'SLTU', 'SUB'] as const)"
        :key="m"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: mode === m }"
        @click="mode = m"
      >
        {{ m }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-a)">a={{ hex32(evalState.a) }} ({{ toSigned32(evalState.a) }})</span>
      <span style="color: var(--hw-sig-b)">b={{ hex32(evalState.b) }} ({{ toSigned32(evalState.b) }})</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">
        {{ mode }} result={{ mode === 'SUB' ? hex32(evalState.result) : evalState.result }} (zero={{ evalState.zero }})
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace carry_out, sum[31], and V into the op MUX</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 238"
        class="hw-svg-diagram"
        style="min-width: 560px"
        role="img"
        aria-label="Flag extractor converting 33-bit subtractor outputs carry_out, sum[31], and overflow V into SLTU, SUB, and SLT"
      >
        <HwSvgDefs prefix="cmp" />

        <!-- 33-Bit Subtractor Flag Source (avoids duplicating a/b/inverter shown in AdderSubtractorMuxDiagram) -->
        <rect x="14" y="22" width="194" height="176" rx="9" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.8" />
        <text x="111" y="44" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">
          33-Bit Subtractor Outputs
        </text>
        <text x="111" y="61" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {carry_out, sum} = a + b_eff + 1
        </text>
        <line x1="28" y1="71" x2="194" y2="71" stroke="var(--vp-c-divider)" />

        <text x="28" y="90" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-carry)">
          carry_out (Bit 32) = {{ evalState.carryOut }}
        </text>
        <text x="28" y="122" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          sum = {{ hex32(evalState.sum) }}
        </text>
        <text x="28" y="156" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-state)">
          sum[31] (sign) = {{ evalState.nFlag }}
        </text>
        <text x="28" y="178" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">
          V (overflow) = {{ evalState.vFlag }}
        </text>

        <!-- Branch 1 (Top): SLTU = ~carry_out wired cleanly from carry_out (y=86) into NOT gate pin -->
        <polyline
          points="208,86 236,86 236,47 266,47"
          fill="none"
          :stroke="mode === 'SLTU' ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SLTU' ? 2 : 1.3"
          :marker-end="mode === 'SLTU' ? 'url(#cmp-arrow-ctrl)' : 'url(#cmp-arrow-muted)'"
        />
        <rect
          x="266"
          y="20"
          width="174"
          height="56"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="mode === 'SLTU' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'SLTU' ? 1.8 : 1.1"
        />
        <LogicGateSymbol
          type="NOT"
          :x="284"
          :y="34"
          :width="32"
          :height="26"
          :stroke="mode === 'SLTU' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
        />
        <line x1="266" y1="47" x2="284" y2="47" :stroke="mode === 'SLTU' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <line x1="316" y1="47" x2="332" y2="47" :stroke="mode === 'SLTU' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <text x="384" y="42" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">
          SLTU (¬carry_out)
        </text>
        <text x="384" y="60" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          lt_unsigned = {{ evalState.ltUnsigned }}
        </text>

        <!-- Branch 2 (Middle): SUB = sum[31:0] -->
        <line
          x1="208"
          y1="118"
          x2="262"
          y2="118"
          :stroke="mode === 'SUB' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SUB' ? 2 : 1.3"
          :marker-end="mode === 'SUB' ? 'url(#cmp-arrow-active)' : 'url(#cmp-arrow-muted)'"
        />
        <rect
          x="266"
          y="92"
          width="174"
          height="52"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="mode === 'SUB' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'SUB' ? 1.8 : 1.1"
        />
        <text x="353" y="113" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-1)">
          SUB (sum[31:0])
        </text>
        <text x="353" y="132" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          {{ hex32(evalState.sum) }}
        </text>

        <!-- Branch 3 (Bottom): SLT = sum[31] ^ V wired cleanly into XOR concave pins -->
        <polyline
          points="208,154 252,154 252,175 289,175"
          fill="none"
          :stroke="mode === 'SLT' ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SLT' ? 1.8 : 1.2"
        />
        <polyline
          points="208,176 252,176 252,189 289,189"
          fill="none"
          :stroke="mode === 'SLT' ? 'var(--hw-sig-critical)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SLT' ? 1.8 : 1.2"
        />
        <rect
          x="266"
          y="156"
          width="174"
          height="54"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="mode === 'SLT' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="mode === 'SLT' ? 1.8 : 1.1"
        />
        <!-- Redraw internal pin segments cleanly inside card to XOR back arc -->
        <line x1="266" y1="175" x2="291" y2="175" :stroke="mode === 'SLT' ? 'var(--hw-sig-state)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <line x1="266" y1="189" x2="291" y2="189" :stroke="mode === 'SLT' ? 'var(--hw-sig-critical)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <LogicGateSymbol
          type="XOR"
          :x="284"
          :y="169"
          :width="34"
          :height="26"
          :stroke="mode === 'SLT' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
        />
        <line x1="318" y1="182" x2="332" y2="182" :stroke="mode === 'SLT' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'" stroke-width="1.5" />
        <text x="384" y="176" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-1)">
          SLT (sum[31] ⊕ V)
        </text>
        <text x="384" y="196" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          lt_signed = {{ evalState.ltSigned }}
        </text>

        <!-- Orthogonal Manhattan Wires into Labeled 3-to-1 MUX -->
        <polyline
          points="440,48 476,48 476,94 494,94"
          fill="none"
          :stroke="mode === 'SLTU' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SLTU' ? 2 : 1.2"
          :marker-end="mode === 'SLTU' ? 'url(#cmp-arrow-active)' : 'url(#cmp-arrow-muted)'"
        />
        <line
          x1="440"
          y1="118"
          x2="494"
          y2="118"
          :stroke="mode === 'SUB' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SUB' ? 2 : 1.2"
          :marker-end="mode === 'SUB' ? 'url(#cmp-arrow-active)' : 'url(#cmp-arrow-muted)'"
        />
        <polyline
          points="440,183 476,183 476,142 494,142"
          fill="none"
          :stroke="mode === 'SLT' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="mode === 'SLT' ? 2 : 1.2"
          :marker-end="mode === 'SLT' ? 'url(#cmp-arrow-active)' : 'url(#cmp-arrow-muted)'"
        />

        <!-- 3-to-1 Output MUX with input pin labels + select wire -->
        <LogicGateSymbol
          type="MUX"
          :x="498"
          :y="72"
          :width="64"
          :height="92"
          :in-labels="['SLTU', 'SUB', 'SLT']"
          select-label="op"
          :select-wire="true"
        />
        <line
          x1="562"
          y1="118"
          x2="582"
          y2="118"
          stroke="var(--hw-sig-active)"
          stroke-width="1.8"
          marker-end="url(#cmp-arrow-active)"
        />

        <!-- Final Output Box -->
        <rect x="586" y="72" width="84" height="92" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.8" />
        <text x="628" y="94" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">result</text>
        <text x="628" y="122" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          {{ mode === 'SUB' ? hex32(evalState.result) : evalState.result }}
        </text>
        <text x="628" y="148" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          zero = {{ evalState.zero }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      {{ activePreset.note }}
    </div>
  </div>
</template>
