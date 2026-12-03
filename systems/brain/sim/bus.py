"""SoC memory map, bus protocol, sparse RAM/ROM storage, and MMIO peripherals.

Purpose:
  Model the 4 GB byte-addressed `brain` System-on-Chip bus: read-only Boot ROM
  and QSPI Execute-in-Place (XIP) flash, read/write BRAM and SDRAM via lazy 4 KB
  `SparseMemory` pages, the 64-bit `Clint` timer/alarm, the `Uart0` serial
  console, and the reserved spine MMIO stub pages.

Usage:
  from bus import SystemBus, BOOT_ROM_BASE
  bus = SystemBus()
  bus.load_words(BOOT_ROM_BASE, [0x0000_0013])
  word = bus.read(BOOT_ROM_BASE, 4)

Invariants:
  - Instruction fetches restrict execution to memory regions (`rom`, `bram`,
    `qspi`, `sdram`) so MMIO control registers never execute as code.
  - Host loaders (`load_bytes` / `load_words`) bypass read-only ROM/QSPI rules;
    CPU bus writes to ROM/QSPI raise `MemoryAccessFault`.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable
from enum import IntEnum, IntFlag
from typing import Protocol

from isa import (
    BITS_PER_BYTE,
    BYTE_MASK,
    INSN_SIZE_BYTES,
    UINT64_MAX,
    VALID_BUS_WIDTHS,
    WORD_ALIGN_LOW_BITS,
    WORD_BYTES,
    Counter64,
    u32,
)

# ---------------------------------------------------------------------------
# System Clock, Address Map & Peripheral Register Definitions
# ---------------------------------------------------------------------------
SYS_CLK_HZ = 50_000_000       # 50 MHz FPGA fabric clock
UART_DEFAULT_BAUD = 115_200   # Default serial bit rate (50e6 // 115200 = 434 ticks/bit)

BOOT_ROM_BASE = 0x0000_0000   # Immutable on-chip startup memory (16 KB)
BOOT_ROM_SIZE = 0x0000_4000

BRAM_BASE = 0x1000_0000       # Single-cycle on-chip FPGA Block RAM (64 KB)
BRAM_SIZE = 0x0001_0000

QSPI_BASE = 0x2000_0000       # External Execute-in-Place (XIP) flash window (16 MB)
QSPI_SIZE = 0x0100_0000

SDRAM_BASE = 0x4000_0000      # External main Synchronous DRAM (32 MB)
SDRAM_SIZE = 0x0200_0000

CLINT_BASE = 0x8000_0000      # Core-Local Interruptor 64-bit timer & alarm (64 KB)
CLINT_SIZE = 0x0001_0000

UART0_BASE = 0x8001_0000      # UART0 serial debug console (64 KB)
UART0_SIZE = 0x0001_0000

# Five reserved 64 KB MMIO pages (SPI0, CAN0, CAN1, SYNC, GPIO) backed by stub scratch RAM
MMIO_STUB_BASE = 0x8002_0000
MMIO_STUB_END = 0x8007_0000


class ClintReg(IntEnum):
    """32-bit byte offsets inside the `Clint` 64-bit timer register window."""

    MTIME_LO = 0x00           # Bits 31..0 of 64-bit monotonic timer tick counter
    MTIME_HI = 0x04           # Bits 63..32 of 64-bit monotonic timer tick counter
    MTIMECMP_LO = 0x08        # Bits 31..0 of 64-bit alarm threshold
    MTIMECMP_HI = 0x0C        # Bits 63..32 of 64-bit alarm threshold


class UartReg(IntEnum):
    """32-bit byte offsets inside the `Uart0` serial console register window."""

    TXDATA = 0x00             # Write low byte to TX buffer + callback; reads return 0
    RXDATA = 0x04             # Read pops 1 byte from RX FIFO (returns 0 when empty)
    STATUS = 0x08             # Read-only status flags (4-byte aligned writes silently ignored)
    BAUDDIV = 0x0C            # Clock cycles per serial bit (clamped >= 1 on write)


class UartStatus(IntFlag):
    """Bit flags returned by reading `UartReg.STATUS`."""

    TX_READY = 1 << 0
    TX_EMPTY = 1 << 1
    RX_VALID = 1 << 2


# ---------------------------------------------------------------------------
# Bus Faults, Device Protocol & Memory / MMIO Implementations
# ---------------------------------------------------------------------------
class MemoryAccessFault(Exception):
    """Raised internally when a bus access targets an unmapped, misaligned, or read-only region."""


class BusDevice(Protocol):
    """Structural interface satisfied by every memory region and MMIO peripheral on `SystemBus`."""

    def contains(self, addr: int, width: int) -> bool:
        """Return True if `[addr, addr + width)` lies within this device's address window."""
        ...

    def read_bytes(self, addr: int, width: int) -> int:
        """Read `width` little-endian bytes from `addr`, or raise `MemoryAccessFault`."""
        ...

    def write_bytes(self, addr: int, width: int, val: int) -> None:
        """Write `width` little-endian bytes of `val` to `addr`, or raise `MemoryAccessFault`."""
        ...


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
        # Byte-by-byte loop handles multi-byte accesses crossing 4 KB chunk boundaries cleanly.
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


