<!--
  Purpose: Larger, high-contrast 16-slot unsigned modular clock visualizer (>=11px ring labels).
  Usage:   Embedded as <UnsignedClockRing /> in Chapter 1 Section 2.4.
  Outputs: Mobile result strip, step +/-1/+/-16 controls, and clickable 16-slot modular ring.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

interface PresetCase {
  label: string
  x: number
  expr: string
}

const presets: PresetCase[] = [
  { label: 'x = 18', x: 18, expr: '11 + 7 = 18' },
  { label: 'x = 2', x: 2, expr: '2 (base slot)' },
  { label: 'x = −5', x: -5, expr: 'Step back 5 from 0' },
  { label: 'x = 34', x: 34, expr: '2 full laps + 2' },
]

const rawX = ref<number>(18)
const exprNote = ref<string>('11 + 7 = 18')

function mod16(val: number): number {
  return ((val % 16) + 16) % 16
}

const remainder = computed(() => mod16(rawX.value))
const quotient = computed(() => Math.floor(rawX.value / 16))
const remainderBits = computed(() => remainder.value.toString(2).padStart(4, '0'))

function selectPreset(p: PresetCase) {
  rawX.value = p.x
  exprNote.value = p.expr
}

function stepBy(delta: number) {
  rawX.value += delta
  exprNote.value = `Stepped to ${rawX.value}`
}

function pickSlot(slot: number) {
  rawX.value = slot
  exprNote.value = `Slot ${slot} (${slot.toString(2).padStart(4, '0')})`
}

const SVG_SIZE = 290
const CENTER = 145
const RADIUS = 108

const clockSlots = computed(() =>
  Array.from({ length: 16 }, (_, r) => {
    const angle = (r / 16) * Math.PI * 2 - Math.PI / 2
    return {
      r,
      bits: r.toString(2).padStart(4, '0'),
      x: CENTER + RADIUS * Math.cos(angle),
      y: CENTER + RADIUS * Math.sin(angle),
    }
  }),
)
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">16-Slot Unsigned Modular Clock (Modulo 16)</div>
    </div>
    <p class="hw-widget-subtitle">
      Every multiple of 16 completes a clockwise lap and lands back on the same residue slot. Click any slot directly or step by ±1 and ±16.
    </p>

    <div class="hw-result-strip">
      <span class="hw-mono" style="font-weight: 700; color: var(--vp-c-text-1)">
        {{ rawX }} = ({{ quotient }}) × 16 + {{ remainder }}
      </span>
      <span class="hw-mono" style="font-weight: 700; color: var(--hw-sig-active)">
        Bits 3..0 = {{ remainderBits }} (slot {{ remainder }})
      </span>
      <span class="hw-mono" style="color: var(--vp-c-text-2)">
        {{ rawX }} ≡ {{ remainder }} (mod 16)
      </span>
    </div>

    <div class="hw-preset-pills" style="margin-bottom: 10px">
      <button
        v-for="p in presets"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: rawX === p.x }"
        @click="selectPreset(p)"
      >
        {{ p.label }}
      </button>
    </div>

    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; align-items: center">
      <div style="display: flex; flex-direction: column; gap: 10px">
        <div class="hw-card">
          <div class="hw-label">Integer Input (x)</div>
          <div class="hw-mono" style="font-size: 18px; font-weight: 700; margin: 4px 0">
            x = {{ rawX }}
            <span style="font-size: 12px; font-weight: 400; color: var(--vp-c-text-2)">({{ exprNote }})</span>
          </div>
          <div style="display: flex; gap: 6px; flex-wrap: wrap; margin-top: 6px">
            <button type="button" class="hw-btn hw-mono" @click="stepBy(-16)">−16 (−1 lap)</button>
            <button type="button" class="hw-btn hw-mono" @click="stepBy(-1)">−1</button>
            <button type="button" class="hw-btn hw-mono" @click="stepBy(1)">+1</button>
            <button type="button" class="hw-btn hw-mono" @click="stepBy(16)">+16 (+1 lap)</button>
          </div>
        </div>

        <div class="hw-card" style="border-color: var(--hw-sig-active)">
          <div class="hw-label">Euclidean Division (m = 16)</div>
          <div class="hw-mono" style="font-size: 14px; font-weight: 600; margin: 4px 0">
            {{ rawX }} = ({{ quotient }}) × 16 +
            <span style="color: var(--hw-sig-active); font-weight: 700">{{ remainder }}</span>
          </div>
          <div style="font-size: 12.5px; color: var(--vp-c-text-2)">
            <strong>Residue Class:</strong>
            <code class="hw-mono" style="margin-left: 4px">{{ rawX }} ≡ {{ remainder }} (mod 16)</code>
          </div>
        </div>
      </div>

      <div style="display: flex; flex-direction: column; align-items: center">
        <svg :viewBox="`0 0 ${SVG_SIZE} ${SVG_SIZE}`" style="width: 280px; height: 280px; max-width: 100%" role="img" aria-label="16-slot modulo-16 circular dial highlighting the active residue slot">
          <circle :cx="CENTER" :cy="CENTER" :r="RADIUS" fill="none" stroke="currentColor" stroke-opacity="0.16" stroke-width="1.5" />
          <g v-for="slot in clockSlots" :key="slot.r" style="cursor: pointer" @click="pickSlot(slot.r)">
            <circle
              :cx="slot.x"
              :cy="slot.y"
              :r="slot.r === remainder ? 18 : 14"
              :fill="slot.r === remainder ? 'var(--hw-sig-active)' : 'var(--vp-c-bg)'"
              :stroke="slot.r === remainder ? 'var(--hw-sig-active)' : 'currentColor'"
              :stroke-opacity="slot.r === remainder ? 1 : 0.28"
              stroke-width="1.5"
            />
            <text
              :x="slot.x"
              :y="slot.y + 4"
              text-anchor="middle"
              font-size="11.5"
              font-family="var(--vp-font-family-mono)"
              :font-weight="slot.r === remainder ? '700' : '600'"
              :fill="slot.r === remainder ? 'var(--vp-c-bg)' : 'currentColor'"
            >
              {{ slot.r }}
            </text>
          </g>
          <text :x="CENTER" :y="CENTER - 6" text-anchor="middle" font-size="12" font-weight="700" fill="var(--vp-c-text-1)">
            mod 16
          </text>
          <text :x="CENTER" :y="CENTER + 14" text-anchor="middle" font-size="12" font-family="var(--vp-font-family-mono)" font-weight="700" fill="var(--hw-sig-active)">
            slot {{ remainder }} ({{ remainderBits }})
          </text>
        </svg>
      </div>
    </div>
    <p class="hw-widget-caption">
      Slot 15 wraps straight back to 0: any two integers separated by 16k belong to the exact same residue class modulo 16.
    </p>
  </div>
</template>
