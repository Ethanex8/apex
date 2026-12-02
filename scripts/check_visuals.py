#!/usr/bin/env python3
"""Headless Chromium visual, layout, Mermaid SVG, math, and WCAG contrast gate.

Purpose:
  Serve the built VitePress site (`book/.vitepress/dist`) under its configured
  base path and verify rendered pages in headless Chromium across desktop
  (`1280x900`) and mobile (`390x844`) viewports:
    - Zero JS `pageerror`, `console.error`, HTTP `>= 400`, or `.mermaid-error`.
    - Zero card/article horizontal overflow (`scrollWidth <= clientWidth + 2`)
      and valid same-page `#` hash anchors.
    - Legible Mermaid scale (`renderedWidth / viewBoxWidth >= 0.48` desktop,
      `>= 0.52` mobile), non-collapsed visible SVGs, and zero clipped
      `<foreignObject>` SVG text labels.
    - MathJax inline baseline/overflow compliance and unclipped display math.
    - Interactive `.hw-widget` button click stability and per-state widget
      overflow + SVG `<text>` clipping/overlap checks across initial and
      clicked states (desktop + mobile), plus `>= 3.5:1` WCAG 2.1 light/dark
      idle and active/hover button contrast on desktop.

Usage:
  uv run --with playwright python3 scripts/check_visuals.py
  uv run --with playwright python3 scripts/check_visuals.py --screenshot-dir .cache/visual-audit /brain/01_isa_and_binary_arithmetic

Outputs:
  Writes optional PNG snapshots to `--screenshot-dir`; exits 0 on pass or 1 with
  per-route visual violation diagnostics on failure.
"""

from __future__ import annotations

import argparse
import contextlib
import http.server
import math
import os
import shutil
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import Any, NamedTuple
from urllib.parse import unquote

from _common import ROOT_DIR, discover_chapter_files, print_error_list


class Viewport(NamedTuple):
    """Named browser viewport geometry audited on every route."""

    name: str
    width: int
    height: int


@dataclass(frozen=True)
class AuditContext:
    """Immutable per-run static server, screenshot, and JS threshold configuration."""

    port: int
    base_prefix: str
    screenshot_dir: Path | None
    layout_opts: dict[str, float]
    math_opts: dict[str, float]
    widget_svg_opts: dict[str, float]


DEFAULT_DIST = ROOT_DIR / "book" / ".vitepress" / "dist"
DEFAULT_BASE = "/apex/"
DESKTOP_VIEWPORT = "desktop"
MOBILE_VIEWPORT = "mobile"
VIEWPORTS: tuple[Viewport, ...] = (Viewport(DESKTOP_VIEWPORT, 1280, 900), Viewport(MOBILE_VIEWPORT, 390, 844))
DESKTOP_MIN_WIDTH = 900
MIN_MERMAID_SCALE = 0.48
MIN_MERMAID_SCALE_MOBILE = 0.52
MIN_BTN_CONTRAST = 3.5
OVERFLOW_TOLERANCE_PX = 2
CLIP_TOLERANCE_PX = 1
SVG_TEXT_CLIP_TOLERANCE_PX = 2
# Require >4px overlap on both axes so compact SVG font ascent/descent line-boxes inside gate symbols do not false-positive.
SVG_TEXT_OVERLAP_TOLERANCE_PX = 4
SNIPPET_PREVIEW_CHARS = 24
HTTP_ERROR_STATUS = HTTPStatus.BAD_REQUEST
FIXED_CHROME_SELECTOR = ".VPNav, .VPLocalNav, .book-progress-track"
# VitePress root canvases (`--vp-c-bg` light `#ffffff` / dark `#1b1b1f`) used when computed container layers remain transparent.
LIGHT_ROOT_BG_RGBA = [255, 255, 255, 1]
DARK_ROOT_BG_RGBA = [27, 27, 31, 1]
CONTRAST_OPTS: dict[str, list[int]] = {"lightRootBg": LIGHT_ROOT_BG_RGBA, "darkRootBg": DARK_ROOT_BG_RGBA}
# VitePress `.hw-btn` CSS color/background transitions run for 0.15s (`custom.css`); wait slightly longer for settle.
THEME_SETTLE_MS = 160
HOVER_SETTLE_MS = 200
CLICK_SETTLE_MS = 40
MATH_SCROLL_SETTLE_MS = 120
# Wait past Playwright networkidle for MathJax SVG typesetting and VitePress client hydration.
NAV_SETTLE_MS = 450

