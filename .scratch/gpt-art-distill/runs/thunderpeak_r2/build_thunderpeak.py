"""Thunderpeak build: rebuilds the whole asset from an empty scene.

blender -b --factory-startup --python build_thunderpeak.py -- [stage]
stage 1 = primary blockout (peaks, base chunks, portal, clouds); stage 2 (default) = everything.
Front faces -Y, ground at z = 0, 1 unit = 1 m. Concept mapping: X = (px - 780) / 100, Z = (920 - py) / 100.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon

OUT = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = int(argv[0]) if argv else 2
A = "thunderpeak"
SHARP = math.radians(30)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------------------------------------------------------- materials
MATS = {}


def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = 0.8
    if emit:
        p.inputs["Emission Color"].default_value = (*rgb, 1)
        p.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m


mat("rock", (0.30, 0.24, 0.62))
mat("cloud", (0.96, 0.94, 1.0))
mat("glow", (1.00, 0.78, 0.08), 4.0)
mat("lamp", (1.00, 0.62, 0.15), 6.0)
mat("wood", (0.36, 0.18, 0.08))
mat("wood_dark", (0.22, 0.10, 0.04))
mat("metal", (0.16, 0.10, 0.07))
mat("tunnel_wall", (0.20, 0.09, 0.04))
mat("tunnel_dark", (0.025, 0.012, 0.008))
mat("grass", (0.95, 0.72, 0.08))
mat("cream", (0.96, 0.88, 0.70))

# ---------------------------------------------------------------- hierarchy
root = bpy.data.objects.new(f"{A}_root", None)
scene.collection.objects.link(root)
COLLS = {}


def coll(kind):
    if kind not in COLLS:
        c = bpy.data.collections.new(f"{A}_{kind}")
        scene.collection.children.link(c)
        COLLS[kind] = c
    return COLLS[kind]


def finish(bm, sharp=True, cards=False):
    """Topology cleanup + shading + box UVs, in place."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    bm.normal_update()  # triangulate projects by face normal; stale normals fill outside concave outlines
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    if not cards:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = not (sharp and len(e.link_faces) == 2 and e.calc_face_angle(0) > SHARP)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co[a] * 0.25, lp.vert.co[b] * 0.25)


def make_obj(name, bm, kind, mats, origin, sharp=True, cards=False):
    finish(bm, sharp, cards)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-Vector(origin))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(MATS[m])
    ob = bpy.data.objects.new(name, me)
    ob.location = origin
    coll(kind).objects.link(ob)
    ob.parent = root
    return ob


def hull_bm(pts, mat_index=0):
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    drop = list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(4), verts=bm.verts[:], edges=bm.edges[:])
    for f in bm.faces:
        f.material_index = mat_index
    return bm


# ---------------------------------------------------------------- rock generator
def rock_points(c, size, seed, taper=0.8, lean=(0, 0), tilt=(0, 0), yaw=0.0, cut=0.3, sink=0.0):
    """Chamfered-block point cloud: 4 jittered rings, tapered, leaned, tilted top. c = base centre (flat base on c.z)."""
    r = random.Random(seed)
    sx, sy, sz = size
    rings = [(-sink, 1.0, 0.0), (0.45, 1.0 + 0.04, 0.0), (0.84, taper, 0.0), (1.0, taper * 0.82, 0.25)]
    pts = []
    for zf, sc, extra_cut in rings:
        cuts = [cut * r.uniform(0.4, 1.6) for _ in range(4)]  # uneven chamfers per corner
        base = []
        for k, (sx_, sy_) in enumerate(((1, 1), (1, -1), (-1, -1), (-1, 1))):
            ck = cuts[k]
            base += [(sx_ * (1 - ck), sy_), (sx_, sy_ * (1 - ck))] if sx_ * sy_ > 0 else [(sx_, sy_ * (1 - ck)), (sx_ * (1 - ck), sy_)]
        for ux, uy in base:
            if r.random() < 0.1:
                continue
            ux2 = ux * (1 - extra_cut * (abs(uy) > 0.99))
            uy2 = uy * (1 - extra_cut * (abs(ux) > 0.99))
            x = ux2 * sx / 2 * sc * (1 + r.uniform(-0.16, 0.16))
            y = uy2 * sy / 2 * sc * (1 + r.uniform(-0.16, 0.16))
            z = zf * sz + (r.uniform(-0.07, 0.07) * sz if 0 < zf < 1 else 0)
            if zf >= 0.84:
                z += tilt[0] * x + tilt[1] * y + r.uniform(-0.04, 0.04) * sz
            k = max(zf, 0)
            x += lean[0] * k
            y += lean[1] * k
            pts.append((x, y, z))
    cy, sy_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [Vector((c[0] + x * cy - y * sy_, c[1] + x * sy_ + y * cy, c[2] + z)) for x, y, z in pts]


