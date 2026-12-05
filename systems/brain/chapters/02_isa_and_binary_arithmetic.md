# Chapter 2 Instruction Set Architecture
<!-- chapter-template: v1 -->

Every 20 milliseconds, our balancing quadruped samples twelve joint encoders, runs a 24,064-weight neural controller, and dispatches motor torque commands—all encoded as 32-bit binary words executed sequentially by the `brain` processor.
Before wiring Chapter 1's transistors, flip-flops, and memory arrays into a full processor core, every arithmetic rule, instruction bitfield, memory region, and fault handler must be pinned down unambiguously in Python inside [`oracle.py`](../sim/oracle.py) and tested in [`test_oracle.py`](../tb/test_oracle.py).

After completing this chapter, you will be able to:
- Trace a live fetch–decode–execute loop and separate the programmer-visible **Instruction Set Architecture** (**ISA**) from internal hardware cycle latency.
- Compute fixed-width unsigned and two's-complement arithmetic, bit shifts, sign extension, `lui`/`addi` constant splits, and truncating division modulo $2^{32}$.
- Map RISC-V registers across standard calling roles (`zero`, `ra`, `sp`, `a0`–`a7`) and trace how an assembler lowers assembly text into 32-bit machine words.
- Navigate the 4 GB bus memory map, little-endian sub-word transfers, lock-free 64-bit timer reads, and atomic interrupt/exception traps.
- Pack fixed-point weights into dual-lane `mac` instructions and frame `StepTrace` lockstep checks as an observability design tradeoff.

