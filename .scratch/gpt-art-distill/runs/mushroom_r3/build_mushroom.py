"""Mushroom house build. Rebuilds from an empty scene and saves mushroom.blend beside this script.
Run: blender -b --factory-startup --python build_mushroom.py
Units: 1 = 1 m, ground z = 0, front = -Y. Measurements come from concept_notes.md.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
TAU = 2 * math.pi

# ---------------------------------------------------------------- scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
sc = bpy.context.scene


def material(name, col, emit=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1.0)
    nt = m.node_tree
    if nt is None and hasattr(m, "use_nodes"):
        m.use_nodes = True
        nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF") if nt else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.8
        if emit:
            bsdf.inputs["Emission Color"].default_value = (*col, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "cap": material("mushroom_cap_red", (0.78, 0.16, 0.11)),
    "cream": material("mushroom_spot_cream", (0.93, 0.85, 0.68)),
    "wood": material("mushroom_trunk_wood", (0.88, 0.70, 0.42)),
    "gill": material("mushroom_gill_cream", (0.92, 0.78, 0.52)),
    "dark": material("mushroom_tunnel_dark", (0.10, 0.05, 0.03)),
    "plank": material("mushroom_sign_plank", (0.24, 0.14, 0.08)),
    "frame": material("mushroom_sign_frame", (0.45, 0.26, 0.12)),
    "metal": material("mushroom_metal", (0.18, 0.15, 0.13)),
    "glow": material("mushroom_glow", (1.0, 0.72, 0.25), emit=4.0),
    "leaf": material("mushroom_leaf", (0.42, 0.56, 0.18)),
    "rock": material("mushroom_rock", (0.70, 0.68, 0.62)),
}

root = bpy.data.objects.new("mushroom_root", None)
sc.collection.objects.link(root)
COLL = {}


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(name)
        sc.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


def finish(name, bm, mats, cname, pivot, style):
    """bmesh in world coords -> object with origin at pivot, parented to root."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for v in bm.verts:
        v.co -= pivot
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(M[m])
    ob = bpy.data.objects.new(name, me)
    coll(cname).objects.link(ob)
    ob.location = pivot
    ob.parent = root
    me.shade_smooth()
    if style == "faceted":
        me.set_sharp_from_angle(angle=math.radians(35))
    return ob


# ---------------------------------------------------------------- generators
def lathe(bm, prof, segs, fn, mi=None, closed=False):
    """Revolve prof [(r, z)]; r == 0 makes a pole. fn(r, z, th, j, i) -> world Vector."""
    rings = []
    for i, (r, z) in enumerate(prof):
        if r == 0:
            rings.append([bm.verts.new(fn(0.0, z, 0.0, 0, i))])
        else:
            rings.append([bm.verts.new(fn(r, z, TAU * j / segs, j, i)) for j in range(segs)])
    pairs = [(i, i + 1) for i in range(len(rings) - 1)] + ([(len(rings) - 1, 0)] if closed else [])
    for i, k in pairs:
        a, b = rings[i], rings[k]
        for j in range(segs):
            j1 = (j + 1) % segs
            if len(a) == 1:
                f = bm.faces.new((a[0], b[j1], b[j]))
            elif len(b) == 1:
                f = bm.faces.new((a[j], a[j1], b[0]))
            else:
                f = bm.faces.new((a[j], a[j1], b[j1], b[j]))
            f.material_index = mi(i) if mi else 0
    return rings