def peak_points(c, rings, tips, seed):
    """rings: (z, half_x, half_y, n, dx); tips: list of (x, y, z) offsets."""
    r = random.Random(seed)
    pts = []
    for z, hx, hy, n, dx in rings:
        a0 = r.uniform(0, math.tau)
        for i in range(n):
            a = a0 + math.tau * i / n + r.uniform(-0.25, 0.25)
            k = 1 + r.uniform(-0.2, 0.1)  # strong radial jitter -> large facets meeting at crisp angles
            pts.append(Vector((c[0] + dx + math.cos(a) * hx * k, c[1] + math.sin(a) * hy * k, z + r.uniform(-0.15, 0.15) if z > 0 else 0.0)))
    pts += [Vector((c[0] + t[0], c[1] + t[1], t[2])) for t in tips]
    return pts


ROCKS = []  # objects used as projection targets


def rock(name, c, size, seed, kind="rocks", **kw):
    ob = make_obj(name, hull_bm(rock_points(c, size, seed, **kw)), kind, ["rock"], c)
    ROCKS.append(ob)
    return ob


# ---------------------------------------------------------------- primary: peaks
# measured: main peak X -1.0..3.0 at Z 6.5, right flank X 3.7 at Z 4.6; left peak X -3.35..-1.4 at Z 6.0, -4.0..-0.8 at Z 4.6
pk1 = peak_points((1.1, 2.1, 0), [(0.0, 3.9, 2.9, 7, 0.0), (2.4, 3.2, 2.3, 7, 0.1), (4.6, 2.6, 1.9, 6, 0.1), (6.4, 1.9, 1.45, 6, 0.2), (7.4, 1.15, 0.95, 5, 0.15)],
                   [(-0.15, -0.55, 8.0), (0.3, -0.35, 7.95), (0.0, -0.1, 7.9)], 11)
ROCKS.append(make_obj(f"{A}_peak_01", hull_bm(pk1), "rocks", ["rock"], (1.1, 2.1, 0)))
pk2 = peak_points((-2.4, 1.3, 0), [(0.0, 2.6, 2.0, 6, 0.0), (2.4, 2.2, 1.7, 6, -0.05), (4.6, 1.6, 1.3, 5, 0.0), (6.0, 0.95, 0.8, 5, 0.05)],
                   [(-0.1, -0.1, 6.65), (0.25, 0.15, 6.55)], 23)
ROCKS.append(make_obj(f"{A}_peak_02", hull_bm(pk2), "rocks", ["rock"], (-2.4, 1.3, 0)))

