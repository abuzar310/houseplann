#!/usr/bin/env python3
"""Middle-frame crops sheet: sheet.py OUT.jpg label1 frame1.png label2 frame2.png ...
Rows = methods; columns = full frame (scaled to 512x288) + three 1:1 crops of the trouble spots (1280x720 frames)."""
import sys, cv2, numpy as np
CROPS = [("armchair edge / TV wall", (640, 430, 384, 288)),
         ("arc lamp + TV", (800, 150, 384, 288)),
         ("sheers + window + trees", (230, 280, 384, 288))]
out, rest = sys.argv[1], sys.argv[2:]
rows = []
font = cv2.FONT_HERSHEY_SIMPLEX
for lab, p in zip(rest[0::2], rest[1::2]):
    im = cv2.imread(p)
    if im.shape[1] != 1280:
        im = cv2.resize(im, (1280, 720), interpolation=cv2.INTER_AREA)
    cells = [cv2.resize(im, (512, 288), interpolation=cv2.INTER_AREA)]
    for _, (x, y, w, h) in CROPS:
        cells.append(im[y:y + h, x:x + w].copy())
    row = np.hstack([np.pad(c, ((0, 0), (0, 4), (0, 0)), constant_values=255) for c in cells])
    cv2.rectangle(row, (0, 0), (len(lab) * 11 + 12, 26), (0, 0, 0), -1)
    cv2.putText(row, lab, (6, 19), font, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    rows.append(np.pad(row, ((0, 4), (0, 0), (0, 0)), constant_values=255))
cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 92])
print("wrote", out)
