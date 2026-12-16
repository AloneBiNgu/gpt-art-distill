"""Mushroom house: rebuilds the whole asset from an empty scene and saves mushroom.blend next to this script.

Run: blender -b --factory-startup --python build_mushroom.py
Env: MUSH_STAGE=1 builds only the silhouette blockout (cap, gills, trunk, side mushrooms).
"""
import math
import os
import random
from math import cos, pi, radians, sin

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
STAGE = int(os.environ.get("MUSH_STAGE", "2"))
OUT = os.path.join(HERE, "mushroom.blend")
RNG = random.Random(7)


def jit(s):
    return RNG.uniform(-s, s)


def adiff(a, b):
    return (a - b + pi) % (2 * pi) - pi


# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
for d in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    for x in list(d):
        d.remove(x)
sc = bpy.context.scene


def material(name, rgb, emit=0.0):
    m = bpy.data.materials.new("mushroom_" + name)
    m.diffuse_color = (*rgb, 1.0)
    if m.node_tree is None:
        m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = 0.85
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1.0)
        b.inputs["Emission Strength"].default_value = emit
    return m


M_CAP = material("cap_red", (0.62, 0.07, 0.04))
M_SPOT = material("spot_cream", (0.86, 0.76, 0.56))
M_GILL = material("gill_cream", (0.80, 0.58, 0.32))
M_TRUNK = material("trunk_wood", (0.74, 0.52, 0.26))
M_DARK = material("tunnel_dark", (0.07, 0.035, 0.015))
M_PLANK = material("sign_plank", (0.10, 0.05, 0.025))
M_FRAME = material("sign_frame", (0.30, 0.14, 0.05))
M_METAL = material("metal", (0.06, 0.05, 0.045))
M_GLOW = material("lantern_glow", (1.0, 0.62, 0.18), emit=4.0)
M_GOLD = material("gold", (0.92, 0.62, 0.08), emit=0.5)
M_LEAF = material("leaf", (0.24, 0.40, 0.07))
M_ROCK = material("rock", (0.52, 0.49, 0.42))

top = bpy.data.collections.new("mushroom")
sc.collection.children.link(top)
root = bpy.data.objects.new("mushroom_root", None)
top.objects.link(root)
_colls = {}


def coll(name):
    if name not in _colls:
        c = bpy.data.collections.new("mushroom_" + name)
        top.children.link(c)
        _colls[name] = c
    return _colls[name]


SHARP = {"hard": 35, "lowpoly": 20, "smooth": None}


def shade(me, style, sharp=None):
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ang = sharp or SHARP[style]
    if ang:
        me.set_sharp_from_angle(angle=radians(ang))
    me.update()


def make_obj(name, bm, cname, mats, style, pivot=(0, 0, 0), sharp=None, smooth_where=None):
    """smooth_where(world_point) -> True clears sharp edges there (rolled rims stay soft in the low-poly style)."""
    pv = Vector(pivot)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.translate(bm, verts=bm.verts[:], vec=-pv)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    coll(cname).objects.link(ob)
    ob.location = pv
    ob.parent = root
    shade(me, style, sharp)
    if smooth_where:
        vs = me.vertices
        for e in me.edges:
            if e.use_edge_sharp and smooth_where((vs[e.vertices[0]].co + vs[e.vertices[1]].co) / 2 + pv):
                e.use_edge_sharp = False
    return ob


# ---------------------------------------------------------------- generators
def lathe(bm, prof, segs, xf, closed=False, mi=0):
    """prof: [(r, z)] ; r == 0 -> pole. xf(t, r, z, i, j) -> world Vector."""
    rings = []
    for i, (r, z) in enumerate(prof):
        if r == 0:
            rings.append([bm.verts.new(xf(0.0, 0.0, z, i, 0))])
        else:
            rings.append([bm.verts.new(xf(2 * pi * j / segs, r, z, i, j)) for j in range(segs)])
    pairs = list(zip(rings, rings[1:]))
    if closed:
        pairs.append((rings[-1], rings[0]))
    for a, b in pairs:
        for j in range(segs):
            k = (j + 1) % segs
            if len(a) == 1:
                f = bm.faces.new((a[0], b[k], b[j]))
            elif len(b) == 1:
                f = bm.faces.new((a[j], a[k], b[0]))
            else:
                f = bm.faces.new((a[j], a[k], b[k], b[j]))
            f.material_index = mi
    return rings