# ---------------------------------------------------------------- primary/secondary: rock chunks
# (centre x, y, base z), (size x, y, z), taper, lean(top offset m), tilt(top slope), yaw
CHUNKS = [
    ((-3.35, -1.15, 0.0), (2.5, 2.8, 1.6), 0.85, (0.05, 0.15), (0.08, 0.05), 4),     # front-left low block
    ((-4.2, -0.3, 0.0), (2.0, 3.0, 2.3), 0.62, (0.15, 0.15), (-0.2, 0.0), -6),     # far-left column
    ((-3.05, -0.2, 0.0), (1.8, 2.7, 4.6), 0.78, (0.15, 0.25), (0.12, 0.05), 8),    # mid-left tall ledge
    ((-3.2, -1.3, 0.0), (2.3, 2.6, 4.0), 0.7, (0.6, 0.35), (0.45, 0.1), -4),       # tunnel-left wedge, top slopes up to the tunnel
    ((-0.6, -1.0, 2.9), (4.2, 2.4, 2.2), 0.75, (0.25, 0.6), (0.25, 0.2), 2),       # front shoulder (carries the bolt)
    ((2.3, -0.7, 1.0), (2.7, 2.8, 4.6), 0.72, (-0.15, 0.4), (-0.15, 0.1), -5),     # right shoulder
    ((3.05, -1.25, 0.0), (2.9, 2.6, 3.5), 0.82, (0.1, 0.2), (-0.12, 0.0), 3),      # right of tunnel
    ((3.9, 0.0, 0.0), (1.3, 2.9, 4.1), 0.65, (-0.05, 0.3), (-0.15, 0.0), 6),       # right column
    ((4.7, 0.4, 0.0), (1.5, 2.9, 2.6), 0.6, (-0.15, 0.2), (-0.45, 0.0), -3),       # far-right step
    ((3.85, -1.6, 0.0), (2.4, 2.7, 1.65), 0.85, (0.0, 0.1), (0.1, 0.05), -8),      # front-right low
    ((3.1, 1.3, 1.0), (2.3, 3.0, 3.9), 0.65, (-0.4, 0.0), (-0.2, 0.0), 10),        # main peak right flank
    ((-4.4, 2.0, 0.0), (2.6, 3.0, 2.6), 0.8, (0.1, -0.1), (-0.1, 0.1), 15),        # back
    ((-2.6, 3.3, 0.0), (3.0, 2.6, 3.4), 0.75, (0.2, -0.2), (0.0, 0.15), -10),
    ((-0.4, 3.9, 0.0), (3.6, 2.6, 1.8), 0.8, (0.2, 0.3), (0.05, 0.25), 5),
    ((1.8, 4.0, 0.0), (3.2, 2.8, 2.8), 0.72, (-0.3, -0.5), (-0.15, 0.2), -14),
    ((3.8, 2.9, 0.0), (2.6, 3.0, 2.8), 0.78, (-0.2, -0.2), (-0.1, 0.1), 20),
    ((0.9, 3.0, 2.5), (3.0, 2.6, 3.0), 0.65, (0.0, -0.3), (0.0, 0.2), 0),          # upper back, main peak
    ((-3.5, 2.4, 2.0), (2.4, 2.4, 2.8), 0.65, (0.2, -0.2), (0.1, 0.1), 12),        # upper back, left peak
    ((5.0, 1.8, 0.0), (1.6, 2.6, 2.0), 0.8, (-0.1, 0.0), (-0.3, 0.0), -12),
    ((-4.5, 0.9, 0.0), (1.4, 2.8, 2.4), 0.75, (0.15, 0.1), (0.1, 0.0), 4),         # far-left behind
    ((1.5, 3.0, 4.2), (2.6, 2.2, 2.4), 0.6, (-0.1, -0.5), (0.0, 0.3), -8),         # high back shoulder on the main peak
]
for i, (c, s, tp, ln, tl, yw) in enumerate(CHUNKS, 1):
    rock(f"{A}_rock_{i:02d}", c, s, 100 + i, taper=tp, lean=ln, tilt=tl, yaw=yw)

