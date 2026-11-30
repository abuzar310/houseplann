#!/usr/bin/env python3
"""Check the extracted plan against the dimensions written on the drawings, and the old model against both.

    python3 tools/check_dims.py [plan/extracted.json]

Each written dimension is probed from a point inside the room: the clear distance between the nearest wall faces
on either side (along X for a width, along Z for a depth). The drawing's note says "do not measure the drawing,
follow the dimensions mentioned", so a written dimension wins wherever the two disagree.
"""
import json
import re
import sys

# floor, room, axis, probe point (x, z) in feet, written dimension (read off the sheets)
WRITTEN = [
    ("gf", "Master bedroom", "x", (19, 6.5), "12'-0\""),
    ("gf", "Master bedroom", "z", (19, 10), "16'-0\""),
    ("gf", "Master toilet", "x", (8.5, 16), "8'-0\""),
    ("gf", "Master toilet", "z", (5.9, 16), "6'-0\""),
    ("gf", "Master walk-in wardrobe", "z", (11.75, 8), "9'-7½\"", "walls"),
    ("gf", "Sit-out (left side)", "x", (2, 15.4), "4'-0\""),
    ("gf", "Stair top landing", "z", (27, 5), "4'-6\""),
    ("gf", "Stair well", "x", (30, 5), "8'-6\""),
    ("gf", "Bedroom 2", "x", (40, 10), "11'-6\""),
    ("gf", "Bedroom 2", "z", (40, 10), "16'-0\""),
    ("gf", "Bedroom 2 toilet", "x", (48.5, 5), "5'-0\""),
    ("gf", "Bedroom 2 toilet", "z", (50.1, 5), "7'-6\""),
    ("gf", "Bedroom 2 wardrobe", "z", (50, 15), "8'-1½\""),
    ("gf", "Small room by the kitchen", "z", (12, 22), "5'-0\""),
    ("gf", "Kitchen", "x", (9, 32.8), "10'-0\""),
    ("gf", "Kitchen", "z", (11.85, 30), "11'-3\""),
    ("gf", "Dining", "x", (20, 24.45), "10'-0\""),
    ("gf", "Dining", "z", (18.86, 30), "13'-7½\""),
    ("gf", "Pebble court", "z", (20, 37), "5'-0\""),
    ("gf", "Living", "x", (34, 32.8), "17'-0\"", "walls+"),
    ("gf", "Living", "z", (34, 28), "16'-7½\""),
    ("gf", "Indoor garden", "z", (47, 22), "5'-3\""),
    ("gf", "Parking", "x", (58, 30), "11'-6\""),
    ("gf", "Parking (to the plot line)", "z", (58, 30), "18'-11\""),
    ("ff", "Master bedroom", "x", (19, 6.5), "12'-0\""),
    ("ff", "Master bedroom", "z", (19, 10), "16'-0\""),
    ("ff", "Bedroom 2", "x", (40, 10), "11'-6\""),
    ("ff", "Bedroom 2 toilet", "x", (48.5, 5), "5'-0\""),
    ("ff", "Bedroom 3", "x", (12, 30), "15'-0\""),
    ("ff", "Bedroom 3", "z", (7.8, 30), "11'-3\""),
    ("ff", "Bedroom 3 toilet", "x", (8, 21.5), "8'-0\""),
    ("ff", "Bedroom 3 toilet", "z", (8, 21.5), "5'-0\""),
    ("ff", "Bedroom 3 wardrobe", "x", (16, 21), "6'-7½\""),
    ("ff", "Gym", "x", (22, 37), "5'-0\""),
    ("ff", "Corridor", "z", (40, 21.5), "5'-3\""),
    ("ff", "Cubical sitting", "x", (56, 3.5), "9'-9\""),
    ("ff", "Cubical sitting", "z", (60.7, 12), "16'-0\""),
    ("ff", "Family lounge", "x", (57, 26), "9'-9\""),
    ("ff", "Family lounge", "z", (60.4, 26), "11'-7½\""),
    ("ff", "Balcony (to the plot line)", "x", (50, 36.2), "20'-9\""),
    ("ff", "Balcony (to the plot line)", "z", (50, 36), "8'-6\""),
]

