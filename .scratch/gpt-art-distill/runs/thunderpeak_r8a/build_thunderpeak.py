"""Thunderpeak build: rebuilds the whole asset from an empty scene and saves thunderpeak.blend.

Run: blender -b --factory-startup --python build_thunderpeak.py
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
A = "thunderpeak"

bpy.ops.wm.read_factory_settings(use_empty=True)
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
    "rock": mat("rock", (0.25, 0.20, 0.55)),
    "dark": mat("tunnel_dark", (0.03, 0.015, 0.01)),
    "glow": mat("glow", (1.0, 0.72, 0.08), emit=3.0),
    "wood": mat("wood", (0.40, 0.20, 0.08)),
    "wood_trim": mat("wood_trim", (0.55, 0.30, 0.12)),
    "metal": mat("metal", (0.12, 0.08, 0.06)),
    "cream": mat("cream", (0.95, 0.85, 0.65)),
    "cloud": mat("cloud", (0.92, 0.90, 0.97)),
    "grass": mat("grass", (0.85, 0.65, 0.05)),
}

# ---------------------------------------------------------------- hierarchy
root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLL = {}


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(f"{A}_{name}")
        sc.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


def make_obj(name, bm, mats, cname, sharp_deg=35, mat_index=None):
    """bm in world coords. mats: list of materials; mat_index: optional per-face index list."""
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if mat_index is not None:
        me.polygons.foreach_set("material_index", mat_index)
    o = bpy.data.objects.new(name, me)
    coll(cname).objects.link(o)
    o.parent = root
    o["sharp_deg"] = sharp_deg
    return o


def cleanup(bm, dist=1e-4):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=dist)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def hull_bm(pts, seed, cuts):
    """Convex hull of the points, then planar slices: each slice adds one large flat facet with a hard crease.
    cuts: list of (count, (up_min, up_max), (depth_min, depth_max)[, (az_min, az_max)]); up = vertical share of the
    slice normal, depth = fraction of the hull's extent along that normal that the slice removes, az = allowed
    plan direction of the normal in radians (default all round)."""
    rnd = random.Random(seed * 7 + 1)
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    r = bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=list(set(r["geom_interior"]) | set(r["geom_unused"])), context="VERTS")
    for count, up, depth, *az in cuts:
        for _ in range(count):
            a = rnd.uniform(*(az[0] if az else (0, 2 * math.pi)))
            n = Vector((math.cos(a), math.sin(a), rnd.uniform(*up))).normalized()
            proj = [v.co.dot(n) for v in bm.verts]
            off = max(proj) - rnd.uniform(*depth) * (max(proj) - min(proj))
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=n * off,
                                   plane_no=n, clear_outer=True)
            bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    cleanup(bm)
    return bm


# ---------------------------------------------------------------- rock generators
MC = Vector((0.6, 0.8))  # mountain axis in plan: tier tops tilt away from it, tier bodies lean into it


def rock_pts(cx, cy, z0, w, d, h, seed, taper=0.8):
    """Irregular ledge block: near-vertical faceted sides, a chamfered rim, and a flat top tilted outward 14-20 deg.
    All rings share one irregular 5-7 sided polygon, so the sides stay large planes of unequal width;
    the body leans into the mountain. Rim height and chamfer vary per block, so no two read alike."""
    rnd = random.Random(seed)
    out = (Vector((cx, cy)) - MC).normalized()
    tilt = -out * rnd.uniform(0.26, 0.36) + Vector((rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05)))
    lean = -out * 0.14  # fronts slope back into the mountain: terraces, not crates
    n = rnd.choice((5, 6))  # 7+ uneven sides drop below the sharp angle and shade like a drum
    ph = rnd.uniform(0, 2 * math.pi)
    poly = [(ph + 2 * math.pi * i / n + rnd.uniform(-0.2, 0.2), rnd.uniform(0.78, 1.08)) for i in range(n)]
    taper *= rnd.uniform(0.84, 0.94)
    pts = []
    shoulder = rnd.uniform(0.9, 0.95)  # sides lean in: a trapezoid narrowing to the top, not a box
    for t, s in ((0.0, 1.0), (rnd.uniform(0.72, 0.85), shoulder), (1.0, taper * shoulder)):
        for a, r in poly:
            x = math.cos(a) * w / 2 * r * s
            y = math.sin(a) * d / 2 * r * s
            z = z0 + t * h + (tilt[0] * x + tilt[1] * y if t else 0.0)
            pts.append((cx + x + lean[0] * t * h, cy + y + lean[1] * t * h, z))
    return pts


def peak_pts(rings, apex, seed):
    """rings: (z, xmin, xmax, ymin, ymax, bulge). apex: list of points.
    All rings share one phase, so the hull forms long flanks with hard vertical ridges, not a twisted smooth cone;
    a ring's bulge (min, max radius factor per corner) kinks some flanks so each face breaks into 2-3 planes."""
    rnd = random.Random(seed)
    ph = rnd.uniform(0, 2 * math.pi)
    k = 6  # 7+ uneven sides leave narrow flanks under the sharp angle that shade as smooth dark bands
    poly = [(ph + 2 * math.pi * i / k + rnd.uniform(-0.2, 0.2), rnd.uniform(0.9, 1.05)) for i in range(k)]
    pts = []
    for z, x0, x1, y0, y1, (b0, b1) in rings:
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        for a, r in poly:
            r *= rnd.uniform(b0, b1)
            pts.append((cx + math.cos(a) * rx * r, cy + math.sin(a) * ry * r, z))
    return pts + list(apex)