# Shared JS visibility predicate: skip SVGs hidden via closed `<details>` or CSS `display`/`visibility`,
# but never silently skip visible SVGs that collapsed to `0x0`.
_SVG_HIDDEN_EXPR = (
    "Boolean(svg.closest('details:not([open])')) || "
    "(typeof svg.checkVisibility === 'function' && !svg.checkVisibility({ visibilityProperty: true }))"
)

# Evaluated per route+viewport to detect container overflow, tiny/collapsed Mermaid SVGs, clipped labels, and broken `#` anchors.
LAYOUT_AUDIT_JS = f"""(opts) => {{
  const {{ minDesktopScale, minMobileScale, desktopMinWidth, overflowTolPx, snippetChars }} = opts;
  const issues = [];
  const docOverflow = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  if (docOverflow > overflowTolPx) issues.push(`Document horizontal overflow by ${{docOverflow}}px`);

  document.querySelectorAll('.hw-widget, .mermaid-book-figure').forEach((el, idx) => {{
    const diff = el.scrollWidth - el.clientWidth;
    if (diff > overflowTolPx) issues.push(`Container[${{idx}}] (${{el.className}}) overflows by ${{diff}}px`);
  }});

  document.querySelectorAll('.mermaid-error').forEach((el, idx) => {{
    issues.push(`Mermaid render error[${{idx}}]: ${{el.textContent?.trim()}}`);
  }});

  document.querySelectorAll('.mermaid-book-figure svg').forEach((svg, idx) => {{
    if ({_SVG_HIDDEN_EXPR}) return;
    const rect = svg.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) {{
      issues.push(`Mermaid[${{idx}}] collapsed to ${{rect.width.toFixed(0)}}x${{rect.height.toFixed(0)}}px`);
      return;
    }}
    const vb = (svg.getAttribute('viewBox') || '').trim().split(/[\\s,]+/).map(Number);
    if (vb.length === 4 && Number.isFinite(vb[2]) && vb[2] > 0) {{
      const minScale = window.innerWidth >= desktopMinWidth ? minDesktopScale : minMobileScale;
      const scale = rect.width / vb[2];
      if (scale < minScale) {{
        issues.push(`Mermaid[${{idx}}] scaled down to ${{(scale * 100).toFixed(0)}}% (< ${{(minScale * 100).toFixed(0)}}%)`);
      }}
    }}
    svg.querySelectorAll('foreignObject').forEach((fo, fIdx) => {{
      const fr = fo.getBoundingClientRect();
      if (fr.width <= 0 || fr.height <= 0) {{
        const preview = (fo.textContent || '').trim().slice(0, snippetChars);
        const hidden = typeof fo.checkVisibility === 'function' && !fo.checkVisibility({{ visibilityProperty: true }});
        if (preview && !hidden) {{
          issues.push(`Mermaid[${{idx}}] label[${{fIdx}}] ('${{preview}}') collapsed to 0x0px`);
        }}
        return;
      }}
      fo.querySelectorAll('div, p, span').forEach((node) => {{
        const nr = node.getBoundingClientRect();
        if (nr.width <= 0 || nr.height <= 0) return;
        const clippedBox =
          nr.left < fr.left - overflowTolPx ||
          nr.top < fr.top - overflowTolPx ||
          nr.right > fr.right + overflowTolPx ||
          nr.bottom > fr.bottom + overflowTolPx;
        const clippedScroll =
          (node.clientWidth > 0 && node.scrollWidth > node.clientWidth + overflowTolPx) ||
          (node.clientHeight > 0 && node.scrollHeight > node.clientHeight + overflowTolPx);
        if (clippedBox || clippedScroll) {{
          const preview = node.textContent?.trim().slice(0, snippetChars) ?? '';
          issues.push(`Mermaid[${{idx}}] label[${{fIdx}}] ('${{preview}}') clips foreignObject box`);
        }}
      }});
    }});
  }});

  const normPath = (p) => p.replace(/\\/index\\.html$/, '/').replace(/\\/+$/, '') || '/';
  const curPath = normPath(window.location.pathname);
  document.querySelectorAll('a[href*="#"]').forEach((a) => {{
    // Use `getAttribute('href')` rather than `a.href` so `<svg><a>` (`SVGAnimatedString`) is also validated.
    const rawHref = a.getAttribute('href') ?? '';
    try {{
      const u = new URL(rawHref, window.location.href);
      if (u.origin === window.location.origin && normPath(u.pathname) === curPath && u.hash.length > 1) {{
        const id = decodeURIComponent(u.hash.slice(1));
        if (!document.getElementById(id)) issues.push(`Broken hash anchor '${{u.hash}}'`);
      }}
    }} catch (err) {{
      issues.push(`Malformed hash anchor link '${{rawHref}}': ${{String(err)}}`);
    }}
  }});
  return issues;
}}"""

