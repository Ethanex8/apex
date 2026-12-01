# Chapter 1 Instruction Set Architecture

Every program running on a robot reduces to 32-bit binary words (**machine code**) moving between processor storage and memory addresses.
The `brain` processor contract defines those binary encodings, storage rules, memory windows, and trap handlers in [`oracle.py`](../sim/oracle.py) and tests them in [`test_oracle.py`](../tb/test_oracle.py).

## 1. Software Golden Reference Models

Testing a processor chip with hand-written checks quickly fails: nobody can track millions of register states across branches, timers, and interrupts by hand.
Before building hardware, processor teams therefore write a sequential software specification called a **golden reference model**, or **oracle**.
Once verified on its own, that oracle generates exact expected states automatically for any compiled machine-code program.

### Instruction Set Architecture Boundaries

A processor core (**Central Processing Unit**, or **CPU**) is described in a **Hardware Description Language** (**HDL**) such as SystemVerilog.
That description configures onto a reprogrammable **Field-Programmable Gate Array** (**FPGA**) chip as a **softcore processor**.
Between ticks of a periodic **clock**, storage cells called **flip-flops** update the chip's wires in parallel at every **clock cycle**.

The contract separating compiled software from physical chip wiring is the **Instruction Set Architecture** (**ISA**).
An ISA specifies only what machine-code programs observe between completed instructions:
1. **Architectural State**: Fast on-chip storage (**registers**), the current instruction address, memory bytes, and peripheral device state preserved across instructions.
2. **Binary Instruction Encoding**: Fixed 32-bit wire fields packing an operation code, register indices, and constants into one hardware **word**.
3. **Atomic Step Outcomes**: From any architectural state $S_t$, [`Oracle.step()`](../sim/oracle.py#L1289-L1329) produces the next state $S_{t+1} = \texttt{step}(S_t)$ as one indivisible outcome:
   - **Normal Retirement**: One instruction completes cleanly, advancing the active instruction address and committing its register or memory writes.
   - **Precise Trap**: A fault or timer/external interrupt (**trap**) aborts partial writes of the current instruction and jumps to a handler address.

Because an ISA intentionally hides internal cycle timing—such as whether division needs 1 or 32 clock cycles—[`oracle.py`](../sim/oracle.py) models execution sequentially instruction by instruction.
Our oracle advances timer models cleanly at those same instruction boundaries, matching the open-standard **Reduced Instruction Set Computer, Fifth Generation** (**RISC-V**) contract.

When our SystemVerilog hardware later compiles into C++ via **Verilator**, the verification harness runs compiled binaries through hardware and oracle in lockstep.
Comparing state receipts after every completed (**retired**) instruction or trap halts simulation on the exact diverging step:

```mermaid
flowchart TD
    PROG["Compiled Program<br/>32-Bit Instructions"]
    PROG --> ORACLE["Python Oracle<br/>Oracle.step()"]
    PROG --> HW["SystemVerilog CPU<br/>Verilator Sim"]
    ORACLE -->|"Expected Receipt"| CMP{"Lockstep Match?"}
    HW -->|"Hardware State"| CMP
    CMP -->|"Any Bit Differs"| BUG["Halt on Exact<br/>Failing Step"]
    CMP -->|"All Match"| PASS["Verified<br/>Equivalence"]
```


## 2. Fixed-Width Binary Arithmetic

In Python, integers grow without bound: evaluating `2**32 + 1` produces a 33-bit number rather than wrapping around to `1`.
Inside silicon, however, a 32-bit register is 32 parallel wires driven by 32 flip-flops.
Our software oracle must reproduce hardware wraparound across all $2^{32} = 4{,}294{,}967{,}296$ distinct bit patterns using strict fixed-width rules.

### Bitwise Wire Gates and Bit Shifts

A hardware register holds an ordered row of `0`/`1` signals numbered **right to left**, matching decimal place values (`1, 10, 100`).
In 4-bit pattern `1011` (`Bits 3..0`), Bit 0 is the rightmost `1` and Bit 3 is the leftmost `1`.
Across $N$ wires, individual bit $b_i \in \{0, 1\}$ is **Bit $i$** ($b_{N-1}..b_0$), and contiguous sub-ranges are **Bits $\text{hi}..\text{lo}$**.

Hardware transforms bit patterns using four **bitwise gates** (`&`, `|`, `^`, `~`) and two **bit shifts** (`<<`, `>>`).
Because Python integers have unlimited width instead of stopping at $N$ bits, evaluating `~0b1011` gives `-12` and `-8 >> 1` gives `-4` in Python.
Therefore, the six fixed-width rules in this table assume every operand and result is masked to an $N$-bit non-negative integer:

| Operator | Syntax | Single-Bit Rule (`0` / `1`) | Fixed-Width Hardware Role |
| :--- | :---: | :--- | :--- |
| **Bitwise AND** | `a & b` | `1` iff both bits equal `1` | Clears bits where selector mask holds `0`, keeping `1` bits |
| **Bitwise OR** | `a \| b` | `1` if either bit equals `1` | Sets flag bits or merges non-overlapping packed fields |
| **Bitwise XOR** | `a ^ b` / $\oplus$ | `1` when input bits differ | Toggles bits paired with `1` and preserves bits paired with `0` |
| **Bitwise NOT** | `~a` / $\bar{a}$ | Flips `0` $\leftrightarrow$ `1` ($\bar{a}_i = 1 - a_i$) | Inverts all $N$ wires (Bits $N-1..0$) in parallel with $N$-bit output masking |
| **Left Shift** | `a << k` / $\ll$ | Slides every bit left by $k$ positions | Discards top $k$ bits and zero-fills low $k$ wires |
| **Right Shift** | `a >> k` / $\gg$ | Slides every bit right by $k$ positions | Discards low $k$ bits and zero-fills upper $k$ wires |

Testing 4-bit rules concretely, `1011 & 0011` clears the top two wires to `0011`, while `1011 << 1` drops the leftmost `1` to give `0110`.
Toggle 4-bit inputs `a` and `b` across these four standard logic gate symbols to inspect parallel hardware outputs and `NOT` masking:

<BitwiseGatePanel />

### Unsigned Binary Integers

Assigning weights $2^0, 2^1, \dots, 2^{N-1}$ right to left maps an $N$-bit word with no sign bit onto non-negative integers.
Programmers group every four wires (0–15) into one base-16 (**hexadecimal**) digit (0–9 or A–F, prefixed `0x` with `_` every four digits).
Three 4-bit examples pair place weights with decimal and hexadecimal values:

| 4-Bit Pattern | Place-Weight Sum | Unsigned Decimal | Hexadecimal |
| :---: | :--- | :---: | :---: |
| `0011` | $0 \cdot 8 + 0 \cdot 4 + 1 \cdot 2 + 1 \cdot 1$ | $3$ | `0x3` |
| `1011` | $1 \cdot 8 + 0 \cdot 4 + 1 \cdot 2 + 1 \cdot 1$ | $11$ | `0xB` |
| `1111` | $1 \cdot 8 + 1 \cdot 4 + 1 \cdot 2 + 1 \cdot 1$ | $15$ | `0xF` |

Concatenating `1011` (`0xB`) and `0101` (`0x5`) thus writes 8-bit `1011_0101` compactly as `0xB5`.
Generalizing to width $N \ge 1$ defines the **unsigned integer interpretation** $U_N(b)$:

$$U_N(b) = \sum_{i=0}^{N-1} b_i \cdot 2^i$$

All zeros give $0$; for all ones, doubling sum $S = \sum_{i=0}^{N-1} 2^i$ yields $2S - S = 2^N - 1$ (15 on 4 bits).
Two distinct $N$-bit patterns never produce the same sum.
At the highest differing wire $k$, the `1` pattern adds $2^k$, exceeding the maximum $2^k - 1$ reachable by all $k$ lower bits combined.
Because $2^N$ bit patterns map injectively into $2^N$ integers in $[0, 2^N - 1]$, $U_N$ is a **bijection** onto $[0, 2^N - 1]$ (`UINT32_MAX = 0xFFFF_FFFF`, equal to $2^{32} - 1$ in [`oracle.py`](../sim/oracle.py)).

### Binary Addition and Carry Propagation

**Binary addition** sums columns right to left from Bit 0, rolling over at $2$ whenever column inputs total $2$ or $3$.
Adding 4-bit `1011` ($11$) and `0111` ($7$) propagates carries across Bits 0..3, spilling Bit 3's **carry-out** ($+16$) and leaving `0010` ($2$).
Toggle inputs in the 4-bit column adder to inspect every carry wire across Bits 0..3:

<BinaryAdditionCarryDiagram />

At column $i$, adding $a_i, b_i \in \{0, 1\}$ with carry-in $c_i \in \{0, 1\}$ ($c_0 = 0$) forms $t_i = a_i + b_i + c_i \in \{0..3\}$.
That column produces sum bit $s_i$ and carry-out $c_{i+1}$ obeying $a_i + b_i + c_i = s_i + 2 c_{i+1}$:
- **No Carry ($t_i \in \{0, 1\}$)**: Column sums $0$ and $1$ write $s_i = t_i$ with $c_{i+1} = 0$.
- **Emit Carry ($t_i \in \{2, 3\}$)**: Column sums $2$ and $3$ write $s_i = t_i - 2$ with $c_{i+1} = 1$.

Multiplying each column identity by $2^i$ and summing across $0 \le i < N$ telescopes internal carries $c_i 2^i$, leaving only total sum and final carry-out $c_N$:

$$\begin{aligned}
\sum_{i=0}^{N-1} (a_i + b_i + c_i) 2^i &= \sum_{i=0}^{N-1} s_i 2^i + \sum_{i=0}^{N-1} c_{i+1} 2^{i+1} \\
U_N(a) + U_N(b) &= c_N \cdot 2^N + U_N(s)
\end{aligned}$$

Because an $N$-bit register has only $N$ wires (`Bits N-1..0`), final carry-out $c_N$ ($+2^N$) drops off the left end.

### Modular Rings and Congruence

Fixed-width arithmetic wraps like a circular dial: stepping past slot 15 on a 16-slot dial returns to 0, just as a 12-hour wall clock wraps past 12.
On 4 bits, $11 + 7 = 18$ completes one 16-slot lap plus 2 ($18 = 1 \cdot 16 + 2$), while stepping backward 5 from 0 lands on 11 ($-5 = (-1) \cdot 16 + 11$).

**Euclidean division** splits any integer $x \in \mathbb{Z}$ by positive modulus $m > 0$ into unique integer quotient $q$ and non-negative slot remainder $r = x \bmod m$:

$$x = q \cdot m + r, \qquad 0 \le r < m, \qquad x \bmod m = r$$

Setting $m = 2^N$ leaves exact wire remainder $r = x \bmod 2^N \in [0, 2^N - 1]$ ($18 \bmod 16 = 2$ on 4 bits).
Around this $m$-slot cycle (**modular ring** $\mathbb{Z}_m$), integers sharing remainder $r$ form one **residue class** and are **congruent** ($a \equiv b \pmod{m}$, meaning $a - b = km$ for some integer $k$).

<UnsignedClockRing />

Notice a key property (**Unique-in-Window Lemma**): any $m$ consecutive integers $[a, a + m - 1]$ visit each ring slot once.
Two integers inside one $m$-wide window differ by strictly less than $m$, so $x \equiv y \pmod{m}$ inside $[a, a + m - 1]$ forces exact equality $x = y$.

Congruence passes cleanly through `+`, `-`, and `*`.
Writing $x = x' + k_1 m$ and $y = y' + k_2 m$ keeps every cross term a multiple of $m$:

$$\begin{aligned}
x \pm y &= (x' \pm y') + (k_1 \pm k_2)m \equiv x' \pm y' \pmod{m} \\
x \cdot y &= x' y' + (k_1 y' + k_2 x' + k_1 k_2 m)m \equiv x' y' \pmod{m}
\end{aligned}$$

For example, $19 \equiv 3$ and $14 \equiv -2 \pmod{16}$ satisfy $19 + 14 = 33 \equiv 3 + (-2) = 1$ and $19 \cdot 14 = 266 \equiv -6 \equiv 10 \pmod{16}$.
In practice, modular substitution obeys one rule and three limits:

| Congruence Rule | Requirement | Valid vs. Broken Substitution |
| :--- | :--- | :--- |
| **Substitution Rule** | Swap congruent values under one shared modulus $m$ across $+$, $-$, $\times$ | Swapping $14 \to -2 \pmod{16}$ preserves sums and products |
| **Shared Modulus Limit** | Never mix terms congruent under different moduli | Replacing $14 \equiv 2 \pmod{12}$ inside mod 16 breaks $19 + 14 \equiv 1 \not\equiv 5 \equiv 3 + 2$ |
| **Division Limit** | Dropping division remainders breaks congruence | Dividing $17 \equiv 1 \pmod{16}$ by $5$ gives quotients $3 \not\equiv 0$ |
| **Cancellation Limit** | Dividing both sides by factor sharing divisor $> 1$ with $m$ breaks congruence | $6 \cdot 5 \equiv 6 \cdot 13 \pmod{16}$ yet $5 \not\equiv 13$ ($\gcd(6, 16) = 2$) |

### Two's Complement Signed Integers

Control software needs signed integers for negative velocity errors or reverse motor torque.
A naive sign flag (**sign-magnitude**) creates two zeros (`0000`, `1000`) and breaks binary addition (`+3 + (-5)` becomes `0011 + 1101 = 0000`).
**Two's complement** avoids both flaws by reading top-half clock slots counter-clockwise from zero: reading any 4-bit slot $u \ge 8$ as $u - 16$ maps `1111` to $-1$, `1011` to $-5$, and `1000` to $-8$.
Algebraically, lower wires keep weights $+2^0..+2^{N-2}$ while the top wire (**Most Significant Bit**, or MSB, at Bit $N - 1$) takes weight $-2^{N-1}$.

Generalizing that negative MSB weight defines the **signed two's-complement interpretation** $S_N(b)$ for width $N \ge 1$:

$$S_N(b) = -b_{N-1} \cdot 2^{N-1} + \sum_{i=0}^{N-2} b_i \cdot 2^i$$

Adding `0101` ($+5$) and `0100` ($+4$) steps clockwise past the $+7 \to -8$ seam (`0111 -> 1000`) and wraps to `1001` ($-8 + 1 = -7$), demonstrating **signed overflow** while keeping addition modulo 16 exact.
Explore both unsigned ($0..15$) and signed ($-8..+7$) readings ($U_4$ and $S_4$) on the shared wheel:

<ModularRingAdder />

When $b_{N-1} = 0$, the lower $N - 1$ wires span $[0, 2^{N-1} - 1]$ with unique zero `00...0`.
When $b_{N-1} = 1$, shifting by $-2^{N-1}$ spans $[-2^{N-1}, -1]$, making $S_N$ a bijection onto $[-2^{N-1}, 2^{N-1} - 1]$.
In [`oracle.py`](../sim/oracle.py), `INT32_MIN = -(1 << 31)` (`0x8000_0000`) and `INT32_MAX = (1 << 31) - 1` (`0x7FFF_FFFF`) mark those 32-bit bounds.

Because Python integers have unbounded bits above Bit 31, [`oracle.py`](../sim/oracle.py) masks intermediate results with `MASK32 = 0xFFFF_FFFF`.
Masking clears Bit 32 upward—stripping every multiple of $2^{32}$—and leaves exact residue $x \bmod 2^{32} \in [0, 2^{32} - 1]$.
For instance, `-5 & 0xFFFF_FFFF` returns `0xFFFF_FFFB`, and `0x1_0000_0002 & 0xFFFF_FFFF` returns `2` inside [`u32`](../sim/oracle.py#L296-L298):

<!-- book-sync: u32 -->
<<< @/systems/brain/sim/oracle.py#L296-L298

### Unified Addition, Negation, and Subtraction

Comparing $U_N(b)$ and $S_N(b)$ on the same pattern explains why one hardware adder handles unsigned and signed math alike.
Because the lower $N - 1$ bits match, $U_N(b)$ and $S_N(b)$ differ only by the top wire ($+2^{N-1}$ vs. $-2^{N-1}$, a total gap of $b_{N-1} 2^N$):

$$S_N(b) = U_N(b) - b_{N-1} \cdot 2^N \;\implies\; U_N(b) \equiv S_N(b) \pmod{2^N}$$

Both readings of *every* $N$-bit word share the exact same ring slot modulo $2^N$.
By the Unique-in-Window Lemma and congruence invariance, three arithmetic rules reuse identical binary wiring:
1. **Sign-Agnostic Addition and Subtraction**: Wrapping unsigned arithmetic modulo $2^N$ computes exact signed sums and differences modulo $2^N$.
   On 4-bit `1011` ($11$ unsigned, $-5$ signed) and `1110` ($14$ unsigned, $-2$ signed), addition produces `1001` and subtraction produces `1101` under both readings.
2. **Negation via Invert Plus One**: Flipping all bits (`~b`) yields $(2^N - 1) - U_N(b)$, so adding $1$ yields $2^N - U_N(b) \equiv -S_N(b) \pmod{2^N}$.
   On 4 bits, flipping $+5$ (`0101`) to `1010` and adding `0001` gives $-5$ (`1011`), while negating $-8$ (`1000`) yields $+8$, wrapping back onto $-8$.
3. **Subtraction via Invert Plus One**: Computing `a + (~b) + 1` adds $U_N(a)$ onto $2^N - U_N(b)$ by substituting Item 2:

   $$U_N(a) + U_N(\bar{b}) + 1 = U_N(a) + (2^N - U_N(b)) \equiv S_N(a) - S_N(b) \pmod{2^N}$$

   For `1011 - 1110`, inverting `~1110 = 0001` computes `1011 + 0001 + 0001 = 1101` ($13$ unsigned, $-3$ signed) with one carry-in `+1`.

This table traces the shared 4-bit add and subtract outputs side by side:

| Operation & Reading | Exact Calculation | Modulo-16 Residue | 4-Bit Output |
| :--- | :--- | :---: | :---: |
| Unsigned add $U_4(+)$ | $11 + 14 = 25$ | $9$ | `1001` |
| Signed add $S_4(+)$ | $(-5) + (-2) = -7$ | $9$ | `1001` |
| Unsigned sub $U_4(-)$ | $11 - 14 = -3$ | $13$ | `1101` |
| Signed sub $S_4(-)$ | $(-5) - (-2) = -3$ | $13$ | `1101` |

One modular wrapping adder therefore satisfies unsigned add, signed add, unsigned subtract, signed subtract, and two's-complement negation without splitting instructions by sign.

### Sign-Agnostic Left-Shift Scaling

Zero-filling **left shift** ($a \ll k$ for $0 \le k < N$) scales both unsigned and signed operands by $2^k$ modulo $2^N$.
Shifting 4-bit `1011` ($11$ unsigned, $-5$ signed) left by $1$ drops Bit 3 and fills Bit 0 with `0` to give `0110` ($22 \equiv -10 \equiv 6 \pmod{16}$).
Algebraically, bits shifted past Bit $N - 1$ contribute multiples of $2^N$ that vanish modulo $2^N$:

$$U_N(a \ll k) = 2^k U_N(a) - 2^N \sum_{i=N-k}^{N-1} a_i 2^{i+k-N} \equiv 2^k U_N(a) \pmod{2^N}$$

Because $U_N \equiv S_N \pmod{2^N}$, the same shift also satisfies $S_N(a \ll k) \equiv 2^k S_N(a) \pmod{2^N}$.
Combining congruence with the **Unique-in-Window Lemma** states exactly when left shifts are overflow-free:
- **Unsigned Exactness**: When all $k$ dropped top bits equal `0`, $0 \le U_N(a) < 2^{N-k}$, so $2^k U_N(a) \in [0, 2^N - 1]$ fits in window and equals $U_N(a \ll k)$.
- **Signed Exactness**: When all $k$ dropped top bits equal incoming sign bit $s = a_{N-1-k}$, top bits collapse onto $-s \cdot 2^{N-1-k}$ across all $0 \le k < N$:

  $$\begin{aligned}
  -s \cdot 2^{N-1} + s\sum_{i=N-1-k}^{N-2} 2^i &= -s \cdot 2^{N-1-k} \\
  S_N(a) = -s \cdot 2^{N-1-k} + \sum_{i=0}^{N-2-k} a_i 2^i &\in \left[-2^{N-1-k},\; 2^{N-1-k} - 1\right]
  \end{aligned}$$

  True product $2^k S_N(a)$ therefore fits inside $[-2^{N-1}, 2^{N-1} - 1]$, where the Unique-in-Window Lemma forces exact equality $S_N(a \ll k) = 2^k S_N(a)$.

On 4 bits, `1101` ($-3$, top two bits equal `11`) shifts left by 1 to exact $-6$ (`1010`), whereas `1001` ($-7$, top bits `10` differ) wraps $-14$ onto $+2$ (`0010`).
Unlike left shifts, operations that break modular congruence must split by signedness in Section 4.


## 3. Core Registers and Instruction Encoding

With fixed-width arithmetic established, we define core CPU storage from [`Oracle.reset()`](../sim/oracle.py#L898-L923) and pack operations into 32-bit machine words.
Separating registers and instruction formats from memory and timers keeps instruction decoding self-contained.

### Program Counter and Hardwired Zero Register

Because main memory stores individual bytes and each instruction occupies 4 bytes (32 bits), consecutive straight-line instructions sit 4 byte addresses apart.
Core integer execution revolves around two fast storage structures inside the CPU:
1. **Program Counter** (**PC**): `self.pc`, one 32-bit register holding the byte address of the next instruction (`self.pc + 4` in sequential code).
2. **General-Purpose Register File**: `self.regs`, 32 integer registers named `x0` through `x31` (128 bytes total).

Choosing 32 registers rather than 8 or 256 balances storage speed against instruction bits: naming one register needs $\log_2(32) = 5$ bits.
Specifying one destination (`rd`) and two sources (`rs1`, `rs2`) spends $3 \times 5 = 15$ bits, leaving 17 bits for opcodes and constants.

In human-readable **assembly syntax**, integer instructions list destination `rd` first, followed by inputs `rs1` and `rs2` (or constant `imm`), such as `add x5, x6, x7` or `addi x5, x0, -5`.
By ISA contract, reading `x0` always returns `0`, and any write to `rd == 0` is discarded cleanly in [`Oracle._set_reg`](../sim/oracle.py#L1049-L1055):

<!-- book-sync: Oracle._set_reg -->
<<< @/systems/brain/sim/oracle.py#L1049-L1055

Hardwiring `x0` to zero lets assembly express copying (`addi x5, x6, 0`), clearing (`addi x5, x0, 0`), and negation (`sub x5, x0, x6`) using standard instructions.

### Instruction Set Extensions and Families

Our `brain` processor runs the standard **32-bit Base Integer** set (**RV32I**) paired with **Integer Multiply and Divide** (**RV32M**).
Standard **Control and Status Register Extension** (**Zicsr**) adds system-state operations, while project-specific **Xapex** adds a custom neural multiply-accumulate unit (**not part of standard RISC-V**):

| Group | Standard / Extension | Functional Category | Everyday Programming Role |
| :---: | :--- | :--- | :--- |
| **1** | Standard RV32I | **Integer Arithmetic, Shifts, and Constants** | Integer math, bit masks, shifts, comparisons, and 32-bit constants |
| **2** | Standard RV32M | **Hardware Multiply and Divide** | Full 64-bit integer products plus 32-bit quotients and remainders |
| **3** | Standard RV32I | **Memory Loads and Stores** | Reading and writing 8-, 16-, and 32-bit values in memory and peripheral registers |
| **4** | Standard RV32I | **Conditional Branches and Jumps** | Loops, `if`/`else` tests, direct calls, and function pointers |
| **5** | Standard Zicsr + RV32I | **System and Control Registers** | System calls, breakpoints, interrupt masks, and cycle counters |
| **6** | Custom Xapex (non-standard) | **Custom Neural Multiply-Accumulate** | Dual-lane clamped 16-bit dot products for robot control |

### Bitfield Layouts and Offset Reach

Every standard 32-bit instruction word `insn` ends its 7-bit **operation code** (`opcode`, `insn[6..0]`) with `0b11`, reserving other 2-bit endings for 16-bit compressed encodings.
Alongside `opcode`, instructions use secondary selectors `funct3` (`insn[14..12]`) and `funct7` (`insn[31..25]`) to choose specific operations.
Six standard bitfield layouts (**Register** / R-type, **Immediate** / I-type, **Store** / S-type, **Branch** / B-type, **Upper** / U-type, **Jump** / J-type) pack all selectors, registers, and constants across Bits 31..0.
Each format pairs one software addressing pattern with one constant bit packing across `insn[31..0]`:

| Format | Software Role | Register & Selector Columns | Signed Reach & Mapping Across `insn[31..0]` |
| :---: | :--- | :--- | :--- |
| **R-Type** | Register arithmetic, multiply/divide, and Xapex (`rs1`, `rs2` $\to$ `rd`) | `funct7` (31..25), `rs2` (24..20), `rs1` (19..15), `funct3` (14..12), `rd` (11..7) | No embedded constant |
| **I-Type** | Immediate math, loads, and indirect jumps (`rs1 + imm`) | `rs1` (19..15), `funct3` (14..12), `rd` (11..7) | 12-bit signed ($[-2{,}048, +2{,}047]$): Bits 11..0 $\to$ `31..20` |
| **S-Type** | Stores (`rs2` $\to$ `mem[rs1 + imm]`) | `rs2` (24..20), `rs1` (19..15), `funct3` (14..12) | 12-bit signed ($[-2{,}048, +2{,}047]$): `11..5 -> 31..25`, `4..0 -> 11..7` |
| **B-Type** | Conditional branches (`PC + offset`) | `rs2` (24..20), `rs1` (19..15), `funct3` (14..12) | 13-bit even ($[-4{,}096, +4{,}094]$): `12 -> 31`, `10..5 -> 30..25`, `4..1 -> 11..8`, `11 -> 7` |
| **U-Type** | Load upper 20 bits (`payload << 12`) | `rd` (11..7) | 20-bit upper slice: Bits 31..12 $\to$ `31..12` |
| **J-Type** | Direct jump (`PC + offset`, storing return link `PC + 4`) | `rd` (11..7) | 21-bit even ($[-1{,}048{,}576, +1{,}048{,}574]$): `20 -> 31`, `10..1 -> 30..21`, `11 -> 20`, `19..12 -> 19..12` |

Why do B-type, S-type, and J-type layouts scramble offset bits across the 32-bit word instead of packing them contiguously?
Two hardware rules explain the scrambling:
1. **Pinned Decoder Columns**: Keeping `rs1`, `rs2`, `rd`, and the immediate sign wire (`insn[31]`) stationary across every format lets hardware extract them before decoding `opcode`.
   Sharing `insn[31]` as the sign wire and reusing middle slices between S/B and U/J formats keeps instruction decoders tiny.
2. **Dropped Zero Bit on Even Offsets**: Because optional 16-bit compressed instructions sit on 2-byte addresses, branch and jump offsets always have Bit 0 equal to zero.
   Dropping that implicit `0` doubles B-type and J-type byte reach onto even multiples (13-bit and 21-bit reach from 12 and 20 stored bits), while our 32-bit core enforces 4-byte fetch alignment.

Inspect pinned register columns (`rd`, `rs1`, `rs2`), Bit 31's sign wire (`S`), relocated Bit 11 (`11`), and byte offset slices (`Off`) across all six formats:

<RiscvFormatMatrix />

A worked encoding traces instruction packing and decoding end to end.
Take `addi x5, x0, -5` (I-type: `opcode = 0x13`, `funct3 = 0`, `rs1 = 0`, `rd = 5`, and 12-bit `-5 = 0xFFB`).
Shifting each field into its slot (`(0xFFB << 20) | (5 << 7) | 0x13`) packs the 32-bit word `0xFFB0_0293`.
Notice R-type `add x5, x6, x7` (`0x0073_02B3`) and `sub x5, x6, x7` (`0x4073_02B3`) share identical `opcode` (`0x33`) and `funct3` (`0`), differing *only* in `funct7` (`0x00` vs. `0x20`).

To extract every fixed field uniformly, [`DecodedInsn.decode()`](../sim/oracle.py#L684-L705 "anchor: DecodedInsn.decode") shifts right by `lo` and masks with $2^w - 1$ (`0x7F` for 7-bit fields, `0x1F` for 5-bit registers, `0x7` for `funct3`):

<!-- book-sync: DecodedInsn.decode['opcode = insn & OPCODE_MASK'..'funct7 = (insn >> FUNCT7_SHIFT) & FUNCT7_MASK'] -->
<<< @/systems/brain/sim/oracle.py#L687-L692

Running `DecodedInsn.decode()` on `0xFFB0_0293` slices `opcode = 0x13`, `rd = 5`, `funct3 = 0`, `rs1 = 0`, leaving upper slice `insn[31..20] = 0xFFB` to widen back to $-5$.
Encoders [`enc_r`](../sim/oracle.py#L353-L362)–[`enc_j`](../sim/oracle.py#L412-L423) invert that process with `<<` and `|`, while [`_dec_imm_s`](../sim/oracle.py#L436-L440)–[`_dec_imm_j`](../sim/oracle.py#L454-L462) reassemble split slices.

### Widening Narrow Signed and Unsigned Integers

Continuing our `0xFFB0_0293` trace, 12-bit slice `0xFFB` reads $4{,}091$ unsigned ($U_{12}$) yet $-5$ signed ($S_{12}$), separating **zero extension** from **sign extension**:

| Widening Rule | 32-Bit Word | Unsigned ($U_{32}$) | Signed ($S_{32}$) |
| :--- | :---: | :---: | :---: |
| **Zero-extend** `0xFFB` | `0x0000_0FFB` | $4{,}091$ | $+4{,}091$ |
| **Sign-extend** `0xFFB` | `0xFFFF_FFFB` | $2^{32} - 5$ | $-5$ |

Inspect how 4-to-8-bit widening contrasts constant `0` tie-offs against copying sign Bit 3 into upper wires:

<SignExtensionWidener />

Padding Bits $M - 1..k$ with zero preserves $U_M = U_k$ while forcing Bit $M - 1$ to zero, shifting negative signed patterns upward by $2^k$.
Conversely, copying sign bit $b_{k-1}$ one bit upward replaces $-b_{k-1} 2^{k-1}$ with $-b_{k-1} 2^k + b_{k-1} 2^{k-1}$, preserving $S_{k+1} = S_k$:

$$S_{k+1}(b') = -b_{k-1} 2^k + b_{k-1} 2^{k-1} + \sum_{i=0}^{k-2} b_i 2^i = S_k(b)$$

Repeating that copy to any $M > k$ keeps $S_M = S_k$ invariant across every width $k \ge 1$.

Inside [`oracle.py`](../sim/oracle.py), decoders unpack slices such as `0xFFB` as non-negative Python `int` values, yet arithmetic and comparisons require signed Python `int` values ($-5$, not $+4{,}091$).
Because Python integers grow arbitrarily wide instead of stopping at Bit 31, pasting upper `1`-bits simply yields a larger positive integer like `0xFFFF_FFFB` ($4{,}294{,}967{,}291$), not $-5$.
Instead, start directly from Section 2's identity linking unsigned and signed values on $k$ bits:

$$S_k(v) = U_k(v) - b_{k-1} \cdot 2^k$$

To compute that subtraction in a single arithmetic expression, flip Bit $k-1$ using mask $s = 2^{k-1}$ (`v ^ s`, changing $b_{k-1}$ to $1 - b_{k-1}$) and subtract $s$.
For `v = 0xFFB` ($k = 12$, $s = 2^{11} = \texttt{0x800} = 2{,}048$), `0x005` ($+5$) maps to $+5$ and `0xFFB` ($-5$) maps to $-5$:

| Sign Bit (Bit 11) | 12-Bit Input ($v$) | Flip Sign Bit ($v \oplus \texttt{0x800}$) | Subtract `0x800` ($2{,}048$) |
| :---: | :--- | :--- | :---: |
| **`0`** | `0x005` ($+5$) | `0x805` ($2{,}053$) | $+5$ |
| **`1`** | `0xFFB` ($4{,}091$) | `0x7FB` ($2{,}043$) | $-5$ |

Writing $k$-bit pattern $v = b_{k-1} s + L$, where $L \in [0, s - 1]$ holds the low $k - 1$ bits, confirms the identity for every width $k \ge 1$:

$$(v \oplus s) - s = (1 - b_{k-1})s + L - s = -b_{k-1}s + L = S_k(v)$$

In [`oracle.py`](../sim/oracle.py), [`sign_extend`](../sim/oracle.py#L301-L308) and 32-bit specialization [`s32`](../sim/oracle.py#L311-L313) implement that XOR-and-subtract rule:

<!-- book-sync: sign_extend..s32 -->
<<< @/systems/brain/sim/oracle.py#L301-L313


## 4. Integer Arithmetic, Multiplication, and Division

Once the decoder extracts an operation and register indices, integer units compute one 32-bit result from prior register values.
Every instruction reads its inputs *before* writing `rd`, so an in-place operation such as `add x3, x3, x3` reads prior `x3` twice and writes double back.
Inside [`oracle.py`](../sim/oracle.py), [`Oracle._exec_op_imm`](../sim/oracle.py#L1161-L1169) and [`_exec_op_reg`](../sim/oracle.py#L1198-L1206) read prior unsigned words (`rs1_u`, `rs2_u`) plus signed views (`rs1_s = s32(rs1_u)`, `rs2_s`).

### Base Integer Operations and Zero Idioms

Base integer operations pair two-register instructions (`opcode` `0x33`) with register-immediate instructions (`opcode` `0x13`).
Unassigned combinations of `funct3` and `funct7` trap before modifying `rd`.
In the base operations table, `op2_u` stands for `rs2_u` or `u32(imm)` (sign-extended 12-bit immediate), with signed view `op2_s = s32(op2_u)`.
Shifts use 5-bit count `shamt = op2_u & 0x1F` (`rs2_u & 0x1F` in register mode, or `insn[24..20]` in immediate mode).
Only R-type operations and immediate shifts decode `funct7`; non-shift immediate operations store `imm[11..5]` across Bits 31..25 instead.

| Category | Mnemonics | Selectors (`funct3` / `funct7`) | 32-Bit Output Stored in `rd` | Key Architectural Rule |
| :--- | :--- | :--- | :--- | :--- |
| **Add / Sub** | `add`, `addi` / `sub` | 0 / `0x00` (`sub`: `0x20`, `addi`: —) | `u32(rs1_u + op2_u)` / `u32(rs1_u - rs2_u)` | Shared modular ring; no `subi` (`addi` takes negative `imm`) |
| **Shift Left** | `sll`, `slli` | 1 / `0x00` | `u32(rs1_u << shamt)` | Drops top `shamt` bits and zero-fills low bits |
| **Shift Right Log.** | `srl`, `srli` | 5 / `0x00` | `rs1_u >> shamt` | Drops low `shamt` bits and zero-fills upper wires |
| **Shift Right Arith.** | `sra`, `srai` | 5 / `0x20` | `u32(rs1_s >> shamt)` | Drops low `shamt` bits and replicates sign Bit 31 |
| **Signed Compare** | `slt`, `slti` | 2 / `0x00` (`slti`: —) | `1 if rs1_s < op2_s else 0` | Compares signed two's-complement views |
| **Unsigned Compare** | `sltu`, `sltiu` | 3 / `0x00` (`sltiu`: —) | `1 if rs1_u < op2_u else 0` | `sltiu` sign-extends 12-bit `imm` first (`-1` becomes `0xFFFF_FFFF`) |
| **Bitwise Logic** | `xor`/`xori`, `or`/`ori`, `and`/`andi` | 4, 6, 7 / `0x00` (`*i`: —) | `rs1_u ^ op2_u`, `\|`, `&` | Sign-extends 12-bit `imm` first (`xori rd, rs1, -1` flips every bit) |

Masking with `0x1F` wraps any shift count of 32 or more modulo 32, so shifting left by 35 moves `35 & 31 = 3` bits.

Combining `x0` and small constants produces six common **pseudoinstructions** assembled onto base opcodes without adding new instruction bits:

| Assembly Shorthand | Machine Encoding | Architectural Effect |
| :--- | :--- | :--- |
| **No Operation** (`nop`) | `addi x0, x0, 0` | Advances `self.pc` by 4 bytes and discards sum into `x0` |
| **Move** (`mv rd, rs1`) | `addi rd, rs1, 0` | Copies `rs1` into `rd` |
| **Load Immediate** (`li rd, imm`) | `addi rd, x0, imm` | Loads 12-bit constant ($[-2{,}048, +2{,}047]$) into `rd` |
| **Bitwise Not** (`not rd, rs1`) | `xori rd, rs1, -1` | Flips all 32 bits via sign-extended `0xFFFF_FFFF` |
| **Negate** (`neg rd, rs1`) | `sub rd, x0, rs1` | Stores `u32(0 - rs1_u)` (`1` negates to `0xFFFF_FFFF`, $-1$) |
| **Set If Zero** (`seqz rd, rs1`) | `sltiu rd, rs1, 1` | Writes `1` if `rs1_u == 0` (`rs1_u < 1`), else `0` |

### Right Shifts and Integer Floor Division

Right-shifting $1 \le k \le N - 1$ positions drops the low $k$ bits and vacates the top $k$ positions (Bits $N-1..N-k$).
Because those top positions carry positive or negative meaning, RISC-V splits into `srl`/`srli` and `sra`/`srai`.
**Logical right shift** ($b \gg_{\text{log}} k$) fills upper bits with `0`, whereas **arithmetic right shift** ($b \gg_{\text{arith}} k$) replicates original sign bit $b_{N-1}$.
Zero-filling a negative number flips its sign bit positive, while sign-filling a large unsigned number injects unwanted leading ones.

Both shifts compute exact integer **floor division** $\lfloor x / 2^k \rfloor$ rounded downward toward $-\infty$.
On 4-bit `1011` ($11$ unsigned, $-5$ signed), right-shifting by $k = 1$ drops Bit 0 (`1`) and separates the two fills cleanly:

| Right-Shift Rule | 4-Bit Output | Floor-Division Reading |
| :--- | :---: | :--- |
| Logical ($\texttt{1011} \gg_{\text{log}} 1$) | `0101` | $U_4 = 5 = \lfloor 11 / 2 \rfloor$ |
| Arithmetic ($\texttt{1011} \gg_{\text{arith}} 1$) | `1101` | $S_4 = -3 = \lfloor -5 / 2 \rfloor$ |

Compare 8-bit logical (`0`-fill) vs. arithmetic (sign Bit 7 copy) right shifts across Bits 7..0 in parallel while a fill **multiplexer** (selector) picks between `0` and `b7`:

<RightShiftComparator />

Split $b$ at Bit $k$ ($1 \le k \le N - 1$) into kept upper $(N - k)$-bit slice $H$ and dropped remainder $R = \sum_{m=0}^{k-1} b_m 2^m \in [0, 2^k - 1]$:

$$U_N(b) = U_{N-k}(H) \cdot 2^k + R, \qquad S_N(b) = S_{N-k}(H) \cdot 2^k + R$$

By Section 3's widening rules, zero-extending $H$ gives $U_N(b \gg_{\text{log}} k) = U_{N-k}(H)$ and sign-extending $H$ gives $S_N(b \gg_{\text{arith}} k) = S_{N-k}(H)$.
Writing $(x, q)$ for either pair yields $x = q \cdot 2^k + R$.
Since $0 \le R / 2^k < 1$, we trap $x / 2^k$ inside $[q, q + 1)$, proving $q = \lfloor x / 2^k \rfloor$ for both shifts:

$$q \le q + \frac{R}{2^k} = \frac{x}{2^k} < q + 1 \implies q = \left\lfloor \frac{x}{2^k} \right\rfloor$$

That also explains Python's signed formula `u32(rs1_s >> shamt)` in the base table: Python's `>>` already computes $\lfloor S_{32}(b) / 2^{\texttt{shamt}} \rfloor$, and `u32` projects it back onto $[0, 2^{32} - 1]$.
Shifting 32-bit `0xFFFF_FFFB` ($-5$ signed) right by $k = 1$ gives `0xFFFF_FFFD` ($-3$) under `srai` versus `0x7FFF_FFFD` ($+2{,}147{,}483{,}645$) under `srli`.

### Equality and Ordered Comparisons

Equality comparisons (`==`, `!=`) work identically for unsigned and signed integers because $U_N$ and $S_N$ are both one-to-one bijections on the $2^N$ bit patterns.
In contrast, **ordered comparisons** (`<`, `>=`) reverse whenever two words differ in their top sign bit.
On 4 bits, comparing `1011` against `0011` gives $U_4(\texttt{1011}) = 11 > 3$ unsigned, yet $S_4(\texttt{1011}) = -5 < +3$ signed.

Subtracting $S_N(x) = U_N(x) - x_{N-1} 2^N$ explains that split cleanly:

$$S_N(a) - S_N(b) = \left(U_N(a) - U_N(b)\right) - \left(a_{N-1} - b_{N-1}\right) 2^N$$

When $a_{N-1} = b_{N-1}$, the $2^N$ term vanishes and both orderings agree; when top bits differ, the $-2^N$ sign-bit shift (weight $-2^{N-1}$ vs. $+2^{N-1}$) reverses ordering.
Note one subtle immediate rule: `sltiu rd, rs1, -1` first sign-extends 12-bit `0xFFF` to `0xFFFF_FFFF` (`UINT32_MAX`) *before* comparing unsigned values.
Every I-type immediate unpacks uniformly through sign extension rather than special-casing `sltiu`.

### Full 32-Bit Constant Construction

Because every 32-bit instruction spends at least 12 bits on `opcode` and selectors, no single instruction carries a full 32-bit literal.
RISC-V builds 32-bit values from U-type 20-bit payload `imm20` (`insn[31..12]`) and executing address `cur_pc = self.pc`.
**Load Upper Immediate** (`lui`) computes `u32(imm20 << 12)`, while **Add Upper Immediate to PC** (`auipc`) computes `u32(cur_pc + (imm20 << 12))`, before `addi` adds 12 bits.
When assembly requests a 32-bit literal via `li x5, value`, the assembler solves for `(hi_lui, lo12)` offline and emits `lui` followed by `addi`.

Why cannot the assembler simply copy Bits 31..12 directly into `hi_lui` and Bits 11..0 into `lo12`?
Because `addi` sign-extends Bits 11..0 before adding, any `lo12` with Bit 11 = `1` (`0x800`–`0xFFF`) subtracts `0x1000` (4,096) at runtime.
Splitting `0x1234_5ABC` naively would add `-0x544` onto `0x1234_5000` and undershoot by `0x1000`.
Instead, the assembler extracts unbiased `lo12 = X & 0xFFF` first, then computes biased `hi_lui = u32(X + 0x800) >> 12`:

- **No Carry** (`0x1234_5123`, Bit 11 = `0`): Step 1 gives `lo12 = 0x123` (`+291`); adding `0x800` stays below `0x1000`, giving `hi_lui = 0x12345` (`0x1234_5000 + 291`).
- **Carry +1** (`0x1234_5ABC`, Bit 11 = `1`): Step 1 gives `lo12 = 0xABC` (`-0x544`); adding `0x800` carries into Bit 12, giving `hi_lui = 0x12346` (`0x1234_6000 - 0x544`).

Inspect how adding `+0x800` keeps `hi_lui` (`Bits 31..12`) unchanged when Bit 11 = `0`, while carrying `+1` across the Bit 12 | Bit 11 seam when Bit 11 = `1`:

<LuiBiasCarryDiagram />

Algebraically, writing $X = \text{hi}_{20} \cdot 2^{12} + U_{12}(\text{lo}_{12})$ with $b_{11} \in \{0, 1\}$ gives $\texttt{hi\_lui} \equiv \text{hi}_{20} + b_{11} \pmod{2^{20}}$, cancelling $-b_{11} \cdot 2^{12}$ cleanly:

$$\begin{aligned}
\texttt{hi\_lui} \cdot 2^{12} + S_{12}(\text{lo}_{12})
&\equiv (\text{hi}_{20} + b_{11}) \cdot 2^{12} + \left(U_{12}(\text{lo}_{12}) - b_{11} \cdot 2^{12}\right) \\
&= \text{hi}_{20} \cdot 2^{12} + U_{12}(\text{lo}_{12}) = X \pmod{2^{32}}
\end{aligned}$$

Two off-by-one tests confirm that `0x800` is the unique working bias:
- **Near Wrap (`0xFFFF_F800`)**: Adding `0x800` wraps cleanly to `0`, emitting `lui 0` + `addi -2048 = 0xFFFF_F800`.
- **Too Small (`0x7FF`) vs. Too Large (`0x801`)**: Bias `0x7FF` fails to carry on `0x0000_1800` (`0x1800 + 0x7FF = 0x1FFF`), while bias `0x801` spuriously carries on `0x0000_07FF` (`0x7FF + 0x801 = 0x1000`).

Applying the same `0x800` split to `u32(target - cur_pc)` lets `auipc` + `addi` compute any PC-relative pointer, or pairs `auipc` with a register-indirect jump (Section 6) to reach any target.

### Full 64-Bit Integer Multiplication

Multiplying two 32-bit words yields up to 64 bits, so **RV32M** (`opcode` `0x33`, `funct7` `0x01`) pairs one shared lower-word `mul` with three upper-word selectors (`mulh`, `mulhsu`, `mulhu`).
Swapping operands reduces unsigned-by-signed multiplication cleanly to `mulhsu`:

| Instruction | `funct3` | Operands (`rs1`, `rs2`) | Signedness Role | Returned Slice |
| :--- | :---: | :--- | :--- | :--- |
| **`mul`** | 0 | Any ($S_{32}$ or $U_{32}$) | Shares low 32 bits across all pairs | Bits 31..0 |
| **`mulh`** | 1 | $S_{32} \times S_{32}$ | Signed by signed upper half | Bits 63..32 |
| **`mulhsu`** | 2 | $S_{32} \times U_{32}$ | Signed by unsigned upper half | Bits 63..32 |
| **`mulhu`** | 3 | $U_{32} \times U_{32}$ | Unsigned by unsigned upper half | Bits 63..32 |

Evaluating `rs1 = 0xFFFF_FFFF` ($-1$ signed, $2^{32} - 1$ unsigned) times `rs2 = 0x8000_0000` ($-2^{31}$ signed, $+2^{31}$ unsigned) separates the upper halves while sharing low half `0x8000_0000`:

| Instruction | Exact 64-Bit Product | Full 64-Bit Pattern |
| :--- | :--- | :---: |
| **`mulh`** | $(-1)(-2^{31}) = +2^{31}$ | `0x0000_0000_8000_0000` |
| **`mulhsu`** | $(-1)(+2^{31}) = -2^{31}$ | `0xFFFF_FFFF_8000_0000` |
| **`mulhu`** | $(2^{32} - 1)(2^{31}) = 2^{63} - 2^{31}$ | `0x7FFF_FFFF_8000_0000` |

Toggle between `mulh`, `mulhsu`, and `mulhu` to inspect how Bits 31..0 stay identical while Bits 63..32 change:

<Product64SplitDiagram />

Expanding unsigned inputs via $U_{32}(x) = S_{32}(x) + x_{31} \cdot 2^{32}$ shows every sign correction carries a $2^{32}$ factor and touches only Bits 63..32:

$$\begin{aligned}
S_{32}(a) U_{32}(b)
&= S_{32}(a) S_{32}(b) + 2^{32} b_{31} S_{32}(a) \\
U_{32}(a) U_{32}(b)
&= S_{32}(a) S_{32}(b) + 2^{32}\!\left(a_{31} S_{32}(b) + b_{31} S_{32}(a) + a_{31} b_{31} 2^{32}\right)
\end{aligned}$$

Because every $2^{32}$ term vanishes modulo $2^{32}$, `mul` shares one identical low word across all signedness modes.
Extracting Bits 63..32 shifts $P = H \cdot 2^{32} + L$ right by 32 bits via `u32(P >> 32)`.
Checking worst-case input bounds confirms every exact 64-bit product fits inside its 64-bit integer interval with no truncation inside $H$:

| Instruction | Exact Product Interval | Fits Within 64-Bit Range |
| :--- | :--- | :---: |
| **`mulh`** | $P \in [-2^{62} + 2^{31},\; 2^{62}]$ | $[-2^{63},\; 2^{63} - 1]$ |
| **`mulhsu`** | $P \in [-2^{63} + 2^{31},\; (2^{31} - 1)(2^{32} - 1)]$ | $[-2^{63},\; 2^{63} - 1]$ |
| **`mulhu`** | $P \in [0,\; (2^{32} - 1)^2]$ | $[0,\; 2^{64} - 1]$ |

### Truncating Integer Division Semantics

RV32M finishes integer math with four division and remainder instructions: `div`, `divu`, `rem`, and `remu`.
Positive inputs round cleanly ($7 / 3 \to q = 2, r = 1$), whereas negative inputs force a choice of rounding direction on $-7 / 3 \approx -2.33$.
Python's `//` and `%` use floor division ($\lfloor -7 / 3 \rfloor = -3$, remainder $+2$).
In contrast, C, SystemVerilog, and RISC-V use **truncating division** toward zero, giving $q = -2$ and $r = -1$:

<TruncatingDivisionComparator />

With piecewise sign $\operatorname{sgn}(x) \in \{-1, 0, +1\}$, the truncating quotient and remainder for any nonzero divisor $b \neq 0$ are:

$$q = \operatorname{sgn}(a)\operatorname{sgn}(b) \left\lfloor \frac{|a|}{|b|} \right\rfloor, \qquad r = a - q b$$

Writing Euclidean division on non-negative magnitudes $|a| = k|b| + r_0$ with quotient $k = \lfloor |a| / |b| \rfloor$ and $0 \le r_0 < |b|$ shows remainder $r = \operatorname{sgn}(a) r_0$ keeps the sign of $a$:

$$a = \operatorname{sgn}(a)(k |b| + r_0) = \operatorname{sgn}(a)\operatorname{sgn}(b) k b + \operatorname{sgn}(a) r_0 = q b + r$$

All four instructions share `opcode` `0x33` and `funct7` `0x01`, returning fixed hardware sentinels on divide-by-zero and signed overflow instead of trapping:

| Instruction | `funct3` | Standard Rule (`rs2_u != 0`, No Overflow) | Divide by Zero | Signed Overflow (`INT32_MIN / -1`) |
| :--- | :---: | :--- | :--- | :--- |
| **`div`** | 4 | Signed quotient truncated toward 0 | `-1` (`0xFFFF_FFFF`) | `INT32_MIN` (`0x8000_0000`) |
| **`divu`** | 5 | Unsigned quotient `rs1_u // rs2_u` | `UINT32_MAX` (`0xFFFF_FFFF`) | — |
| **`rem`** | 6 | Signed remainder (matches sign of `rs1_s`) | `rs1_s` (dividend) | `0` |
| **`remu`** | 7 | Unsigned remainder `rs1_u % rs2_u` | `rs1_u` (dividend) | — |

Two clean edge rules govern every corner case:
1. **Divide-by-Zero Sentinels**: Returning `-1`/`UINT32_MAX` (`0xFFFF_FFFF`) for `div`/`divu` and the original dividend for `rem`/`remu` preserves $q \cdot 0 + a = a$ without raising traps.
2. **Unique Signed Overflow (`INT32_MIN / -1`)**: Dividing $-2^{31} + 1$ (`0x8000_0001`) by `-1` gives exact $+2^{31} - 1 = \texttt{INT32\_MAX}$, while $|b| \ge 2$ keeps $|q| \le 2^{30}$.
   Only $a = -2^{31}$ divided by $b = -1$ produces $+2^{31} = \texttt{INT32\_MAX} + 1$, wrapping modulo $2^{32}$ back to `INT32_MIN` (`0x8000_0000`) with remainder `0`.

In [`oracle.py`](../sim/oracle.py), [`trunc_div_s32`](../sim/oracle.py#L330-L338) divides magnitudes first and negates with `(dividend < 0) ^ (divisor < 0)` inside [`Oracle._exec_muldiv`](../sim/oracle.py#L1171-L1196), tested in [`test_rv32m_division_truncation_overflow_and_div_by_zero`](../tb/test_oracle.py#L440-L493):

<!-- book-sync: trunc_div_s32 -->
<<< @/systems/brain/sim/oracle.py#L330-L338

<!-- book-sync: Oracle._exec_muldiv['elif funct3 == F3_DIV:'..'res = rs1_u if rs2_u == 0'] -->
<<< @/systems/brain/sim/oracle.py#L1183-L1195

### Integer Signedness Equivalence Summary

Algebraic invariance determines when one instruction rule serves both unsigned and signed interpretations across all of Sections 2–4:

| Operation | Same Bits for Unsigned & Signed? | Algebraic and Contract Reason |
| :--- | :---: | :--- |
| **Equality** (`==`, `!=`) | Yes | Both $U_N$ and $S_N$ are bijections on the $2^N$ bit patterns |
| **Add / Subtract** ($+$, $-$) | Yes | $U_N(b) \equiv S_N(b) \pmod{2^N}$ passes cleanly through $\pm$ |
| **Left Shift** ($\ll$) | Yes | Shifting drops multiples of $2^N$, matching $2^k$ scaling modulo $2^N$ |
| **Multiply Low** (`mul`) | Yes | Upper sign corrections carry a $2^{32}$ factor and vanish in Bits 31..0 |
| **Multiply High** (`mulh*`) | No | Sign-correction terms shift Bits 63..32 (`mulh`, `mulhsu`, `mulhu`) |
| **Divide / Remainder** (`div*`, `rem*`) | No | Sign-bit weight changes exact quotient magnitude before truncation (`INT32_MIN / -1` wraps) |
| **Ordered Compare** ($<$, $\ge$) | No | MSB shift $-2^N$ (weight $-2^{N-1}$ vs. $+2^{N-1}$) reverses ordering when top bits differ |
| **Widening ($k \to 32$)** | No | Zero-fill preserves $U_k$; sign-bit replication preserves $S_k$ |
| **Right Shift** ($\gg$) | No | Zero-fill (`srl`) vs. sign-bit replication (`sra`) splits upper vacated bits |


## 5. Memory Map and Bus Peripherals

General-purpose registers hold only 32 words at a time, so programs rely on external storage connected over address, data, and control wires (the **bus**).
Every bus transfer moves an 8-bit **byte** (1 byte), a 16-bit **halfword** (2 bytes), or a 32-bit **word** (4 bytes).

### Load and Store Memory Instructions

Load and store instructions add a sign-extended 12-bit offset onto base register `rs1` (`offset(rs1)`), reaching $\pm 2\text{ KB}$ around any pointer in one step.
Eight memory instructions pair those base-plus-offset addresses with transfer widths $w \in \{1, 2, 4\}$ bytes (alignment checks follow in *Natural Alignment and Little-Endian Storage*):

| Mnemonic | Width & Direction | `funct3` | Required Alignment | Extension Rule |
| :--- | :--- | :---: | :--- | :--- |
| **`lb`** / **`lbu`** | Load 1 byte (`0x03`) | 0 / 4 | Any byte address | Sign-extends (`lb`) or zero-extends (`lbu`) Bits 7..0 |
| **`lh`** / **`lhu`** | Load 2 bytes (`0x03`) | 1 / 5 | Even (2-byte aligned) | Sign-extends (`lh`) or zero-extends (`lhu`) Bits 15..0 |
| **`lw`** | Load 4 bytes (`0x03`) | 2 | 4-byte aligned | Copies full 32-bit word into `rd` |
| **`sb`** / **`sh`** / **`sw`** | Store 1 / 2 / 4 bytes (`0x23`) | 0 / 1 / 2 | 1-, 2-, or 4-byte | Writes low 8, 16, or 32 bits of `rs2` |

Only sub-word loads (`lb`/`lbu`, `lh`/`lhu`) split by signedness because 32-bit `lw` needs no widening and stores copy only the low $8w$ bits (preserving $U_{32} \equiv S_{32} \pmod{2^{8w}}$).

### System-on-Chip Memory Map

Controllers expose device registers inside fixed bus address ranges via **Memory-Mapped Input/Output** (**MMIO**), integrating processor, memories, and peripherals into one **System-on-Chip** (**SoC**).
Startup instructions live in permanent **Read-Only Memory** (**ROM**), while inner-loop weights reside in fast on-chip **Block Random-Access Memory** (**BRAM**).
Firmware images sit in external **Quad Serial Peripheral Interface** (**QSPI**) flash, and **Synchronous Dynamic Random-Access Memory** (**SDRAM**) adds 32 MB for larger heaps and logs.
Two primary peripherals occupy dedicated 64 KB MMIO windows: a timer/alarm block (**Core-Local Interruptor**, or **CLINT**) and a serial port (**Universal Asynchronous Receiver-Transmitter 0**, or **UART0**).
Reserved windows also support **General-Purpose Input/Output** (**GPIO**) pins, actuators, and sensors:

| Region | Byte Address Range | Capacity | Access Rule | Hardware Role |
| :--- | :--- | :--- | :--- | :--- |
| **Boot ROM** | `0x0000_0000`–`0x0000_3FFF` | 16 KB ($2^{14}$) | Read-Only | Startup ROM (`BOOT_ROM_BASE`) |
| **BRAM** | `0x1000_0000`–`0x1000_FFFF` | 64 KB ($2^{16}$) | Read / Write | Fast internal RAM (`BRAM_BASE`) for stack and neural weights |
| **QSPI Flash** | `0x2000_0000`–`0x20FF_FFFF` | 16 MB ($2^{24}$) | Read-Only | External 4-wire program flash (`QSPI_BASE`) |
| **SDRAM** | `0x4000_0000`–`0x41FF_FFFF` | 32 MB ($2^{25}$) | Read / Write | External 32 MB working RAM (`SDRAM_BASE`) |
| **CLINT** | `0x8000_0000`–`0x8000_FFFF` | 64 KB ($2^{16}$) | 32-bit MMIO | 64-bit monotonic timer and alarm (`CLINT_BASE`) |
| **UART0** | `0x8001_0000`–`0x8001_FFFF` | 64 KB ($2^{16}$) | 8/32-bit MMIO | Primary serial console port (`UART0_BASE`) |
| **MMIO Stubs** | `0x8002_0000`–`0x8006_FFFF` | Five 64 KB blocks | Read / Write | Reserved sensor, motor, camera sync, and GPIO blocks (`MMIO_STUB_BASE`) |

Python tests populate memory using [`load_bytes`](../sim/oracle.py#L946-L948) and [`load_words`](../sim/oracle.py#L950-L952), whereas invalid CPU [`bus_read`](../sim/oracle.py#L977-L980) or [`bus_write`](../sim/oracle.py#L982-L985) calls raise [`MemoryAccessFault`](../sim/oracle.py#L468-L469) traps.

### Power-of-Two Prefix Decoding

Aligning any $2^K$-byte block to a base address $B = m \cdot 2^K$ gives every address inside that window one shared upper prefix, removing magnitude subtractors.
Every address in 64 KB BRAM (`0x1000_0000`–`0x1000_FFFF`) starts with `0x1000`, so `(addr >> 16) == 0x1000` detects a hit while the low 16 bits give the offset directly.

Checking $B \le a < B + 2^K$ divides cleanly by positive $2^K$ (since $B = m \cdot 2^K$ with integer $m = B \gg K$):

$$B \le a < B + 2^K \iff m \cdot 2^K \le a < (m + 1) \cdot 2^K \iff m \le \frac{a}{2^K} < m + 1$$

By Section 4's unsigned shift floor identity $\lfloor a / 2^K \rfloor = a \gg K$, integer quotient $m$ holds iff $(a \gg K) = (B \gg K)$.
Euclidean division then writes $a = m \cdot 2^K + (a \bmod 2^K) = B + (a \bmod 2^K)$, giving the window offset in the low $K$ bits with zero subtraction.
Inspect each aligned capacity, unmapped fault gap, and hardware prefix-decode match across the 4 GB bus:

<MemoryMapDiagram />

### Natural Alignment and Little-Endian Storage

Keeping word transfers inside single 4-byte rows enforces **natural alignment**: `lw`/`sw` (and instruction fetches) require 4-byte alignment, while `lh`/`lhu`/`sh` require even addresses.
For width $w = 2^k$ ($k \in \{0, 1, 2\}$), Euclidean division writes remainder $r = \texttt{addr} \mathbin{\&} (w - 1)$ in the low $k$ bits:

$$\texttt{addr} \equiv 0 \pmod{2^k} \iff \texttt{addr} \mathbin{\&} (w - 1) = 0$$

Inside [`Oracle._exec_load`](../sim/oracle.py#L1125-L1142) and [`Oracle._exec_store`](../sim/oracle.py#L1144-L1159), alignment checks run before [`bus_read`](../sim/oracle.py#L977-L980) or [`bus_write`](../sim/oracle.py#L982-L985).
For instance, halfword load `lh x5, 1(x1)` targeting odd CLINT byte `0x8000_0001` raises a load-misaligned trap first, whereas even `lh x5, 0(x1)` fails CLINT's width rule with a load-access fault.

All regions use **little-endian byte order**, placing Bits 7..0 at the lowest address (`val = sum(mem[addr + i] * 2^(8i))`).
Storing `0x1122_80FF` at `0x1000_0000` places bytes `0xFF`, `0x80`, `0x22`, `0x11` at offsets `+0..+3`.
Reading byte offset `+1` returns `0x80`: signed `lb` widens Bit 7 to `0xFFFF_FF80` ($-128$), whereas unsigned `lbu` zero-extends to `0x0000_0080` ($+128$).
Switch between `lb`, `lbu`, `lh`, `lhu`, and `lw` across byte slots `+0..+3` to inspect little-endian extraction and alignment checks:

<LittleEndianByteLanes />

Because SDRAM and QSPI span 48 MB combined, [`SparseMemory`](../sim/oracle.py#L485-L529) allocates 4,096-byte pages lazily on [`write_bytes`](../sim/oracle.py#L521-L529 "anchor: SparseMemory.write_bytes") and returns zero on untouched pages in [`read_bytes`](../sim/oracle.py#L509-L519 "anchor: SparseMemory.read_bytes"):

<!-- book-sync: SparseMemory.read_bytes -->
<<< @/systems/brain/sim/oracle.py#L509-L519

### Monotonic Timer and Serial Console

Peripheral models [`Clint`](../sim/oracle.py#L541-L584) (64-bit counter `mtime` and alarm `mtimecmp`) and [`Uart0`](../sim/oracle.py#L587-L657) (ordered byte **First-In, First-Out**, or **FIFO**, queues) expose control words over MMIO.
Test harnesses inject and inspect serial bytes using [`push_uart_rx`](../sim/oracle.py#L954-L956) and [`read_uart_tx`](../sim/oracle.py#L958-L960), while CLINT enforces 4-byte 32-bit accesses across all four registers.
In `UART0_STATUS`, Bits `1..0` remain `0x03` (transmitter ready and empty) while Bit `2` (`0x04`) flags an unread byte waiting in `rx_fifo`:

| Peripheral | Offset | Register Constant | Valid Widths | Read Behavior | Write Behavior | Reset Default |
| :--- | :---: | :--- | :---: | :--- | :--- | :--- |
| **CLINT** | `0x00` / `0x04` | `CLINT_MTIME_LO` / `_HI` | 4-byte | Low / high 32 bits of `mtime` | Updates low / high 32 bits | `0` / `0` |
| **CLINT** | `0x08` / `0x0C` | `CLINT_MTIMECMP_LO` / `_HI` | 4-byte | Low / high 32 bits of `mtimecmp` | Updates low / high 32 bits | `0xFFFF_FFFF` |
| **UART0** | `0x00` / `0x04` | `UART0_TXDATA` / `_RXDATA` | 1- or 4-byte | `0` (TX) / pops `rx_fifo` | Appends byte to `tx_buf` / ignored | Empty |
| **UART0** | `0x08` | `UART0_STATUS` | 4-byte | `0x03 \| (0x04 if rx_fifo else 0)` | Ignored | `0x03` |
| **UART0** | `0x0C` | `UART0_BAUDDIV` | 4-byte | Divider ticks per serial bit | Sets `max(1, u32(val))` | `434` (115,200 baud) |

On the physical board, a 50 MHz oscillator (`SYS_CLK_HZ = 50_000_000`) advances `mtime` 50 million times per second.
At that hardware clock rate, a 32-bit timer wraps in **about 86 seconds**, whereas a 64-bit timer runs for over 11,000 years:

$$\begin{aligned}
T_{32} &= \frac{2^{32}}{50 \times 10^6\text{ Hz}} \approx 85.899\text{ s} \\
T_{64} &= \frac{2^{64}}{50\text{ MHz} \times 86{,}400\text{ s/d} \times 365.25\text{ d/yr}} \approx 11{,}691\text{ years}
\end{aligned}$$

Inside our instruction-level simulator, [`Oracle.step()`](../sim/oracle.py#L1289-L1329) calls `self.clint.tick()` once per instruction step rather than simulating 50 MHz wall-clock cycles.
During hardware lockstep checks, the verification harness reconciles the two models by driving the simulated CPU's timer tick cleanly from the step boundary.

Because a 32-bit bus reads 64-bit `mtime` in two loads, a rollover tick between reading `LO` (`0xFFFF_FFFF`) and `HI` (`0x0000_0001`) creates a **rollover tear hazard** returning `0x0000_0001_FFFF_FFFF` (+85.9 s false jump).
Firmware prevents tearing with a 3-read **tear-free retry loop** (`hi1 = HI`, `lo = LO`, `hi2 = HI`, retrying while `hi1 != hi2`), verified in [`test_counter_carry_and_64bit_rollover`](../tb/test_oracle.py#L1060-L1083):

<TimerRolloverTearDiagram />

Similarly, updating 64-bit `mtimecmp` across two naive 32-bit writes can briefly expose a threshold at or below `mtime` and fire a spurious alarm.
Firmware avoids spurious alarms using a rollover-safe three-store sequence: write `0xFFFF_FFFF` to `HI` first (lifting `mtimecmp >= 0xFFFF_FFFF_0000_0000`), write `new_lo` to `LO`, then write `new_hi` to `HI`.


## 6. Control Flow and Trap Handling

In straight-line execution, the active instruction address (`cur_pc = self.pc`) advances by 4 bytes after every 32-bit instruction.
Two mechanisms divert execution from `cur_pc + 4`: explicit control-flow instructions and **traps**.
Traps divide into **synchronous exceptions** (faults or system calls caused by the active instruction) and **asynchronous interrupts** (external, software, or timer **Interrupt Requests**, or **IRQs**, that preempt between instructions).

### Conditional Branches and Subroutine Jumps

Control loops require `if`/`else` choices, backward loop edges, subroutine calls, and function-pointer jumps.
RISC-V provides six conditional B-type branches (`opcode` `0x63`) plus two unconditional jump-and-link instructions (`jal`, `jalr`) that save return **link address** `cur_pc + 4` into `rd` (conventionally `x1`).
In [`oracle.py`](../sim/oracle.py), [`Oracle._exec_branch`](../sim/oracle.py#L1115-L1123), [`_exec_jal`](../sim/oracle.py#L1103-L1105), and [`_exec_jalr`](../sim/oracle.py#L1107-L1113) implement these eight transfers:

| Mnemonic | Format / `funct3` | Condition & Target | Link Writeback & Alignment Rule |
| :--- | :--- | :--- | :--- |
| **`beq`** / **`bne`** | B / 0, 1 | Jump to `u32(cur_pc + imm13)` if `==` / `!=` | Traps on taken `(target & 3) != 0`; untaken skips check |
| **`blt`** / **`bge`** | B / 4, 5 | Jump to `u32(cur_pc + imm13)` if `rs1_s <` / `>= rs2_s` | Signed 32-bit comparison; alignment checked if taken |
| **`bltu`** / **`bgeu`** | B / 6, 7 | Jump to `u32(cur_pc + imm13)` if `rs1_u <` / `>= rs2_u` | Unsigned 32-bit comparison; alignment checked if taken |
| **`jal`** | J / — | Unconditional `u32(cur_pc + imm21)` | Writes `cur_pc + 4` to `rd`; traps if `(target & 3) != 0` |
| **`jalr`** | I / 0 | `u32((rs1_u + imm12) & JALR_TARGET_MASK)` (`0xFFFF_FFFE`) | Clears Bit 0 first, checks alignment, latches `rs1_u`, then saves `cur_pc + 4` |

Instruction `jalr` clears Bit 0 (`0xFFFF_FFFE`) before alignment checking so function pointers can carry metadata tags without breaking 16-bit compressed encodings.
On our 32-bit-only core, Bit 1 must still be 0 (`(target & 3) == 0`).
Because `jalr` latches `rs1_u` before writing `rd`, self-overwriting jumps behave cleanly (verified in [`test_jalr_bit0_snap_and_untaken_misaligned_branch`](../tb/test_oracle.py#L752-L764)).
Starting from `cur_pc = 0` and `x2 = 0x1000_0000`, `jalr x2, 1(x2)` clears Bit 0 to land on `0x1000_0000` and writes `4` into `x2`.
In contrast, `jalr x2, 2(x2)` hits misaligned `0x1000_0002` and traps *before* writing `x2`.

Wiring `x0` into jumps yields `j off` (`jal x0, off`), `ret` (`jalr x0, 0(x1)`), and `beqz rs1, off` (`beq rs1, x0, off`).
Swapping `rs1` and `rs2` in `blt`, `bge`, `bltu`, and `bgeu` supplies `bgt`, `ble`, `bgtu`, and `bleu` (`a > b` iff `b < a`).
Together with Section 4's sign-agnostic equality (`beq`/`bne`), six branch encodings cover all ten relational operators without extra opcodes.

A concrete 5-instruction assembly loop sums a 3-element array `[10, -3, 7]` in BRAM (`x10 = 0`, `x11 = 0x1000_0000`, `x12 = 3`):

```asm
loop:                       # Byte offset 0x00
    lw   x13, 0(x11)        # 0x00: load 32-bit element
    add  x10, x10, x13      # 0x04: add element into sum x10
    addi x11, x11, 4        # 0x08: advance byte pointer by 4
    addi x12, x12, -1       # 0x0C: decrement remaining count
    bne  x12, x0, -16       # 0x10: 4 instructions back (0x10 - 16 = 0x00)
```

Notice the B-type immediate: jumping back four 4-byte words from `0x10` encodes byte offset `-16` (`bne` machine word `0xFE06_18E3`), finishing with `x10 = 14`.

### Control Registers and System Instructions

To hold interrupt enables, trap vectors, and cycle counters outside `x0`–`x31`, each CPU core (**hardware thread**, or **hart**) provides 32-bit **Control and Status Registers** (CSRs).
The RISC-V **Zicsr** extension maps those CSRs into a 12-bit space (`0x000`–`0xFFF`) accessible only in **Machine privilege mode** (M-mode, `0b11`).
Most writable CSR fields follow **Write Any Values, Reads Legal Values** (**WARL**), masking unsupported bits cleanly rather than faulting.

Inside `mstatus`, global **Machine Interrupt Enable** (**MIE**, Bit 3) gates all IRQs.
Hardware preserves prior status across traps in **Machine Previous Interrupt Enable** (**MPIE**, Bit 7) and **Machine Previous Privilege** (**MPP**, Bits 12..11 fixed `0b11`).
In [`_CSR_SPECS`](../sim/oracle.py#L1350-L1371), static ID CSRs trap on write everywhere, whereas `misa` trapping is a deliberate project rule (standard RISC-V allows ignoring `misa` writes):

| CSR Address | Register | Access and WARL Masking | Architectural Role |
| :---: | :--- | :--- | :--- |
| `0x300` | `mstatus` | WARL: MIE (Bit 3) and MPIE (Bit 7) writable; MPP fixed `0b11` | **Machine Status**: global interrupt switch and saved trap state |
| `0x301` | `misa` | Read-Only `0x4080_1100`; writes trap (project rule) | **Machine ISA**: reports 32-bit width (`0b01`) + I, M, X extensions |
| `0x304` | `mie` | WARL: Bits 3 (Software), 7 (Timer), and 11 (External) | **Machine Interrupt Enable**: per-channel masks |
| `0x305` | `mtvec` | WARL: Bits 31..2 base; Bits 1..0 snaps modes $> 1$ to 0 | **Machine Trap Vector**: handler base and mode (0 Direct, 1 Vectored) |
| `0x340` | `mscratch` | Full 32-bit Read / Write | **Machine Scratch**: dedicated handler stack-swap word |
| `0x341` | `mepc` | WARL: clears Bits 1..0 (`val & 0xFFFF_FFFC`) | **Machine Exception PC**: saved resume address |
| `0x342` | `mcause` | Full 32-bit Read / Write | **Machine Trap Cause**: Bit 31 (1 IRQ / 0 exception) + cause code |
| `0x343` | `mtval` | Full 32-bit Read / Write | **Machine Trap Value**: offending address or instruction word |
| `0x344` | `mip` | Software (Bit 3) and External (Bit 11) writable; Timer (Bit 7) live wire | **Machine Interrupt Pending**: pending latches and `mtime >= mtimecmp` |
| `0xB00` / `0xB80` | `mcycle` / `mcycleh` | Two 32-bit Read / Write halves | **Machine Cycle Counter**: increments once per `step()` in oracle (or clock cycle on silicon) |
| `0xB02` / `0xB82` | `minstret` / `minstreth` | Two 32-bit Read / Write halves | **Machine Instructions Retired**: counts non-trapping retirements |
| `0xF11`–`0xF14` | `mvendorid`–`mhartid` | Read-Only zero; writes trap | Static vendor, architecture, implementation, and hart (0) IDs |

Registers `mie` and **Machine Interrupt Pending** (`mip`) align three interrupt channels identically (`self._live_mip() & self.mie`, gated by MIE):
- **Software (Bit 3)**: **Machine Software Interrupt Enable** (**MSIE**) pairs with **Machine Software Interrupt Pending** (**MSIP**).
- **Timer (Bit 7)**: **Machine Timer Interrupt Enable** (**MTIE**) pairs with **Machine Timer Interrupt Pending** (**MTIP**, wired to `mtime >= mtimecmp`).
- **External (Bit 11)**: **Machine External Interrupt Enable** (**MEIE**) pairs with **Machine External Interrupt Pending** (**MEIP**).

Non-atomic read-modify-write sequences risk losing CSR updates if an interrupt lands mid-sequence.
Therefore, [`Oracle._exec_zicsr`](../sim/oracle.py#L1215-L1242) executes atomic **Read and Write** (`csrrw`), **Read and Set** (`csrrs`), and **Read and Clear** (`csrrc`) plus immediate variants (`csrrwi`, `csrrsi`, `csrrci`) with 5-bit unsigned source `uimm = insn[19..15]`:

| Mnemonic | `funct3` | Atomic Operation | Write Suppression Rule |
| :--- | :---: | :--- | :--- |
| **`csrrw`** / **`csrrwi`** | 1 / 5 | Writes `src` to `csr` and returns `old` in `rd` | Always attempts write (`csrrw x0, misa, x0` traps) |
| **`csrrs`** / **`csrrsi`** | 2 / 6 | Writes `old \| src` to `csr` and returns `old` in `rd` | Suppresses write if `rs1 == 0` / `uimm == 0` (`csrr` read alias) |
| **`csrrc`** / **`csrrci`** | 3 / 7 | Clears 1-bits of `src` (`old & ~src`) and returns `old` | Suppresses write if `rs1 == 0` / `uimm == 0` |

Inside [`Oracle._exec_zicsr`](../sim/oracle.py#L1215-L1242), a shared `src_val = d.rs1` field dispatches register and immediate forms while skipping the retirement `minstret` bump on explicit counter writes:

<!-- book-sync: Oracle._exec_zicsr['src_val = d.rs1'..'csr_addr in (CSR_MINSTRET'] -->
<<< @/systems/brain/sim/oracle.py#L1224-L1240

Six system and memory-ordering instructions (`opcode` `0x73`, `funct3 = 0` in [`Oracle._exec_system`](../sim/oracle.py#L1244-L1265); `opcode` `0x0F` in [`Oracle._exec_misc_mem`](../sim/oracle.py#L1208-L1213)) manage traps, breakpoints, return, and ordering:

| Instruction | Opcode / Encoding | Architectural Effect |
| :--- | :--- | :--- |
| **Environment Call** (`ecall`) | `0x0000_0073` (`0x73`) | Raises synchronous request trap (`mcause = 11` in M-mode) |
| **Environment Breakpoint** (`ebreak`) | `0x0010_0073` (`0x73`) | Sets host stop flag `self.halted = True` and traps (`mcause = 3`) |
| **Machine Trap Return** (`mret`) | `0x3020_0073` (`0x73`) | Restores MIE from MPIE, sets MPIE to 1, jumps to `mepc` |
| **Wait for Interrupt** (`wfi`) | `0x1050_0073` (`0x73`) | Retires cleanly as a no-op inside sequential simulation |
| **Memory Barrier** (`fence`) | `opcode` `0x0F`, `funct3 = 0` | Retires as no-op because oracle accesses commit in order |
| **Instruction Barrier** (`fence.i`) | `opcode` `0x0F`, `funct3 = 1` | Flushes separate instruction cache if present; no-op here (`funct3 > 1` traps) |

### Trap Entry and Return Choreography

When an enabled IRQ or synchronous exception fires, hardware transitions atomically without altering any general-purpose register `x1`–`x31`.
In one atomic step, hardware saves aligned `cur_pc & 0xFFFF_FFFC` to `mepc`, records `mcause` and `mtval`, saves MIE into MPIE while clearing MIE to 0, and jumps to `mtvec`.
On Direct mode (`mtvec[1..0] = 0`), every trap enters `base`; on Vectored mode (`mode = 1`), exceptions still enter `base` while IRQs enter `u32(base + 4 * code)`.
When the handler finishes, `mret` restores MIE from MPIE and jumps back to `mepc`.
Toggle between Timer IRQ vs. synchronous `ecall` and Direct vs. Vectored dispatch to trace all four columns:

<TrapChoreographyDiagram />

[`Oracle._check_pending_interrupt`](../sim/oracle.py#L1060-L1074) arbitrates pre-fetch interrupts (MEIP > MSIP > MTIP), and [`Oracle._take_trap`](../sim/oracle.py#L1012-L1030) executes the atomic CSR update:

<!-- book-sync: Oracle._take_trap -->
<<< @/systems/brain/sim/oracle.py#L1012-L1030

Every trap source obeys one strict priority ranking and `(mcause, mepc, mtval)` specification:

| Step Priority | Trap Event | `mcause` | Saved `mepc` & `mtval` |
| :---: | :--- | :---: | :--- |
| **1–3** | External (**MEIP**), Software (**MSIP**), Timer (**MTIP**) | `0x8000_000B`, `_0003`, `_0007` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = 0` |
| **4–5** | Fetch PC Misaligned / Fetch Access Fault | `0` / `1` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = cur_pc` |
| **6** | Illegal Instruction (`opcode`/`funct3`/`funct7`/CSR) | `2` (`CAUSE_ILLEGAL_INSN`) | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = insn` |
| **7** | `ebreak` / `ecall` | `3` / `11` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = cur_pc` / `0` |
| **8** | Taken Branch or Jump Target Misaligned | `0` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = target` |
| **9–10** | Load/Store Misaligned (`4`/`6`) & Access Fault (`5`/`7`) | `4`/`6` and `5`/`7` | `mepc = cur_pc & 0xFFFF_FFFC`; `mtval = addr` |

Tracing three `mtvec` triggers from `pc = 0x0000_0020` with global MIE = 1 shows WARL masking and Vectored dispatch concretely (verified in [`test_clint_timer_interrupt_and_ecall_handler`](../tb/test_oracle.py#L788-L846) and [`test_vectored_mtvec_dispatch_and_sync_ecall_fallback`](../tb/test_oracle.py#L849-L883)):

| Written `mtvec` | Stored `mtvec` (WARL) | Trap Event (`mcause`) | Saved State | Next `pc'` |
| :---: | :---: | :--- | :--- | :---: |
| `0x1000_0103` | `0x1000_0100` (Direct, mode 0) | Timer IRQ 7 (`0x8000_0007`) | `mepc = 0x0020`, `MPIE = 1`, `MIE = 0` | `0x1000_0100` |
| `0x1000_0101` | `0x1000_0101` (Vectored, mode 1) | Timer IRQ 7 (`0x8000_0007`) | `mepc = 0x0020`, `MPIE = 1`, `MIE = 0` | `0x1000_011C` (`base + 4 * 7`) |
| `0x1000_0101` | `0x1000_0101` (Vectored, mode 1) | Sync `ecall` (`0x0000_000B`) | `mepc = 0x0020`, `MPIE = 1`, `MIE = 0` | `0x1000_0100` (exceptions use `base`) |

Define $\texttt{base} = \texttt{mtvec} \mathbin{\&} \texttt{0xFFFF\_FFFC}$, $\texttt{mode} = \texttt{mtvec} \mathbin{\&} 3$, $\text{irq} \in \{0, 1\}$ (Bit 31 of $\texttt{mcause}'$), $\texttt{code} = \texttt{mcause}' \mathbin{\&} \texttt{0x7FFF\_FFFF}$, and indicator $\mathbb{I}[\text{cond}] \in \{0, 1\}$ ($1$ when $\text{cond}$ holds, $0$ otherwise).
For trap entry (using primes for post-transition values):

$$\begin{aligned}
\texttt{mepc}' &= \texttt{pc} \mathbin{\&} \texttt{0xFFFF\_FFFC} \\
\texttt{MPIE}' &= \texttt{MIE}, \qquad \texttt{MIE}' = 0 \\
\texttt{pc}' &= \left(\texttt{base} + 4 \cdot \mathbb{I}[\text{irq} = 1 \land \texttt{mode} = 1] \cdot \texttt{code}\right) \bmod 2^{32}
\end{aligned}$$

For trap return (`mret`):

$$\begin{aligned}
\texttt{MIE}' &= \texttt{MPIE}, \qquad \texttt{MPIE}' = 1 \\
\texttt{pc}' &= \texttt{mepc} \mathbin{\&} \texttt{0xFFFF\_FFFC}
\end{aligned}$$

Three design rules govern every **Interrupt Service Routine** (**ISR**) written against these equations:
1. **Nested-IRQ Shield**: Clearing MIE to 0 lets the ISR save context safely before `mret` restores prior MIE.
2. **Async vs. Sync Resume**: An IRQ clears its source (e.g., `mtimecmp`) and keeps `mepc` unchanged, whereas `ecall` sets `mepc = mepc + 4` to skip the calling word.
3. **Zero-Clobber `mscratch` Swap**: Because all 31 general-purpose registers `x1`–`x31` hold live program values, running `csrrw x2, mscratch, x2` saves `x2` and loads the ISR stack pointer atomically.


## 7. Custom Neural Multiply-Accumulate Extension

Running real-time neural inference inside a quadruped control loop reduces to dense matrix-vector dot products plus a per-neuron **bias** $c + \sum_j a_j b_j$.
Our controller runs a 50 Hz (20 ms, or $1{,}000{,}000$-cycle at 50 MHz) walking policy over 48 sensor inputs.
Its neural network (**Multi-Layer Perceptron**, or MLP) has layer widths 48, 128, 128, and 12, totaling $48 \times 128 + 128 \times 128 + 128 \times 12 = 24{,}064$ 16-bit weights.
Storing those 24,064 weights takes 47.0 KB, fitting inside the 64 KB on-chip BRAM from Section 5.
In base RV32IM, evaluating one weight pair with signed 16-bit loads, multiplications, additions, overflow clamping branches, pointer steps, and loop control takes 18 instructions.
Adding one custom dual-lane instruction shrinks that loop body to 7 instructions per weight pair.

### Saturating Clamping and Dual-Lane Datapath

In modular arithmetic, overflowing a signed 32-bit sum wraps from $+2^{31} - 1$ to $-2^{31}$, reversing a motor command from full forward torque to full reverse torque.
**Saturating arithmetic** prevents violent sign flips by clamping any out-of-range sum to $[\texttt{INT32\_MIN}, \texttt{INT32\_MAX}]$ via [`sat32`](../sim/oracle.py#L321-L327):

<!-- book-sync: sat32 -->
<<< @/systems/brain/sim/oracle.py#L321-L327

Two physical limits on Section 1's FPGA target shape our custom **Apex Neural Multiply-Accumulate** (**Xapex**) extension (`opcode` `0x0B`):
1. **Register-File Port Limit**: FPGA logic blocks favor a two-read, one-write (2R1W) register file rather than a three-read port (`rs1`, `rs2`, and an accumulator).
   Holding a dedicated signed 32-bit accumulator (`self.mac_acc`) inside [`Oracle`](../sim/oracle.py#L835-L1347) supplies that third operand without adding register-file read ports.
2. **Hardwired 18-Bit DSP Blocks**: Dedicated FPGA **Digital Signal Processing** (**DSP**) slices provide fast $18 \times 18$-bit signed multipliers.
   Packing lower halfword `a0, b0` (Bits 15..0) and upper halfword `a1, b1` (Bits 31..16) into `rs1` and `rs2` runs two parallel lanes (**Single Instruction, Multiple Data**, or SIMD).
   Helper [`s16`](../sim/oracle.py#L316-L318) extracts each 16-bit lane as a signed value:

<!-- book-sync: s16 -->
<<< @/systems/brain/sim/oracle.py#L316-L318

All four Xapex instructions share `opcode` `0x0B` and `funct7` `0x00`, encoded via [`enc_mac`](../sim/oracle.py#L426-L428) and dispatched by `funct3`:

| Mnemonic | `funct3` | Inputs Used | Hardware Operation | Register Writeback |
| :--- | :---: | :--- | :--- | :--- |
| **`mac rd, rs1, rs2`** | 0 | `rs1`, `rs2`, `mac_acc` | Sets `mac_acc` to `sat32(mac_acc + a0*b0 + a1*b1)` | Writes `u32(mac_acc)` to `rd` (`x0` discards) |
| **`mac.clr rd, rs1, rs2`** | 1 | `rs1`, `rs2` | Sets `mac_acc` to `sat32(a0*b0 + a1*b1)` | Writes `u32(mac_acc)` to `rd` (`x0` discards) |
| **`mac.set rd, rs1`** | 2 | `rs1` | Preloads `mac_acc` from `s32(rs1)` | Writes `u32(rs1)` to `rd` (`x0` discards) |
| **`mac.get rd`** | 3 | `mac_acc` | Reads accumulator without change | Writes `u32(mac_acc)` to `rd` (`x0` discards) |

Trace halfword slicing, twin multipliers, the base 2-to-1 **multiplexer** (**MUX2** selecting `0` vs. saved `mac_acc`), clamping, and `x0` discard:

<XapexMacDatapath />

A worked execution shows dual-lane packing directly: load `rs1 = 0x0003_FFFE` (`a1 = +3`, `a0 = -2`) and `rs2 = 0x0005_0004` (`b1 = +5`, `b0 = +4`).
Executing `mac.clr x3, x1, x2` evaluates `(-2)(4) + (3)(5) = -8 + 15 = 7`, writing `0x0000_0007` into both `mac_acc` and `x3`.
Inside [`Oracle._exec_mac`](../sim/oracle.py#L1267-L1284), the simulator validates `funct7 == 0x00` and updates `self.mac_acc` through [`sat32`](../sim/oracle.py#L321-L327):

<!-- book-sync: Oracle._exec_mac['if d.funct3 in (MAC_F3_ACC, MAC_F3_CLR):'..'self.mac_acc = sat32'] -->
<<< @/systems/brain/sim/oracle.py#L1276-L1281

To accumulate long vectors without touching working registers, `mac.clr x0, x14, x15` ignores prior `mac_acc` (setting `base_acc = 0`) and discards the register writeback into `x0`.
Rewriting Section 6's array-sum loop for a neural dot product (`x10` = bias, `x11` = weights, `x12` = inputs, `x13` = pair count) takes only 7 instructions per pair:

```asm
    mac.set x0, x10       # Preload bias into mac_acc (x0 discards copy)
dot_loop:
    lw      x14, 0(x11)   # Load packed weight pair (a1, a0)
    lw      x15, 0(x12)   # Load packed input pair (b1, b0)
    mac     x0, x14, x15  # mac_acc = sat32(mac_acc + a0*b0 + a1*b1)
    addi    x11, x11, 4   # Advance weight pointer by 4 bytes
    addi    x12, x12, 4   # Advance input pointer by 4 bytes
    addi    x13, x13, -1  # Decrement weight-pair counter
    bne     x13, x0, -24  # Jump back 6 instructions (0x1C - 24 = 0x04)
    mac.get x10           # Read clamped neuron output into x10
```

Comparing instruction counts against Section 6's scalar RV32IM style quantifies the savings on the 24,064-weight (12,032-pair) walking policy at an idealized 1-cycle-per-instruction 50 MHz baseline against the 20 ms frame budget (1,000,000 cycles):

| Implementation | Loop Instructions / Pair | Total Loop Instructions (24,064 Weights) | Idealized 50 MHz Time (1 CPI) |
| :--- | :---: | :---: | :---: |
| **Base RV32IM Loop** (`lh`, `mul`, `add`, clamp branch) | 18 | 216,576 | 4.33 ms (21.7% of 20 ms budget) |
| **Xapex SIMD Loop** (`lw`, `mac`, pointer updates) | 7 | 84,224 | 1.68 ms (8.4% of 20 ms budget, 2.6x fewer ops) |

Real multi-cycle multiply latency multiplies scalar instruction time further, making Xapex headroom vital (verified in [`test_xapex_custom_mac_dot_product_and_saturation`](../tb/test_oracle.py#L1308-L1366)).

### First-Step Saturation and Order Sensitivity

Starting a dot product with `mac.clr` (`base_acc = 0`) raises a natural boundary question: can a single dual-lane instruction still saturate?
Checking both extremal input pairs shows that positive saturation occurs on one unique input pair while negative saturation never happens:

| Input Pair (`rs1`, `rs2`) | Exact Sum of Lane Products | Saturation Outcome |
| :--- | :--- | :--- |
| `0x8000_8000`, `0x8000_8000` | $(-2^{15})^2 + (-2^{15})^2 = +2^{31}$ | Clamps ($\texttt{INT32\_MAX} + 1 \to \texttt{INT32\_MAX}$) |
| `0x8000_8000`, `0x7FFF_7FFF` | $2(-2^{15})(2^{15} - 1) = -2^{31} + 2^{16}$ | Stays inside ($> \texttt{INT32\_MIN}$) |

Because every unpacked 16-bit signed lane lives in $[-2^{15}, 2^{15} - 1]$, each lane product $p_i = a_i b_i$ ($i \in \{0, 1\}$) obeys:

$$-2^{30} + 2^{15} = (-2^{15})(2^{15} - 1) \le p_i \le (-2^{15})^2 = +2^{30}$$

Summing both lanes gives extrema $S_{\min} = -2^{31} + 2^{16} > \texttt{INT32\_MIN}$ (no first-step negative saturation) and $S_{\max} = +2^{31} = \texttt{INT32\_MAX} + 1$.
Whenever any lane avoids $(-2^{15}, -2^{15})$, its product is at most $(-2^{15})(-2^{15} + 1) = 2^{30} - 2^{15}$, bounding $p_0 + p_1 \le 2^{31} - 2^{15} < \texttt{INT32\_MAX}$.
Thus `mac.clr` clamps to `INT32_MAX` on step one if and only if all four halfwords equal $-2^{15}$ (`0x8000_8000`, `0x8000_8000`).

Across multi-step vectors, clamping on *every* `mac` makes accumulation order-sensitive whenever an intermediate sum hits `INT32_MAX`.
Starting from `mac_acc = INT32_MAX - 255` with term $A = +500$ and term $B = -400$ produces two different outcomes:
- **Positive Peak First** ($A$ then $B$): Adding $+500$ clamps `INT32_MAX + 245` down to `INT32_MAX` (discarding 245), so adding $-400$ ends at `INT32_MAX - 400`.
- **Negative Offset First** ($B$ then $A$): Adding $-400$ drops to `INT32_MAX - 655`, so adding $+500$ stays unclamped at `INT32_MAX - 155`.


## 8. Unified Decoding and Lockstep Verification

With every instruction family, memory window, trap priority, and neural extension specified, we now close Section 1's verification contract.
That contract proves two invariants before any circuit code is written.
First, every 32-bit machine word must decode deterministically without overlap.
Second, per-step comparison work must stay bounded so hardware simulation checks match the Python oracle in constant time per step.

### Unified 32-Bit Instruction Decoder

Every machine word fetched by the `brain` CPU maps onto twelve disjoint 7-bit primary `opcode` values ending in `0b11`, or raises `CAUSE_ILLEGAL_INSN = 2`.
Those twelve primary opcodes and the unassigned trap class partition the 7-bit `opcode` space (`0x00`..`0x7F`) without overlap.
Within each group, secondary selectors (`funct3`, `funct7`, 12-bit CSR addresses, and fixed system constants) partition all legal encodings disjointly.
Therefore, every 32-bit integer maps to at most one operation or the illegal-instruction trap, while Xapex (`0x0B`) reuses standard R-type register fields.
The table covers all twelve `opcode` partitions, legal selectors, and trapped patterns:

| Primary `opcode` | Format & Group | Secondary Partition Rule | Unassigned / Illegal Patterns |
| :---: | :--- | :--- | :--- |
| `0x03` | I-Type Loads | `funct3` in `{0, 1, 2, 4, 5}` (`lb`, `lh`, `lw`, `lbu`, `lhu`) | `funct3` in `{3, 6, 7}` traps (`mcause` 2) |
| `0x0B` | R-Type Xapex | `funct7 == 0x00` and `funct3` in `{0, 1, 2, 3}` | Any other `funct7` or `funct3 >= 4` traps |
| `0x0F` | I-Type Ordering | `funct3` in `{0, 1}` (`fence`, `fence.i`) | `funct3 >= 2` traps |
| `0x13` | I-Type Integer | `funct3` in `{0, 2, 3, 4, 6, 7}`; shifts 1 (`0x00`) and 5 (`0x00`/`0x20`) | `funct3 == 1` traps for `funct7 != 0x00`; `funct3 == 5` traps for `funct7` outside `{0x00, 0x20}` |
| `0x17` | U-Type PC Offset | Unique `auipc` encoding (no `funct3`/`funct7`) | None (all upper 25 bits legal) |
| `0x23` | S-Type Stores | `funct3` in `{0, 1, 2}` (`sb`, `sh`, `sw`) | `funct3 >= 3` traps |
| `0x33` | R-Type Integer / RV32M | `funct7 == 0x00` (all 8 `funct3`), `0x01` (all 8 RV32M), `0x20` (`funct3` 0 or 5) | Any other `funct7` or `0x20` sub-code traps |
| `0x37` | U-Type Upper Load | Unique `lui` encoding (no `funct3`/`funct7`) | None (all upper 25 bits legal) |
| `0x63` | B-Type Branches | `funct3` in `{0, 1, 4, 5, 6, 7}` (`beq`..`bgeu`) | `funct3` in `{2, 3}` traps |
| `0x67` | I-Type Indirect Jump | `funct3 == 0` (`jalr`) | `funct3 != 0` traps |
| `0x6F` | J-Type Direct Jump | Unique `jal` encoding (no `funct3`/`funct7`) | None (all upper 25 bits legal) |
| `0x73` | I-Type System / CSR | `funct3 == 0` exact `ecall`/`ebreak`/`mret`/`wfi`; `funct3` in `{1, 2, 3, 5, 6, 7}` valid CSR | Other `funct3 == 0` words, `funct3 == 4`, unimplemented CSRs, or read-only writes trap |

Toggle individual bit columns in the wire decoder to inspect how `opcode`, sub-selectors, and illegal-trap boundaries respond:

<RiscvBitfieldDecoder />

### Deterministic Fetch and Retirement Priority

Live peripheral signals such as timer alarms and external interrupts can coincide on a single instruction step.
If hardware and the oracle ordered counter ticks, interrupt checks, and alignment faults differently, lockstep checks would fail on boundary steps.
[`Oracle.step()`](../sim/oracle.py#L1289-L1329) wraps 64-bit counters modulo $2^{64}$ with `MASK64` (`0xFFFF_FFFF_FFFF_FFFF`) and runs one fixed pre-fetch sequence.
Every call returns a 10-field [`StepTrace`](../sim/oracle.py#L708-L729) receipt recording the step's observable transition:

<!-- book-sync: Oracle.step['cur_pc = self.pc'..'insn = fetched'] -->
<<< @/systems/brain/sim/oracle.py#L1291-L1302

Five strict ordering rules govern every execution step inside [`step()`](../sim/oracle.py#L1289-L1329):
1. **Pre-Fetch Clock Advance**: `mcycle` and `mtime` increment modulo $2^{64}$ before interrupt checks so a deadline expiring on step $k$ fires on step $k$.
2. **Pre-Fetch Interrupt Priority**: Enabled external, software, and timer interrupts preempt `cur_pc` before fetch, preventing speculative memory reads.
3. **Fetch Alignment and Access Check**: [`_fetch_instruction`](../sim/oracle.py#L1076-L1083) checks 4-byte `cur_pc` alignment before reading memory and returns an early fetch-fault [`StepTrace`](../sim/oracle.py#L708-L729) on misalignment or unmapped access.
4. **Fault-Checked Operand Latching**: Unsigned register reads (`rs1_u`, `rs2_u`) latch prior inputs before writeback.
   Dispatch helpers validate legality, alignment, bus bounds, and CSR permissions before mutating memory, CSRs, or `mac_acc`.
   They return either a trap [`StepTrace`](../sim/oracle.py#L708-L729) or a non-trapping [`ExecOutcome`](../sim/oracle.py#L732-L750) record carrying `suppress_minstret` for explicit `minstret` writes.
5. **Atomic Retirement Commit**: Non-trapping steps enforce `x0` protection via [`_set_reg`](../sim/oracle.py#L1049-L1055), update `self.pc`, and increment `minstret` unless `suppress_minstret` is set.
   Thus, starting from reset (`mcycle = minstret = 0`) without manual writes to those counters keeps $(\texttt{mcycle} - \texttt{minstret}) \bmod 2^{64}$ equal to total traps modulo $2^{64}$.

### Precise Faults and Inductive Trace Equivalence

Comparing 32 general-purpose registers, control registers, and 48 MB of memory after every step would cost millions of checks per step.
Instead, [`Oracle.step()`](../sim/oracle.py#L1289-L1329) logs only the deltas of a single step inside the 10-field [`StepTrace`](../sim/oracle.py#L708-L729) receipt:

<!-- book-sync: StepTrace -->
<<< @/systems/brain/sim/oracle.py#L708-L729

Normal retirement writes at most one general-purpose register and at most one memory address.
Traps freeze `x1`–`x31`, `mac_acc`, memory, and `minstret`, writing only the four trap CSRs (`mstatus`, `mepc`, `mcause`, `mtval`).
This table maps all ten `StepTrace` fields across normal retirement versus traps and interrupts:

| Trace Fields | Normal Retirement | Trap / Interrupt | Verification Purpose |
| :--- | :--- | :--- | :--- |
| `pc`, `insn` | Executed PC and 32-bit word | Offending `cur_pc` and fetched word (0 on fetch fault or IRQ) | Pinpoints instruction address and opcode |
| `next_pc` | `cur_pc + 4` or branch/jump/`mret` target | Handler vector address from `mtvec` | Verifies control flow and vector dispatch |
| `rd`, `rd_val` | Destination index and `u32` value (0 if `x0` or none) | 0 and 0 (zero register mutation) | Enforces writeback equality and `x0` lock |
| `mem_addr`, `mem_val`, `mem_write` | Byte address, value, direction (`None`/`False` if non-memory) | `None`, `None`, `False` (zero memory mutation) | Audits data width, endianness, and MMIO order |
| `trap_cause`, `interrupt` | `None`, `False` | `mcause` word and boolean interrupt flag | Confirms trap priority and cause attribution |

Step through pre-fetch ticks, interrupt preemption, normal retirement, and emitted `StepTrace` receipts in the trace explorer:

<OracleStepTracer />

Two verification guarantees close Section 1's lockstep contract ($S_{t+1} = \texttt{step}(S_t)$):
1. **Precise Exception Atomicity**: Any trapping step leaves `x1`–`x31`, `mac_acc`, memory contents, and `minstret` identical to their pre-step state.
2. **$O(1)$ Inductive Lockstep Check**: Hardware verification tests equivalence step by step under the assumption that hardware monitors its register write port and memory write port directly.
   - **Base Case ($t = 0$)**: Reset initializes both hardware and oracle to identical architectural state $S_0^{\text{hardware}} = S_0^{\text{oracle}}$.
   - **Inductive Step ($t \to t+1$)**: Under identical step inputs, matching the 10-field `StepTrace` verifies every logged `pc`, `x0`–`x31` writeback, memory store, and trap transition in constant work per step.
   Divergences inside unlogged internal state (CSRs such as `mscratch`/`mie` or `mac_acc`) surface on readback via `csrr*`, `mac.get`, non-`x0` `mac` writeback, or subsequent traps.

## Chapter Summary

This summary table maps each architectural contract verified in [`oracle.py`](../sim/oracle.py) to the hardware chapter that implements it:

| Architectural Contract | Key Deliverable in `oracle.py` | Implementing Chapter |
| :--- | :--- | :--- |
| **Executable Golden Model** | `Oracle.step()` & 10-field `StepTrace` receipts | Chapter 4 (*Single-Cycle Processor Design*) |
| **Fixed-Width Modular Algebra** | `u32`, `s32`, `sign_extend`, `trunc_div_s32` | Chapter 2 (*Combinational and Sequential Logic*) |
| **RV32IM Instruction Encoding** | 6-format decoder (`DecodedInsn.decode`) & `x0` lock | Chapters 2, 4, and 5 |
| **Memory Map & Peripherals** | `SparseMemory`, `Clint`, `Uart0` | Chapters 3, 4, and 5 |
| **Zicsr Control & Trap Choreography** | Atomic `csrr*`, `mret`, `mtvec` Direct/Vectored dispatch | Chapter 5 (*Multi-Cycle Arithmetic and Traps*) |
| **Custom Xapex SIMD Neural MAC** | `s16` lanes, `mac_acc`, `sat32` clamping | Chapter 5 (*Multi-Cycle Arithmetic and Traps*) |