ROCKS = []


ROCK_CUTS = [(2, (0.8, 1.6), (0.05, 0.12)), (3, (-0.1, 0.25), (0.06, 0.14))]  # rim chamfers, side facet breaks
# all round: shallow trims; back half (+Y, away from the bolt): deeper slices that break the big back planes
PEAK_CUTS = [(8, (0.0, 0.45), (0.02, 0.06)), (5, (0.1, 0.5), (0.05, 0.1), (0.5, 2.6))]


def add_rock(name, pts, seed, cuts=ROCK_CUTS, cname="rocks", sharp=30):
    o = make_obj(f"{A}_{name}", hull_bm(pts, seed, cuts), [M["rock"], M["dark"]], cname, sharp)
    ROCKS.append(o)
    return o


# Primary: two faceted pyramids with straight flanks kinked by a mid ring; blunt tops sit inside the clouds
add_rock("peak_main_01", peak_pts([
    (0.0, -3.2, 5.2, -2.4, 4.2, (1.0, 1.0)),
    (3.8, -1.75, 4.05, -1.35, 3.15, (0.97, 1.12)),
    (7.2, -0.1, 2.75, -0.2, 2.4, (1.0, 1.0)),  # top as deep as its cloud, so the cloud caps it, not a lollipop
], [(1.3, 0.9, 8.4), (1.8, 1.2, 8.2)], 11), 11, PEAK_CUTS, "peaks", 30)
add_rock("peak_left_01", peak_pts([
    (0.0, -4.6, 0.4, -1.4, 4.2, (1.0, 1.0)),
    (3.2, -3.6, -0.45, -0.4, 3.0, (0.95, 1.16)),
    (6.1, -2.75, -1.1, 0.45, 2.0, (1.0, 1.0)),
], [(-2.2, 1.2, 6.95), (-1.6, 1.4, 6.8)], 12), 12, PEAK_CUTS, "peaks", 30)

