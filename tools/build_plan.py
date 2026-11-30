#!/usr/bin/env python3
"""Turn the geometry read from the drawings (plan/extracted.json) plus the decisions the drawings don't make
(this file) into public/plan.json, which the 3D app builds the house from.

    python3 tools/build_plan.py [--png prefix]

Everything measured comes from the drawings. Everything below marked DECIDED is not on the drawings: the owner's
answers of 2026-11-30 (walkway over the living room with both sides open, seat steps in the cubical sitting, windows
placed by us, modern wood + stone look) or a stated assumption (heights, compound wall, what the single lines are).
"""
import argparse
import json
import sys
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import polygonize, unary_union

sys.path.insert(0, str(Path(__file__).parent))
from plan_geom import opening_candidates, wall_rects  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- DECIDED: heights (ft). Not on the drawings.
# The stair has 12 + 10 tread lines 10" apart, i.e. 13 + 11 = 24 risers; at 5.5" each that is 11'-0" floor to floor.
LEVELS = {"ground": 0.0, "gf": 1.5, "ff": 12.5, "roof": 23.5}
FLOOR_TO_FLOOR = 11.0
SLAB = 0.5
PARAPET = 3.5
DOOR_HEAD = 8.0           # the opening schedule: every door is x 8'-0"
RISERS = (13, 11)

# ---------------------------------------------------------------- what the drawings' single lines and odd pieces are
NOT_WALLS = {
    # stair landing edges (the landing is drawn above the plan cut): built by the stair, not as walls
    "gf": [(25.5, 7.25, 31.5, 7.625), (44.25, 34.5, 51.25, 35.5), (44.25, 35.5, 51.25, 36.5)],
    "ff": [(25.5, 7.25, 34.0, 7.625), (52.0, 4.75, 59.75, 5.75), (52.0, 5.75, 58.75, 6.75),
           (58.75, 5.75, 59.75, 18.75), (57.75, 6.75, 58.75, 18.75)],
}
LOW_WALLS = {   # DECIDED: these 1 ft bands are low walls, not full height
    "gf": [((52.0, 20.0729, 63.5, 21.0729), 4.0, "Pool screen wall"), ((43.25, 31.5, 44.25, 36.5), 1.5, "Porch side wall"),
           ((63.5, 2.75, 64.0, 40.0), 6.5, "Compound wall (north)")],
    "ff": [],
}

