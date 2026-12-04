"""Vue widget contrast/SVG font lint and `.agents/skills` / `GEMINI.md` validators.

Purpose:
  Enforce Vue widget SVG minimum font-size and bit-slice legibility rules, plus
  skill prompt line caps, bullet word caps, rubric ID integrity, calibration log
  isolation, and stale retired-skill checks across `.agents/`, `docs/`, and `GEMINI.md`.

Usage:
  from lib.book_lint.widgets_and_skills import validate_widgets, validate_skills, validate_gemini_rules

Invariants:
  - Pure stdlib-only with zero PyYAML or third-party dependencies.
"""

from __future__ import annotations

import re
from pathlib import Path

from lib.book_lint.config import (
    DATASHEET_SHORTHAND_RE,
    MAX_RUBRIC_LINES,
    MAX_RUBRIC_RULES,
    MAX_SKILL_BULLET_WORDS,
    MAX_SKILL_LINES,
    MIN_SVG_FONT_SIZE,
    QUOTED_NUM_RE,
    REQUIRED_CALIBRATED_SKILLS,
    RETIRED_SKILL_NAMES,
    RULE_ID_BULLET_RE,
    SKILL_BULLET_RE,
    SVG_DYNAMIC_FONT_RE,
    SVG_FONT_PRAGMA_RE,
    SVG_STATIC_FONT_RE,
    SkillValidationResult,
    append_unique,
)
from lib.markdown import iter_markdown_lines, split_yaml_frontmatter
from lib.paths import ROOT_DIR, VUE_COMPONENTS_REL, relativize_path, resolve_root


def _check_vue_svg_fonts(lines: list[str], rel_vue: Path, errors: list[str]) -> None:
    """Reject SVG `font-size` values below `MIN_SVG_FONT_SIZE` unless explicitly exempted with a reason."""
    template_depth = 0
    allow_small_tag = False
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if m := DATASHEET_SHORTHAND_RE.search(line):
            append_unique(
                errors,
                f"[{rel_vue}:{idx}] Cryptic bit-slice shorthand '{m.group(0)}'; use explicit 'Bits A..B' labels",
            )
        template_depth += len(re.findall(r"<template\b", stripped))
        is_comment = stripped.startswith("<!--") and stripped.endswith("-->")
        if pm := SVG_FONT_PRAGMA_RE.search(line):
            if pm.group(1).strip():
                allow_small_tag = True
            else:
                append_unique(errors, f"[{rel_vue}:{idx}] Empty reason inside allow-small-svg-font pragma")
        if template_depth > 0 and not is_comment:
            candidates = [m.group(1) for m in SVG_STATIC_FONT_RE.finditer(line)]
            for dyn_m in SVG_DYNAMIC_FONT_RE.finditer(line):
                candidates.extend(qm.group(1) for qm in QUOTED_NUM_RE.finditer(dyn_m.group(1)))
            if not allow_small_tag:
                for val_str in candidates:
                    if float(val_str) < MIN_SVG_FONT_SIZE:
                        append_unique(
                            errors,
                            f"[{rel_vue}:{idx}] SVG font-size '{val_str}' is below {MIN_SVG_FONT_SIZE}px minimum "
                            "(or add '<!-- allow-small-svg-font (<reason>) -->')",
                        )
            if ">" in stripped:
                allow_small_tag = False
        template_depth = max(0, template_depth - len(re.findall(r"</template>", stripped)))