# ---------------------------------------------------------------- tunnel portal: rock mass with a blind pocket
Y0, DEPTH_IN, DEPTH_OUT = -2.6, 1.6, 3.0
INNER = [(-1.12, 2.78), (-1.54, 1.95), (-1.20, 0.04), (0.84, 0.04), (1.12, 1.95), (0.71, 2.78)]
OUTER = [(-1.6, 3.4), (-2.2, 1.95), (-1.95, 0.0), (1.55, 0.0), (1.8, 1.95), (1.3, 3.4)]  # thin rock rim around the jambs


def portal():
    r = random.Random(7)
    bm = bmesh.new()
    fi = [bm.verts.new((x, Y0, z)) for x, z in INNER]
    bi = [bm.verts.new((x * 0.92 - 0.02, Y0 + DEPTH_IN, z * 0.95 if z > 0.1 else z)) for x, z in INNER]  # slight taper inward
    fo = [bm.verts.new((x, Y0 + r.uniform(0.0, 0.12), z)) for x, z in OUTER]
    bo = [bm.verts.new((x * 0.9, Y0 + DEPTH_OUT, z * 0.9 if z > 0 else z)) for x, z in OUTER]
    n = len(INNER)
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((bm.faces.new((fi[i], fi[j], fo[j], fo[i])), 0))      # front annulus
        faces.append((bm.faces.new((fi[j], fi[i], bi[i], bi[j])), 1))      # pocket walls (floor included)
        faces.append((bm.faces.new((fo[i], fo[j], bo[j], bo[i])), 0))      # outer walls
    faces.append((bm.faces.new(bi), 2))                                     # pocket back wall
    faces.append((bm.faces.new(bo[::-1]), 0))
    for f, m in faces:
        f.material_index = m
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    ob = make_obj(f"{A}_tunnel_01", bm, "tunnel", ["rock", "tunnel_wall", "tunnel_dark"], (-0.18, Y0, 0))
    ROCKS.append(ob)


portal()

# ---------------------------------------------------------------- clouds (each a cluster of faceted puffs)


def puff_points(c, rx, ry, rz, seed, n=34):
    """Fibonacci-sphere puff, jittered, with a flattened underside."""
    r = random.Random(seed)
    pts = []
    for i in range(n):
        u = 1 - 2 * (i + 0.5) / n
        v = i * 2.39996 + r.uniform(-0.3, 0.3)
        s = math.sqrt(1 - u * u)
        k = r.uniform(0.9, 1.06)
        z = max(u * rz * k, -rz * 0.5)
        pts.append(Vector((c[0] + s * math.cos(v) * rx * k, c[1] + s * math.sin(v) * ry * k, c[2] + z)))
    return pts


CLOUDS = [
    # main summit cloud (px 685-1110, py 23-215)
    [((1.2, 1.35, 8.1), (1.15, 0.95, 0.75)), ((0.15, 1.2, 7.5), (0.8, 0.75, 0.55)), ((-0.45, 1.5, 7.2), (0.55, 0.55, 0.4)),
     ((2.45, 1.3, 7.75), (0.8, 0.75, 0.6)), ((3.25, 1.5, 7.35), (0.55, 0.55, 0.42)), ((0.7, 1.0, 7.2), (0.7, 0.6, 0.42)),
     ((1.85, 0.95, 7.2), (0.65, 0.6, 0.4)), ((1.3, 2.3, 7.4), (0.9, 0.6, 0.5)), ((2.7, 1.05, 7.05), (0.6, 0.55, 0.4))],
    # left summit cloud (px 400-685, py 195-340)
    [((-2.35, 1.2, 6.75), (0.75, 0.6, 0.5)), ((-3.15, 1.3, 6.4), (0.6, 0.55, 0.42)), ((-1.6, 1.2, 6.3), (0.62, 0.55, 0.42)),
     ((-1.2, 1.45, 5.95), (0.38, 0.4, 0.3)), ((-3.7, 1.4, 5.95), (0.4, 0.4, 0.28)), ((-2.3, 1.9, 6.3), (0.7, 0.5, 0.4))],
    # small right cloud (px 968-1145, py 268-335), resting on the right flank
    [((2.9, 0.75, 6.2), (0.45, 0.4, 0.33)), ((2.35, 0.7, 5.98), (0.36, 0.32, 0.24)), ((3.5, 0.8, 5.98), (0.38, 0.32, 0.24))],
]
for ci, puffs in enumerate(CLOUDS, 1):
    bm = bmesh.new()
    for pi, (c, rr) in enumerate(puffs):
        part = hull_bm(puff_points(c, rr[0], rr[1], rr[2] * 1.35, 300 + ci * 20 + pi))
        tmp = bpy.data.meshes.new("tmp")
        part.to_mesh(tmp)
        part.free()
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    zs = [v.co.z for v in bm.verts]
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    make_obj(f"{A}_cloud_{ci:02d}", bm, "clouds", ["cloud"], ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)), sharp=False)

