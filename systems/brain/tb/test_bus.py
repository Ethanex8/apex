"""Unit tests for the SoC memory map, `SparseMemory`, `Clint`, `Uart0`, and bus faults in `bus.py`.

Purpose:
  Verify Boot ROM, QSPI Execute-in-Place (XIP) flash, on-chip BRAM, external SDRAM,
  4 KB chunk boundary crossings, CLINT 64-bit timer MMIO, UART0 TX/RX queues and
  BAUDDIV clamping, reserved stub pages, alignment faults, and non-executable
  instruction fetch traps.

Usage:
  uv run --with pytest pytest -v systems/brain/tb/test_bus.py

Invariants:
  - Host loaders write ROM/QSPI freely, while CPU writes to ROM/QSPI raise access faults.
  - Instruction fetches from MMIO windows or unmapped addresses trap without mutating device state.
"""

from __future__ import annotations

import pytest
from bus import (
    BOOT_ROM_BASE,
    BOOT_ROM_SIZE,
    BRAM_BASE,
    BRAM_SIZE,
    CLINT_BASE,
    CLINT_SIZE,
    MMIO_STUB_BASE,
    MMIO_STUB_END,
    QSPI_BASE,
    QSPI_SIZE,
    SDRAM_BASE,
    SDRAM_SIZE,
    SYS_CLK_HZ,
    UART0_BASE,
    UART0_SIZE,
    UART_DEFAULT_BAUD,
    ClintReg,
    MemoryAccessFault,
    SparseMemory,
    UartReg,
    UartStatus,
)
from isa import (
    INSN_EBREAK,
    INSN_SIZE_BYTES,
    UINT32_MAX,
    UINT64_MAX,
    AluFunct3,
    LoadFunct3,
    StoreFunct3,
    TrapCause,
    asm,
    u32,
)
from oracle import Oracle
from oracle_helpers import TrapCase, assert_insn_trap

UNMAPPED_BUS_ADDR = 0x7000_0000
UNMAPPED_MMIO_OFFSET = 0x20
UART_BAUDDIV_2MBPS = 25


def test_load_bytes_and_stop_on_pc() -> None:
    """Verify host `load_bytes` image loading and exact `run(stop_on_pc=...)` termination."""
    cpu = Oracle()
    r_out = 10
    cpu.reset(reset_pc=BRAM_BASE)
    insn_bytes = asm.alu_i(AluFunct3.ADD_SUB, rd=r_out, rs1=0, imm=37).to_bytes(INSN_SIZE_BYTES, "little")
    cpu.load_bytes(BRAM_BASE, insn_bytes)
    cpu.run(stop_on_pc=BRAM_BASE + INSN_SIZE_BYTES)
    assert cpu.regs[r_out] == 37


