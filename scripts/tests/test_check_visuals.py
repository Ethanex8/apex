"""Unit and headless-Chromium tests for `scripts/check_visuals.py` and `lib.visual_lint`.

Purpose:
  Verify route discovery, Chromium lookup, static HTTP serving with cleanUrls and
  symlink/path-escape guards, Playwright dependency and empty-route checks,
  desktop/mobile viewport rendering, external `.js` probes, SVG geometry,
  discriminating WCAG 2.1 light/dark/hover/opacity contrast, and math audits.

Usage:
  uv run --with-requirements requirements-dev.txt pytest -v scripts/tests/test_check_visuals.py

Invariants:
  - Runs strictly against `tmp_path` HTML fixtures without touching `book/`.
  - Uses zero cross-module `_private` accesses.
"""

from __future__ import annotations

import builtins
import http.client
import re
import urllib.request
from http import HTTPStatus
from pathlib import Path

import check_visuals
import pytest
from lib.visual_lint import (
    audit_pages,
    discover_routes,
    load_probe_script,
    normalize_base,
    resolve_chromium_executable,
    start_dist_server,
)

from tests.conftest import fake_import_no_playwright, write_text

SITE_BASE = "/apex/"
HTTP_TIMEOUT_S = 5


def test_check_visuals_routes_and_chromium_lookup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify chapter route discovery, base normalization, probe loading, and Chromium lookup order."""
    # Negative fixture: subsystem READMEs must be excluded from published textbook chapter routes.
    write_text(tmp_path / "systems" / "brain" / "README.md", "# Brain\n")
    write_text(tmp_path / "systems" / "brain" / "chapters" / "01_isa.md", "# Ch1\n")
    assert discover_routes(tmp_path) == ["/", "/vision", "/brain/01_isa"]
    assert discover_routes(tmp_path / "no_systems") == ["/", "/vision"]
    assert normalize_base(SITE_BASE) == "/apex"
    assert normalize_base("/") == ""
    assert "minDesktopScale" in load_probe_script("layout_audit")

    fake_bin = write_text(tmp_path / "fake_chrome", "")
    pw_bin = write_text(tmp_path / "pw_chrome", "")
    monkeypatch.setenv("CHROMIUM_PATH", str(fake_bin))
    assert resolve_chromium_executable(str(pw_bin)) == str(fake_bin)
    monkeypatch.setenv("CHROMIUM_PATH", str(tmp_path / "missing_chrome"))
    with pytest.raises(FileNotFoundError, match="CHROMIUM_PATH does not exist"):
        resolve_chromium_executable(str(pw_bin))

    monkeypatch.delenv("CHROMIUM_PATH", raising=False)
    # Returning `None` signals Playwright to launch its own bundled Chromium binary.
    assert resolve_chromium_executable(str(pw_bin)) is None
    assert (
        resolve_chromium_executable(
            str(tmp_path / "absent_pw"),
            which_fn=lambda name: "/usr/bin/chrome" if name == "chromium" else None,
        )
        == "/usr/bin/chrome"
    )
    assert (
        resolve_chromium_executable(
            None,
            which_fn=lambda _name: None,
            file_exists_fn=lambda _p: False,
        )
        is None
    )


def test_check_visuals_static_server_and_error_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify cleanUrls, symlink/traversal 404 guards, empty-route/dist errors, and missing Playwright."""
    assert "No routes provided" in audit_pages(tmp_path, SITE_BASE, [])[0]
    assert "Built dist directory missing" in audit_pages(tmp_path / "nodist", SITE_BASE, ["/"])[0]

    dist = tmp_path / "dist"
    outside = write_text(tmp_path / "secret.html", "secret")
    write_text(dist / "index.html", "<!doctype html><html><body>ok-root</body></html>")
    write_text(dist / "vision.html", "<!doctype html><html><body>vision</body></html>")
    (dist / "vision").mkdir(parents=True, exist_ok=True)
    write_text(dist / "raw", "exact-file")
    write_text(dist / "raw.html", "html-fallback")
    write_text(dist / "my dir" / "index.html", "<!doctype html><html><body>unquoted</body></html>")
    (dist / "escape.html").symlink_to(outside)

    httpd, port = start_dist_server(dist, SITE_BASE)
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/favicon.ico", timeout=HTTP_TIMEOUT_S
        ) as resp:
            assert resp.status == HTTPStatus.NO_CONTENT
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}{SITE_BASE}", timeout=HTTP_TIMEOUT_S
        ) as resp:
            assert b"ok-root" in resp.read()
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}{SITE_BASE}raw", timeout=HTTP_TIMEOUT_S
        ) as resp:
            assert resp.read() == b"exact-file"
        # Directory `dist/vision/` lacks `index.html`, so cleanUrl resolution falls back to `dist/vision.html`.
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}{SITE_BASE}vision/", timeout=HTTP_TIMEOUT_S
        ) as resp:
            assert b"vision" in resp.read()
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}{SITE_BASE}my%20dir/", timeout=HTTP_TIMEOUT_S
        ) as resp:
            assert b"unquoted" in resp.read()
        # Use raw HTTPConnection so unnormalized `..` and `%2e%2e` paths reach the server verbatim on the wire.
        bad_paths = (
            "/assets/app.js",
            "/apex-other/index.html",
            f"{SITE_BASE}../../etc/passwd",
            f"{SITE_BASE}%2e%2e/secret.html",
            f"{SITE_BASE}escape",
            f"{SITE_BASE}escape.html",
            f"{SITE_BASE}vision",
        )
        for bad_path in bad_paths:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=HTTP_TIMEOUT_S)
            try:
                conn.request("GET", bad_path)
                expected_status = HTTPStatus.OK if bad_path.endswith("vision") else HTTPStatus.NOT_FOUND
                assert conn.getresponse().status == expected_status
            finally:
                conn.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    monkeypatch.setattr(builtins, "__import__", fake_import_no_playwright)
    errs = audit_pages(dist, SITE_BASE, ["/"])
    assert len(errs) == 1
    assert "Missing required dependency 'playwright'" in errs[0]


