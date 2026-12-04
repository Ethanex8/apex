<!--
  Purpose: Interactive 16-entry circular FIFO ring visualizer demonstrating wr_ptr, rd_ptr,
           5-bit count, full/empty status flags, and simultaneous push+pop wraparound.
  Usage:   Embedded as <CircularFifoVisualizer /> in Chapter 3 Section 4.
  Outputs: Push, Pop, Push+Pop, Fill, and Reset controls with live status strip and 16-slot SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { fmtHexByte } from '../../lib/bitFormat.ts'

const DEPTH = 16
const slots = ref<(string | null)[]>(Array.from({ length: DEPTH }, (_, i) => (i < 3 ? fmtHexByte(0x41 + i) : null)))
const wrPtr = ref<number>(3)
const rdPtr = ref<number>(0)
const count = ref<number>(3)
const nextByte = ref<number>(0x44)
const lastNote = ref<string>('Initialized with 3 queued bytes (0x41..0x43).')

const isEmpty = computed(() => count.value === 0)
const isFull = computed(() => count.value === DEPTH)

/** Enqueue next byte at `wrPtr` unless FIFO is already full. */
function pushByte(): void {
  if (isFull.value) {
    lastNote.value = 'Push blocked: FIFO is full (count = 16); incoming byte dropped / overrun.'
    return
  }
  const tag = fmtHexByte(nextByte.value)
  const copy = [...slots.value]
  copy[wrPtr.value] = tag
  slots.value = copy
  wrPtr.value = (wrPtr.value + 1) % DEPTH
  count.value += 1
  nextByte.value = (nextByte.value + 1) & 0xff
  lastNote.value = `Pushed ${tag}: wr_ptr wrapped to ${wrPtr.value}, count = ${count.value}.`
}

/** Dequeue oldest byte from `rdPtr` unless FIFO is empty. */
function popByte(): void {
  if (isEmpty.value) {
    lastNote.value = 'Pop ignored: FIFO is empty (count = 0).'
    return
  }
  const popped = slots.value[rdPtr.value]
  const copy = [...slots.value]
  copy[rdPtr.value] = null
  slots.value = copy
  rdPtr.value = (rdPtr.value + 1) % DEPTH
  count.value -= 1
  lastNote.value = `Popped ${popped}: rd_ptr wrapped to ${rdPtr.value}, count = ${count.value}.`
}

/** Execute simultaneous pop (`rdPtr`) and push (`wrPtr`) preserving constant occupancy. */
function pushAndPop(): void {
  if (isEmpty.value) {
    pushByte()
    return
  }
  const popped = slots.value[rdPtr.value]
  const tag = fmtHexByte(nextByte.value)
  const copy = [...slots.value]
  copy[rdPtr.value] = null
  copy[wrPtr.value] = tag
  slots.value = copy
  rdPtr.value = (rdPtr.value + 1) % DEPTH
  wrPtr.value = (wrPtr.value + 1) % DEPTH
  nextByte.value = (nextByte.value + 1) & 0xff
  lastNote.value = `Simultaneous pop (${popped}) + push (${tag}): count stays ${count.value}!`
}

/** Fill remaining empty slots up to `DEPTH` to demonstrate full pointer equality (`wrPtr === rdPtr`). */
function fillFifo(): void {
  const copy = [...slots.value]
  while (count.value < DEPTH) {
    const tag = fmtHexByte(nextByte.value)
    copy[wrPtr.value] = tag
    wrPtr.value = (wrPtr.value + 1) % DEPTH
    count.value += 1
    nextByte.value = (nextByte.value + 1) & 0xff
  }
  slots.value = copy
  lastNote.value = 'Filled to 16 entries: wr_ptr == rd_ptr with count = 16 (FIFO full).'
}

/** Reset pointers, slots, and byte generator to empty initial state. */
function resetFifo(): void {
  slots.value = Array.from({ length: DEPTH }, () => null)
  wrPtr.value = 0
  rdPtr.value = 0
  count.value = 0
  nextByte.value = 0x41
  lastNote.value = 'Reset pointers and count to 0 (wr_ptr == rd_ptr with count = 0 -> empty).'
}
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">16-Entry Circular Byte FIFO (Pointers &amp; Count)</div>
    </div>
    <div class="hw-widget-subtitle">
      Step through Push, Pop, Fill, and Simultaneous Push+Pop to see how 4-bit wraparound pointers and a 5-bit count distinguish empty from full
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
      <button type="button" class="hw-btn hw-mono" @click="pushByte()">Push Byte</button>
      <button type="button" class="hw-btn hw-mono" @click="popByte()">Pop Byte</button>
      <button type="button" class="hw-btn hw-mono active" @click="pushAndPop()">Simultaneous Push + Pop</button>
      <button type="button" class="hw-btn hw-mono" @click="fillFifo()">Fill to 16</button>
      <button type="button" class="hw-btn hw-mono" @click="resetFifo()">Reset</button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-a); font-weight: 700">wr_ptr = {{ wrPtr }}</span>
      <span style="color: var(--hw-sig-b); font-weight: 700">rd_ptr = {{ rdPtr }}</span>
      <span>count = <strong>{{ count }} / 16</strong></span>
      <span :style="{ color: isFull ? 'var(--hw-sig-critical)' : isEmpty ? 'var(--hw-sig-ctrl)' : 'var(--hw-sig-active)', fontWeight: 700 }">
        {{ isFull ? 'FULL (count = 16)' : isEmpty ? 'EMPTY (count = 0)' : 'PARTIAL' }}
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect all 16 FIFO slots</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 672 128"
        class="hw-svg-diagram"
        style="min-width: 540px"
        role="img"
        aria-label="Sixteen-slot circular FIFO memory array showing wr_ptr, rd_ptr, and occupancy count"
      >
        <rect x="4" y="4" width="664" height="120" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <g v-for="(val, idx) in slots" :key="idx">
          <rect
            :x="16 + idx * 40"
            y="42"
            width="36"
            height="42"
            rx="4"
            :fill="val ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg-soft)'"
            :stroke="idx === wrPtr && idx === rdPtr ? 'var(--hw-sig-ctrl)' : idx === wrPtr ? 'var(--hw-sig-a)' : idx === rdPtr ? 'var(--hw-sig-b)' : 'var(--vp-c-divider)'"
            :stroke-width="idx === wrPtr || idx === rdPtr ? 2 : 1"
          />
          <text
            :x="34 + idx * 40"
            y="34"
            text-anchor="middle"
            font-size="10"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-2)"
          >
            {{ idx }}
          </text>
          <text
            :x="34 + idx * 40"
            y="67"
            text-anchor="middle"
            font-size="10"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="val ? 'var(--vp-c-text-1)' : 'var(--vp-c-text-3)'"
          >
            {{ val ?? '--' }}
          </text>

          <text
            v-if="idx === wrPtr"
            :x="34 + idx * 40"
            y="100"
            text-anchor="middle"
            font-size="10"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            fill="var(--hw-sig-a)"
          >
            WR
          </text>
          <text
            v-if="idx === rdPtr"
            :x="34 + idx * 40"
            :y="idx === wrPtr ? 114 : 100"
            text-anchor="middle"
            font-size="10"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            fill="var(--hw-sig-b)"
          >
            RD
          </text>
        </g>
      </svg>
    </div>
    <div style="font-size: 12px; color: var(--vp-c-text-2); margin-top: 4px">{{ lastNote }}</div>
  </div>
</template>
