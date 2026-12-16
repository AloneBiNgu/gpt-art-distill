"""Mushroom house build. Rebuilds from an empty scene.
blender -b --factory-startup --python build_mushroom.py
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
random.seed(11)
TAU = 2 * math.pi

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    for d in list(coll):
        coll.remove(d)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene

root = bpy.data.objects.new("mushroom_root", None)
scene.collection.objects.link(root)
COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new("mushroom_" + name)
        scene.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


def material(name, rgb, emit=0.0):
    m = bpy.data.materials.new("mushroom_" + name)
    m.diffuse_color = (*rgb, 1)
    if m.node_tree is None:
        m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Roughness"].default_value = 0.85
        if emit:
            b.inputs["Emission Color"].default_value = (*rgb, 1)
            b.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "red": material("cap_red", (0.78, 0.17, 0.11)),
    "cream": material("spot_cream", (0.95, 0.89, 0.74)),
    "gill": material("gill_cream", (0.93, 0.77, 0.50)),
    "stem": material("stem_tan", (0.88, 0.71, 0.46)),
    "glow_wood": material("tunnel_glow", (0.95, 0.62, 0.28), 0.6),
    "dark": material("tunnel_dark", (0.09, 0.05, 0.03)),
    "wood": material("wood_dark", (0.27, 0.16, 0.09)),
    "wood_l": material("wood_light", (0.48, 0.29, 0.14)),
    "metal": material("metal", (0.22, 0.2, 0.18)),
    "glow": material("lantern_glow", (1.0, 0.72, 0.3), 3.0),
    "icon": material("icon_yellow", (0.96, 0.76, 0.22)),
    "leaf": material("leaf_green", (0.46, 0.6, 0.2)),
    "rock": material("rock_gray", (0.7, 0.68, 0.62)),
}


# ---------------------------------------------------------------- helpers
def clean(bm, dist=1e-4):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=dist)
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def to_object(name, bm, cname, pivot, mats, style="soft", recalc=True):
    """style: soft (smooth, no sharp) / faceted (smooth + sharp by 35 deg) / card (open leaf cards)."""
    if recalc:
        clean(bm)
    pivot = Vector(pivot)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-pivot)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    me.shade_smooth()
    if style == "faceted":
        me.set_sharp_from_angle(angle=math.radians(35))
    ob = bpy.data.objects.new(name, me)
    ob.location = pivot
    coll(cname).objects.link(ob)
    ob.parent = root
    return ob


def bvh_of(ob):
    bpy.context.view_layer.update()  # new objects have a stale matrix_world until the depsgraph runs
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def revolve(profile, n, xform, matfn=None):
    """profile [(r, z)] with r == 0 at both ends (poles). xform(theta, r, z) -> world Vector."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-9:
            rings.append([bm.verts.new(xform(0.0, 0.0, z))])
        else:
            rings.append([bm.verts.new(xform(TAU * j / n, r, z)) for j in range(n)])
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for j in range(n):
            k = (j + 1) % n
            if len(a) == 1:
                f = bm.faces.new((a[0], b[k], b[j]))
            elif len(b) == 1:
                f = bm.faces.new((a[j], a[k], b[0]))
            else:
                f = bm.faces.new((a[j], a[k], b[k], b[j]))
            f.material_index = matfn(i) if matfn else 0
    return bm


def wobble(theta, seed):
    return 1 + 0.03 * math.sin(2 * theta + seed) + 0.02 * math.sin(3 * theta + 2.1 * seed) + 0.012 * math.sin(5 * theta + seed * 0.7)


def cap_profile(R, Hd, t, e=2.2, n=7):
    zw = 0.85 * t
    pts = [(0.0, zw + Hd)]
    for k in range(1, n):
        phi = math.pi / 2 * (1 - k / n)
        pts.append((R * math.cos(phi) ** (2 / e), zw + Hd * math.sin(phi) ** (2 / e)))
    pts += [(R, zw), (R * 0.995, zw - 0.35 * t), (R * 0.97, zw - 0.7 * t), (R * 0.93, 0.0), (R * 0.885, 0.08 * t),
            (R * 0.86, 0.4 * t), (R * 0.7, 0.75 * t), (R * 0.45, zw + 0.12 * Hd), (R * 0.2, zw + 0.2 * Hd), (0.0, zw + 0.22 * Hd)]
    return pts


