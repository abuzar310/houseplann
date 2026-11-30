#!/usr/bin/env python3
"""C: 2.5D move from quality stills + depth (made by cycles_still.py): depth-based parallax for a lateral truck.

usage: python3 warp25d.py OUTDIR SRC_DIR SRC_FRAME [SRC_FRAME2] [--frames 1-72] [--out-w 1280 --out-h 720] [--tau 1.0]

Each source row is treated as a 1D mesh: neighbouring pixels are joined by a segment unless their parallax differs by
more than --tau px at the target position (a depth edge: the mesh tears there and leaves a hole). Segments are
rasterised into the target with linear interpolation of colour and depth and a z-buffer (sub-pixel placement, so the
move is smooth). With two sources (the move's two ends) each fills the other's holes, blended by position; with one
source, holes are filled from the background side of the row (mirrored background texture, softened).
Lateral camera translation b along the camera's X axis: x_target = x_source - f_px * b / z (planar depth z); rows don't move.
"""
import argparse, json, os, sys, time
import numpy as np
import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import move


def load(src_dir, f):
    tag = os.path.join(src_dir, f"still_f{f:04d}")
    img = cv2.imread(tag + ".png", cv2.IMREAD_UNCHANGED)[..., :3][..., ::-1].astype(np.float32) / 65535.0   # RGB
    z = np.load(tag + "_depth.npy").astype(np.float32)
    meta = json.load(open(tag + ".json"))
    z = np.where(np.isfinite(z) & (z > 0), z, 1e4)
    z = np.minimum(z, 1e4)
    # antialiased edge pixels carry foreground colour: let them travel with the foreground (1 px depth erosion)
    z = cv2.erode(z, np.ones((1, 3), np.uint8))     # horizontal only: rows do not move
    return img, z, meta


def warp(img, z, meta, b, tau):
    """forward-rasterise one source to the target camera (offset b metres to the right). Returns rgb, depth, valid."""
    H, WO = z.shape
    f, pad, Wt = meta["f_px"], meta["pad"], meta["W"]
    assert WO == Wt + 2 * pad
    d = f * b / z                                  # parallax (px), positive = moves left
    X = np.arange(WO, dtype=np.float32)[None, :] - d - pad    # target x of each source pixel centre
    xa, xb = X[:, :-1], X[:, 1:]
    da, db = d[:, :-1], d[:, 1:]
    conn = np.abs(da - db) <= tau
    lo, hi = np.minimum(xa, xb), np.maximum(xa, xb)
    rows = np.broadcast_to(np.arange(H)[:, None], xa.shape)
    pix_all, depth_all, col_all = [], [], []
    span = int(np.ceil(np.max(np.where(conn, hi - lo, 0)))) + 1
    for k in range(span + 1):
        p = np.ceil(lo) + k
        m = conn & (p <= hi) & (p >= 0) & (p < Wt)
        if not m.any():
            continue
        yy, ii = np.nonzero(m)
        pp = p[m]
        den = (xb - xa)[m]
        al = np.where(np.abs(den) > 1e-6, (pp - xa[m]) / den, 0.0).astype(np.float32)
        al = np.clip(al, 0, 1)
        zz = z[yy, ii] * (1 - al) + z[yy, ii + 1] * al
        cc = img[yy, ii] * (1 - al)[:, None] + img[yy, ii + 1] * al[:, None]
        pix_all.append(yy * Wt + pp.astype(np.int64))
        depth_all.append(zz)
        col_all.append(cc)
    pix = np.concatenate(pix_all); dep = np.concatenate(depth_all); col = np.concatenate(col_all)
    order = np.lexsort((dep, pix))                 # by pixel, then nearest first
    pix, dep, col = pix[order], dep[order], col[order]
    first = np.ones(len(pix), bool); first[1:] = pix[1:] != pix[:-1]
    rgb = np.zeros((H * Wt, 3), np.float32); zt = np.full(H * Wt, np.inf, np.float32); ok = np.zeros(H * Wt, bool)
    rgb[pix[first]] = col[first]; zt[pix[first]] = dep[first]; ok[pix[first]] = True
    return rgb.reshape(H, Wt, 3), zt.reshape(H, Wt), ok.reshape(H, Wt)