class Clint(AddressWindow):
    """Core-Local Interruptor (CLINT) exposing 64-bit `mtime` and `mtimecmp` over 32-bit bus."""

    def __init__(self, base: int = CLINT_BASE, size: int = CLINT_SIZE) -> None:
        """Initialize CLINT register window and power-on timer state."""
        super().__init__(base, size)
        self._mtime = Counter64(0)
        self._mtimecmp = Counter64(UINT64_MAX)

    @property
    def mtime(self) -> int:
        """Return the current 64-bit CLINT `mtime` tick counter."""
        return self._mtime.value

    @mtime.setter
    def mtime(self, val: int) -> None:
        """Set the 64-bit CLINT `mtime` tick counter (masked to 64 bits)."""
        self._mtime.reset(val)

    @property
    def mtimecmp(self) -> int:
        """Return the current 64-bit CLINT `mtimecmp` alarm threshold."""
        return self._mtimecmp.value

    @mtimecmp.setter
    def mtimecmp(self, val: int) -> None:
        """Set the 64-bit CLINT `mtimecmp` alarm threshold (masked to 64 bits)."""
        self._mtimecmp.reset(val)

    def reset(self) -> None:
        """Reset `mtime` to 0 and `mtimecmp` to `UINT64_MAX` (avoids spurious boot IRQ)."""
        self._mtime.reset(0)
        self._mtimecmp.reset(UINT64_MAX)

    def tick(self) -> None:
        """Advance the free-running 64-bit `mtime` counter by one step (mod 2^64)."""
        self._mtime.tick()

    def timer_irq_pending(self) -> bool:
        """Return True while the live CLINT timer alarm condition (`mtime >= mtimecmp`) holds."""
        return self._mtime.value >= self._mtimecmp.value

    def _offset(self, addr: int, width: int) -> int:
        """Validate 32-bit aligned access inside CLINT and return its register byte offset."""
        # Hardware CLINT timer registers expose only full 32-bit aligned reads and writes.
        if not self.contains(addr, width) or width != WORD_BYTES or (addr & WORD_ALIGN_LOW_BITS) != 0:
            raise MemoryAccessFault(f"CLINT requires 32-bit aligned access at 0x{addr:08x}")
        return addr - self.base

    def _resolve_half(self, offset: int) -> tuple[Counter64, bool] | None:
        """Map a register byte offset to `(Counter64, hi_word)` or None for unused offsets."""
        if offset == ClintReg.MTIME_LO:
            return self._mtime, False
        if offset == ClintReg.MTIME_HI:
            return self._mtime, True
        if offset == ClintReg.MTIMECMP_LO:
            return self._mtimecmp, False
        if offset == ClintReg.MTIMECMP_HI:
            return self._mtimecmp, True
        return None

    def read_bytes(self, addr: int, width: int) -> int:
        """Read one 32-bit CLINT register (unused offsets inside the 64 KB window read 0)."""
        target = self._resolve_half(self._offset(addr, width))
        if target is None:
            return 0
        counter, hi = target
        return counter.read_half(hi=hi)

    def write_bytes(self, addr: int, width: int, val: int) -> None:
        """Read-modify-write the low or high 32-bit half of `mtime` or `mtimecmp`."""
        target = self._resolve_half(self._offset(addr, width))
        if target is not None:
            # 32-bit CPU bus writes half a 64-bit counter at once, preserving the untouched half.
            counter, hi = target
            counter.write_half(val, hi=hi)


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
            or width not in (1, WORD_BYTES)
        ):
            raise MemoryAccessFault(f"UART misaligned/unsupported access at 0x{addr:08x}")
        off = addr - self.base
        # Data registers allow 1- or 4-byte aligned accesses; control registers require 4 bytes.
        if width == 1 and off in (UartReg.STATUS, UartReg.BAUDDIV):
            raise MemoryAccessFault(f"UART control register requires 32-bit access at 0x{addr:08x}")
        return off

    def read_bytes(self, addr: int, width: int) -> int:
        """Read `UartReg.RXDATA`, `UartReg.STATUS`, or `UartReg.BAUDDIV` (`TXDATA` reads 0)."""
        offset = self._offset(addr, width)
        if offset == UartReg.RXDATA:
            return self.rx_fifo.popleft() if self.rx_fifo else 0  # Destructive FIFO pop
        if offset == UartReg.STATUS:
            rx_flag = UartStatus.RX_VALID if self.rx_fifo else 0
            return int(UartStatus.TX_READY | UartStatus.TX_EMPTY | rx_flag)
        if offset == UartReg.BAUDDIV:
            return self.bauddiv
        return 0

    def write_bytes(self, addr: int, width: int, val: int) -> None:
        """Write `UartReg.TXDATA` or `UartReg.BAUDDIV` (read-only `STATUS` ignores writes)."""
        offset = self._offset(addr, width)
        if offset == UartReg.TXDATA:
            byte = val & BYTE_MASK
            self.tx_buf.append(byte)
            if self.tx_callback is not None:
                self.tx_callback(byte)
        elif offset == UartReg.BAUDDIV:
            self.bauddiv = max(1, u32(val))  # Clamp >= 1 to prevent hardware divide-by-zero


