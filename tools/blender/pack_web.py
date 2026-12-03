"""Pack what tools/blender/export_web.py wrote into the files the website loads (public/assets/baked/).

  python3 tools/blender/pack_web.py BAKE_DIR [--dest public/assets/baked] [--quality 94]

Needs numpy and Pillow. For every lightmap group it writes lm_x.webp (full size) and lm_x_s.webp (half size, for
phones), copies house.glb, and writes bake.json (sun, sky, how the light is stored).

How the light is stored: a lightmap holds light / pi for a white surface (Blender's "diffuse light" pass), from
about 0.01 in the darkest corner to 16 in open daylight: far too wide for 8 bits stored plainly. So each channel
holds log2(light / LOW) / STOPS, with a little noise added before rounding so that smooth walls do not band.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

LOW, HIGH = 0.012, 16.0
STOPS = float(np.log2(HIGH / LOW))


def encode(light, rng=None):
    c = np.log2(np.clip(light, LOW, HIGH) / LOW) / STOPS * 255.0
    if rng is not None:
        c = c + rng.uniform(-0.5, 0.5, c.shape)
    return np.clip(np.rint(c), 0, 255).astype(np.uint8)


def halve(a):
    h, w, _ = a.shape
    return a.reshape(h // 2, 2, w // 2, 2, 3).mean(axis=(1, 3))


def fill_holes(light, rounds=4):
    """texels no surface uses are black: give them their lit neighbours' value, so that halving the picture and
    the browser's smoothing do not pull darkness into the edges of every piece"""
    out = light.copy()
    empty = out.sum(axis=2) <= 0
    for _ in range(rounds):
        if not empty.any():
            break
        acc = np.zeros_like(out)
        n = np.zeros(out.shape[:2], dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(out, (dy, dx), axis=(0, 1))
            ok = ~np.roll(empty, (dy, dx), axis=(0, 1))
            acc += sh * ok[..., None]
            n += ok
        got = empty & (n > 0)
        out[got] = acc[got] / n[got][:, None]
        empty = empty & ~got
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--dest", default=str(Path(__file__).resolve().parents[2] / "public/assets/baked"))
    ap.add_argument("--quality", type=int, default=94)
    ap.add_argument("--lossless", action="store_true")
    args = ap.parse_args()
    src, dest = Path(args.src), Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    info = json.loads((src / "bake.json").read_text())
    rng = np.random.default_rng(3)
    maps = {}
    for name, meta in info["lightmaps"].items():
        light = fill_holes(np.load(src / f"{name}.npy").astype(np.float32))
        for suffix, a in (("", light), ("_s", halve(light))):
            f = dest / f"{name}{suffix}.webp"
            if args.lossless:
                Image.fromarray(encode(a)).save(f, "WEBP", lossless=True, quality=100, method=4)
            else:
                Image.fromarray(encode(a, rng)).save(f, "WEBP", quality=args.quality, method=6)
        maps[name] = dict(file=f"{name}.webp", small=f"{name}_s.webp", size=meta["size"])
        print(f"{name}: {meta['size']} px, {(dest / (name + '.webp')).stat().st_size / 1e6:.2f} MB, "
              f"small {(dest / (name + '_s.webp')).stat().st_size / 1e6:.2f} MB")
    shutil.copyfile(src / "house.glb", dest / "house.glb")
    out = dict(hour=info["hour"], sun=info["sun"], sky=info.get("sky"), vc_range=info["vc_range"],
               light=dict(low=LOW, stops=STOPS), lightmaps=maps, materials=info["materials"],
               triangles=sum(info["triangles"].values()))
    (dest / "bake.json").write_text(json.dumps(out, indent=1))
    total = sum(f.stat().st_size for f in dest.iterdir()) / 1e6
    print(f"house.glb {(dest / 'house.glb').stat().st_size / 1e6:.2f} MB; everything in {dest}: {total:.1f} MB")


if __name__ == "__main__":
    sys.exit(main())
