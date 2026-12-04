/**
 * Purpose: Pure RV32IM + Zicsr + Xapex instruction decoder, immediate extractor, and scoped constants for textbook visualizers.
 * Usage: Imported by `RiscvBitfieldDecoder.vue`, `rv32BitfieldView.ts`, `ImmediateWireRouter.vue`, and `hardwareLib.test.mts`.
 * Invariants: Uses Node 22 erasable TypeScript (`as const` objects) and `extractBits`/`signExtend` so zero `1 << 32` wrap bugs exist.
 */
import { extractBits, fmtHex32, fmtSignedI32, signExtend, toU32 } from './bitFormat.ts'

/** Human-readable base RV32 instruction format labels. */
export const RV32_FORMAT = {
  R: 'R-type',
  I: 'I-type',
  S: 'S-type',
  B: 'B-type',
  U: 'U-type',
  J: 'J-type',
  ILLEGAL: 'Illegal',
} as const

/** Union of valid `RV32_FORMAT` values. */
export type Rv32FormatLabel = (typeof RV32_FORMAT)[keyof typeof RV32_FORMAT]

/** Immediate encoding categories decoded by `decodeRv32Immediate`. */
export const RV32_IMM_KIND = {
  I: 'I',
  S: 'S',
  B: 'B',
  U: 'U',
  J: 'J',
} as const

/** Union of immediate encoding kinds (`'I' | 'S' | 'B' | 'U' | 'J'`). */
export type Rv32ImmKind = (typeof RV32_IMM_KIND)[keyof typeof RV32_IMM_KIND]

/** Base 7-bit `opcode` (`bits[6:0]`) values supported by the Apex RV32IM + Xapex core. */
export const RV32_OPCODE = {
  LOAD: 0x03,
  CUSTOM_0: 0x0b,
  MISC_MEM: 0x0f,
  OP_IMM: 0x13,
  AUIPC: 0x17,
  STORE: 0x23,
  OP: 0x33,
  LUI: 0x37,
  BRANCH: 0x63,
  JALR: 0x67,
  JAL: 0x6f,
  SYSTEM: 0x73,
} as const

/** 3-bit `funct3` subcodes for `OP` and `OP_IMM` instructions. */
export const FUNCT3_ALU = {
  ADD_SUB: 0x0,
  SLL: 0x1,
  SLT: 0x2,
  SLTU: 0x3,
  XOR: 0x4,
  SR: 0x5,
  OR: 0x6,
  AND: 0x7,
} as const

/** 3-bit `funct3` subcodes for `BRANCH` comparisons. */
export const FUNCT3_BRANCH = {
  BEQ: 0x0,
  BNE: 0x1,
  BLT: 0x4,
  BGE: 0x5,
  BLTU: 0x6,
  BGEU: 0x7,
} as const

/** 3-bit `funct3` subcodes for `LOAD` and `STORE` memory widths. */
export const FUNCT3_MEM = {
  B: 0x0,
  H: 0x1,
  W: 0x2,
  BU: 0x4,
  HU: 0x5,
} as const

/** 3-bit `funct3` subcodes for `MISC_MEM` (`FENCE`, `FENCE.I`). */
export const FUNCT3_FENCE = {
  FENCE: 0x0,
  FENCE_I: 0x1,
} as const

/** 3-bit `funct3` subcodes for `CUSTOM_0` Xapex dual-int16 MAC instructions. */
export const XAPEX_FUNCT3 = {
  MAC: 0x0,
  CLR: 0x1,
  SET: 0x2,
  GET: 0x3,
} as const

/** Union of valid Xapex `funct3` codes (`0 | 1 | 2 | 3`). */
export type XapexFunct3 = (typeof XAPEX_FUNCT3)[keyof typeof XAPEX_FUNCT3]

/** 3-bit `funct3` subcodes for `SYSTEM` / Zicsr instructions. */
export const CSR_FUNCT3 = {
  PRIV: 0x0,
  RW: 0x1,
  RS: 0x2,
  RC: 0x3,
  RESERVED: 0x4,
  RWI: 0x5,
  RSI: 0x6,
  RCI: 0x7,
} as const

/** Scoped 7-bit `funct7` qualifiers (`bits[31:25]`). */
export const FUNCT7 = {
  BASE: 0x00,
  MULDIV: 0x01,
  ALT: 0x20,
  XAPEX_MAC: 0x00,
} as const

