"""Unit tests for textbook, widget, skill, and `GEMINI.md` gates in `scripts/check_book.py`.

Purpose:
  Verify transclusion caps, fence/Mermaid width limits, editorial typography rules,
  widget bit-slice and SVG font-size gates, skill/rubric/calibration budgets, template v1
  sections, domain packs, and M:1 continuation footer gates.

Usage:
  pytest -v scripts/tests/test_check_book.py

Invariants:
  - Executes strictly inside `tmp_path` without mutating repository chapters or `roadmap.yaml`.
  - All test functions stay `<= 60` LOC with single-invariant assertions.
"""

from __future__ import annotations

from pathlib import Path

import build
import check_book
import pytest
from lib.book_lint.prose import validate_template_and_budget

from tests.conftest import write_text


def _minimal_valid_v1_chapter(body: str) -> str:
    """Return a minimal `chapter-template: v1` Markdown chapter containing `body`."""
    return (
        "# Chapter 1\n<!-- chapter-template: v1 -->\n\n"
        "Introductory prose explains the architecture.\n\n"
        "::: tip Prerequisites & Canonical Reading\n"
        "See the [Canonical Reading List](/reading-list).\n"
        ":::\n\n"
        "## 1. Core Mechanism\n\n"
        f"{body}\n\n"
        "## Key Ideas\n\nSummary points follow below:\n\n"
        "- A.\n- B.\n- C.\n- D.\n- E.\n\n"
        "## Check Your Understanding\n\n"
        "Answer each question cleanly before continuing:\n\n"
        "1. Q1? ([Core Mechanism](#1-core-mechanism))\n"
        "2. Q2? ([Core Mechanism](#1-core-mechanism))\n"
        "3. Q3? ([Core Mechanism](#1-core-mechanism))\n"
    )


def test_check_book_slices_and_fence_exemptions(tmp_path: Path) -> None:
    """Verify check_book rejects long slices, wide fences, and unused directives unless exempted."""
    src_lines = "\n".join(f"    x += {i}" for i in range(28))
    wide_comment = "# " + "w" * 102
    write_text(
        tmp_path / "systems" / "demo" / "sim" / "big.py",
        f"def big() -> int:\n    {wide_comment}\n    x = 0\n{src_lines}\n    return x\n",
    )
    wide_ascii = "A" * 85
    wide_code = "x = " + "1" * 102
    bad_chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# Ch1\n\n<!-- book-gate: allow-wide-fence (   ) -->\n"
        "<!-- book-gate: allow-wide-mermaid (unused) -->\nUnrelated paragraph\n"
        "<!-- book-sync: big -->\n<<< @/systems/demo/sim/big.py#L1-L32\n\n"
        f"```text\n{wide_ascii}\n```\n\n```python\n{wide_code}\n```\n\n"
        "```mermaid\n---\ntitle: Wide\n---\n%% comment\nflowchart LR\n  A-->B-->C-->D-->E\n```\n\n"
        "```mermaid\n%% seq comment\nsequenceDiagram\n  A->>B: Save x; y\n```\n\n"
        "<!-- book-sync: unused_before_sync -->\n<!-- book-sync: unused_before_fence -->\n"
        "```text\nok\n```\n<!-- book-sync: unused_eof -->\n",
    )
    joined = "\n".join(check_book.validate_chapters(tmp_path).errors)
    for needle in (
        "Empty reason inside book-gate directive",
        "Unused book-gate directive 'allow-wide-mermaid'",
        "spans 32 lines (limit 25)",
        "Transcluded line big.py:2 is 108 chars (limit 100)",
        "Raw ASCII/text diagram fence ('text') banned",
        "Fenced line is 85 chars (limit 80 for 'text')",
        "Fenced line is 106 chars (limit 100 for 'python')",
        "Wide horizontal Mermaid diagram (4 edges)",
        "Semicolon ';' inside Mermaid sequenceDiagram",
        "Unused book-sync directive 'unused_before_sync'",
        "Unused book-sync directive 'unused_before_fence'",
        "Unused book-sync directive 'unused_eof'",
    ):
        assert needle in joined

    bad_chap.write_text(
        "# Ch1\n\n<!-- book-gate: allow-long-slice (full contrast) -->\n"
        "<!-- book-gate: allow-wide-fence (verbatim fixture) -->\n"
        "<!-- book-sync: big -->\n<<< @/systems/demo/sim/big.py#L1-L32\n\n"
        "<!-- book-gate: allow-ascii-fence (verbatim printout) -->\n"
        f"<!-- book-gate: allow-wide-fence (bus table) -->\n```text\n{wide_ascii}\n```\n\n"
        "<!-- book-gate: allow-wide-mermaid (4-node comparison) -->\n"
        "```mermaid\nflowchart LR\n  A-->B-->C-->D-->E\n```\n\n"
        "```mermaid\nsequenceDiagram\n  %% A->>B: ignored; semicolon\n  A->>B: A &lt; B ok\n```\n",
        encoding="utf-8",
    )
    assert check_book.validate_chapters(tmp_path).errors == []


