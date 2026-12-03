"""Render one shot of the first-cut film (shots in tools/blender/film_shots.py), frame by frame.

  blender -b --python-exit-code 1 -P tools/blender/film.py -- --shot 03_living_wide --extra DIR --out DIR \
      [--res 1920x1080] [--samples 32] [--device OPTIX] [--frames 1,36,72 | --frames 1-72] [--step 4]
      [--deadline EPOCH_SECONDS] [--cheap marked|all]

Frames go to OUT/<shot>/f0001.png, f0002.png ...; frames already on disk are skipped, so a stopped run resumes where
it stopped. The camera is placed directly for every frame (no keyframes, so no Blender 5 animation-API issues), at
constant speed, except the film's first shot (eases in over 1 s) and last shot (eases out over its last 1 s).
Each shot is built in its own Blender run: the time of day, exposure and grade differ per shot.

A rendered frame is first kept raw (.raw-f0001.png) and gets its vignette and final name only after the last render
of the run, or at the start of the next run if this one is stopped (see finish). So while a shot renders, its new
frames do not show as f*.png yet.
"""
import argparse
import os
import shutil
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_argv = sys.argv
sys.argv = ["film.py"]
import bpy  # noqa: E402,I001
import build_scene as bs  # noqa: E402
import film_shots as fs  # noqa: E402
sys.argv = _argv
from mathutils import Vector  # noqa: E402

EASE_S = 1.0  # seconds of speed ramp on the first and last shots


def progress(t, total, ease):
    """0..1 along the move at time t of a shot lasting `total` seconds: constant speed, or a linear speed ramp
    over EASE_S at the start ("in") or the end ("out")."""
    if not ease:
        return t / total
    te = min(EASE_S, total / 2)
    if ease == "out":
        return 1 - progress(total - t, total, "in")
    dist = total - te / 2
    return (t * t / (2 * te) if t < te else t - te / 2) / dist


def camera_at(shot, base, u):
    """position and target (Blender metres) at progress u in 0..1, centred on the base camera"""
    p = bs.V(*base["pos"])
    t = bs.V(*(shot.get("look") or base["look"]))
    fwd = (t - p).normalized()
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    d = shot["metres"] * (u if shot.get("anchor") == "start" else u - 0.5)
    move = shot["move"]
    if move == "push":
        return p + fwd * d, t
    if move == "pull":
        return p - fwd * d, t
    if move == "truck":
        return p + right * d, t + right * d
    if move == "crane":
        up = Vector((0, 0, 1))
        return p + up * d, t + up * d
    raise ValueError(f"unknown move {move}")


def finish(out):
    """Raw frames become finished frames: vignette, final name. Only called when no render follows in this Blender
    run. The vignette loads and removes a Blender image; doing that between renders that keep their data
    (use_persistent_data) broke later frames of the same run on 2-3 Dec 2026: first a material turned black, then
    the walls, then the lamps went out (27 of 936 frames; tools/blender/film_check.py finds such frames)."""
    for part in out.glob(".part-f*.png"):      # a render or a vignette that was cut off
        part.unlink()
    for raw in sorted(out.glob(".raw-f*.png")):
        name = raw.name[len(".raw-"):]
        part = out / f".part-{name}"
        shutil.copyfile(raw, part)             # the raw frame stays whole until the finished one is in place
        bs.vignette(part)
        os.replace(part, out / name)
        raw.unlink()


def frame_list(spec, n, step):
    if spec:
        if "-" in spec:
            a, b = spec.split("-")
            return list(range(int(a), int(b) + 1))
        return [int(f) for f in spec.split(",")]
    fr = list(range(1, n + 1, max(1, step)))
    if fr[-1] != n:
        fr.append(n)
    return fr


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", required=True)
    ap.add_argument("--extra", default=os.environ.get("HOUSE_EXTRA_ASSETS", ""))
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--threshold", type=float, default=0.02)
    ap.add_argument("--device", default=None)
    ap.add_argument("--frames", default="")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--deadline", type=float, default=0, help="epoch seconds: stop before a frame would end after it")
    ap.add_argument("--cheap", choices=["none", "marked", "all"], default="none",
                    help="fewer light bounces and no path guiding (as film_tests/cycles_anim.py), for CPU rendering: "
                         "on the shots marked light='simple' in film_shots.py, or on all")
    a = ap.parse_args(argv)

    shot = fs.by_id(a.shot)
    base = bs.SHOTS[shot["base"]]
    n = fs.frames(shot)
    out = Path(a.out) / shot["id"]
    out.mkdir(parents=True, exist_ok=True)
    finish(out)                                # frames a stopped run left raw
    todo = [f for f in frame_list(a.frames, n, a.step) if not (out / f"f{f:04d}.png").exists()
            or (out / f"f{f:04d}.png").stat().st_size == 0]
    if not todo:
        print(f"SHOT {shot['id']}: all frames already rendered", flush=True)
        return

    t0 = time.time()
    root = HERE.parent.parent
    bs.build(types.SimpleNamespace(plan=str(root / "public/plan.json"), assets=str(root / "public/assets"),
                                   extra=a.extra))
    sc = bpy.context.scene
    bs.setup_world_and_sun(sc.collection, base["hour"], 30, base["sun"], base["sky"])
    cam = bs.camera(shot["base"])
    cam.data.lens = shot["lens"]
    res = tuple(int(v) for v in a.res.lower().split("x"))
    bs.render_settings(res, a.samples, base["exposure"], 0, wb=base.get("wb", 5000),
                       look=base.get("grade", "AgX - Medium High Contrast"), device=a.device)
    cy = sc.cycles
    cy.adaptive_threshold = a.threshold
    if a.cheap == "all" or (a.cheap == "marked" and shot.get("light") == "simple"):
        cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 6, 3, 2
        cy.transmission_bounces, cy.transparent_max_bounces = 6, 12
        cy.sample_clamp_indirect = 3.0
        cy.use_guiding = False
    cy.use_animated_seed = False      # noise stays put on screen instead of boiling from frame to frame
    cy.seed = 0
    sc.render.use_persistent_data = True   # only the camera moves: keep the scene on the card between frames
    sc.render.fps = fs.FPS
    print(f"SHOT {shot['id']}: built in {time.time() - t0:.1f} s; {len(todo)} of {n} frames to render "
          f"at {res[0]}x{res[1]}, {a.samples} spp", flush=True)

    total = n / fs.FPS
    times = []
    try:
        for f in todo:
            if a.deadline and time.time() + (sum(times) / len(times) if times else 0) > a.deadline:
                print(f"SHOT {shot['id']} STOPPED at the deadline after {len(times)} frames", flush=True)
                break
            u = progress((f - 1) / fs.FPS, total - 1 / fs.FPS, shot.get("ease"))
            pos, tgt = camera_at(shot, base, u)
            cam.location = pos
            cam.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
            part = out / f".part-f{f:04d}.png"     # written whole, then renamed: a raw frame is always complete
            sc.render.filepath = str(part)
            t = time.time()
            bpy.ops.render.render(write_still=True)
            os.replace(part, out / f".raw-f{f:04d}.png")
            times.append(time.time() - t)
            print(f"FRAME {shot['id']} {f}/{n} {times[-1]:.1f} s", flush=True)
    finally:
        finish(out)
    if not times:
        return
    rest = times[1:] or times
    print(f"SHOT {shot['id']} DONE {len(times)} frames in {sum(times):.0f} s; "
          f"{sum(rest) / len(rest):.1f} s a frame after the first", flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
