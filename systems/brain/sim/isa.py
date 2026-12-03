"""RISC-V RV32IM + Zicsr + Xapex ISA encodings, bitfields, and fixed-width arithmetic.

Purpose:
  Provide the single declarative source of truth for RISC-V 32-bit instruction
  formats (R/I/S/B/U/J), opcode/funct/CSR/trap enumerations, bit-exact immediate
  codecs, fixed-width two's-complement math, and readable assembly builders.

Plain-English Glossary:
  - XLEN    : Architectural integer register width in bits (32 bits for RV32).
  - BitField: Contiguous bit slice `[hi:lo]` inside a 32-bit instruction word.
  - WARL    : Write-Any/Read-Legal Control and Status Register (CSR) masking rule.
  - Xapex   : Custom dual-16-bit saturating Multiply-Accumulate (MAC) extension (`0x0B`).

Usage:
  from isa import Opcode, AluFunct3, DecodedInsn, asm, decode_imm, u32, s32
  word = asm.alu_i(AluFunct3.ADD_SUB, rd=1, rs1=0, imm=-5)
  imm = decode_imm(word)  # -> -5

Invariants:
  - Every `ImmFormat` (`IMM_I`, `IMM_S`, `IMM_B`, `IMM_U`, `IMM_J`) uses a single
    segment table for both `encode()` and `decode()`, preventing encoder/decoder skew.
  - Bit-slice indices match `systems/brain/rtl/core/imm_gen.sv` bit-for-bit.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum, IntFlag

# ---------------------------------------------------------------------------
# Architectural Widths, Masks & Numeric Bounds
# ---------------------------------------------------------------------------
XLEN = 32
INSN_SIZE_BYTES = 4
WORD_BYTES = 4
BITS_PER_BYTE = 8
BYTE_MASK = 0xFF
HALF_BITS = 16
HALF_MASK = 0xFFFF
SHAMT_WIDTH = 5
SHAMT_MASK = 0x1F

MASK32 = 0xFFFF_FFFF
MASK64 = (1 << 64) - 1
MASK64_HI32 = 0xFFFF_FFFF_0000_0000
UINT32_MAX = MASK32
UINT64_MAX = MASK64
INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1

WORD_ALIGN_MASK = 0xFFFF_FFFC
WORD_ALIGN_LOW_BITS = 0x3
JALR_TARGET_MASK = 0xFFFF_FFFE
UPPER20_MASK = 0xFFFF_F000
MCAUSE_CODE_MASK = 0x7FFF_FFFF
MCAUSE_INTERRUPT_BIT = 1 << 31
MTVEC_MODE_MASK = 0x3
VALID_BUS_WIDTHS = (1, 2, 4)


# ---------------------------------------------------------------------------
# Fixed-Width Two's-Complement Math & 64-Bit Split Counter
# ---------------------------------------------------------------------------
def u32(val: int) -> int:
    """Wrap an arbitrary Python integer into unsigned 32-bit range [0, 2^32 - 1] (mod 2^32)."""
    return val & MASK32


def sign_extend(val: int, bits: int) -> int:
    """Sign-extend `bits`-wide `val` via `(val ^ (1 << (bits - 1))) - (1 << (bits - 1))`."""
    # Flipping the top sign bit (MSB) swaps [0..2^(bits-1)-1] and [2^(bits-1)..2^bits-1];
    # subtracting 2^(bits-1) maps [0..2^bits-1] onto signed two's-complement range.
    sign_bit = 1 << (bits - 1)
    mask = (1 << bits) - 1
    val &= mask
    return (val ^ sign_bit) - sign_bit


def s32(val: int) -> int:
    """Interpret lower 32 bits as signed two's complement: S_32(b) = U_32(b) - b_31 * 2^32."""
    return sign_extend(val, 32)


def s16(val: int) -> int:
    """Interpret lower 16 bits as signed two's complement: S_16(b) = U_16(b) - b_15 * 2^16."""
    return sign_extend(val, 16)


