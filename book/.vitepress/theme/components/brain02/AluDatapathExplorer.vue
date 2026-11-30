<!--
  Purpose: Full 32-bit combinational ALU SVG block-datapath explorer showing active functional
           unit routing, op[3:0] = {alt, funct3} encoding, result, and zero flag.
  Usage:   Embedded as <AluDatapathExplorer /> in Chapter 2 Section 5.
  Outputs: Interactive operation selector (all 10 valid RV32I ALU ops + reserved 4'b1111),
           operand presets, and highlighted SVG block schematic.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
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

    <div style="display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 10px">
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

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect all three parallel ALU datapaths</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 700 290"
        class="hw-svg-diagram"
        style="min-width: 570px"
        role="img"
        aria-label="32-bit ALU datapath showing inputs a, b, and op routing through shared adder, barrel shifter, bitwise logic bank, result MUX, and zero comparator"
      >
        <defs>
          <marker id="alu-arr-on" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-brand-1)" />
          </marker>
          <marker id="alu-arr-off" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--vp-c-text-3)" />
          </marker>
          <marker id="alu-arr-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-green)" />
          </marker>
          <marker id="alu-arr-purple" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-purple)" />
          </marker>
          <marker id="alu-arr-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--hw-amber)" />
          </marker>
        </defs>

        <!-- Input Ports -->
        <rect x="10" y="24" width="128" height="58" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-green)" stroke-width="1.4" />
        <text x="74" y="44" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-green)">a (Bits 31..0)</text>
        <text x="74" y="66" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ hex32(evaluated.a) }}
        </text>

        <rect x="10" y="102" width="128" height="58" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-purple)" stroke-width="1.4" />
        <text x="74" y="122" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-purple)">b (Bits 31..0)</text>
        <text x="74" y="144" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ hex32(evaluated.b) }}
        </text>

        <rect x="10" y="180" width="128" height="62" rx="7" fill="var(--vp-c-bg)" stroke="var(--hw-amber)" stroke-width="1.4" />
        <text x="74" y="200" text-anchor="middle" font-size="10" font-weight="700" fill="var(--hw-amber)">op (Bits 3..0)</text>
        <text x="74" y="219" text-anchor="middle" font-size="10.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
          {{ activeOp.codeBin }} ({{ activeOp.name }})
        </text>
        <text x="74" y="234" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {alt, funct3}
        </text>

        <!-- Fanout Bus Lines: a (x=162) & b (x=180) feed all 3 parallel units -->
        <line x1="138" y1="44" x2="162" y2="44" stroke="var(--hw-green)" stroke-width="1.3" />
        <line x1="162" y1="44" x2="162" y2="198" stroke="var(--hw-green)" stroke-width="1.3" />
        <line x1="162" y1="44" x2="208" y2="44" stroke="var(--hw-green)" stroke-width="1.3" marker-end="url(#alu-arr-green)" />
        <line x1="162" y1="120" x2="208" y2="120" stroke="var(--hw-green)" stroke-width="1.3" marker-end="url(#alu-arr-green)" />
        <line x1="162" y1="198" x2="208" y2="198" stroke="var(--hw-green)" stroke-width="1.3" marker-end="url(#alu-arr-green)" />

        <line x1="138" y1="138" x2="180" y2="138" stroke="var(--hw-purple)" stroke-width="1.3" />
        <line x1="180" y1="62" x2="180" y2="218" stroke="var(--hw-purple)" stroke-width="1.3" />
        <line x1="180" y1="62" x2="208" y2="62" stroke="var(--hw-purple)" stroke-width="1.3" marker-end="url(#alu-arr-purple)" />
        <line x1="180" y1="138" x2="208" y2="138" stroke="var(--hw-purple)" stroke-width="1.3" marker-end="url(#alu-arr-purple)" />
        <line x1="180" y1="218" x2="208" y2="218" stroke="var(--hw-purple)" stroke-width="1.3" marker-end="url(#alu-arr-purple)" />

        <!-- op Selector Bus routed along bottom to Result MUX and Unit 1 / Unit 2 control inputs -->
        <path
          d="M 138 228 L 194 228 L 194 264 L 491 264 L 491 178"
          fill="none"
          stroke="var(--hw-amber)"
          stroke-width="1.4"
          stroke-dasharray="4,2"
          marker-end="url(#alu-arr-amber)"
        />
        <path
          d="M 194 228 L 194 150 L 208 150"
          fill="none"
          stroke="var(--hw-amber)"
          stroke-width="1.3"
          stroke-dasharray="4,2"
          marker-end="url(#alu-arr-amber)"
        />
        <path
          d="M 194 150 L 194 72 L 208 72"
          fill="none"
          stroke="var(--hw-amber)"
          stroke-width="1.3"
          stroke-dasharray="4,2"
          marker-end="url(#alu-arr-amber)"
        />
        <text x="336" y="281" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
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
          :stroke="activeOp.unit === 'adder' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="activeOp.unit === 'adder' ? 2 : 1"
          :opacity="activeOp.unit === 'adder' ? 1 : 0.55"
        />
        <text x="310" y="36" text-anchor="middle" font-size="10.5" font-weight="700" :fill="activeOp.unit === 'adder' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-1)'">
          1. 33-Bit Adder / Comparator
        </text>
        <text x="310" y="54" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          sum={{ hex32(evaluated.sum) }}
        </text>
        <text x="310" y="72" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          <template v-if="activeOp.code === 0b1000 || activeOp.code === 0b0010 || activeOp.code === 0b0011">
            lt_signed={{ evaluated.ltSigned }} · lt_unsigned={{ evaluated.ltUnsigned }}
          </template>
          <template v-else>
            is_sub=0 (compare flags sub-only)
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
          :stroke="activeOp.unit === 'shifter' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="activeOp.unit === 'shifter' ? 2 : 1"
          :opacity="activeOp.unit === 'shifter' ? 1 : 0.55"
        />
        <text x="310" y="116" text-anchor="middle" font-size="10.5" font-weight="700" :fill="activeOp.unit === 'shifter' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-1)'">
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
          :stroke="activeOp.unit === 'logic' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-divider)'"
          :stroke-width="activeOp.unit === 'logic' ? 2 : 1"
          :opacity="activeOp.unit === 'logic' ? 1 : 0.55"
        />
        <text x="310" y="196" text-anchor="middle" font-size="10.5" font-weight="700" :fill="activeOp.unit === 'logic' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-1)'">
          3. Bitwise Gate Bank (XOR/OR/AND)
        </text>
        <text x="310" y="216" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
          {{ activeOp.unit === 'logic' ? `${activeOp.name.toLowerCase()} = ` : 'bitwise = ' }}{{ hex32(evaluated.logicVal) }}
        </text>
        <text x="310" y="233" text-anchor="middle" font-size="9" fill="var(--vp-c-text-2)">32 parallel 1-bit gates</text>

        <!-- Unit Outputs to MUX -->
        <line
          x1="408"
          y1="50"
          x2="458"
          y2="104"
          :stroke="activeOp.unit === 'adder' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          :stroke-width="activeOp.unit === 'adder' ? 2 : 1.1"
          :marker-end="activeOp.unit === 'adder' ? 'url(#alu-arr-on)' : 'url(#alu-arr-off)'"
        />
        <line
          x1="408"
          y1="130"
          x2="458"
          y2="130"
          :stroke="activeOp.unit === 'shifter' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          :stroke-width="activeOp.unit === 'shifter' ? 2 : 1.1"
          :marker-end="activeOp.unit === 'shifter' ? 'url(#alu-arr-on)' : 'url(#alu-arr-off)'"
        />
        <line
          x1="408"
          y1="210"
          x2="458"
          y2="156"
          :stroke="activeOp.unit === 'logic' ? 'var(--vp-c-brand-1)' : 'var(--vp-c-text-3)'"
          :stroke-width="activeOp.unit === 'logic' ? 2 : 1.1"
          :marker-end="activeOp.unit === 'logic' ? 'url(#alu-arr-on)' : 'url(#alu-arr-off)'"
        />

        <!-- Default 32'd0 wired tie-off into Result MUX -->
        <line
          x1="491"
          y1="42"
          x2="491"
          y2="86"
          :stroke="activeOp.unit === 'reserved' ? 'var(--hw-amber)' : 'var(--vp-c-text-3)'"
          :stroke-width="activeOp.unit === 'reserved' ? 2 : 1.2"
          :marker-end="activeOp.unit === 'reserved' ? 'url(#alu-arr-amber)' : 'url(#alu-arr-off)'"
        />
        <text x="491" y="34" text-anchor="middle" font-size="9" font-family="var(--vp-font-family-mono)" fill="var(--hw-amber)">
          default: 32'd0
        </text>

        <!-- Result Multiplexer Symbol -->
        <LogicGateSymbol type="MUX2" :x="462" :y="76" :width="58" :height="108" label="MUX" />

        <!-- Result & Zero Outputs -->
        <line x1="520" y1="130" x2="554" y2="96" stroke="var(--vp-c-brand-1)" stroke-width="1.8" marker-end="url(#alu-arr-on)" />
        <line x1="520" y1="130" x2="554" y2="180" stroke="var(--vp-c-brand-1)" stroke-width="1.5" marker-end="url(#alu-arr-on)" />

        <rect x="558" y="54" width="132" height="72" rx="8" fill="var(--vp-c-bg)" stroke="var(--vp-c-brand-1)" stroke-width="1.8" />
        <text x="624" y="76" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">result (Bits 31..0)</text>
        <text x="624" y="102" text-anchor="middle" font-size="11.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-brand-1)">
          {{ hex32(evaluated.result) }}
        </text>

        <rect
          x="558"
          y="148"
          width="132"
          height="66"
          rx="8"
          fill="var(--vp-c-bg)"
          :stroke="evaluated.zero ? 'var(--hw-green)' : 'var(--vp-c-divider)'"
          :stroke-width="evaluated.zero ? 1.8 : 1.2"
        />
        <text x="624" y="170" text-anchor="middle" font-size="10" font-weight="700" fill="var(--vp-c-text-2)">zero = (result == 0)</text>
        <text
          x="624"
          y="196"
          text-anchor="middle"
          font-size="13"
          font-weight="700"
          font-family="var(--vp-font-family-mono)"
          :fill="evaluated.zero ? 'var(--hw-green)' : 'var(--vp-c-text-1)'"
        >
          {{ evaluated.zero }}
        </text>
      </svg>
    </div>
  </div>
</template>
