# Apex Technical Artifact Authoring Calibration Log

Persistent ledger of code/testbench review lessons and audit blind spots graduated into [SKILL.md](../../.agents/skills/code-author/SKILL.md) and [scripts/check_code.py](../../scripts/check_code.py).

## Entry 001 — `brain-01` Oracle & Testbench Audit (2026-11-16)

- **Trigger**: Inline code review and Staff-Engineer audit of `systems/brain/sim/oracle.py` and `systems/brain/tb/test_oracle.py`.
- **Lessons & Upstream Fixes**:
  1. **Pedagogical Inline `#` Why-Comments**: Removing large code dumps from chapters requires architectural state fields, hardware register masks, `WARL` rules, host-language sign/mask nuances (e.g., unsigned `MASK32 ^` instead of negative `~` complements), and MMIO width guards to live clearly right next to the Python/SV/C lines they govern.
     - *Healed By*: Added Pass 2 & Pass 3 inline commentary grading criterion in `SKILL.md`.
  2. **Hardware Spec Bit-Alignment Precision**: `_take_trap` must enforce `IALIGN=32` (`pc & 0xFFFF_FFFC`) on `mepc`, and test cases triggering trap handlers sequentially must account for cumulative interrupt-enable side effects (`MIE + MEIE + MEIP`) so tests do not accidentally fire unintended traps before `EBREAK`.
     - *Healed By*: Updated `oracle.py` (`100%` line coverage across `684/684` statements in `test_oracle.py`) and encoded adversarial edge-case coverage rules in Pass 3.

## Entry 002 — Textbook-Grade Python Readability & Literary Code Audit (`U7`, 2026-11-16)

- **Trigger**: User critique asking to scrutinize Python code readability across `systems/brain/sim/oracle.py`, `systems/brain/tb/test_oracle.py`, and `scripts/` with the same rigor applied to prose.
- **What Was Missed Upstream**:
  1. Single code auditor focused on functional correctness and missed **literary readability**: raw hex opcodes (`0x37`, `0x13`, `0x33`, `0x73`) in dispatchers/tests, opaque 3/4-element positional return tuples (`tuple[int, int, int, bool]`, `tuple[int, int, int]`), inconsistent `_exec_*` fault signaling (`None` vs. `StepTrace`), duplicated truncation division / MMIO guard logic, local imports, and cramped `assert a and b and c` lines.
- **Healed By**:
  1. Hardened `scripts/check_code.py` to reject `> 2`-item positional tuple return annotations, nested local imports (`# code-gate: allow-local-import`), and compound `assert ... and ...` statements in `test_*.py` (+ regression tests in `scripts/tests/test_self_healing_gates.py`).
  2. Split Pass 3 into **2 parallel specialist `research` subagents** (*Architecture & Spec Auditor* + *Code Readability & Literary Clarity Critic*) with post-refactor re-review convergence.
  3. Refactored `scripts/check_book.py` (`FenceBlock`, `ChapterValidationResult`), `scripts/step.py` (`BookChapterMatch`), `oracle.py` (`OPCODE_*`, `F3_*`, `F7_*`, `ExecOutcome`, `trunc_div_s32`, `_check_clint_access`, `_check_uart_access`), and `test_oracle.py` (readable destination-first instruction builders, zero dead reads/resets, single-invariant asserts).

## Entry 003 — Declarative Codecs, Scoped Enums & Module Cohesion (`#33`, 2026-12-03)

- **Trigger**: Architecture and readability audit of `systems/brain/sim/oracle.py` (1,387 LOC) after it already passed `check_code.py`, `<= 80`-LOC limits, and 100% test coverage.
- **What Was Missed Upstream**:
  1. "Constant-washed" mirrored shift/mask boilerplate (`enc_*` vs. `_dec_imm_*` across 33 slice constants), ~160 flat prefix-soup globals (`OPCODE_*`, `F3_*`, `CSR_*`, `CAUSE_*`), a 1,387-line multi-subsystem file with a 520-line forward split, string-keyed `getattr`/`setattr` reflection in `Clint`/`_CSR_SPECS`, and cross-module `_private` imports (`_dec_imm_*` in `test_regfile_imm.py`).
- **Healed By**:
  1. Updated `code-author` (`SKILL.md` Pass 1.2/2.2, `rubric_code_clarity.md` Items 1–3, `rubric_code_arch.md` Item 1) to require module cohesion, scoped `IntEnum`/`IntFlag` taxonomies, single-source declarative codecs for symmetric pack/unpack logic, typed interfaces over `getattr`/`setattr`, and public shared helpers.
  2. Refactored `systems/brain/sim/` into `isa.py` (`BitField`, `ImmFormat`, `Counter64`, scoped enums, `asm`), `bus.py` (`BusDevice`, `SystemBus`), `csrs.py` (`CsrBank`), and `oracle.py` (`AluOp`, `_MULDIV_OPS`), and added directory target expansion to `scripts/check_code.py`.

