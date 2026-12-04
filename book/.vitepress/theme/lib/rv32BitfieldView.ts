/**
 * Purpose: Bitfield span geometry and human-readable explanation builder for `<RiscvBitfieldDecoder />`.
 * Usage: Imported by `RiscvBitfieldDecoder.vue` and tested directly under `node --test` in `hardwareLib.test.mts`.
 * Invariants: Every decoded `spans` array sums strictly to 32 bit columns (`widthCols`) from MSB Bit 31 down to LSB Bit 0.
 */
import { extractBits, fmtBin, fmtHexDigits } from './bitFormat.ts'
import {
  CSR_FUNCT3,
  FUNCT3_ALU,
  FUNCT3_BRANCH,
  FUNCT3_FENCE,
  FUNCT3_MEM,
  FUNCT7,
  RO_CSR_NAMES,
  RV32_IMM_KIND,
  RV32_OPCODE,
  RW_CSR_NAMES,
  SYSTEM_IMM,
  XAPEX_FUNCT3,
  decodeRv32Immediate,
  extractRv32Fields,
  type Rv32RawFields,
} from './rv32Isa.ts'

/** One contiguous color-coded field block across the 32-bit instruction wire strip. */
export interface BitfieldSpan {
  name: string
  range: string
  bits: string
  value: string
  color: string
  /** Number of 1-bit columns spanned inside the 32-column strip. */
  widthCols: number
  title?: string
}

/** Complete UI payload consumed by `<RiscvBitfieldDecoder />` cards and SVG span boxes. */
export interface BitfieldDecodeView {
  format: string
  mnemonic: string
  immExplain: string
  effect: string
  scrambleNote?: string
  spans: BitfieldSpan[]
}

const R_ALU_NAMES: Record<number, string> = {
  [FUNCT3_ALU.ADD_SUB]: 'add (Add Registers)',
  [FUNCT3_ALU.SLL]: 'sll (Shift Left Logical)',
  [FUNCT3_ALU.SLT]: 'slt (Set if Signed Less Than)',
  [FUNCT3_ALU.SLTU]: 'sltu (Set if Unsigned Less Than)',
  [FUNCT3_ALU.XOR]: 'xor (Bitwise Exclusive-OR)',
  [FUNCT3_ALU.SR]: 'srl (Shift Right Logical)',
  [FUNCT3_ALU.OR]: 'or (Bitwise OR)',
  [FUNCT3_ALU.AND]: 'and (Bitwise AND)',
}

const R_MUL_NAMES: Record<number, string> = {
  [FUNCT3_ALU.ADD_SUB]: 'mul (Multiply Lower 32 Bits)',
  [FUNCT3_ALU.SLL]: 'mulh (Multiply Upper 32 Bits, Signed × Signed)',
  [FUNCT3_ALU.SLT]: 'mulhsu (Multiply Upper 32 Bits, Signed × Unsigned)',
  [FUNCT3_ALU.SLTU]: 'mulhu (Multiply Upper 32 Bits, Unsigned × Unsigned)',
  [FUNCT3_ALU.XOR]: 'div (Signed Divide Toward Zero)',
  [FUNCT3_ALU.SR]: 'divu (Unsigned Divide)',
  [FUNCT3_ALU.OR]: 'rem (Signed Remainder)',
  [FUNCT3_ALU.AND]: 'remu (Unsigned Remainder)',
}

const XAPEX_DESC: Record<number, { opName: string; makeEffect: (f: Rv32RawFields) => string }> = {
  [XAPEX_FUNCT3.MAC]: {
    opName: 'mac (Dual-Int16 Multiply-Accumulate)',
    makeEffect: (f) =>
      `Reads x${f.rs1} and x${f.rs2} as packed int16 pairs, accumulates into mac_acc with sat32 clamp, and writes x${f.rd}${rdSuffix(f.rd)}.`,
  },
  [XAPEX_FUNCT3.CLR]: {
    opName: 'mac.clr (Zero Accumulator & Multiply-Accumulate)',
    makeEffect: (f) =>
      `Reads x${f.rs1} and x${f.rs2} as packed int16 pairs, ignores prior mac_acc, writes clamped product sum to mac_acc and x${f.rd}${rdSuffix(f.rd)}.`,
  },
  [XAPEX_FUNCT3.SET]: {
    opName: 'mac.set (Preload 32-Bit Bias into Accumulator)',
    makeEffect: (f) =>
      `Reads signed x${f.rs1}, stores into mac_acc, and writes x${f.rd}${rdSuffix(f.rd)} (rs2 unused).`,
  },
  [XAPEX_FUNCT3.GET]: {
    opName: 'mac.get (Read Accumulator into Register)',
    makeEffect: (f) =>
      `Copies internal mac_acc without modifying it into x${f.rd}${rdSuffix(f.rd)} (rs1 and rs2 unused).`,
  },
}