def test_check_book_pedagogy_gates_and_widget_shorthand(tmp_path: Path) -> None:
    """Verify check_book rejects abrupt heading openings, crutches, and cryptic bit-slice shorthand."""
    write_text(tmp_path / "systems" / "demo" / "sim" / "a.py", "X = 1\n")
    write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# Ch1\n\n## Jump Fence\n```python\nx = 1\n```\n\n"
        "## Jump Widget\n<DemoWidget />\n\n"
        "## Jump Transclude\n<!-- book-sync: X -->\n<<< @/systems/demo/sim/a.py#L1\n\n"
        "## Jump List\n- item\n\n## Jump Imperative\nTrace the four signals below.\n\n"
        "## Calm Heading\nHere we explain why constants split across bitfields.\n"
        "Wait: why does the decoder shift imm[12|10:5]?\n```python\n# bits [30..25|10..5]\n```\n\n"
        "## Graded Engineering Exercises\n### Problem 1: Warmup\n- Step 1.\n\n"
        "#### Example 2.1: Quick Substitution\nSubstitute congruent terms.\n- Step 1.\n\n"
        "#### Exercise 2.2: Disallowed Mid-Chapter Drill\nSolve this.\n",
    )
    write_text(tmp_path / "book" / ".vitepress" / "theme" / "components" / "bad.vue", "<template><span>imm[12|10:5]</span></template>\n")
    chap_errs = "\n".join(check_book.validate_chapters(tmp_path).errors)
    for expected in (
        "Chapter jumps straight from H1 into 'Jump Fence' without introductory prose",
        "jumps straight into a code/diagram block",
        "jumps straight into a Vue widget",
        "jumps straight into a code transclusion",
        "jumps straight into a list/table/equation",
        "opens abruptly with 'Trace...'",
        "Conversational crutch 'Wait: why'",
        "Cryptic bit-slice shorthand 'imm[12|10:5]'",
        "Cryptic bit-slice shorthand '[30..25|10..5]'",
        "Problem/exercise section heading 'Graded Engineering Exercises' is banned",
        "Quiz/problem drill 'Problem 1: Warmup' is banned",
        "Standalone example heading 'Example 2.1: Quick Substitution' is banned",
        "Quiz/problem drill 'Exercise 2.2: Disallowed Mid-Chapter Drill' is banned",
    ):
        assert expected in chap_errs
    assert "Cryptic bit-slice shorthand 'imm[12|10:5]'" in "\n".join(check_book.validate_widgets(tmp_path))


