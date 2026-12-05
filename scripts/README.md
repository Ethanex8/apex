# Apex Tooling Scripts Index

All automation under `scripts/` keeps CLI interfaces CWD-independent. Scripts marked **stdlib** run with bare `python3`; others need packages listed in [`requirements-dev.txt`](../requirements-dev.txt).

## Roadmap & Companion Build

| Script | Deps | Purpose & Common Invocation |
| :--- | :---: | :--- |
| [`step.py`](step.py) | `pyyaml` | Inspect or advance atomic steps in `roadmap.yaml` and regenerate docs (`python3 scripts/step.py status`, `next [system]`, `review <id>`, `approve <id> --pr <URL>`, `reset <id>`). |
| [`build.py`](build.py) | `pyyaml` | Validate `roadmap.yaml` invariants, sync chapters, and compile `README.md`, `ROADMAP.md`, `docs/CHAPTER_INDEX.md`, `docs/BOOK_LEDGER.md`, and `book/notation.md` (`python3 scripts/build.py [--check]`). |
| [`sync_book.py`](sync_book.py) | stdlib | Keep `<<<` source excerpts, `#Lstart-Lend` symbol links, line-count badges, and prose-impact reports in sync (`python3 scripts/sync_book.py [--check \| --prose-impact main]`). |
| [`chapter_index.py`](chapter_index.py) | stdlib | Build book-ordered `docs/CHAPTER_INDEX.md` and `docs/BOOK_LEDGER.md` from `systems/*/chapters/*.md` (`python3 scripts/chapter_index.py`). |

## Static, Book & Visual Gates

| Script | Deps | Purpose & Common Invocation |
| :--- | :---: | :--- |
| [`check_code.py`](check_code.py) | `ruff`, `mypy` | Enforce Python AST/docstring/modularity/`ruff`/`mypy`, ShellCheck, C/H syntax, and Verilator RTL lint gates (`python3 scripts/check_code.py [--no-mypy] [files...]`). |
| [`check_book.py`](check_book.py) | stdlib | Validate chapter transclusions, fences/Mermaid legibility, notation rules, `GEMINI.md` bullets, and skill/rubric budgets (`python3 scripts/check_book.py`). |
| [`check_visuals.py`](check_visuals.py) | `playwright` | Serve `book/.vitepress/dist` in headless Chromium across desktop/mobile and check overflow, Mermaid scale, widget states, and WCAG contrast (`python3 scripts/check_visuals.py --base /apex/`). |

## PR Review & Calibration

| Script | Deps | Purpose & Common Invocation |
| :--- | :---: | :--- |
| [`build_review_plan.py`](build_review_plan.py) | stdlib | Emit frozen-prompt clean-room review shards for a chapter or code target (`python3 scripts/build_review_plan.py --chapter <path>` or `--code <path> --base-ref <ref>`). |
| [`harvest_feedback.py`](harvest_feedback.py) | stdlib (`gh`) | Fetch unresolved GitHub PR threads, review summaries, and conversation comments into Markdown/JSON (`python3 scripts/harvest_feedback.py --pr <N> [--ack-eyes] [--out <file>]`). |
| [`watch_pr_feedback.py`](watch_pr_feedback.py) | stdlib (`gh`) | Poll an open PR for new human reviews/comments or merge/close (`python3 scripts/watch_pr_feedback.py --pr <N> [--interval 25]`). |
| [`eval_rubrics.py`](eval_rubrics.py) | stdlib | Emit frozen rubric evaluation batches and score precision/recall against `docs/calibration/corpus/` (`python3 scripts/eval_rubrics.py --emit` / `--score <json>`). |
| [`export_pr_review_meta.py`](export_pr_review_meta.py) | stdlib | Export PR right-side diff hunk line spans to JSON for VitePress inline PR previews (`python3 scripts/export_pr_review_meta.py --pr <N> --repo <owner/repo> --base-sha <sha> --head-sha <sha>`). |

## Internal Libraries

| Module / Package | Deps | Purpose |
| :--- | :---: | :--- |
| [`lib/`](lib/) | stdlib (`pyyaml` in `roadmap_build`) | Shared scoped enums, canonical paths, Markdown/frontmatter scanners, stdlib `roadmap.yaml` parser, `git`/`gh` wrappers, CLI helpers, plus `anchors/`, `book_lint/`, `book_sync.py`, `chapter_index/`, `code_lint/`, `feedback/`, `review_plan/`, `roadmap_build/`, and `visual_lint/` submodules. |
| [`code_anchors.py`](code_anchors.py) | stdlib | Thin public re-export facade over [`lib/anchors/`](lib/anchors/) for 1-indexed `(start, end)` symbol/span resolution. |

Unit tests live in [`scripts/tests/`](tests/) and run via `uv run --with-requirements requirements-dev.txt pytest`.