const I_ALU_NAMES: Record<number, string> = {
  [FUNCT3_ALU.ADD_SUB]: 'addi (Add 12-Bit Immediate)',
  [FUNCT3_ALU.SLT]: 'slti (Set if Signed Less Than Immediate)',
  [FUNCT3_ALU.SLTU]: 'sltiu (Set if Unsigned Less Than Immediate)',
  [FUNCT3_ALU.XOR]: 'xori (Bitwise Exclusive-OR Immediate)',
  [FUNCT3_ALU.OR]: 'ori (Bitwise OR Immediate)',
  [FUNCT3_ALU.AND]: 'andi (Bitwise AND Immediate)',
}

const LOAD_NAMES: Record<number, string> = {
  [FUNCT3_MEM.B]: 'lb (Load Signed 8-Bit Byte)',
  [FUNCT3_MEM.H]: 'lh (Load Signed 16-Bit Halfword)',
  [FUNCT3_MEM.W]: 'lw (Load 32-Bit Word)',
  [FUNCT3_MEM.BU]: 'lbu (Load Unsigned 8-Bit Byte)',
  [FUNCT3_MEM.HU]: 'lhu (Load Unsigned 16-Bit Halfword)',
}

const STORE_NAMES: Record<number, string> = {
  [FUNCT3_MEM.B]: 'sb (Store 8-Bit Byte)',
  [FUNCT3_MEM.H]: 'sh (Store 16-Bit Halfword)',
  [FUNCT3_MEM.W]: 'sw (Store 32-Bit Word)',
}

const BRANCH_NAMES: Record<number, string> = {
  [FUNCT3_BRANCH.BEQ]: 'beq (Branch if Equal)',
  [FUNCT3_BRANCH.BNE]: 'bne (Branch if Not Equal)',
  [FUNCT3_BRANCH.BLT]: 'blt (Branch if Signed Less Than)',
  [FUNCT3_BRANCH.BGE]: 'bge (Branch if Signed Greater or Equal)',
  [FUNCT3_BRANCH.BLTU]: 'bltu (Branch if Unsigned Less Than)',
  [FUNCT3_BRANCH.BGEU]: 'bgeu (Branch if Unsigned Greater or Equal)',
}

const CSR_OP_NAMES: Record<number, string> = {
  [CSR_FUNCT3.RW]: 'csrrw (Atomic CSR Read & Write)',
  [CSR_FUNCT3.RS]: 'csrrs (Atomic CSR Read & Set Bits)',
  [CSR_FUNCT3.RC]: 'csrrc (Atomic CSR Read & Clear Bits)',
  [CSR_FUNCT3.RWI]: 'csrrwi (Atomic CSR Read & Write 5-Bit Constant)',
  [CSR_FUNCT3.RSI]: 'csrrsi (Atomic CSR Read & Set 5-Bit Constant)',
  [CSR_FUNCT3.RCI]: 'csrrci (Atomic CSR Read & Clear 5-Bit Constant)',
}

/** Format an 8-bit opcode or funct7 value as `0xXX`. */
function fmtHex2(n: number): string {
  return `0x${fmtHexDigits(n & 0xff, 2)}`
}

/** Annotate writes targeting hardwired `x0` as discarded. */
function rdSuffix(rd: number): string {
  return rd === 0 ? ' (discarded because x0 stays 0)' : ''
}

/** Format `[hi:lo]` bits of `word` as a zero-padded binary string. */
function sliceBin(word: number, hi: number, lo: number): string {
  return fmtBin(extractBits(word, hi, lo), hi - lo + 1)
}

