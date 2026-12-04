"""Headless Chromium static serving and DOM/SVG/contrast verification package.

Purpose:
  Serve `book/.vitepress/dist` with VitePress `cleanUrls` and base-prefix routing,
  then drive headless Chromium across desktop and mobile viewports using external
  JS DOM probes under `lib/visual_lint/probes/`.

Usage:
  from lib.visual_lint import audit_pages, discover_routes, normalize_base

Invariants:
  - Imports `playwright` lazily inside `audit_pages` so stdlib/static checks never require Chromium.
  - Rejects path-traversal and symlink escapes outside `dist_dir`.
"""

from lib.visual_lint.playwright_audit import (
    DEFAULT_VIEWPORTS,
    AuditConfig,
    Viewport,
    audit_pages,
    load_probe_script,
    resolve_chromium_executable,
)
from lib.visual_lint.server import (
    DEFAULT_BASE,
    DEFAULT_DIST,
    HTTP_ERROR_STATUS,
    DistHandler,
    discover_routes,
    normalize_base,
    start_dist_server,
)

__all__ = [
    "DEFAULT_BASE",
    "DEFAULT_DIST",
    "DEFAULT_VIEWPORTS",
    "HTTP_ERROR_STATUS",
    "AuditConfig",
    "DistHandler",
    "Viewport",
    "audit_pages",
    "discover_routes",
    "load_probe_script",
    "normalize_base",
    "resolve_chromium_executable",
    "start_dist_server",
]
