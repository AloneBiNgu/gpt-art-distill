"""Mushroom house: rebuilds the whole asset from an empty scene.
blender -b --factory-startup --python build_mushroom.py -- <out.blend>
Units: 1 = 1 m, ground z = 0, front = -Y. Proportions from concept_notes.md.
"""
import math
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = sys.argv[sys.argv.index("--") + 1]
TAU = math.tau

# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
root = bpy.data.objects.new("mushroom_root", None)
sc.collection.objects.link(root)
COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(f"mushroom_{name}")
        sc.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


MATS = {}


def mat(name, rgb, emit=0.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(f"mushroom_{name}")
    m.diffuse_color = (*rgb, 1)
    bsdf = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        bsdf.inputs["Roughness"].default_value = 0.8
        if emit:
            bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
            bsdf.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m


M_CAP = lambda: mat("cap_red", (0.62, 0.08, 0.05))
M_SPOT = lambda: mat("spot_cream", (0.93, 0.85, 0.68))
M_GILL = lambda: mat("gill_cream", (0.88, 0.70, 0.42))
M_STEM = lambda: mat("stem_wood", (0.85, 0.62, 0.34))
M_DARK = lambda: mat("tunnel_dark", (0.08, 0.04, 0.02))
M_WOOD = lambda: mat("wood_dark", (0.17, 0.09, 0.05))
M_WOODL = lambda: mat("wood_light", (0.40, 0.22, 0.10))
M_METAL = lambda: mat("metal", (0.12, 0.10, 0.09))
M_GLOW = lambda: mat("glow", (1.0, 0.70, 0.20), 4.0)
M_ROCK = lambda: mat("rock", (0.55, 0.52, 0.47))
M_LEAF = lambda: mat("leaf", (0.38, 0.52, 0.12))
M_FLOOR = lambda: mat("floor", (0.72, 0.55, 0.32))


def cleanup(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


SHARP = {"faceted": 35, "lowpoly": 20, "smooth": None, "planes": 1}  # planes: every edge sharp, broad flat facets


def finish(bm, name, coll_name, mats, style, pivot=(0, 0, 0), smooth_fn=None):
    """smooth_fn(world co) -> True where the surface must shade round: edges with both ends there lose their sharp mark."""
    cleanup(bm)
    pv = Vector(pivot)
    for v in bm.verts:
        v.co -= pv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    me.shade_smooth()
    if SHARP[style]:
        me.set_sharp_from_angle(angle=math.radians(SHARP[style]))
        if smooth_fn:
            soft = [smooth_fn(v.co + pv) for v in me.vertices]
            sharp = me.attributes["sharp_edge"].data
            for e in me.edges:
                if soft[e.vertices[0]] and soft[e.vertices[1]]:
                    sharp[e.index].value = False
    ob = bpy.data.objects.new(name, me)
    ob.location = pv
    coll(coll_name).objects.link(ob)
    ob.parent = root
    return ob


def bvh_of(ob):
    bpy.context.view_layer.update()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


# ---------------------------------------------------------------- generators
def revolve(profile, segs, xform, rmod=None, jitter=0.0, seed=0, center=None, bm=None, mat_idx=0):
    """profile: [(r, z)] from one end to the other; r == 0 ends become poles.
    xform(v) -> world Vector. rmod(theta, z) -> radius factor. center(z) -> (cx, cy) offset."""
    rnd = random.Random(seed)
    bm = bm or bmesh.new()
    rings = []
    for r, z in profile:
        c = center(z) if center else (0, 0)
        if r < 1e-9:
            rings.append([bm.verts.new(xform(Vector((c[0], c[1], z))))])
            continue
        ring = []
        for j in range(segs):
            th = TAU * j / segs
            rr = r * (rmod(th, z) if rmod else 1.0)
            p = Vector((c[0] + rr * math.cos(th), c[1] + rr * math.sin(th), z))
            if jitter:
                p += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * jitter
            ring.append(bm.verts.new(xform(p)))
        rings.append(ring)
    new = []
    for a, b in zip(rings, rings[1:]):
        for j in range(segs):
            if len(a) == 1:
                new.append(bm.faces.new((a[0], b[j], b[(j + 1) % segs])))
            elif len(b) == 1:
                new.append(bm.faces.new((a[j], a[(j + 1) % segs], b[0])))
            else:
                new.append(bm.faces.new((a[j], a[(j + 1) % segs], b[(j + 1) % segs], b[j])))
    for f in new:
        f.material_index = mat_idx
    return bm


def cap_profile(R, H, lod=2):
    s = R / 3.55
    if lod == 0:  # tiny caps: same silhouette, fewer rings
        return [(0, H), (0.45 * R, 0.82 * H), (0.8 * R, 0.42 * H), (R, -0.1 * s), (0.96 * R, -0.5 * s),
                (0.86 * R, -0.42 * s), (0.45 * R, 0.0), (0, 0.2 * s)], s
    dome = [(0, H), (0.28 * R, 0.95 * H), (0.52 * R, 0.8 * H), (0.7 * R, 0.6 * H),
            (0.83 * R, 0.4 * H), (0.92 * R, 0.2 * H)]  # dome: soft crown, rounded shoulders (not a cone, not a loaf)
    if lod == 1:  # side caps: rounder dome on fewer rings, same rolled lip
        dome = [(0, H), (0.45 * R, 0.86 * H), (0.75 * R, 0.55 * H), (0.9 * R, 0.25 * H)]
    # rolled lip: a circle of radius 0.44 s at the edge (concept: a heavy red band framing the gills), ~45 deg steps
    lc_r, lc_z, lr = R - 0.44 * s, -0.26 * s, 0.44 * s
    rim = [(lc_r + lr * math.cos(math.radians(a)), lc_z + lr * math.sin(math.radians(a))) for a in (50, 10, -35, -80, -125, -165)]
    under = [(0.66 * R, -0.12 * s), (0.42 * R, 0.06 * s), (0.18 * R, 0.16 * s), (0, 0.20 * s)]
    if lod == 1:
        under = under[::2] + under[-1:]
    return dome + rim + under, s


def underside_z(R, s, r):
    pts = [(0, 0.20 * s), (0.18 * R, 0.16 * s), (0.42 * R, 0.06 * s), (0.66 * R, -0.12 * s), (0.85 * R, -0.36 * s)]
    for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
        if r0 <= r <= r1:
            return z0 + (z1 - z0) * (r - r0) / (r1 - r0)
    return pts[-1][1]


def cap_rmod(seed, amp):
    rnd = random.Random(seed)
    p1, p2 = rnd.uniform(0, TAU), rnd.uniform(0, TAU)
    return lambda th, z: 1 + amp * math.sin(2 * th + p1) + 0.6 * amp * math.sin(3 * th + p2)


def make_cap(name, R, H, segs, loc, rot, seed, peak=(0, 0), amp=0.035, coll_name="caps", lod=2):
    prof, s = cap_profile(R, H, lod)
    M = Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4()
    rm = cap_rmod(seed, amp)

    def xf(p):
        if p.z > 0.3 * H:  # dome only: break the latitude rings into irregular hand-cut planes (same point, same push)
            rnd = random.Random(hash((round(p.x, 2), round(p.y, 2), round(p.z, 2), seed)))
            p = p + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.5, 0.5))) * 0.018 * R
        if p.z > 0:
            p = p + Vector((peak[0], peak[1], 0)) * (p.z / H)
        return M @ p

    bm = revolve(prof, segs, xf, rmod=rm, jitter=0.01 * R, seed=seed)  # uneven facets, as hand-cut low poly
    Mi = M.inverted()
    # the rolled lip and underside shade round; only the dome keeps its low-poly planes
    # crown shades round too: flat facets converging on the pole read as a star pinch
    ob = finish(bm, name, coll_name, [M_CAP()], "planes", pivot=M @ Vector((0, 0, 0.2 * s)),
                smooth_fn=lambda co: (Mi @ co).z < 0.25 * H or (Mi @ co).xy.length < 0.3 * R)
    return ob, M, rm, s