def sat32(val: int) -> int:
    """Clamp an integer to signed 32-bit bounds [INT32_MIN, INT32_MAX] without wrapping."""
    if val < INT32_MIN:
        return INT32_MIN
    if val > INT32_MAX:
        return INT32_MAX
    return val


def trunc_div_s32(dividend: int, divisor: int) -> int:
    """Divide signed 32-bit integers toward zero with non-trapping RISC-V corner semantics."""
    if divisor == 0:
        return -1
    if dividend == INT32_MIN and divisor == -1:
        return INT32_MIN
    # Truncate magnitude toward zero rather than Python's floor division (// toward -inf).
    q = abs(dividend) // abs(divisor)
    return -q if (dividend < 0) ^ (divisor < 0) else q


def pack_i16(lo: int, hi: int) -> int:
    """Pack `lo` (Bits 15..0) and `hi` (Bits 31..16) signed 16-bit lanes into a 32-bit word."""
    return ((hi & HALF_MASK) << HALF_BITS) | (lo & HALF_MASK)


def unpack_i16_pair(word: int) -> tuple[int, int]:
    """Unpack a 32-bit word into signed 16-bit `(lo, hi)` SIMD lanes (`Bits 15..0`, `Bits 31..16`)."""
    return s16(word), s16(word >> HALF_BITS)


@dataclass(slots=True)
class Counter64:
    """64-bit unsigned hardware counter supporting 32-bit split bus reads and writes."""

    value: int = 0

    def reset(self, value: int = 0) -> None:
        """Reset counter to `value` masked to 64 unsigned bits."""
        self.value = value & MASK64

    def tick(self) -> None:
        """Advance counter by one step modulo 2^64."""
        self.value = (self.value + 1) & MASK64

    def read_half(self, *, hi: bool) -> int:
        """Return Bits 63..32 (`hi=True`) or Bits 31..0 (`hi=False`) as unsigned 32-bit word."""
        return u32(self.value >> XLEN) if hi else u32(self.value)

    def write_half(self, val: int, *, hi: bool) -> None:
        """Replace Bits 63..32 (`hi=True`) or Bits 31..0 (`hi=False`), preserving the other half."""
        if hi:
            self.value = (self.value & MASK32) | (u32(val) << XLEN)
        else:
            self.value = (self.value & MASK64_HI32) | u32(val)


# ---------------------------------------------------------------------------
# Declarative BitField & Immediate Format Codecs
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class BitField:
    """Contiguous bit slice `[hi:lo]` inside a 32-bit word (mirrors Verilog `word[hi:lo]`)."""

    hi: int
    lo: int

    def __post_init__(self) -> None:
        """Validate slice ordering and 32-bit word bounds."""
        if not (0 <= self.lo <= self.hi < XLEN):
            raise ValueError(f"Invalid BitField [{self.hi}:{self.lo}] for {XLEN}-bit word")

    @property
    def width(self) -> int:
        """Return the number of bits spanned by `[hi:lo]`."""
        return self.hi - self.lo + 1

    @property
    def mask(self) -> int:
        """Return right-aligned bitmask `(1 << width) - 1`."""
        return (1 << self.width) - 1

    def extract(self, word: int) -> int:
        """Read unsigned slice `word[hi:lo]` right-aligned to Bit 0."""
        return (word >> self.lo) & self.mask

    def place(self, val: int) -> int:
        """Mask `val` to field width and shift it into `[hi:lo]`."""
        return (val & self.mask) << self.lo


@dataclass(frozen=True, slots=True)
class BitSegment:
    """One contiguous slice mapping `insn[insn_hi:insn_lo]` <-> `imm[imm_lo + width - 1 : imm_lo]`."""

    insn_hi: int
    insn_lo: int
    imm_lo: int

    @property
    def field(self) -> BitField:
        """Return the `BitField` located inside the 32-bit instruction word."""
        return BitField(self.insn_hi, self.insn_lo)


