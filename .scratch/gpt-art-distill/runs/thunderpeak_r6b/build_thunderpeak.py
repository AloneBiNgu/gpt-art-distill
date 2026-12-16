"""Build thunderpeak from an empty scene.
blender -b --factory-startup --python build_thunderpeak.py
"""
import math
import os
import random
from math import cos, sin, radians, sqrt, pi

import bmesh
import bpy
import mathutils
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "thunderpeak.blend")
A = "thunderpeak"

# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
vl = bpy.context.view_layer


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
    "rock": mat("rock", (0.30, 0.25, 0.62)),
    "cloud": mat("cloud", (0.92, 0.90, 0.97)),
    "glow": mat("glow", (1.0, 0.78, 0.12), 3.0),
    "wood": mat("wood", (0.42, 0.22, 0.10)),
    "wood_dark": mat("wood_dark", (0.25, 0.12, 0.05)),
    "icon": mat("icon", (0.95, 0.85, 0.65)),
    "metal": mat("metal", (0.18, 0.14, 0.12)),
    "tunnel": mat("tunnel", (0.04, 0.02, 0.01)),
    "grass": mat("grass", (0.88, 0.72, 0.10)),
}

root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLL = {}


def coll(kind):
    if kind not in COLL:
        c = bpy.data.collections.new(f"{A}_{kind}")
        sc.collection.children.link(c)
        COLL[kind] = c
    return COLL[kind]


STYLE = {}  # object name -> sharp angle (deg) or None for smooth


def make_obj(name, bm, mats, kind, sharp):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(M[m])
    ob = bpy.data.objects.new(name, me)
    coll(kind).objects.link(ob)
    STYLE[name] = sharp
    return ob


def tri_ngons(bm):
    """Ngons -> tris. Boolean output needs two guards, so such an ngon is poked (fan from its centre) instead:
    a corner already joined by an edge elsewhere (a diagonal would give that edge 4 faces), and a straight corner
    (a T-junction vertex; an ear on it would have zero area)."""
    for f in [f for f in bm.faces if len(f.verts) > 4]:  # one at a time: each new diagonal counts for the next ngon
        vs = set(f.verts)
        own = set(f.edges)
        if any(l.calc_angle() > radians(179.5) for l in f.loops) or \
                any(e not in own and e.other_vert(v) in vs for v in f.verts for e in v.link_edges):
            bmesh.ops.poke(bm, faces=[f])
        else:
            bmesh.ops.triangulate(bm, faces=[f], quad_method="BEAUTY", ngon_method="BEAUTY")