/** 12-bit privileged `SYSTEM` immediate identifiers (`funct3 = 0`). */
export const SYSTEM_IMM = {
  ECALL: 0x000,
  EBREAK: 0x001,
  WFI: 0x105,
  MRET: 0x302,
} as const

/** Readable/writable Machine-mode CSR addresses implemented in the Oracle. */
export const RW_CSR_NAMES: Record<number, string> = {
  0x300: 'mstatus',
  0x304: 'mie',
  0x305: 'mtvec',
  0x340: 'mscratch',
  0x341: 'mepc',
  0x342: 'mcause',
  0x343: 'mtval',
  0x344: 'mip',
  0xb00: 'mcycle',
  0xb02: 'minstret',
  0xb80: 'mcycleh',
  0xb82: 'minstreth',
}

/** Read-only Machine-mode identification CSR addresses implemented in the Oracle. */
export const RO_CSR_NAMES: Record<number, string> = {
  0x301: 'misa',
  0xf11: 'mvendorid',
  0xf12: 'marchid',
  0xf13: 'mimpid',
  0xf14: 'mhartid',
}

/** Combined lookup map of all implemented CSR names by 12-bit address. */
const CSR_NAME_BY_ADDR: Record<number, string> = {
  ...RW_CSR_NAMES,
  ...RO_CSR_NAMES,
}

/** Unpacked unsigned bitfields sliced directly from a 32-bit instruction word. */
export interface Rv32RawFields {
  /** Unsigned 32-bit instruction word. */
  word: number
  /** 7-bit opcode `[6:0]`. */
  opcode: number
  /** 5-bit destination register index `[11:7]`. */
  rd: number
  /** 3-bit sub-opcode `[14:12]`. */
  funct3: number
  /** 5-bit source register 1 or Zicsr 5-bit uimm `[19:15]`. */
  rs1: number
  /** 5-bit source register 2 `[24:20]`. */
  rs2: number
  /** 7-bit qualifier `[31:25]`. */
  funct7: number
  /** 5-bit shift immediate `[24:20]`. */
  shamt: number
  /** Unsigned 12-bit I-type/CSR slice `[31:20]`. */
  csr: number
}

/** Structured architectural decoding result returned by `decodeRv32Instruction`. */
export interface DecodedRv32Instruction {
  format: Rv32FormatLabel
  mnemonic: string
  /** Sign-extended immediate value when applicable, or `null` for register-only formats. */
  imm: number | null
  immExplain: string
  effect: string
  scrambleNote?: string
  isLegal: boolean
  fields: Rv32RawFields
}

const OP_MNEMONIC: Record<number, { base: string; alt?: string; mul: string; sym: string }> = {
  [FUNCT3_ALU.ADD_SUB]: { base: 'ADD', alt: 'SUB', mul: 'MUL', sym: '+' },
  [FUNCT3_ALU.SLL]: { base: 'SLL', mul: 'MULH', sym: '<<' },
  [FUNCT3_ALU.SLT]: { base: 'SLT', mul: 'MULHSU', sym: '<' },
  [FUNCT3_ALU.SLTU]: { base: 'SLTU', mul: 'MULHU', sym: '<u' },
  [FUNCT3_ALU.XOR]: { base: 'XOR', mul: 'DIV', sym: '^' },
  [FUNCT3_ALU.SR]: { base: 'SRL', alt: 'SRA', mul: 'DIVU', sym: '>>' },
  [FUNCT3_ALU.OR]: { base: 'OR', mul: 'REM', sym: '|' },
  [FUNCT3_ALU.AND]: { base: 'AND', mul: 'REMU', sym: '&' },
}

const LOAD_MNEMONIC: Record<number, { name: string; widthNote: string }> = {
  [FUNCT3_MEM.B]: { name: 'LB', widthNote: 'sign-extended byte' },
  [FUNCT3_MEM.H]: { name: 'LH', widthNote: 'sign-extended halfword' },
  [FUNCT3_MEM.W]: { name: 'LW', widthNote: '32-bit word' },
  [FUNCT3_MEM.BU]: { name: 'LBU', widthNote: 'zero-extended byte' },
  [FUNCT3_MEM.HU]: { name: 'LHU', widthNote: 'zero-extended halfword' },
}