We open directly with a running loop inside the golden software processor, then build the binary math, encoding rules, integer units, memory devices, trap choreography, and neural extensions that each instruction consumes.
Full instruction catalogs, register calling tables, control-register bitfields, and memory-mapped device maps reside in [Appendix A](../reference/rv32_reference.md), with secondary formal proofs collected in [Derivations](#derivations).

## 1. Instruction Execution Loop and Golden Model

Software engineers trust compilers because every instruction has one exact meaning regardless of how many clock ticks hardware takes to execute it.
Writing hand checks for millions of branches, timers, and interrupts quickly breaks down, so processor teams build a sequential software **golden reference model**, or **oracle**, before touching hardware gates.

### Running a Live Array-Sum Loop First

Consider how the robot sums three signed 32-bit sensor readings (`[10, -3, 7]`) stored sequentially in on-chip memory starting at byte address `0x1000_0000`.
Inside the processor, fast 32-bit on-chip variables called **registers** (`x0`–`x31`, where `x0` is permanently fixed to `0`) hold loop operands.
In human-readable **assembly syntax**, arithmetic ops list destination register `rd` first and source registers `rs1`/`rs2` or an embedded **immediate** constant `imm` after; branches (`bne`) compare `rs1` and `rs2` to jump by `imm`:

```asm
loop:                       # Byte offset 0x00 (base x11 = 0x1000_0000, count x12 = 3, sum x10 = 0)
    lw   x13, 0(x11)        # 0x00: load 32-bit sample from memory address x11 + 0 into x13
    add  x10, x10, x13      # 0x04: accumulate sample x13 into running sum x10
    addi x11, x11, 4        # 0x08: advance byte pointer x11 to the next 4-byte word
    addi x12, x12, -1       # 0x0C: decrement remaining loop count x12 by 1
    bne  x12, x0, -16       # 0x10: jump back 16 bytes while count x12 != hardwired zero (x0)
```

At every step, the processor fetches the 32-bit **machine code** word addressed by the **Program Counter** (**PC**), unpacks register selectors and constants, executes the operation, writes any result, and advances `PC`.
Because consecutive 32-bit words occupy 4 bytes each, straight-line execution steps `PC` by `+4`, whereas the taken backward branch at `0x10` reloads `PC` to `0x00`.

Step through the first pass of this five-instruction array-sum loop instruction by instruction across five atomic steps to observe `PC`, instruction decoding, register writebacks, and memory reads:

<CpuLoopDiagram />

Even this tiny loop relies on four core mechanisms we formalize across the chapter:
- Fixed-width 32-bit negative numbers (`-1` inside `addi`, `-3` inside memory).
- Unpacked 32-bit binary instruction fields (`rs1`, `rs2`, `rd`, `imm`) widened to 32 bits.
- Byte-addressed memory arranged 4 bytes per word in little-endian order.
- Conditional PC updates (`bne`) alongside hardwired zero (`x0`).

### Instruction Set Architecture Boundaries

A processor core (**Central Processing Unit**, or **CPU**) is written in SystemVerilog ([Chapter 1](01_digital_silicon_and_fpga_architecture.md#expressing-gates-and-muxes-in-systemverilog)) and configured onto our GW2A FPGA as a **softcore processor**.
Between ticks of [Chapter 1](01_digital_silicon_and_fpga_architecture.md#cmos-d-latches-and-master-slave-flip-flops)'s periodic clock, rising-edge flip-flops capture updated state in parallel at every **clock cycle**.

The contract separating compiled programs from physical chip wiring is the **Instruction Set Architecture** (**ISA**).
An ISA exposes only what machine code observes between completed instructions:
1. **Architectural State**: Fast on-chip **registers** (`x0`–`x31`), current `PC`, memory bytes, and peripheral device registers preserved across instructions.
2. **Binary Instruction Encoding**: Fixed 32-bit **words** packing operation codes, register numbers, and constants across 32 parallel wires.
3. **Atomic Step Outcomes**: From any architectural state $S_t$, [`Oracle.step()`](../sim/oracle.py#L761-L801) produces the next state $S_{t+1} = \texttt{step}(S_t)$ as one indivisible transition:
   - **Normal Retirement**: One instruction finishes, advancing `PC` and committing at most one register write and one memory write.
   - **Precise Trap**: A fault or timer/external interrupt (**trap**) aborts partial writes of the active instruction and jumps to a trap handler address.

Because an ISA intentionally hides internal clock latency—such as whether division finishes in 1 or 32 cycles—[`oracle.py`](../sim/oracle.py) executes instruction by instruction under the open-standard **Reduced Instruction Set Computer, Fifth Generation** (**RISC-V**) contract.
When SystemVerilog hardware later compiles into native C++ via Verilator, the verification harness runs compiled binaries through hardware and oracle in lockstep, halting on the first diverging step:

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

**Takeaway**: Our Python golden reference model defines the complete programmer-visible state transitions $S_{t+1} = \texttt{step}(S_t)$ for compiled RISC-V binaries independent of internal gate timing.

## 2. Fixed-Width Binary Arithmetic

In Python, integers grow without bound: evaluating `2**32 + 1` produces a 33-bit integer rather than wrapping back to `1`.
Inside silicon, however, a 32-bit register holds exactly 32 parallel wires driven by 32 flip-flops, forcing all values into $2^{32}$ fixed bit patterns.

### Bitwise Wire Gates and Bit Shifts

A hardware register orders its `0`/`1` signals **right to left**, matching decimal place values (`1, 10, 100`).
In 4-bit pattern `1011` (**Bits 3..0**), Bit 0 is the rightmost `1` and Bit 3 is the leftmost `1`.
Across $N$ wires, single wire $b_i \in \{0, 1\}$ is **Bit $i$** ($b_{N-1}..b_0$), and contiguous wire slices are written **Bits $\text{hi}..\text{lo}$**.

To keep boolean gate algebra visually distinct from integer $+$, this textbook writes $\land$ for AND, $\lor$ for OR, $\lnot$ for NOT, and $\oplus$ for XOR per the [Book Notation](../../../book/notation.md).
Because Python integers do not stop at $N$ bits (`~0b1011` yields `-12`), $N$-bit hardware wires—and explicit `& ((1 << N) - 1)` masks in Python—truncate every input and output to $N$ bits:

| Operator | Syntax | Logic Notation | Fixed-Width Hardware Role |
| :--- | :---: | :---: | :--- |
| **Bitwise AND** | `a & b` | $a_i \land b_i$ | Clears bits where mask wire equals `0` |
| **Bitwise OR** | `a \| b` | $a_i \lor b_i$ | Sets flag bits or combines disjoint fields |
| **Bitwise XOR** | `a ^ b` | $a_i \oplus b_i$ | Flips bits paired with `1`; passes bits paired with `0` |
| **Bitwise NOT** | `~a` | $\lnot a_i = 1 - a_i$ | Inverts all $N$ wires (`Bits N-1..0`) with $N$-bit mask |
| **Left Shift** | `a << k` | $a \ll k$ | Drops top $k$ bits and zero-fills low $k$ wires |
| **Right Shift** | `a >> k` | $a \gg k$ | Drops low $k$ bits and zero-fills upper $k$ wires (for unsigned `a`) |

### Unsigned Binary Integers

Assigning weights $2^0, 2^1, \dots, 2^{N-1}$ right to left maps any $N$-bit pattern onto non-negative integers.
Programmers group four wires at a time (0–15) into one base-16 (**hexadecimal**) digit (0–9 or A–F, prefixed `0x` with `_` every four digits):

| 4-Bit Pattern | Place-Weight Sum | Unsigned Decimal | Hexadecimal |
| :---: | :--- | :---: | :---: |
| `0011` | $0 \cdot 8 + 0 \cdot 4 + 1 \cdot 2 + 1 \cdot 1$ | $3$ | `0x3` |
| `1011` | $1 \cdot 8 + 0 \cdot 4 + 1 \cdot 2 + 1 \cdot 1$ | $11$ | `0xB` |
| `1111` | $1 \cdot 8 + 1 \cdot 4 + 1 \cdot 2 + 1 \cdot 1$ | $15$ | `0xF` |

Concatenating `1011` (`0xB`) and `0101` (`0x5`) thus writes 8-bit `1011_0101` compactly as `0xB5`.
Generalizing to width $N \ge 1$ defines the **unsigned integer interpretation** $U_N(b) \in [0, 2^N - 1]$ (`UINT32_MAX = 0xFFFF_FFFF` in [`oracle.py`](../sim/oracle.py)):

$$U_N(b) = \sum_{i=0}^{N-1} b_i \cdot 2^i$$

Because each distinct bit vector differs at some highest wire $k$ whose weight $2^k$ exceeds the maximum $2^k - 1$ reachable by lower wires, $U_N$ is a **bijection** (proved in [Derivations](#bijection-uniqueness-of-unsigned-numbers)).

### Binary Addition and Carry Propagation

**Binary addition** sums bit columns right to left from Bit 0, carrying $2$ into the next column whenever column inputs total $2$ or $3$.
Adding 4-bit `1011` (11) and `0111` (7) ripples carries from Bit 0 through Bit 3, emitting Bit 3's **carry-out** ($+16$) and leaving `0010` (2).
At column $i$, adding $a_i, b_i \in \{0, 1\}$ with carry-in $c_i \in \{0, 1\}$ ($c_0 = 0$) forms column total $t_i = a_i + b_i + c_i \in \{0..3\}$ and sets sum bit $s_i$ plus carry-out $c_{i+1}$ via $a_i + b_i + c_i = s_i + 2c_{i+1}$:
- **No Carry ($t_i \in \{0, 1\}$)**: Column sums $0$ and $1$ write $s_i = t_i$ with $c_{i+1} = 0$.
- **Emit Carry ($t_i \in \{2, 3\}$)**: Column sums $2$ and $3$ write $s_i = t_i - 2$ with $c_{i+1} = 1$.

Summing this identity across all $N$ columns telescopes internal carries ([Derivations](#telescoping-column-carry-sum)), leaving $U_N(a) + U_N(b) = c_N \cdot 2^N + U_N(s)$.
Because a fixed $N$-bit register stores only Bits $N-1..0$, carry-out $c_N$ ($+2^N$) drops off the left end and leaves exact remainder modulo $2^N$.

### Modular Rings and Congruence

Fixed-width registers wrap around like a circular clock face: stepping past slot 15 on a 16-slot dial returns directly to slot 0.
On 4 bits, $11 + 7 = 18$ completes one 16-slot lap plus 2 ($18 = 1 \cdot 16 + 2$), while stepping backward 5 from 0 lands on 11 ($-5 = (-1) \cdot 16 + 11$).

**Euclidean division** splits any integer $x$ by modulus $m > 0$ into unique integer quotient $q$ and non-negative slot remainder $r = x \bmod m$:

$$x = q \cdot m + r, \qquad 0 \le r < m, \qquad x \bmod m = r$$

Setting $m = 2^N$ captures the exact register wires $r = x \bmod 2^N \in [0, 2^N - 1]$.
Integers sharing remainder $r$ form one **residue class** on the $m$-slot **modular ring** $\mathbb{Z}_m$ and are **congruent** ($a \equiv b \pmod{m}$, meaning $a - b$ is an integer multiple of $m$).
Step by `±1` or `±16` around this 16-slot dial to trace how $x = 18 \equiv 2 \pmod{16}$ and $x = -5 \equiv 11 \pmod{16}$ map into residue classes:

<UnsignedClockRing />

No two values inside any $m$-wide integer window $[a, a + m - 1]$ share a slot (**Unique-in-Window Lemma**, proved alongside arithmetic preservation in [Derivations](#modular-congruence-preservation-and-unique-in-window-lemma)).
Modular congruence also passes through $+$, $-$, and $\times$ via substitution, subject to three practical limits:

| Congruence Rule | Requirement | Valid vs. Broken Substitution |
| :--- | :--- | :--- |
| **Substitution Rule** | Swap congruent values under one shared modulus $m$ across $+$, $-$, $\times$ | Swapping $14 \to -2 \pmod{16}$ preserves sums and products |
| **Shared Modulus Limit** | Never mix terms congruent under different moduli | Replacing $14 \equiv 2 \pmod{12}$ inside mod 16 breaks $19 + 14 \equiv 1 \not\equiv 5$ |
| **Division Limit** | Integer division quotients discard remainders | Dividing $17 \equiv 1 \pmod{16}$ by $5$ gives $3 \not\equiv 0$ |
| **Cancellation Limit** | Dividing both sides by a factor sharing a divisor $> 1$ with $m$ breaks congruence | $6 \cdot 5 \equiv 6 \cdot 13 \pmod{16}$ yet $5 \not\equiv 13$ ($\gcd(6, 16) = 2$) |

### Two's Complement Signed Integers

Control loops need signed integers for negative position errors or reverse torque.
A naive sign flag (**sign-magnitude**) creates two zeros (`0000`, `1000`) and breaks binary addition (`+3 + (-5)` becomes `0011 + 1101 = 0000`).
**Two's complement** fixes both flaws by interpreting top-half clock slots counter-clockwise from zero (`1111` as $-1$, `1000` as $-8$ on 4 bits), giving the top wire (**Most Significant Bit**, or MSB, at Bit $N - 1$) negative weight $-2^{N-1}$:

$$S_N(b) = -b_{N-1} \cdot 2^{N-1} + \sum_{i=0}^{N-2} b_i \cdot 2^i$$

This mapping forms a bijection onto $[-2^{N-1}, 2^{N-1} - 1]$ (`INT32_MIN = -(1 << 31)` to `INT32_MAX = (1 << 31) - 1` in [`oracle.py`](../sim/oracle.py)).
Because Python integers extend arbitrarily past Bit 31, [`u32`](../sim/isa.py#L64-L66) strips upper bits with `val & MASK32` (`0xFFFF_FFFF`) to return the exact register residue in $[0, 2^{32} - 1]$:

<!-- book-sync: u32 -->
<<< @/systems/brain/sim/isa.py#L64-L66

Toggle operands `A` and `B` (or click a preset) on this dual-ring clock to trace unsigned `U4` and signed `S4` landing on the same slot (even across `+7 -> -8` wraparound):

<ModularRingAdder />

### Unified Addition, Negation, and Subtraction

Comparing $U_N(b)$ and $S_N(b)$ explains why a single hardware adder executes both unsigned and signed addition and subtraction without separate instructions.
Because Bits $N-2..0$ carry identical positive weights, $U_N(b)$ and $S_N(b)$ differ only at Bit $N-1$ ($+2^{N-1}$ versus $-2^{N-1}$, a difference of $b_{N-1} \cdot 2^N$):

$$S_N(b) = U_N(b) - b_{N-1} \cdot 2^N \implies U_N(b) \equiv S_N(b) \pmod{2^N}$$

Both readings of *every* $N$-bit word land on the exact same slot modulo $2^N$.
Combined with congruence invariance under $+$, $-$, and bitwise inversion ($U_N(\lnot b) = (2^N - 1) - U_N(b)$):
1. **Shared Add and Subtract**: Wrapping unsigned binary addition or subtraction modulo $2^N$ computes both unsigned and two's-complement sums and differences modulo $2^N$ (exact within $[0, 2^N - 1]$ unsigned and $[-2^{N-1}, 2^{N-1}-1]$ signed).
2. **Negation and Subtraction via Invert-Plus-One**: Inverting every bit (`~b`) and adding `+1` yields $2^N - U_N(b) \equiv -S_N(b) \pmod{2^N}$, so adding `a + (~b) + 1` subtracts unsigned or signed values alike:

$$U_N(a) + U_N(\lnot b) + 1 = U_N(a) + (2^N - U_N(b)) \equiv S_N(a) - S_N(b) \pmod{2^N}$$

Testing 4-bit `1011` ($11$ unsigned, $-5$ signed) and `1110` ($14$ unsigned, $-2$ signed) confirms identical binary bits under both interpretations:

| Operation & Reading | Exact Calculation | Modulo-16 Residue | 4-Bit Output |
| :--- | :--- | :---: | :---: |
| Unsigned add $U_4(+)$ | $11 + 14 = 25$ | $9$ | `1001` |
| Signed add $S_4(+)$ | $(-5) + (-2) = -7$ | $9$ | `1001` |
| Unsigned sub $U_4(-)$ | $11 - 14 = -3$ | $13$ | `1101` |
| Signed sub $S_4(-)$ | $(-5) - (-2) = -3$ | $13$ | `1101` |

### Sign-Agnostic Left-Shift Scaling

Zero-filling **left shift** ($a \ll k$ for $0 \le k < N$) multiplies both unsigned and signed operands by $2^k$ modulo $2^N$, because dropped top bits contribute multiples of $2^N$ that vanish modulo $2^N$.
On 4 bits, `1011` ($11$ unsigned, $-5$ signed) shifted left by 1 yields `0110` ($6 \equiv 22 \equiv -10 \pmod{16}$).
The shift equals exact multiplication $2^k U_N(a)$ (unsigned) or $2^k S_N(a)$ (signed) without overflow precisely when all $k$ shifted-out top bits equal `0` (unsigned) or equal the surviving sign bit $a_{N-1-k}$ (signed, derived in [Derivations](#exactness-bounds-for-sign-agnostic-left-shifts)).

**Takeaway**: Every $N$-bit word shares the same residue modulo $2^N$ under $U_N$ and $S_N$, allowing one adder, subtractor (`a + ~b + 1`), and left shifter to serve unsigned and signed integers alike.

## 3. Registers, ABI Conventions, and Encoding

Now we map abstract registers and 32-bit numbers onto real RISC-V storage, calling conventions, and binary instruction words.

### Program Counter, Hardwired Zero, and ABI Roles

Because main memory stores individual bytes and every instruction spans 4 bytes (32 bits), consecutive instructions sit 4 byte addresses apart.
Core integer state inside `Oracle` holds `PC` (byte address of the next instruction) plus 32 integer registers `x0` through `x31` (128 bytes total, addressed with $\log_2 32 = 5$ bits per selector `rs1`, `rs2`, `rd`).
By ISA contract, reading `x0` returns `0` and any write targeting `rd == 0` is discarded inside [`Oracle._set_reg`](../sim/oracle.py#L585-L591):

<!-- book-sync: Oracle._set_reg -->
<<< @/systems/brain/sim/oracle.py#L585-L591

While hardware sees only indices `x0`–`x31`, the RISC-V **Application Binary Interface** (**ABI**) assigns standard software roles so compiled functions can call one another safely without corrupting shared state:
- **`zero` (`x0`)**: Hardwired zero constant (powers aliases like `mv rd, rs1` $\to$ `addi rd, rs1, 0`).
- **`ra` (`x1`) and `sp` (`x2`)**: **Return address** (`ra`) saved by calls, and **stack pointer** (`sp`), initialized near the top of on-chip RAM (`0x1000_FFFF` aligned down to 16 bytes) and growing downward for local variables and spilled registers.
- **`a0`–`a7` (`x10`–`x17`)**: Function arguments and return values (`a0`, `a1`), overwritten freely by callees (**caller-saved**).
- **`t0`–`t6` (`x5`–`x7`, `x28`–`x31`) and `s0`–`s11` (`x8`–`x9`, `x18`–`x27`)**: Caller-saved scratch temporaries (`t*`) versus **callee-saved** registers (`s*`) that functions must push to the stack and restore before returning.

When a programmer writes assembly code, a two-pass **assembler pipeline** lowers symbolic code into 32-bit machine words:
1. **Alias & Macro Expansion**: Expands pseudoinstructions (load-immediate `li`, `mv`, no-op `nop`, return `ret`), resolves ABI names (`sp` $\to$ `x2`, `ra` $\to$ `x1`), and splits 32-bit `li` literals into upper/lower pairs.
2. **Pass 1 (Symbol Table) & Pass 2 (Bit Packing)**: Assigns byte addresses (`0x00, 0x04, ...`) to labels like `loop:`, computes PC-relative branch/jump byte offsets (`target - PC`), and packs all selectors and fields into 32-bit binary words.

See [Appendix A](../reference/rv32_reference.md#abi-register-map-x0x31) for the complete 32-register ABI mapping.

### Bitfield Layouts and Offset Reach

Our processor supports standard **RV32I** (base integer), **RV32M** (multiply/divide), **Zicsr** (system and interrupts), and custom **Xapex** (neural **multiply-accumulate**; **non-standard** extension) across six bitfield formats (**R**, **I**, **S**, **B**, **U**, **J**).
Every 32-bit word `insn` places its 7-bit primary **operation code** (`opcode`, Bits 6..0 of `insn`) ending in `0b11`, alongside selectors `funct3` (Bits 14..12) and `funct7` (Bits 31..25):

| Format | Software Role | Register & Selector Columns | Signed Reach & Mapping Across `Bits 31..0` |
| :---: | :--- | :--- | :--- |
| **R-Type** | Register math, RV32M, Xapex (`rs1`, `rs2` $\to$ `rd`) | `funct7` (31..25), `rs2` (24..20), `rs1` (19..15), `funct3` (14..12), `rd` (11..7) | No embedded constant |
| **I-Type** | Immediate math, loads, indirect jump `jalr` (`rs1 + imm`) | `rs1` (19..15), `funct3` (14..12), `rd` (11..7) | 12-bit signed ($[-2^{11}, 2^{11}-1]$): `11..0 -> 31..20` |
| **S-Type** | Stores (`rs2` $\to$ `mem[rs1 + imm]`) | `rs2` (24..20), `rs1` (19..15), `funct3` (14..12) | 12-bit signed ($[-2^{11}, 2^{11}-1]$): `11..5 -> 31..25`, `4..0 -> 11..7` |
| **B-Type** | Conditional branches (`PC + offset`) | `rs2` (24..20), `rs1` (19..15), `funct3` (14..12) | 13-bit even ($[-2^{12}, 2^{12}-2]$): `12 -> 31`, `10..5 -> 30..25`, `4..1 -> 11..8`, `11 -> 7` |
| **U-Type** | Upper 20-bit immediate (`payload << 12`) | `rd` (11..7) | Upper slice: `31..12 -> 31..12` |
| **J-Type** | Direct jump (`PC + offset`, saves `PC + 4`) | `rd` (11..7) | 21-bit even ($[-2^{20}, 2^{20}-2]$): `20 -> 31`, `10..1 -> 30..21`, `11 -> 20`, `19..12 -> 19..12` |

Keeping `rs1`, `rs2`, `rd`, and the immediate sign wire (`Bit 31` of `insn`) stationary lets hardware read registers while decoding `opcode`, while omitting offset `Bit 0` (always `0` because instructions sit at even byte addresses) doubles branch and jump reach.

Inspect how pinned register columns (`rd`, `rs1`, `rs2`), Bit 31's sign wire (`S`), relocated Bit 11 (`11`), and byte offset bits align across all six formats:

<RiscvFormatMatrix />

Encoding `addi x5, x0, -5` (`opcode = 0x13`, `funct3 = 0`, `rs1 = 0`, `rd = 5`, 12-bit `-5 = 0xFFB`) packs `(0xFFB << 20) | (5 << 7) | 0x13 = 0xFFB0_0293`.
Inside [`DecodedInsn.decode()`](../sim/isa.py#L601-L624 "anchor: DecodedInsn.decode"), [`BitField.extract()`](../sim/isa.py#L170-L172) slices every standard field uniformly before [`decode_imm()`](../sim/isa.py#L562-L565) widens constants:

<!-- book-sync: DecodedInsn.decode['opcode = FIELD_OPCODE.extract'..'funct7 = FIELD_FUNCT7.extract'] -->
<<< @/systems/brain/sim/isa.py#L604-L609

### Widening Narrow Signed and Unsigned Integers

Unpacking `0xFFB` from `0xFFB0_0293` reads $4{,}091$ unsigned ($U_{12}$) yet $-5$ signed ($S_{12}$), separating **zero extension** (padding upper wires with `0`) from **sign extension** (copying top sign bit $b_{k-1}$ of a $k$-bit input across upper wires):

| Widening Rule | 32-Bit Word | Unsigned ($U_{32}$) | Signed ($S_{32}$) |
| :--- | :---: | :---: | :---: |
| **Zero-extend** `0xFFB` | `0x0000_0FFB` | $4{,}091$ | $+4{,}091$ |
| **Sign-extend** `0xFFB` | `0xFFFF_FFFB` | $2^{32} - 5$ | $-5$ |

Toggle the 4-bit input bits or presets to contrast `0` padding in the zero-extension panel against copying sign Bit 3 in the sign-extension panel:

<SignExtensionWidener />

Extending by one bit replaces $-b_{k-1} 2^{k-1}$ with $-b_{k-1} 2^k + b_{k-1} 2^{k-1} = -b_{k-1} 2^{k-1}$.
Repeating this copy step preserves exact signed value $S_M = S_k$ across any wider register $M > k$.
In Python, however, integers grow past Bit 31 without negative MSB weighting, so [`sign_extend`](../sim/isa.py#L69-L76) and 32-bit helper [`s32`](../sim/isa.py#L79-L81) recover exact signed integers using `(v ^ s) - s` with $s = 2^{k-1}$ ([Derivations](#correctness-of-bitwise-sign-extension)):

<!-- book-sync: sign_extend..s32 -->
<<< @/systems/brain/sim/isa.py#L69-L81

Testing `k = 12` ($s = \texttt{0x800} = 2{,}048$) maps `0x005` (`0x005 ^ 0x800 = 2053`, minus `2048` = `+5`) and `0xFFB` (`0xFFB ^ 0x800 = 2043`, minus `2048` = `-5`).

**Takeaway**: Standard ABI register names, stationary bitfield columns, and sign extension let every instruction extract registers and signed constants ahead of execution.

## 4. Integer Arithmetic, Shifts, and Division

Once instructions decode, execution handlers read prior `rs1` and `rs2` values (`rs1_u`, `rs2_u`, and signed views `rs1_s = s32(rs1_u)`), compute one 32-bit result, and commit it to `rd`.

### Base Integer Operations and Pseudoinstructions

Register-register (`0x33`) and register-immediate (`0x13`) ops share the **Arithmetic Logic Unit** (**ALU**) over `op2_u` (`rs2_u` or sign-extended `u32(imm)`) and `op2_s = s32(op2_u)`.
Only register ops and immediate shifts inspect `funct7` (occupying `Bits 31..25` of the 12-bit shift immediate above `shamt` in `Bits 24..20`).
Shift instructions (`sll`/`slli`, `srl`/`srli`, `sra`/`srai`) mask 5-bit `shamt = op2_u & 0x1F` so shift distances wrap modulo 32:

| Category | Mnemonics | Selectors (`funct3` / `funct7`) | 32-Bit Output Stored in `rd` | Key Architectural Rule |
| :--- | :--- | :--- | :--- | :--- |
| **Add / Sub** | `add`, `addi` / `sub` | 0 / `0x00` (reg), `—` (`addi`), `0x20` (`sub`) | `u32(rs1_u + op2_u)` / `u32(rs1_u - rs2_u)` | Shared modular ring; `addi` handles negative literals |
| **Shift Left** | `sll`, `slli` | 1 / `0x00` | `u32(rs1_u << shamt)` | Zero-fills low `shamt` wires |
| **Shift Right Log.** | `srl`, `srli` | 5 / `0x00` | `rs1_u >> shamt` | Zero-fills upper wires (unsigned) |
| **Shift Right Arith.** | `sra`, `srai` | 5 / `0x20` | `u32(rs1_s >> shamt)` | Copies Bit 31 into upper wires (signed) |
| **Signed Compare** | `slt`, `slti` | 2 / `0x00` (reg), `—` (`slti`) | `1 if rs1_s < op2_s else 0` | Signed two's-complement compare |
| **Unsigned Compare** | `sltu`, `sltiu` | 3 / `0x00` (reg), `—` (`sltiu`) | `1 if rs1_u < op2_u else 0` | Sign-extends 12-bit `imm` first |
| **Bitwise Logic** | `xor`/`xori`, `or`/`ori`, `and`/`andi` | 4, 6, 7 / `0x00` (reg), `—` (imm) | `rs1_u ^ op2_u`, `\|`, `&` | Sign-extends 12-bit `imm` (`-1` in `xori` gives bitwise NOT) |

Common assembly aliases map onto base instructions: `nop` expands to `addi x0, x0, 0`, `neg rd, rs` becomes `sub rd, x0, rs`, and `seqz rd, rs1` becomes `sltiu rd, rs1, 1`.
See [Appendix A](../reference/rv32_reference.md#common-assembly-pseudoinstructions) for the full shorthand table (`nop`, `mv`, `li`, `not`, `neg`, `seqz`).

### Right Shifts and Integer Floor Division

Right-shifting $1 \le k \le N - 1$ places discards the low $k$ bits and vacates top Bits $N-1..N-k$.
**Logical right shift** ($b \gg_{\text{log}} k$, `srl`) inserts `0`, whereas **arithmetic right shift** ($b \gg_{\text{arith}} k$, `sra`) replicates original sign bit $b_{N-1}$.
Both shifts evaluate exact integer **floor division** $\lfloor x / 2^k \rfloor$ rounded downward toward $-\infty$.
For example, right-shifting `-5` (`0xFFFF_FFFB`) by $1$ returns `-3` ($\lfloor -5 / 2 \rfloor$) under `sra`, matching Python's `rs1_s >> 1`, whereas `srl` produces `0x7FFF_FFFD` ($+2^{31} - 3$).

Splitting $N$-bit word $b$ at Bit $k$ into kept upper $(N - k)$-bit slice $H$ and dropped remainder $R = \sum_{m=0}^{k-1} b_m 2^m \in [0, 2^k - 1]$ proves why:

$$U_N(b) = U_{N-k}(H) \cdot 2^k + R, \qquad S_N(b) = S_{N-k}(H) \cdot 2^k + R$$

Zero-extending $H$ gives $U_N(b \gg_{\text{log}} k) = U_{N-k}(H)$ while sign-extending $H$ gives $S_N(b \gg_{\text{arith}} k) = S_{N-k}(H)$.
Writing $(x, q)$ for either pair satisfies $x = q \cdot 2^k + R$, and since $0 \le R / 2^k < 1$, $x / 2^k$ sits inside $[q, q + 1)$ so $q = \lfloor x / 2^k \rfloor$:

$$q \le q + \frac{R}{2^k} = \frac{x}{2^k} < q + 1 \implies q = \left\lfloor \frac{x}{2^k} \right\rfloor$$

Compare 8-bit zero-fill vs. sign-fill floor division across the fill **multiplexer** (selector) between `0` and `b7`:

<RightShiftComparator />

### Equality and Ordered Comparisons

Equality checks (`==`, `!=`) work identically for unsigned and signed words because $U_N$ and $S_N$ are both one-to-one bijections on the $2^N$ bit patterns.
In contrast, **ordered comparisons** (`<`, `>=`) reverse whenever top sign bits differ, because $S_N(x) = U_N(x) - x_{N-1} 2^N$ shifts negative inputs down by $2^N$:

$$S_N(a) - S_N(b) = \left(U_N(a) - U_N(b)\right) - \left(a_{N-1} - b_{N-1}\right) 2^N$$

When $a_{N-1} = b_{N-1}$, the $2^N$ term vanishes and signed/unsigned orderings agree; when top bits differ, the $-2^N$ shift flips the comparison (`0xFFFF_FFFF` is `UINT32_MAX` unsigned $> 1$, yet `-1` signed $< 1$).
Because `sltiu rd, rs1, -1` still sign-extends its 12-bit literal `0xFFF` to `0xFFFF_FFFF` *before* comparing unsigned values, it tests `rs1 < UINT32_MAX`.

### Full 32-Bit Constant Construction

No single 32-bit instruction can embed an entire 32-bit literal alongside its opcode and register fields.
Instead, RISC-V splits any 32-bit value $X$ across U-type **Load Upper Immediate** (`lui`, `u32(imm20 << 12)`) and I-type `addi` (`lo12 = X & 0xFFF`).
For PC-relative pointers, **Add Upper Immediate to PC** (`auipc`) writes `u32(cur_pc + (imm20 << 12))` into `rd` using executing address `cur_pc`.

Because `addi` sign-extends Bits 11..0 before adding, any `lo12` with `Bit 11 == 1` (`0x800`–`0xFFF`) subtracts $2^{12}$ (`0x1000`) relative to unsigned `lo12`—making a naive slice of `0x1234_5ABC` undershoot by `0x1000`.
Instead, the assembler extracts unbiased `lo12 = X & 0xFFF` first, then computes biased `hi_lui = u32(X + 0x800) >> 12`:
- **When `Bit 11 == 0` (`0x1234_5123`)**: Adding `0x800` does not carry into Bit 12 (`hi_lui = 0x12345`), and `0x1234_5000 + 291 = 0x1234_5123`.
- **When `Bit 11 == 1` (`0x1234_5ABC`)**: Adding `0x800` carries `+1` into Bit 12 (`hi_lui = 0x12346`), cancelling the negative sign extension (`0x1234_6000 - 1348 = 0x1234_5ABC`).

Writing $X = \text{hi}_{20} \cdot 2^{12} + U_{12}(\text{lo}_{12})$ with sign bit $b_{11} \in \{0, 1\}$ gives $\texttt{hi\_lui} \equiv \text{hi}_{20} + b_{11} \pmod{2^{20}}$, cancelling $-b_{11} \cdot 2^{12}$ identically across all 32-bit constants (including `0xFFFF_F800` wrapping to `hi_lui = 0`):

$$\begin{aligned}
\texttt{hi\_lui} \cdot 2^{12} + S_{12}(\text{lo}_{12})
&\equiv (\text{hi}_{20} + b_{11}) \cdot 2^{12} + \left(U_{12}(\text{lo}_{12}) - b_{11} \cdot 2^{12}\right) \\
&= \text{hi}_{20} \cdot 2^{12} + U_{12}(\text{lo}_{12}) = X \pmod{2^{32}}
\end{aligned}$$

Any smaller bias like `0x7FF` fails to carry on `0x0000_1800`, whereas `0x801` spuriously carries on `0x0000_07FF`, making `0x800` unique.

### Full 64-Bit Multiplication and Truncating Division

**RV32M** (`opcode` `0x33`, `funct7` `0x01`) computes 64-bit product $P$ via low word `mul` and upper-half selectors `mulh` ($S_{32} \times S_{32}$), `mulhsu` ($S_{32} \times U_{32}$), and `mulhu` ($U_{32} \times U_{32}$).
Expanding $U_{32}(x) = S_{32}(x) + x_{31} \cdot 2^{32}$ only introduces multiples of $2^{32}$, so `mul` shares identical Bits 31..0 across all signedness modes while `mulh*` extracts Bits 63..32 (`u32(P >> 32)`).
For `0xFFFF_FFFF` ($-1$ / $2^{32}-1$) times `0x8000_0000` ($-2^{31}$ / $+2^{31}$), all three share `0x8000_0000` in the low 32 bits while yielding upper halves `0x0000_0000`, `0xFFFF_FFFF`, and `0x7FFF_FFFF` ([Derivations](#upper-half-product-bounds)).

For division (`div`, `divu`, `rem`, `remu`), C, SystemVerilog, and RISC-V use **truncating division** toward zero rather than Python's floor division (`//`, `%`).
For dividend $a$ and nonzero divisor $d$, truncating quotient $q$ toward zero keeps $|q \cdot d| \le |a|$, so remainder $r = a - q \cdot d$ inherits the dividend's sign: on `-7 / 3`, hardware returns quotient `-2` and remainder `-1`, whereas Python yields `-3` and `+2`.
RV32M writes `0xFFFF_FFFF` on divide-by-zero (`-1` for `div`, `UINT32_MAX` for `divu`), returns the dividend in `rem`/`remu`, and wraps `INT32_MIN / -1` ($+2^{31}$) to `INT32_MIN` (`0x8000_0000`) with remainder `0` (corner table in [Appendix A](../reference/rv32_reference.md#rv32m-multiply-and-divide-corner-semantics)).
Returning all ones (`0xFFFF_FFFF`) and keeping dividend $a$ as the remainder preserves $q \cdot 0 + a = a$ across real-time control loops without stalling or raising divide-by-zero traps.

In [`isa.py`](../sim/isa.py), [`trunc_div_s32`](../sim/isa.py#L98-L106) divides magnitudes and flips sign via `(dividend < 0) ^ (divisor < 0)`, while [`_MULDIV_OPS`](../sim/oracle.py#L333-L344) dispatches `div`/`divu`/`rem`/`remu` and enforces the divide-by-zero and overflow rules via [`_rem_s32`](../sim/oracle.py#L313-L317), tested in [`test_rv32m_division_truncation_overflow_and_div_by_zero`](../tb/test_oracle.py#L237-L290):

<!-- book-sync: trunc_div_s32 -->
<<< @/systems/brain/sim/isa.py#L98-L106

<!-- book-sync: _MULDIV_OPS['MulDivFunct3.DIV:'..'MulDivFunct3.REMU:'] -->
<<< @/systems/brain/sim/oracle.py#L338-L343

Across integer operations, unsigned and signed interpretations yield identical bits whenever modulo-$2^{32}$ arithmetic suffices, diverging only when upper bits or sign weights matter:

| Operation | Same Bits for Unsigned & Signed? | Algebraic Reason |
| :--- | :---: | :--- |
| **Equality**, **Add/Sub**, **Left Shift**, **`mul`** | Yes | $U_N \equiv S_N \pmod{2^N}$ passes identically through `==`, $\pm$, $\ll$, low bits |
| **`mulh*`**, **`div*`/`rem*`**, **Ordered `<`**, **Widen**, **Right Shift** | No | High bits or sign-bit weights ($-2^{N-1}$ vs $+2^{N-1}$) separate signed vs. unsigned outputs |

**Takeaway**: Modular equivalence unites base arithmetic, `lui`/`addi` constant splitting handles signed immediates, and truncating division eliminates divide-by-zero traps in real-time loops.

## 5. Memory Map, Alignment, and MMIO Devices

Registers hold only 32 words, so programs store code, stacks, neural weights, and hardware control registers across a 4 GB byte-addressed **bus**.

### Load, Store, and Address Decoding

Every bus transfer moves 1 byte (`lb`/`lbu`/`sb`), 2 bytes (`lh`/`lhu`/`sh`), or 4 bytes (`lw`/`sw`) around base address `rs1 + offset`, reaching $\pm 2\text{ KB}$ around any pointer (`lb`/`lh` sign-extend; `lbu`/`lhu` zero-extend).
On-chip storage pairs startup **Read-Only Memory** (**ROM**, 16 KB) with fast internal **Block RAM** (**BRAM**, 64 KB built from [Chapter 1](01_digital_silicon_and_fpga_architecture.md#memory-tiers-and-systemverilog-array-synthesis)'s hardened BSRAM blocks).
External buses connect 16 MB Quad-SPI flash (QSPI) and 32 MB working SDRAM.
Our **System-on-Chip** (**SoC**) places the CPU core, memory blocks, and peripheral controllers onto one shared address bus.
Through **Memory-Mapped Input/Output** (**MMIO**), ordinary `lw` and `sw` instructions read and write hardware control registers.
Two fixed MMIO windows host the **Core-Local Interruptor** (**CLINT**) timer and **Universal Asynchronous Receiver-Transmitter** serial console (`UART0`).
Five adjacent 64 KB **MMIO Stubs** (`0x8002_0000`–`0x8006_FFFF`) hold reserved read/write scratch memory (initialized to `0`) until future motor and sensor buses attach.

Aligning every $2^K$-byte block to base $B = m \cdot 2^K$ lets hardware decode address hits with a zero-subtractor upper prefix comparison `(addr >> K) == (B >> K)` ([Derivations](#power-of-two-address-prefix-equivalence)).
For example, every BRAM address in `0x1000_0000`–`0x1000_FFFF` starts with `0x1000` (`addr >> 16 == 0x1000`).
Explore each region's base prefix, capacity, and fault gaps across the 4 GB SoC bus (detailed table in [Appendix A](../reference/rv32_reference.md#soc-memory-map-and-peripheral-registers)):

<MemoryMapDiagram />

### Natural Alignment and Little-Endian Storage

Transfers of width $w = 2^k$ ($k \in \{0, 1, 2\}$) enforce **natural alignment** (`addr & (w - 1) == 0`): 4-byte `lw`/`sw` and instruction fetches require 4-byte boundaries, and 2-byte `lh`/`lhu`/`sh` require even addresses.
[`Oracle._exec_load`](../sim/oracle.py#L652-L668) and [`_exec_store`](../sim/oracle.py#L670-L685) check alignment *before* calling [`bus.read`](../sim/bus.py#L398-L401 "anchor: SystemBus.read") or [`bus.write`](../sim/bus.py#L403-L406 "anchor: SystemBus.write").
Consequently, misaligned addresses raise an alignment trap ahead of any bus access-width fault (such as a 2-byte `lh` targeting a 4-byte-only CLINT register).

Memory uses **little-endian** byte order, storing least-significant byte `Bits 7..0` at the lowest byte offset (`+0`): writing `0x1122_80FF` at `0x1000_0000` places `0xFF`, `0x80`, `0x22`, `0x11` across offsets `+0..+3`.
Toggle `lb`, `lbu`, `lh`, `lhu`, and `lw` across byte lanes `+0..+3` to verify little-endian byte assembly and alignment faults:

<LittleEndianByteLanes />

Because QSPI and SDRAM span 48 MB combined, [`SparseMemory`](../sim/bus.py#L132-L176) lazily allocates 4 KB pages in [`write_bytes`](../sim/bus.py#L168-L176 "anchor: SparseMemory.write_bytes") and fills untouched reads with zero inside [`read_bytes`](../sim/bus.py#L156-L166 "anchor: SparseMemory.read_bytes"):

<!-- book-sync: SparseMemory.read_bytes -->
<<< @/systems/brain/sim/bus.py#L156-L166

### Monotonic Timer and Serial Console

Peripheral models [`Clint`](../sim/bus.py#L179-L254) (64-bit `mtime` and alarm `mtimecmp`) and [`Uart0`](../sim/bus.py#L257-L327) (serial `rx_fifo` and `tx_buf`) expose MMIO control registers (4-byte on CLINT and UART0 status/baud; 1- or 4-byte on UART0 TX/RX data; map in [Appendix A](../reference/rv32_reference.md#clint-and-uart0-register-map)).
CLINT fires a timer interrupt whenever `mtime >= mtimecmp`.
At our physical 50 MHz system clock, a 32-bit counter overflows in about 86 s, whereas a 64-bit `mtime` runs past 11,000 years before wrapping.
As a deliberate ISA-level modeling choice, [`Oracle.step()`](../sim/oracle.py#L761-L801) increments `mtime` via `self.bus.clint.tick()` once per instruction rather than simulating physical clock edges.
During Verilator lockstep verification, the test harness keeps hardware and oracle aligned by driving simulated timer ticks from completed instruction boundaries.

Because a 32-bit CPU reads 64-bit `mtime` across two separate loads (`MTIME_LO` then `MTIME_HI`), a carry tick between reads produces a **rollover tear** (reading old low `0xFFFF_FFFF` paired with new high `0x0000_0001`).
Firmware avoids tearing with a three-load retry loop (`hi1 = HI`, `lo = LO`, `hi2 = HI`; retry while `hi1 != hi2`).
To avoid spurious alarms while updating 64-bit `mtimecmp`, firmware raises `HI` to `0xFFFF_FFFF` first so a half-written threshold never falls below `mtime` before writing `new_lo` and `new_hi`.

**Takeaway**: Power-of-two address prefixes eliminate bus subtractors, alignment traps precede bus errors, a three-read retry loop prevents `mtime` tearing, and ordered three-word writes keep `mtimecmp` alarm updates safe.

## 6. Control Flow, System Registers, and Traps

In straight-line code, `PC` steps by `+4` per instruction, while conditional branches, subroutine calls, and system traps divert execution safely.

### Conditional Branches and Subroutine Jumps

RISC-V provides six B-type branches (`beq`, `bne`, `blt`, `bge`, `bltu`, `bgeu`) with 13-bit even offsets `imm13` (implicit Bit `0 = 0`), plus `jal` (`imm21`) and `jalr` (saving link `cur_pc + 4` in `rd`, usually `ra` / `x1`):

| Mnemonic | Condition & Target Calculation | Alignment & Link Behavior |
| :--- | :--- | :--- |
| **`beq`** / **`bne`** | Branch to `u32(cur_pc + imm13)` if `rs1 == rs2` / `!=` | Alignment checked only when branch is taken |
| **`blt`** / **`bge`**, **`bltu`** / **`bgeu`** | Branch to `u32(cur_pc + imm13)` using signed / unsigned `<` / `>=` | Swapping operands builds `bgt`/`ble`; untaken never traps |
| **`jal`** | Jump to `u32(cur_pc + imm21)`, saving `cur_pc + 4` in `rd` | Traps if `(target & 3) != 0` |
| **`jalr`** | Jump to `u32((rs1_u + imm12) & 0xFFFF_FFFE)` | Clears Bit 0, latches `rs1_u` before writing `rd` |

Starting from `x2 = 0x1000_0000` (`cur_pc = 0`), `jalr x2, 1(x2)` clears Bit 0 to aligned `0x1000_0000` and latches `rs1_u` ahead of writing `x2 = 4`.
By contrast, `jalr x2, 2(x2)` produces misaligned target `0x1000_0002` and traps before modifying `x2`.

### Control Registers and Atomic Trap Choreography

Outside `x0`–`x31`, seventeen 32-bit **Control and Status Registers** (**CSRs**) run in **Machine mode** (RISC-V's highest privilege level, giving system CSRs an `m` prefix).
Most CSRs follow **Write-Any, Read-Legal** (**WARL**) masking, silently clamping writes to legal bit subsets without trapping—except writes to capability register `misa`, which trap by our project rule.
Four 32-bit counter CSRs pair into two 64-bit counters wrapping modulo $2^{64}$: `mcycle`/`mcycleh` counts every stepped cycle (including traps), while `minstret`/`minstreth` counts normally retired instructions.
Trap CSRs hold handler base `mtvec`, scratch swap word `mscratch`, saved PC `mepc`, cause `mcause`, and trap value `mtval` ([Appendix A](../reference/rv32_reference.md#control-and-status-register-csr-map)).

Global **Interrupt Requests** (**IRQs**) preempt execution only when the **Machine Interrupt Enable** (MIE) bit inside Machine Status (`mstatus`) equals `1` and `(mie & mip) != 0`.
Across matching channel positions—Bit 3 software (MSIE / MSIP), Bit 7 timer (MTIE / MTIP via `mtime >= mtimecmp`), and Bit 11 external (MEIE / MEIP)—enable register `mie` gates each pending flag in `mip`.

[`CsrBank.exec_zicsr`](../sim/csrs.py#L188-L216) writes the prior CSR value into `rd` across swaps (`csrrw`/`csrrwi`), bitwise OR sets (`csrrs`/`csrrsi`), and AND-NOT clears (`csrrc`/`csrrci`).
Set/clear variants skip the CSR write whenever `rs1 == 0` or `uimm == 0`, with 5-bit `uimm` packed inside the `rs1` bitfield (`Bits 19..15`) for `*i` ops.
Because `Oracle.step()` increments `minstret` after every retired instruction, `suppress_minstret` blocks that post-step `+1` tick whenever firmware writes `minstret`/`minstreth`:

<!-- book-sync: CsrBank.exec_zicsr['old_val = csr_spec.read'..'return CsrAccessResult'] -->
<<< @/systems/brain/sim/csrs.py#L197-L216

When an enabled interrupt or synchronous fault (`ecall` system call, `ebreak` debug halt, illegal word, misaligned load/store) fires—resolved by the core's fixed trap priority order ([Appendix A](../reference/rv32_reference.md#trap-priority-ranking))—[`CsrBank.take_trap`](../sim/csrs.py#L165-L180) updates CSRs atomically without mutating `x1`–`x31`:
- **Trap Entry**: Hardware saves aligned `cur_pc & 0xFFFF_FFFC` into `mepc` and records `mcause` (Bit 31 = `1` IRQ / `0` exception; `Bits 30..0` = `code`).
  Trap value `mtval` captures the faulting PC/address on fetch or data faults, the bad instruction word on illegal instructions, or `0` on `ecall`/IRQs.
  Hardware copies MIE into **Machine Previous Interrupt Enable** (**MPIE**) and clears `MIE = 0`.
  Control jumps to `base = mtvec & ~3` (Direct `mtvec Bits 1..0 = 0`, or any synchronous exception), or to `base + 4 * code` on interrupts in Vectored `mode = 1`.
- **Trap Return (`mret`)**: Restores MIE from MPIE, sets `MPIE = 1`, and resumes at `mepc & ~3`.

Toggle Timer IRQ vs. `ecall` and Direct vs. Vectored `mtvec` mode to trace every register update across trap entry and `mret` return:

<TrapChoreographyDiagram />

<!-- book-sync: CsrBank.take_trap -->
<<< @/systems/brain/sim/csrs.py#L165-L180

Because asynchronous interrupts preempt code unpredictably without obeying ABI caller/callee rules, an **Interrupt Service Routine** (**ISR**) must leave interrupted registers unchanged.
Running `csrrw sp, mscratch, sp` exchanges `sp` (`x2`) with a pre-loaded handler stack pointer atomically without clobbering any register beforehand.
The handler saves touched `x1`–`x31` registers on that stack, clears its interrupt (or advances `mepc` by `+4` past synchronous `ecall`), restores them, and swaps `sp` and `mscratch` back before `mret`.
Remaining system/ordering ops—`ebreak` (`halted = True`), wait-for-interrupt `wfi` (step no-op), and ordering barriers `fence`/`fence.i`—share `opcode` `0x73` and `0x0F` ([Appendix A](../reference/rv32_reference.md#primary-7-bit-opcode-partition)).

**Takeaway**: Atomic `csrr*` instructions and single-step trap updates isolate exceptions and interrupts without corrupting live program registers.

## 7. Custom Neural Multiply-Accumulate Extension

Running real-time neural balance control inside our 20 ms (1,000,000-cycle at 50 MHz) frame budget relies on dense dot products $c + \sum_j a_j b_j$.

### Fixed-Point Q15 Quantization and BRAM Budget

Our quadruped's neural **Multi-Layer Perceptron** (**MLP**) maps 48 sensor inputs through hidden layers of width 128 and 128 down to 12 joint commands, totaling $48 \times 128 + 128 \times 128 + 128 \times 12 = 24{,}064$ weights.
Storing 24,064 signed 16-bit weights takes 48,128 bytes (47.0 KB) inside our 64 KB on-chip BRAM.
The remaining 17.0 KB holds dual ping-pong activation buffers, biases, sensor telemetry, and the `sp` call stack, keeping the entire control pass free of external SDRAM waits.

To evaluate fractional network weights without floating-point hardware, values scale into signed 16-bit **Q15 fixed-point** integers: Bit 15 carries sign weight $-1$ and low 15 bits carry steps of $2^{-15}$, encoding reals $w \in [-1.0,\; 1 - 2^{-15}]$ via `w_q15 = round(w * 2**15)`.
Multiplying two Q15 operands yields a Q30 product ($2^{-30}$ scale) accumulated in signed 32-bit precision before arithmetic right shifting by 15 (`srai`) to recover Q15 outputs.

### Saturating Clamping and Dual-Lane Datapath

Two physical constraints on FPGA silicon shape our custom **Apex Neural Multiply-Accumulate** (**Xapex**) extension (`opcode` `0x0B`, `funct7` `0x00`; non-standard):
1. **Two-Read, One-Write (2R1W) Operand Budget & Clamping**: Standard RISC-V instructions read at most two source registers (`rs1`, `rs2`) and write one (`rd`) per step.
   As [Chapter 1](01_digital_silicon_and_fpga_architecture.md#addressable-memory-arrays-and-multi-port-scaling) showed, supporting a third simultaneous read port balloons storage area, so `brain` keeps a dedicated signed 32-bit accumulator (`self.mac_acc`).
   Overflow clamps to $[\texttt{INT32\_MIN}, \texttt{INT32\_MAX}]$ via [`sat32`](../sim/isa.py#L89-L95) instead of wrapping $+2^{31}-1$ violently negative:

<!-- book-sync: sat32 -->
<<< @/systems/brain/sim/isa.py#L89-L95

2. **Twin 16-Bit Lanes Inside `18x18` DSP Slices**: FPGA **Digital Signal Processing** (**DSP**) blocks ([Chapter 1](01_digital_silicon_and_fpga_architecture.md#whole-chip-floorplan-and-compilation-flow)) provide hardwired 18-bit × 18-bit multipliers (`18x18`, fitting 16-bit signed inputs with margin).
   Packing two weights `(a1, a0)` and inputs `(b1, b0)` feeds dual **Single Instruction, Multiple Data** (**SIMD**) multipliers in parallel.
   Helpers [`s16`](../sim/isa.py#L84-L86) and [`unpack_i16_pair`](../sim/isa.py#L114-L116) extract each signed 16-bit lane uniformly:

<!-- book-sync: s16 -->
<<< @/systems/brain/sim/isa.py#L84-L86

Four `funct3` selectors implement dual-lane accumulation (`mac` `0`: keep `mac_acc`, `clr = 0`), reset-and-accumulate (`mac.clr` `1`: zero base, `clr = 1`), preload (`mac.set` `2`), and read (`mac.get` `3`).
Each instruction updates or preserves `mac_acc` (`mac.set` loads `d.rs1_s`) and writes `u32(mac_acc)` back to `rd` (`x0` protected; [Appendix A](../reference/rv32_reference.md#custom-xapex-simd-neural-instructions-opcode-0x0b-non-standard)):

<!-- book-sync: Oracle._exec_mac['if d.funct3 in (MacFunct3.ACC, MacFunct3.CLR):'..'return ExecOutcome(rd=d.rd'] -->
<<< @/systems/brain/sim/oracle.py#L749-L756

Trace halfword slicing (`a0/b0` low, `a1/b1` high), dual multipliers, `0` vs. `mac_acc` reset multiplexer (`clr`), scalar `mac.set`/`mac.get` paths, clamping, and `x0` writeback across all four instructions:

<XapexMacDatapath />

Evaluating `mac.clr x3, x1, x2` on `x1 = 0x0003_FFFE` (`+3, -2`) and `x2 = 0x0005_0004` (`+5, +4`) computes `(-2)(4) + (3)(5) = 7` into both `mac_acc` and `x3`.
Preloading a bias via `mac.set x0, x10` (or clearing via `mac.clr` on pair 0) shrinks the inner loop from 18 base RV32IM instructions per pair (halfword unpacking, two multiplies, software saturation clamping, and loop updates) to 7 (`2.6x` fewer ops).
Here is the resulting seven-instruction dot-product kernel (reading final output with `mac.get`; saturation bounds live in [Derivations](#first-step-saturation-and-accumulation-order)):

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

**Takeaway**: Packing dual Q15 lanes into one saturating SIMD `mac` instruction cuts inner neural loop size `2.6x` while keeping weights, activations, and stack inside 64 KB on-chip BRAM.

## 8. Unified Decoding and Lockstep Verification

Closing the architectural contract guarantees every 32-bit word decodes deterministically and specifies exactly how hardware lockstep verification compares [`Oracle.step()`](../sim/oracle.py#L761-L801).

### Deterministic Decode and Pre-Fetch Priority

All twelve legal primary 7-bit opcodes ending in `0b11` partition the `0x00`–`0x7F` opcode space with zero overlap ([Appendix A](../reference/rv32_reference.md#primary-7-bit-opcode-partition)), trapping every unassigned encoding with illegal-instruction cause code `2`.
At every step inside [`Oracle.step()`](../sim/oracle.py#L761-L801), the simulator advances `mcycle`/`mtime`, arbitrates pending IRQs (`MEIP > MSIP > MTIP`), and verifies 4-byte `PC` alignment ahead of instruction fetch:

<!-- book-sync: Oracle.step['cur_pc = self.pc'..'insn = fetched'] -->
<<< @/systems/brain/sim/oracle.py#L763-L774

Legality checks and CSR permissions execute before mutating architectural state, leaving `x1`–`x31`, `mac_acc`, memory, and `minstret` untouched on traps so `(mcycle - minstret) mod 2**64` tracks trap count absent manual CSR writes ([`Oracle.step()`](../sim/oracle.py#L761-L801)).

### StepTrace Observability Tradeoff

Checking all 32 registers, all CSRs, `mac_acc`, and 48 MB of memory after every cycle would make simulation unacceptably slow.
Instead, [`StepTrace`](../sim/oracle.py#L257-L278) logs only the observable per-step transition delta—keeping lockstep comparison work $O(1)$ per instruction as a deliberate bandwidth tradeoff:

<!-- book-sync: StepTrace -->
<<< @/systems/brain/sim/oracle.py#L257-L278

Each `StepTrace` receipt checks control flow, register writebacks, bus transfers, and traps immediately while deferring internal CSR and `mac_acc` mutations until readback:

| Trace Fields | Normal Retirement | Trap / Interrupt | What It Checks vs. Defers |
| :--- | :--- | :--- | :--- |
| `pc`, `insn`, `next_pc` | Current PC, word, and next address | Preempted/faulting `pc`, `insn` (`0` on IRQ/fetch fault), and `mtvec` target | Checks sequential flow, jumps, and vector dispatch immediately |
| `rd`, `rd_val` | Written register and `u32` value (`0` for `x0`) | `0` and `0` (registers frozen) | Verifies integer/load writebacks and `x0` protection immediately |
| `mem_addr`, `mem_val`, `mem_write` | Bus address, byte/half/word value, direction | `None`, `None`, `False` | Verifies data transfers immediately; internal CSRs & `mac_acc` check on readback |
| `trap_cause`, `interrupt` | `None`, `False` | `mcause` word and IRQ boolean | Verifies trap priority immediately across synchronous vs. IRQ faults |

Under this observability boundary, `StepTrace` verifies every register writeback, bus transfer, and `PC` jump immediately at step $t$.
Internal mutations to CSRs (`mscratch`, `mie`, `mtvec`) and `mac_acc` are omitted from the receipt until a subsequent `csrr*`, `mac.get`, non-`x0` `mac` writeback, or trap reads them back.

Step through Reset and subroutine call/return (`jal`/`jalr` with `x0` discard), little-endian byte lanes, `ecall` vs. pre-fetch Timer IRQ preemption, and saturating `mac` instructions to inspect live `StepTrace` receipts:

<OracleStepTracer />

**Takeaway**: Deterministic decode partitions and `StepTrace` per-step deltas verify hardware fetch, writeback, memory transfers, and traps in constant work per step, surfacing internal CSR/MAC state on subsequent readbacks.

## Key Ideas

Core architectural contracts and arithmetic invariants established by our software oracle:

- **Program before hardware**: Every RV32IM instruction transition $S_{t+1} = \texttt{step}(S_t)$ is specified and tested in sequential Python (`oracle.py`) independently of physical cycle timing.
- **Modular two's-complement unity**: Because $U_N(b) \equiv S_N(b) \pmod{2^N}$, a single binary adder, subtractor (`a + ~b + 1`), and left shifter handle signed and unsigned integers alike.
- **Stationary decoding columns**: Pinning `rs1`, `rs2`, `rd`, and `Bit 31` of `insn` lets hardware read registers while decoding `opcode`, while `sign_extend` (`(v ^ s) - s`) preserves exact values across widths.
- **Right shifts and division**: Logical and arithmetic right shifts compute exact floor division $\lfloor x / 2^k \rfloor$, whereas RV32M `div`/`rem` truncate toward zero and return deterministic non-trapping zero-divisor outputs (`0xFFFF_FFFF` and dividend).
- **MMIO prefix decoding and atomic races**: Power-of-two aligned regions eliminate bus subtractors (`addr >> K == B >> K`), while a three-read retry loop prevents `mtime` tearing and ordered three-word writes keep `mtimecmp` safe.
- **Q15 neural packing and `StepTrace` deltas**: Dual-lane `16x16` SIMD `mac` cuts loop ops `2.6x` inside 64 KB BRAM, while 10-field `StepTrace` receipts check per-step deltas in $O(1)$ work.

## Check Your Understanding

Verify your grasp of each architectural mechanism by answering these questions against the linked section:

1. Why can a single hardware adder/subtractor (`a + ~b + 1`) serve both unsigned and two's-complement arithmetic modulo $2^{32}$, unlike naive sign-magnitude? ([Unified Addition, Negation, and Subtraction](#unified-addition-negation-and-subtraction))
2. Why does naively placing `Bits 31..12` of `X` into `lui` and `Bits 11..0` into `addi` fail whenever `Bit 11` of `X` equals `1`, and how does `+0x800` fix it? ([Full 32-Bit Constant Construction](#full-32-bit-constant-construction))
3. Why does dividing `-7` by `3` return different quotients and remainders in Python (`//`, `%`) versus RISC-V `div`/`rem`, and why does divide-by-zero return `0xFFFF_FFFF` without trapping? ([Full 64-Bit Multiplication and Truncating Division](#full-64-bit-multiplication-and-truncating-division))
4. Why does firmware wrap 64-bit `mtime` reads inside a three-load retry loop (`hi1`, `lo`, `hi2`) across our 32-bit bus? ([Monotonic Timer and Serial Console](#monotonic-timer-and-serial-console))
5. Why must an interrupt handler preserve touched general-purpose registers (`x1`–`x31`) and use `mscratch` to swap its stack pointer `sp`? ([Control Registers and Atomic Trap Choreography](#control-registers-and-atomic-trap-choreography))
6. Which architectural states are verified immediately on every `StepTrace` receipt versus checked later upon readback? ([StepTrace Observability Tradeoff](#steptrace-observability-tradeoff))

## Derivations

Formal proofs for the secondary bounds and identities referenced in Sections 2 through 7 are collected here for completeness.

### Bijection Uniqueness of Unsigned Numbers

Two distinct $N$-bit patterns $a \neq b$ must differ at some highest wire index $k$ (assuming $a_k = 1$ and $b_k = 0$ with $a_i = b_i$ for $i > k$).
Even if $b$ sets all lower wires $k-1..0$ to `1` while $a$ clears them to `0`, $a$ exceeds $b$ by at least $2^k - \sum_{i=0}^{k-1} 2^i = 2^k - (2^k - 1) = 1 > 0$.
Because $U_N$ maps $2^N$ distinct inputs injectively into the $2^N$ integers of $[0, 2^N - 1]$, $U_N$ is a bijection.

### Telescoping Column Carry Sum

Multiplying $a_i + b_i + c_i = s_i + 2c_{i+1}$ by $2^i$ and summing across $0 \le i < N$ moves internal carries $c_1 2^1 \dots c_{N-1} 2^{N-1}$ identically onto both sides (`c_0 = 0`), leaving only final carry-out $c_N$:

$$\begin{aligned}
\sum_{i=0}^{N-1} (a_i + b_i + c_i) 2^i &= \sum_{i=0}^{N-1} s_i 2^i + \sum_{i=0}^{N-1} c_{i+1} 2^{i+1} \\
U_N(a) + U_N(b) &= c_N \cdot 2^N + U_N(s)
\end{aligned}$$

### Modular Congruence Preservation and Unique-in-Window Lemma

Any two integers inside an $m$-wide window $[a, a + m - 1]$ have difference strictly less than $m$, so divisibility by $m$ forces $|x - y| = 0$ ($x = y$).
For congruence arithmetic, substituting $x = x' + k_1 m$ and $y = y' + k_2 m$ leaves every cross term divisible by $m$:

$$\begin{aligned}
x \pm y &= (x' \pm y') + (k_1 \pm k_2)m \equiv x' \pm y' \pmod{m} \\
x \cdot y &= x' y' + (k_1 y' + k_2 x' + k_1 k_2 m)m \equiv x' y' \pmod{m}
\end{aligned}$$

### Exactness Bounds for Sign-Agnostic Left Shifts

For any integer shift $0 \le k < N$, bits shifted past index $N-1$ carry multiples of $2^N$ that vanish modulo $2^N$:

$$U_N(a \ll k) = 2^k U_N(a) - 2^N \sum_{i=N-k}^{N-1} a_i 2^{i+k-N} \equiv 2^k U_N(a) \pmod{2^N}$$

For signed $S_N$, when all $k$ dropped top bits equal the surviving sign bit $s = a_{N-1-k}$, those $k + 1$ upper bits collapse onto $-s \cdot 2^{N-1-k}$:

$$-s \cdot 2^{N-1} + s\sum_{i=N-1-k}^{N-2} 2^i = -s \cdot 2^{N-1-k} \implies S_N(a) \in \left[-2^{N-1-k},\; 2^{N-1-k} - 1\right]$$

By the Unique-in-Window Lemma, $2^k S_N(a) \in [-2^{N-1}, 2^{N-1} - 1]$ equals $S_N(a \ll k)$ without overflow.

### Correctness of Bitwise Sign Extension

Writing a $k$-bit integer as $v = b_{k-1} s + L$ with $s = 2^{k-1}$ and low bits $L \in [0, s - 1]$ replaces $b_{k-1}$ with $1 - b_{k-1}$ on XOR by $s$:

$$(v \oplus s) - s = (1 - b_{k-1}) s + L - s = -b_{k-1} s + L = S_k(v)$$

### Upper-Half Product Bounds

Substituting extrema across $S_{32} \in [-2^{31}, 2^{31}-1]$ and $U_{32} \in [0, 2^{32}-1]$ shows every 64-bit product $P$ fits inside its exact 64-bit range (needing no 64-bit saturation for upper `Bits 63..32`):
- `mulh`: $P \in [-2^{62} + 2^{31},\; 2^{62}]$, inside $[-2^{63}, 2^{63}-1]$.
- `mulhsu`: $P \in [-2^{63} + 2^{31},\; (2^{31}-1)(2^{32}-1)]$, inside $[-2^{63}, 2^{63}-1]$.
- `mulhu`: $P \in [0,\; (2^{32}-1)^2]$, inside $[0, 2^{64}-1]$.

### Power-of-Two Address Prefix Equivalence

For aligned base $B = m \cdot 2^K$ with integer $m = B \gg K$, the unsigned floor identity $\lfloor a / 2^K \rfloor = a \gg K$ equates range bounds directly to prefix equality:

$$B \le a < B + 2^K \iff m \cdot 2^K \le a < (m + 1) \cdot 2^K \iff (a \gg K) = m = (B \gg K)$$

### First-Step Saturation and Accumulation Order

With each 16-bit signed lane in $[-2^{15}, 2^{15}-1]$, single-lane products obey $(-2^{15})(2^{15}-1) \le p_i \le (-2^{15})^2 = +2^{30}$.
When `mac.clr` starts from `0`, the minimum sum is $-2^{31} + 2^{16} > \texttt{INT32\_MIN}$ (never saturates negative) while the unique maximum $+2^{30} + 2^{30} = 2^{31} = \texttt{INT32\_MAX} + 1$ occurs only at (`0x8000_8000`, `0x8000_8000`).
Over multiple steps, clamping per step discards intermediate excess (`sat32(sat32(INT32_MAX - 255 + 500) - 400) = INT32_MAX - 400` versus `INT32_MAX - 155` if `-400` runs first), making saturating `mac` order-sensitive.
