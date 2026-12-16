"""Thunderpeak: stylized faceted mountain landmark with bolt, tunnel, sign, lanterns, clouds, grass.

Run: blender -b --factory-startup --python build_thunderpeak.py
Rebuilds from an empty scene and saves thunderpeak.blend next to this script.
World: 1 unit = 1 m, ground z = 0, front = -Y. Concept px -> world: x = (px-764)/100, z = (920-py)/100.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index("--python") + 1]))
OUT = os.path.join(HERE, "thunderpeak.blend")
P = "thunderpeak_"
rad = math.radians

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------------------------------------------------------- structure
root = bpy.data.objects.new(P + "root", None)
scene.collection.objects.link(root)
COLL = {}
for c in ("rocks", "clouds", "fx", "tunnel", "sign", "lanterns", "grass"):
    COLL[c] = bpy.data.collections.new(P + c)
    scene.collection.children.link(COLL[c])


def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(P + name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.85
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


MAT = {
    "rock": mat("rock", (0.28, 0.22, 0.62)),
    "glow": mat("glow", (1.0, 0.78, 0.12), 4.0),
    "cloud": mat("cloud", (0.93, 0.9, 0.97)),
    "wood": mat("wood", (0.36, 0.18, 0.08)),
    "wood_dark": mat("wood_dark", (0.22, 0.1, 0.04)),
    "metal": mat("metal", (0.55, 0.35, 0.18)),
    "cream": mat("cream", (0.98, 0.88, 0.7)),
    "dark": mat("tunnel_dark", (0.05, 0.02, 0.02)),
    "grass": mat("grass", (0.95, 0.75, 0.08)),
}
# style -> sharp angle (deg); None = smooth, no sharp edges
STYLE = {"hard": 30, "round": 20}
META = {}  # obj name -> (material keys per island-agnostic, style)


def make_obj(name, bm, coll, mats, style="hard"):
    me = bpy.data.meshes.new(P + name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(P + name, me)
    COLL[coll].objects.link(o)
    for k in mats:
        me.materials.append(MAT[k])
    META[o.name] = style
    return o


def hull(bm, pts):
    vs = [bm.verts.new(p) for p in pts]
    r = bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=list({g for g in r["geom_interior"] + r["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=rad(5), verts=bm.verts[:], edges=bm.edges[:])
    return bm


def ring_pts(rng, z, rx, ry, cx, cy, n, jit, jz=0.0, tilt=(0, 0)):
    a0 = rng.uniform(0, 2 * math.pi)
    out = []
    for k in range(n):
        a = a0 + 2 * math.pi * k / n + rng.uniform(-0.3, 0.3) * math.pi / n
        r = 1 + rng.uniform(-jit, jit)
        x, y = cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)
        out.append((x, y, max(0.0, z + rng.uniform(-jz, jz) + tilt[0] * x + tilt[1] * y) if z > 0 else z))
    return out


AXIS = Vector((0.4, 1.3))  # mountain centre in plan: chunks lean into it and their tops slope away from it


def block(name, x, y, z0, sx, sy, sz, seed, lean_k=0.1, cham=0.88, tilt_k=0.36):
    """Slab ledge: faceted near-vertical sides, a chamfered rim and a flat top tilted slightly away from the mountain."""
    rng = random.Random(seed)
    rx, ry = sx / 2, sy / 2
    d = AXIS - Vector((x, y))
    d = d.normalized() if d.length > 0.3 else Vector((0, 0))
    lean = d * sz * lean_k
    tilt = tuple(d * tilt_k)  # default ~20 deg, top rises toward the mountain
    rim = min(0.3, sz * 0.1)  # single narrow chamfer band: flat, light-catching tops
    # base ring -> mid ring -> rim ring: near-straight sides broken into a few large planes
    pts = ring_pts(rng, 0, rx, ry, 0, 0, 6, 0.1)
    h1 = rng.uniform(0.35, 0.55)
    pts += ring_pts(rng, sz * h1, rx * 0.98, ry * 0.98, lean.x * h1, lean.y * h1, 6, 0.06, sz * 0.04)
    pts += ring_pts(rng, sz - rim, rx * 0.95, ry * 0.95, lean.x, lean.y, 7, 0.1, rim * 0.25, tilt)
    pts += ring_pts(rng, sz, rx * cham, ry * cham, lean.x, lean.y, 6, 0.12, rim * 0.15, tilt)
    o = make_obj(name, hull(bmesh.new(), pts), "rocks", ["rock"])
    o.location = (x, y, z0)
    return o


def peak(name, x, y, rings, tip, seed):
    """rings: (z, rx, ry, cx, cy, n); tip: (tx, ty, h) relative to base centre."""
    rng = random.Random(seed)
    pts = []
    for z, rx_, ry_, cx, cy, n in rings:
        pts += ring_pts(rng, z, rx_, ry_, cx, cy, n, 0.13, 0.15 if z else 0)
    pts.append(tip)
    o = make_obj(name, hull(bmesh.new(), pts), "rocks", ["rock"])
    o.location = (x, y, 0)
    return o


def prism(poly, y0, y1, back=None):
    """Closed prism from a CCW (seen from front) XZ polygon, front face at y0, back at y1 (optionally a different back polygon)."""
    bm = bmesh.new()
    f = [bm.verts.new((px, y0, pz)) for px, pz in poly]
    b = [bm.verts.new((px, y1, pz)) for px, pz in (back or poly)]
    bm.faces.new(f[::-1])
    bm.faces.new(b)
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[i], f[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def offset_line(pts, d):
    """Mitred offset of an open XZ polyline by d (positive = left of travel direction)."""
    out = []
    for i, p in enumerate(pts):
        dirs = []
        if i > 0:
            dirs.append((p - pts[i - 1]).normalized())
        if i < len(pts) - 1:
            dirs.append((pts[i + 1] - p).normalized())
        nrm = [Vector((-t.y, t.x)) for t in dirs]
        m = sum(nrm, Vector((0, 0))).normalized()
        out.append(p + m * d / max(0.6, m.dot(nrm[0])))  # mitre capped at 1.67x so sharp zigzag corners stay on the mass
    return out


RAY = Vector((0, math.cos(rad(10)), -math.sin(rad(10))))  # concept camera looks ~10 deg down


def px2w(px, py):
    return Vector(((px - 764) / 100, (920 - py) / 100))


def project(bvh, p2):
    """Surface point seen at concept position p2 (x, z): pitched front ray through (x, -1, z)."""
    hit, nrm, _, _ = bvh.ray_cast(Vector((p2.x, -1, p2.y)) - RAY * 40, RAY)
    return hit, nrm


def path_samples(path, step, margin):
    """Corners plus interior samples kept `margin` from the corners, so mitred offsets never fold."""
    out = [path[0]]
    for a, b in zip(path, path[1:]):
        seg = (b - a).length
        inner = seg - 2 * margin
        if inner > 0:
            n = max(1, math.ceil(inner / step))
            out += [a.lerp(b, (margin + inner * k / n) / seg) for k in range(n + 1)]
        out.append(b)
    return out


def strip_rows(path_px, width, bvh, step=0.12, margin=0.6):
    """Project the two mitred edges of a polyline onto bvh. One continuous piece: where the surface steps,
    the strip folds over the step edge like paint, so the stroke never breaks in the front view."""
    pts = [p if isinstance(p, Vector) else px2w(*p) for p in path_px]  # concept px, or world (x, z) Vectors
    path = path_samples(pts, step, margin)
    L, R = offset_line(path, width / 2), offset_line(path, -width / 2)
    corners = {tuple(p) for p in pts}
    rows, keep = [], []
    for i, (a, b) in enumerate(zip(L, R)):
        ha, na = project(bvh, a)
        hb, nb = project(bvh, b)
        assert ha is not None and hb is not None, f"stroke leaves the surface at {tuple(a)}"
        rows.append((ha, na, hb, nb))
        keep.append(tuple(path[i]) in corners)
    # drop rows inside flat spans: keep corners and both sides of every facet change
    for i in range(1, len(rows)):
        if rows[i][1].angle(rows[i - 1][1]) > rad(6) or rows[i][3].angle(rows[i - 1][3]) > rad(6):
            keep[i] = keep[i - 1] = True
    return [[r for r, k in zip(rows, keep) if k]]


def strip_bm(pieces, up, down, flare=0.0, taper=0.0, ridge=0.0):
    """Closed strip solids following the surface: top at +up toward the concept camera, bottom at -down.
    Offsetting along the view ray (not the facet normal) keeps every row's offset parallel where the stroke folds
    over a step edge (facet normals there would splay the strip into spikes), and lets no neighbouring chunk corner
    poke over it. flare/taper move the top/bottom edges out/in by that fraction of the width (bevelled channel
    walls). ridge > 0 adds a raised centre line: a two-plane roof that shades light/dark along the stroke."""
    bm = bmesh.new()
    n = -RAY
    for rows_ in pieces:
        rows = []
        for ha, _, hb, _ in rows_:
            w = hb - ha
            rows.append([bm.verts.new(v) for v in (ha - w * flare + n * up, ha + w * taper - n * down,
                                                   hb + w * flare + n * up, hb - w * taper - n * down,
                                                   (ha + hb) / 2 + n * (up + ridge))])
        top = (lambda r: [(r[0], r[4]), (r[4], r[2])]) if ridge else (lambda r: [(r[0], r[2])])
        for a, b in zip(rows, rows[1:]):
            for (a0, a1), (b0, b1) in zip(top(a), top(b)):
                bm.faces.new((a0, b0, b1, a1))
            for q in ((a[1], a[3], b[3], b[1]), (a[0], a[1], b[1], b[0]), (a[2], b[2], b[3], a[3])):
                bm.faces.new(q)
        for r, s in ((rows[0], 1), (rows[-1], -1)):  # end caps
            cap = [r[0], r[4], r[2], r[3], r[1]] if ridge else [r[0], r[2], r[3], r[1]]
            bm.faces.new(cap[::s])
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def bvh_of(objs):
    bpy.context.view_layer.update()
    bm = bmesh.new()
    for o in objs:
        t = bmesh.new()
        t.from_mesh(o.data)
        t.transform(o.matrix_world)
        me = bpy.data.meshes.new("_tmp")
        t.to_mesh(me)
        t.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    return tree


def clean_bm(me):
    """Post-boolean cleanup -> bmesh: weld, drop degenerates, triangulate ngons, re-pair flat tris into quads."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    # an ngon whose two corners are already joined by an outside edge would get that edge as a diagonal
    # (-> 4-face edge); a centre vertex triangulates it without diagonals
    chord = [f for f in ngons if any(e not in f.edges and all(w in f.verts for w in e.verts) for v in f.verts for e in v.link_edges)]
    if chord:
        bmesh.ops.poke(bm, faces=chord)
        ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
        # pair the fan triangles of each flat facet back into quads: one quad strip per facet reads cleaner in wire
        bmesh.ops.join_triangles(bm, faces=[f for f in bm.faces if len(f.verts) == 3],
                                 angle_face_threshold=rad(3), angle_shape_threshold=rad(60))
    # a boolean can leave a zero-volume fold: two faces on the same verts, opposite winding; they cancel out
    seen, fold = {}, []
    for f in bm.faces:
        k = frozenset(v.index for v in f.verts)
        if k in seen:
            fold += [f, seen.pop(k)]
        else:
            seen[k] = f
    if fold:
        bmesh.ops.delete(bm, geom=fold, context="FACES_ONLY")
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context="VERTS")
    # two cut-off rock regions touching at one vertex (bowtie): give each fan its own vertex
    for v in [v for v in bm.verts if not v.is_manifold and all(e.is_manifold for e in v.link_edges)]:
        bmesh.utils.vert_separate(v, [])
    return bm


