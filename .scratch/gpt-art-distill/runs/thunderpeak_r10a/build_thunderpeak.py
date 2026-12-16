"""Thunderpeak build: rebuilds the whole asset from an empty scene.
blender -b --factory-startup --python build_thunderpeak.py
Front = -Y, ground z = 0, 1 unit = 1 m. Measurements: concept_notes.md.
"""
import math
import os
import random

import bmesh
import bpy
import mathutils
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

A = "thunderpeak"
OUT = os.path.dirname(os.path.abspath(__file__))
rad = math.radians

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll_ in (bpy.data.meshes, bpy.data.materials, bpy.data.metaballs, bpy.data.cameras, bpy.data.lights):
    for d in list(coll_):
        coll_.remove(d)
sc = bpy.context.scene


# ---------------------------------------------------------------- materials
def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*rgb, 1)
    return m


M = {
    "rock": mat("rock", (0.30, 0.24, 0.62)),
    "cloud": mat("cloud", (0.92, 0.90, 0.97)),
    "glow": mat("glow", (1.0, 0.78, 0.08), 4.0),
    "wood": mat("wood", (0.42, 0.22, 0.10)),
    "wood_dark": mat("wood_dark", (0.26, 0.13, 0.06)),
    "metal": mat("metal", (0.12, 0.10, 0.09)),
    "dark": mat("tunnel_dark", (0.03, 0.015, 0.01)),
    "icon": mat("icon_cream", (0.95, 0.86, 0.68)),
    "lamp": mat("lamp_glass", (1.0, 0.62, 0.15), 5.0),
    "grass": mat("grass", (0.85, 0.68, 0.08)),
}

# ---------------------------------------------------------------- collections / root
root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLL = {}


def coll(kind):
    if kind not in COLL:
        c = bpy.data.collections.new(f"{A}_{kind}")
        sc.collection.children.link(c)
        COLL[kind] = c
    return COLL[kind]


def tri_ngons(bm):
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng)


def finish_bm(bm):
    tri_ngons(bm)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return bm


def make_obj(name, bm, material, kind):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll(kind).objects.link(ob)
    me.materials.append(material)
    return ob


