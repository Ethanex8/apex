<!--
  Purpose: Interactive 32-bit lane-strip diagram illustrating +0x800 rounding bias across the Bit 12 | Bit 11
           seam for lui + addi constant synthesis without carry vs. with carry propagation.
  Usage:   Embedded as <LuiBiasCarryDiagram /> in Chapter 1 Section 4.4.
  Outputs: Mobile result strip, case toggle, 32-bit lane strip with Bit 12/11 seam, and carry arrow.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

interface BiasCase {
  id: string
  label: string
  targetHex: string
  rawHi20: string
  bit11: 0 | 1
  lo12Hex: string
  lo12Signed: string
  biasedHex: string
  hiLuiHex: string
  asm: string
  explain: string
}

const cases: BiasCase[] = [
  {
    id: 'nocarry',
    label: 'Bit 11 = 0 (0x1234_5123)',
    targetHex: '0x1234_5123',
    rawHi20: '0x12345',
    bit11: 0,
    lo12Hex: '0x123',
    lo12Signed: '+291',
    biasedHex: '0x1234_5923',
    hiLuiHex: '0x12345',
    asm: 'lui x5, 0x12345  ;  addi x5, x5, 291  →  0x1234_5000 + 291',
    explain: 'Step 1 extracts lo12 = 0x123 (+291). Step 2 adds 0x800 (0x123 + 0x800 = 0x923 < 0x1000), so zero carry crosses into Bit 12 and hi_lui stays 0x12345.',
  },
  {
    id: 'carry',
    label: 'Bit 11 = 1 (0x1234_5ABC)',
    targetHex: '0x1234_5ABC',
    rawHi20: '0x12345',
    bit11: 1,
    lo12Hex: '0xABC',
    lo12Signed: '−1,348 (−0x544)',
    biasedHex: '0x1234_62BC',
    hiLuiHex: '0x12346',
    asm: 'lui x5, 0x12346  ;  addi x5, x5, -1348  →  0x1234_6000 − 0x544',
    explain: 'Step 1 extracts lo12 = 0xABC (−0x544). Step 2 adds 0x800, propagating +1 across the Bit 11 | Bit 12 seam to pre-promote hi_lui to 0x12346.',
  },
  {
    id: 'wrap',
    label: 'Wrap Edge (0xFFFF_F800)',
    targetHex: '0xFFFF_F800',
    rawHi20: '0xFFFFF',
    bit11: 1,
    lo12Hex: '0x800',
    lo12Signed: '−2,048 (−0x800)',
    biasedHex: '0x0000_0000',
    hiLuiHex: '0x00000',
    asm: 'lui x5, 0x00000  ;  addi x5, x5, -2048  →  0 + (−2,048)',
    explain: 'Step 1 extracts lo12 = 0x800 (−2,048). Step 2 wraps 0xFFFF_F800 + 0x800 modulo 2³² cleanly onto hi_lui = 0x00000.',
  },
]

