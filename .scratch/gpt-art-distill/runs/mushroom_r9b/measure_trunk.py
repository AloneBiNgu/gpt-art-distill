"""Trunk outline in the concept: per row, the outermost tan run that touches the sign/tunnel column, both sides."""
import numpy as np
from PIL import Image

im = np.asarray(Image.open(".scratch/gpt-art-distill/concepts/mushroom.png").convert("RGB")).astype(float) / 255
r, g, b = im[..., 0], im[..., 1], im[..., 2]
tan = (r > 0.7) & (g > 0.5) & (g < 0.9) & (b > 0.3) & (b < 0.72) & (r - b > 0.2)
Y0, H, X0, W = 1096, 1076, 42, 1285
f = lambda x: (x - X0) / W * 9.55 - 4.775
for y in range(540, 1100, 30):
    xs = np.nonzero(tan[y])[0]
    # runs of tan pixels (gap <= 8 px joins)
    runs, s = [], xs[0] if len(xs) else None
    for a, c in zip(xs, xs[1:]):
        if c - a > 8:
            runs.append((s, a))
            s = c
    if len(xs):
        runs.append((s, xs[-1]))
    z = (Y0 - y) / H * 8
    print(f"z {z:4.2f}: " + "  ".join(f"[{f(a):5.2f},{f(c):5.2f}]" for a, c in runs if c - a > 10))