def temp_obj(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def hull_bm(pts, dissolve=6.0):
    """Convex hull -> planar dissolve (big facets) -> tris joined back into quads where planar."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    r = bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=list({g for g in r["geom_interior"] + r["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=rad(dissolve), verts=list(bm.verts), edges=list(bm.edges))
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.join_triangles(bm, faces=list(bm.faces), angle_face_threshold=rad(dissolve), angle_shape_threshold=rad(70))
    return finish_bm(bm)


# ---------------------------------------------------------------- rocks
ROCKS = []
CENTER = Vector((0.3, 0.8))


def rock(name, cx, cy, z0, z1, wx, wy, seed, tilt=None, lean=None, n=5, top=0.8, shoulder=0.78, ch=0.14, front_flat=False):
    """Chamfered faceted block. Rings share corner angles (broad side planes); each corner is split into two
    points with an uneven chamfer; a mid ring bulges or pinches so long vertical edges break into 2 facets;
    a smaller top ring gives the chamfered top lip. The top tilts down and away from the mountain centre
    (terrace tops face outward) and the block leans inward, so tiers step out toward the base."""
    rnd = random.Random(seed)
    out = Vector((cx, cy)) - CENTER
    out = out.normalized() if out.length > 0.3 else Vector((0, -1))
    tilt = tilt if tilt is not None else (-out.x * 0.36, -out.y * 0.36)
    lean = lean if lean is not None else (-out.x * 0.2, -out.y * 0.16)
    h = z1 - z0
    a0 = rnd.uniform(0, math.tau)
    corners = [(a0 + math.tau * (i + rnd.uniform(-0.18, 0.18)) / n, rnd.uniform(0.9, 1.08), ch * rnd.uniform(0.2, 1.7))
               for i in range(n)]
    mid = rnd.uniform(0.3, 0.5)
    pts = []
    for zf, s in ((0.0, 1.0), (mid, rnd.choice((0.93, 1.05))), (shoulder, 0.96), (1.0, top)):
        for a, r, c in corners:
            for aa in ((a - c, a + c) if c > 0.06 else (a,)):
                rr = r * s * (rnd.uniform(0.95, 1.02) if zf else 1.0)
                x = cx + math.cos(aa) * wx * rr + lean[0] * zf * h
                y = cy + math.sin(aa) * wy * rr + lean[1] * zf * h
                if front_flat:
                    y = max(y, cy - wy * 0.85 + lean[1] * zf * h)
                z = z0 + zf * h
                if zf:
                    z += (x - cx) * tilt[0] + (y - cy) * tilt[1] + rnd.uniform(-0.04, 0.04) * h
                pts.append(Vector((x, y, z)))
    ob = make_obj(f"{A}_rock_{name}", hull_bm(pts, 7.0), M["rock"], "rocks")
    ROCKS.append(ob)
    return ob


RIDGES = (0, 48, 92, 140, 180, 222, 268, 318)  # 8 ridge angles (deg, 270 = front); 0/180 carry the x extents


def peak(name, apex, levels, seed):
    """Faceted cone: every level ring uses the same 8 ridge angles, so ridges run unbroken from base to apex
    and the flanks are big planes meeting at ~45 deg creases (a dome made of rings at random angles read
    smooth). `levels` = (z, x_min, x_max, y_min, y_max) measured outlines; apex = ((x, y0), (x, y1), z) ridge."""
    rnd = random.Random(seed)
    k = [1.0 if a in (0, 180) else rnd.uniform(0.9, 1.04) for a in RIDGES]  # per-ridge irregularity, kept per level
    (ax, ay0), (_, ay1), az = apex
    pts = [Vector((ax, ay0, az)), Vector((ax, ay1, az))]
    for z, x0, x1, y0, y1 in levels:
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        for a, kk in zip(RIDGES, k):
            pts.append(Vector((cx + rx * kk * math.cos(rad(a)), cy + ry * kk * math.sin(rad(a)),
                               z + rnd.uniform(-0.1, 0.1))))
    ob = make_obj(f"{A}_peak_{name}", hull_bm(pts, 3.0), M["rock"], "rocks")
    ROCKS.append(ob)
    return ob


# Level outlines measured on the concept: the rock under the main cloud reaches z 8.5-8.9 from x 2.0 to 3.4 and
# z ~8 at x 0, so the summit is a broad wedge that flows into the cloud (a needle read as a stalk under a cap);
# the right side drops steeply. Back half kept shallow so the tier slabs stand out in the side/back views.
# Apex: a short front-back ridge, a point from the front and a broad top from the side.
peak("main_01", ((2.3, 0.2), (2.25, 1.2), 9.05), [
    (8.3, 0.2, 3.3, -0.2, 1.6),
    (7.2, -0.35, 3.45, -0.7, 1.9),
    (5.85, -1.09, 3.27, -1.37, 2.2),
    (4.5, -2.2, 4.2, -2.1, 2.6),
    (-0.2, -3.2, 5.0, -2.6, 3.3),
], 11)
peak("left_01", ((-2.5, 0.5), (-2.55, 1.4), 7.5), [
    (5.4, -4.0, -1.0, -0.5, 2.2),
    (4.0, -4.53, -0.64, -0.89, 2.5),
    (2.5, -5.0, -0.3, -1.2, 2.9),
    (-0.2, -5.5, 0.0, -1.7, 3.5),
], 12)


def slab(name, a0, a1, z0, z1, rx, ry, seed, nseg=3, inner=0.45, tilt=15.0, cx=0.0, cy=0.8):
    """Terrace slab: an arc of the tier ring (angles in degrees, 270 = front), wrapping the mountain.
    Outer face = a few big facets along the arc with uneven chamfers and a mid-height break; the top tilts
    down toward the outside; the inner half is buried in the peaks."""
    rnd = random.Random(seed)
    h = z1 - z0
    a0, a1 = rad(a0), rad(a1)
    if a1 < a0:
        a1 += math.tau
    angs = [a0 + (a1 - a0) * (i + (rnd.uniform(-0.18, 0.18) if 0 < i < nseg else 0)) / nseg for i in range(nseg + 1)]
    rise = math.tan(rad(tilt)) * min(rx, ry) * (1 - inner)
    mid, bulge = rnd.uniform(0.3, 0.5), rnd.choice((0.95, 1.04))
    pts = []
    for i, a in enumerate(angs):
        # inner corners stand proud (prows), ends tuck in: adjacent facets meet at >35 deg and read as hard creases
        r = (1.04 if 0 < i < nseg else 0.9) * rnd.uniform(0.97, 1.03)
        hk = 1.0 if 0 < i < nseg else 0.72  # ends slope down into the neighbour: humps, not boxes, from the side
        for zf, s in ((0.0, 1.0), (mid, bulge * 0.95), (0.82, 0.88), (1.0, 0.8)):  # walls lean in ~12 deg
            rr = r * s * (rnd.uniform(0.97, 1.02) if zf else 1.0)
            z = z0 + zf * h * hk + (rnd.uniform(-0.03, 0.03) * h if zf else 0.0)
            pts.append(Vector((cx + math.cos(a) * rx * rr, cy + math.sin(a) * ry * rr, z)))
    for a in (a0, (a0 + a1) / 2, a1):
        for z in (z0, z1 + rise):
            pts.append(Vector((cx + math.cos(a) * rx * inner, cy + math.sin(a) * ry * inner, z)))
    ob = make_obj(f"{A}_rock_{name}", hull_bm(pts, 6.0), M["rock"], "rocks")
    ROCKS.append(ob)
    return ob


def boulder(name, cx, cy, sx, sy, sz, seed):
    """Low block wider than tall, top tilted ~5-12 deg in its own direction, base sunk below ground,
    back half sunk into tier 1."""
    rnd = random.Random(seed + 1)
    tilt = (rnd.uniform(-0.2, 0.2), rnd.uniform(0.05, 0.2))
    return rock(name, cx, cy, -0.2, sz, sx, sy, seed, n=5, top=0.8, shoulder=0.72, ch=0.1, tilt=tilt)


# terrace tier 1 (ground ring); tops measured on the concept: front-left 1.9, front-right 1.7
# Tier radii and tops follow the concept outline, which steps in on a straight line from x +-6 at the ground
# to -4.3 / +4.45 at z 5 (concept_notes.md): big slabs low, smaller higher up.
# ry (depth) steps back ~0.8 m per tier so the side view reads as ledges, not a cone ringed by walls
T1 = dict(rx=6.1, ry=4.5)
slab("t1_01", 288, 335, -0.2, 1.6, seed=401, **T1)
slab("t1_02", 325, 20, -0.2, 1.7, seed=402, **T1)
slab("t1_03", 15, 75, -0.2, 1.5, seed=403, **T1)
slab("t1_04", 70, 165, -0.2, 1.4, seed=404, **T1)  # one long low ledge across the back (varied sizes)
slab("t1_06", 160, 212, -0.2, 1.8, seed=406, **T1)
slab("t1_07", 205, 250, -0.2, 1.9, seed=407, **T1)
# tier 2: front-right 4.1, front-left 3.4
T2 = dict(rx=5.5, ry=3.7)
slab("t2_01", 292, 345, 0.6, 4.1, seed=411, **T2)
slab("t2_02", 340, 50, 0.6, 3.4, seed=412, **T2)
slab("t2_03", 45, 135, 0.6, 2.7, seed=413, nseg=2, **T2)
slab("t2_04", 130, 192, 0.6, 3.5, seed=414, **T2)
slab("t2_05", 186, 245, 0.6, 3.4, seed=415, **T2)
# tier 3: left 5.2, right 5.2, back lower
T3 = dict(rx=4.6, ry=2.7)
slab("t3_01", 345, 70, 2.2, 5.2, seed=421, nseg=2, **T3)
slab("t3_02", 65, 140, 2.2, 5.0, seed=422, nseg=2, **T3)
slab("t3_03", 135, 215, 2.2, 5.2, seed=423, **T3)
slab("t3_04", 210, 252, 2.2, 4.9, seed=424, nseg=2, **T3)
# tier 4 on the back of each peak, so the back reads stepped like the front
slab("t4_01", 10, 170, 3.8, 6.0, 3.1, 2.3, seed=431, nseg=4, cx=1.3, cy=0.8)
slab("t4_02", 70, 210, 2.6, 4.6, 2.5, 2.0, seed=432, nseg=3, cx=-2.5, cy=0.9)
# front ledges the bolt crosses (left slab rising to the right) and the right upper ledge
rock("06", -0.5, -0.3, 3.7, 6.2, 2.35, 1.6, 106, tilt=(0.22, 0.3))
slab("11", 275, 355, 3.4, 6.2, 3.4, 2.6, seed=111, nseg=2, cx=1.3, cy=0.8)  # overlaps t3_01: no seam from the side
# ledge on the main peak's front, right of the bolt (concept: the face above the sign steps, it is not one plane)
rock("12", 2.75, -0.75, 5.2, 6.6, 1.0, 0.75, 112, n=5, tilt=(-0.1, 0.25))
# the block the tunnel is cut into (wide; both jambs are its faces)
portal = rock("portal_01", -0.45, -1.2, -0.2, 4.5, 2.7, 1.5, 120, tilt=(0.0, 0.1), lean=(0.0, 0.12), n=6, front_flat=True)
# mid-size accent chunks at tier steps (asymmetry, piece-scale mix)
rock("a01", -4.7, -1.4, 1.0, 2.8, 1.1, 0.9, 131, n=6)
rock("a03", -1.6, 3.6, 2.0, 3.6, 1.1, 0.8, 133, n=6)
rock("a04", 4.2, 2.3, 2.8, 4.4, 1.0, 0.9, 134, n=6)
# saddle bridging the two peaks at the back (~60% of the left peak's height), so they read as one massif
rock("saddle_01", -0.7, 2.6, 2.0, 5.3, 1.8, 1.2, 140, n=6, tilt=(0.0, -0.15))
# base blocks: few, flat-topped, sized ~1 : 0.6 : 0.35, sunk into tier 1 behind them
boulder("b01", -5.3, -2.0, 1.3, 0.95, 1.1, 301)
boulder("b02", 5.3, -1.7, 0.95, 0.75, 0.8, 302)
boulder("b03", -2.7, -3.0, 0.6, 0.5, 0.55, 107)
boulder("b04", 2.7, -3.2, 0.5, 0.45, 0.45, 114)
boulder("b05", -1.5, 4.7, 1.0, 0.7, 0.75, 303)
boulder("b06", 2.3, 4.8, 0.7, 0.55, 0.5, 304)
bpy.context.view_layer.update()


# ---------------------------------------------------------------- helpers: booleans, lofts, raycasts
def evaluated_swap(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = ob.name
    bpy.data.meshes.remove(old)


def drop_slivers(bm, min_size=0.6, min_thick=0.3):
    """Delete loose islands a cut left behind (floating slivers): small or paper-thin pieces."""
    seen = set()
    for f in bm.faces:
        if f in seen:
            continue
        isl, stack = {f}, [f]
        while stack:
            for e in stack.pop().edges:
                for g in e.link_faces:
                    if g not in isl:
                        isl.add(g)
                        stack.append(g)
        seen |= isl
        vs = {v for g in isl for v in g.verts}
        dims = sorted(max(v.co[i] for v in vs) - min(v.co[i] for v in vs) for i in range(3))
        if dims[2] < min_size or dims[0] < min_thick:
            bmesh.ops.delete(bm, geom=list(isl), context="FACES")


def clean(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=list(bm.edges))
    drop_slivers(bm)
    finish_bm(bm)
    bm.to_mesh(ob.data)
    bm.free()


def world_bvh(ob):
    mw = ob.matrix_world
    return BVHTree.FromPolygons([mw @ v.co for v in ob.data.vertices], [list(p.vertices) for p in ob.data.polygons])


def boolean(ob, cutter, op="DIFFERENCE"):
    bpy.context.view_layer.update()
    n0 = len(ob.data.vertices)
    m = ob.modifiers.new("bool", "BOOLEAN")
    m.object = cutter
    m.operation = op
    m.solver = "MANIFOLD"
    evaluated_swap(ob)
    assert len(ob.data.vertices) != n0, f"boolean with {cutter.name} did nothing on {ob.name}"
    clean(ob)


def cut_rocks(cutter):
    bpy.context.view_layer.update()
    cb = world_bvh(cutter)
    for r in ROCKS:
        if world_bvh(r).overlap(cb):
            boolean(r, cutter)


def loft(sections):
    """Closed solid through XZ profiles [(profile, y), ...] (same point count), capped at both ends."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for x, z in prof] for prof, y in sections]
    n = len(rings[0])
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    for f, b in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((f[i], f[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return bm


def prism(profile, y0, y1):
    return loft([(profile, y0), (profile, y1)])


def rock_bvh():
    vs, polys = [], []
    for r in ROCKS:
        mw = r.matrix_world
        off = len(vs)
        vs += [mw @ v.co for v in r.data.vertices]
        polys += [[off + i for i in p.vertices] for p in r.data.polygons]
    return BVHTree.FromPolygons(vs, polys)


BVH = rock_bvh()  # uncut rock surface


def hit_front(x, z):
    loc, nrm, _, _ = BVH.ray_cast(Vector((x, -40.0, z)), Vector((0, 1, 0)))
    if loc is None:  # just past the outline (strip ends inside a cloud): snap to the nearest rock
        loc, nrm, _, _ = BVH.find_nearest(Vector((x, 0.0, z)))
    return loc, (nrm + Vector((0, -1, 0))).normalized()


def strip(path, w_top, w_bot, off_top, off_bot, step=0.2, taper=(1.0, 1.0)):
    """Closed strip draped on the rock: path in XZ (front view); each edge vertex is projected onto the rock
    surface, the top edge pushed `off_top` and the bottom edge `off_bot` along the surface normal.
    Widths scale linearly from taper[0] at the start to taper[1] at the end."""
    samples = []
    segs = list(zip(path[:-1], path[1:]))
    dirs = [(Vector(b) - Vector(a)).normalized() for a, b in segs]
    for si, (a, b) in enumerate(segs):
        a, b = Vector(a), Vector(b)
        k = max(1, round((b - a).length / step))
        for t in range(k + (1 if si == len(segs) - 1 else 0)):
            p = a.lerp(b, t / k)
            if t == 0 and si > 0:  # mitred corner
                n0, n1 = Vector((-dirs[si - 1].y, dirs[si - 1].x)), Vector((-dirs[si].y, dirs[si].x))
                m = (n0 + n1).normalized()
                off = m * min(1.5, 1.0 / max(0.2, m.dot(n1)))
            else:
                off = Vector((-dirs[si].y, dirs[si].x))
            samples.append((p, off))
    bm = bmesh.new()
    rows = []
    for i, (p, off) in enumerate(samples):
        row = []
        k = taper[0] + (taper[1] - taper[0]) * i / (len(samples) - 1)
        for s in (1, -1):
            qt, qb = p + off * (k * w_top / 2) * s, p + off * (k * w_bot / 2) * s
            lt, nt = hit_front(qt.x, qt.y)
            lb, nb = hit_front(qb.x, qb.y)
            row.append((bm.verts.new(lt + nt * off_top), bm.verts.new(lb + nb * off_bot)))
        rows.append(row)
    for r0, r1 in zip(rows[:-1], rows[1:]):
        (l0t, l0b), (r0t, r0b) = r0
        (l1t, l1b), (r1t, r1b) = r1
        bm.faces.new((l0t, r0t, r1t, l1t))
        bm.faces.new((l0b, l1b, r1b, r0b))
        bm.faces.new((l0t, l1t, l1b, l0b))
        bm.faces.new((r0t, r0b, r1b, r1t))
    for (lt, lb), (rt, rb) in (rows[0], rows[-1]):
        bm.faces.new((lt, lb, rb, rt))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return bm


# ---------------------------------------------------------------- glowing channels: bolt + tunnel frame legs
# Each is a channel cut into the rock with bevelled walls; a glowing band fills its floor 0.1 below the rock
# surface (concept: inset glowing bolt). Paths are the measured concept centrelines (concept_notes.md).
BOLT = [(1.2, 8.0), (0.55, 7.4), (1.8, 7.22), (-1.05, 5.15), (1.42, 4.4), (1.2, 3.4)]
LEG_L = [(-1.33, 3.1), (-1.84, 2.2), (-1.45, 0.3), (-1.4, 0.0)]  # kinks outward, then back in (concept)
LEG_R = [(1.02, 3.1), (1.59, 2.2), (1.22, 0.3), (1.18, 0.0)]
CHANNELS = []


def outline(path, w, k0, k1):
    """2D outline corners (front view) of a zigzag stroke: mitred offsets of the centreline (sharp bolt
    corners), width scaled k0 -> k1 along the path."""
    p = [Vector(q) for q in path]
    n = len(p)
    left, right = [], []
    for i in range(n):
        hw = w / 2 * (k0 + (k1 - k0) * i / (n - 1))
        d0 = (p[i] - p[i - 1]).normalized() if i else (p[1] - p[0]).normalized()
        d1 = (p[i + 1] - p[i]).normalized() if i < n - 1 else d0
        n0, n1 = Vector((-d0.y, d0.x)), Vector((-d1.y, d1.x))
        m = (n0 + n1).normalized()
        off = m * hw / max(0.25, m.dot(n0))
        left.append(p[i] + off)
        right.append(p[i] - off)
    return left + right[::-1]


def densify(ring, ks):
    return [a.lerp(b, t / k) for a, b, k in zip(ring, ring[1:] + ring[:1], ks) for t in range(k)]


def draped(ring_top, ring_bot, off_top, off_bot, front=None, step=0.35):
    """Closed solid between two outlines with matching corners: the top face follows the rock surface at
    `off_top` along its normal (or sits `front` m in front of it along -Y), the bottom face at `off_bot`.
    A wider top outline gives chamfered walls. Edges are subdivided every `step` to follow the facets."""
    ks = [max(1, round((b - a).length / step)) for a, b in zip(ring_bot, ring_bot[1:] + ring_bot[:1])]
    rt, rb = densify(ring_top, ks), densify(ring_bot, ks)
    # 2D cap: triangulate the outline, then split interior edges until short, so the projected caps hug the
    # facets instead of cutting long chords through ridges
    b2 = bmesh.new()
    tag = b2.verts.layers.int.new("ring")
    ring_v = [b2.verts.new((q.x, q.y, 0.0)) for q in rb]
    for i, v in enumerate(ring_v):
        v[tag] = i + 1
    for a, b, c in mathutils.geometry.tessellate_polygon([[v.co.copy() for v in ring_v]]):
        b2.faces.new((ring_v[a], ring_v[b], ring_v[c]))
    for _ in range(6):
        long = [e for e in b2.edges if not e.is_boundary and e.calc_length() > 0.9]
        if not long:
            break
        res = bmesh.ops.subdivide_edges(b2, edges=long, cuts=1)
        for g in res["geom_inner"] + res["geom_split"]:
            if isinstance(g, bmesh.types.BMVert):
                g[tag] = 0  # new verts inherit the interpolated tag
        bmesh.ops.triangulate(b2, faces=[f for f in b2.faces if len(f.verts) > 3])
    ring_v = sorted((v for v in b2.verts if v[tag]), key=lambda v: v[tag])
    assert len(ring_v) == len(rb), "outline lost vertices while capping"
    on_ring = {v: v[tag] - 1 for v in ring_v}
    bm = bmesh.new()
    top, bot = {}, {}
    for v in b2.verts:
        qt = rt[on_ring[v]] if v in on_ring else v.co.xy
        lt, nt = hit_front(qt.x, qt.y)
        lb, nb = hit_front(v.co.x, v.co.y)
        top[v] = bm.verts.new(lt + Vector((0, -front, 0)) if front else lt + nt * off_top)
        bot[v] = bm.verts.new(lb + nb * off_bot)
    for f in b2.faces:
        bm.faces.new([top[v] for v in f.verts])
        bm.faces.new([bot[v] for v in reversed(f.verts)])
    n = len(ring_v)
    for i in range(n):
        a, b = ring_v[i], ring_v[(i + 1) % n]
        bm.faces.new((top[a], bot[a], bot[b], top[b]))
    b2.free()
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return bm


for name, path, w, (k0, k1), depth in (("bolt_01", BOLT, 0.45, (0.85, 1.15), 0.35),
                                       ("glowframe_01", LEG_L, 0.36, (0.95, 1.1), 0.35),
                                       ("glowframe_02", LEG_R, 0.36, (0.95, 1.1), 0.35)):
    # chamfered rim (0.3 wider each side at the surface) down to the floor; the fill sits 0.15 below the rock
    # surface, so the sloped walls above it hold light and shadow and the bolt reads as a carved, filled channel
    # (proud read as a plate; steep walls read as a crack)
    floor = outline(path, w + 0.1, k0, k1)
    CHANNELS.append(temp_obj(draped(outline(path, w + 0.6, k0, k1), floor, 0, -depth, front=0.3), f"cut_{name}"))
    band = outline(path, w, k0, k1)
    make_obj(f"{A}_{name}", finish_bm(draped(band, band, -0.15, -0.6)), M["glow"], "glow")

# ---------------------------------------------------------------- tunnel: flared mouth, deep narrowing bore, dark liner
# measured opening: x -1.09..0.86 at z 0.6, -1.22..0.95 at z 1.7, narrowing above; round arch springing at
# z 1.5 so its shoulders show below the sign board (top hidden behind the board)
HOLE = [(-1.05, -0.3), (0.85, -0.3), (0.97, 1.5)] + \
       [(-0.125 + 1.095 * math.cos(rad(a)), 1.5 + 1.35 * math.sin(rad(a))) for a in range(18, 163, 18)] + [(-1.22, 1.5)]


def shift(prof, dx):
    return [(x + dx, z) for x, z in prof]


def scale_prof(prof, kx, kz=1.0, cx=-0.1):
    return [(cx + (x - cx) * kx, z * kz if z > 0 else z) for x, z in prof]


def shrink(prof, d):
    return [(-0.1 + (x + 0.1) * (1 - d / 1.1), z * (1 - d / 3.0) if z > 0 else z + d + 0.15) for x, z in prof]


MOUTH = scale_prof(HOLE, 1.06, 1.03)
FACE_Y = min((portal.matrix_world @ v.co).y for v in portal.data.vertices)
# deepest rock surface around the flared mouth: the bore and the liner start behind it
MOUTH_Y = max(BVH.ray_cast(Vector((x, -40, max(z, 0.05))), Vector((0, 1, 0)))[0].y for x, z in MOUTH)
BEND, BACK = MOUTH_Y + 2.0, MOUTH_Y + 5.0


def bore(prof, y_front, y_back):
    """Sections of the bore: straight entrance, then it narrows, lowers and bends right so the back wall
    is hidden behind the right jamb from the front."""
    return [(prof, y_front), (shift(prof, 0.2), BEND), (shift(scale_prof(prof, 0.75, 0.7), 1.5), y_back)]


# the mouth keeps a 0.7 m rock sill (the concept's dark opening starts ~0.78 m up); from the review cameras
# it hides the floor past the bend, so the bore reads dark in gray clay
SILL = [(x, 0.7 if z < 0 else z) for x, z in MOUTH]
tunnel_cut = temp_obj(loft([(SILL, FACE_Y - 4.0), (SILL, MOUTH_Y)] + bore(HOLE, MOUTH_Y + 0.35, BACK)), "cut_tunnel")
H_OUT = [(x, max(z, -0.2)) for x, z in HOLE]
H_IN = [(x, -0.12 if z < 0 else z) for x, z in shrink(HOLE, 0.1)]
outer = temp_obj(loft(bore(H_OUT, MOUTH_Y + 0.33, BACK + 0.15)), "liner_tmp")
inner = temp_obj(loft([(H_IN, MOUTH_Y - 1.0)] + bore(H_IN, MOUTH_Y + 0.33, BACK - 0.15)), "liner_in_tmp")
boolean(outer, inner)
outer.name = outer.data.name = f"{A}_tunnel_01"
sc.collection.objects.unlink(outer)
coll("tunnel").objects.link(outer)
outer.data.materials.append(M["dark"])

for c in CHANNELS + [tunnel_cut]:
    cut_rocks(c)
for t in CHANNELS + [tunnel_cut, inner]:
    bpy.data.objects.remove(t, do_unlink=True)
bpy.context.view_layer.update()
BVH = rock_bvh()  # cut surface from here on


# ---------------------------------------------------------------- sign
def box_bm(bm, c, size, bevel=0.03, rot_y=0.0):
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(c) @ Matrix.Rotation(rot_y, 4, "Y") @ Matrix.Diagonal((*size, 1.0)))
    vs = r["verts"]
    es = list({e for v in vs for e in v.link_edges})
    if bevel:
        bmesh.ops.bevel(bm, geom=vs + es, offset=bevel, segments=1, affect="EDGES", profile=0.5)


def bar(bm, a, b, y, w, d, bevel=0.0):
    """Box from XZ point a to b (frame bar)."""
    a, b = Vector(a), Vector(b)
    v = b - a
    box_bm(bm, ((a.x + b.x) / 2, y, (a.y + b.y) / 2), (v.length + w, d, w), bevel, rot_y=-math.atan2(v.y, v.x))


def rivet(bm, c, r=0.06, depth=0.06):
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=r, radius2=r * 0.8, depth=depth,
                          matrix=Matrix.Translation(c) @ Matrix.Rotation(rad(90), 4, "X"))


# boards stand just in front of the frontmost rock behind them and run back deep enough to touch the rest
_ys = [hit_front(-1.75 + 3.3 * i / 10, 3.05 + 1.85 * j / 6)[0].y for i in range(11) for j in range(7)]
SY = min(_ys) - 0.03
BACK_D = min(1.0, max(_ys) - SY + 0.05)  # mounting beams reach this far back into the rock
FW, FD = 0.13, 0.1  # frame bar width / depth
FY = SY - FD / 2 + 0.02  # frame bars stand ~0.08 proud of the panel
TOP_LEAN = (3.92, rad(5))  # top board tips forward 5 deg about its bottom edge


def lean(bm, pivot_z, ang):
    for v in bm.verts:
        v.co.y -= (v.co.z - pivot_z) * math.tan(ang)


def board(name, outline, t, beams, tilt=None):
    """Thin panel from an XZ outline, raised frame along its edges, a rivet at each corner, and two beams
    behind it that run back into the rock (the board hangs on them)."""
    bm = prism(outline, SY, SY + t)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.03, segments=1, affect="EDGES", profile=0.5)
    n = len(outline)
    c = sum((Vector(p) for p in outline), Vector((0, 0))) / n
    for i in range(n):
        a, b = Vector(outline[i]), Vector(outline[(i + 1) % n])
        ia, ib = a + (c - a).normalized() * FW * 0.6, b + (c - b).normalized() * FW * 0.6  # bar sits on the edge
        bar(bm, ia, ib, FY, FW, FD)
        rivet(bm, (ia.x, FY - FD / 2 - 0.02, ia.y))
    for x in beams:
        box_bm(bm, (x, SY + (t + BACK_D) / 2, c.y), (0.14, BACK_D - t + 0.04, 0.14), 0.0)
    if tilt:
        lean(bm, *tilt)
    return make_obj(name, finish_bm(bm), M["wood"], "sign")


board(f"{A}_sign_02", [(-1.77, 2.85), (1.53, 2.85), (1.53, 3.85), (-1.77, 3.85)], 0.12, (-1.3, 1.05))  # plaque
board(f"{A}_sign_01", [(-1.26, 3.92), (1.14, 3.92), (1.14, 4.8), (-0.06, 5.05), (-1.26, 4.8)], 0.16, (-0.8, 0.7),
      TOP_LEAN)  # gabled top board
ICON_Y = SY - 0.07  # icons stand as proud as the frame

bm = bmesh.new()
for x in (-1.0, 0.85):  # posts joining the two boards
    box_bm(bm, (x, SY + 0.07, 3.88), (0.16, 0.12, 0.24), 0.02)
make_obj(f"{A}_sign_post_01", finish_bm(bm), M["wood_dark"], "sign")

# mushroom icon: cap arc right->left over the top, then the stem
outline = [(-0.04 + 0.34 * math.cos(math.pi * i / 8), 4.38 + 0.26 * math.sin(math.pi * i / 8)) for i in range(9)]
outline += [(-0.13, 4.38), (-0.15, 4.1), (0.07, 4.1), (0.05, 4.38)]
bm = prism(outline, ICON_Y, ICON_Y + 0.1)
lean(bm, *TOP_LEAN)
make_obj(f"{A}_signicon_01", finish_bm(bm), M["icon"], "sign")
# hourglass + dashes on the lower board
bm = bmesh.new()
for prof in [[(-1.5, 3.17), (-1.2, 3.17), (-1.33, 3.36), (-1.2, 3.55), (-1.5, 3.55), (-1.37, 3.36)]] + \
        [[(x, 3.32), (x + 0.3, 3.32), (x + 0.3, 3.41), (x, 3.41)] for x in (-0.85, -0.35, 0.15, 0.65)]:
    me = bpy.data.meshes.new("tmp")
    b2 = prism(prof, ICON_Y, ICON_Y + 0.1)
    b2.to_mesh(me)
    b2.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
make_obj(f"{A}_signicon_02", finish_bm(bm), M["glow"], "sign")


# ---------------------------------------------------------------- lanterns (hang from the lower board)
def lantern(name, x, ztop, y):
    bm = bmesh.new()

    def cone(z0, z1, r0, r1, segs=6):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=z1 - z0,
                              matrix=Matrix.Translation((x, y, (z0 + z1) / 2)) @ Matrix.Rotation(rad(30), 4, "Z"))
    box_bm(bm, (x, y, ztop - 0.04), (0.16, 0.16, 0.08), 0.015)  # bracket under the board
    box_bm(bm, (x, y, ztop - 0.16), (0.035, 0.035, 0.22), 0)  # hanging rod
    cone(ztop - 0.27, ztop - 0.24, 0.07, 0.07, 8)  # hook ring
    cone(ztop - 0.46, ztop - 0.25, 0.3, 0.06)  # roof
    cone(ztop - 0.52, ztop - 0.46, 0.25, 0.25)  # roof rim
    cone(ztop - 0.96, ztop - 0.89, 0.23, 0.23)  # base rim
    cone(ztop - 1.05, ztop - 0.96, 0.1, 0.2)  # base tip
    for i in range(6):  # cage posts at the hexagon corners
        a = rad(30 + 60 * i)
        box_bm(bm, (x + math.cos(a) * 0.22, y + math.sin(a) * 0.22, ztop - 0.705), (0.045, 0.045, 0.38), 0)
    frame = make_obj(f"{A}_lantern_{name}", finish_bm(bm), M["metal"], "lanterns")
    bm = bmesh.new()
    cone(ztop - 0.9, ztop - 0.5, 0.19, 0.21)  # glowing glass body
    glass = make_obj(f"{A}_lanternglass_{name}", finish_bm(bm), M["lamp"], "lanterns")
    return frame, glass


