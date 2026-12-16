"""Rebuild thunderpeak from an empty scene and save thunderpeak.blend next to this script.

blender -b --factory-startup --python build_thunderpeak.py
Concept coordinates are in px of concepts/thunderpeak.png; X()/Z() map them to metres (front view, -Y = front).
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
S = 10.0 / 885  # m per concept px
CX, GY = 766, 915


def X(px):
    return (px - CX) * S


def Z(py):
    return (GY - py) * S


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------------------------------------------------------- materials
def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = 0.8
    if emit:
        p.inputs["Emission Color"].default_value = (*rgb, 1)
        p.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "rock": mat("thunderpeak_rock", (0.30, 0.24, 0.62)),
    "cloud": mat("thunderpeak_cloud", (0.93, 0.91, 0.97)),
    "glow": mat("thunderpeak_glow", (1.0, 0.82, 0.12), 3.0),
    "rim": mat("thunderpeak_glow_rim", (1.0, 0.48, 0.05), 1.5),
    "dark": mat("thunderpeak_tunnel_dark", (0.05, 0.025, 0.012)),
    "wood": mat("thunderpeak_wood", (0.40, 0.22, 0.10)),
    "wood_dark": mat("thunderpeak_wood_dark", (0.24, 0.12, 0.05)),
    "metal": mat("thunderpeak_metal", (0.32, 0.26, 0.22)),
    "cream": mat("thunderpeak_cream", (0.98, 0.88, 0.70)),
    "lamp": mat("thunderpeak_lamp", (1.0, 0.75, 0.30), 4.0),
    "grass": mat("thunderpeak_grass", (0.85, 0.68, 0.08)),
}

root = bpy.data.objects.new("thunderpeak_root", None)
sc.collection.objects.link(root)
COLL = {}


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(f"thunderpeak_{name}")
        sc.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


SHARP = {"hard": 35, "man": 30, "round": 20, "smooth": None}


def cleanup(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-4)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def make_obj(name, bm, group, origin, mats, style):
    cleanup(bm)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        v.co -= origin
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for k in mats:
        me.materials.append(M[k])
    ob = bpy.data.objects.new(name, me)
    coll(group).objects.link(ob)
    ob.location = origin
    ob.parent = root
    me.shade_smooth()
    if SHARP[style]:
        me.set_sharp_from_angle(angle=math.radians(SHARP[style]))
    return ob


def base_origin(pts):
    lo = Vector((min(p[0] for p in pts), min(p[1] for p in pts), min(p[2] for p in pts)))
    hi = Vector((max(p[0] for p in pts), max(p[1] for p in pts), max(p[2] for p in pts)))
    return Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))


# ---------------------------------------------------------------- rocks (hard faceted hulls)
def hull(pts, dissolve_deg=7):
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(dissolve_deg), verts=bm.verts[:], edges=bm.edges[:])
    return bm


def se(a, sq):
    """Superellipse direction: sq = 2 is an ellipse, larger is boxier (flatter faces)."""
    c, s = math.cos(a), math.sin(a)
    return math.copysign(abs(c) ** (2 / sq), c), math.copysign(abs(s) ** (2 / sq), s)


def chunk_pts(cx, cy, z0, w, d, h, seed, taper=0.6, lean=(0.0, 0.0), tilt=(0.0, 0.12), n=9, sq=2):
    rng = random.Random(seed)
    pts = []
    for t, rf, k in ((0.0, 1.0, n), (0.5, 0.96, n), (0.84, 0.84, n - 1)):
        a0 = rng.random() * math.tau
        for i in range(k):
            a = a0 + math.tau * i / k + rng.uniform(-0.25, 0.25)
            r = rf * rng.uniform(0.86, 1.08)
            c, s = se(a, sq)
            x = cx + lean[0] * t * h + w / 2 * r * c
            y = cy + lean[1] * t * h + d / 2 * r * s
            z = z0 + t * h
            if t > 0:
                z += rng.uniform(-0.05, 0.05) * h
            if t > 0.7:
                z += tilt[0] * (x - cx) - tilt[1] * (y - cy)
            pts.append((x, y, z))
    a0 = rng.random() * math.tau
    for i in range(4):
        a = a0 + math.tau * i / 4 + rng.uniform(-0.3, 0.3)
        r = taper * rng.uniform(0.65, 1.0)
        x = cx + lean[0] * h + w / 2 * r * math.cos(a)
        y = cy + lean[1] * h + d / 2 * r * math.sin(a)
        pts.append((x, y, z0 + h + tilt[0] * (x - cx) - tilt[1] * (y - cy) + rng.uniform(-0.04, 0.04) * h))
    return pts


ROCKS = []


def add_rock(name, pts):
    ob = make_obj(name, hull(pts), "rock", base_origin(pts), ["rock"], "hard")
    ROCKS.append(ob)
    return ob


def chunk_px(x0, x1, ytop, ybot, yf, d, seed, **kw):
    """Visible front-view bbox in concept px; yf = front face Y (m), d = depth (m).
    Chunks not on the ground sink 40% of their visible height into what is behind them; all lean into the mountain."""
    z0 = 0.0 if ybot >= 880 else Z(ybot) - 0.4 * (Z(ytop) - Z(ybot))
    w = (x1 - x0) * S * 1.08
    cx, cy = X((x0 + x1) / 2), yf + d / 2
    to_c = Vector((0.8 - cx, 1.0 - cy)).normalized()
    kw.setdefault("lean", (0.1 * to_c.x, 0.1 * to_c.y))
    return chunk_pts(cx, cy, z0, w, d, Z(ytop) - z0, seed, **kw)


def peak_pts(rings, seed):
    """rings: (y_px, x0_px, x1_px, y_front, y_back, n) from apex down to ground."""
    rng = random.Random(seed)
    pts = []
    for ypx, x0, x1, yf, yb, n in rings:
        cx, cy, rx, ry = X((x0 + x1) / 2), (yf + yb) / 2, (x1 - x0) * S / 2, (yb - yf) / 2
        a0 = rng.uniform(-0.1, 0.1)  # keeps a point at each side so the front-view width matches the ring spec
        for i in range(n):
            a = a0 + math.tau * i / n + rng.uniform(-0.12, 0.12) * (i % (n // 2 or 1) != 0)
            r = rng.uniform(0.92, 1.03) if n > 2 else 1.0
            z = 0.0 if ypx >= 900 else Z(ypx) + rng.uniform(-0.25, 0.25) * (n > 2)
            pts.append((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a), z))
    return pts


add_rock("thunderpeak_peak_01", peak_pts([
    (112, 895, 925, 0.7, 1.1, 2),
    (210, 790, 1015, -0.2, 2.0, 8),
    (420, 690, 1130, -1.4, 3.4, 12),
    (650, 600, 1240, -2.4, 4.2, 13),
    (915, 560, 1310, -3.0, 4.8, 12)], 11))
add_rock("thunderpeak_peak_02", peak_pts([
    (266, 565, 588, 1.0, 1.4, 2),
    (315, 535, 625, 0.5, 2.0, 6),
    (380, 495, 665, -0.1, 2.7, 8),
    (470, 430, 730, -0.8, 3.4, 9),
    (915, 380, 800, -1.6, 4.2, 10)], 12))

FRONT = [  # x0, x1, ytop, ybot, yf, d, seed, extra
    (222, 505, 636, 915, -2.4, 4.2, 21, {"lean": (0.04, 0.03), "sq": 4}),
    (325, 520, 465, 700, -1.6, 4.0, 22, {"tilt": (0.05, 0.15)}),
    (322, 548, 768, 915, -3.6, 3.2, 24, {"tilt": (-0.05, 0.15)}),
    (470, 640, 530, 915, -2.7, 3.8, 25, {}),
    (515, 800, 365, 600, -1.6, 4.0, 26, {"tilt": (0.30, 0.10), "taper": 0.7}),
    (560, 700, 545, 915, -3.2, 3.0, 27, {}),
    (545, 985, 560, 915, -3.7, 4.2, 28, {"tilt": (0.0, 0.25), "sq": 5, "n": 8}),   # tunnel face
    (878, 1100, 575, 915, -3.4, 4.2, 29, {"tilt": (-0.08, 0.15)}),
    (1048, 1262, 745, 915, -2.9, 3.6, 30, {}),
    (1140, 1310, 632, 915, -1.9, 4.4, 31, {"lean": (-0.05, 0.03)}),
    (1075, 1200, 455, 680, -1.9, 4.2, 32, {"tilt": (-0.1, 0.1)}),
    (960, 1150, 358, 600, -1.5, 4.0, 33, {"tilt": (-0.32, 0.1), "taper": 0.7}),
    (878, 1062, 782, 915, -4.0, 2.4, 35, {"tilt": (0.06, 0.2)}),   # mid-size boulders
    (548, 648, 845, 915, -3.9, 1.5, 36, {}),
    (998, 1102, 850, 915, -3.8, 1.6, 37, {}),
    (630, 890, 480, 640, None, 3.5, 38, {"tilt": (0.0, 0.2), "sq": 4}),  # rock face behind the sign
]
for i, (x0, x1, yt, yb, yf, d, seed, kw) in enumerate(FRONT):
    yf = -3.45 if yf is None else yf
    add_rock(f"thunderpeak_rock_{i + 1:02d}", chunk_px(x0, x1, yt, yb, yf, d, seed, **kw))

# back and sides: big chunks in two staggered tiers so the back is not blank; low at the sides to keep the concept's flank slope
n_rock = len(FRONT)
BACK = [  # angle from +Y (deg), radius, z0, w, d, h: staggered terraces, not a ring at one height
    (-108, 4.6, 0.0, 3.6, 4.0, 2.4), (-72, 4.3, 0.0, 4.4, 3.6, 2.9), (-38, 4.7, 0.0, 4.2, 3.4, 2.2), (-5, 4.4, 0.0, 4.6, 3.6, 2.7),
    (30, 4.6, 0.0, 4.2, 3.6, 2.3), (66, 4.4, 0.0, 4.4, 3.8, 3.0), (104, 4.5, 0.0, 3.6, 4.0, 2.5),
    (-55, 3.1, 1.6, 3.8, 3.4, 2.6), (-12, 3.0, 1.9, 4.2, 3.2, 2.7), (42, 3.1, 1.6, 4.0, 3.4, 2.8),
]
for k, (th, rad, z0, w, d, h) in enumerate(BACK):
    a = math.radians(th)
    cx, cy = 0.4 + rad * math.sin(a), 0.9 + rad * 0.88 * math.cos(a)
    n_rock += 1
    add_rock(f"thunderpeak_rock_{n_rock:02d}", chunk_pts(cx, cy, z0, w, d, h, 100 + k, taper=0.7,
                                                         tilt=(0.15 * math.sin(a), -0.18 * math.cos(a)), lean=(-0.12 * math.sin(a), -0.12 * math.cos(a))))


def ray_bvh():
    bpy.context.view_layer.update()  # matrix_world of new objects is stale until this
    verts, polys = [], []
    for ob in ROCKS:
        n = len(verts)
        verts += [ob.matrix_world @ v.co for v in ob.data.vertices]
        polys += [[n + i for i in p.vertices] for p in ob.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def hit_front(bvh, x, z, back=False):
    o = Vector((x, 50 if back else -50, z))
    loc, nrm, _, _ = bvh.ray_cast(o, Vector((0, -1 if back else 1, 0)))
    return loc, nrm


# mid-size ledges sunk into the peak flanks (front and back)
bvh = ray_bvh()
LEDGES = [  # x_px, y_px, size_m, from_back
    (775, 330, 2.2, False), (1060, 360, 2.4, False), (1020, 230, 1.8, False),
    (650, 380, 1.8, False), (1150, 560, 2.0, False),
    (600, 430, 2.6, True), (900, 380, 2.6, True), (1100, 500, 2.8, True), (450, 580, 2.6, True), (750, 560, 2.8, True),
    (980, 250, 2.0, True), (330, 680, 2.4, True),
]
for k, (xp, yp, size, back) in enumerate(LEDGES):
    loc, _ = hit_front(bvh, X(xp), Z(yp), back)
    if not loc:
        print("LEDGE MISS", k)
        continue
    inward = 0.45 * size if not back else -0.3 * size  # back ledges sink less: the peaks are thin near the top
    h = size * 0.65
    n_rock += 1
    add_rock(f"thunderpeak_rock_{n_rock:02d}", chunk_pts(loc.x, loc.y + inward, loc.z - h * 0.6, size, size, h, 200 + k, taper=0.75,
                                                         tilt=(0, 0.2 if not back else -0.2)))

# ---------------------------------------------------------------- tunnel (MANIFOLD boolean)
bvh = ray_bvh()
loc, _ = hit_front(bvh, 0.0, 1.5)
TUN_FRONT = loc.y
OPEN = [(650, 916), (665, 735), (688, 688), (722, 662), (765, 655), (808, 662), (842, 688), (864, 735), (878, 916)]
cut_bm = bmesh.new()
fv = [cut_bm.verts.new((X(x), TUN_FRONT - 3.0, max(Z(y), 0.03))) for x, y in OPEN]
bv = [cut_bm.verts.new((X(x), TUN_FRONT + 1.4, max(Z(y), 0.03))) for x, y in OPEN]
cut_bm.faces.new(fv)
cut_bm.faces.new(bv[::-1])
for i in range(len(OPEN)):
    j = (i + 1) % len(OPEN)
    cut_bm.faces.new((fv[i], fv[j], bv[j], bv[i]))
bmesh.ops.recalc_face_normals(cut_bm, faces=cut_bm.faces[:])
cut_me = bpy.data.meshes.new("cutter")
cut_bm.to_mesh(cut_me)
cut_bvh = BVHTree.FromBMesh(cut_bm)
cut_bm.free()
cutter = bpy.data.objects.new("cutter", cut_me)
sc.collection.objects.link(cutter)
OPEN_XZ = [(X(x), max(Z(y), 0.03)) for x, y in OPEN]


def in_poly(x, z, poly, eps=0.01):
    inside = False
    for (x1, z1), (x2, z2) in zip(poly, poly[1:] + poly[:1]):
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            inside = not inside
    if inside:
        return True
    for (x1, z1), (x2, z2) in zip(poly, poly[1:] + poly[:1]):  # on the edge
        e = Vector((x2 - x1, z2 - z1))
        t = max(0, min(1, Vector((x - x1, z - z1)).dot(e) / e.length_squared))
        if (Vector((x1, z1)) + e * t - Vector((x, z))).length < eps:
            return True
    return False


n_cut = 0
for ob in ROCKS:
    tmp = bmesh.new()
    tmp.from_mesh(ob.data)
    tmp.transform(ob.matrix_world)
    hit = BVHTree.FromBMesh(tmp).overlap(cut_bvh)
    tmp.free()
    if not hit:
        continue
    nv = len(ob.data.vertices)
    mod = ob.modifiers.new("tunnel", "BOOLEAN")
    mod.solver = "MANIFOLD"
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(mod)
    assert len(new.vertices) != nv, f"boolean did nothing on {ob.name}"
    bm = bmesh.new()
    bm.from_mesh(new)
    cleanup(bm)
    old = ob.data
    new.materials.clear()
    new.materials.append(M["rock"])
    new.materials.append(M["dark"])
    mw = ob.matrix_world
    for f in bm.faces:
        c = mw @ f.calc_center_median()
        f.material_index = 1 if in_poly(c.x, c.z, OPEN_XZ) and c.y < TUN_FRONT + 1.45 else 0
    bm.to_mesh(new)
    bm.free()
    ob.data = new
    new.shade_smooth()
    new.set_sharp_from_angle(angle=math.radians(35))
    bpy.data.meshes.remove(old)
    n_cut += 1
bpy.data.objects.remove(cutter)
bpy.data.meshes.remove(cut_me)
assert n_cut, "tunnel cut nothing"

# ---------------------------------------------------------------- strips (bolt, tunnel frame)
def offsets(c2, hw):
    """Mitred left/right offset lines of a 2D (x, z) polyline."""
    L, R = [], []
    for i, p in enumerate(c2):
        d0 = (p - c2[i - 1]).normalized() if i else None
        d1 = (c2[i + 1] - p).normalized() if i < len(c2) - 1 else None
        n0 = Vector((-d0.y, d0.x)) if d0 else None
        n1 = Vector((-d1.y, d1.x)) if d1 else None
        if n0 and n1:
            m = (n0 + n1).normalized()
            k = 1 / max(m.dot(n0), 0.4)
        else:
            m, k = (n0 or n1), 1.0
        L.append(p + m * hw * k)
        R.append(p - m * hw * k)
    return L, R


def strip(center_px, width_px, project, front, back, rim_px=0, max_seg=0.8):
    """Closed strip along a polyline. project(x, z) -> surface y. rim_px > 0 adds a bevelled rim (mat 1)."""
    c2 = [Vector((X(x), Z(y))) for x, y in center_px]
    hw = width_px * S / 2
    lines = list(offsets(c2, hw))  # O_l, O_r
    if rim_px:
        il, ir = offsets(c2, hw - rim_px * S)
        lines = [lines[0], il, ir, lines[1]]
    samples = []  # list of cross-section 2D points
    for i in range(len(c2) - 1):
        n = max(1, math.ceil((c2[i + 1] - c2[i]).length / max_seg))
        for s in range(n):
            t = s / n
            samples.append([ln[i].lerp(ln[i + 1], t) for ln in lines])
    samples.append([ln[-1] for ln in lines])
    bm = bmesh.new()
    rings = []
    for sec in samples:
        ys = [project(p.x, p.y) for p in sec]
        if rim_px:
            fr = [(sec[0], ys[0] - front), (sec[1], ys[1] - front - 0.1), (sec[2], ys[2] - front - 0.1), (sec[3], ys[3] - front)]
            bk = [(sec[3], ys[3] + back), (sec[0], ys[0] + back)]
        else:
            fr = [(sec[0], ys[0] - front), (sec[1], ys[1] - front)]
            bk = [(sec[1], ys[1] + back), (sec[0], ys[0] + back)]
        rings.append([bm.verts.new((p.x, y, p.y)) for p, y in fr + bk])
    k = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(k):
            j = (i + 1) % k
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = 1 if rim_px and i in (0, 2) else 0
    for r in (rings[0], rings[-1][::-1]):
        f = bm.faces.new(r)
        f.material_index = 1 if rim_px else 0
    return bm


bvh = ray_bvh()
last_y = [0.0]


def on_rock(x, z):
    loc, _ = hit_front(bvh, x, z)
    if loc:
        last_y[0] = loc.y
    return last_y[0]


def over_rock(x, z, r=0.25):
    """Front-most rock y around (x, z), so a straight strip segment clears bumps between samples."""
    return min(on_rock(x + dx, z + dz) for dx, dz in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)))


BOLT = [(925, 145), (812, 268), (952, 260), (668, 456), (768, 455), (905, 532), (860, 612)]
FORK_L = [(668, 645), (597, 735), (642, 912)]
FORK_R = [(858, 645), (936, 742), (886, 912)]
for k, (pts, w) in enumerate(((BOLT, 44), (FORK_L, 40), (FORK_R, 40))):
    bm = strip(pts, w, over_rock, 0.12, 0.5, rim_px=8, max_seg=0.8)  # few samples: the whole stroke stays near 300 tris
    vs = [v.co for v in bm.verts]
    make_obj(f"thunderpeak_bolt_{k + 1:02d}", bm, "bolt", base_origin(vs), ["glow", "rim"], "hard")

FRAME = [(640, 916), (655, 732), (680, 680), (718, 651), (765, 644), (812, 651), (850, 680), (874, 732), (888, 916)]
bm = strip(FRAME, 18, lambda x, z: TUN_FRONT, 0.08, 0.4, max_seg=10)
make_obj("thunderpeak_tunnelframe_01", bm, "tunnel", Vector((0, TUN_FRONT, 0)), ["wood_dark"], "man")

# ---------------------------------------------------------------- sign
def box(bm, x0, x1, z0, z1, y0, y1, mi=0):
    vs = [bm.verts.new((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in q]).material_index = mi


def prism(bm, poly_xz, y0, y1, mi=0):
    f = [bm.verts.new((x, y0, z)) for x, z in poly_xz]
    b = [bm.verts.new((x, y1, z)) for x, z in poly_xz]
    bm.faces.new(f).material_index = mi
    bm.faces.new(b[::-1]).material_index = mi
    for i in range(len(f)):
        j = (i + 1) % len(f)
        bm.faces.new((f[i], f[j], b[j], b[i])).material_index = mi


sy = [on_rock(X(x), Z(y)) for x in range(640, 881, 40) for y in range(490, 651, 40)]
SY0 = min(sy) - 0.02  # back of sign
SY1 = SY0 - 0.16      # front of sign
bm = bmesh.new()
roof = [(X(652), Z(572)), (X(652), Z(515)), (X(757), Z(487)), (X(862), Z(515)), (X(862), Z(572))]
prism(bm, roof, SY1 + 0.03, SY0, 0)                                    # roof panel
box(bm, X(642), X(663), Z(578), Z(505), SY1, SY0)                      # roof side posts
box(bm, X(851), X(872), Z(578), Z(505), SY1, SY0)
box(bm, X(640), X(878), Z(632), Z(582), SY1 + 0.04, SY0)               # plank
box(bm, X(636), X(882), Z(588), Z(570), SY1 - 0.03, SY0, 1)            # top beam
box(bm, X(636), X(882), Z(652), Z(632), SY1 - 0.03, SY0, 1)            # bottom beam
box(bm, X(636), X(660), Z(655), Z(567), SY1 - 0.05, SY0, 1)            # end posts
box(bm, X(858), X(882), Z(655), Z(567), SY1 - 0.05, SY0, 1)
for xs in (X(680), X(838)):                                             # struts into the rock
    box(bm, xs - 0.08, xs + 0.08, Z(600) - 0.08, Z(600) + 0.08, SY0 - 0.01, max(sy) + 0.4, 1)
for x, y in ((648, 578), (870, 578), (648, 642), (870, 642), (652, 512), (862, 512), (757, 492)):  # rivets
    c = Vector((X(x), SY1 - 0.07, Z(y)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.07, radius2=0.05, depth=0.06,
                          matrix=Matrix.Translation(c) @ Matrix.Rotation(math.pi / 2, 4, "X"))
for f in bm.faces:
    if f.material_index == 0 and all(abs(v.co.y - (SY1 - 0.07)) < 0.05 for v in f.verts):
        f.material_index = 2
make_obj("thunderpeak_sign_01", bm, "sign", Vector((X(757), SY0, Z(655))), ["wood", "wood_dark", "metal"], "man")

bm = bmesh.new()
ey0, ey1 = SY1 - 0.06, SY1 + 0.06
cap = [(X(757) + 0.27 * math.cos(a), Z(530) + 0.2 * math.sin(a)) for a in [math.pi * i / 6 for i in range(7)]]
prism(bm, cap, ey0 + 0.03, ey1)                                         # mushroom cap (half ellipse)
prism(bm, [(X(748), Z(560)), (X(766), Z(560)), (X(763), Z(530)), (X(751), Z(530))], ey0 + 0.03, ey1)  # stem
prism(bm, [(X(668), Z(592)), (X(705), Z(592)), (X(686.5), Z(609))], ey0, ey1, 1)   # hourglass (tips kept apart: no bow-tie vertex)
prism(bm, [(X(686.5), Z(613)), (X(705), Z(630)), (X(668), Z(630))], ey0, ey1, 1)
for x in (720, 752, 784, 816):
    box(bm, X(x), X(x + 18), Z(613), Z(607), ey0, ey1, 1)
make_obj("thunderpeak_signemblem_01", bm, "sign", Vector((X(757), ey1, Z(632))), ["cream", "glow"], "man")

# ---------------------------------------------------------------- lanterns
for k, xp in enumerate((685, 830)):
    hx, hy, hz = X(xp), SY1 + 0.08, Z(650)
    bm = bmesh.new()
    box(bm, hx - 0.03, hx + 0.03, hz - 0.2, hz + 0.02, hy - 0.03, hy + 0.03, 0)           # hanger
    bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.26, radius2=0.06, depth=0.16,
                          matrix=Matrix.Translation((hx, hy, hz - 0.28)) @ Matrix.Rotation(math.pi / 4, 4, "Z"))
    nf = len(bm.faces)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.2, radius2=0.2, depth=0.42,
                          matrix=Matrix.Translation((hx, hy, hz - 0.57)) @ Matrix.Rotation(math.pi / 4, 4, "Z"))
    bm.faces.ensure_lookup_table()
    for f in bm.faces[nf:]:
        f.material_index = 1
    bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.17, radius2=0.24, depth=0.08,
                          matrix=Matrix.Translation((hx, hy, hz - 0.82)) @ Matrix.Rotation(math.pi / 4, 4, "Z"))
    for sx in (-0.15, 0.15):  # frame posts at the glass corners
        for sy_ in (-0.15, 0.15):
            box(bm, hx + sx - 0.025, hx + sx + 0.025, hz - 0.8, hz - 0.34, hy + sy_ - 0.025, hy + sy_ + 0.025, 0)
    make_obj(f"thunderpeak_lantern_{k + 1:02d}", bm, "lantern", Vector((hx, hy, hz + 0.02)), ["metal", "lamp"], "man")

# ---------------------------------------------------------------- clouds (round low-poly, one mesh each)
def cloud(name, lobes_px, ymid, zflat, tris):
    # metaball lobes blend into one soft surface (no ball cluster), then flat underside + decimate to low-poly planes
    mb = bpy.data.metaballs.new(name)
    mb.resolution = mb.render_resolution = 0.08
    mb.threshold = 0.6  # with MB_R: lobes blend into one surface but keep their bumps
    for x, y, r, dy in lobes_px:
        e = mb.elements.new()
        e.co = (X(x), ymid + dy * 0.5, Z(y))
        e.radius = r * S * MB_R
    ob = bpy.data.objects.new("_cloud", mb)
    sc.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.metaballs.remove(mb)
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, Z(zflat)), plane_no=(0, 0, 1), clear_inner=True)
    edges = [e for e in bm.edges if e.is_boundary]
    bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    ob = bpy.data.objects.new("_cloud", me)
    sc.collection.objects.link(ob)
    dm = ob.modifiers.new("d", "DECIMATE")
    dm.ratio = tris / len(bm.faces)
    bm.free()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    bm.from_object(ob, dg)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    vs = [v.co.copy() for v in bm.verts]
    return make_obj(name, bm, "cloud", base_origin(vs), ["cloud"], "round")


MB_R = 1.7  # metaball radius per lobe radius: at threshold 0.6 a lone ball shows at ~0.58 of its radius
ap = 0.9  # main summit y
cloud("thunderpeak_cloud_01", [
    (732, 182, 34, -0.6), (795, 135, 52, -0.7), (872, 88, 58, -0.6), (958, 80, 62, -0.5), (1032, 112, 54, -0.4),
    (1082, 160, 42, -0.3), (890, 172, 48, -0.9), (995, 172, 45, -0.8), (830, 150, 55, 0.8), (950, 125, 62, 0.9),
    (1050, 150, 50, 0.8), (775, 180, 38, 0.5)], ap, 215, 450)
cloud("thunderpeak_cloud_02", [
    (428, 310, 30, -0.3), (472, 272, 45, -0.4), (540, 238, 48, -0.3), (602, 258, 44, -0.2), (656, 292, 33, -0.1),
    (520, 302, 42, -0.6), (500, 280, 42, 0.6), (590, 270, 42, 0.6)], 1.2, 335, 340)
ry = on_rock(X(1000), Z(330)) + 0.6
cloud("thunderpeak_cloud_03", [
    (992, 328, 25, -0.1), (1035, 302, 36, 0.0), (1087, 292, 38, 0.1), (1125, 322, 25, 0.0), (1060, 325, 30, -0.4)], ry, 357, 200)

# ---------------------------------------------------------------- grass tufts (smooth closed blades)
def blade(bm, base, ang, lean, h, w):
    d = Vector((math.cos(ang), math.sin(ang), 0))
    side = Vector((-d.y, d.x, 0))
    levels = []
    for t in (0.0, 0.45, 0.8):
        c = base + Vector((0, 0, h * t)) + d * lean * h * t * t
        ww = w * (1 - 0.7 * t)
        levels.append([bm.verts.new(c + side * ww), bm.verts.new(c - side * ww), bm.verts.new(c - d * ww * 0.6)])
    tip = bm.verts.new(base + Vector((0, 0, h)) + d * lean * h)
    bm.faces.new(levels[0][::-1])
    for a, b in zip(levels, levels[1:]):
        for i in range(3):
            j = (i + 1) % 3
            bm.faces.new((a[i], a[j], b[j], b[i]))
    for i in range(3):
        bm.faces.new((levels[-1][i], levels[-1][(i + 1) % 3], tip))


ROCK_BVHS = [BVHTree.FromPolygons([ob.matrix_world @ v.co for v in ob.data.vertices], [p.vertices[:] for p in ob.data.polygons]) for ob in ROCKS]


def inside(p):
    """Inside any rock: odd number of crossings straight up, per closed rock mesh."""
    up = Vector((0, 0, 1))
    for t in ROCK_BVHS:
        n, o = 0, p.copy()
        while True:
            hit = t.ray_cast(o, up)[0]
            if hit is None:
                break
            n += 1
            o = hit + up * 1e-4
        if n % 2:
            return True
    return False


def grass_base(x, z, back=False):
    """First up-facing rock surface behind the view point (front or back); ground tufts stand at z = 0 before the rock."""
    loc, _ = hit_front(bvh, x, z + 0.05, back)
    step = -0.12 if back else 0.12
    if z < 0.3:
        return Vector((x, loc.y - step * 1.7, 0.0))
    for i in range(20):
        hit, n, _, _ = bvh.ray_cast(Vector((x, loc.y + step * i, z + 0.8)), Vector((0, 0, -1)), 1.6)
        if hit and n.z > 0.5 and not inside(hit + Vector((0, 0, 0.35))):
            return hit
    return loc


GRASS = [(415, 485), (635, 402), (420, 650), (505, 915), (1000, 580), (1160, 752), (965, 915)]  # tuft bottoms (front)
GRASS_BACK = [(600, 600), (1000, 580), (1120, 700), (420, 720)]  # front-view px of tufts on the back terraces
for k, (xp, yp, back) in enumerate([(x, y, False) for x, y in GRASS] + [(x, y, True) for x, y in GRASS_BACK]):
    rng = random.Random(300 + k)
    base = grass_base(X(xp), Z(yp), back)
    if base.z > 0.01:
        base.z -= 0.06  # sink into the rock top; ground tufts stay at z = 0
    bm = bmesh.new()
    for b in range(5):
        ang = math.radians((90 if back else -90) + (b - 2) * 32 + rng.uniform(-10, 10))
        off = Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.08, 0.08), 0))
        blade(bm, base + off, ang, rng.uniform(0.35, 0.6), rng.uniform(0.65, 0.95) * (0.8 if b in (0, 4) else 1), 0.15)
    print(f"GRASS {k + 1} buried verts {sum(inside(v.co) for v in bm.verts)}/{len(bm.verts)} (15 = sunk bases)")
    make_obj(f"thunderpeak_grass_{k + 1:02d}", bm, "grass", base.copy(), ["grass"], "smooth")

# ---------------------------------------------------------------- UVs + save
meshes = [o for o in sc.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.preferences.filepaths.save_version = 0  # no thunderpeak.blend1 backup beside the deliverable
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "thunderpeak.blend"))
print("BUILD OK", len(meshes), "meshes", sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons), "tris")