def tube(bm, pts, radii, sides, up=Vector((0, 0, 1)), phase=0.0, mi=0, cap=True):
    """Ring sweep along pts with parallel-transported frames; radii = [r] or [(ru, rw)]; fan end caps."""
    n = len(pts)
    tans = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
    u = tans[0].cross(up)
    if u.length < 1e-4:
        u = tans[0].cross(Vector((1, 0, 0)))
    u.normalize()
    rings = []
    for i in range(n):
        u = (u - tans[i] * u.dot(tans[i])).normalized()
        w = tans[i].cross(u)
        ru, rw = radii[i] if isinstance(radii[i], tuple) else (radii[i], radii[i])
        rings.append([bm.verts.new(pts[i] + ru * math.cos(phase + TAU * s / sides) * u
                                   + rw * math.sin(phase + TAU * s / sides) * w) for s in range(sides)])
    for i in range(n - 1):
        for s in range(sides):
            s1 = (s + 1) % sides
            bm.faces.new((rings[i][s], rings[i][s1], rings[i + 1][s1], rings[i + 1][s])).material_index = mi
    if cap:
        for ring, p in ((rings[0], pts[0]), (rings[-1], pts[-1])):
            c = bm.verts.new(p)
            for s in range(sides):
                bm.faces.new((ring[s], ring[(s + 1) % sides], c)).material_index = mi
    return rings


def bezier(p0, p1, p2, n):
    return [(1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2 for t in (k / (n - 1) for k in range(n))]


def cap_profile(R, H, rim, Hu, nd=7, nu=4, p=2.2, q=0.8):
    """Soft cap: dome, rolled rim (half circle), concave underside; both ends are poles."""
    prof = [(0.0, H)]
    for k in range(1, nd + 1):
        u = 0.96 * k / nd
        prof.append((R * u, rim * 0.6 + (H - rim * 0.6) * (1 - u ** p) ** q))
    c = R - rim / 2
    for a in (55, 0, -55, -110):
        prof.append((c + rim / 2 * math.cos(math.radians(a)), rim / 2 * math.sin(math.radians(a))))
    for k in range(nu):
        u = 0.86 - 0.66 * k / max(nu - 1, 1)
        prof.append((R * u, Hu * (1 - u) ** 0.9 - 0.04 * R * u))
    prof.append((0.0, Hu))
    return prof


def under_z(R, Hu, u):
    return Hu * (1 - u) ** 0.9 - 0.04 * R * u


def cap_xf(C, rot_deg, sy, wob, shift, H):
    Mx = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix()

    def fn(r, z, th, j, i):
        k = 1 + sum(a * math.cos(n * th + p) for a, n, p in wob)
        x = r * k * math.cos(th) + shift * (max(z, 0) / H) ** 1.5
        return C + Mx @ Vector((x, r * k * math.sin(th) * sy, z))
    return fn, Mx


def gills(bm, R, Hu, segs, fn_xf, fin):
    """Closed ring of cream fins under a cap: lower surface zig-zags (fins), upper surface hides in the cap."""
    us = [0.18, 0.4, 0.64, 0.86]
    lower = [(R * u, under_z(R, Hu, u) - 0.03 * R) for u in us]
    upper = [(R * u, under_z(R, Hu, u) + 0.06 * R) for u in (us[-1], us[0])]  # hidden inside the cap: 2 rings suffice
    prof = lower + upper
    nl = len(lower)

    def fn(r, z, th, j, i):
        if i < nl:
            u = r / R
            d = fin * R * math.sin(math.pi * (u - 0.18) / 0.72) ** 0.6 if u > 0.18 else 0
            z -= d if j % 2 == 0 else 0
        return fn_xf(r, z, th, j, i)
    lathe(bm, prof, segs, fn, closed=True)


def spot(bm, bvh, hit, nrm, a, b, h, segs=16, mi=0):
    """Raised rounded pad projected onto the surface under bvh."""
    t1 = nrm.cross(Vector((0, 0, 1)))
    t1 = t1.normalized() if t1.length > 1e-3 else Vector((1, 0, 0))
    t2 = nrm.cross(t1)
    sink = -min(0.06, 4 * h)
    prof = [(0.0, h), (0.6, 0.9 * h), (0.9, 0.55 * h), (1.0, 0.0), (0.0, sink)]

    def fn(r, z, th, j, i):
        p = hit + t1 * math.cos(th) * a * r + t2 * math.sin(th) * b * r
        loc, n, _, _ = bvh.ray_cast(p + nrm * 1.5, -nrm, 3.0)
        if loc is None:
            loc, n = p, nrm
        return loc + n * z
    lathe(bm, prof, segs, fn, mi=lambda i: mi)


def leaf(bm, base, d, nrm, L, W, curl):
    side = d.cross(nrm).normalized()
    nrm = side.cross(d).normalized()
    th = 0.03 * L

    def P(t, s, lift):
        return base + d * (t * L) + side * (s * W) + nrm * (lift - curl * L * t * t)
    B, T = P(0, 0, 0), P(1, 0, 0)
    l1, l2, r1, r2 = P(0.32, -0.6, 0), P(0.7, -0.48, 0), P(0.32, 0.6, 0), P(0.7, 0.48, 0)
    ridge = [P(0.3, 0, 0.07 * L), P(0.68, 0, 0.05 * L)]
    out = [bm.verts.new(p) for p in (B, l1, l2, T, r2, r1)]
    B, l1, l2, T, r2, r1 = out
    for sgn in (1, -1):
        t1, t2 = (bm.verts.new(p + nrm * th * sgn) for p in ridge)
        for f in ((B, l1, t1), (B, t1, r1), (l1, l2, t2, t1), (r1, t1, t2, r2), (l2, T, t2), (t2, T, r2)):
            bm.faces.new(f if sgn > 0 else tuple(reversed(f)))


def clump(bm, base, out, n, L, W, seed, spread=2.4, elev=(0.05, 0.9)):
    rnd = random.Random(seed)
    oz = math.atan2(out.y, out.x)
    for k in range(n):
        az = oz + spread * ((k + 0.5) / n - 0.5) + rnd.uniform(-0.15, 0.15)
        el = rnd.uniform(*elev)
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        face = (Vector((0, 0, 0.6)) + out * 0.8).normalized()  # leaves open towards the viewer side, not edge-on
        nrm = (face - d * face.dot(d)).normalized()
        b = base + Vector((rnd.uniform(-0.08, 0.08), rnd.uniform(-0.08, 0.08), rnd.uniform(0, 0.12)))
        leaf(bm, b - d * 0.12, d, nrm, L * rnd.uniform(0.8, 1.15), W * rnd.uniform(0.85, 1.1), rnd.uniform(0.15, 0.35))


def rock(bm, c, size, seed, sq=0.62):
    rnd = random.Random(seed)
    vs = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)["verts"]
    sx, sy = size * rnd.uniform(0.9, 1.15) / 2, size * rnd.uniform(0.75, 0.95) / 2
    rot = rnd.uniform(0, TAU)
    for v in vs:
        p = v.co * rnd.uniform(0.9, 1.08)
        z = p.z if p.z > -0.35 else -0.35 + (p.z + 0.35) * 0.25  # flat-ish underside
        x, y = p.x * sx, p.y * sy
        v.co = c + Vector((x * math.cos(rot) - y * math.sin(rot), x * math.sin(rot) + y * math.cos(rot),
                           (z + 0.3) * size * sq / 2))