class Cap:
    """A mushroom cap frame: local (r, theta, z) -> world. z=0 at rim bottom."""

    def __init__(self, center, R, Hd, t, tilt_y, tilt_x, yscale, seed, apex_shift):
        self.c, self.R, self.Hd, self.t = Vector(center), R, Hd, t
        self.rot = Matrix.Rotation(tilt_y, 3, "Y") @ Matrix.Rotation(tilt_x, 3, "X")
        self.ys, self.seed, self.shift = yscale, seed, apex_shift
        self.Ht = 0.85 * t + Hd

    def xf(self, theta, r, z):
        w = wobble(theta, self.seed)
        x, y = r * math.cos(theta) * w, r * math.sin(theta) * w * self.ys
        x += self.shift * max(z, 0) ** 2 / self.Ht ** 2
        return self.c + self.rot @ Vector((x, y, z))


def build_cap(name, cap, n_seg, n_gill, gill_drop, r_in, e=2.2, n_dome=7, small=False):
    prof = cap_profile(cap.R, cap.Hd, cap.t, e, n_dome)
    bm = revolve(prof, n_seg, cap.xf)
    capob = to_object(f"mushroom_cap_{name}", bm, "caps", cap.c, [M["red"]])
    # gills: corrugated annulus, bottom visible, top hidden in the cap
    R, t = cap.R, cap.t
    r_out = 0.875 * R
    under = prof[-5:]  # underside (r decreasing)

    def z_under(r):
        pts = sorted(under)
        for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
            if r0 <= r <= r1:
                return z0 + (z1 - z0) * (r - r0) / (r1 - r0)
        return pts[0][1] if r < pts[0][0] else pts[-1][1]

    N = 4 * n_gill
    us, amp_f = ((0.0, 0.5, 1.0), (0.3, 1.0, 0.4)) if small else ((0.0, 0.33, 0.67, 1.0), (0.3, 0.8, 1.0, 0.4))
    fold = (-1.0, -0.75, 0.35, -0.75)  # per gill: broad rounded crest, narrow groove
    A = 0.06 * R
    bm = bmesh.new()
    bot = []
    for u, af in zip(us, amp_f):
        r = r_in + (r_out - r_in) * u
        zb = -gill_drop + (0.2 * t + gill_drop) * u ** 0.8
        ring = []
        for j in range(N):
            th = TAU * j / N
            dz = A * af * fold[j % 4]
            ring.append(bm.verts.new(cap.xf(th, r, zb + dz)))
        bot.append(ring)
    top_in = [bm.verts.new(cap.xf(TAU * j / N, r_in, z_under(r_in) - 0.05)) for j in range(N)]
    top_out = [bm.verts.new(cap.xf(TAU * j / N, r_out, 0.45 * t)) for j in range(N)]
    loops = bot + [top_out, top_in, bot[0]]
    for a, b in zip(loops, loops[1:]):
        for j in range(N):
            k = (j + 1) % N
            bm.faces.new((a[j], a[k], b[k], b[j]))
    gob = to_object(f"mushroom_gills_{name}", bm, "caps", cap.c, [M["gill"]])
    return capob, gob


def tube(path, radii, n, mat_list, name, cname):
    bm = bmesh.new()
    path = [Vector(p) for p in path]
    rings = []
    prev_n = None
    for i, p in enumerate(path):
        tng = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        if prev_n is None:
            prev_n = tng.orthogonal().normalized()
        nrm = (prev_n - tng * prev_n.dot(tng)).normalized()
        prev_n = nrm
        bi = tng.cross(nrm)
        rings.append([bm.verts.new(p + radii[i] * (math.cos(TAU * j / n) * nrm + math.sin(TAU * j / n) * bi)) for j in range(n)])
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            k = (j + 1) % n
            bm.faces.new((a[j], a[k], b[k], b[j]))
    for ring, p in ((rings[0], path[0]), (rings[-1], path[-1])):
        c = bm.verts.new(p)
        for j in range(n):
            bm.faces.new((ring[j], ring[(j + 1) % n], c))
    return to_object(name, bm, cname, path[0], mat_list)


