"""Build thunderpeak from an empty scene. Usage: blender -b --factory-startup --python build_thunderpeak.py"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

A = "thunderpeak"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, f"{A}.blend")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLL = {}


def coll(kind):
    if kind not in COLL:
        c = bpy.data.collections.new(f"{A}_{kind}")
        sc.collection.children.link(c)
        COLL[kind] = c
    return COLL[kind]


MATS = {}


def mat(name, rgb, emit=0.0):
    if name not in MATS:
        m = bpy.data.materials.new(f"{A}_{name}")
        m.diffuse_color = (*rgb, 1)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Roughness"].default_value = 0.8
        if emit:
            b.inputs["Emission Color"].default_value = (*rgb, 1)
            b.inputs["Emission Strength"].default_value = emit
        MATS[name] = m
    return MATS[name]


ROCK = ("rock", (0.36, 0.30, 0.70))
CLOUD = ("cloud", (0.93, 0.92, 0.97))
GLOW = ("glow", (1.0, 0.82, 0.12), 3.0)
WOOD = ("wood", (0.45, 0.25, 0.12))
WOOD_D = ("wood_dark", (0.30, 0.16, 0.08))
METAL = ("metal", (0.18, 0.13, 0.10))
DARK = ("tunnel_dark", (0.05, 0.03, 0.02))
GRASS = ("grass", (0.95, 0.78, 0.10))
ICON = ("icon_cream", (0.95, 0.88, 0.70))
LAMP = ("lamp_glow", (1.0, 0.75, 0.30), 4.0)

COUNT = {}


def nm(comp):
    COUNT[comp] = COUNT.get(comp, 0) + 1
    return f"{A}_{comp}_{COUNT[comp]:02d}"


def cleanup(bm, dissolve=0.0, merge=True):
    """merge=False for props assembled from separate closed parts: welding touching parts makes non-manifold verts."""
    if merge:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    if dissolve:
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(dissolve), verts=bm.verts, edges=bm.edges)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def make_obj(bm, comp, kind, mats, sharp=35, origin="base"):
    """bm in world coords (face material_index set by caller) -> object with origin at base centre
    (or the given point), parented to root."""
    name = nm(comp)
    if origin == "base":
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        org = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(v.co.z for v in bm.verts)))
    else:
        org = Vector(origin)
    bmesh.ops.translate(bm, vec=-org, verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(mat(*m))
    shade(me, sharp)
    ob = bpy.data.objects.new(name, me)
    ob.location = org
    coll(kind).objects.link(ob)
    ob.parent = root
    return ob


def shade(me, sharp):
    me.shade_smooth()
    if sharp:
        me.set_sharp_from_angle(angle=math.radians(sharp))


def hull_bm(pts, dissolve=6.0):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    r = bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=list(set(r["geom_interior"] + r["geom_unused"])), context="VERTS")
    cleanup(bm, dissolve)
    return bm


# ---------------------------------------------------------------- rock
MID = Vector((0.3, 0.9))  # plan centre of the mountain: chunk tops slope down away from it


def rock_block(cx, cy, z0, sx, sy, sz, seed, yaw=0.0, roll=0.0, tilt=0.0, lean=None, taper=0.85, n=None, top=0.8,
               slope=0.3):
    """Blocky hard-faceted chunk: one irregular footprint polygon shared by every ring (so side faces read as
    big planes), a chamfer ring under a smaller top that slopes outward, convex hull. By default the chunk leans
    in toward the mountain, so its outer face steps back like a terrace instead of standing as a vertical box."""
    rnd = random.Random(seed)
    out = (Vector((cx, cy)) - MID).normalized()
    lean = lean or tuple(-out * 0.18)
    n = n or 5 + seed % 3
    ph = rnd.uniform(0, 2 * math.pi)
    corners = []
    for k in range(n):
        a = ph + 2 * math.pi * k / n + rnd.uniform(-0.3, 0.3)
        c, s = math.cos(a), math.sin(a)
        sup = (abs(c) ** 4 + abs(s) ** 4) ** (-1 / 4)  # boxy footprint
        corners.append((c * sup * rnd.uniform(0.85, 1.05), s * sup * rnd.uniform(0.85, 1.05)))
    # flared foot tucks into the ground/neighbour; chamfer height and top size vary per chunk so no two read alike
    rings = [(0.0, 1.1), (0.45, 1.0), (rnd.uniform(0.72, 0.9), taper), (1.0, top * taper * rnd.uniform(0.8, 1.1))]
    pts = []
    for zf, rf in rings:
        for c, s in corners:
            j = rnd.uniform(0.94, 1.04)
            z = zf + rnd.uniform(-0.04, 0.04) * (0 < zf < 1)
            pts.append(Vector((0.5 * sx * rf * j * c + lean[0] * z * sz, 0.5 * sy * rf * j * s + lean[1] * z * sz, z * sz)))
    rot = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(roll, 3, "Y") @ Matrix.Rotation(tilt, 3, "X")
    pts = [rot @ p for p in pts]
    pts = [Vector((p.x + cx, p.y + cy, z0 + p.z - slope * (p.x * out.x + p.y * out.y) * max(0.0, p.z) / sz)) for p in pts]
    bm = hull_bm(pts)
    if rnd.random() < 0.75:  # one angled cut plane knocks off an upper corner
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0.5, 1.2))).normalized()
        proj = [v.co.dot(d) for v in bm.verts]
        t = min(proj) + (max(proj) - min(proj)) * rnd.uniform(0.82, 0.9)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=d * t, plane_no=d, clear_outer=True)
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
        cleanup(bm)
    return bm


def rock_peak(rings, apex, seed, n=6, phase=None, twist=0.25, jitter=(0.95, 1.08)):
    """rings: (z, cx, cy, rx, ry); apex Vector. Hard-faceted pyramid; rings share a slowly twisting phase so ridges run
    down the whole peak. phase=None puts a broad face (not a ridge) toward the front (-Y)."""
    rnd = random.Random(seed)
    pts = [Vector(apex)]
    ph = -math.pi / 2 - math.pi / n if phase is None else phase
    for z, cx, cy, rx, ry in rings:
        ph += rnd.uniform(-twist, twist)
        for k in range(n):
            a = ph + 2 * math.pi * k / n + rnd.uniform(-0.15, 0.15)
            r = rnd.uniform(*jitter)
            pts.append(Vector((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a), z + rnd.uniform(-0.12, 0.12) * (z > 0))))
    return hull_bm(pts)


ROCKS = []


def add_rock(bm, sharp=30):
    ob = make_obj(bm, "rock", "rock", [ROCK], sharp=sharp)
    ROCKS.append(ob)
    return ob


# primary: main peak, left peak
# 6- and 5-sided pyramids with few rings: big straight-sided planar facets from apex to base, same from every side
add_rock(rock_peak([(0.0, 1.5, 1.1, 4.0, 2.9), (3.2, 1.45, 0.95, 3.2, 2.3), (5.8, 1.4, 0.65, 2.0, 1.25)],
                   (1.5, 0.5, 7.7), seed=11, n=6, twist=0.12, jitter=(0.9, 1.08)), sharp=30)
add_rock(rock_peak([(0.0, -2.1, 1.3, 3.0, 2.5), (2.8, -2.1, 1.15, 2.6, 1.9), (4.9, -2.05, 1.0, 1.75, 1.15)],
                   (-1.95, 0.95, 6.3), seed=23, n=5, twist=0.2, jitter=(0.9, 1.08)), sharp=30)

# secondary chunks: (cx, cy, z0, sx, sy, sz, seed, kwargs)
CHUNKS = [
    # front shoulder slab under the bolt, top rising to the right
    (0.3, -1.1, 2.4, 4.7, 2.0, 2.6, 101, dict(roll=-0.17, tilt=0.12, taper=0.85, slope=0.1)),
    # lintel over the tunnel
    (0.1, -1.25, 1.9, 2.9, 2.6, 2.5, 102, dict(taper=0.9, tilt=0.12, slope=0.1)),
    # tunnel buttresses
    (-1.95, -1.35, -0.1, 2.0, 2.8, 3.4, 103, dict(yaw=0.15, taper=0.8, tilt=0.12)),
    (1.7, -1.35, -0.1, 1.8, 2.8, 2.9, 104, dict(yaw=-0.12, taper=0.85, tilt=0.12)),
    # left flank: four wide, flat-topped terraces stepping up and back toward the left peak (each sunk into the one below)
    (-3.6, -1.2, 0.5, 2.5, 2.8, 2.1, 106, dict(yaw=-0.1, roll=0.05, tilt=0.12)),
    (-3.3, -0.5, 1.9, 2.5, 3.0, 2.0, 105, dict(yaw=0.25, roll=0.08, tilt=0.12, taper=0.85)),
    (-2.7, -0.1, 3.0, 2.3, 2.6, 1.5, 113, dict(yaw=-0.2, tilt=0.12)),
    (-4.6, -0.3, -0.1, 2.0, 3.0, 1.8, 107, dict(yaw=0.1, taper=0.85, slope=0.35)),
    (-4.3, 0.3, 1.1, 1.8, 2.6, 1.6, 114, dict(yaw=-0.25, slope=0.35)),
    (-1.7, -0.6, 3.0, 2.2, 2.8, 1.6, 108, dict(yaw=0.3, tilt=0.15)),
    # right flank: three terraces up to the main peak's shoulder
    (2.5, -1.0, 0.5, 2.6, 3.0, 2.5, 109, dict(yaw=-0.15, tilt=0.12)),
    (3.5, -0.2, 2.3, 2.2, 3.0, 2.1, 110, dict(yaw=0.12, roll=-0.08, tilt=0.12, taper=0.85)),
    (4.45, 0.4, -0.1, 2.1, 3.3, 2.7, 111, dict(yaw=-0.2, taper=0.8, slope=0.45)),  # one big chunk, not a stacked pair
    (4.0, -1.4, -0.1, 2.4, 2.6, 1.5, 112, dict(yaw=0.18, tilt=0.1)),
    # back and sides: a low outer ring, then a middle tier set inward and sunk into the peaks
    (-3.8, 2.3, -0.1, 3.0, 2.4, 2.0, 120, dict(yaw=0.4, slope=0.4)),
    (-0.9, 3.3, -0.1, 2.6, 2.2, 1.9, 129, dict(yaw=0.6, lean=(0.1, -0.15), taper=0.75, slope=0.4)),
    (1.0, 3.6, -0.1, 1.8, 1.6, 1.2, 134, dict(yaw=-0.5, slope=0.4)),
    (2.6, 3.0, -0.1, 3.0, 2.4, 2.2, 122, dict(yaw=0.3, slope=0.4)),
    (4.75, 1.8, -0.1, 1.9, 3.0, 2.0, 123, dict(yaw=-0.3, slope=0.4)),
    (-4.9, 1.6, -0.1, 1.5, 2.6, 1.8, 124, dict(yaw=0.2, slope=0.4)),
    (1.6, 2.1, 1.6, 3.2, 2.2, 2.6, 125, dict(yaw=0.2, taper=0.8)),
    (-2.4, 2.1, 1.4, 2.8, 2.2, 2.4, 126, dict(yaw=-0.3, taper=0.8)),
    (0.0, 2.4, 1.0, 2.0, 1.8, 2.0, 127, dict(yaw=0.5)),
    (3.8, 1.5, 1.2, 2.0, 2.2, 2.2, 128, dict(yaw=-0.4)),
    # ledges stepping up the peaks' back and flanks: each stands ~0.5 m proud so its top reads as a step
    (3.1, 1.9, 2.9, 2.6, 2.2, 1.6, 140, dict(yaw=0.3)),
    (-3.1, 2.0, 2.5, 2.4, 2.2, 1.6, 141, dict(yaw=-0.2)),
    (1.2, 2.4, 4.0, 2.4, 2.0, 1.4, 142, dict(yaw=0.5)),
    (-1.9, 2.5, 3.5, 2.0, 1.8, 1.3, 143, dict(yaw=-0.4)),
    # upper back row and the flanks' mid-height ledges
    (2.1, 1.9, 5.0, 1.8, 1.6, 1.1, 144, dict(yaw=-0.3)),
    (-2.4, 2.0, 4.5, 1.5, 1.4, 1.0, 145, dict(yaw=0.35)),
    (3.0, 0.9, 4.3, 1.6, 2.0, 1.2, 146, dict(yaw=0.2)),
    (-2.75, 0.8, 4.0, 1.3, 1.8, 1.1, 147, dict(yaw=-0.25)),
    # small boulders at the foot
    (-3.0, -2.3, -0.15, 2.4, 2.0, 1.35, 130, dict(yaw=0.1, tilt=0.25)),
    (-1.95, -2.85, -0.1, 1.1, 1.0, 0.7, 131, dict(yaw=0.3)),
    (2.15, -2.3, -0.15, 1.5, 1.7, 1.2, 132, dict(yaw=-0.2, tilt=0.15)),
    (2.8, -2.75, -0.1, 1.2, 1.2, 0.55, 133, dict(yaw=0.4)),
]
for cx, cy, z0, sx, sy, sz, seed, kw in CHUNKS:
    add_rock(rock_block(cx, cy, z0, sx, sy, sz, seed, **kw))
FOOT = ROCKS[-4:]  # small boulders in front of the portal: excluded when seating the frame

bpy.context.view_layer.update()


# ---------------------------------------------------------------- helpers for surface-following parts
def world_bm(obs):
    bm = bmesh.new()
    for ob in obs:
        tmp = bmesh.new()
        tmp.from_mesh(ob.data)
        tmp.transform(ob.matrix_world)
        me = bpy.data.meshes.new("_t")
        tmp.to_mesh(me)
        tmp.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    return bm


def bvh_of(obs):
    bm = world_bm(obs)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def eval_mesh(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(ob.evaluated_get(dg))


def hit_front(bvh, x, z, d=Vector((0, 1, 0))):
    loc, nrm, _, _ = bvh.ray_cast(Vector((x, 0, z)) - d * 30, d)
    assert loc is not None, f"ray miss at {x:.2f},{z:.2f}"
    return loc, nrm


def offset_path(pts, hw, closed=False, miter_max=2.6):
    """2D polyline (x, z) -> per-vertex (left, right) points at +-hw, mitred corners."""
    out = []
    n = len(pts)
    for i in range(n):
        p = Vector(pts[i])
        dirs = []
        if i > 0 or closed:
            dirs.append((p - Vector(pts[i - 1])).normalized())
        if i < n - 1 or closed:
            dirs.append((Vector(pts[(i + 1) % n]) - p).normalized())
        t = sum(dirs, Vector((0, 0))).normalized()
        nl = Vector((-t.y, t.x))  # left normal
        m = min(miter_max, 1 / max(0.2, abs(nl.dot(Vector((-dirs[0].y, dirs[0].x))))))
        out.append((p + nl * hw * m, p - nl * hw * m))
    return out


def ridge_strip(samples, h, edge, d, inset=0.15):
    """Raised stroke: near-vertical sides up to +edge, then a low roof to a centre ridge at +h. The base crease and
    the top edges give the dark/bright outline that lets a stroke read in plain clay."""
    rings = []
    for pl, pr, n in samples:
        mid = (pl + pr) / 2
        rings.append((pl.lerp(mid, inset) + n * edge, mid + n * h, pr.lerp(mid, inset) + n * edge, pr - n * d, pl - n * d))
    return loft(rings)


def loft(rings):
    """Closed solid through equal-size cross-sections, capped at both ends."""
    bm = bmesh.new()
    rings = [[bm.verts.new(v) for v in r] for r in rings]
    m = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(m):
            bm.faces.new((a[k], a[(k + 1) % m], b[(k + 1) % m], b[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    cleanup(bm)
    return bm


def densify(pairs, step):
    """Mitred (left, right) vertex pairs -> pairs every ~step along the path (offset lines stay straight)."""
    out = [pairs[0]]
    for (l0, r0), (l1, r1) in zip(pairs, pairs[1:]):
        k = max(1, round(((l0 + r0) / 2 - (l1 + r1) / 2).length / step))
        out += [(l0.lerp(l1, i / k), r0.lerp(r1, i / k)) for i in range(1, k + 1)]
    return out


def to3(v2, y):
    return Vector((v2.x, y, v2.y))


# ---------------------------------------------------------------- tunnel: arched opening, recess liner, rock cut
# opening: slightly flaring jambs rising into a round arch that tops out just under the sign's lower beam;
# the bolt's two legs form the hexagonal glowing frame around it
ARCH = [Vector(p) for p in [(-0.88, 0.0), (-0.98, 0.8), (-1.03, 1.55)]]
ARCH += [Vector((1.03 * math.cos(a), 1.55 + 0.9 * math.sin(a) ** 0.5)) for a in (math.pi * (1 - k / 9) for k in range(1, 9))]
ARCH += [Vector(p) for p in [(1.03, 1.55), (1.0, 0.8), (0.92, 0.0)]]
# ARCH runs clockwise seen from the front, so offset_path's left side is outside
grow = lambda poly, d: [l for l, r in offset_path([tuple(p) for p in poly], d)]
body_bvh = bvh_of([r for r in ROCKS if r not in FOOT])
fys = [hit_front(body_bvh, p.x, max(p.y, 0.15))[0].y for p in grow(ARCH, 0.35)]
fys = [min(y, sum(fys) / len(fys) + 0.25) for y in fys]  # rock face around the opening; never sink a point far back

# liner: a closed cup sitting in the rock cut. The throat narrows, its ceiling drops and it bends left as it
# recedes, so from the front no back wall shows: the eye runs down a corridor into shadow.
DEPTH = 4.5
# (depth, scale x, scale z, shift x, shift z): the floor stays at ground level; the corridor narrows, its ceiling drops
# and it turns hard left right behind the mouth, so the eye meets a side wall turned away from the light
BEND = [(0.9, 0.92, 0.85, -0.5, 0.0), (2.2, 0.8, 0.65, -1.9, 0.0), (DEPTH, 0.7, 0.5, -3.0, 0.0)]
bend = lambda p, s: Vector((p.x * s[1] + s[3], p.y * s[2] + s[4]))
outer = grow(ARCH, 0.12)  # rim tucked just behind the rock cut (grown 0.08), so the rock edge itself frames the hole
outer[0].y = outer[-1].y = -0.12
yf = sum(fys) / len(fys) + 0.03
bm = bmesh.new()
O_f = [bm.verts.new(to3(p, y + 0.03)) for p, y in zip(outer, fys)]
A_f = [bm.verts.new(to3(p, y + 0.03)) for p, y in zip(ARCH, fys)]
A_rings = [A_f] + [[bm.verts.new(to3(bend(p, s), yf + s[0])) for p in ARCH] for s in BEND]
O_rings = [O_f] + [[bm.verts.new(to3(bend(p, s), yf + s[0] + 0.2)) for p in outer] for s in BEND]
for i in range(len(ARCH)):  # front rim
    j = (i + 1) % len(ARCH)
    bm.faces.new((O_f[i], O_f[j], A_f[j], A_f[i]))
for a, b in zip(A_rings, A_rings[1:]):
    for i in range(len(a)):
        j = (i + 1) % len(a)
        bm.faces.new((a[i], a[j], b[j], b[i]))
for a, b in zip(O_rings, O_rings[1:]):
    for i in range(len(a)):
        j = (i + 1) % len(a)
        bm.faces.new((a[j], a[i], b[i], b[j]))
A_b, O_b = A_rings[-1], O_rings[-1]
bm.faces.new(A_b)
bm.faces.new(O_b[::-1])
cleanup(bm, merge=False)
liner = make_obj(bm, "tunnel", "tunnel", [DARK], sharp=35)


def pinched(bm):
    return (any(not e.is_manifold or not e.is_contiguous for e in bm.edges) or any(not v.is_manifold for v in bm.verts)
            or any(f.calc_area() < 1e-7 for f in bm.faces))


def subtract(cutter_bm, rocks, tag):
    """Boolean-difference a closed cutter from every rock it touches (MANIFOLD); fail loudly if a cut does nothing.
    A pinched result (near-coincident cutter and rock features) is retried with the cutter nudged by a few mm."""
    cme = bpy.data.meshes.new(f"cutter_{tag}")
    cutter_bm.to_mesh(cme)
    cutter_bm.free()
    cutter = bpy.data.objects.new(f"cutter_{tag}", cme)
    sc.collection.objects.link(cutter)
    bpy.context.view_layer.update()
    cut_bvh = bvh_of([cutter])
    for r in rocks:
        if not bvh_of([r]).overlap(cut_bvh):
            continue
        nv = len(r.data.vertices)
        nudges = (Vector(), Vector((0.004, -0.003, 0.005)), Vector((-0.006, 0.004, -0.003)), Vector((0.003, 0.006, -0.007)),
                  Vector((0.011, -0.008, 0.009)))
        for nudge in nudges:
            cutter.location = nudge
            m = r.modifiers.new("cut", "BOOLEAN")
            m.operation, m.solver, m.object = "DIFFERENCE", "MANIFOLD", cutter
            bpy.context.view_layer.update()
            me = eval_mesh(r)
            r.modifiers.clear()
            bm = bmesh.new()
            bm.from_mesh(me)
            cleanup(bm, merge=False)  # welding or dissolving a MANIFOLD result can pinch it into non-manifold
            if not pinched(bm) or nudge is nudges[-1]:  # a still-pinched last try is caught by the delivery gate
                break
            print("RETRY", tag, r.name)
            bm.free()
            bpy.data.meshes.remove(me)
        bm.to_mesh(me)
        bm.free()
        old = r.data
        r.data = me
        bpy.data.meshes.remove(old)
        shade(me, 30)
        assert len(me.vertices) != nv, f"boolean {tag} did nothing on {r.name}"
        print("CUT", tag, r.name, nv, "->", len(me.vertices))
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(cme)
    bpy.context.view_layer.update()


# cut every rock the opening passes through; the liner hides the cut walls
cut_poly = grow(ARCH, 0.08)
cut_poly[0].y = cut_poly[-1].y = -0.6
subtract(loft([[to3(p, -10.0) for p in cut_poly], [to3(p, yf) for p in cut_poly]]
              + [[to3(bend(p, s), yf + s[0] + 0.05) for p in cut_poly] for s in BEND]), ROCKS, "tunnel")

# sign niche: the sign sits in a shallow recess cut into the lintel, so it stays inside the rock outline from the side
rock_bvh = bvh_of(ROCKS)
sign_hits = sorted(hit_front(rock_bvh, x, z)[0].y for x in (-1.1, -0.5, 0.0, 0.5, 1.1) for z in (2.6, 3.0, 3.4, 3.9))
ys = sign_hits[len(sign_hits) // 2] - 0.06  # sign front plane
niche = bmesh.new()
bmesh.ops.create_cube(niche, size=1.0)
bmesh.ops.scale(niche, vec=(2.62, ys + 10.1, 1.94), verts=niche.verts)
bmesh.ops.translate(niche, vec=(-0.01, (ys + 0.1 - 10.0) / 2, 3.39), verts=niche.verts)
subtract(niche, ROCKS, "sign")

# ---------------------------------------------------------------- lightning bolt: one chamfered groove carved from
# the summit down past the sign into the right jamb, plus the left jamb as the second leg; a glowing core sits in it
# legs measured on the concept: top beside the sign, outward kink at Z 1.75, back in to the ground
BOLT = [(1.6, 7.05), (0.70, 6.25), (2.0, 6.38), (-0.8, 4.45), (0.15, 4.38), (1.45, 3.55), (1.25, 2.75), (1.68, 1.75),
        (1.32, 0.05)]
LEG = [(-0.95, 3.0), (-1.1, 2.75), (-1.68, 1.75), (-1.3, 0.05)]
GROOVE_HW, LIP, DEPTH_G = 0.2, 0.24, 0.4  # groove floor half-width, chamfer per side at the surface, depth


def channel_cutter(samples, depth, lip, front=0.35):
    """V-groove cutter. Floor = the band pushed ~depth into the rock along the view axis; the walls open by `lip` per
    side at the surface, so they read as chamfers in clay. It is a height field over the band's XZ footprint, so it
    cannot self-intersect (a mitred strip cutter does at sharp turns, and MANIFOLD then returns pinched geometry)."""
    rings = []
    for pl, pr, n in samples:
        dy = min(0.8, depth / max(0.35, -n.y))
        side = pr - pl
        side.y = 0
        side = side.normalized() * lip * (1 + front / dy)
        f = Vector((0, front, 0))
        rings.append((pl - side - f, pr + side - f, pr + Vector((0, dy, 0)), pl + Vector((0, dy, 0))))
    return loft(rings)


def plane_samples(hw, seg, step=0.3, out_step=0.5):
    """Band samples on the plane that best fits the rock under the segment (least squares y = a x + b z + c over
    front raycasts across a wider band). A flat floor per straight run keeps the channel walls and core straight,
    where following every facet broke the stroke into shards."""
    fit = [rock_bvh.ray_cast(Vector((p.x, -30.0, p.y)), Vector((0, 1, 0)))[0]
           for l, r in densify(offset_path(seg, hw * 2), step) for p in (l, (l + r) / 2, r)]
    fit = [p for p in fit if p is not None]
    A = np.array([(p.x, p.z, 1.0) for p in fit])
    a, b, c = np.linalg.lstsq(A, np.array([p.y for p in fit]), rcond=None)[0]
    n = Vector((a, -1.0, b)).normalized()  # outward, toward the camera
    on = lambda p: Vector((p.x, a * p.x + b * p.y + c, p.y))
    out = []
    for l, r in densify(offset_path(seg, hw), out_step):
        # where the rock dips behind the plane, sink the band to the rock so the core never stands proud as a plank
        hit = rock_bvh.ray_cast(Vector(((l.x + r.x) / 2, -30.0, (l.y + r.y) / 2)), Vector((0, 1, 0)))[0]
        push = Vector((0, max(0.0, hit.y - on((l + r) / 2).y) if hit else 0.0, 0))
        out.append((on(l) + push, on(r) + push, n))
    return out


def join(bms):
    out = bmesh.new()
    for b in bms:
        me = bpy.data.meshes.new("_j")
        b.to_mesh(me)
        b.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    return out


rock_bvh = bvh_of([r for r in ROCKS if r not in FOOT])  # boulders in front must not pull the fit planes forward
# one straight channel per segment, run past the corners; the core is a roof ridge on the channel floor, its two
# slopes splitting light/dark in clay
for path in (BOLT, LEG):
    cores = []
    for k, (a, b) in enumerate(zip(path, path[1:])):
        a, b = Vector(a), Vector(b)
        u = (b - a).normalized() * GROOVE_HW
        seg = [tuple(a - u * (k > 0)), tuple(b + u * (k < len(path) - 2))]
        smp = plane_samples(GROOVE_HW, seg)  # rock_bvh predates the cuts, so the fit sees uncut rock
        subtract(channel_cutter(smp, DEPTH_G, LIP, front=1.0), ROCKS, f"bolt{k}")
        cores.append(ridge_strip(smp, -0.06, -0.26, 0.6, inset=0.0))
    make_obj(join(cores), "bolt", "bolt", [GLOW], sharp=35)
rock_bvh = bvh_of(ROCKS)


# ---------------------------------------------------------------- clouds
def px(x, y):
    return (x - 760) / 100, (900 - y) / 100


def cloud(key, lobes, cy, depth, box, tris, seed):
    """lobes: (px_x, px_y, px_r, dy). Metaballs -> mesh -> flat underside -> fit box (x0,x1,z0,z1) -> decimate."""
    mb = bpy.data.metaballs.new(f"mb{key}")
    mb.resolution = mb.render_resolution = 0.08
    mob = bpy.data.objects.new(f"mb{key}", mb)
    sc.collection.objects.link(mob)
    for lx, ly, lr, dy in lobes:
        x, z = px(lx, ly)
        e = mb.elements.new()
        e.co = (x, cy + dy * depth, z)
        e.radius = lr / 100 * 1.75  # lobes fuse into one mass with shallow creases, not a cluster of balls
    bpy.context.view_layer.update()
    me = eval_mesh(mob)
    bpy.data.objects.remove(mob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    zs = [v.co.z for v in bm.verts]
    zc = min(zs) + 0.15 * (max(zs) - min(zs))
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zc), plane_no=(0, 0, 1), clear_inner=True)
    bmesh.ops.holes_fill(bm, edges=bm.edges, sides=0)
    # fit to the measured box
    x0, x1, z0, z1 = box
    xs = [v.co.x for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    sx = (x1 - x0) / (max(xs) - min(xs))
    sz = (sx * (z1 - z0) / (max(zs) - min(zs))) ** 0.5  # halfway to the measured height: lobes stay near round
    ys = [v.co.y for v in bm.verts]
    ym = (min(ys) + max(ys)) / 2
    for v in bm.verts:
        v.co = Vector((x0 + (v.co.x - min(xs)) * sx, cy + (v.co.y - ym) * sx * 0.85 * depth, z0 + (v.co.z - min(zs)) * sz))
    print("CLOUD", key, "height", round((max(zs) - min(zs)) * sz, 2), "target", round(z1 - z0, 2))
    bmesh.ops.triangulate(bm, faces=bm.faces)
    tmp = bpy.data.meshes.new("tmp")
    bm.to_mesh(tmp)
    bm.free()
    tob = bpy.data.objects.new("tmpcloud", tmp)
    sc.collection.objects.link(tob)
    d = tob.modifiers.new("dec", "DECIMATE")
    d.ratio = tris / len(tmp.polygons)
    bpy.context.view_layer.update()
    me = eval_mesh(tob)
    bpy.data.objects.remove(tob)
    bpy.data.meshes.remove(tmp)
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    rnd = random.Random(seed)
    zmin = min(v.co.z for v in bm.verts)
    for v in bm.verts:  # jitter so the planes vary in size; keep the underside flat
        j = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.012
        if v.co.z - zmin < 1e-3:
            j.z = 0
        v.co += j
    cleanup(bm)
    assert islands(bm) == 1, f"cloud {key} fell apart"
    return make_obj(bm, "cloud", "cloud", [CLOUD], sharp=24)  # with ~20° facets few edges go sharp: soft puffs, not rock


def islands(bm):
    seen, n = set(), 0
    for v in bm.verts:
        if v in seen:
            continue
        n += 1
        stack = [v]
        seen.add(v)
        while stack:
            for e in stack.pop().link_edges:
                for w in e.verts:
                    if w not in seen:
                        seen.add(w)
                        stack.append(w)
    return n


CLOUD_SPECS = [
    # main cloud on the main summit
    # 4-5 big lobes each, plus one or two behind for depth
    ("A", [(745, 170, 42, 0.0), (820, 125, 58, 0.1), (915, 78, 68, -0.05), (1010, 110, 58, 0.1), (1075, 160, 42, 0.0),
           (880, 145, 55, 0.4), (990, 145, 50, -0.35)],
     0.5, 1.6, (px(685, 0)[0], px(1112, 0)[0], px(0, 215)[1], px(0, 30)[1]), 340, 7),
    # left cloud on the left peak
    ("B", [(445, 300, 38, 0.0), (480, 290, 36, 0.0), (515, 258, 50, -0.1), (590, 228, 60, 0.1), (655, 282, 38, 0.0),
           (560, 280, 48, 0.35)],
     0.95, 1.5, (px(400, 0)[0], px(685, 0)[0], px(0, 340)[1], px(0, 195)[1]), 260, 8),
    # small cloud on the right slope
    ("C", [(1000, 315, 36, 0.0), (1050, 298, 44, 0.1), (1105, 313, 38, -0.1)],
     -0.4, 1.2, (px(968, 0)[0], px(1145, 0)[0], px(0, 335)[1], px(0, 268)[1]), 160, 9),  # in front of the slope
]
for key, lobes, cy, depth, bx, tris, seed in CLOUD_SPECS:
    cloud(key, lobes, cy, depth, bx, tris, seed)


# ---------------------------------------------------------------- sign + lanterns
def append(dst, src, mi):
    for f in src.faces:
        f.material_index = mi
    me = bpy.data.meshes.new("_t")
    src.to_mesh(me)
    src.free()
    dst.from_mesh(me)
    bpy.data.meshes.remove(me)


def box(x0, x1, y0, y1, z0, z1, bev=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
    if bev:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=1, affect="EDGES", profile=0.5)
    return bm


def prism(poly, y0, y1, bev=0.0):
    """poly: (x, z) outline -> solid between y0 (front) and y1."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, y0, z)) for x, z in poly])
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, y1 - y0, 0), verts=[e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bev:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=1, affect="EDGES", profile=0.5)
    cleanup(bm)
    return bm