# Audited on every route+viewport to catch inline math baseline shifts, per-span scrollbars, and clipped display equations.
MATH_AUDIT_JS = """(opts) => {
  const { desktopMinWidth, overflowTolPx, clipTolPx } = opts;
  const issues = [];
  const isDesktop = window.innerWidth >= desktopMinWidth;
  const badInline = [];
  document.querySelectorAll('mjx-container:not([display="true"])').forEach((el, idx) => {
    const cs = getComputedStyle(el);
    if (cs.display !== 'inline' || cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
      badInline.push(`[${idx}]: display='${cs.display}', overflow='${cs.overflowX}/${cs.overflowY}'`);
    }
  });
  if (badInline.length > 0) {
    issues.push(`Inline math breaks baseline/overflow (${badInline.length} spans, first ${badInline[0]})`);
  }

  const badDispClip = [];
  const badDispClipX = [];
  const badDispWide = [];
  document.querySelectorAll('mjx-container[display="true"]').forEach((el, idx) => {
    const cs = getComputedStyle(el);
    if ((cs.overflowY === 'hidden' || cs.overflowY === 'clip') && el.scrollHeight > el.clientHeight + clipTolPx) {
      badDispClip.push(`[${idx}] (${el.scrollHeight}px > ${el.clientHeight}px)`);
    }
    if ((cs.overflowX === 'hidden' || cs.overflowX === 'clip') && el.scrollWidth > el.clientWidth + clipTolPx) {
      badDispClipX.push(`[${idx}] (${el.scrollWidth}px > ${el.clientWidth}px)`);
    }
    if (isDesktop && el.scrollWidth > el.clientWidth + overflowTolPx) {
      badDispWide.push(`[${idx}] (${el.scrollWidth}px > ${el.clientWidth}px)`);
    }
  });
  if (badDispClip.length > 0) {
    issues.push(`Display math clips vertically (${badDispClip.length} blocks, first ${badDispClip[0]})`);
  }
  if (badDispClipX.length > 0) {
    issues.push(`Display math clips horizontally (${badDispClipX.length} blocks, first ${badDispClipX[0]})`);
  }
  if (badDispWide.length > 0) {
    issues.push(`Display math overflows desktop column (${badDispWide.length} blocks, first ${badDispWide[0]})`);
  }
  return issues;
}"""

# Computes effective composite background and WCAG 2.1 contrast ratio for a visible button element,
# applying bottom-up Porter-Duff source-over compositing for CSS group `opacity` across ancestors.
BUTTON_CONTRAST_JS = """(btn, opts) => {
  const INVALID = [Number.NaN, Number.NaN, Number.NaN, Number.NaN];
  const parseRgba = (s) => {
    if (s === 'transparent') return [0, 0, 0, 0];
    const m = s.match(/rgba?\\(([^)]+)\\)/);
    if (!m) return INVALID.slice();
    const tokens = m[1].trim().split(/[\\s,/]+/).filter(Boolean);
    if (tokens.length < 3 || tokens.length > 4) return INVALID.slice();
    // CSS Color 4 allows percentage channels (0-100% -> 0-255 for RGB, 0-1 for alpha).
    const parts = tokens.map((v, i) =>
      v.endsWith('%') ? Number.parseFloat(v) * (i < 3 ? 2.55 : 0.01) : Number.parseFloat(v)
    );
    if (parts.some((v) => !Number.isFinite(v))) return INVALID.slice();
    return [parts[0], parts[1], parts[2], parts.length === 4 ? parts[3] : 1];
  };
  const parseOpacity = (s) => {
    const op = Number.parseFloat(s);
    return Number.isFinite(op) && op >= 0 && op <= 1 ? op : Number.NaN;
  };
  const scaleAlpha = (c, op) => [c[0], c[1], c[2], c[3] * op];
  // Porter-Duff source-over alpha compositing (`fg` over `bg`); returns transparent when combined alpha is 0.
  const blend = (fg, bg) => {
    const a = fg[3] + bg[3] * (1 - fg[3]);
    if (a <= 0) return [0, 0, 0, 0];
    return [
      (fg[0] * fg[3] + bg[0] * bg[3] * (1 - fg[3])) / a,
      (fg[1] * fg[3] + bg[1] * bg[3] * (1 - fg[3])) / a,
      (fg[2] * fg[3] + bg[2] * bg[3] * (1 - fg[3])) / a,
      a,
    ];
  };
  const btnStyle = getComputedStyle(btn);
  const btnBg = parseRgba(btnStyle.backgroundColor);
  const btnOp = parseOpacity(btnStyle.opacity);
  let bg = scaleAlpha(btnBg, btnOp);
  let fg = scaleAlpha(blend(parseRgba(btnStyle.color), btnBg), btnOp);
  for (let cur = btn.parentElement; cur; cur = cur.parentElement) {
    const cs = getComputedStyle(cur);
    const ancBg = parseRgba(cs.backgroundColor);
    const ancOp = parseOpacity(cs.opacity);
    bg = scaleAlpha(blend(bg, ancBg), ancOp);
    fg = scaleAlpha(blend(fg, ancBg), ancOp);
  }
  const rootBg = document.documentElement.classList.contains('dark') ? opts.darkRootBg : opts.lightRootBg;
  const effBg = blend(bg, rootBg);
  const effFg = blend(fg, rootBg);
  // WCAG 2.1 sRGB linearization (threshold 0.04045) and relative luminance coefficients.
  const lum = (rgb) => {
    const ch = rgb.slice(0, 3).map((v) => {
      const s = v / 255;
      return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  };
  const l1 = lum(effFg);
  const l2 = lum(effBg);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}"""