def spot(name, tree, origin, direction, R, th, segs=12, cname="spots"):
    d = Vector(direction).normalized()
    hit, n, _, _ = tree.ray_cast(Vector(origin), d)
    assert hit is not None, f"{name}: ray missed"
    n = n.normalized()
    if n.dot(d) > 0:
        n = -n
    t1 = n.orthogonal().normalized()
    t2 = n.cross(t1)

    def surf(rho, ang):
        q = hit + n * (R * 0.6) + t1 * (rho * R * math.cos(ang)) + t2 * (rho * R * math.sin(ang))
        h, _, _, _ = tree.ray_cast(q, -n)
        return h if h is not None else q - n * (R * 0.6)

    bm = bmesh.new()
    top = bm.verts.new(hit + n * th)
    rings = []
    for rho, hf in ((0.5, 0.95), (0.82, 0.78), (1.0, 0.38), (0.97, -0.6)):
        rings.append([bm.verts.new(surf(rho, TAU * j / segs) + n * (th * hf)) for j in range(segs)])
    bottom = bm.verts.new(hit - n * th * 1.5)
    for j in range(segs):
        k = (j + 1) % segs
        bm.faces.new((top, rings[0][j], rings[0][k]))
        bm.faces.new((bottom, rings[-1][k], rings[-1][j]))
    for a, b in zip(rings, rings[1:]):
        for j in range(segs):
            k = (j + 1) % segs
            bm.faces.new((a[j], a[k], b[k], b[j]))
    return to_object(name, bm, cname, hit, [M["cream"]])


def view_ray(x, zc, pitch_deg=20, from_back=False):
    p = math.radians(pitch_deg)
    sgn = -1 if from_back else 1
    d = Vector((0, sgn * math.cos(p), -math.sin(p)))
    u = Vector((0, sgn * math.sin(p), math.cos(p)))
    xx = -x if from_back else x
    return Vector((xx, 0, 0)) + u * (zc * math.cos(p)) - d * 40, d


def box(bm, lo, hi, mi=0):
    lo, hi = Vector(lo), Vector(hi)
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    for v in vs:
        v.co = Vector((lo.x if v.co.x < 0 else hi.x, lo.y if v.co.y < 0 else hi.y, lo.z if v.co.z < 0 else hi.z))
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mi


def extrude_xz(bm, contour, y0, y1, mi=0):
    """Closed XZ polygon (convex or star-shaped) extruded along Y; caps triangulated in clean()."""
    a = [bm.verts.new((x, y0, z)) for x, z in contour]
    b = [bm.verts.new((x, y1, z)) for x, z in contour]
    n = len(contour)
    fs = [bm.faces.new(a), bm.faces.new(b[::-1])]
    for j in range(n):
        k = (j + 1) % n
        fs.append(bm.faces.new((a[j], b[j], b[k], a[k])))
    for f in fs:
        f.material_index = mi


def arch(wb, wt, h, z0=0.0, cx=0.0, n_arc=10):
    """Arch contour (bottom-left, up, over, down): tapered jambs + semicircle top."""
    rad = wt / 2
    zs = h - rad
    pts = [(cx - wb / 2, z0), (cx - (wb + wt) / 4, (z0 + zs) / 2)]
    for k in range(n_arc + 1):
        a = math.pi - math.pi * k / n_arc
        pts.append((cx + rad * math.cos(a), zs + rad * math.sin(a)))
    pts += [(cx + (wb + wt) / 4, (z0 + zs) / 2), (cx + wb / 2, z0)]
    return pts


# ---------------------------------------------------------------- trunk (primary)
TR = [(0.0, 3.85), (0.5, 3.75), (1.0, 3.6), (1.6, 3.4), (2.3, 3.1), (3.0, 2.75), (3.6, 2.4), (4.3, 2.15),
      (5.0, 1.98), (5.6, 1.9), (6.5, 1.88)]
ROOTS = [(0, 1.0), (45, 0.75), (95, 0.9), (140, 0.7), (185, 1.0), (232, 1.15), (308, 1.15), (345, 0.8)]
TRUNK_YS = 0.86


