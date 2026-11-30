<!--
  Purpose: Full 32-bit combinational ALU SVG block-datapath explorer showing active functional
           unit routing, op[3:0] = {alt, funct3} encoding, result, and zero flag.
  Usage:   Embedded as <AluDatapathExplorer /> in Chapter 2 Section 5.
  Outputs: Operation selector, collapsible presets, mobile-first result strip, and orthogonal-wire SVG.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

type UnitKind = 'adder' | 'shifter' | 'logic' | 'reserved'

interface AluOpMeta {
  code: number
  codeBin: string
  name: string
  unit: UnitKind
}

const OPS: AluOpMeta[] = [
  { code: 0b0000, codeBin: "4'b0000", name: 'ADD', unit: 'adder' },
  { code: 0b1000, codeBin: "4'b1000", name: 'SUB', unit: 'adder' },
  { code: 0b0010, codeBin: "4'b0010", name: 'SLT', unit: 'adder' },
  { code: 0b0011, codeBin: "4'b0011", name: 'SLTU', unit: 'adder' },
  { code: 0b0001, codeBin: "4'b0001", name: 'SLL', unit: 'shifter' },
  { code: 0b0101, codeBin: "4'b0101", name: 'SRL', unit: 'shifter' },
  { code: 0b1101, codeBin: "4'b1101", name: 'SRA', unit: 'shifter' },
  { code: 0b0100, codeBin: "4'b0100", name: 'XOR', unit: 'logic' },
  { code: 0b0110, codeBin: "4'b0110", name: 'OR', unit: 'logic' },
  { code: 0b0111, codeBin: "4'b0111", name: 'AND', unit: 'logic' },
  { code: 0b1111, codeBin: "4'b1111", name: 'RESERVED', unit: 'reserved' },
]

interface OperandPreset {
  label: string
  a: number
  b: number
}

const OPERAND_PRESETS: OperandPreset[] = [
  { label: 'Carry Wrap (0xFFFF_FFFF, 1)', a: 0xffff_ffff, b: 1 },
  { label: 'Signed Overflow (INT32_MIN, 1)', a: 0x8000_0000, b: 1 },
  { label: 'Negative Shift (0x8000_00F0, 4)', a: 0x8000_00f0, b: 4 },
  { label: 'Self-Cancel (0x1234_5678, same)', a: 0x1234_5678, b: 0x1234_5678 },
  { label: 'Bit Mask (0xA5A5_5A5A, 0x00FF_0F0F)', a: 0xa5a5_5a5a, b: 0x00ff_0f0f },
]

const selectedOpIdx = ref<number>(0)
const selectedOperandIdx = ref<number>(0)

const activeOp = computed<AluOpMeta>(() => OPS[selectedOpIdx.value])
const activeOperands = computed<OperandPreset>(() => OPERAND_PRESETS[selectedOperandIdx.value])

function hex32(val: number): string {
  const u = val >>> 0
  return `0x${u.toString(16).toUpperCase().padStart(8, '0').replace(/(.{4})(.{4})/, '$1_$2')}`
}

