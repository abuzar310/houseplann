#!/usr/bin/env python3
"""Draw the old model's rooms (red outlines, from the old src/house/data/rooms.js) over the walls extracted from the
architect's drawings (dark), one image per floor, plus the X marks (open-to-below areas) and the stair treads.

    python3 tools/overlay_old.py plan/extracted.json <out-prefix>
"""
import json
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont


def old_rooms():
    src = subprocess.run(["git", "show", "main:src/house/data/rooms.js"], capture_output=True, text=True, check=True).stdout
    out = {"gf": [], "ff": []}
    cur = None
    for line in src.splitlines():
        if "GF_ROOMS" in line and "export" in line: cur = "gf"
        if "FF_ROOMS" in line and "export" in line: cur = "ff"
        m = re.search(r"label:'([^']+)',\s*x1:([\d.]+),\s*x2:([\d.]+),\s*z1:([\d.]+),\s*z2:([\d.]+)", line)
        if m and cur:
            out[cur].append((m[1], *map(float, m.groups()[1:])))
    return out


def main(path, prefix):
    data = json.load(open(path))
    old = old_rooms()
    px, m = 26, 2
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
        big = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    except OSError:
        font = big = ImageFont.load_default()
    for fl, title in (("gf", "GROUND FLOOR"), ("ff", "FIRST FLOOR")):
        f = data[fl]
        im = Image.new("RGB", (int((64 + 2 * m) * px), int((40 + 2 * m + 2) * px)), "white")
        d = ImageDraw.Draw(im)
        P = lambda x, z: ((x + m) * px, (z + m + 2) * px)
        d.rectangle([P(0, 0), P(64, 40)], outline=(160, 160, 160))
        for s in f["black_segments"]:
            d.line([P(s[0], s[1]), P(s[2], s[3])], fill=(90, 90, 90), width=1)
        for w in f["walls"]:
            d.polygon([P(*c) for c in w["poly"]], fill=(40, 40, 40))
        for s in f["stair_treads"]:
            d.line([P(s[0], s[1]), P(s[2], s[3])], fill=(40, 90, 220), width=2)
        for b in f["x_boxes"]:
            d.line([P(b[0], b[1]), P(b[2], b[3])], fill=(255, 140, 140), width=2)
            d.line([P(b[0], b[3]), P(b[2], b[1])], fill=(255, 140, 140), width=2)
        for name, x1, x2, z1, z2 in old[fl]:
            d.rectangle([P(x1, z1), P(x2, z2)], outline=(220, 20, 20), width=2)
            d.text((P(x1, z1)[0] + 4, P(x1, z1)[1] + 3), name, fill=(200, 0, 0), font=font)
        d.text((m * px, 8), f"{title}: drawing (dark walls) vs old 3D model (red boxes)", fill=(0, 0, 0), font=big)
        im.save(f"{prefix}-{fl}.png")
        print(f"{prefix}-{fl}.png")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