@dataclass(frozen=True, slots=True)
class ImmFormat:
    """Single-source declarative codec for one RISC-V immediate bitfield layout."""

    width: int
    segments: tuple[BitSegment, ...]
    signed: bool = True

    def encode(self, imm: int) -> int:
        """Scatter immediate bits from `imm` into their 32-bit instruction positions."""
        word = 0
        for seg in self.segments:
            word |= seg.field.place(imm >> seg.imm_lo)
        return word

    def decode(self, insn: int) -> int:
        """Gather scattered instruction bits into an immediate (sign-extended when `signed`)."""
        raw = 0
        for seg in self.segments:
            raw |= seg.field.extract(insn) << seg.imm_lo
        return sign_extend(raw, self.width) if self.signed else raw


# Stationary RISC-V instruction fields shared across formats
FIELD_OPCODE = BitField(6, 0)
FIELD_RD = BitField(11, 7)
FIELD_FUNCT3 = BitField(14, 12)
FIELD_RS1 = BitField(19, 15)
FIELD_RS2 = BitField(24, 20)
FIELD_FUNCT7 = BitField(31, 25)
FIELD_CSR = BitField(31, 20)
FIELD_SHAMT = BitField(24, 20)

# Five RISC-V immediate formats listed MSB-to-LSB to match `imm_gen.sv` bit-for-bit
IMM_I = ImmFormat(width=12, segments=(BitSegment(31, 20, imm_lo=0),))
IMM_S = ImmFormat(
    width=12,
    segments=(
        BitSegment(31, 25, imm_lo=5),
        BitSegment(11, 7, imm_lo=0),
    ),
)
IMM_B = ImmFormat(
    width=13,
    segments=(
        BitSegment(31, 31, imm_lo=12),
        BitSegment(7, 7, imm_lo=11),
        BitSegment(30, 25, imm_lo=5),
        BitSegment(11, 8, imm_lo=1),
    ),
)
IMM_U = ImmFormat(
    width=32,
    signed=False,
    segments=(BitSegment(31, 12, imm_lo=12),),
)
IMM_J = ImmFormat(
    width=21,
    segments=(
        BitSegment(31, 31, imm_lo=20),
        BitSegment(19, 12, imm_lo=12),
        BitSegment(20, 20, imm_lo=11),
        BitSegment(30, 21, imm_lo=1),
    ),
)


# ---------------------------------------------------------------------------
# Scoped ISA, CSR & Trap Enumerations
# ---------------------------------------------------------------------------
class Opcode(IntEnum):
    """Primary 7-bit RISC-V `opcode` encodings (`insn[6:0]`)."""

    LOAD = 0x03
    CUSTOM0 = 0x0B      # Reserved RISC-V custom-0 space used by Xapex MAC
    MISC_MEM = 0x0F     # Memory ordering barriers (`fence` / `fence.i`)
    OP_IMM = 0x13       # Register-immediate ALU & shift operations
    AUIPC = 0x17
    STORE = 0x23
    OP = 0x33           # Register-register RV32I + RV32M ALU operations
    LUI = 0x37
    BRANCH = 0x63
    JALR = 0x67
    JAL = 0x6F
    SYSTEM = 0x73       # System (`ecall`/`ebreak`/`mret`/`wfi`) and Zicsr CSR instructions


class Funct7(IntEnum):
    """7-bit `funct7` selectors (`insn[31:25]`)."""

    BASE = 0x00
    MULDIV = 0x01
    ALT = 0x20


class AluFunct3(IntEnum):
    """3-bit `funct3` selectors for RV32I base integer and shift operations."""

    ADD_SUB = 0
    SLL = 1
    SLT = 2
    SLTU = 3
    XOR = 4
    SRL_SRA = 5
    OR = 6
    AND = 7


class AluOp(IntEnum):
    """4-bit hardware ALU operation selector `{alt, funct3[2:0]}` matching `alu.sv`."""

    ADD = 0b0000
    SUB = 0b1000
    SLL = 0b0001
    SLT = 0b0010
    SLTU = 0b0011
    XOR = 0b0100
    SRL = 0b0101
    SRA = 0b1101
    OR = 0b0110
    AND = 0b0111

    @classmethod
    def from_fields(cls, funct3: int, *, alt: bool = False) -> AluOp:
        """Pack `(alt, funct3)` into the 4-bit `AluOp` selector."""
        return cls(((1 if alt else 0) << 3) | (funct3 & FIELD_FUNCT3.mask))