def hull_bm(points, dissolve_deg=6.0, loops=()):
    """Convex hull, near-coplanar faces merged into big planes; `loops` cut horizontal edge loops at those heights,
    so the big planes split into bands instead of tip-to-base slivers (the planes stay planar)."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in points]
    res = bmesh.ops.convex_hull(bm, input=vs, use_existing_faces=False)
    junk = list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
    bmesh.ops.delete(bm, geom=junk, context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=radians(dissolve_deg), verts=bm.verts[:], edges=bm.edges[:])
    for z in loops:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1))
    tri_ngons(bm)
    # pair the fan triangles of each big plane back into quads, so the wire shows planes, not apex-to-base slivers
    bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=radians(2), angle_shape_threshold=radians(70))
    return bm


# ---------------------------------------------------------------- rock
def chunk_points(cx, cy, z0, z1, sx, sy, seed, taper=0.22, lean=None, tilt=(0.0, 0.0), bev=0.26, rot=None, out_tilt=0.28):
    """Ledge slab: jittered 6-8 sided prism, slightly sloped walls, an uneven chamfer and a broad top plane that
    slopes down and out (the concept's stepped ledges). It leans into the mountain so it reads as a tier, not a pillar."""
    rnd = random.Random(seed)
    h = z1 - z0
    inward = Vector((-cx, 0.6 - cy))
    inward = inward.normalized() if inward.length > 0.3 else Vector((0, 0))
    if lean is None:
        lean = tuple(inward * 0.14)
    tilt = (tilt[0] + out_tilt * inward.x, tilt[1] + out_tilt * inward.y)  # top rises toward the mountain
    n = rnd.choice((6, 7, 7, 8))
    rot = rnd.uniform(0, 2 * pi) if rot is None else rot
    ang = [rot + 2 * pi * k / n + rnd.uniform(-0.3, 0.3) for k in range(n)]
    rad = [1 + rnd.uniform(-0.18, 0.12) for _ in range(n)]
    ch = min(bev * h, 0.8)
    chk = [ch * rnd.uniform(0.35, 1.5) for _ in range(n)]  # uneven chamfer: no two corners break at the same height
    topk = [rnd.uniform(0.7, 0.88) for _ in range(n)]
    pts = []
    for ring in range(3):
        for a, r, c, tk in zip(ang, rad, chk, topk):
            t, s = ((0.0, 1.0), ((h - c) / h, 1 - taper), (1.0, (1 - taper) * tk))[ring]
            px, py = cos(a) * r * s, sin(a) * r * s
            if t == 1.0:  # inner top ring drifts so the top plane is not centred
                px += rnd.uniform(-0.08, 0.08)
                py += rnd.uniform(-0.08, 0.08)
            x = cx + px * sx / 2 + lean[0] * t * h
            y = cy + py * sy / 2 + lean[1] * t * h
            z = z0 + t * h + (t > 0) * (tilt[0] * px * sx / 2 + tilt[1] * py * sy / 2 + rnd.uniform(-0.06, 0.06) * h)
            pts.append((x, y, z))
    return pts


def peak_points(cx, cy, rings, apex, seed):
    """rings: (z, half_x, half_y, n, dx, dy) ; apex: list of points."""
    rnd = random.Random(seed)
    pts = []
    for z, hx, hy, n, dx, dy in rings:
        off = rnd.uniform(0, 2 * pi)
        for k in range(n):
            a = off + 2 * pi * k / n + rnd.uniform(-0.25, 0.25)
            j = 1 + rnd.uniform(-0.22, 0.14)
            pts.append((cx + dx + hx * j * cos(a), cy + dy + hy * j * sin(a), z + rnd.uniform(-0.15, 0.15) * (z > 0)))
    return pts + apex


ROCKS = []


def rock(name, bm):
    ob = make_obj(name, bm, ["rock"], "rocks", 30)
    ROCKS.append(ob)
    return ob


# primary: main peak (apex X 1.65) and left peak (apex X -1.95)
# blunt summits: the clouds sit on broad shoulders (concept: 2.45 m wide at the main cloud base, 2.2 m at the left)
# 5-6 points per ring: mid-size planes with hard creases, neither a smooth bell nor a few giant slabs. Planes are
# merged (so they shade flat) and then cut by horizontal loops, so no triangle runs from the tip to the base.
# The top ring sits inside the cloud, so the summit meets the cloud on broad shoulders instead of a neck.
rock(f"{A}_peak_01", hull_bm(peak_points(1.55, 1.4, [
    (-0.15, 3.2, 3.0, 6, 0.0, 0.0),
    (2.6, 2.75, 2.7, 5, 0.05, 0.0),
    (4.9, 2.25, 2.25, 6, 0.0, -0.15),
    (6.6, 1.4, 1.3, 5, -0.1, -0.4),
    (7.25, 0.95, 0.9, 4, -0.1, -0.5),
], [(1.6, 0.8, 7.8)], 11), 6, (1.3, 3.7, 5.8)))
rock(f"{A}_peak_02", hull_bm(peak_points(-1.95, 1.3, [
    (-0.15, 2.5, 2.0, 6, 0.0, 0.0),
    (2.6, 2.15, 1.75, 6, 0.0, 0.0),
    (4.5, 1.5, 1.25, 5, 0.0, 0.0),
    (5.6, 1.1, 0.9, 5, 0.0, 0.0),
    (6.05, 0.85, 0.7, 4, 0.0, 0.0),
], [(-2.0, 1.3, 6.45)], 23), 6, (1.3, 3.5, 5.0)))

# secondary chunks (cx, cy, z0, z1, sx, sy, kwargs); front faces near y -2.5, back at y 3.5
SHELF = dict(taper=0.45, bev=0.4, out_tilt=0.4)  # upper-tier shelf: wedge that grows out of the slope, not a tile on it
CHUNKS = [
    # front left, stepped down to the ground (tops slope down and out via out_tilt)
    (-3.20, -2.55, -0.15, 1.30, 2.7, 2.0, dict(tilt=(0.08, 0))),
    (-3.65, -1.75, -0.15, 2.55, 2.5, 2.4, dict(tilt=(0.10, 0))),
    (-4.55, -0.90, -0.15, 2.20, 1.9, 2.8, dict(tilt=(-0.12, 0.0), lean=(-0.03, 0))),
    (-3.25, -1.15, 1.60, 4.30, 2.7, 2.4, dict(tilt=(0.12, 0))),
    (-2.10, -2.05, -0.15, 3.40, 2.4, 2.3, dict(tilt=(0.10, 0), taper=0.4)),
    # central ledge, two slabs rising to the right
    (-1.30, -1.15, 2.80, 4.75, 2.9, 2.5, dict(tilt=(0.25, 0))),
    (1.00, -0.55, 3.50, 5.35, 2.8, 2.6, dict(tilt=(0.20, 0))),
    # portal block (the tunnel is cut into it); its front stays near planar for the jambs
    (0.00, -1.75, -0.15, 3.70, 3.75, 2.4, dict(taper=0.08, bev=0.12, out_tilt=0.0)),
    # front right: one large stepped mass, heavier than the left
    (2.75, -1.60, 0.60, 3.10, 3.2, 2.6, dict(tilt=(-0.12, 0))),
    (3.85, -2.30, -0.15, 1.45, 2.4, 2.0, dict(tilt=(-0.10, 0))),
    (2.15, -2.75, -0.15, 1.05, 1.9, 1.6, dict(tilt=(0.08, 0))),
    (4.35, -0.90, -0.15, 3.30, 2.9, 2.8, dict(taper=0.45, tilt=(-0.2, 0))),
    (2.60, -1.30, -0.15, 1.20, 1.9, 1.8, {}),
    # back and flanks: two tiers of big blocks of varied size, overlapping their neighbours
    (-3.40, 2.00, -0.15, 2.10, 3.8, 3.0, dict(tilt=(-0.10, 0))),
    (-0.90, 3.00, -0.15, 1.80, 3.6, 2.6, dict(tilt=(0.05, 0))),
    (2.00, 3.10, -0.15, 2.40, 3.9, 2.8, dict(tilt=(-0.06, 0))),
    (4.30, 1.40, -0.15, 2.20, 2.9, 3.4, dict(tilt=(-0.15, 0))),
    (-4.70, 0.50, -0.15, 2.00, 2.3, 2.8, dict(tilt=(0.12, 0))),
    (0.50, 3.00, 2.00, 3.90, 3.7, 2.4, dict(tilt=(0.04, 0))),
    (-2.60, 2.40, 1.80, 3.60, 3.2, 2.3, dict(tilt=(-0.08, 0))),
    (3.20, 1.80, 1.90, 3.80, 2.8, 2.6, dict(tilt=(-0.18, 0))),
    (-4.00, -0.10, 2.00, 3.50, 1.8, 1.9, dict(tilt=(0.14, 0.0))),
    (1.70, 2.80, 3.90, 5.50, 1.85, 1.7, {}),
    (-0.20, 1.70, 2.50, 5.00, 2.6, 2.4, {}),  # saddle between the peaks at the back
    (-0.45, 0.00, 3.60, 5.45, 2.2, 2.4, {}),  # front saddle: fills the valley so the bolt crosses rock, never air
    # mid-size pieces (0.1-0.25 L), clustered at the entrance and the back corners
    (-1.65, -3.05, -0.10, 0.50, 0.95, 0.85, dict(taper=0.3, bev=0.35)),
    (-5.05, -1.90, -0.15, 0.70, 1.6, 1.4, dict(tilt=(-0.1, 0), taper=0.35, bev=0.45)),
    (4.80, -2.15, -0.15, 0.65, 1.5, 1.3, dict(tilt=(0.1, 0), taper=0.35, bev=0.45)),
    (-2.30, 4.05, -0.15, 0.75, 1.6, 1.1, {}),
    (-1.40, 4.10, -0.15, 0.50, 1.05, 0.9, {}),
    (3.95, 3.70, -0.15, 1.25, 1.9, 1.5, dict(tilt=(-0.1, 0))),
    (4.75, 2.85, -0.15, 0.60, 1.1, 1.0, {}),
    (-4.40, 2.95, -0.15, 1.05, 1.7, 1.4, dict(tilt=(0.1, 0))),
    (-1.60, 2.55, 3.40, 4.80, 1.75, 1.5, {}),
    (-0.40, 3.20, 1.40, 2.40, 1.6, 1.3, {}),
    # upper tier: small ledges stepping up the peaks, so no slope shows as one blank face
    (-2.20, 2.40, 4.00, 5.00, 1.5, 1.3, SHELF),
    (-3.20, 1.30, 3.80, 4.90, 1.4, 1.6, SHELF),
    (2.45, -2.95, -0.10, 0.50, 1.05, 0.9, dict(taper=0.3, bev=0.35)),
]
for i, (cx, cy, z0, z1, sx, sy, kw) in enumerate(CHUNKS):
    rock(f"{A}_rock_{i + 1:02d}", hull_bm(chunk_points(cx, cy, z0, z1, sx, sy, 100 + i, **kw)))

vl.update()


def rock_bvh():
    verts, polys = [], []
    for ob in ROCKS:
        mw = ob.matrix_world
        base = len(verts)
        verts += [mw @ v.co for v in ob.data.vertices]
        polys += [[base + i for i in p.vertices] for p in ob.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def front_hit(bvh, x, z):
    loc, nrm, _, _ = bvh.ray_cast(Vector((x, -20.0, z)), Vector((0, 1, 0)), 40.0)
    return loc, nrm


# ---------------------------------------------------------------- tunnel
OPEN = [(-0.98, -0.12), (0.98, -0.12), (1.50, 1.60), (1.05, 2.35), (0.55, 2.58), (0.0, 2.65), (-0.55, 2.58), (-1.05, 2.35), (-1.55, 1.65)]  # CCW (x, z): chevron sides, arched top


def offset_poly(poly, d):
    n = len(poly)
    out = []
    for i in range(n):
        p0, p1, p2 = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        e0, e1 = (p1 - p0).normalized(), (p2 - p1).normalized()
        n0, n1 = Vector((e0.y, -e0.x)), Vector((e1.y, -e1.x))  # outward for CCW
        m = (n0 + n1).normalized()
        out.append(tuple(p1 + m * (d / m.dot(n0))))
    return out


def prism(bm, poly, y0, y1, mat_index=0):
    """Closed prism from a (x, z) polygon, between y0 and y1."""
    a = [bm.verts.new((x, y0, z)) for x, z in poly]
    b = [bm.verts.new((x, y1, z)) for x, z in poly]
    n = len(poly)
    faces = [bm.faces.new(a[::-1]), bm.faces.new(b)]
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
    for f in faces:
        f.material_index = mat_index
    return faces


bvh = rock_bvh()
ys = [front_hit(bvh, x, z)[0].y for x, z in ((0, 3.0), (-1.2, 3.0), (1.2, 3.0), (0, 1.2), (-0.6, 0.6), (0.6, 0.6))]
Y_PORTAL = sorted(ys)[len(ys) // 2]
# the liner mouth and the jambs sit on the frontmost rock around the opening, so no cut rock floor shows ahead of them
Y_FRONT = min(front_hit(bvh, x, z)[0].y for x, z in ((0, 1.2), (-0.6, 0.6), (0.6, 0.6), (-1.3, 1.0), (1.3, 1.0)))
DEPTH, WALL = 5.0, 0.15
y0 = Y_FRONT + 0.03

# liner: a closed cup (front rim ring, inner walls, back wall, outer shell)
bm = bmesh.new()
inner, outer = OPEN, offset_poly(OPEN, WALL)
fi = [bm.verts.new((x, y0, z)) for x, z in inner]
fo = [bm.verts.new((x, y0, z)) for x, z in outer]
# the bore narrows and dips toward the back so the back wall sits low and small: it reads deep, not as a shallow box
bi = [bm.verts.new((x * 0.7, y0 + DEPTH, z * 0.75 - 0.45)) for x, z in inner]
bo = [bm.verts.new((x * 0.7, y0 + DEPTH + WALL, z * 0.75 - 0.45)) for x, z in outer]
n = len(OPEN)
for i in range(n):
    j = (i + 1) % n
    bm.faces.new((fi[i], fi[j], fo[j], fo[i]))
    bm.faces.new((fi[i], bi[i], bi[j], fi[j]))
    bm.faces.new((fo[i], fo[j], bo[j], bo[i]))
bm.faces.new(bi[::-1])
bm.faces.new(bo)
tri_ngons(bm)
liner = make_obj(f"{A}_tunnel_01", bm, ["tunnel"], "tunnel", 35)

bm = bmesh.new()
prism(bm, offset_poly(OPEN, WALL + 0.01), -12.0, y0 + DEPTH + WALL + 0.01)
cutter = make_obj("cutter", bm, ["tunnel"], "tunnel", None)
vl.update()
cut_bvh = BVHTree.FromObject(cutter, bpy.context.evaluated_depsgraph_get())
dg = bpy.context.evaluated_depsgraph_get()


def clean(me, level=2):
    """level 2: merge by distance + dissolve degenerate; 1: dissolve only the edges of zero-area faces; 0: neither."""
    bm = bmesh.new()
    bm.from_mesh(me)
    if level >= 2:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])
    elif level == 1:
        bad = list({e for f in bm.faces if f.calc_area() < 1e-9 for e in f.edges})
        if bad:
            bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bad)
    # drop fragments a cutter shaved off: islands under 0.8 m, of 6 faces or fewer, or under 35% of the main piece
    seen, isles = set(), []
    for f0 in bm.faces[:]:
        if f0 in seen:
            continue
        isl, stack = [], [f0]
        seen.add(f0)
        while stack:
            f = stack.pop()
            isl.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        stack.append(g)
        co = [v.co for f in isl for v in f.verts]
        isles.append((max(max(c[i] for c in co) - min(c[i] for c in co) for i in range(3)), isl))
    big = max(s for s, _ in isles)
    for s, isl in isles:
        if len(isl) <= 6 or s < 0.8 or s < 0.35 * big:
            bmesh.ops.delete(bm, geom=list({v for f in isl for v in f.verts}), context="VERTS")
    tri_ngons(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


def manifold(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    ok = all(e.is_manifold and e.is_contiguous for e in bm.edges) and all(v.is_manifold for v in bm.verts)
    bm.free()
    return ok


def boolean_cut(ob, cutter):
    """MANIFOLD difference; a cut that pinches the result (coincident cutter faces) is retried with the cutter nudged 1-2 cm."""
    before = len(ob.data.vertices)
    old = ob.data
    nudges = [(0, 0, 0), (0, 0.011, 0), (0.013, 0, 0.009), (-0.017, 0.006, 0.012), (0, -0.02, -0.015), (0.025, 0.01, -0.02), (-0.03, -0.01, -0.025)]
    for nudge in nudges:
        cutter.location = nudge
        mod = ob.modifiers.new("cut", "BOOLEAN")
        mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cutter
        vl.update()
        raw = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.remove(mod)
        # merge-by-distance can fuse two near sheets of a valid cut into a pinch: then try the lighter clean levels
        for level in (2, 1, 0):
            me = raw.copy()
            clean(me, level)
            if manifold(me) and min(p.area for p in me.polygons) > 1e-10:
                break
            bpy.data.meshes.remove(me)
            me = None
        bpy.data.meshes.remove(raw)
        if me is not None:
            break
        assert nudge != nudges[-1], f"boolean leaves {ob.name} non-manifold or with zero-area faces"
    cutter.location = (0, 0, 0)
    ob.data = me
    bpy.data.meshes.remove(old)
    assert len(ob.data.vertices) != before, f"boolean did nothing on {ob.name}"


cut_count = 0
for ob in ROCKS:
    if BVHTree.FromObject(ob, dg).overlap(cut_bvh):
        boolean_cut(ob, cutter)
        cut_count += 1
print("TUNNEL CUT", cut_count, "objects, Y_PORTAL", round(Y_PORTAL, 3))
bpy.data.objects.remove(cutter)
vl.update()
bvh = rock_bvh()


# ---------------------------------------------------------------- strips (bolt, jambs)
def strip_samples(path, step, skip):
    """Samples (point, offset_dir) along a polyline in (x, z), mitred at corners.
    No intermediate sample within `skip` of a corner, so the inner side of a sharp zig never folds over."""
    P = [Vector(p) for p in path]
    segs = [(P[i + 1] - P[i]).normalized() for i in range(len(P) - 1)]
    nrm = [Vector((-d.y, d.x)) for d in segs]
    out = [(P[0], nrm[0].copy())]
    for i in range(len(P) - 1):
        L = (P[i + 1] - P[i]).length
        a = skip if i > 0 else 0.0
        b = L - (skip if i < len(P) - 2 else 0.0)
        k = max(1, math.ceil(L / step))
        out += [(P[i] + segs[i] * (L * s / k), nrm[i].copy()) for s in range(1, k) if a < L * s / k < b]
        if i < len(P) - 2:
            m = (nrm[i] + nrm[i + 1]).normalized()
            out.append((P[i + 1], m * min(1.8, 1 / max(0.2, m.dot(nrm[i + 1])))))
    out.append((P[-1], nrm[-1].copy()))
    return out


def strip_bm(path, profile, step, place, skip=0.6):
    """Closed tube along a polyline. profile: (across, lift) pairs; place(x, z, lift) -> 3D point (lift > 0 = toward viewer)."""
    bm = bmesh.new()
    rings = []
    for p, o in strip_samples(path, step, skip):
        rings.append([bm.verts.new(place((p + o * c).x, (p + o * c).y, l)) for c, l in profile])
    n = len(profile)
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], b[k], b[(k + 1) % n], a[(k + 1) % n]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    return bm


# The bolt is projected onto the rock along R, a parallel projection tilted down 22 deg, close to the normal of the
# main peak's face: the channel walls then stand square to the face (a groove from every view, not a view-aligned
# slit), and the solids stay height fields over the plane y = Y0, so they never fold where the stroke crosses rocks.
R = Vector((0.0, 1.0, -0.4)).normalized()
Y0 = -1.0


def surface_place(x, z, lift):
    for dz in (0.0, 0.1, 0.2, 0.3, 0.4):  # the channel's outer lip may overhang a notch in the outline: borrow the depth below
        loc, _, _, _ = bvh.ray_cast(Vector((x, Y0, z - dz)) - R * 30, R, 60.0)
        if loc is not None:
            return loc + Vector((0, 0, dz)) - R * lift
    raise AssertionError(f"bolt leaves the rock at {x:.2f},{z:.2f}")


def to_plane(x, z):
    """(x, z) on the front view -> the point on the plane y = Y0 whose projection along R lands there."""
    zp = z
    for _ in range(4):
        zp -= surface_place(x, zp, 0.0).z - z
    return (x, zp)


def bolt_outline(path, w, max_mitre=2.0):
    """Closed CCW (x, z) outline of a zigzag stroke: true mitres on the inner side of each turn, and a flat cut on
    the outer side where the mitre would spike (the concept's zig tips end square)."""
    P = [Vector(p) for p in path]
    d = [(P[i + 1] - P[i]).normalized() for i in range(len(P) - 1)]
    n = [Vector((-v.y, v.x)) for v in d]
    left, right = [P[0] + n[0] * w / 2], [P[0] - n[0] * w / 2]
    for i in range(1, len(P) - 1):
        m = (n[i - 1] + n[i]).normalized()
        k = 1 / m.dot(n[i])
        inner_left = d[i - 1].x * d[i].y - d[i - 1].y * d[i].x > 0  # left turn: the left side is the inside
        inner, outer = (left, right) if inner_left else (right, left)
        s = 1 if inner_left else -1
        inner.append(P[i] + m * (s * k * w / 2))
        if k > max_mitre:
            outer += [P[i] - n[i - 1] * (s * w / 2), P[i] - n[i] * (s * w / 2)]
        else:
            outer.append(P[i] - m * (s * k * w / 2))
    left.append(P[-1] + n[-1] * w / 2)
    right.append(P[-1] - n[-1] * w / 2)
    poly = left + right[::-1]
    if sum(a.x * b.y - b.x * a.y for a, b in zip(poly, poly[1:] + poly[:1])) < 0:
        poly.reverse()
    return [tuple(p) for p in poly]


def inside(pt, poly):
    x, z = pt
    c = False
    for (x0, z0), (x1, z1) in zip(poly, poly[1:] + poly[:1]):
        if (z0 > z) != (z1 > z) and x < x0 + (z - z0) * (x1 - x0) / (z1 - z0):
            c = not c
    return c


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (a + ab * t - p).length


def bevel_solid(outer, inner, top_l, bot_l, step=0.25):
    """Height-field solid over the `outer` (x, z) outline with a bevel band down to the `inner` outline; both caps
    follow the rock along R, so the solid never folds, whatever rocks the outline crosses.
    top_l / bot_l: (lift on the outer ring, lift inside the inner ring) for the front and back caps, so one cap can step
    across the band (a channel's 45 deg walls, a strip's chamfer) while the other stays flat."""
    floor, lip = inner, outer
    pts = []
    for poly in (lip, floor):
        for a, b in zip(poly, poly[1:] + poly[:1]):
            a, b = Vector(a), Vector(b)
            k = max(1, math.ceil((b - a).length / step))
            pts += [a + (b - a) * (s / k) for s in range(k)]
    nl = sum(max(1, math.ceil((Vector(b) - Vector(a)).length / step)) for a, b in zip(lip, lip[1:] + lip[:1]))
    nf = len(pts) - nl
    edges = [(nl + i, nl + (i + 1) % nf) for i in range(nf)]  # the floor outline is a constraint inside the lip face
    xs, zs = [p[0] for p in floor], [p[1] for p in floor]
    x = min(xs) + step / 2
    while x < max(xs):
        z = min(zs) + step / 2
        while z < max(zs):
            p = Vector((x, z))
            if inside((x, z), floor) and min(seg_dist(p, Vector(a), Vector(b)) for a, b in zip(floor, floor[1:] + floor[:1])) > step * 0.4:
                pts.append(p)
            z += step
        x += step
    vs, _, fs, orig, *_ = mathutils.geometry.delaunay_2d_cdt(pts, edges, [list(range(nl))], 1, 1e-6)
    on_lip = {i for i, o in enumerate(orig) if o and min(o) < nl}
    bm = bmesh.new()
    used = sorted({i for f in fs for i in f})
    top = {i: bm.verts.new(surface_place(vs[i].x, vs[i].y, top_l[0] if i in on_lip else top_l[1])) for i in used}
    bot = {i: bm.verts.new(surface_place(vs[i].x, vs[i].y, bot_l[0] if i in on_lip else bot_l[1])) for i in used}
    count = {}
    for f in fs:
        for a, b in zip(f, f[1:] + f[:1]):
            count[frozenset((a, b))] = count.get(frozenset((a, b)), 0) + 1
    for f in fs:
        bm.faces.new([top[i] for i in f])
        bm.faces.new([bot[i] for i in reversed(f)])
        for a, b in zip(f, f[1:] + f[:1]):
            if count[frozenset((a, b))] == 1:
                bm.faces.new((top[b], top[a], bot[a], bot[b]))
    tri_ngons(bm)
    return bm


# signature bolt: one zigzag outline cut into every rock it crosses as a channel with 45 deg bevelled walls (the
# concept's orange rim); inside it a raised, chamfered glowing strip whose crest sits flush with the rock and catches
# a highlight, so the bolt reads as a band, not a crack, in gray clay
BOLT = [(1.60, 6.95), (0.60, 6.20), (1.85, 6.33), (-0.97, 4.43), (0.05, 4.37), (1.40, 3.50), (1.15, 2.62)]
BW = 0.46  # concept stroke width, 46 px
outline = bolt_outline([to_plane(*p) for p in BOLT], BW)
make_obj(f"{A}_bolt_01", bevel_solid(offset_poly(outline, -0.02), offset_poly(outline, -0.11), (-0.16, 0.02), (-0.6, -0.6), step=0.65), ["glow"], "bolt", 35)
bolt_cut = make_obj("bolt_cutter", bevel_solid(offset_poly(outline, 0.14), outline, (0.6, 0.6), (0.04, -0.34)), ["glow"], "bolt", None)
vl.update()
dg = bpy.context.evaluated_depsgraph_get()
cut_bvh = BVHTree.FromObject(bolt_cut, dg)
for ob in ROCKS:
    if BVHTree.FromObject(ob, dg).overlap(cut_bvh):
        boolean_cut(ob, bolt_cut)
        print("BOLT CUT", ob.name)
bpy.data.objects.remove(bolt_cut)
vl.update()
bvh = rock_bvh()


def plane_place(y_face):
    return lambda x, z, lift: Vector((x, y_face - lift, z))


JW = 0.42
JAMBS = [
    [(-1.17, -0.05), (-1.76, 1.65), (-1.12, 2.62)],
    [(1.12, 2.62), (1.71, 1.60), (1.17, -0.05)],
]
for i, path in enumerate(JAMBS):
    prof = [(JW / 2 + 0.06, -0.2), (JW / 2, 0.2), (-JW / 2, 0.2), (-JW / 2 - 0.06, -0.2)]
    make_obj(f"{A}_jamb_{i + 1:02d}", strip_bm(path, prof, 0.9, plane_place(Y_FRONT)), ["glow"], "bolt", 35)


# ---------------------------------------------------------------- sign
def box(bm, c, s, mi, bev=0.02):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    for v in vs:
        v.co = Vector((c[0] + v.co.x * s[0], c[1] + v.co.y * s[1], c[2] + v.co.z * s[2]))
    edges = list({e for v in vs for e in v.link_edges})
    faces = list({f for v in vs for f in v.link_faces})
    if bev:
        res = bmesh.ops.bevel(bm, geom=vs + edges, offset=bev, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
        faces += res["faces"]
    for f in set(faces):
        if f.is_valid:
            f.material_index = mi
    return faces


def ball(bm, c, r, mi):
    res = bmesh.ops.create_uvsphere(bm, u_segments=4, v_segments=3, radius=r)
    for v in res["verts"]:
        v.co += Vector(c)
        for f in v.link_faces:
            f.material_index = mi


SX, SY = -0.05, Y_PORTAL - 0.02  # sign centre x, back plane y
bm = bmesh.new()
WOOD, DARK, ICON, GLOW, METAL = range(5)
t = 0.18
# lower board + framing rails + posts (the frame stands 0.1 proud of the board)
box(bm, (SX, SY - t / 2, 2.91), (2.36, t, 0.6), WOOD)
box(bm, (SX, SY - 0.14, 3.21), (2.5, 0.28, 0.14), DARK)
box(bm, (SX, SY - 0.14, 2.62), (2.5, 0.28, 0.14), DARK)
for sx in (-1.2, 1.2):
    box(bm, (SX + sx, SY - 0.15, 2.92), (0.18, 0.3, 0.84), DARK)
# upper pediment board + side posts
prism(bm, [(SX - 1.0, 3.28), (SX + 1.0, 3.28), (SX + 1.0, 3.86), (SX, 4.08), (SX - 1.0, 3.86)], SY - 0.02, SY - 0.02 - t, WOOD)
prism(bm, [(SX - 1.06, 3.80), (SX, 4.04), (SX + 1.06, 3.80), (SX + 1.06, 3.92), (SX, 4.16), (SX - 1.06, 3.92)][::-1], SY - 0.01, SY - 0.29, DARK)
for sx in (-1.03, 1.03):
    box(bm, (SX + sx, SY - 0.15, 3.6), (0.15, 0.28, 0.76), DARK)
# raised icons: mushroom (cream), hourglass and dashes (glow)
cap = [(SX + 0.26 * cos(a), 3.64 + 0.17 * sin(a)) for a in [radians(d) for d in range(0, 181, 30)]]
prism(bm, cap, SY - 0.17, SY - 0.27, ICON)
prism(bm, [(SX - 0.06, 3.40), (SX + 0.06, 3.40), (SX + 0.045, 3.64), (SX - 0.045, 3.64)], SY - 0.17, SY - 0.26, ICON)
hx, hz = SX - 0.82, 2.91
prism(bm, [(hx - 0.11, hz - 0.2), (hx + 0.11, hz - 0.2), (hx + 0.02, hz), (hx + 0.11, hz + 0.2), (hx - 0.11, hz + 0.2), (hx - 0.02, hz)], SY - 0.15, SY - 0.24, GLOW)
for k in range(4):
    box(bm, (SX - 0.38 + k * 0.34, SY - 0.2, 2.92), (0.18, 0.08, 0.05), GLOW, bev=0)
for p in [(-1.2, 3.21), (1.2, 3.21), (-1.2, 2.62), (1.2, 2.62), (-1.03, 3.3), (1.03, 3.3), (-1.03, 3.92), (1.03, 3.92)]:
    ball(bm, (SX + p[0], SY - 0.31, p[1]), 0.05, METAL)
tri_ngons(bm)
make_obj(f"{A}_sign_01", bm, ["wood", "wood_dark", "icon", "glow", "metal"], "sign", 35)


# ---------------------------------------------------------------- lanterns
def cone(bm, c, r0, r1, z0, z1, segs, mi):
    a = [bm.verts.new((c[0] + r0 * cos(2 * pi * k / segs), c[1] + r0 * sin(2 * pi * k / segs), z0)) for k in range(segs)]
    fs = [bm.faces.new(a[::-1])]
    if r1 > 0:
        b = [bm.verts.new((c[0] + r1 * cos(2 * pi * k / segs), c[1] + r1 * sin(2 * pi * k / segs), z1)) for k in range(segs)]
        fs.append(bm.faces.new(b))
        fs += [bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k])) for k in range(segs)]
    else:
        tip = bm.verts.new((c[0], c[1], z1))
        fs += [bm.faces.new((a[k], a[(k + 1) % segs], tip)) for k in range(segs)]
    for f in fs:
        f.material_index = mi