/** Build span layout and semantics for R-type (`OP` and `CUSTOM_0`) instructions. */
function buildRTypeView(f: Rv32RawFields): BitfieldDecodeView {
  const isMac = f.opcode === RV32_OPCODE.CUSTOM_0
  let opName = 'Illegal R-Type Instruction (Raises Trap Cause 2)'
  let effect = 'Traps to mtvec with mcause = 2 (Illegal Instruction).'

  if (isMac && f.funct7 === FUNCT7.XAPEX_MAC) {
    const macSpec = XAPEX_DESC[f.funct3]
    if (macSpec) {
      opName = macSpec.opName
      effect = macSpec.makeEffect(f)
    } else {
      opName = 'Illegal Xapex Sub-Operation (Trap Cause 2)'
    }
  } else if (!isMac && f.funct7 === FUNCT7.MULDIV) {
    opName = R_MUL_NAMES[f.funct3]
    effect = `Reads x${f.rs1} and x${f.rs2}, computes ${opName}, and writes x${f.rd}${rdSuffix(f.rd)}.`
  } else if (!isMac && f.funct7 === FUNCT7.BASE) {
    opName = R_ALU_NAMES[f.funct3]
    effect = `Reads x${f.rs1} and x${f.rs2}, computes ${opName}, and writes x${f.rd}${rdSuffix(f.rd)}.`
  } else if (!isMac && f.funct7 === FUNCT7.ALT) {
    if (f.funct3 === FUNCT3_ALU.ADD_SUB) {
      opName = 'sub (Subtract Registers)'
      effect = `Computes x${f.rs1} - x${f.rs2} and writes x${f.rd}${rdSuffix(f.rd)}.`
    } else if (f.funct3 === FUNCT3_ALU.SR) {
      opName = 'sra (Shift Right Arithmetic)'
      effect = `Arithmetic-shifts x${f.rs1} right by (x${f.rs2} & 0x1F) and writes x${f.rd}${rdSuffix(f.rd)}.`
    } else {
      opName = 'Illegal funct7/funct3 Combination (Trap Cause 2)'
    }
  }

  return {
    format: isMac ? 'R-Type (Custom-0 Xapex Neural Extension)' : 'R-Type (Register-Register)',
    mnemonic: opName,
    immExplain: isMac
      ? 'Custom-0 neural instruction: mac and mac.clr read rs1 and rs2; mac.set reads rs1 (ignores rs2); mac.get ignores rs1 and rs2.'
      : 'No embedded constant — all three 5-bit register columns (rd, rs1, rs2) are active, leaving 10 bits (funct7 + funct3) to select the exact operation.',
    effect,
    spans: [
      { name: 'funct7', range: 'Bits 31..25', bits: sliceBin(f.word, 31, 25), value: fmtHex2(f.funct7), color: 'var(--hw-purple)', widthCols: 7 },
      { name: 'rs2 (Src 2)', range: 'Bits 24..20', bits: sliceBin(f.word, 24, 20), value: `x${f.rs2}`, color: 'var(--hw-amber)', widthCols: 5 },
      { name: 'rs1 (Src 1)', range: 'Bits 19..15', bits: sliceBin(f.word, 19, 15), value: `x${f.rs1}`, color: 'var(--hw-green)', widthCols: 5 },
      { name: 'funct3', range: 'Bits 14..12', bits: sliceBin(f.word, 14, 12), value: `${f.funct3}`, color: 'var(--hw-cyan)', widthCols: 3 },
      { name: 'rd (Dest)', range: 'Bits 11..7', bits: sliceBin(f.word, 11, 7), value: `x${f.rd}`, color: 'var(--vp-c-brand-1)', widthCols: 5 },
      { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: fmtHex2(f.opcode), color: 'var(--hw-pink)', widthCols: 7 },
    ],
  }
}

/** Build span layout and semantics for shift-immediate `OP_IMM` (`slli`, `srli`, `srai`) encodings. */
function buildShiftImmView(f: Rv32RawFields): BitfieldDecodeView {
  let opName = 'Illegal Shift-Immediate (Trap Cause 2)'
  if (f.funct3 === FUNCT3_ALU.SLL && f.funct7 === FUNCT7.BASE) opName = 'slli (Shift Left Logical Immediate)'
  else if (f.funct3 === FUNCT3_ALU.SR && f.funct7 === FUNCT7.BASE) opName = 'srli (Shift Right Logical Immediate)'
  else if (f.funct3 === FUNCT3_ALU.SR && f.funct7 === FUNCT7.ALT) opName = 'srai (Shift Right Arithmetic Immediate)'

  return {
    format: 'I-Type (Shift-Immediate Specialization)',
    mnemonic: opName,
    immExplain: `Bits 24..20 hold the 5-bit shift amount (shamt = ${f.shamt}), leaving Bits 31..25 as funct7 (${fmtHex2(f.funct7)}) to select shift mode (0x00 for slli/srli vs 0x20 for srai).`,
    effect: opName.startsWith('Illegal')
      ? 'Traps to mtvec with mcause = 2 (Illegal Instruction).'
      : `Shifts x${f.rs1} by ${f.shamt} bit(s) and writes result into x${f.rd}${rdSuffix(f.rd)}.`,
    spans: [
      { name: 'funct7 (Shift Mode)', range: 'Bits 31..25', bits: sliceBin(f.word, 31, 25), value: fmtHex2(f.funct7), color: 'var(--hw-purple)', widthCols: 7 },
      { name: 'shamt (Count)', range: 'Bits 24..20', bits: sliceBin(f.word, 24, 20), value: `${f.shamt}`, color: 'var(--hw-amber)', widthCols: 5 },
      { name: 'rs1 (Src 1)', range: 'Bits 19..15', bits: sliceBin(f.word, 19, 15), value: `x${f.rs1}`, color: 'var(--hw-green)', widthCols: 5 },
      { name: 'funct3', range: 'Bits 14..12', bits: sliceBin(f.word, 14, 12), value: `${f.funct3}`, color: 'var(--hw-cyan)', widthCols: 3 },
      { name: 'rd (Dest)', range: 'Bits 11..7', bits: sliceBin(f.word, 11, 7), value: `x${f.rd}`, color: 'var(--vp-c-brand-1)', widthCols: 5 },
      { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: fmtHex2(f.opcode), color: 'var(--hw-pink)', widthCols: 7 },
    ],
  }
}