const STORE_MNEMONIC: Record<number, { name: string; widthBytes: number }> = {
  [FUNCT3_MEM.B]: { name: 'SB', widthBytes: 1 },
  [FUNCT3_MEM.H]: { name: 'SH', widthBytes: 2 },
  [FUNCT3_MEM.W]: { name: 'SW', widthBytes: 4 },
}

const BRANCH_MNEMONIC: Record<number, { name: string; cond: string }> = {
  [FUNCT3_BRANCH.BEQ]: { name: 'BEQ', cond: '==' },
  [FUNCT3_BRANCH.BNE]: { name: 'BNE', cond: '!=' },
  [FUNCT3_BRANCH.BLT]: { name: 'BLT', cond: '< (signed)' },
  [FUNCT3_BRANCH.BGE]: { name: 'BGE', cond: '>= (signed)' },
  [FUNCT3_BRANCH.BLTU]: { name: 'BLTU', cond: '< (unsigned)' },
  [FUNCT3_BRANCH.BGEU]: { name: 'BGEU', cond: '>= (unsigned)' },
}

const CSR_MNEMONIC: Record<number, { name: string; usesZimm: boolean }> = {
  [CSR_FUNCT3.RW]: { name: 'CSRRW', usesZimm: false },
  [CSR_FUNCT3.RS]: { name: 'CSRRS', usesZimm: false },
  [CSR_FUNCT3.RC]: { name: 'CSRRC', usesZimm: false },
  [CSR_FUNCT3.RWI]: { name: 'CSRRWI', usesZimm: true },
  [CSR_FUNCT3.RSI]: { name: 'CSRRSI', usesZimm: true },
  [CSR_FUNCT3.RCI]: { name: 'CSRRCI', usesZimm: true },
}

/** Extract fixed RV32 bitfields from a 32-bit instruction word. */
export function extractRv32Fields(word: number): Rv32RawFields {
  const u = toU32(word)
  return {
    word: u,
    opcode: extractBits(u, 6, 0),
    rd: extractBits(u, 11, 7),
    funct3: extractBits(u, 14, 12),
    rs1: extractBits(u, 19, 15),
    rs2: extractBits(u, 24, 20),
    funct7: extractBits(u, 31, 25),
    shamt: extractBits(u, 24, 20),
    csr: extractBits(u, 31, 20),
  }
}

/** Reassemble and sign-extend an RV32 immediate for format `I`, `S`, `B`, `U`, or `J`. */
export function decodeRv32Immediate(word: number, kind: Rv32ImmKind): number {
  const u = toU32(word)
  switch (kind) {
    case RV32_IMM_KIND.I:
      return signExtend(extractBits(u, 31, 20), 12)
    case RV32_IMM_KIND.S: {
      const raw = (extractBits(u, 31, 25) << 5) | extractBits(u, 11, 7)
      return signExtend(raw, 12)
    }
    case RV32_IMM_KIND.B: {
      const raw =
        (extractBits(u, 31, 31) << 12) |
        (extractBits(u, 7, 7) << 11) |
        (extractBits(u, 30, 25) << 5) |
        (extractBits(u, 11, 8) << 1)
      return signExtend(raw, 13)
    }
    case RV32_IMM_KIND.U:
      return toU32(extractBits(u, 31, 12) << 12) | 0
    case RV32_IMM_KIND.J: {
      const raw =
        (extractBits(u, 31, 31) << 20) |
        (extractBits(u, 19, 12) << 12) |
        (extractBits(u, 20, 20) << 11) |
        (extractBits(u, 30, 21) << 1)
      return signExtend(raw, 21)
    }
  }
}

/** Construct an illegal-instruction trap descriptor carrying diagnostic reason text. */
function makeIllegal(fields: Rv32RawFields, reason: string): DecodedRv32Instruction {
  return {
    format: RV32_FORMAT.ILLEGAL,
    mnemonic: 'ILLEGAL',
    imm: null,
    immExplain: 'none',
    effect: `${reason} -> raises trap MCAUSE_ILLEGAL_INSN (2)`,
    isLegal: false,
    fields,
  }
}

