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
import warnings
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


def spread(light, valid, rounds, within=None):
    """texels outside `valid` take the average of their valid neighbours, a ring per round: the gaps between the
    pieces of a lightmap must hold the pieces' own light, or the browser's smoothing pulls darkness into every edge.
    With `within`, only texels inside that mask are filled. Returns the picture and the mask of texels that hold
    a value."""
    out = np.where(valid[..., None], light, 0.0).astype(np.float32)
    have = valid.copy()
    for _ in range(rounds):
        acc = np.zeros_like(out)
        n = np.zeros(have.shape, dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            ok = np.roll(have, (dy, dx), axis=(0, 1))
            acc += np.roll(out, (dy, dx), axis=(0, 1)) * ok[..., None]
            n += ok
        got = ~have & (n > 0)
        if within is not None:
            got &= within
        if not got.any():
            break
        out[got] = acc[got] / n[got][:, None]
        have |= got
    return out, have


def fill(light, valid, used):
    """The whole picture from its lit texels. A buried face (see export_web.py) can show through a hairline gap
    between two boxes, so it must not stay black: its texels take the light of the lit part of the same piece,
    or, where the whole piece is buried, an ordinary amount of light. Then the gaps between the pieces are filled."""
    out, have = spread(light, valid, 48, within=used)
    if valid.any():
        out[used & ~have] = np.median(light[valid], axis=0)
        have |= used
        out, have = spread(out, have, 12)
        out[~have] = np.median(light[valid], axis=0)
    return out


def trim(light, valid):
    """The outermost ring of texels of every lit patch also covers a strip buried in the next wall, so it comes out
    too dark by an uneven amount: a wavy dark edge in every corner of a room. Those texels take the value of the
    texels just inside them. Patches only a texel or two wide are left alone."""
    edge = np.zeros(valid.shape, dtype=bool)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        edge |= ~np.roll(valid, (dy, dx), axis=(0, 1))
    inner = valid & ~edge
    acc = np.zeros(light.shape, dtype=np.float32)
    n = np.zeros(valid.shape, dtype=np.float32)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        ok = np.roll(inner, (dy, dx), axis=(0, 1))
        acc += np.roll(light, (dy, dx), axis=(0, 1)) * ok[..., None]
        n += ok
    got = valid & edge & (n > 0)
    out = light.copy()
    out[got] = acc[got] / n[got][:, None]
    # a single texel far darker than those around it is the same fault one step further in
    lum = np.where(valid, out.mean(axis=2), np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)          # texels with no lit neighbour at all
        around = np.nanmedian(np.stack([np.roll(lum, (dy, dx), axis=(0, 1)) for dy, dx in
                                        ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1))]), axis=0)
    speck = valid & np.isfinite(around) & (lum < 0.55 * around)
    out[speck] *= (around[speck] / np.maximum(lum[speck], 1e-6))[:, None]
    return out


def halve(light, valid):
    """half size for phones: each texel is the average of the valid ones among its four; also returns which
    texels got a value"""
    h, w, _ = light.shape
    v = valid.reshape(h // 2, 2, w // 2, 2).astype(np.float32)
    total = (light.reshape(h // 2, 2, w // 2, 2, 3) * v[..., None]).sum(axis=(1, 3))
    n = v.sum(axis=(1, 3))
    ok = n > 0
    out = np.zeros_like(total)
    out[ok] = total[ok] / n[ok][:, None]
    return out, ok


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
        mark = data[..., 3] if data.shape[2] > 3 else (light.sum(axis=2) > 0).astype(np.float32)
        valid, used = mark > 0.75, mark > 0.25      # lit texels; texels any face covers (older bakes: the same)
        light = trim(light, valid)
        h, w = valid.shape
        small, small_valid = halve(light, valid)
        small_used = used.reshape(h // 2, 2, w // 2, 2).any(axis=(1, 3))
        for suffix, a in (("", fill(light, valid, used)), ("_s", fill(small, small_valid, small_used))):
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
