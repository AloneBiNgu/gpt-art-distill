"""Build thunderpeak from an empty scene.
Usage: blender -b --factory-startup --python build_thunderpeak.py -- <out.blend>
"""
import math
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = sys.argv[sys.argv.index("--") + 1]
A = "thunderpeak"
S = 10.0 / 885.0  # m per concept px
PITCH = math.radians(10)
VIEW = Vector((0, math.cos(PITCH), -math.sin(PITCH)))  # concept camera looks along this


def P(px, py):
    return ((px - 766) * S, (910 - py) * S)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------------------------------------------------------- materials
def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1)
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "rock": mat("rock", (0.30, 0.24, 0.62)),
    "cloud": mat("cloud", (0.90, 0.88, 0.95)),
    "glow": mat("glow", (1.0, 0.78, 0.10), 3.0),
    "glow_rim": mat("glow_rim", (1.0, 0.45, 0.05), 1.5),
    "wood": mat("wood", (0.42, 0.24, 0.12)),
    "wood_dark": mat("wood_dark", (0.26, 0.14, 0.07)),
    "metal": mat("metal", (0.20, 0.16, 0.14)),
    "cream": mat("cream", (0.95, 0.86, 0.70)),
    "grass": mat("grass", (0.95, 0.75, 0.10)),
    "tunnel": mat("tunnel", (0.06, 0.03, 0.02)),
}

root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLL = {}


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(f"{A}_{name}")
        sc.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


# ---------------------------------------------------------------- mesh helpers
def triangulate_ngons(bm):
    """Triangulate ngons one by one. Boolean output has ngons whose diagonals coincide with an edge that
    already exists elsewhere (giving 3-face edges); those, and any that come out with a zero-area needle,
    are rebuilt and poked instead."""
    for f in [f for f in bm.faces if len(f.verts) > 4]:
        vs, mi, smooth = list(f.verts), f.material_index, f.smooth
        new = bmesh.ops.triangulate(bm, faces=[f])["faces"]
        if all(len(e.link_faces) == 2 for t in new for e in t.edges) and all(t.calc_area() > 1e-8 for t in new):
            continue
        edges = {e for t in new for e in t.edges}
        bmesh.ops.delete(bm, geom=new, context="FACES_ONLY")
        nf = bm.faces.new(vs)
        nf.material_index, nf.smooth = mi, smooth
        bmesh.ops.delete(bm, geom=[e for e in edges if e.is_valid and not e.link_faces], context="EDGES")
        bmesh.ops.poke(bm, faces=[nf])


def cleanup(bm, dist=1e-4):
    if dist:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=dist / 10)
    triangulate_ngons(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def box_uv(bm):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [i for i in range(3) if i != ax]
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co[a] * 0.25, lp.vert.co[b] * 0.25)


SHARP = {"hard": 30, "lowpoly": 20, "smooth": None}


