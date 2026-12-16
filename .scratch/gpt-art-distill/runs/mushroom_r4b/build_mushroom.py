"""Mushroom house: full rebuild from an empty scene.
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
A = "mushroom"
rng = random.Random(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(f"{A}_{name}")
        sc.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


MATS = {}


def mat(name, rgb, emit=0.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m


M_CAP = mat("cap_red", (0.72, 0.13, 0.08))
M_SPOT = mat("spot_cream", (0.92, 0.85, 0.70))
M_GILL = mat("gill_cream", (0.90, 0.72, 0.45))
M_TRUNK = mat("trunk_wood", (0.85, 0.66, 0.40))
M_TUNNEL = mat("tunnel_dark", (0.10, 0.05, 0.02))
M_BOARD = mat("wood_dark", (0.20, 0.11, 0.06))
M_FRAME = mat("wood_frame", (0.40, 0.22, 0.10))
M_METAL = mat("metal_dark", (0.10, 0.09, 0.08))
M_GLOW = mat("lantern_glow", (1.0, 0.70, 0.25), emit=3.0)
M_ICON = mat("icon_cream", (0.95, 0.88, 0.72))
M_GOLD = mat("icon_gold", (0.95, 0.75, 0.20), emit=0.5)
M_ROCK = mat("rock_pale", (0.70, 0.67, 0.60))
M_LEAF = mat("leaf_green", (0.40, 0.55, 0.15))

SHARP = {"lowpoly": 20, "hard": 35, "smooth": None}


# ---------- mesh helpers ----------
def clean(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def make_obj(name, bm, cname, style, origin, mats=None):
    """bm in world coords; origin = pivot point (world)."""
    clean(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.transform(Matrix.Translation(-Vector(origin)))
    for m in mats or []:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    coll(cname).objects.link(ob)
    ob.parent = root
    ob.matrix_world = Matrix.Translation(origin)  # set directly: matrix_world is stale until a depsgraph update
    shade(ob, style)
    return ob


def shade(ob, style):
    ob.data.shade_smooth()
    if SHARP[style]:
        ob.data.set_sharp_from_angle(angle=math.radians(SHARP[style]))


def revolve(bm, profile, nseg, f, phase=0.0):
    """profile: [(r, z)], r == 0 means a pole. f(i, j, th, r, z) -> Vector. Returns rings."""
    rings = []
    for i, (r, z) in enumerate(profile):
        if r == 0:
            rings.append([bm.verts.new(f(i, 0, 0.0, 0.0, z))])
        else:
            rings.append([bm.verts.new(f(i, j, 2 * math.pi * j / nseg + phase, r, z)) for j in range(nseg)])
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1:
            for j in range(nseg):
                bm.faces.new((a[0], b[j], b[(j + 1) % nseg]))
        elif len(b) == 1:
            for j in range(nseg):
                bm.faces.new((a[j], a[(j + 1) % nseg], b[0]))
        else:
            for j in range(nseg):
                bm.faces.new((a[j], a[(j + 1) % nseg], b[(j + 1) % nseg], b[j]))
    return rings


def loop_band(bm, rings, closed=True):
    """Connect a list of equal-size rings, closing the last back to the first (torus-like solid)."""
    n = len(rings[0])
    seq = rings + ([rings[0]] if closed else [])
    for a, b in zip(seq, seq[1:]):
        for j in range(n):
            bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))


def prism(bm, outline, y0, yb):
    """outline [(x, z)] convex; front at y0, back y per vertex yb(x, z)."""
    fr = [bm.verts.new((x, y0, z)) for x, z in outline]
    bk = [bm.verts.new((x, yb(x, z), z)) for x, z in outline]
    n = len(outline)
    for j in range(n):
        bm.faces.new((fr[j], fr[(j + 1) % n], bk[(j + 1) % n], bk[j]))
    bm.faces.new(fr[::-1])
    bm.faces.new(bk)


def mark(bm, n0, idx):
    bm.faces.ensure_lookup_table()
    for i in range(n0, len(bm.faces)):
        bm.faces[i].material_index = idx


def box(bm, c, size, rot=None):
    m = Matrix.Translation(c) @ (rot or Matrix.Identity(4)) @ Matrix.Diagonal((*size, 1))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def frustum(bm, c, w0, w1, h, nseg=4, phase=math.pi / 4):
    """square/round frustum from bottom width w0 to top width w1, height h, base at c."""
    def f(i, j, th, r, z):
        return Vector((c[0] + r * math.cos(th), c[1] + r * math.sin(th), c[2] + z))
    prof = [(0, 0)] + [(w / math.sqrt(2), z) for w, z in ((w0, 0), (w1, h)) if w > 0] + [(0, h)]
    revolve(bm, prof, nseg, f, phase)


def bvh_of(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def tube(bm, pts, radii, nseg=10, steps=4):
    """smooth closed tube along a Catmull-Rom path through pts."""
    P = [Vector(p) for p in pts]
    path, rad = [], []
    ext = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    for k in range(len(P) - 1):
        p0, p1, p2, p3 = ext[k:k + 4]
        for s in range(steps):
            t = s / steps
            path.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
            rad.append(radii[k] + (radii[k + 1] - radii[k]) * t)
    path.append(P[-1])
    rad.append(radii[-1])
    tan0 = (path[1] - path[0]).normalized()
    nrm = tan0.orthogonal().normalized()
    rings = []
    for k, p in enumerate(path):
        tg = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
        nrm = (nrm - tg * nrm.dot(tg)).normalized()
        bi = tg.cross(nrm)
        rings.append([bm.verts.new(p + rad[k] * (1 + rng.uniform(-0.03, 0.03)) * (math.cos(a) * nrm + math.sin(a) * bi))
                      for a in (2 * math.pi * j / nseg for j in range(nseg))])
    loop_band(bm, rings, closed=False)
    c0, c1 = bm.verts.new(path[0] - tan0 * rad[0] * 0.3), bm.verts.new(path[-1] + (path[-1] - path[-2]).normalized() * rad[-1] * 0.3)
    for j in range(nseg):
        bm.faces.new((rings[0][(j + 1) % nseg], rings[0][j], c0))
        bm.faces.new((rings[-1][j], rings[-1][(j + 1) % nseg], c1))


def boolean_diff(ob, cutter_bm, tag):
    me = bpy.data.meshes.new(f"cut_{tag}")
    clean(cutter_bm)
    cutter_bm.to_mesh(me)
    cutter_bm.free()
    me.materials.append(ob.data.materials[0])  # cut walls get the host's base material, not an empty slot
    cut = bpy.data.objects.new(f"cut_{tag}", me)
    sc.collection.objects.link(cut)
    cut.matrix_world = ob.matrix_world
    n0 = len(ob.data.vertices)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "MANIFOLD"
    mod.material_mode = "TRANSFER"
    mod.object = cut
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.remove(mod)
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cut)
    bpy.data.meshes.remove(me)
    assert len(new.vertices) != n0, f"boolean {tag} did nothing"
    bm = bmesh.new()
    bm.from_mesh(new)
    clean(bm)
    bm.to_mesh(new)
    bm.free()


# ---------- cap (shared by main and side caps) ----------
def cap_xf(center, rx, ry, roll, pitch, shear, height, droop=0.0, left_bulge=0.0):
    rot = Matrix.Rotation(math.radians(pitch), 4, "X") @ Matrix.Rotation(math.radians(roll), 4, "Y")

    def xf(x, y, z):
        x += shear * max(z, 0) / height
        if x < 0:
            x *= 1 + left_bulge
        z += droop * min(x, 0.0) / rx * ((x * x + y * y) / (rx * rx)) ** 2  # left rim sags, flank and centre stay
        return Vector(center) + rot.to_3x3() @ Vector((x, y, z))
    return xf


def lobe(th, seed):
    return 1 + 0.05 * math.sin(2 * th + seed) + 0.035 * math.sin(3 * th + 2.1 * seed) + 0.02 * math.sin(5 * th + seed * 0.7)


def build_cap(name, center, R, Ry, H, profile, nseg, roll, pitch, shear, seed, jit=0.025, droop=0.0, left_bulge=0.0):
    xf = cap_xf(center, R, Ry, roll, pitch, shear, H, droop, left_bulge)
    bm = bmesh.new()

    def f(i, j, th, r, z):
        if r == 0:
            return xf(0, 0, z * H)
        k = lobe(th, seed) * (1 + rng.uniform(-jit, jit))
        return xf(math.cos(th) * r * R * k, math.sin(th) * r * Ry * k, z * H + rng.uniform(-jit, jit) * H * 0.6)
    revolve(bm, profile, nseg, f, phase=seed)
    make_obj(name, bm, "cap", "lowpoly", xf(0, 0, profile[-1][1] * H), [M_CAP])
    return xf


RIB = (1.0, 0.3, 0.3)  # crest, then a flat valley: blade-like gills with 3 verts per rib


def build_gills(name, xf, R, Ry, H, rings_rz, top_z, nrib, seed, depth):
    """closed corrugated annulus: bottom rings [(r, z, rib)] outer->inner, crests hang lower by depth * rib."""
    n = 3 * nrib
    bm = bmesh.new()

    def ring(r, z, rib):
        out = []
        for j in range(n):
            th = 2 * math.pi * j / n + seed
            k = lobe(th, seed)
            out.append(bm.verts.new(xf(math.cos(th) * r * R * k, math.sin(th) * r * Ry * k, (z - depth * rib * RIB[j % 3]) * H)))
        return out
    bottom = [ring(*rzr) for rzr in rings_rz]
    top_in = ring(rings_rz[-1][0], top_z, 0)
    top_out = ring(rings_rz[0][0], top_z, 0)
    loop_band(bm, [top_out] + bottom + [top_in])
    make_obj(name, bm, "gills", "lowpoly", xf(0, 0, top_z * H), [M_GILL])


# measured from the concept outline (see concept_notes.md): r fraction vs z fraction above the rim
MAIN_PROFILE = [(0, 1.0), (0.19, 0.94), (0.33, 0.85), (0.46, 0.73), (0.59, 0.62), (0.71, 0.51), (0.8, 0.41),
                (0.87, 0.31), (0.93, 0.2), (0.975, 0.08), (1.0, -0.03), (0.98, -0.1), (0.93, -0.14), (0.86, -0.13),
                (0.55, -0.07), (0, -0.04)]
SIDE_PROFILE = [(0, 1.0), (0.45, 0.96), (0.7, 0.86), (0.86, 0.66), (0.95, 0.42), (0.995, 0.17), (1.0, 0.0),
                (0.98, -0.08), (0.93, -0.13), (0.86, -0.12), (0.5, -0.06), (0, -0.04)]

# main cap: rim widest at z 6.45, apex ~10, rolled 5 deg down to the left, apex shifted right
MAIN_H = 3.6
xf_main = build_cap(f"{A}_cap_01", (0.0, 0.3, 6.45), 5.95, 5.2, MAIN_H, MAIN_PROFILE, 16, -3.5, 0, 0.6, 0.4,
                    jit=0.03, droop=0.5, left_bulge=0.08)
build_gills(f"{A}_gills_01", xf_main, 5.95, 5.2, MAIN_H,
            [(0.89, -0.11, 0.2), (0.78, -0.2, 0.8), (0.6, -0.28, 1.0), (0.38, -0.34, 0.7)], -0.03, 18, 0.4, 0.07)

# ---------- trunk ----------
# bell flare measured from the concept's trunk pixels (half-width 4.3 m at z 0.6, 4.05 at 1.2, 3.8 at 1.7)
TRUNK = [(0, 0.0), (4.45, 0.0), (4.36, 0.35), (4.2, 0.8), (3.98, 1.3), (3.66, 1.85), (3.2, 2.4), (2.65, 3.1), (2.25, 3.9),
         (2.02, 4.6), (1.95, 5.1), (2.1, 5.5), (2.35, 5.9), (2.3, 6.3), (0, 6.45)]
TCX = -0.1
GROOVES = {1, 5, 9, 12, 16, 19, 23, 27, 30}


def trunk_f(i, j, th, r, z):
    if r == 0:
        return Vector((TCX, 0, z))
    amp = 0.10 * max(0.0, 1 - z / 3.2) + 0.02
    lob = 1 + amp * (math.cos(7 * th + 0.5) * 0.6 + math.cos(4 * th + 1.3) * 0.4)
    if j in GROOVES and 0 < z < 5.2:
        lob *= 0.93
    k = lob * (1 + rng.uniform(-0.01, 0.01))
    twist = 0.05 * z
    x = r * k * math.cos(th + twist)
    if x > 0:
        x *= 1 - 0.07 * max(0.0, 1 - z / 2.2)  # concept's right root flare is narrower than the left
    return Vector((TCX + x, 0.95 * r * k * math.sin(th + twist), z))


bm = bmesh.new()
revolve(bm, TRUNK, 32, trunk_f, phase=0.1)
trunk = make_obj(f"{A}_trunk_01", bm, "trunk", "smooth", (TCX, 0, 0), [M_TRUNK, M_TUNNEL])
T_BVH = bvh_of(trunk)


def front_y(x, z):
    hit = T_BVH.ray_cast(Vector((x, -20, z)), Vector((0, 1, 0)))
    return hit[0].y


# tunnel: three stepped arch cuts, following the trunk surface, then a deep dark tunnel
TUN_CX = -0.19


def arch(hw, zs, zt, z0=0.06, n=14):
    pts = [(TUN_CX - hw, z0), (TUN_CX - hw, zs)]
    for k in range(1, n):
        a = math.pi - math.pi * k / n
        pts.append((TUN_CX + hw * math.cos(a), zs + (zt - zs) * math.sin(a)))
    pts += [(TUN_CX + hw, zs), (TUN_CX + hw, z0)]
    return pts


def in_arch(p, hw, zs, zt, z0=0.06, m=0.015):
    dx = abs(p.x - TUN_CX)
    if p.z < z0 - m or dx > hw + m:
        return False
    return p.z <= zs or (dx / (hw + m)) ** 2 + ((p.z - zs) / (zt - zs + m)) ** 2 <= 1


CUTS = [(1.67, 1.45, 2.66, 0.22), (1.42, 1.38, 2.46, 0.5), (1.14, 1.3, 2.24, None)]
tun_back = front_y(TUN_CX, 1.2) + 2.6
for k, (hw, zs, zt, d) in enumerate(CUTS):
    bmc = bmesh.new()
    yb = (lambda x, z, d=d: front_y(x, z) + d) if d else (lambda x, z: tun_back)
    prism(bmc, arch(hw, zs, zt), -8.0, yb)
    bmc.transform(trunk.matrix_world.inverted())
    boolean_diff(trunk, bmc, f"tunnel{k}")
hw, zs, zt, _ = CUTS[-1]
mw = trunk.matrix_world
for p in trunk.data.polygons:
    c = mw @ p.center
    if in_arch(c, hw, zs, zt) and c.y > front_y(c.x, min(c.z, 2.2)) + 0.53:
        p.material_index = 1

# ---------- side mushrooms ----------
# left small: cap top z 4.89, rim underside 3.45, x centre -3.62, r 1.36
SIDE_GILLS = [(0.89, -0.1, 0.2), (0.62, -0.3, 1.0), (0.3, -0.5, 0.6)]
xf_l = build_cap(f"{A}_cap_02", (-3.45, -0.7, 3.78), 1.36, 1.25, 1.18, SIDE_PROFILE, 16, -9, -6, 0.1, 1.7)
build_gills(f"{A}_gills_02", xf_l, 1.36, 1.25, 1.18, SIDE_GILLS, -0.02, 9, 1.7, 0.07)
# right medium: top z ~5.9 (under main rim), widest z 4.5, x centre 3.40, r 2.0
xf_r = build_cap(f"{A}_cap_03", (3.42, -0.5, 4.35), 2.06, 1.88, 1.55, SIDE_PROFILE, 16, 8, -5, -0.15, 2.9)
build_gills(f"{A}_gills_03", xf_r, 2.06, 1.88, 1.55, SIDE_GILLS, -0.02, 11, 2.9, 0.06)

for name, pts, radii in (
        (f"{A}_stem_01", [xf_l(0, 0, -0.1), (-3.25, -0.85, 2.85), (-2.65, -0.9, 2.05), (-2.0, -0.8, 1.5)], [0.33, 0.36, 0.42, 0.55]),
        (f"{A}_stem_02", [xf_r(0, 0, -0.1), (2.95, -0.55, 3.5), (2.45, -0.45, 2.85), (1.9, -0.35, 2.35)], [0.7, 0.74, 0.8, 0.92])):
    bm = bmesh.new()
    tube(bm, pts, radii, nseg=12, steps=3)
    make_obj(name, bm, "stems", "smooth", pts[-1], [M_TRUNK])

# ---------- spots: raised pads projected onto the cap surface ----------
spot_n = [0]


def spot(cap_name, origin, direction, rx, ry, thick, nseg=14):
    cap = bpy.data.objects[cap_name]
    bvh = bvh_of(cap)
    hit, n, _, _ = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
    assert hit, f"spot miss on {cap_name}"
    t1 = Vector((0, 0, 1)).cross(n)
    t1 = t1.normalized() if t1.length > 1e-4 else Vector((1, 0, 0))
    t2 = n.cross(t1)
    fracs = [(0.0, 1.0), (0.45, 0.93), (0.78, 0.7), (0.93, 0.38), (1.0, 0.06)]
    bm = bmesh.new()
    rings = []
    for fr, hh in fracs:
        cnt = 1 if fr == 0 else nseg
        ring = []
        for j in range(cnt):
            a = 2 * math.pi * j / nseg
            p = hit + (t1 * math.cos(a) * rx + t2 * math.sin(a) * ry) * fr * (1 + (rng.uniform(-0.04, 0.04) if fr else 0))
            h2 = bvh.ray_cast(p + n * 3, -n)
            s, sn = (h2[0], h2[1]) if h2[0] else (p, n)
            ring.append(bm.verts.new(s + sn * thick * hh))
        rings.append(ring)
    bot = []
    for j in range(nseg):
        v = rings[-1][j].co
        h2 = bvh.ray_cast(v + n * 3, -n)
        bot.append(bm.verts.new((h2[0] if h2[0] else v) - n * 0.06))
    rings.append(bot)
    rings.append([bm.verts.new(hit - n * 0.08)])
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1:
            for j in range(nseg):
                bm.faces.new((a[0], b[j], b[(j + 1) % nseg]))
        elif len(b) == 1:
            for j in range(nseg):
                bm.faces.new((a[j], a[(j + 1) % nseg], b[0]))
        else:
            for j in range(nseg):
                bm.faces.new((a[j], a[(j + 1) % nseg], b[(j + 1) % nseg], b[j]))
    spot_n[0] += 1
    make_obj(f"{A}_spot_{spot_n[0]:02d}", bm, "spots", "smooth", hit, [M_SPOT])


C1, C2, C3 = f"{A}_cap_01", f"{A}_cap_02", f"{A}_cap_03"
spot(C1, (1.08, -20, 8.88), (0, 1, 0), 1.65, 1.5, 0.16, 16)    # big front spot
spot(C1, (-3.37, -20, 7.59), (0, 1, 0), 0.85, 0.78, 0.12)       # left front spot
spot(C1, (-1.6, 20, 8.6), (0, -1, 0), 1.2, 1.05, 0.13)           # back spots
spot(C1, (3.0, 20, 7.6), (0, -1, 0), 0.95, 0.85, 0.12)
spot(C1, (-0.5, 1.8, 20), (0, 0, -1), 0.8, 0.7, 0.11, 12)        # crown
spot(C1, (4.6, -1.5, 20), (0, 0, -1), 0.6, 0.55, 0.1, 10)        # right shoulder
spot(C3, (4.26, -20, 5.45), (0, 1, 0), 0.52, 0.42, 0.08, 10)
spot(C3, (3.0, 20, 5.3), (0, -1, 0), 0.45, 0.38, 0.07, 10)
spot(C2, (-3.93, -20, 4.58), (0, 1, 0), 0.43, 0.32, 0.07, 10)
spot(C2, (-3.4, 20, 4.4), (0, -1, 0), 0.35, 0.3, 0.06, 10)

# ---------- sign (hard faceted) ----------
SIGN_CX, SIGN_Z, LEAN = -0.31, 3.63, math.radians(10)
sign_y = front_y(SIGN_CX, SIGN_Z) - 0.02
SIGN_M = Matrix.Translation((SIGN_CX, sign_y, SIGN_Z)) @ Matrix.Rotation(-LEAN, 4, "X")


def sign_obj(name, build, style, mats):
    bm = bmesh.new()
    build(bm)
    bm.transform(SIGN_M)
    return make_obj(name, bm, "sign", style, SIGN_M.translation, mats)


def board_up(bm):
    w = 2.3
    out = [(-w / 2, 0.02), (w / 2, 0.02), (w / 2, 0.78)] + [(w / 2 * math.cos(a), 0.78 + 0.2 * math.sin(a))
                                                         for a in (math.pi * k / 6 for k in range(1, 6))] + [(-w / 2, 0.78)]
    prism(bm, out, -0.14, lambda x, z: 0.0)


def board_low(bm):
    prism(bm, [(-1.3, -1.0), (1.3, -1.0), (1.3, 0.0), (-1.3, 0.0)], -0.12, lambda x, z: 0.0)


sign_obj(f"{A}_signboard_01", board_up, "hard", [M_BOARD])
sign_obj(f"{A}_signboard_02", board_low, "hard", [M_BOARD])


def frame(bm):
    # lower frame: top and bottom rails, side posts; upper side posts with caps; dark corner plates
    box(bm, (0, -0.17, -0.06), (2.84, 0.1, 0.2))
    box(bm, (0, -0.17, -0.94), (2.84, 0.1, 0.2))
    for sx in (-1.32, 1.32):
        box(bm, (sx, -0.15, -0.5), (0.2, 0.1, 1.0))
    for sx in (-1.17, 1.17):
        box(bm, (sx, -0.17, 0.48), (0.18, 0.1, 0.92))
        frustum(bm, (sx, -0.17, 0.94), 0.22, 0.0, 0.12)
    n0 = len(bm.faces)
    for sx in (-1.32, 1.32):
        for sz in (-0.06, -0.94):
            box(bm, (sx, -0.235, sz), (0.16, 0.03, 0.16))
    mark(bm, n0, 1)


sign_obj(f"{A}_signframe_01", frame, "hard", [M_FRAME, M_METAL])


def icons(bm):
    # cream mushroom icon on the upper board
    capo = [(0.3 * math.cos(a) - 0.05, 0.42 + 0.22 * math.sin(a)) for a in (math.pi * k / 8 for k in range(9))]
    prism(bm, capo, -0.18, lambda x, z: -0.13)
    prism(bm, [(-0.14, 0.15), (0.04, 0.15), (0.0, 0.43), (-0.1, 0.43)], -0.17, lambda x, z: -0.13)
    # gold hourglass + 4 dashes on the lower board
    n0 = len(bm.faces)
    hx = -0.95
    prism(bm, [(hx - 0.14, -0.75), (hx + 0.14, -0.75), (hx, -0.47)], -0.16, lambda x, z: -0.11)
    prism(bm, [(hx, -0.53), (hx + 0.14, -0.25), (hx - 0.14, -0.25)], -0.16, lambda x, z: -0.11)
    for sz in (-0.27, -0.73):
        box(bm, (hx, -0.14, sz), (0.36, 0.05, 0.05))
    for k in range(4):
        box(bm, (-0.6 + 0.4 * k, -0.135, -0.5), (0.26, 0.04, 0.06))
    mark(bm, n0, 1)


sign_obj(f"{A}_signicon_01", icons, "hard", [M_ICON, M_GOLD])

# ---------- lanterns: hang from the lower rail ----------
for k, lx in enumerate((-1.21, 0.84)):
    hang = SIGN_M @ Vector((lx - SIGN_CX, -0.2, -1.04))
    hx, hy, hz = hang
    bm = bmesh.new()
    box(bm, (hx, hy, hz - 0.08), (0.04, 0.04, 0.16))                       # hook
    frustum(bm, (hx, hy, hz - 0.3), 0.46, 0.12, 0.14)                       # roof
    n0 = len(bm.faces)
    box(bm, (hx, hy, hz - 0.5), (0.3, 0.3, 0.4))                            # glass
    mark(bm, n0, 1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(bm, (hx + sx * 0.16, hy + sy * 0.16, hz - 0.5), (0.05, 0.05, 0.42))
    frustum(bm, (hx, hy, hz - 0.79), 0.26, 0.42, 0.1)                       # base
    frustum(bm, (hx, hy, hz - 0.86), 0.0, 0.2, 0.09)                        # finial, tucked into the base
    make_obj(f"{A}_lantern_{k + 1:02d}", bm, "lanterns", "hard", (hx, hy, hz), [M_METAL, M_GLOW])

# ---------- small ground mushrooms ----------
MINI_PROFILE = [(0, 1.0), (0.45, 0.9), (0.8, 0.6), (1.0, 0.18), (0.97, 0.0), (0.82, -0.05), (0, 0.05)]


def minishroom(idx, base, r, top, lean):
    bm = bmesh.new()
    capH = r * 0.85
    tilt = Matrix.Rotation(math.radians(lean), 3, "Y")
    cz = top - capH
    stem_top = Vector(base) + tilt @ Vector((0, 0, cz - base[2] + 0.05))

    def fc(i, j, th, rr, z):
        k = 1 + rng.uniform(-0.03, 0.03) if rr else 1
        return stem_top + tilt @ Vector((math.cos(th) * rr * r * k, math.sin(th) * rr * r * k, z * capH))
    revolve(bm, MINI_PROFILE, 12, fc, phase=idx)
    for f in bm.faces:
        f.material_index = 1 if f.calc_center_median().z < stem_top.z + 0.02 * r else 0
    n0 = len(bm.faces)
    sr = r * 0.38
    sp = [(0, -0.05), (sr * 1.15, -0.05), (sr, 0.3), (sr * 0.85, 0.75), (sr * 0.8, 1.0), (0, 1.0)]
    L = (stem_top - Vector(base)).length

    def fs(i, j, th, rr, z):
        return Vector(base) + tilt @ Vector((math.cos(th) * rr, math.sin(th) * rr, z * L))
    revolve(bm, sp, 8, fs)
    # two tiny raised spots
    for a in (0.6 + idx, 2.8 + idx):
        c = stem_top + tilt @ Vector((math.cos(a) * r * 0.5, math.sin(a) * r * 0.5 - 0.15 * r, capH * 0.82))
        bmesh.ops.create_icosphere(bm, subdivisions=0, radius=r * 0.16,
                                   matrix=Matrix.Translation(c) @ Matrix.Diagonal((1, 1, 0.45, 1)))
    mark(bm, n0, 1)
    make_obj(f"{A}_minishroom_{idx:02d}", bm, "minishrooms", "smooth", base, [M_CAP, M_SPOT])


minishroom(1, (-2.65, -3.75, 0.0), 0.47, 1.06, -6)
minishroom(2, (-3.25, -3.45, 0.0), 0.3, 0.66, 8)
minishroom(3, (2.75, -3.6, 0.0), 0.34, 0.83, 5)

# ---------- rocks (round low-poly hulls) ----------


def rock(idx, c, size):
    bm = bmesh.new()
    for _ in range(24):
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), abs(rng.gauss(0, 1)) * 0.9)).normalized()
        bm.verts.new(Vector(c) + Vector((d.x * size[0], d.y * size[1], d.z * size[2] - 0.08)) * rng.uniform(0.9, 1.05))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    make_obj(f"{A}_rock_{idx:02d}", bm, "rocks", "lowpoly", (c[0], c[1], 0.0), [M_ROCK])


rock(1, (-4.3, -2.0, 0), (0.55, 0.45, 0.9))
rock(2, (-2.1, -3.95, 0), (0.3, 0.25, 0.55))
rock(3, (2.05, -3.95, 0), (0.45, 0.38, 0.7))
rock(4, (1.5, 4.1, 0), (0.6, 0.45, 0.6))
rock(5, (-2.8, 3.5, 0), (0.4, 0.35, 0.45))

# ---------- leaf bushes: closed thin leaves ----------


def leaf(bm, base, d, L, w, face):
    """closed thin leaf along d whose blade faces `face` (outward), so clumps read from the front, not edge-on."""
    d = d.normalized()
    up = face - d * face.dot(d)
    up = up.normalized() if up.length > 1e-3 else d.orthogonal().normalized()
    up = Matrix.Rotation(rng.uniform(-0.5, 0.5), 3, d) @ up
    side = d.cross(up).normalized()
    t = 0.03
    P = lambda a, s, h: base + d * a * L + side * s * w + up * h  # noqa: E731
    droop = -0.12 * L
    ol = [P(0, 0, 0), P(0.3, -1, 0.02), P(0.68, -0.85, 0.02 + droop * 0.4), P(1.0, 0, droop),
          P(0.68, 0.85, 0.02 + droop * 0.4), P(0.3, 1, 0.02)]
    vs = [bm.verts.new(p) for p in ol]
    mt = [bm.verts.new(P(0.3, 0, 0.08 + t)), bm.verts.new(P(0.68, 0, 0.06 + t + droop * 0.4))]
    mb = [bm.verts.new(P(0.3, 0, 0.08 - t)), bm.verts.new(P(0.68, 0, 0.06 - t + droop * 0.4))]
    b, l1, l2, tip, r2, r1 = vs
    for m, s in ((mt, 1), (mb, -1)):
        fs = [(b, l1, m[0]), (b, m[0], r1), (l1, l2, m[1], m[0]), (r1, m[0], m[1], r2), (l2, tip, m[1]), (m[1], tip, r2)]
        for f in fs:
            bm.faces.new(f if s > 0 else f[::-1])


def bush(idx, c, radius, n, away):
    """rosette clump: leaf directions spread evenly (golden angle) over a hemisphere around the outward axis."""
    bm = bmesh.new()
    near, nrm, _, _ = T_BVH.find_nearest(Vector(c))
    c = near + nrm * radius * 0.15  # root the clump on the trunk, never floating
    c.z = max(c.z, 0.3)
    axis = (Vector(away).normalized() + Vector((0, 0, 0.8))).normalized()
    t1 = axis.orthogonal().normalized()
    t2 = axis.cross(t1)
    for k in range(n):
        phi = math.acos(1 - (k + 0.5) / n * 0.95)
        az = k * 2.39996 + rng.uniform(-0.2, 0.2)
        d = axis * math.cos(phi) + (t1 * math.cos(az) + t2 * math.sin(az)) * math.sin(phi)
        d.z = max(d.z, -0.05)
        base = Vector(c) + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * radius * 0.12
        L = radius * rng.uniform(0.75, 0.95)
        leaf(bm, base, d, L, L * 0.55, axis)
    make_obj(f"{A}_bush_{idx:02d}", bm, "bushes", "smooth", (c[0], c[1], max(c[2] - 0.2, 0)), [M_LEAF])


bush(1, (-3.95, -1.4, 1.55), 0.95, 17, (-1, -0.6, 0.1))
bush(2, (-3.05, -3.25, 0.3), 0.85, 14, (-0.5, -1, 0.0))
bush(3, (3.7, -1.25, 1.9), 0.8, 14, (1, -0.6, 0.1))
bush(4, (2.95, -3.1, 0.35), 0.95, 17, (0.5, -1, 0.0))
bush(5, (-2.0, 3.85, 0.3), 0.85, 12, (-0.3, 1, 0.0))
bush(6, (3.5, 2.85, 0.3), 0.75, 12, (0.8, 0.8, 0.0))

# ---------- UVs, save ----------
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
print("BUILD OK", len(meshes), "meshes", sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons), "tris")
