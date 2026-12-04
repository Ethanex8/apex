"""Headless Chromium Playwright driver executing DOM, SVG, MathJax, and contrast probes.

Purpose:
  Launch headless Chromium across desktop and mobile viewports, capture optional
  light/dark element PNG snapshots, evaluate external JS DOM probes from `probes/`,
  and collect structured per-route visual diagnostics.

Usage:
  from lib.visual_lint.playwright_audit import AuditConfig, audit_pages

Invariants:
  - Resets virtual pointer (`mouse.move(0, 0)`) per route so `:hover` state never leaks across pages.
  - Restores VitePress `.dark` class and fixed nav chrome visibility in `finally:` blocks.
"""

from __future__ import annotations

import contextlib
import functools
import math
import os
import shutil
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

from lib.enums import ContrastState, ViewportName
from lib.visual_lint.server import HTTP_ERROR_STATUS, normalize_base, start_dist_server

PROBES_DIR = Path(__file__).resolve().parent / "probes"

DESKTOP_MIN_WIDTH = 900
MIN_MERMAID_SCALE = 0.48
MIN_MERMAID_SCALE_MOBILE = 0.52
MIN_BTN_CONTRAST = 3.5
OVERFLOW_TOLERANCE_PX = 2
CLIP_TOLERANCE_PX = 1
SVG_TEXT_CLIP_TOLERANCE_PX = 2
# Require >4px overlap on both axes so compact gate-symbol font boxes do not false-positive.
SVG_TEXT_OVERLAP_TOLERANCE_PX = 4
SNIPPET_PREVIEW_CHARS = 24
FIXED_CHROME_SELECTOR = ".VPNav, .VPLocalNav, .book-progress-track"

# VitePress root canvases (`--vp-c-bg` light `#ffffff` / dark `#1b1b1f`).
LIGHT_ROOT_BG_RGBA = [255, 255, 255, 1]
DARK_ROOT_BG_RGBA = [27, 27, 31, 1]
CONTRAST_OPTS: dict[str, list[int]] = {
    "lightRootBg": LIGHT_ROOT_BG_RGBA,
    "darkRootBg": DARK_ROOT_BG_RGBA,
}

# Wait settle times past CSS `.hw-btn` 0.15s transition, Vue DOM flushes, and MathJax hydration.
THEME_SETTLE_MS = 160
HOVER_SETTLE_MS = 200
CLICK_SETTLE_MS = 40
MATH_SCROLL_SETTLE_MS = 120
NAV_SETTLE_MS = 450


class Viewport(NamedTuple):
    """Named browser viewport geometry audited on every route."""

    name: ViewportName
    width: int
    height: int


DEFAULT_VIEWPORTS: tuple[Viewport, ...] = (
    Viewport(ViewportName.DESKTOP, 1280, 900),
    Viewport(ViewportName.MOBILE, 390, 844),
)


@dataclass(frozen=True)
class AuditConfig:
    """Top-level visual audit configuration passed into `audit_pages`."""

    dist_dir: Path
    base_path: str
    routes: Sequence[str]
    screenshot_dir: Path | None = None
    viewports: tuple[Viewport, ...] = DEFAULT_VIEWPORTS


@dataclass(frozen=True)
class _ViewportRun:
    """Bundled probe scripts, JS option maps, and route context for a viewport pass."""

    port: int
    base_prefix: str
    screenshot_dir: Path | None
    vp_name: ViewportName
    layout_js: str
    math_js: str
    contrast_js: str
    widget_svg_js: str
    layout_opts: dict[str, float]
    math_opts: dict[str, float]
    widget_svg_opts: dict[str, float]


@functools.lru_cache(maxsize=8)
def load_probe_script(name: str) -> str:
    """Load an external Playwright evaluation probe from `lib/visual_lint/probes/<name>.js`."""
    return (PROBES_DIR / f"{name}.js").read_text(encoding="utf-8").strip()


def resolve_chromium_executable(
    pw_executable: str | None,
    *,
    which_fn: Callable[[str], str | None] = shutil.which,
    file_exists_fn: Callable[[Path], bool] | None = None,
) -> str | None:
    """Resolve explicit `CHROMIUM_PATH`, else prefer Playwright's binary over system Chrome."""
    is_file = file_exists_fn or Path.is_file
    env_path = os.environ.get("CHROMIUM_PATH")
    if env_path:
        if not is_file(Path(env_path)):
            raise FileNotFoundError(f"CHROMIUM_PATH does not exist: {env_path}")
        return env_path
    if pw_executable and is_file(Path(pw_executable)):
        # Returning None directs Playwright to launch its own managed Chromium build.
        return None
    for candidate in ("chromium", "chromium-browser", "google-chrome"):
        if found := which_fn(candidate):
            return found
    sys_chromium = Path("/usr/bin/chromium")
    return str(sys_chromium) if is_file(sys_chromium) else None