# Audited on every `.hw-widget` (initial load + after every interactive `.hw-btn` click) for overflow and SVG text collisions.
WIDGET_SVG_AUDIT_JS = f"""(widget, opts) => {{
  const {{ overflowTolPx, clipTolPx, overlapTolPx, snippetChars }} = opts;
  const issues = [];
  const diff = widget.scrollWidth - widget.clientWidth;
  if (diff > overflowTolPx) issues.push(`Widget overflows horizontally by ${{diff}}px`);

  widget.querySelectorAll('svg').forEach((svg, sIdx) => {{
    if ({_SVG_HIDDEN_EXPR}) return;
    const sr = svg.getBoundingClientRect();
    if (sr.width <= 0 || sr.height <= 0) {{
      issues.push(`SVG[${{sIdx}}] collapsed to ${{sr.width.toFixed(0)}}x${{sr.height.toFixed(0)}}px`);
      return;
    }}
    const boxes = [];
    svg.querySelectorAll('text').forEach((node) => {{
      const txt = (node.textContent || '').trim();
      if (!txt) return;
      // Check CSS visibility and ancestor group opacity (`<g opacity="0">`) before measuring bounds.
      if (
        typeof node.checkVisibility === 'function' &&
        !node.checkVisibility({{ opacityProperty: true, visibilityProperty: true }})
      ) {{
        return;
      }}
      const cs = getComputedStyle(node);
      if (cs.display === 'none' || cs.visibility === 'hidden' || Number.parseFloat(cs.opacity) === 0) return;
      const r = node.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) return;
      const preview = txt.slice(0, snippetChars);
      if (
        r.left < sr.left - clipTolPx ||
        r.top < sr.top - clipTolPx ||
        r.right > sr.right + clipTolPx ||
        r.bottom > sr.bottom + clipTolPx
      ) {{
        issues.push(`SVG[${{sIdx}}] text ('${{preview}}') clips SVG bounds`);
      }}
      boxes.push({{ preview, r }});
    }});
    for (let i = 0; i < boxes.length; i += 1) {{
      for (let j = i + 1; j < boxes.length; j += 1) {{
        const a = boxes[i].r;
        const b = boxes[j].r;
        const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (ox > overlapTolPx && oy > overlapTolPx) {{
          issues.push(`SVG[${{sIdx}}] text ('${{boxes[i].preview}}') overlaps ('${{boxes[j].preview}}')`);
        }}
      }}
    }}
  }});
  return issues;
}}"""


def discover_routes(root_dir: Path) -> list[str]:
    """Return built VitePress routes for home, vision, and published chapters."""
    routes = ["/", "/vision"]
    if not (root_dir / "systems").is_dir():
        return routes
    for chap in discover_chapter_files(root_dir):
        routes.append(f"/{chap.parent.parent.name}/{chap.stem}")
    return routes


def normalize_base(base_path: str) -> str:
    """Normalize VitePress `--base` prefix to `'/subpath'` or `''` for root."""
    clean = "/" + base_path.strip("/") if base_path.strip("/") else ""
    return clean


