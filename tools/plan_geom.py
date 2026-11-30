"""Shared geometry helpers for the plan tools: wall polygons -> rectangles, and opening candidates."""
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union


def rects(poly):
    """A rectilinear polygon -> axis-aligned rectangles [x1, z1, x2, z2] (grid cells merged in rows, then columns)."""
    P = Polygon(poly)
    xs = sorted(set(round(x, 4) for x, _ in poly))
    zs = sorted(set(round(z, 4) for _, z in poly))
    cells = []
    for i in range(len(zs) - 1):
        run = None
        for j in range(len(xs) - 1):
            inside = P.contains(box(xs[j], zs[i], xs[j + 1], zs[i + 1]).centroid)
            if inside and run is None:
                run = j
            if (not inside or j == len(xs) - 2) and run is not None:
                end = j + 1 if inside else j
                cells.append([xs[run], zs[i], xs[end], zs[i + 1]])
                run = None
    cells.sort(key=lambda r: (r[0], r[2], r[1]))
    out = []
    for r in cells:
        if out and out[-1][0] == r[0] and out[-1][2] == r[2] and abs(out[-1][3] - r[1]) < 1e-6:
            out[-1][3] = r[3]
        else:
            out.append(list(r))
    return out


def wall_rects(floor):
    out = []
    for w in floor["walls"]:
        out += rects(w["poly"])
    return out


def opening_candidates(R, lo=1.5, hi=9.0):
    """From the end of every wall rectangle, look along the wall for the next wall: a gap of lo..hi ft is a
    candidate opening. Returns [axis, a, b, c1, c2]: axis 'x' = the gap runs along X from a to b, with the wall band
    from c1 to c2 in Z (and the other way round for 'z')."""
    union = unary_union([box(*r) for r in R]).buffer(0)
    out = set()
    for x1, z1, x2, z2 in R:
        w, d = x2 - x1, z2 - z1
        if w > d and d <= 1.0:        # wall runs along X
            for end, sign in ((x2, 1), (x1, -1)):
                zc = (z1 + z2) / 2
                if union.contains(Point(end + sign * 0.02, zc)):
                    continue          # the wall carries on into another wall piece: not an end
                ray = LineString([(end + sign * 0.01, zc), (end + sign * hi, zc)])
                hit = ray.intersection(union.boundary)
                if hit.is_empty:
                    continue
                pts = [p.x for p in getattr(hit, "geoms", [hit]) if hasattr(p, "x")]
                if not pts:
                    continue
                other = min(pts) if sign > 0 else max(pts)
                g = abs(other - end)
                if lo <= g <= hi:
                    a, b = sorted((end, other))
                    out.add(("x", round(a, 3), round(b, 3), round(z1, 3), round(z2, 3)))
        elif d > w and w <= 1.0:      # wall runs along Z
            for end, sign in ((z2, 1), (z1, -1)):
                xc = (x1 + x2) / 2
                if union.contains(Point(xc, end + sign * 0.02)):
                    continue
                ray = LineString([(xc, end + sign * 0.01), (xc, end + sign * hi)])
                hit = ray.intersection(union.boundary)
                if hit.is_empty:
                    continue
                pts = [p.y for p in getattr(hit, "geoms", [hit]) if hasattr(p, "y")]
                if not pts:
                    continue
                other = min(pts) if sign > 0 else max(pts)
                g = abs(other - end)
                if lo <= g <= hi:
                    a, b = sorted((end, other))
                    out.add(("z", round(a, 3), round(b, 3), round(x1, 3), round(x2, 3)))
    return sorted(out, key=lambda o: (o[0], o[3], o[1]))
