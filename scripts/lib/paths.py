"""Canonical repository path constants, target resolution, and chapter discovery.

Purpose:
  Centralize CWD-independent repository root derivation, canonical doc/roadmap
  paths, sandboxed link/transclusion target containment, and sorted chapter
  discovery for every script in `scripts/`.

Usage:
  from lib.paths import ROOT_DIR, discover_chapter_files, resolve_repo_target

Invariants:
  - `ROOT_DIR` resolves relative to this repository tree, never the caller's CWD.
  - `resolve_repo_target` returns `None` whenever a target escapes `root_dir`.
"""

from __future__ import annotations

from pathlib import Path

from lib.enums import RubricKey

SCRIPT_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = SCRIPT_DIR.parent

ROADMAP_YAML_PATH = ROOT_DIR / "roadmap.yaml"
ROADMAP_MD_PATH = ROOT_DIR / "ROADMAP.md"
README_MD_PATH = ROOT_DIR / "README.md"
CHAPTER_INDEX_MD_PATH = ROOT_DIR / "docs" / "CHAPTER_INDEX.md"
BOOK_LEDGER_MD_PATH = ROOT_DIR / "docs" / "BOOK_LEDGER.md"
CORPUS_DIR = ROOT_DIR / "docs" / "calibration" / "corpus"

VUE_COMPONENTS_REL = Path("book/.vitepress/theme/components")
WRITING_RUBRICS_REL = Path(".agents/skills/technical-writing-author/references")
WRITING_RUBRIC_FILES: dict[RubricKey, str] = {
    RubricKey.COLD_READER: "rubric_cold_reader.md",
    RubricKey.MATH_EDITOR: "rubric_math_editor.md",
    RubricKey.MACRO_CRITIC: "rubric_macro_critic.md",
    RubricKey.VISUAL_CRITIC: "rubric_visual_critic.md",
    RubricKey.DIFF_GUARDIAN: "rubric_diff_guardian.md",
    RubricKey.PACK_DIGITAL_HW: "rubric_pack_digital_hw.md",
}

MAX_CHAPTER_TITLE_WORDS = 6


def resolve_root(root_dir: Path | None = None, default: Path = ROOT_DIR) -> Path:
    """Return resolved repository root from explicit `root_dir` or fallback `default`."""
    return (root_dir or default).resolve()


def relativize_path(path: Path, root_dir: Path) -> Path:
    """Return `path` relative to `root_dir`, falling back to resolved `path` if outside."""
    resolved = path.resolve()
    resolved_root = root_dir.resolve()
    try:
        return resolved.relative_to(resolved_root)
    except ValueError:
        return resolved


def resolve_repo_target(base_dir: Path, root_dir: Path, raw_target: str) -> Path | None:
    """Resolve `@/...` repo-root or relative paths, returning `None` if outside `root_dir`."""
    resolved_root = root_dir.resolve()
    if raw_target.startswith("@/"):
        candidate = (resolved_root / raw_target[2:]).resolve()
    else:
        candidate = (base_dir.resolve() / raw_target).resolve()
    if not candidate.is_relative_to(resolved_root):
        return None
    return candidate


def chapter_md_path(system: str, slug: str, root_dir: Path | None = None) -> Path:
    """Return canonical `systems/<system>/chapters/<slug>.md` path under `root_dir`."""
    return resolve_root(root_dir) / "systems" / system / "chapters" / f"{slug}.md"


def discover_chapter_files(root_dir: Path | None = None, default: Path = ROOT_DIR) -> list[Path]:
    """Return sorted `systems/*/chapters/*.md` paths under `root_dir`."""
    return sorted(resolve_root(root_dir, default).glob("systems/*/chapters/*.md"))
