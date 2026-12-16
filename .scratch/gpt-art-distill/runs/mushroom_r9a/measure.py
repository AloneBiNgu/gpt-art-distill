from PIL import Image
import numpy as np
im = np.asarray(Image.open('D:/VNG/team_art/.scratch/gpt-art-distill/concepts/mushroom.png').convert('RGB')).astype(float) / 255
bg = im[5, 5]
fg = np.abs(im - bg).max(axis=2) > 0.04
ys, xs = np.nonzero(fg)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
W, H = x1 - x0, y1 - y0
print('bbox', x0, x1, y0, y1, 'W:H', W, H, W / H)
r, g, b = im[..., 0], im[..., 1], im[..., 2]
red = (r > 0.55) & (g < 0.42) & (b < 0.38) & fg
for y in range(y0, y1 + 1, 25):
    row = np.nonzero(fg[y])[0]
    rr = np.nonzero(red[y])[0]
    print(f'y={(y - y0) / H:.3f} (from top)  fg x[{(row.min() - x0) / W:.3f},{(row.max() - x0) / W:.3f}]' if len(row) else '',
          f' red x[{(rr.min() - x0) / W:.3f},{(rr.max() - x0) / W:.3f}] n={len(rr)}' if len(rr) else '')