def trunk_xf(theta, r, z):
    cx = -0.05 - 0.035 * z
    A = 0.2 * math.exp(-z / 1.4) + 0.04
    bump = 0.0
    for deg, w in ROOTS:
        d = (theta - math.radians(deg) + math.pi) % TAU - math.pi
        bump += w * math.exp(-(d / math.radians(22)) ** 2)
    groove = 0.065 * math.cos(10 * theta + 0.6) * min(1.0, max(0.0, (5.6 - z) / 2.0))  # bark folds, fade out under the gills
    rr = r * (1 + A * bump + groove)
    return Vector((cx + rr * math.cos(theta), rr * math.sin(theta) * TRUNK_YS, z))


prof = [(0.0, 0.0)] + [(r, z) for z, r in TR] + [(0.0, 6.5)]
trunk = to_object("mushroom_trunk_01", revolve(prof, 40, trunk_xf), "trunk", (-0.05, 0, 0),
                  [M["stem"], M["glow_wood"], M["dark"]])
trunk_tree = bvh_of(trunk)


def trunk_front(x, z):
    h, _, _, _ = trunk_tree.ray_cast(Vector((x, -30, z)), Vector((0, 1, 0)))
    assert h is not None, (x, z)
    return h.y


# tunnel: shallow recess B, deep tunnel C (MANIFOLD booleans)
TX = -0.17
yf = trunk_front(TX, 1.0)
B = arch(2.6, 2.45, 2.55, z0=0.03, cx=TX)
C = arch(2.0, 1.85, 2.16, z0=0.03, cx=TX)


def boolean_cut(ob, contour, depth, mat):
    """MANIFOLD difference; the cut faces take the cutter's material (already in the target's slots)."""
    bm = bmesh.new()
    extrude_xz(bm, contour, -30, yf + depth)
    clean(bm)
    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    cut = bpy.data.objects.new("cutter", me)
    scene.collection.objects.link(cut)
    before = len(ob.data.vertices)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cut
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(mod)
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cut)
    bpy.data.meshes.remove(me)
    assert len(ob.data.vertices) != before, "boolean did nothing"
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    clean(bm)
    bm.to_mesh(ob.data)
    bm.free()


boolean_cut(trunk, B, 0.45, M["glow_wood"])
boolean_cut(trunk, C, 2.8, M["dark"])
print("TRUNK_MATS", [m.name if m else None for m in trunk.data.materials],
      sorted({p.material_index for p in trunk.data.polygons}))
trunk.data.shade_smooth()
trunk.data.set_sharp_from_angle(angle=math.radians(60))  # keeps the tunnel cut crisp; the soft trunk itself has no edge > 60 deg

# tunnel frame: flared arch rim following the trunk surface
inner = arch(2.5, 2.35, 2.47, z0=0.0, cx=TX)
mid = arch(3.05, 2.85, 2.75, z0=0.0, cx=TX)
outer = arch(3.6, 3.4, 3.0, z0=0.0, cx=TX)
bm = bmesh.new()
loops = []
for cont, dy in ((inner, 0.3), (inner, -0.16), (mid, -0.3), (outer, -0.12), (outer, 0.45)):
    loops.append([bm.verts.new((x, trunk_front(x, max(z, 0.05)) + dy, z)) for x, z in cont])
n = len(inner)
for a, b in zip(loops, loops[1:] + loops[:1]):
    for j in range(n - 1):
        bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
for j in (0, n - 1):  # bottom ends
    bm.faces.new([lp[j] for lp in loops])
to_object("mushroom_tunnelframe_01", bm, "tunnel", (TX, yf, 0), [M["glow_wood"]])

# ---------------------------------------------------------------- main cap + gills (primary/secondary)
main_cap = Cap((0.05, 0.0, 5.85), R=6.55, Hd=4.1, t=0.95, tilt_y=math.radians(-3), tilt_x=math.radians(-3),
               yscale=0.94, seed=0.7, apex_shift=1.6)
cap1, _ = build_cap("01", main_cap, 32, 13, 1.5, 1.6, e=1.6)

# ---------------------------------------------------------------- side mushrooms (secondary)
capR = Cap((3.75, 0.35, 4.25), R=2.2, Hd=1.65, t=0.45, tilt_y=math.radians(9), tilt_x=math.radians(-4),
           yscale=0.95, seed=1.9, apex_shift=0.1)