@contextlib.contextmanager
def _dark_theme(page: Any) -> Iterator[None]:
    """Temporarily enable VitePress `.dark` class, wait for CSS settle, and restore prior state."""
    was_dark = bool(page.evaluate("document.documentElement.classList.contains('dark')"))
    try:
        if not was_dark:
            page.evaluate("document.documentElement.classList.add('dark')")
            page.wait_for_timeout(THEME_SETTLE_MS)
        yield
    finally:
        if not was_dark:
            page.evaluate("document.documentElement.classList.remove('dark')")
            page.wait_for_timeout(THEME_SETTLE_MS)


@contextlib.contextmanager
def _hidden_chrome(page: Any) -> Iterator[None]:
    """Temporarily hide fixed VitePress nav bars so scrolled element captures stay unoccluded."""
    page.evaluate(
        "([sel, vis]) => document.querySelectorAll(sel).forEach((el) => (el.style.visibility = vis))",
        [FIXED_CHROME_SELECTOR, "hidden"],
    )
    try:
        yield
    finally:
        page.evaluate(
            "([sel, vis]) => document.querySelectorAll(sel).forEach((el) => (el.style.visibility = vis))",
            [FIXED_CHROME_SELECTOR, ""],
        )


def _check_button_contrast(
    btn: Any, idx: int, state: ContrastState, route: str, run: _ViewportRun, errors: list[str]
) -> None:
    """Evaluate `button_contrast.js` on `btn` and record non-finite or low contrast ratios."""
    ratio = float(btn.evaluate(run.contrast_js, CONTRAST_OPTS))
    if not math.isfinite(ratio) or ratio < MIN_BTN_CONTRAST:
        errors.append(
            f"[{route}:{run.vp_name.value}] Low {state.value} contrast ({ratio:.2f}:1) on button[{idx}]"
        )


def _check_visible_buttons(
    handles: list[Any], state: ContrastState, route: str, run: _ViewportRun, errors: list[str]
) -> None:
    """Check WCAG 2.1 contrast across visible enabled button handles."""
    for idx, btn in enumerate(handles):
        if btn.is_visible() and btn.is_enabled():
            btn.scroll_into_view_if_needed()
            _check_button_contrast(btn, idx, state, route, run, errors)


def _record_widget_svg_issues(
    widget: Any,
    widget_idx: int,
    context_label: str,
    route: str,
    run: _ViewportRun,
    seen: set[str],
    errors: list[str],
) -> None:
    """Evaluate `widget_svg_audit.js` on `widget` and append unseen diagnostics."""
    for issue in widget.evaluate(run.widget_svg_js, run.widget_svg_opts):
        dedup_key = f"{widget_idx}:{issue}"
        if dedup_key not in seen:
            seen.add(dedup_key)
            errors.append(f"[{route}:{run.vp_name.value}:{context_label}] {issue}")


def _audit_widgets_svg(page: Any, route: str, run: _ViewportRun, errors: list[str]) -> set[str]:
    """Audit all visible `.hw-widget` containers on initial load for overflow and SVG collisions."""
    seen: set[str] = set()
    widgets = page.locator(".hw-widget")
    for w_idx in range(widgets.count()):
        _record_widget_svg_issues(
            widgets.nth(w_idx), w_idx, f"widget[{w_idx}]", route, run, seen, errors
        )
    return seen


def _click_and_audit_buttons(
    page: Any,
    handles: list[Any],
    state: ContrastState,
    route: str,
    run: _ViewportRun,
    errors: list[str],
    *,
    seen_svg_issues: set[str] | None = None,
    check_hover_contrast: bool = True,
) -> None:
    """Click visible enabled buttons, audit post-click widget SVG/overflow, and check hover contrast."""
    widgets = page.locator(".hw-widget")
    for idx, btn in enumerate(handles):
        if not btn.is_visible() or not btn.is_enabled():
            continue
        widget_idx = (
            int(
                btn.evaluate(
                    "el => Array.from(document.querySelectorAll('.hw-widget')).indexOf(el.closest('.hw-widget'))"
                )
            )
            if seen_svg_issues is not None
            else -1
        )
        btn.scroll_into_view_if_needed()
        btn.click()
        if check_hover_contrast and btn.is_visible() and btn.is_enabled():
            btn.hover()
            page.wait_for_timeout(HOVER_SETTLE_MS)
            if btn.is_visible() and btn.is_enabled():
                _check_button_contrast(btn, idx, state, route, run, errors)
        else:
            page.wait_for_timeout(CLICK_SETTLE_MS)
        if seen_svg_issues is not None and widget_idx >= 0:
            _record_widget_svg_issues(
                widgets.nth(widget_idx),
                widget_idx,
                f"widget[{widget_idx}]:btn[{idx}]",
                route,
                run,
                seen_svg_issues,
                errors,
            )