if STAGE < 2:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
    raise SystemExit

# ---------------------------------------------------------------- secondary: boulders at the tunnel mouth
BOULDERS = [
    ((1.9, -2.25, 0.0), (1.6, 1.5, 1.3), 0.78, (0.1, 0.1), (0.1, 0.05), 12),
    ((2.6, -2.6, 0.0), (1.3, 1.1, 0.7), 0.8, (0.05, 0.05), (-0.1, 0.0), -15),
    ((-1.95, -2.6, 0.0), (1.15, 1.0, 0.8), 0.78, (-0.05, 0.05), (-0.1, 0.0), 20),
]
for i, (c, s, tp, ln, tl, yw) in enumerate(BOULDERS, 1):
    rock(f"{A}_boulder_{i:02d}", c, s, 200 + i, taper=tp, lean=ln, tilt=tl, yaw=yw)

bpy.context.view_layer.update()

# projection target: every rock surface in world space
_tbm = bmesh.new()
for ob in ROCKS:
    tmp = ob.data.copy()
    tmp.transform(ob.matrix_world)
    _tbm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)
BVH = BVHTree.FromBMesh(_tbm)


def hit_front(x, z):
    loc, nor, _, _ = BVH.ray_cast(Vector((x, -30, z)), Vector((0, 1, 0)))
    return loc, nor


# ---------------------------------------------------------------- signature: tunnel jambs (chevron glow frame)
def prism(profile, y0, y1, mats=(0,)):
    """Extrude an XZ polygon (CCW seen from -Y) from y0 to y1."""
    bm = bmesh.new()
    f = [bm.verts.new((x, y0, z)) for x, z in profile]
    b = [bm.verts.new((x, y1, z)) for x, z in profile]
    n = len(profile)
    bm.faces.new(f)
    bm.faces.new(b[::-1])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[j], f[i], b[i], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