# ---------------------------------------------------------------- rooms: a point inside, name, floor finish
ROOMS = {
    "gf": [
        ((2, 10), "Sit-out", "stone_out"), ((2, 28), "Utility", "concrete"),
        ((8.5, 6), "Walk-in wardrobe", "wood"), ((8.5, 15.5), "Master toilet", "bath"),
        ((19, 10), "Master bedroom", "wood"), ((29.5, 12), "Staircase", "granite"),
        ((40, 10), "Bedroom 2", "wood"), ((48.75, 6), "Bedroom 2 toilet", "bath"),
        ((48.75, 14.5), "Bedroom 2 wardrobe", "wood"), ((56, 11), "Swimming pool", "pool"),
        ((62, 11), "Pool corridor", "stone_out"), ((58, 19.6), "Pool deck", "stone_out"),
        ((7, 21.5), "Kitchen", "kitchen"), ((9, 30), "Kitchen", "kitchen"), ((12.4, 21.6), "Store", "kitchen"),
        ((20, 26), "Dining", "marble"), ((20, 35.2), "Pebble court", "pebble"),
        ((34, 28), "Living", "marble"), ((28, 21.5), "Living", "marble"),
        ((28, 30), "Living", "marble"), ((39.6, 30), "Living", "marble"), ((29.5, 5), "Under-stair store", "granite"),
        ((34, 38.5), "Front yard", "lawn"), ((2, 38.2), "Front yard", "lawn"), ((48, 38.5), "Front yard", "lawn"),
        ((47, 21.75), "Indoor garden", "garden"), ((47, 27.75), "Foyer", "marble"),
        ((47.75, 33), "Porch", "granite"), ((58, 30), "Parking", "pavers"),
        ((5, 24), "Kitchen", "kitchen"),
    ],
    "ff": [
        ((2, 10), "Sit-out", "stone_out"),
        ((8.5, 6), "Walk-in wardrobe", "wood"), ((8.5, 15.5), "Master toilet", "bath"),
        ((19, 10), "Master bedroom", "wood"),
        ((40, 10), "Bedroom 2", "wood"), ((48.75, 6), "Bedroom 2 toilet", "bath"),
        ((48.75, 14.5), "Bedroom 2 wardrobe", "wood"), ((55, 12), "Cubical sitting", "wood"),
        ((40, 21.75), "Corridor", "marble"), ((22.6, 27), "Corridor", "marble"), ((28, 21.75), "Corridor", "marble"),
        ((57, 26), "Family lounge", "wood"), ((53, 36), "Balcony", "stone_out"),
        ((12, 30), "Bedroom 3", "wood"), ((8.75, 21.6), "Bedroom 3 toilet", "bath"),
        ((16.4, 21.6), "Bedroom 3 wardrobe", "wood"), ((12, 38.2), "Bedroom 3 sit-out", "stone_out"),
        ((22.6, 36), "Gym", "rubber"), ((34.1, 30), "Walkway", "marble"),
        ((47, 21.75), "Corridor", "marble"),
    ],
}
# lines that split one open area into named parts (no wall there): the front yard, the gym's end of its passage
SEPARATORS = {
    "gf": [(0, 36.5, 4.0, 36.5), (43.25, 36.5, 51.25, 36.5), (51.25, 36.5, 52.0, 36.5), (52.0, 36.5, 52.0, 40.0)],
    "ff": [(20.125, 31.5, 25.125, 31.5)],
}
# areas with no floor on that level (open to below or open to the sky)
VOIDS = {
    "gf": [],
    "ff": [((25.5, 24.375, 31.5, 35.75), "Open to living below"), ((36.75, 24.375, 42.5, 35.75), "Open to living below"),
           ((42.875, 24.375, 51.25, 30.75), "Double-height foyer"), ((25.5, 2.75, 34.0, 16.42), "Stair"),
           ((0.0, 19.125, 4.0, 40.0), "Open to sky (utility below)"), ((62.5, 2.75, 64.0, 30.75), "Open"),
           ((25.5, 36.5, 42.5, 40.0), "Front planter ledge")],
}
# railings (x1, z1, x2, z2) at the edges of the voids, the walkway and the open sides of balconies
RAILINGS = {
    "gf": [],
    "ff": [(25.5, 24.375, 31.5, 24.375), (36.75, 24.375, 42.5, 24.375), (42.875, 24.375, 51.25, 24.375),
           (31.5, 24.375, 31.5, 35.75), (36.75, 24.375, 36.75, 35.75),
           (0.0, 2.75, 0.0, 18.75), (4.75, 40.0, 19.75, 40.0), (43.25, 40.0, 64.0, 40.0), (64.0, 31.5, 64.0, 40.0),
           (29.0, 16.42, 34.0, 16.42)],
}

# ---------------------------------------------------------------- openings: candidate gaps -> what they are
# Each entry: (floor, axis, a, b) as found in the drawing -> kind. Kinds: door, door2 (double), glass (sliding glass
# door), passage (no door, beam over it), window (the single-line openings), skip (not an opening).
OPENING_KIND = {
    ("gf", "x", 31.5, 34.0): "skip", ("gf", "x", 46.25, 48.75): "door", ("gf", "x", 7.5, 10.0): "door",
    ("gf", "x", 22.125, 25.125): "door", ("gf", "x", 25.5, 34.0): "passage", ("gf", "x", 4.75, 9.75): "passage",
    ("gf", "x", 12.25, 14.75): "door", ("gf", "x", 45.25, 51.25): "main", ("gf", "z", 9.625, 12.375): "glass_side",
    ("gf", "z", 19.125, 22.125): "door", ("gf", "z", 24.5, 30.75): "passage", ("gf", "z", 19.125, 24.375): "passage",
    ("gf", "z", 15.75, 18.75): "door", ("gf", "z", 16.25, 18.75): "door",
    ("ff", "x", 59.75, 61.75): "skip", ("ff", "x", 46.25, 48.75): "door", ("ff", "x", 7.5, 10.0): "door",
    ("ff", "x", 22.125, 25.125): "door", ("ff", "x", 34.375, 37.375): "door", ("ff", "x", 52.0, 55.0): "door",
    ("ff", "x", 16.75, 19.75): "door", ("ff", "x", 9.75, 14.75): "glass", ("ff", "z", 9.375, 12.375): "glass_side",
    ("ff", "z", 21.625, 24.125): "door", ("ff", "z", 24.5, 27.5): "door", ("ff", "z", 19.125, 24.375): "passage",
    ("ff", "z", 16.25, 18.75): "door",
}
# the master wardrobe -> bedroom openings (3') are doorless passages in the drawing's style
PASSAGE_HEAD = 8.0

