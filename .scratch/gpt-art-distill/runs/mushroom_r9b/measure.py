"""Measure concept proportions (pixels) for concept_notes.md."""
import numpy as np
from PIL import Image

im = np.asarray(Image.open(".scratch/gpt-art-distill/concepts/mushroom.png").convert("RGB")).astype(float) / 255
h, w, _ = im.shape
bg = im[5, 5]
fg = np.abs(im - bg).max(axis=2) > 0.06
ys, xs = np.nonzero(fg)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
W, Ht = x1 - x0, y1 - y0
print("bg", bg, "bbox", x0, x1, y0, y1, "W:H", W / Ht)


def fx(x):
    return round((x - x0) / W, 3)


def fy(y):  # height fraction from ground
    return round((y1 - y) / Ht, 3)


# top profile every 5% of width
print("top profile (xfrac, heightfrac):")
for f in np.linspace(0, 1, 21):
    x = int(x0 + f * W)
    col = np.nonzero(fg[:, min(x, w - 1)])[0]
    if len(col):
        print(f" {f:.2f}: top {fy(col.min())} bottom {fy(col.max())}")

r, g, b = im[..., 0], im[..., 1], im[..., 2]
red = (r > 0.6) & (g < 0.45) & (b < 0.4)
cream = (r > 0.85) & (g > 0.8) & (b > 0.65) & fg
dark = (r < 0.35) & (g < 0.25) & fg


def report(name, m, region=None):
    if region is not None:
        m = m & region
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        print(name, "none")
        return
    print(f"{name}: x {fx(xs.min())}-{fx(xs.max())}  h {fy(ys.max())}-{fy(ys.min())}  px {len(xs)}")


report("red all", red)
yy, xx = np.mgrid[0:h, 0:w]
report("red big cap", red, yy < 560)
report("red left small cap", red, (xx < 450) & (yy > 540))
report("red right cap", red, (xx > 830) & (yy > 430) & (yy < 720))
report("red tiny caps", red, yy > 950)
report("dark tunnel", dark, (yy > 800))
# per-row width of foreground (stem/body silhouette)
print("row widths (heightfrac: x range)")
for f in np.linspace(0, 1, 21):
    y = int(y1 - f * Ht)
    row = np.nonzero(fg[y])[0]
    if len(row):
        print(f" {f:.2f}: {fx(row.min())}-{fx(row.max())}")
# stem color mask (tan) rows
tan = (r > 0.75) & (g > 0.55) & (g < 0.85) & (b > 0.35) & (b < 0.65) & fg
print("tan stem widths by height")
for f in np.linspace(0, 0.6, 13):
    y = int(y1 - f * Ht)
    row = np.nonzero(tan[y])[0]
    if len(row):
        print(f" {f:.2f}: {fx(row.min())}-{fx(row.max())}")