def stud(x, z, y, r, depth, seg=6, axis="Y"):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r * 0.75, depth=depth)
    if axis == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.radians(90), 3, "X"))
    bmesh.ops.translate(bm, vec=(x, y, z), verts=bm.verts)
    return bm


bm = bmesh.new()
W, Wd, M, IC = 0, 1, 2, 3
append(bm, box(-1.2, 1.18, ys, ys + 0.16, 2.5, 3.3, 0.03), Wd)  # lower board back plate
for b in ((-1.2, 1.18, 3.2, 3.3), (-1.2, 1.18, 2.5, 2.6), (-1.2, -1.09, 2.6, 3.2), (1.07, 1.18, 2.6, 3.2)):
    append(bm, box(b[0], b[1], ys - 0.06, ys + 0.04, b[2], b[3], 0.02), W)
append(bm, prism([(-1.12, 3.27), (1.12, 3.27), (1.12, 4.0), (0, 4.26), (-1.12, 4.0)], ys + 0.04, ys + 0.18, 0.03), Wd)
append(bm, prism([(-1.02, 3.3), (1.02, 3.3), (1.02, 3.93), (0, 4.14), (-1.02, 3.93)], ys - 0.02, ys + 0.1, 0.02), W)
cap = [(0.27 * math.cos(a), 3.6 + 0.21 * math.sin(a)) for a in (math.pi * k / 8 for k in range(8, -1, -1))]
append(bm, prism(cap[::-1], ys - 0.07, ys + 0.0), IC)  # mushroom cap
append(bm, prism([(-0.12, 3.38), (0.12, 3.38), (0.08, 3.62), (-0.08, 3.62)], ys - 0.06, ys + 0.0), IC)
append(bm, prism([(-0.88, 3.04), (-0.6, 3.04), (-0.715, 2.9), (-0.6, 2.76), (-0.88, 2.76), (-0.765, 2.9)][::-1], ys - 0.1, ys - 0.04), IC)
for z in (2.73, 3.04):
    append(bm, box(-0.92, -0.56, ys - 0.1, ys - 0.03, z, z + 0.04), IC)