/** Decode R-type `OP` (`RV32I` arithmetic/logic and `RV32M` mul/div) instructions. */
function decodeOp(f: Rv32RawFields): DecodedRv32Instruction {
  const entry = OP_MNEMONIC[f.funct3]
  const name =
    f.funct7 === FUNCT7.BASE
      ? entry?.base
      : f.funct7 === FUNCT7.MULDIV
        ? entry?.mul
        : f.funct7 === FUNCT7.ALT
          ? entry?.alt
          : undefined
  if (!name) {
    return makeIllegal(f, `Reserved R-type funct3=${f.funct3}, funct7=${f.funct7}`)
  }
  const opSym =
    f.funct7 === FUNCT7.MULDIV
      ? name.toLowerCase()
      : name === 'SUB'
        ? '-'
        : name === 'SRA'
          ? '>>a'
          : (entry?.sym ?? '')
  return {
    format: RV32_FORMAT.R,
    mnemonic: `${name} x${f.rd}, x${f.rs1}, x${f.rs2}`,
    imm: null,
    immExplain: 'none (R-type)',
    effect: `x${f.rd} <= ${f.funct7 === FUNCT7.MULDIV ? `${opSym}(x${f.rs1}, x${f.rs2})` : `x${f.rs1} ${opSym} x${f.rs2}`}; pc <= pc + 4`,
    isLegal: true,
    fields: f,
  }
}

/** Decode I-type `OP_IMM` arithmetic, comparison, and shift-immediate instructions. */
function decodeOpImm(f: Rv32RawFields): DecodedRv32Instruction {
  const imm = decodeRv32Immediate(f.word, RV32_IMM_KIND.I)
  if (f.funct3 === FUNCT3_ALU.SLL && f.funct7 === FUNCT7.BASE) {
    return {
      format: RV32_FORMAT.I,
      mnemonic: `SLLI x${f.rd}, x${f.rs1}, ${f.shamt}`,
      imm: f.shamt,
      immExplain: `shamt=${f.shamt} (5 bits)`,
      effect: `x${f.rd} <= x${f.rs1} << ${f.shamt}; pc <= pc + 4`,
      isLegal: true,
      fields: f,
    }
  }
  if (f.funct3 === FUNCT3_ALU.SR && (f.funct7 === FUNCT7.BASE || f.funct7 === FUNCT7.ALT)) {
    const name = f.funct7 === FUNCT7.ALT ? 'SRAI' : 'SRLI'
    return {
      format: RV32_FORMAT.I,
      mnemonic: `${name} x${f.rd}, x${f.rs1}, ${f.shamt}`,
      imm: f.shamt,
      immExplain: `shamt=${f.shamt} (bit 30=${f.funct7 === FUNCT7.ALT ? 1 : 0})`,
      effect: `x${f.rd} <= x${f.rs1} ${f.funct7 === FUNCT7.ALT ? '>>a' : '>>'} ${f.shamt}; pc <= pc + 4`,
      isLegal: true,
      fields: f,
    }
  }
  if (f.funct3 === FUNCT3_ALU.SLL || f.funct3 === FUNCT3_ALU.SR) {
    return makeIllegal(f, `Reserved shift funct7=${f.funct7}`)
  }
  const simpleNames: Record<number, { name: string; sym: string }> = {
    [FUNCT3_ALU.ADD_SUB]: { name: 'ADDI', sym: '+' },
    [FUNCT3_ALU.SLT]: { name: 'SLTI', sym: '<' },
    [FUNCT3_ALU.SLTU]: { name: 'SLTIU', sym: '<u' },
    [FUNCT3_ALU.XOR]: { name: 'XORI', sym: '^' },
    [FUNCT3_ALU.OR]: { name: 'ORI', sym: '|' },
    [FUNCT3_ALU.AND]: { name: 'ANDI', sym: '&' },
  }
  const spec = simpleNames[f.funct3]
  return {
    format: RV32_FORMAT.I,
    mnemonic: `${spec.name} x${f.rd}, x${f.rs1}, ${fmtSignedI32(imm)}`,
    imm,
    immExplain: `sext(inst[31:20]) = ${fmtSignedI32(imm)}`,
    effect: `x${f.rd} <= x${f.rs1} ${spec.sym} ${fmtSignedI32(imm)}; pc <= pc + 4`,
    isLegal: true,
    fields: f,
  }
}