def test_check_visuals_chromium_clean_pass(tmp_path: Path) -> None:
    """Run headless Chromium against a clean fixture with valid anchors, assets, hidden nodes, and SVGs."""
    dist = tmp_path / "dist"
    shots = tmp_path / "shots"
    write_text(dist / "ok.svg", "<svg xmlns='http://www.w3.org/2000/svg' width='8' height='8'/>")
    # True-negative guards: closed `<details>` Mermaid, `visibility:hidden` 0x0 SVG, `display:none` low-contrast
    # button, self-disabling button (`pointer-events:none` on click), `<g opacity="0">` text, and `rgba(..., 0.9)`.
    write_text(
        dist / "clean.html",
        "<!doctype html><html><body style='margin:0;background:#fff;'>"
        f"<h2 id='sec1'>Section 1</h2><a href='#sec1'>Jump</a><img src='{SITE_BASE}ok.svg' width='8' height='8'/>"
        "<div class='mermaid-book-figure' style='width:320px;'><div class='mermaid-svg-wrap'>"
        "  <svg viewBox='0 0 300 100' width='300' height='100'>"
        "    <foreignObject x='10' y='10' width='120' height='40'>"
        "      <div xmlns='http://www.w3.org/1999/xhtml' style='font-size:13px;'>OK Node</div>"
        "    </foreignObject></svg></div></div>"
        "<details><summary>Hidden</summary><div class='mermaid-book-figure'>"
        "  <svg viewBox='0 0 500 100'><foreignObject width='10' height='10'><div>Hidden</div></foreignObject></svg>"
        "</div></details>"
        "<div class='hw-widget' style='width:320px;'>"
        "  <button class='hw-btn' style='display:none;color:#fff;background:#fff;'>HiddenBtn</button>"
        "  <button class='hw-btn' style='color:#fff;background:rgba(29, 78, 216, 0.9);' "
        "    onclick=\"this.classList.add('active');\">Preset</button>"
        "  <button class='hw-btn' style='color:#fff;background:#1d4ed8;' "
        "    onclick=\"this.disabled=true;this.style.pointerEvents='none';\">OneShot</button>"
        "  <svg viewBox='0 0 260 60' width='260' height='60'>"
        "    <text x='20' y='24' font-size='11'>Port A</text><text x='140' y='24' font-size='11'>Port B</text>"
        "    <g opacity='0'><text x='20' y='24' font-size='11'>InvisibleOverlap</text></g>"
        "  </svg><svg viewBox='0 0 100 50' width='0' height='0' style='visibility:hidden;'></svg>"
        "</div></body></html>",
    )
    assert check_visuals.main(["--dist", str(dist), "--base", SITE_BASE, "--screenshot-dir", str(shots), "clean"]) == 0
    for shot_name in (
        "mermaid_0.png",
        "mermaid_0_dark.png",
        "mermaid_0_mobile.png",
        "widget_0.png",
        "widget_0_dark.png",
        "widget_0_mobile.png",
    ):
        assert (shots / "clean" / shot_name).is_file()


