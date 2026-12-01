"""Cocotb + Verilator hardware testbench for `regfile.sv` and `imm_gen.sv`.

Purpose:
  Verify clocked dual-port register storage (`x0` zero invariance, all 31 writable
  registers `x1..x31`, `we` gating, and pre-edge vs. post-edge read-before-write
  stability) alongside combinational RV32I I/S/B/U/J immediate extraction and
  sign extension lockstep against the golden `Oracle` emulator.

Usage:
  source .tools/env.sh
  make -C systems/brain/tb MODULE=test_regfile_imm

Invariants:
  - `x0` always reads `0x0000_0000` regardless of `we=1` write attempts.
  - Mutating `rf_wdata` or `rf_rd` prior to `posedge rf_clk` never leaks to
    `rf_rdata1`/`rf_rdata2` before the rising clock edge completes.
  - All five RISC-V immediate formats match `oracle.py` `_dec_imm_*` and
    `Oracle.step()` bit-for-bit across `funct3`/`rs1`/`rd` variations, while
    non-immediate and reserved opcodes yield `0`.
"""

from __future__ import annotations

import random
import sys
from enum import IntEnum
from pathlib import Path
from typing import Any

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

BRAIN_SIM_DIR = Path(__file__).resolve().parents[1] / "sim"
if str(BRAIN_SIM_DIR) not in sys.path:
    sys.path.insert(0, str(BRAIN_SIM_DIR))

from oracle import (  # noqa: E402 — sys.path adjusted for repo-local sim package
    BOOT_ROM_BASE,
    BRAM_BASE,
    F3_ADD_SUB,
    F3_AND,
    F3_BEQ,
    F3_BGE,
    F3_BGEU,
    F3_JALR,
    F3_LB,
    F3_LBU,
    F3_OR,
    F3_SB,
    F3_SLT,
    F3_SLTU,
    F3_XOR,
    F7_ALT,
    F7_BASE,
    FUNCT3_MASK,
    FUNCT3_SHIFT,
    INSN_EBREAK,
    INSN_ECALL,
    INSN_FENCE,
    MASK32,
    OPCODE_AUIPC,
    OPCODE_BRANCH,
    OPCODE_CUSTOM0,
    OPCODE_JAL,
    OPCODE_JALR,
    OPCODE_LOAD,
    OPCODE_LUI,
    OPCODE_MASK,
    OPCODE_MISC_MEM,
    OPCODE_OP,
    OPCODE_OP_IMM,
    OPCODE_STORE,
    OPCODE_SYSTEM,
    RD_SHIFT,
    REG_MASK,
    RS1_SHIFT,
    RS2_SHIFT,
    UPPER20_MASK,
    Oracle,
    _dec_imm_b,
    _dec_imm_i,
    _dec_imm_j,
    _dec_imm_s,
    enc_b,
    enc_i,
    enc_j,
    enc_mac,
    enc_r,
    enc_s,
    enc_u,
    u32,
)

CLK_PERIOD_NS = 20          # 50 MHz target clock period (20 ns) matching Chapter 2 timing budget
PROP_SETTLE_NS = 1          # 1 ns delta-cycle settle delay so Verilator evaluates combinational wires
REG_COUNT = 32
PRNG_SEED = 0xA9E0_0003
PRNG_IMM_XOR = 0x5A5A_5A5A  # Independent seed perturbation separating regfile and immediate RNG streams
PRNG_IMM_SEED = PRNG_SEED ^ PRNG_IMM_XOR
RF_RANDOM_CYCLES = 500
IMM_RANDOM_VECTORS = 500

IALIGN_MASK = 0x3           # 4-byte instruction alignment mask (IALIGN=32) for Oracle jump checks
U_IMM_SHIFT = 12            # Shift placing 20-bit U-type payload into instruction Bits 31..12
EVEN_STEP = 2               # Step size (+2) used both for even offset increment and randrange exclusive stop
IMM12_MIN = -2048
IMM12_MAX = 2047
IMM13_EVEN_MIN = -4096
IMM13_EVEN_MAX = 4094
IMM21_EVEN_MIN = -(1 << 20)
IMM21_EVEN_MAX = (1 << 20) - 2
UPPER20_MIN = -(1 << 19)
UPPER20_MAX = (1 << 19) - 1
BRAM_MID_BASE = BRAM_BASE + 0x1000  # Mid-BRAM base so [-2048, +2047] byte offsets stay in-bounds