def _audit_widget_buttons(
    page: Any, route: str, run: _ViewportRun, seen_svg_issues: set[str], errors: list[str]
) -> None:
    """Audit widget buttons across idle/hover/dark states on desktop and clicks on mobile."""
    handles = page.locator(".hw-widget .hw-btn").element_handles()
    is_desktop = run.vp_name == ViewportName.DESKTOP
    with _hidden_chrome(page):
        if is_desktop:
            _check_visible_buttons(handles, ContrastState.IDLE, route, run, errors)
            with _dark_theme(page):
                _check_visible_buttons(handles, ContrastState.DARK_IDLE, route, run, errors)
        _click_and_audit_buttons(
            page,
            handles,
            ContrastState.ACTIVE_HOVER,
            route,
            run,
            errors,
            seen_svg_issues=seen_svg_issues,
            check_hover_contrast=is_desktop,
        )

    if not handles or not is_desktop:
        return
    # Reload pristine widget state so dark-mode clicks exercise initial toggles rather than toggling off.
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(NAV_SETTLE_MS)
    dark_handles = page.locator(".hw-widget .hw-btn").element_handles()
    with _hidden_chrome(page), _dark_theme(page):
        _click_and_audit_buttons(page, dark_handles, ContrastState.DARK_ACTIVE_HOVER, route, run, errors)


def _capture_container_shots(page: Any, out_dir: Path, suffix: str) -> None:
    """Capture visible Mermaid SVG and Vue widget PNGs into `out_dir` with filename `suffix`."""
    for prefix, selector in (("mermaid", ".mermaid-book-figure"), ("widget", ".hw-widget")):
        locator = page.locator(selector)
        for idx in range(locator.count()):
            item = locator.nth(idx)
            if item.is_visible():
                item.screenshot(path=str(out_dir / f"{prefix}_{idx}{suffix}.png"))


def _capture_route_screenshots(
    page: Any, route: str, shot_root: Path, vp_name: ViewportName
) -> None:
    """Save visible Mermaid/widget (light + dark on desktop) and MathJax PNG snapshots."""
    slug = route.strip("/").replace("/", "__") or "index"
    out_dir = shot_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = "" if vp_name == ViewportName.DESKTOP else f"_{vp_name.value}"
    with _hidden_chrome(page):
        _capture_container_shots(page, out_dir, suffix)
        if vp_name != ViewportName.DESKTOP:
            return
        with _dark_theme(page):
            _capture_container_shots(page, out_dir, "_dark")
        if page.locator(".vp-doc mjx-container").count() > 0:
            inline_p = page.locator(".vp-doc p:has(mjx-container:not([display='true']))")
            math_target = (
                inline_p.first if inline_p.count() > 0 else page.locator(".vp-doc mjx-container").first
            )
            if math_target.count() > 0 and math_target.is_visible():
                math_target.scroll_into_view_if_needed()
                page.wait_for_timeout(MATH_SCROLL_SETTLE_MS)
                page.screenshot(path=str(out_dir / "prose_math_desktop.png"))
            disp_math = page.locator(".vp-doc mjx-container[display='true']")
            if disp_math.count() > 0 and disp_math.first.is_visible():
                disp_math.first.scroll_into_view_if_needed()
                page.wait_for_timeout(MATH_SCROLL_SETTLE_MS)
                page.screenshot(path=str(out_dir / "display_math_desktop.png"))


def _drain_page_errors(
    page_errs: list[str], route: str, vp_name: ViewportName, errors: list[str]
) -> None:
    """Flush accumulated browser runtime/network errors into `errors` and clear `page_errs`."""
    for msg in page_errs:
        errors.append(f"[{route}:{vp_name.value}] {msg}")
    page_errs.clear()


def _audit_route(
    page: Any, page_errs: list[str], route: str, run: _ViewportRun, errors: list[str]
) -> None:
    """Audit one route inside an active viewport page for errors, layout, math, and widget states."""
    page_errs.clear()
    page.mouse.move(0, 0)
    norm_route = "/" + route.lstrip("/")
    page.goto(f"http://127.0.0.1:{run.port}{run.base_prefix}{norm_route}", wait_until="networkidle")
    page.wait_for_timeout(NAV_SETTLE_MS)
    _drain_page_errors(page_errs, route, run.vp_name, errors)
    if run.screenshot_dir is not None:
        _capture_route_screenshots(page, route, run.screenshot_dir, run.vp_name)
        _drain_page_errors(page_errs, route, run.vp_name, errors)
    for issue in page.evaluate(run.layout_js, run.layout_opts):
        errors.append(f"[{route}:{run.vp_name.value}] {issue}")
    for issue in page.evaluate(run.math_js, run.math_opts):
        errors.append(f"[{route}:{run.vp_name.value}] {issue}")
    seen_svg = _audit_widgets_svg(page, route, run, errors)
    _audit_widget_buttons(page, route, run, seen_svg, errors)
    _drain_page_errors(page_errs, route, run.vp_name, errors)
    for issue in page.evaluate(run.layout_js, run.layout_opts):
        errors.append(f"[{route}:{run.vp_name.value}:post-click] {issue}")
    for issue in page.evaluate(run.math_js, run.math_opts):
        errors.append(f"[{route}:{run.vp_name.value}:post-click] {issue}")


