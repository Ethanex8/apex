<!--
  Purpose: Enlarged 4-bit two's-complement shared addition clock with swept +B clockwise arc
           and >=11px inner/outer slot labels.
  Usage:   Embedded as <ModularRingAdder /> in Chapter 1 Section 2.5.
  Outputs: Mobile result strip, BitToggleRow operands, swept +B arc, and concentric mod-16 dial.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import BitToggleRow from '../symbols/BitToggleRow.vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'

const NIBBLE_MASK = 0xf
const MODULUS_4BIT = 16
const SIGN_BIT_4 = 0x8
const SIGNED4_MIN = -8
const SIGNED4_MAX = 7
const UNSIGNED4_MAX = 15

const SVG_CENTER = 178
const SVG_SIZE = SVG_CENTER * 2
const ARC_RADIUS = 82
const INNER_RING_RADIUS = 114
const OUTER_RING_RADIUS = 148

const aBits = ref<number>(0b1011)
const bBits = ref<number>(0b0011)

const presets = [
  { label: '−5 + (+3) = −2', a: 0b1011, b: 0b0011 },
  { label: '+7 + (+2) wraps to −7', a: 0b0111, b: 0b0010 },
  { label: '−1 + (+1) = 0', a: 0b1111, b: 0b0001 },
  { label: '+5 + (+4) = −7', a: 0b0101, b: 0b0100 },
]

function mask4(u: number): number {
  return u & NIBBLE_MASK
}

function toSigned4(u: number): number {
  const v = mask4(u)
  return v & SIGN_BIT_4 ? v - MODULUS_4BIT : v
}

function fmtS4(s: number): string {
  return s > 0 ? `+${s}` : `${s}`
}

function bin4(u: number): string {
  return mask4(u).toString(2).padStart(4, '0')
}

const aU4 = computed(() => mask4(aBits.value))
const bU4 = computed(() => mask4(bBits.value))
const aS4 = computed(() => toSigned4(aU4.value))
const bS4 = computed(() => toSigned4(bU4.value))

const rawSumU = computed(() => aU4.value + bU4.value)
const rawSumS = computed(() => aS4.value + bS4.value)
const sumBits4 = computed(() => mask4(rawSumU.value))
const sumS4 = computed(() => toSigned4(sumBits4.value))
const unsignedOverflow = computed(() => rawSumU.value > UNSIGNED4_MAX)
const signedOverflow = computed(() => rawSumS.value < SIGNED4_MIN || rawSumS.value > SIGNED4_MAX)

const wheelSlots = computed(() =>
  Array.from({ length: MODULUS_4BIT }, (_, u) => {
    const angle = (u / MODULUS_4BIT) * Math.PI * 2 - Math.PI / 2
    return {
      u,
      s: toSigned4(u),
      innerX: SVG_CENTER + INNER_RING_RADIUS * Math.cos(angle),
      innerY: SVG_CENTER + INNER_RING_RADIUS * Math.sin(angle),
      outerX: SVG_CENTER + OUTER_RING_RADIUS * Math.cos(angle),
      outerY: SVG_CENTER + OUTER_RING_RADIUS * Math.sin(angle),
    }
  }),
)

