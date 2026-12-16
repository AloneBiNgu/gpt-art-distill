"""Measure the concept: foreground bbox, column heights (top profile), colour-class extents."""
import numpy as np
from PIL import Image

img = np.asarray(Image.open("D:/VNG/team_art/.scratch/gpt-art-distill/concepts/thunderpeak.png").convert("RGB")).astype(float) / 255
h, w, _ = img.shape
border = np.concatenate([img[0], img[-1], img[:, 0], img[:, -1]])
bg = np.median(border, axis=0)
fg = np.abs(img - bg).max(axis=2) > 0.04
ys, xs = np.nonzero(fg)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
W, H = x1 - x0, y1 - y0
print("img", w, h, "bg", bg.round(3), "fg bbox x", x0, x1, "y", y0, y1, "W:H", round(W / H, 3))

def fx(x): return round((x - x0) / W, 3)
def fy(y): return round((y1 - y) / H, 3)  # height fraction from bottom

# top profile every 32 px
print("top profile (xfrac, hfrac):")
for x in range(x0, x1 + 1, 32):
    col = np.nonzero(fg[:, x])[0]
    print(" ", fx(x), fy(col.min()) if len(col) else None)

r, g, b = img[..., 0], img[..., 1], img[..., 2]
classes = {
    "purple": (b > r + 0.1) & (b > g + 0.15) & (r > 0.25),
    "cloud": (r > 0.8) & (g > 0.8) & (b > 0.85) & fg & (b >= r - 0.02),
    "yellow": (r > 0.85) & (g > 0.65) & (b < 0.35),
    "brown": (r > 0.3) & (r < 0.7) & (g > 0.15) & (g < 0.45) & (b < 0.3) & (r > g + 0.1),
    "dark": (r < 0.2) & (g < 0.12) & (b < 0.1),
}
for k, m in classes.items():
    yy, xx = np.nonzero(m)
    print(k, "n", len(yy), "x", fx(xx.min()), fx(xx.max()), "h", fy(yy.max()), fy(yy.min()))

# purple top profile -> peaks of the rock without clouds
pm = classes["purple"]
print("purple top profile:")
for x in range(x0, x1 + 1, 32):
    col = np.nonzero(pm[:, x])[0]
    print(" ", fx(x), fy(col.min()) if len(col) else None)
# dark tunnel interior in lower-centre
dm = classes["dark"]
yy, xx = np.nonzero(dm[600:, 550:950])
print("tunnel dark x", fx(xx.min() + 550), fx(xx.max() + 550), "h", fy(yy.max() + 600), fy(yy.min() + 600))
# yellow bolt: per row band, x range
ym = classes["yellow"]
print("yellow by rows (hfrac: xfrac min..max):")
for y in range(y0, y1, 30):
    band = np.nonzero(ym[y, 600:1000])[0]
    if len(band):
        print(" ", fy(y), fx(band.min() + 600), fx(band.max() + 600))