def tube(bm, pts, radii, segs, mi=0, flute=0.0, nflute=0, ny=None, sq=1.0):
    """Closed tube along pts with per-point radii; poles at both ends. ny: start normal, squashed by sq."""
    n = len(pts)
    tans = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
    nrm = Vector(ny) if ny else tans[0].orthogonal().normalized()
    rings = [[bm.verts.new(pts[0] - tans[0] * radii[0] * 0.3)]]
    for i in range(n):
        if i:
            nrm = (nrm - tans[i] * nrm.dot(tans[i])).normalized()  # parallel transport
        bin_ = tans[i].cross(nrm)
        ring = []
        for j in range(segs):
            t = 2 * pi * j / segs
            r = radii[i] * (1 + flute * cos(nflute * t))
            ring.append(bm.verts.new(pts[i] + (nrm * (cos(t) * sq) + bin_ * sin(t)) * r))
        rings.append(ring)
    rings.append([bm.verts.new(pts[-1] + tans[-1] * radii[-1] * 0.3)])
    for a, b in zip(rings, rings[1:]):
        for j in range(segs):
            k = (j + 1) % segs
            if len(a) == 1:
                f = bm.faces.new((a[0], b[k], b[j]))
            elif len(b) == 1:
                f = bm.faces.new((a[j], a[k], b[0]))
            else:
                f = bm.faces.new((a[j], a[k], b[k], b[j]))
            f.material_index = mi


def bezier(p0, p1, p2, n):
    return [p0 * (1 - s) ** 2 + p1 * 2 * s * (1 - s) + p2 * s * s for s in (i / (n - 1) for i in range(n))]


def loft(bm, sections, M, mi=0):
    """Loft equal-length star-shaped XZ outlines placed at local y: [(outline, y), ...]; end caps are centre fans.
    y may be a callable y(x, z) to bend a section onto a surface."""
    def yv(y, x, z):
        return y(x, z) if callable(y) else y

    rings = [[bm.verts.new(M @ Vector((x, yv(y, x, z), z))) for x, z in ol] for ol, y in sections]
    n = len(sections[0][0])
    for (ol, y), ring, flip in ((sections[0], rings[0], False), (sections[-1], rings[-1], True)):
        c = sum((Vector(p) for p in ol), Vector((0.0, 0.0))) / n
        cen = bm.verts.new(M @ Vector((c.x, yv(y, c.x, c.y), c.y)))
        for j in range(n):
            k = (j + 1) % n
            bm.faces.new((cen, ring[k], ring[j]) if flip else (cen, ring[j], ring[k])).material_index = mi
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            k = (j + 1) % n
            bm.faces.new((a[j], b[j], b[k], a[k])).material_index = mi


def prism(bm, outline, y0, y1, M, mi=0):
    loft(bm, [(outline, y0), (outline, y1)], M, mi)


def fan(bm, xf, ribs, spr, lower, top_out, top_in, env=lambda t: 1.0, mi=0):
    """Closed gill fan in a cap's local (t, r, z) space. The lower surface rows [(r, z, rib depth)] run rim -> neck and
    carry `ribs` rounded ribs with narrow grooves; top_out/top_in close the shell inside the cap.
    env(t) scales how far the fan hangs at azimuth t."""
    prof = [top_out] + [(r, z) for r, z, _ in lower] + [top_in]

    def f(t, r, z, i, j):
        if 1 <= i <= len(lower):
            ph = (j % spr) / spr
            z = z * env(t) - lower[i - 1][2] * math.sqrt(max(0.0, 1 - (2 * ph - 1) ** 2))
        return xf(t, r, z, i, j)
    lathe(bm, prof, ribs * spr, f, closed=True, mi=mi)


def box(bm, x0, x1, z0, z1, y0, y1, M, mi=0):
    """Box as an 8-vert prism (quads only)."""
    vs = [bm.verts.new(M @ Vector(p)) for p in
          ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1))]
    for q in ((0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0)):
        bm.faces.new([vs[i] for i in q]).material_index = mi


def pad(bm, bvh, P, N, a, b, h, segs=12, rot=0.0, rings=((0.5, 0.95), (0.82, 0.7), (0.97, 0.25)), mi=0, skirt=1.0):
    """Raised rounded pad following the surface in bvh around hit point P (normal N); closed, base sunk below the surface.
    skirt > 1 flares the sunk base ring outward so the edge blends into the surface instead of a vertical wall."""
    T = N.orthogonal().normalized()
    T = (Matrix.Rotation(rot, 3, N) @ T).normalized()
    B = N.cross(T)

    def onsurf(u, v):
        q = P + T * u + B * v
        hit = bvh.ray_cast(q + N * 1.5, -N, 4.0)
        if hit[0] is None:
            return q, N
        n = hit[1].normalized()
        return hit[0], (n if n.dot(N) > 0 else -n)  # bvh normals follow raw winding

    loc, nn = onsurf(0, 0)
    vs = [[bm.verts.new(loc + nn * h)]]
    for f, hf in rings:
        ring = []
        for j in range(segs):
            t = 2 * pi * j / segs
            loc, nn = onsurf(f * a * cos(t), f * b * sin(t))
            ring.append(bm.verts.new(loc + nn * hf * h))
        vs.append(ring)
    f_last = rings[-1][0]
    ring = []
    for j in range(segs):
        t = 2 * pi * j / segs
        loc, nn = onsurf(f_last * skirt * a * cos(t), f_last * skirt * b * sin(t))
        ring.append(bm.verts.new(loc - nn * (0.06 if skirt == 1.0 else 0.025) * max(a, b)))
    vs.append(ring)
    vs.append([bm.verts.new(P - N * 0.15 * max(a, b))])
    for ra, rb in zip(vs, vs[1:]):
        for j in range(segs):
            k = (j + 1) % segs
            if len(ra) == 1:
                fc = bm.faces.new((ra[0], rb[j], rb[k]))
            elif len(rb) == 1:
                fc = bm.faces.new((ra[k], ra[j], rb[0]))
            else:
                fc = bm.faces.new((ra[j], rb[j], rb[k], ra[k]))
            fc.material_index = mi


