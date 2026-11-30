#!/usr/bin/env python3
"""Image comparisons for the format test (8-bit sRGB-encoded PNGs, same size).
  metrics.py diff A.png B.png [--crop x,y,w,h] [--heat OUT.png]   mean abs diff (0-255), PSNR, p99 abs diff
  metrics.py temporal2 'pattern_%04d.png' F0 F1 [--crop x,y,w,h]  flicker: mean |f(t+1) - 2 f(t) + f(t-1)| (0-255).
      A constant-speed move of a smooth image has a near-zero second difference, so this mostly measures what changes
      frame to frame that is not the motion: render noise, denoiser blotches, popping. Compare against a noise-free clip.
"""
import sys, numpy as np, cv2


def rd(p):
    im = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    if im.dtype == np.uint16:
        im = (im.astype(np.float32) / 257.0)
    im = im[..., :3].astype(np.float32)
    return im


def diff(a, b, crop=None, heat=None):
    A, B = rd(a), rd(b)
    if A.shape != B.shape:
        B = cv2.resize(B, (A.shape[1], A.shape[0]), interpolation=cv2.INTER_AREA)
    if crop:
        x, y, w, h = crop
        A, B = A[y:y + h, x:x + w], B[y:y + h, x:x + w]
    d = np.abs(A - B)
    mse = ((A - B) ** 2).mean()
    psnr = 10 * np.log10(255 ** 2 / max(mse, 1e-9))
    lum = d.mean(2)
    if heat:
        h8 = np.clip(lum * 8, 0, 255).astype(np.uint8)
        cv2.imwrite(heat, cv2.applyColorMap(h8, cv2.COLORMAP_INFERNO))
    return dict(mad=float(d.mean()), psnr=float(psnr), p99=float(np.percentile(lum, 99)),
                frac_gt8=float((lum > 8).mean()))


def temporal2(pat, f0, f1, crop=None):
    fr = []
    for f in range(f0, f1 + 1):
        im = rd(pat % f)
        if crop:
            x, y, w, h = crop
            im = im[y:y + h, x:x + w]
        fr.append(im.mean(2))
    v = [np.abs(fr[i + 1] - 2 * fr[i] + fr[i - 1]) for i in range(1, len(fr) - 1)]
    v = np.stack(v)
    return float(v.mean()), float(np.percentile(v, 99))


if __name__ == "__main__":
    if sys.argv[1] == "temporal2":
        crop = None
        args = sys.argv[2:]
        if "--crop" in args:
            i = args.index("--crop"); crop = [int(v) for v in args[i + 1].split(",")]; del args[i:i + 2]
        m, p = temporal2(args[0], int(args[1]), int(args[2]), crop)
        print(f"TEMPORAL2 mean {m:.2f}  p99 {p:.1f}  ({args[0]} {args[1]}-{args[2]}{' crop ' + str(crop) if crop else ''})")
    if sys.argv[1] == "diff":
        crop = heat = None
        args = sys.argv[2:]
        if "--crop" in args:
            i = args.index("--crop"); crop = [int(v) for v in args[i + 1].split(",")]; del args[i:i + 2]
        if "--heat" in args:
            i = args.index("--heat"); heat = args[i + 1]; del args[i:i + 2]
        r = diff(args[0], args[1], crop, heat)
        print(f"MAD {r['mad']:.2f}  PSNR {r['psnr']:.2f} dB  p99 {r['p99']:.1f}  >8: {100 * r['frac_gt8']:.2f} %  ({args[0]} vs {args[1]})")