def _bg_run(ok_row, z_row, b, step, zb, W):
    """length of the run of valid pixels starting at boundary pixel b (walking by step) at the boundary's depth layer"""
    r, i = 0, b
    while 0 <= i < W and ok_row[i] and abs(z_row[i] - zb) <= 0.15 * zb:
        r += 1
        i += step
    return r


def fill_rows(rgb, zt, ok):
    """Fill disocclusion holes from their background side, row by row: the hole gets the background texture next to it,
    mirrored (reflected back and forth within the valid background run, never from other holes or the foreground),
    then softened slightly. Holes are revealed background, so the farther neighbour is the source."""
    out = rgb.copy()
    H, W = ok.shape
    filled = ~ok
    for y in np.nonzero(filled.any(1))[0]:
        row_ok, zr_ = ok[y], zt[y]
        holes = np.nonzero(~row_ok)[0]
        br = np.nonzero(np.diff(holes) > 1)[0]
        starts = np.r_[holes[0], holes[br + 1]]; ends = np.r_[holes[br], holes[-1]] + 1
        for a, e in zip(starts, ends):
            n = e - a
            zl = zr_[a - 1] if a > 0 else -1.0
            zr = zr_[e] if e < W else -1.0
            if zl < 0 and zr < 0:
                continue
            left = zl >= zr
            b, step, zb = (a - 1, -1, zl) if left else (e, 1, zr)
            r = max(_bg_run(row_ok, zr_, b, step, zb, W), 1)
            j = np.arange(a, e)
            k = (j - a) if left else ((e - 1) - j)       # distance from the boundary into the hole
            m = k % (2 * r)
            off = np.where(m < r, m, 2 * r - 1 - m)       # reflect back and forth inside the valid background run
            out[y, j] = rgb[y, b + step * off]
    blur = cv2.GaussianBlur(out, (0, 0), 1.5)
    m = cv2.dilate(filled.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    out[m] = blur[m]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("src"); ap.add_argument("frames_src", nargs="+", type=int)
    ap.add_argument("--frames", default="1-72"); ap.add_argument("--out-w", type=int, default=1280)
    ap.add_argument("--out-h", type=int, default=720); ap.add_argument("--tau", type=float, default=1.0)
    ap.add_argument("--prefix", default="c"); ap.add_argument("--masks", default="")
    a = ap.parse_args()
    f0, f1 = (int(v) for v in a.frames.split("-"))
    os.makedirs(a.out, exist_ok=True)
    srcs = [load(a.src, f) for f in a.frames_src]
    stats = []
    t0 = time.time()
    for f in range(f0, f1 + 1):
        ot = move.offset(f)
        res = []
        for img, z, meta in srcs:
            res.append(warp(img, z, meta, ot - meta["offset"], a.tau))
        if len(res) == 1:
            rgb, zt, ok = res[0]
        else:
            (r0, z0, k0), (r1, z1, k1) = res
            o0, o1 = srcs[0][2]["offset"], srcs[1][2]["offset"]
            t = np.clip((ot - o0) / (o1 - o0), 0, 1)
            agree = k0 & k1 & (np.abs(z0 - z1) <= 0.03 * np.minimum(z0, z1))
            w1 = np.where(agree, t, np.where(k1 & (~k0 | (z1 < z0)), 1.0, 0.0)).astype(np.float32)
            rgb = r0 * (1 - w1[..., None]) + r1 * w1[..., None]
            zt = np.where(w1 > 0.5, z1, z0)
            ok = k0 | k1
        hole = ~ok
        stats.append(hole.mean())
        if hole.any():
            rgb = fill_rows(rgb, zt, ok)
        o = np.clip(rgb, 0, 1)
        if o.shape[1] != a.out_w:
            o = cv2.resize(o, (a.out_w, a.out_h), interpolation=cv2.INTER_AREA)
        cv2.imwrite(os.path.join(a.out, f"{a.prefix}_{f:04d}.png"), (o[..., ::-1] * 255 + 0.5).astype(np.uint8))
        if a.masks and f in (1, 37, 72):
            cv2.imwrite(os.path.join(a.masks, f"{a.prefix}_holes_{f:04d}.png"), (hole * 255).astype(np.uint8))
        print(f"frame {f} offset {ot:+.3f} holes {100 * hole.mean():.2f} %  ({time.time() - t0:.1f} s)", flush=True)
    print(f"WARP TOTAL {time.time() - t0:.1f} s for {f1 - f0 + 1} frames; max holes {100 * max(stats):.2f} %")


if __name__ == "__main__":
    main()
