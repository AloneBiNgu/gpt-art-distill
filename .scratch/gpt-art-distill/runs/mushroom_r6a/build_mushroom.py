"""Mushroom house build. Rebuilds from an empty scene:
blender -b --factory-startup --python build_mushroom.py"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
BLEND = os.path.join(OUT, "mushroom.blend")
rng = random.Random(11)
TAU = 2 * math.pi
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------------------------------------------------------- materials / scene structure
MATS = {}


def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new("mushroom_" + name)
    if m.node_tree is None:
        m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = 0.8
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
        bsdf.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*rgb, 1)
    MATS[name] = m


for n, c, e in (("cap", (0.62, 0.07, 0.04), 0), ("spot", (0.86, 0.76, 0.56), 0), ("gill", (0.84, 0.6, 0.3), 0),
                ("wood", (0.8, 0.57, 0.3), 0), ("plank", (0.14, 0.065, 0.03), 0), ("frame", (0.4, 0.2, 0.08), 0),
                ("metal", (0.1, 0.09, 0.08), 0), ("glow", (1.0, 0.62, 0.15), 4.0), ("tunnel", (0.05, 0.025, 0.012), 0),
                ("leaf", (0.24, 0.4, 0.07), 0), ("rock", (0.46, 0.43, 0.38), 0)):
    mat(n, c, e)

root = bpy.data.objects.new("mushroom_root", None)
sc.collection.objects.link(root)
COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new("mushroom_" + name)
        sc.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


# ---------------------------------------------------------------- geometry helpers
class Parts:
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, vf, mi=0):
        v, f = vf
        o = len(self.v)
        self.v += [Vector(p) for p in v]
        self.f += [tuple(i + o for i in fc) for fc in f]
        self.m += [mi] * len(f)
        return self


def loft(rings):
    """Rings of equal length (or 1 = pole) joined in sequence; open ends must be poles."""
    verts, idx = [], []
    for ring in rings:
        idx.append(list(range(len(verts), len(verts) + len(ring))))
        verts += [Vector(p) for p in ring]
    faces = []
    for a, b in zip(idx, idx[1:]):
        if len(a) == 1:
            faces += [(a[0], b[(i + 1) % len(b)], b[i]) for i in range(len(b))]
        elif len(b) == 1:
            faces += [(a[i], a[(i + 1) % len(a)], b[0]) for i in range(len(a))]
        else:
            n = len(a)
            faces += [(a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]) for i in range(n)]
    return verts, faces


def tloft(loops):
    """Closed cross-section loops swept round a closed path (torus topology)."""
    m, n = len(loops[0]), len(loops)
    verts = [Vector(p) for lp in loops for p in lp]
    faces = []
    for i in range(n):
        a, b = i * m, ((i + 1) % n) * m
        faces += [(a + j, a + (j + 1) % m, b + (j + 1) % m, b + j) for j in range(m)]
    return verts, faces


def revolve(profile, segs, deform, stagger=False):
    """profile (r, z) top to bottom, r=0 ends are poles; deform(x, y, z, t, i) -> point.
    stagger: every other ring turns half a segment, so facets break into triangles instead of long meridian creases."""
    rings = []
    for k, (r, z) in enumerate(profile):
        if r < 1e-6:
            rings.append([deform(0.0, 0.0, z, 0.0, -1)])
        else:
            off = 0.5 * (k % 2) if stagger else 0.0
            ts = [TAU * (i + off) / segs for i in range(segs)]
            rings.append([deform(r * math.cos(t), r * math.sin(t), z, t, i) for i, t in enumerate(ts)])
    v, f = loft(rings)
    if stagger:  # split each skewed quad along its shorter diagonal
        tri = []
        for fc in f:
            if len(fc) == 4:
                a, b, c, d = fc
                tri += [(a, b, c), (a, c, d)] if (v[a] - v[c]).length < (v[b] - v[d]).length else [(a, b, d), (b, c, d)]
            else:
                tri.append(fc)
        f = tri
    return v, f


def tube(path, radii, segs, rot=0.0, aspect=1.0):
    """Tube along a path; radius 0 at an end makes a pole; aspect squashes the section along the binormal."""
    path = [Vector(p) for p in path]
    rings, nrm = [], None
    for k, p in enumerate(path):
        t = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
        if nrm is None:
            nrm = t.cross(Vector((0, 1, 0))) if abs(t.y) < 0.9 else t.cross(Vector((1, 0, 0)))
        nrm = (nrm - t * nrm.dot(t)).normalized()
        b = t.cross(nrm)
        r = radii[k]
        if r < 1e-6:
            rings.append([p])
        else:
            rings.append([p + r * (math.cos(TAU * i / segs + rot) * nrm + aspect * math.sin(TAU * i / segs + rot) * b)
                          for i in range(segs)])
    return loft(rings)


def box(p0, p1, w):
    """Square-section bar from p0 to p1."""
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    a = (d.cross(Vector((0, 0, 1))) if abs(d.z) < 0.9 else d.cross(Vector((1, 0, 0)))).normalized()
    b = d.cross(a)

    def sq(p):
        return [p + (a * sx + b * sy) * (w / 2) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    return loft([[p0], sq(p0), sq(p1), [p1]])


def slab(outline, t, ch, O, U, V, F, d0=0.0):
    """Chamfered prism of a convex 2D outline (a along U, b along V), depth along F centred at d0."""
    ca = sum(p[0] for p in outline) / len(outline)
    cb = sum(p[1] for p in outline) / len(outline)

    def P(a, b, d):
        return O + U * a + V * b + F * d

    def ins(k):
        out = []
        for a, b in outline:
            v = Vector((ca - a, cb - b))
            v = v.normalized() * min(k, v.length * 0.5) if v.length > 1e-6 else v
            out.append((a + v.x, b + v.y))
        return out

    ft, bk = d0 + t / 2, d0 - t / 2
    if ch <= 0:
        return loft([[P(ca, cb, ft)], [P(a, b, ft) for a, b in outline], [P(a, b, bk) for a, b in outline], [P(ca, cb, bk)]])
    i = ins(ch)
    return loft([[P(ca, cb, ft)], [P(a, b, ft) for a, b in i], [P(a, b, ft - ch) for a, b in outline],
                 [P(a, b, bk + ch) for a, b in outline], [P(a, b, bk) for a, b in i], [P(ca, cb, bk)]])


def rect(a0, a1, b0, b1):
    return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]


def interp(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def clean(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


SHARP = {"hard": 35, "lowpoly": 19, "smooth": None}
OBJS = {}


def make_obj(name, parts, mats, group, pivot=(0, 0, 0), style="smooth", smooth_mats=(), smooth_edge=None):
    """Shade smooth, sharp by angle per style; edges only touching smooth_mats, or matching smooth_edge(world a, b), stay soft."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in parts.v], [], parts.f)
    for p, mi in zip(me.polygons, parts.m):
        p.material_index = mi
    bm = bmesh.new()
    bm.from_mesh(me)
    clean(bm)
    ang = SHARP[style]
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        sharp = bool(ang) and len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(ang)
        if sharp and smooth_mats and all(f.material_index in smooth_mats for f in e.link_faces):
            sharp = False
        if sharp and smooth_edge and smooth_edge(e.verts[0].co, e.verts[1].co):
            sharp = False
        e.smooth = not sharp
    bmesh.ops.translate(bm, vec=-Vector(pivot), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(MATS[m])
    ob = bpy.data.objects.new(name, me)
    ob.location = pivot
    coll(group).objects.link(ob)
    ob.parent = root
    OBJS[name] = ob
    return ob


def bvh(parts):
    return BVHTree.FromPolygons([tuple(v) for v in parts.v], parts.f)


def pad(tree, origin, direction, a, b, thick, segs, up=Vector((0, 0, 1))):
    """Raised rounded pad that follows the surface hit by the ray."""
    hit, n, _, _ = tree.ray_cast(Vector(origin), Vector(direction).normalized())
    assert hit is not None, f"pad ray missed at {origin}"
    if n.dot(Vector(direction)) > 0:  # BVH normals follow raw winding; face the ray origin
        n = -n
    u = up.cross(n)
    u = u.normalized() if u.length > 1e-4 else Vector((1, 0, 0))
    v = n.cross(u)
    rings = [[hit + n * thick]]
    for f, h in ((0.55, 0.93), (0.85, 0.68), (1.0, 0.22), (1.0, -0.6)):
        ring = []
        for i in range(segs):
            ang = TAU * i / segs
            q = hit + u * (a * f * math.cos(ang)) + v * (b * f * math.sin(ang))
            s, ns, _, _ = tree.ray_cast(q + n * 1.5, -n)
            s, ns = (s, ns) if s is not None else (q, n)
            ns = ns if ns.dot(n) > 0 else -ns
            ring.append(s + ns * thick * h)
        rings.append(ring)
    rings.append([hit - n * thick])
    return loft(rings)


def xform(rx, ry, loc, shear=0.0, h=1.0):
    M = Matrix.Translation(Vector(loc)) @ Matrix.Rotation(math.radians(ry), 4, "Y") @ Matrix.Rotation(math.radians(rx), 4, "X")

    Mi = M.inverted()

    def f(p):
        p = Vector(p)
        p.x += shear * max(p.z, 0.0) / h
        return M @ p

    def inv(p):  # world -> local (before shear; enough for zone tests)
        return Mi @ Vector(p)
    f.inv = inv
    return f


def jit(s):
    return rng.uniform(-s, s)


# ---------------------------------------------------------------- trunk
TCX = -0.1  # trunk centre x
TDEPTH = 0.9
TRUNK = [(0, 0.0), (3.2, 0.0), (3.42, 0.14), (3.41, 0.38), (3.33, 0.7), (3.08, 1.2), (2.72, 1.8), (2.3, 2.45), (1.9, 3.2),
         (1.6, 3.9), (1.5, 4.5), (1.72, 5.1), (0, 5.3)]
TSEG = 36
ROOTS = [(math.radians(a), s) for a, s in ((-130, 0.22), (-50, 0.21), (40, 0.2), (90, 0.16), (135, 0.22))]
_g = random.Random(5)
GROOVES, _i = {}, 0
while _i < TSEG:  # irregular groove spacing and depth
    GROOVES[_i] = _g.uniform(0.06, 0.09)
    _i += _g.choice((2, 3, 3, 4))
for _i in (0, TSEG // 2):  # left/right silhouette columns stay ungrooved so the measured base width holds
    GROOVES.pop(_i, None)


def trunk_deform(x, y, z, t, i):
    r = math.hypot(x, y)
    if r < 1e-6:
        return Vector((TCX, 0, z))
    fade = math.exp(-z / 1.1)
    roots = sum(a * math.exp(-((math.atan2(math.sin(t - c), math.cos(t - c))) / 0.28) ** 2) for c, a in ROOTS)
    k = 1 + 0.035 * math.cos(2 * t + 0.7) + 0.025 * math.cos(3 * t - 1.2) + fade * roots
    # vertical grooves: full depth on the groove column, 25% on its neighbours
    g = GROOVES.get(i, 0.0) + 0.25 * (GROOVES.get((i - 1) % TSEG, 0.0) + GROOVES.get((i + 1) % TSEG, 0.0))
    k *= 1 - g * (0.6 + 0.5 * max(0.0, 1 - z / 2.5))
    r *= k * (1 + jit(0.008))
    return Vector((TCX + r * math.cos(t), TDEPTH * r * math.sin(t), z))


trunk = Parts().add(revolve(TRUNK, TSEG, trunk_deform))
trunk_tree = bvh(trunk)


def front_y(x, z):
    hit, *_ = trunk_tree.ray_cast(Vector((x, -20, z)), Vector((0, 1, 0)))
    assert hit is not None, (x, z)
    return hit.y


# tunnel cutter: round arch prism
TUN_X, TUN_HW, TUN_SPRING = -0.13, 1.3, 0.8


def arch(hw, spring, z0, n_arc=12):
    pts = [(-hw, z0), (-hw, spring)]
    pts += [(-hw * math.cos(math.pi * k / n_arc), spring + hw * math.sin(math.pi * k / n_arc)) for k in range(1, n_arc)]
    return pts + [(hw, spring), (hw, z0)]


cut_outline = arch(TUN_HW, TUN_SPRING, 0.05)
TUN_BACK = -0.7


def cut_ring(y, s):  # arch outline narrowing toward the back of the tunnel
    return [(TUN_X + a * s, y, 0.05 + (b - 0.05) * s) for a, b in cut_outline]


cutter = Parts().add(loft([[(TUN_X, -5.0, 0.8)], cut_ring(-5.0, 1.0), cut_ring(-2.2, 1.0), cut_ring(TUN_BACK, 0.72),
                           [(TUN_X, TUN_BACK, 0.6)]]))

trunk_ob = make_obj("mushroom_trunk_01", trunk, ["wood", "tunnel"], "body", style="smooth")
cut_ob = bpy.data.objects.new("cutter", bpy.data.meshes.new("cutter"))
cut_ob.data.from_pydata([tuple(v) for v in cutter.v], [], cutter.f)
bm = bmesh.new(); bm.from_mesh(cut_ob.data); clean(bm); bm.to_mesh(cut_ob.data); bm.free()
sc.collection.objects.link(cut_ob)
bpy.context.view_layer.update()
nv0 = len(trunk_ob.data.vertices)
mod = trunk_ob.modifiers.new("tunnel", "BOOLEAN")
mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cut_ob
dg = bpy.context.evaluated_depsgraph_get()
newme = bpy.data.meshes.new_from_object(trunk_ob.evaluated_get(dg))
trunk_ob.modifiers.remove(mod)
old = trunk_ob.data
trunk_ob.data = newme
bpy.data.meshes.remove(old)
newme.name = "mushroom_trunk_01"
assert len(newme.vertices) != nv0, "tunnel boolean did nothing"
bpy.data.objects.remove(cut_ob)
bm = bmesh.new(); bm.from_mesh(newme); clean(bm)


for f in bm.faces:  # faces the cutter made lie inside the old volume, away from the old surface
    f.material_index = 1 if trunk_tree.find_nearest(f.calc_center_median())[3] > 0.03 else 0
bm.to_mesh(newme); bm.free()
if len(newme.materials) == 0:
    newme.materials.append(MATS["wood"]); newme.materials.append(MATS["tunnel"])
newme.shade_smooth()

# tunnel frame rings (wide, shallow rolled steps sunk into the trunk front)
for k, (hw, spring, inset, rad, asp) in enumerate(((1.22, 0.8, 0.0, 0.2, 0.45), (0.95, 0.8, 0.15, 0.16, 0.5),
                                                   (0.82, 0.8, 0.7, 0.12, 0.6), (0.72, 0.8, 1.3, 0.1, 0.6)), 1):
    path2d = [(-hw, 0.0), (-hw, 0.06), (-hw, 0.42)] + arch(hw, spring, 0.42, 9)[1:-1] + [(hw, 0.42), (hw, 0.06), (hw, 0.0)]
    path = []
    for a, z in path2d:
        x = TUN_X + a
        path.append(Vector((x, front_y(x, max(z, 0.03)) + inset, z)))
    radii = [0] + [rad] * (len(path) - 2) + [0]
    make_obj(f"mushroom_tunnelring_{k:02d}", Parts().add(tube(path, radii, 7, aspect=asp)), ["wood"], "tunnel",
             pivot=(TUN_X, path[len(path) // 2].y, 0), style="smooth")
fy0 = front_y(TUN_X, 0.06)
make_obj("mushroom_tunnelfloor_01",
         Parts().add(slab(rect(-0.9, 0.9, 0.05, 0.9), 0.06, 0.015, Vector((TUN_X, fy0, 0.04)), Vector((1, 0, 0)),
                          Vector((0, 1, 0)), Vector((0, 0, 1)))), ["rock"], "tunnel", pivot=(TUN_X, fy0, 0), style="hard")

# ---------------------------------------------------------------- main cap + gills + spots
CAP = [(0, 2.9), (1.3, 2.74), (2.4, 2.24), (3.3, 1.58), (3.95, 1.1), (4.45, 0.84), (4.72, 0.52), (4.82, 0.1), (4.74, -0.22),
       (4.55, -0.38), (4.3, -0.4), (4.1, -0.22), (3.98, 0.0), (2.9, 0.47), (1.4, 0.76), (0, 0.86)]
CAP_U = [(0, 0.86), (1.4, 0.76), (2.9, 0.47), (3.98, 0.0)]


def lip_soft(X, R, r0, z0):
    """Rolled rim stays soft: no sharp edges where both ends sit in the lip zone (local r > r0, z < z0, units of R)."""
    def pred(a, b):
        return all(math.hypot(p.x, p.y) > r0 * R and p.z < z0 * R for p in (X.inv(a), X.inv(b)))
    return pred


def cap_parts(profile, U, segs, R, lf, X, jitter, fins, pattern, r_in, r_mid, r_out, z_in, z_mid, z_out, relief):
    rmax = max(p[0] for p in profile)

    def wave(r, t):  # soft undulation that grows toward the rim (world units)
        return 0.035 * R * rmax * (r / rmax) ** 2 * math.sin(3 * t + R)

    col = [jit(jitter * 0.5) for _ in range(segs)]  # per-column radial jitter keeps the rim band from zig-zagging

    def deform(x, y, z, t, i):
        if i < 0:
            return X((0, 0, z * R + jit(jitter * R * 0.5)))
        rim = math.hypot(x, y) > 0.88 * rmax  # rim band keeps column jitter only, so the lip stays clean
        k = lf(t) * (1 + col[i] + (0.0 if rim else jit(jitter * 0.6)))
        return X((x * R * k, y * R * k, z * R + (0.0 if rim else jit(jitter * R * 1.5)) + wave(math.hypot(x, y), t)))
    cap = Parts().add(revolve(profile, segs, deform, stagger=True))
    loops, K = [], fins * len(pattern)
    for i in range(K):
        t = TAU * i / K
        p = pattern[i % len(pattern)]
        c, s, f = math.cos(t), math.sin(t), lf(t)

        def P(r, z):
            return X((r * R * f * c, r * R * f * s, z * R + wave(r, t)))

        def B(r, zr, rf=1.0):  # fin bottom: a hanging cone at zr, cut by radial grooves (p = groove depth share)
            u = interp(U, r)
            return P(r, zr + p * min(relief * rf, u - zr - 0.02))
        loops.append([P(r_in, interp(U, r_in) + 0.05), P(r_out, interp(U, r_out) + 0.02),
                      B(r_out, z_out), B(r_mid, z_mid), B(r_in, z_in, 0.35)])  # grooves fade into the trunk collar
    return cap, Parts().add(tloft(loops))


def lf_main(t):
    return 1 + 0.035 * math.cos(t - 0.6) + 0.02 * math.cos(2 * t + 1.1)


X_main = xform(-5, -5, (0, 0, 5.05), shear=0.45, h=2.9)
cap1, gill1 = cap_parts(CAP, CAP_U, 14, 1.0, lf_main, X_main, 0.03, 21, (1.0, 0.1, 0.03), 1.0, 2.6, 3.88, -1.0, -0.68, -0.42, 0.3)
make_obj("mushroom_cap_01", cap1, ["cap"], "caps", pivot=X_main((0, 0, 0.86)), style="lowpoly",
         smooth_edge=lip_soft(X_main, 1.0, 4.35, 0.3))
make_obj("mushroom_gills_01", gill1, ["gill"], "caps", pivot=X_main((0, 0, 0.86)), style="lowpoly")
tree1 = bvh(cap1)
for n, (o, d, a, b, th, sg) in enumerate((
        ((0.86, -20, 7.1), (0, 1, 0), 1.3, 1.05, 0.2, 20),
        ((-2.68, -20, 6.05), (0, 1, 0), 0.66, 0.6, 0.15, 16),
        ((-1.1, 20, 7.1), (0, -1, 0), 0.95, 0.8, 0.17, 12),
        ((2.7, 20, 6.4), (0, -1, 0), 0.62, 0.55, 0.14, 12),
        ((-3.4, 20, 5.5), (0, -1, 0), 0.55, 0.48, 0.13, 12)), 1):
    sp = Parts().add(pad(tree1, o, d, a, b, th, sg))
    make_obj(f"mushroom_spot_{n:02d}", sp, ["spot"], "spots", pivot=tuple(sum(sp.v, Vector()) / len(sp.v)), style="smooth")

# ---------------------------------------------------------------- side mushrooms
SIDE = [(0, 0.84), (0.5, 0.76), (0.8, 0.55), (0.95, 0.34), (1.0, 0.12), (1.0, -0.1), (0.92, -0.22), (0.8, -0.2), (0.7, -0.06),
        (0.5, 0.12), (0.2, 0.2), (0, 0.22)]
SIDE_U = [(0, 0.22), (0.2, 0.2), (0.5, 0.12), (0.7, -0.06)]
sides = (
    # name idx, cap centre, R, tilt-back, roll, stem path, stem radii, spot centre (front), spot a, b
    (2, (2.95, -0.85, 3.62), 1.57, -6, 5,
     [(1.7, -0.6, 1.55), (1.85, -0.65, 1.65), (2.2, -0.78, 2.0), (2.6, -0.85, 2.5), (2.82, -0.88, 3.05), (2.93, -0.88, 3.6),
      (2.95, -0.86, 3.95), (2.96, -0.86, 4.0)],
     [0, 0.8, 0.6, 0.47, 0.42, 0.38, 0.36, 0], (3.61, 4.42), 0.42, 0.33),
    (3, (-3.05, -0.8, 3.02), 1.06, -6, -6,
     [(-1.75, -0.5, 1.3), (-1.9, -0.55, 1.4), (-2.35, -0.7, 1.8), (-2.7, -0.78, 2.25), (-2.92, -0.8, 2.7), (-3.03, -0.8, 3.1),
      (-3.05, -0.8, 3.25)],
     [0, 0.8, 0.66, 0.46, 0.4, 0.38, 0], (-3.32, 3.7), 0.32, 0.24),
)
for idx, c, R, rx, ry, spath, srad, spc, sa, sb in sides:
    ph = rng.uniform(0, TAU)

    def lf(t, ph=ph):
        return 1 + 0.03 * math.cos(t + ph) + 0.02 * math.cos(2 * t - ph)
    X = xform(rx, ry, c, shear=0.05 * R, h=0.84)
    capP, gillP = cap_parts(SIDE, SIDE_U, 12, R, lf, X, 0.03, 10, (1.0, 0.1, 0.03), 0.18, 0.5, 0.66, -0.4, -0.2, -0.12, 0.12)
    make_obj(f"mushroom_cap_{idx:02d}", capP, ["cap"], "caps", pivot=X((0, 0, 0.22 * R)), style="lowpoly",
             smooth_edge=lip_soft(X, R, 0.88, 0.2))
    make_obj(f"mushroom_gills_{idx:02d}", gillP, ["gill"], "caps", pivot=X((0, 0, 0.22 * R)), style="lowpoly")
    make_obj(f"mushroom_stem_{idx:02d}", Parts().add(tube(spath, srad, 12)), ["wood"], "body", pivot=spath[1], style="smooth")
    sp = Parts().add(pad(bvh(capP), (spc[0], -20, spc[1]), (0, 1, 0), sa, sb, 0.11, 12))
    make_obj(f"mushroom_spot_{idx + 4:02d}", sp, ["spot"], "spots", pivot=tuple(sum(sp.v, Vector()) / len(sp.v)), style="smooth")

# ---------------------------------------------------------------- sign
LEAN = math.radians(15)
U3, V3, F3 = Vector((1, 0, 0)), Vector((0, math.sin(LEAN), math.cos(LEAN))), Vector((0, -math.cos(LEAN), math.sin(LEAN)))
SX = -0.17
yl = front_y(SX, 2.55)
O_low = Vector((SX, yl - 0.06, 2.55)) - V3 * 0.405
low = Parts()
low.add(slab(rect(-1.05, 1.05, 0.1, 0.71), 0.08, 0.015, O_low, U3, V3, F3, 0.0), 0)
for b0, b1 in ((0.66, 0.8), (0.01, 0.15)):
    low.add(slab(rect(-1.16, 1.16, b0, b1), 0.15, 0.025, O_low, U3, V3, F3, 0.03), 1)
for a0, a1 in ((-1.13, -0.99), (0.99, 1.13)):
    low.add(slab(rect(a0, a1, -0.02, 0.83), 0.42, 0.025, O_low, U3, V3, F3, -0.1), 1)
for a in (-1.06, 1.06):
    for b in (0.08, 0.73):
        low.add(slab(rect(a - 0.075, a + 0.075, b - 0.075, b + 0.075), 0.04, 0, O_low, U3, V3, F3, 0.12), 2)
# hourglass + dashes (glow)
low.add(slab([(-0.75, 0.55), (-0.62, 0.39), (-0.49, 0.55)], 0.03, 0, O_low, U3, V3, F3, 0.05), 3)
low.add(slab([(-0.62, 0.375), (-0.75, 0.23), (-0.49, 0.23)], 0.03, 0, O_low, U3, V3, F3, 0.05), 3)
for b0 in (0.54, 0.2):
    low.add(slab(rect(-0.78, -0.46, b0, b0 + 0.04), 0.04, 0, O_low, U3, V3, F3, 0.05), 3)
for k in range(4):
    a0 = -0.36 + k * 0.27
    low.add(slab(rect(a0, a0 + 0.2, 0.37, 0.43), 0.03, 0, O_low, U3, V3, F3, 0.05), 3)
make_obj("mushroom_sign_02", low, ["plank", "frame", "metal", "glow"], "sign", pivot=tuple(O_low), style="hard")

yu = front_y(SX, 3.3)
O_up = Vector((SX, yu - 0.06, 3.3)) - V3 * 0.4
arch_out = [(-0.98, 0.0), (0.98, 0.0)] + [(0.98 * math.cos(math.pi * k / 8), 0.53 + 0.27 * math.sin(math.pi * k / 8)) for k in range(9)]
up = Parts()
up.add(slab(arch_out, 0.08, 0.02, O_up, U3, V3, F3, -0.02), 1)
arch_in = [(0.9 * a / 0.98, 0.07 + (b - 0.0) * 0.82) for a, b in arch_out]
up.add(slab(arch_in, 0.06, 0.012, O_up, U3, V3, F3, 0.04), 0)
for a0, a1 in ((-1.05, -0.91), (0.91, 1.05)):
    up.add(slab(rect(a0, a1, -0.04, 0.66), 0.36, 0.025, O_up, U3, V3, F3, -0.1), 1)
cap_icon = [(0.06 + 0.21 * math.cos(math.pi * k / 6), 0.44 + 0.15 * math.sin(math.pi * k / 6)) for k in range(7)]
up.add(slab(cap_icon, 0.03, 0, O_up, U3, V3, F3, 0.085), 2)
up.add(slab([(0.0, 0.15), (0.12, 0.15), (0.1, 0.45), (0.02, 0.45)], 0.03, 0, O_up, U3, V3, F3, 0.085), 2)
make_obj("mushroom_sign_01", up, ["plank", "frame", "spot"], "sign", pivot=tuple(O_up), style="hard")

# ---------------------------------------------------------------- lanterns
for n, lx in enumerate((-0.96, 0.67), 1):
    ring_y = front_y(lx, 1.69)
    ly = ring_y - 0.42
    board_y = O_low.y - 0.02
    H = Vector((lx, ly, 2.12))
    L = Parts()
    L.add(box(Vector((lx, board_y, 2.12)), H + Vector((0, -0.02, 0)), 0.05), 0)
    L.add(tube([H, H + Vector((0, 0, -0.03)), H + Vector((0, 0, -0.09)), H + Vector((0, 0, -0.1))], [0, 0.03, 0.03, 0], 4), 0)

    def hx(s, z):  # hexagonal ring
        return [(lx + s * math.cos(TAU * i / 6), ly + s * math.sin(TAU * i / 6), z) for i in range(6)]
    # hanging loop, flared roof with finial, glass body bulging slightly, metal top/bottom bands, base cone
    L.add(tube([(lx - 0.07, ly, 2.0), (lx - 0.07, ly, 2.07), (lx, ly, 2.11), (lx + 0.07, ly, 2.07), (lx + 0.07, ly, 2.0)],
               [0, 0.02, 0.02, 0.02, 0], 4), 0)
    L.add(loft([[(lx, ly, 2.03)], hx(0.06, 2.0), hx(0.26, 1.88), hx(0.26, 1.85), hx(0.18, 1.83), [(lx, ly, 1.83)]]), 0)
    L.add(loft([[(lx, ly, 1.84)], hx(0.17, 1.84), hx(0.19, 1.66), hx(0.17, 1.48), [(lx, ly, 1.48)]]), 1)
    L.add(loft([[(lx, ly, 1.5)], hx(0.22, 1.5), hx(0.22, 1.45), hx(0.08, 1.37), [(lx, ly, 1.33)]]), 0)
    make_obj(f"mushroom_lantern_{n:02d}", L, ["metal", "glow"], "lanterns", pivot=tuple(H), style="hard")

# ---------------------------------------------------------------- foliage
LEAF = [(0.0, 0.0), (0.25, -0.5), (0.75, -0.42), (1.0, 0.0), (0.75, 0.42), (0.25, 0.5)]


def leaf(base, d, nrm, L, W):
    s = d.cross(nrm).normalized()
    nrm = s.cross(d).normalized()
    pts = []
    for a, b in LEAF:
        curl = -0.18 * L * a * a
        pts.append(base + d * (a * L) + s * (b * W) + nrm * curl)
    mid = base + d * (0.45 * L) + nrm * (-0.18 * L * 0.2)
    return loft([[mid + nrm * 0.05 * L], pts, [mid - nrm * 0.03 * L]])


def rock(c, s, sub=2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    v = [Vector((p.co.x * s[0] * (1 + jit(0.12)), p.co.y * s[1] * (1 + jit(0.12)), p.co.z * s[2] * (1 + jit(0.12)))) + Vector(c)
         for p in bm.verts]
    f = [tuple(x.index for x in fc.verts) for fc in bm.faces]
    bm.free()
    return v, f


def bush(c, axes, n, L, W, front):
    P = Parts()
    c = Vector(c)
    P.add(rock(c, [a * 0.62 for a in axes]))  # leafy core mound so the clump reads as one mass
    for _ in range(n):
        while True:
            d = Vector((jit(1), jit(1), rng.uniform(-0.1, 1)))
            if d.length < 1 and d.y < 0.35:
                break
        d = d.normalized()
        # leaves lie on the mound like scales: base on the surface, tip outward along it, face = surface normal
        base = c + Vector((d.x * axes[0], d.y * axes[1], d.z * axes[2])) * 0.5
        tang = d.cross(Vector((jit(1), jit(1), jit(1)))).normalized()
        dirv = (tang * 0.55 + d * 0.65 + Vector((0, 0, 0.15))).normalized()
        nrm = (d + Vector((0, -front * 0.3, 0.2))).normalized()
        P.add(leaf(base, dirv, nrm, L * rng.uniform(0.8, 1.15), W * rng.uniform(0.85, 1.1)))
    return P


bushes = [((-3.25, -1.45, 0.75), (0.5, 0.45, 0.75), 11, 0.7, 0.48),
          ((-2.72, -2.45, 0.3), (0.55, 0.4, 0.45), 10, 0.58, 0.42),
          ((3.0, -1.45, 0.8), (0.48, 0.45, 0.75), 11, 0.7, 0.48),
          ((2.25, -2.7, 0.3), (0.75, 0.42, 0.45), 10, 0.58, 0.42)]
for n, (c, ax, k, L, W) in enumerate(bushes, 1):
    make_obj(f"mushroom_bush_{n:02d}", bush(c, ax, k, L, W, 0.4), ["leaf"], "foliage",
             pivot=(c[0], c[1], 0.0), style="lowpoly")


# ---------------------------------------------------------------- rocks
for n, (c, s) in enumerate((((-1.88, -2.95, 0.12), (0.3, 0.26, 0.3)), ((-3.13, -1.75, 0.2), (0.27, 0.24, 0.42)),
                            ((1.65, -2.95, 0.15), (0.34, 0.28, 0.42)), ((2.05, -3.15, 0.02), (0.1, 0.09, 0.07))), 1):
    make_obj(f"mushroom_rock_{n:02d}", Parts().add(rock(c, s, 2 if n < 4 else 1)), ["rock"], "rocks", pivot=(c[0], c[1], 0.0),
             style="lowpoly")

# ---------------------------------------------------------------- tiny mushrooms
TINY = [(0, 0.62), (0.5, 0.56), (0.85, 0.36), (1.0, 0.1), (0.9, -0.04), (0.35, 0.05), (0, 0.06)]
for n, (x, y, R, sh) in enumerate(((-2.18, -2.8, 0.37, 0.5), (-2.6, -2.55, 0.24, 0.32), (2.14, -2.75, 0.26, 0.42)), 1):
    def td(px, py, pz, t, i, R=R, sh=sh, x=x, y=y):
        k = 1 + jit(0.04)
        return Vector((x + px * R * k + 0.06 * R * pz, y + py * R * k, sh + pz * R))
    capP = Parts().add(revolve(TINY, 10, td))
    T = Parts()
    T.add((capP.v, capP.f), 0)
    T.add(tube([(x, y, 0.0), (x, y, 0.02), (x + 0.01, y, sh * 0.5), (x + 0.02, y, sh + 0.04), (x + 0.02, y, sh + 0.06)],
               [0, 0.42 * R, 0.33 * R, 0.3 * R, 0], 6), 1)
    tt = bvh(capP)
    T.add(pad(tt, (x - 0.35 * R, y - 5, sh + 0.4 * R), (0, 1, 0), 0.22 * R, 0.17 * R, 0.03, 6), 2)
    T.add(pad(tt, (x + 0.35 * R, y - 5, sh + 0.25 * R), (0, 1, 0), 0.16 * R, 0.12 * R, 0.025, 6), 2)
    make_obj(f"mushroom_minishroom_{n:02d}", T, ["cap", "wood", "spot"], "small_mushrooms", pivot=(x, y, 0), style="lowpoly",
             smooth_mats=(1, 2))

# ---------------------------------------------------------------- UVs, save
bpy.ops.object.select_all(action="DESELECT")
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

tot = 0
for o in sorted(meshes, key=lambda o: o.name):
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    tot += tris
    print(f"OBJ {o.name:28s} tris={tris}")
print("TOTAL_TRIS", tot)
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
