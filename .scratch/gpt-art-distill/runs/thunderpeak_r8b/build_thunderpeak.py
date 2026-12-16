"""Thunderpeak build: rebuilds the whole asset from an empty scene.

blender -b --factory-startup --python build_thunderpeak.py
Coordinates: x = (px - 774)/100, z = (930 - py)/100 on the concept; front faces -Y; ground z = 0.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
A = "thunderpeak"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
vl = bpy.context.view_layer


# ---------------------------------------------------------------- materials / collections
def material(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1)
    if m.node_tree is None:
        m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = 0.8
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "rock": material("rock", (0.30, 0.24, 0.62)),
    "tunnel": material("tunnel_dark", (0.05, 0.03, 0.02)),
    "cloud": material("cloud", (0.93, 0.91, 0.97)),
    "glow": material("glow", (1.0, 0.78, 0.12), emit=3.0),
    "wood": material("wood", (0.42, 0.24, 0.12)),
    "wood_dark": material("wood_dark", (0.26, 0.14, 0.07)),
    "metal": material("metal", (0.18, 0.15, 0.14)),
    "cream": material("cream", (0.95, 0.88, 0.72)),
    "grass": material("grass", (0.92, 0.72, 0.10)),
}

root = bpy.data.objects.new(f"{A}_root", None)
scene.collection.objects.link(root)
_cols = {}


def collection(name):
    if name not in _cols:
        c = bpy.data.collections.new(f"{A}_{name}")
        scene.collection.children.link(c)
        _cols[name] = c
    return _cols[name]


# ---------------------------------------------------------------- mesh helpers
def finish_bm(bm):
    """Clean-up after every generator / boolean: merge, drop degenerates, ngons -> tris, normals out."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for _ in range(3):  # triangulating an ngon with collinear verts can leave zero-area slivers: dissolve, repeat
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
        if not any(f.calc_area() < 1e-8 for f in bm.faces):
            break
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-3)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()


def box_uv(bm):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = ((1, 2), (0, 2), (0, 1))[ax]
        for loop in f.loops:
            loop[uv].uv = (loop.vert.co[a] * 0.25, loop.vert.co[b] * 0.25)


SHARP = {"hard": 15, "round": 20, "smooth": None}


def shade(me, style):
    me.shade_smooth()
    if SHARP[style] is not None:
        me.set_sharp_from_angle(angle=math.radians(SHARP[style]))


def make_obj(name, bm, col, mats, style, origin=None, clean=True):
    """bm is in world space; origin defaults to the base centre (contact point)."""
    if clean:
        finish_bm(bm)
    if origin is None:
        co = [v.co for v in bm.verts]
        lo = [min(c[i] for c in co) for i in range(3)]
        hi = [max(c[i] for c in co) for i in range(3)]
        origin = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
    bmesh.ops.translate(bm, vec=-origin, verts=bm.verts)
    box_uv(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(M[m])
    obj = bpy.data.objects.new(name, me)
    obj.location = origin
    collection(col).objects.link(obj)
    obj.parent = root
    shade(me, style)
    obj["style"] = style
    return obj


def hull(points, dissolve_deg=6.0):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts[:])
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(dissolve_deg), verts=bm.verts[:], edges=bm.edges[:])
    return bm


def prism(bm, poly, y0, y1, mat=0):
    """Closed prism from an x-z polygon (CCW seen from -Y), between y0 (front) and y1 (back)."""
    fr = [bm.verts.new((x, y0, z)) for x, z in poly]
    bk = [bm.verts.new((x, y1, z)) for x, z in poly]
    faces = [bm.faces.new(fr[::-1]), bm.faces.new(bk)]
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((fr[i], fr[j], bk[j], bk[i])))
    for f in faces:
        f.material_index = mat
    return faces


def box(bm, x0, x1, z0, z1, y0, y1, mat=0):
    return prism(bm, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1, mat)


def add_cone(bm, center, r1, r2, depth, segs, mat=0, rot=0.0):
    from mathutils import Matrix
    mtx = Matrix.Translation(center) @ Matrix.Rotation(rot, 4, "Z")
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r1, radius2=r2, depth=depth, matrix=mtx)
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat


def add_ico(bm, center, r, mat=0):
    from mathutils import Matrix
    res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=Matrix.Translation(center))
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat


# ---------------------------------------------------------------- rock generators
AXIS = Vector((0.6, 0.8))  # mountain core in plan: chunks lean into it so they read as slabs on the body, not tombstones