class MulDivFunct3(IntEnum):
    """3-bit `funct3` selectors for RV32M multiply/divide operations (`funct7 = 0x01`)."""

    MUL = 0
    MULH = 1
    MULHSU = 2
    MULHU = 3
    DIV = 4
    DIVU = 5
    REM = 6
    REMU = 7


class BranchFunct3(IntEnum):
    """3-bit `funct3` selectors for B-type conditional branch comparisons."""

    BEQ = 0
    BNE = 1
    BLT = 4
    BGE = 5
    BLTU = 6
    BGEU = 7


class LoadFunct3(IntEnum):
    """3-bit `funct3` selectors for memory load width and sign extension."""

    LB = 0
    LH = 1
    LW = 2
    LBU = 4
    LHU = 5


class StoreFunct3(IntEnum):
    """3-bit `funct3` selectors for memory store width."""

    SB = 0
    SH = 1
    SW = 2


class MiscMemFunct3(IntEnum):
    """3-bit `funct3` selectors for `MISC_MEM` ordering barriers."""

    FENCE = 0
    FENCE_I = 1


class JalrFunct3(IntEnum):
    """3-bit `funct3` selector required by `jalr`."""

    JALR = 0


class SystemFunct3(IntEnum):
    """3-bit `funct3` selectors for privileged `SYSTEM` and `Zicsr` instructions."""

    PRIV = 0
    CSRRW = 1
    CSRRS = 2
    CSRRC = 3
    CSRRWI = 5
    CSRRSI = 6
    CSRRCI = 7


class PrivFunct12(IntEnum):
    """12-bit `funct12` payloads (`insn[31:20]`) for privileged `SYSTEM` words."""

    ECALL = 0x000
    EBREAK = 0x001
    WFI = 0x105
    MRET = 0x302


class MacFunct3(IntEnum):
    """3-bit `funct3` selectors for Xapex custom-0 dual-int16 saturating MAC ops."""

    ACC = 0
    CLR = 1
    SET = 2
    GET = 3


class CsrAddr(IntEnum):
    """12-bit Machine-mode Control and Status Register (CSR) addresses."""

    MSTATUS = 0x300
    MISA = 0x301              # Hardwired read-only in this core; writes trap as illegal
    MIE = 0x304
    MTVEC = 0x305
    MSCRATCH = 0x340
    MEPC = 0x341
    MCAUSE = 0x342
    MTVAL = 0x343
    MIP = 0x344
    MCYCLE = 0xB00
    MINSTRET = 0xB02
    MCYCLEH = 0xB80
    MINSTRETH = 0xB82
    MVENDORID = 0xF11
    MARCHID = 0xF12
    MIMPID = 0xF13
    MHARTID = 0xF14


class MstatusBit(IntFlag):
    """Bitmasks inside the `mstatus` Machine Status CSR."""

    MIE = 1 << 3              # Master Machine Interrupt Enable
    MPIE = 1 << 7             # Machine Previous Interrupt Enable (saved across `mret`)
    MPP_M = 0b11 << 11        # Machine Previous Privilege fixed to Machine mode (0b11)


class IrqBit(IntFlag):
    """Interrupt-enable and pending bit positions shared by `mie` and `mip`."""

    MSIE = 1 << 3             # Machine Software Interrupt
    MTIE = 1 << 7             # Machine Timer Interrupt (CLINT)
    MEIE = 1 << 11            # Machine External Interrupt


class MtvecMode(IntEnum):
    """2-bit trap-vector dispatch modes in `mtvec[1:0]`."""

    DIRECT = 0
    VECTORED = 1