for i, lx in enumerate((-0.82, 0.68)):
    bm = bmesh.new()
    ly = SY - 0.42
    c = (lx, ly)
    box(bm, (lx, (SY + ly) / 2 - 0.02, 2.52), (0.05, 0.5, 0.05), 0, bev=0)  # bracket arm from the sign rail
    box(bm, (lx, ly, 2.45), (0.03, 0.03, 0.14), 0, bev=0)          # hanger rod
    cone(bm, c, 0.05, 0.05, 2.33, 2.40, 6, 0)                       # ring
    cone(bm, c, 0.19, 0.0, 2.18, 2.34, 6, 0)                        # roof
    cone(bm, c, 0.12, 0.12, 1.74, 2.18, 6, 1)                       # glowing pane core
    for k in range(6):                                              # frame posts on the hexagon corners
        a = 2 * pi * k / 6
        box(bm, (lx + 0.13 * cos(a), ly + 0.13 * sin(a), 1.96), (0.035, 0.035, 0.46), 0, bev=0)
    cone(bm, c, 0.17, 0.15, 1.66, 1.75, 6, 0)                       # base
    cone(bm, c, 0.07, 0.0, 1.66, 1.56, 6, 0)                        # finial
    tri_ngons(bm)
    make_obj(f"{A}_lantern_{i + 1:02d}", bm, ["metal", "glow"], "lanterns", 35)