# ---------------------------------------------------------------- DECIDED: windows (the drawings have none)
# (floor, wall rect it sits in (any point inside), along-axis start, end, type). Sizes from the schedule:
# W 8x8, W1 6x8, W2 6x6, W3 5x6, W4 5x3, V 3x2 (width x height). Sill/head: head at 8 ft like the doors.
WIN_TYPES = {"W": (0.0, 8.0), "W1": (0.0, 8.0), "W2": (2.0, 8.0), "W3": (2.0, 8.0), "W4": (5.0, 8.0), "V": (6.0, 8.0)}
WINDOWS = [
    ("gf", (19, 2.4), 16.125, 22.125, "W2", "Master bedroom, rear"),
    ("gf", (40, 2.4), 37.125, 43.125, "W2", "Bedroom 2, rear"),
    ("gf", (48.75, 2.4), 47.25, 50.25, "V", "Bedroom 2 toilet, rear"),
    ("gf", (4.4, 15), 14.25, 17.25, "V", "Master toilet, side"),
    ("gf", (4.4, 30), 27.25, 32.25, "W4", "Kitchen, over the counter"),
    ("gf", (9, 36.1), 6.75, 12.75, "W2", "Kitchen, front"),
    ("gf", (34, 36.1), 27.5, 40.5, "W", "Living, front glass (13 ft, suggestion)"),
    ("gf", (29, 2.4), 27.0, 32.0, "W3", "Under the stair landing, rear"),
    ("ff", (19, 2.4), 16.125, 22.125, "W2", "Master bedroom, rear"),
    ("ff", (40, 2.4), 37.125, 43.125, "W2", "Bedroom 2, rear"),
    ("ff", (48.75, 2.4), 47.25, 50.25, "V", "Bedroom 2 toilet, rear"),
    ("ff", (4.4, 15), 14.25, 17.25, "V", "Master toilet, side"),
    ("ff", (56, 2.4), 53.875, 59.875, "W2", "Cubical sitting, rear"),
    ("ff", (62.1, 25), 21.875, 27.875, "W1", "Family lounge, side"),
    ("ff", (4.4, 30), 27.125, 33.125, "W2", "Bedroom 3, side"),
    ("ff", (4.4, 21.5), 20.125, 23.125, "V", "Bedroom 3 toilet, side"),
    ("ff", (22.6, 39.6), 20.625, 24.625, "W3", "Gym, front"),
    ("ff", (34, 36.1), 27.5, 40.5, "W", "Living (double height), front glass (13 ft, suggestion)"),
    ("ff", (29, 2.4), 27.0, 32.0, "W3", "Stair, rear"),
]
GLASS_WALLS = [   # (floor, x1, z1, x2, z2, kind): single lines that become glass
    ("gf", 15.125, 32.75, 25.125, 32.75, "slider"),    # dining <-> pebble court
    ("gf", 42.5, 19.125, 42.5, 24.375, "fixed"),       # living <-> indoor garden
]


def r3(v):
    return round(v, 4)