cap2, _ = build_cap("02", capR, 20, 10, 0.6, 0.45, n_dome=5, small=True)
tube([(1.4, 0.35, 1.7), (2.3, 0.35, 2.3), (2.95, 0.35, 2.95), (3.4, 0.35, 3.6), (3.68, 0.35, 4.2), (3.75, 0.35, 4.5)],
     [1.25, 0.85, 0.6, 0.52, 0.52, 0.5], 14, [M["stem"]], "mushroom_stem_01", "side_mushrooms")

capL = Cap((-3.95, -0.2, 3.55), R=1.5, Hd=1.2, t=0.32, tilt_y=math.radians(-11), tilt_x=math.radians(-3),
           yscale=0.95, seed=3.1, apex_shift=-0.08)
cap3, _ = build_cap("03", capL, 20, 9, 0.42, 0.35, n_dome=5, small=True)
tube([(-1.6, -0.2, 1.7), (-2.45, -0.2, 2.3), (-3.05, -0.2, 2.8), (-3.5, -0.2, 3.25), (-3.85, -0.2, 3.7), (-3.95, -0.2, 3.9)],
     [1.05, 0.65, 0.45, 0.4, 0.38, 0.36], 12, [M["stem"]], "mushroom_stem_02", "side_mushrooms")

# ---------------------------------------------------------------- spots (tertiary)
t1, t2, t3 = bvh_of(cap1), bvh_of(cap2), bvh_of(cap3)
spots = [
    (t1, *view_ray(1.15, 9.73), 2.05, 0.2),
    (t1, *view_ray(-3.78, 8.34), 0.95, 0.13),
    (t1, *view_ray(1.6, 9.4, from_back=True), 1.45, 0.16),
    (t1, *view_ray(-3.0, 8.0, from_back=True), 0.9, 0.12),
    (t1, Vector((0.5, -1.0, 8.2)) + Vector((1, 0, 0.35)).normalized() * 40, Vector((-1, 0, -0.35)), 0.85, 0.12),
    (t2, *view_ray(4.69, 5.75), 0.58, 0.08),
    (t2, *view_ray(-3.6, 5.65, from_back=True), 0.42, 0.07),
    (t3, *view_ray(-4.42, 4.75), 0.42, 0.07),
]
for i, (tree, o, d, R, th) in enumerate(spots, 1):
    spot(f"mushroom_spot_{i:02d}", tree, o, d, R, th)

# ---------------------------------------------------------------- sign (tertiary, faceted wood)
SX = -0.21


def proud_plane(x0, x1, z0, z1):
    """y of a vertical plane that touches the most forward trunk point over the board's extent (trunk slopes and bulges)."""
    return min(trunk_front(x0 + (x1 - x0) * i / 8, z0 + (z1 - z0) * k / 4) for i in range(9) for k in range(5)) + 0.04


yf2 = proud_plane(-1.82, 1.4, 2.84, 3.96)
yf1 = proud_plane(-1.62, 1.2, 3.85, 5.0)
bm = bmesh.new()
extrude_xz(bm, [(-1.62, 2.97), (1.2, 2.97), (1.2, 3.82), (-1.62, 3.82)], yf2 - 0.12, yf2 + 0.12)
to_object("mushroom_signboard_02", bm, "sign", (SX, yf2, 2.97), [M["wood"]], "faceted")

bm = bmesh.new()
box(bm, (-1.82, yf2 - 0.2, 3.79), (1.4, yf2 + 0.15, 3.96))  # top bar
box(bm, (-1.82, yf2 - 0.2, 2.84), (1.4, yf2 + 0.15, 3.0))  # bottom bar
for x0, x1 in ((-1.8, -1.6), (1.18, 1.38)):  # side posts run back into the trunk
    box(bm, (x0, yf2 - 0.18, 2.84), (x1, trunk_front((x0 + x1) / 2, 3.4) + 0.25, 3.96))
for x in (-1.75, 1.33):
    for z in (2.92, 3.88):
        box(bm, (x - 0.13, yf2 - 0.23, z - 0.11), (x + 0.13, yf2 - 0.15, z + 0.11), 1)