lantern("01", -1.0, 2.85, SY + 0.02)
lantern("02", 0.72, 2.85, SY + 0.02)


# ---------------------------------------------------------------- clouds (metaball puffs -> one mesh each)
def cloud(name, lobes, bbox_lo, bbox_hi, target_tris, seed, cut=0.12, drape=1.3):
    mb = bpy.data.metaballs.new(f"mb_{name}")
    mb.resolution = mb.render_resolution = 0.1
    mb.threshold = 0.6
    mo = bpy.data.objects.new(f"mb_{name}", mb)
    sc.collection.objects.link(mo)
    for (x, y, z), r in lobes:
        e = mb.elements.new(type="BALL")
        e.co = (x, y, z)
        e.radius = r * 1.3  # puffs merge into one mesh but keep a crease between them
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mo.evaluated_get(dg))
    bpy.data.objects.remove(mo, do_unlink=True)
    bpy.data.metaballs.remove(mb)
    ob = bpy.data.objects.new(f"{A}_cloud_{name}", me)
    coll("clouds").objects.link(ob)
    vs = [v.co for v in me.vertices]
    lo = Vector([min(v[i] for v in vs) for i in range(3)])
    hi = Vector([max(v[i] for v in vs) for i in range(3)])
    blo, bhi = Vector(bbox_lo), Vector(bbox_hi)
    for v in me.vertices:  # fit to the measured bbox
        v.co = Vector([blo[i] + (v.co[i] - lo[i]) / (hi[i] - lo[i]) * (bhi[i] - blo[i]) for i in range(3)])
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    d = ob.modifiers.new("dec", "DECIMATE")
    d.ratio = target_tris / tris
    evaluated_swap(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    zcut = blo.z + cut * (bhi.z - blo.z)  # flat underside
    r = bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(0, 0, zcut), plane_no=(0, 0, 1), clear_inner=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)], sides=0)
    rnd = random.Random(seed)
    for v in bm.verts:
        if v.co.z > zcut + 0.05:
            v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.04
    # drape: the lower belly settles onto the rock right under it (up to `drape` m), so the cloud swallows the
    # peak tip instead of sitting on a neck; parts hanging past the rock keep their round underside
    zlim = blo.z + 0.5 * (bhi.z - blo.z)
    sag = {v: 0.0 for v in bm.verts}
    for v in bm.verts if drape else ():
        if v.co.z < zlim:
            hit, nrm, _, dist = BVH.ray_cast(v.co + Vector((0, 0, 0.02)), Vector((0, 0, -1)), drape)
            if hit is not None and nrm.z > 0.2:
                w = min(1.0, (zlim - v.co.z) / max(1e-3, zlim - zcut))
                sag[v] = (hit.z + 0.06 - v.co.z) * w
    for _ in range(4):  # smooth the sag so the belly droops as one skirt, not single-vertex icicles
        sag = {v: 0.5 * s + 0.5 * sum(sag[e.other_vert(v)] for e in v.link_edges) / max(1, len(v.link_edges))
               for v, s in sag.items()}
    for v, s in sag.items():
        v.co.z += s
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.02)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=list(bm.edges))
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.materials.append(M["cloud"])
    return ob


