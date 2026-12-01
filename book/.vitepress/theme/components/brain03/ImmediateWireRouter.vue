<!--
  Purpose: Interactive RV32I immediate bit-slice wire router showing pure copper fan-out from
           32-bit instruction slices to 32-bit sign-extended outputs across I, S, B, U, and J.
  Usage:   Embedded as <ImmediateWireRouter /> in Chapter 2 Section 8.
  Outputs: Format buttons, sign-bit toggle, mobile-first result strip, and bit-slice SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'

type ImmFmt = 'I' | 'S' | 'B' | 'U' | 'J'

interface SliceWire {
  insnRange: string
  immRange: string
  color: string
  x1: number
  w1: number
  x2: number
  w2: number
}

interface FormatMeta {
  fmt: ImmFmt
  label: string
  opcodeHex: string
  posWord: number
  negWord: number
  slices: SliceWire[]
  signBoxX2: number
  signLabel: string
  lsbNote: string
}

const FORMATS: FormatMeta[] = [
  {
    fmt: 'I',
    label: 'I-Type (ADDI)',
    opcodeHex: "7'h13",
    posWord: 0x0050_0293,
    negWord: 0xffb0_0293,
    slices: [
      { insnRange: 'Bits 31..20', immRange: 'Bits 11..0', color: 'var(--hw-sig-a)', x1: 112, w1: 76, x2: 536, w2: 76 },
    ],
    signBoxX2: 490,
    signLabel: 'Bit 31 -> Bits 31..12 (20 copies)',
    lsbNote: 'Direct 12-bit slice',
  },
  {
    fmt: 'S',
    label: 'S-Type (SW)',
    opcodeHex: "7'h23",
    posWord: 0x0021_a623,
    negWord: 0xfe21_aa23,
    slices: [
      { insnRange: 'Bits 31..25', immRange: 'Bits 11..5', color: 'var(--hw-sig-a)', x1: 112, w1: 76, x2: 472, w2: 76 },
      { insnRange: 'Bits 11..7', immRange: 'Bits 4..0', color: 'var(--hw-sig-b)', x1: 446, w1: 72, x2: 566, w2: 72 },
    ],
    signBoxX2: 424,
    signLabel: 'Bit 31 -> Bits 31..12 (20 copies)',
    lsbNote: 'Split high/low byte offset',
  },
  {
    fmt: 'B',
    label: 'B-Type (BEQ)',
    opcodeHex: "7'h63",
    posWord: 0x0020_8463,
    negWord: 0xfe20_8ce3,
    slices: [
      { insnRange: 'Bits 30..25', immRange: 'Bits 10..5', color: 'var(--hw-sig-a)', x1: 112, w1: 76, x2: 484, w2: 76 },
      { insnRange: 'Bits 11..8', immRange: 'Bits 4..1', color: 'var(--hw-sig-b)', x1: 392, w1: 72, x2: 572, w2: 72 },
      { insnRange: 'Bit 7', immRange: 'Bit 11', color: 'var(--hw-sig-ctrl)', x1: 470, w1: 56, x2: 404, w2: 58 },
    ],
    signBoxX2: 368,
    signLabel: 'Bit 31 -> Bits 31..12 (20 copies)',
    lsbNote: "Implicit Bit 0 = 1'b0 (even offset)",
  },
  {
    fmt: 'U',
    label: 'U-Type (LUI)',
    opcodeHex: "7'h37",
    posWord: 0x1234_5237,
    negWord: 0xabcde237,
    slices: [
      { insnRange: 'Bits 31..12 (includes b31)', immRange: 'Bits 31..12 (unchanged)', color: 'var(--hw-sig-active)', x1: 206, w1: 364, x2: 206, w2: 364 },
    ],
    signBoxX2: 0,
    signLabel: '',
    lsbNote: "Low Bits 11..0 tied to 12'd0",
  },
  {
    fmt: 'J',
    label: 'J-Type (JAL)',
    opcodeHex: "7'h6F",
    posWord: 0x0040_10ef,
    negWord: 0xffdff0ef,
    slices: [
      { insnRange: 'Bits 30..21', immRange: 'Bits 10..1', color: 'var(--hw-sig-a)', x1: 112, w1: 76, x2: 540, w2: 76 },
      { insnRange: 'Bit 20', immRange: 'Bit 11', color: 'var(--hw-sig-ctrl)', x1: 204, w1: 60, x2: 448, w2: 60 },
      { insnRange: 'Bits 19..12', immRange: 'Bits 19..12', color: 'var(--hw-sig-active)', x1: 304, w1: 84, x2: 344, w2: 84 },
    ],
    signBoxX2: 290,
    signLabel: 'Bit 31 -> Bits 31..20 (12 copies)',
    lsbNote: "Implicit Bit 0 = 1'b0 (even offset)",
  },
]