/** Decode `LOAD` and `STORE` memory access instructions. */
function decodeLoadOrStore(f: Rv32RawFields): DecodedRv32Instruction {
  if (f.opcode === RV32_OPCODE.LOAD) {
    const spec = LOAD_MNEMONIC[f.funct3]
    if (!spec) return makeIllegal(f, `Reserved LOAD funct3=${f.funct3}`)
    const imm = decodeRv32Immediate(f.word, RV32_IMM_KIND.I)
    return {
      format: RV32_FORMAT.I,
      mnemonic: `${spec.name} x${f.rd}, ${fmtSignedI32(imm)}(x${f.rs1})`,
      imm,
      immExplain: `sext(inst[31:20]) = ${fmtSignedI32(imm)}`,
      effect: `x${f.rd} <= mem[x${f.rs1} + ${fmtSignedI32(imm)}] (${spec.widthNote}); pc <= pc + 4`,
      isLegal: true,
      fields: f,
    }
  }
  const spec = STORE_MNEMONIC[f.funct3]
  if (!spec) return makeIllegal(f, `Reserved STORE funct3=${f.funct3}`)
  const imm = decodeRv32Immediate(f.word, RV32_IMM_KIND.S)
  return {
    format: RV32_FORMAT.S,
    mnemonic: `${spec.name} x${f.rs2}, ${fmtSignedI32(imm)}(x${f.rs1})`,
    imm,
    immExplain: `sext({inst[31:25], inst[11:7]}) = ${fmtSignedI32(imm)}`,
    effect: `mem[x${f.rs1} + ${fmtSignedI32(imm)}] <= x${f.rs2}[${spec.widthBytes * 8 - 1}:0]; pc <= pc + 4`,
    scrambleNote: 'rs2 stays at bits [24:20]; rd slot [11:7] holds imm[4:0].',
    isLegal: true,
    fields: f,
  }
}

/** Decode B-type conditional branch instructions. */
function decodeBranch(f: Rv32RawFields): DecodedRv32Instruction {
  const spec = BRANCH_MNEMONIC[f.funct3]
  if (!spec) return makeIllegal(f, `Reserved BRANCH funct3=${f.funct3}`)
  const imm = decodeRv32Immediate(f.word, RV32_IMM_KIND.B)
  return {
    format: RV32_FORMAT.B,
    mnemonic: `${spec.name} x${f.rs1}, x${f.rs2}, ${fmtSignedI32(imm)}`,
    imm,
    immExplain: `sext({inst[31], inst[7], inst[30:25], inst[11:8], 0}) = ${fmtSignedI32(imm)}`,
    effect: `if (x${f.rs1} ${spec.cond} x${f.rs2}) pc <= pc + ${fmtSignedI32(imm)}; else pc <= pc + 4`,
    scrambleNote: 'B-type keeps bit 31 as sign and maps bit 7 to imm[11] so rd slot never aliases rs1/rs2.',
    isLegal: true,
    fields: f,
  }
}

/** Decode `CUSTOM_0` Xapex dual-int16 MAC instructions (`mac`, `mac.clr`, `mac.set`, `mac.get`). */
function decodeCustom0(f: Rv32RawFields): DecodedRv32Instruction {
  if (f.funct7 !== FUNCT7.XAPEX_MAC) {
    return makeIllegal(f, `Reserved custom-0 funct3=${f.funct3}, funct7=${f.funct7}`)
  }
  const common = { format: RV32_FORMAT.R, imm: null, immExplain: 'none (R-type custom-0)', isLegal: true, fields: f }
  switch (f.funct3) {
    case XAPEX_FUNCT3.MAC:
      return { ...common, mnemonic: `MAC x${f.rd}, x${f.rs1}, x${f.rs2}`, effect: `mac_acc <= sat32(mac_acc + dot16(x${f.rs1}, x${f.rs2})); x${f.rd} <= mac_acc; pc <= pc + 4` }
    case XAPEX_FUNCT3.CLR:
      return { ...common, mnemonic: `MAC.CLR x${f.rd}, x${f.rs1}, x${f.rs2}`, effect: `mac_acc <= sat32(dot16(x${f.rs1}, x${f.rs2})); x${f.rd} <= mac_acc; pc <= pc + 4` }
    case XAPEX_FUNCT3.SET:
      return { ...common, mnemonic: `MAC.SET x${f.rd}, x${f.rs1}`, effect: `mac_acc <= x${f.rs1} (rs2 ignored); x${f.rd} <= mac_acc; pc <= pc + 4` }
    case XAPEX_FUNCT3.GET:
      return { ...common, mnemonic: `MAC.GET x${f.rd}`, effect: `x${f.rd} <= mac_acc (rs1 and rs2 ignored); pc <= pc + 4` }
    default:
      return makeIllegal(f, `Reserved custom-0 funct3=${f.funct3}, funct7=${f.funct7}`)
  }
}

