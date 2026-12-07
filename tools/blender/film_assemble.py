#!/usr/bin/env python3
"""Join the rendered shots (tools/blender/film.py) into the film: an H.264 MP4 plus a contact sheet.

    python3 tools/blender/film_assemble.py FRAMES_DIR OUT.mp4 [--sheet SHEET.jpg]

FRAMES_DIR holds one folder per shot (01_front_push/f0001.png ...). Edit rules from docs/film/BRIEF.md:
- hard cuts inside a section; between sections a dip to black (0.35 s down, 0.45 s up);
- a 1 s fade in from black at the start; the last shot fades out over its last 1.2 s;
- the opening title on the first shot (serif, lower left, fades in 0.5-1.3 s, out by 4.5 s);
- an end card on black (title + place), 3 s.
A frame that is missing (a draft rendered with film.py --step) repeats the last frame before it, so a draft still
plays at the right length. Needs Pillow and ffmpeg. --music adds the soundtrack.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import film_shots as fs  # noqa: E402

FONTS = HERE.parent / "film" / "fonts"
DIP_DOWN, DIP_UP, FADE_IN, FADE_OUT = 0.35, 0.45, 1.0, 1.2


def font(name, px):
    try:
        return ImageFont.truetype(str(FONTS / name), px)
    except OSError:
        return ImageFont.load_default()


def text_layer(size, lines, alpha):
    """white text, lower left, as an RGBA layer; lines = [(text, font), ...] top to bottom"""
    w, h = size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y = int(h * 0.80)
    for txt, f in lines:
        d.text((int(w * 0.06), y), txt, font=f, fill=(255, 255, 255, int(255 * alpha)))
        y += int(f.size * 1.25)
    return layer


def clamp(v):
    return max(0.0, min(1.0, v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("frames")
    ap.add_argument("out")
    ap.add_argument("--sheet", default="")
    ap.add_argument("--music", default="", help="a WAV from tools/film_music.py: trimmed, faded out, set to -14 LUFS")
    a = ap.parse_args()
    src = Path(a.frames)
    fps = fs.FPS

    plan = []          # (path, shot, index in shot, frames in shot, section start?, section end?)
    size = None
    for i, s in enumerate(fs.SHOTS):
        n = fs.frames(s)
        have = {int(p.stem[1:]): p for p in (src / s["id"]).glob("f*.png")}
        if not have:
            sys.exit(f"no frames for {s['id']} in {src}")
        first = min(have)
        new_sec = i == 0 or fs.SHOTS[i - 1]["section"] != s["section"]
        end_sec = i == len(fs.SHOTS) - 1 or fs.SHOTS[i + 1]["section"] != s["section"]
        last = have[first]
        for f in range(1, n + 1):
            last = have.get(f, last)
            plan.append((last, s, f, n, new_sec, end_sec))
        size = size or Image.open(last).size
    w, h = size

    big, small = font("Fraunces-600.ttf", int(h * 0.055)), font("Inter-400.ttf", int(h * 0.024))
    tmp = Path(tempfile.mkdtemp(prefix="film-"))
    try:
        k = 0
        for path, s, f, n, new_sec, end_sec in plan:
            k += 1
            t, dur = (f - 1) / fps, n / fps
            gain = 1.0
            if k <= FADE_IN * fps:
                gain = min(gain, (k - 1) / (FADE_IN * fps))
            elif new_sec and t < DIP_UP:
                gain = min(gain, t / DIP_UP)
            if s is fs.SHOTS[-1] and t > dur - FADE_OUT:
                gain = min(gain, (dur - t - 1 / fps) / FADE_OUT)
            elif end_sec and s is not fs.SHOTS[-1] and t > dur - DIP_DOWN:
                gain = min(gain, (dur - t - 1 / fps) / DIP_DOWN)
            gain = clamp(gain)
            title_a = 0.0
            if s.get("title"):
                title_a = clamp((t - 0.5) / 0.8) * clamp((4.5 - t) / 0.6)
            dst = tmp / f"{k:05d}.png"
            if gain >= 0.999 and title_a <= 0.001:
                try:
                    dst.symlink_to(path.resolve())
                except OSError:      # Windows: a symlink needs a privilege ordinary users do not have
                    try:
                        os.link(path.resolve(), dst)          # same drive: a hard link, no copy
                    except OSError:
                        shutil.copyfile(path, dst)
                continue
            im = Image.open(path).convert("RGB")
            if title_a > 0.001:
                im = Image.alpha_composite(im.convert("RGBA"), text_layer(size, [(s["title"], big)], title_a))
                im = im.convert("RGB")
            if gain < 0.999:
                im = Image.eval(im, lambda v, g=gain: int(v * g))
            im.save(dst, compress_level=1)
        card = fs.END_CARD
        for j in range(int(card["seconds"] * fps)):
            k += 1
            t = j / fps
            a_ = clamp((t - 0.3) / 0.6) * clamp((card["seconds"] - 0.2 - t) / 0.6)
            im = Image.new("RGB", size, (0, 0, 0))
            im = Image.alpha_composite(im.convert("RGBA"),
                                       text_layer(size, [(card["title"], big), (card["subtitle"], small)], a_))
            im.convert("RGB").save(tmp / f"{k:05d}.png", compress_level=1)

        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
        video = tmp / "video.mp4" if a.music else out
        subprocess.run([ffmpeg, "-y", "-v", "error", "-framerate", str(fps), "-i", str(tmp / "%05d.png"),
                        "-vf", "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
                        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-color_range", "tv", "-movflags", "+faststart", str(video)], check=True)
        if a.music:
            dur = k / fps
            subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(video), "-i", a.music, "-filter:a",
                            f"atrim=0:{dur:.3f},afade=t=out:st={dur - 2.5:.3f}:d=2.5,loudnorm=I=-14:TP=-1.5:LRA=11",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                            "-movflags", "+faststart", str(out)], check=True)
        print(f"FILM {out}: {k} frames, {k / fps:.1f} s, {w}x{h}" + (", with music" if a.music else ", no music"))

        if a.sheet:   # the middle frame of every shot, 5 across
            mids = [src / s["id"] / f"f{fs.frames(s) // 2:04d}.png" for s in fs.SHOTS]
            mids = [m if m.exists() else sorted((src / s["id"]).glob("f*.png"))[0] for m, s in zip(mids, fs.SHOTS)]
            tw, th = 384, int(384 * h / w)
            cols, rows = 5, (len(mids) + 4) // 5
            sheet = Image.new("RGB", (cols * tw, rows * (th + 22)), "white")
            dr = ImageDraw.Draw(sheet)
            for i, m in enumerate(mids):
                x, y = (i % cols) * tw, (i // cols) * (th + 22)
                sheet.paste(Image.open(m).convert("RGB").resize((tw, th)), (x, y + 20))
                dr.text((x + 4, y + 3), fs.SHOTS[i]["id"], fill="black")
            sheet.save(a.sheet, quality=88)
            print(f"SHEET {a.sheet}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