JAMB_L = [(-1.12, 2.82), (-1.54, 1.95), (-1.18, -0.02), (-1.58, -0.02), (-1.94, 1.95), (-1.52, 2.82)]
JAMB_R = [(0.71, 2.82), (1.12, 1.95), (0.84, -0.02), (1.24, -0.02), (1.54, 1.95), (1.10, 2.82)]
for i, prof in enumerate((JAMB_L, JAMB_R), 1):
    bm = prism(prof, Y0 - 0.1, Y0 + 0.25)
    # bevel the front rim so the glow band reads as a soft strip
    front = [e for e in bm.edges if all(abs(v.co.y - (Y0 - 0.1)) < 1e-4 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=front, offset=0.04, segments=1, affect="EDGES", profile=0.5)
    xs = [p[0] for p in prof]
    make_obj(f"{A}_jamb_{i:02d}", bm, "tunnel", ["glow"], ((min(xs) + max(xs)) / 2, Y0, 0))

# ---------------------------------------------------------------- signature: lightning bolt projected on the rock
BOLT_PX = [(885, 180), (855, 210), (836, 240), (815, 262), (802, 280), (890, 290), (870, 320), (838, 360), (805, 392),
           (750, 418), (697, 440), (660, 460), (700, 482), (760, 492), (813, 502), (850, 518), (868, 540), (862, 562), (880, 590),
           (905, 580), (911, 545), (890, 520), (850, 498), (810, 478), (771, 460), (800, 438), (840, 412), (870, 392), (895, 360),
           (925, 320), (955, 278), (958, 264), (940, 262), (882, 256), (905, 215), (925, 180)]  # top tucked under the summit cloud


def bolt():
    poly = [Vector(((px - 780) / 100, (920 - py) / 100)) for px, py in BOLT_PX]
    pts = []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        k = max(1, math.ceil((b - a).length / 0.3))
        pts += [a.lerp(b, j / k) for j in range(k)]
    # flat 2D sheet (x, z) with interior verts so the strip can follow facets across its width
    sheet = bmesh.new()
    sv = [sheet.verts.new((p.x, p.y, 0)) for p in pts]
    for t in tessellate_polygon([[v.co for v in sv]]):
        sheet.faces.new([sv[i] for i in t])
    bmesh.ops.subdivide_edges(sheet, edges=sheet.edges[:], cuts=2, use_grid_fill=True)
    sheet.normal_update()
    bmesh.ops.triangulate(sheet, faces=[f for f in sheet.faces if len(f.verts) > 3])
    sheet.verts.index_update()
    bm = bmesh.new()
    front, back = [], []
    for v in sheet.verts:
        loc, nor = hit_front(v.co.x, v.co.y)
        assert loc is not None, f"bolt misses rock at {v.co}"
        # frontmost hit in a 0.12 m neighbourhood: the strip rides over facet ridges instead of dipping under them
        ys = [loc.y] + [h.y for h in (hit_front(v.co.x + dx, v.co.y + dz)[0] for dx, dz in ((0.12, 0), (-0.12, 0), (0, 0.12), (0, -0.12))) if h is not None]
        front.append(bm.verts.new((loc.x, min(ys) - 0.06, loc.z)))
        back.append(bm.verts.new(loc + Vector((0, 0.22, 0))))
    for f in sheet.faces:
        ids = [v.index for v in f.verts]
        bm.faces.new([front[i] for i in ids])
        bm.faces.new([back[i] for i in ids[::-1]])
    for e in sheet.edges:
        if len(e.link_faces) == 1:
            i, j = e.verts[0].index, e.verts[1].index
            bm.faces.new((front[i], front[j], back[j], back[i]))
    sheet.free()
    zs = [v.co for v in bm.verts]
    lo = min(zs, key=lambda c: c.z)
    make_obj(f"{A}_bolt_01", bm, "bolt", ["glow"], (lo.x, lo.y, lo.z))


bolt()

# ---------------------------------------------------------------- tertiary: sign
SY0, SY1 = Y0 - 0.32, Y0 + 0.02


def board(name, profile, y0, y1, m, bevel=0.035):
    bm = prism(profile, y0, y1)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect="EDGES", profile=0.5)
    xs = [p[0] for p in profile]
    zs = [p[1] for p in profile]
    return make_obj(name, bm, "sign", [m], ((min(xs) + max(xs)) / 2, (y0 + y1) / 2, min(zs)))