# ---------------------------------------------------------------- grass
def tuft(seed, base, scale=1.0):
    rnd = random.Random(seed)
    bm = bmesh.new()
    nb = 5
    for b in range(nb):
        a = 2 * pi * b / nb + rnd.uniform(-0.4, 0.4)
        out = Vector((cos(a), sin(a), 0))
        side = Vector((-sin(a), cos(a), 0))
        L = scale * rnd.uniform(0.38, 0.55)
        w = scale * 0.11
        root = Vector(base) + out * 0.05 * scale
        rows = []
        for r, tt in enumerate((0.0, 0.35, 0.7)):
            ctr = root + out * (L * 0.55 * tt * tt) + Vector((0, 0, L * tt))
            ww = w * (1 - 0.55 * tt)
            rows.append((bm.verts.new(ctr - side * ww), bm.verts.new(ctr + side * ww)))
        tip = bm.verts.new(root + out * L * 0.6 + Vector((0, 0, L * 0.92)))
        for r0, r1 in zip(rows, rows[1:]):
            bm.faces.new((r0[0], r0[1], r1[1], r1[0]))
        bm.faces.new((rows[-1][0], rows[-1][1], tip))
    return bm


def top_spot(x, z):
    for yy in [k * 0.1 - 4.0 for k in range(70)]:
        loc, nrm, _, _ = bvh.ray_cast(Vector((x, yy, z + 0.8)), Vector((0, 0, -1)), 1.6)
        if loc is not None and nrm.z > 0.55:
            return loc
    raise AssertionError(f"no top surface near {x},{z}")