# Secondary: ledge tiers, each wider than tall, stepping down the flanks (large at the base, smaller higher up)
# (name, cx, cy, z0, w, d, h, seed, taper)
CHUNKS = [
    # front mass
    ("portal", -0.05, -1.4, 0.0, 4.2, 3.0, 3.9, 22, 0.86),
    ("shoulder", 2.25, -0.6, 3.3, 2.3, 3.6, 1.9, 23, 0.78),
    # left flank, bottom to top
    ("left_foot", -3.55, -1.15, 0.0, 3.9, 3.8, 1.75, 34, 0.8),  # one big base slab
    ("left_jamb_low", -2.05, -1.5, 0.0, 2.0, 2.9, 1.7, 37, 0.8),
    ("left_tier", -3.55, -0.45, 1.45, 3.2, 3.8, 1.6, 33, 0.8),  # medium tier
    ("left_jamb_high", -2.2, -1.1, 1.6, 2.2, 3.7, 1.7, 38, 0.78),
    ("left_mid", -3.6, 0.05, 2.85, 2.3, 3.5, 1.25, 32, 0.76),  # smaller ones higher up
    ("left_ledge", -2.9, 0.25, 3.7, 2.0, 3.6, 1.25, 31, 0.75),
    ("left_saddle", -2.4, 0.3, 3.9, 2.0, 3.2, 1.0, 52, 0.72),
    ("left_pebble", -2.35, -2.85, 0.0, 1.5, 1.2, 0.85, 39, 0.72),
    # right flank, bottom to top
    ("right_jamb_low", 2.15, -1.4, 0.0, 2.4, 3.0, 1.7, 41, 0.82),
    ("right_foot", 3.85, -1.0, 0.0, 3.5, 3.9, 1.95, 44, 0.8),  # one big base slab
    ("right_ledge", 3.0, -0.9, 1.95, 3.2, 3.7, 1.75, 42, 0.78),  # medium tier
    ("right_tier", 4.35, -0.3, 1.9, 2.0, 3.6, 1.45, 45, 0.75),
    ("right_high", 3.3, -0.1, 3.3, 2.7, 3.3, 1.55, 43, 0.74),  # smaller ones higher up
    ("main_step", 2.9, 0.55, 4.4, 2.2, 2.9, 1.0, 51, 0.72),
    ("right_boulder", 2.45, -2.7, 0.0, 1.8, 1.4, 1.1, 46, 0.72),
    ("right_pebble", 3.3, -2.65, 0.0, 1.7, 1.4, 0.95, 48, 0.74),
    # back and sides: two ledge rows wrapping the back of both peaks
    ("back_left", -3.5, 2.3, 0.0, 3.95, 2.4, 2.4, 61, 0.78),
    ("back_mid", -0.8, 3.2, 0.0, 3.6, 2.2, 1.2, 62, 0.8),
    ("back_right", 2.0, 3.4, 0.0, 3.6, 2.4, 2.1, 63, 0.78),
    ("back_corner", 4.3, 1.9, 0.0, 2.8, 3.95, 1.4, 64, 0.78),
    ("side_left", -4.75, 1.1, 0.0, 2.0, 3.95, 1.2, 67, 0.76),
    ("side_right", 5.0, 0.9, 0.0, 2.0, 3.6, 2.6, 68, 0.76),
    ("back_high_r", 3.0, 2.4, 1.0, 3.4, 2.2, 2.1, 65, 0.75),
    ("back_high_l", -2.0, 2.6, 1.0, 3.4, 2.2, 1.9, 66, 0.75),
    ("back_shoulder", 1.0, 2.6, 2.3, 3.8, 2.6, 2.6, 69, 0.72),
    ("back_shoulder_l", -2.7, 1.9, 2.9, 3.0, 2.4, 1.6, 70, 0.72),
    ("back_peak", 2.0, 1.8, 4.6, 2.8, 2.0, 1.4, 71, 0.7),
]
for i, (nm, cx, cy, z0, w, d, h, seed, tp) in enumerate(CHUNKS, 1):
    add_rock(f"rock_{nm}_{i:02d}", rock_pts(cx, cy, z0, w, d, h, seed, tp), seed)

# Ridge slab the bolt runs down: its front face leans back and its top edge tucks into the main peak's face.
_r = random.Random(21)
add_rock(f"rock_ridge_{len(CHUNKS) + 1:02d}", [
    (x + _r.uniform(-0.1, 0.1), y + _r.uniform(-0.08, 0.08), z + _r.uniform(-0.08, 0.08)) for x, y, z in (
        (-2.1, -2.45, 3.0), (-0.5, -2.7, 2.9), (1.45, -2.5, 3.1),
        (-1.95, -2.05, 4.1), (0.2, -2.45, 4.2), (1.5, -1.95, 4.0),  # mid row bulges forward: 2-3 facets, not one slab
        (-2.05, -0.75, 5.15), (-0.6, -0.6, 5.45), (0.45, -0.45, 5.7), (1.55, -0.6, 5.5),  # top edge tucked into the peak
        (-2.25, 0.6, 3.0), (1.65, 0.6, 3.0), (-2.0, 0.4, 5.05), (1.45, 0.4, 5.4))], 21,
    [(3, (0.3, 1.0), (0.04, 0.1))], sharp=30)

bpy.context.view_layer.update()

# ---------------------------------------------------------------- tunnel cut (MANIFOLD boolean)
FLOOR = -0.05  # the cut runs just below the ground, so no rock slab is left on the tunnel floor
# opening: slanted jambs out to the shoulders, then a round arch (8 segments) peaking under the sign
OPEN = [(-0.06 + 1.43 * math.cos(math.pi * (1 - i / 8)), 2.05 + 0.85 * math.sin(math.pi * (1 - i / 8))) for i in range(9)]
OPEN[-1] = (1.37, 2.05)
OPEN += [(1.04, FLOOR), (-1.14, FLOOR)]
Y_MOUTH = -2.3  # tunnel keeps the full opening to here, then narrows and dives into the mountain


