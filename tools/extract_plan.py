#!/usr/bin/env python3
"""Read the architect's AutoCAD-plotted plan PDF and write its geometry in feet.

    python3 tools/extract_plan.py <GF.pdf> <FF.pdf> [--out plan/extracted.json] [--png plan/check]

The drawings are vector PDFs. Their colours carry meaning:
  black         wall faces (both faces of every wall, with closed ends)
  red           the X marks over open-to-below areas, the stair's handrail lines and arrow
  blue          stair treads (dashed = the flight above the cut)
  cyan          one glazed opening (first floor, bedroom 3 to its sit-out)
  magenta/pink  labels and dimensions (drawn as strokes, not text: read off the sheet)

Scale: the plot rectangle is 64'-0" x 40'-0" on both sheets (written on the drawing). Each sheet is calibrated on its
own (they differ by 0.5 %), and the X and Z scales must agree.

Model coordinates (feet): X = 0 at the plot's left edge, Z = 0 at the plot's top (rear) edge, as the sheet is read.
The compass on the sheet points north to the right, so +X is north and +Z (the front, the road side) is east.

Walls come from noding every black line and taking the faces of the line graph: a face whose thickness (2 x area /
perimeter) is under ~1.1 ft is a wall piece, everything bigger is a space. Openings are the gaps between wall ends.
"""
import argparse
import json
import math
import sys

import pymupdf
from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

PLOT_W, PLOT_D = 64.0, 40.0
COLOURS = {
    "black": (0.0, 0.0, 0.0),
    "red": (1.0, 0.0, 0.0),
    "blue": (0.0, 0.0, 1.0),
    "cyan": (0.0, 1.0, 1.0),
}


def page_segments(path):
    """All straight segments of the page in displayed (rotated) coordinates, grouped by stroke colour."""
    pg = pymupdf.open(path)[0]
    m = pg.rotation_matrix
    out = {}
    for d in pg.get_drawings():
        c = d.get("color")
        if c is None:
            continue
        name = next((k for k, v in COLOURS.items() if all(abs(a - b) < 0.02 for a, b in zip(c, v))), None)
        if not name:
            continue
        for it in d["items"]:
            if it[0] == "l":
                p, q = it[1] * m, it[2] * m
                out.setdefault(name, []).append((p.x, p.y, q.x, q.y))
            elif it[0] == "re":
                r = it[1] * m
                rr = pymupdf.Rect(r)
                for a, b in [((rr.x0, rr.y0), (rr.x1, rr.y0)), ((rr.x1, rr.y0), (rr.x1, rr.y1)),
                             ((rr.x1, rr.y1), (rr.x0, rr.y1)), ((rr.x0, rr.y1), (rr.x0, rr.y0))]:
                    out.setdefault(name, []).append((*a, *b))
    return out


def calibrate(black):
    """The plot rectangle = the longest horizontal and vertical black lines on the drawing's left part."""
    plan = [s for s in black if max(s[0], s[2]) < 700]
    hl = [s for s in plan if abs(s[1] - s[3]) < 0.02]
    vl = [s for s in plan if abs(s[0] - s[2]) < 0.02]
    longest_h = max(abs(s[2] - s[0]) for s in hl)
    longest_v = max(abs(s[3] - s[1]) for s in vl)
    hs = [s for s in hl if abs(abs(s[2] - s[0]) - longest_h) < 0.05]
    vs = [s for s in vl if abs(abs(s[3] - s[1]) - longest_v) < 0.05]
    x0 = min(min(s[0], s[2]) for s in hs); x1 = max(max(s[0], s[2]) for s in hs)
    y0 = min(s[1] for s in hs); y1 = max(s[1] for s in hs)
    sx, sz = (x1 - x0) / PLOT_W, (y1 - y0) / PLOT_D
    if abs(sx - sz) / sx > 0.002:
        sys.exit(f"X and Z scales disagree: {sx:.4f} vs {sz:.4f} pt/ft")
    return {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "scale": (sx + sz) / 2, "plot_v_lines": len(vs)}


def to_ft(seg, cal, snap=1 / 96):
    """Sheet points -> feet, snapped to 1/8 inch (the drawing is dimensioned to 1/2 inch)."""
    s = cal["scale"]
    f = lambda v, o: round(((v - o) / s) / snap) * snap
    return (f(seg[0], cal["x0"]), f(seg[1], cal["y0"]), f(seg[2], cal["x0"]), f(seg[3], cal["y0"]))


def inside_plot(seg, pad=0.05):
    return all(-pad <= v <= PLOT_W + pad for v in (seg[0], seg[2])) and all(-pad <= v <= PLOT_D + pad for v in (seg[1], seg[3]))


def end_caps(segs, tmax=1.05):
    """Close wall ends the drafter left open: two parallel lines that end at the same place, up to ~1 ft apart,
    get a short cap between their ends. Without it the wall's inside leaks into the next room. Door openings
    are at least 2'-6", so they are never closed by this."""
    caps = []
    ends = []
    for a, b, c, d in segs:
        if abs(b - d) < 1e-6:      # horizontal: ends at x = a and x = c, line at z = b
            ends += [("H", a, b), ("H", c, b)]
        elif abs(a - c) < 1e-6:    # vertical: ends at z = b and z = d, line at x = a
            ends += [("V", b, a), ("V", d, a)]
    by = {}
    for o, along, at in ends:
        by.setdefault((o, round(along, 3)), []).append(at)
    for (o, along), ats in by.items():
        ats = sorted(set(round(v, 4) for v in ats))
        for p, q in zip(ats, ats[1:]):
            if 0.2 <= q - p <= tmax:
                caps.append((along, p, along, q) if o == "H" else (p, along, q, along))
    return caps