def test_memory_loads_stores_and_mmio_stub() -> None:
    """Verify little-endian byte/half/word loads and stores plus all 5 reserved MMIO stub pages."""
    cpu = Oracle()
    r_bram, r_val, r_sdram, r_stub, r_stub_hi = 1, 2, 3, 10, 12
    r_lb, r_lbu, r_lh, r_lhu, r_sh_lhu, r_mixed_lw, r_stub_lw, r_stub_lb, r_stub_lh = (
        4, 5, 6, 7, 8, 9, 11, 13, 14
    )
    cpu.regs[r_bram] = BRAM_BASE + 8
    cpu.regs[r_val] = 0x1122_80FF
    cpu.regs[r_sdram] = SDRAM_BASE + 0x1000
    cpu.regs[r_stub] = MMIO_STUB_BASE
    cpu.regs[r_stub_hi] = MMIO_STUB_BASE + 0x4_0000     # 5th stub page (0x8006_0000)

    # Little-endian bytes at SDRAM+0x1000: `sw` 0 -> `sh` 0x80FF at +2 -> `sb` 0xFF at +1
    prog = [
        asm.store(StoreFunct3.SW, rs2=r_val, rs1=r_bram, offset=-8),
        asm.load(LoadFunct3.LB, rd=r_lb, rs1=r_bram, offset=-8),
        asm.load(LoadFunct3.LBU, rd=r_lbu, rs1=r_bram, offset=-8),
        asm.load(LoadFunct3.LH, rd=r_lh, rs1=r_bram, offset=-8),
        asm.load(LoadFunct3.LHU, rd=r_lhu, rs1=r_bram, offset=-8),
        asm.store(StoreFunct3.SW, rs2=0, rs1=r_sdram, offset=0),
        asm.store(StoreFunct3.SH, rs2=r_val, rs1=r_sdram, offset=2),
        asm.load(LoadFunct3.LHU, rd=r_sh_lhu, rs1=r_sdram, offset=2),
        asm.store(StoreFunct3.SB, rs2=r_val, rs1=r_sdram, offset=1),
        asm.load(LoadFunct3.LW, rd=r_mixed_lw, rs1=r_sdram, offset=0),
        asm.store(StoreFunct3.SW, rs2=r_val, rs1=r_stub, offset=0),
        asm.load(LoadFunct3.LW, rd=r_stub_lw, rs1=r_stub, offset=0),
        asm.store(StoreFunct3.SB, rs2=r_val, rs1=r_stub_hi, offset=0),
        asm.load(LoadFunct3.LB, rd=r_stub_lb, rs1=r_stub_hi, offset=0),
        asm.store(StoreFunct3.SH, rs2=r_val, rs1=r_stub_hi, offset=2),
        asm.load(LoadFunct3.LH, rd=r_stub_lh, rs1=r_stub_hi, offset=2),
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[r_lb] == UINT32_MAX
    assert cpu.regs[r_lbu] == 0x0000_00FF
    assert cpu.regs[r_lh] == 0xFFFF_80FF
    assert cpu.regs[r_lhu] == 0x0000_80FF
    assert cpu.regs[r_sh_lhu] == 0x0000_80FF
    assert cpu.regs[r_mixed_lw] == 0x80FF_FF00
    assert cpu.regs[r_stub_lw] == 0x1122_80FF
    assert cpu.regs[r_stub_lb] == UINT32_MAX
    assert cpu.regs[r_stub_lh] == 0xFFFF_80FF

    # Verify middle reserved peripheral stub pages retain 32-bit words independently
    for page_offset in (0x1_0000, 0x2_0000, 0x3_0000):
        cpu.write_u32(MMIO_STUB_BASE + page_offset, 0xA5A5_0000 | page_offset)
        assert cpu.read_u32(MMIO_STUB_BASE + page_offset) == (0xA5A5_0000 | page_offset)

    cpu.write_u32(BRAM_BASE + 0x20, 0xDEAD_BEEF)
    assert cpu.read_u32(BRAM_BASE + 0x20) == 0xDEAD_BEEF


def test_memory_region_bounds_and_qspi_xip_exec() -> None:
    """Verify region end words, unmapped boundary faults, QSPI XIP fetch, and loader bounds."""
    cpu = Oracle()
    r_qspi = 5
    for base, size in [
        (BOOT_ROM_BASE, BOOT_ROM_SIZE),
        (BRAM_BASE, BRAM_SIZE),
        (QSPI_BASE, QSPI_SIZE),
        (SDRAM_BASE, SDRAM_SIZE),
        (CLINT_BASE, CLINT_SIZE),
        (UART0_BASE, UART0_SIZE),
        (MMIO_STUB_BASE, MMIO_STUB_END - MMIO_STUB_BASE),
    ]:
        last_valid = base + size - INSN_SIZE_BYTES
        assert cpu.read_u32(last_valid) == 0

    # First byte past each disjoint block (CLINT -> UART0 -> MMIO_STUB are contiguous) faults
    for first_unmapped in [
        BOOT_ROM_BASE + BOOT_ROM_SIZE,
        BRAM_BASE + BRAM_SIZE,
        QSPI_BASE + QSPI_SIZE,
        SDRAM_BASE + SDRAM_SIZE,
        MMIO_STUB_END,
    ]:
        with pytest.raises(MemoryAccessFault):
            cpu.read_u32(first_unmapped)

    # Read and execute directly from the external QSPI XIP flash window at its last valid word
    qspi_last_word = QSPI_BASE + QSPI_SIZE - INSN_SIZE_BYTES
    cpu.reset(reset_pc=qspi_last_word)
    cpu.load_words(qspi_last_word, [asm.alu_i(AluFunct3.ADD_SUB, rd=r_qspi, rs1=0, imm=77)])
    assert cpu.step().trap_cause is None
    assert cpu.regs[r_qspi] == 77

    with pytest.raises(MemoryAccessFault):
        cpu.load_bytes(UNMAPPED_BUS_ADDR, b"\x00")
    with pytest.raises(MemoryAccessFault):
        cpu.load_words(UNMAPPED_BUS_ADDR, [0])


_TRAP_BASE_REG = 1
_TRAP_VAL_REG = 2


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(TrapCase(asm.load(LoadFunct3.LW, rd=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=0), BRAM_BASE + 1, TrapCause.LOAD_MISALIGNED, BRAM_BASE + 1), id="lw-misalign"),
        pytest.param(TrapCase(asm.load(LoadFunct3.LH, rd=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=1), BRAM_BASE, TrapCause.LOAD_MISALIGNED, BRAM_BASE + 1), id="lh-offset1-misalign"),
        pytest.param(TrapCase(asm.load(LoadFunct3.LW, rd=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=0), UNMAPPED_BUS_ADDR + 1, TrapCause.LOAD_MISALIGNED, UNMAPPED_BUS_ADDR + 1), id="lw-misalign-beats-unmapped"),
        pytest.param(TrapCase(asm.store(StoreFunct3.SH, rs2=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=1), BRAM_BASE, TrapCause.STORE_MISALIGNED, BRAM_BASE + 1), id="sh-offset1-misalign"),
        pytest.param(TrapCase(asm.store(StoreFunct3.SW, rs2=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=0), BRAM_BASE + 2, TrapCause.STORE_MISALIGNED, BRAM_BASE + 2), id="sw-misalign"),
        pytest.param(TrapCase(asm.store(StoreFunct3.SW, rs2=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=0), BOOT_ROM_BASE + 2, TrapCause.STORE_MISALIGNED, BOOT_ROM_BASE + 2), id="sw-misalign-beats-rom-ro"),
        pytest.param(TrapCase(asm.load(LoadFunct3.LW, rd=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=0), UNMAPPED_BUS_ADDR, TrapCause.LOAD_ACCESS_FAULT, UNMAPPED_BUS_ADDR), id="lw-unmapped"),
        pytest.param(TrapCase(asm.store(StoreFunct3.SW, rs2=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=0), BOOT_ROM_BASE, TrapCause.STORE_ACCESS_FAULT, BOOT_ROM_BASE), id="sw-rom-ro"),
        pytest.param(TrapCase(asm.store(StoreFunct3.SW, rs2=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=0), QSPI_BASE, TrapCause.STORE_ACCESS_FAULT, QSPI_BASE), id="sw-qspi-ro"),
        pytest.param(TrapCase(asm.store(StoreFunct3.SW, rs2=_TRAP_VAL_REG, rs1=_TRAP_BASE_REG, offset=0), UNMAPPED_BUS_ADDR, TrapCause.STORE_ACCESS_FAULT, UNMAPPED_BUS_ADDR), id="sw-unmapped"),
    ],
)
def test_load_store_alignment_and_ro_traps(case: TrapCase) -> None:
    """Verify alignment, read-only, unmapped, and combined priority traps preserve state and memory."""
    cpu = Oracle()
    assert_insn_trap(
        cpu,
        case.insn,
        case.expected_cause,
        regs={_TRAP_BASE_REG: case.base_val, _TRAP_VAL_REG: 0xCAFE_BABE},
        expected_mtval=case.mtval_override,
    )
    assert cpu.read_u32(BOOT_ROM_BASE) == case.insn
    assert cpu.read_u32(BRAM_BASE) == 0
    assert cpu.read_u32(QSPI_BASE) == 0