def tunnel_cutter():
    """Opening extruded straight through the portal face, then a mine shaft narrowing and sloping down below the
    ground: no inner wall faces the viewer, only a down-facing ceiling, so the mouth falls into shadow even in clay."""
    bm = bmesh.new()
    rings = []
    for y, s, dz in ((-8.0, 1.0, 0.0), (Y_MOUTH, 1.0, 0.0), (0.0, 0.85, -1.4), (2.0, 0.6, -3.2)):
        rings.append([bm.verts.new((-0.06 + (x + 0.06) * s, y, FLOOR + (z - FLOOR) * s + dz)) for x, z in OPEN])
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(len(OPEN)):
            j = (i + 1) % len(OPEN)
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def in_poly(x, z, poly, eps):
    inside = False
    n = len(poly)
    for i in range(n):
        (x1, z1), (x2, z2) = poly[i], poly[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            inside = not inside
        # distance to edge for the boundary tolerance
        ex, ez = x2 - x1, z2 - z1
        t = max(0.0, min(1.0, ((x - x1) * ex + (z - z1) * ez) / (ex * ex + ez * ez)))
        if math.hypot(x - x1 - t * ex, z - z1 - t * ez) < eps:
            return True
    return inside


def bvh_of(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def boolean_rocks(cutter_bm, name):
    """MANIFOLD difference of the cutter from every rock it overlaps; returns the rocks it changed."""
    me = bpy.data.meshes.new(name)
    cutter_bm.to_mesh(me)
    cutter_bm.free()
    cutter = bpy.data.objects.new(name, me)
    sc.collection.objects.link(cutter)
    bpy.context.view_layer.update()
    cut_bvh = bvh_of(cutter)
    hit = []
    for o in ROCKS:
        if not bvh_of(o).overlap(cut_bvh):
            continue
        before = len(o.data.vertices)
        mod = o.modifiers.new("cut", "BOOLEAN")
        mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cutter
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        assert len(new.vertices) != before, f"boolean {name} did nothing on {o.name}"
        o.modifiers.remove(mod)
        old = o.data
        o.data = new
        bpy.data.meshes.remove(old)
        bm = bmesh.new()
        bm.from_mesh(new)
        cleanup(bm, 1e-6)  # MANIFOLD leaves close-but-separate verts where a cutter folds; welding them breaks manifoldness
        # merge the coplanar sliver fans the boolean leaves on big facets, then re-fill them with a beauty triangulation
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.5), verts=bm.verts[:], edges=bm.edges[:])
        cleanup(bm, 1e-6)
        # drop crumbs the cut sliced off (closed shells under 0.5 m): they would float loose inside the mass
        seen = set()
        for v0 in bm.verts[:]:
            if v0 in seen:
                continue
            shell, stack = {v0}, [v0]
            while stack:
                for e in stack.pop().link_edges:
                    for u in e.verts:
                        if u not in shell:
                            shell.add(u)
                            stack.append(u)
            seen |= shell
            co = [v.co for v in shell]
            if max(max(c[i] for c in co) - min(c[i] for c in co) for i in range(3)) < 0.5:
                bmesh.ops.delete(bm, geom=list(shell), context="VERTS")
        bm.to_mesh(new)
        bm.free()
        hit.append(o)
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(me)
    bpy.context.view_layer.update()
    assert hit, f"{name} touched no rock"
    return hit


for o in boolean_rocks(tunnel_cutter(), "tunnel_cutter"):
    for p in o.data.polygons:  # tunnel walls get the dark material
        c = p.center
        p.material_index = 1 if (c.y > Y_MOUTH - 0.4 and in_poly(c.x, c.z, OPEN, 0.05)) else 0

# ---------------------------------------------------------------- rock BVH for projection
rbm = bmesh.new()
for o in ROCKS:
    t = bmesh.new()
    t.from_mesh(o.data)
    t.transform(o.matrix_world)
    tmp = bpy.data.meshes.new("tmp")
    t.to_mesh(tmp)
    t.free()
    rbm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)
ROCK_BVH = BVHTree.FromBMesh(rbm)
rbm.free()


def hit_front(x, z):
    loc, nor, idx, _ = ROCK_BVH.ray_cast(Vector((x, -30.0, z)), Vector((0, 1, 0)))
    assert loc is not None, f"no rock at x={x:.2f} z={z:.2f}"
    if nor.y > 0:
        nor = -nor
    return loc, nor, idx


def hit_down(x, y, z):
    loc, nor, idx, _ = ROCK_BVH.ray_cast(Vector((x, y, z)), Vector((0, 0, -1)))
    return loc if loc is not None else Vector((x, y, 0.0))


