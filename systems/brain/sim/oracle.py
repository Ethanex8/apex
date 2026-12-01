"""Golden instruction-by-instruction RISC-V reference processor and System-on-Chip emulator.

Purpose:
  Serve as the unambiguous single source of truth for verifying every SystemVerilog CPU
  core (single-cycle and pipelined) and the scratch SysC (minimal C-subset) compiler.

Plain-English Glossary of Abbreviations Used Below:
  - RV32IM   : RISC-V 32-bit Base Integer instruction set (I) + integer multiply/divide (M).
  - ALU      : Arithmetic Logic Unit (combinational adder, bitwise logic, comparator, and shifter).
  - FPGA     : Field-Programmable Gate Array (reprogrammable logic chip hosting the `brain` CPU).
  - Zicsr    : RISC-V Control and Status Register Instructions extension for reading/updating CSRs.
  - IRQ      : Interrupt Request (asynchronous hardware signal pausing execution via trap entry).
  - Xapex MAC: Custom dual-16-bit saturating Multiply-Accumulate neural extension (`opcode = 0x0B`).
  - Memory   : Boot ROM (read-only startup memory), BRAM (on-chip static Block RAM),
               4-wire persistent Quad Serial Peripheral Interface (QSPI) flash supporting
               direct Execute-in-Place (XIP) reads, and off-chip Synchronous Dynamic RAM (SDRAM).
  - MMIO     : Memory-Mapped Input/Output (hardware device registers wired to bus addresses):
               CLINT (64-bit Core-Local Interruptor timer), UART0 (serial debug console with
               TX/RX First-In, First-Out (FIFO) byte queues), and reserved peripheral windows for
               the Serial Peripheral Interface (SPI0), dual Controller Area Network (CAN0/CAN1)
               motor buses, stereo camera shutter sync, and General-Purpose Input/Output (GPIO).
  - Instruction Fields (32-bit word Bits 31..0): `opcode` (Bits 6..0 operation family),
               `rd` (destination register index 0..31), `rs1`/`rs2` (source register indices),
               and `funct3`/`funct7` (3-bit and 7-bit sub-operation selectors).

Usage:
  cpu = Oracle()
  cpu.load_words(BOOT_ROM_BASE, program_words)
  traces = cpu.run(max_steps=10_000)

Invariants:
  - Models architectural program counter (`pc`), `x0` through `x31` (`x0` hardwired to 0),
    32-bit saturating accumulator (`mac_acc`), 17 Machine-mode CSRs constrained via
    Write-Any/Read-Legal (WARL) bitmasks, CLINT/UART0 64 KB MMIO peripherals, and
    on-demand 4 KB chunked sparse memory.
  - Note: writes to `misa` (`0x301`) intentionally trap as illegal (`misa` is fixed in silicon).
  - Pre-fetch interrupt priority follows the RISC-V Privileged Spec: Machine External >
    Machine Software > Machine Timer (MEIP > MSIP > MTIP).

Memory Map (matching systems/brain/README.md):
  0x0000_0000 - 0x0000_3FFF : Boot ROM (16 KB, read-only to CPU instructions)
  0x1000_0000 - 0x1000_FFFF : On-chip BRAM (64 KB, read/write)
  0x2000_0000 - 0x20FF_FFFF : QSPI flash XIP window (16 MB, read-only to CPU)
  0x4000_0000 - 0x41FF_FFFF : External SDRAM (32 MB, read/write)
  0x8000_0000 - 0x8000_FFFF : CLINT 64-bit timer & alarm (`mtime` / `mtimecmp`)
  0x8001_0000 - 0x8001_FFFF : UART0 serial console (TX/RX FIFOs + status + baud divider)
  0x8002_0000 - 0x8006_FFFF : Reserved spine MMIO stub pages (SPI0/CAN0/CAN1/SYNC/GPIO)

Custom Xapex MAC Instruction (RISC-V custom-0 opcode 0x0B, funct7 = 0x00):
  Uses an internal 32-bit saturating accumulator (`mac_acc`) so dual-int16 dot products
  run at 1 instruction/cycle with a standard 2-read-port register file:
    funct3 = 0b000 : mac rd, rs1, rs2     -> acc = sat32(acc + a0*b0 + a1*b1); rd = acc
    funct3 = 0b001 : mac.clr rd, rs1, rs2 -> acc = sat32(0   + a0*b0 + a1*b1); rd = acc
    funct3 = 0b010 : mac.set rd, rs1      -> acc = s32(rs1); rd = acc
    funct3 = 0b011 : mac.get rd           -> rd = acc
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Address Map & Peripheral Register Offsets
# ---------------------------------------------------------------------------
SYS_CLK_HZ = 50_000_000       # 50 MHz reprogrammable logic chip (FPGA) fabric clock
UART_DEFAULT_BAUD = 115_200   # Default serial bit rate (50e6 // 115200 = 434 ticks/bit)

# Boot ROM & QSPI Flash reject CPU writes (MemoryAccessFault); host loaders use bypass_ro=True
BOOT_ROM_BASE = 0x0000_0000   # Immutable on-chip startup memory
BOOT_ROM_SIZE = 0x0000_4000   # 16 KB

BRAM_BASE = 0x1000_0000       # Single-cycle on-chip FPGA Block RAM (stack, hot weights)
BRAM_SIZE = 0x0001_0000       # 64 KB

QSPI_BASE = 0x2000_0000       # External Execute-in-Place (XIP) flash window
QSPI_SIZE = 0x0100_0000       # 16 MB

SDRAM_BASE = 0x4000_0000      # External main Synchronous DRAM (firmware heap & buffers)
SDRAM_SIZE = 0x0200_0000      # 32 MB

# CLINT (Core-Local Interruptor): 64-bit monotonic clock & comparator at 32-bit offsets
CLINT_BASE = 0x8000_0000
CLINT_SIZE = 0x0001_0000
CLINT_MTIME_LO = 0x00         # Bits 31..0 of 64-bit timer tick counter
CLINT_MTIME_HI = 0x04         # Bits 63..32 of 64-bit timer tick counter
CLINT_MTIMECMP_LO = 0x08      # Bits 31..0 of 64-bit alarm threshold (IRQ when mtime >= mtimecmp)
CLINT_MTIMECMP_HI = 0x0C      # Bits 63..32 of 64-bit alarm threshold

# UART0 (Universal Asynchronous Receiver-Transmitter): byte-stream debug console
UART0_BASE = 0x8001_0000
UART0_SIZE = 0x0001_0000
UART0_TXDATA = 0x00           # Write low byte to TX buffer + callback; reads return 0
UART0_RXDATA = 0x04           # Read pops 1 byte from RX FIFO (returns 0 when empty)
UART0_STATUS = 0x08           # Read-only status flags (4-byte aligned writes silently ignored)
UART0_BAUDDIV = 0x0C          # Clock cycles per serial bit (clamped >= 1 on write)

UART0_STATUS_TX_READY = 1 << 0
UART0_STATUS_TX_EMPTY = 1 << 1
UART0_STATUS_RX_VALID = 1 << 2

# Five reserved 64 KB MMIO pages (SPI0, CAN0, CAN1, SYNC, GPIO) backed by stub scratch RAM
MMIO_STUB_BASE = 0x8002_0000
MMIO_STUB_END = 0x8007_0000

# ---------------------------------------------------------------------------
# Machine-Mode CSR Addresses, WARL Masks & Trap Causes
# ---------------------------------------------------------------------------
CSR_MSTATUS = 0x300           # Machine status: global MIE, prior MPIE, and privilege MPP
CSR_MISA = 0x301              # ISA capability ID (hardwired read-only here; writes trap as illegal)
CSR_MIE = 0x304               # Interrupt-enable mask (Software MSIE, Timer MTIE, External MEIE)
CSR_MTVEC = 0x305             # Trap handler base address + mode (0=Direct, 1=Vectored)
CSR_MSCRATCH = 0x340          # Operating-system scratch register swapped during trap entry
CSR_MEPC = 0x341              # Saved return PC on exception/interrupt (4-byte aligned)
CSR_MCAUSE = 0x342            # Trap cause code (Bit 31 = 1 for interrupt, 0 for exception)
CSR_MTVAL = 0x343             # Trap-specific diagnostic value (faulting PC, addr, or insn word)
CSR_MIP = 0x344               # Pending interrupts: software/external latches OR live timer MTIP
CSR_MCYCLE = 0xB00            # Lower 32 bits of total cycle counter (ticks every step)
CSR_MINSTRET = 0xB02          # Lower 32 bits of retired (non-trapping) instruction counter
CSR_MCYCLEH = 0xB80           # Upper 32 bits of `mcycle`
CSR_MINSTRETH = 0xB82         # Upper 32 bits of `minstret`
CSR_MVENDORID = 0xF11         # Read-only vendor ID (0 = non-commercial/open)
CSR_MARCHID = 0xF12           # Read-only architecture ID (0)
CSR_MIMPID = 0xF13            # Read-only implementation ID (0)
CSR_MHARTID = 0xF14           # Read-only hardware thread ID (0 = single-core hart)

# Bits 31..30 = 0b01 (RV32), Bit 23 = 'X' custom, Bit 12 = 'M', Bit 8 = 'I'
MISA_RV32IMX = 0x4080_1100

CAUSE_INSN_MISALIGNED = 0     # PC or jump/taken-branch target not divisible by 4
CAUSE_INSN_ACCESS_FAULT = 1   # Instruction fetch hit unmapped or non-executable address
CAUSE_ILLEGAL_INSN = 2        # Unknown opcode/funct, invalid SYSTEM word, or read-only CSR write
CAUSE_BREAKPOINT = 3          # Environment Breakpoint (`ebreak`) instruction executed
CAUSE_LOAD_MISALIGNED = 4     # Load address not divisible by access width (2 or 4)
CAUSE_LOAD_ACCESS_FAULT = 5   # Load hit unmapped bus address or invalid MMIO width
CAUSE_STORE_MISALIGNED = 6    # Store address not divisible by access width (2 or 4)
CAUSE_STORE_ACCESS_FAULT = 7  # Store hit ROM/QSPI or unmapped address
CAUSE_ECALL_M = 11            # Synchronous Machine-mode Environment Call (`ecall`)
CAUSE_INT_M_SW = 0x8000_0003     # Machine software interrupt (Bit 31 | 3)
CAUSE_INT_M_TIMER = 0x8000_0007  # Machine timer interrupt from CLINT (Bit 31 | 7)
CAUSE_INT_M_EXT = 0x8000_000B    # Machine external interrupt (Bit 31 | 11)

MSTATUS_MIE_BIT = 1 << 3      # Bit 3: Master Machine Interrupt Enable (MIE)
MSTATUS_MPIE_BIT = 1 << 7     # Bit 7: Machine Previous Interrupt Enable (MPIE, saved across `mret`)
MSTATUS_MPP_M = 0b11 << 11    # Bits 12..11: Machine Previous Privilege fixed to Machine (0b11)

MIE_MSIE_BIT = 1 << 3         # Bit 3 in `mie`/`mip` (Machine Software IRQ enable/pending)
MIE_MTIE_BIT = 1 << 7         # Bit 7 in `mie`/`mip` (Machine Timer IRQ enable/pending)
MIE_MEIE_BIT = 1 << 11        # Bit 11 in `mie`/`mip` (Machine External IRQ enable/pending)

MTVEC_MODE_MASK = 0x3
MTVEC_MODE_DIRECT = 0
MTVEC_MODE_VECTORED = 1
MCAUSE_CODE_MASK = 0x7FFF_FFFF

# ---------------------------------------------------------------------------
# RISC-V Major Opcodes, Funct3/Funct7 Selectors & Fixed Masks
# ---------------------------------------------------------------------------
OPCODE_LOAD = 0x03
OPCODE_CUSTOM0 = 0x0B         # Reserved RISC-V custom-0 space used by Xapex MAC
OPCODE_MISC_MEM = 0x0F        # Memory ordering barriers (`fence` / `fence.i`)
OPCODE_OP_IMM = 0x13          # Register-immediate Arithmetic Logic Unit (ALU) & shift operations
OPCODE_AUIPC = 0x17
OPCODE_STORE = 0x23
OPCODE_OP = 0x33              # Register-register RV32I + RV32M ALU operations
OPCODE_LUI = 0x37
OPCODE_BRANCH = 0x63
OPCODE_JALR = 0x67
OPCODE_JAL = 0x6F
OPCODE_SYSTEM = 0x73          # System (`ecall`/`ebreak`/`mret`/`wfi`) and Zicsr CSR instructions

F7_BASE = 0x00
F7_MULDIV = 0x01
F7_ALT = 0x20

F3_ADD_SUB = 0
F3_SLL = 1
F3_SLT = 2
F3_SLTU = 3
F3_XOR = 4
F3_SRL_SRA = 5
F3_OR = 6
F3_AND = 7

F3_MUL = 0
F3_MULH = 1
F3_MULHSU = 2
F3_MULHU = 3
F3_DIV = 4
F3_DIVU = 5
F3_REM = 6
F3_REMU = 7

F3_BEQ = 0
F3_BNE = 1
F3_BLT = 4
F3_BGE = 5
F3_BLTU = 6
F3_BGEU = 7

F3_LB = 0
F3_LH = 1
F3_LW = 2
F3_LBU = 4
F3_LHU = 5

F3_SB = 0
F3_SH = 1
F3_SW = 2

F3_FENCE = 0
F3_FENCE_I = 1
F3_JALR = 0

F3_PRIV = 0
F3_CSRRW = 1
F3_CSRRS = 2
F3_CSRRC = 3
F3_CSRRWI = 5
F3_CSRRSI = 6
F3_CSRRCI = 7

ZICSR_IMM_BIT = 0x4
ZICSR_OP_MASK = 0x3
ZICSR_OP_RW = 1
ZICSR_OP_RS = 2

MAC_F3_ACC = 0
MAC_F3_CLR = 1
MAC_F3_SET = 2
MAC_F3_GET = 3

INSN_ECALL = 0x0000_0073
INSN_EBREAK = 0x0010_0073
INSN_MRET = 0x3020_0073
INSN_WFI = 0x1050_0073
INSN_FENCE = 0x0000_000F
INSN_FENCE_I = 0x0000_100F

# Common 32-bit field masks, bit shifts, alignment constants, and hardware bounds
INSN_SIZE_BYTES = 4
BITS_PER_BYTE = 8
BYTE_MASK = 0xFF
VALID_BUS_WIDTHS = (1, 2, 4)

RD_SHIFT = 7
FUNCT3_SHIFT = 12
RS1_SHIFT = 15
RS2_SHIFT = 20
FUNCT7_SHIFT = 25
IMM12_SHIFT = 20
CSR_ADDR_SHIFT = 20

INSN_SIGN_BIT_SHIFT = 31
S_IMM_LO_BITS = 5
B_IMM_5_SHIFT = 5
B_IMM_4_1_SHIFT = 8
J_IMM_19_12_SHIFT = 12
J_IMM_11_SHIFT = 20
J_IMM_10_1_SHIFT = 21

OPCODE_MASK = 0x7F
REG_MASK = 0x1F
SHAMT_MASK = 0x1F
FUNCT3_MASK = 0x7
FUNCT7_MASK = 0x7F
IMM12_MASK = 0xFFF
IMM13_MASK = 0x1FFF
IMM21_MASK = 0x1F_FFFF
CSR_ADDR_MASK = IMM12_MASK

SLICE_1BIT_MASK = 0x1
SLICE_4BIT_MASK = 0xF
SLICE_5BIT_MASK = 0x1F
SLICE_6BIT_MASK = 0x3F
SLICE_8BIT_MASK = 0xFF
SLICE_10BIT_MASK = 0x3FF

MASK32 = 0xFFFF_FFFF
MASK64 = (1 << 64) - 1
MASK64_HI32 = 0xFFFF_FFFF_0000_0000
UINT32_MAX = MASK32
UINT64_MAX = MASK64
WORD_ALIGN_MASK = 0xFFFF_FFFC
WORD_ALIGN_LOW_BITS = 0x3
JALR_TARGET_MASK = 0xFFFF_FFFE
UPPER20_MASK = 0xFFFF_F000
INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1


# ---------------------------------------------------------------------------
# Bitwise Arithmetic & Instruction Encoding/Decoding Helpers
# ---------------------------------------------------------------------------
def u32(val: int) -> int:
    """Wrap an arbitrary Python integer into unsigned 32-bit range [0, 2^32 - 1] (mod 2^32)."""
    return val & MASK32


def sign_extend(val: int, bits: int) -> int:
    """Sign-extend `bits`-wide `val` via `(val ^ (1 << (bits - 1))) - (1 << (bits - 1))`."""
    # Flipping the top sign bit (Most Significant Bit / MSB) swaps [0..2^(bits-1)-1] and
    # [2^(bits-1)..2^bits-1]; subtracting 2^(bits-1) maps [0..2^bits-1] onto signed range.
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
    # Truncate magnitude toward zero rather than Python's floor division (// toward -inf)
    q = abs(dividend) // abs(divisor)
    return -q if (dividend < 0) ^ (divisor < 0) else q


def _get_u64_half(val: int, *, hi: bool) -> int:
    """Return Bits 63..32 (`hi=True`) or Bits 31..0 (`hi=False`) of a 64-bit integer."""
    return u32(val >> 32) if hi else u32(val)


def _set_u64_half(cur: int, val: int, *, hi: bool) -> int:
    """Replace Bits 63..32 (`hi=True`) or Bits 31..0 (`hi=False`) of a 64-bit integer."""
    if hi:
        return (cur & MASK32) | (u32(val) << 32)
    return (cur & MASK64_HI32) | u32(val)


def enc_r(funct7: int, rs2: int, rs1: int, funct3: int, rd: int, opcode: int) -> int:
    """Encode a 32-bit R-type (register-register) RISC-V instruction word."""
    return (
        ((funct7 & FUNCT7_MASK) << FUNCT7_SHIFT)
        | ((rs2 & REG_MASK) << RS2_SHIFT)
        | ((rs1 & REG_MASK) << RS1_SHIFT)
        | ((funct3 & FUNCT3_MASK) << FUNCT3_SHIFT)
        | ((rd & REG_MASK) << RD_SHIFT)
        | (opcode & OPCODE_MASK)
    )


def enc_i(imm: int, rs1: int, funct3: int, rd: int, opcode: int) -> int:
    """Encode a 32-bit I-type (12-bit immediate / load / `jalr` / CSR) RISC-V instruction word."""
    return (
        ((imm & IMM12_MASK) << IMM12_SHIFT)
        | ((rs1 & REG_MASK) << RS1_SHIFT)
        | ((funct3 & FUNCT3_MASK) << FUNCT3_SHIFT)
        | ((rd & REG_MASK) << RD_SHIFT)
        | (opcode & OPCODE_MASK)
    )


def enc_s(imm: int, rs2: int, rs1: int, funct3: int, opcode: int = OPCODE_STORE) -> int:
    """Encode a 32-bit S-type (store) word, keeping `rs1`/`rs2` fixed and splitting Bits 11..0."""
    # Pins rs2 at Bits 24..20 and rs1 at Bits 19..15, splitting the 12-bit offset around them
    imm12 = imm & IMM12_MASK
    return (
        ((imm12 >> S_IMM_LO_BITS) << FUNCT7_SHIFT)
        | ((rs2 & REG_MASK) << RS2_SHIFT)
        | ((rs1 & REG_MASK) << RS1_SHIFT)
        | ((funct3 & FUNCT3_MASK) << FUNCT3_SHIFT)
        | ((imm12 & SLICE_5BIT_MASK) << RD_SHIFT)
        | (opcode & OPCODE_MASK)
    )


def enc_b(imm: int, rs2: int, rs1: int, funct3: int, opcode: int = OPCODE_BRANCH) -> int:
    """Encode a 32-bit B-type conditional branch from a signed byte offset (omits Bit 0 = 0)."""
    # Keeps sign bit at Bit 31 and aligns middle/low offset slices with S-type bit positions
    imm13 = imm & IMM13_MASK
    return (
        ((imm13 >> 12) << INSN_SIGN_BIT_SHIFT)
        | (((imm13 >> B_IMM_5_SHIFT) & SLICE_6BIT_MASK) << FUNCT7_SHIFT)
        | ((rs2 & REG_MASK) << RS2_SHIFT)
        | ((rs1 & REG_MASK) << RS1_SHIFT)
        | ((funct3 & FUNCT3_MASK) << FUNCT3_SHIFT)
        | (((imm13 >> 1) & SLICE_4BIT_MASK) << B_IMM_4_1_SHIFT)
        | (((imm13 >> 11) & SLICE_1BIT_MASK) << RD_SHIFT)
        | (opcode & OPCODE_MASK)
    )


def enc_u(imm20_shifted: int, rd: int, opcode: int) -> int:
    """Encode a 32-bit U-type (`lui` / `auipc`) word from pre-shifted `imm20_shifted`."""
    # Caller supplies bits already aligned to Bits 31..12 (e.g., 0x1234_5000)
    return (imm20_shifted & UPPER20_MASK) | ((rd & REG_MASK) << RD_SHIFT) | (opcode & OPCODE_MASK)


def enc_j(imm: int, rd: int, opcode: int = OPCODE_JAL) -> int:
    """Encode a 32-bit J-type (`jal`) word from a signed 21-bit byte offset (omits Bit 0 = 0)."""
    # Keeps Offset Bit 20 at Bit 31 (sign) and Offset Bits 19..12 at Bits 19..12 (U-type match)
    imm21 = imm & IMM21_MASK
    return (
        ((imm21 >> 20) << INSN_SIGN_BIT_SHIFT)
        | (((imm21 >> 1) & SLICE_10BIT_MASK) << J_IMM_10_1_SHIFT)
        | (((imm21 >> 11) & SLICE_1BIT_MASK) << J_IMM_11_SHIFT)
        | (((imm21 >> J_IMM_19_12_SHIFT) & SLICE_8BIT_MASK) << J_IMM_19_12_SHIFT)
        | ((rd & REG_MASK) << RD_SHIFT)
        | (opcode & OPCODE_MASK)
    )


def enc_mac(rd: int, rs1: int = 0, rs2: int = 0, funct3: int = MAC_F3_ACC) -> int:
    """Encode Xapex custom-0 MAC (`mac`, `mac.clr`, `mac.set`, or `mac.get`) from `funct3`."""
    return enc_r(F7_BASE, rs2, rs1, funct3, rd, OPCODE_CUSTOM0)


def _dec_imm_i(insn: int) -> int:
    """Sign-extend the 12-bit I-type immediate from instruction Bits 31..20."""
    return sign_extend(insn >> IMM12_SHIFT, 12)


def _dec_imm_s(insn: int) -> int:
    """Reassemble signed 12-bit store offset from instruction Bits 31..25 and Bits 11..7."""
    return sign_extend(
        ((insn >> FUNCT7_SHIFT) << S_IMM_LO_BITS) | ((insn >> RD_SHIFT) & SLICE_5BIT_MASK), 12
    )


def _dec_imm_b(insn: int) -> int:
    """Reassemble signed 13-bit even branch offset from scrambled B-type bit slices."""
    return sign_extend(
        (((insn >> INSN_SIGN_BIT_SHIFT) & SLICE_1BIT_MASK) << 12)
        | (((insn >> RD_SHIFT) & SLICE_1BIT_MASK) << 11)
        | (((insn >> FUNCT7_SHIFT) & SLICE_6BIT_MASK) << B_IMM_5_SHIFT)
        | (((insn >> B_IMM_4_1_SHIFT) & SLICE_4BIT_MASK) << 1),
        13,
    )


def _dec_imm_j(insn: int) -> int:
    """Reassemble signed 21-bit even jump offset from scrambled J-type bit slices."""
    return sign_extend(
        (((insn >> INSN_SIGN_BIT_SHIFT) & SLICE_1BIT_MASK) << 20)
        | (((insn >> J_IMM_19_12_SHIFT) & SLICE_8BIT_MASK) << J_IMM_19_12_SHIFT)
        | (((insn >> J_IMM_11_SHIFT) & SLICE_1BIT_MASK) << 11)
        | (((insn >> J_IMM_10_1_SHIFT) & SLICE_10BIT_MASK) << 1),
        21,
    )


# ---------------------------------------------------------------------------
# Bus Devices, Memory Model & MMIO Peripherals
# ---------------------------------------------------------------------------
class MemoryAccessFault(Exception):
    """Raised internally when a bus access targets an unmapped, misaligned, or read-only region."""


class AddressWindow:
    """Half-open byte-address range `[base, base + size)` for memory and MMIO devices."""

    def __init__(self, base: int, size: int) -> None:
        """Initialize an address window spanning `base` up to `base + size`."""
        self.base = base
        self.size = size

    def contains(self, addr: int, width: int) -> bool:
        """Return True if `[addr, addr + width)` fits inside this window."""
        return self.base <= addr and (addr + width) <= (self.base + self.size)


class SparseMemory(AddressWindow):
    """On-demand 4 KB chunked little-endian memory backing large regions sparsely."""

    PAGE_SIZE = 4096

    def __init__(self, base: int, size: int, writable: bool = True) -> None:
        """Initialize a sparse memory region spanning `base` up to `base + size`."""
        super().__init__(base, size)
        self.writable = writable
        self._pages: dict[int, bytearray] = {}

    def _validate_access(self, addr: int, width: int, op: str) -> None:
        """Verify valid bus width and region bounds before reading or writing."""
        if width not in VALID_BUS_WIDTHS or not self.contains(addr, width):
            raise MemoryAccessFault(f"Out-of-bounds {op} at 0x{addr:08x} (width={width})")

    def _get_or_alloc_page(self, page_idx: int) -> bytearray:
        """Return existing 4 KB chunk for `page_idx`, allocating zeroed bytes on first write."""
        page = self._pages.get(page_idx)
        if page is None:
            page = bytearray(self.PAGE_SIZE)
            self._pages[page_idx] = page
        return page

    def read_bytes(self, addr: int, width: int) -> int:
        """Read `width` bytes (1, 2, or 4) from `addr` in little-endian byte order."""
        self._validate_access(addr, width, "read")
        val = 0
        # Byte-by-byte loop handles multi-byte accesses crossing 4 KB chunk boundaries cleanly
        for i in range(width):
            page_idx, page_off = divmod((addr + i) - self.base, self.PAGE_SIZE)
            page = self._pages.get(page_idx)
            byte = page[page_off] if page is not None else 0
            val |= byte << (BITS_PER_BYTE * i)
        return val

    def write_bytes(self, addr: int, width: int, val: int, bypass_ro: bool = False) -> None:
        """Write `width` little-endian bytes of `val` to `addr` (`self.writable` or `bypass_ro`)."""
        self._validate_access(addr, width, "write")
        if not self.writable and not bypass_ro:
            raise MemoryAccessFault(f"Write to read-only region at 0x{addr:08x}")
        for i in range(width):
            page_idx, page_off = divmod((addr + i) - self.base, self.PAGE_SIZE)
            page = self._get_or_alloc_page(page_idx)
            page[page_off] = (val >> (BITS_PER_BYTE * i)) & BYTE_MASK


# Maps CLINT 32-bit register byte offset -> (counter attribute name, high-word selector)
_CLINT_REGS: dict[int, tuple[str, bool]] = {
    CLINT_MTIME_LO: ("mtime", False),
    CLINT_MTIME_HI: ("mtime", True),
    CLINT_MTIMECMP_LO: ("mtimecmp", False),
    CLINT_MTIMECMP_HI: ("mtimecmp", True),
}


class Clint(AddressWindow):
    """Core-Local Interruptor (CLINT) exposing 64-bit `mtime` and `mtimecmp` over 32-bit bus."""

    def __init__(self, base: int = CLINT_BASE, size: int = CLINT_SIZE) -> None:
        """Initialize CLINT register window and power-on timer state."""
        super().__init__(base, size)
        self.mtime: int = 0
        self.mtimecmp: int = UINT64_MAX

    def reset(self) -> None:
        """Reset `mtime` to 0 and `mtimecmp` to `UINT64_MAX` (avoids spurious boot IRQ)."""
        self.mtime = 0
        self.mtimecmp = UINT64_MAX

    def tick(self) -> None:
        """Advance the free-running 64-bit `mtime` counter by one step (mod 2^64)."""
        self.mtime = (self.mtime + 1) & MASK64

    def timer_irq_pending(self) -> bool:
        """Return True while the live CLINT timer alarm condition (`mtime >= mtimecmp`) holds."""
        return self.mtime >= self.mtimecmp

    def _offset(self, addr: int, width: int) -> int:
        """Validate 32-bit aligned access inside CLINT and return its register byte offset."""
        # Hardware CLINT timer registers expose only full 32-bit aligned reads and writes
        if not self.contains(addr, width) or width != INSN_SIZE_BYTES or (addr & WORD_ALIGN_LOW_BITS) != 0:
            raise MemoryAccessFault(f"CLINT requires 32-bit aligned access at 0x{addr:08x}")
        return addr - self.base

    def read_bytes(self, addr: int, width: int) -> int:
        """Read one 32-bit CLINT register (unused offsets inside the 64 KB window read 0)."""
        spec = _CLINT_REGS.get(self._offset(addr, width))
        if spec is None:
            return 0
        attr, hi = spec
        return _get_u64_half(getattr(self, attr), hi=hi)

    def write_bytes(self, addr: int, width: int, val: int) -> None:
        """Read-modify-write the low or high 32-bit half of `mtime` or `mtimecmp`."""
        spec = _CLINT_REGS.get(self._offset(addr, width))
        if spec is not None:
            # 32-bit CPU bus writes half a 64-bit counter at once, preserving the untouched half
            attr, hi = spec
            setattr(self, attr, _set_u64_half(getattr(self, attr), val, hi=hi))


class Uart0(AddressWindow):
    """UART0 serial debug console with TX/RX FIFOs, status flags, and baud clock divider."""

    def __init__(
        self,
        base: int = UART0_BASE,
        size: int = UART0_SIZE,
        tx_callback: Callable[[int], None] | None = None,
    ) -> None:
        """Initialize UART0 register window, byte FIFOs, and optional TX byte callback."""
        super().__init__(base, size)
        self.tx_callback = tx_callback
        self.tx_buf: bytearray = bytearray()
        self.rx_fifo: deque[int] = deque()
        self.bauddiv: int = SYS_CLK_HZ // UART_DEFAULT_BAUD

    def reset(self) -> None:
        """Clear TX/RX buffers and restore the default 115,200-baud clock divider."""
        self.tx_buf.clear()
        self.rx_fifo.clear()
        self.bauddiv = SYS_CLK_HZ // UART_DEFAULT_BAUD

    def push_rx(self, data: bytes | bytearray | str) -> None:
        """Append bytes or Latin-1 text into the simulated UART0 receive FIFO."""
        raw = data.encode("latin-1") if isinstance(data, str) else data
        for b in raw:
            self.rx_fifo.append(b & BYTE_MASK)

    def read_tx(self, clear: bool = False) -> bytes:
        """Return all bytes transmitted to UART0 so far, optionally clearing the buffer."""
        out = bytes(self.tx_buf)
        if clear:
            self.tx_buf.clear()
        return out

    def _offset(self, addr: int, width: int) -> int:
        """Validate UART0 bounds, alignment, and width rules, returning register byte offset."""
        if (
            not self.contains(addr, width)
            or (addr & WORD_ALIGN_LOW_BITS) != 0
            or width not in (1, INSN_SIZE_BYTES)
        ):
            raise MemoryAccessFault(f"UART misaligned/unsupported access at 0x{addr:08x}")
        off = addr - self.base
        # Data registers allow 1- or 4-byte aligned accesses; control registers require 4 bytes
        if width == 1 and off in (UART0_STATUS, UART0_BAUDDIV):
            raise MemoryAccessFault(f"UART control register requires 32-bit access at 0x{addr:08x}")
        return off

    def read_bytes(self, addr: int, width: int) -> int:
        """Read `UART0_RXDATA`, `UART0_STATUS`, or `UART0_BAUDDIV` (`UART0_TXDATA` reads 0)."""
        offset = self._offset(addr, width)
        if offset == UART0_RXDATA:
            return self.rx_fifo.popleft() if self.rx_fifo else 0  # Destructive FIFO pop
        if offset == UART0_STATUS:
            rx_flag = UART0_STATUS_RX_VALID if self.rx_fifo else 0
            return UART0_STATUS_TX_READY | UART0_STATUS_TX_EMPTY | rx_flag
        if offset == UART0_BAUDDIV:
            return self.bauddiv
        return 0

    def write_bytes(self, addr: int, width: int, val: int) -> None:
        """Write `UART0_TXDATA` or `UART0_BAUDDIV` (read-only `UART0_STATUS` ignores writes)."""
        offset = self._offset(addr, width)
        if offset == UART0_TXDATA:
            byte = val & BYTE_MASK
            self.tx_buf.append(byte)
            if self.tx_callback is not None:
                self.tx_callback(byte)
        elif offset == UART0_BAUDDIV:
            self.bauddiv = max(1, u32(val))  # Clamp >= 1 to prevent hardware divide-by-zero


# ---------------------------------------------------------------------------
# Decoded Instruction, Execution Outcomes & Commit Trace Types
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class DecodedInsn:
    """Pre-sliced RISC-V instruction fields and latched 32-bit unsigned source operands.

    `pc`, `insn`, `rs1_u`, `rs2_u`, and `link_pc` hold unsigned 32-bit integers in
    [0, 2^32 - 1]. `opcode` and `funct7` are unsigned 7-bit selectors (0..127), `rd`/`rs1`/`rs2`
    are 5-bit register indices (0..31), and `funct3` is a 3-bit sub-selector (0..7).
    """

    pc: int
    insn: int
    opcode: int
    rd: int
    funct3: int
    rs1: int
    rs2: int
    funct7: int
    rs1_u: int
    rs2_u: int
    link_pc: int

    @classmethod
    def decode(cls, pc: int, insn: int, regs: list[int]) -> DecodedInsn:
        """Slice fixed RISC-V fields from `insn` and latch `rs1_u`/`rs2_u` pre-writeback."""
        opcode = insn & OPCODE_MASK
        rd = (insn >> RD_SHIFT) & REG_MASK
        funct3 = (insn >> FUNCT3_SHIFT) & FUNCT3_MASK
        rs1 = (insn >> RS1_SHIFT) & REG_MASK
        rs2 = (insn >> RS2_SHIFT) & REG_MASK
        funct7 = (insn >> FUNCT7_SHIFT) & FUNCT7_MASK
        return cls(
            pc=pc,
            insn=insn,
            opcode=opcode,
            rd=rd,
            funct3=funct3,
            rs1=rs1,
            rs2=rs2,
            funct7=funct7,
            rs1_u=regs[rs1],
            rs2_u=regs[rs2],
            link_pc=u32(pc + INSN_SIZE_BYTES),
        )


@dataclass
class StepTrace:
    """Record of one step executed by `Oracle.step()`.

    All integer address, word, and register fields (`pc`, `insn`, `next_pc`, `rd_val`,
    `mem_addr`, `mem_val`, and `trap_cause`) hold unsigned 32-bit values in [0, 2^32 - 1]
    (sub-word stores mask `mem_val` to 8/16 bits; signed loads sign-extend `mem_val` via
    `u32`). `rd` lies in 0..31, `mem_write` is False on loads and True on stores, and
    `interrupt` is True if and only if `trap_cause` (`mcause` Bit 31 = 1) came from an
    asynchronous interrupt rather than a synchronous exception.
    """

    pc: int
    insn: int
    next_pc: int
    rd: int = 0
    rd_val: int = 0
    mem_addr: int | None = None
    mem_val: int | None = None
    mem_write: bool = False
    trap_cause: int | None = None
    interrupt: bool = False


@dataclass(frozen=True)
class ExecOutcome:
    """Pending register writeback, next PC, and StepTrace metadata from a non-trapping instruction.

    All fault/permission checks succeed before any bus write, CSR write, or `mac_acc` update
    occurs. `rd` lies in 0..31, `rd_val` is normalized via `u32()` inside `Oracle._set_reg()`
    at retirement, `next_pc` and `mem_addr` hold unsigned 32-bit addresses in [0, 2^32 - 1]
    (or `None`), and `mem_val` holds a masked 8/16/32-bit payload on stores or `u32`-wrapped
    value on loads (`None` on non-memory ops).
    """

    rd: int = 0
    rd_val: int = 0
    next_pc: int | None = None          # None advances sequentially to cur_pc + 4
    mem_addr: int | None = None
    mem_val: int | None = None
    mem_write: bool = False
    # True when a Zicsr write targets minstret/minstreth so step() does not overwrite it
    suppress_minstret: bool = False


# ---------------------------------------------------------------------------
# Declarative Instruction & CSR Dispatch Tables
# ---------------------------------------------------------------------------
_ALU_OPS: dict[int, Callable[[int, int, bool], int]] = {
    F3_ADD_SUB: lambda lhs_u, rhs_u, alt: (lhs_u - rhs_u) if alt else (lhs_u + rhs_u),
    F3_SLL: lambda lhs_u, rhs_u, _alt: lhs_u << (rhs_u & SHAMT_MASK),
    F3_SLT: lambda lhs_u, rhs_u, _alt: 1 if s32(lhs_u) < s32(rhs_u) else 0,
    F3_SLTU: lambda lhs_u, rhs_u, _alt: 1 if lhs_u < rhs_u else 0,
    F3_XOR: lambda lhs_u, rhs_u, _alt: lhs_u ^ rhs_u,
    F3_SRL_SRA: lambda lhs_u, rhs_u, alt: (s32(lhs_u) if alt else lhs_u) >> (rhs_u & SHAMT_MASK),
    F3_OR: lambda lhs_u, rhs_u, _alt: lhs_u | rhs_u,
    F3_AND: lambda lhs_u, rhs_u, _alt: lhs_u & rhs_u,
}

_BRANCH_PREDS: dict[int, Callable[[int, int], bool]] = {
    F3_BEQ: lambda a, b: a == b,
    F3_BNE: lambda a, b: a != b,
    F3_BLT: lambda a, b: s32(a) < s32(b),
    F3_BGE: lambda a, b: s32(a) >= s32(b),
    F3_BLTU: lambda a, b: a < b,
    F3_BGEU: lambda a, b: a >= b,
}

# Maps load funct3 -> (byte_width, sign_extend_result)
_LOAD_SPECS: dict[int, tuple[int, bool]] = {
    F3_LB: (1, True),
    F3_LH: (2, True),
    F3_LW: (4, False),
    F3_LBU: (1, False),
    F3_LHU: (2, False),
}

_STORE_WIDTHS: dict[int, int] = {
    F3_SB: 1,
    F3_SH: 2,
    F3_SW: 4,
}


@dataclass(frozen=True, slots=True)
class _CsrSpec:
    """Read and optional WARL write behavior for one Machine-mode CSR."""

    read: Callable[[Oracle], int]
    write: Callable[[Oracle, int], None] | None = None


def _attr_csr(attr: str, *, mask: int = MASK32) -> _CsrSpec:
    """Build a CSR spec backed by an `Oracle` integer attribute with optional WARL `mask`."""
    return _CsrSpec(
        read=lambda cpu: getattr(cpu, attr),
        write=lambda cpu, val: setattr(cpu, attr, val & mask),
    )


def _u64_csr(attr: str, *, hi: bool) -> _CsrSpec:
    """Build a CSR spec exposing the low or high 32-bit half of a 64-bit `Oracle` counter."""
    return _CsrSpec(
        read=lambda cpu: _get_u64_half(getattr(cpu, attr), hi=hi),
        write=lambda cpu, val: setattr(cpu, attr, _set_u64_half(getattr(cpu, attr), val, hi=hi)),
    )


def _write_mstatus(cpu: Oracle, val: int) -> None:
    """Apply WARL `mstatus` masking: only MIE and MPIE are writable; MPP stays Machine."""
    cpu._set_mstatus_irq_bits(bool(val & MSTATUS_MIE_BIT), bool(val & MSTATUS_MPIE_BIT))


def _write_mtvec(cpu: Oracle, val: int) -> None:
    """Apply WARL `mtvec` masking: 4-byte aligned base, reserved modes > 1 snap to Direct."""
    mode = val & MTVEC_MODE_MASK
    if mode > MTVEC_MODE_VECTORED:
        mode = MTVEC_MODE_DIRECT
    cpu.mtvec = (val & WORD_ALIGN_MASK) | mode


_RO_ZERO_CSR = _CsrSpec(read=lambda _cpu: 0)


# ---------------------------------------------------------------------------
# Golden RISC-V Reference CPU & System-on-Chip Emulator
# ---------------------------------------------------------------------------
class Oracle:
    """Instruction-accurate RISC-V RV32IM + Zicsr + Xapex MAC reference CPU and System-on-Chip.

    Models all programmer-visible state of the `brain` chip:
      - Core computation state: program counter (`pc`), 32 integer registers (`regs`), and
        the 32-bit signed saturating `mac_acc` accumulator.
      - Privileged Control and Status Registers (CSRs): `mstatus` (interrupt enable gate),
        `mie`/`mip` (interrupt mask/pending flags), `mtvec` (trap handler address),
        `mepc`/`mcause`/`mtval` (saved trap context), `mscratch`, 64-bit `mcycle`/`minstret`
        counters, and read-only identification CSRs (`misa`, vendor/arch/impl/hart IDs).
      - Sparse memory regions (`rom`, `bram`, `qspi`, `sdram`, plus `mmio_stub`).
      - Memory-mapped peripherals: `Clint` 64-bit timer/alarm and `Uart0` serial console.

    Primary entry points are `load_words()` / `load_bytes()`, `step()`, and `run()`.
    """

    def __init__(
        self,
        reset_pc: int = BOOT_ROM_BASE,
        uart_tx_callback: Callable[[int], None] | None = None,
    ) -> None:
        """Create an oracle booted to `reset_pc` with optional `uart_tx_callback`."""
        self.reset_pc = u32(reset_pc)

        self.rom = SparseMemory(BOOT_ROM_BASE, BOOT_ROM_SIZE, writable=False)
        self.bram = SparseMemory(BRAM_BASE, BRAM_SIZE, writable=True)
        self.qspi = SparseMemory(QSPI_BASE, QSPI_SIZE, writable=False)
        self.sdram = SparseMemory(SDRAM_BASE, SDRAM_SIZE, writable=True)
        self.clint = Clint()
        self.uart0 = Uart0(tx_callback=uart_tx_callback)
        self.mmio_stub = SparseMemory(MMIO_STUB_BASE, MMIO_STUB_END - MMIO_STUB_BASE, writable=True)

        # Keep MMIO devices outside _mem_regions so loaders and instruction fetches stay in memory
        self._mem_regions = (self.rom, self.bram, self.qspi, self.sdram)
        self._bus_devices: tuple[SparseMemory | Clint | Uart0, ...] = (
            *self._mem_regions,
            self.clint,
            self.uart0,
            self.mmio_stub,
        )

        self.reset()

    @property
    def mtime(self) -> int:
        """Return the current 64-bit CLINT `mtime` tick counter."""
        return self.clint.mtime

    @mtime.setter
    def mtime(self, val: int) -> None:
        """Set the 64-bit CLINT `mtime` tick counter (delegates to `self.clint`)."""
        self.clint.mtime = val

    @property
    def mtimecmp(self) -> int:
        """Return the current 64-bit CLINT `mtimecmp` alarm threshold."""
        return self.clint.mtimecmp

    @mtimecmp.setter
    def mtimecmp(self, val: int) -> None:
        """Set the 64-bit CLINT `mtimecmp` alarm threshold (delegates to `self.clint`)."""
        self.clint.mtimecmp = val

    def reset(self, reset_pc: int | None = None) -> None:
        """Reset all CPU registers, CSRs, timers, and UART FIFOs to power-on state."""
        # Sparse ROM/Flash/RAM backing stores persist across warm resets so firmware stays loaded
        if reset_pc is not None:
            self.reset_pc = u32(reset_pc)
        self.pc: int = self.reset_pc             # Byte address of next instruction to fetch
        self.regs: list[int] = [0] * 32          # `x0`..`x31` (`regs[0]` stays 0 via _set_reg)
        self.mac_acc: int = 0                    # 32-bit signed saturating Xapex accumulator

        # Machine Previous Privilege (MPP) stays at Machine mode (0b11); global IRQ gate MIE = 0
        self.mstatus: int = MSTATUS_MPP_M
        self.misa: int = MISA_RV32IMX
        self.mie: int = 0                        # Per-source IRQ enable bits (MSIE/MTIE/MEIE)
        self.mtvec: int = 0                      # Trap handler base + dispatch mode (Bits 1..0)
        self.mscratch: int = 0                   # Operating-system scratch CSR for trap entry
        self.mepc: int = 0                       # Return PC saved when taking a trap
        self.mcause: int = 0                     # Encodes interrupt flag (Bit 31) + cause ID
        self.mtval: int = 0                      # Faulting PC, memory address, or insn word
        # Software/External pending IRQ bits (MSIP/MEIP); timer pending (MTIP) is wired live
        self.mip_sw_ext: int = 0
        self.mcycle: int = 0                     # Counts every step() (instructions + traps)
        self.minstret: int = 0                   # Counts retired non-trapping instructions

        self.clint.reset()
        self.uart0.reset()
        self.halted: bool = False                # Set True on `ebreak`; cleared on `run()`

    # -----------------------------------------------------------------------
    # Loader & Host Inspection Helpers
    # -----------------------------------------------------------------------
    def _find_mem_region(self, addr: int, width: int) -> SparseMemory | None:
        """Locate the backing memory region covering `addr` up to `addr + width`, or None."""
        for region in self._mem_regions:
            if region.contains(addr, width):
                return region
        return None

    def _load_chunks(
        self, addr: int, values: Iterable[int], width: int, kind: str
    ) -> None:
        """Write 1-byte or 4-byte `values` sequentially into mapped memory, bypassing RO."""
        for idx, raw in enumerate(values):
            cur = u32(addr + idx * width)
            region = self._find_mem_region(cur, width)
            if region is None:
                raise MemoryAccessFault(f"Cannot load {kind} to unmapped address 0x{cur:08x}")
            region.write_bytes(cur, width, u32(raw), bypass_ro=True)

    def load_bytes(self, addr: int, data: bytes | bytearray) -> None:
        """Load raw bytes into any mapped memory region, bypassing read-only protection."""
        self._load_chunks(addr, data, 1, "byte")

    def load_words(self, addr: int, words: list[int] | tuple[int, ...]) -> None:
        """Load 32-bit little-endian instruction or data words into any mapped memory region."""
        self._load_chunks(addr, words, INSN_SIZE_BYTES, "word")

    def push_uart_rx(self, data: bytes | bytearray | str) -> None:
        """Append bytes or Latin-1 text into the simulated UART0 receive FIFO."""
        self.uart0.push_rx(data)

    def read_uart_tx(self, clear: bool = False) -> bytes:
        """Return all bytes transmitted to UART0 so far, optionally clearing the buffer."""
        return self.uart0.read_tx(clear=clear)

    # -----------------------------------------------------------------------
    # Bus Read / Write (Memory + MMIO Peripherals)
    # -----------------------------------------------------------------------
    def _resolve_bus_device(
        self, addr: int, width: int, op: str
    ) -> tuple[SparseMemory | Clint | Uart0, int]:
        """Validate bus width, wrap `addr`, and return `(device, addr_u32)` or fault."""
        if width not in VALID_BUS_WIDTHS:
            raise MemoryAccessFault(f"Unsupported {op} width {width} at 0x{addr:08x}")
        addr_u = u32(addr)
        for dev in self._bus_devices:
            if dev.contains(addr_u, width):
                return dev, addr_u
        raise MemoryAccessFault(f"Bus {op} access fault at 0x{addr_u:08x}")

    def bus_read(self, addr: int, width: int) -> int:
        """Perform a CPU bus read of `width` bytes across memory regions and MMIO devices."""
        dev, addr_u = self._resolve_bus_device(addr, width, "read")
        return dev.read_bytes(addr_u, width)

    def bus_write(self, addr: int, width: int, val: int) -> None:
        """Perform a CPU bus write of `width` bytes across memory regions and MMIO devices."""
        dev, addr_u = self._resolve_bus_device(addr, width, "write")
        dev.write_bytes(addr_u, width, val)

    def read_u32(self, addr: int) -> int:
        """Convenience helper to read an aligned 32-bit word from the system bus."""
        return self.bus_read(addr, INSN_SIZE_BYTES)

    def write_u32(self, addr: int, val: int) -> None:
        """Convenience helper to write an aligned 32-bit word to the system bus."""
        self.bus_write(addr, INSN_SIZE_BYTES, val)

    # -----------------------------------------------------------------------
    # CSRs & Traps
    # -----------------------------------------------------------------------
    def _live_mip(self) -> int:
        """Compute `mip`: software/external pending latches OR live CLINT `mtime >= mtimecmp`."""
        mtip = MIE_MTIE_BIT if self.clint.timer_irq_pending() else 0
        # Defensive mask ensures direct test mutations to `mip_sw_ext` expose only MSIP/MEIP
        return (self.mip_sw_ext & (MIE_MSIE_BIT | MIE_MEIE_BIT)) | mtip

    def _set_mstatus_irq_bits(self, mie: bool, mpie: bool) -> None:
        """Set `self.mstatus` interrupt flags `mie` and `mpie` with MPP hardwired to Machine."""
        self.mstatus = (
            MSTATUS_MPP_M
            | (MSTATUS_MIE_BIT if mie else 0)
            | (MSTATUS_MPIE_BIT if mpie else 0)
        )

    def _take_trap(self, cause: int, tval: int, is_interrupt: bool) -> int:
        """Execute atomic hardware trap entry: save context, disable interrupts, jump to `mtvec`."""
        # 1. 4-byte instruction alignment forces mepc Bits 1..0 = 0; mtval keeps exact faulting PC
        self.mepc = self.pc & WORD_ALIGN_MASK
        self.mcause = u32(cause)
        self.mtval = u32(tval)

        # 2. Push current MIE -> MPIE and mask MIE = 0 atomically
        self._set_mstatus_irq_bits(mie=False, mpie=bool(self.mstatus & MSTATUS_MIE_BIT))

        # 3. Dispatch to Direct base or Vectored (base + 4 * cause_code) handler address
        base = self.mtvec & WORD_ALIGN_MASK
        mode = self.mtvec & MTVEC_MODE_MASK
        if is_interrupt and mode == MTVEC_MODE_VECTORED:
            target = u32(base + INSN_SIZE_BYTES * (cause & MCAUSE_CODE_MASK))
        else:
            target = base
        self.pc = target
        return target

    def _trap_trace(
        self, cur_pc: int, insn: int, cause: int, tval: int, is_interrupt: bool = False
    ) -> StepTrace:
        """Record a trap via `_take_trap()` and return the corresponding `StepTrace`."""
        target = self._take_trap(cause, tval, is_interrupt=is_interrupt)
        return StepTrace(
            pc=cur_pc,
            insn=insn,
            next_pc=target,
            trap_cause=u32(cause),
            interrupt=is_interrupt,
        )

    def _illegal_insn(self, d: DecodedInsn) -> StepTrace:
        """Record an illegal-instruction trap for decoded instruction `d`."""
        return self._trap_trace(d.pc, d.insn, CAUSE_ILLEGAL_INSN, d.insn)

    def _set_reg(self, rd: int, val: int) -> int:
        """Write `u32(val)` to `rd` (`x0` stays hardwired to `0`) and return the committed word."""
        if rd == 0:
            return 0
        u_val = u32(val)
        self.regs[rd] = u_val
        return u_val

    # -----------------------------------------------------------------------
    # Modular Instruction-Family Execution Helpers (Uniform ExecOutcome | StepTrace)
    # -----------------------------------------------------------------------
    def _check_pending_interrupt(self, cur_pc: int) -> StepTrace | None:
        """Return a trap `StepTrace` if an enabled IRQ is pending (MEIP > MSIP > MTIP)."""
        # Global interrupt enable (MSTATUS_MIE_BIT) gates all maskable interrupts atomically
        if not (self.mstatus & MSTATUS_MIE_BIT):
            return None
        pending = self._live_mip() & self.mie
        for bit, cause in (
            (MIE_MEIE_BIT, CAUSE_INT_M_EXT),
            (MIE_MSIE_BIT, CAUSE_INT_M_SW),
            (MIE_MTIE_BIT, CAUSE_INT_M_TIMER),
        ):
            if pending & bit:
                # Asynchronous interrupts arrive before instruction fetch, so insn=0 and mtval=0
                return self._trap_trace(cur_pc, 0, cause, 0, is_interrupt=True)
        return None

    def _fetch_instruction(self, cur_pc: int) -> int | StepTrace:
        """Fetch an aligned 32-bit word from executable memory, or return a trap `StepTrace`."""
        if (cur_pc & WORD_ALIGN_LOW_BITS) != 0:
            return self._trap_trace(cur_pc, 0, CAUSE_INSN_MISALIGNED, cur_pc)
        # Restrict instruction fetches to memory regions so MMIO registers never run as code
        if (region := self._find_mem_region(cur_pc, INSN_SIZE_BYTES)) is None:
            return self._trap_trace(cur_pc, 0, CAUSE_INSN_ACCESS_FAULT, cur_pc)
        return region.read_bytes(cur_pc, INSN_SIZE_BYTES)

    def _jump_to(
        self, d: DecodedInsn, target: int, *, link: bool = False
    ) -> ExecOutcome | StepTrace:
        """Validate 4-byte target alignment and return jump `ExecOutcome` or a trap."""
        if target & WORD_ALIGN_LOW_BITS:
            return self._trap_trace(d.pc, d.insn, CAUSE_INSN_MISALIGNED, target)
        if link:
            return ExecOutcome(rd=d.rd, rd_val=d.link_pc, next_pc=target)
        return ExecOutcome(next_pc=target)

    def _exec_lui(self, d: DecodedInsn) -> ExecOutcome:
        """Execute `lui` (`rd = insn[31:12] << 12`)."""
        return ExecOutcome(rd=d.rd, rd_val=d.insn & UPPER20_MASK)

    def _exec_auipc(self, d: DecodedInsn) -> ExecOutcome:
        """Execute `auipc` (`rd = pc + (insn[31:12] << 12)`)."""
        return ExecOutcome(rd=d.rd, rd_val=d.pc + (d.insn & UPPER20_MASK))

    def _exec_jal(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `jal`, returning `ExecOutcome` or a misaligned-target trap."""
        return self._jump_to(d, u32(d.pc + _dec_imm_j(d.insn)), link=True)

    def _exec_jalr(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `jalr`, returning `ExecOutcome` or an illegal/misaligned trap."""
        if d.funct3 != F3_JALR:
            return self._illegal_insn(d)
        # Clears Bit 0 of (rs1 + imm); traps if Bit 1 stays set (4-byte alignment / IALIGN=32)
        target = u32((d.rs1_u + _dec_imm_i(d.insn)) & JALR_TARGET_MASK)
        return self._jump_to(d, target, link=True)

    def _exec_branch(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Evaluate a B-type conditional branch and return `ExecOutcome` or a trap."""
        pred = _BRANCH_PREDS.get(d.funct3)
        if pred is None:
            return self._illegal_insn(d)
        # An untaken branch ignores target alignment and advances cleanly to default_next_pc
        if not pred(d.rs1_u, d.rs2_u):
            return ExecOutcome()
        return self._jump_to(d, u32(d.pc + _dec_imm_b(d.insn)))

    def _exec_load(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `lb`/`lh`/`lw`/`lbu`/`lhu`, returning `ExecOutcome` or an alignment/bus trap."""
        spec = _LOAD_SPECS.get(d.funct3)
        if spec is None:
            return self._illegal_insn(d)
        width, is_signed = spec
        addr = u32(d.rs1_u + _dec_imm_i(d.insn))
        # Natural alignment (addr & (width - 1)) is checked before bus lookup per privilege priority
        if (addr & (width - 1)) != 0:
            return self._trap_trace(d.pc, d.insn, CAUSE_LOAD_MISALIGNED, addr)

        try:
            raw = self.bus_read(addr, width)
        except MemoryAccessFault:
            return self._trap_trace(d.pc, d.insn, CAUSE_LOAD_ACCESS_FAULT, addr)

        u_val = u32(sign_extend(raw, BITS_PER_BYTE * width) if is_signed else raw)
        return ExecOutcome(rd=d.rd, rd_val=u_val, mem_addr=addr, mem_val=u_val)

    def _exec_store(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `sb`/`sh`/`sw`, returning `ExecOutcome` or an alignment/bus trap."""
        width = _STORE_WIDTHS.get(d.funct3)
        if width is None:
            return self._illegal_insn(d)
        addr = u32(d.rs1_u + _dec_imm_s(d.insn))
        if (addr & (width - 1)) != 0:
            return self._trap_trace(d.pc, d.insn, CAUSE_STORE_MISALIGNED, addr)

        # Truncate rs2 down to 8, 16, or 32 low bits before writing little-endian bytes to bus
        store_val = d.rs2_u & ((1 << (BITS_PER_BYTE * width)) - 1)
        try:
            self.bus_write(addr, width, store_val)
        except MemoryAccessFault:
            return self._trap_trace(d.pc, d.insn, CAUSE_STORE_ACCESS_FAULT, addr)
        return ExecOutcome(mem_addr=addr, mem_val=store_val, mem_write=True)

    def _exec_op_imm(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute RV32I immediate ALU instructions (`OPCODE_OP_IMM`), or return a trap."""
        if d.funct3 == F3_SLL and d.funct7 != F7_BASE:
            return self._illegal_insn(d)
        if d.funct3 == F3_SRL_SRA and d.funct7 not in (F7_BASE, F7_ALT):
            return self._illegal_insn(d)
        rhs_u = u32(_dec_imm_i(d.insn))
        alt = d.funct3 == F3_SRL_SRA and d.funct7 == F7_ALT
        return ExecOutcome(rd=d.rd, rd_val=_ALU_OPS[d.funct3](d.rs1_u, rhs_u, alt))

    def _exec_muldiv(self, d: DecodedInsn) -> ExecOutcome:
        """Execute all 8 RV32M multiply/divide instructions with RISC-V overflow/zero semantics."""
        rs1_u, rs2_u, funct3 = d.rs1_u, d.rs2_u, d.funct3
        rs1_s, rs2_s = s32(rs1_u), s32(rs2_u)
        if funct3 == F3_MUL:      # Lower 32 bits match across signed and unsigned products
            res = rs1_s * rs2_s
        elif funct3 == F3_MULH:   # >> 32 on negative product keeps Bits 63..32 in two's complement
            res = (rs1_s * rs2_s) >> 32
        elif funct3 == F3_MULHSU:
            res = (rs1_s * rs2_u) >> 32
        elif funct3 == F3_MULHU:
            res = (rs1_u * rs2_u) >> 32
        elif funct3 == F3_DIV:
            res = trunc_div_s32(rs1_s, rs2_s)
        elif funct3 == F3_DIVU:
            # RISC-V does not trap on division by zero; unsigned divu returns UINT32_MAX (all 1s)
            res = UINT32_MAX if rs2_u == 0 else (rs1_u // rs2_u)
        elif funct3 == F3_REM:
            # Exact zero when INT32_MIN / -1 overflows; otherwise q * divisor + rem == dividend
            if rs1_s == INT32_MIN and rs2_s == -1:
                res = 0
            else:
                res = rs1_s - trunc_div_s32(rs1_s, rs2_s) * rs2_s
        else:  # F3_REMU: RISC-V remainder by zero returns the original dividend unchanged
            res = rs1_u if rs2_u == 0 else (rs1_u % rs2_u)
        return ExecOutcome(rd=d.rd, rd_val=res)

    def _exec_op_reg(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute RV32I + RV32M register ALU instructions (`OPCODE_OP`), or return a trap."""
        if d.funct7 == F7_MULDIV:
            return self._exec_muldiv(d)
        if d.funct7 == F7_BASE:
            return ExecOutcome(rd=d.rd, rd_val=_ALU_OPS[d.funct3](d.rs1_u, d.rs2_u, False))
        if d.funct7 == F7_ALT and d.funct3 in (F3_ADD_SUB, F3_SRL_SRA):
            return ExecOutcome(rd=d.rd, rd_val=_ALU_OPS[d.funct3](d.rs1_u, d.rs2_u, True))
        return self._illegal_insn(d)

    def _exec_misc_mem(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `fence` / `fence.i` barriers as sequential no-ops, trapping other encodings."""
        # Single-core execution without caches commits in order, so `fence`/`fence.i` no-op
        if d.funct3 in (F3_FENCE, F3_FENCE_I):
            return ExecOutcome()
        return self._illegal_insn(d)

    def _exec_zicsr(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute atomic Zicsr ops (`csrrw`, `csrrs`, `csrrc`, `csrrwi`, `csrrsi`, `csrrci`)."""
        csr_addr = (d.insn >> CSR_ADDR_SHIFT) & CSR_ADDR_MASK
        spec = _CSR_SPECS.get(csr_addr)
        if spec is None:
            return self._illegal_insn(d)

        old_val = spec.read(self)
        # Bit 2 of funct3 selects zero-extended 5-bit uimm encoded directly in the rs1 bitfield
        src_val = d.rs1 if (d.funct3 & ZICSR_IMM_BIT) else d.rs1_u
        op = d.funct3 & ZICSR_OP_MASK
        if op == ZICSR_OP_RW:     # csrrw / csrrwi always attempt a CSR write
            new_val, do_write = src_val, True
        elif op == ZICSR_OP_RS:   # csrrs / csrrsi skip write when rs1 == 0 (read-only query)
            new_val, do_write = old_val | src_val, (d.rs1 != 0)
        else:                     # csrrc / csrrci clear bits via MASK32 XOR; skip if rs1 == 0
            new_val, do_write = old_val & (MASK32 ^ src_val), (d.rs1 != 0)

        wrote_minstret = False
        if do_write:
            # Trap before writing rd so faulted read-only CSR writes leave rd untouched;
            # rs1_u was latched before writeback so rd == rs1 swaps remain atomic.
            if spec.write is None:
                return self._illegal_insn(d)
            spec.write(self, u32(new_val))
            wrote_minstret = csr_addr in (CSR_MINSTRET, CSR_MINSTRETH)

        return ExecOutcome(rd=d.rd, rd_val=old_val, suppress_minstret=wrote_minstret)

    def _exec_system(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute `ecall`/`ebreak`/`mret`/`wfi` and delegate Zicsr register accesses."""
        if d.funct3 == F3_PRIV:
            # Exact full-word matching enforces reserved rd=x0/rs1=x0 zeros per privileged spec
            if d.insn == INSN_ECALL:
                return self._trap_trace(d.pc, d.insn, CAUSE_ECALL_M, 0)
            if d.insn == INSN_EBREAK:
                self.halted = True
                return self._trap_trace(d.pc, d.insn, CAUSE_BREAKPOINT, d.pc)
            if d.insn == INSN_MRET:
                # Pop 1-deep IRQ-enable stack (MIE <- MPIE; MPIE <- 1) under 4-byte IALIGN=32 mask
                mpie = bool(self.mstatus & MSTATUS_MPIE_BIT)
                self._set_mstatus_irq_bits(mie=mpie, mpie=True)
                return ExecOutcome(next_pc=self.mepc & WORD_ALIGN_MASK)
            if d.insn == INSN_WFI:
                # Single-step emulation has no idle clock-gating wait, so `wfi` retires as a no-op
                return ExecOutcome()
            return self._illegal_insn(d)

        if d.funct3 in (F3_CSRRW, F3_CSRRS, F3_CSRRC, F3_CSRRWI, F3_CSRRSI, F3_CSRRCI):
            return self._exec_zicsr(d)
        return self._illegal_insn(d)

    def _exec_mac(self, d: DecodedInsn) -> ExecOutcome | StepTrace:
        """Execute Xapex custom-0 dual-int16 saturating MAC instructions, or return a trap."""
        if d.funct7 != F7_BASE or d.funct3 not in (
            MAC_F3_ACC,
            MAC_F3_CLR,
            MAC_F3_SET,
            MAC_F3_GET,
        ):
            return self._illegal_insn(d)
        if d.funct3 in (MAC_F3_ACC, MAC_F3_CLR):
            # Split rs1 and rs2 into lower Bits 15..0 and upper Bits 31..16 signed int16 lanes
            a0, a1 = s16(d.rs1_u), s16(d.rs1_u >> 16)
            b0, b1 = s16(d.rs2_u), s16(d.rs2_u >> 16)
            base_acc = 0 if d.funct3 == MAC_F3_CLR else self.mac_acc
            self.mac_acc = sat32(base_acc + a0 * b0 + a1 * b1)
        elif d.funct3 == MAC_F3_SET:
            self.mac_acc = s32(d.rs1_u)
        return ExecOutcome(rd=d.rd, rd_val=self.mac_acc)

    # -----------------------------------------------------------------------
    # Single-Instruction Execution & Run Loop
    # -----------------------------------------------------------------------
    def step(self) -> StepTrace:
        """Advance CPU and CLINT timers by one instruction/trap and return its `StepTrace`."""
        cur_pc = self.pc
        # 1. Advance free-running 64-bit clocks pre-fetch (wrapped to 64 bits) so alarms fire
        self.mcycle = (self.mcycle + 1) & MASK64
        self.clint.tick()
        if (irq_trace := self._check_pending_interrupt(cur_pc)) is not None:
            return irq_trace

        # 2. Fetch aligned 32-bit instruction word at cur_pc
        fetched = self._fetch_instruction(cur_pc)
        if isinstance(fetched, StepTrace):
            return fetched
        insn = fetched

        # 3. Slice common RISC-V bitfields and latch unsigned 32-bit operands pre-writeback
        d = DecodedInsn.decode(cur_pc, insn, self.regs)

        # 4. Dispatch by 7-bit major opcode under uniform ExecOutcome | StepTrace contract
        handler = _OPCODE_HANDLERS.get(d.opcode)
        result = self._illegal_insn(d) if handler is None else handler(self, d)
        if isinstance(result, StepTrace):
            return result

        # 5. Retire: enforce hardwired x0 via _set_reg(), commit next_pc, and tick 64-bit minstret
        wb_val = self._set_reg(result.rd, result.rd_val)
        next_pc = d.link_pc if result.next_pc is None else result.next_pc
        self.pc = next_pc
        if not result.suppress_minstret:
            self.minstret = (self.minstret + 1) & MASK64

        return StepTrace(
            pc=cur_pc,
            insn=insn,
            next_pc=next_pc,
            rd=result.rd,
            rd_val=wb_val,
            mem_addr=result.mem_addr,
            mem_val=result.mem_val,
            mem_write=result.mem_write,
        )

    def run(
        self,
        max_steps: int = 10_000,
        stop_on_ebreak: bool = True,
        stop_on_pc: int | None = None,
    ) -> list[StepTrace]:
        """Run up to `max_steps` steps, halting on `stop_on_ebreak` (`ebreak`) or `stop_on_pc`."""
        traces: list[StepTrace] = []
        self.halted = False
        for _ in range(max_steps):
            if stop_on_pc is not None and self.pc == u32(stop_on_pc):
                break
            tr = self.step()
            traces.append(tr)
            if stop_on_ebreak and tr.trap_cause == CAUSE_BREAKPOINT:
                break
        return traces


_CSR_SPECS: dict[int, _CsrSpec] = {
    CSR_MSTATUS: _CsrSpec(read=lambda cpu: cpu.mstatus, write=_write_mstatus),
    CSR_MISA: _CsrSpec(read=lambda cpu: cpu.misa),
    CSR_MIE: _attr_csr("mie", mask=MIE_MSIE_BIT | MIE_MTIE_BIT | MIE_MEIE_BIT),
    CSR_MTVEC: _CsrSpec(read=lambda cpu: cpu.mtvec, write=_write_mtvec),
    CSR_MSCRATCH: _attr_csr("mscratch"),
    CSR_MEPC: _attr_csr("mepc", mask=WORD_ALIGN_MASK),
    CSR_MCAUSE: _attr_csr("mcause"),
    CSR_MTVAL: _attr_csr("mtval"),
    CSR_MIP: _CsrSpec(
        read=lambda cpu: cpu._live_mip(),
        write=lambda cpu, val: setattr(cpu, "mip_sw_ext", val & (MIE_MSIE_BIT | MIE_MEIE_BIT)),
    ),
    CSR_MCYCLE: _u64_csr("mcycle", hi=False),
    CSR_MCYCLEH: _u64_csr("mcycle", hi=True),
    CSR_MINSTRET: _u64_csr("minstret", hi=False),
    CSR_MINSTRETH: _u64_csr("minstret", hi=True),
    CSR_MVENDORID: _RO_ZERO_CSR,
    CSR_MARCHID: _RO_ZERO_CSR,
    CSR_MIMPID: _RO_ZERO_CSR,
    CSR_MHARTID: _RO_ZERO_CSR,
}

_OPCODE_HANDLERS: dict[int, Callable[[Oracle, DecodedInsn], ExecOutcome | StepTrace]] = {
    OPCODE_LUI: Oracle._exec_lui,
    OPCODE_AUIPC: Oracle._exec_auipc,
    OPCODE_JAL: Oracle._exec_jal,
    OPCODE_JALR: Oracle._exec_jalr,
    OPCODE_BRANCH: Oracle._exec_branch,
    OPCODE_LOAD: Oracle._exec_load,
    OPCODE_STORE: Oracle._exec_store,
    OPCODE_OP_IMM: Oracle._exec_op_imm,
    OPCODE_OP: Oracle._exec_op_reg,
    OPCODE_MISC_MEM: Oracle._exec_misc_mem,
    OPCODE_SYSTEM: Oracle._exec_system,
    OPCODE_CUSTOM0: Oracle._exec_mac,
}
