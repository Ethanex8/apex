# Local Development & Verification Guide

This guide covers setting up a local workspace and running the same automated gates enforced in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml).

## 1. Prerequisites

- **Python 3.11+** and [`uv`](https://docs.astral.sh/uv/) (manages isolated tool runs and the local testbench environment)
- **Node.js 22** and `npm` (for building the VitePress Engineering Companion under `book/`)
- **GitHub CLI (`gh`)** (for PR feedback harvesting/watching scripts)
- **Static & HDL linters**: `shellcheck` (plus `ruff`, `mypy`, `playwright`, `pytest`, `pytest-cov`, `pyyaml` via [`requirements-dev.txt`](../requirements-dev.txt) or `uv run`)

## 2. Simulator & Testbench Environment (`systems/brain`)

Provision the pinned YosysHQ OSS CAD Suite (`verilator`, `yosys`, `nextpnr-himbaechel`, `iverilog`) and `.tools/.venv` (`pytest`, `pytest-cov`, `cocotb`, `pyyaml`) inside gitignored `.tools/`:

```bash
bash systems/brain/scripts/setup_tools.sh
source .tools/env.sh
```

Alternatively, run any Python gate or test without creating a persistent environment using `uv run --with ...`.

## 3. Running Verification Gates

Run the relevant subset locally before opening or updating a PR:

| Gate | Command | What It Checks |
| :--- | :--- | :--- |
| **Static code & RTL lint** | `python3 scripts/check_code.py` | Python AST docstrings/modularity/`mypy`/`ruff`, ShellCheck, C/H syntax, Verilator `--lint-only` |
| **Book sync & prose lint** | `python3 scripts/sync_book.py --check && python3 scripts/check_book.py` | Code-to-chapter transclusions, symbol anchors, skill/`GEMINI.md` budgets, notation rules |
| **Roadmap & doc drift** | `uv run --with pyyaml python3 scripts/build.py --check` | `roadmap.yaml` invariants and zero drift across generated docs |
| **VitePress book build** | `npm --prefix book ci && BOOK_BASE=/apex/ npm --prefix book run build` | Strict VitePress build, KaTeX math, and internal link check (`npm --prefix book run dev` for local preview) |
| **VitePress TypeScript tests** | `node --test book/.vitepress/theme/review/layoutAndHelpers.test.mts book/.vitepress/theme/review/githubClient.test.mts book/.vitepress/theme/review/composables.test.mts book/.vitepress/plugins/plugins.test.mts book/.vitepress/theme/lib/hardwareLib.test.mts` | VitePress review overlay, Markdown plugins, and hardware widget unit tests |
| **Visual & WCAG contrast** | `uv run --with playwright playwright install chromium && uv run --with playwright python3 scripts/check_visuals.py --base /apex/` | Headless Chromium desktop/mobile layout, Mermaid SVG scaling, and `>= 3.5:1` contrast |
| **Tooling unit tests** | `uv run --with-requirements requirements-dev.txt pytest -v --cov=scripts --cov-report=term-missing --cov-fail-under=95` | `scripts/tests/` unit suite with `>= 95%` line coverage |
| **Oracle unit tests** | `uv run --with pytest --with pytest-cov pytest -v --cov=systems/brain/sim --cov-report=term-missing --cov-fail-under=95 systems/brain/tb/test_oracle.py` | Pure-Python RV32IMAC oracle suite (`>= 95%` coverage) |
| **RTL simulation & synthesis** | `make -C systems/brain/tb MODULE=test_alu && yosys -q -p "read_verilog -sv systems/brain/rtl/core/alu.sv; synth_gowin -top alu; check -assert"` | Cocotb + Verilator RTL testbench and Gowin FPGA synthesis check |

## 4. Generated vs. Hand-Written Files

[`scripts/build.py`](../scripts/build.py) compiles [`roadmap.yaml`](../roadmap.yaml) and [`docs/notation.yaml`](notation.yaml) into generated Markdown. Never hand-edit these outputs; edit their source and re-run `uv run --with pyyaml python3 scripts/build.py`:

| Generated File | Canonical Source(s) |
| :--- | :--- |
| [`README.md`](../README.md) | `roadmap.yaml` + static guide in `scripts/build.py` |
| [`ROADMAP.md`](../ROADMAP.md) | `roadmap.yaml` + templates in `scripts/build.py` |
| [`docs/CHAPTER_INDEX.md`](CHAPTER_INDEX.md) | `systems/*/chapters/*.md` + `roadmap.yaml` book outline |
| [`docs/BOOK_LEDGER.md`](BOOK_LEDGER.md) | `systems/*/chapters/*.md` + `roadmap.yaml` book outline |
| `book/notation.md` | [`docs/notation.yaml`](notation.yaml) |

For the full PR workflow and 3-tier review protocol, see [`docs/REVIEW_PROCESS.md`](REVIEW_PROCESS.md) and [`scripts/README.md`](../scripts/README.md).
