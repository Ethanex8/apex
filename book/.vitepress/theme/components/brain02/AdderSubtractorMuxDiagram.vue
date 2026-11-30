<!--
  Purpose: Interactive SVG datapath diagram for Section 3.1 showing how a single control bit
           `is_sub` switches the shared 33-bit adder between addition (`a + b`) and two's-complement
           subtraction (`a + ~b + 1`).
  Usage:   Embedded as <AdderSubtractorMuxDiagram /> in Chapter 2 Section 3.1.
  Outputs: Operation toggle (ALU_ADD vs ALU_SUB/SLT/SLTU), operand presets, and live SVG trace
           of `b_eff = is_sub ? ~b : b`, Bit-0 carry-in `is_sub`, and `{carry_out, sum}`.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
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
      <div class="hw-widget-title"><span>Shared 33-Bit Adder / Subtractor Datapath (<code class="hw-mono">is_sub</code> Control)</span></div>
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; align-items: center">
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

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect the is_sub inverter MUX and 33-bit adder</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 198"
        class="hw-svg-diagram"
        style="min-width: 530px"
        role="img"
        aria-label="Shared 33-bit adder and subtractor datapath controlled by is_sub"
      >
        <defs>
          <marker id="asm-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-brand-1)" />
          </marker>
          <marker id="asm-arr-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-green)" />
          </marker>
          <marker id="asm-arr-muted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-text-3)" />
          </marker>
          <marker id="asm-arr-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
        </defs>

        <!-- Operand A -->
        <rect x="14" y="20" width="136" height="48" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-green)" stroke-width="1.4" />
        <text x="82" y="39" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-green)">a (Bits 31..0)</text>
        <text x="82" y="57" text-anchor="middle" font-size="10" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">{{ hex32(trace.a) }}</text>
        <line x1="150" y1="44" x2="314" y2="56" stroke="var(--hw-green)" stroke-width="1.6" marker-end="url(#asm-arr-green)" />

        <!-- Operand B & ~B inverter branch -->
        <rect x="14" y="92" width="114" height="52" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-purple)" stroke-width="1.4" />
        <text x="71" y="110" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-purple)">b (Bits 31..0)</text>
        <text x="71" y="129" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">{{ hex32(trace.b) }}</text>

        <!-- Bypass branch (pin 0) and explicit NOT inverter branch (pin 1) -->
        <line x1="128" y1="104" x2="216" y2="104" :stroke="!isSub ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'" :stroke-width="!isSub ? 2 : 1.2" :marker-end="!isSub ? 'url(#asm-arr)' : 'url(#asm-arr-muted)'" />
        <circle cx="144" cy="104" r="2.8" fill="var(--hw-purple)" />
        <path d="M 144 104 L 144 132 L 156 132" fill="none" stroke="var(--hw-purple)" stroke-width="1.4" />
        <LogicGateSymbol
          type="NOT"
          :x="158"
          :y="119"
          :width="32"
          :height="26"
          :stroke="isSub ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-2)'"
        />
        <line x1="190" y1="132" x2="216" y2="132" :stroke="isSub ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'" :stroke-width="isSub ? 2 : 1.2" :marker-end="isSub ? 'url(#asm-arr)' : 'url(#asm-arr-muted)'" />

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

        <!-- b_eff wire -->
        <line x1="270" y1="118" x2="314" y2="108" stroke="var(--vp-c-brand-1)" stroke-width="1.8" marker-end="url(#asm-arr)" />
        <text x="292" y="96" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">b_eff</text>

        <!-- is_sub Control Wire feeding BOTH MUX and Bit-0 Carry-In -->
        <path d="M 150 176 L 245 176 L 245 147" fill="none" stroke="var(--hw-amber)" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#asm-arr-amber)" />
        <path d="M 245 176 L 409 176 L 409 138" fill="none" stroke="var(--hw-amber)" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#asm-arr-amber)" />
        <text x="96" y="180" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          is_sub = {{ trace.cIn }}
        </text>
        <text x="456" y="168" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          Bit-0 c_in = {{ trace.cIn }}
        </text>

        <!-- Shared 33-Bit Adder -->
        <rect x="318" y="34" width="186" height="100" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.8" />
        <text x="411" y="58" text-anchor="middle" font-size="11" font-weight="700" fill="var(--vp-c-brand-1)">33-Bit Shared Adder</text>
        <text x="411" y="78" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          a + b_eff + {{ trace.cIn }}
        </text>
        <text x="411" y="98" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          b_eff = {{ hex32(trace.bEff) }}
        </text>
        <text x="411" y="118" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          33rd cell holds carry_out
        </text>

        <!-- Result Outputs -->
        <line x1="504" y1="84" x2="534" y2="84" stroke="var(--vp-c-brand-1)" stroke-width="1.8" marker-end="url(#asm-arr)" />
        <rect x="538" y="38" width="128" height="92" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.6" />
        <text x="602" y="60" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">{carry_out, sum}</text>
        <text x="602" y="84" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          {{ hex32(trace.sum) }}
        </text>
        <text x="602" y="108" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          carry_out = {{ trace.carryOut }}
        </text>
      </svg>
    </div>
  </div>
</template>
