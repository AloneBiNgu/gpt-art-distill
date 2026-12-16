"""Mushroom house — full rebuild from an empty scene.
blender -b --factory-startup --python build_mushroom.py
"""
import math
import os
import random
from math import cos, pi, radians, sin

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

A = "mushroom"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, f"{A}.blend")

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)
sc = bpy.context.scene

root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLL = {}


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(f"{A}_{name}")
        sc.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


MATS = {}


def mat(name, rgb, emit=0.0):
    if name not in MATS:
        m = bpy.data.materials.new(f"{A}_{name}")
        m.diffuse_color = (*rgb, 1)
        bsdf = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*rgb, 1)
            bsdf.inputs["Roughness"].default_value = 0.8
            if emit:
                bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
                bsdf.inputs["Emission Strength"].default_value = emit
        MATS[name] = m
    return MATS[name]


RED = (0.78, 0.17, 0.11)
CREAM = (0.94, 0.86, 0.68)
TRUNK = (0.86, 0.69, 0.43)
DARK = (0.07, 0.04, 0.02)
WOOD = (0.33, 0.19, 0.09)
WOODL = (0.5, 0.3, 0.14)
METAL = (0.22, 0.2, 0.18)
GLOW = (1.0, 0.72, 0.3)
ROCK = (0.72, 0.69, 0.62)
LEAF = (0.42, 0.58, 0.18)
GOLD = (0.92, 0.72, 0.2)

SHARP = {"lowpoly": 20, "hard": 35, "smooth": None, "cut": 60}