def make_gills(name, R, s, M, rm, n, lower, top, seed, dmod=None):
    """Gill skirt: one closed corrugated ring under a cap. n fat ribs hang down and converge on the stem.
    lower: [(r / R, cap-local z of the surface it hangs from, rib depth)] stem -> rim (visible side);
    top: [(r / R, cap-local z)] rim -> stem, hidden inside the cap and stem. 6 vertices per rib.
    dmod(theta) scales rib depth by direction (room for a side cap tucked under)."""
    rnd = random.Random(seed)
    segs = 6 * n
    ph = rnd.uniform(0, TAU)
    g = [1.0, 0.96, 0.8, 0.0, 0.8, 0.96]  # rounded rib crest, shoulders, narrow groove cut up to the cap: chunky fins
    bm = bmesh.new()
    rings = []
    for rf, z0, depth in lower:
        rings.append([(rf, z0 - depth * (dmod(TAU * j / segs + ph) if dmod else 1) * (0.05 + 0.95 * g[j % 6]))
                      for j in range(segs)])
    for rf, z0 in top:
        rings.append([(rf, z0)] * segs)
    vs = []
    for ring in rings:
        row = []
        for j, (rf, z) in enumerate(ring):
            th = TAU * j / segs + ph
            r = rf * R * rm(th, 0)
            row.append(bm.verts.new(M @ Vector((r * math.cos(th), r * math.sin(th), z))))
        vs.append(row)
    for a, b in zip(vs, vs[1:] + vs[:1]):
        for j in range(segs):
            bm.faces.new((a[j], a[(j + 1) % segs], b[(j + 1) % segs], b[j]))
    return finish(bm, name, "gills", [M_GILL()], "smooth", pivot=M @ Vector((0, 0, 0)))


def bezier(p0, p1, p2, p3, t):
    u = 1 - t
    return p0 * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t ** 3


