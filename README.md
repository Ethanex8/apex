# Apex: Autonomous Quadruped from Custom Silicon to Locomotion

A full-stack robotics platform engineered from first principles—comprising a custom RISC-V processor and 6-layer carrier board (`brain`), force-controlled brushless actuators (`drive`), solid-state power protection (`power`), a 3-DOF hopping leg (`limb`), simulator-trained locomotion (`walker`), and synchronized stereo navigation (`sight`).

- **Target Platform**: About 2.5 kg Desktop Research Class (about 35 cm long, < 22 V touch-safe power, < 2.5 N·m finger-safe joints)
- **Estimated BOM**: About \$1,501 for robot parts across roughly 12 months (about \$125/mo), plus about \$310–\$540 for reusable bench instruments if needed
- **Scope**: **154 / 186 design & simulation steps (`83%`)** paired with **32 hardware assembly and laboratory bring-up sessions**.

---

## Active Milestone

**Current Focus**: **`brain-05`** (🔧 Bench · ⬜ Pending) — **Bench 1: Order Tang Primer 20K FPGA + Logic Analyzer & Flash Serial Echo**

- **First Principles**: Connecting simulated logic-gate waveforms to physical 3.3V copper pins and baud clock accuracy
- **Verification Gate**: `Serial terminal echoes typed characters cleanly at 115200 baud and logic analyzer decodes valid 8N1 UART timing`

```bash
uv run --with pyyaml python3 scripts/step.py status   # Progress across all 6 subsystems
uv run --with pyyaml python3 scripts/step.py next     # Inspect next pending step & verification gate
python3 scripts/check_code.py                         # Run AST, Ruff, mypy, ShellCheck, C/H & Verilator gates
uv run --with pyyaml python3 scripts/build.py --check # Validate roadmap invariants, book sync & doc consistency
```

---

## Subsystems

| # | Subsystem | Scope | Progress | Design / Bench | Timeline |
| :---: | :--- | :--- | :---: | :---: | :---: |
| **1** | [**`brain`**](./systems/brain/) | Custom CPU on FPGA, 6-Layer Circuit Board, C Compiler & Real-Time OS | `█░░░░░░░` **4 / 42** | 36 / 6 | 10–12 weeks (8–12 hr/wk) |
| **2** | [**`drive`**](./systems/drive/) | Force-Controlled Brushless Motor Driver & 8:1 Gearbox | `░░░░░░░░` **0 / 30** | 24 / 6 | 7–8 weeks |
| **3** | [**`power`**](./systems/power/) | Smart Power Distribution, Soft Startup & Electronic Breaker Spine | `░░░░░░░░` **0 / 24** | 19 / 5 | 5–6 weeks |
| **4** | [**`limb`**](./systems/limb/) | 3-Joint Force-Controlled Leg & Tabletop Hopping Stand | `░░░░░░░░` **0 / 28** | 23 / 5 | 6–7 weeks |
| **5** | [**`walker`**](./systems/walker/) | 4-Legged Autonomous Quadruped (Dynamics, Balance & Learned Locomotion) | `░░░░░░░░` **0 / 34** | 28 / 6 | 8–10 weeks |
| **6** | [**`sight`**](./systems/sight/) | Synchronized Stereo Vision, 3D Mapping & Autonomous Navigation | `░░░░░░░░` **0 / 28** | 24 / 4 | 6–8 weeks |

---

## Repository Guide

- [**`Apex Engineering Companion`**](https://ethanex8.github.io/apex/) — 8-part, 34-chapter VitePress companion ([`book/`](./book/index.md)) pairing canonical textbook reading maps with synchronized source excerpts, real-hardware tradeoffs, and interactive schematics.
- [**`VISION.md`**](./VISION.md) — Dual-processor architecture, electrical and protocol interface contracts, safety limits, and bill of materials.
- [**`docs/DEVELOPMENT.md`**](./docs/DEVELOPMENT.md) — Local environment setup, simulator provisioning, CI gate commands, and generated-doc workflow.
- [**`docs/REVIEW_PROCESS.md`**](./docs/REVIEW_PROCESS.md) — 3-tier PR review protocol, anti-cheating calibration gates, and workflow flowchart.
- [**`GEMINI.md`**](./GEMINI.md) & [**`docs/STYLE_DECISIONS.md`**](./docs/STYLE_DECISIONS.md) — Platform invariants, [`CHAPTER_TEMPLATE.md`](./docs/CHAPTER_TEMPLATE.md), and [`notation.yaml`](./docs/notation.yaml).
- [**`docs/CHAPTER_INDEX.md`**](./docs/CHAPTER_INDEX.md) & [**`docs/BOOK_LEDGER.md`**](./docs/BOOK_LEDGER.md) — Auto-generated chapter structure, defined symbols, and cross-reference map.
- [**`ROADMAP.md`**](./ROADMAP.md) — Phase breakdowns, procurement schedule, and all 186 step checklists.
- [**`roadmap.yaml`**](./roadmap.yaml) — Declarative manifest of subsystems, milestones, companion outline, and verification state.
- [**`systems/`**](./systems/brain/README.md) — Subsystem workspaces (`brain`, `drive`, `power`, `limb`, `walker`, `sight`), including [`systems/brain/pcb/BOM.md`](./systems/brain/pcb/BOM.md).
- [**`scripts/`**](./scripts/README.md) — Index of all roadmap, doc-sync, static/visual check, and PR review scripts.

---

## Engineering Methodology

1. **Incremental Specification & Simulation**: Each design milestone implements a bounded module verified in `Verilator` digital simulation, `Yosys`/`nextpnr` FPGA synthesis, KiCad electrical/layout checks (`ERC`/`DRC`), transmission-line solvers, `MuJoCo` rigid-body dynamics, or `pytest`.
2. **Engineering Companion Documentation**: Design milestones pair verified source code and hardware descriptions with focused companion chapters in `systems/<system>/chapters/`, delegating 101 theory to canonical reading lists and linking live code anchors directly to real-hardware tradeoffs.
3. **Staged Hardware Bring-Up**: Subsystems pass automated simulation and board-level verification gates before physical assembly, current-limited power-on testing, and system integration.