def ground_spot(x):
    loc, _ = front_hit(bvh, x, 0.15)
    return Vector((x, loc.y - 0.12, 0.0))


spots = [top_spot(-3.45, 4.3), top_spot(-1.3, 5.0), top_spot(-3.45, 2.6), ground_spot(-2.55),
         top_spot(2.7, 3.2), top_spot(3.95, 1.5), ground_spot(2.0)]
for i, p in enumerate(spots):
    make_obj(f"{A}_grass_{i + 1:02d}", tuft(300 + i, p - Vector((0, 0, 0.03)), 1.35 if i % 3 else 1.6), ["grass"], "grass", None)


# ---------------------------------------------------------------- clouds (round low-poly, one merged mesh each)
def cloud(name, lobes, box_min, box_max, tris, seed):
    mb = bpy.data.metaballs.new(name + "mb")
    mb.resolution = mb.render_resolution = 0.06
    mb.threshold = 0.6
    rnd = random.Random(seed)
    for x, y, z, r in lobes:
        e = mb.elements.new()
        e.co = (x, y, z)
        e.radius = r * 1.55
    mo = bpy.data.objects.new(name.replace("_", "") + "mb", mb)
    sc.collection.objects.link(mo)
    vl.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mo.evaluated_get(dg))
    bpy.data.objects.remove(mo)
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    zs = [v.co.z for v in bm.verts]
    zmin, zmax = min(zs), max(zs)
    cut = zmin + 0.22 * (zmax - zmin)  # flat underside
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, cut), plane_no=(0, 0, 1), clear_inner=True)
    bnd = [e for e in bm.edges if e.is_boundary]
    bmesh.ops.holes_fill(bm, edges=bnd, sides=0)
    tri_ngons(bm)
    lo = Vector([min(v.co[i] for v in bm.verts) for i in range(3)])
    hi = Vector([max(v.co[i] for v in bm.verts) for i in range(3)])
    for v in bm.verts:
        v.co = Vector([box_min[i] + (v.co[i] - lo[i]) / (hi[i] - lo[i]) * (box_max[i] - box_min[i]) for i in range(3)])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    d = ob.modifiers.new("dec", "DECIMATE")
    d.ratio = min(1.0, tris / len(me.polygons))
    vl.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bm = bmesh.new()
    bm.from_mesh(me2)
    bpy.data.meshes.remove(me2)
    bottom = min(v.co.z for v in bm.verts)
    for v in bm.verts:  # vary plane sizes; keep the underside flat
        j = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.035
        if v.co.z < bottom + 1e-3:
            j.z = 0
        v.co += j
    tri_ngons(bm)
    return make_obj(name, bm, ["cloud"], "clouds", 20)