# The old model's rectangles for the same rooms (src/house/data/rooms.js before the remake)
OLD = {
    ("gf", "Master bedroom"): (13, 25, 2, 19), ("gf", "Master toilet"): (4, 13, 13, 19),
    ("gf", "Master walk-in wardrobe"): (4, 13, 2, 13), ("gf", "Bedroom 2"): (34, 46, 2, 19),
    ("gf", "Bedroom 2 toilet"): (46, 52, 2, 8), ("gf", "Bedroom 2 wardrobe"): (46, 52, 8, 19),
    ("gf", "Kitchen"): (4, 16, 19, 36.5), ("gf", "Dining"): (16, 25, 19, 36.5),
    ("gf", "Pebble court"): (16, 25, 36.5, 39.5), ("gf", "Living"): (25, 42, 19, 36.5),
    ("gf", "Indoor garden"): (42, 52, 19, 24.4), ("gf", "Parking"): (52, 64, 20, 36.5),
    ("gf", "Sit-out (left side)"): (0, 4, 2, 19),
    ("ff", "Master bedroom"): (13, 25, 2, 19), ("ff", "Bedroom 2"): (34, 46, 2, 19),
    ("ff", "Bedroom 2 toilet"): (46, 52, 2, 9.5), ("ff", "Bedroom 3"): (4, 19, 24, 36.5),
    ("ff", "Bedroom 3 toilet"): (4, 12, 19, 24), ("ff", "Bedroom 3 wardrobe"): (12, 19, 19, 24),
    ("ff", "Gym"): (19, 25, 31, 36.5), ("ff", "Corridor"): (19, 25, 19, 31),
    ("ff", "Cubical sitting"): (52, 62, 2, 18.5), ("ff", "Family lounge"): (52, 62, 18.5, 31),
    ("ff", "Balcony"): (25, 52, 31, 39.5),
}


def ft(s):
    m = re.match(r"(\d+)'-(\d+)(½)?\"", s)
    return int(m[1]) + (int(m[2]) + (0.5 if m[3] else 0)) / 12


def fmt(v):
    inches = round(v * 12 * 2) / 2
    f, i = divmod(inches, 12)
    i_s = (str(int(i)) if i == int(i) else f"{int(i)}½")
    return f"{int(f)}'-{i_s}\""


def clear(segs, axis, p):
    """Distance between the nearest wall faces on both sides of p along the axis."""
    x, z = p
    lo, hi = -1e9, 1e9
    for a, b, c, d in segs:
        if axis == "x" and abs(a - c) < 1e-6 and min(b, d) - 1e-6 <= z <= max(b, d) + 1e-6:
            if a < x: lo = max(lo, a)
            elif a > x: hi = min(hi, a)
        if axis == "z" and abs(b - d) < 1e-6 and min(a, c) - 1e-6 <= x <= max(a, c) + 1e-6:
            if b < z: lo = max(lo, b)
            elif b > z: hi = min(hi, b)
    return hi - lo


def wall_faces(fl, keep_single=False):
    """Edges of the wall pieces only; with keep_single, also single lines that bound no wall (void edges)."""
    out = []
    for w in fl["walls"]:
        pts = w["poly"] + w["poly"][:1]
        out += [[*a, *b] for a, b in zip(pts, pts[1:])]
    if keep_single:
        out += [s for s in fl["black_segments"] if abs(s[0] - s[2]) < 1e-6 and 42 < s[0] < 43]
    return out


def main():
    data = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "plan/extracted.json"))
    worst = 0
    rows = []
    for fl, room, axis, p, written, *mode in WRITTEN:
        segs = data[fl]["black_segments"]
        if mode:   # the dimension spans single lines inside the room (void edges, seat tiers): use wall faces only
            segs = wall_faces(data[fl], keep_single=(mode[0] == "walls+"))
        # dimensions to the plot line count the plot line as a face
        if "plot line" in room:
            segs = segs + [[0, 40, 64, 40], [64, 0, 64, 40]]
        m = clear(segs, axis, p)
        w = ft(written)
        err = (m - w) * 12
        worst = max(worst, abs(err))
        old = OLD.get((fl, room.replace(" (to the plot line)", "")))
        old_v = (old[1] - old[0]) if (old and axis == "x") else ((old[3] - old[2]) if old else None)
        rows.append((fl.upper(), room, "width" if axis == "x" else "depth", written, fmt(m), f"{err:+.1f}",
                     fmt(old_v) if old_v else "-", f"{(old_v - w) * 12:+.0f}" if old_v else "-"))
    hdr = ("Floor", "Room", "", "Drawing says", "Lines measure", "Diff (in)", "Old model", "Old off by (in)")
    widths = [max(len(str(r[i])) for r in rows + [hdr]) for i in range(len(hdr))]
    for r in [hdr] + rows:
        print("  ".join(str(v).ljust(widths[i]) for i, v in enumerate(r)))
    print(f"\nworst difference between the lines and the written dimensions: {worst:.1f} in")


if __name__ == "__main__":
    main()