def chunk_points(x0, x1, z0, z1, y0, y1, seed, lean=(0.0, 0.0), taper=0.22, tilt=(0.0, 0.12), n=7, sq=3.0, inward=0.1,
                 rot=None):
    """Jittered rounded-box rings: base, belly, shoulder, chamfered top, turned `rot` degrees about Z (random
    +-8 by default, so no two blocks share an axis). Convex hull -> big facets."""
    rng = random.Random(seed)
    rot = math.radians(rng.uniform(-8, 8) if rot is None else rot)
    # footprints run 10% over the listed box so neighbours overlap and sink into each other
    cx, cy, rx, ry, h = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * 0.55, (y1 - y0) * 0.55, z1 - z0
    to_axis = AXIS - Vector((cx, cy))
    if to_axis.length > 0.5:
        d = to_axis.normalized() * inward
        lean = (lean[0] + d.x, lean[1] + d.y)
    pts = []
    off = rng.uniform(0, math.tau)  # one offset for every ring: vertices stack into columns -> large planar side faces
    for t, s in ((0.0, 1.0), (0.55, 1.02), (0.86, 0.97), (1.0, 0.78)):  # last ring = chamfered flat top
        k = (1 - taper * t) * s
        sx, sy = rng.uniform(-0.08, 0.08) * rx, rng.uniform(-0.08, 0.08) * ry  # per-ring shear: no parallel walls
        for i in range(n):
            a = off + math.tau * i / n + rng.uniform(-0.22, 0.22)
            c, sn = math.cos(a), math.sin(a)
            ex = math.copysign(abs(c) ** (2 / sq), c)
            ey = math.copysign(abs(sn) ** (2 / sq), sn)
            j = rng.uniform(0.92, 1.12)
            x = cx + sx + lean[0] * t * h + rx * k * ex * j
            y = cy + sy + lean[1] * t * h + ry * k * ey * j
            # tilt: top plane slopes (x: rises to +x, y: front lower)
            z = z0 + t * h + t * (tilt[0] * ex * rx + tilt[1] * ey * ry) + (rng.uniform(-0.07, 0.07) * h if 0 < t < 1 else rng.uniform(-0.03, 0.03) * h)
            dx, dy = x - cx, y - cy
            pts.append((cx + dx * math.cos(rot) - dy * math.sin(rot), cy + dx * math.sin(rot) + dy * math.cos(rot),
                        min(z, z1 + 0.02 * h) if t < 1 else z))
    return pts


def jitter(points, amount, seed):
    rng = random.Random(seed)
    return [(x + rng.uniform(-amount, amount), y + rng.uniform(-amount, amount), z + rng.uniform(-amount, amount) * 0.6) for x, y, z in points]


rocks = []
ROCK_MATS = ["rock", "tunnel", "glow"]  # glow = bolt channel walls

def peak_points(profile, apex, n, seed):
    """Faceted peak: per height ring (z, x_left, x_right, y_front, y_back) the two silhouette extremes plus n-2
    jittered points on a rounded diamond, each ring turned differently -> many facets with ridges, no flat sides."""
    rng = random.Random(seed)
    pts = [apex]
    for k, (z, xl, xr, yf, yb) in enumerate(profile):
        cx, cy, rx, ry = (xl + xr) / 2, (yf + yb) / 2, (xr - xl) / 2, (yb - yf) / 2
        pts += [(xl, cy + rng.uniform(-0.2, 0.2) * ry, z), (xr, cy + rng.uniform(-0.2, 0.2) * ry, z)]
        off = rng.uniform(0, math.tau)
        for i in range(n - 2):
            a = off + math.tau * i / (n - 2) + rng.uniform(-0.2, 0.2)
            j = rng.uniform(0.75, 1.0)
            c, s = math.cos(a), math.sin(a)
            pts.append((cx + rx * j * math.copysign(abs(c) ** 0.8, c), cy + ry * j * math.copysign(abs(s) ** 0.8, s),
                        z + (rng.uniform(-0.15, 0.15) if k else 0.0)))
    return pts


# Main peak: right of centre, its right flank one long straight shoulder (concept: x 3.75 at z 4.7) down to the
# base, front face standing forward under the summit; the top stays broad where the cloud sits on it.
main_pts = peak_points([
    (-0.1, -2.2, 5.35, -2.4, 3.2), (1.6, -1.8, 5.3, -2.15, 2.7), (3.2, -1.35, 4.5, -1.9, 2.25),
    (4.7, -0.85, 3.75, -1.7, 2.3), (6.0, -0.45, 3.1, -1.45, 2.0), (7.2, 0.5, 2.5, -1.0, 1.6),
], (1.4, 0.1, 8.4), 7, 1)
rocks.append(make_obj(f"{A}_peak_main_01", hull(main_pts, 3), "rock", ROCK_MATS, "hard"))

# Left peak: lower, narrower, summit (-2.25, 0.45, 6.7) inside the left cloud; its back slopes, no pillar.
left_pts = peak_points([
    (-0.1, -4.4, -0.8, -1.6, 2.8), (3.0, -3.8, -0.9, -1.1, 1.8), (5.1, -3.3, -0.8, -0.8, 1.5),
    (6.2, -3.15, -1.0, -0.5, 1.2),
], (-2.25, 0.45, 6.7), 6, 2)
rocks.append(make_obj(f"{A}_peak_left_01", hull(left_pts, 3), "rock", ROCK_MATS, "hard"))

