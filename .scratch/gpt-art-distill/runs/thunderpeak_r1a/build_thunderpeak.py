"""Thunderpeak build: rebuilds the whole asset from an empty scene and saves thunderpeak.blend.

blender -b --factory-startup --python build_thunderpeak.py -- [blockout|full]
Concept measurements and the px -> world mapping are in concept_notes.md.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = argv[0] if argv else "full"
A = "thunderpeak"
rng = random.Random(11)
TAU = 2 * math.pi


def W(px, py):
    """Concept pixel -> world (x, z)."""
    return ((px - 780) / 100, (905 - py) / 100)


# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)
SC = bpy.context.scene
COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(f"{A}_{name}")
        SC.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


TMP = coll("tmp")


# ---------------------------------------------------------------- mesh helpers
def tidy(bm, dissolve_deg=0.0):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    for _ in range(2):
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
        if dissolve_deg:
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(dissolve_deg), verts=bm.verts, edges=bm.edges)
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    bad = [f for f in bm.faces if f.calc_area() < 1e-8]
    if bad:
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-3)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def new_obj(name, bm, c=TMP, dissolve_deg=0.0, clean=True):
    if clean:
        tidy(bm, dissolve_deg)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    c.objects.link(ob)
    return ob


def edit(ob, fn, dissolve_deg=0.0):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    fn(bm)
    tidy(bm, dissolve_deg)
    bm.to_mesh(ob.data)
    bm.free()


def hull(name, pts, c=TMP, dissolve_deg=2.0):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    res = bmesh.ops.convex_hull(bm, input=vs)
    junk = list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
    if junk:
        bmesh.ops.delete(bm, geom=junk, context="VERTS")
    return new_obj(name, bm, c, dissolve_deg)


def add_prism(bm, poly, y0, y1, mat=None):
    """Polygon in XZ extruded along Y; returns its faces."""
    f = bm.faces.new([bm.verts.new((x, y0, z)) for x, z in poly])
    res = bmesh.ops.extrude_face_region(bm, geom=[f])
    new_faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]
    for g in res["geom"]:
        if isinstance(g, bmesh.types.BMVert):
            g.co.y = y1
    faces = {f, *new_faces}
    for e in f.edges:
        faces.update(e.link_faces)
    faces = list(faces)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    if mat is not None:
        for g in faces:
            g.material_index = mat
    return faces


def prism(name, polys, y0, y1, c=TMP):
    bm = bmesh.new()
    for p in polys:
        add_prism(bm, p, y0, y1)
    return new_obj(name, bm, c)


def strip_poly(pts, wl, wr=None, miter_min=0.3):
    """Open polyline (x, z) -> simple polygon, wl to the left and wr to the right of travel."""
    wr = wl if wr is None else wr

    def nrm(a, b):
        dx, dz = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dz)
        return (-dz / ln, dx / ln)

    L, R = [], []
    for i, p in enumerate(pts):
        if i == 0:
            n, m = nrm(pts[0], pts[1]), 1.0
        elif i == len(pts) - 1:
            n, m = nrm(pts[-2], pts[-1]), 1.0
        else:
            a, b = nrm(pts[i - 1], p), nrm(p, pts[i + 1])
            n = (a[0] + b[0], a[1] + b[1])
            ln = math.hypot(*n)
            n = (n[0] / ln, n[1] / ln)
            m = 1 / max(miter_min, n[0] * a[0] + n[1] * a[1])
        L.append((p[0] + n[0] * wl * m, p[1] + n[1] * wl * m))
        R.append((p[0] - n[0] * wr * m, p[1] - n[1] * wr * m))
    return L + R[::-1]


def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)


def boolean(ob, other, op):
    before = len(ob.data.vertices)
    m = ob.modifiers.new("bool", "BOOLEAN")
    m.operation = op
    m.solver = "MANIFOLD"
    m.object = other
    apply_mods(ob)
    edit(ob, lambda bm: None, dissolve_deg=0.5)
    print(f"  bool {op:10s} {ob.name} <- {other.name}: {before} -> {len(ob.data.vertices)} verts")


def dup(ob, name=None):
    c = ob.copy()
    c.data = ob.data.copy()
    c.name = name or ob.name + "_dup"
    TMP.objects.link(c)
    return c


def kill(*obs):
    for o in obs:
        me = o.data
        bpy.data.objects.remove(o)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)


def inflated(ob, d):
    c = dup(ob)

    def fn(bm):
        bm.normal_update()
        moves = [(v, v.normal * d * min(2.5, v.calc_shell_factor())) for v in bm.verts]
        for v, mv in moves:
            v.co += mv

    edit(c, fn)
    return c


def surface_strip(name, poly, y0, y1, solids, skins, d, c, minus=()):
    """Raised strip that follows the facets: (prism of poly) ∩ inflated skins − solids."""
    pr = prism(name, [poly], y0, y1, c)
    infl = [inflated(s, d) for s in skins]
    for o in infl[1:]:
        boolean(infl[0], o, "UNION")
    boolean(pr, infl[0], "INTERSECT")
    for s in list(solids) + list(minus):
        boolean(pr, s, "DIFFERENCE")
    kill(*infl)
    return pr


def point_in_poly(x, z, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
        j = i
    return inside


# ---------------------------------------------------------------- generators
def ring(cx, cy, z, rx, ry, n, jit_r=0.1, jit_a=0.3, jit_z=0.0, a0=None):
    a0 = rng.uniform(0, TAU) if a0 is None else a0
    out = []
    for i in range(n):
        a = a0 + TAU * (i + rng.uniform(-jit_a, jit_a)) / n
        r = rng.uniform(1 - jit_r, 1 + jit_r * 0.5)
        out.append((cx + math.cos(a) * rx * r, cy + math.sin(a) * ry * r, z + rng.uniform(-jit_z, jit_z)))
    return out


def peak(name, apex, rings, c):
    """rings: (z, rx, ry, ox, oy, n). Convex hull of jittered rings under an apex."""
    pts = [apex]
    for z, rx, ry, ox, oy, n in rings:
        pts += ring(apex[0] + ox, apex[1] + oy, z, rx, ry, n, jit_r=0.16, jit_a=0.35, jit_z=0.25)
    return hull(name, pts, c, dissolve_deg=2.0)


def block(name, cx, cy, w, d, ztop, c, n=6, taper=None, lean=None, tilt=(0.0, 0.0), cham=0.2, z0=-0.05):
    """Chunky faceted block: base ring, a partial facet-break ring, leaned shoulder ring, chamfered top."""
    h = ztop - z0
    if taper is None:  # tall blocks slope more so they read as buttresses, not pillars
        taper = 0.78 if h < 2.5 else 0.7
    if lean is None:  # lean into the mountain: toward x = 0 and toward its y centre
        lean = (-0.05 * max(-1.0, min(1.0, cx / 2)), 0.09 if cy < 1.0 else -0.07)
    a0 = rng.uniform(0, TAU)
    angs = [a0 + TAU * (i + rng.uniform(-0.28, 0.28)) / n for i in range(n)]
    rads = [rng.uniform(0.86, 1.05) for _ in range(n)]
    rx, ry = w / 2, d / 2

    def ztop_at(x, y):
        return ztop + tilt[0] * (x - cx) + tilt[1] * (y - cy)

    tx, ty = cx + lean[0] * h, cy + lean[1] * h
    pts = []
    for a, r in zip(angs, rads):
        ca, sa = math.cos(a), math.sin(a)
        pts.append((cx + ca * rx * r, cy + sa * ry * r, z0))
        a2 = a + rng.uniform(-0.15, 0.15) * TAU / n  # shoulder twisted against the base: no straight prism walls
        r2 = r * rng.uniform(0.9, 1.05)
        x, y = tx + math.cos(a2) * rx * r2 * taper, ty + math.sin(a2) * ry * r2 * taper
        pts.append((x, y, ztop_at(x, y) - cham * rng.uniform(0.9, 1.5)))
        rad = Vector((x - tx, y - ty))
        k = max(0.35, 1 - cham * rng.uniform(0.8, 1.2) / rad.length)  # same horizontal chamfer all round
        x, y = tx + rad.x * k, ty + rad.y * k
        pts.append((x, y, ztop_at(x, y) + rng.uniform(-0.05, 0.05)))
    for a, r in zip(angs, rads):  # facet breaks: a few points just outside the straight wall
        if rng.random() < 0.5:
            t = rng.uniform(0.3, 0.65)
            k = (1 + (taper - 1) * t) * r * rng.uniform(1.0, 1.05)
            am = a + TAU / (2 * n) * rng.uniform(0.6, 1.4)
            pts.append((cx + lean[0] * h * t + math.cos(am) * rx * k * 0.97, cy + lean[1] * h * t + math.sin(am) * ry * k * 0.97,
                        z0 + h * t))
    return hull(name, pts, c, dissolve_deg=4.0)


def cloud(name, puffs, zcut, c):
    parts = []
    for i, (x, y, z, r) in enumerate(puffs):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
        for v in bm.verts:
            v.co = Vector((v.co.x * rng.uniform(0.94, 1.06), v.co.y * rng.uniform(0.94, 1.06),
                           v.co.z * rng.uniform(0.94, 1.06) * 0.8)) + Vector((x, y, z))
        parts.append(new_obj(f"{name}_p{i}", bm))
    base = parts[0]
    for p in parts[1:]:
        boolean(base, p, "UNION")
    xs = [p[0] for p in puffs]
    cut = prism(name + "_cut", [[(min(xs) - 3, zcut - 5), (max(xs) + 3, zcut - 5), (max(xs) + 3, zcut), (min(xs) - 3, zcut)]], -20, 20)
    boolean(base, cut, "DIFFERENCE")
    edit(base, lambda bm: None, dissolve_deg=5.0)
    kill(cut, *parts[1:])
    base.name = name
    TMP.objects.unlink(base)
    c.objects.link(base)
    return base


def blade_tuft(name, base, c, n=5, h=0.38, spread=0.6):
    bm = bmesh.new()
    a0 = rng.uniform(0, TAU)
    for i in range(n):
        a = a0 + TAU * i / n + rng.uniform(-0.4, 0.4)
        out = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-out.y, out.x, 0))
        hh = h * rng.uniform(0.7, 1.2)
        wb = 0.05 * rng.uniform(0.8, 1.2)
        lean = spread * rng.uniform(0.6, 1.1)
        b = Vector(base) + out * 0.03 + Vector((0, 0, -0.04))
        m = b + out * hh * lean * 0.35 + Vector((0, 0, hh * 0.55))
        tip = b + out * hh * lean + Vector((0, 0, hh))
        v = [bm.verts.new(p) for p in (b - side * wb, b + side * wb, m + side * wb * 0.7, m - side * wb * 0.7, tip)]
        bm.faces.new((v[0], v[1], v[2], v[3]))
        bm.faces.new((v[3], v[2], v[4]))
    return new_obj(name, bm, c)


# ---------------------------------------------------------------- materials
def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = 0.8
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


MAT = {
    "rock": mat("rock", (0.30, 0.24, 0.62)),
    "cloud": mat("cloud", (0.90, 0.88, 0.96)),
    "glow": mat("glow", (1.0, 0.78, 0.08), emit=3.0),
    "tunnel": mat("tunnel", (0.06, 0.03, 0.015)),
    "tunnel_glow": mat("tunnel_glow", (0.45, 0.18, 0.04), emit=0.6),
    "wood": mat("wood", (0.42, 0.22, 0.09)),
    "plank": mat("plank", (0.26, 0.13, 0.06)),
    "metal": mat("metal", (0.20, 0.17, 0.16)),
    "cream": mat("cream", (0.95, 0.86, 0.68)),
    "lamp": mat("lamp", (1.0, 0.62, 0.15), emit=4.0),
    "grass": mat("grass", (0.92, 0.72, 0.06)),
}

# ---------------------------------------------------------------- primary forms
print("== primary")
C_PEAK = coll("peaks")
peak_main = peak(f"{A}_peak_01", (1.45, 1.3, 7.6), [
    (7.1, 0.60, 0.45, -0.15, 0.0, 5),
    (6.3, 1.75, 0.95, -0.55, 0.0, 7),
    (5.2, 2.40, 1.40, -0.60, 0.0, 7),
    (4.2, 2.60, 1.65, -0.30, 0.0, 8),
    (3.0, 2.90, 1.90, -0.10, 0.0, 8),
    (1.4, 3.20, 2.10, 0.0, 0.0, 8),
    (-0.05, 3.40, 2.20, 0.0, 0.0, 8),
], C_PEAK)
peak_left = peak(f"{A}_peak_02", (-2.1, 1.6, 6.3), [
    (5.8, 0.55, 0.45, -0.05, 0.0, 5),
    (5.0, 1.30, 0.95, -0.15, 0.0, 7),
    (4.0, 2.20, 1.45, -0.25, 0.0, 7),
    (2.0, 2.50, 1.75, -0.1, 0.0, 8),
    (-0.05, 2.60, 1.90, 0.0, 0.0, 8),
], C_PEAK)

# front ridge: steep lower face for the tunnel, crest rising to the right into the main peak
rp = []
for x in (-2.7, -1.75, -0.8, 0.1, 1.0, 1.9):
    rp.append((x + rng.uniform(-0.15, 0.15), -1.85 + rng.uniform(-0.08, 0.08), -0.05))
    rp.append((x + rng.uniform(-0.15, 0.15), -1.62 + rng.uniform(-0.1, 0.1), 2.6 + rng.uniform(-0.2, 0.2)))
    rp.append((x * 0.97 + rng.uniform(-0.15, 0.15), -0.95 + rng.uniform(-0.2, 0.2), 4.0 + 0.12 * x + rng.uniform(-0.2, 0.2)))
    rp.append((x * 0.95, 0.15 + rng.uniform(-0.25, 0.25), 5.0 + 0.12 * x + rng.uniform(-0.2, 0.2)))
    rp.append((x * 0.95, 1.6, 4.6 + 0.1 * x))
    rp.append((x * 1.05, 2.0, -0.05))
ridge = hull(f"{A}_ridge_01", rp, C_PEAK, dissolve_deg=2.0)

# ---------------------------------------------------------------- secondary: rock blocks
print("== blocks")
C_ROCK = coll("rocks")
# Terraces: each block reaches back into the mass behind it (yb) so nothing stands free.
BLOCKS = [  # key, x0, x1, y front, y back, z0, ztop, kwargs
    ("L1", -4.75, -2.20, -3.00, 0.6, -0.05, 1.30, dict(tilt=(0.05, 0.12), n=7)),
    ("L2", -2.25, -1.45, -2.75, -2.0, -0.05, 0.60, dict(taper=0.72)),
    ("L4", -5.52, -4.32, -1.70, 0.6, -0.05, 1.95, dict(tilt=(0.3, 0.0))),
    ("L3", -4.85, -2.75, -2.00, 0.6, 0.50, 2.70, dict(tilt=(0.08, 0.1))),
    ("L6", -4.82, -3.42, -1.00, 1.2, 1.80, 3.95, dict(tilt=(0.45, 0.0))),
    ("L7", -3.30, -2.15, -1.95, 0.4, 0.50, 3.60, dict(tilt=(0.0, 0.1))),
    ("L5", -3.90, -2.40, -1.00, 1.0, 3.00, 4.55, dict(tilt=(0.1, 0.05), n=7)),
    ("M1", -2.90, -1.40, -1.30, 0.4, 3.90, 5.05, dict(tilt=(0.12, -0.1), cham=0.12, taper=0.85, n=7)),
    ("R2", 1.25, 2.75, -3.00, -2.0, -0.05, 1.15, dict(taper=0.72)),
    ("R3", 2.65, 4.75, -2.90, 0.4, -0.05, 1.45, dict(tilt=(-0.05, 0.1), n=7)),
    ("R1", 1.60, 3.50, -2.20, 0.4, -0.05, 3.20, dict(tilt=(0.05, 0.1), n=7)),
    ("R6", 4.02, 5.12, -1.60, 0.8, -0.05, 2.20, dict(tilt=(-0.3, 0.0))),
    ("R4", 2.90, 4.80, -1.60, 0.8, 1.00, 3.30, dict(tilt=(-0.08, 0.05))),
    ("R5", 3.00, 4.20, -0.80, 1.0, 2.60, 4.40, dict(n=7)),
    ("R7", 1.60, 3.40, -1.15, 0.8, 3.00, 5.30, dict(tilt=(0.06, 0.08), n=7)),
    ("M2", -0.10, 1.80, -1.00, 0.5, 4.20, 5.40, dict(tilt=(0.08, 0.0), cham=0.1, taper=0.9)),
    ("B1", -5.20, -3.30, 0.80, 3.0, -0.05, 1.60, dict(tilt=(0.15, 0.0))),
    ("B2", -3.80, -1.30, 2.30, 4.2, -0.05, 1.25, dict(n=7, tilt=(0.0, -0.1))),
    ("B3", -1.50, 0.90, 2.50, 4.4, -0.05, 2.10, dict(tilt=(0.05, -0.12))),
    ("B4", 0.80, 3.00, 2.50, 4.2, -0.05, 1.40, dict(n=7)),
    ("B5", 2.90, 5.00, 1.40, 3.8, -0.05, 2.00, dict(tilt=(-0.12, 0.0))),
    ("B6", -2.40, -0.20, 2.20, 3.9, 1.00, 3.00, dict(n=7, tilt=(0.0, -0.1))),
    ("B7", 1.70, 3.70, 2.10, 3.8, 1.10, 3.30, dict(n=7, tilt=(0.0, -0.1))),
    ("B8", 4.00, 5.25, 0.20, 2.4, -0.05, 2.30, dict()),
    ("B9", -4.60, -2.60, 1.40, 3.3, 1.20, 3.10, dict(tilt=(0.1, -0.05))),
    ("B10", -3.20, -1.40, 1.80, 3.6, 2.60, 4.50, dict(tilt=(0.0, -0.1))),
    ("B11", -0.40, 2.60, 1.60, 3.3, 3.60, 4.60, dict(n=7, tilt=(0.1, -0.15), cham=0.15)),
    ("B12", 2.40, 3.90, 1.20, 3.3, 2.80, 4.30, dict(tilt=(-0.05, -0.08))),
    ("S1", 2.80, 4.20, 0.80, 2.8, 2.20, 3.80, dict(n=7, tilt=(-0.15, 0.0))),
    ("S2", -4.70, -3.30, 0.40, 2.6, 1.80, 3.50, dict(tilt=(0.15, 0.0))),
]
blocks = {}
for i, (key, x0, x1, yf, yb, z0, zt, kw) in enumerate(BLOCKS):
    blocks[key] = block(f"{A}_rock_{i + 1:02d}", (x0 + x1) / 2, (yf + yb) / 2, x1 - x0, yb - yf, zt, C_ROCK, z0=z0, **kw)

# ---------------------------------------------------------------- clouds
print("== clouds")
C_CLOUD = coll("clouds")


def puffs(lst, y0):
    """(px, py, r_px, dy): front row dy < 0, back row dy > 0 so the cloud has depth from the side."""
    out = []
    for px, py, r, dy in lst:
        x, z = W(px, py)
        out.append((x, y0 + dy + rng.uniform(-0.1, 0.1), z, r / 100 * 1.15))
    return out


cloud(f"{A}_cloud_01", puffs([(745, 180, 50, -0.35), (830, 135, 62, -0.35), (905, 100, 70, -0.3), (1025, 150, 60, -0.35),
                              (1080, 190, 38, -0.2), (900, 180, 70, 0.05), (990, 185, 50, 0.1), (850, 115, 55, 0.45),
                              (880, 85, 58, 0.45), (1010, 160, 52, 0.45)], 1.3),
      W(0, 225)[1], C_CLOUD)
cloud(f"{A}_cloud_02", puffs([(440, 310, 32, -0.3), (505, 272, 46, -0.3), (575, 255, 46, -0.25), (630, 290, 36, -0.3),
                              (540, 262, 44, 0.35), (600, 300, 32, 0.4), (470, 305, 30, 0.3), (425, 320, 28, -0.15),
                              (540, 300, 48, 0.05)], 1.6), W(0, 335)[1], C_CLOUD)
cloud(f"{A}_cloud_03", puffs([(1000, 312, 26, 0.0), (1045, 292, 36, 0.1), (1095, 300, 30, -0.05), (1128, 318, 20, 0.05),
                              (1060, 300, 30, 0.4)], 0.9), W(0, 335)[1], C_CLOUD)

if STAGE == "full":
    # ------------------------------------------------------------ tunnel
    print("== tunnel")
    C_TUN = coll("tunnel")
    OPEN = [W(670, 905), W(615, 728), W(675, 652), W(848, 652), W(888, 728), W(858, 905)]
    OPEN = [(x, max(z, 0.0)) for x, z in OPEN]
    BACK_Y = 0.40
    ridge_hull = dup(ridge, "ridge_hull")
    cutter = prism("tunnel_cut", [OPEN], -6.0, BACK_Y)
    boolean(ridge, cutter, "DIFFERENCE")

    def tunnel_mats(bm):
        bm.normal_update()
        for f in bm.faces:
            f.material_index = 0
            cpt = f.calc_center_median()
            if cpt.y > BACK_Y + 0.02 or cpt.z < -0.01:
                continue
            near = point_in_poly(cpt.x, cpt.z, OPEN) or any(
                point_in_poly(cpt.x + dx, cpt.z + dz, OPEN) for dx, dz in ((0.02, 0), (-0.02, 0), (0, 0.02), (0, -0.02)))
            if near:
                f.material_index = 2 if (f.normal.y < -0.9 and cpt.y > BACK_Y - 0.02) else 1

    ridge.data.materials.clear()
    ridge.data.materials.append(MAT["rock"])
    ridge.data.materials.append(MAT["tunnel"])
    ridge.data.materials.append(MAT["tunnel_glow"])
    edit(ridge, tunnel_mats)

    # wooden frame just inside the mouth: opening chain from bottom-left to bottom-right
    frame_poly = strip_poly(OPEN, 0.03, 0.14)
    frame = prism(f"{A}_tunnelframe_01", [frame_poly], -1.62, -1.25, C_TUN)

    # glow chevrons just outside the opening (0.03 gap keeps them off the tunnel void)
    C_GLOW = coll("glow")
    left_chain = OPEN[:3]
    right_chain = OPEN[3:]
    def above_ground(poly):  # keeps the strip off the inflated skin under the ridge floor
        return [(x, max(z, 0.0)) for x, z in poly]

    glow_l = surface_strip(f"{A}_tunnelglow_01", above_ground(strip_poly(left_chain, 0.41, -0.03)), -6.0, 0.0,
                           [ridge], [ridge_hull], 0.08, C_GLOW, minus=[cutter])
    glow_r = surface_strip(f"{A}_tunnelglow_02", above_ground(strip_poly(right_chain, 0.41, -0.03)), -6.0, 0.0,
                           [ridge], [ridge_hull], 0.08, C_GLOW, minus=[cutter])

    # ------------------------------------------------------------ bolt
    print("== bolt")
    BOLT = [W(935, 140), W(812, 272), W(958, 262), W(660, 455), W(775, 452), W(905, 535), W(893, 655)]
    crest = [blocks["M1"], blocks["M2"]]
    bolt = surface_strip(f"{A}_bolt_01", strip_poly(BOLT, 0.21), -6.0, 1.3,
                         [ridge, peak_main, *crest], [ridge_hull, peak_main, *crest], 0.11, C_GLOW, minus=[cutter])
    kill(cutter, ridge_hull)

    # ------------------------------------------------------------ sign
    print("== sign")
    C_SIGN = coll("sign")
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()

    def front_hit(x, z, from_back=False):
        o = Vector((x, 20.0 if from_back else -20.0, z))
        hit, loc, *_ = SC.ray_cast(dg, o, Vector((0, -1 if from_back else 1, 0)))
        return loc if hit else None

    SX, SZ, LEAN = -0.15, 3.35, math.radians(18)
    sy = front_hit(SX, SZ).y
    SM = Matrix.Translation((SX, sy + 0.04, SZ)) @ Matrix.Rotation(-LEAN, 4, "X")

    def sign_obj(name, polys_by_mat, y0, y1, c=C_SIGN):
        """polys_by_mat: list of (material key, [polys]) in sign-local XZ; local -Y is the front."""
        bm = bmesh.new()
        keys = []
        for key, polys in polys_by_mat:
            if key not in keys:
                keys.append(key)
            for p in polys:
                add_prism(bm, p, y0, y1, keys.index(key))
        bm.transform(SM)
        ob = new_obj(name, bm, c)
        for k in keys:
            ob.data.materials.append(MAT[k])
        return ob

    def inset(poly, d):
        """Convex CCW polygon offset inward by d."""
        out = []
        for i in range(len(poly)):
            p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % len(poly)]
            a = Vector((-(p1[1] - p0[1]), p1[0] - p0[0])).normalized()
            b = Vector((-(p2[1] - p1[1]), p2[0] - p1[0])).normalized()
            n = (a + b).normalized()
            out.append(tuple(Vector(p1) + n * (d / n.dot(a))))
        return out

    def frame_ring(name, poly, w):
        outer = sign_obj(name, [("wood", [poly])], 0.02, -0.15)
        inner = sign_obj(name + "_in", [("wood", [inset(poly, w)])], 0.5, -0.5, TMP)
        boolean(outer, inner, "DIFFERENCE")
        kill(inner)
        return outer

    TOP = [(-1.05, 0.0), (1.05, 0.0), (1.05, 0.70), (0.0, 0.86), (-1.05, 0.70)]
    LOW = [(-1.22, -0.80), (1.22, -0.80), (1.22, -0.04), (-1.22, -0.04)]
    sign_obj(f"{A}_sign_board_01", [("plank", [TOP])], 0.0, -0.10)
    frame_ring(f"{A}_sign_frame_01", TOP, 0.11)
    sign_obj(f"{A}_sign_board_02", [("plank", [LOW])], 0.0, -0.10)
    frame_ring(f"{A}_sign_frame_02", LOW, 0.11)
    for i, px in enumerate((-1.14, 1.14)):
        post = [(px - 0.08, -0.92), (px + 0.08, -0.92), (px + 0.08, 0.80), (px, 0.92), (px - 0.08, 0.80)]
        sign_obj(f"{A}_sign_post_{i + 1:02d}", [("wood", [post])], 0.12, -0.18)
    mush = [(-0.07, -0.17), (0.07, -0.17), (0.055, 0.0)] + [
        (0.19 * math.cos(t), 0.17 * math.sin(t)) for t in [k * math.pi / 8 for k in range(9)]] + [(-0.055, 0.0)]
    mush = [(x - 0.0, z + 0.40) for x, z in mush]
    sign_obj(f"{A}_sign_icon_01", [("cream", [mush])], -0.08, -0.14)
    hg = [(-0.1, 0.13), (0.1, 0.13), (0.1, 0.1), (0.02, 0.0), (0.1, -0.1), (0.1, -0.13), (-0.1, -0.13), (-0.1, -0.1),
          (-0.02, 0.0), (-0.1, 0.1)]
    sign_obj(f"{A}_sign_icon_02", [("glow", [[(x - 0.80, z - 0.42) for x, z in hg]])], -0.08, -0.14)
    dashes = [[(x0, -0.44), (x0 + 0.15, -0.44), (x0 + 0.15, -0.40), (x0, -0.40)] for x0 in (-0.45, -0.17, 0.11, 0.39, 0.67)]
    sign_obj(f"{A}_sign_icon_03", [("glow", dashes)], -0.08, -0.13)

    # ------------------------------------------------------------ lanterns
    print("== lanterns")
    C_LAN = coll("lanterns")

    def lantern(name, top):
        bm = bmesh.new()

        def frustum(z0, r0, z1, r1, n, mi):
            a0 = math.pi / n
            lo = [bm.verts.new(top + Vector((r0 * math.cos(a0 + TAU * i / n), r0 * math.sin(a0 + TAU * i / n), z0))) for i in range(n)]
            hi = [bm.verts.new(top + Vector((r1 * math.cos(a0 + TAU * i / n), r1 * math.sin(a0 + TAU * i / n), z1))) for i in range(n)]
            fs = [bm.faces.new(lo[::-1]), bm.faces.new(hi)]
            fs += [bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i])) for i in range(n)]
            for f in fs:
                f.material_index = mi

        frustum(-0.16, 0.025, 0.02, 0.025, 4, 0)  # hanger rod into the board
        frustum(-0.30, 0.19, -0.14, 0.05, 6, 0)  # roof
        frustum(-0.70, 0.13, -0.30, 0.15, 6, 1)  # glass body
        frustum(-0.82, 0.08, -0.70, 0.17, 6, 0)  # base
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ob = new_obj(name, bm, C_LAN)
        ob.data.materials.append(MAT["metal"])
        ob.data.materials.append(MAT["lamp"])
        return ob

    for i, lx in enumerate((-0.85, 0.65)):
        hang = SM @ Vector((lx, -0.05, -0.80))
        lantern(f"{A}_lantern_{i + 1:02d}", hang)

    # ------------------------------------------------------------ grass
    print("== grass")
    C_GR = coll("grass")
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()

    def ledge(x, z, from_back=False):
        f = front_hit(x, z, from_back)
        if f is None:
            return None
        o = Vector((x, f.y + (-0.3 if from_back else 0.3), z + 1.2))
        hit, loc, *_ = SC.ray_cast(dg, o, Vector((0, 0, -1)))
        return loc if hit and loc.z > z - 1.0 else f

    tufts = []
    for px, py in ((420, 445), (635, 385), (415, 630), (1045, 545), (1160, 725)):
        tufts.append(ledge(*W(px, py)))
    for px, py in ((515, 885), (965, 885)):
        x, z = W(px, py)
        f = front_hit(x, 0.3)
        tufts.append(Vector((x, f.y - 0.12, 0.0)))
    for x, z in ((-2.4, 1.3), (2.6, 1.4)):
        tufts.append(ledge(x, z, from_back=True))
    for i, p in enumerate(tufts):
        blade_tuft(f"{A}_grass_{i + 1:02d}", p, C_GR, n=rng.choice((5, 6)), h=rng.uniform(0.5, 0.62))

# ---------------------------------------------------------------- delivery structure
print("== delivery")
for o in list(TMP.objects):
    kill(o)
bpy.data.collections.remove(TMP)

root = bpy.data.objects.new(f"{A}_root", None)
SC.collection.objects.link(root)

# single-material parts by name (prefix after "<asset>_"); ridge and lanterns carry their own slots
KIND_MAT = {"peak": "rock", "rock": "rock", "ridge": "rock", "cloud": "cloud", "bolt": "glow", "tunnelglow": "glow",
            "tunnelframe": "wood", "grass": "grass", "sign_board": "plank", "sign_frame": "wood", "sign_post": "wood",
            "sign_icon_01": "cream", "sign_icon_02": "glow", "sign_icon_03": "glow"}
# The concept is drawn from above, so its px heights include ~0.17 * depth; widen x so the ortho outline keeps its W:H.
X_FIT = Matrix.Diagonal((1.05, 1.0, 1.0, 1.0))
for ob in [o for o in SC.objects if o.type == "MESH"]:
    me = ob.data
    me.transform(X_FIT)
    part = ob.name[len(A) + 1:]
    if not ((part.startswith("ridge") and len(me.materials) == 3) or part.startswith("lantern")):
        key = max((k for k in KIND_MAT if part.startswith(k)), key=len)
        me.materials.clear()
        me.materials.append(MAT[KIND_MAT[key]])
        for p in me.polygons:
            p.material_index = 0
    vs = [v.co for v in me.vertices]
    lo = Vector([min(v[i] for v in vs) for i in range(3)])
    hi = Vector([max(v[i] for v in vs) for i in range(3)])
    if "lantern" in ob.name:
        pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z))  # hanging point
    elif "sign" in ob.name:
        pivot = Vector(((lo.x + hi.x) / 2, hi.y, (lo.z + hi.z) / 2))  # back face, mounts on the rock
    else:
        pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, max(lo.z, 0.0) if lo.z < 0.05 else lo.z))
    me.transform(Matrix.Translation(-pivot))
    ob.location = pivot
    ob.parent = root
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(30))

if STAGE == "full":
    bpy.ops.object.select_all(action="DESELECT")
    meshes = [o for o in SC.objects if o.type == "MESH"]
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.data.orphans_purge(do_recursive=True)
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in SC.objects if o.type == "MESH")
print(f"== {STAGE}: {len([o for o in SC.objects if o.type == 'MESH'])} meshes, {tris} tris")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