for k in range(4):
    x = -0.42 + 0.3 * k
    append(bm, box(x, x + 0.17, ys - 0.09, ys - 0.04, 2.88, 2.93), IC)
for x, z in ((-1.145, 2.55), (1.125, 2.55), (-1.145, 3.25), (1.125, 3.25), (-0.92, 3.4), (0.92, 3.4), (-0.92, 3.85), (0.92, 3.85)):
    append(bm, stud(x, z, ys - 0.07, 0.045, 0.06), M)
cleanup(bm, merge=False)
make_obj(bm, "sign", "sign", [WOOD, WOOD_D, METAL, ICON], sharp=35, origin=(0, ys + 0.1, 2.5))


def lantern(x, ztop, y):
    """Hex lantern hanging from the sign's lower beam: hook rod, pyramid cap, banded glass body with corner posts."""
    bm = bmesh.new()
    append(bm, box(x - 0.025, x + 0.025, y - 0.025, y + 0.025, ztop - 0.16, ztop + 0.04), 1)  # hook rod into the beam
    for k in range(6):  # cage posts
        a = math.radians(60 * k)
        px_, py_ = x + 0.165 * math.cos(a), y + 0.165 * math.sin(a)
        append(bm, box(px_ - 0.022, px_ + 0.022, py_ - 0.022, py_ + 0.022, ztop - 0.82, ztop - 0.35), 1)
    for z0, z1, r0, r1, mi in ((ztop - 0.34, ztop - 0.15, 0.25, 0.06, 1), (ztop - 0.39, ztop - 0.33, 0.21, 0.21, 1),
                               (ztop - 0.8, ztop - 0.38, 0.16, 0.16, 0), (ztop - 0.86, ztop - 0.79, 0.21, 0.21, 1),
                               (ztop - 0.98, ztop - 0.85, 0.07, 0.19, 1)):
        c = bmesh.new()
        bmesh.ops.create_cone(c, cap_ends=True, segments=6, radius1=r0, radius2=r1, depth=z1 - z0)
        bmesh.ops.rotate(c, verts=c.verts, matrix=Matrix.Rotation(math.radians(30), 3, "Z"))
        bmesh.ops.translate(c, vec=(x, y, (z0 + z1) / 2), verts=c.verts)
        append(bm, c, mi)
    cleanup(bm, merge=False)
    return make_obj(bm, "lantern", "lantern", [LAMP, METAL], sharp=35, origin=(x, y, ztop))