class SystemBus:
    """Address-decoded 4 GB SoC interconnect uniting memory regions and MMIO peripherals."""

    def __init__(self, uart_tx_callback: Callable[[int], None] | None = None) -> None:
        """Instantiate ROM, BRAM, QSPI, SDRAM, CLINT, UART0, and stub MMIO windows."""
        self.rom = SparseMemory(BOOT_ROM_BASE, BOOT_ROM_SIZE, writable=False)
        self.bram = SparseMemory(BRAM_BASE, BRAM_SIZE, writable=True)
        self.qspi = SparseMemory(QSPI_BASE, QSPI_SIZE, writable=False)
        self.sdram = SparseMemory(SDRAM_BASE, SDRAM_SIZE, writable=True)
        self.clint = Clint()
        self.uart0 = Uart0(tx_callback=uart_tx_callback)
        self.mmio_stub = SparseMemory(MMIO_STUB_BASE, MMIO_STUB_END - MMIO_STUB_BASE, writable=True)

        # Keep MMIO devices outside _mem_regions so loaders and instruction fetches stay in memory.
        self._mem_regions: tuple[SparseMemory, ...] = (self.rom, self.bram, self.qspi, self.sdram)
        self._devices: tuple[BusDevice, ...] = (
            *self._mem_regions,
            self.clint,
            self.uart0,
            self.mmio_stub,
        )

    def reset_peripherals(self) -> None:
        """Reset CLINT and UART0 state while preserving loaded ROM/Flash/RAM contents."""
        self.clint.reset()
        self.uart0.reset()

    def find_mem_region(self, addr: int, width: int) -> SparseMemory | None:
        """Return the executable backing `SparseMemory` covering `[addr, addr + width)`, or None."""
        for region in self._mem_regions:
            if region.contains(addr, width):
                return region
        return None

    def fetch_word(self, pc: int) -> int | None:
        """Fetch an aligned 32-bit instruction word from executable memory, or None if unmapped."""
        region = self.find_mem_region(pc, INSN_SIZE_BYTES)
        if region is None:
            return None
        return region.read_bytes(pc, INSN_SIZE_BYTES)

    def _load_chunks(self, addr: int, values: Iterable[int], width: int, kind: str) -> None:
        """Write 1-byte or 4-byte `values` sequentially into mapped memory, bypassing RO."""
        for idx, raw in enumerate(values):
            cur = u32(addr + idx * width)
            region = self.find_mem_region(cur, width)
            if region is None:
                raise MemoryAccessFault(f"Cannot load {kind} to unmapped address 0x{cur:08x}")
            region.write_bytes(cur, width, u32(raw), bypass_ro=True)

    def load_bytes(self, addr: int, data: bytes | bytearray) -> None:
        """Load raw bytes into any mapped memory region, bypassing read-only protection."""
        self._load_chunks(addr, data, 1, "byte")

    def load_words(self, addr: int, words: list[int] | tuple[int, ...]) -> None:
        """Load 32-bit little-endian instruction or data words into any mapped memory region."""
        self._load_chunks(addr, words, WORD_BYTES, "word")

    def _resolve_device(self, addr: int, width: int, op: str) -> tuple[BusDevice, int]:
        """Validate bus width, wrap `addr`, and return `(device, addr_u32)` or fault."""
        if width not in VALID_BUS_WIDTHS:
            raise MemoryAccessFault(f"Unsupported {op} width {width} at 0x{addr:08x}")
        addr_u = u32(addr)
        for dev in self._devices:
            if dev.contains(addr_u, width):
                return dev, addr_u
        raise MemoryAccessFault(f"Bus {op} access fault at 0x{addr_u:08x}")

    def read(self, addr: int, width: int) -> int:
        """Perform a CPU bus read of `width` bytes across memory regions and MMIO devices."""
        dev, addr_u = self._resolve_device(addr, width, "read")
        return dev.read_bytes(addr_u, width)

    def write(self, addr: int, width: int, val: int) -> None:
        """Perform a CPU bus write of `width` bytes across memory regions and MMIO devices."""
        dev, addr_u = self._resolve_device(addr, width, "write")
        dev.write_bytes(addr_u, width, val)
