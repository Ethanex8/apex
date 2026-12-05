# Chapter 1 Instruction Set Architecture
<!-- chapter-template: v1 -->

Every 20 ms, the balancing quadruped samples twelve joint encoders, evaluates a 24,064-weight neural controller, and dispatches motor torque commands—all encoded as 32-bit binary words executed by `brain`.
Before wiring a single hardware adder or pipeline stage, we lock down every instruction, address region, trap priority, and custom neural extension in a Python golden reference model inside [`oracle.py`](../sim/oracle.py) and test it in [`test_oracle.py`](../tb/test_oracle.py).

::: tip Prerequisites & Canonical Reading
This chapter assumes familiarity with binary/hexadecimal representation, two's-complement arithmetic, bit shifts, and basic RISC-V assembly.
For a refresher on those foundations, see Harris & Harris, *Digital Design and Computer Architecture (RISC-V Edition)*, Ch. 1.4 and Ch. 6, the official RISC-V Unprivileged and Privileged Specifications, and the [Canonical Reading List](/reading-list).
Target FPGA silicon constraints live in [Appendix A](../reference/gw2a_fpga_platform.md), and full opcode, ABI, CSR, and MMIO lookup tables live in [Appendix B](../reference/rv32_reference.md).
:::

## 1. Golden Oracle and Lockstep Contract

Hardware verification collapses into guesswork if a team checks millions of branches, timers, and interrupts by hand.
Processor engineers therefore build a sequential software **golden reference model**, or **oracle**, that defines the exact architectural transition $S_{t+1} = \texttt{step}(S_t)$ before writing hardware gates.

### Running a Live Array-Sum Loop

Consider how `brain` sums three signed 32-bit sensor readings (`[10, -3, 7]`) stored sequentially in on-chip memory starting at byte address `0x1000_0000`.
Thirty-two 32-bit registers (`x0`–`x31`, with `x0` permanently hardwired to `0`) hold loop operands, while each assembly instruction lists destination `rd` first and sources `rs1`/`rs2` or immediate `imm` after:

```asm
loop:                       # Byte offset 0x00 (base x11 = 0x1000_0000, count x12 = 3, sum x10 = 0)
    lw   x13, 0(x11)        # 0x00: load 32-bit sample from memory address x11 + 0 into x13
    add  x10, x10, x13      # 0x04: accumulate sample x13 into running sum x10
    addi x11, x11, 4        # 0x08: advance byte pointer x11 to the next 4-byte word
    addi x12, x12, -1       # 0x0C: decrement remaining loop count x12 by 1
    bne  x12, x0, -16       # 0x10: jump back 16 bytes while count x12 != hardwired zero (x0)
```

At every step, the processor fetches the 32-bit word addressed by the **Program Counter** (**PC**), decodes register selectors and constants, executes the operation, commits any write, and updates `PC`.
Because consecutive 32-bit words span 4 bytes each, straight-line execution adds `+4` to `PC`, while the taken backward branch at `0x10` reloads `PC` to `0x00`.

Step through the first pass of this five-instruction loop to inspect `PC`, instruction decode, register writebacks, and 32-bit data-memory loads:

<CpuLoopDiagram />

### Architectural Boundary and Lockstep Verification