# ---------------------------------------------------------------- strips projected on the rock
def strip_sections(path, width, step=0.06, max_miter=1.6, flat=False):
    """Cross-sections of a band of `width` along path [(x, z)], projected on the front of the rock:
    one section per corner and per change of the rock face under either edge.
    flat: sections face -Y at the deeper of their two hits, so a band crossing rocks of different depth
    steps between them instead of folding (used for the legs over the jamb rocks)."""
    P = [Vector((x, z)) for x, z in path]
    hw = width / 2
    segs = [(P[i + 1] - P[i]).normalized() for i in range(len(P) - 1)]
    perp = [Vector((-d.y, d.x)) for d in segs]
    samples = []  # (centre2d, offset2d, must_keep)
    for i, d in enumerate(segs):
        L = (P[i + 1] - P[i]).length
        k = max(1, int(L / step))
        for j in range(k):
            t = j / k
            if j == 0:
                if i == 0:
                    off = perp[0] * hw
                else:
                    m = (perp[i - 1] + perp[i]).normalized()
                    off = m * min(hw / max(m.dot(perp[i]), 1e-3), max_miter * hw)
                samples.append((P[i], off, True))
            elif min(t, 1 - t) * L > width * 1.15:  # no sections near a corner: their inner edge would fold back
                samples.append((P[i] + (P[i + 1] - P[i]) * t, perp[i] * hw, False))
    samples.append((P[-1], perp[-1] * hw, True))

    secs, prev = [], None
    for k, (c, off, keep) in enumerate(samples):
        a, b = c + off, c - off
        la, na, ia = hit_front(a.x, a.y)
        lb, nb, ib = hit_front(b.x, b.y)
        key = (ia, ib)
        if keep or key != prev or k == len(samples) - 1:
            if flat:
                y = max(la.y, lb.y)
                la, lb, na = Vector((la.x, y, la.z)), Vector((lb.x, y, lb.z)), Vector((0, -1, 0))
                nb = na
            secs.append((la, na, lb, nb))
        prev = key
    return secs


def loft(secs, profile):
    """Closed tube through the sections. profile: [(u, h)], u = -1..1 across the band (may overshoot),
    h = offset along the surface normal (+ out of the rock)."""
    bm = bmesh.new()
    rings = []
    for la, na, lb, nb in secs:
        ring = []
        for u, h in profile:
            f = (u + 1) / 2
            ring.append(bm.verts.new(la.lerp(lb, f) + na.lerp(nb, min(max(f, 0), 1)).normalized() * h))
        rings.append(ring)
    n = len(profile)
    for r0, r1 in zip(rings, rings[1:]):
        for q in range(n):
            bm.faces.new((r0[q], r0[(q + 1) % n], r1[(q + 1) % n], r1[q]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    cleanup(bm)
    return bm


# Signature bolt: an inset channel with bevelled walls cut into the facets it crosses, and a glowing core strip
# standing in it, proud of the rock by 16 cm, so the zigzag reads by its own light/shadow edges even in plain gray.
# The two legs below the sign are the same channel, flaring out round the tunnel's jambs down to the ground.
CHANNEL = [(-1.12, 0.6), (1.12, 0.6), (0.6, -0.42), (-0.6, -0.42)]  # bevelled walls, 0.42 deep
CORE = [(-0.5, 0.16), (0.5, 0.16), (0.64, -0.02), (0.58, -0.5), (-0.58, -0.5), (-0.64, -0.02)]  # chamfered top
for name, path, width, flat in (
        ("bolt_01", [(1.5, 7.65), (0.69, 6.77), (1.72, 6.67), (-0.61, 4.80), (1.19, 3.90), (1.0, 3.7)], 0.88, False),
        ("portal_glow_01", [(-1.30, 2.95), (-1.92, 2.0), (-1.46, 0.1)], 0.5, True),  # kinks out ~0.6 m, as drawn
        ("portal_glow_02", [(1.18, 2.95), (1.80, 2.0), (1.36, 0.1)], 0.5, True)):
    secs = strip_sections(path, width, flat=flat)
    boolean_rocks(loft(secs, CHANNEL if not flat else [(-1.12, 1.5), (1.12, 1.5)] + CHANNEL[2:]), f"{name}_cutter")
    make_obj(f"{A}_{name}", loft(secs, CORE), [M["glow"]], "bolt", 35)


# ---------------------------------------------------------------- sign
def box(bm, x0, x1, y0, y1, z0, z1):
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=r["verts"])
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=r["verts"])
    return r["verts"]


def extrude_poly(bm, poly, y0, y1):
    """poly in xz, extruded along y from y0 (front) to y1."""
    vs = [bm.verts.new((x, y0, z)) for x, z in poly]
    f = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    moved = [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=moved, vec=(0, y1 - y0, 0))