def tube(pts, radii, segs, rmod=None, bm=None, mat_idx=0, cap_tip=0.3):
    """Closed tube along a polyline, end caps as low cones."""
    bm = bm or bmesh.new()
    rings = []
    up = Vector((0, 0, 1))
    a = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if a is None:
            a = d.cross(up if abs(d.dot(up)) < 0.95 else Vector((1, 0, 0))).normalized()
        else:  # parallel transport: no twist where the path turns towards vertical
            a = (a - d * a.dot(d)).normalized()
        b = d.cross(a)
        ring = []
        for j in range(segs):
            th = TAU * j / segs + (math.pi / segs if segs == 4 else 0)
            r = radii[i] * (rmod(th, i) if rmod else 1)
            ring.append(bm.verts.new(p + (a * math.cos(th) + b * math.sin(th)) * r))
        rings.append(ring)
    new = []
    for ra, rb in zip(rings, rings[1:]):
        for j in range(segs):
            new.append(bm.faces.new((ra[j], ra[(j + 1) % segs], rb[(j + 1) % segs], rb[j])))
    for ring, p, d, r in ((rings[0], pts[0], pts[0] - pts[1], radii[0]), (rings[-1], pts[-1], pts[-1] - pts[-2], radii[-1])):
        c = bm.verts.new(p + d.normalized() * r * cap_tip)
        for j in range(segs):
            new.append(bm.faces.new((ring[j], ring[(j + 1) % segs], c)))
    for f in new:
        f.material_index = mat_idx
    return bm


