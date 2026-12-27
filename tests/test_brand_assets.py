"""Keep the shipped icon, theme lockups and generated desktop artwork in sync, without image dependencies."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

from ultimateharness import server

ROOT = Path(__file__).resolve().parents[1]
NS = "{http://www.w3.org/2000/svg}"
PALETTE = ("#FFC42E", "#FF8A2A", "#22C3F3", "#3A78FF", "#FF8A2A",
           "#FF4A4A", "#FF4D8D", "#7A4DFF", "#3A78FF")


def svg(name):
    return ET.parse(ROOT / name).getroot()


def colors(root):
    return tuple(g.find(NS + "stop").get("stop-color") for g in root.iter(NS + "radialGradient"))


def test_ultimateharness_brand_assets_have_the_product_name():
    for theme in ("light", "dark"):
        logo = svg(f"src/ultimateharness/web/ultimate-logo-{theme}.svg")
        assert logo.get("aria-label") == "UltimateHarness"
        assert "".join(logo.itertext()).strip() == "UltimateHarness"
    icon = svg("src/ultimateharness/web/ultimate-favicon.svg")
    assert icon.find(NS + "path").get("stroke") == "#eccd70"
    assert (ROOT / "src/ultimateharness/web/ultimate.css").is_file()


def test_desktop_rasters_are_current_and_have_the_expected_canvas():
    manifest = json.loads((ROOT / "desktop/build/icons.json").read_text())
    outputs = {"desktop/build/icon.png", "desktop/build/icon-mac.png"}
    assert set(manifest["sha256"]) == outputs | {"src/ultimateharness/web/favicon.svg"}
    assert manifest["size"] == 1024 and manifest["mac_tile"] == 824
    for name, digest in manifest["sha256"].items():
        data = (ROOT / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest, f"Regenerate desktop icons: {name} has changed"
        if name in outputs:
            assert data[:8] == b"\x89PNG\r\n\x1a\n"
            assert data[12:16] == b"IHDR"
            assert struct.unpack(">IIBB", data[16:26]) == (1024, 1024, 8, 6)


def test_desktop_packages_use_the_current_icons():
    build = json.loads((ROOT / "desktop/package.json").read_text())["build"]
    assert build["mac"]["icon"] == "build/icon-mac.png"
    assert build["linux"]["icon"] == "build/icon.png"
    assert {"build/icon.png", "build/icon-mac.png"} <= set(build["files"])


def test_web_serves_the_same_brand_assets_that_ship_on_disk():
    for name in ("ultimate-favicon.svg", "ultimate-logo-light.svg", "ultimate-logo-dark.svg",
                 "ultimateharness-logo.png", "ultimateharness-logo-dark.png", "ultimate.css"):
        data, content_type = server.STATIC["/" + name]
        expected = ("text/css; charset=utf-8" if name.endswith(".css") else
                    "image/png" if name.endswith(".png") else "image/svg+xml")
        assert data == (ROOT / "src/ultimateharness/web" / name).read_bytes()
        assert content_type == expected


def test_sidebar_uses_text_and_the_supplied_logo_is_in_the_welcome_area():
    page = (ROOT / "src/ultimateharness/web/index.html").read_text(encoding="utf-8")
    sidebar = page.split('<div class="brand">', 1)[1].split("</div>", 1)[0]
    assert '<span class="logo-wordmark">UltimateHarness</span>' in sidebar
    assert "<img" not in sidebar
    app = (ROOT / "src/ultimateharness/web/app.js").read_text(encoding="utf-8")
    assert "welcome-brand" not in app
    assert "Give the model room to work!" in app
    assert 'el("img", "welcome-mark horse-logo")' in app
    assert 'const LIGHT_HORSE_LOGO = "ultimateharness-logo.png?v=5"' in app
    assert 'const DARK_HORSE_LOGO = "ultimateharness-logo-dark.png?v=1"' in app
    assert app.count("mark.src = horseLogoSource();") == 2
    assert 'querySelectorAll("img.horse-logo")' in app
    assert "welcome-attachment" not in app
    styles = (ROOT / "src/ultimateharness/web/app.css").read_text(encoding="utf-8")
    assert ".welcome-attachment" not in styles
    for name in ("index.html", "app.js", "i18n.js", "workbench.js", "welcome-tagline.svg",
                 "favicon.svg", "logo-on-light.svg", "logo-on-dark.svg"):
        text = (ROOT / "src/ultimateharness/web" / name).read_text(encoding="utf-8").lower()
        for obsolete in ("freehand web", "freehand -c", "freehand --resume", "freehand mcp",
                         "freehand-ai[", "give the model a freehand", "aria-label=\"freehand\"",
                         "<title>freehand</title>"):
            assert obsolete not in text, f"{name} still contains visible legacy branding: {obsolete}"
    asset = (ROOT / "src/ultimateharness/web/ultimateharness-logo.png").read_bytes()
    assert asset.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", asset[16:24]) == (1664, 1360)
    assert asset[25] == 6
    dark_asset = (ROOT / "src/ultimateharness/web/ultimateharness-logo-dark.png").read_bytes()
    assert dark_asset.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", dark_asset[16:24]) == (1664, 1360)
    assert dark_asset[25] == 6


def test_readme_describes_the_complete_project_and_its_upstream_license():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert readme.startswith("# UltimateHarness")
    assert "complete agent runtime" in readme
    assert "not a GitHub fork" in readme
    assert "MIT License" in readme
    assert "uv run ultimateharness web" in readme
    page = (ROOT / "src/ultimateharness/web/index.html").read_text(encoding="utf-8")
    assert "<title>UltimateHarness</title>" in page
    assert 'href="/ultimate.css"' in page
