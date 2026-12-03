"""Pack what tools/blender/export_web.py wrote into the files the website loads (public/assets/baked/).

  python3 tools/blender/pack_web.py BAKE_DIR [--dest public/assets/baked] [--quality 94] [--lossless] [--no-squeeze]

Needs numpy and Pillow; Node (npx) for the smaller house.glb. For every lightmap group it writes lm_x.webp (full
size) and lm_x_s.webp (half size, for phones), then house.glb and bake.json (sun, sky, the rooms' light-meter
readings, how the light is stored).

How the light is stored: a lightmap holds light / pi for a white surface (Blender's "diffuse light" pass), from
about 0.01 in the darkest corner to 16 in open daylight: far too wide for 8 bits stored plainly. So each channel
holds log2(light / LOW) / STOPS, with a little noise added before rounding so that smooth walls do not band.
"""
import argparse
import json
import shutil
import subprocess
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


def spread(light, valid, rounds):
    """texels outside `valid` take the average of their valid neighbours, a ring per round: the gaps between the
    pieces of a lightmap must hold the pieces' own light, or the browser's smoothing pulls darkness into every edge"""
    out = np.where(valid[..., None], light, 0.0).astype(np.float32)
    have = valid.copy()
    for _ in range(rounds):
        if have.all():
            break
        acc = np.zeros_like(out)
        n = np.zeros(have.shape, dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            ok = np.roll(have, (dy, dx), axis=(0, 1))
            acc += np.roll(out, (dy, dx), axis=(0, 1)) * ok[..., None]
            n += ok
        got = ~have & (n > 0)
        out[got] = acc[got] / n[got][:, None]
        have |= got
    return out


def halve(light, valid):
    """half size for phones: each texel is the average of the valid ones among its four, then the gaps are filled"""
    h, w, _ = light.shape
    v = valid.reshape(h // 2, 2, w // 2, 2).astype(np.float32)
    total = (light.reshape(h // 2, 2, w // 2, 2, 3) * v[..., None]).sum(axis=(1, 3))
    n = v.sum(axis=(1, 3))
    ok = n > 0
    out = np.zeros_like(total)
    out[ok] = total[ok] / n[ok][:, None]
    return spread(out, ok, 6)


def squeeze(src, dest, skip):
    """house.glb with its numbers stored in fewer bits (glTF Transform, from npm): about 30 % smaller, looks the
    same. The light per vertex needs 16 bits. Without Node the file is copied as it is."""
    if not skip and shutil.which("npx"):
        cmd = ["npx", "--yes", "@gltf-transform/cli@4.5.1", "meshopt", str(src), str(dest), "--level", "high",
               "--quantize-color", "16", "--quantize-texcoord", "14", "--quantize-position", "14"]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=900)
            print(f"house.glb: {src.stat().st_size / 1e6:.2f} MB -> {dest.stat().st_size / 1e6:.2f} MB")
            return
        except (subprocess.SubprocessError, OSError) as e:
            print(f"glTF Transform did not run ({type(e).__name__}): house.glb is copied as it is")
    shutil.copyfile(src, dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--dest", default=str(Path(__file__).resolve().parents[2] / "public/assets/baked"))
    ap.add_argument("--quality", type=int, default=94)
    ap.add_argument("--lossless", action="store_true", help="lightmaps without lossy compression (4x the size)")
    ap.add_argument("--no-squeeze", action="store_true", help="copy house.glb as it is")
    args = ap.parse_args()
    src, dest = Path(args.src), Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    info = json.loads((src / "bake.json").read_text())
    rng = np.random.default_rng(3)
    maps = {}
    for name, meta in info["lightmaps"].items():
        data = np.load(src / f"{name}.npy").astype(np.float32)
        light = data[..., :3]
        valid = data[..., 3] > 0.5 if data.shape[2] > 3 else light.sum(axis=2) > 0
        for suffix, a in (("", spread(light, light.sum(axis=2) > 0, 4)), ("_s", halve(light, valid))):
            f = dest / f"{name}{suffix}.webp"
            if args.lossless:
                Image.fromarray(encode(a)).save(f, "WEBP", lossless=True, quality=100, method=4)
            else:
                Image.fromarray(encode(a, rng)).save(f, "WEBP", quality=args.quality, method=6)
        maps[name] = dict(file=f"{name}.webp", small=f"{name}_s.webp", size=meta["size"])
        print(f"{name}: {meta['size']} px, {(dest / (name + '.webp')).stat().st_size / 1e6:.2f} MB, "
              f"small {(dest / (name + '_s.webp')).stat().st_size / 1e6:.2f} MB")
    squeeze(src / "house.glb", dest / "house.glb", args.no_squeeze)
    out = dict(hour=info["hour"], sun=info["sun"], sky=info.get("sky"), vc_range=info["vc_range"],
               light=dict(low=LOW, stops=STOPS), lightmaps=maps, rooms=info.get("rooms"), materials=info["materials"],
               triangles=sum(info["triangles"].values()))
    (dest / "bake.json").write_text(json.dumps(out, indent=1))
    total = sum(f.stat().st_size for f in dest.iterdir()) / 1e6
    print(f"house.glb {(dest / 'house.glb').stat().st_size / 1e6:.2f} MB; everything in {dest}: {total:.1f} MB")


if __name__ == "__main__":
    sys.exit(main())
