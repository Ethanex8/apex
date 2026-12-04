/**
 * Purpose: Pure 32-bit RV32I ALU and 33-bit shared adder/subtractor evaluator for Chapter 2 hardware visualizers.
 * Usage: Imported by `AluDatapathExplorer.vue`, `AluComparatorDiagram.vue`, `AdderSubtractorMuxDiagram.vue`, `UnsignedBorrowThresholdDiagram.vue`, and `hardwareLib.test.mts`.
 * Invariants: Uses exact 33-bit `BigInt` addition `{carryOut, sum} = a + b_eff + isSub` matching `systems/brain/rtl/core/alu.sv` and `systems/brain/sim/oracle.py`.
 */
import { U32_MOD_BIGINT, toI32, toU32 } from './bitFormat.ts'

/** Canonical RV32I 32-bit combinational ALU operation mnemonics. */
export const ALU_OP = {
  ADD: 'ADD',
  SUB: 'SUB',
  SLL: 'SLL',
  SLT: 'SLT',
  SLTU: 'SLTU',
  XOR: 'XOR',
  SRL: 'SRL',
  SRA: 'SRA',
  OR: 'OR',
  AND: 'AND',
} as const

/** Union of all valid base RV32I ALU operation names. */
export type AluOpName = (typeof ALU_OP)[keyof typeof ALU_OP]

/** Functional subunit inside the combinational ALU datapath. */
export type AluUnitKind = 'adder' | 'shifter' | 'logic' | 'reserved'

/** Control encoding and functional-unit metadata for one ALU selector entry. */
export interface AluControlMeta {
  /** 4-bit `{alt, funct3}` ALU control encoding. */
  code: number
  /** Verilog binary literal string matching `alu.sv`. */
  codeBin: string
  /** Operation mnemonic or `'RESERVED'`. */
  name: AluOpName | 'RESERVED'
  /** Active datapath functional unit routing the output. */
  unit: AluUnitKind
}

/** Single-source RV32I ALU control encoding table ordered cleanly for UI selectors. */
export const ALU_CONTROL_TABLE: readonly AluControlMeta[] = [
  { code: 0b0000, codeBin: "4'b0000", name: ALU_OP.ADD, unit: 'adder' },
  { code: 0b1000, codeBin: "4'b1000", name: ALU_OP.SUB, unit: 'adder' },
  { code: 0b0010, codeBin: "4'b0010", name: ALU_OP.SLT, unit: 'adder' },
  { code: 0b0011, codeBin: "4'b0011", name: ALU_OP.SLTU, unit: 'adder' },
  { code: 0b0001, codeBin: "4'b0001", name: ALU_OP.SLL, unit: 'shifter' },
  { code: 0b0101, codeBin: "4'b0101", name: ALU_OP.SRL, unit: 'shifter' },
  { code: 0b1101, codeBin: "4'b1101", name: ALU_OP.SRA, unit: 'shifter' },
  { code: 0b0100, codeBin: "4'b0100", name: ALU_OP.XOR, unit: 'logic' },
  { code: 0b0110, codeBin: "4'b0110", name: ALU_OP.OR, unit: 'logic' },
  { code: 0b0111, codeBin: "4'b0111", name: ALU_OP.AND, unit: 'logic' },
  { code: 0b1111, codeBin: "4'b1111", name: 'RESERVED', unit: 'reserved' },
]

/** Result bundle from evaluating the shared 33-bit adder/subtractor hardware datapath. */
export interface AdderSubtractor33Result {
  /** Unsigned 32-bit operand A (`[31:0]`). */
  aU: number
  /** Unsigned 32-bit operand B (`[31:0]`). */
  bU: number
  /** MUXed operand B (`~bU` when `isSub`, else `bU`). */
  bEff: number
  /** Bit-0 carry input (`1` for subtraction, `0` for addition). */
  carryIn: 0 | 1
  /** Exact 33-bit unsigned sum `aU + bEff + carryIn`. */
  sum33: bigint
  /** Lower 32 bits of `sum33`. */
  sum32: number
  /** Bit 32 carry output (`1` means no unsigned borrow on subtraction). */
  carryOut: 0 | 1
  /** MSB `aU[31]`. */
  signA: 0 | 1
  /** MSB `bU[31]`. */
  signB: 0 | 1
  /** MSB `bEff[31]`. */
  signBEff: 0 | 1
  /** MSB `sum32[31]`. */
  signSum: 0 | 1
  /** Two's-complement signed overflow flag `V`. */
  vFlag: 0 | 1
  /** True iff `signed(a) < signed(b)` (`sum[31] ^ V`). */
  ltSigned: boolean
  /** True iff `unsigned(a) < unsigned(b)` (`~carryOut`). */
  ltUnsigned: boolean
  /** `1` iff `sum32 === 0`. */
  zero: 0 | 1
}