def board(bm, x0, x1, zb, zt, ncol, yback, depth, mi=0):
    """Plank along x following the trunk: zb/zt(x) bottom/top, yback(x, z) back face y, extruded -Y by depth."""
    cols = []
    for k in range(ncol + 1):
        x = x0 + (x1 - x0) * k / ncol
        b, t = zb(x), zt(x)
        yb, yt = yback(x, b), yback(x, t)
        cols.append([bm.verts.new(p) for p in ((x, yb - depth, b), (x, yt - depth, t), (x, yt, t), (x, yb, b))])
    for k in range(ncol):
        a, c = cols[k], cols[k + 1]
        for s in range(4):
            bm.faces.new((a[s], a[(s + 1) % 4], c[(s + 1) % 4], c[s])).material_index = mi
    bm.faces.new(tuple(reversed(cols[0]))).material_index = mi
    bm.faces.new(tuple(cols[-1])).material_index = mi


def prism(bm, pts, yback, depth, mi=0):
    """Convex outline [(x, z)] extruded towards -Y from yback(x, z); triangle fans on both faces."""
    cx = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)
    back = [bm.verts.new((x, yback(x, z), z)) for x, z in pts]
    front = [bm.verts.new((x, yback(x, z) - depth, z)) for x, z in pts]
    cb, cf = bm.verts.new((cx, yback(cx, cz), cz)), bm.verts.new((cx, yback(cx, cz) - depth, cz))
    n = len(pts)
    for s in range(n):
        s1 = (s + 1) % n
        for f in ((front[s], front[s1], cf), (back[s1], back[s], cb), (back[s], back[s1], front[s1], front[s])):
            bm.faces.new(f).material_index = mi