def bad_edges(bm):
    return sum(1 for e in bm.edges if not e.is_boundary and (not e.is_manifold or not e.is_contiguous))


def non_manifold(me):
    """Non-manifold edges left after the delivery cleanup (welding can pinch a boolean sliver)."""
    bm = clean_bm(me)
    n = bad_edges(bm) + sum(1 for e in bm.edges if e.is_boundary) + sum(1 for v in bm.verts if not v.is_manifold)
    bm.free()
    return n


def boolean_diff(target, cutter):
    """MANIFOLD difference; a result with a pinched (non-manifold) edge is retried with the cutter nudged off the coincidence."""
    n0 = len(target.data.vertices)
    m = target.modifiers.new("cut", "BOOLEAN")
    m.operation, m.solver, m.object = "DIFFERENCE", "MANIFOLD", cutter
    loc0 = cutter.location.copy()
    nudges = [(0, 0, 0), (0.01, 0, 0), (-0.01, 0, 0.01), (0, 0.01, -0.01), (0.02, -0.01, 0), (-0.02, 0.01, 0.02),
              (0.03, 0.02, -0.02), (-0.03, -0.02, 0.03), (0.04, 0, 0.04), (-0.04, 0.03, -0.03),
              (0.06, -0.03, 0.05), (-0.07, 0.04, -0.05), (0.09, 0.05, -0.07), (-0.1, -0.06, 0.08)]
    for k in nudges:
        cutter.location = loc0 + Vector(k)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(target.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        if not non_manifold(me):
            break
        bpy.data.meshes.remove(me)
    else:
        cbm = bmesh.new()
        cbm.from_mesh(cutter.data)
        cut_bad = bad_edges(cbm) + sum(1 for e in cbm.edges if e.is_boundary)
        cbm.free()
        raise AssertionError(f"boolean leaves {target.name} non-manifold (cutter {cutter.name} bad edges: {cut_bad})")
    cutter.location = loc0
    target.modifiers.remove(m)
    old = target.data
    target.data = me
    me.name = old.name
    bpy.data.meshes.remove(old)
    if len(me.vertices) == n0:
        print("GRAZE", target.name)  # BVH overlap at a single touching face: nothing to cut


def overlaps(a, b):
    """True when the two surfaces actually intersect (bbox overlap alone is too loose for hulls)."""
    return bool(bvh_of([a]).overlap(bvh_of([b])))


# ---------------------------------------------------------------- primary: peaks
peaks = [
    peak("peak_01", 1.1, 1.0,
         [(0, 3.6, 3.0, 0, 0, 7), (2.4, 2.9, 2.5, 0.05, 0, 6), (4.7, 2.0, 1.75, 0.1, -0.05, 6), (6.3, 1.32, 1.15, 0.12, -0.1, 5),
          (7.3, 0.95, 0.85, 0.2, -0.1, 5)],  # still ~2 m wide where it enters the cloud, as in the concept: no stalk
         (0.3, -0.12, 8.45), 11),  # 5-7 verts per ring: facets meet at > 30 deg, so the pyramid planes stay crisp
    peak("peak_02", -2.05, 1.6,
         [(0, 2.7, 2.3, 0, 0, 6), (2.0, 2.4, 2.0, 0.03, 0, 6), (4.0, 1.75, 1.5, 0.06, -0.05, 5), (5.4, 0.95, 0.85, 0.08, -0.08, 5)],
         (0.1, -0.1, 7.1), 23),  # broad shoulders like the concept, tip inside the left cloud
]

# ---------------------------------------------------------------- secondary: rock chunks
# x, y, z0, sx, sy, sz, seed, lean_k (lean into the mountain, fraction of height)
# Three terraces wrap the whole mountain: base slabs (top 1.3-2 m), mid tier (2.6-3.6 m), upper tier (4.2-5.4 m).
CHUNKS = [
    # front
    (0.0, -0.9, 0, 4.2, 3.0, 4.7, 101, 0.04),  # front centre, hosts the tunnel and sign
    (-2.45, -0.9, 0, 3.0, 3.4, 3.4, 102, 0.16),  # front left
    (2.45, -0.85, 0, 3.0, 3.4, 3.3, 103, 0.16),  # front right
    (-0.9, -0.1, 1.6, 3.8, 2.8, 3.1, 104, 0.1),  # ramp to main peak (upper tier)
    (2.5, -0.3, 1.4, 3.2, 2.8, 4.2, 105, 0.1),  # right shoulder (upper tier)
    # left terraces
    (-3.4, 0.0, 0.4, 2.8, 3.6, 3.6, 106, 0.16),  # left upper
    (-4.2, -0.7, 0, 2.6, 3.4, 2.6, 107, 0.16),  # left mid
    (-3.3, -2.0, 0, 3.4, 2.6, 1.6, 108, 0.1),  # left front base corner
    (-4.7, 0.0, 0, 2.2, 3.0, 2.6, 109, 0.1),  # far left mid
    # right terraces
    (3.4, 0.7, 1.0, 2.8, 3.2, 3.7, 110, 0.16),  # right upper
    (4.15, -0.2, 0, 2.4, 3.0, 3.4, 111, 0.16),  # right mid
    (3.5, -1.9, 0, 3.3, 2.6, 1.9, 112, 0.1),  # right front base corner
    # back base slabs
    (-1.6, 4.0, 0, 3.6, 2.4, 1.9, 113, 0.1),
    (2.4, 4.2, 0, 3.8, 2.4, 2.0, 114, 0.1),
    (-4.0, 2.9, 0, 3.0, 2.8, 1.8, 115, 0.1),
    (4.4, 2.9, 0, 2.8, 2.8, 1.9, 116, 0.1),
    # back mid tier
    (-1.8, 2.9, 0.6, 3.4, 2.4, 2.8, 117, 0.1),
    (2.2, 3.0, 0.6, 3.6, 2.4, 3.0, 118, 0.1),
    (0.3, 3.5, 0, 3.0, 2.0, 3.2, 119, 0.1),
    # upper tier around the peaks
    (3.2, 0.9, 2.2, 2.6, 2.6, 2.5, 120, 0.1),  # main peak right flank
    (1.6, 2.4, 2.6, 3.2, 2.2, 2.6, 121, 0.1),  # main peak back flank
    (-2.4, 0.4, 1.8, 2.4, 2.0, 2.2, 122, 0.1),  # left peak front flank
    (-2.4, 2.7, 1.8, 2.6, 2.2, 2.4, 123, 0.1),  # left peak back flank
    # small pieces: front boulders, step caps, ledge lips
    (1.95, -2.55, 0, 1.7, 1.4, 1.25, 124, 0.08),  # front right boulder
    (-2.1, -2.75, 0, 1.2, 1.0, 0.85, 125, 0.08),  # front left boulder
    (2.9, -2.6, 0, 1.3, 1.1, 0.9, 126, 0.08),  # front right small
    (-4.6, -1.8, 0, 1.4, 1.2, 1.3, 127, 0.08),  # left step cap
    (4.9, -1.3, 0, 1.9, 1.8, 1.3, 128, 0.08),  # right step cap
    (-3.0, -1.4, 2.0, 1.8, 1.6, 1.5, 129, 0.08),  # left ledge lip
    (-5.1, -0.9, 0, 1.5, 1.8, 1.4, 130, 0.08),  # far-left foot
    (4.7, 0.8, 0, 1.5, 1.6, 1.5, 131, 0.08),  # right foot
    (-1.7, -0.9, 3.3, 2.2, 1.8, 1.5, 132, 0.08),  # lip between front-left block and the ramp
    (1.6, -1.0, 3.2, 2.2, 1.8, 1.4, 133, 0.08),  # lip right of the sign
    (4.0, -1.0, 2.8, 1.8, 1.6, 1.3, 134, 0.08),  # right step lip
    (-3.2, 1.6, 2.0, 2.2, 2.0, 1.6, 135, 0.08),  # back-left lip
    (3.6, 2.0, 2.0, 2.2, 2.0, 1.6, 136, 0.08),  # back-right lip
    (0.6, 2.6, 3.0, 2.4, 1.8, 1.6, 137, 0.08),  # back centre lip
]
TILT = {105: 0.45}  # the right shoulder faces the viewer as a slope the bolt runs across
rocks = list(peaks)
for i, (x, y, z0, sx, sy, sz, seed, lk) in enumerate(CHUNKS, 1):
    k = 1.08 if max(sx, sy) > 2.6 else 1.0  # big slabs a touch wider so neighbours overlap instead of leaving slots
    rocks.append(block(f"rock_{i:02d}", x, y, z0, sx * k, sy * k, sz, seed, lk, tilt_k=TILT.get(seed, 0.36)))


def front_y(bvh, pts):
    """Median depth of the rock face seen straight from the front at the given (x, z) points."""
    ys = sorted(h.y for h in (bvh.ray_cast(Vector((x, -30, z)), Vector((0, 1, 0)))[0] for x, z in pts) if h is not None)
    return ys[len(ys) // 2]


solid_bvh = bvh_of(rocks)
# ---------------------------------------------------------------- tunnel
Y0 = front_y(solid_bvh, [(sx * x, z) for sx in (-1, 1) for x, z in ((1.25, 0.4), (1.6, 1.2), (1.75, 1.9), (1.35, 2.5))]) - 0.1
YS = front_y(solid_bvh, [(x, z) for x in (-1.0, -0.4, 0.3, 0.9) for z in (2.9, 3.4, 3.9, 4.3)]) + 0.02  # sign back face
# opening: jambs kink outward at 1.9 m, then a round arch (centre (0.01, 2.05), 9 segments) under the sign
ARCH = [(0.01 + 0.92 * math.cos(a), 2.05 + 0.62 * math.sin(a)) for a in [math.radians(15 + 150 * k / 9) for k in range(10)]]
OPEN = [(-0.95, -0.2), (0.98, -0.2), (1.3, 1.9)] + ARCH + [(-1.28, 1.9)]  # CCW from front
DEEP = 4.6  # tunnel depth behind the frame face: 1.7x the opening height
MID = [(x * 0.92, z * 0.94) for x, z in OPEN]  # nearly straight throat keeps the full mouth width dark
# the far half bends right and narrows, so the back wall is out of sight head-on and the mouth reads as a dark hole
END = [(x * 0.75 + 1.4, z * 0.8) for x, z in MID]
NICHE = [(-1.32, 2.62), (1.22, 2.62), (1.22, 4.12), (-0.05, 4.52), (-1.32, 4.12)]  # flat seat behind the sign
for bm_ in (prism(OPEN, Y0 - 3, Y0 + 0.3), prism(OPEN, Y0 + 0.2, Y0 + DEEP / 2, MID),
            prism(MID, Y0 + DEEP / 2 - 0.1, Y0 + DEEP, END), prism(NICHE, YS - 6, YS)):
    cutter = bpy.data.objects.new("_cutter", bpy.data.meshes.new("_cutter"))
    bm_.to_mesh(cutter.data)
    bm_.free()
    scene.collection.objects.link(cutter)
    for r in rocks:
        if overlaps(r, cutter):
            boolean_diff(r, cutter)
    bpy.data.objects.remove(cutter)

back = make_obj("tunnel_back_01", prism([(1.4 + (x - 1.4) * 1.1, z * 1.05) for x, z in END], Y0 + DEEP - 0.15, Y0 + DEEP + 0.15), "tunnel", ["dark"])

# ---------------------------------------------------------------- fx: glowing strokes inlaid in bevelled channels
def inlay(name, path, width, depth):
    """Cut a channel `width` wide at the surface and `depth` deep (bevelled walls, floor 58% of the width) along the
    concept-view projection of `path`, then lay a glow strip with a low ridge on its floor."""
    bvh = bvh_of(rocks)
    rows = strip_rows(path, width, bvh)
    glow = strip_rows(path, width * 0.58, bvh)
    cutter = bpy.data.objects.new("_groove", bpy.data.meshes.new("_groove"))
    gbm = strip_bm(rows, 0.25, depth, flare=0.21 * 0.25 / depth, taper=0.21)
    gbm.to_mesh(cutter.data)
    gbm.free()
    scene.collection.objects.link(cutter)
    for r in rocks:
        if overlaps(r, cutter):
            boolean_diff(r, cutter)
    bpy.data.objects.remove(cutter)
    # glow plate on the channel floor: top 75% down, 8 cm thick, low ridge along the stroke
    make_obj(name, strip_bm(glow, -0.75 * depth, 0.75 * depth + 0.08, ridge=0.08), "fx", ["glow"])


# bolt: 0.75 m wide (concept glow + rim), 0.3 m deep; the bevelled walls give a dark outline in plain gray
inlay("bolt_01", [(893, 175), (835, 250), (922, 272), (700, 442), (795, 462), (885, 590)], 0.75, 0.3)
# tunnel legs "<" and ">": centred 0.33 m outside the opening edge, from under the sign down to the ground
jl = [Vector(p) for p in ((-0.95, 0.0), (-1.28, 1.9), Vector(ARCH[-1]) + Vector((0, 0.05)))]
jr = [Vector(p) for p in (Vector(ARCH[0]) + Vector((0, 0.05)), (1.3, 1.9), (0.98, 0.0))]
for i, line in enumerate((jl, jr), 1):
    inlay(f"tunnel_glow_{i:02d}", offset_line(line, 0.33)[::-1] if i == 1 else offset_line(line, 0.33), 0.62, 0.25)
rock_bvh = bvh_of(rocks)

# ---------------------------------------------------------------- grass tufts on rock tops
GRASS = [(435, 452), (635, 385), (415, 630), (510, 885), (960, 895), (1045, 545), (1160, 725)]
for i, (px, py) in enumerate(GRASS, 1):
    rng = random.Random(500 + i)
    hit = project(rock_bvh, px2w(px, py) + Vector((0, 0.1)))[0]
    assert hit is not None, f"grass {i}: no rock at {px, py}"
    top = rock_bvh.ray_cast(hit + Vector((0, 0.2, 0.6)), Vector((0, 0, -1)))[0]
    base = top if top is not None and abs(top.z - hit.z) < 0.6 else hit
    bm = bmesh.new()
    nb = rng.randint(4, 5)
    for k in range(nb):
        a = 2 * math.pi * k / nb + rng.uniform(-0.3, 0.3)
        h = rng.uniform(0.5, 0.8)
        lean = rng.uniform(0.2, 0.35)
        d = Vector((math.cos(a), math.sin(a), 0))
        s = Vector((-d.y, d.x, 0))
        root_c = d * rng.uniform(0.06, 0.12)
        w = 0.17  # chunky leaf blades, thick enough to read at gameplay distance
        b = [bm.verts.new(root_c + s * w - d * 0.03), bm.verts.new(root_c - s * w - d * 0.03), bm.verts.new(root_c + d * 0.05)]
        mid_c = root_c + d * lean * 0.5 + Vector((0, 0, h * 0.55))
        m = [bm.verts.new(mid_c + s * w * 0.75 - d * 0.02), bm.verts.new(mid_c - s * w * 0.75 - d * 0.02), bm.verts.new(mid_c + d * 0.03)]
        t = bm.verts.new(root_c + d * lean * 1.6 + Vector((0, 0, h)))
        bm.faces.new(b[::-1])
        for j in range(3):
            bm.faces.new((b[j], b[(j + 1) % 3], m[(j + 1) % 3], m[j]))
            bm.faces.new((m[j], m[(j + 1) % 3], t))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for v in bm.verts:
        v.co.z -= 0.05  # root sinks into the rock
    o = make_obj(f"grass_{i:02d}", bm, "grass", ["grass"])
    o.location = base

# ---------------------------------------------------------------- clouds: metaball lobes -> one mesh -> decimate
def cloud(name, c, dims, lobes, tris, seed, flat=0.18, res=0.16, drape=0.0):
    """One watertight round low-poly cloud: metaball lobes -> mesh, flat underside, scaled to dims (w, d, h), base centre c.
    drape > 0: the lower half slumps up to that far down onto the rock below, so the cloud wraps the summit."""
    mb = bpy.data.metaballs.new(P + name + "_mb")
    mb.resolution = mb.render_resolution = res
    tmp = bpy.data.objects.new(P + name + "_mb", mb)
    scene.collection.objects.link(tmp)
    for dx, dy, dz, r in lobes:
        e = mb.elements.new()
        e.co, e.radius = (dx, dy, dz), r
        e.stiffness = 4.0  # stiffer lobes blend less: each puff keeps its own round silhouette
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.metaballs.remove(mb)
    zs = [v.co.z for v in me.vertices]
    zcut = min(zs) + (max(zs) - min(zs)) * flat
    for v in me.vertices:  # flat underside
        if v.co.z < zcut:
            v.co.z = zcut - (zcut - v.co.z) * 0.12
    lo = [min(v.co[i] for v in me.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
    for v in me.vertices:  # normalise to the measured size, origin at base centre
        v.co = Vector(((v.co.x - (lo[0] + hi[0]) / 2) * dims[0] / (hi[0] - lo[0]),
                       (v.co.y - (lo[1] + hi[1]) / 2) * dims[1] / (hi[1] - lo[1]),
                       (v.co.z - lo[2]) * dims[2] / (hi[2] - lo[2])))
    o = bpy.data.objects.new(P + name, me)
    COLL["clouds"].objects.link(o)
    dec = o.modifiers.new("dec", "DECIMATE")
    dec.ratio = min(1.0, tris / max(1, sum(len(p.vertices) - 2 for p in me.polygons)))
    bpy.context.view_layer.update()
    me2 = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.remove(dec)
    o.data = me2
    bpy.data.meshes.remove(me)
    me2.name = P + name
    rng = random.Random(seed)
    for v in me2.vertices:
        v.co += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * dims[2] * 0.012
    me2.materials.append(MAT["cloud"])
    o.location = c
    META[o.name] = "round"
    for v in me2.vertices if drape else ():
        w = max(0.0, 1 - v.co.z / (0.55 * dims[2]))  # 1 at the underside, 0 from mid-height up
        p = Vector(c) + v.co
        hit, nrm, _, _ = rock_bvh.ray_cast(p, Vector((0, 0, -1)))
        # nrm.z <= 0: vertex sits inside the rock (the summit pierces it); the front keeps its base so the bolt start shows
        if w and v.co.y > -0.3 * dims[1] and hit is not None and nrm.z > 0:
            v.co.z -= min(p.z - hit.z, drape) * w
    return o


# lobes (x, y, z, radius) in a ~4 m wide shape space; dims from the concept (w, depth, h)
# 5-7 big merged lobes, ~2.2:1 like the concept; the summit cloud sits back on the tip so the rock face (and the
# bolt start) shows in front, while the back and sides drape down the slope
cloud("cloud_01", (1.35, 1.35, 7.0), (4.3, 2.4, 1.95), [
    (0.05, 0.0, 0.9, 1.4), (-1.0, -0.1, 0.5, 1.15), (1.0, -0.1, 0.6, 1.2), (-1.7, 0.1, 0.05, 0.9),
    (1.75, 0.1, 0.1, 0.95), (0.0, 0.8, 0.3, 1.1), (0.3, -0.75, 0.2, 0.95)], 240, 31, flat=0.15)
cloud("cloud_02", (-2.16, 1.7, 5.95), (2.8, 1.9, 1.3), [
    (0.1, 0.0, 0.8, 1.25), (-0.85, -0.1, 0.45, 1.05), (0.9, 0.0, 0.5, 1.05), (-1.5, 0.05, 0.0, 0.8),
    (1.45, 0.1, 0.05, 0.8)], 190, 32, flat=0.15)
cloud("cloud_03", (3.1, 0.2, 5.8), (1.7, 1.1, 0.8), [
    (-1.1, 0.0, 0.0, 0.95), (-0.1, 0.0, 0.35, 1.25), (1.05, 0.05, 0.0, 0.95)], 130, 33)

# ---------------------------------------------------------------- sign (props, slightly off-centre)
SX = -0.05


def box(cx, cz, w, h, y0, d, cham=0.03):
    """Bevelled plank: octagon-cornered XZ profile extruded along Y."""
    c = cham
    x0, x1, z0, z1 = cx - w / 2, cx + w / 2, cz - h / 2, cz + h / 2
    poly = [(x0 + c, z0), (x1 - c, z0), (x1, z0 + c), (x1, z1 - c), (x1 - c, z1), (x0 + c, z1), (x0, z1 - c), (x0, z0 + c)]
    return prism(poly, y0, y0 + d)


def join(bms):
    out = bmesh.new()
    for b in bms:
        me = bpy.data.meshes.new("_j")
        b.to_mesh(me)
        b.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    return out


# boards run 0.35-0.4 m back into the rock seat, so from the side the sign is a solid mounted block, not a card
# lower board (z 2.72..3.5) with top/bottom rails
make_obj("sign_board_01", join([
    box(SX, 3.11, 2.3, 0.66, YS - 0.14, 0.5),
    box(SX, 3.47, 2.5, 0.13, YS - 0.2, 0.2),
    box(SX, 2.76, 2.5, 0.13, YS - 0.2, 0.2),
]), "sign", ["wood"])
# upper gabled board (z 3.55..4.4) with roof trims
gable = [(SX - 1.02, 3.55), (SX + 1.02, 3.55), (SX + 1.02, 4.02), (SX, 4.36), (SX - 1.02, 4.02)]
trims = []
for sgn in (-1, 1):
    a = Vector((SX + sgn * 1.1, 3.98))
    b = Vector((SX, 4.42))
    t = (b - a).normalized()
    n = Vector((-t.y, t.x)) * (0.07 if sgn < 0 else -0.07)
    poly = [a - n, b - n, b + n, a + n]
    if sgn > 0:
        poly = poly[::-1]
    trims.append(prism([tuple(p) for p in poly], YS - 0.18, YS))
make_obj("sign_board_02", join([prism(gable, YS - 0.12, YS + 0.35)] + trims), "sign", ["wood"])
for i, sgn in enumerate((-1, 1), 1):
    px = SX + sgn * 1.17
    make_obj(f"sign_post_{i:02d}", join([box(px, 3.45, 0.16, 1.5, YS - 0.2, 0.6), box(px, 4.25, 0.22, 0.18, YS - 0.22, 0.64, 0.05)]), "sign", ["wood_dark"])
# mushroom icon (cap + stem), raised on the upper board
cap = [(SX + 0.28 * math.cos(a), 3.92 + 0.2 * math.sin(a)) for a in [math.pi * k / 6 for k in range(7)]]
make_obj("sign_icon_01", join([prism(cap[::-1][::-1], YS - 0.17, YS - 0.1),
                               prism([(SX - 0.07, 3.66), (SX + 0.07, 3.66), (SX + 0.05, 3.92), (SX - 0.05, 3.92)], YS - 0.16, YS - 0.1)]), "sign", ["cream"])
# hourglass + dashes on the lower board
hg = [prism([(SX + x, z) for x, z in ((-0.9, 2.92), (-0.68, 2.92), (-0.765, 3.11), (-0.68, 3.3), (-0.9, 3.3), (-0.815, 3.11))], YS - 0.19, YS - 0.13)]
hg += [box(SX - 0.35 + k * 0.32, 3.11, 0.18, 0.05, YS - 0.18, 0.05, 0.01) for k in range(4)]
make_obj("sign_icon_02", join(hg), "sign", ["grass"])
# rivets: low cone studs at the rail ends and gable corners
riv = []
for rx, rz in ((-1.17, 2.76), (1.17, 2.76), (-1.17, 3.47), (1.17, 3.47), (-0.92, 3.68), (0.92, 3.68), (0, 4.28)):
    b = bmesh.new()
    bmesh.ops.create_cone(b, cap_ends=True, segments=6, radius1=0.06, radius2=0.035, depth=0.05)
    bmesh.ops.rotate(b, verts=b.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(rad(90), 3, "X"))
    bmesh.ops.translate(b, verts=b.verts, vec=(SX + rx, YS - 0.24, rz))
    riv.append(b)
make_obj("sign_rivets_01", join(riv), "sign", ["metal"])

# ---------------------------------------------------------------- lanterns (hang from the lower board)
def ring_solid(bm, profile, seg, rot=0.0):
    """Closed lathe: profile = [(r, z)] top->bottom, first/last radius > 0 get caps."""
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(rot + 2 * math.pi * k / seg), r * math.sin(rot + 2 * math.pi * k / seg), z)) for k in range(seg)])
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], b[k], b[(k + 1) % seg], a[(k + 1) % seg]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