def build_floor(ex, key):
    fl = ex[key]
    R = wall_rects(fl)
    nw = [tuple(map(r3, r)) for r in NOT_WALLS[key]]
    low = {tuple(map(r3, r)): (h, n) for r, h, n in LOW_WALLS[key]}
    walls, lows = [], []
    for r in R:
        t = tuple(map(r3, r))
        if any(all(abs(a - b) < 0.01 for a, b in zip(t, n)) for n in nw):
            continue
        hit = next((v for k, v in low.items() if all(abs(a - b) < 0.01 for a, b in zip(t, k))), None)
        if hit:
            lows.append({"r": list(t), "h": hit[0], "name": hit[1]})
        else:
            walls.append(list(t))

    cands = opening_candidates(R)
    openings = []
    for ax, a, b, c1, c2 in cands:
        kind = OPENING_KIND.get((key, ax, a, b))
        if kind is None:
            print(f"  {key}: unclassified opening {ax} {a}..{b} band {c1}..{c2}", file=sys.stderr)
            continue
        if kind == "skip":
            continue
        openings.append({"axis": ax, "a": a, "b": b, "band": [c1, c2], "kind": kind, "w": r3(b - a)})

    # rooms: faces of the line drawing with every opening closed
    lines = [LineString([(s[0], s[1]), (s[2], s[3])]) for s in fl["black_segments"]]
    for o in openings + [{"axis": ax, "a": a, "b": b, "band": [c1, c2]} for ax, a, b, c1, c2 in cands]:
        m = (o["band"][0] + o["band"][1]) / 2
        lines.append(LineString([(o["a"], m), (o["b"], m)]) if o["axis"] == "x" else LineString([(m, o["a"]), (m, o["b"])]))
    for v, _ in VOIDS[key]:
        lines.append(box(*v).exterior)
    for x1, z1, x2, z2 in SEPARATORS[key]:
        lines.append(LineString([(x1, z1), (x2, z2)]))
    lines.append(box(0, 0, 64, 40).exterior)
    wall_u = unary_union([box(*r) for r in R])
    gaps_u = unary_union([box(a, c1, b, c2) if ax == "x" else box(c1, a, c2, b) for ax, a, b, c1, c2 in cands])
    faces = [f for f in polygonize(unary_union(lines)) if f.area > 0.5 and not wall_u.buffer(0.01).contains(f)]
    rooms = []
    seen = set()
    void_u = unary_union([box(*v) for v, _ in VOIDS[key]]) if VOIDS[key] else None
    for (px, pz), name, finish in ROOMS[key]:
        f = next((f for f in faces if f.contains(Point(px, pz))), None)
        if f is None:
            print(f"  {key}: no face at {px},{pz} for {name}", file=sys.stderr)
            continue
        if void_u is not None and void_u.buffer(0.01).contains(f):
            print(f"  {key}: {name} is inside a void, skipped", file=sys.stderr)
            continue
        if f.wkt in seen:
            continue
        seen.add(f.wkt)
        f = f.difference(wall_u).buffer(0)
        if f.geom_type == "MultiPolygon":
            f = max(f.geoms, key=lambda g: g.area)
        # sizes inside the walls: leave out the door gaps (the floor runs into them, the size is wall to wall)
        core = f.difference(gaps_u).buffer(0)
        if core.geom_type == "MultiPolygon":
            core = max(core.geoms, key=lambda g: g.area)
        x1, z1, x2, z2 = core.bounds
        rooms.append({"name": name, "finish": finish, "label": [px, pz], "poly": [[r3(x), r3(z)] for x, z in list(f.exterior.coords)[:-1]],
                      "holes": [[[r3(x), r3(z)] for x, z in list(h.coords)[:-1]] for h in f.interiors],
                      "w": r3(x2 - x1), "d": r3(z2 - z1), "area": r3(core.area),
                      "rect": abs(core.area - (x2 - x1) * (z2 - z1)) < 1.0})

    # sizes the drawing writes for rooms whose floor is split by built-ins (the seat steps)
    for rm in rooms:
        if key == "ff" and rm["name"] == "Cubical sitting":
            rm["w"], rm["d"], rm["rect"] = 9.75, 16.0, True
    windows = []
    for wk, (px, pz), a, b, typ, note in WINDOWS:
        if wk != key:
            continue
        r = next((r for r in walls if r[0] - 0.01 <= px <= r[2] + 0.01 and r[1] - 0.01 <= pz <= r[3] + 0.01), None)
        if r is None:
            print(f"  {key}: no wall for window {note}", file=sys.stderr)
            continue
        ax = "x" if (r[2] - r[0]) >= (r[3] - r[1]) else "z"
        sill, head = WIN_TYPES[typ]
        windows.append({"axis": ax, "a": a, "b": b, "band": [r[1], r[3]] if ax == "x" else [r[0], r[2]],
                        "sill": sill, "head": head, "type": typ, "note": note})

    glass = [{"line": [x1, z1, x2, z2], "kind": k} for f, x1, z1, x2, z2, k in GLASS_WALLS if f == key]
    fixtures = []
    if key in ("gf", "ff"):
        fixtures += [{"kind": "closet", "r": [4.75, 2.75, 6.75, 9.625 if key == "gf" else 9.375]},
                     {"kind": "closet", "r": [10.75, 2.75, 12.75, 9.625 if key == "gf" else 9.375]}]
    if key == "gf":
        fixtures += [{"kind": "pool", "r": [52.0, 2.75, 60.5, 19.0729]},
                     {"kind": "steps", "r": [44.25, 34.5, 51.25, 36.5], "dir": "+z", "n": 2},
                     {"kind": "court", "r": [15.125, 32.75, 25.125, 37.75]},
                     {"kind": "garden", "r": [42.875, 19.125, 51.25, 24.375]}]
    if key == "ff":
        fixtures += [{"kind": "planter", "r": [25.5, 36.5, 42.5, 40.0]}]
        fixtures += [{"kind": "seats", "tiers": [
            {"h": 1.5, "parts": [[52.0, 2.75, 61.75, 4.75], [59.75, 4.75, 61.75, 18.75]]},
            {"h": 1.0, "parts": [[52.0, 4.75, 59.75, 5.75], [58.75, 5.75, 59.75, 18.75]]},
            {"h": 0.5, "parts": [[52.0, 5.75, 58.75, 6.75], [57.75, 6.75, 58.75, 18.75]]}]}]
    return {"walls": walls, "low_walls": lows, "openings": openings, "windows": windows, "glass": glass,
            "rooms": rooms, "fixtures": fixtures, "voids": [{"r": list(v), "name": n} for v, n in VOIDS[key]],
            "railings": RAILINGS[key], "x_marks": fl["x_boxes"]}