def bm_bvh(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return BVHTree.FromBMesh(bm)


def hit_from(bvh, origin, d):
    loc, n, _, _ = bvh.ray_cast(origin, d, 100.0)
    assert loc is not None, f"ray from {origin} missed"
    return loc, n


def front_hit(bvh, x, z, pitch=10, y0=0.0):
    d = Vector((0, math.cos(math.radians(pitch)), -math.sin(math.radians(pitch))))
    return hit_from(bvh, Vector((x, y0, z)) - d * 30, d)


def side_hit(bvh, theta_deg, z):
    t = math.radians(theta_deg)
    o = Vector((math.cos(t) * 10, math.sin(t) * 10, z))
    return hit_from(bvh, o, Vector((-math.cos(t), -math.sin(t), 0)))


# ---------------------------------------------------------------- trunk (primary, soft)
TR = [(2.6, 0.0), (2.52, 0.12), (2.32, 0.38), (2.06, 0.75), (1.82, 1.15), (1.6, 1.55), (1.42, 1.95),
      (1.28, 2.4), (1.18, 2.9), (1.1, 3.4), (1.04, 3.9), (0.96, 4.5), (0.9, 5.0)]
FL, RIDGE0 = 9, math.radians(-70)  # 9 root flutes; ridges either side of the tunnel, groove on it


def trunk_r(z):
    for (r0, z0), (r1, z1) in zip(TR, TR[1:]):
        if z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return TR[-1][0]


def trunk_fn(r, z, th, j, i):
    if r == 0:
        return Vector((0, 0, z))
    amp = 0.035 + 0.07 * max(0.0, 1 - z / 2.4) ** 2
    k = 1 + amp * math.cos(FL * (th - RIDGE0) + 0.12 * z) + 0.03 * math.sin(2 * th + 0.7)
    return Vector((r * k * math.cos(th), r * k * math.sin(th) * 0.9, z))


bm = bmesh.new()
lathe(bm, [(0.0, 0.0)] + TR + [(0.0, TR[-1][1])], 45, trunk_fn)
trunk_bvh = bm_bvh(bm)
trunk = finish("mushroom_trunk_01", bm, ["wood"], "mushroom_trunk", Vector((0, 0, 0)), "soft")


def y_surf(x, z):
    r = trunk_r(z)
    return -0.9 * math.sqrt(max(r * r - x * x, 0.01))


# tunnel: blind arch hole, recessed back wall, dark interior (MANIFOLD boolean)
def arch(half_w, spring, base_half, n=12, z0=0.06):
    pts = [(-base_half, z0), (-half_w, spring)]
    pts += [(-half_w * math.cos(math.pi * k / n), spring + half_w * math.sin(math.pi * k / n)) for k in range(1, n)]
    pts += [(half_w, spring), (base_half, z0)]
    return pts


ARCH = arch(0.64, 0.88, 0.72)
bm = bmesh.new()
fr = [bm.verts.new((x, -3.5, z)) for x, z in ARCH]
bk = [bm.verts.new((x * 0.92, -0.6, 0.06 + (z - 0.06) * 0.94)) for x, z in ARCH]
n = len(ARCH)
for s in range(n):
    s1 = (s + 1) % n
    bm.faces.new((fr[s], fr[s1], bk[s1], bk[s]))
for ring, y in ((fr, -3.5), (bk, -0.6)):
    c = bm.verts.new((sum(v.co.x for v in ring) / n, y, sum(v.co.z for v in ring) / n))
    for s in range(n):
        bm.faces.new((ring[s], ring[(s + 1) % n], c))
cutter = finish("tunnel_cutter", bm, ["dark"], "mushroom_trunk", Vector((0, 0, 0)), "soft")
before = len(trunk.data.vertices)
mod = trunk.modifiers.new("tunnel", "BOOLEAN")
mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, "MANIFOLD"
mod.material_mode = "TRANSFER"
with bpy.context.temp_override(object=trunk, active_object=trunk, selected_objects=[trunk]):
    bpy.ops.object.modifier_apply(modifier=mod.name)
assert len(trunk.data.vertices) != before, "tunnel boolean did nothing"
bpy.data.objects.remove(cutter, do_unlink=True)


def clean(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


clean(trunk.data)
trunk.data.shade_smooth()

# tunnel frame: two rolled rings following the trunk surface
bm = bmesh.new()
for grow, rad, sink, sides in ((0.17, 0.16, 0.06, 8), (0.0, 0.08, 0.0, 6)):
    pts = []
    for x, z in arch(0.64 + grow, 0.88, 0.72 + grow, n=9, z0=-0.02):
        loc, _ = hit_from(trunk_bvh, Vector((x, -6, max(z, 0.04))), Vector((0, 1, 0)))
        pts.append(Vector((x, loc.y + sink, z)))
    tube(bm, pts, [rad] * len(pts), sides, up=Vector((0, -1, 0)))
finish("mushroom_tunnelframe_01", bm, ["wood"], "mushroom_trunk", Vector((0, -2.3, 0)), "soft")

# ---------------------------------------------------------------- main cap (primary, soft) + gills
CAP_C, CAP_R, CAP_H, CAP_HU = Vector((0.12, 0.3, 3.35)), 3.92, 2.6, 1.45
cap_fn, cap_M = cap_xf(CAP_C, (-19, -8, 0), 0.86, [(0.035, 1, -0.3), (0.03, 2, 1.0), (0.02, 3, 0.5)], 0.7, CAP_H)
bm = bmesh.new()
lathe(bm, cap_profile(CAP_R, CAP_H, 0.34, CAP_HU, p=1.7, q=0.9), 32, cap_fn)
cap_bvh = bm_bvh(bm)
finish("mushroom_cap_01", bm, ["cap"], "mushroom_caps", CAP_C + cap_M @ Vector((0, 0, CAP_HU)), "soft")
bm = bmesh.new()
gills(bm, CAP_R, CAP_HU, 40, cap_fn, 0.06)
finish("mushroom_gills_01", bm, ["gill"], "mushroom_caps", CAP_C + cap_M @ Vector((0, 0, CAP_HU)), "soft")

# ---------------------------------------------------------------- side mushrooms (secondary)
SIDE = [  # centre, rot, R, H, rim, Hu, stem base, stem radii
    (Vector((-1.95, -0.35, 2.12)), (-14, -22, 0), 0.9, 0.7, 0.16, 0.4, Vector((-1.35, -0.3, 1.2)), (0.44, 0.29, 0.29)),
    (Vector((2.35, -0.2, 2.45)), (-12, 14, 0), 1.32, 1.2, 0.2, 0.55, Vector((1.65, -0.15, 1.25)), (0.58, 0.41, 0.41)),
]
side_bvh, side_xf = [], []
for k, (C, rot, R, H, rim, Hu, base, (r0, r1, r2)) in enumerate(SIDE, 1):
    fn, Mx = cap_xf(C, rot, 0.95, [(0.03, 1, k), (0.025, 2, 2 * k)], 0.0, H)
    bm = bmesh.new()
    lathe(bm, cap_profile(R, H, rim, Hu, nd=4, nu=2), 18, fn)
    side_bvh.append(bm_bvh(bm))
    side_xf.append((C, Mx, H))
    finish(f"mushroom_sidecap_{k:02d}", bm, ["cap"], "mushroom_caps", C + Mx @ Vector((0, 0, Hu)), "soft")
    bm = bmesh.new()
    gills(bm, R, Hu, 18, fn, 0.06)
    finish(f"mushroom_sidegills_{k:02d}", bm, ["gill"], "mushroom_caps", C + Mx @ Vector((0, 0, Hu)), "soft")
    top = C + Mx @ Vector((0, 0, Hu * 0.6))
    ctrl = Vector((top.x * 0.85 + base.x * 0.15, (top.y + base.y) / 2, base.z + 0.25))
    pts = bezier(base, ctrl, top, 7)
    radii = [r0 + (r1 - r0) * min(1, t / 3) if t < 4 else r1 + (r2 - r1) * (t - 3) / 3 for t in range(7)]
    bm = bmesh.new()
    tube(bm, pts, radii, 12)
    finish(f"mushroom_sidestem_{k:02d}", bm, ["wood"], "mushroom_trunk", base, "soft")

# ---------------------------------------------------------------- spots (tertiary, raised pads)
SPOTS = [  # bvh, front-view x, z (or side angle), a, b, h
    (cap_bvh, ("front", 0.72, 5.42), 1.05, 0.78, 0.11),
    (cap_bvh, ("front", -2.0, 4.62), 0.5, 0.43, 0.08),
    (cap_bvh, ("side", 140, 4.9), 0.7, 0.55, 0.09),
    (cap_bvh, ("side", 60, 5.2), 0.6, 0.5, 0.09),
    (cap_bvh, ("side", 15, 4.4), 0.42, 0.36, 0.07),
    (side_bvh[1], ("local", 1, (0.45, -0.35)), 0.32, 0.24, 0.05),
    (side_bvh[0], ("local", 0, (-0.3, -0.35)), 0.23, 0.17, 0.04),
]
for k, (bvh, (mode, a0, z), a, b, h) in enumerate(SPOTS, 1):
    if mode == "front":
        loc, nrm = front_hit(bvh, a0, z)
    elif mode == "local":
        C, Mx, H = side_xf[a0]
        loc, nrm = hit_from(bvh, C + Mx @ Vector((z[0], z[1], H + 2)), Mx @ Vector((0, 0, -1)))
    else:
        loc, nrm = hit_from(bvh, Vector((math.cos(math.radians(a0)) * 9, math.sin(math.radians(a0)) * 9, z + 6)),
                            (Vector((0, 0, z - 1)) - Vector((math.cos(math.radians(a0)) * 9,
                                                              math.sin(math.radians(a0)) * 9, z + 6))).normalized())
    bm = bmesh.new()
    spot(bm, bvh, loc, nrm, a, b, h, segs=18 if a > 0.45 else 12)
    finish(f"mushroom_spot_{k:02d}", bm, ["cream"], "mushroom_spots", loc, "soft")

# ---------------------------------------------------------------- sign (tertiary, faceted wood)
yb_board = lambda x, z: y_surf(x, z) + 0.06
UP_T = lambda x: 2.6 + 0.17 * max(0.0, 1 - (x / 0.76) ** 2)
bm = bmesh.new()
board(bm, -0.74, 0.7, lambda x: 2.2, UP_T, 8, yb_board, 0.11)
board(bm, -0.86, 0.8, lambda x: 1.7, lambda x: 2.16, 8, yb_board, 0.11)
finish("mushroom_signboard_01", bm, ["plank"], "mushroom_sign", Vector((0, y_surf(0, 1.7), 1.7)), "faceted")

yb_frame = lambda x, z: y_surf(x, z) + 0.05
bm = bmesh.new()
board(bm, -0.8, 0.76, lambda x: UP_T(x) - 0.05, lambda x: UP_T(x) + 0.05, 10, yb_frame, 0.15)  # arched top rail
for x0 in (-0.82, 0.68):
    board(bm, x0, x0 + 0.1, lambda x: 2.13, UP_T, 1, yb_frame, 0.15)  # upper posts
for zb_, zt_ in ((1.62, 1.72), (2.13, 2.23)):
    board(bm, -0.92, 0.86, lambda x, a=zb_: a, lambda x, b=zt_: b, 8, yb_frame, 0.16)  # lower rails
for x0 in (-0.94, 0.78):
    board(bm, x0, x0 + 0.12, lambda x: 1.6, lambda x: 2.25, 1, yb_frame, 0.17)  # lower posts
for x0, z0 in ((-0.96, 1.6), (0.76, 1.6), (-0.96, 2.13), (0.76, 2.13)):
    board(bm, x0, x0 + 0.16, lambda x, a=z0: a, lambda x, a=z0: a + 0.12, 1, yb_frame, 0.19, mi=1)  # metal plates
finish("mushroom_signframe_01", bm, ["frame", "metal"], "mushroom_sign", Vector((0, y_surf(0, 1.6), 1.6)), "faceted")

yb_icon = lambda x, z: yb_board(x, z) - 0.1
bm = bmesh.new()
prism(bm, [(-0.02 + 0.17 * math.cos(math.pi * k / 8), 2.47 + 0.12 * math.sin(math.pi * k / 8)) for k in range(9)],
      yb_icon, 0.07)
prism(bm, [(-0.07, 2.28), (0.03, 2.28), (0.02, 2.5), (-0.06, 2.5)], yb_icon, 0.06)
finish("mushroom_signicon_01", bm, ["cream"], "mushroom_sign", Vector((-0.02, yb_icon(0, 2.3), 2.28)), "faceted")
bm = bmesh.new()
prism(bm, [(-0.59, 2.06), (-0.41, 2.06), (-0.48, 1.91), (-0.52, 1.91)], yb_icon, 0.035)
prism(bm, [(-0.52, 1.93), (-0.48, 1.93), (-0.41, 1.78), (-0.59, 1.78)], yb_icon, 0.035)
prism(bm, [(-0.62, 2.04), (-0.38, 2.04), (-0.38, 2.09), (-0.62, 2.09)], yb_icon, 0.045)
prism(bm, [(-0.62, 1.75), (-0.38, 1.75), (-0.38, 1.8), (-0.62, 1.8)], yb_icon, 0.045)
finish("mushroom_signicon_02", bm, ["glow"], "mushroom_sign", Vector((-0.5, yb_icon(-0.5, 1.75), 1.75)), "faceted")
bm = bmesh.new()
for x0 in (-0.3, -0.1, 0.1, 0.3):
    prism(bm, [(x0, 1.9), (x0 + 0.13, 1.9), (x0 + 0.13, 1.95), (x0, 1.95)], yb_icon, 0.03)
finish("mushroom_signicon_03", bm, ["glow"], "mushroom_sign", Vector((0.06, yb_icon(0, 1.9), 1.9)), "faceted")

# ---------------------------------------------------------------- lanterns (tertiary, faceted)
LANT = [(0.0, 1.52), (0.05, 1.5), (0.14, 1.42), (0.16, 1.39), (0.11, 1.37), (0.1, 1.16), (0.13, 1.14),
        (0.13, 1.09), (0.06, 1.06), (0.0, 1.05)]
for k, x in enumerate((-0.64, 0.58), 1):
    loc, _ = hit_from(trunk_bvh, Vector((x, -6, 1.25)), Vector((0, 1, 0)))
    yl = loc.y - 0.3
    bm = bmesh.new()
    lathe(bm, LANT, 6, lambda r, z, th, j, i, x=x, yl=yl: Vector((x + r * math.cos(th + 0.5), yl + r * math.sin(th + 0.5), z)),
          mi=lambda i: 1 if i == 4 else 0)
    ysign = yb_frame(x, 1.65) - 0.1
    tube(bm, [Vector((x, ysign, 1.66)), Vector((x, (ysign + yl) / 2, 1.66)), Vector((x, yl, 1.66)), Vector((x, yl, 1.48))],
         [0.025] * 4, 4, up=Vector((0, 0, 1)), phase=math.pi / 4)
    finish(f"mushroom_lantern_{k:02d}", bm, ["metal", "glow"], "mushroom_lanterns", Vector((x, ysign, 1.66)), "faceted")

# ---------------------------------------------------------------- base dressing (tertiary)
TINY = [(-1.55, 0.27, 0.42, 1), (-1.92, 0.17, 0.26, 2), (1.72, 0.17, 0.3, 3)]  # x, cap R, stem h
for k, (x, R, hs, seed) in enumerate(TINY, 1):
    loc, _ = hit_from(trunk_bvh, Vector((x, -6, 0.15)), Vector((0, 1, 0)))
    p = Vector((x, loc.y - R * 0.9, 0))
    bm = bmesh.new()
    lathe(bm, [(0, -0.02), (R * 0.42, -0.02), (R * 0.32, hs * 0.5), (R * 0.36, hs), (0, hs)], 6,
          lambda r, z, th, j, i, p=p: p + Vector((r * math.cos(th), r * math.sin(th), z)), mi=lambda i: 1)
    fn, Mx = cap_xf(p + Vector((0, 0, hs - R * 0.15)), (random.Random(seed).uniform(-10, 10), 8 * (1 if x > 0 else -1), 0),
                    1.0, [(0.04, 2, seed)], 0.0, R * 0.75)
    cbm = bmesh.new()
    lathe(cbm, cap_profile(R, R * 0.75, R * 0.2, R * 0.3, nd=3, nu=1), 9, fn)
    cbvh = bm_bvh(cbm)
    lathe(bm, cap_profile(R, R * 0.75, R * 0.2, R * 0.3, nd=3, nu=1), 9, fn)
    cbm.free()
    for sx, sz in ((0.35, 0.85), (-0.45, 0.55)):
        sloc, snrm = front_hit(cbvh, p.x + sx * R, p.z + hs + sz * R * 0.6, pitch=20, y0=p.y)
        spot(bm, cbvh, sloc, snrm, R * 0.22, R * 0.18, R * 0.06, segs=6, mi=1)
    finish(f"mushroom_tinymush_{k:02d}", bm, ["cap", "cream"], "mushroom_props", p, "soft")

ROCKS = [(-2.25, 0.55, 11, "front"), (-1.28, 0.36, 12, "front"), (1.33, 0.55, 13, "front"), (55, 0.6, 14, "side")]
for k, (a, size, seed, mode) in enumerate(ROCKS, 1):
    if mode == "front":
        loc, nrm = hit_from(trunk_bvh, Vector((a, -6, 0.12)), Vector((0, 1, 0)))
    else:
        loc, nrm = side_hit(trunk_bvh, a, 0.12)
    c = Vector((loc.x, loc.y, 0)) + Vector((nrm.x, nrm.y, 0)).normalized() * size * 0.25
    bm = bmesh.new()
    rock(bm, c, size, seed)
    finish(f"mushroom_rock_{k:02d}", bm, ["rock"], "mushroom_props", c, "soft")

CLUMPS = [  # side angle, z on trunk, leaves, L, W
    (183, 0.8, 10, 0.72, 0.48), (-128, 0.06, 10, 0.66, 0.44), (-8, 0.85, 10, 0.75, 0.5), (-50, 0.06, 12, 0.75, 0.5),
    (100, 0.06, 8, 0.7, 0.46),
]
for k, (ang, z, n, L, W) in enumerate(CLUMPS, 1):
    loc, nrm = side_hit(trunk_bvh, ang, z + 0.05)
    out = Vector((nrm.x, nrm.y, 0)).normalized()
    base = Vector((loc.x, loc.y, z)) + out * 0.03
    bm = bmesh.new()
    clump(bm, base, out, n, L, W, 100 + k, elev=(0.3, 1.0) if z < 0.2 else (0.05, 0.9))
    finish(f"mushroom_leaves_{k:02d}", bm, ["leaf"], "mushroom_foliage", base, "soft")

# ---------------------------------------------------------------- UVs, save
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in sc.objects:
    o.select_set(o in meshes)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes}
print("TRIS_TOTAL", sum(tris.values()))
for nme, t in sorted(tris.items()):
    print("TRIS", nme, t)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mushroom.blend"))
print("SAVED")