/** Build span layout and semantics for privileged `SYSTEM` and Zicsr CSR instructions. */
function buildSystemView(f: Rv32RawFields): BitfieldDecodeView {
  const csrHex = `0x${fmtHexDigits(f.csr, 3)}`
  const opHex = fmtHex2(f.opcode)
  if (f.funct3 === CSR_FUNCT3.PRIV) {
    const privMap: Record<number, [string, string]> = {
      [SYSTEM_IMM.ECALL]: ['ecall (Environment Call)', 'Raises synchronous trap (mcause = 11) jumping PC to mtvec.'],
      [SYSTEM_IMM.EBREAK]: ['ebreak (Environment Breakpoint)', 'Sets halted = True and raises breakpoint trap (mcause = 3).'],
      [SYSTEM_IMM.MRET]: ['mret (Machine Trap Return)', 'Restores mstatus.MIE from MPIE and jumps PC back to mepc.'],
      [SYSTEM_IMM.WFI]: ['wfi (Wait For Interrupt)', 'Idle wait hint; advances PC to PC + 4 as a sequential no-op in the oracle.'],
    }
    const hit =
      f.rs1 === 0 && f.rd === 0 && privMap[f.csr]
        ? privMap[f.csr]
        : [
            'Illegal SYSTEM Instruction (Trap Cause 2)',
            `Unassigned SYSTEM encoding (Bits 31..20 = ${csrHex}, rs1 = x${f.rs1}, rd = x${f.rd}; valid SYSTEM words require rs1 = x0 and rd = x0); traps to mtvec with mcause = 2.`,
          ]
    return {
      format: 'I-Type (Privileged SYSTEM Instruction)',
      mnemonic: hit[0],
      immExplain: `Bits 31..20 = ${csrHex} with rs1 = x${f.rs1} and rd = x${f.rd} (privileged encodings require rs1 = x0 and rd = x0).`,
      effect: hit[1],
      spans: [
        { name: 'System Function', range: 'Bits 31..20', bits: sliceBin(f.word, 31, 20), value: csrHex, color: 'var(--hw-purple)', widthCols: 12 },
        { name: 'rs1', range: 'Bits 19..15', bits: sliceBin(f.word, 19, 15), value: `x${f.rs1}`, color: 'var(--hw-green)', widthCols: 5 },
        { name: 'funct3', range: 'Bits 14..12', bits: sliceBin(f.word, 14, 12), value: `${CSR_FUNCT3.PRIV}`, color: 'var(--hw-cyan)', widthCols: 3 },
        { name: 'rd', range: 'Bits 11..7', bits: sliceBin(f.word, 11, 7), value: `x${f.rd}`, color: 'var(--vp-c-brand-1)', widthCols: 5 },
        { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: opHex, color: 'var(--hw-pink)', widthCols: 7 },
      ],
    }
  }

  // Zicsr encodes register vs 5-bit immediate in funct3[2], and read-modify CSRRS/CSRRC in subcodes RS/RC/RSI/RCI.
  const isImm = (f.funct3 & CSR_FUNCT3.RESERVED) !== 0
  const baseMode = f.funct3 & CSR_FUNCT3.RC
  const isSetOrClear = baseMode === CSR_FUNCT3.RS || baseMode === CSR_FUNCT3.RC
  const suppressWrite = isSetOrClear && f.rs1 === 0
  const csrName = RW_CSR_NAMES[f.csr] ?? RO_CSR_NAMES[f.csr]
  const isReadOnly = f.csr in RO_CSR_NAMES
  let opName = CSR_OP_NAMES[f.funct3] ?? 'Illegal Zicsr funct3=4 (Trap Cause 2)'
  let csrEffect = 'Traps with mcause = 2 (Illegal Instruction).'
  if (f.funct3 !== CSR_FUNCT3.RESERVED) {
    if (!csrName) {
      opName = `Illegal Unimplemented CSR ${csrHex} (Trap Cause 2)`
      csrEffect = `CSR address ${csrHex} is unimplemented in Oracle; traps to mtvec with mcause = 2 without updating x${f.rd}.`
    } else if (isReadOnly && !suppressWrite) {
      opName = `Illegal Write to Read-Only CSR ${csrName} (Trap Cause 2)`
      csrEffect = `CSR ${csrName} (${csrHex}) is read-only and write is not suppressed (${isImm ? 'uimm' : 'rs1'} != 0 or csrrw/csrrwi); traps with mcause = 2.`
    } else if (suppressWrite) {
      csrEffect = `Reads CSR ${csrName} (${csrHex}) into x${f.rd}${rdSuffix(f.rd)} and suppresses write (safe read-only query because ${isImm ? 'uimm' : 'rs1'} == 0).`
    } else {
      csrEffect = `Atomically reads CSR ${csrName} (${csrHex}) into x${f.rd}${rdSuffix(f.rd)} and writes updated value using ${isImm ? `constant ${f.rs1}` : `x${f.rs1}`}.`
    }
  }
  return {
    format: 'I-Type (Zicsr Control & Status Register Access)',
    mnemonic: opName,
    immExplain: `Bits 31..20 hold unsigned 12-bit CSR address ${csrHex}${isImm ? `; Bits 19..15 hold unsigned 5-bit constant uimm = ${f.rs1}` : ''}.`,
    effect: csrEffect,
    spans: [
      { name: 'CSR Address (12-Bit)', range: 'Bits 31..20', bits: sliceBin(f.word, 31, 20), value: csrHex, color: 'var(--hw-purple)', widthCols: 12 },
      { name: isImm ? 'uimm (5-Bit)' : 'rs1 (Src 1)', range: 'Bits 19..15', bits: sliceBin(f.word, 19, 15), value: isImm ? `${f.rs1}` : `x${f.rs1}`, color: 'var(--hw-green)', widthCols: 5 },
      { name: 'funct3', range: 'Bits 14..12', bits: sliceBin(f.word, 14, 12), value: `${f.funct3}`, color: 'var(--hw-cyan)', widthCols: 3 },
      { name: 'rd (Dest)', range: 'Bits 11..7', bits: sliceBin(f.word, 11, 7), value: `x${f.rd}`, color: 'var(--vp-c-brand-1)', widthCols: 5 },
      { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: opHex, color: 'var(--hw-pink)', widthCols: 7 },
    ],
  }
}

