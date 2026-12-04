"""VitePress route discovery and cleanUrls-compatible static HTTP server.

Purpose:
  Serve a built VitePress `dist/` tree under an arbitrary base path (`/apex/`, `/`)
  while enforcing strict `dist_root` containment and returning 204 on `/favicon.ico`.

Usage:
  from lib.visual_lint.server import DEFAULT_BASE, DEFAULT_DIST, discover_routes, start_dist_server

Invariants:
  - Symlink targets or percent-encoded `..` segments leaving `dist_root` always serve 404.
"""

from __future__ import annotations

import http.server
import threading
from http import HTTPStatus
from pathlib import Path
from urllib.parse import unquote

from lib.paths import ROOT_DIR, discover_chapter_files

DEFAULT_DIST = ROOT_DIR / "book" / ".vitepress" / "dist"
DEFAULT_BASE = "/apex/"
HTTP_ERROR_STATUS = HTTPStatus.BAD_REQUEST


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
    return "/" + base_path.strip("/") if base_path.strip("/") else ""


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
                # Deliberately non-existent sentinel forces SimpleHTTPRequestHandler to reply 404.
                return str(root / "__invalid_base__")
            clean = clean[len(self.base_prefix) :] or "/"
        rel = clean.lstrip("/")
        candidate = (root / rel).resolve()
        if not candidate.is_relative_to(root):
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


def _make_handler(
    dist_dir: Path, base_prefix: str
) -> type[http.server.SimpleHTTPRequestHandler]:
    """Bind `dist_dir` and `base_prefix` onto a fresh top-level `DistHandler` subclass."""
    return type(
        "BoundDistHandler",
        (DistHandler,),
        {"dist_root": dist_dir.resolve(), "base_prefix": base_prefix},
    )


def start_dist_server(
    dist_dir: Path, base_path: str
) -> tuple[http.server.ThreadingHTTPServer, int]:
    """Start background static HTTP server for `dist_dir` and return `(server, port)`."""
    handler_cls = _make_handler(dist_dir, normalize_base(base_path))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, int(httpd.server_address[1])
