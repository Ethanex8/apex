<!--
  Purpose: Interactive SVG datapath diagram showing how control bit is_sub switches the shared
           33-bit adder between addition (a + b) and two's-complement subtraction (a + ~b + 1).
  Usage:   Embedded as <AdderSubtractorMuxDiagram /> in Chapter 2 Section 3.
  Outputs: Control & operand toggles, mobile result strip, and orthogonal-wire datapath SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

const isSub = ref<boolean>(true)
const presetIdx = ref<number>(0)

const presets = [
  { label: '42 vs 10', a: 42, b: 10 },
  { label: '0xFFFF_FFFF vs 1', a: 0xffff_ffff, b: 1 },
  { label: '5 vs 5', a: 5, b: 5 },
]

function hex32(val: number): string {
  const u = val >>> 0
  return `0x${u.toString(16).toUpperCase().padStart(8, '0').replace(/(.{4})(.{4})/, '$1_$2')}`
}

const trace = computed(() => {
  const p = presets[presetIdx.value]
  const a = p.a >>> 0
  const b = p.b >>> 0
  const bInv = (~b) >>> 0
  const bEff = isSub.value ? bInv : b
  const cIn = isSub.value ? 1n : 0n
  const sum33 = BigInt(a) + BigInt(bEff) + cIn
  const sum = Number(sum33 & 0xffff_ffffn)
  const carryOut = Number((sum33 >> 32n) & 1n)
  return { a, b, bInv, bEff, cIn: Number(cIn), sum, carryOut }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Shared 33-Bit Adder / Subtractor Datapath (is_sub Control)</div>
    </div>
    <div class="hw-widget-subtitle">
      Switch is_sub between 0 (ADD) and 1 (SUB / SLT / SLTU) to steer both the ~b MUX and Bit-0 carry-in
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Control:</span>
      <button type="button" class="hw-btn hw-mono" :class="{ active: !isSub }" @click="isSub = false">
        is_sub = 0 (ADD)
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: isSub }" @click="isSub = true">
        is_sub = 1 (SUB / SLT / SLTU)
      </button>
      <span class="hw-label" style="margin: 0 0 0 8px">Operands:</span>
      <button
        v-for="(p, idx) in presets"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: presetIdx === idx }"
        @click="presetIdx = idx"
      >
        {{ p.label }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-a)">a={{ hex32(trace.a) }}</span>
      <span style="color: var(--hw-sig-b)">b_eff={{ hex32(trace.bEff) }}</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">sum={{ hex32(trace.sum) }}</span>
      <span style="color: var(--hw-sig-carry); font-weight: 700">carry_out={{ trace.carryOut }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the is_sub inverter MUX and 33-bit adder</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 206"
        class="hw-svg-diagram"
        style="min-width: 530px"
        role="img"
        aria-label="Shared 33-bit adder and subtractor datapath with orthogonal wires controlled by is_sub"
      >
        <HwSvgDefs prefix="asm" />

        <!-- Operand A routed orthogonally to adder top input -->
        <rect x="14" y="20" width="136" height="48" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-a)" stroke-width="1.4" />
        <text x="82" y="39" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-a)">a (Bits 31..0)</text>
        <text x="82" y="57" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">{{ hex32(trace.a) }}</text>
        <polyline points="150,44 294,44 294,58 314,58" fill="none" stroke="var(--hw-sig-a)" stroke-width="1.6" marker-end="url(#asm-arrow-a)" />

        <!-- Operand B & ~B inverter branch -->
        <rect x="14" y="92" width="114" height="52" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-b)" stroke-width="1.4" />
        <text x="71" y="110" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-b)">b (Bits 31..0)</text>
        <text x="71" y="129" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">{{ hex32(trace.b) }}</text>

        <line
          x1="128"
          y1="104"
          x2="216"
          y2="104"
          :stroke="!isSub ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="!isSub ? 2 : 1.2"
          :marker-end="!isSub ? 'url(#asm-arrow-active)' : 'url(#asm-arrow-muted)'"
        />
        <circle cx="144" cy="104" r="2.8" fill="var(--hw-sig-b)" />
        <polyline points="144,104 144,132 158,132" fill="none" stroke="var(--hw-sig-b)" stroke-width="1.4" />
        <LogicGateSymbol
          type="NOT"
          :x="158"
          :y="119"
          :width="32"
          :height="26"
          :stroke="isSub ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
        />
        <line
          x1="190"
          y1="132"
          x2="216"
          y2="132"
          :stroke="isSub ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="isSub ? 2 : 1.2"
          :marker-end="isSub ? 'url(#asm-arrow-active)' : 'url(#asm-arrow-muted)'"
        />

        <!-- 2:1 Inversion MUX -->
        <LogicGateSymbol
          type="MUX2"
          :x="220"
          :y="84"
          :width="50"
          :height="68"
          :in-labels="['0', '1']"
          label="MUX"
        />

        <!-- b_eff orthogonal wire into adder -->
        <polyline points="270,118 294,118 294,108 314,108" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.8" marker-end="url(#asm-arrow-active)" />
        <text x="294" y="96" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">b_eff</text>

        <!-- is_sub Control Wire feeding BOTH MUX and Bit-0 Carry-In -->
        <polyline points="150,178 245,178 245,148" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#asm-arrow-ctrl)" />
        <circle cx="245" cy="178" r="2.6" fill="var(--hw-sig-ctrl)" />
        <polyline points="245,178 411,178 411,138" fill="none" stroke="var(--hw-sig-ctrl)" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#asm-arrow-ctrl)" />
        <text x="96" y="182" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          is_sub = {{ trace.cIn }}
        </text>
        <text x="466" y="170" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          Bit-0 c₀ = {{ trace.cIn }}
        </text>

        <!-- Shared 33-Bit Adder -->
        <rect x="318" y="34" width="186" height="100" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.8" />
        <text x="411" y="58" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">33-Bit Shared Adder</text>
        <text x="411" y="78" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          a + b_eff + {{ trace.cIn }}
        </text>
        <text x="411" y="98" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          b_eff = {{ hex32(trace.bEff) }}
        </text>
        <text x="411" y="118" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-carry)">
          Bit 32 captures carry_out
        </text>

        <!-- Result Outputs -->
        <line x1="504" y1="84" x2="534" y2="84" stroke="var(--hw-sig-active)" stroke-width="1.8" marker-end="url(#asm-arrow-active)" />
        <rect x="538" y="38" width="128" height="92" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="602" y="60" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">{carry_out, sum}</text>
        <text x="602" y="84" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          {{ hex32(trace.sum) }}
        </text>
        <text x="602" y="108" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-carry)">
          carry_out = {{ trace.carryOut }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      One control signal routes both the bitwise inversion multiplexer and Bit-0 carry-in, sharing a single 33-bit carry chain.
    </div>
  </div>
</template>