class DistHandler(http.server.SimpleHTTPRequestHandler):
    """Static HTTP handler matching VitePress cleanUrls, base prefix, and path-escape guards."""

    dist_root: Path = DEFAULT_DIST.resolve()
    base_prefix: str = ""

    def do_GET(self) -> None:  # noqa: N802 — BaseHTTPRequestHandler dispatch requires exact method name
        """Return 204 for missing favicon requests to avoid false console noise."""
        clean = self.path.split("?", 1)[0].split("#", 1)[0]
        if clean == "/favicon.ico":
            self.send_response(HTTPStatus.NO_CONTENT)
            self.end_headers()
            return
        super().do_GET()

    def translate_path(self, path: str) -> str:
        """Strip configured base prefix and resolve cleanUrls safely inside `dist_root`."""
        root = self.dist_root.resolve()
        clean = unquote(path.split("?", 1)[0].split("#", 1)[0])
        if self.base_prefix:
            if not (clean == self.base_prefix or clean.startswith(self.base_prefix + "/")):
                # Return a deliberately nonexistent path under dist_root so SimpleHTTPRequestHandler serves a 404.
                return str(root / "__invalid_base__")
            clean = clean[len(self.base_prefix) :] or "/"
        rel = clean.lstrip("/")
        candidate = (root / rel).resolve()
        if not candidate.is_relative_to(root):
            # Return a deliberately nonexistent path under dist_root rather than serving parent-directory files.
            return str(root / "__invalid_escape__")
        if candidate.is_file():
            return str(candidate)
        if candidate.is_dir():
            idx_file = (candidate / "index.html").resolve()
            if idx_file.is_file() and idx_file.is_relative_to(root):
                return str(idx_file)
        trimmed = rel.rstrip("/")
        if trimmed:
            html_file = (root / f"{trimmed}.html").resolve()
            if html_file.is_file() and html_file.is_relative_to(root):
                return str(html_file)
        if candidate.is_dir():
            return str(root / "__missing_index__")
        return str(candidate)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 — stdlib BaseHTTPRequestHandler signature
        """Suppress HTTP request logs during automated test runs."""
        return


def _make_handler(dist_dir: Path, base_prefix: str) -> type[http.server.SimpleHTTPRequestHandler]:
    """Bind `dist_dir` and `base_prefix` onto a fresh top-level `DistHandler` subclass."""
    return type("BoundDistHandler", (DistHandler,), {"dist_root": dist_dir.resolve(), "base_prefix": base_prefix})


def start_dist_server(dist_dir: Path, base_path: str) -> tuple[http.server.ThreadingHTTPServer, int]:
    """Start background static HTTP server for `dist_dir` and return `(server, port)`."""
    handler_cls = _make_handler(dist_dir, normalize_base(base_path))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, int(httpd.server_address[1])


def resolve_chromium_executable(pw_executable: str | None) -> str | None:
    """Resolve explicit `CHROMIUM_PATH` (failing fast if missing), else prefer Playwright's binary over system Chrome."""
    env_path = os.environ.get("CHROMIUM_PATH")
    if env_path:
        if not Path(env_path).is_file():
            raise FileNotFoundError(f"CHROMIUM_PATH does not exist: {env_path}")
        return env_path
    if pw_executable and Path(pw_executable).is_file():
        # Passing None tells Playwright to launch its own managed Chromium build.
        return None
    for candidate in ("chromium", "chromium-browser", "google-chrome"):
        if found := shutil.which(candidate):
            return found
    sys_chromium = Path("/usr/bin/chromium")
    return str(sys_chromium) if sys_chromium.is_file() else None


def _check_button_contrast(
    btn: Any, idx: int, label: str, route: str, vp_name: str, errors: list[str]
) -> None:
    """Evaluate `BUTTON_CONTRAST_JS` on `btn` and record non-finite or below-threshold contrast ratios."""
    ratio = float(btn.evaluate(BUTTON_CONTRAST_JS, CONTRAST_OPTS))
    if not math.isfinite(ratio) or ratio < MIN_BTN_CONTRAST:
        errors.append(f"[{route}:{vp_name}] Low {label} contrast ({ratio:.2f}:1) on button[{idx}]")


@contextlib.contextmanager
def _dark_theme(page: Any) -> Iterator[None]:
    """Temporarily enable VitePress `.dark` class, wait past `THEME_SETTLE_MS`, and restore prior theme state."""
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
    """Temporarily hide fixed VitePress nav bars so scrolled element captures are never occluded."""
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