def faces(segs):
    lines = [LineString([(a, b), (c, d)]) for a, b, c, d in segs + end_caps(segs) if (a, b) != (c, d)]
    noded = unary_union(lines)
    return list(polygonize(noded))


def r3(v):
    return round(v, 4)


def poly_coords(p):
    return [[r3(x), r3(z)] for x, z in list(p.exterior.coords)[:-1]]


def x_boxes(red):
    """Each X is two crossing diagonals: return the bounding box of every crossing pair."""
    diag = [s for s in red if abs(s[0] - s[2]) > 0.3 and abs(s[1] - s[3]) > 0.3]
    used, out = set(), []
    for i, a in enumerate(diag):
        if i in used:
            continue
        la = LineString([(a[0], a[1]), (a[2], a[3])])
        for j in range(i + 1, len(diag)):
            if j in used:
                continue
            b = diag[j]
            if la.crosses(LineString([(b[0], b[1]), (b[2], b[3])])):
                xs = [a[0], a[2], b[0], b[2]]; zs = [a[1], a[3], b[1], b[3]]
                out.append([r3(min(xs)), r3(min(zs)), r3(max(xs)), r3(max(zs))])
                used |= {i, j}
                break
    return out


def floor(path, label):
    segs = page_segments(path)
    cal = calibrate(segs["black"])
    black = [to_ft(s, cal) for s in segs["black"]]
    black = [s for s in black if inside_plot(s)]
    fs = faces(black)
    walls, spaces = [], []
    for p in fs:
        if p.area < 0.01:
            continue
        t = 2 * p.area / p.length
        minx, minz, maxx, maxz = p.bounds
        thin = min(maxx - minx, maxz - minz)
        rec = {"poly": poly_coords(p), "area": r3(p.area), "t": r3(t), "bbox": [r3(minx), r3(minz), r3(maxx), r3(maxz)]}
        (walls if t <= 1.1 else spaces).append(rec)
    red = [to_ft(s, cal) for s in segs.get("red", [])]
    blue = [to_ft(s, cal) for s in segs.get("blue", [])]
    cyan = [to_ft(s, cal) for s in segs.get("cyan", [])]
    return {
        "label": label,
        "calibration": {k: (r3(v) if isinstance(v, float) else v) for k, v in cal.items()},
        "black_segments": [[r3(v) for v in s] for s in black],
        "walls": walls,
        "spaces": spaces,
        "x_boxes": x_boxes([s for s in red if inside_plot(s)]),
        "red_segments": [[r3(v) for v in s] for s in red if inside_plot(s)],
        "stair_treads": [[r3(v) for v in s] for s in blue if inside_plot(s)],
        "cyan_segments": [[r3(v) for v in s] for s in cyan if inside_plot(s)],
    }


def draw(fl, path, px=24):
    from PIL import Image, ImageDraw
    m = 2
    im = Image.new("RGB", (int((PLOT_W + 2 * m) * px), int((PLOT_D + 2 * m) * px)), "white")
    d = ImageDraw.Draw(im)
    P = lambda x, z: ((x + m) * px, (z + m) * px)
    for i, s in enumerate(fl["spaces"]):
        d.polygon([P(*c) for c in s["poly"]], fill=(235, 242, 250), outline=(170, 190, 210))
    for w in fl["walls"]:
        d.polygon([P(*c) for c in w["poly"]], fill=(60, 60, 60))
    for b in fl["x_boxes"]:
        d.rectangle([P(b[0], b[1]), P(b[2], b[3])], outline=(220, 30, 30), width=3)
        d.line([P(b[0], b[1]), P(b[2], b[3])], fill=(220, 30, 30), width=2)
        d.line([P(b[0], b[3]), P(b[2], b[1])], fill=(220, 30, 30), width=2)
    for s in fl["stair_treads"]:
        d.line([P(s[0], s[1]), P(s[2], s[3])], fill=(40, 70, 220), width=2)
    for s in fl["cyan_segments"]:
        d.line([P(s[0], s[1]), P(s[2], s[3])], fill=(0, 180, 200), width=4)
    for i, s in enumerate(fl["spaces"]):
        c = Polygon(s["poly"]).representative_point()
        d.text(P(c.x - 0.4, c.y - 0.3), str(i), fill=(0, 0, 160))
    for x in range(0, 65, 4):
        d.text(P(x - 0.2, -1.6), str(x), fill=(120, 120, 120))
    for z in range(0, 41, 4):
        d.text(P(-1.9, z - 0.2), str(z), fill=(120, 120, 120))
    im.save(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("gf"); ap.add_argument("ff")
    ap.add_argument("--out", default="plan/extracted.json")
    ap.add_argument("--png", default=None, help="prefix for check images")
    a = ap.parse_args()
    data = {"units": "ft", "axes": "X right along the 64 ft side (north), Z down the sheet (east, to the road)",
            "plot": [PLOT_W, PLOT_D], "gf": floor(a.gf, "ground"), "ff": floor(a.ff, "first")}
    json.dump(data, open(a.out, "w"), indent=1)
    for k in ("gf", "ff"):
        f = data[k]
        print(f"{k}: scale {f['calibration']['scale']} pt/ft, {len(f['black_segments'])} wall lines, "
              f"{len(f['walls'])} wall pieces, {len(f['spaces'])} spaces, X boxes {f['x_boxes']}, "
              f"{len(f['stair_treads'])} tread lines, cyan {f['cyan_segments']}")
        if a.png:
            draw(f, f"{a.png}-{k}.png")