def bvh_of(bm):
    """New bmesh faces have zero normals until updated; the BVH copies them."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    return BVHTree.FromBMesh(bm)


def hit(bvh, origin, direction):
    loc, nrm, _, _ = bvh.ray_cast(Vector(origin), Vector(direction).normalized(), 100.0)
    assert loc is not None, f"ray missed {origin} {direction}"
    nrm = nrm.normalized()
    return loc, (-nrm if nrm.dot(Vector(direction)) > 0 else nrm)


# ---------------------------------------------------------------- main cap
CAP_M = Matrix.Rotation(radians(-5.0), 3, "Y")
CAP_POS = Vector((0.0, 0.1, 4.8))
CAP_SHEAR = 0.2
CAP_YS = 0.92


def cap_plan(t):
    return 0.035 * sin(2 * t + 0.7) + 0.025 * sin(3 * t + 2.1) + 0.015 * sin(5 * t + 1.3)


def cap_wave(t, r):
    """Vertical waviness of the rim, fading out towards the crown."""
    return (0.13 * sin(3 * t + 0.9) + 0.06 * sin(5 * t + 2.0)) * min(1.0, max(0.0, (r - 3.4) / 1.4))


def main_xf(jr=0.0, jz=0.0):
    def xf(t, r, z, i, j):
        t += pi / 24  # half a 24-segment step: the left/right silhouette extremes fall on edges, not corners
        rr = r * (1 + cap_plan(t)) + (jit(jr) if r else 0.0)
        zz = z + cap_wave(t, r) + (jit(jz) if r else 0.0)
        p = Vector((rr * cos(t), rr * sin(t) * CAP_YS, zz))
        p.x += CAP_SHEAR * max(zz, 0.0)
        return CAP_POS + CAP_M @ p
    return xf


CAP_UNDER = [(4.25, 0.05), (3.2, 0.42), (1.9, 0.7), (0, 0.82)]
# dome in a few large planes (slopes measured on the concept), then one continuous convex roll into a thick lip that
# tucks under; the slope only steepens outward (no concave crease ring at the shoulder)
CAP_PROF = [(0, 3.17), (1.2, 2.95), (2.4, 2.36), (3.45, 1.66), (4.4, 0.98),
            (4.75, 0.7), (5.02, 0.42), (5.15, 0.12), (5.07, -0.18), (4.82, -0.33), (4.45, -0.28)] + CAP_UNDER
bm = bmesh.new()
lathe(bm, CAP_PROF, 24, main_xf(0.06, 0.05))
cap_bvh = bvh_of(bm)
cap_obj = make_obj("mushroom_cap_01", bm, "cap", [M_CAP], "lowpoly", pivot=CAP_POS,
                   smooth_where=lambda p: math.hypot(p.x - CAP_POS.x, (p.y - CAP_POS.y) / CAP_YS) > 4.0)


# main gills: one fan of 20 rounded ribs sloping from inside the rim lip down below the rim line to the trunk neck;
# it hangs less above the two side mushrooms so those keep air under the main cap
SIDE_AZ = (radians(-155), radians(-32))
bm = bmesh.new()
# 20 rounded fins tucked under the rim, meeting the trunk neck near Z 3.9; tucked right up over the side caps (air gap)
# and over the sign (concept: gills meet the trunk ~0.6 above the sign top)
fan(bm, main_xf(), 20, 4, [(4.15, -0.2, 0.14), (3.0, -0.72, 0.55), (1.8, -1.0, 0.45)], (4.2, 0.2), (1.2, 1.0),
    env=lambda t: 1 - 0.95 * sum(math.exp(-(adiff(t, a) / 0.55) ** 2) for a in SIDE_AZ)
    - 0.4 * math.exp(-(adiff(t, -pi / 2) / 0.5) ** 2))
make_obj("mushroom_gills_01", bm, "cap", [M_GILL], "smooth", pivot=CAP_POS)

# ---------------------------------------------------------------- trunk
# body half-widths (measured on the concept: wide base to Z 1.8, waist at Z 2.3-2.7, then a narrow neck about 30% of
# the cap width that opens just under the gills, so the gill fan shows); root lobes add the ground flare
# concept front half-widths incl. lobes: Z 0.3 3.45, 1.1 3.05, 1.47 2.6, 2.0 1.8, 2.66 1.75 -> concave flare below Z 2
TRUNK_W = [(0.0, 2.85), (0.45, 2.78), (0.9, 2.62), (1.3, 2.32), (1.65, 2.0), (2.0, 1.82), (2.4, 1.74), (2.8, 1.66),
           (3.2, 1.56), (3.5, 1.5), (3.75, 1.5), (4.05, 1.72), (4.35, 2.1)]


def trunk_ys(z):
    """Depth / width ratio: pinched at mid height so the side profile is concave too."""
    return 0.88 - 0.13 * sin(pi * min(z, 3.6) / 3.6)


# root buttresses (angle deg, 0 = +X, -90 = front; strength, angular width, height): unequal and rounded, widest at
# the ground; two flank the door, two rise into the side mushroom stems, the biggest sits back-left
ROOTS = [(180, 0.3, 0.4, 2.8), (-152, 0.22, 0.26, 3.0), (-118, 0.3, 0.3, 2.4), (-62, 0.28, 0.3, 2.3),
         (-28, 0.22, 0.26, 3.2), (15, 0.27, 0.38, 2.6), (75, 0.3, 0.4, 2.8), (130, 0.4, 0.42, 3.2)]
# vertical grooves (angle deg on the 7.5 deg segment grid, weight) in the valleys, running up into the gills
GROOVES = [(-165, 1.1), (-135, 1.1), (-105, 0.7), (-75, 0.7), (-45, 1.1), (-7.5, 1.2), (37.5, 1.0), (82.5, 1.2),
           (127.5, 1.0), (165, 0.9)]


def trunk_lean(z):
    return -0.07 - 0.022 * z


def trunk_xf(t, r, z, i, j):
    if r == 0:
        return Vector((trunk_lean(z), 0.0, z))
    tw = t - 0.2 * sin(1.1 * z)  # roots and flutes twist slightly with height (S-curve)
    lobe = sum(a * max(0.0, 1 - z / h) ** 1.2 * math.exp(-(adiff(tw, radians(d)) / (w * (1.6 - 0.6 * min(1.0, z / h))))
                                                          ** 2) for d, a, w, h in ROOTS)  # ridges up the trunk, splayed at the ground
    groove = (0.08 + 0.12 * max(0.0, 1 - z / 2.2)) * sum(a * math.exp(-(adiff(tw, radians(d)) / 0.22) ** 2)
                                                         for d, a in GROOVES)  # metres
    c7 = cos(7 * tw + 0.5)
    fibre = 0.09 * math.copysign(abs(c7) ** 0.5, c7)  # 7 broad rounded flutes all round, back included
    rr = r * (1 + lobe + fibre) - groove
    return Vector((trunk_lean(z) + rr * cos(t), rr * sin(t) * trunk_ys(z), z))


bm = bmesh.new()
lathe(bm, [(0, 0.0)] + [(w, z) for z, w in TRUNK_W] + [(0, 4.6)], 48, trunk_xf)
trunk_bvh = bvh_of(bm)
trunk = make_obj("mushroom_trunk_01", bm, "trunk", [M_TRUNK], "smooth", sharp=80)

DOOR_X, DOOR_HW, DOOR_WALL, DOOR_Z0 = -0.13, 1.02, 0.85, -0.02
ARCH_K = 1.0  # semicircular top, at z 1.85
door_front_y = hit(trunk_bvh, (DOOR_X, -20, 1.0), (0, 1, 0))[0].y


def boolean_diff(ob, cutter):
    bpy.context.view_layer.update()
    n0 = len(ob.data.vertices)
    m = ob.modifiers.new("cut", "BOOLEAN")
    m.operation, m.solver, m.object, m.material_mode = "DIFFERENCE", "MANIFOLD", cutter, "TRANSFER"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(m)
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    assert len(me.vertices) != n0, f"boolean on {ob.name} changed nothing"
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-4)
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()


def arch_outline(hw, wall, z0, n=14):
    pts = [(-hw, z0), (hw, z0), (hw, z0 + wall)]
    pts += [(hw * cos(pi * k / n), z0 + wall + ARCH_K * hw * sin(pi * k / n)) for k in range(1, n)]
    return pts + [(-hw, z0 + wall)]


if STAGE >= 2:
    def ysurf(x, z):
        """Trunk front surface depth at door-local x, height z (before any cut)."""
        return hit(trunk_bvh, (DOOR_X + x, -20, min(max(z, 0.05), 2.4)), (0, 1, 0))[0].y

    def cut(sections):
        bm = bmesh.new()
        loft(bm, sections, Matrix.Translation((DOOR_X, 0, 0)))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new("cutter")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(M_DARK)
        cutter = bpy.data.objects.new("cutter", me)
        sc.collection.objects.link(cutter)
        boolean_diff(trunk, cutter)
        bpy.data.objects.remove(cutter, do_unlink=True)
        bpy.data.meshes.remove(me)

    # carved entrance: two arch steps of constant depth that follow the trunk surface, then a tapering tunnel
    # 1.5x the door width deep; floors sit just under the ground plane
    for hw, depth in ((1.36, 0.22), (1.2, 0.45)):
        ol = arch_outline(hw, DOOR_WALL, DOOR_Z0)
        cut([(ol, -6.0), (ol, lambda x, z, d=depth: ysurf(x, z) + d)])
    front = arch_outline(DOOR_HW, DOOR_WALL, DOOR_Z0)
    cut([(front, -6.0), (front, lambda x, z: ysurf(x, z) + 0.75),
         (arch_outline(0.6, 0.35, DOOR_Z0), door_front_y + 3.1)])
    shade(trunk.data, "smooth", 80)  # only the carved edges stay crisp

    # rolled rings on the three step edges, so the entrance reads as rounded concentric arches, not slabs
    bm = bmesh.new()
    for hw, d0 in ((1.36, 0.0), (1.2, 0.22), (DOOR_HW, 0.45)):
        path = [(-hw, 0.02)] + [(-hw * cos(pi * k / 8), DOOR_Z0 + DOOR_WALL + ARCH_K * hw * sin(pi * k / 8))
                                for k in range(9)] + [(hw, 0.02)]
        tube(bm, [Vector((DOOR_X + x, ysurf(x, z) + d0, z)) for x, z in path], [0.1] * len(path), 5)
    make_obj("mushroom_doorrings_01", bm, "trunk", [M_TRUNK], "smooth", pivot=(DOOR_X, door_front_y, 0))


# ---------------------------------------------------------------- side mushrooms
SIDE_UNDER = [(0.8, 0.06), (0.5, 0.17), (0, 0.22)]
# dome down to a crease at 0.88 R, then a thick red lip rolling under (same build as the main cap)
SIDE_PROF = [(0, 1.0), (0.45, 0.92), (0.75, 0.68), (0.88, 0.42), (0.97, 0.34), (1.03, 0.18), (1.0, 0.01),
             (0.9, -0.06)] + SIDE_UNDER


def side_mushroom(n, pos, R, Hc, tilt_y, stem_p0, stem_p1, stem_r, spots):
    pos = Vector(pos)
    M = Matrix.Rotation(radians(tilt_y), 3, "Y")

    def xf_factory(jr, jz):
        def xf(t, r, z, i, j):
            rr = r * R * (1 + 0.03 * sin(2 * t + n)) + (jit(jr) if r else 0.0)
            zz = z * Hc + (jit(jz) if r else 0.0)
            return pos + M @ Vector((rr * cos(t), rr * sin(t), zz))
        return xf

    bm = bmesh.new()
    lathe(bm, SIDE_PROF, 16, xf_factory(0.025 * R, 0.02 * Hc))
    bvh = bvh_of(bm)
    make_obj(f"mushroom_sidecap_{n:02d}", bm, "side_mushrooms", [M_CAP], "lowpoly", pivot=pos, sharp=30,
             smooth_where=lambda p: (Vector((p.x - pos.x, p.y - pos.y, 0))).length > 0.9 * R)

    bm = bmesh.new()
    # fins tucked into the cap underside: broad rounded ribs, not a fringe hanging below the rim
    fan(bm, xf_factory(0, 0), 12 if R > 1.3 else 10, 4, [(0.84, -0.03, 0.05), (0.42, -0.22, 0.12)], (0.86, 0.12),
        (0.25, 0.35))
    make_obj(f"mushroom_sidegills_{n:02d}", bm, "side_mushrooms", [M_GILL], "smooth", pivot=pos)

    p2 = pos + M @ Vector((0, 0, 0.1 * Hc))
    pts = bezier(Vector(stem_p0), Vector(stem_p1), p2, 7)
    radii = [stem_r * f for f in (2.2, 1.7, 1.25, 0.95, 0.92, 1.05, 1.3)]  # wide filleted root where it leaves the trunk
    bm = bmesh.new()
    tube(bm, pts, radii, 12, flute=0.05, nflute=5)
    make_obj(f"mushroom_sidestem_{n:02d}", bm, "side_mushrooms", [M_TRUNK], "smooth", pivot=stem_p0)
    if STAGE >= 2:
        bm = bmesh.new()
        for (o, d, a, b, rot) in spots:
            P, N = hit(bvh, o, d)
            pad(bm, bvh, P, N, a, b, 0.04 * R, segs=10, rot=rot, rings=((0.7, 0.95), (0.95, 0.6)), skirt=1.12)
        make_obj(f"mushroom_sidespots_{n:02d}", bm, "side_mushrooms", [M_SPOT], "smooth", pivot=pos)


# stems leave the trunk below the cap, bend up and stand nearly vertical under the cap, so they show from the front
side_mushroom(1, (-2.87, -1.2, 2.8), 1.06, 1.12, -6, (-1.3, -0.5, 1.7), (-2.6, -1.1, 1.9), 0.44,
              [((-3.2, -20, 3.6), (0, 1, 0), 0.33, 0.24, 0.2), ((-2.8, 20, 3.5), (0, -1, 0), 0.25, 0.2, 1.0)])
side_mushroom(2, (2.78, -1.6, 3.26), 1.55, 1.5, 4, (1.2, -0.6, 1.8), (2.6, -1.5, 2.2), 0.5,
              [((3.5, -20, 4.05), (0, 1, 0), 0.4, 0.29, -0.3), ((2.6, 20, 3.95), (0, -1, 0), 0.3, 0.24, 0.6)])

# ---------------------------------------------------------------- stage 2: tertiary + props
if STAGE >= 2:
    # cap spots
    bm = bmesh.new()
    for o, d, a, b, rot in (
        ((0.86, -20, 7.1), (0, 1, 0), 1.3, 1.1, 0.0),
        ((-2.68, -20, 6.06), (0, 1, 0), 0.7, 0.6, 0.3),
        ((-1.4, 20, 6.8), (0, -1, 0), 1.0, 0.85, 0.5),
        ((2.4, 20, 6.4), (0, -1, 0), 0.8, 0.66, 1.1),
    ):
        P, N = hit(cap_bvh, o, d)
        pad(bm, cap_bvh, P, N, a, b, 0.22 * max(a, 0.9), segs=16, rot=rot,
            rings=((0.5, 0.93), (0.82, 0.62), (1.0, 0.18)), skirt=1.12)
    make_obj("mushroom_capspots_01", bm, "cap", [M_SPOT], "smooth", pivot=CAP_POS)

    # sign: built in sign space (x right, y into the trunk, z up), leaned back to follow the trunk taper
    def sign_M(cx, zc, lean, back):
        """Board front face at local y=0; its back (local y=back) sinks 0.02 into the trunk at the centre."""
        yf = hit(trunk_bvh, (cx, -20, zc), (0, 1, 0))[0].y
        return Matrix.Translation((cx, yf - back + 0.02, zc)) @ Matrix.Rotation(radians(-lean), 4, "X")

    # lower board (z 2.12..2.94), centre x -0.15
    LZ = 2.53
    ML = sign_M(-0.15, LZ, 13.0, 0.2)
    bm = bmesh.new()
    box(bm, -1.06, 1.06, -0.33, 0.33, 0.0, 0.2, ML, 0)                       # dark panel
    box(bm, -1.18, 1.18, 0.28, 0.43, -0.14, 0.22, ML, 1)                     # top beam
    box(bm, -1.18, 1.18, -0.43, -0.28, -0.14, 0.22, ML, 1)                   # bottom beam
    for sx in (-1, 1):
        box(bm, sx * 1.04 - 0.08, sx * 1.04 + 0.08, -0.39, 0.39, -0.12, 0.21, ML, 1)  # side posts
        box(bm, sx * 0.85 - 0.09, sx * 0.85 + 0.09, -0.11, 0.11, 0.2, 0.55, ML, 1)     # wall brackets
    for sx in (-1, 1):
        for sz in (-1, 1):
            box(bm, sx * 1.09 - 0.06, sx * 1.09 + 0.06, sz * 0.355 - 0.06, sz * 0.355 + 0.06, -0.19, -0.12, ML, 2)
    make_obj("mushroom_sign_board_02", bm, "sign", [M_PLANK, M_FRAME, M_METAL], "hard", pivot=ML @ Vector((0, 0.2, 0)))

    # timer strip: hourglass + dashes (raised gold)
    bm = bmesh.new()
    hg = [(-0.12, 0.17), (0.12, 0.17), (0.11, 0.13), (0.03, 0.0), (0.11, -0.13), (0.12, -0.17), (-0.12, -0.17),
          (-0.11, -0.13), (-0.03, 0.0), (-0.11, 0.13)]
    prism(bm, [(x - 0.75, z) for x, z in hg], -0.1, 0.01, ML)
    for dx in (-0.42, -0.14, 0.14, 0.42):
        box(bm, dx - 0.1, dx + 0.1, -0.03, 0.03, -0.08, 0.01, ML)
    make_obj("mushroom_sign_timer_01", bm, "sign", [M_GOLD], "hard", pivot=ML @ Vector((0, 0, 0)))

    # upper plank (z 2.92..3.71), arched top
    UZ = 3.3
    MU = sign_M(-0.16, UZ, 15.0, 0.18)
    arch = [(-0.9, -0.36), (0.9, -0.36), (0.9, 0.14)] + [(0.9 * cos(pi * k / 6), 0.14 + 0.26 * sin(pi * k / 6)) for k in range(1, 6)] + [(-0.9, 0.14)]
    rim = [(x * 1.09, z * 1.09 + (0.03 if z > 0 else -0.02)) for x, z in arch]
    bm = bmesh.new()
    prism(bm, arch, 0.0, 0.18, MU, 0)
    prism(bm, rim, 0.08, 0.26, MU, 1)
    for sx in (-1, 1):
        box(bm, sx * 0.99 - 0.08, sx * 0.99 + 0.08, -0.42, 0.26, -0.12, 0.2, MU, 1)    # posts
        box(bm, sx * 0.7 - 0.08, sx * 0.7 + 0.08, -0.1, 0.1, 0.2, 0.5, MU, 1)           # wall brackets
    # arched moulding standing proud of the plank along its top edge
    mould = [(-0.93, 0.1)] + [(-0.93 * cos(pi * k / 6), 0.14 + 0.27 * sin(pi * k / 6)) for k in range(1, 6)] + [(0.93, 0.1)]
    tube(bm, [MU @ Vector((x, -0.03, z)) for x, z in mould], [0.075] * len(mould), 4, mi=1,
         ny=MU.to_3x3() @ Vector((0, -1, 0)))
    make_obj("mushroom_sign_board_01", bm, "sign", [M_PLANK, M_FRAME], "hard", pivot=MU @ Vector((0, 0.18, -0.36)))

    # mushroom icon on the upper plank
    bm = bmesh.new()
    icon_cap = [(0.2 * cos(pi * k / 8), 0.02 + 0.17 * sin(pi * k / 8)) for k in range(0, 9)]
    prism(bm, icon_cap, -0.1, 0.01, MU)
    prism(bm, [(-0.06, -0.24), (0.06, -0.24), (0.07, 0.03), (-0.07, 0.03)], -0.08, 0.01, MU)
    make_obj("mushroom_sign_icon_01", bm, "sign", [M_SPOT], "hard", pivot=MU @ Vector((0, 0, -0.24)))

    # lanterns hanging from arms under the lower board
    for n, lx in ((1, -0.97), (2, 0.69)):
        ty = hit(trunk_bvh, (lx, -20, 1.7), (0, 1, 0))[0].y
        ly = ty - 0.55
        by = (ML @ Vector((lx + 0.15, -0.05, -0.42))).y
        bm = bmesh.new()
        I = Matrix.Identity(4)
        box(bm, lx - 0.05, lx + 0.05, 2.06, 2.17, ly - 0.05, by + 0.08, I, 0)           # bracket arm into the board
        box(bm, lx - 0.03, lx + 0.03, 1.98, 2.06, ly - 0.03, ly + 0.03, I, 0)           # hanger
        lat = lambda t, r, z, i, j: Vector((lx + r * cos(t + pi / 8), ly + r * sin(t + pi / 8), z))
        lathe(bm, [(0, 2.0), (0.07, 1.98), (0.25, 1.86), (0, 1.84)], 8, lat, mi=0)              # roof
        lathe(bm, [(0, 1.86), (0.17, 1.85), (0.17, 1.46), (0, 1.45)], 8, lat, mi=1)             # glowing glass
        lathe(bm, [(0, 1.48), (0.24, 1.47), (0.13, 1.34), (0, 1.34)], 8, lat, mi=0)              # base
        for k in range(0, 8, 2):                                                               # cage posts
            c = lat(2 * pi * k / 8, 0.185, 0, 0, 0)
            box(bm, c.x - 0.025, c.x + 0.025, 1.45, 1.86, c.y - 0.025, c.y + 0.025, I, 0)
        make_obj(f"mushroom_lantern_{n:02d}", bm, "lanterns", [M_METAL, M_GLOW], "hard", pivot=(lx, ly, 2.16))

    # leaf clumps: a mound plus closed thick leaves, one object per clump
    def leaf(bm, base, d, up, L, W):
        """Thick cupped leaf, 16 tris, closed: a folded top skin over a belly that bulges below the midrib."""
        side = d.cross(up).normalized()
        upn = side.cross(d).normalized()
        P = lambda s, w, h: bm.verts.new(base + d * s * L + side * w * W + upn * h * L)
        b, t = P(0, 0, 0), P(1.0, 0, -0.18)
        l1, l2, r1, r2 = P(0.38, -0.5, 0.04), P(0.72, -0.4, -0.04), P(0.38, 0.5, 0.04), P(0.72, 0.4, -0.04)
        for h in (0.0, -0.07):  # top skin (cupped: edges curl up past the midrib), then a thin belly
            m1, m2 = P(0.38, 0, h), P(0.72, 0, h - 0.06)
            fs = ((b, m1, l1), (b, r1, m1), (l1, m1, m2, l2), (m1, r1, r2, m2), (l2, m2, t), (m2, r2, t))
            for f in fs:
                bm.faces.new(f if h == 0.0 else f[::-1])

    def clump(n, center, out, count, L, W):
        """Rounded bush: a soft mound carrying cupped leaves laid like scales around axis `out`, outer ring + top tier."""
        c = Vector(center)
        A = Vector(out).normalized()
        u = A.orthogonal().normalized()
        v = A.cross(u)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0,
                                   matrix=Matrix.Translation(c) @ Matrix.Diagonal((0.55 * L, 0.55 * L, 0.42 * L, 1)))
        tiers = [(radians(68), count - 3), (radians(28), 3)]
        for th, m in tiers:
            for k in range(m):
                ph = 2 * pi * k / m + jit(0.3) + th
                nk = (A * cos(th) + (u * cos(ph) + v * sin(ph)) * sin(th)).normalized()
                tk = (nk - A * nk.dot(A)).normalized()
                d = (tk * 0.85 + nk * 0.45).normalized()  # outward along the dome, tipped up off it
                leaf(bm, c + nk * 0.4 * L, d, nk, L * RNG.uniform(0.85, 1.1), W)
        for v in bm.verts:
            v.co.z = max(v.co.z, 0.02)  # leaves rest on the ground, never below it
        make_obj(f"mushroom_leaves_{n:02d}", bm, "foliage", [M_LEAF], "smooth", pivot=c)  # soft leaves, no shard creases

    # side bushes sit below the side stems (concept Z 1.0-2.0) so the stems stay visible
    clump(1, (-3.0, -0.6, 1.1), (-1, -0.5, 0.4), 6, 0.8, 0.75)
    clump(2, (2.9, -0.7, 1.1), (1, -0.5, 0.4), 6, 0.8, 0.75)
    clump(3, (-2.75, -2.45, 0.2), (-0.2, -0.6, 1), 6, 0.9, 0.8)
    clump(4, (2.5, -2.6, 0.2), (0.2, -0.6, 1), 6, 0.9, 0.8)

    # rocks: smooth rounded stones, flat bottom sunk into the ground
    def rock(name, c, s, sub=2):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        c = Vector(c)
        for v in bm.verts:
            p = v.co
            p = Vector((p.x * s[0], p.y * s[1], max(p.z, -0.35) * s[2]))
            v.co = c + p + Vector((jit(0.06), jit(0.06), jit(0.05))) * max(s)
        make_obj(name, bm, "rocks", [M_ROCK], "smooth", pivot=(c.x, c.y, 0))

    # ground props sit in front of the root lobes, not inside them
    rock("mushroom_rock_01", (-3.25, -2.1, 0.06), (0.42, 0.38, 0.45))
    rock("mushroom_rock_02", (-1.85, -3.05, 0.04), (0.3, 0.26, 0.3))
    rock("mushroom_rock_03", (1.75, -3.1, 0.05), (0.42, 0.36, 0.42))
    rock("mushroom_pebble_01", (2.15, -3.45, 0.02), (0.08, 0.07, 0.06), 1)
    rock("mushroom_pebble_02", (2.3, -3.4, 0.02), (0.06, 0.06, 0.05), 1)

    # tiny mushrooms
    def tiny(n, c, R, H):
        c = Vector(c)
        xf = lambda t, r, z, i, j: c + Vector((r * cos(t), r * sin(t), z))
        bm = bmesh.new()
        lathe(bm, [(0, 0.0), (0.42 * R, 0.0), (0.36 * R, 0.4 * H), (0.32 * R, H), (0, H + 0.3 * R)], 8, xf, mi=1)
        cp = [(0, H + 0.62 * R), (0.5 * R, H + 0.55 * R), (0.85 * R, H + 0.35 * R), (1.0 * R, H + 0.08 * R),
              (0.9 * R, H - 0.02 * R), (0.4 * R, H + 0.05 * R), (0, H + 0.08 * R)]
        cxf = lambda t, r, z, i, j: c + Vector(((r + (jit(0.03 * R) if r else 0)) * cos(t), r * sin(t), z))
        lathe(bm, cp, 9, cxf, mi=0)
        bvh = bvh_of(bm)  # rays come from above the stem, so they hit the cap
        for o, d in (((c.x + 0.25 * R, c.y - 3, c.z + H + 0.35 * R), (0, 1, 0)), ((c.x - 0.3 * R, c.y + 3, c.z + H + 0.45 * R), (0, -1, 0))):
            P, N = hit(bvh, o, d)
            pad(bm, bvh, P, N, 0.2 * R, 0.17 * R, 0.06 * R, segs=6, rings=((0.9, 0.5),), mi=2)
        make_obj(f"mushroom_tinymushroom_{n:02d}", bm, "small_mushrooms", [M_CAP, M_TRUNK, M_SPOT], "lowpoly", pivot=c)

    tiny(1, (-2.2, -3.0, 0.0), 0.38, 0.45)
    tiny(2, (-2.62, -2.85, 0.0), 0.25, 0.28)
    tiny(3, (2.2, -3.15, 0.0), 0.27, 0.42)

# ---------------------------------------------------------------- UVs + save
bpy.context.view_layer.update()
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes}
print("TRIS", sum(tris.values()), tris)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT)
