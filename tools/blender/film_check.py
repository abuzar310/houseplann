#!/usr/bin/env python3
"""Find broken frames among the rendered shots (tools/blender/film.py).

    python3 tools/blender/film_check.py FRAMES_DIR [--delete]

A broken frame is one whose light differs from the frames around it: on 2-3 Dec 2026, 19 of the first cut's 936
frames came out with black walls or with the lamps off (see film.py, "raw"). The camera moves slowly, so a frame cut
down to 16 x 9 blocks is almost the same as its neighbours; a block that is far from the median of the 7 frames around
it marks the frame as broken.

Prints one line per shot that has broken frames ("BAD 01_front_push 107,109,111") and a last line "CHECK ...".
--delete removes the broken frames, so the next film.py run renders them again. Needs numpy and Pillow.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

WINDOW = 3     # frames on each side
LIMIT = 12.0   # 8-bit levels: the worst block of a good frame stays under about 5, a broken one is over 25


def blocks(path):
    return np.asarray(Image.open(path).convert("RGB").resize((16, 9), Image.BOX), dtype=np.float32)


def broken(paths):
    """indexes of the broken frames: drop the worst frame, look again, until every frame agrees with the median of
    the frames around it (looking once would also blame good frames that sit between broken ones)"""
    a = np.stack([blocks(p) for p in paths])
    alive = list(range(len(a)))
    bad = []
    while len(alive) > 2:
        dev = []
        for k in range(len(alive)):
            lo, hi = max(0, k - WINDOW), min(len(alive), k + WINDOW + 1)
            dev.append(np.abs(a[alive[k]] - np.median(a[alive[lo:hi]], axis=0)).max())
        k = int(np.argmax(dev))
        if dev[k] <= LIMIT:
            break
        bad.append(alive.pop(k))
    return sorted(bad)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frames")
    ap.add_argument("--delete", action="store_true")
    a = ap.parse_args()
    total = bad_total = 0
    for shot in sorted(p for p in Path(a.frames).iterdir() if p.is_dir()):
        paths = sorted(shot.glob("f*.png"))
        total += len(paths)
        if len(paths) < 3:
            continue
        bad = [paths[i] for i in broken(paths)]
        if bad:
            bad_total += len(bad)
            print(f"BAD {shot.name} " + ",".join(str(int(p.stem[1:])) for p in bad), flush=True)
            if a.delete:
                for p in bad:
                    p.unlink()
    print(f"CHECK {total} frames, {bad_total} broken" + (" (deleted)" if a.delete and bad_total else ""))
    sys.exit(0)


if __name__ == "__main__":
    main()