def test_sparse_memory_4kb_page_crossing() -> None:
    """Verify `SparseMemory` multi-byte reads across a 4 KB chunk boundary."""
    cpu = Oracle()
    r_ptr, r_lo, r_hi = 1, 5, 6
    cross_addr = BRAM_BASE + SparseMemory.PAGE_SIZE - 2
    cpu.load_bytes(cross_addr, b"\x11\x22\x33\x44")
    cpu.regs[r_ptr] = cross_addr
    cpu.load_words(
        BOOT_ROM_BASE,
        [
            asm.load(LoadFunct3.LHU, rd=r_lo, rs1=r_ptr, offset=0),
            asm.load(LoadFunct3.LHU, rd=r_hi, rs1=r_ptr, offset=2),
            INSN_EBREAK,
        ],
    )
    cpu.run()
    assert cpu.regs[r_lo] == 0x2211
    assert cpu.regs[r_hi] == 0x4433
    assert cpu.bus_read(cross_addr + 1, 2) == 0x3322


def test_clint_lo_hi_register_reads_and_writes() -> None:
    """Verify 32-bit CLINT `mtime`/`mtimecmp` reads/writes, tick advance, and unused offsets."""
    cpu = Oracle()
    r_0f, r_03, r_clint, r_mt_lo, r_mt_hi, r_cmp_lo, r_cmp_hi = 1, 2, 3, 18, 19, 20, 21
    cpu.regs[r_0f] = 0x0F
    cpu.regs[r_03] = 0x03
    cpu.regs[r_clint] = CLINT_BASE
    cpu.mtimecmp = 0x1122_3344_5566_7788
    # Store `ClintReg.MTIME_LO=0x0F`, store `ClintReg.MTIME_HI` ticks to 0x10, load ticks to 0x11
    prog = [
        asm.store(StoreFunct3.SW, rs2=r_0f, rs1=r_clint, offset=ClintReg.MTIME_LO),
        asm.store(StoreFunct3.SW, rs2=r_03, rs1=r_clint, offset=ClintReg.MTIME_HI),
        asm.load(LoadFunct3.LW, rd=r_mt_lo, rs1=r_clint, offset=ClintReg.MTIME_LO),
        asm.load(LoadFunct3.LW, rd=r_mt_hi, rs1=r_clint, offset=ClintReg.MTIME_HI),
        asm.load(LoadFunct3.LW, rd=r_cmp_lo, rs1=r_clint, offset=ClintReg.MTIMECMP_LO),
        asm.load(LoadFunct3.LW, rd=r_cmp_hi, rs1=r_clint, offset=ClintReg.MTIMECMP_HI),
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.regs[r_mt_lo] == 0x11
    assert cpu.regs[r_mt_hi] == 0x03
    assert cpu.regs[r_cmp_lo] == 0x5566_7788
    assert cpu.regs[r_cmp_hi] == 0x1122_3344

    # Unused CLINT offsets read 0 and silently ignore writes
    assert cpu.read_u32(CLINT_BASE + UNMAPPED_MMIO_OFFSET) == 0
    cpu.write_u32(CLINT_BASE + UNMAPPED_MMIO_OFFSET, 0x1234)
    assert cpu.read_u32(CLINT_BASE + UNMAPPED_MMIO_OFFSET) == 0


def test_uart0_console_tx_rx_queues_and_baud() -> None:
    """Verify UART0 TX/RX queues, `sw` mask, `lb` sign-extend, `lw` `x0` pop, status, and baud."""
    tx_seen: list[int] = []
    cpu = Oracle(uart_tx_callback=tx_seen.append)
    cpu.push_uart_rx(bytes([ord("O"), ord("K"), ord("Z"), 0x80, ord("Q")]))

    r_uart, r_h, r_i, r_sw_a, r_baud_set = 1, 2, 3, 4, 5
    r_baud_rd, r_stat_pre, r_rx1, r_rx2, r_rx3, r_rx_lb, r_tx_rd, r_stat_post = (
        8, 9, 10, 11, 12, 13, 14, 15
    )
    cpu.regs[r_uart] = UART0_BASE
    cpu.regs[r_h] = ord("H")
    cpu.regs[r_i] = ord("i")
    cpu.regs[r_sw_a] = 0xDEAD_0021
    cpu.regs[r_baud_set] = UART_BAUDDIV_2MBPS

    prog = [
        asm.store(StoreFunct3.SB, rs2=r_h, rs1=r_uart, offset=UartReg.TXDATA),
        asm.store(StoreFunct3.SB, rs2=r_i, rs1=r_uart, offset=UartReg.TXDATA),
        asm.store(StoreFunct3.SW, rs2=r_sw_a, rs1=r_uart, offset=UartReg.TXDATA),
        asm.store(StoreFunct3.SW, rs2=r_baud_set, rs1=r_uart, offset=UartReg.BAUDDIV),
        asm.load(LoadFunct3.LW, rd=r_baud_rd, rs1=r_uart, offset=UartReg.BAUDDIV),
        asm.store(StoreFunct3.SW, rs2=r_baud_set, rs1=r_uart, offset=UartReg.STATUS),
        asm.load(LoadFunct3.LW, rd=r_stat_pre, rs1=r_uart, offset=UartReg.STATUS),
        asm.load(LoadFunct3.LW, rd=r_rx1, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LW, rd=r_rx2, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LBU, rd=r_rx3, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LB, rd=r_rx_lb, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LW, rd=0, rs1=r_uart, offset=UartReg.RXDATA),
        asm.load(LoadFunct3.LW, rd=r_tx_rd, rs1=r_uart, offset=UartReg.TXDATA),
        asm.load(LoadFunct3.LW, rd=r_stat_post, rs1=r_uart, offset=UartReg.STATUS),
        INSN_EBREAK,
    ]
    cpu.load_words(BOOT_ROM_BASE, prog)
    cpu.run()

    assert cpu.read_uart_tx(clear=True) == b"Hi!"
    assert cpu.read_uart_tx() == b""
    assert bytes(tx_seen) == b"Hi!"
    assert cpu.regs[r_baud_rd] == UART_BAUDDIV_2MBPS
    assert (cpu.regs[r_stat_pre] & UartStatus.RX_VALID) == UartStatus.RX_VALID
    assert (cpu.regs[r_stat_pre] & UartStatus.TX_READY) == UartStatus.TX_READY
    assert (cpu.regs[r_stat_pre] & UartStatus.TX_EMPTY) == UartStatus.TX_EMPTY
    assert cpu.regs[r_rx1] == ord("O")
    assert cpu.regs[r_rx2] == ord("K")
    assert cpu.regs[r_rx3] == ord("Z")
    assert cpu.regs[r_rx_lb] == u32(-128)
    assert cpu.regs[0] == 0
    assert cpu.regs[r_tx_rd] == 0
    assert (cpu.regs[r_stat_post] & UartStatus.RX_VALID) == 0


def test_uart0_reset_unmapped_offsets_and_no_callback() -> None:
    """Verify UART0 baud clamping, unmapped register reads/writes, `reset()`, and no-callback mode."""
    cpu = Oracle()
    cpu.write_u32(UART0_BASE + UartReg.BAUDDIV, 0)
    assert cpu.read_u32(UART0_BASE + UartReg.BAUDDIV) == 1
    assert cpu.read_u32(UART0_BASE + UNMAPPED_MMIO_OFFSET) == 0
    cpu.write_u32(UART0_BASE + UNMAPPED_MMIO_OFFSET, 0x1234)
    assert cpu.read_u32(UART0_BASE + UNMAPPED_MMIO_OFFSET) == 0
    assert cpu.read_u32(UART0_BASE + UartReg.RXDATA) == 0

    cpu.write_u32(UART0_BASE + UartReg.TXDATA, ord("X"))
    cpu.push_uart_rx("Y")
    cpu.mtime = 50
    cpu.mtimecmp = 10
    assert cpu.clint.timer_irq_pending()
    cpu.reset()
    assert cpu.read_uart_tx() == b""
    assert (cpu.read_u32(UART0_BASE + UartReg.STATUS) & UartStatus.RX_VALID) == 0
    assert cpu.read_u32(UART0_BASE + UartReg.BAUDDIV) == SYS_CLK_HZ // UART_DEFAULT_BAUD
    assert cpu.mtime == 0
    assert cpu.mtimecmp == UINT64_MAX
    assert not cpu.clint.timer_irq_pending()

    no_cb_cpu = Oracle()
    no_cb_cpu.write_u32(UART0_BASE + UartReg.TXDATA, ord("!"))
    assert no_cb_cpu.read_uart_tx() == b"!"


def test_bus_invalid_widths_and_sparse_region_faults() -> None:
    """Verify host `bus_read`/`bus_write` and `SparseMemory` reject bad widths or addresses."""
    cpu = Oracle()
    for bad_addr, width in [
        (CLINT_BASE + 1, 4),
        (CLINT_BASE, 1),
        (UART0_BASE + 1, 1),
        (UART0_BASE, 2),
        (UART0_BASE + UartReg.STATUS, 1),
        (UART0_BASE + UartReg.BAUDDIV, 1),
        (BRAM_BASE, 3),
    ]:
        with pytest.raises(MemoryAccessFault):
            cpu.bus_read(bad_addr, width)
        with pytest.raises(MemoryAccessFault):
            cpu.bus_write(bad_addr, width, 0)

    with pytest.raises(MemoryAccessFault):
        cpu.bram.read_bytes(UNMAPPED_BUS_ADDR, 1)
    with pytest.raises(MemoryAccessFault):
        cpu.bram.write_bytes(UNMAPPED_BUS_ADDR, 1, 0)
    with pytest.raises(MemoryAccessFault):
        cpu.clint.read_bytes(UNMAPPED_BUS_ADDR, 4)
    with pytest.raises(MemoryAccessFault):
        cpu.clint.write_bytes(UNMAPPED_BUS_ADDR, 4, 0)
    with pytest.raises(MemoryAccessFault):
        cpu.uart0.read_bytes(UNMAPPED_BUS_ADDR, 1)
    with pytest.raises(MemoryAccessFault):
        cpu.uart0.write_bytes(UNMAPPED_BUS_ADDR, 1, 0)


def test_cpu_mmio_width_traps_and_non_executable_fetches() -> None:
    """Verify CPU traps on bad CLINT/UART0 widths and refuses non-executable instruction fetches."""
    cpu = Oracle()
    r_ptr, r_dst = 1, 2
    bad_mmio_cases = (
        TrapCase(asm.load(LoadFunct3.LB, rd=r_dst, rs1=r_ptr, offset=0), CLINT_BASE, TrapCause.LOAD_ACCESS_FAULT, CLINT_BASE),
        TrapCase(asm.load(LoadFunct3.LH, rd=r_dst, rs1=r_ptr, offset=0), UART0_BASE, TrapCause.LOAD_ACCESS_FAULT, UART0_BASE),
        TrapCase(
            asm.store(StoreFunct3.SB, rs2=0, rs1=r_ptr, offset=UartReg.STATUS),
            UART0_BASE,
            TrapCause.STORE_ACCESS_FAULT,
            UART0_BASE + UartReg.STATUS,
        ),
        TrapCase(
            asm.store(StoreFunct3.SB, rs2=0, rs1=r_ptr, offset=UartReg.BAUDDIV),
            UART0_BASE,
            TrapCause.STORE_ACCESS_FAULT,
            UART0_BASE + UartReg.BAUDDIV,
        ),
    )
    for case in bad_mmio_cases:
        assert_insn_trap(
            cpu,
            case.insn,
            case.expected_cause,
            regs={r_ptr: case.base_val},
            expected_mtval=case.mtval_override,
        )
    assert cpu.read_u32(UART0_BASE + UartReg.BAUDDIV) == SYS_CLK_HZ // UART_DEFAULT_BAUD

    # Fetching from `UartReg.RXDATA` must trap WITHOUT popping queued RX FIFO
    cpu.reset(reset_pc=UART0_BASE + UartReg.RXDATA)
    cpu.push_uart_rx("A")
    assert cpu.step().trap_cause == TrapCause.INSN_ACCESS_FAULT
    assert cpu.read_u32(UART0_BASE + UartReg.RXDATA) == ord("A")

    for non_exec_pc in (CLINT_BASE, MMIO_STUB_BASE, UNMAPPED_BUS_ADDR):
        cpu.reset(reset_pc=non_exec_pc)
        assert cpu.step().trap_cause == TrapCause.INSN_ACCESS_FAULT
