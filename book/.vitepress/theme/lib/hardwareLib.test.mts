/**
 * Purpose: Node 22 unit test suite for shared hardware visualizer libraries (`bitFormat`, `alu32`, `rv32Isa`, `rv32BitfieldView`, `oracleTraceScenarios`).
 * Usage: Run with `node --test book/.vitepress/theme/lib/hardwareLib.test.mts`.
 * Invariants: Exercises every arithmetic boundary, all RV32IM/Zicsr/Xapex opcode/funct3/funct7 branches, bitfield column sum invariants, and trace fixtures.
 */
import assert from 'node:assert/strict'
import test from 'node:test'
import { ALU_CONTROL_TABLE, ALU_OP, evalAdderSubtractor33, evalAlu32 } from './alu32.ts'
import {
  extractBits,
  fmtBin,
  fmtHex32,
  fmtHex32Underscore,
  fmtHexByte,
  fmtHexDigits,
  fmtSignedI32,
  signExtend,
  toI32,
  toU32,
} from './bitFormat.ts'
import { ORACLE_TRACE_SCENARIOS, TRACE_STEP_KIND } from './oracleTraceScenarios.ts'
import { decodeBitfieldView } from './rv32BitfieldView.ts'
import { RV32_FORMAT, RV32_IMM_KIND, decodeRv32Immediate, decodeRv32Instruction } from './rv32Isa.ts'

test('bitFormat handles unsigned/signed conversions, 32-bit full slices without shift wrap, and bounds checks', () => {
  assert.equal(toU32(-1), 0xffff_ffff)
  assert.equal(toI32(0xffff_ffff), -1)
  assert.equal(fmtSignedI32(-42), '-42')

  assert.equal(extractBits(0xdead_beef, 31, 0), 0xdead_beef)
  assert.equal(extractBits(0x8000_0001, 31, 31), 1)
  assert.equal(extractBits(0x0000_00f0, 7, 4), 0xf)
  assert.throws(() => extractBits(0, 32, 0), RangeError)
  assert.throws(() => extractBits(0, 2, 5), RangeError)

  assert.equal(signExtend(1, 1), -1)
  assert.equal(signExtend(0b1011, 4), -5)
  assert.equal(signExtend(0xffb, 12), -5)
  assert.equal(signExtend(0x8000_0000, 32), -2147483648)
  assert.throws(() => signExtend(0, 0), RangeError)
  assert.throws(() => signExtend(0, 33), RangeError)

  assert.equal(fmtHex32(0x1234_abcd), '0x1234ABCD')
  assert.equal(fmtHex32Underscore(0x1234_abcd), '0x1234_ABCD')
  assert.equal(fmtHexDigits(0x2a, 4), '002A')
  assert.equal(fmtHexByte(0x1ff), '0xFF')
  assert.equal(fmtBin(0b101, 5), '00101')
  assert.equal(fmtBin(0x8000_0001, 32), '10000000000000000000000000000001')
  assert.throws(() => fmtBin(1, 0), RangeError)
})

test('alu32 reproduces exact 33-bit carry/overflow flags and all 10 RV32I ALU operations', () => {
  assert.equal(ALU_CONTROL_TABLE.length, 11)
  const carryWrap = evalAdderSubtractor33(0xffff_ffff, 1, false)
  assert.equal(carryWrap.sum32, 0)
  assert.equal(carryWrap.carryOut, 1)
  assert.equal(carryWrap.zero, 1)

  const signedOv = evalAdderSubtractor33(0x8000_0000, 1, true)
  assert.equal(signedOv.vFlag, 1)
  assert.equal(signedOv.ltSigned, true)
  assert.equal(signedOv.ltUnsigned, false)

  assert.equal(evalAlu32(ALU_OP.ADD, 10, 32).result, 42)
  assert.equal(evalAlu32(ALU_OP.SUB, 5, 12).result, toU32(-7))
  assert.equal(evalAlu32(ALU_OP.SLT, -1, 5).result, 1)
  assert.equal(evalAlu32(ALU_OP.SLTU, 0xffff_ffff, 5).result, 0)
  assert.equal(evalAlu32(ALU_OP.AND, 0xff00, 0x0ff0).result, 0x0f00)
  assert.equal(evalAlu32(ALU_OP.OR, 0xf0, 0x0f).result, 0xff)
  assert.equal(evalAlu32(ALU_OP.XOR, 0xaa, 0xff).result, 0x55)
  assert.equal(evalAlu32(ALU_OP.SLL, 0x0000_0001, 35).shamt, 3)
  assert.equal(evalAlu32(ALU_OP.SLL, 0x0000_0001, 35).result, 8)
  assert.equal(evalAlu32(ALU_OP.SRL, 0x8000_0000, 4).result, 0x0800_0000)
  assert.equal(evalAlu32(ALU_OP.SRA, 0x8000_00f0, 4).result, 0xf800_000f)
})