/** Decode privileged `SYSTEM` encodings (`ECALL`, `EBREAK`, `MRET`, `WFI`). */
function decodePrivSystem(f: Rv32RawFields): DecodedRv32Instruction {
  const privSpecs: Record<number, { mnemonic: string; effect: string }> = {
    [SYSTEM_IMM.ECALL]: { mnemonic: 'ECALL', effect: 'mepc <= pc; mcause <= 11 (M-mode ecall); pc <= mtvec' },
    [SYSTEM_IMM.EBREAK]: { mnemonic: 'EBREAK', effect: 'mepc <= pc; mcause <= 3 (breakpoint); pc <= mtvec' },
    [SYSTEM_IMM.MRET]: { mnemonic: 'MRET', effect: 'pc <= mepc; restore mstatus.MIE <= MPIE' },
    [SYSTEM_IMM.WFI]: { mnemonic: 'WFI', effect: 'wait-for-interrupt hint; pc <= pc + 4' },
  }
  const spec = f.rd === 0 && f.rs1 === 0 ? privSpecs[f.csr] : undefined
  if (!spec) {
    return makeIllegal(f, `Invalid SYSTEM priv instruction funct12=0x${f.csr.toString(16)}`)
  }
  return {
    format: RV32_FORMAT.I,
    mnemonic: spec.mnemonic,
    imm: f.csr,
    immExplain: `funct12=0x${f.csr.toString(16).padStart(3, '0')}`,
    effect: spec.effect,
    isLegal: true,
    fields: f,
  }
}

/** Decode Zicsr control/status register instructions with read-only suppression rules. */
function decodeZicsr(f: Rv32RawFields): DecodedRv32Instruction {
  const csrSpec = CSR_MNEMONIC[f.funct3]
  if (!csrSpec) return makeIllegal(f, `Reserved CSR funct3=${f.funct3}`)
  const csrName = CSR_NAME_BY_ADDR[f.csr]
  if (!csrName) return makeIllegal(f, `Unimplemented CSR 0x${f.csr.toString(16).padStart(3, '0')}`)
  // RISC-V Zicsr suppresses side-effecting CSR writes when rs1/uimm is zero for CSRRS/CSRRC/CSRRSI/CSRRCI.
  const isReadWriteOp = f.funct3 === CSR_FUNCT3.RW || f.funct3 === CSR_FUNCT3.RWI
  const suppressWrite = !isReadWriteOp && f.rs1 === 0
  if (f.csr in RO_CSR_NAMES && !suppressWrite) {
    return makeIllegal(f, `Write attempted to read-only CSR ${csrName}`)
  }
  const srcLabel = csrSpec.usesZimm ? String(f.rs1) : `x${f.rs1}`
  const suppressTarget = csrSpec.usesZimm ? 'uimm' : srcLabel
  return {
    format: RV32_FORMAT.I,
    mnemonic: `${csrSpec.name} x${f.rd}, ${csrName}, ${srcLabel}`,
    imm: f.csr,
    immExplain: `csr=${csrName} (0x${f.csr.toString(16).padStart(3, '0')})`,
    effect: suppressWrite
      ? `x${f.rd} <= ${csrName} (write suppressed because ${suppressTarget}=0); pc <= pc + 4`
      : `x${f.rd} <= ${csrName}; ${csrName} <= atomic_op(${csrName}, ${srcLabel}); pc <= pc + 4`,
    isLegal: true,
    fields: f,
  }
}