/** Build span layout and semantics for standard I-type (`OP_IMM`, `LOAD`, `JALR`, `MISC_MEM`) instructions. */
function buildITypeView(f: Rv32RawFields): BitfieldDecodeView {
  const opHex = fmtHex2(f.opcode)
  if (f.opcode === RV32_OPCODE.MISC_MEM) {
    const fenceHex = `0x${fmtHexDigits(f.csr, 3)}`
    const opName =
      f.funct3 === FUNCT3_FENCE.FENCE
        ? 'fence (Memory Ordering Barrier)'
        : f.funct3 === FUNCT3_FENCE.FENCE_I
          ? 'fence.i (Instruction Stream Barrier)'
          : 'Illegal fence funct3 (Trap Cause 2)'
    return {
      format: 'I-Type (Memory / Instruction Stream Barrier)',
      mnemonic: opName,
      immExplain: `Bits 31..20 hold ordering mode/predecessor/successor bits (${fenceHex}) rather than an arithmetic offset.`,
      effect:
        f.funct3 === FUNCT3_FENCE.FENCE || f.funct3 === FUNCT3_FENCE.FENCE_I
          ? 'Synchronizes memory/instruction order; advances PC to PC + 4 in sequential oracle.'
          : 'Traps with mcause = 2 (Illegal Instruction).',
      spans: [
        { name: 'Ordering Flags', range: 'Bits 31..20', bits: sliceBin(f.word, 31, 20), value: fenceHex, color: 'var(--hw-purple)', widthCols: 12 },
        { name: 'rs1 (Src 1)', range: 'Bits 19..15', bits: sliceBin(f.word, 19, 15), value: `x${f.rs1}`, color: 'var(--hw-green)', widthCols: 5 },
        { name: 'funct3', range: 'Bits 14..12', bits: sliceBin(f.word, 14, 12), value: `${f.funct3}`, color: 'var(--hw-cyan)', widthCols: 3 },
        { name: 'rd (Dest)', range: 'Bits 11..7', bits: sliceBin(f.word, 11, 7), value: `x${f.rd}`, color: 'var(--vp-c-brand-1)', widthCols: 5 },
        { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: opHex, color: 'var(--hw-pink)', widthCols: 7 },
      ],
    }
  }

  const imm12 = decodeRv32Immediate(f.word, RV32_IMM_KIND.I)
  let opName = 'I-Type Operation'
  let effect = ''
  if (f.opcode === RV32_OPCODE.OP_IMM) {
    opName = I_ALU_NAMES[f.funct3]
    effect = `Reads x${f.rs1}, combines with sign-extended 12-bit constant (${imm12}), and writes x${f.rd}${rdSuffix(f.rd)}.`
  } else if (f.opcode === RV32_OPCODE.LOAD) {
    opName = LOAD_NAMES[f.funct3] ?? 'Illegal Load Width (Trap Cause 2)'
    effect = LOAD_NAMES[f.funct3]
      ? `Computes byte address x${f.rs1} + (${imm12}), reads little-endian memory, and writes x${f.rd}${rdSuffix(f.rd)}.`
      : 'Traps with mcause = 2 (Illegal Instruction).'
  } else {
    opName = f.funct3 === 0 ? 'jalr (Jump and Link Register)' : 'Illegal jalr funct3 (Trap Cause 2)'
    effect =
      f.funct3 === 0
        ? `Saves return address (PC + 4) into x${f.rd}${rdSuffix(f.rd)} and jumps to (x${f.rs1} + (${imm12})) & 0xFFFF_FFFE (traps with mcause = 0 if Bit 1 is 1).`
        : 'Traps with mcause = 2 (Illegal Instruction).'
  }

  return {
    format: 'I-Type (12-Bit Signed Constant)',
    mnemonic: opName,
    immExplain: `Bits 31..20 hold 12-bit constant 0x${fmtHexDigits(f.csr, 3)} → sign_extend(..., 12) = ${imm12}.`,
    effect,
    spans: [
      { name: '12-Bit Constant', range: 'Bits 31..20', bits: sliceBin(f.word, 31, 20), value: `${imm12}`, color: 'var(--hw-purple)', widthCols: 12 },
      { name: 'rs1 (Src 1)', range: 'Bits 19..15', bits: sliceBin(f.word, 19, 15), value: `x${f.rs1}`, color: 'var(--hw-green)', widthCols: 5 },
      { name: 'funct3', range: 'Bits 14..12', bits: sliceBin(f.word, 14, 12), value: `${f.funct3}`, color: 'var(--hw-cyan)', widthCols: 3 },
      { name: 'rd (Dest)', range: 'Bits 11..7', bits: sliceBin(f.word, 11, 7), value: `x${f.rd}`, color: 'var(--vp-c-brand-1)', widthCols: 5 },
      { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: opHex, color: 'var(--hw-pink)', widthCols: 7 },
    ],
  }
}