def _check_visible_buttons(
    handles: list[Any], label: str, route: str, vp_name: str, errors: list[str]
) -> None:
    """Check WCAG 2.1 contrast across visible enabled button handles."""
    for idx, btn in enumerate(handles):
        if btn.is_visible() and btn.is_enabled():
            btn.scroll_into_view_if_needed()
            _check_button_contrast(btn, idx, label, route, vp_name, errors)


def _record_widget_svg_issues(
    widget: Any,
    widget_idx: int,
    context_label: str,
    widget_svg_opts: dict[str, float],
    route: str,
    vp_name: str,
    seen: set[str],
    errors: list[str],
) -> None:
    """Evaluate `WIDGET_SVG_AUDIT_JS` on `widget` and append unseen diagnostics."""
    for issue in widget.evaluate(WIDGET_SVG_AUDIT_JS, widget_svg_opts):
        dedup_key = f"{widget_idx}:{issue}"
        if dedup_key not in seen:
            seen.add(dedup_key)
            errors.append(f"[{route}:{vp_name}:{context_label}] {issue}")


def _audit_widgets_svg(
    page: Any, widget_svg_opts: dict[str, float], route: str, vp_name: str, errors: list[str]
) -> set[str]:
    """Audit all visible `.hw-widget` containers on initial load for overflow and SVG text collisions."""
    seen: set[str] = set()
    widgets = page.locator(".hw-widget")
    for w_idx in range(widgets.count()):
        _record_widget_svg_issues(
            widgets.nth(w_idx), w_idx, f"widget[{w_idx}]", widget_svg_opts, route, vp_name, seen, errors
        )
    return seen


def _click_and_audit_buttons(
    page: Any,
    handles: list[Any],
    label: str,
    route: str,
    vp_name: str,
    errors: list[str],
    *,
    widget_svg_opts: dict[str, float] | None = None,
    seen_svg_issues: set[str] | None = None,
    check_hover_contrast: bool = True,
) -> None:
    """Click each visible enabled button, audit post-click widget SVG/overflow, and optionally check hover contrast."""
    widgets = page.locator(".hw-widget")
    audit_svg = widget_svg_opts is not None and seen_svg_issues is not None
    for idx, btn in enumerate(handles):
        if not btn.is_visible() or not btn.is_enabled():
            continue
        widget_idx = (
            int(
                btn.evaluate(
                    "el => Array.from(document.querySelectorAll('.hw-widget')).indexOf(el.closest('.hw-widget'))"
                )
            )
            if audit_svg
            else -1
        )
        btn.scroll_into_view_if_needed()
        btn.click()
        if check_hover_contrast and btn.is_visible() and btn.is_enabled():
            btn.hover()
            # Wait past `.hw-btn`'s 0.15s CSS color/background transition before sampling final styles.
            page.wait_for_timeout(HOVER_SETTLE_MS)
            if btn.is_visible() and btn.is_enabled():
                _check_button_contrast(btn, idx, label, route, vp_name, errors)
        else:
            # Allow Vue/DOM reactivity updates from the click to flush before post-click SVG inspection.
            page.wait_for_timeout(CLICK_SETTLE_MS)
        if audit_svg and widget_svg_opts is not None and seen_svg_issues is not None and widget_idx >= 0:
            _record_widget_svg_issues(
                widgets.nth(widget_idx),
                widget_idx,
                f"widget[{widget_idx}]:btn[{idx}]",
                widget_svg_opts,
                route,
                vp_name,
                seen_svg_issues,
                errors,
            )


def _audit_widget_buttons(
    page: Any,
    widget_svg_opts: dict[str, float],
    route: str,
    vp_name: str,
    seen_svg_issues: set[str],
    errors: list[str],
) -> None:
    """Audit widget buttons: light/dark idle + hover clicks on desktop, and clicked SVG/overflow states on mobile."""
    # Capture concrete ElementHandles up front so dynamic enable/disable state changes never shift indices.
    handles = page.locator(".hw-widget .hw-btn").element_handles()
    is_desktop = vp_name == DESKTOP_VIEWPORT
    with _hidden_chrome(page):
        if is_desktop:
            _check_visible_buttons(handles, "idle", route, vp_name, errors)
            with _dark_theme(page):
                _check_visible_buttons(handles, "dark-idle", route, vp_name, errors)

        _click_and_audit_buttons(
            page,
            handles,
            "active/hover",
            route,
            vp_name,
            errors,
            widget_svg_opts=widget_svg_opts,
            seen_svg_issues=seen_svg_issues,
            check_hover_contrast=is_desktop,
        )

    if not handles or not is_desktop:
        # Mobile viewports lack hover pointer states; dark hover contrast is already verified on desktop.
        return
    # Reload pristine widget state once so dark-mode clicks exercise initial toggles rather than toggling them off.
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(NAV_SETTLE_MS)
    dark_handles = page.locator(".hw-widget .hw-btn").element_handles()
    with _hidden_chrome(page), _dark_theme(page):
        _click_and_audit_buttons(page, dark_handles, "dark-active/hover", route, vp_name, errors)


