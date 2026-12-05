"""Roadmap YAML loading, schema/DAG validation, book-outline rules, and stale-chapter warnings.

Purpose:
  Parse `roadmap.yaml` safely via PyYAML, enforce system/phase/DAG invariants,
  step ID sequencing, chapter/appendix mappings, M:1 continuation footers, and
  rules-fingerprint staleness warnings.

Usage:
  from lib.roadmap_build.validate import load_roadmap, validate_roadmap

Invariants:
  - Uses `yaml.safe_load` and explicit type guards before downstream access.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path

import yaml

from lib.enums import StepMode, StepStatus
from lib.paths import (
    MAX_CHAPTER_TITLE_WORDS,
    ROOT_DIR,
    WRITING_RUBRICS_REL,
    discover_chapter_files,
    relativize_path,
    resolve_root,
)

VALID_MODES = {m.value for m in StepMode}
VALID_STATUSES = {s.value for s in StepStatus}
PROSE_PAREN_RE = re.compile(r"\s+\(")
UPCOMING_CALLOUT_OPEN_RE = re.compile(r"^:::\s*info\s+Upcoming\b")


def compute_rules_fingerprint(root_dir: Path | None = None) -> str:
    """Return 8-char SHA-256 fingerprint of style decisions, chapter template, and rubrics."""
    resolved = resolve_root(root_dir, ROOT_DIR)
    paths = [
        resolved / "docs" / "STYLE_DECISIONS.md",
        resolved / "docs" / "CHAPTER_TEMPLATE.md",
        *sorted((resolved / WRITING_RUBRICS_REL).glob("rubric_*.md")),
    ]
    digest = hashlib.sha256()
    for p in paths:
        if p.is_file():
            digest.update(p.relative_to(resolved).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(p.read_bytes())
    return digest.hexdigest()[:8]


def load_roadmap(path: Path) -> dict:
    """Load and type-check `roadmap.yaml`, raising `ValueError` on missing or invalid YAML."""
    if not path.is_file():
        raise ValueError(f"{path.name} not found.")
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as exc:
        raise ValueError(f"Failed to parse {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} root must be a YAML mapping, got {type(data).__name__}.")
    return data


def _validate_systems_and_phases(
    systems: list[dict], errors: list[str]
) -> tuple[dict[str, dict], dict[str, str]]:
    """Validate system metadata ordering and unique phase prefixes, returning lookup maps."""
    if not isinstance(systems, list):
        errors.append("'systems' must be a list")
        return {}, {}
    sys_by_id: dict[str, dict] = {}
    phase_to_sys: dict[str, str] = {}
    for idx, sys_obj in enumerate(systems, 1):
        if not isinstance(sys_obj, dict):
            errors.append(f"System entry #{idx} must be a mapping")
            continue
        sid = sys_obj.get("id")
        if not sid or not re.match(r"^[a-z][a-z0-9_-]*$", str(sid)):
            errors.append(f"Invalid system id '{sid}'")
            continue
        if sid in sys_by_id:
            errors.append(f"Duplicate system id '{sid}'")
        if sys_obj.get("order") != idx:
            errors.append(f"[{sid}] Expected order={idx}, got {sys_obj.get('order')}")
        sys_by_id[sid] = sys_obj

        for req_field in ("name", "role", "workspace", "est_weeks", "graduation_demo", "phases"):
            if not sys_obj.get(req_field):
                errors.append(f"[{sid}] Missing required field '{req_field}'")

        phases = sys_obj.get("phases") or []
        if not isinstance(phases, list):
            errors.append(f"[{sid}] 'phases' must be a list")
            continue
        for phase in phases:
            pid = phase.get("id") if isinstance(phase, dict) else None
            if not pid:
                errors.append(f"[{sid}] Phase missing 'id'")
                continue
            if pid in phase_to_sys:
                errors.append(f"[{sid}] Duplicate phase id '{pid}'")
            if not str(pid).startswith(f"{sid}-"):
                errors.append(f"[{sid}] Phase id '{pid}' must start with '{sid}-'")
            if not phase.get("name"):
                errors.append(f"[{sid}] Phase '{pid}' missing 'name'")
            phase_to_sys[pid] = sid
    return sys_by_id, phase_to_sys


def _validate_dependency_dag(sys_by_id: dict[str, dict], errors: list[str]) -> None:
    """Verify system `depends_on` edges reference valid systems and form an acyclic DAG."""
    indegree: dict[str, int] = {sid: 0 for sid in sys_by_id}
    adj: dict[str, list[str]] = defaultdict(list)
    for sid, sys_obj in sys_by_id.items():
        for dep in sys_obj.get("depends_on") or []:
            if dep not in sys_by_id:
                errors.append(f"[{sid}] Unknown dependency '{dep}' in depends_on")
            elif dep == sid:
                errors.append(f"[{sid}] Self-dependency in depends_on")
            else:
                adj[dep].append(sid)
                indegree[sid] += 1

    queue = deque([sid for sid, deg in indegree.items() if deg == 0])
    visited = 0
    while queue:
        cur = queue.popleft()
        visited += 1
        for nxt in adj[cur]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    if visited != len(sys_by_id):
        errors.append("Cycle detected in systems depends_on graph")


def _validate_step_metadata(
    step: dict,
    step_id: str,
    sys_by_id: dict[str, dict],
    phase_to_sys: dict[str, str],
    sys_step_nums: dict[str, list[int]],
    errors: list[str],
) -> None:
    """Validate system/phase ownership, `<system>-NN` ID formatting, mode, and status fields."""
    sid, pid = step.get("system"), step.get("phase")
    if sid not in sys_by_id:
        errors.append(f"[{step_id}] Unknown system '{sid}'")
    if pid not in phase_to_sys:
        errors.append(f"[{step_id}] Unknown phase '{pid}'")
    elif sid in sys_by_id and phase_to_sys[pid] != sid:
        errors.append(f"[{step_id}] Phase '{pid}' belongs to '{phase_to_sys[pid]}', not '{sid}'")

    if m := re.match(r"^([a-z][a-z0-9_-]*)-(\d{2})$", str(step_id)):
        if isinstance(sid, str):
            if m.group(1) != sid:
                errors.append(f"[{step_id}] Step prefix '{m.group(1)}' does not match system '{sid}'")
            sys_step_nums[sid].append(int(m.group(2)))
    else:
        errors.append(f"[{step_id}] Step id must follow '<system>-NN' format")

    mode, status = step.get("mode"), step.get("status")
    if mode not in VALID_MODES:
        errors.append(f"[{step_id}] Invalid mode '{mode}' (expected one of {sorted(VALID_MODES)})")
    if status not in VALID_STATUSES:
        errors.append(f"[{step_id}] Invalid status '{status}' (expected one of {sorted(VALID_STATUSES)})")
    if status == StepStatus.APPROVED:
        adate = step.get("approved_date")
        if not adate:
            errors.append(f"[{step_id}] Approved step missing required 'approved_date' (expected YYYY-MM-DD)")
        else:
            try:
                datetime.strptime(str(adate), "%Y-%m-%d")
            except ValueError:
                errors.append(f"[{step_id}] Invalid approved_date '{adate}' (expected YYYY-MM-DD)")


def _validate_step_content(step: dict, step_id: str, errors: list[str]) -> None:
    """Validate required prose metadata, deliverables list, and couch verification prefix."""
    for req in ("title", "first_principles", "reference_reading"):
        if not step.get(req):
            errors.append(f"[{step_id}] Missing '{req}'")
    deliverables = step.get("deliverables")
    if not isinstance(deliverables, list) or not deliverables:
        errors.append(f"[{step_id}] 'deliverables' must be a non-empty list")
    ver = step.get("verification")
    if not ver:
        errors.append(f"[{step_id}] Missing 'verification'")
    elif step.get("mode") == StepMode.COUCH:
        valid_prefixes = ("uv run ", "python3 ", "make ", "bash ", "kicad-cli ")
        if not str(ver).startswith(valid_prefixes) or PROSE_PAREN_RE.search(str(ver)):
            errors.append(
                f"[{step_id}] Couch step 'verification' must start with {valid_prefixes}, got: {ver}"
            )


def _validate_single_step(
    step: dict,
    sys_by_id: dict[str, dict],
    phase_to_sys: dict[str, str],
    seen_steps: set[str],
    sys_step_nums: dict[str, list[int]],
    errors: list[str],
) -> None:
    """Validate unique step ID, metadata, deliverables, and verification command for one step."""
    step_id = step.get("id")
    if not step_id:
        errors.append("Step missing 'id'")
        return
    if step_id in seen_steps:
        errors.append(f"Duplicate step id '{step_id}'")
        return
    seen_steps.add(step_id)
    _validate_step_metadata(step, step_id, sys_by_id, phase_to_sys, sys_step_nums, errors)
    _validate_step_content(step, step_id, errors)


def int_to_roman(num: int) -> str:
    """Convert positive integer `num` into uppercase Roman numerals."""
    table = ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))
    parts: list[str] = []
    rem = num
    for val, sym in table:
        while rem >= val:
            parts.append(sym)
            rem -= val
    return "".join(parts)


def _validate_book_chapter(
    chap: object,
    part_id: str,
    part_sys: str | None,
    exp_num: int,
    step_sys_by_id: dict[str, str],
    seen_chaps: set[str],
    assigned_steps: set[str],
    declared_slugs: set[tuple[str, str]],
    errors: list[str],
) -> None:
    """Validate one chapter entry inside `book.parts` and record its step assignments."""
    if not isinstance(chap, dict):
        errors.append(f"[{part_id}] Chapter entry #{exp_num} must be a mapping")
        return
    cid = chap.get("id")
    if not cid or cid in seen_chaps:
        errors.append(f"[{part_id}] Missing or duplicate chapter id '{cid}'")
    else:
        seen_chaps.add(str(cid))
    if chap.get("number") != exp_num:
        errors.append(f"[{cid or part_id}] Expected chapter number={exp_num}, got {chap.get('number')}")
    slug = str(chap.get("slug") or "")
    if not re.match(rf"^{exp_num:02d}_[a-z0-9_]+$", slug):
        errors.append(f"[{cid or part_id}] Chapter slug '{slug}' must start with '{exp_num:02d}_'")
    elif part_sys:
        declared_slugs.add((part_sys, slug))
    for req in ("title", "summary"):
        if not chap.get(req):
            errors.append(f"[{cid or part_id}] Chapter missing '{req}'")
    c_title = str(chap.get("title") or "").strip()
    if c_title and (len(c_title.split()) > MAX_CHAPTER_TITLE_WORDS or any(ch in c_title for ch in ("&", ":", ","))):
        errors.append(
            f"[{cid or part_id}] Chapter title '{c_title}' must be concise (<= {MAX_CHAPTER_TITLE_WORDS} words, "
            "focused on the primary topic without '&', ':', or comma lists)"
        )
    if "review_packs" in chap:
        packs = chap.get("review_packs")
        if not isinstance(packs, list) or not all(isinstance(pk, str) and pk.strip() for pk in packs):
            errors.append(f"[{cid or part_id}] Chapter 'review_packs' must be a list of non-empty pack names")
    if "audited_rules" in chap and (not isinstance(chap["audited_rules"], str) or not chap["audited_rules"].strip()):
        errors.append(f"[{cid or part_id}] Chapter 'audited_rules' must be a non-empty string")
    if "foundation" in chap and not isinstance(chap.get("foundation"), bool):
        errors.append(f"[{cid or part_id}] Chapter 'foundation' must be a boolean")
    is_foundation = chap.get("foundation") is True
    c_steps = chap.get("steps")
    if not isinstance(c_steps, list) or (not c_steps and not is_foundation):
        errors.append(f"[{cid or part_id}] Chapter 'steps' must be a non-empty list")
        return
    for sid in c_steps:
        if sid not in step_sys_by_id:
            errors.append(f"[{cid or part_id}] Chapter references unknown step '{sid}'")
        elif sid in assigned_steps:
            errors.append(f"[{cid or part_id}] Step '{sid}' assigned to multiple chapters")
        else:
            assigned_steps.add(str(sid))
            if part_sys and step_sys_by_id[sid] != part_sys:
                errors.append(
                    f"[{cid or part_id}] Step '{sid}' belongs to '{step_sys_by_id[sid]}', not '{part_sys}'"
                )


def validate_book_appendices(book: dict, sys_by_id: dict[str, dict], errors: list[str]) -> None:
    """Validate optional `book.appendices` entries if declared in `roadmap.yaml`."""
    apps = book.get("appendices")
    if apps is None:
        return
    if not isinstance(apps, list):
        errors.append("[book] 'appendices' must be a list when provided")
        return
    seen_app: set[str] = set()
    for idx, app in enumerate(apps, 1):
        if not isinstance(app, dict):
            errors.append(f"[book] Appendix entry #{idx} must be a mapping")
            continue
        aid = app.get("id")
        if not aid or aid in seen_app:
            errors.append(f"[book] Missing or duplicate appendix id '{aid}'")
        else:
            seen_app.add(str(aid))
        if app.get("system") not in sys_by_id:
            errors.append(f"[{aid or 'appendix'}] Unknown appendix system '{app.get('system')}'")
        for req in ("title", "path"):
            if not app.get(req):
                errors.append(f"[{aid or 'appendix'}] Appendix missing '{req}'")


def _validate_book_part(
    idx: int,
    part: object,
    chap_num: int,
    sys_by_id: dict[str, dict],
    step_sys_by_id: dict[str, str],
    seen_parts: set[str],
    seen_chaps: set[str],
    assigned_steps: set[str],
    declared_slugs: set[tuple[str, str]],
    errors: list[str],
) -> int:
    """Validate one `book.parts` entry and its chapters, returning the next 1-based chapter number."""
    if not isinstance(part, dict):
        errors.append(f"[book] Part entry #{idx} must be a mapping")
        return chap_num
    pid = part.get("id")
    if not pid or pid in seen_parts:
        errors.append(f"[book] Missing or duplicate part id '{pid}'")
    else:
        seen_parts.add(str(pid))
    if part.get("number") != int_to_roman(idx):
        errors.append(f"[{pid or 'book'}] Expected part number={int_to_roman(idx)}, got {part.get('number')}")
    part_sys = part.get("system")
    if part_sys not in sys_by_id:
        errors.append(f"[{pid or 'book'}] Unknown part system '{part_sys}'")
        part_sys = None
    for req in ("title", "summary"):
        if not part.get(req):
            errors.append(f"[{pid or 'book'}] Part missing '{req}'")
    chaps = part.get("chapters")
    if not isinstance(chaps, list) or not chaps:
        errors.append(f"[{pid or 'book'}] Part 'chapters' must be a non-empty list")
        return chap_num
    for chap in chaps:
        _validate_book_chapter(
            chap, str(pid or f"part-{idx}"), part_sys, chap_num,
            step_sys_by_id, seen_chaps, assigned_steps, declared_slugs, errors,
        )
        chap_num += 1
    return chap_num


def _validate_book_outline(
    data: dict,
    sys_by_id: dict[str, dict],
    step_sys_by_id: dict[str, str],
    root_dir: Path | None,
    errors: list[str],
) -> None:
    """Validate `book.parts` sequential numbering, exact step coverage, and disk chapter files."""
    book = data.get("book")
    if not isinstance(book, dict):
        errors.append("Missing or invalid top-level 'book' mapping in roadmap.yaml")
        return
    for req in ("title", "subtitle"):
        if not book.get(req):
            errors.append(f"[book] Missing '{req}'")
    parts = book.get("parts")
    if not isinstance(parts, list) or not parts:
        errors.append("[book] 'parts' must be a non-empty list")
        return

    seen_parts: set[str] = set()
    seen_chaps: set[str] = set()
    assigned_steps: set[str] = set()
    declared_slugs: set[tuple[str, str]] = set()
    chap_num = 1
    for idx, part in enumerate(parts, 1):
        chap_num = _validate_book_part(
            idx, part, chap_num, sys_by_id, step_sys_by_id,
            seen_parts, seen_chaps, assigned_steps, declared_slugs, errors,
        )

    validate_book_appendices(book, sys_by_id, errors)
    missing_steps = [sid for sid in step_sys_by_id if sid not in assigned_steps]
    if missing_steps:
        errors.append(f"[book] Unmapped steps missing from book chapters: {missing_steps}")
    if root_dir is not None:
        resolved_root = resolve_root(root_dir, ROOT_DIR)
        for md_path in discover_chapter_files(resolved_root):
            sys_id = md_path.parent.parent.name
            if (sys_id, md_path.stem) not in declared_slugs:
                errors.append(
                    f"[book] Chapter file '{relativize_path(md_path, resolved_root)}' is not registered in book.parts"
                )


def collect_stale_chapter_warnings(data: dict, root_dir: Path | None = None) -> list[str]:
    """Warn when authored chapters carry missing or outdated `audited_rules` hashes."""
    resolved = resolve_root(root_dir, ROOT_DIR)
    current_fp = compute_rules_fingerprint(resolved)
    warnings: list[str] = []
    for part in (data.get("book") or {}).get("parts") or []:
        if not isinstance(part, dict) or not part.get("system"):
            continue
        sys_id = str(part["system"])
        for chap in part.get("chapters") or []:
            if not isinstance(chap, dict) or not chap.get("slug"):
                continue
            md_path = resolved / "systems" / sys_id / "chapters" / f"{chap['slug']}.md"
            if not md_path.is_file():
                continue
            recorded = str(chap.get("audited_rules") or "")
            cid = str(chap.get("id") or chap["slug"])
            if recorded != current_fp:
                warnings.append(
                    f"[{cid}] '{relativize_path(md_path, resolved)}' audited_rules='{recorded or 'unset'}' "
                    f"!= current '{current_fp}'; schedule re-sweep"
                )
    return warnings


def _has_trailing_upcoming_callout(text: str) -> bool:
    """Return True iff `text` ends with a closed `::: info Upcoming ...` block."""
    lines = text.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    if len(lines) < 3 or lines[-1].strip() != ":::":
        return False
    for idx in range(len(lines) - 2, -1, -1):
        stripped = lines[idx].strip()
        if stripped.startswith(":::"):
            has_body = any(ln.strip() for ln in lines[idx + 1 : -1])
            return bool(UPCOMING_CALLOUT_OPEN_RE.match(stripped)) and has_body
    return False


def _validate_chapter_continuation_footers(
    data: dict,
    step_status_by_id: dict[str, str],
    root_dir: Path,
    errors: list[str],
) -> None:
    """Enforce closing `::: info Upcoming ...` footers strictly on in-progress M:1 chapters."""
    book = data.get("book")
    if not isinstance(book, dict):
        return
    parts = book.get("parts")
    if not isinstance(parts, list):
        return
    for part in parts:
        if not isinstance(part, dict) or not part.get("system"):
            continue
        sys_id = str(part["system"])
        for chap in part.get("chapters") or []:
            steps = chap.get("steps") if isinstance(chap, dict) else None
            is_foundation = isinstance(chap, dict) and chap.get("foundation") is True
            if not isinstance(chap, dict) or not chap.get("slug") or not isinstance(steps, list) or (not steps and not is_foundation):
                continue
            md_path = root_dir / "systems" / sys_id / "chapters" / f"{chap['slug']}.md"
            if not md_path.is_file():
                continue
            text = md_path.read_text(encoding="utf-8")
            cid = str(chap.get("id") or chap["slug"])
            c_steps = [str(s) for s in steps]
            all_approved = all(step_status_by_id.get(s) == StepStatus.APPROVED for s in c_steps)
            rel_path = relativize_path(md_path, root_dir)
            if len(c_steps) > 1 and not all_approved and not _has_trailing_upcoming_callout(text):
                errors.append(
                    f"[{cid}] In-progress M:1 chapter '{rel_path}' must end with a closing "
                    "'::: info Upcoming ...' callout noting remaining step(s)"
                )
            elif all_approved and re.search(UPCOMING_CALLOUT_OPEN_RE.pattern, text, re.MULTILINE):
                errors.append(
                    f"[{cid}] Completed chapter '{rel_path}' still contains a stale '::: info Upcoming ...' callout"
                )


def validate_roadmap(data: dict, root_dir: Path | None = None) -> list[str]:
    """Validate all schema, DAG, phase, step, and book-outline invariants in `roadmap.yaml`."""
    errors: list[str] = []
    for top_key in ("repository", "safety_guardrails", "phased_procurement", "systems", "book", "steps"):
        if not data.get(top_key):
            errors.append(f"Missing or empty top-level section '{top_key}' in roadmap.yaml")

    systems = data.get("systems") or []
    steps = data.get("steps") or []
    sys_by_id, phase_to_sys = _validate_systems_and_phases(systems, errors)
    _validate_dependency_dag(sys_by_id, errors)

    seen_steps: set[str] = set()
    sys_step_nums: dict[str, list[int]] = defaultdict(list)
    step_sys_by_id: dict[str, str] = {}
    step_status_by_id: dict[str, str] = {}
    if not isinstance(steps, list):
        errors.append("'steps' must be a list")
    else:
        for step in steps:
            if not isinstance(step, dict):
                errors.append("Step entry must be a mapping")
                continue
            _validate_single_step(step, sys_by_id, phase_to_sys, seen_steps, sys_step_nums, errors)
            if step.get("id") and step.get("system"):
                sid_str = str(step["id"])
                step_sys_by_id[sid_str] = str(step["system"])
                step_status_by_id[sid_str] = str(step.get("status") or StepStatus.PENDING)

    for sid, nums in sys_step_nums.items():
        if nums != list(range(1, len(nums) + 1)):
            errors.append(f"[{sid}] Step numbers must be sequential 01..{len(nums):02d}, got {nums}")
    for sid in sys_by_id:
        if not sys_step_nums.get(sid):
            errors.append(f"[{sid}] System has 0 steps")

    resolved_root = resolve_root(root_dir, ROOT_DIR) if root_dir is not None else None
    _validate_book_outline(data, sys_by_id, step_sys_by_id, resolved_root, errors)
    if resolved_root is not None:
        _validate_chapter_continuation_footers(data, step_status_by_id, resolved_root, errors)
    return errors
