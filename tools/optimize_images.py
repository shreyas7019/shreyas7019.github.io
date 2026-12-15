#!/usr/bin/env python3
"""Write WebP copies of every project chart used by the pages (the PNGs stay as the fallback).

For each projects/*/images/*.png this writes
  <name>.webp      same size as the PNG
  <name>-800.webp  800 px wide, only when the PNG is wider than 800 px
Run from anywhere:  python3 tools/optimize_images.py   (needs Pillow). Re-running overwrites the outputs.
"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SMALL = 800


def webp(img: Image.Image, out: Path) -> None:
    img.save(out, "WEBP", quality=82, method=6)


def main() -> None:
    pngs = sorted(ROOT.glob("projects/*/images/*.png"))
    assert pngs, "no images found"
    total_png = total_webp = 0
    for png in pngs:
        img = Image.open(png).convert("RGB")
        w, h = img.size
        full = png.with_suffix(".webp")
        webp(img, full)
        total_png += png.stat().st_size
        total_webp += full.stat().st_size
        if w > SMALL:
            small = png.with_name(f"{png.stem}-{SMALL}.webp")
            webp(img.resize((SMALL, round(h * SMALL / w)), Image.LANCZOS), small)
            assert Image.open(small).size[0] == SMALL
        print(f"{png.relative_to(ROOT)}  {w}x{h}  {png.stat().st_size // 1024} KB -> {full.stat().st_size // 1024} KB")
    print(f"{len(pngs)} images: PNG {total_png // 1024} KB, full-size WebP {total_webp // 1024} KB")


if __name__ == "__main__":
    main()