def test_check_visuals_chromium_defect_detection(tmp_path: Path) -> None:
    """Verify Chromium visual checks detect overflow, scale bands, collapsed SVGs, isolated contrast states, and 404s."""
    dist = tmp_path / "dist"
    write_text(
        dist / "broken.html",
        "<!doctype html><html><style>"
        ".ok-btn{color:#fff;background:#1d4ed8;} .idle-bad{color:#2563eb;background:#2563eb;}"
        "html.dark .idle-bad,.idle-bad:hover{color:#fff;background:#1d4ed8;}"
        ".hover-bad:hover{color:#2563eb;background:#2563eb;} html.dark .hover-bad:hover{color:#fff;background:#1d4ed8;}"
        "html.dark .dark-idle-bad{color:#1b1b1f;background:#1b1b1f;} html.dark .dark-idle-bad:hover{color:#fff;background:#1d4ed8;}"
        "html.dark .dark-hover-bad:hover{color:#1b1b1f;background:#1b1b1f;}"
        "</style><body style='margin:0;background:#fff;'>"
        "<div style='width:900px;height:10px;'>wide</div>"
        "<div class='mermaid-book-figure'><div class='mermaid-error'>Syntax err</div></div>"
        "<div class='mermaid-book-figure' style='width:300px;'><div class='mermaid-svg-wrap'>"
        "  <svg viewBox='0,0,600,100' style='width:300px;height:50px;'><foreignObject x='0' y='0' width='20' height='12'>"
        "    <div xmlns='http://www.w3.org/1999/xhtml' style='white-space:nowrap;'>Very Long Clipped Label</div>"
        "  </foreignObject></svg></div></div>"
        "<div class='mermaid-book-figure'><svg viewBox='0 0 100 50' width='0' height='0'></svg></div>"
        "<div class='mermaid-book-figure' style='width:300px;'><svg viewBox='0 0 1200 100' style='width:300px;height:25px;'>"
        "  <foreignObject width='0' height='0'><div xmlns='http://www.w3.org/1999/xhtml'>CollapsedFO</div></foreignObject>"
        "</svg></div>"
        "<div class='hw-widget' style='width:300px;'><div style='width:500px;height:5px;'>widget wide</div>"
        "  <button class='hw-btn idle-bad' onclick=\"throw new Error('clickboom');\">IdleBad</button>"
        "  <button class='hw-btn ok-btn hover-bad'>HoverBad</button>"
        "  <button class='hw-btn ok-btn dark-idle-bad'>DarkIdleBad</button>"
        "  <button class='hw-btn ok-btn dark-hover-bad'>DarkHoverBad</button>"
        "  <div style='opacity:0.2;'><button class='hw-btn' style='color:#fff;background:#000;'>Faded</button></div>"
        "  <button class='hw-btn' style='color:#fff;background:rgba(37, 99, 235, 0.2);'>AlphaBg</button>"
        f"</div><a href='#missing-part-slug'>BadHash</a><img src='{SITE_BASE}missing_asset.png'/>"
        "<script>console.error('boom');</script></body></html>",
    )
    errs = "\n".join(audit_pages(dist, SITE_BASE, ["/broken"]))
    assert "[/broken:desktop] Mermaid[0] scaled down" not in errs
    modes = ("idle", "active/hover", "dark-idle", "dark-active/hover")
    for btn_idx, failing_mode in enumerate(modes):
        for mode in modes:
            if mode != failing_mode:
                assert not re.search(rf"Low {re.escape(mode)} contrast \([^)]+\) on button\[{btn_idx}\]", errs)
    for expected in (
        "Document horizontal overflow",
        "Widget overflows horizontally by",
        "Mermaid render error",
        "[/broken:mobile] Mermaid[0] scaled down to 50% (< 52%)",
        "Mermaid[1] collapsed to 0x0px",
        "[/broken:desktop] Mermaid[2] scaled down to 25% (< 48%)",
        "('CollapsedFO') collapsed to 0x0px",
        "clips foreignObject box",
        "Broken hash anchor '#missing-part-slug'",
        "Low idle contrast (1.00:1) on button[0]",
        "Low active/hover contrast (1.00:1) on button[1]",
        "Low dark-idle contrast (1.00:1) on button[2]",
        "Low dark-active/hover contrast (1.00:1) on button[3]",
        "Low idle contrast (1.61:1) on button[4]",
        "Low idle contrast (1.33:1) on button[5]",
        "clickboom",
        "console.error: boom",
        "HTTP 404:",
    ):
        assert expected in errs
    assert check_visuals.main(["--dist", str(dist), "--base", SITE_BASE, "/broken"]) == 1