def _capture_container_shots(page: Any, out_dir: Path, suffix: str) -> None:
    """Capture visible Mermaid SVG and Vue widget PNGs into `out_dir` with filename `suffix`."""
    mermaids = page.locator(".mermaid-book-figure")
    for idx in range(mermaids.count()):
        item = mermaids.nth(idx)
        if item.is_visible():
            item.screenshot(path=str(out_dir / f"mermaid_{idx}{suffix}.png"))
    widgets = page.locator(".hw-widget")
    for idx in range(widgets.count()):
        item = widgets.nth(idx)
        if item.is_visible():
            item.screenshot(path=str(out_dir / f"widget_{idx}{suffix}.png"))


def _capture_route_screenshots(page: Any, route: str, shot_root: Path, vp_name: str = DESKTOP_VIEWPORT) -> None:
    """Save visible Mermaid/widget (light + dark on desktop) and MathJax PNG snapshots."""
    slug = route.strip("/").replace("/", "__") or "index"
    out_dir = shot_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = "" if vp_name == DESKTOP_VIEWPORT else f"_{vp_name}"
    with _hidden_chrome(page):
        _capture_container_shots(page, out_dir, suffix)
        if vp_name == DESKTOP_VIEWPORT:
            with _dark_theme(page):
                _capture_container_shots(page, out_dir, "_dark")
            if page.locator(".vp-doc mjx-container").count() > 0:
                inline_p = page.locator(".vp-doc p:has(mjx-container:not([display='true']))")
                math_target = inline_p.first if inline_p.count() > 0 else page.locator(".vp-doc mjx-container").first
                if math_target.count() > 0 and math_target.is_visible():
                    math_target.scroll_into_view_if_needed()
                    page.wait_for_timeout(MATH_SCROLL_SETTLE_MS)
                    page.screenshot(path=str(out_dir / "prose_math_desktop.png"))
                disp_math = page.locator(".vp-doc mjx-container[display='true']")
                if disp_math.count() > 0 and disp_math.first.is_visible():
                    disp_math.first.scroll_into_view_if_needed()
                    page.wait_for_timeout(MATH_SCROLL_SETTLE_MS)
                    page.screenshot(path=str(out_dir / "display_math_desktop.png"))


def _drain_page_errors(page_errs: list[str], route: str, vp_name: str, errors: list[str]) -> None:
    """Flush accumulated browser runtime/network errors into `errors` and clear `page_errs`."""
    for msg in page_errs:
        errors.append(f"[{route}:{vp_name}] {msg}")
    page_errs.clear()


def _audit_route(
    page: Any,
    page_errs: list[str],
    ctx: AuditContext,
    route: str,
    vp_name: str,
    errors: list[str],
) -> None:
    """Audit one route inside an active viewport page for errors, layout, math, and widget states."""
    page_errs.clear()
    # Reset virtual mouse pointer so a hover from the previous route cannot leak `:hover` into screenshots or idle checks.
    page.mouse.move(0, 0)
    norm_route = "/" + route.lstrip("/")
    page.goto(f"http://127.0.0.1:{ctx.port}{ctx.base_prefix}{norm_route}", wait_until="networkidle")
    page.wait_for_timeout(NAV_SETTLE_MS)
    _drain_page_errors(page_errs, route, vp_name, errors)
    if ctx.screenshot_dir is not None:
        _capture_route_screenshots(page, route, ctx.screenshot_dir, vp_name)
        _drain_page_errors(page_errs, route, vp_name, errors)
    for issue in page.evaluate(LAYOUT_AUDIT_JS, ctx.layout_opts):
        errors.append(f"[{route}:{vp_name}] {issue}")
    for issue in page.evaluate(MATH_AUDIT_JS, ctx.math_opts):
        errors.append(f"[{route}:{vp_name}] {issue}")
    seen_svg_issues = _audit_widgets_svg(page, ctx.widget_svg_opts, route, vp_name, errors)
    _audit_widget_buttons(page, ctx.widget_svg_opts, route, vp_name, seen_svg_issues, errors)
    _drain_page_errors(page_errs, route, vp_name, errors)
    for issue in page.evaluate(LAYOUT_AUDIT_JS, ctx.layout_opts):
        errors.append(f"[{route}:{vp_name}:post-click] {issue}")
    for issue in page.evaluate(MATH_AUDIT_JS, ctx.math_opts):
        errors.append(f"[{route}:{vp_name}:post-click] {issue}")