board(f"{A}_sign_board_01", [(-1.28, 3.5), (0.93, 3.5), (0.93, 3.9), (-0.17, 4.07), (-1.28, 3.9)], SY0 + 0.04, SY1, "wood")
board(f"{A}_sign_board_02", [(-1.38, 2.74), (0.98, 2.74), (0.98, 3.46), (-1.38, 3.46)], SY0, SY1, "wood")
SANCHOR = Y0 + 0.9  # posts and beams run back into the portal/shoulder so the sign is fixed to the rock, not floating
board(f"{A}_sign_beam_01", [(-1.55, 3.42), (1.15, 3.42), (1.15, 3.56), (-1.55, 3.56)], SY0 - 0.06, SANCHOR, "wood_dark", 0.025)
board(f"{A}_sign_beam_02", [(-1.55, 2.66), (1.15, 2.66), (1.15, 2.8), (-1.55, 2.8)], SY0 - 0.06, SY1, "wood_dark", 0.025)
board(f"{A}_sign_post_01", [(-1.48, 2.6), (-1.34, 2.6), (-1.34, 4.0), (-1.48, 4.0)], SY0 - 0.04, SANCHOR, "wood_dark", 0.025)
board(f"{A}_sign_post_02", [(0.94, 2.6), (1.08, 2.6), (1.08, 4.0), (0.94, 4.0)], SY0 - 0.04, SANCHOR, "wood_dark", 0.025)

MUSH = [(-0.07, 0.0), (0.07, 0.0), (0.065, 0.14), (0.2, 0.14), (0.185, 0.22), (0.11, 0.29), (0.0, 0.31), (-0.11, 0.29), (-0.185, 0.22), (-0.2, 0.14), (-0.065, 0.14)]
board(f"{A}_sign_icon_01", [(x - 0.2, z + 3.55) for x, z in MUSH], SY0 - 0.03, SY0 + 0.06, "cream", 0.012)
HOUR = [(-1.1, 2.9), (-0.76, 2.9), (-0.88, 3.1), (-0.76, 3.3), (-1.1, 3.3), (-0.98, 3.1)]
board(f"{A}_sign_icon_02", HOUR, SY0 - 0.03, SY0 + 0.06, "glow", 0.012)
for i in range(5):
    x0 = -0.62 + i * 0.29
    board(f"{A}_sign_dash_{i + 1:02d}", [(x0, 3.08), (x0 + 0.16, 3.08), (x0 + 0.16, 3.13), (x0, 3.13)], SY0 - 0.02, SY0 + 0.05, "glow", 0.008)

# rivets: low octagonal studs on the beam ends
RIVETS = [(-1.41, 3.49), (1.01, 3.49), (-1.41, 2.73), (1.01, 2.73), (-1.41, 3.93), (1.01, 3.93), (-0.17, 3.98)]
for i, (rx, rz) in enumerate(RIVETS, 1):
    oct_ = [(rx + 0.055 * math.cos(a), rz + 0.055 * math.sin(a)) for a in (math.tau * k / 8 + 0.39 for k in range(8))]
    bm = prism(oct_, SY0 - 0.12, SY0 - 0.02)
    make_obj(f"{A}_sign_rivet_{i:02d}", bm, "sign", ["metal"], (rx, SY0 - 0.07, rz - 0.055))

# ---------------------------------------------------------------- tertiary: lanterns