def bevel_all(bm, w=0.025):
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=w, segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)


def rivet(bm, x, y, z, r=0.045):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=r, radius2=r * 0.75, depth=0.05,
                                matrix=Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(90), 4, "X"))
    return res


# sign plane: just in front of the rock face above the tunnel
ys = [hit_front(x, z)[0].y for x in (-1.0, -0.1, 0.9) for z in (3.0, 3.4, 3.9)]
T = 0.26  # boards ~1/6 of the sign height thick
SY = min(ys) + 0.3 * T  # back of the sign sunk into the rock face; its front stays proud of the frontmost rock

bm = bmesh.new()
box(bm, -1.22, 1.07, SY - T, SY, 2.97, 3.55)  # lower board
bevel_all(bm, 0.02)
cleanup(bm)
b2 = bmesh.new()
box(b2, -1.30, 1.15, SY - T - 0.05, SY, 2.86, 2.98)  # bottom trim
box(b2, -1.30, 1.15, SY - T - 0.05, SY, 3.54, 3.66)  # top trim
for x in (-1.24, 1.09):
    box(b2, x - 0.065, x + 0.065, SY - T - 0.065, SY - 0.01, 2.83, 3.69)  # side posts (no shared corners with trims)
    # stand-off brace from the post back into the rock, so the side view shows no air behind the sign
    yb = max(hit_front(x, z)[0].y for z in (2.9, 3.3, 3.65)) + 0.12
    if yb > SY:
        box(b2, x - 0.05, x + 0.05, SY - 0.03, yb, 2.9, 3.62)
for x, z in ((-1.24, 2.92), (1.09, 2.92), (-1.24, 3.60), (1.09, 3.60)):
    rivet(b2, x, SY - T - 0.075, z)
bevel_all(b2, 0.012)
cleanup(b2)
me_tmp = bpy.data.meshes.new("t")
b2.to_mesh(me_tmp)
b2.free()
n_board = len(bm.faces)
bm.from_mesh(me_tmp)
bpy.data.meshes.remove(me_tmp)
make_obj(f"{A}_sign_board_01", bm, [M["wood"], M["wood_trim"]], "sign", 35,
         [0] * n_board + [1] * (len(bm.faces) - n_board))

# upper gabled board
GABLE = [(-1.10, 3.66), (0.95, 3.66), (0.95, 4.20), (-0.08, 4.45), (-1.10, 4.20)]
bm = bmesh.new()
extrude_poly(bm, GABLE, SY - T + 0.02, SY)
bevel_all(bm, 0.02)
cleanup(bm)
n_board = len(bm.faces)
b2 = bmesh.new()
# roof trims along the gable
for (x0, z0), (x1, z1) in (((-1.18, 4.18), (-0.08, 4.47)), ((-0.08, 4.47), (1.03, 4.18))):
    vs = box(b2, 0, math.hypot(x1 - x0, z1 - z0) + 0.05, -0.05, 0.05, -0.05, 0.05)
    ang = math.atan2(z1 - z0, x1 - x0)
    bmesh.ops.rotate(b2, verts=vs, cent=(0, 0, 0), matrix=Matrix.Rotation(-ang, 3, "Y"))
    bmesh.ops.translate(b2, verts=vs, vec=(x0 - 0.025 * math.cos(ang), SY - T - 0.03, z0))
for x, z in ((-1.02, 3.75), (0.87, 3.75), (-1.02, 4.12), (0.87, 4.12)):
    rivet(b2, x, SY - T - 0.005, z, 0.04)
cleanup(b2)
me_tmp = bpy.data.meshes.new("t")
b2.to_mesh(me_tmp)
b2.free()
bm.from_mesh(me_tmp)
bpy.data.meshes.remove(me_tmp)
make_obj(f"{A}_sign_board_02", bm, [M["wood"], M["wood_trim"]], "sign", 35,
         [0] * n_board + [1] * (len(bm.faces) - n_board))

# mushroom icon (cream, raised)
cap = [(-0.08 + 0.24 * math.cos(a), 3.98 + 0.17 * math.sin(a)) for a in [math.pi * i / 8 for i in range(9)]]
bm = bmesh.new()
extrude_poly(bm, cap, SY - T - 0.04, SY - T + 0.02)
extrude_poly(bm, [(-0.15, 3.74), (-0.01, 3.74), (-0.03, 3.99), (-0.13, 3.99)], SY - T - 0.035, SY - T + 0.02)
cleanup(bm)
make_obj(f"{A}_sign_icon_01", bm, [M["cream"]], "sign", 35)

