# Film format tests (30 Nov 2026)

These scripts compare three ways of making the walkthrough film from the Blender scene, all on the same living-room
move. The move is a 3 s sideways camera slide of 40 cm at constant speed: 72 frames at 24 fps, and frame 37 is the
proof still's camera (`move.py`).

- `scene.py`: builds the living-room shot in-process from `../build_scene.py`. It takes three environment variables:
  - `HOUSE_REPO`: defaults to this repository.
  - `HOUSE_EXTRA_ASSETS`: defaults to `.cache/blender-assets`; fill it with `fetch_assets.py`.
  - `HOUSE_DEVICE`: CPU, AUTO, OPTIX, CUDA… (see `build_scene.set_device`).
- **A, EEVEE** (`eevee_test.py`): needs a graphics card. On the cloud CPU it took 30–500 s a frame, so it was dropped
  there.
- **B, cheap Cycles on every frame** (`cycles_anim.py`): 1280x720, 16 samples, fewer bounces, fixed seed. About 33 s a
  frame on 4 CPU cores.
- **C, 2.5D** (`cycles_still.py` + `warp25d.py`): one quality still with overscan and a depth pass, then the camera
  slide is made by moving the pixels by their depth.
  - The still took 971 s on 4 CPU cores; the 72 frames of movement took 47 s.
  - Over a 40 cm slide, up to 5.8 % of the frame are holes (pixels the camera starts to see behind objects).
  - Rendering the move's two end frames and blending them fills most of the holes. The hole fill still needed work
    when the tests stopped.
- `metrics.py` (difference, flicker), `compare.py` / `sheet.py` (side-by-side clips and crops), `encode.sh` (BT.709
  H.264).

Results: `docs/film/media/test-B-every-frame-720p.mp4` (the 23 frames rendered before the stop) and
`docs/film/media/test-C-still-with-camera-drift-720p.mp4`.

Run them with Blender's Python. They need numpy and OpenCV (`opencv-python-headless`), for example:

```bash
HOUSE_DEVICE=OPTIX python -u tools/blender/film_tests/cycles_anim.py - out/B 1280 720 16 1-72 --seed fixed
```
