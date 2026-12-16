"""Thunderpeak: stylized faceted mountain with a lightning-bolt inlay, mine tunnel, wooden sign, lanterns, clouds, grass.

Run: blender -b --factory-startup --python build_thunderpeak.py
Units: metres-ish, 1 unit ~ 1 m. Front = -Y, ground at z=0, tunnel centred on x=0.
Form hierarchy: primary = rock massif (core + tiered blocks + two peaks, unioned into one shell);
secondary = tunnel cut, bolt inlay, clouds, sign; tertiary = sign bolts/icons, lanterns, grass.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
NAME = "thunderpeak"

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.metaballs):
    for d in list(coll):
        coll.remove(d)

scene = bpy.context.scene
COL = bpy.data.collections.new(NAME)
scene.collection.children.link(COL)


def make_mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{NAME}_{name}")
    m.diffuse_color = (*rgb, 1.0)
    bsdf = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
        if emit:
            bsdf.inputs["Emission Color"].default_value = (*rgb, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "rock": make_mat("rock", (0.30, 0.22, 0.62)),
    "tunnel": make_mat("tunnel_dark", (0.05, 0.03, 0.02)),
    "bolt": make_mat("bolt_glow", (1.0, 0.78, 0.08), emit=4.0),
    "cloud": make_mat("cloud", (0.93, 0.90, 0.97)),
    "wood": make_mat("wood", (0.40, 0.20, 0.08)),
    "wood_dark": make_mat("wood_dark", (0.24, 0.11, 0.05)),
    "metal": make_mat("metal", (0.55, 0.38, 0.20)),
    "icon": make_mat("icon_cream", (0.95, 0.86, 0.66)),
    "icon_gold": make_mat("icon_gold", (1.0, 0.80, 0.10), emit=1.5),
    "glow": make_mat("lantern_glow", (1.0, 0.70, 0.20), emit=6.0),
    "grass": make_mat("grass", (0.85, 0.70, 0.05)),
}


# ---------------------------------------------------------------- helpers
def new_obj(name, bm, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    COL.objects.link(ob)
    return ob


def bm_of(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    return bm


def hull(pts, dissolve_deg=3.0):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    res = bmesh.ops.convex_hull(bm, input=vs)
    junk = list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
    bmesh.ops.delete(bm, geom=junk, context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(dissolve_deg), verts=bm.verts[:], edges=bm.edges[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def rock_pts(cx, cy, z0, sx, sy, h, seed, sides=6, taper=0.82, chamfer=0.14, top_inset=0.85):
    """Chamfered faceted block: footprint ring, shoulder ring, inset top ring (gives the bevelled ledge read).
    Sides lean in (taper) and the top slopes down toward the viewer and away from the mountain axis,
    so blocks read as weathered terraces rather than upright prisms."""
    rng = random.Random(seed)
    off = rng.uniform(0, math.tau)
    angs = [off + (i + rng.uniform(-0.28, 0.28)) * math.tau / sides for i in range(sides)]
    rad = [rng.uniform(0.86, 1.1) for _ in range(sides)]
    tx = -math.copysign(0.13, cx - 0.5) + rng.uniform(-0.04, 0.04)
    ty = 0.28 + rng.uniform(-0.05, 0.05)  # tops tip toward the camera so terraces read even from a low angle
    pts = []

    def ring(t, scale, jit, zjit):
        z = h * t
        for a, r in zip(angs, rad):
            a2 = a + rng.uniform(-jit, jit)
            x, y = math.cos(a2) * sx * r * scale, math.sin(a2) * sy * r * scale
            zz = z + (x * tx + y * ty) * t + rng.uniform(-zjit, zjit) * h
            pts.append(Vector((cx + x, cy + y, z0 + zz)))

    ring(0.0, 1.0, 0.04, 0.0)
    ring(0.45, (1 + taper) / 2 * 1.02, 0.18, 0.05)
    ring(1 - chamfer, taper, 0.10, 0.03)
    ring(1.0, taper * top_inset, 0.12, 0.012)
    return pts


def peak_pts(base, rx, ry, h, tip_off, seed, sides=6):
    rng = random.Random(seed)
    tip = base + Vector((tip_off[0], tip_off[1], h))
    off = rng.uniform(0, math.tau)
    pts = [tip]
    for t, s in ((0.0, 1.0), (0.22, 0.82), (0.45, 0.6), (0.68, 0.38), (0.87, 0.16)):
        c = base.lerp(tip, t)
        c.z = base.z + h * t
        rot = off + t * 0.35  # slight twist so ridges spiral instead of running ruler-straight
        for i in range(sides):
            a = rot + (i + rng.uniform(-0.2, 0.2)) * math.tau / sides
            r = s * rng.uniform(0.86, 1.1)
            pts.append(c + Vector((math.cos(a) * rx * r, math.sin(a) * ry * r, rng.uniform(-0.05, 0.05) * h)))
    return pts


def loft(bm, center, rings, sides, rot=0.0, sy=1.0):
    """Closed lathe from (z, r) rings, bottom to top; r == 0 is a pole."""
    loops = []
    for z, r in rings:
        if r <= 1e-5:
            loops.append([bm.verts.new(center + Vector((0, 0, z)))])
        else:
            loops.append([bm.verts.new(center + Vector((math.cos(rot + math.tau * i / sides) * r,
                                                        math.sin(rot + math.tau * i / sides) * r * sy, z)))
                          for i in range(sides)])
    faces = []
    for a, b in zip(loops, loops[1:]):
        n = max(len(a), len(b))
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1:
                faces.append(bm.faces.new((a[0], b[i], b[j])))
            elif len(b) == 1:
                faces.append(bm.faces.new((a[i], a[j], b[0])))
            else:
                faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
    for cap in (loops[0], loops[-1]):
        if len(cap) > 2:
            faces.append(bm.faces.new(cap))
    return faces


def prism(bm, pts2d, y0, y1, ox=0.0, oz=0.0, mat=0):
    """Extrude an (x, z) outline from y0 to y1."""
    v0 = [bm.verts.new((ox + x, y0, oz + z)) for x, z in pts2d]
    v1 = [bm.verts.new((ox + x, y1, oz + z)) for x, z in pts2d]
    n = len(pts2d)
    fs = [bm.faces.new(v0), bm.faces.new(list(reversed(v1)))]
    fs += [bm.faces.new((v0[i], v0[(i + 1) % n], v1[(i + 1) % n], v1[i])) for i in range(n)]
    for f in fs:
        f.material_index = mat
    return fs


def box(bm, center, size, bevel=0.0, mat=0):
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(center) @ Matrix.Diagonal((*size, 1.0)))
    vs = res["verts"]
    edges = list({e for v in vs for e in v.link_edges})
    geom_faces = list({f for v in vs for f in v.link_faces})
    if bevel:
        out = bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES", profile=0.5)
        geom_faces = list(set(geom_faces) | set(out["faces"]))
        geom_faces = [f for f in geom_faces if f.is_valid]
    for f in geom_faces:
        f.material_index = mat
    return geom_faces


def box_uv(bm, scale=0.25):
    for layer in list(bm.loops.layers.uv.values()):
        bm.loops.layers.uv.remove(layer)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            co = lp.vert.co
            lp[uv].uv = ((co.y, co.z), (co.x, co.z), (co.x, co.y))[ax]
            lp[uv].uv *= scale


def finish(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    box_uv(bm)


def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)


# ---------------------------------------------------------------- primary: rock massif
# (cx, cy, z0, sx, sy, h, sides) -- tiers read front-to-back like the concept terraces
ROCKS = [
    # ground tier, front (x/z read off the concept front view; widths overlap so tiers read as one massif)
    (-3.95, -3.1, 0.0, 1.45, 1.15, 1.65, 6),  # big bottom-left boulder
    (-4.6, -2.0, 0.0, 1.6, 1.5, 3.3, 6),      # left block stacked behind it
    (-5.9, -0.9, 0.0, 1.0, 1.8, 2.3, 5),      # far-left wing
    (-2.0, -3.95, 0.0, 0.55, 0.5, 0.75, 5),   # pebble by the mouth
    (-2.3, -2.7, 0.0, 1.45, 1.45, 4.0, 6),    # left tunnel jamb
    (2.9, -2.55, 0.0, 1.75, 1.5, 4.0, 6),     # right tunnel jamb
    (2.75, -3.75, 0.0, 1.3, 0.95, 1.5, 6),    # right bottom boulder
    (1.55, -4.05, 0.0, 0.48, 0.45, 0.75, 5),  # pebble right of mouth
    (4.85, -2.35, 0.0, 1.5, 1.4, 2.1, 6),     # right low block
    (4.9, -0.6, 1.6, 1.4, 1.5, 2.4, 5),       # right side upper block, set back from the low block
    (5.9, -0.2, 0.0, 0.9, 1.9, 2.4, 5),       # right wing base
    (0.0, -2.45, 2.3, 2.4, 1.2, 2.2, 7),      # lintel block above the mouth, ties both jambs (sign hangs here)
    # middle tier
    (-4.0, -0.9, 2.6, 1.5, 1.5, 2.6, 6),      # left mid ledge, set back on the left block
    (-2.1, -1.3, 3.5, 1.6, 1.4, 2.7, 6),      # centre-left ledge under left peak
    (3.0, -1.3, 3.6, 1.6, 1.5, 2.6, 6),       # right shoulder ledge of main peak
    # back tier (keeps side/back silhouettes stepped, not one smooth cone)
    (-2.6, 3.0, 0.0, 2.4, 1.8, 3.2, 6),
    (2.4, 3.6, 0.0, 2.8, 1.8, 3.6, 7),
    (5.0, 2.2, 0.0, 1.5, 1.8, 2.8, 6),
    (-5.3, 1.9, 0.0, 1.3, 1.6, 2.9, 5),
    (0.6, 4.4, 3.0, 1.8, 1.2, 2.0, 6),
    (-3.9, 2.7, 2.6, 1.4, 1.2, 1.9, 6),       # back ledges so the rear reads stepped like the front
    (3.7, 3.0, 3.0, 1.5, 1.2, 2.0, 6),
    (1.2, 2.5, 4.3, 1.3, 1.1, 1.7, 5),
    # core under the left peak
    (-1.5, 0.8, 0.0, 3.5, 3.0, 5.0, 7),
]

TUN_W, TUN_WALL, TUN_BACK = 1.05, 1.6, 2.6   # half width, straight wall height, back wall y


def tunnel_profile(w, wall, segs=8, floor=0.02):
    pts = [(-w, floor), (w, floor)]
    pts += [(w, wall)]
    pts += [(w * math.cos(math.pi * i / segs), wall + w * math.sin(math.pi * i / segs)) for i in range(1, segs)]
    pts += [(-w, wall)]
    return pts


def boolean_merge(bms, cutter_bm=None, decimate=1.0):
    """Union closed bmeshes into one shell (optionally minus a cutter, then collapse-decimated);
    consumes the inputs, returns a bmesh.
    MANIFOLD solver: every operand is closed; EXACT silently returned the base mesh for this input."""
    tmp = bpy.data.collections.new("tmp_bool")
    scene.collection.children.link(tmp)

    def as_obj(bm, coll):
        me = bpy.data.meshes.new("tmp_bool")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("tmp_bool", me)
        coll.objects.link(ob)
        return ob

    base = as_obj(bms[0], scene.collection)
    for bm in bms[1:]:
        as_obj(bm, tmp)
    if len(bms) > 1:
        u = base.modifiers.new("union", "BOOLEAN")
        u.operation, u.operand_type, u.solver = "UNION", "COLLECTION", "MANIFOLD"
        u.collection = tmp
    cut = None
    if cutter_bm:
        cut = as_obj(cutter_bm, scene.collection)
        d = base.modifiers.new("cut", "BOOLEAN")
        d.operation, d.object, d.solver = "DIFFERENCE", cut, "MANIFOLD"
    if decimate < 1.0:
        base.modifiers.new("dec", "DECIMATE").ratio = decimate
    apply_mods(base)
    out = bm_of(base)
    for ob in [base, cut, *tmp.objects]:
        if ob:
            me = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(tmp)
    bmesh.ops.remove_doubles(out, verts=out.verts[:], dist=1e-4)
    bmesh.ops.dissolve_degenerate(out, edges=out.edges[:], dist=1e-4)
    return out


# lightning bolt, front-view (x, z) polylines: one bolt from the summit into the sign, two arms flanking the mouth
BOLT_UPPER = [(1.7, 9.0), (0.7, 7.75), (2.15, 7.6), (-0.65, 5.75), (0.7, 5.6), (0.1, 4.6)]
BOLT_LEFT = [(-1.6, 3.15), (-2.1, 1.75), (-1.45, 0.35)]
BOLT_RIGHT = [(1.5, 3.15), (2.0, 1.7), (1.4, 0.35)]
BOLTS = [(BOLT_UPPER, 0.28, False), (BOLT_LEFT, 0.26, True), (BOLT_RIGHT, 0.26, True)]  # (path, half width, pointed end)
GROOVE = 0.22  # inlay channel depth along Y


def bolt_outline(poly, hw, tip):
    """Closed 2D outline of a mitred zigzag band; optional pointed tip at the last point."""
    P = [Vector(p) for p in poly]

    def perp(d):
        d = d.normalized()
        return Vector((-d.y, d.x))

    left, right = [], []
    for i, p in enumerate(P):
        if i == 0:
            n, k = perp(P[1] - P[0]), 1.0
        elif i == len(P) - 1:
            n, k = perp(P[i] - P[i - 1]), 1.0
        else:
            n1, n2 = perp(P[i] - P[i - 1]), perp(P[i + 1] - P[i])
            n = (n1 + n2).normalized()
            k = 1.0 / max(0.35, n.dot(n1))
        left.append(p + n * hw * k)
        right.append(p - n * hw * k)
    if tip:
        d = (P[-1] - P[-2]).normalized()
        return left[:-1] + [P[-1] + d * hw * 1.6] + right[:-1][::-1]
    return left + right[::-1]


def inside_2d(p, poly):
    c = False
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if (a.y > p.y) != (b.y > p.y) and p.x < a.x + (p.y - a.y) * (b.x - a.x) / (b.y - a.y):
            c = not c
    return c


def near_outline(p, poly, eps):
    for a, b in zip(poly, poly[1:] + poly[:1]):
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
        if (a + ab * t - p).length < eps:
            return True
    return False


def add_groove_cutter(bm, outline, bvh, step=0.18):
    """Heightfield prism: front cap far in front, back cap = rock surface pushed GROOVE deeper along Y."""
    from mathutils.geometry import delaunay_2d_cdt
    bnd = []
    for a, b in zip(outline, outline[1:] + outline[:1]):
        n = max(1, math.ceil((b - a).length / step))
        bnd += [a.lerp(b, k / n) for k in range(n)]
    xs, zs = [p.x for p in outline], [p.y for p in outline]
    inner = []
    gx = min(xs)
    while gx < max(xs):
        gz = min(zs)
        while gz < max(zs):
            q = Vector((gx, gz))
            if inside_2d(q, outline) and not near_outline(q, outline, step * 0.45):
                inner.append(q)
            gz += step
        gx += step
    verts, _, faces, *_ = delaunay_2d_cdt(bnd + inner, [], [list(range(len(bnd)))], 1, 1e-5)

    def depth(p):
        loc = bvh.ray_cast(Vector((p.x, -30.0, p.y)), Vector((0, 1, 0)))[0]
        return loc.y + GROOVE if loc is not None else -6.0

    front = [bm.verts.new((p.x, -12.0, p.y)) for p in verts]
    back = [bm.verts.new((p.x, depth(p), p.y)) for p in verts]
    edge_count = {}
    for f in map(list, faces):
        bm.faces.new([front[i] for i in reversed(f)])
        bm.faces.new([back[i] for i in f])
        for a, b in zip(f, f[1:] + f[:1]):
            key = (min(a, b), max(a, b))
            edge_count[key] = edge_count.get(key, 0) + 1
    for (a, b), cnt in edge_count.items():
        if cnt == 1:
            bm.faces.new((front[a], front[b], back[b], back[a]))


def build_rock():
    parts = [hull(rock_pts(cx, cy, z0, sx, sy, h, seed=100 + i, sides=sides))
             for i, (cx, cy, z0, sx, sy, h, sides) in enumerate(ROCKS)]
    # two peaks: main (centre-right, tall, leaning toward viewer) and left (smaller)
    # cones are wide (silhouette slopes match the concept) but shallow in depth so the ledges stand proud of them
    parts.append(hull(peak_pts(Vector((1.4, 1.0, 0.0)), 5.3, 4.0, 9.3, (0.1, -0.7), seed=7, sides=7)))
    parts.append(hull(peak_pts(Vector((-3.0, 0.9, 0.0)), 3.9, 3.0, 7.8, (0.3, -0.6), seed=11, sides=6)))
    massif = boolean_merge(parts)
    pre_bvh = BVHTree.FromBMesh(massif)

    # tunnel cutter: straight through the mouth, then narrowing toward the back wall for perspective depth
    cut_bm = bmesh.new()
    prof = tunnel_profile(TUN_W, TUN_WALL)
    loops = [[cut_bm.verts.new((x * s, y, max(0.02, z * s))) for x, z in prof]
             for y, s in ((-8.0, 1.0), (-2.6, 1.0), (TUN_BACK, 0.72))]
    n = len(prof)
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            cut_bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    cut_bm.faces.new(loops[0])
    cut_bm.faces.new(loops[-1])
    # bolt inlay channels (disjoint from the tunnel cutter, so one operand holds all islands)
    outlines = [bolt_outline(p, hw, tip) for p, hw, tip in BOLTS]
    for ol in outlines:
        add_groove_cutter(cut_bm, ol, pre_bvh)
    bmesh.ops.recalc_face_normals(cut_bm, faces=cut_bm.faces[:])
    bm = boolean_merge([massif], cut_bm)
    # clean the boolean seams: weld near-coincident verts, drop slivers, merge coplanar facets into single faces
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.004)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=0.004)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(2.0), verts=bm.verts[:], edges=bm.edges[:])
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")  # wire leftovers
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context="VERTS")
    # materials: tunnel walls dark, bolt channel floor + walls glowing
    r2 = (TUN_W + 0.02) ** 2
    for f in bm.faces:
        c = f.calc_center_median()
        inside = abs(c.x) <= TUN_W + 0.02 and c.y > -6 and (c.z <= TUN_WALL or c.x ** 2 + (c.z - TUN_WALL) ** 2 <= r2)
        f.material_index = 1 if inside and c.z < TUN_WALL + TUN_W + 0.02 else 0
        q = Vector((c.x, c.z))
        if any(inside_2d(q, ol) or near_outline(q, ol, 0.03) for ol in outlines):
            loc = pre_bvh.ray_cast(Vector((c.x, -30.0, c.z)), Vector((0, 1, 0)))[0]
            if loc is not None and loc.y - 0.05 <= c.y <= loc.y + GROOVE + 0.05:
                f.material_index = 2
    finish(bm)
    return new_obj(f"{NAME}_rock", bm, [M["rock"], M["tunnel"], M["bolt"]])


rock = build_rock()
_rbm = bm_of(rock)
BVH = BVHTree.FromBMesh(_rbm)
_rbm.free()


def hit_front(x, z):
    loc, n, _, _ = BVH.ray_cast(Vector((x, -30.0, z)), Vector((0, 1, 0)))
    return loc, n


def hit_down(x, y, z_from):
    loc, n, _, _ = BVH.ray_cast(Vector((x, y, z_from)), Vector((0, 0, -1)))
    return loc, n




# ---------------------------------------------------------------- secondary: clouds (faceted lobe unions)
CLOUDS = {
    # name: (centre, [(offset, lobe radius)]) -- distinct bumps along the top silhouette, a row in depth
    "main": (Vector((1.5, 0.3, 8.95)), [
        ((-1.7, 0.0, -0.05), 0.95), ((-0.6, 0.05, 0.4), 1.25), ((0.75, 0.05, 0.35), 1.2), ((1.9, 0.0, -0.05), 0.95),
        ((0.1, -0.6, -0.1), 1.0), ((0.2, 0.65, 0.0), 1.05), ((2.55, 0.1, -0.25), 0.6)]),
    "left": (Vector((-2.7, 0.3, 7.5)), [
        ((-0.95, 0.0, -0.05), 0.75), ((-0.15, 0.05, 0.3), 0.95), ((0.8, 0.0, 0.05), 0.8),
        ((0.0, -0.45, -0.1), 0.75), ((0.1, 0.5, 0.0), 0.75)]),
    "drift": (Vector((3.6, -0.2, 6.95)), [
        ((-0.5, 0.0, -0.05), 0.55), ((0.05, 0.0, 0.15), 0.68), ((0.6, 0.05, -0.05), 0.55)]),
}


def build_clouds():
    """Each cloud = union of low-poly lobes (80-face icospheres, slightly squashed), underside flattened."""
    me_all = bpy.data.meshes.new("tmp_clouds")
    bm_all = bmesh.new()
    for ci, (cname, (c, lobes)) in enumerate(CLOUDS.items()):
        rng = random.Random(300 + ci)
        bms = []
        for off, r in lobes:
            bm = bmesh.new()
            rot = Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z") @ Matrix.Rotation(rng.uniform(0, 1), 4, "X")
            mtx = Matrix.Translation(c + Vector(off)) @ Matrix.Diagonal((1.0, 0.9, 0.82, 1.0)) @ rot
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=mtx)
            bms.append(bm)
        bm = boolean_merge(bms, decimate=0.5)  # collapse halves the lobe tris and rounds over the seams
        # one light relax pass softens the lobe seams without deflating the puffs
        bmesh.ops.smooth_vert(bm, verts=bm.verts[:], factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        zs = [v.co.z for v in bm.verts]
        base = min(zs) + (max(zs) - min(zs)) * 0.2
        for v in bm.verts:
            if v.co.z < base:
                v.co.z = base - (base - v.co.z) * 0.4
        bm.to_mesh(me_all)
        bm.free()
        bm_all.from_mesh(me_all)  # appends
    bpy.data.meshes.remove(me_all)
    finish(bm_all)
    return new_obj(f"{NAME}_clouds", bm_all, [M["cloud"]])


build_clouds()


# ---------------------------------------------------------------- secondary/tertiary: sign + lanterns
def sign_plane_y():
    ys = []
    for x in (-1.2, 0.0, 1.2):
        for z in (3.4, 4.3):
            loc, _ = hit_front(x, z)
            if loc is not None:
                ys.append(loc.y)
    ys.sort()
    return ys[len(ys) // 2]


SY = sign_plane_y() - 0.05       # board back plane, slightly proud of the lintel rock
SIGN_X = -0.1


def build_sign():
    bm = bmesh.new()
    ox = SIGN_X  # material slots: wood, wood_dark, metal, icon, icon_gold
    # lower board: dark frame + lighter inset panel
    lb_z, lb_h, lb_w, th = 3.6, 0.95, 3.0, 0.28
    box(bm, Vector((ox, SY - th / 2, lb_z)), (lb_w, th, lb_h), bevel=0.05, mat=1)
    box(bm, Vector((ox, SY - th - 0.02, lb_z)), (lb_w - 0.3, 0.06, lb_h - 0.28), bevel=0.02, mat=0)
    # plank seam across the panel
    box(bm, Vector((ox, SY - th - 0.045, lb_z)), (lb_w - 0.3, 0.02, 0.035), mat=1)
    # end posts
    for sx in (-1, 1):
        box(bm, Vector((ox + sx * (lb_w / 2 + 0.06), SY - th / 2 - 0.03, lb_z - 0.05)), (0.24, th + 0.12, lb_h + 0.3), bevel=0.04, mat=1)
    # top board: gabled plank, sits on the lower board
    tb_w, tb_h = 2.45, 0.78
    base_z = lb_z + lb_h / 2 - 0.04
    gable = [(-tb_w / 2, 0.0), (tb_w / 2, 0.0), (tb_w / 2, tb_h - 0.12), (0.0, tb_h), (-tb_w / 2, tb_h - 0.12)]
    prism(bm, gable, SY - 0.02, SY - 0.24, ox=ox, oz=base_z, mat=1)
    inner = [(x * 0.86, 0.09 + z * 0.78) for x, z in gable]
    prism(bm, inner, SY - 0.24, SY - 0.29, ox=ox, oz=base_z, mat=0)
    # brackets on top-board corners
    for sx in (-1, 1):
        box(bm, Vector((ox + sx * (tb_w / 2 - 0.05), SY - 0.16, base_z + 0.25)), (0.16, 0.32, 0.5), bevel=0.03, mat=1)
    # rivets
    rivets = [(sx * (lb_w / 2 - 0.27), lb_z + sz * (lb_h / 2 - 0.15)) for sx in (-1, 1) for sz in (-1, 1)]
    rivets += [(sx * (tb_w / 2 - 0.3), base_z + 0.16) for sx in (-1, 1)]
    face_out = Matrix.Rotation(math.radians(90), 4, "X")  # lathe +Z -> -Y (toward viewer)
    for x, z in rivets:
        vs_before = set(bm.verts)
        faces = loft(bm, Vector((0, 0, 0)), [(0.0, 0.06), (0.05, 0.06), (0.07, 0.0)], 6)
        new_vs = [v for v in bm.verts if v not in vs_before]
        bmesh.ops.transform(bm, matrix=Matrix.Translation((ox + x, SY - th - 0.03, z)) @ face_out, verts=new_vs)
        for f in faces:
            f.material_index = 2
    # mushroom icon (raised cream relief) on the top board
    # outline: stem right, cap arc right->left, stem left
    mush = [(-0.11, -0.26), (0.11, -0.26), (0.08, 0.0), (0.32, 0.0)] + [(0.32 * math.cos(math.pi * i / 8), 0.26 * math.sin(math.pi * i / 8)) for i in range(1, 8)] + [(-0.32, 0.0), (-0.08, 0.0)]
    prism(bm, mush, SY - 0.28, SY - 0.36, ox=ox, oz=base_z + 0.4, mat=3)
    # hourglass icon + dash row on the lower board
    hx, hz = ox - 1.0, lb_z
    hour = [(-0.17, 0.22), (0.17, 0.22), (0.17, 0.17), (0.03, 0.0), (0.17, -0.17), (0.17, -0.22),
            (-0.17, -0.22), (-0.17, -0.17), (-0.03, 0.0), (-0.17, 0.17)]
    prism(bm, hour, SY - th - 0.04, SY - th - 0.11, ox=hx, oz=hz, mat=4)
    for i in range(4):
        box(bm, Vector((ox - 0.5 + i * 0.42, SY - th - 0.08, lb_z)), (0.24, 0.07, 0.07), mat=4)
    # lantern hanger beam under the board
    box(bm, Vector((ox, SY - 0.2, lb_z - lb_h / 2 - 0.08)), (lb_w - 0.2, 0.22, 0.16), bevel=0.03, mat=1)
    finish(bm)
    return new_obj(f"{NAME}_sign", bm, [M["wood"], M["wood_dark"], M["metal"], M["icon"], M["icon_gold"]])


build_sign()

LANTERNS = [(SIGN_X - 1.05, 0.0), (SIGN_X + 0.95, 0.4)]  # (x, sway rotation)


def build_lanterns():
    bm = bmesh.new()
    top = 3.6 - 0.95 / 2 - 0.16
    for x, rot in LANTERNS:
        y = SY - 0.5
        c = Vector((x, y, 0))
        # bracket arm from the beam + hook
        box(bm, Vector((x, SY - 0.3, top - 0.02)), (0.08, 0.48, 0.08), mat=0)
        box(bm, Vector((x, y, top - 0.12)), (0.05, 0.05, 0.2), mat=0)
        body_top, L = top - 0.22, 1.45  # L: lantern scale, sized to read at gameplay distance
        prof = [(0.62, 0.0), (0.62, 0.1), (0.56, 0.18), (0.5, 0.17), (0.5, 0.135), (0.16, 0.135),
                (0.16, 0.2), (0.1, 0.2), (0.02, 0.08), (0.0, 0.0)]  # (depth below body_top, radius), bottom -> top
        faces = loft(bm, c, [(body_top - d * L, r * L) for d, r in prof], 6, rot=rot)
        for f in faces:
            f.material_index = 0
        # glass panes: inset the six body faces and push them in, leaving frame bars
        bmesh.ops.recalc_face_normals(bm, faces=faces)  # inset needs valid normals, else the frame bars collapse
        body = [f for f in faces if len(f.verts) == 4
                and abs(f.calc_center_median().z - (body_top - 0.33 * L)) < 0.03]
        bmesh.ops.inset_individual(bm, faces=body, thickness=0.04, depth=-0.035)
        for f in body:
            f.material_index = 1
    finish(bm)
    return new_obj(f"{NAME}_lanterns", bm, [M["metal"], M["glow"]])


build_lanterns()


# ---------------------------------------------------------------- tertiary: grass tufts
GRASS = [  # (x, target z, scale, seed) -- on ledges and at the foot, like the concept
    (-3.9, 5.1, 1.5, 1), (-1.75, 6.6, 1.35, 2), (-4.3, 3.3, 1.5, 3), (-3.3, 0.0, 1.5, 4),
    (3.2, 4.3, 1.6, 5), (4.6, 2.2, 1.5, 6), (2.2, 0.0, 1.4, 7), (-1.5, 4.95, 1.1, 8),
]
GRASS_BACK = [(-3.5, 3.4, 3.2, 1.3, 9), (3.0, 4.6, 4.0, 1.5, 10), (5.6, 1.5, 2.9, 1.2, 11)]  # (x, y, z~, s, seed)


def tuft(bm, root, up, scale, seed):
    rng = random.Random(seed)
    up = (up + Vector((0, 0, 1)) * 1.5).normalized()
    side = up.cross(Vector((1, 0, 0)))
    if side.length < 1e-3:
        side = up.cross(Vector((0, 1, 0)))
    side.normalize()
    fwd = up.cross(side).normalized()
    n = rng.randint(4, 6)
    for i in range(n):
        a = math.tau * i / n + rng.uniform(-0.3, 0.3)
        out = (side * math.cos(a) + fwd * math.sin(a))
        length = scale * rng.uniform(0.45, 0.75)
        lean = rng.uniform(0.35, 0.7)
        width = scale * 0.18
        blade_side = up.cross(out).normalized()
        prev = None
        segs = 3
        for k in range(segs + 1):
            t = k / segs
            p = root + out * (0.05 * scale) + up * (length * t) + out * (length * lean * t * t)
            w = width * (1 - t) ** 0.8
            if k == segs:
                tip = bm.verts.new(p)
                bm.faces.new((prev[0], prev[1], tip))
            else:
                cur = (bm.verts.new(p - blade_side * w), bm.verts.new(p + blade_side * w))
                if prev:
                    bm.faces.new((prev[0], prev[1], cur[1], cur[0]))
                prev = cur


def build_grass():
    bm = bmesh.new()
    for x, zt, s, seed in GRASS:
        lf, nf = hit_front(x, max(0.2, zt - 0.25))
        if lf is None:
            print("GRASS_MISS", x, zt)
            continue
        if zt <= 0.01:
            root, nrm = Vector((x, lf.y - 0.12, 0.0)), Vector((0, 0, 1))
        else:
            loc, nrm = hit_down(x, lf.y + 0.3, zt + 2.0)
            if loc is None or abs(loc.z - zt) > 1.2:
                loc, nrm = lf, nf
            root = loc
        tuft(bm, root - nrm * 0.03, nrm, s, seed)
    for x, y, zt, s, seed in GRASS_BACK:
        loc, nrm = hit_down(x, y, zt + 3.0)
        if loc is not None:
            tuft(bm, loc - nrm * 0.03, nrm, s, seed)
    bm.normal_update()
    box_uv(bm)
    return new_obj(f"{NAME}_grass", bm, [M["grass"]])


build_grass()

# flat (faceted) shading everywhere: the concept is a low-poly faceted style
for ob in COL.objects:
    for p in ob.data.polygons:
        p.use_smooth = False

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}.blend"))
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in COL.objects)
print("BUILD_OK", [(o.name, sum(len(p.vertices) - 2 for p in o.data.polygons)) for o in COL.objects], "total tris", tris)