for i, lx in enumerate((-0.82, 0.7), 1):
    hang = Vector((SX + lx + 0.05, YS - 0.3, 2.7))
    parts = []
    b = bmesh.new()
    ring_solid(b, [(0.025, 0.0), (0.025, -0.12)], 4)  # hanger rod
    parts.append(b)
    b = bmesh.new()
    ring_solid(b, [(0.07, -0.08), (0.09, -0.13), (0.3, -0.26), (0.27, -0.31)], 6, rad(30))  # hex cap
    parts.append(b)
    b = bmesh.new()
    ring_solid(b, [(0.21, -0.31), (0.17, -0.7)], 6, rad(30))  # glowing hex body, tapered toward the base
    glow_body = b
    b = bmesh.new()
    ring_solid(b, [(0.24, -0.7), (0.25, -0.76), (0.14, -0.83), (0.05, -0.9)], 6, rad(30))  # base + finial
    parts.append(b)
    frame = join(parts)
    o = make_obj(f"lantern_{i:02d}", join([frame, glow_body]), "lanterns", ["metal", "glow"])
    me = o.data
    for p in me.polygons:  # the glow body: the side faces between z -0.31 and -0.7
        zs = [me.vertices[v].co.z for v in p.vertices]
        p.material_index = 1 if len(p.vertices) == 4 and min(zs) > -0.701 and max(zs) < -0.309 else 0
    o.location = hang