class TrapCause(IntEnum):
    """RISC-V Machine-mode exception and interrupt cause codes written to `mcause`."""

    INSN_MISALIGNED = 0
    INSN_ACCESS_FAULT = 1
    ILLEGAL_INSN = 2
    BREAKPOINT = 3
    LOAD_MISALIGNED = 4
    LOAD_ACCESS_FAULT = 5
    STORE_MISALIGNED = 6
    STORE_ACCESS_FAULT = 7
    ECALL_M = 11
    INT_M_SW = MCAUSE_INTERRUPT_BIT | 3
    INT_M_TIMER = MCAUSE_INTERRUPT_BIT | 7
    INT_M_EXT = MCAUSE_INTERRUPT_BIT | 11

    @property
    def code(self) -> int:
        """Return the 31-bit exception/interrupt code without the top interrupt flag."""
        return int(self) & MCAUSE_CODE_MASK


# Bits 31..30 = 0b01 (RV32), Bit 23 = 'X' custom, Bit 12 = 'M', Bit 8 = 'I'
MISA_RV32IMX = 0x4080_1100


# ---------------------------------------------------------------------------
# Format Encoders, Immediate Mux, DecodedInsn & Assembly Builders
# ---------------------------------------------------------------------------
def enc_r(funct7: int, rs2: int, rs1: int, funct3: int, rd: int, opcode: int) -> int:
    """Encode a 32-bit R-type (register-register) RISC-V instruction word."""
    return (
        FIELD_FUNCT7.place(funct7)
        | FIELD_RS2.place(rs2)
        | FIELD_RS1.place(rs1)
        | FIELD_FUNCT3.place(funct3)
        | FIELD_RD.place(rd)
        | FIELD_OPCODE.place(opcode)
    )


def enc_i(imm: int, rs1: int, funct3: int, rd: int, opcode: int) -> int:
    """Encode a 32-bit I-type (12-bit immediate / load / `jalr` / CSR) RISC-V word."""
    return (
        IMM_I.encode(imm)
        | FIELD_RS1.place(rs1)
        | FIELD_FUNCT3.place(funct3)
        | FIELD_RD.place(rd)
        | FIELD_OPCODE.place(opcode)
    )


def enc_s(imm: int, rs2: int, rs1: int, funct3: int, opcode: int = Opcode.STORE) -> int:
    """Encode a 32-bit S-type (store) word using `IMM_S` split immediate placement."""
    return (
        IMM_S.encode(imm)
        | FIELD_RS2.place(rs2)
        | FIELD_RS1.place(rs1)
        | FIELD_FUNCT3.place(funct3)
        | FIELD_OPCODE.place(opcode)
    )


def enc_b(imm: int, rs2: int, rs1: int, funct3: int, opcode: int = Opcode.BRANCH) -> int:
    """Encode a 32-bit B-type conditional branch from a signed even 13-bit byte offset."""
    return (
        IMM_B.encode(imm)
        | FIELD_RS2.place(rs2)
        | FIELD_RS1.place(rs1)
        | FIELD_FUNCT3.place(funct3)
        | FIELD_OPCODE.place(opcode)
    )


def enc_u(imm20_shifted: int, rd: int, opcode: int) -> int:
    """Encode a 32-bit U-type (`lui` / `auipc`) word from pre-shifted `imm20_shifted`."""
    return IMM_U.encode(imm20_shifted) | FIELD_RD.place(rd) | FIELD_OPCODE.place(opcode)


def enc_j(imm: int, rd: int, opcode: int = Opcode.JAL) -> int:
    """Encode a 32-bit J-type (`jal`) word from a signed even 21-bit byte offset."""
    return IMM_J.encode(imm) | FIELD_RD.place(rd) | FIELD_OPCODE.place(opcode)


def enc_mac(rd: int, rs1: int = 0, rs2: int = 0, funct3: int = MacFunct3.ACC) -> int:
    """Encode Xapex custom-0 MAC (`mac`, `mac.clr`, `mac.set`, or `mac.get`) from `funct3`."""
    return enc_r(Funct7.BASE, rs2, rs1, funct3, rd, Opcode.CUSTOM0)