/** Build span layout and scrambled offset explanation for S-type memory store instructions. */
function buildSTypeView(f: Rv32RawFields): BitfieldDecodeView {
  const imm12Raw = (f.funct7 << 5) | f.rd
  const imm12 = decodeRv32Immediate(f.word, RV32_IMM_KIND.S)
  return {
    format: 'S-Type (Memory Store — Split 12-Bit Offset)',
    mnemonic: STORE_NAMES[f.funct3] ?? 'Illegal Store Width (Trap Cause 2)',
    immExplain: `Stores read both rs1 (base) and rs2 (data) with no rd, so the 12-bit offset splits across Bits 31..25 (${sliceBin(f.word, 31, 25)}) and Bits 11..7 (${sliceBin(f.word, 11, 7)}) → signed offset ${imm12}.`,
    effect: STORE_NAMES[f.funct3]
      ? `Writes low byte(s) of x${f.rs2} to memory address x${f.rs1} + (${imm12}).`
      : 'Traps with mcause = 2 (Illegal Instruction).',
    scrambleNote: `Reassembly: Bits 31..25 (${sliceBin(f.word, 31, 25)}) + Bits 11..7 (${sliceBin(f.word, 11, 7)}) → 0b${fmtBin(imm12Raw, 12)} = ${imm12}`,
    spans: [
      { name: 'Off Bits 11..5', range: 'Bits 31..25', bits: sliceBin(f.word, 31, 25), value: `0b${sliceBin(f.word, 31, 25)}`, color: 'var(--hw-purple)', widthCols: 7 },
      { name: 'rs2 (Data)', range: 'Bits 24..20', bits: sliceBin(f.word, 24, 20), value: `x${f.rs2}`, color: 'var(--hw-amber)', widthCols: 5 },
      { name: 'rs1 (Base)', range: 'Bits 19..15', bits: sliceBin(f.word, 19, 15), value: `x${f.rs1}`, color: 'var(--hw-green)', widthCols: 5 },
      { name: 'funct3', range: 'Bits 14..12', bits: sliceBin(f.word, 14, 12), value: `${f.funct3}`, color: 'var(--hw-cyan)', widthCols: 3 },
      { name: 'Off Bits 4..0', range: 'Bits 11..7', bits: sliceBin(f.word, 11, 7), value: `0b${sliceBin(f.word, 11, 7)}`, color: 'var(--hw-purple)', widthCols: 5 },
      { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: fmtHex2(f.opcode), color: 'var(--hw-pink)', widthCols: 7 },
    ],
  }
}

