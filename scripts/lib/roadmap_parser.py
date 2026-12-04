"""Stdlib-only `roadmap.yaml` `book.parts` chapter metadata parser.

Purpose:
  Parse `book.parts` chapter entries from `roadmap.yaml` without importing PyYAML
  so bare-`python3` book validators and indexers operate in zero-dependency CI
  and offline environments.

Usage:
  from lib.roadmap_parser import RoadmapChapter, parse_roadmap_book_chapters

Invariants:
  - Stops chapter parsing on `appendices:` or any trailing top-level YAML key.
  - Non-chapter `- id: part-*` entries clear prior system/chapter state.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_YAML_TOP_KEY_RE = re.compile(r"^[a-z_]+:")
_YAML_APPENDICES_RE = re.compile(r"^\s+appendices:\s*$")
_YAML_SYSTEM_RE = re.compile(r"^\s+system:\s*([a-z0-9_-]+)\s*$")
_YAML_LIST_ID_RE = re.compile(r"^\s+-\s+id:\s*([A-Za-z0-9_-]+)\s*$")
_YAML_CHAP_ID_VALUE_RE = re.compile(r"^ch-\d+$")
_YAML_SLUG_RE = re.compile(r"^\s+(?:-\s+)?slug:\s*([a-z0-9_]+)\s*$")
_YAML_TITLE_RE = re.compile(r"^\s+title:\s*(.+?)\s*$")
_YAML_SUMMARY_RE = re.compile(r"^\s+summary:\s*(.+?)\s*$")
_YAML_PACKS_HDR_RE = re.compile(r"^\s+review_packs:\s*$")
_YAML_PACK_ITEM_RE = re.compile(r"^\s+-\s*([a-z0-9_]+)\s*$")


@dataclass(frozen=True)
class RoadmapChapter:
    """One chapter row parsed from `roadmap.yaml` `book.parts` using stdlib only."""

    chapter_id: str
    system: str
    slug: str
    title: str
    summary: str
    review_packs: tuple[str, ...] = ()


@dataclass
class _ChapterAccumulator:
    """Mutable builder for one `RoadmapChapter` entry during line-by-line YAML scanning."""

    system: str
    chapter_id: str = ""
    slug: str = ""
    title: str = ""
    summary: str = ""
    packs: list[str] = field(default_factory=list)

    def to_chapter(self) -> RoadmapChapter | None:
        """Return immutable `RoadmapChapter` if chapter carries a slug or ID, else `None`."""
        if not self.slug and not self.chapter_id:
            return None
        return RoadmapChapter(
            chapter_id=self.chapter_id,
            system=self.system,
            slug=self.slug,
            title=self.title,
            summary=self.summary,
            review_packs=tuple(self.packs),
        )


@dataclass
class _ParserState:
    """Mutable line-scanner state while walking `book.parts` inside `roadmap.yaml`."""

    in_book: bool = False
    cur_sys: str = ""
    acc: _ChapterAccumulator | None = None
    reading_packs: bool = False
    chapters: list[RoadmapChapter] = field(default_factory=list)

    def flush(self) -> None:
        """Append the pending `RoadmapChapter` if populated and clear accumulator."""
        if self.acc is not None and (chap := self.acc.to_chapter()) is not None:
            self.chapters.append(chap)
        self.acc = None
        self.reading_packs = False


def _consume_book_line(raw: str, state: _ParserState) -> None:
    """Advance `_ParserState` for one non-blank line inside `book:`."""
    if _YAML_APPENDICES_RE.match(raw):
        state.flush()
        state.cur_sys, state.in_book = "", False
    elif m := _YAML_SYSTEM_RE.match(raw):
        state.flush()
        state.cur_sys = m.group(1)
    elif m := _YAML_LIST_ID_RE.match(raw):
        state.flush()
        item_id = m.group(1)
        if _YAML_CHAP_ID_VALUE_RE.match(item_id):
            state.acc = _ChapterAccumulator(system=state.cur_sys, chapter_id=item_id)
        else:
            # Non-chapter entries (e.g. `- id: part-2`) must clear prior system state.
            state.cur_sys = ""
    elif m := _YAML_SLUG_RE.match(raw):
        # Lightweight test fixtures sometimes declare `slug:` without a preceding `- id: ch-NN`.
        if state.acc is None or state.acc.slug:
            state.flush()
            state.acc = _ChapterAccumulator(system=state.cur_sys)
        state.acc.slug = m.group(1)
        state.reading_packs = False
    elif state.acc is not None:
        _consume_chapter_field(raw, state)


def _consume_chapter_field(raw: str, state: _ParserState) -> None:
    """Populate `title`, `summary`, or `review_packs` on the active chapter accumulator."""
    assert state.acc is not None
    if m := _YAML_TITLE_RE.match(raw):
        state.acc.title = m.group(1)
        state.reading_packs = False
    elif m := _YAML_SUMMARY_RE.match(raw):
        state.acc.summary = m.group(1)
        state.reading_packs = False
    elif _YAML_PACKS_HDR_RE.match(raw):
        state.reading_packs = True
    elif state.reading_packs and (pm := _YAML_PACK_ITEM_RE.match(raw)):
        state.acc.packs.append(pm.group(1))
    else:
        state.reading_packs = False


def parse_roadmap_book_chapters(roadmap_path: Path) -> list[RoadmapChapter]:
    """Parse `book.parts` chapter metadata from `roadmap.yaml` without requiring PyYAML."""
    state = _ParserState()
    for raw in roadmap_path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if _YAML_TOP_KEY_RE.match(raw):
            state.flush()
            state.cur_sys = ""
            state.in_book = raw.startswith("book:")
            continue
        if state.in_book:
            _consume_book_line(raw, state)
    state.flush()
    return state.chapters