# Chunks: (x0, x1, z0, z1, y0(front), y1, kwargs)
CHUNKS = [
    # front-left tiers (tops tilted toward the viewer, faces sloping back)
    (-6.0, -3.7, -0.1, 2.2, -1.8, 1.4, dict(taper=0.35, inward=0.15, tilt=(0.15, 0.15))),
    (-4.8, -2.5, -0.1, 3.0, -2.8, 0.4, dict(taper=0.25, tilt=(0.12, 0.18))),
    (-4.3, -2.3, 2.2, 4.4, -2.1, 1.0, dict(taper=0.3, tilt=(0.15, 0.18))),
    (-4.6, -2.0, -0.1, 1.6, -3.7, -0.6, dict(taper=0.25, tilt=(0.05, 0.18))),
    (-3.4, -1.75, -0.1, 2.6, -3.0, 0.0, dict(taper=0.2, tilt=(0.1, 0.15))),
    (-3.0, -1.5, 2.3, 3.9, -2.5, 0.5, dict(taper=0.2, tilt=(0.12, 0.15))),
    (-2.6, -0.6, 3.5, 4.7, -2.0, 1.0, dict(taper=0.2, tilt=(0.15, 0.15))),
    # portal mass around the tunnel: near-vertical front up to ~4.8 (sign and lower bolt sit on it), chamfered top
    (-2.2, 1.9, -0.1, 5.4, -2.6, 0.5, dict(taper=0.2, tilt=(0.08, 0.1), sq=4.0, inward=0.0, rot=0)),
    # right tiers: slanted faceted slabs following the long right shoulder, not columns
    (0.9, 3.7, 3.2, 5.0, -1.8, 1.2, dict(taper=0.25, tilt=(-0.12, 0.15))),
    (1.75, 4.4, -0.1, 3.0, -2.6, 0.6, dict(taper=0.25, tilt=(-0.15, 0.18))),
    (3.8, 5.6, -0.1, 2.6, -1.7, 1.4, dict(taper=0.35, inward=0.25, tilt=(-0.35, 0.1))),
    (1.7, 3.5, -0.1, 1.5, -3.7, -0.8, dict(taper=0.25, tilt=(0.0, 0.18))),
    (2.9, 4.9, -0.1, 1.9, -3.3, -0.3, dict(taper=0.25, tilt=(-0.08, 0.18))),
    # back: uneven sizes and spacing; a ground tier, a shelf tier, and ledges carried up the peaks
    (-5.8, -2.0, -0.1, 2.4, 0.8, 4.0, dict(taper=0.25, inward=0.15, tilt=(0.1, -0.12), sq=2.6, n=6, rot=8)),
    (-1.8, -0.2, -0.1, 1.3, 3.4, 4.9, dict(taper=0.3, inward=0.15, tilt=(0.0, -0.15), sq=2.6, n=6, rot=-20)),
    (0.2, 4.6, -0.1, 2.0, 1.8, 4.6, dict(taper=0.25, inward=0.15, tilt=(-0.08, -0.12), sq=2.6, n=7, rot=12)),
    (-4.2, -1.6, 1.8, 3.6, 0.8, 2.8, dict(taper=0.22, inward=0.15, tilt=(0.1, -0.1), sq=2.6, n=6, rot=-6)),
    (0.6, 3.4, 2.0, 3.6, 1.2, 3.2, dict(taper=0.22, inward=0.15, tilt=(-0.05, -0.1), sq=2.6, n=6, rot=18)),
    (2.4, 4.2, 3.0, 4.4, 0.4, 2.2, dict(taper=0.25, inward=0.15, tilt=(-0.1, -0.1), sq=2.6, n=6, rot=-10)),
    (-0.4, 1.8, 3.8, 5.0, 1.0, 2.6, dict(taper=0.25, inward=0.15, tilt=(0.0, -0.1), sq=2.6, n=6, rot=6)),
    (-3.6, -2.0, 3.4, 4.6, 0.6, 2.0, dict(taper=0.25, inward=0.15, tilt=(0.1, -0.1), sq=2.6, n=6, rot=-14)),
    # back saddle: one sloping mass joining the two peaks, so the back reads as one shared base, no slot
    (-2.2, 0.6, 2.4, 5.4, 0.4, 2.6, dict(taper=0.35, inward=0.2, tilt=(0.0, -0.15), sq=2.6, n=7, rot=8)),
    # wedge rocks bridging the back junctions
    (-2.6, -1.2, -0.1, 1.0, 3.0, 4.3, dict(taper=0.4, inward=0.2, sq=2.4, n=6, rot=25)),
    (4.3, 5.5, -0.1, 0.9, 2.8, 4.0, dict(taper=0.4, inward=0.2, sq=2.4, n=6, rot=-15)),
    # sides
    (-6.0, -3.8, -0.1, 2.3, -0.4, 2.6, dict(taper=0.4, inward=0.3, tilt=(0.2, 0.0))),
    (4.0, 5.7, -0.1, 2.2, -0.6, 2.6, dict(taper=0.4, inward=0.3, tilt=(-0.2, 0.0))),
    # mid-size
    (-2.3, -1.65, -0.1, 0.95, -3.5, -2.2, dict(taper=0.2, inward=0.1)),
    (4.4, 5.4, -0.1, 2.1, -1.0, 1.6, dict(taper=0.35)),
    (-6.0, -4.9, -0.1, 1.2, -1.4, 0.2, dict(taper=0.35)),
    (4.7, 5.7, -0.1, 1.1, -1.1, 0.5, dict(taper=0.35)),
    (-4.3, -3.0, -0.1, 0.8, -4.0, -2.8, dict(taper=0.2)),
    (4.3, 5.5, -0.1, 1.0, -2.7, -1.5, dict(taper=0.2)),
]
for i, (x0, x1, z0, z1, y0, y1, kw) in enumerate(CHUNKS):
    pts = chunk_points(x0, x1, z0, z1, y0, y1, seed=100 + i, **kw)
    rocks.append(make_obj(f"{A}_rock_{i + 1:02d}", hull(pts, 10), "rock", ROCK_MATS, "hard"))

