#!/usr/bin/env python3
"""Stack clips vertically with a label on each: compare.py OUT.mp4 clip1.mp4 "label 1" clip2.mp4 "label 2" ...
Each input is scaled to 1280x720. Output H.264 crf 16, yuv420p, BT.709."""
import subprocess, sys
import os
FONT = os.environ.get("LABEL_FONT", "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf")
out, rest = sys.argv[1], sys.argv[2:]
pairs = list(zip(rest[0::2], rest[1::2]))
cmd = ["ffmpeg", "-y", "-v", "error"]
for p, _ in pairs:
    cmd += ["-i", p]
fl = []
for i, (_, lab) in enumerate(pairs):
    lab = lab.replace(":", r"\:").replace("'", r"\'").replace(",", r"\,")
    fl.append(f"[{i}:v]scale=1280:720,setsar=1,drawbox=x=0:y=0:w=iw:h=44:color=black@0.55:t=fill,"
              f"drawtext=fontfile={FONT}:text='{lab}':x=16:y=11:fontsize=24:fontcolor=white[v{i}]")
fl.append("".join(f"[v{i}]" for i in range(len(pairs))) + f"vstack=inputs={len(pairs)},"
          "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p[o]")
cmd += ["-filter_complex", ";".join(fl), "-map", "[o]", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-color_range", "tv", "-movflags", "+faststart", out]
subprocess.run(cmd, check=True)
print("wrote", out)