cloud(f"{A}_cloud_01", [
    (-0.35, 0.5, 7.2, 0.45), (0.25, 0.4, 7.5, 0.6), (0.95, 0.5, 7.85, 0.72), (1.75, 0.45, 7.8, 0.68),
    (2.45, 0.5, 7.5, 0.55), (3.05, 0.55, 7.25, 0.42), (1.3, 0.5, 7.2, 0.65),
    (0.6, 1.2, 7.4, 0.55), (1.6, 1.2, 7.5, 0.6), (2.5, 1.1, 7.3, 0.5), (1.2, -0.2, 7.3, 0.5), (2.2, -0.2, 7.25, 0.45),
], (-0.80, -0.35, 6.85), (3.47, 2.00, 8.60), 240, 1)
cloud(f"{A}_cloud_02", [
    (-3.25, 1.2, 5.9, 0.4), (-2.6, 1.1, 6.25, 0.55), (-1.95, 1.2, 6.35, 0.55), (-1.3, 1.2, 6.05, 0.45),
    (-2.3, 1.8, 6.0, 0.45), (-2.2, 0.6, 5.95, 0.45),
], (-3.65, 0.4, 5.55), (-0.80, 2.3, 7.00), 180, 2)
loc, _ = front_hit(bvh, 2.9, 5.75)
cy = loc.y - 0.5
cloud(f"{A}_cloud_03", [
    (2.35, cy, 5.65, 0.3), (2.95, cy, 5.85, 0.4), (3.5, cy, 5.65, 0.3), (2.9, cy + 0.35, 5.7, 0.3),
], (2.03, cy - 0.5, 5.40), (3.80, cy + 0.55, 6.27), 110, 3)


# ---------------------------------------------------------------- delivery: shading, UVs, origins, hierarchy
meshes = [o for o in sc.objects if o.type == "MESH"]
for ob in meshes:
    me = ob.data
    me.shade_smooth()
    if STYLE.get(ob.name) is not None:
        me.set_sharp_from_angle(angle=radians(STYLE[ob.name]))

bpy.ops.object.select_all(action="DESELECT")
for ob in meshes:
    ob.select_set(True)
vl.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

for ob in meshes:
    co = [v.co for v in ob.data.vertices]
    lo = Vector([min(c[i] for c in co) for i in range(3)])
    hi = Vector([max(c[i] for c in co) for i in range(3)])
    pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z if "lantern" in ob.name else lo.z))
    ob.data.transform(__import__("mathutils").Matrix.Translation(-pivot))
    ob.location = pivot
    ob.parent = root

bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backup next to the deliverable
bpy.ops.wm.save_as_mainfile(filepath=OUT)
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
print("BUILD OK", len(meshes), "meshes", tris, "tris ->", OUT)