# hourglass + dashes (glow inlays on the lower board)
bm = bmesh.new()
extrude_poly(bm, [(-1.05, 3.08), (-0.83, 3.08), (-0.92, 3.26), (-0.83, 3.44), (-1.05, 3.44), (-0.96, 3.26)],
             SY - T - 0.035, SY - T + 0.02)
for i in range(5):
    x = -0.65 + i * 0.32
    box(bm, x, x + 0.18, SY - T - 0.03, SY - T + 0.02, 3.23, 3.29)
cleanup(bm)
make_obj(f"{A}_sign_icon_02", bm, [M["glow"]], "sign", 35)



# ---------------------------------------------------------------- lanterns
def lantern(name, x, y, ztop):
    bm = bmesh.new()
    rot = Matrix.Rotation(math.radians(30), 4, "Z")
    # sized from the concept: ~0.45 m wide, ~0.95 m from hook to base
    box(bm, x - 0.03, x + 0.03, y - 0.03, y + 0.03, ztop - 0.2, ztop)  # hanger
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.28, radius2=0.12, depth=0.16,
                          matrix=Matrix.Translation((x, y, ztop - 0.28)) @ rot)  # cap
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.25, radius2=0.25, depth=0.08,
                          matrix=Matrix.Translation((x, y, ztop - 0.9)) @ rot)  # base
    n_metal = len(bm.faces)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.21, radius2=0.21, depth=0.54,
                          matrix=Matrix.Translation((x, y, ztop - 0.6)) @ rot)  # glowing body
    cleanup(bm)
    idx = [0] * n_metal + [1] * (len(bm.faces) - n_metal)
    o = make_obj(name, bm, [M["metal"], M["glow"]], "lanterns", 35, idx)
    o["origin"] = (x, y, ztop)
    return o


lantern(f"{A}_lantern_01", -0.81, SY - T / 2, 2.86)
lantern(f"{A}_lantern_02", 0.67, SY - T / 2 + 0.02, 2.86)


# ---------------------------------------------------------------- clouds (metaballs -> mesh -> decimate)
def cloud(name, lobes, cut_z, box_min, box_max, tris, seed, droop=0.5):
    mb = bpy.data.metaballs.new(name + "mb")
    mb.resolution = mb.render_resolution = 0.06
    mo = bpy.data.objects.new(name + "mb", mb)
    sc.collection.objects.link(mo)
    for x, y, z, r in lobes:
        e = mb.elements.new()
        e.co, e.radius = (x, y, z), r
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mo.evaluated_get(dg))
    bpy.data.objects.remove(mo)
    bpy.data.metaballs.remove(mb)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, cut_z),
                           plane_no=(0, 0, 1), clear_inner=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    cleanup(bm)
    bm.to_mesh(me)
    bm.free()
    to = bpy.data.objects.new(name + "dec", me)
    sc.collection.objects.link(to)
    d = to.modifiers.new("dec", "DECIMATE")
    d.ratio = tris / sum(len(p.vertices) - 2 for p in me.polygons)
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(to.evaluated_get(dg))
    bpy.data.objects.remove(to)
    bpy.data.meshes.remove(me)
    bm = bmesh.new()
    bm.from_mesh(me2)
    bpy.data.meshes.remove(me2)
    lo = Vector([min(v.co[i] for v in bm.verts) for i in range(3)])
    hi = Vector([max(v.co[i] for v in bm.verts) for i in range(3)])
    rnd = random.Random(seed)
    span = Vector(box_max) - Vector(box_min)
    for v in bm.verts:
        u = Vector([(v.co[i] - lo[i]) / (hi[i] - lo[i]) for i in range(3)])
        if u.z > 0.02:  # keep the flat underside flat
            u += Vector([rnd.uniform(-0.012, 0.012) for _ in range(3)])
        v.co = Vector(box_min) + Vector([u[i] * span[i] for i in range(3)])
        if u.z < 0.3:  # front and back skirts droop over the summit's flanks, so the cloud wraps it, not perches
            v.co.z -= droop * (2 * u.y - 1) ** 2 * (1 - u.z / 0.3)
    cleanup(bm)
    return make_obj(name, bm, [M["cloud"]], "clouds", 20)


# base-heavy heaps: the widest row of puffs wraps the summit, smaller puffs stack on top, and a skirt puff
# hangs over the peak tip so the cloud sits down on the rock instead of perching on it like a cap
cloud(f"{A}_cloud_01", [(-0.85, 0, 0.0, 0.48), (-0.4, 0.05, 0.05, 0.6), (0.15, -0.05, 0.08, 0.64),
                        (0.65, 0.05, 0.02, 0.56), (0.95, 0, -0.05, 0.52), (-0.2, 0, 0.42, 0.56), (0.45, 0, 0.38, 0.55),
                        (0.0, 0.35, 0.0, 0.55), (0.1, -0.35, 0.0, 0.52), (0.05, 0, -0.3, 0.5)],
      -0.42, (-0.76, -0.45, 6.95), (3.48, 1.95, 9.1), 420, 71)