const selectedFmt = ref<ImmFmt>('B')
const signNeg = ref<boolean>(true)

const meta = computed<FormatMeta>(() => FORMATS.find((f) => f.fmt === selectedFmt.value) ?? FORMATS[0])
const insnWord = computed(() => (signNeg.value ? meta.value.negWord : meta.value.posWord) >>> 0)

function signExtend(val: number, bits: number): number {
  const sbit = 1 << (bits - 1)
  const mask = (1 << bits) - 1
  const v = val & mask
  return (v ^ sbit) - sbit
}

const immSigned = computed(() => {
  const w = insnWord.value
  const f = meta.value.fmt
  if (f === 'I') return signExtend(w >>> 20, 12)
  if (f === 'S') return signExtend(((w >>> 25) << 5) | ((w >>> 7) & 0x1f), 12)
  if (f === 'B') {
    const raw = (((w >>> 31) & 1) << 12) | (((w >>> 7) & 1) << 11) | (((w >>> 25) & 0x3f) << 5) | (((w >>> 8) & 0xf) << 1)
    return signExtend(raw, 13)
  }
  if (f === 'U') return (w & 0xffff_f000) | 0
  const rawJ = (((w >>> 31) & 1) << 20) | (((w >>> 12) & 0xff) << 12) | (((w >>> 20) & 1) << 11) | (((w >>> 21) & 0x3ff) << 1)
  return signExtend(rawJ, 21)
})

const immUnsigned = computed(() => immSigned.value >>> 0)