# ---------------------------------------------------------------- finish: clean, origin, uv, shade, parent
def finish(o):
    me = o.data
    bm = clean_bm(me)
    assert not bad_edges(bm) and all(v.is_manifold for v in bm.verts), (o.name, [(tuple(v.co), len(v.link_faces), len(v.link_edges)) for v in bm.verts if not v.is_manifold])
    if o.name in COLL["rocks"].objects:  # booleans can chip off tiny closed splinters; a rock chunk is one piece
        islands, seen = [], set()
        for f0 in bm.faces:
            if f0 in seen:
                continue
            grp, stack = [], [f0]
            seen.add(f0)
            while stack:
                f = stack.pop()
                grp.append(f)
                for e in f.edges:
                    for g in e.link_faces:
                        if g not in seen:
                            seen.add(g)
                            stack.append(g)
            islands.append(grp)
        def volume(g):  # divergence theorem over fan-triangulated faces
            return abs(sum(f.verts[0].co.dot(f.verts[k].co.cross(f.verts[k + 1].co)) for f in g for k in range(1, len(f.verts) - 1))) / 6
        vols = [volume(g) for g in islands]
        # bolt/tunnel cuts shave off flakes; a real split half (tunnel) keeps a large share of the volume
        chips = [f for g, vol in zip(islands, vols) if vol < 0.1 * max(vols) for f in g]
        if chips:
            vs = {v for f in chips for v in f.verts}
            bmesh.ops.delete(bm, geom=list(vs), context="VERTS")
    # box-projected UVs (world-scale, 0.5 tile per m)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        ax = max(range(3), key=lambda i: abs(f.normal[i]))
        u_i, v_i = [(1, 2), (0, 2), (0, 1)][ax]
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co[u_i] * 0.5, lp.vert.co[v_i] * 0.5)
    bm.to_mesh(me)
    bm.free()
    # origin at base centre (lanterns keep their hanging point; their mesh is already built around it)
    if "lantern" not in o.name:
        ws = [o.matrix_world @ v.co for v in me.vertices]
        base = Vector(((min(w.x for w in ws) + max(w.x for w in ws)) / 2, (min(w.y for w in ws) + max(w.y for w in ws)) / 2, min(w.z for w in ws)))
        off = o.matrix_world.inverted() @ base
        me.transform(__import__("mathutils").Matrix.Translation(-off))
        o.location = base
    while me.materials and me.materials[-1] is None:  # the boolean adds the cutter's empty slot; cut faces are rock
        for p in me.polygons:
            if p.material_index == len(me.materials) - 1:
                p.material_index = 0
        me.materials.pop()
    me.shade_smooth()
    ang = STYLE.get(META.get(o.name, "hard"))
    if ang:
        me.set_sharp_from_angle(angle=rad(ang))
    o.parent = root


bpy.context.view_layer.update()
for o in list(scene.objects):
    if o.type == "MESH":
        assert o.name.startswith(P), o.name
        finish(o)

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT, sum(len(o.data.polygons) for o in scene.objects if o.type == "MESH"))
