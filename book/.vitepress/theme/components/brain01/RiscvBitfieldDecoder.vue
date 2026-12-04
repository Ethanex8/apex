<!--
  Purpose: Interactive 32-bit RISC-V instruction bitfield wire decoder with per-bit toggles and live field grouping.
  Usage:   Embedded as <RiscvBitfieldDecoder /> in Chapter 1 Section 2.
  Outputs: Hex input, preset instruction buttons, clickable 32-bit wire grid, color-coded field spans, and Oracle semantics.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { extractBits, fmtHex32, toU32 } from '../../lib/bitFormat.ts'
import { decodeBitfieldView } from '../../lib/rv32BitfieldView.ts'
import { RV32_OPCODE } from '../../lib/rv32Isa.ts'

/** Sample instruction button entry in `<RiscvBitfieldDecoder />`. */
interface PresetInsn {
  label: string
  asm: string
  word: number
}

const presets: PresetInsn[] = [
  { label: 'I-Type: addi', asm: 'addi x1, x0, -5', word: 0xffb00093 },
  { label: 'Shift-Imm: srai', asm: 'srai x7, x1, 1', word: 0x4010d393 },
  { label: 'R-Type: add', asm: 'add x3, x1, x2', word: 0x002081b3 },
  { label: 'R-Type: sub', asm: 'sub x4, x1, x2', word: 0x40208233 },
  { label: 'RV32M: div', asm: 'div x14, x1, x2', word: 0x0220c733 },
  { label: 'Xapex: mac', asm: 'mac x11, x2, x3', word: 0x0031058b },
  { label: 'Load: lh', asm: 'lh x6, 0(x1)', word: 0x00009303 },
  { label: 'S-Type: sw', asm: 'sw x2, 12(x1)', word: 0x0020a623 },
  { label: 'B-Type: blt', asm: 'blt x2, x3, -8', word: 0xfe314ce3 },
  { label: 'U-Type: lui', asm: 'lui x22, 0x12345', word: 0x12345b37 },
  { label: 'J-Type: jal', asm: 'jal x5, +8', word: 0x008002ef },
  { label: 'Zicsr: csrrs', asm: 'csrrs x25, mcause, x0', word: 0x34202cf3 },
]

const insnWord = ref<number>(0xffb00093)
const hexInput = ref<string>('0xFFB00093')

/** Load a preset 32-bit instruction word and update the hex textbox. */
function selectPreset(p: PresetInsn): void {
  insnWord.value = toU32(p.word)
  hexInput.value = fmtHex32(p.word)
}

/** Parse up to 8 trailing hex nibbles from user text input into `insnWord`. */
function onHexChange(): void {
  const cleaned = hexInput.value.replace(/[^0-9a-fA-F]/g, '')
  if (cleaned.length > 0) {
    insnWord.value = toU32(Number.parseInt(cleaned.slice(-8), 16))
  }
}

/** Toggle one bit position (`0..31`) in `insnWord` and sync the hex textbox. */
function flipBit(bit: number): void {
  insnWord.value = toU32(insnWord.value ^ (1 << bit))
  hexInput.value = fmtHex32(insnWord.value)
}

const decoded = computed(() => decodeBitfieldView(insnWord.value))