def make_obj(name, bm, cname, mats, style, pivot=(0, 0, 0)):
    """bm in world space -> object with origin at pivot, parented to root, smooth + sharp-by-angle, UVs."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    pv = Vector(pivot)
    me.transform(Matrix.Translation(-pv))
    ob = bpy.data.objects.new(name, me)
    ob.location = pv
    coll(cname).objects.link(ob)
    ob.parent = root
    me.shade_smooth()
    if SHARP[style]:
        me.set_sharp_from_angle(angle=radians(SHARP[style]))
    ob["style"] = style
    return ob


def rot_about(bm, pivot, rx=0.0, ry=0.0, rz=0.0, verts=None):
    p = Vector(pivot)
    r = Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")
    bmesh.ops.transform(bm, matrix=Matrix.Translation(p) @ r @ Matrix.Translation(-p), verts=verts or bm.verts)


def revolve(prof, n, rfn=None, colj=0.0, vj=0.0, angj=0.0, seed=0, phase=0.0, mat_of_row=None):
    """prof: (r, z) rows; r == 0 rows are poles. Returns bmesh (world space, axis = Z)."""
    rnd = random.Random(seed)
    cj = [1 + rnd.uniform(-colj, colj) for _ in range(n)]
    aj = [rnd.uniform(-angj, angj) * 2 * pi / n for _ in range(n)]
    bm = bmesh.new()
    rows = []
    for r, z in prof:
        if r <= 0:
            rows.append(bm.verts.new((0, 0, z)))
            continue
        row = []
        for k in range(n):
            t = phase + 2 * pi * k / n + aj[k]
            rr = r * cj[k] * (rfn(t, z) if rfn else 1) * (1 + rnd.uniform(-vj, vj))
            row.append(bm.verts.new((rr * cos(t), rr * sin(t), z + rnd.uniform(-vj, vj) * r * 0.4)))
        rows.append(row)
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        mi = mat_of_row(i) if mat_of_row else 0
        if isinstance(a, list) and isinstance(b, list):
            fs = [bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])) for k in range(n)]
        elif isinstance(a, list):
            fs = [bm.faces.new((a[k], a[(k + 1) % n], b)) for k in range(n)]
        else:
            fs = [bm.faces.new((a, b[(k + 1) % n], b[k])) for k in range(n)]
        for f in fs:
            f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# gill rows in main-cap units (r fraction, z with rim bottom 4.52, rib depth): root hidden in the rolled lip, fin ends
# hanging ~0.2 m under the rim bottom as a soft scalloped band (so the fins read from the raised review camera), then a
# decurrent cone down to the trunk collar (z 4.12, leaving a trunk band above the sign).
GILL_ROWS = [(0.86, 4.72, 0.0), (0.89, 4.36, 0.05), (0.6, 4.22, 0.2), (0.34, 4.12, 0.1),
             (0.5, 5.4, 0.0)]  # last row hidden inside the cap: closes the ring without a pole


def gill_bowl(R, rim, zs, K, seed, flute, plan_seed=None):
    """Closed gill ring under a cap: radial rounded fins (4 verts per fin: plateau, shoulder, groove) deepest
    mid-span and at the rim, tapering into the trunk; closed by two hidden rows inside the cap (all quads, no pole)."""
    rnd = random.Random(seed)
    plan = cap_plan(plan_seed) if plan_seed is not None else (lambda t, z=0.0: 1.0)
    n = 4 * K
    pos = (0.0, 0.14, 0.28, 0.64)  # rounded fin crest (3 verts) then a V groove between fins
    pat = (0.8, 1.0, 0.8, -1.0)
    bm = bmesh.new()
    rows = [[] for _ in GILL_ROWS]
    for j in range(n):
        t = 2 * pi * (j // 4 + pos[j % 4]) / K
        c, s, pl = cos(t), sin(t), plan(t)
        f = pat[j % 4] * rnd.uniform(0.85, 1.15)
        for i, (rf, zu, rib) in enumerate(GILL_ROWS):
            r = (rf + (flute * f if i == 1 else 0.0)) * R * pl
            rows[i].append(bm.verts.new((r * c, r * s, rim + (zu - 4.52 - rib * f) * zs)))
    for k in range(n):
        k1 = (k + 1) % n
        for a, b in zip(rows, rows[1:] + rows[:1]):
            bm.faces.new((a[k], a[k1], b[k1], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def tube(pts, radii, n, seed=0, vj=0.0, pole_ext=0.3, squash=1.0):
    """Tube along pts with given radii, closed by poles slightly beyond the ends."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    pts = [Vector(p) for p in pts]
    rows = []
    up = Vector((0, 1, 0))
    for i, p in enumerate(pts):
        tan = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        nx = tan.cross(up).normalized()
        ny = tan.cross(nx).normalized()
        row = []
        for k in range(n):
            t = 2 * pi * k / n
            rr = radii[i] * (1 + rnd.uniform(-vj, vj))
            row.append(bm.verts.new(p + rr * (cos(t) * nx + squash * sin(t) * ny)))
        rows.append(row)
    t0 = (pts[0] - pts[1]).normalized()
    t1 = (pts[-1] - pts[-2]).normalized()
    a = bm.verts.new(pts[0] + t0 * radii[0] * pole_ext)
    b = bm.verts.new(pts[-1] + t1 * radii[-1] * pole_ext)
    for r0, r1 in zip(rows, rows[1:]):
        for k in range(n):
            bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
    for k in range(n):
        bm.faces.new((a, rows[0][(k + 1) % n], rows[0][k]))
        bm.faces.new((b, rows[-1][k], rows[-1][(k + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bezier(p0, p1, p2, p3, m):
    p0, p1, p2, p3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
    return [(1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3
            for t in (i / (m - 1) for i in range(m))]


def angdiff(a, b):
    return (a - b + pi) % (2 * pi) - pi


def join(parts):
    """parts: [(bm, material_index or None to keep)] -> one bmesh (separate islands)."""
    out = bmesh.new()
    for bm, mi in parts:
        for f in bm.faces:
            f.material_index = f.material_index if mi is None else mi
        tmp = bpy.data.meshes.new("tmp")
        bm.to_mesh(tmp)
        bm.free()
        out.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    return out


KEEP = []


def bvh_of(bm):
    c = bm.copy()
    KEEP.append(c)
    return BVHTree.FromBMesh(c)


def hit(bvh, origin, direction):
    loc, nrm, _, _ = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
    assert loc is not None, f"ray missed from {origin}"
    return loc, nrm


def prism(outline, y0, y1):
    """Closed prism: outline [(x, z)] extruded from y0 to y1."""
    bm = bmesh.new()
    f = [bm.verts.new((x, y0, z)) for x, z in outline]
    b = [bm.verts.new((x, y1, z)) for x, z in outline]
    bm.faces.new(f)
    bm.faces.new(b[::-1])
    n = len(outline)
    for i in range(n):
        bm.faces.new((f[i], f[(i + 1) % n], b[(i + 1) % n], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def arch_outline(cx, hw, top, spring, m=12, z0=0.04):
    pts = [(cx - hw, z0)]
    for i in range(m + 1):
        a = pi - pi * i / m
        pts.append((cx + hw * cos(a), spring + (top - spring) * sin(a)))
    pts.append((cx + hw, z0))
    return pts


# ---------------------------------------------------------------- main cap + gills
CAP_R = 4.92
CAP_SHEAR = 0.15  # dome peak sits right of centre (u 0.55) while the rim drops left; 0.2 overshot in the overlap
CAP_PIVOT = (0.0, 0.0, 4.6)
# lean: outermost points v 0.58 left / 0.70 right (about 6 deg); silhouette overlap asked for a little more
CAP_TILT = (radians(2), radians(-7))
# (r fraction, z), untilted: one convex arc (slope rising monotonically, no crease ring) from the crown into a thick
# rolled lip; measured r 0.24 -> 7.74, 0.5 -> 6.96, 0.66 -> 6.64, 0.9 -> 6.04
CAP_PROF = [(0, 7.82), (0.3, 7.6), (0.55, 7.0), (0.78, 6.44), (0.88, 6.08), (0.94, 5.74), (0.985, 5.38), (1.012, 5.02),
            (1.03, 4.78), (1.015, 4.58), (0.975, 4.46), (0.92, 4.43), (0.87, 4.5), (0.85, 4.6), (0.80, 4.75), (0.6, 5.05),
            (0.30, 5.3), (0, 5.35)]
CAP_RED_ROWS = 13  # the rolled lip stays red until it has curled 15% of the radius under
# side caps: same build as the main cap at small scale: low dome flaring out into a rolled rim, 3.3-unit height scale
SIDE_PROF = [(0, 7.82), (0.35, 7.62), (0.62, 7.12), (0.82, 6.5), (0.95, 5.85), (1.04, 5.3), (1.1, 4.92),
             (1.1, 4.7), (1.05, 4.53), (0.96, 4.48), (0.9, 4.53), (0.86, 4.64), (0.6, 5.0), (0.3, 5.2), (0, 5.25)]
SIDE_RED_ROWS = 11
MINI_PROF = [(0, 7.82), (0.45, 7.3), (0.8, 6.4), (0.98, 5.4), (0.97, 4.7), (0.9, 4.52), (0.5, 4.7), (0, 4.75)]


def cap_plan(seed):
    """Soft wavy plan: 3-4 broad lobes instead of random spikes (random column jitter made a pointed nose)."""
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 2 * pi) for _ in range(2)]
    return lambda t, z=0.0: 1 + 0.035 * cos(3 * t + ph[0]) + 0.025 * cos(4 * t + ph[1])


def cap_bm(prof, R, n, seed, z0=0.0, zs=1.0, red_rows=CAP_RED_ROWS):
    p = [(r * R, z0 + (z - 4.52) * zs) for r, z in prof]
    return revolve(p, n, rfn=cap_plan(seed), vj=0.012, angj=0.2, seed=seed,
                   mat_of_row=lambda i: 0 if i < red_rows else 1)  # red dome + rim lip, cream underside


def shear_x(bm, k, z0):
    for v in bm.verts:
        v.co.x += k * (v.co.z - z0)


def build_main_cap():
    bm = cap_bm(CAP_PROF, CAP_R, 32, seed=3, z0=4.52)  # 32 so the long rim shows no polygon corners
    rot_about(bm, CAP_PIVOT, *CAP_TILT)
    shear_x(bm, CAP_SHEAR, CAP_PIVOT[2])
    bvh = bvh_of(bm)
    make_obj(f"{A}_cap_main_01", bm, "caps", [mat("cap_red", RED), mat("gill_cream", CREAM)], "lowpoly", CAP_PIVOT)
    g = gill_bowl(CAP_R, 4.52, 1.0, 20, 4, flute=0.02, plan_seed=3)
    rot_about(g, CAP_PIVOT, *CAP_TILT)
    shear_x(g, CAP_SHEAR, CAP_PIVOT[2])
    make_obj(f"{A}_gills_main_01", g, "caps", [mat("gill_cream", CREAM)], "lowpoly", CAP_PIVOT)
    return bvh


# ---------------------------------------------------------------- trunk
# (angle deg, width rad, amplitude): narrow root buttresses (front pair widest-set, framing the door); side ones kept small for the measured base width
LOBES = [(-42, 0.5, 0.42), (-140, 0.5, 0.4), (10, 0.5, 0.16), (70, 0.52, 0.3), (135, 0.52, 0.28), (200, 0.5, 0.22)]
# concave trumpet: root flare, concave waist (narrowest ~z 3.5), a collar flaring ~15% into the gill fins at z 4.12;
# the top closes inside the cap
TRUNK_PROF = [(0, 5.0), (1.72, 4.5), (1.72, 4.15), (1.52, 3.75), (1.48, 3.5), (1.53, 3.15), (1.7, 2.55), (2.0, 1.85),
              (2.35, 1.25), (2.7, 0.72), (2.98, 0.32), (3.1, 0.1), (3.0, 0.0), (0, 0.0)]  # curved bell, no straight flare


def trunk_rfn(t, z):
    lob = sum(a * math.exp(-(angdiff(t, radians(c)) / w) ** 2) for c, w, a in LOBES)
    lob *= max(0.0, 1 - z / 2.6) ** 1.6 * min(1.0, 0.75 + z / 0.6)  # rounded toes, not pointed wedge feet
    # 7 strong fibre flutes, crests on every 5th of the 35 columns so loops run along crests; uneven depth
    # flutes peak around z 1.2 and fade at the ground line, so the footprint is an even contour, not notched flaps
    amp = (0.09 + 0.11 * math.exp(-((z - 1.2) / 1.1) ** 2)) * (1 + 0.4 * cos(3 * t + 0.5)) * min(1.0, 0.35 + z / 0.5)
    groove = amp * cos(7 * t)
    return 1 + lob + groove * min(1.0, z / 0.3 if z > 0 else 0)


def build_trunk():
    bm = revolve(TRUNK_PROF, 35, rfn=trunk_rfn, colj=0.0, vj=0.004, seed=11)
    for v in bm.verts:
        v.co.y *= 0.95
        v.co.z = max(v.co.z, 0.0)
    bvh = bvh_of(bm)
    return make_obj(f"{A}_trunk_01", bm, "trunk", [mat("trunk", TRUNK)], "cut", (0, 0, 0)), bvh


def boolean_cut(ob, cutters):
    for cb in cutters:
        me = bpy.data.meshes.new("cutter")
        cb.to_mesh(me)
        cb.free()
        cut = bpy.data.objects.new("cutter", me)
        sc.collection.objects.link(cut)
        bpy.context.view_layer.update()
        n0 = len(ob.data.vertices)
        mod = ob.modifiers.new("cut", "BOOLEAN")
        mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cut
        new = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.remove(mod)
        old, ob.data = ob.data, new
        name = old.name
        bpy.data.meshes.remove(old)
        new.name = name
        bpy.data.objects.remove(cut)
        bpy.data.meshes.remove(me)
        assert len(ob.data.vertices) != n0, "boolean left the mesh unchanged"
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.shade_smooth()
    ob.data.set_sharp_from_angle(angle=radians(SHARP[ob["style"]]))


# ---------------------------------------------------------------- tunnel
# concentric stepped arches (measured: outer u 0.35-0.625 top v 0.27, inner u 0.40-0.574 top v 0.21)
OUTER = dict(cx=-0.12, hw=1.30, top=2.12, spring=0.85)
MID = dict(cx=-0.125, hw=1.10, top=1.94, spring=0.8)
MID2 = dict(cx=-0.128, hw=0.96, top=1.80, spring=0.75)
INNER = dict(cx=-0.13, hw=0.84, top=1.68, spring=0.7)
TUNNEL_BACK_Y = 0.30
TUNNEL_TAPER = 0.7


def arch_cutter(o, depth, tbvh):
    """Arch prism whose back face follows the trunk surface + depth: each step is a ring, not a flat wedge."""
    out = arch_outline(**o, z0=-0.1)
    bm = bmesh.new()
    f = [bm.verts.new((x, -8, z)) for x, z in out]
    if depth is None:  # the tunnel itself: tapers to 0.7 at the back so it recedes instead of reading as a box
        b = [bm.verts.new((o["cx"] + (x - o["cx"]) * TUNNEL_TAPER, TUNNEL_BACK_Y, z * TUNNEL_TAPER)) for x, z in out]
    else:
        b = [bm.verts.new((x, hit(tbvh, (x, -20, max(z, 0.05)), (0, 1, 0))[0].y + depth, z)) for x, z in out]
    bm.faces.new(f)
    bm.faces.new(b[::-1])
    n = len(out)
    for i in range(n):
        bm.faces.new((f[i], f[(i + 1) % n], b[(i + 1) % n], b[i]))
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_tunnel(trunk, tbvh):
    floor_y = hit(tbvh, (INNER["cx"], -20, 0.05), (0, 1, 0))[0].y
    boolean_cut(trunk, [arch_cutter(OUTER, 0.18, tbvh), arch_cutter(MID, 0.4, tbvh), arch_cutter(MID2, 0.65, tbvh),
                        arch_cutter(INNER, None, tbvh)])
    # dark back wall, wider than the inner arch so its edges bury in the trunk walls; floor flush with the ground
    y0 = TUNNEL_BACK_Y - 0.05
    tp = TUNNEL_TAPER
    back = prism(arch_outline(INNER["cx"], INNER["hw"] * tp + 0.15, INNER["top"] * tp + 0.15, INNER["spring"] * tp, z0=0.0),
                 y0, y0 + 0.35)
    floor = prism([(INNER["cx"] - INNER["hw"] - 0.1, 0.0), (INNER["cx"] + INNER["hw"] + 0.1, 0.0),
                   (INNER["cx"] + INNER["hw"] + 0.1, 0.03), (INNER["cx"] - INNER["hw"] - 0.1, 0.03)], floor_y + 0.25, y0 + 0.05)
    make_obj(f"{A}_tunnel_back_01", join([(back, 0), (floor, 1)]), "tunnel", [mat("tunnel_dark", DARK), mat("trunk", TRUNK)],
             "hard", (INNER["cx"], y0, 0))
    # the concentric arch rings are the stepped cuts in the trunk itself (a separate frame read as stuck-on posts)


# ---------------------------------------------------------------- side mushrooms
SIDE = {
    # cap centre (x, y), cap R, rim-bottom z, cap height, tilt (rx, ry) about the stem top, stem bezier, stem radii
    # stems: cubic S-curve that leaves the trunk along its surface (a grown fillet), bows out, then turns up into the cap
    # left sits forward (y -0.9) so the main cap's front rim does not hide it from the raised review camera
    "left": dict(c=(-2.86, -0.9), R=1.07, rim=2.72, h=1.15, tilt=(radians(-4), radians(-9)),
                 stem=((-1.3, -0.55, 1.3), (-2.25, -0.85, 1.5), (-2.95, -0.95, 2.2), (-2.75, -0.9, 3.12)),
                 rad=(0.9, 0.6, 0.47, 0.42, 0.38, 0.36, 0.36)),
    # right: flatter dome (h:w 0.44), top 0.4 m under its measured v 0.60 so it clears the main gills with a gap
    "right": dict(c=(3.15, -1.0), R=1.6, rim=3.0, h=1.4, tilt=(radians(7), radians(9)),
                  stem=((1.3, -0.55, 1.45), (2.45, -0.9, 1.75), (3.15, -1.05, 2.6), (2.84, -1.0, 3.45)),
                  rad=(1.08, 0.74, 0.6, 0.55, 0.52, 0.5, 0.5)),
}


def build_side(name, d, seed):
    cx, cy = d["c"]
    R, rim, h = d["R"], d["rim"], d["h"]
    zs = h / 3.3
    piv = Vector(d["stem"][-1])
    bm = cap_bm(SIDE_PROF, R, 16, seed=seed, z0=rim, zs=zs, red_rows=SIDE_RED_ROWS)
    bmesh.ops.translate(bm, vec=(cx, cy, 0), verts=bm.verts)
    rot_about(bm, piv, *d["tilt"])
    bvh = bvh_of(bm)
    make_obj(f"{A}_cap_{name}_01", bm, "caps", [mat("cap_red", RED), mat("gill_cream", CREAM)], "lowpoly", piv)
    g = gill_bowl(R, rim, zs, 10, seed + 1, flute=0.03, plan_seed=seed)
    bmesh.ops.translate(g, vec=(cx, cy, 0), verts=g.verts)
    rot_about(g, piv, *d["tilt"])
    make_obj(f"{A}_gills_{name}_01", g, "caps", [mat("gill_cream", CREAM)], "lowpoly", piv)
    pts = bezier(*d["stem"], len(d["rad"]))
    st = tube(pts, d["rad"], 12, seed=seed + 2, vj=0.03)
    make_obj(f"{A}_stem_{name}_01", st, "trunk", [mat("trunk", TRUNK)], "smooth", pts[0])
    return bvh


# ---------------------------------------------------------------- spots (raised pads conformed to the cap)
def spot_pad(bvh, origin, direction, a, b, h, seg=12, sink=0.1):
    c, nrm = hit(bvh, origin, direction)
    t1 = nrm.cross(Vector((0, 0, 1)))
    t1 = (t1 if t1.length > 1e-3 else Vector((1, 0, 0))).normalized()
    t2 = nrm.cross(t1).normalized()

    def surf(u, v):
        q = c + u * t1 + v * t2
        loc, _, _, _ = bvh.ray_cast(q + nrm * 2, -nrm)
        return loc if loc is not None else q

    bm = bmesh.new()
    top = bm.verts.new(surf(0, 0) + nrm * h)
    rings = []
    # pillow: domed top, soft rounded shoulder meeting the cap at a shallow angle, then sunk below the surface
    for rho, off in ((0.5, 0.96 * h), (0.8, 0.75 * h), (0.96, 0.35 * h), (1.03, 0.0), (0.95, -sink)):
        rings.append([bm.verts.new(surf(a * rho * cos(2 * pi * k / seg), b * rho * sin(2 * pi * k / seg)) + nrm * off)
                      for k in range(seg)])
    bot = bm.verts.new(c - nrm * sink * 1.5)
    for k in range(seg):
        k1 = (k + 1) % seg
        bm.faces.new((top, rings[0][k], rings[0][k1]))
        for r0, r1 in zip(rings, rings[1:]):
            bm.faces.new((r0[k], r1[k], r1[k1], r0[k1]))
        bm.faces.new((bot, rings[-1][k1], rings[-1][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm, c


SPOT_N = [0]


def add_spot(bvh, origin, direction, a, b, h, seg=12):
    bm, c = spot_pad(bvh, origin, direction, a, b, h, seg)
    SPOT_N[0] += 1
    make_obj(f"{A}_spot_{SPOT_N[0]:02d}", bm, "spots", [mat("spot_cream", CREAM)], "smooth", c)


# ---------------------------------------------------------------- sign
SIGN_BEND = 0.4  # fraction of the trunk curvature the planks follow: reads flat, back still buried in the trunk


def fit_front(tbvh, x0, x1, z, n=9):
    import numpy as np
    xs = [x0 + (x1 - x0) * i / (n - 1) for i in range(n)]
    ys = [hit(tbvh, (x, -20, z), (0, 1, 0))[0].y for x in xs]
    p = np.polyfit(xs, ys, 2)
    xm = (x0 + x1) / 2
    ym = np.polyval(p, xm)
    p[0] *= SIGN_BEND
    p[2] += ym - np.polyval(p, xm)  # keep the centre on the trunk
    return np.poly1d(p)


def board(tbvh, x0, x1, zb, ztop, ncols, standoff, depth=0.4):
    """Plank on the trunk front, slightly bent; front follows the trunk lean between its bottom and top heights."""
    fb, ft = fit_front(tbvh, x0, x1, zb), fit_front(tbvh, x0, x1, zb + 0.9 * (max(ztop(x0), ztop(x1)) - zb))
    bm = bmesh.new()
    F, B = [], []
    for i in range(ncols):
        x = x0 + (x1 - x0) * i / (ncols - 1)
        zt = ztop(x)
        yb, yt = fb(x) - standoff, ft(x) - standoff
        F.append((bm.verts.new((x, yb, zb)), bm.verts.new((x, yt, zt))))
        B.append((bm.verts.new((x, yb + depth, zb)), bm.verts.new((x, yt + depth, zt))))
    for i in range(ncols - 1):
        a, b, c, d = F[i], F[i + 1], B[i], B[i + 1]
        bm.faces.new((a[0], b[0], b[1], a[1]))
        bm.faces.new((c[0], c[1], d[1], d[0]))
        bm.faces.new((a[1], b[1], d[1], c[1]))
        bm.faces.new((a[0], c[0], d[0], b[0]))
    bm.faces.new((F[0][0], F[0][1], B[0][1], B[0][0]))
    bm.faces.new((F[-1][0], B[-1][0], B[-1][1], F[-1][1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def on_board(bvh, outline, cx, cz, thick):
    """Flat icon slab, front at the board's surface + thick/2, leaned like the board."""
    yc = hit(bvh, (cx, -20, cz), (0, 1, 0))[0].y
    yu = hit(bvh, (cx, -20, cz + 0.06), (0, 1, 0))[0].y
    lean = math.atan2(yu - yc, 0.06)
    bm = prism([(cx + x, cz + z) for x, z in outline], yc - thick * 0.5, yc + thick * 0.5)
    rot_about(bm, (cx, yc, cz), rx=-lean)
    return bm


def build_sign(tbvh):
    # lower board: hourglass + dashes, rails and corner plates
    lo = board(tbvh, -1.30, 0.95, 2.18, lambda x: 2.92, 6, 0.14)
    lbvh = bvh_of(lo)
    make_obj(f"{A}_sign_board_02", lo, "sign", [mat("wood_dark", WOOD)], "hard", (-0.175, -1.9, 2.18))
    # upper board: arched top
    up = board(tbvh, -1.12, 0.80, 2.92, lambda x: 3.5 + 0.22 * (1 - ((x + 0.16) / 0.96) ** 2), 8, 0.10)
    ubvh = bvh_of(up)
    make_obj(f"{A}_sign_board_01", up, "sign", [mat("wood_dark", WOOD)], "hard", (-0.16, -1.8, 2.92))
    # trim: top + bottom rails on the lower board, side posts on the upper one
    rails = [board(tbvh, -1.38, 1.03, z0, lambda x, z1=z1: z1, 6, 0.2) for z0, z1 in ((2.12, 2.26), (2.84, 2.98))]
    posts = [board(tbvh, x - 0.06, x + 0.06, 2.9, lambda _: 3.62, 2, 0.16) for x in (-1.14, 0.82)]
    make_obj(f"{A}_sign_trim_01", join([(b, 0) for b in rails + posts]), "sign", [mat("wood_light", WOODL)], "hard",
             (-0.175, -1.9, 2.12))
    plates = []
    for x in (-1.22, 0.87):
        for z in (2.27, 2.83):
            plates.append(on_board(lbvh, [(-0.09, -0.09), (0.09, -0.09), (0.09, 0.09), (-0.09, 0.09)], x, z, 0.08))
    make_obj(f"{A}_sign_plate_01", join([(b, 0) for b in plates]), "sign", [mat("metal", METAL)], "hard", (-0.175, -1.9, 2.19))
    # icons
    cap = [(-0.07, -0.2), (-0.07, 0.0), (-0.24, 0.0)] + [(0.24 * cos(a), 0.18 * sin(a)) for a in
                                                         (pi * (1 - i / 8) for i in range(1, 8))] + [(0.24, 0.0), (0.07, 0.0), (0.07, -0.2)]
    make_obj(f"{A}_sign_icon_01", on_board(ubvh, cap, -0.16, 3.25, 0.12), "sign", [mat("spot_cream", CREAM)], "hard", (-0.16, -2, 3.05))
    hg = [(-0.13, 0.17), (0.13, 0.17), (0.03, 0.0), (0.13, -0.17), (-0.13, -0.17), (-0.03, 0.0)]
    make_obj(f"{A}_sign_icon_02", on_board(lbvh, hg, -0.92, 2.55, 0.06), "sign", [mat("gold", GOLD)], "hard", (-0.92, -2, 2.38))
    dashes = [on_board(lbvh, [(-0.1, -0.03), (0.1, -0.03), (0.1, 0.03), (-0.1, 0.03)], x, 2.56, 0.04) for x in (-0.5, -0.17, 0.16, 0.49)]
    make_obj(f"{A}_sign_icon_03", join([(b, 0) for b in dashes]), "sign", [mat("spot_cream", CREAM)], "hard", (0, -2, 2.53))
    return lbvh


# ---------------------------------------------------------------- lanterns
def build_lantern(i, x, lbvh):
    """Square cage lantern on a short chain under the lower rail: pyramid roof, inset glass, corner posts, base."""
    zh = 2.12
    y = hit(lbvh, (x, -20, 2.25), (0, 1, 0))[0].y - 0.16
    chain = prism([(x - 0.02, zh - 0.22), (x + 0.02, zh - 0.22), (x + 0.02, zh + 0.03), (x - 0.02, zh + 0.03)],
                  y - 0.02, y + 0.02)
    arm = prism([(x - 0.03, zh - 0.02), (x + 0.03, zh - 0.02), (x + 0.03, zh + 0.04), (x - 0.03, zh + 0.04)], y - 0.03, y + 0.3)
    q = pi / 4
    roof = revolve([(0, zh - 0.2), (0.29, zh - 0.42), (0.26, zh - 0.47), (0, zh - 0.47)], 4, phase=q)
    glass = revolve([(0, zh - 0.46), (0.17, zh - 0.46), (0.17, zh - 0.9), (0, zh - 0.9)], 4, phase=q)
    base = revolve([(0, zh - 0.88), (0.24, zh - 0.88), (0.2, zh - 0.97), (0, zh - 0.99)], 4, phase=q)
    parts = [(chain, 0), (arm, 0)]
    for b in (roof, glass, base):
        bmesh.ops.translate(b, vec=(x, y, 0), verts=b.verts)
    h = 0.15  # corner posts proud of the glass
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = x + sx * h, y + sy * h
            parts.append((prism([(px - 0.025, zh - 0.9), (px + 0.025, zh - 0.9), (px + 0.025, zh - 0.45), (px - 0.025, zh - 0.45)],
                                py - 0.025, py + 0.025), 0))
    bm = join(parts + [(roof, 0), (glass, 1), (base, 0)])
    make_obj(f"{A}_lantern_{i:02d}", bm, "lanterns", [mat("metal", METAL), mat("glow", GLOW, emit=4.0)], "hard", (x, y, zh + 0.04))


# ---------------------------------------------------------------- base props
def rock(c, s, seed, n=14):
    rnd = random.Random(seed)
    bm = bmesh.new()
    for _ in range(n):
        v = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        bm.verts.new((c[0] + v.x * s[0] * rnd.uniform(0.85, 1), c[1] + v.y * s[1] * rnd.uniform(0.85, 1),
                      c[2] + v.z * s[2] * rnd.uniform(0.85, 1)))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    for v in bm.verts:  # flat seat on the ground
        v.co.z = max(v.co.z, 0.0)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def ground_front(tbvh, x, z=0.12, off=0.0):
    return hit(tbvh, (x, -20, z), (0, 1, 0))[0].y - off


def build_mini(i, x, y, top, rim, R, tilt, seed, spot):
    hs = rim + 0.08
    rs = R * 0.32
    stem = revolve([(0, hs + 0.05), (rs * 0.85, hs), (rs, hs * 0.55), (rs * 1.3, 0.06), (rs * 1.2, 0.0), (0, 0.0)], 6,
                   vj=0.03, seed=seed)
    zs = (top - rim) / 3.3
    cap = cap_bm(MINI_PROF, R, 7, seed=seed + 1, z0=rim, zs=zs, red_rows=5)
    cbvh = bvh_of(cap)
    sp, _ = spot_pad(cbvh, (spot[0] * R, -20, rim + spot[1] * (top - rim)), (0, 1, 0), R * 0.3, R * 0.25, R * 0.07, seg=6,
                     sink=0.02)
    bm = join([(stem, 1), (cap, None), (sp, 1)])
    rot_about(bm, (0, 0, 0), *tilt)
    bmesh.ops.translate(bm, vec=(x, y, 0), verts=bm.verts)
    make_obj(f"{A}_minishroom_{i:02d}", bm, "props", [mat("cap_red", RED), mat("gill_cream", CREAM)], "lowpoly", (x, y, 0))


def leaf_bush(name, clusters, L, seed, face=Vector((0, -0.7, 0.7))):
    """clusters: [(P, N, count)] -> one bush object of broad, closed, low-poly leaves (8-point oval, midrib ridge)
    arranged as small mounds: a low skirt ring and a raised crown."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    for P, N, count in clusters:
        N = (N.normalized() + face).normalized()  # open each mound toward the viewer/sky, not edge-on
        t1 = N.cross(Vector((0, 0, 1)))
        t1 = (t1 if t1.length > 1e-3 else Vector((1, 0, 0))).normalized()
        t2 = N.cross(t1).normalized()
        for k in range(count):
            phi = 2 * pi * k / count + rnd.uniform(-0.3, 0.3)
            el = radians(5 + 60 * (k % 3) / 2 + rnd.uniform(-5, 5))  # three tiers over a dome: a round leafy mound
            d = (cos(el) * (cos(phi) * t1 + sin(phi) * t2) + sin(el) * N).normalized()
            side = N.cross(d).normalized()
            nn = d.cross(side).normalized()
            if nn.dot(N) < 0:
                nn = -nn
            ll = L * rnd.uniform(0.85, 1.15)
            w = ll * 1.2
            base = P + d * 0.05 - N * 0.05
            at = lambda f, s, lift: base + d * ll * f + side * w * s + nn * ll * lift
            # broad cupped leaf with a rounded tip: 8-point outline, edges lifted around a folded (sunken) midrib
            pts = (base, at(0.2, 0.4, 0.14), at(0.6, 0.5, 0.16), at(0.9, 0.3, 0.1), at(1.0, 0.0, 0.06),
                   at(0.9, -0.3, 0.1), at(0.6, -0.5, 0.16), at(0.2, -0.4, 0.14), at(0.5, 0.0, 0.02),
                   at(0.5, 0.0, -0.04))
            vs = [bm.verts.new((p.x, p.y, max(p.z, 0.01))) for p in pts]
            ring, Mt, Mb = vs[:8], vs[8], vs[9]
            for j in range(8):
                bm.faces.new((ring[j], ring[(j + 1) % 8], Mt))
                bm.faces.new((ring[(j + 1) % 8], ring[j], Mb))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    make_obj(name, bm, "foliage", [mat("leaf", LEAF)], "smooth", clusters[0][0])


def trunk_point(tbvh, ang_deg, z):
    a = radians(ang_deg)
    d = Vector((cos(a), sin(a), 0))
    return hit(tbvh, Vector((0, 0, z)) + d * 20, -d)


def build_props(tbvh):
    # rocks (round low-poly pebbles), sunk ~40%
    for i, (x, sx, sy, sz, off, seed) in enumerate(((-3.15, 0.36, 0.3, 0.42, 0.05, 61), (-1.78, 0.24, 0.2, 0.26, 0.15, 62),
                                                    (1.65, 0.38, 0.3, 0.4, 0.1, 63)), 1):
        y = ground_front(tbvh, x, off=off)
        make_obj(f"{A}_rock_{i:02d}", rock((x, y, sz * 0.5), (sx, sy, sz), seed), "props", [mat("rock", ROCK)], "lowpoly",
                 (x, y, 0))
    for i, (x, top, rim, R, tilt, seed) in enumerate(((-2.0, 0.86, 0.46, 0.38, (radians(-4), radians(6)), 71),
                                                      (-2.45, 0.53, 0.3, 0.23, (radians(3), radians(-8)), 72),
                                                      (2.12, 0.70, 0.40, 0.27, (radians(-3), radians(5)), 73)), 1):
        y = ground_front(tbvh, x, off=0.35)
        build_mini(i, x, y, top, rim, R, tilt, seed, spot=(0.15, 0.7))
    # one leaf clump on each side root lobe (measured u 0.10-0.20 / 0.765-0.86, v 0.12-0.26)
    for i, (subs, L, seed) in enumerate((([(200, 1.2, 8)], 0.85, 81), ([(-28, 1.2, 8)], 0.85, 82)), 1):
        leaf_bush(f"{A}_leaves_{i:02d}", [(*trunk_point(tbvh, a, z), n) for a, z, n in subs], L, seed)
    # one ground clump either side of the door, hugging the rocks and small mushrooms; the right one larger
    ground = (([(-2.85, 8)], 0.72, 83), ([(2.75, 9)], 0.78, 84))
    for i, (xs, L, seed) in enumerate(ground, 3):
        subs = [(Vector((x, ground_front(tbvh, x, off=0.2), 0.04)), Vector((0, -0.3, 1.0)), n) for x, n in xs]
        leaf_bush(f"{A}_leaves_{i:02d}", subs, L, seed, face=Vector((0, -0.3, 0.3)))


# ---------------------------------------------------------------- build
cap_bvh = build_main_cap()
trunk, trunk_bvh = build_trunk()
side_bvh = {k: build_side(k, d, 20 + 10 * i) for i, (k, d) in enumerate(SIDE.items())}
build_tunnel(trunk, trunk_bvh)
# main-cap spots: big top + left from the front, two more on the back
# low pads (~2-3% of the cap radius) so they do not bump the cap outline
add_spot(cap_bvh, (0.86, -20, 7.05), (0, 1, 0), 1.35, 1.15, 0.13, seg=14)
add_spot(cap_bvh, (-2.67, -20, 6.0), (0, 1, 0), 0.7, 0.6, 0.09, seg=12)
add_spot(cap_bvh, (-1.0, 20, 7.15), (0, -1, 0), 1.0, 0.85, 0.11, seg=12)
add_spot(cap_bvh, (2.4, 20, 6.75), (0, -1, 0), 0.75, 0.65, 0.09, seg=12)
add_spot(side_bvh["right"], (3.41, -20, 4.0), (0, 1, 0), 0.45, 0.36, 0.06, seg=10)
add_spot(side_bvh["left"], (-3.12, -20, 3.65), (0, 1, 0), 0.34, 0.27, 0.05, seg=10)
add_spot(side_bvh["right"], (3.4, 20, 4.0), (0, -1, 0), 0.4, 0.33, 0.05, seg=10)
lbvh = build_sign(trunk_bvh)
build_lantern(1, -0.96, lbvh)
build_lantern(2, 0.67, lbvh)
build_props(trunk_bvh)

# UVs: smart project on every mesh
bpy.context.view_layer.update()
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=radians(66), island_margin=0.01)
bpy.ops.object.mode_set(mode="OBJECT")

tot = 0
for o in sorted(meshes, key=lambda o: o.name):
    o.data.calc_loop_triangles()
    tot += len(o.data.loop_triangles)
    print(f"OBJ {o.name:28s} {len(o.data.loop_triangles):5d}")
print("TOTAL_TRIS", tot)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT)