The contract separating compiled binaries from physical FPGA wiring is the **Instruction Set Architecture** (**ISA**).
An ISA exposes only what machine code observes between retired instructions, hiding internal cycle counts such as whether hardware division takes 1 or 32 clocks:
1. **Architectural State**: Registers `x0`–`x31`, current `PC`, 17 Machine-mode CSRs, custom accumulator `mac_acc`, memory bytes, and peripheral device registers.
2. **Atomic Step Outcomes**: From any state $S_t$, [`Oracle.step()`](../sim/oracle.py#L761-L801) commits either a **normal retirement** (advancing `PC` with at most one register write and one memory write) or a **precise trap** (aborting partial writes and jumping to the trap handler).

When our SystemVerilog processor later compiles into native C++ via Verilator, the test harness runs compiled RISC-V binaries through hardware and [`oracle.py`](../sim/oracle.py) side by side, halting on the first diverging step:

```mermaid
flowchart TD
    PROG["Compiled Program<br/>32-Bit Instructions"]
    PROG --> ORACLE["Python Oracle<br/>Oracle.step()"]
    PROG --> HW["SystemVerilog CPU<br/>Verilator Sim"]
    ORACLE -->|"Expected State"| CMP{"Lockstep Match?"}
    HW -->|"Hardware State"| CMP
    CMP -->|"Differs"| BUG["Halt on Failing Step"]
    CMP -->|"Matches"| PASS["Equivalence Verified"]
```

**Takeaway**: `oracle.py` locks down every programmer-visible state transition $S_{t+1} = \texttt{step}(S_t)$ independently of microarchitectural timing so later RTL bugs surface on the exact diverging instruction.

## 2. Encoding and Python-vs.-Hardware Traps

Implementing a 32-bit hardware ISA inside arbitrary-precision Python exposes subtle semantic mismatches that silently corrupt reference models if left unchecked.
Pinning down `x0` protection, stationary bitfields, and four concrete Python-vs.-hardware traps prevents false mismatches during RTL lockstep.

### Hardwired Zero, ABI Roles, and Stationary Bitfields

Core integer state inside `Oracle` holds `PC` plus 32 registers addressed by 5-bit selectors `rs1`, `rs2`, and `rd`.
By ISA contract, reading `x0` always returns `0` and any write targeting `rd == 0` is discarded inside [`Oracle._set_reg`](../sim/oracle.py#L585-L591):

<!-- book-sync: Oracle._set_reg -->
<<< @/systems/brain/sim/oracle.py#L585-L591

The standard RISC-V **Application Binary Interface** (**ABI**) maps calling roles across `x0`–`x31`: `zero` (`x0`), `ra` (`x1`), downward-growing `sp` (`x2`), caller-saved `a0`–`a7`/`t0`–`t6`, and callee-saved `s0`–`s11` ([Appendix B](../reference/rv32_reference.md#abi-register-map-x0x31)).

Our core implements **RV32I** (base integer), **RV32M** (multiply/divide), **Zicsr** (system registers), and custom **Xapex** (dual-lane neural MAC; **non-standard**) across six fixed 32-bit formats:

| Format | Software Role | Register & Selector Columns | Signed Reach & Mapping Across `Bits 31..0` |
| :---: | :--- | :--- | :--- |
| **R-Type** | Register math, RV32M, Xapex (`rs1`, `rs2` $\to$ `rd`) | `funct7` (31..25), `rs2` (24..20), `rs1` (19..15), `funct3` (14..12), `rd` (11..7) | No embedded constant |
| **I-Type** | Immediate math, loads, indirect jump `jalr` (`rs1 + imm`) | `rs1` (19..15), `funct3` (14..12), `rd` (11..7) | 12-bit signed ($[-2^{11}, 2^{11}-1]$): `11..0 -> 31..20` |
| **S-Type** | Stores (`rs2` $\to$ `mem[rs1 + imm]`) | `rs2` (24..20), `rs1` (19..15), `funct3` (14..12) | 12-bit signed ($[-2^{11}, 2^{11}-1]$): `11..5 -> 31..25`, `4..0 -> 11..7` |
| **B-Type** | Conditional branches (`PC + offset`) | `rs2` (24..20), `rs1` (19..15), `funct3` (14..12) | 13-bit even ($[-2^{12}, 2^{12}-2]$): `12 -> 31`, `10..5 -> 30..25`, `4..1 -> 11..8`, `11 -> 7` |
| **U-Type** | Upper 20-bit immediate (`payload << 12`) | `rd` (11..7) | Upper slice: `31..12 -> 31..12` |
| **J-Type** | Direct jump (`PC + offset`, saves `PC + 4`) | `rd` (11..7) | 21-bit even ($[-2^{20}, 2^{20}-2]$): `20 -> 31`, `10..1 -> 30..21`, `11 -> 20`, `19..12 -> 19..12` |

Pinning `rs1`, `rs2`, `rd`, and the immediate sign wire (`Bit 31` of `insn`) in fixed bit columns lets hardware read the register file in parallel with opcode decoding.
Omitting implicit offset `Bit 0 = 0` on B-type and J-type doubles branch and jump reach across even-aligned instructions.

Inspect how pinned register columns (`rd`, `rs1`, `rs2`), Bit 31's sign wire (`S`), relocated Bit 11 (`11`), and offset slices align across all six formats:

<RiscvFormatMatrix />

Inside [`DecodedInsn.decode()`](../sim/isa.py#L601-L624 "anchor: DecodedInsn.decode"), [`BitField.extract()`](../sim/isa.py#L170-L172) slices every standard field uniformly ahead of [`decode_imm()`](../sim/isa.py#L562-L565):

<!-- book-sync: DecodedInsn.decode['opcode = FIELD_OPCODE.extract'..'funct7 = FIELD_FUNCT7.extract'] -->
<<< @/systems/brain/sim/isa.py#L604-L609

### Four Python-vs.-Hardware Oracle Traps

Four semantic differences separate Python integers from 32-bit RISC-V silicon, and [`isa.py`](../sim/isa.py) plus [`oracle.py`](../sim/oracle.py) guard each one explicitly:

1. **Unbounded Python Integers vs. 32-Bit Wrapping and Sign Extension**: Python never wraps past Bit 31 (`~0b1011` yields `-12`, and `0xFFFF_FFFF + 1` yields `0x1_0000_0000`).
   Every unsigned wire write therefore passes through [`u32`](../sim/isa.py#L64-L66) (`val & MASK32`), while [`sign_extend`](../sim/isa.py#L69-L76) and [`s32`](../sim/isa.py#L79-L81) recover signed $k$-bit values via `(v ^ s) - s` with $s = 2^{k-1}$:

<!-- book-sync: u32 -->
<<< @/systems/brain/sim/isa.py#L64-L66

<!-- book-sync: sign_extend..s32 -->
<<< @/systems/brain/sim/isa.py#L69-L81

   Testing $k = 12$ ($s = \texttt{0x800} = 2{,}048$) maps `0x005` to `(0x005 ^ 0x800) - 2048 = +5` and `0xFFB` to `(0xFFB ^ 0x800) - 2048 = -5`.

2. **The `+0x800` Bias in 32-Bit `lui` + `addi` Constant Splitting**: No single 32-bit instruction holds a full 32-bit literal, so assemblers split constant $X$ across `lui` (upper 20 bits) and `addi` (low 12 bits `lo12 = X & 0xFFF`).
   Because `addi` sign-extends `lo12`, any `lo12` with `Bit 11 == 1` (`0x800`–`0xFFF`) subtracts `0x1000`, making a naive upper slice undershoot by `0x1000`.
   Computing biased `hi_lui = u32(X + 0x800) >> 12` adds `+1` to Bit 12 if and only if `Bit 11 == 1` (leaving `0x1234_5123` at `0x1234_5000 + 291`, while bumping `0x1234_5ABC` to `0x1234_6000 - 1348`):

$$\texttt{hi\_lui} \cdot 2^{12} + S_{12}(\text{lo}_{12}) \equiv (\text{hi}_{20} + b_{11}) \cdot 2^{12} + \left(U_{12}(\text{lo}_{12}) - b_{11} \cdot 2^{12}\right) = X \pmod{2^{32}}$$

   Any bias smaller than `0x800` fails to carry on `0x0000_1800`, while `0x801` spuriously carries on `0x0000_07FF`, making `+0x800` unique (including wrapping `0xFFFF_F800` cleanly to `hi_lui = 0`).

3. **Sign-Sensitive vs. Sign-Agnostic Operations and `sltiu` Sign Extension**: Because unsigned $U_{32}(b)$ and signed $S_{32}(b)$ share the same residue modulo $2^{32}$, `add`/`addi`, `sub`, `sll`/`slli`, equality, and low-word `mul` produce identical bits under both readings.
   Operations that inspect high bits or sign weights—`srl` vs. `sra` (zero-fill vs. sign-fill), `slt` vs. `sltu`, and `mulh`/`mulhsu`/`mulhu` (Bits 63..32 of $S \times S$, $S \times U$, $U \times U$)—diverge and select signed views explicitly.
   One common RISC-V gotcha: `sltiu rd, rs1, -1` still sign-extends its 12-bit literal `0xFFF` to `0xFFFF_FFFF` *before* comparing unsigned values, making `sltiu rd, rs1, 1` (`seqz`) test `rs1 == 0` while `sltiu rd, rs1, -1` tests `rs1 < UINT32_MAX`.
   Shift instructions (`sll*`, `srl*`, `sra*`) mask 5-bit `shamt = op2_u & 0x1F`, and `funct7` distinguishes `sub`/`sra` (`0x20`) and RV32M (`0x01`) from base ops (`0x00`; full table in [Appendix B](../reference/rv32_reference.md#primary-7-bit-opcode-partition)).

4. **Python Floor Division vs. RISC-V Truncating Division and Non-Trapping Corners**: Python's `//` and `%` round toward $-\infty$, whereas RISC-V `div`/`rem` truncate toward zero so the remainder matches the dividend's sign.
   On `-7 / 3`, hardware returns quotient `-2` and remainder `-1`, whereas Python yields `-3` and `+2`.
   Moreover, RV32M never traps on division: divide-by-zero writes `0xFFFF_FFFF` (`-1` for `div`, `UINT32_MAX` for `divu`) and returns the dividend in `rem`/`remu`, preserving $q \cdot 0 + a = a$ across hard real-time loops.
   Similarly, `INT32_MIN / -1` wraps to `INT32_MIN` (`0x8000_0000`) with remainder `0` ([Appendix B](../reference/rv32_reference.md#rv32m-multiply-and-divide-corner-semantics)).
   Inside [`isa.py`](../sim/isa.py) and [`oracle.py`](../sim/oracle.py), [`trunc_div_s32`](../sim/isa.py#L98-L106) and [`_MULDIV_OPS`](../sim/oracle.py#L333-L344) enforce all four division/remainder operations and their corner cases, verified by [`test_rv32m_division_truncation_overflow_and_div_by_zero`](../tb/test_oracle.py#L237-L290):

<!-- book-sync: trunc_div_s32 -->
<<< @/systems/brain/sim/isa.py#L98-L106

<!-- book-sync: _MULDIV_OPS['MulDivFunct3.DIV:'..'MulDivFunct3.REMU:'] -->
<<< @/systems/brain/sim/oracle.py#L338-L343

**Takeaway**: Explicit `u32`/`s32` wrapping, `+0x800` upper-immediate bias, sign-extended `sltiu` immediates, and truncating non-trapping division keep `oracle.py` bit-identical to RV32IM silicon.

## 3. Memory Map, Alignment, and MMIO Devices

Programs store firmware, stacks, neural weights, and peripheral control registers across one unified 4 GB byte-addressed **System-on-Chip** (**SoC**) bus accessed by ordinary loads and stores.

### Prefix-Decoded Address Regions

Every bus transfer moves 1 byte (`lb`/`lbu`/`sb`), 2 bytes (`lh`/`lhu`/`sh`), or 4 bytes (`lw`/`sw`) around `rs1 + imm12` ($\pm 2\text{ KB}$ reach; `lb`/`lh` sign-extend, `lbu`/`lhu` zero-extend).
On-chip memory pairs 16 KB startup Boot ROM with 64 KB single-cycle internal BRAM mapped onto the GW2A's hardened BSRAM blocks ([Appendix A](../reference/gw2a_fpga_platform.md#whole-chip-floorplan-and-compilation-flow)), while external buses attach 16 MB QSPI Flash and 32 MB SDRAM.
Through **Memory-Mapped Input/Output** (**MMIO**), ordinary `lw` and `sw` instructions access the **Core-Local Interruptor** (**CLINT**) timer and `UART0` serial console.
Five reserved 64 KB peripheral stubs (`0x8002_0000`–`0x8006_FFFF`) hold read/write scratch space until Part II attaches IMU SPI, dual CAN-FD, and stereo-sync hardware.

Aligning every $2^K$-byte region to base $B = m \cdot 2^K$ lets bus hardware decode address hits with a zero-subtractor upper prefix comparison `(addr >> K) == (B >> K)`—for example, every BRAM address in `0x1000_0000`–`0x1000_FFFF` matches `addr >> 16 == 0x1000`.
Inspect each region's base prefix, capacity, and fault gaps across the 4 GB bus (full register offsets in [Appendix B](../reference/rv32_reference.md#soc-memory-map-and-peripheral-registers)):

<MemoryMapDiagram />

### Alignment-Before-Bus-Fault Priority and Sparse Backing

Transfers of width $w \in \{1, 2, 4\}$ enforce **natural alignment** (`addr & (w - 1) == 0`): 4-byte `lw`/`sw` and instruction fetches require 4-byte boundaries, and 2-byte `lh`/`lhu`/`sh` require even addresses.
[`Oracle._exec_load`](../sim/oracle.py#L652-L668) and [`_exec_store`](../sim/oracle.py#L670-L685) check alignment *before* invoking [`bus.read`](../sim/bus.py#L398-L401 "anchor: SystemBus.read") or [`bus.write`](../sim/bus.py#L403-L406 "anchor: SystemBus.write").
Consequently, a misaligned access (such as a 2-byte `lh` at an odd CLINT address) raises a misaligned-access trap ahead of any peripheral width-error bus fault.

Memory is **little-endian**, storing least-significant byte `Bits 7..0` at the lowest byte offset (`+0`): writing `0x1122_80FF` at `0x1000_0000` places `0xFF`, `0x80`, `0x22`, `0x11` across offsets `+0..+3`.
Toggle `lb`, `lbu`, `lh`, `lhu`, and `lw` across byte lanes `+0..+3` to verify little-endian assembly and alignment faults:

<LittleEndianByteLanes />

To simulate 48 MB of QSPI Flash and SDRAM without pre-allocating gigabytes across pytest cases, [`SparseMemory`](../sim/bus.py#L132-L176) allocates 4 KB pages lazily in [`write_bytes`](../sim/bus.py#L168-L176 "anchor: SparseMemory.write_bytes") and zero-fills untouched reads inside [`read_bytes`](../sim/bus.py#L156-L166 "anchor: SparseMemory.read_bytes"):

<!-- book-sync: SparseMemory.read_bytes -->
<<< @/systems/brain/sim/bus.py#L156-L166

### Lock-Free 64-Bit Timer Reads and Glitch-Free Alarms

Peripheral models [`Clint`](../sim/bus.py#L179-L254) (64-bit `mtime` and alarm `mtimecmp`) and [`Uart0`](../sim/bus.py#L257-L327) (`rx_fifo` and `tx_buf`) enforce strict MMIO widths: 4-byte-only on CLINT and UART0 status/baud, and 1- or 4-byte on UART0 TX/RX data ([Appendix B](../reference/rv32_reference.md#clint-and-uart0-register-map)).
CLINT raises a timer interrupt whenever `mtime >= mtimecmp`; at 50 MHz, a 32-bit counter overflows after 86 seconds, whereas 64-bit `mtime` runs past 11,000 years.
As an explicit ISA-level modeling choice, [`Oracle.step()`](../sim/oracle.py#L761-L801) ticks `self.bus.clint.tick()` once per architectural step—both retired instructions and trap/interrupt entries, in lockstep with `mcycle`.
The future Verilator lockstep harness will advance simulated timer ticks on those exact per-step retirement and trap boundaries so hardware and oracle stay synchronized.

Crossing a 32-bit bus to read or write 64-bit CLINT registers creates two classic hardware concurrency races:
- **Tear-Free `mtime` Reads**: Reading `MTIME_LO` then `MTIME_HI` can straddle a low-word carry rollover, pairing stale `0xFFFF_FFFF` with incremented `0x0000_0001`.
  Firmware prevents tearing with a three-load retry loop (`hi1 = HI`, `lo = LO`, `hi2 = HI`; retry while `hi1 != hi2`).
- **Glitch-Free `mtimecmp` Writes**: Writing `new_lo` before `new_hi` can momentarily drop `mtimecmp` below `mtime` and fire a spurious timer IRQ.
  Firmware avoids false triggers with a three-store sequence: write `HI = 0xFFFF_FFFF` first, write `LO = new_lo`, then write `HI = new_hi`.

**Takeaway**: Power-of-two prefix decode eliminates bus subtractors, alignment traps preempt bus width faults, and three-transfer CLINT sequences eliminate 64-bit rollover tears and spurious timer alarms.

## 4. Control Flow, CSRs, and Atomic Traps

Conditional branches, indirect jumps, and Machine-mode traps divert `PC` while preserving strict architectural atomicity.

### Branches and Indirect Jump Ordering

Six B-type branches (`beq`, `bne`, `blt`, `bge`, `bltu`, `bgeu`) test `rs1` against `rs2` and add 13-bit even `imm13` to `cur_pc` only when taken (untaken branches never check target alignment).
Subroutine calls use `jal` (`u32(cur_pc + imm21)`) and `jalr` (`u32((rs1_u + imm12) & 0xFFFF_FFFE)`), saving return link `cur_pc + 4` in `rd` (usually `ra` / `x1`) and trapping if `(target & 3) != 0`.
Crucially, `jalr` latches `rs1_u` and checks alignment *before* modifying `rd`.
Starting from `x2 = 0x1000_0000` (`cur_pc = 0`), `jalr x2, 1(x2)` clears Bit 0 to aligned `0x1000_0000` and writes `x2 = 4`, whereas `jalr x2, 2(x2)` traps on `0x1000_0002` leaving `x2` untouched.

### Machine-Mode CSRs and Atomic Trap Choreography

Seventeen 32-bit **Control and Status Registers** (**CSRs**) operate in **Machine mode** (M-mode, RISC-V's highest privilege level).
Most CSRs apply **Write-Any, Read-Legal** (**WARL**) bit masking without trapping—except capability register `misa`, which traps on writes by our project rule so firmware cannot silently assume mutable ISA extensions.
Paired 64-bit counters `mcycle`/`mcycleh` (every stepped cycle, including traps) and `minstret`/`minstreth` (retired instructions only) track execution alongside trap registers `mtvec`, `mscratch`, `mepc`, `mcause`, and `mtval` ([Appendix B](../reference/rv32_reference.md#control-and-status-register-csr-map)).

Global **Interrupt Requests** (**IRQs**) preempt execution only when `mstatus.MIE == 1` and `(mie & mip) != 0` across software (Bit 3, MSIE/MSIP), timer (Bit 7, MTIE/MTIP via `mtime >= mtimecmp`), and external (Bit 11, MEIE/MEIP) channels.
[`CsrBank.exec_zicsr`](../sim/csrs.py#L188-L216) returns the prior CSR value into `rd` across swap (`csrrw`/`csrrwi`), bitwise set (`csrrs`/`csrrsi`), and bitwise clear (`csrrc`/`csrrci`), skipping CSR writes on set/clear when `rs1 == 0` or `uimm == 0`.
Because `Oracle.step()` increments `minstret` after every retired instruction, `suppress_minstret` suppresses that post-step `+1` tick whenever software writes `minstret`/`minstreth`:

<!-- book-sync: CsrBank.exec_zicsr['old_val = csr_spec.read'..'return CsrAccessResult'] -->
<<< @/systems/brain/sim/csrs.py#L197-L216

When an enabled interrupt or synchronous fault (`ecall`, `ebreak`, illegal word, misaligned load/store) triggers—ordered by fixed trap priority ([Appendix B](../reference/rv32_reference.md#trap-priority-ranking))—[`CsrBank.take_trap`](../sim/csrs.py#L165-L180) commits all trap CSRs atomically without touching `x1`–`x31`:
- **Trap Entry**: Saves aligned `cur_pc & 0xFFFF_FFFC` into `mepc`, writes `mcause` (Bit 31 = `1` IRQ / `0` exception; `Bits 30..0` = `code`), and records the faulting address or word in `mtval` (`0` on `ecall`/IRQs).
  Hardware copies MIE into MPIE, clears `MIE = 0`, and jumps to `base = mtvec & ~3` (Direct `mode = 0`, or any exception) or `base + 4 * code` (Vectored `mode = 1` interrupts).
- **Trap Return (`mret`)**: Restores MIE from MPIE, sets `MPIE = 1`, and resumes at `mepc & ~3`.

Toggle Timer IRQ vs. `ecall` and Direct vs. Vectored `mtvec` mode to trace every register update across trap entry and `mret` return:

<TrapChoreographyDiagram />

[`CsrBank.take_trap`](../sim/csrs.py#L165-L180) executes that exact atomic CSR save, interrupt mask, and `mtvec` target selection:

<!-- book-sync: CsrBank.take_trap -->
<<< @/systems/brain/sim/csrs.py#L165-L180

Because asynchronous interrupts preempt code arbitrarily outside ABI call boundaries, an **Interrupt Service Routine** (**ISR**) must leave all interrupted registers intact.
Executing `csrrw sp, mscratch, sp` as the very first ISR instruction atomically swaps user `sp` with a pre-loaded kernel stack pointer without clobbering any register beforehand.
The handler saves touched registers, clears the interrupt source (or advances `mepc` by `+4` past synchronous `ecall`), restores registers, swaps `sp`/`mscratch` back, and executes `mret`.
Remaining system ops—`ebreak` (`halted = True`), `wfi` (step no-op), and ordering barriers `fence`/`fence.i`—map onto opcodes `0x73` and `0x0F`.

**Takeaway**: Atomic `csrr*` updates, `suppress_minstret`, single-step trap entry/return, and `mscratch` stack swapping keep real-time ISRs deterministic without corrupting interrupted program state.

## 5. Custom Xapex Neural Multiply-Accumulate Extension

Running our quadruped's 50 Hz balance policy inside its 20 ms (1,000,000-cycle at 50 MHz) control frame requires fast fixed-point matrix-vector dot products $c + \sum_j a_j b_j$.

### Q15 Weight Budget and Silicon Constraints

The walking **Multi-Layer Perceptron** (**MLP**) maps 48 sensor inputs through two 128-neuron hidden layers to 12 joint commands, totaling $48 \times 128 + 128 \times 128 + 128 \times 12 = 24{,}064$ parameters.
Quantizing weights into signed 16-bit **Q15 fixed-point** integers (Bit 15 = $-1$, step $2^{-15}$, encoding $[-1.0,\; 1 - 2^{-15}]$ via `round(w * 2**15)`) packs all 24,064 weights into 48,128 bytes (47.0 KB).
That leaves 17.0 KB inside our 64 KB on-chip BRAM for ping-pong activation buffers, biases, telemetry, and `sp`, eliminating external SDRAM wait states during inference.

Two GW2A silicon constraints dictate our custom **Xapex** extension (`opcode` `0x0B`, `funct7` `0x00`; non-standard):
1. **2R1W Register-Port Limit and Saturating Accumulator**: Adding a third register read port to fetch an accumulator every cycle inflates register-file area (Chapter 2), so `brain` keeps a dedicated signed 32-bit accumulator `self.mac_acc`.
   Overflow clamps via [`sat32`](../sim/isa.py#L89-L95) to $[\texttt{INT32\_MIN}, \texttt{INT32\_MAX}]$ instead of wrapping a positive torque command violently negative:

<!-- book-sync: sat32 -->
<<< @/systems/brain/sim/isa.py#L89-L95

2. **Twin 16-Bit Lanes in `18x18` DSP Slices**: The GW2A provides 48 hardened `18x18` DSP multipliers ([Appendix A](../reference/gw2a_fpga_platform.md#whole-chip-floorplan-and-compilation-flow)), each absorbing one signed 16-bit product in a single cycle.
   Packing two Q15 operands `(a1, a0)` into `rs1` and `(b1, b0)` into `rs2` feeds dual **Single Instruction, Multiple Data** (**SIMD**) lanes via [`s16`](../sim/isa.py#L84-L86) and [`unpack_i16_pair`](../sim/isa.py#L114-L116):

<!-- book-sync: s16 -->
<<< @/systems/brain/sim/isa.py#L84-L86

### Four Xapex Instructions and Kernel Speedup

Four `funct3` codes cover accumulation (`mac` `0`: keep `mac_acc`), clear-and-accumulate (`mac.clr` `1`: zero base), bias preload (`mac.set` `2`), and readback (`mac.get` `3`), all writing `u32(mac_acc)` to `rd` (`x0` protected; [Appendix B](../reference/rv32_reference.md#custom-xapex-simd-neural-instructions-opcode-0x0b-non-standard)):

<!-- book-sync: Oracle._exec_mac['if d.funct3 in (MacFunct3.ACC, MacFunct3.CLR):'..'return ExecOutcome(rd=d.rd'] -->
<<< @/systems/brain/sim/oracle.py#L749-L756

Trace halfword unpacking (`a0/b0` low, `a1/b1` high), dual multipliers, `0` vs. `mac_acc` reset mux (`clr`), scalar `mac.set`/`mac.get` paths, clamping, and `x0` writeback:

<XapexMacDatapath />

Evaluating `mac.clr x3, x1, x2` on `x1 = 0x0003_FFFE` (`+3, -2`) and `x2 = 0x0005_0004` (`+5, +4`) computes `(-2)(4) + (3)(5) = 7` into `mac_acc` and `x3`.
Because per-step clamping discards intermediate overshoot (`sat32(sat32(INT32_MAX - 255 + 500) - 400) != INT32_MAX - 155`), saturating `mac` is order-sensitive and hardware must match the oracle's exact instruction order.
Replacing 18 base RV32IM instructions per weight pair (unpacking, two multiplies, software clamping, and loop updates) with a 7-instruction Xapex loop shrinks the inner kernel by `2.6x`:

```asm
    mac.set x0, x10       # Preload neuron bias into mac_acc (or clear via mac.clr on pair 0)
dot_loop:
    lw      x14, 0(x11)   # Load packed Q15 weight pair (a1, a0)
    lw      x15, 0(x12)   # Load packed Q15 activation pair (b1, b0)
    mac     x0, x14, x15  # mac_acc = sat32(mac_acc + a0*b0 + a1*b1)
    addi    x11, x11, 4   # Step weight byte pointer +4
    addi    x12, x12, 4   # Step activation byte pointer +4
    addi    x13, x13, -1  # Decrement weight-pair counter
    bne     x13, x0, -24  # Loop back 6 instructions until x13 == 0
    mac.get x10           # Read clamped Q30 dot sum into x10
```

**Takeaway**: Dual-lane Q15 Xapex `mac` matches GW2A `18x18` DSPs and 2R1W register ports, cutting neural inner loops `2.6x` while fitting all 24,064 weights inside 64 KB on-chip BRAM.

## 6. Unified Decoding and Lockstep Verification

Closing the ISA contract ensures every 32-bit word decodes deterministically and defines the constant-time per-step receipt checked against hardware RTL.

### Pre-Fetch Arbitration and Decode Partition

All twelve legal primary 7-bit opcodes partition `0x00`–`0x7F` cleanly with zero overlap ([Appendix B](../reference/rv32_reference.md#primary-7-bit-opcode-partition)), trapping any unassigned encoding with illegal-instruction cause `2`.
Inside [`Oracle.step()`](../sim/oracle.py#L761-L801), each step increments `mcycle`/`mtime`, arbitrates pending IRQs (`MEIP > MSIP > MTIP`), and verifies 4-byte `PC` alignment ahead of instruction fetch:

<!-- book-sync: Oracle.step['cur_pc = self.pc'..'insn = fetched'] -->
<<< @/systems/brain/sim/oracle.py#L763-L774

Legality and CSR permission checks execute before mutating architectural state, leaving `x1`–`x31`, `mac_acc`, memory, and `minstret` untouched on traps so `(mcycle - minstret) mod 2**64` counts traps absent manual CSR writes.

### StepTrace Observability Tradeoff

Comparing all 32 registers, 17 CSRs, `mac_acc`, and 48 MB of memory after every cycle would cripple simulation throughput.
Instead, [`StepTrace`](../sim/oracle.py#L257-L278) emits a 10-field transition delta so lockstep verification stays $O(1)$ per instruction:

<!-- book-sync: StepTrace -->
<<< @/systems/brain/sim/oracle.py#L257-L278

Each receipt checks control flow, integer writebacks, bus transfers, and traps immediately while deferring internal CSR and `mac_acc` mutations until readback:

| Trace Fields | Normal Retirement | Trap / Interrupt | What It Checks vs. Defers |
| :--- | :--- | :--- | :--- |
| `pc`, `insn`, `next_pc` | Current PC, word, and next address | Preempted/faulting `pc`, `insn` (`0` on IRQ/fetch fault), and `mtvec` target | Checks sequential flow, jumps, and vector dispatch immediately |
| `rd`, `rd_val` | Written register and `u32` value (`0` for `x0`) | `0` and `0` (registers frozen) | Verifies integer/load writebacks and `x0` protection immediately |
| `mem_addr`, `mem_val`, `mem_write` | Bus address, byte/half/word value, direction | `None`, `None`, `False` | Verifies data transfers immediately; internal CSRs & `mac_acc` check on readback |
| `trap_cause`, `interrupt` | `None`, `False` | `mcause` word and IRQ boolean | Verifies trap priority immediately across synchronous vs. IRQ faults |

Internal writes to `mscratch`, `mie`, `mtvec`, or `mac_acc` surface automatically on the next `csrr*`, `mac.get`, non-`x0` `mac` writeback, or trap event.

Step through Reset, `jal`/`jalr` with `x0` discard, little-endian byte lanes, `ecall` vs. pre-fetch Timer IRQ preemption, and saturating `mac` instructions to inspect live `StepTrace` receipts:

<OracleStepTracer />

**Takeaway**: Pre-fetch IRQ/alignment ordering and 10-field `StepTrace` receipts verify hardware fetch, writeback, bus transfers, and traps in $O(1)$ work per step while surfacing internal CSR/MAC state on readback.

## Key Ideas

Core architectural contracts and Python-vs.-hardware invariants locked down by `oracle.py`:

- **Golden software oracle first**: Pinning down $S_{t+1} = \texttt{step}(S_t)$ in `oracle.py` separates ISA semantics from hardware timing so Verilator lockstep catches RTL bugs on the exact diverging instruction.
- **Four Python-vs.-hardware traps**: Explicit `u32`/`s32` wrapping (`(v ^ s) - s`), unique `+0x800` bias on `lui`+`addi` splits, sign-extended `sltiu` immediates, and truncating non-trapping `div`/`rem` (`0xFFFF_FFFF` on `/0`) keep Python bit-exact to silicon.
- **Prefix-decoded SoC bus and CLINT races**: Power-of-two aligned regions decode via `addr >> K == B >> K`, alignment traps preempt bus width faults, and three-transfer sequences prevent 64-bit `mtime` tears and spurious `mtimecmp` alarms.
- **Atomic M-mode traps and ISR stack swap**: `CsrBank.take_trap` commits `mepc`, `mcause`, `mtval`, and `MIE -> MPIE` without mutating `x1`–`x31`, while `csrrw sp, mscratch, sp` swaps onto a clean ISR stack.
- **Hardware-fitted Xapex Q15 `mac`**: A dedicated saturating `mac_acc` respects 2R1W register-file ports while dual 16-bit lanes fill GW2A `18x18` DSPs, shrinking neural inner loops `2.6x` inside 64 KB BRAM.
- **Constant-time `StepTrace` lockstep**: Recording only the 10-field per-step delta checks `PC`, writebacks, memory accesses, and traps in $O(1)$ per instruction while checking internal CSRs and `mac_acc` on readback.