# Fixed privileged and memory-barrier instruction words built declaratively from `funct12`/`funct3`
INSN_ECALL = enc_i(PrivFunct12.ECALL, 0, SystemFunct3.PRIV, 0, Opcode.SYSTEM)
INSN_EBREAK = enc_i(PrivFunct12.EBREAK, 0, SystemFunct3.PRIV, 0, Opcode.SYSTEM)
INSN_WFI = enc_i(PrivFunct12.WFI, 0, SystemFunct3.PRIV, 0, Opcode.SYSTEM)
INSN_MRET = enc_i(PrivFunct12.MRET, 0, SystemFunct3.PRIV, 0, Opcode.SYSTEM)
INSN_FENCE = enc_i(0, 0, MiscMemFunct3.FENCE, 0, Opcode.MISC_MEM)
INSN_FENCE_I = enc_i(0, 0, MiscMemFunct3.FENCE_I, 0, Opcode.MISC_MEM)


# Mirrors `systems/brain/rtl/core/imm_gen.sv` opcode mux
OPCODE_IMM_FORMAT: dict[int, ImmFormat] = {
    Opcode.LOAD: IMM_I,
    Opcode.OP_IMM: IMM_I,
    Opcode.JALR: IMM_I,
    Opcode.STORE: IMM_S,
    Opcode.BRANCH: IMM_B,
    Opcode.LUI: IMM_U,
    Opcode.AUIPC: IMM_U,
    Opcode.JAL: IMM_J,
}


def decode_imm(insn: int) -> int:
    """Extract the opcode-selected immediate from `insn` (`0` for non-immediate opcodes)."""
    fmt = OPCODE_IMM_FORMAT.get(FIELD_OPCODE.extract(insn))
    return 0 if fmt is None else fmt.decode(insn)


@dataclass(frozen=True, slots=True)
class DecodedInsn:
    """Pre-sliced RISC-V instruction fields, decoded immediate, and latched source operands.

    `pc`, `insn`, `imm` (U-type unsigned; I/S/B/J signed), `rs1_u`, `rs2_u`, and `link_pc`
    are decoded once per step. `opcode`/`funct7` are 7-bit selectors, `rd`/`rs1`/`rs2` are
    5-bit register indices (0..31), `funct3` is a 3-bit selector, and `csr_addr` is Bits 31..20.
    """

    pc: int
    insn: int
    opcode: int
    rd: int
    funct3: int
    rs1: int
    rs2: int
    funct7: int
    imm: int
    csr_addr: int
    rs1_u: int
    rs2_u: int
    link_pc: int

    @property
    def rs1_s(self) -> int:
        """Return `rs1_u` interpreted as signed two's-complement 32-bit integer."""
        return s32(self.rs1_u)

    @property
    def rs2_s(self) -> int:
        """Return `rs2_u` interpreted as signed two's-complement 32-bit integer."""
        return s32(self.rs2_u)

    @classmethod
    def decode(cls, pc: int, insn: int, regs: list[int]) -> DecodedInsn:
        """Slice fixed RISC-V fields from `insn`, decode `imm`, and latch `rs1_u`/`rs2_u`."""
        opcode = FIELD_OPCODE.extract(insn)
        rd = FIELD_RD.extract(insn)
        funct3 = FIELD_FUNCT3.extract(insn)
        rs1 = FIELD_RS1.extract(insn)
        rs2 = FIELD_RS2.extract(insn)
        funct7 = FIELD_FUNCT7.extract(insn)
        return cls(
            pc=pc,
            insn=insn,
            opcode=opcode,
            rd=rd,
            funct3=funct3,
            rs1=rs1,
            rs2=rs2,
            funct7=funct7,
            imm=decode_imm(insn),
            csr_addr=FIELD_CSR.extract(insn),
            rs1_u=regs[rs1],
            rs2_u=regs[rs2],
            link_pc=u32(pc + INSN_SIZE_BYTES),
        )