to_object("mushroom_signframe_01", bm, "sign", (SX, yf2, 2.84), [M["wood_l"], M["metal"]], "faceted")

top_arch = [(-1.42, 4.72), (-1.0, 4.88), (-0.6, 4.97), (SX, 5.0), (0.2, 4.97), (0.6, 4.88), (1.0, 4.72)]
bm = bmesh.new()
extrude_xz(bm, [(-1.42, 3.9), (1.0, 3.9)] + top_arch[::-1], yf1 - 0.1, yf1 + 0.15)
to_object("mushroom_signboard_01", bm, "sign", (SX, yf1, 3.9), [M["wood"]], "faceted")
bm = bmesh.new()
for x0, x1, ztop in ((-1.56, -1.38, 4.86), (0.96, 1.14, 4.86)):
    box(bm, (x0, yf1 - 0.16, 3.85), (x1, trunk_front((x0 + x1) / 2, 4.4) + 0.25, ztop))
for x0, x1 in ((-1.62, -1.32), (0.9, 1.2)):
    box(bm, (x0, yf1 - 0.19, 4.82), (x1, yf1 - 0.1, 4.92), 1)
to_object("mushroom_signframe_02", bm, "sign", (SX, yf1, 3.85), [M["wood_l"], M["metal"]], "faceted")

# icons: mushroom on the top board, hourglass + dashes on the lower board
bm = bmesh.new()
ic = (-0.25, 4.38)
capc = [(ic[0] + 0.32 * math.cos(math.pi * k / 8), ic[1] + 0.3 * math.sin(math.pi * k / 8)) for k in range(9)]
extrude_xz(bm, capc, yf1 - 0.14, yf1 - 0.06)
extrude_xz(bm, [(ic[0] - 0.08, 4.02), (ic[0] + 0.08, 4.02), (ic[0] + 0.07, 4.4), (ic[0] - 0.07, 4.4)], yf1 - 0.13, yf1 - 0.06)
to_object("mushroom_signicon_01", bm, "sign", (ic[0], yf1, 4.02), [M["cream"]], "faceted")
bm = bmesh.new()
hx, yb = -1.05, yf2 - 0.16
extrude_xz(bm, [(hx - 0.2, 3.62), (hx + 0.2, 3.62), (hx + 0.2, 3.56), (hx - 0.2, 3.56)], yb, yf2 - 0.1)
extrude_xz(bm, [(hx - 0.2, 3.20), (hx + 0.2, 3.20), (hx + 0.2, 3.14), (hx - 0.2, 3.14)], yb, yf2 - 0.1)
extrude_xz(bm, [(hx - 0.16, 3.57), (hx, 3.35), (hx + 0.16, 3.57)], yb, yf2 - 0.1)  # bowtie halves overlap, no shared apex
extrude_xz(bm, [(hx - 0.16, 3.19), (hx + 0.16, 3.19), (hx, 3.41)], yb, yf2 - 0.1)
for k in range(4):
    x0 = -0.72 + k * 0.38
    extrude_xz(bm, [(x0, 3.34), (x0 + 0.26, 3.34), (x0 + 0.26, 3.4), (x0, 3.4)], yb, yf2 - 0.1)
to_object("mushroom_signicon_02", bm, "sign", (hx, yf2, 3.14), [M["icon"]], "faceted")


# ---------------------------------------------------------------- lanterns (faceted metal + glow)
def hexring(cx, cy, z, r, rot=0.0):
    return [(cx + r * math.cos(rot + TAU * k / 6), cy + r * math.sin(rot + TAU * k / 6), z) for k in range(6)]


def frustum(bm, cx, cy, z0, r0, z1, r1, mi, apex=False):
    a = [bm.verts.new(p) for p in hexring(cx, cy, z0, r0)]
    if apex:
        tip = bm.verts.new((cx, cy, z1))
        for k in range(6):
            bm.faces.new((a[k], a[(k + 1) % 6], tip)).material_index = mi
    else:
        b = [bm.verts.new(p) for p in hexring(cx, cy, z1, r1)]
        for k in range(6):
            bm.faces.new((a[k], a[(k + 1) % 6], b[(k + 1) % 6], b[k])).material_index = mi
        bm.faces.new(b).material_index = mi
    bm.faces.new(a[::-1]).material_index = mi


