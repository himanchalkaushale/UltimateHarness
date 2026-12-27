"""Render README hero banners (light + dark) from the project's own logo and tagline."""
from __future__ import annotations

import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "src" / "ultimateharness" / "web"
OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)


def data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def html(theme: str) -> str:
    dark = theme == "dark"
    bg = "#20221f" if dark else "#f8f6ef"
    bg2 = "#191b19" if dark else "#eee9dd"
    ink = "#f0eee5" if dark else "#25251f"
    soft = "#b9b7ab" if dark else "#494940"
    accent = "#d99a4e" if dark else "#a77820"
    logo = data_uri(WEB / ("ultimateharness-logo-dark.png" if dark else "ultimateharness-logo.png"), "image/png")
    tagline = data_uri(WEB / "welcome-tagline.svg", "image/svg+xml")
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
  * {{ box-sizing: border-box; margin: 0; }}
  html, body {{ width: 1600px; height: 520px; overflow: hidden; }}
  body {{
    background:
      radial-gradient(900px 420px at 18% 42%, {'rgba(217,154,78,.16)' if dark else 'rgba(187,92,63,.10)'}, transparent 70%),
      radial-gradient(700px 380px at 86% 70%, {'rgba(122,77,255,.14)' if dark else 'rgba(58,120,255,.08)'}, transparent 70%),
      linear-gradient(135deg, {bg} 0%, {bg2} 100%);
    color: {ink};
    font-family: Georgia, 'Times New Roman', serif;
    display: flex; align-items: center; gap: 56px; padding: 0 92px;
    border-bottom: 1px solid {'rgba(240,238,229,.10)' if dark else 'rgba(37,37,31,.10)'};
  }}
  .mark {{ width: 300px; height: 300px; flex: none; filter: drop-shadow(0 18px 34px rgba(0,0,0,{' .35' if dark else ' .14'})); }}
  .mark img {{ width: 100%; height: 100%; object-fit: contain; }}
  .text {{ display: flex; flex-direction: column; gap: 14px; min-width: 0; }}
  h1 {{ font-size: 92px; font-weight: 700; letter-spacing: -2.5px; line-height: 1; }}
  h1 span {{ color: {accent}; }}
  .tag {{ width: 560px; height: 78px; }}
  .tag img {{ width: 100%; height: 100%; }}
  .sub {{ font-family: 'Segoe UI', system-ui, sans-serif; font-size: 25px; color: {soft}; letter-spacing: .2px; }}
  .sub b {{ color: {ink}; font-weight: 600; }}
  .pill {{ display: inline-flex; gap: 10px; align-items: center; font-family: 'Segoe UI', system-ui, sans-serif;
          font-size: 19px; color: {soft}; margin-top: 6px; }}
  .dot {{ width: 9px; height: 9px; border-radius: 50%; background: #548064; display: inline-block; }}
</style></head>
<body>
  <div class="mark"><img src="{logo}" alt=""></div>
  <div class="text">
    <h1>Ultimate<span>Harness</span></h1>
    <div class="tag"><img src="{tagline}" alt="Give the model room to work!"></div>
    <div class="sub">A <b>local-first coding-agent harness</b> with a web workbench.</div>
    <div class="pill"><span class="dot"></span> Any model &nbsp;·&nbsp; your machine &nbsp;·&nbsp; your files</div>
  </div>
</body></html>"""


with sync_playwright() as p:
    browser = p.chromium.launch()
    for theme in ("light", "dark"):
        page = browser.new_page(viewport={"width": 1600, "height": 520}, device_scale_factor=2)
        page.set_content(html(theme))
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT / f"banner-{theme}.png"))
        page.close()
        print("wrote banner", theme)
    browser.close()