function hex32(val: number): string {
  const u = val >>> 0
  return `0x${u.toString(16).toUpperCase().padStart(8, '0').replace(/(.{4})(.{4})/, '$1_$2')}`
}
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">Combinational RISC-V Immediate Bit-Slice Router</div>
    </div>
    <div class="hw-widget-subtitle">
      Switch immediate formats and toggle sign Bit 31 to trace pure copper bit-slice wiring with zero logic gates
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px">
      <button
        v-for="f in FORMATS"
        :key="f.fmt"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedFmt === f.fmt }"
        @click="selectedFmt = f.fmt"
      >
        {{ f.label }}
      </button>
      <button type="button" class="hw-btn hw-mono" :class="{ active: signNeg }" @click="signNeg = !signNeg">
        insn[31] = {{ signNeg ? '1 (Negative)' : '0 (Non-Negative)' }}
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-active); font-weight: 700">insn = {{ hex32(insnWord) }}</span>
      <span style="color: var(--hw-sig-a); font-weight: 700">imm = {{ hex32(immUnsigned) }}</span>
      <span style="color: var(--vp-c-text-2)">signed: {{ immSigned }}</span>
      <span style="color: var(--hw-sig-ctrl)">opcode = {{ meta.opcodeHex }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to trace instruction bit slices into the 32-bit immediate bus</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 660 206"
        class="hw-svg-diagram"
        style="min-width: 520px"
        role="img"
        aria-label="Immediate generator bit-slice routing from 32-bit instruction input to 32-bit sign-extended immediate output"
      >
        <rect x="4" y="4" width="652" height="198" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-divider)" stroke-width="1.2" />

        <!-- Top 32-bit Instruction Bar -->
        <text x="20" y="25" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Input insn (Bits 31..0)
        </text>
        <rect x="20" y="34" width="620" height="34" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--vp-c-divider)" stroke-width="1.4" />
        <!-- Bit 31 Sign Cell (omitted for U-Type because Bits 31..12 directly occupies MSB) -->
        <template v-if="meta.fmt !== 'U'">
          <rect x="22" y="36" width="42" height="30" rx="4" fill="var(--vp-c-brand-soft)" stroke="var(--hw-sig-critical)" stroke-width="1.6" />
          <text x="43" y="55" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-critical)">
            b31={{ signNeg ? 1 : 0 }}
          </text>
        </template>
        <!-- Opcode Cell (Bits 6..0) -->
        <rect x="524" y="36" width="114" height="30" rx="4" fill="var(--vp-c-bg)" stroke="var(--hw-sig-ctrl)" stroke-width="1.4" />
        <text x="581" y="55" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          Bits 6..0 ({{ meta.opcodeHex }})
        </text>

        <!-- Sign Extension Fan-Out Wire -->
        <path
          v-if="meta.fmt !== 'U'"
          d="M 43 68 L 43 134"
          fill="none"
          stroke="var(--hw-sig-critical)"
          stroke-width="2"
          stroke-dasharray="5,3"
        />

        <!-- Slice Routing Lines -->
        <g v-for="(s, idx) in meta.slices" :key="`${meta.fmt}-${idx}`">
          <rect :x="s.x1 - s.w1 / 2" y="38" :width="s.w1" height="26" rx="4" fill="var(--vp-c-bg)" :stroke="s.color" stroke-width="1.4" />
          <text :x="s.x1" y="55" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="s.color">
            {{ s.insnRange }}
          </text>
          <path :d="`M ${s.x1} 68 C ${s.x1} 102, ${s.x2} 102, ${s.x2} 134`" fill="none" :stroke="s.color" stroke-width="2" />
          <rect :x="s.x2 - s.w2 / 2" y="138" :width="s.w2" height="26" rx="4" fill="var(--vp-c-bg)" :stroke="s.color" stroke-width="1.4" />
          <text :x="s.x2" y="155" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="s.color">
            {{ s.immRange }}
          </text>
        </g>

        <!-- Bottom 32-bit Immediate Bus -->
        <rect x="20" y="134" width="620" height="34" rx="5" fill="var(--vp-c-bg-soft)" stroke="var(--hw-sig-a)" stroke-width="1.4" fill-opacity="0.25" />
        <!-- Clean Sign-Extension Fill Zone (or U-Type Zero-Fill Zone) Inside Bottom Output Bus -->
        <template v-if="meta.fmt !== 'U'">
          <rect
            x="24"
            y="138"
            :width="meta.signBoxX2 - 24"
            height="26"
            rx="4"
            fill="var(--vp-c-bg)"
            stroke="var(--hw-sig-critical)"
            stroke-width="1.4"
            stroke-dasharray="4,2"
          />
          <text
            :x="24 + (meta.signBoxX2 - 24) / 2"
            y="155"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            fill="var(--hw-sig-critical)"
          >
            {{ meta.signLabel }}
          </text>
        </template>
        <template v-else>
          <rect
            x="396"
            y="138"
            width="240"
            height="26"
            rx="4"
            fill="var(--vp-c-bg)"
            stroke="var(--hw-sig-ctrl)"
            stroke-width="1.4"
            stroke-dasharray="4,2"
          />
          <text
            x="516"
            y="155"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            fill="var(--hw-sig-ctrl)"
          >
            Bits 11..0 = 12'd0 (zero-filled)
          </text>
        </template>

        <text x="20" y="190" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          Output imm (Bits 31..0): {{ hex32(immUnsigned) }}
        </text>
        <text x="640" y="190" text-anchor="end" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          {{ meta.lsbNote }}
        </text>
      </svg>
    </div>
  </div>
</template>