def test_check_visuals_math_layout_detection(tmp_path: Path) -> None:
    """Verify `math_audit.js` catches baseline/overflow/clip issues and saves desktop math screenshots."""
    dist = tmp_path / "dist"
    shots = tmp_path / "shots"
    write_text(
        dist / "clean-math.html",
        "<!doctype html><html><body style='margin:0;background:#fff;'>"
        "<div class='vp-doc' style='max-width:600px;width:100%;'><h3>Clean Math</h3>"
        "<p>Value <mjx-container style='display:inline;overflow:visible;'>x</mjx-container></p>"
        "<mjx-container display='true' style='display:block;overflow-x:auto;overflow-y:visible;'>"
        "<span style='display:inline-block;width:200px;height:20px;'>eq</span></mjx-container></div></body></html>",
    )
    assert check_visuals.main(["--dist", str(dist), "--base", SITE_BASE, "--screenshot-dir", str(shots), "clean-math"]) == 0
    assert (shots / "clean-math" / "prose_math_desktop.png").is_file()
    assert (shots / "clean-math" / "display_math_desktop.png").is_file()

    write_text(
        dist / "bad-math.html",
        "<!doctype html><html><body style='margin:0;background:#fff;'><div class='vp-doc' style='max-width:400px;width:100%;'>"
        "<mjx-container style='display:inline-block;overflow:visible;'>bad_disp</mjx-container>"
        "<mjx-container style='display:inline;overflow-x:auto;overflow-y:visible;'>bad_ovf</mjx-container>"
        "<mjx-container display='true' style='display:block;width:300px;height:16px;overflow-x:auto;overflow-y:clip;'>"
        "<div style='width:500px;height:40px;'>wide_eq</div></mjx-container>"
        "<mjx-container display='true' style='display:block;width:300px;height:30px;overflow-x:hidden;overflow-y:visible;'>"
        "<div style='width:500px;height:20px;'>clipped_x</div></mjx-container></div></body></html>",
    )
    errs = "\n".join(audit_pages(dist, SITE_BASE, ["/bad-math"]))
    assert "Inline math breaks baseline/overflow (2 spans" in errs
    assert "Display math clips vertically" in errs
    assert "[/bad-math:mobile] Display math clips horizontally" in errs
    assert "Display math overflows desktop column" in errs


def test_check_visuals_svg_geometry_and_interactive_states(tmp_path: Path) -> None:
    """Verify widget SVG clipping, collapsed SVGs, and clicked-state overlap/overflow on desktop and mobile."""
    dist = tmp_path / "dist"
    write_text(
        dist / "svg-states.html",
        "<!doctype html><html><body style='margin:0;background:#fff;'>"
        "<div class='hw-widget' style='width:340px;'>"
        "  <button class='hw-btn' style='color:#fff;background:#2563eb;' "
        "    onclick=\"document.getElementById('tab-b').style.display='inline';"
        "              document.getElementById('wide-tab').style.width='520px';\">TabB</button>"
        "  <div id='wide-tab' style='width:100px;height:4px;'></div>"
        "  <svg viewBox='0 0 260 80' width='260' height='80'>"
        "    <text x='240' y='20' font-size='12'>SpillsPastRightEdge</text>"
        "    <text x='40' y='52' font-size='12'>Bits 11..8</text>"
        "    <text id='tab-b' x='44' y='54' font-size='12' style='display:none;'>Bit 7</text>"
        "  </svg>"
        "  <svg viewBox='0 0 100 40' width='0' height='0'></svg>"
        "</div></body></html>",
    )
    errs = "\n".join(audit_pages(dist, SITE_BASE, ["/svg-states"]))
    for vp in ("desktop", "mobile"):
        assert f"[/svg-states:{vp}:widget[0]] SVG[0] text ('SpillsPastRightEdge') clips SVG bounds" in errs
        assert f"[/svg-states:{vp}:widget[0]] SVG[1] collapsed to 0x0px" in errs
        assert f"[/svg-states:{vp}:widget[0]:btn[0]] SVG[0] text ('Bits 11..8') overlaps ('Bit 7')" in errs
        assert f"[/svg-states:{vp}:widget[0]:btn[0]] Widget overflows horizontally by" in errs
        # Initial clipping defect must be deduplicated instead of repeated on button click.
        assert f"[/svg-states:{vp}:widget[0]:btn[0]] SVG[0] text ('SpillsPastRightEdge')" not in errs