# puffs: three crowns on top, smaller ones draping down the front slope and the right side (concept)
cloud("main_01", [((1.6, 0.6, 9.0), 1.3), ((0.4, 0.5, 8.6), 1.05), ((2.6, 0.6, 8.75), 1.05), ((-0.3, 0.6, 8.1), 0.75),
                  ((3.15, 0.5, 8.1), 0.7),  # right shoulder lobe (concept: cloud reaches x 3.4 at z 8)
                  ((1.5, 1.3, 8.5), 0.95), ((1.0, -0.4, 8.0), 0.7),
                  ((1.6, 2.0, 7.8), 0.8), ((1.9, -0.7, 7.75), 0.7)],  # low lobes wrap the summit front and back
      (-0.85, -1.3, 7.6), (3.75, 2.6, 9.95), 260, 401, cut=0.08)  # deep enough to wrap the summit ridge
cloud("left_01", [((-3.4, 1.0, 6.9), 0.75), ((-2.6, 1.0, 7.45), 1.0), ((-1.6, 1.0, 7.1), 0.85), ((-2.4, 1.6, 7.0), 0.7),
                  ((-2.5, 0.2, 6.75), 0.65), ((-2.6, 1.9, 6.75), 0.6)],  # low lobes wrap the tip front and back
      (-4.0, -0.5, 6.4), (-0.8, 2.5, 8.1), 190, 402, cut=0.1)