/** Build span layout and scrambled offset explanation for B-type conditional branches. */
function buildBTypeView(f: Rv32RawFields): BitfieldDecodeView {
  const imm13 = decodeRv32Immediate(f.word, RV32_IMM_KIND.B)
  const signedOff = imm13 >= 0 ? `+${imm13}` : `${imm13}`
  return {
    format: 'B-Type (PC-Relative Conditional Branch)',
    mnemonic: BRANCH_NAMES[f.funct3] ?? 'Illegal Branch Condition (Trap Cause 2)',
    immExplain: `Bit 31 → Off Bit 12 (sign), Bit 7 → Off Bit 11, Bits 30..25 → Off Bits 10..5, Bits 11..8 → Off Bits 4..1, plus implicit Off Bit 0 = 0 → ${signedOff} bytes.`,
    effect: BRANCH_NAMES[f.funct3]
      ? `Compares x${f.rs1} and x${f.rs2}; if condition holds, jumps to PC + (${imm13}), else advances to PC + 4.`
      : 'Traps with mcause = 2 (Illegal Instruction).',
    scrambleNote: `Reassembly: Bit 31 (${sliceBin(f.word, 31, 31)}) · Bit 7 (${sliceBin(f.word, 7, 7)}) · Bits 30..25 (${sliceBin(f.word, 30, 25)}) · Bits 11..8 (${sliceBin(f.word, 11, 8)}) · 0 → ${signedOff} B`,
    spans: [
      { name: 'S', range: '31', bits: sliceBin(f.word, 31, 31), value: sliceBin(f.word, 31, 31), color: 'var(--hw-purple)', widthCols: 1, title: 'Bit 31 -> Offset Bit 12 (Sign)' },
      { name: 'Off Bits 10..5', range: 'Bits 30..25', bits: sliceBin(f.word, 30, 25), value: `0b${sliceBin(f.word, 30, 25)}`, color: 'var(--hw-purple)', widthCols: 6 },
      { name: 'rs2 (Src 2)', range: 'Bits 24..20', bits: sliceBin(f.word, 24, 20), value: `x${f.rs2}`, color: 'var(--hw-amber)', widthCols: 5 },
      { name: 'rs1 (Src 1)', range: 'Bits 19..15', bits: sliceBin(f.word, 19, 15), value: `x${f.rs1}`, color: 'var(--hw-green)', widthCols: 5 },
      { name: 'funct3', range: 'Bits 14..12', bits: sliceBin(f.word, 14, 12), value: `${f.funct3}`, color: 'var(--hw-cyan)', widthCols: 3 },
      { name: 'Off Bits 4..1', range: 'Bits 11..8', bits: sliceBin(f.word, 11, 8), value: `0b${sliceBin(f.word, 11, 8)}`, color: 'var(--hw-purple)', widthCols: 4 },
      { name: '11', range: '7', bits: sliceBin(f.word, 7, 7), value: sliceBin(f.word, 7, 7), color: 'var(--hw-purple)', widthCols: 1, title: 'Bit 7 -> Offset Bit 11' },
      { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: fmtHex2(f.opcode), color: 'var(--hw-pink)', widthCols: 7 },
    ],
  }
}

/** Build span layout for U-type upper immediate (`LUI` / `AUIPC`) instructions. */
function buildUTypeView(f: Rv32RawFields): BitfieldDecodeView {
  const upper20Hex = `0x${fmtHexDigits(extractBits(f.word, 31, 12), 5)}`
  const fullHex = `0x${fmtHexDigits(decodeRv32Immediate(f.word, RV32_IMM_KIND.U), 8)}`
  const isLui = f.opcode === RV32_OPCODE.LUI
  return {
    format: 'U-Type (20-Bit Upper Constant)',
    mnemonic: isLui ? 'lui (Load Upper Immediate)' : 'auipc (Add Upper Immediate to Program Counter)',
    immExplain: `Bits 31..12 supply upper 20 bits (${upper20Hex}), placed in Bits 31..12 with Bits 11..0 zeroed → ${fullHex}.`,
    effect: isLui ? `Writes ${fullHex} into x${f.rd}${rdSuffix(f.rd)}.` : `Writes PC + ${fullHex} into x${f.rd}${rdSuffix(f.rd)}.`,
    spans: [
      { name: 'Upper 20-Bit Constant', range: 'Bits 31..12', bits: sliceBin(f.word, 31, 12), value: upper20Hex, color: 'var(--hw-purple)', widthCols: 20 },
      { name: 'rd (Dest)', range: 'Bits 11..7', bits: sliceBin(f.word, 11, 7), value: `x${f.rd}`, color: 'var(--vp-c-brand-1)', widthCols: 5 },
      { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: fmtHex2(f.opcode), color: 'var(--hw-pink)', widthCols: 7 },
    ],
  }
}

