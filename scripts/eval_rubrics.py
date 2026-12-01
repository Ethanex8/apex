#!/usr/bin/env python3
"""Emit frozen rubric-evaluation prompts and score precision/recall on the regression corpus.

Purpose:
  Prevent silent rubric regressions across PRs by evaluating `references/rubric_*.md`
  against `docs/calibration/corpus/{bad,good}/*.md` using isolated frozen prompts.

Usage:
  python3 scripts/eval_rubrics.py --emit [--rubric cold_reader]
  python3 scripts/eval_rubrics.py --score results.json

Outputs:
  Prints frozen evaluation batches (`--emit`) or per-rule recall/precision (`--score`).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from _common import (
    ROOT_DIR,
    WRITING_RUBRIC_FILES,
    WRITING_RUBRICS_REL,
    split_yaml_frontmatter,
)

CORPUS_DIR = ROOT_DIR / "docs" / "calibration" / "corpus"
RUBRIC_FILES = WRITING_RUBRIC_FILES


@dataclass
class CorpusCase:
    """One labeled `bad` or `good` passage from `docs/calibration/corpus/`."""

    case_id: str
    kind: str
    rubrics: list[str]
    expect: list[str]
    rel_path: str
    body: str


@dataclass
class EvalScore:
    """Recall and precision summary computed from reviewer JSON findings."""

    total_bad: int
    caught_bad: int
    total_good: int
    noisy_good: int
    missed_cases: list[str] = field(default_factory=list)
    false_positives: list[str] = field(default_factory=list)


def _parse_frontmatter(text: str, rel_path: str) -> tuple[dict[str, str], str]:
    """Extract `key: value` metadata lines and passage body from a corpus Markdown file."""
    lines = text.splitlines()
    split = split_yaml_frontmatter(lines)
    if split is None:
        if len(lines) < 3 or lines[0].strip() != "---":
            raise ValueError(f"Corpus file '{rel_path}' missing YAML frontmatter '---'")
        raise ValueError(f"Corpus file '{rel_path}' has unclosed frontmatter")
    meta: dict[str, str] = {}
    for ln in split.frontmatter_lines:
        if ":" in ln:
            k, v = ln.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, "\n".join(split.body_lines).strip()


def _parse_inline_list(raw: str) -> list[str]:
    """Parse `[A, B]` or comma-separated strings into a cleaned list."""
    cleaned = raw.strip().lstrip("[").rstrip("]")
    return [item.strip().strip('"').strip("'") for item in cleaned.split(",") if item.strip()]


def load_corpus(corpus_dir: Path | None = None) -> list[CorpusCase]:
    """Load all labeled `bad` and `good` cases under `corpus_dir`."""
    base = (corpus_dir or CORPUS_DIR).resolve()
    cases: list[CorpusCase] = []
    for kind in ("bad", "good"):
        sub = base / kind
        if not sub.is_dir():
            continue
        for md in sorted(sub.glob("*.md")):
            rel = md.relative_to(base).as_posix()
            meta, body = _parse_frontmatter(md.read_text(encoding="utf-8"), rel)
            cid = meta.get("id") or md.stem
            rubrics = _parse_inline_list(meta.get("rubric") or meta.get("rubrics") or "")
            expect = _parse_inline_list(meta.get("expect") or "")
            if not rubrics:
                raise ValueError(f"Corpus file '{rel}' must declare 'rubric' or 'rubrics'")
            cases.append(CorpusCase(cid, kind, rubrics, expect, rel, body))
    return cases


def emit_prompts(cases: list[CorpusCase], rubric_filter: str | None = None) -> dict[str, str]:
    """Build one frozen evaluation prompt per rubric containing its target corpus passages."""
    grouped: dict[str, list[CorpusCase]] = {}
    for case in cases:
        for rub in case.rubrics:
            if rubric_filter and rub != rubric_filter:
                continue
            if rub not in RUBRIC_FILES:
                raise ValueError(f"Unknown rubric '{rub}' in corpus case '{case.case_id}'")
            grouped.setdefault(rub, []).append(case)

    prompts: dict[str, str] = {}
    for rub, r_cases in sorted(grouped.items()):
        rub_path = (WRITING_RUBRICS_REL / RUBRIC_FILES[rub]).as_posix()
        passages = "\n\n".join(
            f"### Passage `{c.case_id}`\n```markdown\n{c.body}\n```" for c in r_cases
        )
        prompts[rub] = "\n".join([
            f"You are auditing isolated short passages strictly against `{rub_path}`.",
            "ISOLATION RULE: Do NOT read `docs/calibration/*`, git history, or other repo chapters. Read ONLY `docs/STYLE_DECISIONS.md`, `docs/notation.yaml`, and the rubric above.",
            "For each passage below, report genuine P0/P1/P2 rule violations citing the exact rule ID (`CR-01`, etc.), or report empty `findings: []` if clean.",
            'Output strictly a JSON object mapping passage_id -> list of {"rule_id": "...", "severity": "P0|P1|P2", "reason": "..."}.',
            "",
            passages,
        ])
    return prompts


def score_results(cases: list[CorpusCase], results: dict[str, list[dict[str, str]]]) -> EvalScore:
    """Compute recall on `bad` cases and P0/P1 false-positive precision on `good` cases."""
    bad_cases = [c for c in cases if c.kind == "bad"]
    good_cases = [c for c in cases if c.kind == "good"]
    caught_bad = 0
    missed: list[str] = []
    for c in bad_cases:
        found_ids = {str(item.get("rule_id") or "").upper() for item in results.get(c.case_id, [])}
        if all(exp.upper() in found_ids for exp in c.expect):
            caught_bad += 1
        else:
            missed.append(f"{c.case_id}: expected {c.expect}, got {sorted(found_ids)}")

    noisy_good = 0
    fps: list[str] = []
    for c in good_cases:
        severe = [
            item for item in results.get(c.case_id, [])
            if str(item.get("severity") or "").upper() in ("P0", "P1")
        ]
        if severe:
            noisy_good += 1
            fps.append(f"{c.case_id}: unexpected P0/P1 {severe}")

    return EvalScore(len(bad_cases), caught_bad, len(good_cases), noisy_good, missed, fps)


def _score_results_file(score_path: Path, cases: list[CorpusCase]) -> int:
    """Load `score_path` JSON findings, warn on malformed rule IDs, and print recall/precision."""
    payload = json.loads(score_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Score payload must be a JSON object mapping passage_id -> findings list")
    # Validate rule ID format quietly before scoring.
    for findings in payload.values():
        if isinstance(findings, list):
            for finding in findings:
                if (
                    isinstance(finding, dict)
                    and finding.get("rule_id")
                    and not re.match(r"^[A-Z]{2}-\d{2}$", str(finding["rule_id"]))
                ):
                    print(f"WARNING: Non-standard rule_id '{finding['rule_id']}'", file=sys.stderr)
    summary = score_results(cases, payload)
    print(
        f"Recall: {summary.caught_bad}/{summary.total_bad} | "
        f"Clean good: {summary.total_good - summary.noisy_good}/{summary.total_good}"
    )
    for msg in (*summary.missed_cases, *summary.false_positives):
        print(f"  - {msg}", file=sys.stderr)
    return 0 if (not summary.missed_cases and not summary.false_positives) else 1


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for emitting regression prompts or scoring JSON results."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--emit", action="store_true", help="Print frozen prompts per rubric.")
    parser.add_argument("--rubric", default=None, help="Optional single rubric key to emit.")
    parser.add_argument("--score", default=None, help="Path to reviewer JSON findings to score.")
    args = parser.parse_args(argv)

    if not args.emit and not args.score:
        parser.error("Specify --emit or --score <results.json>")

    try:
        cases = load_corpus(CORPUS_DIR)
        if args.emit:
            for rub, prompt in emit_prompts(cases, args.rubric).items():
                print(f"## Rubric: {rub}\n```text\n{prompt}\n```\n")
            return 0
        return _score_results_file(Path(args.score), cases)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
