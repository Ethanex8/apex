"""Public stdlib-only core utilities and domain subpackages for Apex automation scripts.

Purpose:
  Provide strongly typed enums, canonical repository paths, Markdown/frontmatter
  scanners, stdlib `roadmap.yaml` parsers, `git`/`gh` subprocess wrappers, and
  domain subpackages (`anchors`, `feedback`, `visual_lint`) shared across `scripts/`.

Usage:
  from lib.enums import RubricKey, FeedbackSource, ViewportName
  from lib.paths import ROOT_DIR, discover_chapter_files

Invariants:
  - Core submodules remain 100% Python stdlib-only so bare-`python3` gates work cleanly.
  - Subprocess helpers accept injectable `which_fn` / `run_fn` callbacks for deterministic testing.
"""