# Directed test register slots and alternating/boundary bit patterns
TEST_RS1 = 3
TEST_RS2 = 2
TEST_RD = 4
WRITE_TEST_REG = 5
DUAL_READ_REG = 19
ALT_R_RS1 = 1
ALT_R_RS2 = 2
ALT_R_RD = 3
MAX_REG_IDX = 31

PAT_X1_INIT = 0x1357_2468
PAT_X0_POISON = 0xDEAD_BEEF
PAT_X5_INIT = 0xCAFE_BABE
PAT_X5_NEW = 0x4242_1337
PAT_WE0_POISON = 0xBAD0_0000
PAT_BANK_BASE = 0xA500_0000
PAT_BANK_STRIDE = 0x0101_0001

ALT_POS_12 = 0x555
ALT_NEG_12 = -0x556         # 12-bit alternating-bit negative complement matching +0x555
ALT_POS_S12 = 0x554
ALT_NEG_S12 = -0x554        # 4-byte-aligned negative alternating S-type offset
ALT_POS_B13 = 0x0AAA
ALT_NEG_B13 = -0x0AAA
ALT_POS_U20 = 0x5_5555
ALT_POS_J21 = 0x5_5554
ODD_NEG_PROBE = -5          # Odd negative offset probing non-4-byte-aligned I/JALR immediate bits
BIT11_PROBE = 1 << 11       # Isolates B-type `insn[7]` / J-type `insn[20]` (imm Bit 11)
J_BIT19_PROBE = 1 << 19     # Isolates J-type `insn[19]` (top bit of relocated `insn[19:12]` slice)

# Non-immediate / reserved opcode probes with upper payload bits forced to 1 (`insn[31] == 1`)
HIGH_ONES_PREFIX = 0xFFFF_FF00
RESERVED_OP_ONES_INSN = HIGH_ONES_PREFIX | OPCODE_OP
RESERVED_MISCMEM_ONES_INSN = UPPER20_MASK | OPCODE_MISC_MEM
RESERVED_SYSTEM_ONES_INSN = UPPER20_MASK | OPCODE_SYSTEM
RESERVED_CUSTOM0_INSN = HIGH_ONES_PREFIX | OPCODE_CUSTOM0
RESERVED_ONES_INSN = HIGH_ONES_PREFIX | OPCODE_MASK  # All-ones 7-bit reserved opcode 0x7F
RESERVED_QUADRANT_INSN = 0xDEAD_BE01                 # Non-RV32I 2-bit quadrant 0b01 opcode

OP_IMM_F3_CHOICES = (F3_ADD_SUB, F3_SLT, F3_SLTU, F3_XOR, F3_OR, F3_AND)
OP_IMM_IDENTITY_F3 = (F3_ADD_SUB, F3_XOR, F3_OR)   # Preserve imm unchanged when rs1 == 0
LOAD_F3_CHOICES = (F3_LB, F3_LBU)
BRANCH_TAKEN_F3_CHOICES = (F3_BEQ, F3_BGE, F3_BGEU)  # Always taken when rs1 == rs2


class ImmFmt(IntEnum):
    """Enumerated instruction format index for randomized immediate generation."""

    I_TYPE = 0
    S_TYPE = 1
    B_TYPE = 2
    U_TYPE = 3
    J_TYPE = 4


_IMM_ORACLE = Oracle(reset_pc=BOOT_ROM_BASE)


def _is_ialigned(imm: int) -> bool:
    """Return True when `imm` is 4-byte aligned (`IALIGN=32`) for trap-free Oracle jumps."""
    return (imm & IALIGN_MASK) == 0


