# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow==12.3.0"]
# ///
"""Render desktop assets from the browser's canonical icon; never invoked by the application."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "src/ultimateharness/web/ultimateharness-logo.png"
OUTPUTS = ("desktop/build/icon.png", "desktop/build/icon-mac.png")
SIZE = 1024
TILE = 824
TILE_BG = (248, 246, 239, 255)      # the page's light background, so the black horse reads on any dock
TILE_RADIUS = 180
MARK = 0.78                          # how much of the tile the horse fills


def mark() -> Image.Image:
    """The horse, cropped to its own pixels and padded to a square so it centres without drifting."""
    logo = Image.open(ROOT / SOURCE).convert("RGBA")
    box = logo.getchannel("A").point(lambda p: 255 if p > 8 else 0).getbbox()
    crop = logo.crop(box)
    side = max(crop.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(crop, ((side - crop.width) // 2, (side - crop.height) // 2))
    return square


def tile() -> Image.Image:
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(canvas).rounded_rectangle((0, 0, SIZE - 1, SIZE - 1), TILE_RADIUS, fill=TILE_BG)
    horse = mark().resize((round(SIZE * MARK), round(SIZE * MARK)), Image.Resampling.LANCZOS)
    canvas.alpha_composite(horse, ((SIZE - horse.width) // 2, (SIZE - horse.height) // 2))
    return canvas


def main():
    icon = tile()
    (ROOT / OUTPUTS[0]).parent.mkdir(parents=True, exist_ok=True)
    icon.save(ROOT / OUTPUTS[0])

    # macOS does not add its own safe area; preserve the 824 px tile and its 100 px margins.
    small = icon.resize((TILE, TILE), Image.Resampling.LANCZOS)
    alpha = Image.new("L", (SIZE, SIZE))
    alpha.paste(small.getchannel("A"), (100, 110))
    alpha = alpha.filter(ImageFilter.GaussianBlur(14)).point(lambda p: round(p * 0.28))
    dock = Image.new("RGBA", (SIZE, SIZE))
    dock.putalpha(alpha)
    dock.alpha_composite(small, (100, 100))
    dock.save(ROOT / OUTPUTS[1])

    # Tests can detect stale raster assets without adding image libraries to the application's dependencies.
    hashes = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in (SOURCE, *OUTPUTS)}
    manifest = {"sha256": hashes, "size": SIZE, "mac_tile": TILE}
    (ROOT / "desktop/build/icons.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Rendered", ", ".join(OUTPUTS))


if __name__ == "__main__":
    main()