for x in (-0.77, 0.70):
    lantern(x, 2.52, ys + 0.05)


# ---------------------------------------------------------------- grass tufts
def tuft(base, seed, n=4, h=0.85):
    rnd = random.Random(seed)
    bm = bmesh.new()
    for k in range(n):
        a = 2 * math.pi * k / n + rnd.uniform(-0.4, 0.4)
        out = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-out.y, out.x, 0))
        hh, lean, w = h * rnd.uniform(0.8, 1.1), rnd.uniform(0.35, 0.65), 0.46 * rnd.uniform(0.85, 1.15)
        b = bmesh.new()
        rings = []
        for i in range(3):
            t = i / 3
            c = base + out * 0.05 + Vector((0, 0, hh * t)) + out * hh * lean * t ** 1.6
            ww = w * (1 - 0.75 * t)
            rings.append([b.verts.new(c + side * ww / 2), b.verts.new(c - side * ww / 2), b.verts.new(c - out * 0.13 * (1 - t))])
        tip = b.verts.new(base + out * 0.05 + Vector((0, 0, hh)) + out * hh * lean * 1.15)
        for r0, r1 in zip(rings, rings[1:]):
            for i in range(3):
                b.faces.new((r0[i], r0[(i + 1) % 3], r1[(i + 1) % 3], r1[i]))
        for i in range(3):
            b.faces.new((rings[-1][i], rings[-1][(i + 1) % 3], tip))
        b.faces.new(rings[0][::-1])
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        append(bm, b, 0)
    return make_obj(bm, "grass", "grass", [GRASS], sharp=0, origin=base)