for i, lx in enumerate((-1.3, 0.94), 1):
    ly = trunk_front(lx, 2.2) - 0.45  # hang clear of the flared trunk and the tunnel frame
    bm = bmesh.new()
    box(bm, (lx - 0.02, ly - 0.02, 2.6), (lx + 0.02, ly + 0.02, 2.9), 0)  # hanger
    box(bm, (lx - 0.03, ly - 0.03, 2.86), (lx + 0.03, trunk_front(lx, 2.88) + 0.2, 2.93), 0)  # wall arm into the trunk
    frustum(bm, lx, ly, 2.44, 0.2, 2.64, 0, 0, apex=True)  # roof
    frustum(bm, lx, ly, 2.0, 0.14, 2.45, 0.15, 1)  # glass
    for k in range(6):  # corner bars
        x, y, _ = hexring(lx, ly, 0, 0.155)[k]
        box(bm, (x - 0.018, y - 0.018, 2.0), (x + 0.018, y + 0.018, 2.45), 0)
    frustum(bm, lx, ly, 1.9, 0.1, 2.01, 0.17, 0)  # base
    bmesh.ops.scale(bm, vec=(1.3, 1.3, 1.3), space=Matrix.Translation(-Vector((lx, ly, 2.9))), verts=bm.verts)  # concept lanterns read ~0.5 x 1 m
    to_object(f"mushroom_lantern_{i:02d}", bm, "lanterns", (lx, ly, 2.9), [M["metal"], M["glow"]], "faceted")


# ---------------------------------------------------------------- ground props
def rock(name, c, rx, ry, rz, seed):
    rnd = random.Random(seed)
    bm = bmesh.new()
    for _ in range(14):
        u, v = rnd.uniform(0, TAU), rnd.uniform(-0.2, 1.0)
        s = rnd.uniform(0.8, 1.1)
        bm.verts.new((c[0] + rx * s * math.cos(u) * math.sqrt(1 - v * v * 0.8), c[1] + ry * s * math.sin(u) * math.sqrt(1 - v * v * 0.8),
                      max(-0.05, rz * v * s)))
    hull = bmesh.ops.convex_hull(bm, input=bm.verts)
    loose = {g for g in hull["geom_interior"] + hull["geom_unused"] if isinstance(g, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(loose), context="VERTS")  # points inside the hull
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(9), verts=bm.verts, edges=bm.edges)
    return to_object(name, bm, "props", (c[0], c[1], 0), [M["rock"]], "faceted")


rock("mushroom_rock_01", (-3.9, -2.75), 0.42, 0.38, 0.95, 1)
rock("mushroom_rock_02", (-2.45, -3.55), 0.3, 0.26, 0.48, 2)
rock("mushroom_rock_03", (2.3, -3.35), 0.48, 0.4, 0.72, 3)
rock("mushroom_rock_04", (2.75, -3.95), 0.09, 0.08, 0.08, 4)
rock("mushroom_rock_05", (2.55, -4.0), 0.07, 0.06, 0.06, 5)


def toadstool(name, c, R, h_top, seed):
    """One watertight revolve: cap dome + rolled rim + underside + stem. z=0 of the cap frame is the rim bottom."""
    hs = h_top * 0.55  # rim-bottom height above ground
    rs = R * 0.32
    t = 0.12 * R
    Hd = h_top - hs - 0.85 * t
    cp = Cap((c[0], c[1], hs), R=R, Hd=Hd, t=t, tilt_y=random.Random(seed).uniform(-0.15, 0.15),
             tilt_x=-0.1, yscale=1.0, seed=seed, apex_shift=0.0)
    p = cap_profile(R, Hd, t, n=4)
    top = p[:-5] + [(R * 0.6, 0.1 * R), (rs * 1.05, 0.0)]
    lip = len(p) - 6  # index of the inner rim lip; bands before it are the red dome/rim
    prof = top + [(rs, -hs * 0.5), (rs * 1.2, -hs + 0.04), (rs * 1.25, -hs), (0.0, -hs)]
    bm = revolve(prof, 10, lambda th, r, z: cp.xf(th, r, z) if z > 0 else Vector((c[0] + r * math.cos(th), c[1] + r * math.sin(th), hs + z)),
                 matfn=lambda i: 0 if i < lip else 1)
    return to_object(name, bm, "props", (c[0], c[1], 0), [M["red"], M["stem"]])