def validate_widgets(root_dir: Path | None = None) -> list[str]:
    """Scan interactive Vue widgets for bit-slice shorthand and sub-minimum SVG font sizes."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    comp_dir = resolved_root / VUE_COMPONENTS_REL
    if not comp_dir.is_dir():
        return []
    errors: list[str] = []
    for vue_path in sorted(comp_dir.rglob("*.vue")):
        rel_vue = relativize_path(vue_path, resolved_root)
        _check_vue_svg_fonts(vue_path.read_text(encoding="utf-8").splitlines(), rel_vue, errors)
    return errors


def _validate_skill_bullets(lines: list[str], rel_path: str, errors: list[str]) -> None:
    """Enforce `<= MAX_SKILL_BULLET_WORDS` per bullet outside fenced code blocks."""
    for ml in iter_markdown_lines(lines):
        if ml.fence_toggled or ml.in_fence:
            continue
        if m := SKILL_BULLET_RE.match(ml.raw):
            words = len(m.group(1).split())
            if words > MAX_SKILL_BULLET_WORDS:
                errors.append(
                    f"[{rel_path}:{ml.line_no}] Bullet has {words} words (limit {MAX_SKILL_BULLET_WORDS}); "
                    "split monolithic rules into atomic bullets"
                )


def _validate_rubric_ids_and_budget(r_lines: list[str], rel_rubric: str, errors: list[str]) -> None:
    """Verify stable `XX-NN` rule IDs, `<= MAX_RUBRIC_RULES` cap, and zero retired-ID reuse."""
    section = ""
    active_ids: set[str] = set()
    retired_ids: set[str] = set()
    active_count = 0
    for idx, line in enumerate(r_lines, start=1):
        stripped = line.strip()
        if stripped.startswith("## "):
            section = stripped[3:].strip().lower()
            continue
        if section == "rules" and (m := SKILL_BULLET_RE.match(line)):
            active_count += 1
            rm = RULE_ID_BULLET_RE.match(m.group(1).strip())
            if not rm:
                errors.append(f"[{rel_rubric}:{idx}] Rule bullet must start with '**XX-NN ...**' stable ID")
            else:
                rid = rm.group(1)
                if rid in active_ids:
                    errors.append(f"[{rel_rubric}:{idx}] Duplicate rule ID '{rid}'")
                active_ids.add(rid)
        elif section == "retired ids" and (m := SKILL_BULLET_RE.match(line)) and (
            rm := re.match(r"^(?:\*\*)?([A-Z]{2}-\d{2})\b", m.group(1).strip())
        ):
            retired_ids.add(rm.group(1))
    if active_count > MAX_RUBRIC_RULES:
        errors.append(
            f"[{rel_rubric}] Has {active_count} active rules (limit {MAX_RUBRIC_RULES}; merge or retire a rule)"
        )
    if overlap := sorted(active_ids & retired_ids):
        errors.append(f"[{rel_rubric}] Reused retired rule ID(s): {', '.join(overlap)}")


def _validate_skill_rubrics(sdir: Path, rel_dir: Path, errors: list[str]) -> None:
    """Validate `references/rubric_*.md` line/rule budgets, stable IDs, and bullet lengths."""
    refs_dir = sdir / "references"
    if not refs_dir.is_dir():
        return
    for rubric in sorted(refs_dir.glob("rubric_*.md")):
        r_lines = rubric.read_text(encoding="utf-8").splitlines()
        rel_rubric = f"{rel_dir}/references/{rubric.name}"
        if len(r_lines) > MAX_RUBRIC_LINES:
            errors.append(
                f"[{rel_rubric}] Exceeds {MAX_RUBRIC_LINES}-line rubric budget ({len(r_lines)} lines)"
            )
        _validate_skill_bullets(r_lines, rel_rubric, errors)
        if any(ln.strip().lower() == "## rules" for ln in r_lines):
            _validate_rubric_ids_and_budget(r_lines, rel_rubric, errors)


def validate_docs_skill_refs(root_dir: Path | None = None) -> list[str]:
    """Reject stale references or broken links to retired skill names across `docs/` and `.agents/`."""
    resolved = resolve_root(root_dir, ROOT_DIR)
    errors: list[str] = []
    for base in (resolved / "docs", resolved / ".agents"):
        if not base.is_dir():
            continue
        for md in sorted(base.rglob("*.md")):
            rel = relativize_path(md, resolved)
            if "corpus" in rel.parts:
                continue
            text = md.read_text(encoding="utf-8")
            for idx, line in enumerate(text.splitlines(), start=1):
                for retired in RETIRED_SKILL_NAMES:
                    if retired in line:
                        errors.append(f"[{rel}:{idx}] Stale reference to retired skill '{retired}'")
    return errors


def validate_skills(root_dir: Path | None = None) -> SkillValidationResult:
    """Enforce frontmatter, `<= 120`-line prompt budget, bullet caps, and calibration isolation."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    skills_dir = resolved_root / ".agents" / "skills"
    if not skills_dir.is_dir():
        return SkillValidationResult(errors=[], skill_count=0)

    errors: list[str] = []
    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
    for sdir in skill_dirs:
        rel_dir = relativize_path(sdir, resolved_root)
        for leaked in sorted(sdir.rglob("*calibration_log*")):
            rel_leak = relativize_path(leaked, resolved_root)
            errors.append(
                f"[{rel_leak}] Calibration logs must live in docs/calibration/<skill>.md, "
                "never inside .agents/skills/ (prevents registry leakage into clean-room reviewers)"
            )
        skill_md = sdir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"[{rel_dir}] Missing SKILL.md")
            continue
        lines = skill_md.read_text(encoding="utf-8").splitlines()
        split = split_yaml_frontmatter(lines)
        if split is None:
            errors.append(f"[{rel_dir}/SKILL.md:1] Missing valid YAML frontmatter delimited by '---'")
        else:
            fm_body = "\n".join(split.frontmatter_lines)
            if not re.search(r"^name:[ \t]*\S+", fm_body, re.MULTILINE) or not re.search(
                r"^description:[ \t]*\S+", fm_body, re.MULTILINE
            ):
                errors.append(f"[{rel_dir}/SKILL.md:1] YAML frontmatter requires non-empty 'name' and 'description'")
            if "calibration_log" in fm_body:
                errors.append(
                    f"[{rel_dir}/SKILL.md:1] YAML frontmatter must not expose calibration_log.md to reviewers"
                )
        if len(lines) > MAX_SKILL_LINES:
            errors.append(
                f"[{rel_dir}/SKILL.md] Exceeds {MAX_SKILL_LINES}-line prompt budget ({len(lines)} lines); "
                "move history into docs/calibration/ or deterministic scripts"
            )
        _validate_skill_bullets(lines, f"{rel_dir}/SKILL.md", errors)
        _validate_skill_rubrics(sdir, rel_dir, errors)
        if sdir.name in REQUIRED_CALIBRATED_SKILLS:
            cal_log = resolved_root / "docs" / "calibration" / f"{sdir.name}.md"
            if not cal_log.is_file() or not cal_log.read_text(encoding="utf-8").strip():
                errors.append(f"[{rel_dir}] Missing non-empty docs/calibration/{sdir.name}.md ledger")
    return SkillValidationResult(errors=errors, skill_count=len(skill_dirs))


def validate_gemini_rules(root_dir: Path | None = None) -> list[str]:
    """Enforce `<= MAX_SKILL_BULLET_WORDS` atomic bullets inside `GEMINI.md` when present."""
    resolved_root = resolve_root(root_dir, ROOT_DIR)
    gemini_path = resolved_root / "GEMINI.md"
    if not gemini_path.is_file():
        return []
    errors: list[str] = []
    lines = gemini_path.read_text(encoding="utf-8").splitlines()
    _validate_skill_bullets(lines, "GEMINI.md", errors)
    return errors