cloud(f"{A}_cloud_02", [(-0.75, 0, 0, 0.5), (-0.3, 0.05, 0.05, 0.62), (0.25, 0, 0.05, 0.6), (0.7, 0, 0.0, 0.5),
                        (-0.05, 0, 0.4, 0.52), (0, 0.3, 0, 0.5), (0, -0.3, 0.02, 0.5), (0.05, 0, -0.3, 0.48)],
      -0.42, (-3.66, 0.15, 5.8), (-0.76, 2.25, 7.35), 340, 72, droop=0.0)  # a skirt here reads as a ring from the side
cloud(f"{A}_cloud_03", [(-0.55, 0, 0, 0.5), (-0.05, 0, 0.12, 0.62), (0.5, 0, 0.02, 0.52), (0.0, 0.3, 0.05, 0.5)],
      -0.05, (2.05, 0.0, 5.75), (4.0, 1.3, 6.7), 220, 73, droop=0.0)  # flank cloud: no summit to wrap


# ---------------------------------------------------------------- grass tufts
def tuft(name, base, seed, size=1.0):
    rnd = random.Random(seed)
    bm = bmesh.new()
    n = rnd.randint(4, 5)
    for i in range(n):
        a = 2 * math.pi * i / n + rnd.uniform(-0.4, 0.4)
        out = Vector((math.cos(a), math.sin(a) * 0.6, 0))
        h = size * rnd.uniform(0.6, 1.0)
        bw = 0.16 * size  # half-width at the base: wedge-shaped, thick blades
        lean = rnd.uniform(0.45, 0.8)  # blades fan out from one root
        rings = []
        side = Vector((-out.y, out.x, 0))
        for t, s in ((0.0, 1.0), (0.35, 0.9), (0.7, 0.55)):  # curved, tapered blade fanning out from the base
            c = base + out * (0.03 + lean * h * t * t) + Vector((0, 0, h * t))
            rings.append([bm.verts.new(c + side * bw * s), bm.verts.new(c - side * bw * s),
                          bm.verts.new(c - out * bw * 0.35 * s)])
        tip = bm.verts.new(base + out * (0.03 + lean * h) + Vector((0, 0, h)))
        for r0, r1 in zip(rings, rings[1:]):
            for q in range(3):
                bm.faces.new((r0[q], r0[(q + 1) % 3], r1[(q + 1) % 3], r1[q]))
        for q in range(3):
            bm.faces.new((rings[-1][q], rings[-1][(q + 1) % 3], tip))
        bm.faces.new(rings[0][::-1])
    cleanup(bm)
    o = make_obj(name, bm, [M["grass"]], "grass", 60)
    o["origin"] = tuple(base)
    return o


GRASS = [(-3.46, 4.85), (-1.26, 5.5), (-3.46, 3.05), (-2.61, 0.45), (2.74, 3.9), (3.94, 2.05), (1.94, 0.4)]
for i, (x, z) in enumerate(GRASS, 1):
    # concept spots sit on ledge tops: drop onto the first ledge top at or just below the spot
    z = next(zz for zz in (z, z - 0.3, z - 0.6, z - 0.9) if ROCK_BVH.ray_cast(Vector((x, -30.0, zz)), Vector((0, 1, 0)))[0])
    p, _, _ = hit_front(x, z)
    top = hit_down(x, p.y + 0.3, z + 1.2)
    tuft(f"{A}_grass_{i:02d}", top - Vector((0, 0, 0.03)), 80 + i)

# ---------------------------------------------------------------- finalize: origins, shading, UVs
for o in [o for o in sc.objects if o.type == "MESH"]:
    me = o.data
    if "origin" in o:
        org = Vector(o["origin"])
        del o["origin"]
    else:
        vs = [v.co for v in me.vertices]
        org = Vector(((min(v.x for v in vs) + max(v.x for v in vs)) / 2,
                      (min(v.y for v in vs) + max(v.y for v in vs)) / 2, min(v.z for v in vs)))
    me.transform(Matrix.Translation(-org))
    o.location = org
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(o["sharp_deg"]))
    del o["sharp_deg"]

bpy.ops.object.select_all(action="DESELECT")
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
print("BUILD OK", len(meshes), "meshes")