def test_check_book_editorial_typography_and_line_break_gates(tmp_path: Path) -> None:
    """Verify H1/H2 conciseness, banner bans, code-only backticks, term adjacency, bold caps, and 1-sentence lines."""
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# Chapter 1: Instruction Set Architecture & Fixed-Width Binary Arithmetic\n\n"
        "> **Part I: Custom Silicon · Reading Time**: 35 minutes\n\n"
        "Primary Modules and Interactive Figures live below.\n\n"
        "<!-- book-gate: allow-multi-sentence-line (unused before heading) -->\n"
        "## 1. Why Software First: The Golden Model & `ISA` (RV32I) For Real Chips Today\n\n"
        "Hardware uses `HDL` in `SystemVerilog` with `32`-bit words, `50 MHz` clocks, `4,096` slots, and `32` wires.\n"
        "Math in code like `Z_{2^N}` fails while f-strings like `f\"x_{i}\"` stay allowed.\n"
        "Selectors—the circuit equivalent of `a ? b : c` (**multiplexers**)—route signals.\n"
        "Every wire updates **simultaneously on every tick of a fast clock**.\n"
        "First sentence ends here. Second sentence shares the same line!  \n"
        "$$\n<!-- book-gate: allow-multi-sentence-line (unused in math) -->\nx = 1\n$$\n",
    )
    errs = "\n".join(check_book.validate_chapters(tmp_path).errors)
    for expected in (
        "Chapter H1 title 'Instruction Set Architecture & Fixed-Width Binary Arithmetic' must be concise",
        "Front-matter blockquote banner before first '##'",
        "Front-matter metadata/TOC/figure inventory",
        "Unused book-gate directive 'allow-multi-sentence-line'",
        "contains ':'",
        "uses '&'",
        "contains parenthetical clutter",
        "wraps words in backticks",
        "exceeds 8 words",
        "Non-code acronym or proper noun '`HDL`'",
        "Prose number/measurement '`32`-bit'",
        "Prose number/measurement '`50 MHz`'",
        "Comma-formatted prose number '4,096'",
        "Prose number/measurement '`32` wires'",
        "Raw LaTeX subscript/superscript inside backticks '`Z_{2^N}`'",
        "Detached term definition",
        "Overlong bold phrase '**simultaneously on every tick of a fast clock**'",
        "Multiple sentences on one Markdown line",
        "Trailing two-space hard '<br>' break",
    ):
        assert expected in errs
    assert 'f"x_{i}"' not in errs

    chap.write_text(
        "# Chapter 3 Clock Domains and Serial Framing\n\nEvery processor begins with an instruction contract.\n\n"
        "## 1. Why Chip Design Starts in Software\n\n"
        "Hardware selector switches (**multiplexers**) choose one input wire, e.g. `x0`.\n"
        "- **Hardware Cost**: Every 32-bit adder runs in parallel.\n"
        "| Col | Val |\n| --- | --- |\n| **Very Long Bold Cell Inside Table Row Is Allowed** | ok |\n"
        "<!-- book-gate: allow-multi-sentence-line (quoted dual-sentence motto) -->\n"
        "First sentence. Second sentence with explicit exemption.\n",
        encoding="utf-8",
    )
    assert check_book.validate_chapters(tmp_path).errors == []


def test_check_book_coordinate_prose_wall_and_table_exemption(tmp_path: Path) -> None:
    """Verify check_book rejects coordinate-recitation prose walls while allowing tables and gated prose."""
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# Instruction Encoding\n\nEvery 32-bit instruction places fields at fixed bit positions.\n\n"
        "## Bitfield Layouts\n\nWe group immediate wires cleanly across instruction types.\n"
        "Specifically, B-type puts Bit 12 at Bit 31, Bits 10..5 in Bits 30..25, Bits 4..1 in Bits 11..8, and Bit 11 at Bit 7.\n",
    )
    assert "Coordinate-recitation prose wall" in "\n".join(check_book.validate_chapters(tmp_path).errors)

    chap.write_text(
        "# Instruction Encoding\n\nEvery 32-bit instruction places fields at fixed bit positions.\n\n"
        "## Bitfield Layouts\n\nWe group immediate wires cleanly across instruction types.\n"
        "| Format | Constant Bit Mapping |\n| --- | --- |\n"
        "| B-type | Bit 12 at Bit 31, Bits 10..5 in Bits 30..25, Bits 4..1 in Bits 11..8, Bit 11 at Bit 7 |\n"
        "<!-- book-gate: allow-enumerative-prose (explicit prose walk-through fixture) -->\n"
        "Explicitly, Bit 12 at Bit 31, Bits 10..5 in Bits 30..25, Bits 4..1 in Bits 11..8, and Bit 11 at Bit 7.\n",
        encoding="utf-8",
    )
    assert check_book.validate_chapters(tmp_path).errors == []