def make_obj(name, bm, cname, mats, pivot=None, style="hard", dist=1e-4):
    """bm in world coords; pivot = origin (default: bbox base centre). dist=0 for boolean output."""
    cleanup(bm, dist)
    if pivot is None:
        co = [v.co for v in bm.verts]
        pivot = Vector(((min(c.x for c in co) + max(c.x for c in co)) / 2,
                        (min(c.y for c in co) + max(c.y for c in co)) / 2,
                        min(c.z for c in co)))
    bmesh.ops.translate(bm, verts=bm.verts, vec=-Vector(pivot))
    box_uv(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(M[m])
    me.shade_smooth()
    if SHARP[style]:
        me.set_sharp_from_angle(angle=math.radians(SHARP[style]))
    ob = bpy.data.objects.new(name, me)
    ob.location = pivot
    coll(cname).objects.link(ob)
    ob.parent = root
    return ob


def hull(points, flat=4):
    """flat: planar-dissolve angle; larger merges near-coplanar faces into big facets."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in points]
    r = bmesh.ops.convex_hull(bm, input=vs)
    junk = list({v for v in r["geom_interior"] + r["geom_unused"] if isinstance(v, bmesh.types.BMVert)})
    bmesh.ops.delete(bm, geom=junk, context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(flat), verts=bm.verts, edges=bm.edges)
    return bm


def bm_world(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    return bm


# ---------------------------------------------------------------- rock
def rock_points(cx, cy, zb, h, rx, ry, yaw, tilt=0.4, seed=0, n=6):
    """Ledge block: 4 jittered rings, chamfered top that slopes down away from the mountain axis
    (tilt = drop per metre outward), the whole block leaning in so tiers step back."""
    rnd = random.Random(seed)
    cyaw, syaw = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    u = Vector((cx, cy * 1.3)).normalized() if (cx or cy) else Vector((0, -1))
    pts = []
    rings = ((0.0, 1.0), (0.55, 0.97), (0.86, 0.92), (1.0, 0.76))  # steep sides, one chamfer, flat top
    # rings share azimuths with a face (not a corner) toward the outside, so each block shows a broad
    # outward face instead of a diamond
    off0 = math.atan2(u.y, u.x) - math.radians(yaw) + math.pi / n
    for k, (t, r) in enumerate(rings):
        off = off0 + rnd.uniform(-0.12, 0.12)
        for i in range(n):
            a = off + 2 * math.pi * (i + rnd.uniform(-0.15, 0.15)) / n
            rr = r * rnd.uniform(0.85, 1.12)
            lx, ly = math.cos(a) * rx * rr, math.sin(a) * ry * rr
            dx, dy = lx * cyaw - ly * syaw - u.x * 0.12 * t * h, lx * syaw + ly * cyaw - u.y * 0.12 * t * h
            z = zb + h * t + (rnd.uniform(-0.04, 0.03) * h if 0 < k < 3 else 0)
            if k >= 2:
                z -= tilt * (dx * u.x + dy * u.y) + rnd.uniform(-0.03, 0.03) * h
            pts.append((cx + dx, cy + dy, z))
    return pts


def peak_points(rings, apex, seed, n=8):
    """Cone of stacked rings whose points share azimuths, so the hull reads as long ridges running from
    the summit down (alternate azimuths pushed out) with broad planes between them, not random fans."""
    rnd = random.Random(seed)
    az = [2 * math.pi * (i + rnd.uniform(-0.25, 0.25)) / n for i in range(n)]
    pts = []
    for k, (cx, cy, z, rx, ry) in enumerate(rings):
        for i in range(n):
            a = az[i] + k * 0.12 + rnd.uniform(-0.06, 0.06)
            rr = (1.15 if i % 2 else 0.85) * rnd.uniform(0.96, 1.04)
            pts.append((cx + math.cos(a) * rx * rr, cy + math.sin(a) * ry * rr, z + rnd.uniform(-0.25, 0.25)))
    pts += apex
    return pts


rocks = []
peak1 = hull(peak_points([
    (1.10, 1.00, -0.3, 4.9, 3.6),
    (1.20, 0.90, 2.9, 3.8, 3.2),
    (1.20, 0.80, 5.4, 2.9, 2.5),
    (1.60, 0.70, 7.9, 2.2, 1.25),
    (1.50, 0.65, 8.8, 0.95, 0.75),
], [(1.5, 0.6, 9.55), (1.3, 0.8, 9.35),
    # a front ridge from the summit down to the left, splitting the face into two big planes
    (1.3, -0.8, 8.0), (0.9, -1.6, 6.4), (0.7, -2.6, 3.6)], seed=11, n=7), flat=10)
rocks.append(make_obj(f"{A}_peak_01", peak1, "rock", ["rock"]))
peak2 = hull(peak_points([
    (-2.9, 1.3, -0.3, 3.4, 2.8),
    (-2.8, 1.2, 2.5, 2.7, 2.2),
    (-2.6, 1.1, 5.0, 1.7, 1.5),
    (-2.45, 1.0, 6.6, 1.1, 0.95),
], [(-2.5, 1.0, 7.7), (-2.3, 1.2, 7.5), (-2.45, -0.2, 6.6), (-2.5, -0.65, 5.4)], seed=22, n=7), flat=10)
rocks.append(make_obj(f"{A}_peak_02", peak2, "rock", ["rock"]))

# (cx, cy, zb, h, rx, ry, yaw[, tilt]) -- ledges wider than tall, three tiers stepping back
CHUNKS = [
    # tier 1, front; the blocks flanking the portal stand proud of it so the tunnel sits recessed
    (-5.3, -1.2, -0.3, 1.9, 1.0, 2.0, 10),
    (-3.85, -3.0, -0.3, 2.0, 1.5, 1.1, 6),
    (-2.9, -2.75, -0.3, 2.4, 1.0, 1.3, 4),
    (2.6, -3.3, -0.3, 1.65, 0.95, 0.85, -12),
    (4.5, -2.8, -0.3, 2.0, 1.5, 1.2, 8),
    (5.3, -1.0, -0.3, 2.4, 1.2, 2.0, 6),
    # tier 2, front
    (-5.1, -0.9, 1.1, 1.9, 1.05, 1.8, 0),
    (-4.0, -1.9, 0.6, 2.5, 1.4, 1.4, -8),
    (-3.2, -2.55, 1.6, 2.4, 1.2, 1.3, -10),
    (3.8, -2.35, 0.6, 2.4, 1.8, 1.7, -6),
    (3.6, -0.6, 1.9, 2.6, 1.9, 1.7, 8),
    # tier 3, front; the central slab sits above the portal facing front, so the bolt runs down one face
    (-3.6, -1.0, 2.0, 2.9, 1.1, 1.6, 14),
    (0.1, -2.2, 3.2, 3.0, 2.0, 1.2, 0, 0.7),  # steep ramped top rising into the peak: the bolt crosses no step
    # flank ledges at mid-height, so the blocks climb the peak to ~60% as in the concept
    (3.0, 0.8, 4.2, 1.6, 1.2, 1.4, 10),
    (-4.0, 0.4, 3.4, 1.8, 1.2, 1.3, -10),
    # upper tier wrapping the flank and back of both peaks, so the cone is stepped all the way round
    # (low, wide shelves set out past the cone surface, not boxes buried in it)
    (3.3, 1.0, 5.0, 1.1, 1.0, 1.4, 10),
    (3.0, 2.2, 4.6, 1.1, 1.6, 1.1, -30),
    (0.6, 3.0, 5.0, 1.1, 1.8, 1.0, 5),
    (-2.8, 2.6, 4.2, 1.1, 1.5, 1.0, 15),
    # sides and back, tier 1: few, large, uneven
    (-5.5, 1.2, -0.3, 2.2, 1.1, 1.9, -5),
    (5.6, 1.2, -0.3, 2.6, 1.1, 2.0, 7),
    (-2.7, 3.3, -0.3, 2.5, 3.0, 1.5, 25),
    (2.0, 3.5, -0.3, 2.9, 3.0, 1.5, -10),
    (4.9, 2.6, -0.3, 2.2, 1.7, 1.4, -28),
    # back, tiers 2 and 3: a few broad ledges set out on the cone surfaces, bare peak slope above
    (-3.4, 2.4, 1.4, 2.6, 2.3, 1.6, 20),
    (2.4, 2.8, 1.8, 2.6, 2.6, 1.5, -8),
    (-0.4, 2.1, 3.2, 1.9, 2.2, 1.3, 6),
    # small boulders
    (0.6, 4.4, -0.2, 0.9, 0.8, 0.6, 0),
    (-3.2, 4.2, -0.2, 0.8, 0.7, 0.55, 12),
    (4.5, 4.2, -0.2, 1.0, 0.7, 0.55, -12),
]
# boulders on the tunnel threshold, in front of the jamb feet; built after the jambs are projected
THRESHOLD = [(-1.85, -4.0, -0.2, 0.9, 0.55, 0.5, 25), (1.7, -4.0, -0.2, 0.8, 0.5, 0.45, -20)]
for i, (cx, cy, zb, h, rx, ry, yaw, *tilt) in enumerate(CHUNKS):
    pts = rock_points(cx, cy, zb, h, rx, ry, yaw, *tilt, seed=100 + i)
    rocks.append(make_obj(f"{A}_rock_{i + 1:02d}", hull(pts), "rock", ["rock"]))

# portal block: flat front face at y = -3.6 that carries the tunnel and frame; irregular outline,
# its sides overlapped by the neighbouring ledges
PORTAL_Y = -3.6
# its face is a shallow convex bulge of a few large facets (not a flat wall), its top slopes back
portal = [(-2.4, -3.4, -0.3), (2.4, -3.35, -0.3), (0.0, -3.75, -0.3),
          (-2.5, -3.45, 2.1), (2.5, -3.4, 1.9), (0.0, -3.8, 2.6),
          (-1.8, -3.5, 4.9), (1.7, -3.4, 4.2), (0.6, -3.75, 4.6), (0.1, -3.0, 5.6),
          (-2.6, -1.5, -0.3), (2.7, -1.4, -0.3), (-2.3, -1.3, 4.9), (2.2, -1.4, 4.8), (0.2, -1.2, 5.8)]
rocks.append(make_obj(f"{A}_rock_{len(CHUNKS) + 1:02d}", hull(portal), "rock", ["rock"]))

# ---------------------------------------------------------------- tunnel
OPEN = [P(648, 910), P(632, 730), P(660, 690), P(700, 662), P(740, 650), P(780, 646), P(820, 650), P(858, 662),
        P(888, 692), P(908, 732), P(880, 910)]  # rounded shoulders
# the bore runs straight in, then bends toward +X so its end is never seen from the front
BEND_Y, BEND_LEN, BEND_ANG = PORTAL_Y + 4.0, 1.6, math.radians(75)
FLOOR_DROP = 0.0  # a ramped floor would hang the liner below the rock base (it shows under the asset)


def prism(poly, y0, y1, zmin=None, chamfer=0.0, depth_k=0.7, slant=0.0, drop=(0.0, 0.0)):
    """Extrude an XZ polygon from y0 (front) to y1 (+ slant*x, back). zmin pushes z=0 points down;
    drop = how far those bottom points sink at the front and back ends (a sloping floor).
    chamfer insets the front face; depth_k > 0 raises the inset panel, < 0 recesses it (framed board)."""
    bm = bmesh.new()
    bottom = [z < 1e-6 for _, z in poly]
    pp = [(x, (zmin if (zmin is not None and z < 1e-6) else z)) for x, z in poly]
    f0 = bm.faces.new([bm.verts.new((x, y0, z - drop[0] * b)) for (x, z), b in zip(pp, bottom)])
    f1 = bm.faces.new([bm.verts.new((x, y1 + slant * x, z - drop[1] * b)) for (x, z), b in reversed(list(zip(pp, bottom)))])
    n = len(pp)
    v0, v1 = f0.verts[:], list(reversed(f1.verts[:]))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v0[j], v0[i], v1[i], v1[j]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if chamfer:
        front = min(bm.faces, key=lambda f: f.calc_center_median().y)
        bmesh.ops.inset_region(bm, faces=[front], thickness=chamfer, depth=chamfer * depth_k)
    return bm


def offset_poly(poly, d):
    """Outward offset of a CCW-or-CW polygon by d (miter)."""
    n = len(poly)
    area = sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))
    sgn = 1 if area > 0 else -1
    out = []
    for i in range(n):
        a, b, c = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        d1, d2 = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((d1.y, -d1.x)) * sgn, Vector((d2.y, -d2.x)) * sgn
        m = (n1 + n2).normalized()
        out.append(tuple(b + m * d / max(m.dot(n1), 0.3)))
    return out


def temp_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    return ob


def bore(offset, y_front, zmin, ext=0.0):
    """The two legs of the bent tunnel volume (straight, then turned BEND_ANG toward +X), as temp objects."""
    # the floor ramps down into the mountain (steeper than the 10 degree view), so it is not seen as a slab
    poly = offset_poly(OPEN, offset) if offset else OPEN
    if zmin is None:
        poly = [(x, 0.0 if z < 1e-6 else z) for x, z in poly]
        zmin = 0.0
    a = prism(poly, y_front, BEND_Y + 0.3 + ext, zmin=zmin, drop=(0.0, FLOOR_DROP))
    b = prism(poly, BEND_Y - 0.3 - ext, BEND_Y + BEND_LEN + ext, zmin=zmin, drop=(FLOOR_DROP, FLOOR_DROP))
    bmesh.ops.rotate(b, verts=b.verts, cent=(0, BEND_Y, 0), matrix=Matrix.Rotation(-BEND_ANG, 3, "Z"))
    return temp_obj("bore_a", a), temp_obj("bore_b", b)


def boolean(ob, cutter, op="DIFFERENCE"):
    before = len(ob.data.vertices)
    bm1, bm2 = bm_world(ob), bm_world(cutter)
    hit = BVHTree.FromBMesh(bm1).overlap(BVHTree.FromBMesh(bm2))
    bm1.free()
    bm2.free()
    if not hit:
        return False
    mod = ob.modifiers.new("bool", "BOOLEAN")
    mod.operation = op
    mod.object = cutter
    mod.solver = "MANIFOLD"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(mod)
    ob.data = me
    assert len(me.vertices) != before, f"boolean did nothing on {ob.name}"
    bm = bmesh.new()
    bm.from_mesh(me)
    nm_pre = sum(1 for e in bm.edges if not e.is_manifold)
    cleanup(bm, dist=0)  # MANIFOLD output has no doubles; merging folds its thin slivers into non-manifold fans
    # a cut can sever a thin sliver from the rock; keep only the main piece so nothing floats
    seen, parts = set(), []
    for f0 in bm.faces:
        if f0 in seen:
            continue
        part, stack = [], [f0]
        seen.add(f0)
        while stack:
            f = stack.pop()
            part.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        stack.append(g)
        parts.append(part)
    parts.sort(key=len)
    for part in parts[:-1]:
        bmesh.ops.delete(bm, geom=part, context="FACES")
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    assert nm == 0, f"{ob.name}: {nm} non-manifold edges after boolean ({nm_pre} before cleanup)"
    for f in bm.faces:
        f.material_index = 0
    box_uv(bm)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(SHARP["hard"]))
    return True



# ---------------------------------------------------------------- bolt (surface-projected strip)
def strip_rows(path, width, per_m):
    """Left/right point pairs along a mitred polyline in XZ."""
    pts = [Vector(p) for p in path]
    offs = []
    for i, p in enumerate(pts):
        ns = []
        if i > 0:
            d = (p - pts[i - 1]).normalized()
            ns.append(Vector((-d.y, d.x)))
        if i < len(pts) - 1:
            d = (pts[i + 1] - p).normalized()
            ns.append(Vector((-d.y, d.x)))
        m = (ns[0] + ns[-1]).normalized()
        offs.append(m * (width / 2) / max(m.dot(ns[0]), 0.5))  # miter capped at 2x: blunt, not spiked, tips
    rows = []
    for i in range(len(pts) - 1):
        k = max(1, math.ceil((pts[i + 1] - pts[i]).length * per_m))
        for s in range(0 if i == 0 else 1, k + 1):
            t = s / k
            c = pts[i].lerp(pts[i + 1], t)
            o = offs[i].lerp(offs[i + 1], t)
            rows.append((c + o, c - o, s == k))  # s == k: a zig corner (or the end), always kept
    return rows


def strip_mesh(rows, place, inset=1.0, tol=0.03, back_inset=1.0):
    """place(x, z) -> (front_co, back_co). Closed slab; the front face is narrowed by `inset`, the back by
    `back_inset` (sloped sides: a chamfered strip, or a cutter that leaves bevelled channel lips).
    Dense rows are sampled, then rows whose front points lie on the line between neighbours are dropped,
    so vertices stay only where the strip crosses a facet."""
    placed = []
    for l, r, corner in rows:
        c = (l + r) / 2
        li, ri = c + (l - c) * inset, c + (r - c) * inset
        lb, rb = c + (l - c) * back_inset, c + (r - c) * back_inset
        placed.append((place(li.x, li.y)[0], place(lb.x, lb.y)[1], place(ri.x, ri.y)[0], place(rb.x, rb.y)[1], corner))
    n = len(placed)

    def dev(a, b, m):
        t = (m - a) / (b - a)
        return max((placed[m][q] - placed[a][q].lerp(placed[b][q], t)).length for q in range(4))

    keep, a, b = [0], 0, 1
    while b < n - 1:
        if not placed[b][4] and all(dev(a, b + 1, m) < tol for m in range(a + 1, b + 1)):
            b += 1
        else:
            keep.append(b)
            a, b = b, b + 1
    keep.append(n - 1)
    bm = bmesh.new()
    F, B = [], []
    for i in keep:
        fl, bl, fr, br, _ = placed[i]
        F.append((bm.verts.new(fl), bm.verts.new(fr)))
        B.append((bm.verts.new(bl), bm.verts.new(br)))
    for i in range(len(keep) - 1):
        bm.faces.new([F[i][0], F[i][1], F[i + 1][1], F[i + 1][0]])
        bm.faces.new([B[i + 1][0], B[i + 1][1], B[i][1], B[i][0]])
        bm.faces.new([F[i + 1][0], B[i + 1][0], B[i][0], F[i][0]])
        bm.faces.new([F[i][1], B[i][1], B[i + 1][1], F[i + 1][1]])
    bm.faces.new([F[0][1], F[0][0], B[0][0], B[0][1]])
    bm.faces.new([F[-1][0], F[-1][1], B[-1][1], B[-1][0]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


dg = bpy.context.evaluated_depsgraph_get()


def surface_hit(x, z):
    o = Vector((x, 0, z)) - VIEW * 40
    ok, loc, *_ = sc.ray_cast(dg, o, VIEW)
    return loc if ok else None


def surface_t(x, z):
    loc = surface_hit(x, z)
    assert loc is not None, f"bolt ray missed at {x:.2f},{z:.2f}"
    return (loc - Vector((x, 0, z))).dot(VIEW)


def along(t_front, t_back):
    def place(x, z):
        base, t = Vector((x, 0, z)), surface_t(x, z)
        return base + VIEW * (t + t_front), base + VIEW * (t + t_back)
    return place


# The bolt and the tunnel jambs are inset channels (a groove cut into every rock they cross) holding a
# raised glowing strip; the groove edges carry them in plain grey. All rays are cast on the uncut rock.
BOLT = [P(935, 140), P(815, 272), P(955, 266), P(680, 455), P(790, 462), P(895, 605)]
BOLT_W = 60 * S
# the right leg starts where the bolt ends, so bolt and frame read as one stroke
LEGS = ([P(690, 628), P(608, 728), P(622, 915)], [P(895, 605), P(930, 730), P(893, 915)])
LEG_W = 48 * S
# channel ~0.35 deep with 45-degree bevelled walls (cutter narrows with depth), so the stroke reads ~9% of
# the asset width in grey; inside it a flat-crested plate with sloped sides, crest level with the rock
groove_bms = [strip_mesh(strip_rows(BOLT, BOLT_W + 0.5, 12), along(-0.6, 0.35), back_inset=0.4)]
fill = strip_mesh(strip_rows(BOLT, BOLT_W, 12), along(-0.04, 0.35), inset=0.5)
fbm = bmesh.new()
for leg in LEGS:
    groove_bms.append(strip_mesh(strip_rows(leg, LEG_W + 0.28, 12), along(-0.6, 0.3), back_inset=0.7))
    part = strip_mesh(strip_rows(leg, LEG_W, 12), along(0.12, 0.5), inset=0.15)
    me = bpy.data.meshes.new("tmp")
    part.to_mesh(me)
    part.free()
    fbm.from_mesh(me)
    bpy.data.meshes.remove(me)

grooves = [temp_obj("groove", b) for b in groove_bms]  # only now: rays above must not hit these
cutters = bore(0.04, PORTAL_Y - 5, -0.02)  # 4 cm wider than the liner bore: no z-fight
bpy.context.view_layer.update()
cut_names = [r.name for c in cutters for r in rocks if boolean(r, c)]
print("TUNNEL CUT", cut_names)
assert cut_names, "tunnel cutter hit nothing"
print("BOLT GROOVE", [r.name for g in grooves for r in rocks if boolean(r, g)])
for o in (*cutters, *grooves):
    bpy.data.objects.remove(o)
bolt = make_obj(f"{A}_bolt_01", fill, "glow", ["glow"])
make_obj(f"{A}_tunnel_frame_01", fbm, "glow", ["glow"])
for i, (cx, cy, zb, h, rx, ry, yaw) in enumerate(THRESHOLD):
    # irregular boulder: hull of points scattered on a squashed dome, not a ring-stacked block
    rnd = random.Random(300 + i)
    pts = [(cx + rx * math.cos(a) * math.cos(e) * rnd.uniform(0.75, 1.1),
            cy + ry * math.sin(a) * math.cos(e) * rnd.uniform(0.75, 1.1),
            zb + h * math.sin(e) * rnd.uniform(0.85, 1.05))
           for a, e in ((rnd.uniform(0, 2 * math.pi), rnd.choice((0.0, 0.0, 0.5, 0.9, 1.3))) for _ in range(16))]
    rocks.append(make_obj(f"{A}_rock_{len(rocks) - 1:02d}", hull(pts), "rock", ["rock"]))

# liner: bent shell, open at the front, closed at the far end
LINER_FRONT = PORTAL_Y - 0.5  # in front of the whole portal face, then trimmed to it
oa, ob_ = bore(0.22, LINER_FRONT, -0.22, ext=0.22)
ia, ib = bore(0.0, LINER_FRONT - 1, None)
bpy.context.view_layer.update()
assert boolean(oa, ob_, "UNION") and boolean(ia, ib, "UNION")
assert boolean(oa, ia)
# trim the liner to the portal face so its dark floor runs exactly to the mouth: no rock sill, no slab
clip = temp_obj("clip", hull(portal + [(2 * x, 8.0, z) for x, _, z in portal]))
bpy.context.view_layer.update()
assert boolean(oa, clip, "INTERSECT")
bpy.data.objects.remove(clip)
liner = make_obj(f"{A}_tunnel_01", bm_world(oa), "tunnel", ["tunnel"], pivot=(0.0, LINER_FRONT, 0.0), dist=0)
for o in (oa, ob_, ia, ib):
    bpy.data.objects.remove(o)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

# ---------------------------------------------------------------- sign
SIGN_Y = PORTAL_Y - 0.3  # board front; the boards sink into the bulge of the portal face
UP = [P(655, 575), P(655, 524), P(705, 492), P(815, 492), P(865, 524), P(865, 575)]
LOW = [P(637, 640), P(637, 570), P(880, 570), P(880, 640)]
sbm = bmesh.new()


def add(dst, b, mat_index=0):
    for f in b.faces:
        f.material_index = mat_index
    me = bpy.data.meshes.new("tmp")
    b.to_mesh(me)
    b.free()
    dst.from_mesh(me)
    bpy.data.meshes.remove(me)


# framed boards: chamfered rim around a recessed plank panel
add(sbm, prism(UP, SIGN_Y + 0.03, SIGN_Y + 0.4, chamfer=0.09, depth_k=-0.5), 0)
add(sbm, prism(LOW, SIGN_Y, SIGN_Y + 0.4, chamfer=0.09, depth_k=-0.5), 0)
# rivets: low hex pads
for px, py in ((662, 527), (858, 527), (760, 497), (645, 580), (872, 580), (645, 632), (872, 632)):
    x, z = P(px, py)
    hexp = [(x + 0.08 * math.cos(a), z + 0.08 * math.sin(a)) for a in (i * math.pi / 3 for i in range(6))]
    add(sbm, prism(hexp, SIGN_Y - 0.1 + (0.03 if py < 570 else 0), SIGN_Y + 0.03, chamfer=0.02), 1)
sign = make_obj(f"{A}_sign_01", sbm, "sign", ["wood", "metal"])

# icons
ibm = bmesh.new()
cap = [P(760 + 30 * math.cos(a), 536 - 26 * math.sin(a)) for a in (math.pi * i / 8 for i in range(9))]
mush = [P(769, 563), P(768, 536)] + cap + [P(752, 536), P(751, 563)]
add(ibm, prism(mush, SIGN_Y - 0.03, SIGN_Y + 0.12, chamfer=0.015))
make_obj(f"{A}_sign_icon_01", ibm, "sign", ["cream"])
gbm = bmesh.new()
hour = [P(670, 593), P(700, 593), P(689, 610), P(700, 627), P(670, 627), P(681, 610)]
add(gbm, prism(hour, SIGN_Y - 0.03, SIGN_Y + 0.1, chamfer=0.01))
for x0 in (715, 750, 785, 820):
    add(gbm, prism([P(x0, 602), P(x0 + 20, 602), P(x0 + 20, 608), P(x0, 608)], SIGN_Y - 0.02, SIGN_Y + 0.1))
make_obj(f"{A}_sign_icon_02", gbm, "sign", ["grass"])

# ---------------------------------------------------------------- lanterns
def lantern(name, hx, hz, hy, seed):
    bm = bmesh.new()

    def ring_prism(z0, z1, r0, r1, n, mi, rot=0.0):
        b = bmesh.new()
        lo = [b.verts.new((hx + r0 * math.cos(rot + 2 * math.pi * i / n), hy + r0 * math.sin(rot + 2 * math.pi * i / n), z0)) for i in range(n)]
        hi = [b.verts.new((hx + r1 * math.cos(rot + 2 * math.pi * i / n), hy + r1 * math.sin(rot + 2 * math.pi * i / n), z1)) for i in range(n)]
        b.faces.new(lo[::-1])
        b.faces.new(hi)
        for i in range(n):
            j = (i + 1) % n
            b.faces.new([lo[i], lo[j], hi[j], hi[i]])
        add(bm, b, mi)

    rot = math.pi / 4
    # concept lantern: ~0.4 m wide, ~0.95 m tall incl. hanger
    ring_prism(hz + 0.15, hz + 0.2, 0.1, 0.1, 4, 0, rot)             # bracket plate under the board
    ring_prism(hz - 0.18, hz + 0.17, 0.03, 0.03, 4, 0)               # hanger rod
    ring_prism(hz - 0.36, hz - 0.18, 0.30, 0.08, 4, 0, rot)          # roof
    ring_prism(hz - 0.42, hz - 0.36, 0.25, 0.28, 4, 0, rot)          # roof rim
    ring_prism(hz - 0.80, hz - 0.42, 0.19, 0.19, 4, 1, rot)          # glowing core
    for i in range(4):                                               # corner posts
        a = rot + math.pi / 2 * i
        px_, py_ = hx + 0.21 * math.cos(a), hy + 0.21 * math.sin(a)
        b = bmesh.new()
        bmesh.ops.create_cube(b, size=1.0)
        bmesh.ops.scale(b, vec=(0.06, 0.06, 0.40), verts=b.verts)
        bmesh.ops.translate(b, vec=(px_, py_, hz - 0.61), verts=b.verts)
        add(bm, b, 0)
    ring_prism(hz - 0.87, hz - 0.80, 0.28, 0.25, 4, 0, rot)          # base rim
    ring_prism(hz - 0.96, hz - 0.87, 0.14, 0.04, 4, 0, rot)          # base point
    return make_obj(name, bm, "lantern", ["metal", "glow"], pivot=(hx, hy, hz + 0.2))


for i, px in enumerate((685, 830)):
    x, z = P(px, 642)
    lantern(f"{A}_lantern_{i + 1:02d}", x, z - 0.18, SIGN_Y + 0.08, i)  # concept body hangs ~0.2 m below the board

# ---------------------------------------------------------------- grass
def grass(name, base, seed):
    rnd = random.Random(seed)
    bm = bmesh.new()
    nb = 4  # a few wide leaf blades, as the concept paints them
    for b in range(nb):
        a = -1.0 + 2.0 * b / (nb - 1) + rnd.uniform(-0.15, 0.15)
        h = rnd.uniform(0.7, 1.0) * (1.0 - 0.25 * abs(a))
        w = rnd.uniform(0.36, 0.44)  # wide wedge blades, so the tuft reads in grey
        lean = Vector((math.sin(a) * 0.55, rnd.uniform(-0.2, 0.2), 0))
        side = Vector((math.cos(a), rnd.uniform(-0.3, 0.3), 0)).normalized()
        root_o = Vector((a * 0.12, rnd.uniform(-0.08, 0.08), -0.03))
        rows = []
        for k in range(3):
            t = k / 3
            c = base + root_o + lean * h * t * t * 1.4 + Vector((0, 0, h * t))
            ww = w * (1 - t) * 0.6
            rows.append((bm.verts.new(c - side * ww), bm.verts.new(c + side * ww)))
        tip = bm.verts.new(base + root_o + lean * h * 1.4 + Vector((0, 0, h)))
        for k in range(2):
            bm.faces.new([rows[k][0], rows[k][1], rows[k + 1][1], rows[k + 1][0]])
        bm.faces.new([rows[2][0], rows[2][1], tip])
    return make_obj(name, bm, "grass", ["grass"], pivot=base, style="smooth")


GRASS = [(420, 450), (640, 385), (425, 630), (1045, 540), (1160, 725), (510, 895), (965, 900)]
for i, (px, py) in enumerate(GRASS):
    x, z = P(px, py)
    loc = surface_hit(x, z)
    if loc is None:
        loc = Vector((x, -3.0, 0))
    # settle onto the top surface just behind the visible hit
    o = loc + VIEW * 0.25 + Vector((0, 0, 1.5))
    ok, top, *_ = sc.ray_cast(dg, o, Vector((0, 0, -1)))
    grass(f"{A}_grass_{i + 1:02d}", top if ok else loc, 500 + i)
# a few tufts on side and back ledge tops, dropped from above
for j, (x, y) in enumerate(((5.0, 1.4), (-4.6, 2.2), (2.6, 3.4), (-1.6, 3.6))):
    ok, top, *_ = sc.ray_cast(dg, Vector((x, y, 12.0)), Vector((0, 0, -1)))
    assert ok, f"grass ray missed at {x},{y}"
    grass(f"{A}_grass_{len(GRASS) + j + 1:02d}", top, 600 + j)

# ---------------------------------------------------------------- clouds (metaball -> mesh, flat underside, decimated)
def cloud(name, lobes, zbottom, target, seed):
    mb = bpy.data.metaballs.new(f"mb_{name}")
    mb.resolution = mb.render_resolution = 0.13
    mb.threshold = 0.6
    ob = bpy.data.objects.new(f"mb{seed}", mb)
    sc.collection.objects.link(ob)
    for (x, y, z, r) in lobes:
        e = mb.elements.new()
        e.co = (x, y, z)
        e.radius = r * 1.45  # metaball surface sits at ~0.58 r for threshold 0.6
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zbottom), plane_no=(0, 0, 1), clear_inner=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    tmp = bpy.data.objects.new("dec", me)
    sc.collection.objects.link(tmp)
    d = tmp.modifiers.new("dec", "DECIMATE")
    d.ratio = target / max(1, len(me.polygons))
    bpy.context.view_layer.update()
    me2 = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.meshes.remove(me)
    bm = bmesh.new()
    bm.from_mesh(me2)
    bpy.data.meshes.remove(me2)
    rnd = random.Random(seed)
    for v in bm.verts:
        if v.co.z > zbottom + 0.05:
            v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.02
    co = [v.co for v in bm.verts]
    pivot = Vector((sum(c.x for c in co) / len(co), sum(c.y for c in co) / len(co), zbottom))
    return make_obj(name, bm, "cloud", ["cloud"], pivot=pivot, style="lowpoly")


# lobes as in the concept: a row of distinct domes, biggest over the summit, small lobes at the tips
cloud(f"{A}_cloud_01", [
    (-0.5, 0.5, 8.35, 0.62), (0.35, 0.4, 8.95, 0.8), (1.45, 0.5, 9.3, 1.02), (2.65, 0.5, 9.05, 0.88),
    (3.6, 0.4, 8.45, 0.64), (1.6, 1.3, 8.7, 0.85), (0.9, -0.2, 8.35, 0.64), (2.4, -0.2, 8.35, 0.64),
    (1.6, -0.5, 8.3, 0.6), (2.3, 1.6, 8.45, 0.65), (0.7, 1.4, 8.4, 0.6),
], 7.75, 280, 1)
cloud(f"{A}_cloud_02", [
    (-3.85, 1.0, 6.85, 0.48), (-3.15, 1.0, 7.25, 0.68), (-2.25, 1.0, 7.45, 0.72), (-1.45, 1.0, 7.0, 0.5),
    (-2.65, 1.6, 7.1, 0.62), (-2.65, 0.4, 6.95, 0.58),
], 6.4, 260, 2)
# on the peak's right flank, standing out in front of it (half outside the cone) as in the concept
cloud(f"{A}_cloud_03", [
    (2.55, -1.0, 6.62, 0.42), (3.05, -1.0, 6.85, 0.6), (3.65, -0.95, 6.8, 0.52), (4.1, -1.0, 6.62, 0.38),
    (3.3, -0.65, 6.75, 0.5), (3.25, -1.25, 7.05, 0.48),
], 6.36, 200, 3)

bpy.context.view_layer.update()
tot = sum(len(o.data.polygons) for o in sc.objects if o.type == "MESH")
print("OBJECTS", len([o for o in sc.objects if o.type == "MESH"]), "FACES", tot)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