def footprint(floor, extra=()):
    """Outline of a floor: its walls and rooms with every inner hole filled (closets, seat steps). Voids are cut later."""
    polys = [box(*r) for r in floor["walls"]] + [Polygon(rm["poly"]) for rm in floor["rooms"]] + [box(*e) for e in extra]
    u = unary_union(polys).buffer(0.01).buffer(-0.01)
    return unary_union([Polygon(g.exterior) for g in getattr(u, "geoms", [u])])


def as_rings(geom):
    gs = getattr(geom, "geoms", [geom])
    return [{"outer": [[r3(x), r3(z)] for x, z in list(g.exterior.coords)[:-1]],
             "holes": [[[r3(x), r3(z)] for x, z in list(h.coords)[:-1]] for h in g.interiors]} for g in gs if g.area > 0.2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", default=None)
    a = ap.parse_args()
    ex = json.load(open(ROOT / "plan/extracted.json"))
    gf, ff = build_floor(ex, "gf"), build_floor(ex, "ff")
    # the ground floor slab: everything built, plus the porch; the first floor slab: its footprint minus the voids
    gf_out = {"Parking", "Pool corridor", "Pool deck", "Utility", "Sit-out", "Swimming pool", "Pebble court", "Porch",
              "Front yard"}
    gf_slab = footprint({"walls": gf["walls"], "rooms": [r for r in gf["rooms"] if r["name"] not in gf_out]})
    ff_slab = footprint(ff).difference(unary_union([box(*v["r"]) for v in ff["voids"]]))
    roofed = {"Balcony", "Bedroom 3 sit-out", "Sit-out"}
    roof = footprint({"walls": ff["walls"], "rooms": [r for r in ff["rooms"] if r["name"] not in roofed]},
                     extra=[v["r"] for v in ff["voids"] if v["name"] in ("Open to living below", "Double-height foyer")])
    roof = roof.difference(box(25.5, 2.75, 34.0, 18.75))
    stair = {"x_up": [25.5, 29.0], "x_down": [30.5, 34.0], "tread": 10 / 12, "first_nosing_z": 17.25,
             "landing": [25.5, 2.75, 34.0, 7.625], "risers": RISERS, "down_last_nosing_z": 15.58,
             "well": [29.0, 30.5]}
    plan = {
        "source": "GF/FF PLAN OPT 01 (Vinay Consultancy, drawn by Nikitha), read from the vector PDFs; see plan/PROBLEMS.md",
        "units": "ft", "axes": {"x": "north (right on the sheet)", "z": "east, to the road (down on the sheet)"},
        "plot": [64, 40], "levels": LEVELS, "floor_to_floor": FLOOR_TO_FLOOR, "slab": SLAB, "parapet": PARAPET,
        "door_head": DOOR_HEAD, "passage_head": PASSAGE_HEAD,
        "floors": {"gf": gf, "ff": ff},
        "slabs": {"gf": as_rings(gf_slab), "ff": as_rings(ff_slab), "roof": as_rings(roof)},
        "stair": stair,
        "stair_room": [25.125, 2.0, 34.375, 19.125],
    }
    out = ROOT / "public/plan.json"
    out.parent.mkdir(exist_ok=True)
    json.dump(plan, open(out, "w"), indent=1)
    for k in ("gf", "ff"):
        f = plan["floors"][k]
        print(f"{k}: {len(f['walls'])} walls, {len(f['low_walls'])} low walls, {len(f['openings'])} openings, "
              f"{len(f['windows'])} windows, {len(f['rooms'])} rooms")
    print("slabs:", {k: len(v) for k, v in plan["slabs"].items()})
    if a.png:
        draw(plan, a.png)


def draw(plan, prefix):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    colours = {"lawn": (150, 190, 120), "wood": (214, 178, 130), "bath": (190, 215, 230), "marble": (236, 232, 222), "kitchen": (225, 215, 190),
               "granite": (170, 170, 170), "stone_out": (205, 200, 185), "concrete": (200, 200, 200), "pool": (120, 190, 230),
               "pebble": (190, 185, 170), "garden": (150, 200, 130), "pavers": (185, 175, 160), "rubber": (120, 120, 130)}
    for k in ("gf", "ff"):
        f = plan["floors"][k]
        px, m = 26, 2
        im = Image.new("RGB", (int(68 * px), int(44 * px)), "white")
        d = ImageDraw.Draw(im)
        P = lambda x, z: ((x + m) * px, (z + m) * px)
        for ring in plan["slabs"][k]:
            d.polygon([P(*c) for c in ring["outer"]], fill=(245, 245, 245), outline=(200, 200, 200))
        for rm in f["rooms"]:
            d.polygon([P(*c) for c in rm["poly"]], fill=colours.get(rm["finish"], (230, 230, 230)))
        for v in f["voids"]:
            d.rectangle([P(v["r"][0], v["r"][1]), P(v["r"][2], v["r"][3])], outline=(220, 60, 60), width=2)
        for w in f["walls"]:
            d.rectangle([P(w[0], w[1]), P(w[2], w[3])], fill=(40, 40, 40))
        for w in f["low_walls"]:
            d.rectangle([P(*w["r"][:2]), P(*w["r"][2:])], fill=(120, 120, 120))
        for o in f["openings"]:
            c = {"door": (0, 150, 70), "main": (150, 60, 0), "glass": (0, 170, 210), "glass_side": (0, 170, 210), "passage": (200, 200, 0)}[o["kind"]]
            if o["axis"] == "x":
                d.rectangle([P(o["a"], o["band"][0]), P(o["b"], o["band"][1])], fill=c)
            else:
                d.rectangle([P(o["band"][0], o["a"]), P(o["band"][1], o["b"])], fill=c)
        for w in f["windows"]:
            if w["axis"] == "x":
                d.rectangle([P(w["a"], w["band"][0]), P(w["b"], w["band"][1])], fill=(80, 160, 255))
            else:
                d.rectangle([P(w["band"][0], w["a"]), P(w["band"][1], w["b"])], fill=(80, 160, 255))
        for r in f["railings"]:
            d.line([P(r[0], r[1]), P(r[2], r[3])], fill=(150, 80, 200), width=3)
        for rm in f["rooms"]:
            x, z = rm["label"]
            d.text(P(x - 2, z - 0.4), rm["name"], fill=(0, 0, 0), font=font)
        im.save(f"{prefix}-{k}.png")


if __name__ == "__main__":
    main()