def test_check_book_midchapter_details_ban_and_inline_examples(tmp_path: Path) -> None:
    """Verify check_book rejects <details> toggles, Problems, standalone Example headings, and double ---."""
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01.md",
        "# Modular Arithmetic\n\nEvery register wraps cleanly.\n\n## 1. Core Rings\n\nRings wrap around a fixed modulus.\n\n"
        "#### Example 1.1: Ring Wrap\n\nWalk through a wrap example.\n\n"
        "<details><summary>Solution</summary>\n\n1. One.\n\n</details>\n\n---\n\n"
        "## 2. Problems\n\n### Problem 1: Ring Check\n\nCheck one wrap.\n\n"
        "<details><summary>Worked Solution</summary>\n\nOne.\n\n</details>\n",
    )
    write_text(tmp_path / "VISION.md", "# Vision\n\nIntro.\n\n---\n\n## 1. Overview\n\nBody.\n")
    errs = "\n".join(check_book.validate_chapters(tmp_path).errors)
    assert "Standalone example heading 'Example 1.1: Ring Wrap' is banned" in errs
    assert "Collapsible '<details>' quiz toggle is banned" in errs
    assert "Problem/exercise section heading '2. Problems' is banned" in errs
    assert "Redundant horizontal rule '---' immediately before '##' heading" in errs
    assert "[VISION.md:5] Redundant horizontal rule '---'" in errs

    chap.write_text(
        "# Modular Arithmetic\n\nEvery register wraps cleanly.\n\n## 1. Core Rings\n\n"
        "Rings wrap around a fixed modulus.\nFor example, wrapping $17$ modulo $16$ leaves remainder $1$.\n",
        encoding="utf-8",
    )
    write_text(tmp_path / "VISION.md", "# Vision\n\nIntro.\n\n## 1. Overview\n\nBody.\n")
    assert check_book.validate_chapters(tmp_path).errors == []


def test_check_book_skill_budgets_and_calibration_logs(tmp_path: Path) -> None:
    """Verify validate_skills enforces docs/calibration/ relocation, zero skill leaks, and GEMINI bullets."""
    (tmp_path / ".agents" / "skills" / "empty-skill").mkdir(parents=True)
    write_text(tmp_path / ".agents" / "skills" / "bad-fm" / "SKILL.md", "# No frontmatter\n")
    write_text(tmp_path / ".agents" / "skills" / "missing-fields" / "SKILL.md", "---\ntitle: x\n---\nbody\n")
    long_skill = "---\nname: apex-couch-mentor\ndescription: demo\n---\n" + "\n".join(f"- rule {i}" for i in range(122))
    write_text(tmp_path / ".agents" / "skills" / "apex-couch-mentor" / "SKILL.md", long_skill)
    write_text(tmp_path / ".agents" / "skills" / "apex-couch-mentor" / "references" / "calibration_log.md", "# Leaked log\n")

    errs, count = check_book.validate_skills(tmp_path)
    joined = "\n".join(errs)
    assert count == 4
    assert "Missing SKILL.md" in joined
    assert "Missing valid YAML frontmatter" in joined
    assert "requires non-empty 'name' and 'description'" in joined
    assert "Exceeds 120-line prompt budget" in joined
    assert "Calibration logs must live in docs/calibration/" in joined
    assert "Missing non-empty docs/calibration/apex-couch-mentor.md" in joined

    clean_root = tmp_path / "clean"
    write_text(clean_root / ".agents" / "skills" / "apex-couch-mentor" / "SKILL.md", "---\nname: apex-couch-mentor\ndescription: ok\n---\n# Ok\n")
    write_text(clean_root / "docs" / "calibration" / "apex-couch-mentor.md", "# Log\n\nEntry 1.\n")
    errs_ok, count_ok = check_book.validate_skills(clean_root)
    assert count_ok == 1
    assert errs_ok == []

    write_text(clean_root / "GEMINI.md", "- " + " ".join(f"w{i}" for i in range(55)) + "\n")
    assert "split monolithic rules into atomic bullets" in "\n".join(check_book.validate_gemini_rules(clean_root))
    write_text(clean_root / "GEMINI.md", "- Short clean invariant.\n")
    assert check_book.validate_gemini_rules(clean_root) == []