cloud("right_01", [((2.6, 0.2, 6.7), 0.6), ((3.3, 0.2, 7.05), 0.72), ((3.9, 0.3, 6.75), 0.5)],
      (2.2, -0.7, 6.3), (4.1, 0.7, 7.45), 150, 403)  # hangs on the main peak's right shoulder (concept)


# ---------------------------------------------------------------- grass tufts (single-sided curved blade cards)
def tuft(name, x, z, seed, ground=False):
    rnd = random.Random(seed)
    loc, _ = hit_front(x, max(z - 0.25, 0.05))
    base = Vector((x, loc.y - 0.15, 0.0)) if ground else None
    for dy in (0.25, 0.5, 0.8, 1.1, 1.5, 2.0, 2.5, 3.0):  # seat on a ledge top (upward-facing), never on a wall
        if base is not None:
            break
        top, nrm, _, _ = BVH.ray_cast(Vector((x, loc.y + dy, z + 1.0)), Vector((0, 0, -1)), 2.2)
        if top is not None and nrm.z > 0.6:
            base = top + Vector((0, 0, -0.03))
    assert base is not None, f"no ledge top for grass {name}"
    bm = bmesh.new()
    for i in range(5):
        a = rad(-60 + 30 * i + rnd.uniform(-7, 7))
        h = rnd.uniform(0.75, 0.95) * (1.15 if i in (1, 2, 3) else 1.0)  # about lantern height (concept)
        out = Vector((math.sin(a), -0.35 + rnd.uniform(-0.2, 0.2), 0)).normalized()
        side = Vector((math.cos(a), 0.3 * math.sin(a), 0)).normalized()
        b0 = base + out * 0.05
        w = 0.19  # broad leaf blades facing the viewer, so they read in gray
        fold = out * 0.05  # midrib pushed out: a V-folded blade catches light on both halves
        mid = b0 + out * h * 0.25 + Vector((0, 0, h * 0.55))
        bl, bc, br = (bm.verts.new(b0 - side * w), bm.verts.new(b0 + fold), bm.verts.new(b0 + side * w))
        ml, mc, mr = (bm.verts.new(mid - side * w * 0.7), bm.verts.new(mid + fold), bm.verts.new(mid + side * w * 0.7))
        tip = bm.verts.new(b0 + out * h * 0.6 + Vector((0, 0, h)))
        for f in ((bl, bc, mc, ml), (bc, br, mr, mc), (ml, mc, tip), (mc, mr, tip)):
            bm.faces.new(f)
    return make_obj(f"{A}_grass_{name}", bm, M["grass"], "grass")