down = Vector((0, math.cos(math.radians(25)), -math.sin(math.radians(25))))
for k, (gx, gz) in enumerate([(-3.4, 4.55), (-1.25, 5.15), (-3.4, 2.7), (-2.55, 0.07), (3.0, 3.57), (4.0, 1.7), (2.05, -0.03)]):
    if gz < 0.2:  # ground tuft just in front of the rock
        base = Vector((gx, hit_front(rock_bvh, gx, 0.3)[0].y - 0.2, 0.0))
    else:
        base = hit_front(rock_bvh, gx, gz, down)[0] - Vector((0, 0, 0.04))
    tuft(base, 300 + k)
for k, (gx, gy) in enumerate([(3.2, 1.9), (-3.1, 2.0), (-3.8, 2.6)]):  # back ledges, found from above
    tuft(rock_bvh.ray_cast(Vector((gx, gy, 20.0)), Vector((0, 0, -1)))[0] - Vector((0, 0, 0.04)), 320 + k)

# ---------------------------------------------------------------- UVs
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

for o in meshes:  # delivery gate: every part watertight and manifold
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bad = sum(1 for e in bm.edges if not e.is_manifold or not e.is_contiguous)
    bad += sum(1 for v in bm.verts if not v.is_manifold) + sum(1 for f in bm.faces if len(f.verts) > 4)
    bad += sum(1 for f in bm.faces if f.calc_area() < 1e-7)
    bm.free()
    assert not bad, f"{o.name}: {bad} non-manifold/ngon elements"

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT, len(ROCKS))