def test_check_book_skill_bullet_and_leak_gates(tmp_path: Path) -> None:
    """Verify check_book rejects calibration_log frontmatter exposure, >50-word bullets, and >100-line rubrics."""
    long_bullet = "- " + " ".join(f"word{i}" for i in range(70))
    write_text(
        tmp_path / ".agents" / "skills" / "demo-skill" / "SKILL.md",
        "---\nname: demo-skill\ndescription: demo\nfile_names:\n  - references/calibration_log.md\n---\n"
        f"{long_bullet}\n```markdown\n{long_bullet}\n```\n",
    )
    write_text(
        tmp_path / ".agents" / "skills" / "demo-skill" / "references" / "rubric_demo.md",
        "# Rubric\n" + f"{long_bullet}\n" + ("\n" * 102),
    )
    errs, count = check_book.validate_skills(tmp_path)
    joined = "\n".join(errs)
    assert count == 1
    assert "must not expose calibration_log.md" in joined
    assert "Exceeds 100-line rubric budget" in joined
    assert joined.count("split monolithic rules into atomic bullets") == 2


def test_review_process_doc_and_repo_skills() -> None:
    """Verify docs/REVIEW_PROCESS.md Mermaid flowchart, repo SKILL.md files, and GEMINI.md pass."""
    repo_root = Path(__file__).resolve().parents[2]
    doc = repo_root / "docs" / "REVIEW_PROCESS.md"
    assert doc.exists()
    text = doc.read_text(encoding="utf-8")
    assert "```mermaid\nflowchart TD" in text
    mermaid_block = text.split("```mermaid\n", 1)[1].split("```", 1)[0]
    assert "<br" not in mermaid_block.lower()
    for line in mermaid_block.splitlines():
        if "[" in line and "(" in line and '"' not in line:
            raise AssertionError(f"Unquoted special chars in Mermaid node: {line}")

    errs, count = check_book.validate_skills(repo_root)
    assert count >= len(check_book.REQUIRED_CALIBRATED_SKILLS)
    assert errs == []
    assert check_book.validate_gemini_rules(repo_root) == []


def test_chapter_continuation_footer_gate(tmp_path: Path) -> None:
    """Verify M:1 chapters require closing Upcoming callout while partial and forbid stale ones when done."""
    def _make_step(sid: str, status: str, adate: str | None = None) -> dict[str, object]:
        """Return a synthetic roadmap step dictionary for M:1 footer testing."""
        return {
            "id": sid,
            "system": "demo",
            "phase": "demo-p1",
            "mode": "couch",
            "status": status,
            "approved_date": adate,
            "title": f"Step {sid}",
            "first_principles": "Mechanism",
            "reference_reading": "Ref",
            "deliverables": ["sim/a.py"],
            "verification": "python3 -V",
        }

    step3 = _make_step("demo-03", "pending")
    data: dict[str, object] = {
        "repository": {"title": "Apex"},
        "safety_guardrails": [{"name": "SELV", "description": "< 22V"}],
        "phased_procurement": [{"stage": "1", "est_cost_usd": "$100", "items": "Parts"}],
        "systems": [{
            "id": "demo", "order": 1, "name": "Demo", "role": "Core",
            "workspace": "systems/demo", "depends_on": [], "est_weeks": "1w",
            "graduation_demo": "Pass", "phases": [{"id": "demo-p1", "name": "Phase 1"}],
        }],
        "book": {
            "title": "Apex Book",
            "subtitle": "Hardware",
            "parts": [{
                "id": "part-1", "number": "I", "system": "demo", "title": "Demo Part", "summary": "Intro",
                "chapters": [
                    {"id": "ch-01", "number": 1, "slug": "01_one", "title": "One", "summary": "S1", "steps": ["demo-01"]},
                    {"id": "ch-02", "number": 2, "slug": "02_two", "title": "Two", "summary": "S2", "steps": ["demo-02", "demo-03"]},
                ],
            }],
        },
        "steps": [_make_step("demo-01", "approved", "2026-11-28"), _make_step("demo-02", "approved", "2026-11-28"), step3],
    }
    write_text(tmp_path / "systems" / "demo" / "chapters" / "01_one.md", "# Chapter 1\n\nComplete chapter.\n")
    chap_file = write_text(tmp_path / "systems" / "demo" / "chapters" / "02_two.md", "# Chapter 2\n\nSection prose.\n")
    assert "must end with a closing '::: info Upcoming ...' callout" in "\n".join(build.validate_roadmap(data, tmp_path))

    chap_file.write_text("# Chapter 2\n\nSection prose.\n\n::: info Upcoming in Chapter 2\nContinues.\n:::\n", encoding="utf-8")
    assert build.validate_roadmap(data, tmp_path) == []

    step3["status"] = "approved"
    step3["approved_date"] = "2026-11-29"
    assert "still contains a stale '::: info Upcoming ...' callout" in "\n".join(build.validate_roadmap(data, tmp_path))

    chap_file.write_text("# Chapter 2\n\nComplete chapter prose.\n", encoding="utf-8")
    assert build.validate_roadmap(data, tmp_path) == []