class asm:  # noqa: N801 — lowercase namespace matches readable assembly calls (`asm.alu_i(...)`)
    """Readable destination-first RV32IM + Zicsr + Xapex instruction builders."""

    @staticmethod
    def alu_i(funct3: int, rd: int, rs1: int, imm: int) -> int:
        """Encode an `OP_IMM` instruction (`addi`, `slti`, `sltiu`, `xori`, `ori`, `andi`)."""
        return enc_i(imm, rs1, funct3, rd, Opcode.OP_IMM)

    @staticmethod
    def shift_i(funct3: int, rd: int, rs1: int, shamt: int, funct7: int = Funct7.BASE) -> int:
        """Encode a shift-immediate instruction (`slli`, `srli`, `srai`) with `funct7` mode bits."""
        imm12 = ((funct7 & FIELD_FUNCT7.mask) << SHAMT_WIDTH) | (shamt & SHAMT_MASK)
        return enc_i(imm12, rs1, funct3, rd, Opcode.OP_IMM)

    @staticmethod
    def alu_r(funct3: int, rd: int, rs1: int, rs2: int, funct7: int = Funct7.BASE) -> int:
        """Encode an RV32I register-register arithmetic instruction (`add`, `sub`, `sll`, etc.)."""
        return enc_r(funct7, rs2, rs1, funct3, rd, Opcode.OP)

    @staticmethod
    def muldiv(funct3: int, rd: int, rs1: int, rs2: int) -> int:
        """Encode an RV32M op (`mul`, `mulh`, `mulhsu`, `mulhu`, `div`, `divu`, `rem`, `remu`)."""
        return enc_r(Funct7.MULDIV, rs2, rs1, funct3, rd, Opcode.OP)

    @staticmethod
    def load(funct3: int, rd: int, rs1: int, offset: int) -> int:
        """Encode a memory load instruction (`lb`, `lh`, `lw`, `lbu`, `lhu`)."""
        return enc_i(offset, rs1, funct3, rd, Opcode.LOAD)

    @staticmethod
    def store(funct3: int, rs2: int, rs1: int, offset: int) -> int:
        """Encode a memory store instruction (`sb`, `sh`, `sw`)."""
        return enc_s(offset, rs2, rs1, funct3, Opcode.STORE)

    @staticmethod
    def branch(funct3: int, rs1: int, rs2: int, offset: int) -> int:
        """Encode a B-type conditional branch (`beq`, `bne`, `blt`, `bge`, `bltu`, `bgeu`)."""
        return enc_b(offset, rs2, rs1, funct3, Opcode.BRANCH)

    @staticmethod
    def jal(rd: int, offset: int) -> int:
        """Encode a J-type direct jump-and-link (`jal`) instruction."""
        return enc_j(offset, rd, Opcode.JAL)

    @staticmethod
    def jalr(rd: int, rs1: int, offset: int) -> int:
        """Encode an I-type indirect jump-and-link (`jalr`) instruction."""
        return enc_i(offset, rs1, JalrFunct3.JALR, rd, Opcode.JALR)

    @staticmethod
    def lui(rd: int, upper_bits: int) -> int:
        """Encode a `lui` instruction with `upper_bits` pre-aligned in Bits 31..12."""
        return enc_u(upper_bits, rd, Opcode.LUI)

    @staticmethod
    def auipc(rd: int, upper_bits: int) -> int:
        """Encode an `auipc` instruction with `upper_bits` pre-shifted to Bits 31..12."""
        return enc_u(upper_bits, rd, Opcode.AUIPC)

    @staticmethod
    def csr_reg(funct3: int, rd: int, csr_addr: int, rs1: int) -> int:
        """Encode a register-operand Zicsr instruction (`csrrw`, `csrrs`, `csrrc`)."""
        return enc_i(csr_addr, rs1, funct3, rd, Opcode.SYSTEM)

    @staticmethod
    def csr_imm(funct3: int, rd: int, csr_addr: int, uimm: int) -> int:
        """Encode an immediate-operand Zicsr instruction (`csrrwi`, `csrrsi`, `csrrci`)."""
        return enc_i(csr_addr, uimm, funct3, rd, Opcode.SYSTEM)

    @staticmethod
    def mac(rd: int, rs1: int = 0, rs2: int = 0, funct3: int = MacFunct3.ACC) -> int:
        """Encode an Xapex custom-0 MAC instruction."""
        return enc_mac(rd, rs1=rs1, rs2=rs2, funct3=funct3)