# ---------------------------------------------------------------- booleans
def world_bbox(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def world_bvh(o):
    mw = o.matrix_world
    return BVHTree.FromPolygons([mw @ v.co for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])


def overlaps(a, b):
    """bbox overlap, then exact triangle-triangle intersection (a bbox alone flags leaning chunks that miss)."""
    (alo, ahi), (blo, bhi) = world_bbox(a), world_bbox(b)
    if not all(alo[i] < bhi[i] and blo[i] < ahi[i] for i in range(3)):
        return False
    return bool(world_bvh(a).overlap(world_bvh(b)))


def cutter_obj(name, bm):
    finish_bm(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    vl.update()
    return o


def cut_rocks(cutter, mat_index, label):
    """MANIFOLD difference on every rock the cutter really intersects; faces left on the cutter surface get mat_index.
    Fails when a boolean leaves an intersecting rock unchanged."""
    surf = world_bvh(cutter)
    count = 0
    for o in rocks:
        if not overlaps(o, cutter):
            continue
        nv = len(o.data.vertices)
        mod = o.modifiers.new("cut", "BOOLEAN")
        mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cutter
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        o.modifiers.remove(mod)
        old = o.data
        o.data = me
        bpy.data.meshes.remove(old)
        me.name = o.name
        bm = bmesh.new()
        bm.from_mesh(me)
        finish_bm(bm)
        mw = o.matrix_world
        hit = False
        for f in bm.faces:
            d = surf.find_nearest(mw @ f.calc_center_median())[3]
            if d is not None and d < 0.01:
                f.material_index = mat_index
                hit = True
        box_uv(bm)
        me.materials.clear()  # clearing after to_mesh would reset the face material indices
        for k in ROCK_MATS:
            me.materials.append(M[k])
        bm.to_mesh(me)
        bm.free()
        shade(me, "hard")
        assert len(me.vertices) != nv and hit, f"{label} boolean did nothing on {o.name}"
        count += 1
        print(label, o.name, nv, "->", len(me.vertices))
    assert count, f"{label}: cutter touches no rock"
    cme = cutter.data
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(cme)
    vl.update()


# Tunnel mouth: straight jambs flaring to the widest point at z 1.9, then a round arch (crown z 2.66) under the sign.
OPEN_CX = -0.1
OPEN = [(-1.07, -0.05), (0.81, -0.05)] + [  # crown just under the lower board, so the arch shows below it
    (OPEN_CX + 1.37 * math.cos(math.radians(a)), 1.92 + 0.74 * math.sin(math.radians(a))) for a in range(0, 181, 20)]
# A short flat entry (to y -1.6), then a ramp diving ~30 deg under the mountain. The ramp drops faster than the
# 10 deg view ray, so through the mouth you see only the down-facing ceiling (dark in studio light), never a lit
# back wall or floor. The dive exits the rock bottoms below ground, which is never seen in play.
MOUTH_Y, ENTRY_Y, BACK_Y = -6.0, -1.6, 2.4
inner = [(OPEN_CX + (x - OPEN_CX) * 0.92, z * 0.95) for x, z in OPEN]
dive = [(OPEN_CX + 0.4 + (x - OPEN_CX) * 0.7, z * 0.7 - 2.8) for x, z in OPEN]
cut_rocks(cutter_obj("tunnel_cutter", hull([(x, MOUTH_Y, z) for x, z in OPEN] + [(x, ENTRY_Y, z) for x, z in inner], 1)),
          1, "TUNNEL")
cut_rocks(cutter_obj("tunnel_dive", hull([(x, ENTRY_Y - 0.4, z) for x, z in inner] + [(x, BACK_Y, z) for x, z in dive], 1)),
          1, "DIVE")

# ---------------------------------------------------------------- surface projection
BVH = None


def build_bvh():
    global BVH
    verts, polys = [], []
    for o in rocks:
        mw, base = o.matrix_world, len(verts)
        verts += [mw @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    BVH = BVHTree.FromPolygons(verts, polys)


build_bvh()


def front_hit(x, z):
    loc, nrm, _, _ = BVH.ray_cast(Vector((x, -30.0, z)), Vector((0, 1, 0)))
    return loc, nrm


def project_rows(edges_l, edges_r, step):
    """Rows across a band (x-z polylines of equal length) and the rock depth under each row, via -Y rays.
    Each row takes the frontmost of its left/centre/right hits (min over neighbour rows too), so a strip
    bridges the crevices between chunks instead of diving into them."""
    rows = []
    for i in range(len(edges_l) - 1):
        a0, a1, b0, b1 = (Vector(p) for p in (edges_l[i], edges_l[i + 1], edges_r[i], edges_r[i + 1]))
        k = max(1, round(max((a1 - a0).length, (b1 - b0).length) / step))
        rows += [(a0.lerp(a1, j / k), b0.lerp(b1, j / k)) for j in range(k)]
    rows.append((Vector(edges_l[-1]), Vector(edges_r[-1])))
    ys = []
    for l2, r2 in rows:
        hits = [front_hit(p.x, p.y)[0] for p in (l2, (l2 + r2) / 2, r2)]
        hits = [h.y for h in hits if h is not None]
        assert hits, f"band row misses the rock at {l2}"
        ys.append(min(hits))
    return rows, [min(ys[max(0, i - 1):i + 2]) for i in range(len(ys))]


def ribbon(rows, ys, y_front, y_back, widen_front=0.0, widen_back=0.0, mat=0):
    """Closed band between y+y_front and y+y_back per row; widen pushes the side walls out (bevelled walls)."""
    bm = bmesh.new()
    ring = []
    for (l2, r2), y in zip(rows, ys):
        side = (r2 - l2).normalized()
        vs = []
        for p, s in ((l2, -1), (r2, 1)):
            for dy, w in ((y_front, widen_front), (y_back, widen_back)):
                q = p + side * (s * w)
                vs.append(bm.verts.new((q.x, y + dy, q.y)))
        ring.append(vs)
    faces = []  # ring: lf, lb, rf, rb
    for a, b in zip(ring, ring[1:]):
        faces += [bm.faces.new((a[0], a[2], b[2], b[0])), bm.faces.new((a[1], b[1], b[3], a[3])),
                  bm.faces.new((a[0], b[0], b[1], a[1])), bm.faces.new((a[2], a[3], b[3], b[2]))]
    faces += [bm.faces.new((ring[0][0], ring[0][1], ring[0][3], ring[0][2])),
              bm.faces.new((ring[-1][0], ring[-1][2], ring[-1][3], ring[-1][1]))]
    for f in faces:
        f.material_index = mat
    return bm


def bar(rows, ys, crest, edge, back, mat=0):
    """Closed bar with a chamfered plateau: edges at y+edge, a flat top proud by `crest` over the middle 30%,
    back at y+back. The chamfers face away from the top, so the bar keeps a light/dark outline in plain gray."""
    bm = bmesh.new()
    ring = []
    for (l2, r2), y in zip(rows, ys):
        top_l, top_r = l2.lerp(r2, 0.35), l2.lerp(r2, 0.65)
        ring.append([bm.verts.new((p.x, y + dy, p.y)) for p, dy in
                     ((l2, edge), (top_l, -crest), (top_r, -crest), (r2, edge), (r2, back), (l2, back))])
    faces = [bm.faces.new((a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i])) for a, b in zip(ring, ring[1:]) for i in range(6)]
    faces += [bm.faces.new(ring[0][::-1]), bm.faces.new(ring[-1])]
    for f in faces:
        f.material_index = mat
    return bm


def offset_path(path, width):
    """Mitered left/right edges of a centreline polyline in x-z."""
    pts = [Vector(p) for p in path]
    left, right = [], []
    for i, p in enumerate(pts):
        d0 = (p - pts[i - 1]).normalized() if i > 0 else None
        d1 = (pts[i + 1] - p).normalized() if i < len(pts) - 1 else None
        n0 = Vector((-d0.y, d0.x)) if d0 else None
        n1 = Vector((-d1.y, d1.x)) if d1 else None
        if n0 and n1:
            m = (n0 + n1).normalized()
            s = 1 / max(0.4, m.dot(n0))
        else:
            m, s = (n0 or n1), 1.0
        left.append(p + m * width / 2 * s)
        right.append(p - m * width / 2 * s)
    return left, right


# Lightning bolt: summit -> 3 zig-zags -> behind the sign -> right jamb.
# A ridged glowing bar seated in a chamfered channel: the channel gives a dark outline, the ridge a light/dark split.
BOLT = [(1.48, 7.35), (0.41, 6.58), (1.71, 6.62), (-1.02, 4.75), (0.38, 4.72), (1.41, 3.95), (0.95, 2.9)]
rows, ys = project_rows(*offset_path(BOLT, 0.85), 0.35)
# channel 0.32 deep with steep lips (dark outline); the bar's ridge stands 0.1 proud, its edges sit deep in the channel,
# so its two halves face up/down by ~45 deg and split light/dark in plain gray
cut_rocks(cutter_obj("bolt_cutter", ribbon(rows, ys, -0.8, 0.3, 0.1, 0.03)), 2, "CHANNEL")
make_obj(f"{A}_bolt_01", bar(rows, ys, 0.2, 0.08, 0.55), "glow", ["glow"], "hard")

# Glowing jambs (the bolt's legs) around the tunnel mouth: inner edge = opening, ~0.47 m band.
JAMB_L_IN = [(-0.84, 2.8), (-1.47, 2.0), (-1.07, 0.0)]
JAMB_L_OUT = [(-1.24, 2.92), (-2.15, 2.0), (-1.6, 0.0)]
JAMB_R_IN = [(0.73, 2.8), (1.26, 1.95), (0.81, 0.0)]
JAMB_R_OUT = [(1.0, 2.92), (1.9, 2.0), (1.32, 0.0)]
# Thick ridged wedges standing proud of the rock, the bolt's legs framing the mouth.
jl = bar(*project_rows(JAMB_L_OUT, JAMB_L_IN, 0.45), 0.32, -0.04, 0.4)
jr = bar(*project_rows(JAMB_R_IN, JAMB_R_OUT, 0.45), 0.32, -0.04, 0.4)
build_bvh()
tmp = bpy.data.meshes.new("tmp")
jr.to_mesh(tmp)
jr.free()
jl.from_mesh(tmp)
bpy.data.meshes.remove(tmp)
make_obj(f"{A}_tunnel_frame_01", jl, "tunnel", ["glow"], "hard")

# ---------------------------------------------------------------- sign
sign_hits = [h.y for h in (front_hit(x, z)[0] for x in (-1.3, -0.6, 0.2, 0.95) for z in (2.95, 3.4, 3.9, 4.3)) if h]
sign_front = min(sign_hits) - 0.04
SIGN_BACK = max(sign_hits) + 0.1  # back plates reach the rock everywhere: no gap from the side
print("SIGN rock depth spread", round(max(sign_hits) - min(sign_hits), 3))
SY = sign_front - 0.28  # lower board front: the sign stands off the rock, its back plates and posts enter the stone
U = SY + 0.14  # upper board sits a step back from the lower one
bm = bmesh.new()
WOOD, DARK, METAL, CREAM, GLOW = range(5)
# lower board: recessed plank panel inside a thick dark frame
box(bm, -1.3, 0.99, 2.87, 3.51, SY + 0.07, SIGN_BACK, WOOD)
box(bm, -1.37, 1.06, 2.8, 2.9, SY, SIGN_BACK, DARK)
box(bm, -1.37, 1.06, 3.48, 3.58, SY, SIGN_BACK, DARK)
for x in (-1.4, 0.95):  # side posts, a little proud of the frame, running into the rock as support beams
    box(bm, x, x + 0.14, 2.72, 3.66, SY - 0.04, SIGN_BACK + 0.3, DARK)
# upper board: roof-shaped panel inside a dark frame (side posts, sill, two roof bars)
prism(bm, [(-1.17, 3.6), (0.89, 3.6), (0.89, 4.06), (-0.14, 4.37), (-1.17, 4.06)], U + 0.07, SIGN_BACK, WOOD)
box(bm, -1.24, 0.96, 3.56, 3.66, U, SIGN_BACK, DARK)
for x in (-1.28, 0.86):
    box(bm, x, x + 0.14, 3.56, 4.16, U - 0.03, SIGN_BACK, DARK)
# gable trim: thin bars flush with the frame (the concept's peaked board top, not a roof); they overlap instead of
# sharing corners, which would be welded into non-manifold verts
prism(bm, [(-1.2, 4.03), (-0.1, 4.35), (-0.1, 4.45), (-1.2, 4.13)], U + 0.02, SIGN_BACK - 0.01, DARK)
prism(bm, [(-0.18, 4.35), (0.92, 4.03), (0.92, 4.13), (-0.18, 4.45)], U + 0.025, SIGN_BACK - 0.02, DARK)
# rivets / corner knobs
for x, z, y in ((-1.33, 2.85, SY), (1.02, 2.85, SY), (-1.33, 3.53, SY), (1.02, 3.53, SY),
                (-1.21, 4.1, U), (0.93, 4.1, U), (-0.14, 4.44, U)):
    add_ico(bm, Vector((x, y - 0.06, z)), 0.07, METAL)
# mushroom icon (raised pads on the upper panel)
cap = [(-0.14 + 0.3 * math.cos(a), 3.95 + 0.25 * math.sin(a)) for a in (math.pi * k / 6 for k in range(7))]
prism(bm, cap, U - 0.04, U + 0.1, CREAM)
prism(bm, [(-0.24, 3.68), (-0.04, 3.68), (-0.08, 3.96), (-0.2, 3.96)], U - 0.03, U + 0.1, CREAM)
# hourglass + dashes (glow inlays on the lower panel)
prism(bm, [(-1.04, 2.98), (-0.7, 2.98), (-0.82, 3.18), (-0.7, 3.38), (-1.04, 3.38), (-0.92, 3.18)], SY - 0.02, SY + 0.1, GLOW)
for x0, x1 in ((-0.57, -0.33), (-0.24, -0.12), (-0.06, 0.06), (0.14, 0.28), (0.52, 0.66)):
    box(bm, x0, x1, 3.14, 3.22, SY - 0.01, SY + 0.1, GLOW)
make_obj(f"{A}_sign_01", bm, "sign", ["wood", "wood_dark", "metal", "cream", "glow"], "hard",
         origin=Vector((-0.15, sign_front, 2.72)))

# ---------------------------------------------------------------- lanterns
for n, lx in enumerate((-0.86, 0.6), 1):
    bm = bmesh.new()
    hang = Vector((lx, SY + 0.1, 2.8))  # bracket root under the lower board
    ly = SY - 0.24  # lantern hangs clear in front of the frame
    box(bm, lx - 0.035, lx + 0.035, 2.74, 2.81, ly - 0.035, SY + 0.12, 0)  # bracket arm
    box(bm, lx - 0.025, lx + 0.025, 2.56, 2.75, ly - 0.025, ly + 0.025, 0)  # hook rod
    add_cone(bm, Vector((lx, ly, 2.5)), 0.28, 0.07, 0.16, 6, 0, rot=0.1 * n)  # cap
    add_cone(bm, Vector((lx, ly, 2.15)), 0.2, 0.2, 0.55, 6, 1, rot=0.1 * n)  # glass body
    add_cone(bm, Vector((lx, ly, 1.84)), 0.26, 0.2, 0.1, 6, 0, rot=0.1 * n)  # base
    add_cone(bm, Vector((lx, ly, 1.74)), 0.1, 0.0, 0.12, 6, 0, rot=0.1 * n)  # finial
    make_obj(f"{A}_lantern_{n:02d}", bm, "lantern", ["metal", "glow"], "hard", origin=hang)


# ---------------------------------------------------------------- clouds (metaballs -> one mesh -> decimate)
def cloud(name, lobes, bbox, tris, seed):
    mb = bpy.data.metaballs.new(name + "_mb")
    mb.resolution = mb.render_resolution = 0.1
    mb.threshold = 0.6
    for x, y, z, r in lobes:
        e = mb.elements.new()
        e.co, e.radius = (x, y, z), r * 1.3  # oversize so the lobes fuse into one surface; the mesh is refitted to bbox
    # one broad flat body under the puffs, so the cloud reads as a single mass with puffs on top, not a ball cluster
    xs, ys_, zs = zip(*[(x, y, z) for x, y, z, _ in lobes])
    e = mb.elements.new(type="ELLIPSOID")
    e.co = (sum(xs) / len(xs), sum(ys_) / len(ys_), min(zs))
    e.radius = 1.0
    e.size_x, e.size_y, e.size_z = (max(xs) - min(xs)) / 2 + 0.1, (max(ys_) - min(ys_)) / 2 + 0.3, 0.25
    mo = bpy.data.objects.new(name + "_mb", mb)
    scene.collection.objects.link(mo)
    vl.update()
    me = bpy.data.meshes.new_from_object(mo.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(mo)
    bpy.data.metaballs.remove(mb)
    bm = bmesh.new()
    bm.from_mesh(me)
    (x0, x1), (y0, y1), (z0, z1) = bbox
    co = [v.co for v in bm.verts]
    lo = [min(c[i] for c in co) for i in range(3)]
    hi = [max(c[i] for c in co) for i in range(3)]
    flat = lo[2] + 0.08 * (hi[2] - lo[2])  # flat underside
    for v in bm.verts:
        v.co.z = max(v.co.z, flat)
    for v in bm.verts:
        v.co = Vector((x0 + (v.co.x - lo[0]) / (hi[0] - lo[0]) * (x1 - x0),
                       y0 + (v.co.y - lo[1]) / (hi[1] - lo[1]) * (y1 - y0),
                       z0 + (v.co.z - flat) / (hi[2] - flat) * (z1 - z0)))
    bm.to_mesh(me)
    bm.free()
    tmpo = bpy.data.objects.new("tmp_cloud", me)
    scene.collection.objects.link(tmpo)
    dec = tmpo.modifiers.new("dec", "DECIMATE")
    dec.ratio = tris / max(1, sum(len(p.vertices) - 2 for p in me.polygons))
    vl.update()
    me2 = bpy.data.meshes.new_from_object(tmpo.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmpo)
    bpy.data.meshes.remove(me)
    bm = bmesh.new()
    bm.from_mesh(me2)
    bpy.data.meshes.remove(me2)
    rng = random.Random(seed)
    for v in bm.verts:
        if v.co.z > z0 + 0.02:
            v.co += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.03
    return make_obj(name, bm, "cloud", ["cloud"], "round")


cloud(f"{A}_cloud_01", [(-0.5, 0, 7.55, 0.55), (0.1, -0.2, 7.9, 0.7), (1.0, 0.1, 8.3, 0.85), (1.9, -0.1, 8.2, 0.75),
                        (2.8, 0.1, 7.7, 0.6), (1.3, 0.7, 7.8, 0.7), (0.5, 0.6, 7.6, 0.6), (2.3, 0.6, 7.6, 0.6)],
      ((-0.89, 3.38), (-1.6, 0.9), (6.95, 8.95)), 420, 1)
cloud(f"{A}_cloud_02", [(-3.2, 0.6, 6.4, 0.5), (-2.75, 0.4, 6.6, 0.6), (-2.1, 0.6, 6.9, 0.65), (-1.4, 0.6, 6.5, 0.5),
                        (-2.4, 1.2, 6.5, 0.55)],
      ((-3.5, -1.0), (-0.6, 1.8), (5.95, 7.3)), 300, 2)
# small cloud clings to the right shoulder: its inner half sits inside the flank
cloud(f"{A}_cloud_03", [(2.25, -0.45, 6.2, 0.36), (2.75, -0.55, 6.4, 0.45), (3.25, -0.45, 6.3, 0.4), (3.6, -0.4, 6.15, 0.3)],
      ((1.6, 3.4), (-0.9, 0.3), (5.85, 6.62)), 160, 3)


# ---------------------------------------------------------------- grass tufts (single-sided cards by design)
def tuft(base, seed, blades=5, h=1.1):
    rng = random.Random(seed)
    bm = bmesh.new()
    for i in range(blades):
        a = math.tau * i / blades + rng.uniform(-0.4, 0.4)
        d = Vector((math.cos(a), math.sin(a) * 0.6, 0))
        side = Vector((-d.y, d.x, 0)).normalized()
        bh, lean, w = h * rng.uniform(0.75, 1.1), rng.uniform(0.35, 0.7), rng.uniform(0.3, 0.36)
        root_off = d * rng.uniform(0.0, 0.08)
        rows = []
        for t in (0.0, 0.3, 0.55, 0.78):  # broad, curved, V-folded leaf blades
            c = base + root_off + d * (lean * bh * t ** 1.6) + Vector((0, 0, bh * t))
            ww = w * (0.7 + 0.5 * t - 1.1 * t * t)
            rows.append([bm.verts.new(c - side * ww), bm.verts.new(c + d * 0.06 + Vector((0, 0, 0.04))), bm.verts.new(c + side * ww)])
        tip = bm.verts.new(base + root_off + d * lean * bh + Vector((0, 0, bh)))
        for r0, r1 in zip(rows, rows[1:]):
            bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
            bm.faces.new((r0[1], r0[2], r1[2], r1[1]))
        bm.faces.new((rows[-1][0], rows[-1][1], tip))
        bm.faces.new((rows[-1][1], rows[-1][2], tip))
    return bm


GRASS = [(-1.44, 5.45), (-3.5, 4.1), (-3.64, 3.0), (2.71, 3.85), (3.86, 2.0), (-2.69, 0.3), (1.81, 0.25)]
for n, (gx, gz) in enumerate(GRASS, 1):
    p = next(h for h in (front_hit(gx, gz - 0.15 * k)[0] for k in range(10)) if h is not None)
    base = p
    if gz < 0.5:  # concept: these tufts grow on the ground at the foot of the boulders
        base = Vector((gx, p.y - 0.12, 0.05))
    else:
        for dy in (0.1, 0.25, 0.4, 0.55, 0.7, 0.9, 1.1, 1.4):  # the first upward-facing ledge top behind the front face
            q, qn, _, _ = BVH.ray_cast(Vector((gx, p.y + dy, p.z + 0.8)), Vector((0, 0, -1)))
            if q is not None and qn.z > 0.6 and p.z - 0.5 < q.z < p.z + 0.8:
                base = q
                break
        else:
            print("GRASS on a wall", n)
    base = base - Vector((0, 0, 0.05))
    make_obj(f"{A}_grass_{n:02d}", tuft(base, 50 + n), "grass", ["grass"], "round", origin=base.copy())
# back and side shelves: straight down onto the shelf top below (x, y, ray start z)
for n, (gx, gy, gz) in enumerate(((-2.6, 2.2, 4.2), (1.6, 2.4, 4.8), (-4.4, 2.4, 2.6), (4.6, 1.6, 2.6)), len(GRASS) + 1):
    q, qn, _, _ = BVH.ray_cast(Vector((gx, gy, gz)), Vector((0, 0, -1)))
    assert q is not None and qn.z > 0.5, f"no shelf top under back tuft {n}"
    base = q - Vector((0, 0, 0.05))
    make_obj(f"{A}_grass_{n:02d}", tuft(base, 50 + n), "grass", ["grass"], "round", origin=base.copy())

vl.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
print("BUILD OK", len([o for o in bpy.data.objects if o.type == "MESH"]), "meshes", tris, "tris")