const evaluated = computed(() => {
  const a = activeOperands.value.a >>> 0
  const b = activeOperands.value.b >>> 0
  const code = activeOp.value.code
  const shamt = b & 0x1f

  const isSub = code === 0b1000 || code === 0b0010 || code === 0b0011
  const bEff = isSub ? (~b) >>> 0 : b
  const sum33 = BigInt(a) + BigInt(bEff) + (isSub ? 1n : 0n)
  const sum = Number(sum33 & 0xffff_ffffn)
  const carryOut = Number((sum33 >> 32n) & 1n)
  const aMsb = (a >>> 31) & 1
  const bMsb = (b >>> 31) & 1
  const nFlag = (sum >>> 31) & 1
  const vFlag = (aMsb ^ bMsb) & (nFlag ^ aMsb)
  const ltSigned = nFlag ^ vFlag
  const ltUnsigned = carryOut ^ 1

  const shiftVal =
    code === 0b0001
      ? (a << shamt) >>> 0
      : code === 0b1101
        ? ((a | 0) >> shamt) >>> 0
        : a >>> shamt

  const logicVal =
    code === 0b0100 ? (a ^ b) >>> 0 : code === 0b0110 ? (a | b) >>> 0 : (a & b) >>> 0

  let result = 0
  if (code === 0b0000 || code === 0b1000) result = sum
  else if (code === 0b0010) result = ltSigned
  else if (code === 0b0011) result = ltUnsigned
  else if (code === 0b0001 || code === 0b0101 || code === 0b1101) result = shiftVal
  else if (code === 0b0100 || code === 0b0110 || code === 0b0111) result = logicVal
  else result = 0

  return {
    a,
    b,
    shamt,
    sum,
    ltSigned,
    ltUnsigned,
    shiftVal,
    logicVal,
    result,
    zero: result === 0 ? 1 : 0,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">32-Bit Combinational ALU Datapath Explorer</div>
    </div>
    <div class="hw-widget-subtitle">
      Select an operation and operand pair to watch all three parallel functional units feed the op-controlled result multiplexer
    </div>

    <div style="display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 8px">
      <button
        v-for="(item, idx) in OPS"
        :key="item.name"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedOpIdx === idx }"
        @click="selectedOpIdx = idx"
      >
        {{ item.name }}
      </button>
    </div>

    <div class="hw-preset-pills is-collapsible" style="margin-bottom: 8px">
      <button
        v-for="(p, idx) in OPERAND_PRESETS"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedOperandIdx === idx }"
        @click="selectedOperandIdx = idx"
      >
        {{ p.label }}
      </button>
    </div>
    <select v-model="selectedOperandIdx" class="hw-preset-select hw-mono" aria-label="ALU operand preset">
      <option v-for="(p, idx) in OPERAND_PRESETS" :key="p.label" :value="idx">{{ p.label }}</option>
    </select>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-ctrl)">op={{ activeOp.codeBin }} ({{ activeOp.name }})</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">result={{ hex32(evaluated.result) }}</span>
      <span :style="{ color: evaluated.zero ? 'var(--hw-sig-a)' : 'var(--vp-c-text-2)', fontWeight: 700 }">
        zero={{ evaluated.zero }}
      </span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect all three parallel ALU datapaths</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 708 302"
        class="hw-svg-diagram"
        style="min-width: 570px"
        role="img"
        aria-label="32-bit ALU datapath showing orthogonal wires from three parallel functional units into the op-selected result multiplexer and zero comparator"
      >
        <HwSvgDefs prefix="alu" />

        <!-- Input Ports -->
        <rect x="10" y="24" width="128" height="58" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-a)" stroke-width="1.4" />
        <text x="74" y="44" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-a)">a (Bits 31..0)</text>
        <text x="74" y="66" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ hex32(evaluated.a) }}
        </text>

        <rect x="10" y="102" width="128" height="58" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-b)" stroke-width="1.4" />
        <text x="74" y="122" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-b)">b (Bits 31..0)</text>
        <text x="74" y="144" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ hex32(evaluated.b) }}
        </text>

        <rect x="10" y="180" width="128" height="62" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-sig-ctrl)" stroke-width="1.4" />
        <text x="74" y="200" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-sig-ctrl)">op (Bits 3..0)</text>
        <text x="74" y="219" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ activeOp.codeBin }} ({{ activeOp.name }})
        </text>
        <text x="74" y="235" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {alt, funct3}
        </text>

        <!-- Fanout Bus Lines: a & b feed all 3 parallel units -->
        <line x1="138" y1="44" x2="162" y2="44" stroke="var(--hw-sig-a)" stroke-width="1.4" />
        <line x1="162" y1="44" x2="162" y2="198" stroke="var(--hw-sig-a)" stroke-width="1.4" />
        <line x1="162" y1="44" x2="208" y2="44" stroke="var(--hw-sig-a)" stroke-width="1.4" marker-end="url(#alu-arrow-a)" />
        <line x1="162" y1="120" x2="208" y2="120" stroke="var(--hw-sig-a)" stroke-width="1.4" marker-end="url(#alu-arrow-a)" />
        <line x1="162" y1="198" x2="208" y2="198" stroke="var(--hw-sig-a)" stroke-width="1.4" marker-end="url(#alu-arrow-a)" />

        <line x1="138" y1="138" x2="180" y2="138" stroke="var(--hw-sig-b)" stroke-width="1.4" />
        <line x1="180" y1="62" x2="180" y2="218" stroke="var(--hw-sig-b)" stroke-width="1.4" />
        <line x1="180" y1="62" x2="208" y2="62" stroke="var(--hw-sig-b)" stroke-width="1.4" marker-end="url(#alu-arrow-b)" />
        <line x1="180" y1="138" x2="208" y2="138" stroke="var(--hw-sig-b)" stroke-width="1.4" marker-end="url(#alu-arrow-b)" />
        <line x1="180" y1="218" x2="208" y2="218" stroke="var(--hw-sig-b)" stroke-width="1.4" marker-end="url(#alu-arrow-b)" />

        <!-- op Selector Bus routed orthogonally to sloped MUX bottom (y=177.56 at x=498) -->
        <path
          d="M 138 228 L 194 228 L 194 270 L 498 270 L 498 179"
          fill="none"
          stroke="var(--hw-sig-ctrl)"
          stroke-width="1.5"
          stroke-dasharray="4,2"
          marker-end="url(#alu-arrow-ctrl)"
        />
        <path
          d="M 194 228 L 194 150 L 208 150"
          fill="none"
          stroke="var(--hw-sig-ctrl)"
          stroke-width="1.3"
          stroke-dasharray="4,2"
          marker-end="url(#alu-arrow-ctrl)"
        />
        <path
          d="M 194 150 L 194 72 L 208 72"
          fill="none"
          stroke="var(--hw-sig-ctrl)"
          stroke-width="1.3"
          stroke-dasharray="4,2"
          marker-end="url(#alu-arrow-ctrl)"
        />
        <text x="344" y="288" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          op[3:0] selector (drives is_sub, is_left/fill_bit, and Result MUX)
        </text>

        <!-- Unit 1: Adder/Subtractor -->
        <rect
          x="212"
          y="16"
          width="196"
          height="68"
          rx="8"
          fill="var(--vp-c-bg)"
          :stroke="activeOp.unit === 'adder' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="activeOp.unit === 'adder' ? 2 : 1"
          :opacity="activeOp.unit === 'adder' ? 1 : 0.6"
        />
        <text x="310" y="36" text-anchor="middle" font-size="10.5" font-weight="700" :fill="activeOp.unit === 'adder' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'">
          1. 33-Bit Adder / Comparator
        </text>
        <text x="310" y="54" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          sum={{ hex32(evaluated.sum) }}
        </text>
        <text x="310" y="72" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          <template v-if="activeOp.code === 0b1000 || activeOp.code === 0b0010 || activeOp.code === 0b0011">
            lt_s={{ evaluated.ltSigned }} · lt_u={{ evaluated.ltUnsigned }}
          </template>
          <template v-else>
            is_sub=0 (compare flags off)
          </template>
        </text>

        <!-- Unit 2: Reversible Barrel Shifter -->
        <rect
          x="212"
          y="96"
          width="196"
          height="68"
          rx="8"
          fill="var(--vp-c-bg)"
          :stroke="activeOp.unit === 'shifter' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="activeOp.unit === 'shifter' ? 2 : 1"
          :opacity="activeOp.unit === 'shifter' ? 1 : 0.6"
        />
        <text x="310" y="116" text-anchor="middle" font-size="10.5" font-weight="700" :fill="activeOp.unit === 'shifter' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'">
          2. 5-Stage Barrel Shifter
        </text>
        <text x="310" y="134" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          shamt = b[4:0] = {{ evaluated.shamt }}
        </text>
        <text x="310" y="152" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          shift_out = {{ hex32(evaluated.shiftVal) }}
        </text>

        <!-- Unit 3: Bitwise Logic Bank -->
        <rect
          x="212"
          y="176"
          width="196"
          height="68"
          rx="8"
          fill="var(--vp-c-bg)"
          :stroke="activeOp.unit === 'logic' ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          :stroke-width="activeOp.unit === 'logic' ? 2 : 1"
          :opacity="activeOp.unit === 'logic' ? 1 : 0.6"
        />
        <text x="310" y="196" text-anchor="middle" font-size="10.5" font-weight="700" :fill="activeOp.unit === 'logic' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-1)'">
          3. Bitwise Bank (XOR/OR/AND)
        </text>
        <text x="310" y="216" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ activeOp.unit === 'logic' ? `${activeOp.name.toLowerCase()} = ` : 'bitwise = ' }}{{ hex32(evaluated.logicVal) }}
        </text>
        <text x="310" y="233" text-anchor="middle" font-size="9.5" fill="var(--vp-c-text-2)">32 parallel 1-bit gates</text>

        <!-- Orthogonal Manhattan Wires from Functional Units to Result MUX -->
        <polyline
          points="408,50 434,50 434,96 462,96"
          fill="none"
          :stroke="activeOp.unit === 'adder' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="activeOp.unit === 'adder' ? 2 : 1.2"
          :marker-end="activeOp.unit === 'adder' ? 'url(#alu-arrow-active)' : 'url(#alu-arrow-muted)'"
        />
        <line
          x1="408"
          y1="130"
          x2="462"
          y2="130"
          :stroke="activeOp.unit === 'shifter' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="activeOp.unit === 'shifter' ? 2 : 1.2"
          :marker-end="activeOp.unit === 'shifter' ? 'url(#alu-arrow-active)' : 'url(#alu-arrow-muted)'"
        />
        <polyline
          points="408,210 434,210 434,164 462,164"
          fill="none"
          :stroke="activeOp.unit === 'logic' ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          :stroke-width="activeOp.unit === 'logic' ? 2 : 1.2"
          :marker-end="activeOp.unit === 'logic' ? 'url(#alu-arrow-active)' : 'url(#alu-arrow-muted)'"
        />

        <!-- Default 32'd0 wired tie-off into Result MUX -->
        <line
          x1="498"
          y1="42"
          x2="498"
          y2="82"
          :stroke="activeOp.unit === 'reserved' ? 'var(--hw-sig-ctrl)' : 'var(--vp-c-text-3)'"
          :stroke-width="activeOp.unit === 'reserved' ? 2 : 1.2"
          :marker-end="activeOp.unit === 'reserved' ? 'url(#alu-arrow-ctrl)' : 'url(#alu-arrow-muted)'"
        />
        <text x="498" y="34" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-ctrl)">
          default: 32'd0
        </text>

        <!-- Labeled Result Multiplexer Symbol -->
        <LogicGateSymbol
          type="MUX"
          :x="466"
          :y="72"
          :width="64"
          :height="116"
          :in-labels="['ADD/C', 'SHF', 'LOG']"
        />

        <!-- Result & Zero Outputs (Orthogonal) -->
        <line x1="530" y1="130" x2="546" y2="130" stroke="var(--hw-sig-active)" stroke-width="1.8" />
        <polyline points="546,130 546,90 562,90" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.8" marker-end="url(#alu-arrow-active)" />
        <polyline points="546,130 546,180 562,180" fill="none" stroke="var(--hw-sig-active)" stroke-width="1.5" marker-end="url(#alu-arrow-active)" />
        <circle cx="546" cy="130" r="2.8" fill="var(--hw-sig-active)" />

        <rect x="566" y="54" width="132" height="72" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.8" />
        <text x="632" y="76" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">result (Bits 31..0)</text>
        <text x="632" y="102" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
          {{ hex32(evaluated.result) }}
        </text>

        <rect
          x="566"
          y="148"
          width="132"
          height="66"
          rx="8"
          fill="var(--vp-c-bg)"
          :stroke="evaluated.zero ? 'var(--hw-sig-a)' : 'var(--vp-c-divider)'"
          :stroke-width="evaluated.zero ? 1.8 : 1.2"
        />
        <text x="632" y="170" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">zero = (result == 0)</text>
        <text
          x="632"
          y="196"
          text-anchor="middle"
          font-size="13"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="evaluated.zero ? 'var(--hw-sig-a)' : 'var(--vp-c-text-1)'"
        >
          {{ evaluated.zero }}
        </text>
      </svg>
    </div>

    <div class="hw-widget-caption">
      All three functional blocks compute in parallel; op selects one winner (or 32'd0 for reserved codes) onto result and drives the zero NOR tree.
    </div>
  </div>
</template>
