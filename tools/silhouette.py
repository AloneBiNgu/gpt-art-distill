"""Silhouette match: concept foreground mask vs orthographic render mask (best IoU over yaw and pitch).

Usage: blender -b <file.blend> --python tools/silhouette.py -- <name_prefix> <concept.png> <out_dir>
Writes <out_dir>/silhouette.json {iou, yaw, pitch, iou_front, masks} plus mask PNGs. Never saves the .blend.
Concept: flat background, foreground = colour distance to the border colour, holes filled.
Render: workbench, transparent film, orthographic, yaw -30..30 step 5 (0 = from -Y, as render_views.py),
pitch -10..30 step 10: concepts are drawn from different heights, and a fixed pitch rewards distorting the model.
Both masks are cropped to their bbox, scaled to H px high, centred on a common width, then compared.
"""
import json
import math
import os
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector

H = 256  # comparison height in px
BG_DIST = 0.04  # max per-channel distance (0..1) still counted as background; white clouds on cream need it this low

prefix, concept_path, out_dir = sys.argv[sys.argv.index("--") + 1:][:3]
out_dir = os.path.abspath(out_dir)
os.makedirs(out_dir, exist_ok=True)


def load_rgba(path):
    img = bpy.data.images.load(os.path.abspath(path))
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)[::-1]  # Blender stores rows bottom-up


def save_mask(mask, path):
    """mask: HxW (gray) or HxWx3 (colour), values 0..1."""
    rgb = mask if mask.ndim == 3 else np.repeat(mask[:, :, None], 3, axis=2)
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=False)
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = rgb[::-1]
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def fit(mask):
    """Crop to bbox and scale (nearest) to H px high."""
    ys, xs = np.nonzero(mask)
    assert len(ys), "empty mask"
    m = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = m.shape
    nw = max(1, round(w * H / h))
    return m[(np.arange(H) * h // H)[:, None], (np.arange(nw) * w // nw)[None, :]]


def iou(a, b):
    w = max(a.shape[1], b.shape[1])
    pa, pb = (np.pad(m, ((0, 0), ((w - m.shape[1]) // 2, w - m.shape[1] - (w - m.shape[1]) // 2))) for m in (a, b))
    return float((pa & pb).sum() / (pa | pb).sum()), pa, pb


def concept_mask(path):
    rgb = load_rgba(path)[..., :3]
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    fg = np.abs(rgb - np.median(border, axis=0)).max(axis=2) > BG_DIST  # shortcut: soft ground shadow counts as foreground, add a shadow-aware mask if it skews IoU
    # downscale first so the flood fill stays cheap; fill holes = background not reachable from the border
    s = max(1, fg.shape[0] // (2 * H))
    fg = fg[::s, ::s]
    bg = np.zeros_like(fg)
    bg[0], bg[-1], bg[:, 0], bg[:, -1] = ~fg[0], ~fg[-1], ~fg[:, 0], ~fg[:, -1]
    while True:
        grow = bg.copy()
        grow[1:] |= bg[:-1]
        grow[:-1] |= bg[1:]
        grow[:, 1:] |= bg[:, :-1]
        grow[:, :-1] |= bg[:, 1:]
        grow &= ~fg
        if (grow == bg).all():
            return ~bg
        bg = grow


sc = bpy.context.scene
targets = [o for o in sc.objects if o.type == "MESH" and o.name.startswith(prefix)]
assert targets, f"no mesh starts with {prefix!r}"
for o in sc.objects:
    o.hide_render = o not in targets

pts = [o.matrix_world @ Vector(c) for o in targets for c in o.bound_box]
lo = Vector(min(p[i] for p in pts) for i in range(3))
hi = Vector(max(p[i] for p in pts) for i in range(3))
center, radius = (lo + hi) / 2, (hi - lo).length / 2

sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = sc.render.resolution_y = 2 * H
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"

cam = bpy.data.objects.new("sil_cam", bpy.data.cameras.new("sil_cam"))
sc.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = radius * 2.1
cam.data.clip_end = radius * 10
sc.camera = cam

ref = fit(concept_mask(concept_path))
tmp = os.path.join(tempfile.gettempdir(), f"sil_{os.getpid()}.png")
best = None
front = 0.0  # best IoU at yaw 0: a high overall IoU at the edge of the yaw range can hide a wrong front view
for pitch_deg in range(-10, 31, 10):
    pitch = math.radians(pitch_deg)
    for yaw_deg in range(-30, 31, 5):
        yaw = math.radians(yaw_deg)
        cam.location = center + 3 * radius * Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
        cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        score, pa, pb = iou(ref, fit(load_rgba(tmp)[..., 3] > 0.5))
        if yaw_deg == 0:
            front = max(front, score)
        if best is None or score > best[0]:
            best = (score, yaw_deg, pitch_deg, pa, pb)
os.remove(tmp)

score, yaw_deg, pitch_deg, pa, pb = best
masks = {k: os.path.join(out_dir, f"silhouette_{k}.png") for k in ("concept", "render", "overlap")}
save_mask(pa, masks["concept"])
save_mask(pb, masks["render"])
# white = both, red = concept only (model is missing it), blue = model only (extra)
save_mask(np.stack([pa, pa & pb, pb], axis=2).astype(np.float32), masks["overlap"])
out = {"iou": round(score, 4), "yaw": yaw_deg, "pitch": pitch_deg, "iou_front": round(front, 4), "masks": masks}
open(os.path.join(out_dir, "silhouette.json"), "w", encoding="utf-8").write(json.dumps(out, indent=1))
print("SILHOUETTE", json.dumps(out))
