#!/usr/bin/env python3
"""Make the downloaded assets light enough for a phone (run after fetch_assets.py; safe to run again).

- Texture sets: colour maps stay 1024 px, normal and ARM maps go to 512 px; JPEG quality 82.
- Model textures: anything over 512 px goes to 512 px (same file names, so the .gltf files still point at them).
- Sky: the 2k HDR becomes a 2048 x 1024 JPEG for the background (tone-mapped); lighting uses the 1k HDR.
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent / "public/assets"


def shrink(path, size, quality=82):
    im = Image.open(path)
    if max(im.size) <= size and path.stat().st_size < 400_000:
        return False
    if max(im.size) > size:
        im.thumbnail((size, size), Image.LANCZOS)
    if path.suffix.lower() in (".jpg", ".jpeg"):
        im.convert("RGB").save(path, quality=quality, optimize=True)
    else:
        im.save(path, optimize=True)
    return True


def main():
    for d in sorted((ROOT / "tex").iterdir()):
        if not d.is_dir():
            continue
        for f in d.glob("*.jpg"):
            shrink(f, 1024 if f.stem in ("diff", "teak-face") else 512)
    for f in (ROOT / "models").rglob("*"):
        if f.suffix.lower() in (".jpg", ".jpeg", ".png"):
            shrink(f, 512)
    hdr = ROOT / "hdri/kloofendal_48d_partly_cloudy_puresky_2k.hdr"
    if hdr.exists():
        img = cv2.imread(str(hdr), cv2.IMREAD_ANYDEPTH | cv2.IMREAD_COLOR).astype(np.float32)
        img *= 0.9
        ldr = img * (2.51 * img + 0.03) / (img * (2.43 * img + 0.59) + 0.14)      # ACES filmic approximation
        ldr = np.clip(ldr, 0, 1) ** (1 / 2.2)
        cv2.imwrite(str(ROOT / "hdri/sky_2k.jpg"), (ldr * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 85])
        hdr.unlink()
    total = sum(f.stat().st_size for f in ROOT.rglob("*") if f.is_file())
    print(f"assets now {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