ts = [toadstool("mushroom_toadstool_01", (-2.96, -3.75), 0.52, 1.14, 1.3),
      toadstool("mushroom_toadstool_02", (-3.55, -3.55), 0.34, 0.7, 2.2),
      toadstool("mushroom_toadstool_03", (2.95, -3.7), 0.37, 0.88, 0.4)]
k = len(spots)
for ob, pts in zip(ts, ([(-0.15, 1.0, 0.12), (0.25, 0.9, 0.08)], [(0.0, 0.62, 0.08)], [(0.08, 0.8, 0.09)])):
    tree = bvh_of(ob)
    d = Vector((0, math.cos(math.radians(30)), -math.sin(math.radians(30))))
    for dx, zc, R in pts:
        k += 1
        o = Vector((ob.location.x + dx, ob.location.y, zc)) - d * 40
        spot(f"mushroom_spot_{k:02d}", tree, o, d, R, R * 0.25, segs=6, cname="props")


def bush(name, c, rad, n, seed, face=(0, -1, 0)):
    rnd = random.Random(seed)
    bm = bmesh.new()
    c = Vector(c)
    face = Vector(face).normalized()
    for i in range(n):
        a = rnd.uniform(0, TAU)
        e = rnd.uniform(0.1, 1.2)
        off = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * rad * rnd.uniform(0.15, 0.55)
        base = c + off * 0.6
        # leaves fan out in the plane facing `face`, so the clump reads broad from the front, not edge-on
        out = (off.normalized() + Vector((0, 0, 0.4)) + face * 0.25).normalized()
        side = out.cross(face).normalized()
        up = side.cross(out).normalized()
        if up.dot(face) < 0:
            up = -up
        roll = rnd.uniform(-0.6, 0.6)
        side, up = side * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - side * math.sin(roll)
        L = rad * rnd.uniform(0.65, 0.95)
        W = L * 0.85
        # rounded leaf: 6 outline points around a raised midrib point, edges curl down
        v = [bm.verts.new(base),
             bm.verts.new(base + out * L * 0.28 + side * W * 0.42 - up * 0.05 * L),
             bm.verts.new(base + out * L * 0.66 + side * W * 0.4 - up * 0.1 * L),
             bm.verts.new(base + out * L - up * 0.14 * L),
             bm.verts.new(base + out * L * 0.66 - side * W * 0.4 - up * 0.1 * L),
             bm.verts.new(base + out * L * 0.28 - side * W * 0.42 - up * 0.05 * L),
             bm.verts.new(base + out * L * 0.48 + up * 0.07 * L)]
        for j in range(6):
            bm.faces.new((v[j], v[(j + 1) % 6], v[6]))
    return to_object(name, bm, "props", (c.x, c.y, 0), [M["leaf"]], recalc=False)


bush("mushroom_bush_01", (-4.35, -0.5, 1.6), 1.0, 20, 1, face=(-1, -0.6, 0))
bush("mushroom_bush_02", (-4.05, -2.2, 0.45), 1.05, 18, 2)
bush("mushroom_bush_03", (4.15, -0.3, 1.7), 1.0, 18, 3, face=(1, -0.6, 0))
bush("mushroom_bush_04", (3.5, -2.5, 0.45), 1.15, 20, 4)
bush("mushroom_bush_05", (1.4, 3.85, 0.4), 0.95, 16, 5, face=(0, 1, 0))  # back side, so the back is not blank
rock("mushroom_rock_06", (-1.5, 3.95), 0.45, 0.35, 0.6, 6)

# ---------------------------------------------------------------- UVs
meshes = [o for o in scene.objects if o.type == "MESH"]
for o in scene.objects:
    o.select_set(o.type == "MESH")
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

tot = 0
for o in sorted(meshes, key=lambda o: o.name):
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    tot += tris
    print(f"OBJ {o.name:28s} tris={tris}")
print("TOTAL_TRIS", tot)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mushroom.blend"))
print("SAVED")