/** Build span layout and scrambled 21-bit offset explanation for J-type (`JAL`) jumps. */
function buildJTypeView(f: Rv32RawFields): BitfieldDecodeView {
  const imm21 = decodeRv32Immediate(f.word, RV32_IMM_KIND.J)
  const signedOff = imm21 >= 0 ? `+${imm21}` : `${imm21}`
  return {
    format: 'J-Type (21-Bit PC-Relative Jump)',
    mnemonic: 'jal (Jump and Link Subroutine)',
    immExplain: `Bit 31 → Off Bit 20 (sign), Bits 19..12 → Off Bits 19..12, Bit 20 → Off Bit 11, Bits 30..21 → Off Bits 10..1, plus implicit Off Bit 0 = 0 → ${signedOff} bytes.`,
    effect: `Saves return link address (PC + 4) into x${f.rd}${rdSuffix(f.rd)} and jumps to PC + (${imm21}).`,
    scrambleNote: `Reassembly: Bit 31 (${sliceBin(f.word, 31, 31)}) · Bits 19..12 (${sliceBin(f.word, 19, 12)}) · Bit 20 (${sliceBin(f.word, 20, 20)}) · Bits 30..21 (${sliceBin(f.word, 30, 21)}) · 0 → ${signedOff} B`,
    spans: [
      { name: 'S', range: '31', bits: sliceBin(f.word, 31, 31), value: sliceBin(f.word, 31, 31), color: 'var(--hw-purple)', widthCols: 1, title: 'Bit 31 -> Offset Bit 20 (Sign)' },
      { name: 'Off Bits 10..1', range: 'Bits 30..21', bits: sliceBin(f.word, 30, 21), value: `0b${sliceBin(f.word, 30, 21)}`, color: 'var(--hw-purple)', widthCols: 10 },
      { name: '11', range: '20', bits: sliceBin(f.word, 20, 20), value: sliceBin(f.word, 20, 20), color: 'var(--hw-purple)', widthCols: 1, title: 'Bit 20 -> Offset Bit 11' },
      { name: 'Off Bits 19..12', range: 'Bits 19..12', bits: sliceBin(f.word, 19, 12), value: `0b${sliceBin(f.word, 19, 12)}`, color: 'var(--hw-purple)', widthCols: 8 },
      { name: 'rd (Link)', range: 'Bits 11..7', bits: sliceBin(f.word, 11, 7), value: `x${f.rd}`, color: 'var(--vp-c-brand-1)', widthCols: 5 },
      { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: fmtHex2(f.opcode), color: 'var(--hw-pink)', widthCols: 7 },
    ],
  }
}

/** Decode any 32-bit instruction into bitfield spans and explanatory metadata for `<RiscvBitfieldDecoder />`. */
export function decodeBitfieldView(word: number): BitfieldDecodeView {
  const f = extractRv32Fields(word)
  if (f.opcode === RV32_OPCODE.OP || f.opcode === RV32_OPCODE.CUSTOM_0) return buildRTypeView(f)
  if (f.opcode === RV32_OPCODE.OP_IMM && (f.funct3 === FUNCT3_ALU.SLL || f.funct3 === FUNCT3_ALU.SR)) {
    return buildShiftImmView(f)
  }
  if (f.opcode === RV32_OPCODE.SYSTEM) return buildSystemView(f)
  if (
    f.opcode === RV32_OPCODE.OP_IMM ||
    f.opcode === RV32_OPCODE.LOAD ||
    f.opcode === RV32_OPCODE.JALR ||
    f.opcode === RV32_OPCODE.MISC_MEM
  ) {
    return buildITypeView(f)
  }
  if (f.opcode === RV32_OPCODE.STORE) return buildSTypeView(f)
  if (f.opcode === RV32_OPCODE.BRANCH) return buildBTypeView(f)
  if (f.opcode === RV32_OPCODE.LUI || f.opcode === RV32_OPCODE.AUIPC) return buildUTypeView(f)
  if (f.opcode === RV32_OPCODE.JAL) return buildJTypeView(f)

  return {
    format: 'Unknown / Illegal Opcode',
    mnemonic: 'Raises MCAUSE_ILLEGAL_INSN (Trap Cause 2)',
    immExplain: `Opcode ${fmtHex2(f.opcode)} is unassigned in RV32IM + Zicsr + Xapex.`,
    effect: 'Redirects PC to mtvec trap handler with mcause = 2 and mtval = offending 32-bit instruction word.',
    spans: [
      { name: 'Upper Bits', range: 'Bits 31..7', bits: sliceBin(f.word, 31, 7), value: '—', color: 'var(--vp-c-text-2)', widthCols: 25 },
      { name: 'opcode', range: 'Bits 6..0', bits: sliceBin(f.word, 6, 0), value: fmtHex2(f.opcode), color: 'var(--hw-red)', widthCols: 7 },
    ],
  }
}