const sweptArcPath = computed(() => {
  const steps = bU4.value
  if (steps === 0) return ''
  const aStart = (aU4.value / MODULUS_4BIT) * Math.PI * 2 - Math.PI / 2
  const angleSpan = (steps / MODULUS_4BIT) * Math.PI * 2
  const effectiveSpan = steps === MODULUS_4BIT ? angleSpan - 0.05 : angleSpan
  const aEnd = aStart + effectiveSpan
  const x1 = SVG_CENTER + ARC_RADIUS * Math.cos(aStart)
  const y1 = SVG_CENTER + ARC_RADIUS * Math.sin(aStart)
  const x2 = SVG_CENTER + ARC_RADIUS * Math.cos(aEnd)
  const y2 = SVG_CENTER + ARC_RADIUS * Math.sin(aEnd)
  const largeArc = effectiveSpan > Math.PI ? 1 : 0
  return `M ${x1.toFixed(1)} ${y1.toFixed(1)} A ${ARC_RADIUS} ${ARC_RADIUS} 0 ${largeArc} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}`
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">4-Bit Two's-Complement Shared Addition Clock</div>
    </div>
    <p class="hw-widget-subtitle">
      Outer labels show unsigned <code class="hw-mono">U₄</code> (0..15) and inner slots show signed <code class="hw-mono">S₄</code> (−8..+7); adding B steps clockwise along the swept +B arc for both.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-active)">
        {{ bin4(aU4) }} + {{ bin4(bU4) }} = {{ bin4(sumBits4) }}
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-a)">
        U₄: {{ aU4 }} + {{ bU4 }} → {{ sumBits4 }} {{ unsignedOverflow ? `(wrapped ${rawSumU})` : '' }}
      </span>
      <span class="hw-mono" style="font-weight: 700" :style="{ color: signedOverflow ? 'var(--hw-sig-critical)' : 'var(--hw-sig-a)' }">
        S₄: ({{ fmtS4(aS4) }}) + ({{ fmtS4(bS4) }}) → {{ fmtS4(sumS4) }} {{ signedOverflow ? '(signed overflow)' : '(exact)' }}
      </span>
    </div>

    <div style="display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px">
      <div class="hw-preset-pills">
        <button
          v-for="p in presets"
          :key="p.label"
          type="button"
          class="hw-btn hw-mono"
          :class="{ active: aU4 === p.a && bU4 === p.b }"
          @click="aBits = p.a; bBits = p.b"
        >
          {{ p.label }}
        </button>
      </div>
      <div style="display: flex; flex-wrap: wrap; gap: 10px 18px">
        <BitToggleRow v-model="aBits" label="Operand A" bit-prefix="a" accent-color="var(--hw-sig-a)" />
        <BitToggleRow v-model="bBits" label="Operand B" bit-prefix="b" accent-color="var(--hw-sig-ctrl)" />
      </div>
    </div>

    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px; align-items: center">
      <div class="hw-card" style="border-color: var(--hw-sig-active)">
        <div class="hw-label">Modular Ring Equivalence (mod 16)</div>
        <div class="hw-mono" style="font-size: 15px; font-weight: 700; margin: 6px 0">
          {{ bin4(aU4) }} + {{ bin4(bU4) }} = <span style="color: var(--hw-sig-active)">{{ bin4(sumBits4) }}</span>
        </div>
        <div style="font-size: 12.5px; color: var(--vp-c-text-2); display: flex; flex-direction: column; gap: 5px">
          <div>
            <strong>Operand A:</strong> <code class="hw-mono">U₄ = {{ aU4 }}</code> · <code class="hw-mono">S₄ = {{ fmtS4(aS4) }}</code> (<code class="hw-mono">{{ bin4(aU4) }}</code>)
          </div>
          <div>
            <strong>Step +B:</strong> {{ bU4 }} clockwise steps (<code class="hw-mono">S₄ = {{ fmtS4(bS4) }}</code>)
          </div>
          <div>
            <strong>Unsigned Result:</strong> <code class="hw-mono">{{ aU4 }} + {{ bU4 }} ≡ {{ sumBits4 }} (mod 16)</code>
          </div>
          <div>
            <strong>Signed Result:</strong> <code class="hw-mono">({{ fmtS4(aS4) }}) + ({{ fmtS4(bS4) }}) ≡ {{ fmtS4(sumS4) }} (mod 16)</code>
          </div>
        </div>
      </div>

      <div style="display: flex; flex-direction: column; align-items: center; gap: 6px">
        <svg :viewBox="`0 0 ${SVG_SIZE} ${SVG_SIZE}`" style="width: 310px; height: 310px; max-width: 100%" role="img" aria-label="4-bit dual-ring modular clock with outer unsigned labels, inner signed slots, and clockwise +B arc">
          <HwSvgDefs prefix="ch1-ring" />

          <circle :cx="SVG_CENTER" :cy="SVG_CENTER" :r="INNER_RING_RADIUS" fill="none" stroke="currentColor" stroke-opacity="0.16" stroke-width="1.5" />

          <!-- Swept +B clockwise arc from A to A + B -->
          <path
            v-if="sweptArcPath"
            :d="sweptArcPath"
            fill="none"
            stroke="var(--hw-sig-ctrl)"
            stroke-width="2.6"
            stroke-dasharray="4 2"
            marker-end="url(#ch1-ring-arrow-ctrl)"
          />

          <g v-for="slot in wheelSlots" :key="slot.u">
            <text
              :x="slot.outerX"
              :y="slot.outerY + 4"
              text-anchor="middle"
              font-size="11"
              font-family="var(--vp-font-family-mono)"
              :font-weight="slot.u === sumBits4 ? '800' : '600'"
              :fill="slot.u === sumBits4 ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
            >
              {{ slot.u }}
            </text>
            <circle
              v-if="slot.u === aU4"
              :cx="slot.innerX"
              :cy="slot.innerY"
              r="18"
              fill="none"
              stroke="var(--hw-sig-a)"
              stroke-width="2.5"
            />
            <circle
              v-if="slot.u === bU4"
              :cx="slot.innerX"
              :cy="slot.innerY"
              r="15"
              fill="none"
              stroke="var(--hw-sig-ctrl)"
              stroke-width="2.5"
            />
            <circle
              :cx="slot.innerX"
              :cy="slot.innerY"
              r="12.5"
              :fill="slot.u === sumBits4 ? 'var(--hw-sig-active)' : 'var(--vp-c-bg)'"
              stroke="currentColor"
              :stroke-opacity="slot.u === sumBits4 ? 0.8 : 0.25"
            />
            <text
              :x="slot.innerX"
              :y="slot.innerY + 4"
              text-anchor="middle"
              font-size="11"
              font-weight="700"
              :fill="slot.u === sumBits4 ? 'var(--vp-c-bg)' : 'currentColor'"
            >
              {{ fmtS4(slot.s) }}
            </text>
          </g>

          <text :x="SVG_CENTER" :y="SVG_CENTER - 16" text-anchor="middle" font-size="11" fill="var(--hw-sig-a)" font-weight="700">
            Green = A ({{ fmtS4(aS4) }} / {{ aU4 }})
          </text>
          <text :x="SVG_CENTER" :y="SVG_CENTER + 2" text-anchor="middle" font-size="11" fill="var(--hw-sig-ctrl)" font-weight="700">
            Amber arc = +{{ bU4 }} steps
          </text>
          <text :x="SVG_CENTER" :y="SVG_CENTER + 20" text-anchor="middle" font-size="11" font-weight="700" fill="var(--hw-sig-active)">
            Sum = {{ fmtS4(sumS4) }} / {{ sumBits4 }} ({{ bin4(sumBits4) }})
          </text>
        </svg>
        <div class="hw-mono" style="font-size: 11px; color: var(--vp-c-text-2); text-align: center">
          Inner ring: Signed (−8..+7) · Outer ring: Unsigned (0..15)
        </div>
      </div>
    </div>
    <p class="hw-widget-caption">
      Stepping past the +7 → −8 seam (<code class="hw-mono">0111 → 1000</code>) flips sign on <code class="hw-mono">S₄</code>, yet the binary dial lands on the exact congruence slot modulo 16.
    </p>
  </div>
</template>