def _build_viewport_run(
    port: int, base_prefix: str, screenshot_dir: Path | None, vp_name: ViewportName
) -> _ViewportRun:
    """Construct immutable probe script and threshold configuration for `vp_name`."""
    return _ViewportRun(
        port=port,
        base_prefix=base_prefix,
        screenshot_dir=screenshot_dir,
        vp_name=vp_name,
        layout_js=load_probe_script("layout_audit"),
        math_js=load_probe_script("math_audit"),
        contrast_js=load_probe_script("button_contrast"),
        widget_svg_js=load_probe_script("widget_svg_audit"),
        layout_opts={
            "minDesktopScale": MIN_MERMAID_SCALE,
            "minMobileScale": MIN_MERMAID_SCALE_MOBILE,
            "desktopMinWidth": DESKTOP_MIN_WIDTH,
            "overflowTolPx": OVERFLOW_TOLERANCE_PX,
            "snippetChars": SNIPPET_PREVIEW_CHARS,
        },
        math_opts={
            "desktopMinWidth": DESKTOP_MIN_WIDTH,
            "overflowTolPx": OVERFLOW_TOLERANCE_PX,
            "clipTolPx": CLIP_TOLERANCE_PX,
        },
        widget_svg_opts={
            "overflowTolPx": OVERFLOW_TOLERANCE_PX,
            "clipTolPx": SVG_TEXT_CLIP_TOLERANCE_PX,
            "overlapTolPx": SVG_TEXT_OVERLAP_TOLERANCE_PX,
            "snippetChars": SNIPPET_PREVIEW_CHARS,
        },
    )


def _audit_viewport(
    browser: Any,
    viewport: Viewport,
    port: int,
    base_prefix: str,
    cfg: AuditConfig,
    errors: list[str],
) -> None:
    """Open one viewport page and audit every route sequentially."""
    run = _build_viewport_run(port, base_prefix, cfg.screenshot_dir, viewport.name)
    page = browser.new_page(viewport={"width": viewport.width, "height": viewport.height})
    try:
        page_errs: list[str] = []
        page.on("pageerror", lambda exc, pe=page_errs: pe.append(f"JS exception: {exc}"))
        page.on(
            "console",
            lambda msg, pe=page_errs: pe.append(f"console.error: {msg.text}")
            if msg.type == "error"
            else None,
        )
        page.on(
            "response",
            lambda resp, pe=page_errs: pe.append(f"HTTP {resp.status}: {resp.url}")
            if resp.status >= HTTP_ERROR_STATUS
            else None,
        )
        for route in cfg.routes:
            _audit_route(page, page_errs, route, run, errors)
    finally:
        page.close()


def audit_pages(
    dist_dir: Path,
    base_path: str,
    routes: Sequence[str],
    screenshot_dir: Path | None = None,
    *,
    config: AuditConfig | None = None,
) -> list[str]:
    """Run headless Chromium visual checks across `routes` and return diagnostic errors."""
    cfg = config or AuditConfig(
        dist_dir=dist_dir,
        base_path=base_path,
        routes=routes,
        screenshot_dir=screenshot_dir,
    )
    if not cfg.routes:
        return ["No routes provided for visual verification"]
    if not cfg.dist_dir.is_dir():
        return [
            f"Built dist directory missing: '{cfg.dist_dir}' (run 'npm --prefix book run build' first)"
        ]
    try:
        # code-gate: allow-local-import (optional Playwright dependency checked gracefully at runtime)
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [
            "Missing required dependency 'playwright'; invoke via 'uv run --with playwright python3 scripts/check_visuals.py'"
        ]

    errors: list[str] = []
    httpd, port = start_dist_server(cfg.dist_dir, cfg.base_path)
    base_prefix = normalize_base(cfg.base_path)
    try:
        with sync_playwright() as pw:
            exe_path = resolve_chromium_executable(pw.chromium.executable_path or None)
            browser = (
                pw.chromium.launch(headless=True, executable_path=exe_path)
                if exe_path
                else pw.chromium.launch(headless=True)
            )
            try:
                for viewport in cfg.viewports:
                    _audit_viewport(browser, viewport, port, base_prefix, cfg, errors)
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
    return errors