def loft(sections):
    """Closed loft through [(y, outline [(x, z)])] sections, ngon end caps."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for x, z in outline] for y, outline in sections]
    n = len(rings[0])
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1][::-1])
    for f, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((f[i], b[i], b[(i + 1) % n], f[(i + 1) % n]))
    return bm


def prism(outline, y0, y1, bm=None, mat_idx=0):
    """Closed prism: outline [(x, z)] extruded along y from y0 to y1."""
    bm = bm or bmesh.new()
    f = [bm.verts.new((x, y0, z)) for x, z in outline]
    b = [bm.verts.new((x, y1, z)) for x, z in outline]
    n = len(outline)
    new = [bm.faces.new(f), bm.faces.new(b[::-1])]
    for i in range(n):
        new.append(bm.faces.new((f[i], b[i], b[(i + 1) % n], f[(i + 1) % n])))
    for x in new:
        x.material_index = mat_idx
    return bm


def slab(bm, x0, x1, z0, z1, yb, t, ch, mat_idx=0):
    """Board with chamfered front edges: back face at yb, front face at yb - t."""
    rim = yb - t + ch
    back = [bm.verts.new((x, yb, z)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
    mid = [bm.verts.new((x, rim, z)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
    fr = [bm.verts.new((x, yb - t, z)) for x, z in ((x0 + ch, z0 + ch), (x1 - ch, z0 + ch), (x1 - ch, z1 - ch), (x0 + ch, z1 - ch))]
    new = [bm.faces.new(back[::-1]), bm.faces.new(fr)]
    for i in range(4):
        j = (i + 1) % 4
        new.append(bm.faces.new((back[i], back[j], mid[j], mid[i])))
        new.append(bm.faces.new((mid[i], mid[j], fr[j], fr[i])))
    for f in new:
        f.material_index = mat_idx


def hull_blob(bm, center, size, n, seed, mat_idx=0, flat_bottom=None):
    """Round low-poly pebble: convex hull of jittered ellipsoid points."""
    rnd = random.Random(seed)
    pts = []
    for i in range(n):
        u = (i + 0.5) / n
        z = 1 - 2 * u
        a = i * 2.39996 + rnd.uniform(-0.3, 0.3)
        r = math.sqrt(max(0.0, 1 - z * z))
        p = Vector((r * math.cos(a), r * math.sin(a), z)) * rnd.uniform(0.88, 1.06)
        p = Vector((p.x * size[0], p.y * size[1], p.z * size[2]))
        if flat_bottom is not None:
            p.z = max(p.z, -flat_bottom * size[2])
        pts.append(bm.verts.new(center + p))
    res = bmesh.ops.convex_hull(bm, input=pts)
    junk = [g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.delete(bm, geom=junk, context="VERTS")
    for g in res["geom"]:
        if isinstance(g, bmesh.types.BMFace):
            g.material_index = mat_idx


# ---------------------------------------------------------------- primary: trunk
def trunk_center(z):
    return (-0.08 * (1 - min(z, 4.0) / 4.0), 0.02)


def trunk_rmod(th, z):
    # uneven flutes: depth and spacing wander round the trunk, so no view reads as an extruded star
    A = (0.3 - 0.14 * min(z / 3.5, 1)) * (0.85 + 0.15 * math.sin(2 * th + 0.8) + 0.1 * math.sin(3 * th + 2.1))
    A *= 0.45 + 0.55 * min(z / 0.9, 1.0)  # grooves fade into the ground: the toe stays round, not star-pointed
    wave = 0.45 * math.sin(3 * th) + 0.3 * math.sin(5 * th + 1.0) + 0.35 * math.sin(1.6 * z + th)  # flutes wander as they rise
    # 7 rounded ribs meeting in V creases: the creases catch shadow in plain clay (a cos groove shades flat)
    flute = (1 - abs(math.sin((7 * th + wave) / 2))) ** 1.5
    # root buttresses all round: the pair framing the door (theta -54 / -126 deg) biggest, the rest uneven;
    # they fade slowly upward so they read as ridges climbing the trunk, not flaps on the ground
    B = 0.15 * max(0.0, 1 - z / 3.2)
    lobe = 0.5 + 0.5 * math.cos(6 * th + math.radians(270) + 0.25 * math.sin(2 * th))
    lobe *= 1.0 if math.sin(th) < -0.3 else 0.75 + 0.2 * math.sin(3 * th + 1.3)
    asym = 1 + 0.03 * math.sin(th + 0.4) + 0.02 * math.sin(2 * th + 1.7)
    return (1 - A * flute) * (1 + B * lobe) * asym


# thick rounded toe (no paper-thin hem), a concave sweep into the neck, then straight up into the gill fan
TRUNK_PROFILE = [(0, 0.0), (2.45, 0.0), (2.66, 0.14), (2.66, 0.36), (2.5, 0.58), (2.24, 0.8), (1.95, 1.08), (1.66, 1.48),
                 (1.42, 1.98), (1.26, 2.5), (1.18, 2.95), (1.2, 3.3), (1.25, 3.65), (1.1, 4.0), (0, 4.1)]
CAP_LOC, CAP_ROT = Vector((-0.1, 0.1, 3.8)), (math.radians(-15), math.radians(-7), 0)  # front edge lifted: gills read from the front
CAP_N = Euler(CAP_ROT).to_matrix() @ Vector((0, 0, 1))


def trunk_xf(p):
    # the trunk top follows the main cap's tilted plane, so the collar meets the underside all round
    k = min(max((p.z - 3.0) / 1.0, 0.0), 1.0)
    dz = -(CAP_N.x * (p.x - CAP_LOC.x) + CAP_N.y * (p.y * 0.95 - CAP_LOC.y)) / CAP_N.z
    return Vector((p.x, p.y * 0.95, p.z + dz * k * k * (3 - 2 * k)))


bm = revolve(TRUNK_PROFILE, 42, trunk_xf, rmod=trunk_rmod, center=trunk_center)
trunk = finish(bm, "mushroom_trunk_01", "trunk", [M_STEM(), M_DARK()], "smooth")
TRUNK_BVH = bvh_of(trunk)  # uncut surface: frame, sign and props sit on it


def surf_y(x, z):
    hit = TRUNK_BVH.ray_cast(Vector((x, -8.0, z)), Vector((0, 1, 0)))
    assert hit[0] is not None, (x, z)
    return hit[0].y


# tunnel cut (MANIFOLD boolean), then dark material on the cut faces
TX, THW_B, THW_T, TJ, TY0, TY1 = -0.12, 0.70, 0.655, 0.70, -3.5, 0.3
TAPER, TYM = 0.72, -1.6  # past the mouth (y > TYM) the tunnel narrows a little: a big dark opening that still reads deep
Z0 = 0.02  # cutters stop just above the ground: the trunk's own base is the tunnel floor (no floor slab)


def taper_at(y):
    return 1 + (TAPER - 1) * max(0.0, (y - TYM) / (TY1 - TYM))


def arch_hw(z):
    return THW_B + (THW_T - THW_B) * (z + 0.3) / (TJ + 0.3)


def arch_outline(n=12, grow=0.0):
    hb, ht = arch_hw(Z0) + grow, THW_T + grow
    pts = [(TX - hb, Z0), (TX - ht, TJ)]
    for i in range(1, n):
        a = math.pi - math.pi * i / n
        pts.append((TX + ht * math.cos(a), TJ + ht * math.sin(a)))
    pts += [(TX + ht, TJ), (TX + hb, Z0)]
    return pts


def carve(ob, cut_bm, label):
    """MANIFOLD boolean difference of cut_bm from ob, applied and cleaned; fails loudly if it did nothing."""
    cleanup(cut_bm)
    me = bpy.data.meshes.new("cutter")
    cut_bm.to_mesh(me)
    cut_bm.free()
    cutter = bpy.data.objects.new("cutter", me)
    sc.collection.objects.link(cutter)
    bpy.context.view_layer.update()
    nv0 = len(ob.data.vertices)
    mod = ob.modifiers.new(label, "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cutter
    bm = bmesh.new()
    bm.from_object(ob, bpy.context.evaluated_depsgraph_get())
    ob.modifiers.remove(mod)
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(me)
    assert len(bm.verts) != nv0, f"{label} boolean did nothing"
    cleanup(bm)
    bm.to_mesh(ob.data)
    bm.free()


def step_cutter(grow, depth, bevel=0.14):
    """Arch-shaped cutter whose back face sits `depth` behind the trunk surface: carves one stepped ring.
    Its walls slant out by `bevel` towards the front, so each step reads as a rounded, chamfered lip."""
    back, front = arch_outline(10, grow), arch_outline(10, grow + bevel)
    bm = bmesh.new()
    f = [bm.verts.new((x, surf_y(bx, max(bz, 0.01)) - 0.45, z)) for (x, z), (bx, bz) in zip(front, back)]
    b = [bm.verts.new((x, surf_y(x, max(z, 0.01)) + depth, z)) for x, z in back]
    outline = back
    n = len(outline)
    bm.faces.new(f)
    bm.faces.new(b[::-1])
    for i in range(n):
        bm.faces.new((f[i], b[i], b[(i + 1) % n], f[(i + 1) % n]))
    return bm


# the door is carved: two concentric rings stepping inward, then the tunnel itself
for grow, depth in ((0.44, 0.12), (0.22, 0.26)):
    carve(trunk, step_cutter(grow, depth), f"arch_step_{grow}")
carve(trunk, loft([(y, [(TX + (x - TX) * taper_at(y), Z0 + (z - Z0) * taper_at(y)) for x, z in arch_outline()])
                   for y in (TY0, TYM, TY1)]), "tunnel")
bm = bmesh.new()
bm.from_mesh(trunk.data)


def in_arch(x, z, eps=0.01):
    if z <= TJ:
        return abs(x - TX) <= arch_hw(z) + eps
    return math.hypot(x - TX, z - TJ) <= THW_T + eps


for f in bm.faces:
    c = f.calc_center_median()
    k = taper_at(min(max(c.y, TY0), TY1))
    f.material_index = 1 if (TY0 <= c.y <= TY1 + 0.01 and in_arch(TX + (c.x - TX) / k, Z0 + (c.z - Z0) / k)) else 0
bm.to_mesh(trunk.data)
bm.free()
trunk.data.shade_smooth()
trunk.data.set_sharp_from_angle(angle=math.radians(60))  # only the carved step walls; flutes stay round

# ---------------------------------------------------------------- primary: main cap + gills
CAP_R, CAP_H = 3.75, 1.7
cap1, CAP1_M, CAP1_RM, CAP1_S = make_cap("mushroom_cap_01", CAP_R, CAP_H, 24, CAP_LOC, CAP_ROT, seed=11, peak=(0.35, -0.35))
u1 = lambda rf: underside_z(CAP_R, CAP1_S, rf * CAP_R)
# gill fan: ribs converge on the trunk neck (cap-local z -1.15, world ~2.7-2.9) and spread up to the rolled lip; steep
# enough to show as a tall band of ribs below the rim from the front, like the concept
# shallower ribs above the right side cap (world theta ~ -23 deg), so it tucks under without touching them
gap02 = lambda th: 1 - 0.85 * math.exp(-((math.remainder(th + math.radians(23), TAU)) / math.radians(28)) ** 2)
# rib crests run as a cone from just inside the lip down to the neck: tucked under the rim, no teeth hanging below it
make_gills("mushroom_gills_01", CAP_R, CAP1_S, CAP1_M, CAP1_RM, 16,
           [(0.28, -1.15, 0.0), (0.5, -0.72, 0.45), (0.7, -0.5, 0.32), (0.86, -0.42, 0.1)],
           [(0.84, u1(0.84) + 0.08), (0.28, -0.7)], seed=12, dmod=gap02)
CAPS = [(cap1, CAP1_M)]

# ---------------------------------------------------------------- secondary: side mushrooms
SIDE = [  # idx, R, H, loc, rot, stem bezier, stem radii, fins
    # caps tilted outward (concept): the gills face the viewer and the stalk shows below the rim
    ("02", 1.24, 0.92, Vector((2.2, -0.95, 2.55)), (math.radians(-14), math.radians(22), 0),
     [Vector((0.95, -0.45, 1.05)), Vector((1.55, -0.75, 1.5)), Vector((2.1, -0.95, 1.95)), Vector((2.18, -0.95, 2.67))],
     (0.72, 0.52, 0.38, 0.33, 0.31, 0.4), 6),  # flares into the trunk, slim curved stalk: not a cylinder
    ("03", 0.84, 0.68, Vector((-2.18, -0.7, 2.25)), (math.radians(-14), math.radians(-22), 0),
     [Vector((-0.95, -0.45, 1.35)), Vector((-1.5, -0.62, 1.8)), Vector((-2.0, -0.7, 2.05)), Vector((-2.15, -0.7, 2.38))],
     (0.58, 0.42, 0.3, 0.26, 0.24, 0.3), 5),
]  # stems leave the trunk at ~40 % of its height on a steep up-and-out curve (clear of the tunnel)
for idx, R, H, loc, rot, ctrl, rads, fins in SIDE:
    ob, M, rm, s = make_cap(f"mushroom_cap_{idx}", R, H, 16, loc, rot, seed=20 + int(idx), peak=(0.05, 0), amp=0.03, lod=1)
    CAPS.append((ob, M))
    u = lambda rf: underside_z(R, s, rf * R)
    make_gills(f"mushroom_gills_{idx}", R, s, M, rm, fins,  # fan from the stem top out to the lip
               [(0.2, -0.6 * s, 0.0), (0.42, -0.6 * s, 0.6 * s), (0.65, -0.45 * s, 0.7 * s), (0.86, -0.45 * s, 0.35 * s)],
               [(0.84, u(0.84) + 0.08 * s), (0.2, u(0.2) + 0.1 * s)], seed=30 + int(idx))
    n = 10
    pts = [bezier(*ctrl, i / (n - 1)) for i in range(n)]
    radii = []
    for i in range(n):
        t = i / (n - 1) * (len(rads) - 1)
        k = min(int(t), len(rads) - 2)
        radii.append(rads[k] + (rads[k + 1] - rads[k]) * (t - k))
    ph = random.Random(40 + int(idx)).uniform(0, TAU)
    bm = tube(pts, radii, 16, rmod=lambda th, i: 1 - 0.06 * ((1 + math.cos(6 * th + ph)) * 0.5) ** 2 + 0.03 * math.sin(th + ph))
    finish(bm, f"mushroom_stem_{idx}", "stems", [M_STEM()], "smooth", pivot=ctrl[0])


# ---------------------------------------------------------------- tertiary: raised spots
def make_spot(name, cap_ob, M, target, radius, height, segs, aspect=1.0):
    bvh = bvh_of(cap_ob)
    C = M @ Vector((0, 0, 0))
    d = (Vector(target) - C).normalized()
    P, fn, _, _ = bvh.ray_cast(C + d * 20, -d)
    assert P is not None, name
    n = (fn + (P - C).normalized()).normalized()
    t1 = n.cross(Vector((0, 0, 1)) if abs(n.z) < 0.95 else Vector((1, 0, 0))).normalized()
    t2 = n.cross(t1)
    bm = bmesh.new()

    def on_surf(rho, phi):
        q = P + (t1 * math.cos(phi) * aspect + t2 * math.sin(phi)) * rho
        hit = bvh.ray_cast(q + n * 2, -n)[0]
        assert hit is not None, name
        return hit

    top = bm.verts.new(on_surf(0, 0) + n * height)
    rings = []
    for frac, h in ((0.55, 0.85), (0.85, 0.45), (1.1, 0.0), (0.95, -0.5)):  # domed lens, edge feathers onto the cap
        rings.append([bm.verts.new(on_surf(radius * frac, TAU * j / segs) + n * height * h) for j in range(segs)])
    bot = bm.verts.new(on_surf(0, 0) - n * height * 0.6)
    for j in range(segs):
        k = (j + 1) % segs
        bm.faces.new((top, rings[0][j], rings[0][k]))
        bm.faces.new((bot, rings[-1][k], rings[-1][j]))
    for a, b in zip(rings, rings[1:]):
        for j in range(segs):
            k = (j + 1) % segs
            bm.faces.new((a[j], b[j], b[k], a[k]))
    return finish(bm, name, "spots", [M_SPOT()], "smooth", pivot=P)  # the soft contact shadow is what makes the pad read in clay


SPOTS = [  # cap index, world target, radius, height, segs, aspect
    (0, (0.75, -2.0, 5.3), 1.0, 0.3, 16, 1.15),
    (0, (-2.2, -1.4, 4.3), 0.52, 0.17, 12, 1.0),
    (0, (2.0, 1.9, 4.2), 0.4, 0.14, 12, 1.0),  # back spots off-row: low right, high left
    (0, (-0.6, 2.2, 5.4), 0.78, 0.22, 12, 1.1),
    (0, (-2.6, 0.6, 4.2), 0.32, 0.11, 8, 1.0),
    (1, (2.6, -1.3, 3.2), 0.3, 0.08, 12, 1.2),
    (1, (1.8, -0.3, 3.4), 0.2, 0.06, 10, 1.0),
    (2, (-2.3, -1.0, 2.8), 0.24, 0.07, 12, 1.2),
]
for i, (ci, tgt, rad, h, segs, asp) in enumerate(SPOTS, 1):
    make_spot(f"mushroom_spot_{i:02d}", CAPS[ci][0], CAPS[ci][1], tgt, rad, h, segs, asp)


# ---------------------------------------------------------------- tertiary: sign
def front_y(x0, x1, z0, z1):
    return min(surf_y(x0 + (x1 - x0) * i / 6, z0 + (z1 - z0) * k / 4) for i in range(7) for k in range(5))


LB = (-0.97, 0.72, 1.66, 2.22)  # lower board x0, x1, z0, z1
UB = (-0.86, 0.64, 2.17, 2.62, 2.84)  # upper board x0, x1, z0, shoulder z, top z
yb_low = front_y(*LB) + 0.05
yb_up = front_y(UB[0], UB[1], UB[2], UB[4]) + 0.05


def upper_outline(grow):
    x0, x1, z0, zs, zt = UB[0] - grow, UB[1] + grow, UB[2] - grow, UB[3] + grow, UB[4] + grow
    xc, hw = (x0 + x1) / 2, (x1 - x0) / 2
    pts = [(x0, z0), (x1, z0)]
    pts += [(xc + hw * math.cos(math.pi * i / 8), zs + (zt - zs) * math.sin(math.pi * i / 8)) for i in range(9)]
    return pts


bm = bmesh.new()
slab(bm, *LB, yb_low, 0.08, 0.015)
prism(upper_outline(-0.05), yb_up - 0.11, yb_up - 0.03, bm=bm)
finish(bm, "mushroom_sign_board_01", "sign", [M_WOOD()], "faceted", pivot=((LB[0] + LB[1]) / 2, yb_low, LB[2]))

bm = bmesh.new()  # light wood frame: rails and posts round the lower board, border behind the upper board
x0, x1, z0, z1 = LB
for bx0, bx1, bz0, bz1 in ((x0 + 0.02, x1 - 0.02, z0, z0 + 0.09), (x0 + 0.02, x1 - 0.02, z1 - 0.09, z1)):
    slab(bm, bx0, bx1, bz0, bz1, yb_low - 0.06, 0.05, 0.012)
for bx0, bx1 in ((x0, x0 + 0.09), (x1 - 0.09, x1)):  # posts stand proud of the rails so no vertex coincides
    slab(bm, bx0, bx1, z0 - 0.02, z1 + 0.02, yb_low - 0.055, 0.06, 0.012)
prism(upper_outline(0.0), yb_up - 0.06, yb_up, bm=bm)
for px in (x0 + 0.15, x1 - 0.15):  # pegs from both boards back into the trunk
    for pz, yb in ((LB[2] + 0.28, yb_low), (UB[2] + 0.3, yb_up)):
        tube([Vector((px, yb - 0.02, pz)), Vector((px, surf_y(px, pz) + 0.12, pz))], [0.05, 0.05], 4, bm=bm)
finish(bm, "mushroom_sign_frame_01", "sign", [M_WOODL()], "faceted", pivot=((LB[0] + LB[1]) / 2, yb_low, LB[2]))

bm = bmesh.new()  # metal corner plates on the lower board
for cx, cz in ((x0 + 0.045, z0 + 0.045), (x1 - 0.045, z0 + 0.045), (x0 + 0.045, z1 - 0.045), (x1 - 0.045, z1 - 0.045)):
    slab(bm, cx - 0.065, cx + 0.065, cz - 0.065, cz + 0.065, yb_low - 0.1, 0.025, 0.008)
finish(bm, "mushroom_sign_plates_01", "sign", [M_METAL()], "faceted", pivot=((x0 + x1) / 2, yb_low, z0))

bm = bmesh.new()  # mushroom icon on the upper board
icx = (UB[0] + UB[1]) / 2
ify = yb_up - 0.11
prism([(icx + 0.15 * math.cos(math.pi * i / 8), 2.47 + 0.12 * math.sin(math.pi * i / 8)) for i in range(9)], ify - 0.03, ify + 0.005, bm=bm)
prism([(icx - 0.05, 2.28), (icx + 0.05, 2.28), (icx + 0.04, 2.48), (icx - 0.04, 2.48)], ify - 0.025, ify + 0.005, bm=bm)
finish(bm, "mushroom_sign_icon_01", "sign", [M_SPOT()], "faceted", pivot=(icx, ify, 2.28))

bm = bmesh.new()  # hourglass and dashes on the lower board
hx, hz, fy = -0.58, 1.94, yb_low - 0.08
prism([(hx - 0.07, hz + 0.12), (hx - 0.012, hz), (hx - 0.07, hz - 0.12), (hx + 0.07, hz - 0.12), (hx + 0.012, hz), (hx + 0.07, hz + 0.12)][::-1],
      fy - 0.025, fy + 0.005, bm=bm)
for bz in (hz + 0.12, hz - 0.15):
    prism([(hx - 0.095, bz), (hx + 0.095, bz), (hx + 0.095, bz + 0.03), (hx - 0.095, bz + 0.03)], fy - 0.03, fy + 0.005, bm=bm)
for i in range(4):
    dx = -0.36 + 0.19 * i
    prism([(dx, hz - 0.017), (dx + 0.12, hz - 0.017), (dx + 0.12, hz + 0.017), (dx, hz + 0.017)], fy - 0.02, fy + 0.005, bm=bm)
finish(bm, "mushroom_sign_icon_02", "sign", [M_GLOW()], "faceted", pivot=(hx, fy, hz))


# ---------------------------------------------------------------- tertiary: lanterns
def make_lantern(name, x):
    y = yb_low - 0.28
    z_top = LB[2] + 0.05
    bm = bmesh.new()
    tube([Vector((x, yb_low - 0.02, z_top)), Vector((x, y - 0.02, z_top))], [0.02, 0.02], 4, bm=bm, cap_tip=0.0)  # bracket
    tube([Vector((x, y, z_top + 0.02)), Vector((x, y, 1.52))], [0.018, 0.018], 4, bm=bm, cap_tip=0.0)  # hook
    T = lambda p: Vector((x + p.x, y + p.y, p.z))
    revolve([(0, 1.56), (0.05, 1.53), (0.16, 1.44), (0.14, 1.41), (0, 1.41)], 6, T, bm=bm)  # roof
    revolve([(0, 1.43), (0.11, 1.43), (0.11, 1.22), (0, 1.22)], 6, T, bm=bm, mat_idx=1)  # glass
    revolve([(0, 1.24), (0.14, 1.24), (0.12, 1.18), (0.05, 1.16), (0, 1.1)], 6, T, bm=bm)  # base + finial
    for j in range(0, 6, 2):  # cage bars on alternate corners
        a = TAU * j / 6
        cx, cy = x + 0.115 * math.cos(a), y + 0.115 * math.sin(a)
        tube([Vector((cx, cy, 1.2)), Vector((cx, cy, 1.44))], [0.014, 0.014], 4, bm=bm, cap_tip=0.0)
    return finish(bm, name, "lanterns", [M_METAL(), M_GLOW()], "faceted", pivot=(x, yb_low - 0.02, z_top))


make_lantern("mushroom_lantern_01", -0.72)
make_lantern("mushroom_lantern_02", 0.50)

# ---------------------------------------------------------------- tertiary: rocks, tiny mushrooms, leaves
ROCKS = [((-2.4, -1.05, 0.2), (0.42, 0.36, 0.34), 18), ((-1.35, -2.1, 0.1), (0.24, 0.2, 0.18), 14),
         ((1.3, -2.1, 0.15), (0.4, 0.32, 0.3), 18), ((1.66, -2.4, 0.04), (0.1, 0.09, 0.07), 10)]
for i, (c, size, n) in enumerate(ROCKS, 1):
    bm = bmesh.new()
    hull_blob(bm, Vector(c), size, n, seed=60 + i, flat_bottom=0.6)
    finish(bm, f"mushroom_rock_{i:02d}", "rocks", [M_ROCK()], "lowpoly", pivot=(c[0], c[1], 0))

TINY = [  # x, y, cap R, cap z (widest), stem r, lean
    (-1.95, -1.55, 0.18, 0.3, 0.05, -0.15),
    (-1.62, -1.75, 0.26, 0.5, 0.075, 0.08),
    (1.65, -2.05, 0.21, 0.4, 0.06, 0.12),
]
for i, (x, y, R, zc, sr, lean) in enumerate(TINY, 1):
    loc = Vector((x + lean * zc, y, zc))
    ob, M, rm, s = make_cap(f"mushroom_tiny_cap_{i:02d}", R, R * 0.72, 8, loc, (0, lean, 0), seed=70 + i, amp=0.04,
                            coll_name="tiny", lod=0)
    bm = tube([Vector((x, y, -0.03)), Vector((x + lean * zc * 0.5, y, zc * 0.5)), loc + Vector((0, 0, 0.05))],
              [sr * 1.35, sr, sr * 1.15], 8, cap_tip=0.2)
    finish(bm, f"mushroom_tiny_stem_{i:02d}", "tiny", [M_GILL()], "smooth", pivot=(x, y, 0))
    make_spot(f"mushroom_tiny_spot_{i:02d}", ob, M, loc + Vector((0.4 * R, -0.6 * R, 0.6 * R)), R * 0.32, 0.025, 8)


LEAF_OUTLINE = [(0.22, 0.4), (0.55, 0.5), (0.85, 0.32)]  # (x / L, half width / w), rounded broad leaf, blunt tip


def leaf(bm, base, yaw, pitch, roll, L, w):
    """Closed, cupped broad leaf: outline ring plus a raised top and a lower bottom centre (12 tris)."""
    R = Euler((roll, -pitch, yaw), "XYZ").to_matrix()
    half = [(x * L, y * w) for x, y in LEAF_OUTLINE]
    loc = [(0, 0)] + half + [(L, 0)] + [(x, -y) for x, y in half[::-1]]
    ring = [bm.verts.new(base + R @ Vector((x, y, -0.35 * abs(y) - 0.18 * L * (x / L) ** 2))) for x, y in loc]
    top = bm.verts.new(base + R @ Vector((0.45 * L, 0, 0.05 * L)))  # some body, but thin enough to stay a leaf, not a pyramid
    bot = bm.verts.new(base + R @ Vector((0.45 * L, 0, -0.02 * L)))
    n = len(ring)
    for j in range(n):
        k = (j + 1) % n
        bm.faces.new((top, ring[j], ring[k]))
        bm.faces.new((bot, ring[k], ring[j]))


CLUMPS = [  # ground centre (against the trunk, front half only), n leaves, leaf length, seed
    ((-2.3, -1.1, 0.0), 4, 0.8, 81),
    ((-1.85, -1.75, 0.0), 4, 0.65, 82),
    ((2.1, -1.15, 0.0), 4, 0.8, 83),
    ((1.75, -1.95, 0.0), 4, 0.65, 84),
]
for i, (c, n, L, seed) in enumerate(CLUMPS, 1):
    rnd = random.Random(seed)
    bm = bmesh.new()
    # leafy mound (concept clumps stand ~0.7 m): the clump reads as one rounded mass, the leaves as lobes off its shoulders
    hull_blob(bm, Vector(c) + Vector((0, 0, 0.2 * L)), (0.6 * L, 0.55 * L, 0.55 * L), 10, seed=seed + 100, flat_bottom=0.4)
    for k in range(n):
        yaw = k * TAU / n + rnd.uniform(-0.3, 0.3)
        base = Vector(c) + Vector((math.cos(yaw), math.sin(yaw), 0)) * L * 0.2 + Vector((0, 0, rnd.uniform(0.25, 0.45) * L))
        pitch = math.radians(rnd.uniform(-5, 20))  # leaves spill off the mound, tips just below level
        leaf(bm, base, yaw, pitch, rnd.uniform(-0.15, 0.15), L * rnd.uniform(0.9, 1.1), L * 0.9)
    finish(bm, f"mushroom_leaves_{i:02d}", "leaves", [M_LEAF()], "smooth", pivot=c)

# ---------------------------------------------------------------- UVs
bpy.context.view_layer.update()
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("BUILD_OK", OUT, len(meshes))