test('rv32Isa & rv32BitfieldView decode all legal/illegal RV32IM, Zicsr, SYSTEM, and Xapex variants', () => {
  const cases: { word: number; format: string; prefix: string; legal?: boolean }[] = [
    { word: 0xffb0_0093, format: RV32_FORMAT.I, prefix: 'ADDI' },
    { word: 0x0040_9093, format: RV32_FORMAT.I, prefix: 'SLLI' },
    { word: 0x0040_d093, format: RV32_FORMAT.I, prefix: 'SRLI' },
    { word: 0x4010_d393, format: RV32_FORMAT.I, prefix: 'SRAI' },
    { word: 0x4040_9093, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // reserved shift funct7
    { word: 0x0020_81b3, format: RV32_FORMAT.R, prefix: 'ADD' },
    { word: 0x4020_8233, format: RV32_FORMAT.R, prefix: 'SUB' },
    { word: 0x4020_d233, format: RV32_FORMAT.R, prefix: 'SRA' },
    { word: 0x4020_c233, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // invalid funct7=0x20 funct3=4
    { word: 0x0620_81b3, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // unknown R funct7
    { word: 0x0220_c733, format: RV32_FORMAT.R, prefix: 'DIV' },
    { word: 0x0031_058b, format: RV32_FORMAT.R, prefix: 'MAC' },
    { word: 0x0063_170b, format: RV32_FORMAT.R, prefix: 'MAC.CLR' },
    { word: 0x0000_a50b, format: RV32_FORMAT.R, prefix: 'MAC.SET' },
    { word: 0x0000_b60b, format: RV32_FORMAT.R, prefix: 'MAC.GET' },
    { word: 0x0200_850b, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // reserved custom-0 funct7
    { word: 0x0000_f50b, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // reserved custom-0 funct3
    { word: 0x0000_9303, format: RV32_FORMAT.I, prefix: 'LH' },
    { word: 0x0000_f303, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // reserved load funct3
    { word: 0x0020_a623, format: RV32_FORMAT.S, prefix: 'SW' },
    { word: 0x0020_e623, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // reserved store funct3
    { word: 0xfe31_4ce3, format: RV32_FORMAT.B, prefix: 'BLT' },
    { word: 0x0031_2463, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // reserved branch funct3
    { word: 0x1234_5b37, format: RV32_FORMAT.U, prefix: 'LUI' },
    { word: 0x1234_5197, format: RV32_FORMAT.U, prefix: 'AUIPC' },
    { word: 0x0080_02ef, format: RV32_FORMAT.J, prefix: 'JAL ' },
    { word: 0x0042_80e7, format: RV32_FORMAT.I, prefix: 'JALR' },
    { word: 0x0042_90e7, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // reserved JALR funct3
    { word: 0x3420_2cf3, format: RV32_FORMAT.I, prefix: 'CSRRS' },
    { word: 0x3410_9073, format: RV32_FORMAT.I, prefix: 'CSRRW' }, // writable mepc update
    { word: 0x3410_4073, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // reserved Zicsr funct3=4
    { word: 0x9990_20f3, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // unimplemented CSR
    { word: 0xf140_10f3, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // write to read-only mhartid
    { word: 0x0000_0073, format: RV32_FORMAT.I, prefix: 'ECALL' },
    { word: 0x0010_0073, format: RV32_FORMAT.I, prefix: 'EBREAK' },
    { word: 0x1050_0073, format: RV32_FORMAT.I, prefix: 'WFI' },
    { word: 0x3020_0073, format: RV32_FORMAT.I, prefix: 'MRET' },
    { word: 0x0020_00f3, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // invalid SYSTEM priv
    { word: 0x0000_000f, format: RV32_FORMAT.I, prefix: 'FENCE' },
    { word: 0x0000_100f, format: RV32_FORMAT.I, prefix: 'FENCE.I' },
    { word: 0x0000_200f, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false }, // reserved MISC-MEM funct3
    { word: 0x0000_0000, format: RV32_FORMAT.ILLEGAL, prefix: 'ILLEGAL', legal: false },
  ]

  for (const tc of cases) {
    const decoded = decodeRv32Instruction(tc.word)
    assert.equal(decoded.format, tc.format)
    assert.equal(decoded.isLegal, tc.legal ?? true)
    assert.ok(decoded.mnemonic.startsWith(tc.prefix), `Expected ${decoded.mnemonic} to start with ${tc.prefix}`)

    // Every visual layout produced by decodeBitfieldView must cover all 32 instruction columns.
    const view = decodeBitfieldView(tc.word)
    const totalCols = view.spans.reduce((acc, sp) => acc + sp.widthCols, 0)
    assert.equal(totalCols, 32)
  }

  assert.equal(decodeRv32Immediate(0xffb0_0093, RV32_IMM_KIND.I), -5)
  assert.equal(decodeRv32Immediate(0xfe20_ae23, RV32_IMM_KIND.S), -4)
  assert.equal(decodeRv32Immediate(0xfe31_4ce3, RV32_IMM_KIND.B), -8)
  assert.equal(decodeRv32Immediate(0x0080_02ef, RV32_IMM_KIND.J), 8)
  assert.equal(decodeRv32Immediate(0x8000_0237, RV32_IMM_KIND.U), -2147483648)
  assert.match(decodeRv32Instruction(0x0000_a50b).effect, /rs2 ignored/)
  assert.match(decodeRv32Instruction(0x0000_b60b).effect, /rs1 and rs2 ignored/)
  assert.match(decodeRv32Instruction(0xf140_62f3).effect, /write suppressed because uimm=0/) // CSRRSI x5, mhartid, 0
})

test('oracleTraceScenarios carries explicit stepKind classifications and monotonic step numbers', () => {
  assert.equal(ORACLE_TRACE_SCENARIOS.length, 4)
  for (const scenario of ORACLE_TRACE_SCENARIOS) {
    assert.equal(scenario.frames[0].stepKind, TRACE_STEP_KIND.IDLE)
    for (let i = 0; i < scenario.frames.length; i++) {
      assert.equal(scenario.frames[i].stepNum, i)
      assert.ok(Object.values(TRACE_STEP_KIND).includes(scenario.frames[i].stepKind))
    }
  }
})