def lathe(rings, n=6, y=0.0, x=0.0, phase=0.0):
    """rings: list of (z, radius) from top to bottom; closed with caps."""
    bm = bmesh.new()
    loops = []
    for z, rad in rings:
        if rad < 1e-6:
            loops.append([bm.verts.new((x, y, z))])
        else:
            loops.append([bm.verts.new((x + rad * math.cos(phase + math.tau * k / n), y + rad * math.sin(phase + math.tau * k / n), z)) for k in range(n)])
    for a, b in zip(loops, loops[1:]):
        if len(a) == 1:
            for k in range(n):
                bm.faces.new((a[0], b[(k + 1) % n], b[k]))
        elif len(b) == 1:
            for k in range(n):
                bm.faces.new((a[k], a[(k + 1) % n], b[0]))
        else:
            for k in range(n):
                bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if len(loops[0]) > 1:
        bm.faces.new(loops[0][::-1])
    if len(loops[-1]) > 1:
        bm.faces.new(loops[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def merge_into(dst, src, mi):
    for f in src.faces:
        f.material_index = mi
    tmp = bpy.data.meshes.new("tmp")
    src.to_mesh(tmp)
    src.free()
    dst.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


for i, lx in enumerate((-0.93, 0.5), 1):
    ly, top = Y0 - 0.17, 2.66
    bm = bmesh.new()
    # frame: hook ring, roof, base (metal); glass body (lamp glow)
    merge_into(bm, lathe([(top, 0.0), (top - 0.12, 0.03), (top - 0.14, 0.0)], 4, ly, lx), 0)
    merge_into(bm, lathe([(top - 0.12, 0.0), (top - 0.15, 0.05), (top - 0.26, 0.2), (top - 0.3, 0.2), (top - 0.3, 0.0)], 6, ly, lx, 0.52), 0)
    merge_into(bm, lathe([(top - 0.28, 0.14), (top - 0.66, 0.14)], 6, ly, lx, 0.52), 1)
    merge_into(bm, lathe([(top - 0.64, 0.0), (top - 0.64, 0.19), (top - 0.72, 0.17), (top - 0.78, 0.08), (top - 0.82, 0.0)], 6, ly, lx, 0.52), 0)
    for k in range(6):  # corner bars of the cage
        a = 0.52 + math.tau * k / 6
        merge_into(bm, lathe([(top - 0.27, 0.022), (top - 0.67, 0.022)], 4, ly + 0.15 * math.sin(a), lx + 0.15 * math.cos(a)), 0)
    make_obj(f"{A}_lantern_{i:02d}", bm, "lanterns", ["metal", "lamp"], (lx, ly, top))

# ---------------------------------------------------------------- tertiary: grass tufts on ledge tops
GRASS_PX = [(410, 450), (635, 385), (420, 630), (1040, 545), (1160, 730), (510, 890), (965, 900)]


def blade(bm, base, ang, h, w, bend, r):
    """Curved tapered single-sided blade card: 3 segments, pointed tip."""
    d = Vector((math.cos(ang), math.sin(ang), 0))
    side = Vector((-d.y, d.x, 0))
    verts = []
    for k, t in enumerate((0.0, 0.4, 0.75)):
        c = base + d * (bend * h * t * t) + Vector((0, 0, h * t))
        ww = w * (1 - t * 0.8)
        verts.append((bm.verts.new(c - side * ww / 2), bm.verts.new(c + side * ww / 2)))
    tip = bm.verts.new(base + d * bend * h + Vector((0, 0, h)))
    for a, b in zip(verts, verts[1:]):
        bm.faces.new((a[0], a[1], b[1], b[0]))
    bm.faces.new((verts[-1][0], verts[-1][1], tip))


for gi, (px, py) in enumerate(GRASS_PX, 1):
    x, z = (px - 780) / 100, (920 - py) / 100
    loc, _ = hit_front(x, z)
    top, _, _, _ = BVH.ray_cast(Vector((x, loc.y + 0.25, z + 1.2)), Vector((0, 0, -1)))
    base = top if top is not None and abs(top.z - z) < 1.3 else loc
    r = random.Random(500 + gi)
    bm = bmesh.new()
    nb = r.choice((4, 5))
    for k in range(nb):
        ang = -math.pi / 2 + (k - (nb - 1) / 2) * 0.55 + r.uniform(-0.15, 0.15)
        off = Vector((math.cos(ang) * 0.06 + r.uniform(-0.03, 0.03), math.sin(ang) * 0.04, -0.04))
        blade(bm, base + off + Vector((r.uniform(-0.12, 0.12), 0, 0)), ang, r.uniform(0.45, 0.7), 0.22, r.uniform(0.45, 0.7), r)
    make_obj(f"{A}_grass_{gi:02d}", bm, "grass", ["grass"], tuple(base), sharp=False, cards=True)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
print("BUILD OK", len([o for o in bpy.data.objects if o.type == "MESH"]), "meshes")