for i, (xf, hf, g) in enumerate([(0.37, 0.60, False), (0.19, 0.54, False), (0.19, 0.34, False), (0.26, 0.05, True),
                                 (0.66, 0.05, True), (0.83, 0.23, False), (0.73, 0.43, False)]):
    tuft(f"{i + 1:02d}", (xf - 0.5) * 12.7, hf * 10, 500 + i, g)

# ---------------------------------------------------------------- shading, origins, UVs, parenting
STYLE = {"rocks": 30, "clouds": 20, "glow": 35, "sign": 35, "lanterns": 35, "tunnel": 35, "grass": None}
meshes = []
for kind, c in COLL.items():
    for ob in c.objects:
        me = ob.data
        me.shade_smooth()
        if STYLE[kind]:
            me.set_sharp_from_angle(angle=rad(STYLE[kind]))
        ws = [ob.matrix_world @ v.co for v in me.vertices]
        lo = Vector([min(v[i] for v in ws) for i in range(3)])
        hi = Vector([max(v[i] for v in ws) for i in range(3)])
        # pivot: hanging point for lanterns, base centre for everything else
        pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z if kind == "lanterns" else lo.z))
        me.transform(Matrix.Translation(-pivot))
        ob.location = pivot
        ob.parent = root
        meshes.append(ob)

bpy.context.view_layer.update()
for ob in meshes:
    ob.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=rad(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

print("BUILD_TRIS", sum(len(p.vertices) - 2 for ob in meshes for p in ob.data.polygons), "OBJECTS", len(meshes))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