/** Decode `LUI`, `AUIPC`, `JAL`, `JALR`, and `MISC_MEM` (`FENCE`/`FENCE.I`) instructions. */
function decodeUpperJumpOrFence(f: Rv32RawFields): DecodedRv32Instruction {
  if (f.opcode === RV32_OPCODE.LUI || f.opcode === RV32_OPCODE.AUIPC) {
    const imm = decodeRv32Immediate(f.word, RV32_IMM_KIND.U)
    const isLui = f.opcode === RV32_OPCODE.LUI
    return {
      format: RV32_FORMAT.U,
      mnemonic: `${isLui ? 'LUI' : 'AUIPC'} x${f.rd}, ${fmtHex32(imm)}`,
      imm,
      immExplain: `{inst[31:12], 12'b0} = ${fmtHex32(imm)}`,
      effect: isLui ? `x${f.rd} <= ${fmtHex32(imm)}; pc <= pc + 4` : `x${f.rd} <= pc + ${fmtHex32(imm)}; pc <= pc + 4`,
      isLegal: true,
      fields: f,
    }
  }
  if (f.opcode === RV32_OPCODE.JAL) {
    const imm = decodeRv32Immediate(f.word, RV32_IMM_KIND.J)
    return {
      format: RV32_FORMAT.J,
      mnemonic: `JAL x${f.rd}, ${fmtSignedI32(imm)}`,
      imm,
      immExplain: `sext({inst[31], inst[19:12], inst[20], inst[30:21], 0}) = ${fmtSignedI32(imm)}`,
      effect: `x${f.rd} <= pc + 4; pc <= pc + ${fmtSignedI32(imm)}`,
      scrambleNote: 'J-type keeps bit 31 as sign and maps inst[20] to imm[11] across a +/-1 MiB window.',
      isLegal: true,
      fields: f,
    }
  }
  if (f.opcode === RV32_OPCODE.JALR) {
    if (f.funct3 !== 0x0) return makeIllegal(f, `Reserved JALR funct3=${f.funct3}`)
    const imm = decodeRv32Immediate(f.word, RV32_IMM_KIND.I)
    return {
      format: RV32_FORMAT.I,
      mnemonic: `JALR x${f.rd}, ${fmtSignedI32(imm)}(x${f.rs1})`,
      imm,
      immExplain: `sext(inst[31:20]) = ${fmtSignedI32(imm)}`,
      effect: `x${f.rd} <= pc + 4; pc <= (x${f.rs1} + ${fmtSignedI32(imm)}) & ~1`,
      isLegal: true,
      fields: f,
    }
  }
  if (f.funct3 !== FUNCT3_FENCE.FENCE && f.funct3 !== FUNCT3_FENCE.FENCE_I) {
    return makeIllegal(f, `Reserved MISC-MEM funct3=${f.funct3}`)
  }
  return {
    format: RV32_FORMAT.I,
    mnemonic: f.funct3 === FUNCT3_FENCE.FENCE_I ? 'FENCE.I' : 'FENCE',
    imm: f.csr,
    immExplain: 'ordering mask',
    effect: 'enforce memory/instruction ordering (architectural NOP on in-order core); pc <= pc + 4',
    isLegal: true,
    fields: f,
  }
}

/**
 * Decode any 32-bit RV32IM + Zicsr + Xapex instruction word into structured fields and semantics.
 * Annotated flat dispatcher routing opcodes cleanly to <=55-LOC format decoders.
 */
export function decodeRv32Instruction(word: number): DecodedRv32Instruction {
  const f = extractRv32Fields(word)
  switch (f.opcode) {
    case RV32_OPCODE.OP:
      return decodeOp(f)
    case RV32_OPCODE.OP_IMM:
      return decodeOpImm(f)
    case RV32_OPCODE.LOAD:
    case RV32_OPCODE.STORE:
      return decodeLoadOrStore(f)
    case RV32_OPCODE.BRANCH:
      return decodeBranch(f)
    case RV32_OPCODE.LUI:
    case RV32_OPCODE.AUIPC:
    case RV32_OPCODE.JAL:
    case RV32_OPCODE.JALR:
    case RV32_OPCODE.MISC_MEM:
      return decodeUpperJumpOrFence(f)
    case RV32_OPCODE.CUSTOM_0:
      return decodeCustom0(f)
    case RV32_OPCODE.SYSTEM:
      return f.funct3 === CSR_FUNCT3.PRIV ? decodePrivSystem(f) : decodeZicsr(f)
    default:
      return makeIllegal(f, `Unknown opcode 0x${f.opcode.toString(16).padStart(2, '0')}`)
  }
}