// Precompute SVG geometry for each decoded field span across 32 columns (viewBox 716 x 122)
const COL_W = 22
const LEFT_PAD = 6
const positionedSpans = computed(() => {
  let cursor = 0
  return decoded.value.spans.map((sp) => {
    const x = LEFT_PAD + cursor * COL_W
    const w = sp.widthCols * COL_W
    cursor += sp.widthCols
    return { ...sp, x, w }
  })
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">32-Bit Instruction Bitfield Decoder (Bits 31..0)</div>
      <div style="display: flex; align-items: center; gap: 6px">
        <span style="font-size: 12px; color: var(--vp-c-text-2)">Hex Word:</span>
        <input
          v-model="hexInput"
          type="text"
          class="hw-mono"
          style="
            width: 118px;
            padding: 4px 8px;
            border-radius: 6px;
            border: 1px solid var(--vp-c-divider);
            background: var(--vp-c-bg);
            font-size: 13px;
            font-weight: 700;
          "
          @input="onHexChange"
        />
      </div>
    </div>

    <!-- Preset Buttons -->
    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px">
      <button
        v-for="p in presets"
        :key="p.label"
        type="button"
        class="hw-btn"
        :class="{ active: (insnWord >>> 0) === (p.word >>> 0) }"
        :title="p.asm"
        @click="selectPreset(p)"
      >
        {{ p.label }}
      </button>
    </div>

    <!-- Interactive 32-bit SVG wire & field schematic -->
    <div class="hw-label">Click any wire cell (Bit 31 down to Bit 0) to flip its bit and watch fields re-decode:</div>
    <div class="hw-mobile-scroll-hint">↔ Swipe horizontally to inspect all 32 bit wires</div>
    <div style="overflow-x: auto; padding-bottom: 4px; margin-bottom: 8px">
      <svg
        viewBox="0 0 716 126"
        class="hw-svg-diagram"
        style="min-width: 550px"
        role="img"
        aria-label="Interactive 32-bit instruction wire decoder showing clickable bits 31 down to 0 wired to aligned field boxes"
      >
        <!-- Row 1: 32 clickable bit switches -->
        <g
          v-for="bitIdx in 32"
          :key="`wire-${bitIdx}`"
          style="cursor: pointer"
          @click="flipBit(32 - bitIdx)"
        >
          <rect
            :x="LEFT_PAD + (bitIdx - 1) * COL_W + 1"
            y="4"
            :width="COL_W - 2"
            height="34"
            rx="4"
            :fill="((insnWord >>> (32 - bitIdx)) & 1) ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            stroke="var(--vp-c-divider)"
            stroke-width="1"
          />
          <text
            :x="LEFT_PAD + (bitIdx - 1) * COL_W + COL_W / 2"
            y="16"
            text-anchor="middle"
            font-size="9.5"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-2)"
          >
            {{ 32 - bitIdx }}
          </text>
          <text
            :x="LEFT_PAD + (bitIdx - 1) * COL_W + COL_W / 2"
            y="32"
            text-anchor="middle"
            font-size="11.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-brand-1)"
          >
            {{ (insnWord >>> (32 - bitIdx)) & 1 }}
          </text>
        </g>

        <!-- Bracket connectors & Aligned Field Spans -->
        <g v-for="(sp, idx) in positionedSpans" :key="`span-${idx}`">
          <!-- Wire group bracket dropping from bit cells into field box -->
          <path
            :d="`M ${sp.x + 3} 41 L ${sp.x + 3} 47 L ${sp.x + sp.w - 3} 47 L ${sp.x + sp.w - 3} 41 M ${sp.x + sp.w / 2} 47 L ${sp.x + sp.w / 2} 55`"
            fill="none"
            :stroke="sp.color"
            stroke-width="1.3"
          />
          <rect
            :x="sp.x + 1"
            y="56"
            :width="sp.w - 2"
            height="64"
            rx="5"
            fill="var(--vp-c-bg)"
            stroke="var(--vp-c-divider)"
            stroke-width="1"
          />
          <rect
            :x="sp.x + 1"
            y="56"
            :width="sp.w - 2"
            height="3.5"
            rx="1.5"
            :fill="sp.color"
          />
          <text
            :x="sp.x + sp.w / 2"
            y="74"
            text-anchor="middle"
            :font-size="sp.widthCols <= 3 ? '9.5' : '10'"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="sp.color"
          >
            {{ sp.range }}
          </text>
          <text
            :x="sp.x + sp.w / 2"
            y="92"
            text-anchor="middle"
            :font-size="sp.widthCols === 1 ? '9.5' : sp.widthCols <= 4 ? '9.5' : '10.5'"
            font-weight="700"
            fill="var(--vp-c-text-1)"
          >
            {{ sp.name }}
          </text>
          <text
            :x="sp.x + sp.w / 2"
            y="110"
            text-anchor="middle"
            :font-size="sp.widthCols === 1 ? '9.5' : sp.widthCols <= 4 ? '9.5' : '10.5'"
            font-family="var(--vp-font-family-mono)"
            fill="var(--vp-c-text-2)"
          >
            {{ sp.value }}
          </text>
        </g>
      </svg>

      <div
        v-if="decoded.spans.some((sp) => sp.widthCols === 1)"
        class="hw-mono"
        style="margin-top: 4px; font-size: 11px; color: var(--vp-c-text-2)"
      >
        <template v-if="extractBits(insnWord, 6, 0) === RV32_OPCODE.BRANCH">
          Legend: <strong>S</strong> = Sign bit pinned at Bit 31 (Offset Bit 12); <strong>11</strong> = Offset Bit 11 at Bit 7.
        </template>
        <template v-else>
          Legend: <strong>S</strong> = Sign bit pinned at Bit 31 (Offset Bit 20); <strong>11</strong> = Offset Bit 11 at Bit 20.
        </template>
      </div>

      <div
        v-if="'scrambleNote' in decoded && decoded.scrambleNote"
        class="hw-mono"
        style="
          margin-top: 6px;
          padding: 5px 8px;
          border-radius: 6px;
          background: rgba(139, 92, 246, 0.08);
          border: 1px solid rgba(139, 92, 246, 0.3);
          font-size: 11.5px;
        "
      >
        {{ decoded.scrambleNote }}
      </div>
    </div>

    <!-- Decoded Meaning Cards -->
    <div class="hw-grid-2">
      <div class="hw-card">
        <div class="hw-label">{{ decoded.format }}</div>
        <div style="font-size: 14px; font-weight: 700; color: var(--vp-c-brand-1); margin-bottom: 4px">
          {{ decoded.mnemonic }}
        </div>
        <div style="font-size: 12.5px; color: var(--vp-c-text-2)">
          {{ decoded.immExplain }}
        </div>
      </div>
      <div class="hw-card">
        <div class="hw-label">What <code>Oracle.step()</code> Executes</div>
        <div style="font-size: 13px">
          {{ decoded.effect }}
        </div>
      </div>
    </div>
  </div>
</template>