def test_check_book_sentence_length_gates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify check_book enforces 40-word sentence caps, 32-word soft warnings, math collapsing, and gates."""
    math_heavy = "Word " * 28 + "$a + b + c + d + e + f + g + h + i + j$" + " end."
    warn_line = " ".join(f"tok{i}" for i in range(34)) + "."
    hard_line = " ".join(f"hard{i}" for i in range(42)) + "."
    chap = write_text(
        tmp_path / "systems" / "demo" / "chapters" / "01_demo.md",
        f"# Clean Chapter\n\n{math_heavy}\n{warn_line}\n{hard_line}\n"
        "<!-- book-gate: allow-long-sentence (dense specification list) -->\n"
        f"{hard_line}\n",
    )
    warnings: list[str] = []
    errs, chaps, _ = check_book.validate_chapters(tmp_path, warnings=warnings)
    assert chaps == 1
    assert len(errs) == 1
    assert "42 words (limit 40)" in errs[0]
    assert len(warnings) == 1
    assert "34 words (soft target 32)" in warnings[0]

    chap.write_text(f"# Clean Chapter\n\n{warn_line}\n", encoding="utf-8")
    monkeypatch.setattr(check_book, "ROOT_DIR", tmp_path)
    assert check_book.main() == 0
    assert "WARNING:" in capsys.readouterr().err


def test_check_book_svg_font_size_gates(tmp_path: Path) -> None:
    """Verify validate_widgets rejects SVG font-size < 9.5 while honoring allow-small-svg-font pragmas."""
    write_text(
        tmp_path / "book" / ".vitepress" / "theme" / "components" / "BadFonts.vue",
        "<template>\n  <svg>\n    <text font-size=\"8\">tiny static</text>\n"
        "    <text :font-size=\"flag ? '9' : '10'\">tiny dyn</text>\n"
        "    <!-- allow-small-svg-font () -->\n    <text font-size=\"8.5\">bad empty reason</text>\n"
        "    <!-- allow-small-svg-font (compact subscript badge) -->\n    <text\n      font-size=\"8\"\n    >allowed multi-line</text>\n"
        "    <text font-size=\"9.5\">ok min floor</text>\n  </svg>\n</template>\n"
        "<script setup>\nconst s = '<text font-size=\"6\">ignored in script</text>'\n</script>\n",
    )
    errs = check_book.validate_widgets(tmp_path)
    joined = "\n".join(errs)
    assert "font-size '8' is below 9.5px minimum" in joined
    assert "font-size '9' is below 9.5px minimum" in joined
    assert "Empty reason inside allow-small-svg-font pragma" in joined
    assert "font-size '8.5' is below 9.5px minimum" in joined
    assert "font-size '9.5'" not in joined
    assert "font-size '6'" not in joined
    assert len(errs) == 4


def test_domain_safe_gates_and_non_digital_packs(tmp_path: Path) -> None:
    """Verify non-digital chapters pass SE(3)/Problem headings and supply lines while template v1 enforces SD-01..06."""
    write_text(
        tmp_path / "roadmap.yaml",
        "book:\n  parts:\n    - id: part-1\n      system: limb\n      chapters:\n"
        "        - id: ch-22\n          slug: 22_kinematics\n          title: Rigid-Body Kinematics\n",
    )
    write_text(tmp_path / "docs" / "notation.yaml", "symbols:\n  - symbol: '\\land'\n    avoid:\n      - '\\vee'\nprose_terms:\n  - SE3\n")
    clean_kin = write_text(
        tmp_path / "systems" / "limb" / "chapters" / "22_kinematics.md",
        _minimal_valid_v1_chapter(
            "This section introduces SE(3) frames and supply lines 12 V cleanly.\n"
            "See how bits [30..25|10..5] and Bits 1..2 Bits 3..4 Bits 5..6 Bits 7..8 Bits 9..10 pass without digital_hw pack.\n\n"
            "## 2. Transforms in SE(3)\n\nFrames compose via multiplication."
        ).replace("## 1. Core Mechanism", "## 1. Inverse Kinematics Problem").replace(
            "#1-core-mechanism", "#1-inverse-kinematics-problem"
        ),
    )
    assert check_book.validate_chapters(tmp_path).errors == []

    clean_kin.write_text(
        clean_kin.read_text(encoding="utf-8").replace(
            "Frames compose via multiplication.",
            "<DemoWidget />\n\nToggling switches above shows gain.\n\nPasses 6/6 suites in 0.12 s for `limb-02`.\n\n$a \\vee b$\n",
        ),
        encoding="utf-8",
    )
    bad_errs = "\n".join(check_book.validate_chapters(tmp_path).errors)
    assert "must follow a prose lead-in sentence ending in ':'" in bad_errs
    assert "Post-widget caption uses 'above'" in bad_errs
    assert "Volatile run metric" in bad_errs
    assert "Internal roadmap step ID 'limb-02'" in bad_errs
    assert "Non-canonical notation '\\vee'" in bad_errs


def test_rubric_ids_cap_retired_and_stale_skill_refs(tmp_path: Path) -> None:
    """Verify check_book enforces <=12 rules, unique XX-NN IDs, retired IDs, and zero stale skill refs."""
    bad_rubric = "\n".join(f"- **CR-{i:02d} Rule**: Statement." for i in range(1, 14))
    write_text(tmp_path / ".agents" / "skills" / "technical-writing-author" / "SKILL.md", "---\nname: technical-writing-author\ndescription: demo\n---\n# Title\n")
    write_text(
        tmp_path / ".agents" / "skills" / "technical-writing-author" / "references" / "rubric_cold_reader.md",
        f"# Rubric\n\n## Rules\n{bad_rubric}\n- **CR-01 Dup**: Again.\n\n## Retired IDs\n- CR-02 retired.\n",
    )
    write_text(tmp_path / "docs" / "calibration" / "technical-writing-author.md", "Use apex-textbook-author here.\n")
    skill_errs = "\n".join(check_book.validate_skills(tmp_path).errors)
    assert "Has 14 active rules (limit 12" in skill_errs
    assert "Duplicate rule ID 'CR-01'" in skill_errs
    assert "Reused retired rule ID(s): CR-02" in skill_errs
    assert "apex-textbook-author" in "\n".join(check_book.validate_docs_skill_refs(tmp_path))


def test_mandatory_chapter_template_v1_gate() -> None:
    """Verify real chapters (>40 lines) fail if missing chapter-template: v1 or Prerequisites tip."""
    long_lines = ["# Chapter 9 Test", "", "Short sentence.", ""] + [f"Line {idx} text." for idx in range(42)]
    errs_long: list[str] = []
    validate_template_and_budget(long_lines, Path("systems/brain/chapters/09_test.md"), errs_long, [], False)
    assert any("Missing required '<!-- chapter-template: v1 -->'" in e for e in errs_long)
    assert any("Missing '::: tip Prerequisites & Canonical Reading'" in e for e in errs_long)
    errs_short: list[str] = []
    validate_template_and_budget(["# Short Test", "", "Short sentence."], Path("systems/brain/chapters/09_stub.md"), errs_short, [], False)
    assert errs_short == []