const selectedId = ref<string>('carry')
const cur = computed(() => cases.find((c) => c.id === selectedId.value) ?? cases[1])
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">32-Bit Constant Split Carry Bias (+0x800 across Bit 11 → Bit 12)</div>
    </div>
    <p class="hw-widget-subtitle">
      Switch between Bit 11 = 0, Bit 11 = 1, and wraparound edges to follow Step 1 (<code class="hw-mono">lo12</code>) and Step 2 (<code class="hw-mono">hi_lui</code>) across the 32-bit lane seam.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--vp-c-text-1)">
        Target = {{ cur.targetHex }}
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-ctrl)">
        Step 1: lo12 = {{ cur.lo12Hex }} ({{ cur.lo12Signed }})
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-active)">
        Step 2: hi_lui = {{ cur.hiLuiHex }} (carry +{{ cur.bit11 }})
      </span>
    </div>

    <div style="margin-bottom: 10px">
      <select v-model="selectedId" class="hw-preset-select" aria-label="Select 32-bit constant split case">
        <option v-for="c in cases" :key="c.id" :value="c.id">{{ c.label }}</option>
      </select>
      <div class="hw-preset-pills is-collapsible">
        <button
          v-for="c in cases"
          :key="c.id"
          type="button"
          class="hw-btn hw-mono"
          :class="{ active: selectedId === c.id }"
          @click="selectedId = c.id"
        >
          {{ c.label }}
        </button>
      </div>
    </div>

    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to trace Bits 31..12, Bit 11 seam carry, and Bits 11..0</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 680 232"
        class="hw-svg-diagram"
        style="min-width: 550px"
        role="img"
        aria-label="32-bit lane strip showing Bits 31..12 and Bits 11..0 separated at Bit 12/Bit 11 seam with +0x800 carry promotion when Bit 11 equals 1"
      >
        <HwSvgDefs prefix="ch1-lui" />

        <!-- Bit 12 | Bit 11 Seam -->
        <line
          x1="406"
          y1="24"
          x2="406"
          y2="176"
          :stroke="cur.bit11 ? 'var(--hw-sig-critical)' : 'var(--vp-c-divider)'"
          stroke-width="1.8"
          stroke-dasharray="4 3"
        />
        <text x="406" y="16" text-anchor="middle" font-size="10" font-weight="700" :fill="cur.bit11 ? 'var(--hw-sig-critical)' : 'var(--vp-c-text-2)'">
          Bit 12 | Bit 11 Seam
        </text>

        <!-- ROW 1: ORIGINAL 32-BIT TARGET + STEP 1 -->
        <text x="14" y="52" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">Step 1</text>
        <text x="14" y="66" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">Raw lo12</text>

        <rect x="114" y="34" width="284" height="40" rx="6" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.3" />
        <text x="256" y="50" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">
          Bits 31..12 (Raw Upper 20 Bits)
        </text>
        <text x="256" y="67" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ cur.rawHi20 }}
        </text>

        <rect
          x="414"
          y="34"
          width="254"
          height="40"
          rx="6"
          fill="var(--vp-c-bg)"
          :stroke="cur.bit11 ? 'var(--hw-sig-critical)' : 'var(--hw-sig-a)'"
          stroke-width="1.6"
        />
        <text x="541" y="50" text-anchor="middle" font-size="9.5" font-weight="700" :fill="cur.bit11 ? 'var(--hw-sig-critical)' : 'var(--hw-sig-a)'">
          Bits 11..0 (Bit 11 = {{ cur.bit11 }}) → addi lo12
        </text>
        <text x="541" y="67" text-anchor="middle" font-size="11" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ cur.lo12Hex }} ({{ cur.lo12Signed }})
        </text>

        <!-- CARRY CORRIDOR: Only +1 arrow when Bit 11 = 1 -->
        <template v-if="cur.bit11 === 1">
          <path
            d="M 468 118 L 468 94 L 344 94 L 344 118"
            fill="none"
            stroke="var(--hw-sig-active)"
            stroke-width="2.2"
            marker-end="url(#ch1-lui-arrow-active)"
          />
          <rect x="356" y="81" width="100" height="19" rx="4" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.1" />
          <text x="406" y="94" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
            carry +1
          </text>
        </template>
        <text v-else x="406" y="100" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-a)">
          No carry crosses Bit 11 (Bit 11 = 0)
        </text>

        <!-- ROW 2: STEP 2 BIASED +0x800 -->
        <text x="14" y="136" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">Step 2</text>
        <text x="14" y="150" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">+0x800</text>

        <rect x="114" y="120" width="284" height="42" rx="6" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-active)" stroke-width="1.6" />
        <text x="256" y="136" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--hw-sig-active)">
          Bits 31..12 → lui hi_lui {{ cur.bit11 ? '(+1 promoted)' : '(unchanged)' }}
        </text>
        <text x="256" y="154" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          hi_lui = {{ cur.hiLuiHex }}
        </text>

        <rect x="414" y="120" width="254" height="42" rx="6" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.2" stroke-dasharray="4 2" />
        <text x="541" y="136" text-anchor="middle" font-size="9.5" font-weight="700" fill="var(--vp-c-text-2)">
          Biased Sum = {{ cur.biasedHex }}
        </text>
        <text x="541" y="153" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          Low 12 bits dropped; addi keeps {{ cur.lo12Hex }}
        </text>

        <!-- EMITTED TWO-INSTRUCTION PAIR -->
        <rect
          x="14"
          y="180"
          width="654"
          height="36"
          rx="7"
          fill="var(--vp-c-bg)"
          :stroke="cur.bit11 ? 'var(--hw-sig-active)' : 'var(--hw-sig-a)'"
          stroke-width="1.5"
        />
        <text x="341" y="203" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ cur.asm }}
        </text>
      </svg>
    </div>
    <p class="hw-widget-caption">{{ cur.explain }}</p>
  </div>
</template>