def _audit_viewport(
    browser: Any,
    viewport: Viewport,
    ctx: AuditContext,
    routes: list[str],
    errors: list[str],
) -> None:
    """Open one viewport page and audit every route sequentially."""
    page = browser.new_page(viewport={"width": viewport.width, "height": viewport.height})
    try:
        page_errs: list[str] = []
        page.on("pageerror", lambda exc, pe=page_errs: pe.append(f"JS exception: {exc}"))
        page.on(
            "console",
            lambda msg, pe=page_errs: pe.append(f"console.error: {msg.text}") if msg.type == "error" else None,
        )
        page.on(
            "response",
            lambda resp, pe=page_errs: pe.append(f"HTTP {resp.status}: {resp.url}")
            if resp.status >= HTTP_ERROR_STATUS
            else None,
        )
        for route in routes:
            _audit_route(page, page_errs, ctx, route, viewport.name, errors)
    finally:
        page.close()


def _build_audit_context(port: int, base_prefix: str, screenshot_dir: Path | None) -> AuditContext:
    """Build immutable JS threshold options and server context for one `audit_pages` run."""
    return AuditContext(
        port=port,
        base_prefix=base_prefix,
        screenshot_dir=screenshot_dir,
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


def _run_browser_audit(
    pw: Any,
    ctx: AuditContext,
    routes: list[str],
    exe_path: str | None,
    errors: list[str],
) -> None:
    """Launch headless Chromium inside Playwright and audit every route across desktop and mobile."""
    launch_opts: dict[str, object] = {"headless": True}
    if exe_path:
        launch_opts["executable_path"] = exe_path
    browser = pw.chromium.launch(**launch_opts)
    try:
        for viewport in VIEWPORTS:
            _audit_viewport(browser, viewport, ctx, routes, errors)
    finally:
        browser.close()


def audit_pages(
    dist_dir: Path,
    base_path: str,
    routes: list[str],
    screenshot_dir: Path | None = None,
) -> list[str]:
    """Run headless Chromium visual checks across `routes` and return diagnostic errors."""
    if not routes:
        return ["No routes provided for visual verification"]
    if not dist_dir.is_dir():
        return [f"Built dist directory missing: '{dist_dir}' (run 'npm --prefix book run build' first)"]
    try:
        # code-gate: allow-local-import (optional browser dependency checked gracefully at runtime)
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["Missing required dependency 'playwright'; invoke via 'uv run --with playwright python3 scripts/check_visuals.py'"]

    errors: list[str] = []
    httpd, port = start_dist_server(dist_dir, base_path)
    try:
        ctx = _build_audit_context(port, normalize_base(base_path), screenshot_dir)
        with sync_playwright() as pw:
            pw_exe = getattr(pw.chromium, "executable_path", None)
            exe_path = resolve_chromium_executable(pw_exe)
            _run_browser_audit(pw, ctx, routes, exe_path, errors)
    finally:
        httpd.shutdown()
        httpd.server_close()
    return errors


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for headless Chromium VitePress visual verification."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dist", type=Path, default=DEFAULT_DIST, help="Path to built VitePress dist directory.")
    parser.add_argument("--base", default=DEFAULT_BASE, help=f"VitePress base path prefix (default: {DEFAULT_BASE}).")
    parser.add_argument(
        "--screenshot-dir",
        type=Path,
        default=None,
        help="Optional directory to save light/dark viewport PNG screenshots.",
    )
    parser.add_argument("routes", nargs="*", help="Optional explicit routes (defaults to auto-discovered site routes).")
    args = parser.parse_args(argv)

    routes = args.routes or discover_routes(ROOT_DIR)
    errors = audit_pages(args.dist, args.base, routes, args.screenshot_dir)
    if errors:
        return print_error_list("Visual verification FAILED:", errors)
    print(f"OK: Verified {len(routes)} page(s) across desktop/mobile viewports with zero layout, SVG, or contrast defects.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