def _init_inputs(dut: Any) -> None:
    """Initialize all `regfile` and `imm_gen` DUT inputs to deterministic zero states."""
    dut.rf_we.value = 0
    dut.rf_rs1.value = 0
    dut.rf_rs2.value = 0
    dut.rf_rd.value = 0
    dut.rf_wdata.value = 0
    dut.ig_insn.value = 0


async def _write_reg(dut: Any, rd: int, wdata: int, *, we: int = 1) -> None:
    """Drive write controls onto `regfile` and step one rising `rf_clk` edge plus settle."""
    dut.rf_we.value = we
    dut.rf_rd.value = rd
    dut.rf_wdata.value = u32(wdata)
    await RisingEdge(dut.rf_clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    dut.rf_we.value = 0


async def _read_regs(dut: Any, rs1: int, rs2: int) -> tuple[int, int]:
    """Drive combinational read indices `(rs1, rs2)` and return `(rdata1, rdata2)`."""
    dut.rf_rs1.value = rs1
    dut.rf_rs2.value = rs2
    await Timer(PROP_SETTLE_NS, unit="ns")
    return int(dut.rf_rdata1.value), int(dut.rf_rdata2.value)


def _expected_imm(insn: int) -> int:
    """Compute expected 32-bit unsigned sign-extended immediate from raw instruction word."""
    opcode = insn & OPCODE_MASK
    if opcode in (OPCODE_LOAD, OPCODE_OP_IMM, OPCODE_JALR):
        return u32(_dec_imm_i(insn))
    if opcode == OPCODE_STORE:
        return u32(_dec_imm_s(insn))
    if opcode == OPCODE_BRANCH:
        return u32(_dec_imm_b(insn))
    if opcode in (OPCODE_LUI, OPCODE_AUIPC):
        return insn & UPPER20_MASK
    if opcode == OPCODE_JAL:
        return u32(_dec_imm_j(insn))
    return 0


def _oracle_exec_imm(insn: int) -> int:
    """Execute one immediate-bearing instruction in `Oracle` and return its effective immediate."""
    opcode = insn & OPCODE_MASK
    rd = (insn >> RD_SHIFT) & REG_MASK
    funct3 = (insn >> FUNCT3_SHIFT) & FUNCT3_MASK
    rs1 = (insn >> RS1_SHIFT) & REG_MASK
    rs2 = (insn >> RS2_SHIFT) & REG_MASK

    _IMM_ORACLE.reset(reset_pc=BOOT_ROM_BASE)
    if opcode in (OPCODE_LOAD, OPCODE_STORE):
        assert rs1 != 0, f"insn=0x{insn:08x}: LOAD/STORE Oracle lockstep requires non-zero rs1"
        _IMM_ORACLE.regs[rs1] = BRAM_MID_BASE
    elif opcode == OPCODE_OP_IMM:
        assert rd != 0, f"insn=0x{insn:08x}: OP-IMM Oracle lockstep requires rd != 0"
        assert funct3 in OP_IMM_IDENTITY_F3, f"insn=0x{insn:08x}: funct3={funct3} does not echo imm"
    elif opcode in (OPCODE_LUI, OPCODE_AUIPC):
        assert rd != 0, f"insn=0x{insn:08x}: U-type Oracle lockstep requires rd != 0"
    elif opcode == OPCODE_BRANCH:
        assert rs1 == rs2, f"insn=0x{insn:08x}: BRANCH lockstep requires rs1 == rs2"
        assert funct3 in BRANCH_TAKEN_F3_CHOICES, (
            f"insn=0x{insn:08x}: BRANCH lockstep requires taken funct3 in {BRANCH_TAKEN_F3_CHOICES}"
        )

    _IMM_ORACLE.load_words(BOOT_ROM_BASE, [insn])
    trace = _IMM_ORACLE.step()
    assert trace.trap_cause is None, f"insn=0x{insn:08x} trapped unexpectedly: {trace.trap_cause}"
    if opcode in (OPCODE_OP_IMM, OPCODE_LUI):
        return trace.rd_val
    if opcode in (OPCODE_LOAD, OPCODE_STORE):
        assert trace.mem_addr is not None
        return u32(trace.mem_addr - BRAM_MID_BASE)
    if opcode == OPCODE_AUIPC:
        return u32(trace.rd_val - BOOT_ROM_BASE)
    if opcode == OPCODE_JALR:
        # `regs[rs1] == 0` after reset, so `next_pc` directly equals `imm` on 4-byte-aligned targets.
        return trace.next_pc
    if opcode in (OPCODE_BRANCH, OPCODE_JAL):
        return u32(trace.next_pc - BOOT_ROM_BASE)
    raise ValueError(f"Unsupported opcode 0x{opcode:02x} for Oracle immediate lockstep")


async def _check_imm(dut: Any, insn: int, *, check_oracle: bool = False) -> None:
    """Drive `ig_insn`, wait combinational settle, and verify `ig_imm` against references."""
    dut.ig_insn.value = u32(insn)
    await Timer(PROP_SETTLE_NS, unit="ns")
    got = int(dut.ig_imm.value)
    exp = _expected_imm(insn)
    assert got == exp, f"insn=0x{insn:08x}: got imm=0x{got:08x}, expected 0x{exp:08x}"
    if check_oracle:
        oracle_imm = _oracle_exec_imm(insn)
        assert got == oracle_imm, f"insn=0x{insn:08x}: DUT 0x{got:08x} != Oracle 0x{oracle_imm:08x}"


@cocotb.test()
async def test_regfile_x0_hardwired_zero(dut: Any) -> None:
    """Verify `x0` ignores writes with `we=1` and always returns `0` on both read ports."""
    _init_inputs(dut)
    cocotb.start_soon(Clock(dut.rf_clk, CLK_PERIOD_NS, unit="ns").start())

    await _write_reg(dut, rd=1, wdata=PAT_X1_INIT, we=1)
    for pattern in (PAT_X0_POISON, MASK32, 1):
        await _write_reg(dut, rd=0, wdata=pattern, we=1)
        r1, r2 = await _read_regs(dut, rs1=0, rs2=1)
        assert r1 == 0, f"x0 read on rs1 returned 0x{r1:08x} after write attempt 0x{pattern:08x}"
        assert r2 == PAT_X1_INIT, f"x1 disturbed by x0 write: got 0x{r2:08x}"

    r1_both, r2_both = await _read_regs(dut, rs1=0, rs2=0)
    assert r1_both == 0
    assert r2_both == 0


@cocotb.test()
async def test_regfile_all_registers_and_dual_read(dut: Any) -> None:
    """Verify independent storage across `x1..x31` (zero aliasing) and simultaneous dual reads."""
    _init_inputs(dut)
    cocotb.start_soon(Clock(dut.rf_clk, CLK_PERIOD_NS, unit="ns").start())

    patterns = [0] + [u32(PAT_BANK_BASE | (idx * PAT_BANK_STRIDE)) for idx in range(1, REG_COUNT)]
    for idx in range(1, REG_COUNT):
        await _write_reg(dut, rd=idx, wdata=patterns[idx], we=1)

    for idx in range(1, REG_COUNT):
        mate = (idx % (REG_COUNT - 1)) + 1
        r1, r2 = await _read_regs(dut, rs1=idx, rs2=mate)
        assert r1 == patterns[idx], f"x{idx} mismatch on rs1: got 0x{r1:08x}, expected 0x{patterns[idx]:08x}"
        assert r2 == patterns[mate], f"x{mate} mismatch on rs2: got 0x{r2:08x}, expected 0x{patterns[mate]:08x}"

    # Verify same-register simultaneous dual read (`rs1 == rs2`).
    same_1, same_2 = await _read_regs(dut, rs1=DUAL_READ_REG, rs2=DUAL_READ_REG)
    assert same_1 == patterns[DUAL_READ_REG]
    assert same_2 == patterns[DUAL_READ_REG]


@cocotb.test()
async def test_regfile_write_enable_and_edge_timing(dut: Any) -> None:
    """Verify `we=0` blocks writes and pending `wdata` is invisible before `posedge rf_clk`."""
    _init_inputs(dut)
    cocotb.start_soon(Clock(dut.rf_clk, CLK_PERIOD_NS, unit="ns").start())

    await _write_reg(dut, rd=WRITE_TEST_REG, wdata=PAT_X5_INIT, we=1)
    # Disabled write (`we=0`) must leave target register untouched across a rising clock edge.
    await _write_reg(dut, rd=WRITE_TEST_REG, wdata=PAT_WE0_POISON, we=0)
    r1_held, _ = await _read_regs(dut, rs1=WRITE_TEST_REG, rs2=0)
    assert r1_held == PAT_X5_INIT, f"we=0 mutated x{WRITE_TEST_REG} to 0x{r1_held:08x}"

    # Stage `wdata` while clock is low/pre-edge: combinational read must still see old value.
    dut.rf_rs1.value = WRITE_TEST_REG
    dut.rf_rd.value = WRITE_TEST_REG
    dut.rf_wdata.value = PAT_X5_NEW
    dut.rf_we.value = 1
    await Timer(PROP_SETTLE_NS, unit="ns")
    pre_edge = int(dut.rf_rdata1.value)
    assert pre_edge == PAT_X5_INIT, f"Write-through leaked 0x{pre_edge:08x}"

    # After the rising edge, `rdata1` reflects the newly captured value.
    await RisingEdge(dut.rf_clk)
    await Timer(PROP_SETTLE_NS, unit="ns")
    dut.rf_we.value = 0
    post_edge = int(dut.rf_rdata1.value)
    assert post_edge == PAT_X5_NEW, f"Post-edge capture failed: got 0x{post_edge:08x}"


@cocotb.test()
async def test_regfile_randomized_shadow_model(dut: Any) -> None:
    """Run 500 seeded random read/write cycles verified against a Python shadow register bank."""
    _init_inputs(dut)
    cocotb.start_soon(Clock(dut.rf_clk, CLK_PERIOD_NS, unit="ns").start())
    rng = random.Random(PRNG_SEED)

    shadow = [0] * REG_COUNT
    # Seed all writable slots deterministically first so initial Verilator zero state is explicit.
    for idx in range(1, REG_COUNT):
        init_val = rng.getrandbits(32)
        shadow[idx] = init_val
        await _write_reg(dut, rd=idx, wdata=init_val, we=1)

    for _ in range(RF_RANDOM_CYCLES):
        we = rng.randint(0, 1)
        rd = rng.randrange(REG_COUNT)
        rs1 = rng.randrange(REG_COUNT)
        rs2 = rng.randrange(REG_COUNT)
        wdata = rng.getrandbits(32)

        dut.rf_we.value = we
        dut.rf_rd.value = rd
        dut.rf_rs1.value = rs1
        dut.rf_rs2.value = rs2
        dut.rf_wdata.value = wdata
        await Timer(PROP_SETTLE_NS, unit="ns")

        # Pre-edge combinational read sees pre-edge shadow values (read-before-write).
        assert int(dut.rf_rdata1.value) == shadow[rs1]
        assert int(dut.rf_rdata2.value) == shadow[rs2]

        await RisingEdge(dut.rf_clk)
        await Timer(PROP_SETTLE_NS, unit="ns")
        if we and rd != 0:
            shadow[rd] = wdata

        assert int(dut.rf_rdata1.value) == shadow[rs1]
        assert int(dut.rf_rdata2.value) == shadow[rs2]


@cocotb.test()
async def test_imm_gen_directed_format_boundaries(dut: Any) -> None:
    """Verify I, S, B, U, and J immediate boundaries, sign bits, and bit-slice permutations."""
    _init_inputs(dut)

    # I-type boundaries (`ADDI`/`XORI`, `LB`/`LBU`, `JALR`)
    for imm in (IMM12_MIN, ALT_NEG_12, ODD_NEG_PROBE, -1, 0, 1, ALT_POS_12, IMM12_MAX):
        await _check_imm(dut, enc_i(imm, TEST_RS1, F3_ADD_SUB, TEST_RD, OPCODE_OP_IMM), check_oracle=True)
        await _check_imm(dut, enc_i(imm, MAX_REG_IDX, F3_XOR, TEST_RD, OPCODE_OP_IMM))
        await _check_imm(dut, enc_i(imm, TEST_RS1, F3_LB, TEST_RD, OPCODE_LOAD), check_oracle=True)
        await _check_imm(dut, enc_i(imm, TEST_RS1, F3_LBU, TEST_RD, OPCODE_LOAD), check_oracle=True)
        await _check_imm(
            dut,
            enc_i(imm, TEST_RS1, F3_JALR, TEST_RD, OPCODE_JALR),
            check_oracle=_is_ialigned(imm),
        )

    # S-type boundaries (`SB` high/low slice split across Bits 31..25 and Bits 11..7)
    for imm in (IMM12_MIN, ALT_NEG_S12, -4, 0, 4, ALT_POS_S12, IMM12_MAX):
        insn_s = enc_s(imm=imm, rs2=TEST_RS2, rs1=TEST_RS1, funct3=F3_SB, opcode=OPCODE_STORE)
        await _check_imm(dut, insn_s, check_oracle=True)

    # B-type boundaries (`rs1 == rs2` forces BEQ taken; ±BIT11_PROBE isolates `insn[7]`)
    for imm in (IMM13_EVEN_MIN, -BIT11_PROBE, -4, -2, 0, 2, BIT11_PROBE, ALT_POS_B13, ALT_NEG_B13, IMM13_EVEN_MAX):
        insn_b = enc_b(imm, TEST_RS1, TEST_RS1, F3_BEQ, OPCODE_BRANCH)
        await _check_imm(dut, insn_b, check_oracle=_is_ialigned(imm))

    # U-type boundaries (`LUI` and `AUIPC` zero-padded low 12 bits)
    for upper in (UPPER20_MIN, -1, 0, 1, ALT_POS_U20, UPPER20_MAX):
        await _check_imm(dut, enc_u(upper << U_IMM_SHIFT, TEST_RD, OPCODE_LUI), check_oracle=True)
        await _check_imm(dut, enc_u(upper << U_IMM_SHIFT, TEST_RD, OPCODE_AUIPC), check_oracle=True)

    # J-type boundaries (`±J_BIT19_PROBE`/`±BIT11_PROBE` isolate `insn[19:12]`/`insn[20]`; also test `rd=x0`)
    j_offsets = (
        IMM21_EVEN_MIN,
        -J_BIT19_PROBE,
        -BIT11_PROBE,
        -4,
        0,
        4,
        BIT11_PROBE,
        J_BIT19_PROBE,
        ALT_POS_J21,
        IMM21_EVEN_MAX,
    )
    for imm in j_offsets:
        await _check_imm(dut, enc_j(imm, TEST_RD, OPCODE_JAL), check_oracle=_is_ialigned(imm))
        await _check_imm(dut, enc_j(imm, 0, OPCODE_JAL), check_oracle=_is_ialigned(imm))


@cocotb.test()
async def test_imm_gen_non_immediate_and_reserved_opcodes(dut: Any) -> None:
    """Verify R-type, SYSTEM, MISC-MEM, CUSTOM0, and reserved opcodes output `0` without latches."""
    _init_inputs(dut)
    non_imm_insns = (
        enc_r(funct7=F7_BASE, rs2=ALT_R_RS2, rs1=ALT_R_RS1, funct3=F3_ADD_SUB, rd=ALT_R_RD, opcode=OPCODE_OP),
        enc_r(funct7=F7_ALT, rs2=MAX_REG_IDX, rs1=MAX_REG_IDX, funct3=F3_AND, rd=MAX_REG_IDX, opcode=OPCODE_OP),
        RESERVED_OP_ONES_INSN,
        enc_mac(rd=ALT_R_RD, rs1=ALT_R_RS1, rs2=ALT_R_RS2),
        INSN_ECALL,
        INSN_EBREAK,
        RESERVED_SYSTEM_ONES_INSN,
        INSN_FENCE,
        RESERVED_MISCMEM_ONES_INSN,
        RESERVED_CUSTOM0_INSN,
        RESERVED_ONES_INSN,
        RESERVED_QUADRANT_INSN,
    )
    for insn in non_imm_insns:
        # Drive a negative all-ones immediate immediately prior to detect any latch retention.
        await _check_imm(dut, enc_i(-1, MAX_REG_IDX, F3_ADD_SUB, MAX_REG_IDX, OPCODE_OP_IMM))
        await _check_imm(dut, insn)


@cocotb.test()
async def test_imm_gen_randomized_oracle_lockstep(dut: Any) -> None:
    """Verify 500 seeded random I/S/B/U/J instructions bit-for-bit against `oracle.py`."""
    _init_inputs(dut)
    rng = random.Random(PRNG_IMM_SEED)

    for idx in range(IMM_RANDOM_VECTORS):
        fmt = ImmFmt(idx % len(ImmFmt))
        rd = rng.randrange(REG_COUNT)
        if fmt == ImmFmt.I_TYPE:
            imm = rng.randint(IMM12_MIN, IMM12_MAX)
            op = (OPCODE_OP_IMM, OPCODE_LOAD, OPCODE_JALR)[idx % 3]
            f3 = (
                rng.choice(OP_IMM_F3_CHOICES)
                if op == OPCODE_OP_IMM
                else (rng.choice(LOAD_F3_CHOICES) if op == OPCODE_LOAD else F3_JALR)
            )
            # `Oracle` returns `imm` directly for ADDI/XORI/ORI when `regs[TEST_RS1] == 0` and `rd != 0`.
            insn = enc_i(imm, TEST_RS1, f3, rd, op)
            can_oracle = (
                (op == OPCODE_LOAD)
                or (op == OPCODE_JALR and _is_ialigned(imm))
                or (op == OPCODE_OP_IMM and f3 in OP_IMM_IDENTITY_F3 and rd != 0)
            )
            await _check_imm(dut, insn, check_oracle=can_oracle)
        elif fmt == ImmFmt.S_TYPE:
            imm = rng.randint(IMM12_MIN, IMM12_MAX)
            rs2 = rng.randrange(REG_COUNT)
            # `_oracle_exec_imm` preloads `BRAM_MID_BASE` into `TEST_RS1` for LOAD/STORE.
            insn = enc_s(imm=imm, rs2=rs2, rs1=TEST_RS1, funct3=F3_SB, opcode=OPCODE_STORE)
            await _check_imm(dut, insn, check_oracle=True)
        elif fmt == ImmFmt.B_TYPE:
            # Add `EVEN_STEP` (+2) to `IMM13_EVEN_MAX` because `randrange` stop is exclusive.
            imm = rng.randrange(IMM13_EVEN_MIN, IMM13_EVEN_MAX + EVEN_STEP, EVEN_STEP)
            rs1 = rng.randrange(REG_COUNT)
            f3 = rng.choice(BRANCH_TAKEN_F3_CHOICES)
            # Equal `rs1`/`rs2` ensures `BEQ`/`BGE`/`BGEU` branch cleanly so `next_pc` reflects `imm`.
            insn = enc_b(imm, rs1, rs1, f3, OPCODE_BRANCH)
            await _check_imm(dut, insn, check_oracle=_is_ialigned(imm))
        elif fmt == ImmFmt.U_TYPE:
            upper = rng.randint(UPPER20_MIN, UPPER20_MAX) << U_IMM_SHIFT
            op = OPCODE_LUI if idx % 2 == 0 else OPCODE_AUIPC
            insn = enc_u(upper, rd, op)
            await _check_imm(dut, insn, check_oracle=(rd != 0))
        else:
            # Add `EVEN_STEP` (+2) to `IMM21_EVEN_MAX` because `randrange` stop is exclusive.
            imm = rng.randrange(IMM21_EVEN_MIN, IMM21_EVEN_MAX + EVEN_STEP, EVEN_STEP)
            insn = enc_j(imm, rd, OPCODE_JAL)
            await _check_imm(dut, insn, check_oracle=_is_ialigned(imm))
