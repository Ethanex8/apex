# Apex Engineering & Couch-to-Silicon Platform Invariants

## 1. Zero-Throwaway Hardware Convergence
- **One Cohesive Machine**: Every subsystem runs as a verifiable standalone desktop build *and* bolts directly into the autonomous quadruped without circuit-board redesigns (respins) or throwaway subsystems.
- **Locked Interface Contracts**: Touch-safe battery rails, dual CAN-FD motor buses, stereo camera sync link, and mounting patterns are canonically specified in [`VISION.md`](VISION.md) and [`systems/*/README.md`](systems/brain/README.md).
- **Home-Safe by Design**: Target desktop-class mass and torque limits (`VISION.md`), current-limited bench PSU bring-up, mushroom E-stop cutoffs, and factory-assembled PCBA/MJF/CNC parts.

## 2. Engineering Companion Writing & Single-Source Rules
- **Engineering Companion + Canonical Reading Map**: Delegate standard 101 theory to canonical textbooks via [`book/reading-list.md`](book/reading-list.md) and `::: tip Prerequisites & Canonical Reading` boxes; invest Apex chapters strictly in real-hardware tradeoffs, specific-part constraints, interactive `<svg>` schematics, verified code, and bench labs.
- **Guiding Philosophy (Rule of Four)**: Treat **Words, Visuals, Numbers, and Algebra** as four equal engineering modes—pick whichever combination explains Apex's concrete design, tradeoffs, and verification invariants with highest clarity per unit complexity.
- **Single-Source Authoring Contracts**: Follow [`docs/CHAPTER_TEMPLATE.md`](docs/CHAPTER_TEMPLATE.md) for structure, [`docs/STYLE_DECISIONS.md`](docs/STYLE_DECISIONS.md) (`SD-01`–`SD-06`) for settled taste and budgets, [`docs/notation.yaml`](docs/notation.yaml) for symbols, `.agents/skills/technical-writing-author/references/rubric_*.md` for review rules by ID, and `scripts/check_book.py` for enforced lint thresholds.

## 3. Declarative Single Source of Truth (`roadmap.yaml` & `scripts/build.py`)
- **Canonical Roadmap & Companion Outline**: [`roadmap.yaml`](roadmap.yaml) is the single source of truth for all systems, phases, steps, verification commands, step statuses (`pending`, `in_review`, `approved`), and companion chapters (`book.parts`).
- **Automated Compilation & Validation**: Never hand-edit `ROADMAP.md`, `README.md`, `docs/CHAPTER_INDEX.md`, `docs/BOOK_LEDGER.md`, or `book/notation.md`; after editing `roadmap.yaml`, `docs/notation.yaml`, or chapters, run `python3 scripts/build.py` and confirm zero drift with `python3 scripts/build.py --check`.

## 4. Couch-to-Silicon Atomic Review Contract & Iterative Open-PR Loop
- **Strictly One Step per PR**: Execute at most one atomic step from `roadmap.yaml` per cycle (about 50–150 LOC or one bounded hardware/CAD milestone); never bundle multiple steps together.
- **Code & Hardware Quality (`code-author`)**: Every source, HDL, firmware, script, and widget artifact obeys `.agents/skills/code-author/SKILL.md`, passing Pass-3 frozen-prompt audits (`build_review_plan.py --code`), `check_code.py`, and >= 95% test coverage.
- **Multi-Step Companion Chapters (`technical-writing-author`)**: Grow `systems/<system>/chapters/<NN>_<slug>.md` across mapped steps using `.agents/skills/technical-writing-author/SKILL.md`, passing Pass-1 outline check, lean Pass-3 clean-room audits (`build_review_plan.py --chapter`), and all sync, lint, build, and visual gates.
- **Open-PR Review & 1-Hour Watcher (`pr-review-workflow`)**: Open one Ready-for-Review `step/<step-id>` PR with `step.py approve <step-id> --pr <URL>` pre-staged, follow [`docs/REVIEW_PROCESS.md`](docs/REVIEW_PROCESS.md) across `/pr-<N>/` and 3-tier convergence rounds, run `watch_pr_feedback.py --pr <N>` (1-hour idle cap), and await 1-tap merge.