/** Full combinational ALU output bundle including 33-bit adder sub-results and `zero` flag. */
export interface AluEvalResult {
  op: AluOpName
  /** Unsigned 32-bit operand A (`[31:0]`). */
  aU: number
  /** Unsigned 32-bit operand B (`[31:0]`). */
  bU: number
  /** 5-bit shift count `bU[4:0]`. */
  shamt: number
  /** Unsigned 32-bit ALU output (`[31:0]`). */
  result: number
  /** `1` iff `result === 0`. */
  zero: 0 | 1
  adder: AdderSubtractor33Result
}

/** Evaluate 33-bit shared adder/subtractor `{carryOut, sum32} = a + bEff + carryIn` and comparison flags. */
export function evalAdderSubtractor33(a: number, b: number, isSub: boolean): AdderSubtractor33Result {
  const aU = toU32(a)
  const bU = toU32(b)
  const bEff = isSub ? toU32(~bU) : bU
  const carryIn: 0 | 1 = isSub ? 1 : 0
  const sum33 = BigInt(aU) + BigInt(bEff) + BigInt(carryIn)
  const sum32 = Number(sum33 & 0xffff_ffffn)
  const carryOut: 0 | 1 = sum33 >= U32_MOD_BIGINT ? 1 : 0
  const signA = ((aU >>> 31) & 1) as 0 | 1
  const signB = ((bU >>> 31) & 1) as 0 | 1
  const signBEff = ((bEff >>> 31) & 1) as 0 | 1
  const signSum = ((sum32 >>> 31) & 1) as 0 | 1
  const vFlag: 0 | 1 = isSub
    ? (signA !== signB && signSum !== signA ? 1 : 0)
    : (signA === signB && signSum !== signA ? 1 : 0)
  const ltSigned = (signSum ^ vFlag) === 1
  const ltUnsigned = carryOut === 0
  return {
    aU,
    bU,
    bEff,
    carryIn,
    sum33,
    sum32,
    carryOut,
    signA,
    signB,
    signBEff,
    signSum,
    vFlag,
    ltSigned,
    ltUnsigned,
    zero: sum32 === 0 ? 1 : 0,
  }
}

/** Evaluate all 10 base RV32I ALU operations matching `alu.sv` combinational output semantics. */
export function evalAlu32(op: AluOpName, a: number, b: number): AluEvalResult {
  const aU = toU32(a)
  const bU = toU32(b)
  const shamt = bU & 0x1f
  const usesSubAdder = op === ALU_OP.SUB || op === ALU_OP.SLT || op === ALU_OP.SLTU
  const adder = evalAdderSubtractor33(aU, bU, usesSubAdder)

  let result: number
  switch (op) {
    case ALU_OP.ADD:
    case ALU_OP.SUB:
      result = adder.sum32
      break
    case ALU_OP.AND:
      result = toU32(aU & bU)
      break
    case ALU_OP.OR:
      result = toU32(aU | bU)
      break
    case ALU_OP.XOR:
      result = toU32(aU ^ bU)
      break
    case ALU_OP.SLT:
      result = adder.ltSigned ? 1 : 0
      break
    case ALU_OP.SLTU:
      result = adder.ltUnsigned ? 1 : 0
      break
    case ALU_OP.SLL:
      result = toU32(aU << shamt)
      break
    case ALU_OP.SRL:
      result = aU >>> shamt
      break
    case ALU_OP.SRA:
      result = toU32(toI32(aU) >> shamt)
      break
  }

  return {
    op,
    aU,
    bU,
    shamt,
    result,
    zero: result === 0 ? 1 : 0,
    adder,
  }
}
