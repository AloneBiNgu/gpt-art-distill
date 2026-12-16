"""Colour the silhouette masks: red = concept only (missing), blue = render only (extra), white = both."""
import sys

import numpy as np
from PIL import Image

d = sys.argv[1]
c = np.asarray(Image.open(f"{d}/silhouette_concept.png").convert("L")) > 127
r = np.asarray(Image.open(f"{d}/silhouette_render.png").convert("L")) > 127
img = np.zeros((*c.shape, 3), np.uint8)
img[c & r] = 255
img[c & ~r] = (220, 40, 40)
img[~c & r] = (40, 80, 230)
Image.fromarray(img).resize((c.shape[1] * 3, c.shape[0] * 3), Image.NEAREST).save(f"{d}/silhouette_diff.png")
print("missing", int((c & ~r).sum()), "extra", int((~c & r).sum()), "both", int((c & r).sum()))
