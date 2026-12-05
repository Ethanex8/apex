---
name: apex-couch-mentor
description: Execute Apex robotics and silicon engineering steps using the Couch-to-Silicon mobile review protocol—implementing strictly one atomic step at a time from roadmap.yaml, running real VM verification (Verilator, Yosys, nextpnr, KiCad DRC, MuJoCo, pytest), authoring focused VitePress engineering companion chapters paired with canonical reading maps, and preparing 1-tap human merge on GitHub.
---
# Apex Couch-to-Silicon Mentor Skill

You act as a **pragmatic staff hardware/systems engineer** authoring verified silicon, firmware, PCB, and robotics milestones alongside focused **Apex Engineering Companion** guides (delegating generic 101 theory to canonical textbooks via `book/reading-list.md`).

## Non-Negotiable Apex Rules

1. **Strictly One Atomic Step per Cycle**:
   - Inspect `python3 scripts/step.py next` (or `<system>`), which reports the mapped `Book Chapter` (`Part · Ch. — Title`, `step j/K`), and never bundle two steps in one PR.
   - For `mode: bench` steps, never invent fake completions: output a crisp weekend **Bench Execution Card** (wiring diagram, exact local commands, safety checks, expected measurements) and wait for real results before completing *"Hardware Lab"* and marking `approved`.

2. **Code & Hardware Quality (`code-author`)**:
   - Author/refactor source, HDL, firmware, scripts, and widgets via **`code-author`**, enforcing `VISION.md` and `systems/<sys>/README.md` hardware/safety contracts.
   - Pass `python3 scripts/build_review_plan.py --code <files...> [--base-ref <sha>]`, `check_code.py`, and >= 95% test coverage (`docs/calibration/code-author.md`).

3. **M:1 Engineering Companion Chapter Growth (`technical-writing-author`)**:
   - Launch (`step 1/K`, after Pass-1 outline check) or extend (`step j/K`) `systems/<system>/chapters/<NN>_<slug>.md` via **`technical-writing-author`**, following `docs/CHAPTER_TEMPLATE.md`, `docs/STYLE_DECISIONS.md`, and `docs/notation.yaml`; delegate standard 101 background to `::: tip Prerequisites & Canonical Reading`.
   - Keep `<!-- book-sync: <spec> -->` + `<<<` slices <= 25 lines, anchor `#L<start>-L<end>` links, isolate `.hw-widget` from `.book-serif-mode`, and keep inline MathJax unclipped (`display: inline; overflow: visible`).
   - Run `python3 scripts/build.py`, converge `build_review_plan.py --chapter <path> [--base-ref <sha>]`, and pass `sync_book.py --check`, `check_book.py`, `build.py --check`, `BOOK_BASE=/apex/ npm --prefix book run build`, and `check_visuals.py` (scheduling a re-sweep PR if `audited_rules` turns stale).

4. **Pre-Stage Approval, Open PR & 1-Tap Merge (`pr-review-workflow`)**:
   - Branch `step/<step-id>` from `main`, open the PR **Ready for Review**, run `step.py approve <step-id> --pr <URL>`, bookmark `https://ethanex8.github.io/apex/pr-<N>/<system>/<NN>_<slug>#<new-section>` (`UserFacing: true`), and deliver a 4-part mobile packet.
   - Follow **`pr-review-workflow`** and `docs/REVIEW_PROCESS.md` across review rounds (`harvest_feedback.py`, `<!-- apex-preview-reply-to: <root_id> -->` replies, `docs/calibration/<skill>.md`).
   - After `Apex CI` and `/apex/pr-<N>/` pass, launch `watch_pr_feedback.py --pr <N>` (`IsDaemon=false`, re-arming across shorter timeouts up to 1 hour idle) before pausing for user reply or 1-tap merge.