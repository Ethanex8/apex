"""Unit and headless-Chromium tests for `scripts/check_visuals.py`.

Purpose:
  Verify route discovery, static HTTP serving, path-escape guards, Playwright dependency checks,
  desktop/mobile viewport rendering, SVG/foreignObject clipping, WCAG idle/hover/dark contrast,
  and math overflow/baseline audits.

Usage:
  pytest -v scripts/tests/test_check_visuals.py

Invariants:
  - Runs strictly against `tmp_path` HTML fixtures without touching `book/`.
  - All test functions stay `<= 60` LOC with single-invariant assertions.
"""

from __future__ import annotations

import builtins
import urllib.request
from pathlib import Path

import check_visuals
import pytest

from tests.conftest import fake_import_no_playwright, write_text


def test_check_visuals_routes_server_and_error_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify route discovery, static serving/base checks, Chromium lookup, and missing deps."""
    write_text(tmp_path / "systems" / "brain" / "README.md", "# Brain\n")
    write_text(tmp_path / "systems" / "brain" / "chapters" / "01_isa.md", "# Ch1\n")
    assert check_visuals.discover_routes(tmp_path) == ["/", "/vision", "/brain/01_isa"]
    assert check_visuals.discover_routes(tmp_path / "no_systems") == ["/", "/vision"]
    assert check_visuals.normalize_base("/apex/") == "/apex"
    assert check_visuals.normalize_base("/") == ""

    fake_bin = write_text(tmp_path / "fake_chrome", "")
    pw_bin = write_text(tmp_path / "pw_chrome", "")
    monkeypatch.setenv("CHROMIUM_PATH", str(fake_bin))
    assert check_visuals.resolve_chromium_executable(str(pw_bin)) == str(fake_bin)
    monkeypatch.setenv("CHROMIUM_PATH", str(tmp_path / "missing_chrome"))
    with pytest.raises(FileNotFoundError, match="CHROMIUM_PATH does not exist"):
        check_visuals.resolve_chromium_executable(str(pw_bin))
    monkeypatch.delenv("CHROMIUM_PATH", raising=False)
    assert check_visuals.resolve_chromium_executable(str(pw_bin)) is None
    monkeypatch.setattr(check_visuals.shutil, "which", lambda name: "/usr/bin/chrome" if name == "chromium" else None)
    assert check_visuals.resolve_chromium_executable(None) == "/usr/bin/chrome"

    assert "Built dist directory missing" in check_visuals.audit_pages(tmp_path / "nodist", "/apex/", ["/"])[0]
    dist = tmp_path / "dist"
    write_text(dist / "index.html", "<!doctype html><html><body>ok</body></html>")
    write_text(dist / "vision.html", "<!doctype html><html><body>vision</body></html>")
    write_text(dist / "my dir" / "index.html", "<!doctype html><html><body>unquoted</body></html>")

    httpd, port = check_visuals.start_dist_server(dist, "/apex/")
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/favicon.ico") as resp:
            assert resp.status == 204
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/apex/vision") as resp:
            assert b"vision" in resp.read()
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/apex/my%20dir/") as resp:
            assert b"unquoted" in resp.read()
        handler = check_visuals._make_handler(dist, "/apex")
        probe = object.__new__(handler)
        assert "__invalid_escape__" in probe.translate_path("/apex/../../etc/passwd")
        assert "__invalid_base__" in probe.translate_path("/assets/app.js")
    finally:
        httpd.shutdown()
        httpd.server_close()

    monkeypatch.setattr(builtins, "__import__", fake_import_no_playwright)
    errs = check_visuals.audit_pages(dist, "/apex/", ["/"])
    assert errs
    assert "Missing required dependency 'playwright'" in errs[0]


def test_check_visuals_chromium_clean_pass(tmp_path: Path) -> None:
    """Run headless Chromium against a clean HTML fixture and verify light/dark/mobile screenshots."""
    dist = tmp_path / "dist"
    shots = tmp_path / "shots"
    write_text(
        dist / "clean.html",
        "<!doctype html><html><body style='margin:0;background:#fff;'>"
        "<div class='mermaid-book-figure' style='width:320px;'>"
        "  <div class='mermaid-svg-wrap'>"
        "    <svg viewBox='0 0 300 100' width='300' height='100'>"
        "      <foreignObject x='10' y='10' width='120' height='40'>"
        "        <div xmlns='http://www.w3.org/1999/xhtml' style='font-size:13px;'>OK Node</div>"
        "      </foreignObject>"
        "    </svg>"
        "  </div>"
        "</div>"
        "<details><summary>Hidden</summary>"
        "  <div class='mermaid-book-figure'><svg viewBox='0 0 500 100'><foreignObject width='10' height='10'>"
        "    <div>Hidden Box</div></foreignObject></svg></div>"
        "</details>"
        "<div class='hw-widget' style='width:320px;'>"
        "  <button class='hw-btn' style='display:none;'>HiddenBtn</button>"
        "  <button class='hw-btn' style='color:#fff;background:rgb(37 99 235 / 1);' "
        "    onclick=\"this.classList.add('active');\">Preset</button>"
        "</div></body></html>",
    )
    assert check_visuals.main(["--dist", str(dist), "--base", "/apex/", "--screenshot-dir", str(shots), "clean"]) == 0
    for shot_name in ("mermaid_0.png", "mermaid_0_dark.png", "mermaid_0_mobile.png", "widget_0.png", "widget_0_dark.png", "widget_0_mobile.png"):
        assert (shots / "clean" / shot_name).is_file()


def test_check_visuals_chromium_defect_detection(tmp_path: Path) -> None:
    """Verify Chromium visual checks detect overflow, SVG scale, clipping, dark contrast, JS, and 404 errors."""
    dist = tmp_path / "dist"
    write_text(
        dist / "broken.html",
        "<!doctype html><html><style>"
        ".bad{color:#2563eb;background:#2563eb;} html.dark .bad-dark{color:#1b1b1f;background:#1b1b1f;}"
        "</style><body style='margin:0;background:#fff;'>"
        "<div style='width:900px;height:10px;'>wide</div>"
        "<div class='mermaid-book-figure'><div class='mermaid-error'>Syntax err</div></div>"
        "<div class='mermaid-book-figure' style='width:300px;'>"
        "  <div class='mermaid-svg-wrap'>"
        "    <svg viewBox='0 0 1200 100' style='width:300px;height:25px;'>"
        "      <foreignObject x='0' y='0' width='20' height='12'>"
        "        <div xmlns='http://www.w3.org/1999/xhtml' style='white-space:nowrap;'>Very Long Clipped Label</div>"
        "      </foreignObject>"
        "    </svg>"
        "  </div>"
        "</div>"
        "<div class='hw-widget' style='width:300px;'>"
        "  <div style='width:500px;height:5px;'>widget wide</div>"
        "  <button class='hw-btn bad bad-dark' onclick=\"throw new Error('clickboom');\">BlueOnBlue</button>"
        "</div>"
        "<a href='#missing-part-slug'>BadHash</a>"
        "<img src='/apex/missing_asset.png'/>"
        "<script>console.error('boom');</script>"
        "</body></html>",
    )
    errs = "\n".join(check_visuals.audit_pages(dist, "/apex/", ["/broken"]))
    for expected in (
        "Document horizontal overflow",
        "overflows by",
        "Mermaid render error",
        "[/broken:desktop] Mermaid[0] scaled down to 25% (< 48%)",
        "[/broken:mobile] Mermaid[0] scaled down to 25% (< 52%)",
        "clips foreignObject box",
        "Broken hash anchor '#missing-part-slug'",
        "Low idle contrast",
        "Low active/hover contrast",
        "Low dark-idle contrast",
        "Low dark-active/hover contrast",
        "clickboom",
        "console.error: boom",
        "HTTP 404:",
    ):
        assert expected in errs
    assert check_visuals.main(["--dist", str(dist), "--base", "/apex/", "/broken"]) == 1


def test_check_visuals_math_layout_detection(tmp_path: Path) -> None:
    """Verify MATH_AUDIT_JS, prose_math_desktop.png, and display_math_desktop.png catch math issues."""
    dist = tmp_path / "dist"
    shots = tmp_path / "shots"
    write_text(
        dist / "clean-math.html",
        "<!doctype html><html><body style='margin:0;background:#fff;'>"
        "<div class='vp-doc' style='max-width:600px;width:100%;'><h3>Clean Math</h3>"
        "<p>Value <mjx-container style='display:inline;overflow:visible;'>x</mjx-container></p>"
        "<mjx-container display='true' style='display:block;overflow-x:auto;overflow-y:visible;'>"
        "<span style='display:inline-block;width:200px;height:20px;'>eq</span></mjx-container>"
        "</div></body></html>",
    )
    assert check_visuals.main(["--dist", str(dist), "--base", "/apex/", "--screenshot-dir", str(shots), "clean-math"]) == 0
    assert (shots / "clean-math" / "prose_math_desktop.png").is_file()
    assert (shots / "clean-math" / "display_math_desktop.png").is_file()

    write_text(
        dist / "bad-math.html",
        "<!doctype html><html><body style='margin:0;background:#fff;'><div class='vp-doc' style='max-width:400px;width:100%;'>"
        "<mjx-container style='display:inline-block;overflow-x:auto;overflow-y:hidden;vertical-align:middle;'>bad</mjx-container>"
        "<mjx-container display='true' style='display:block;width:300px;height:16px;overflow-x:auto;overflow-y:hidden;'>"
        "<div style='width:500px;height:40px;'>wide_eq</div></mjx-container>"
        "</div></body></html>",
    )
    errs = "\n".join(check_visuals.audit_pages(dist, "/apex/", ["/bad-math"]))
    for expected in (
        "Inline math breaks baseline/overflow",
        "Display math clips vertically",
        "Display math overflows desktop column",
    ):
        assert expected in errs
