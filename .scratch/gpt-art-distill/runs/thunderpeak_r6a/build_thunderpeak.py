"""Thunderpeak build: rebuilds the whole asset from an empty scene.

blender -b --factory-startup --python build_thunderpeak.py [-- blockout]
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
A = "thunderpeak"
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BLOCKOUT = "blockout" in ARGS
S, CX, GY = 0.011, 775, 930  # concept px -> metres


def P(px, py):
    return ((px - CX) * S, (GY - py) * S)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

# ---------------------------------------------------------------- materials
def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "rock": mat("rock", (0.28, 0.22, 0.62)),
    "cloud": mat("cloud", (0.9, 0.88, 0.95)),
    "glow": mat("glow", (1.0, 0.78, 0.12), 3.0),
    "rim": mat("bolt_rim", (1.0, 0.45, 0.08), 1.0),
    "tunnel": mat("tunnel_dark", (0.05, 0.025, 0.015)),
    "wood": mat("wood", (0.42, 0.22, 0.1)),
    "wood_dark": mat("wood_dark", (0.27, 0.13, 0.06)),
    "icon": mat("icon_cream", (0.95, 0.85, 0.65)),
    "metal": mat("metal", (0.2, 0.12, 0.07)),
    "lamp": mat("lantern_glow", (1.0, 0.6, 0.15), 4.0),
    "grass": mat("grass", (0.85, 0.68, 0.08)),
}

# ---------------------------------------------------------------- scene structure
root = bpy.data.objects.new(f"{A}_root", None)
bpy.context.scene.collection.objects.link(root)
COLS = {}


def col(kind):
    if kind not in COLS:
        c = bpy.data.collections.new(f"{A}_{kind}")
        bpy.context.scene.collection.children.link(c)
        COLS[kind] = c
    return COLS[kind]


SHARP = {"hard": 35, "round": 20, "smooth": None}


def cleanup(bm, dissolve=None):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    if dissolve:
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(dissolve), verts=bm.verts, edges=bm.edges)
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def box_uv(me, scale=0.3):
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            u, v = [co[i] for i in range(3) if i != ax]
            uv.data[li].uv = (u * scale, v * scale)


def finish(name, bm, kind, style, mats, pivot="base", mat_idx=None):
    """bm in world coords -> object with origin at pivot, shading by style, UVs, material, parent root."""
    cleanup(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    co = [v.co for v in me.vertices]
    lo = Vector([min(c[i] for c in co) for i in range(3)])
    hi = Vector([max(c[i] for c in co) for i in range(3)])
    p = Vector(pivot) if not isinstance(pivot, str) else Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    me.transform(Matrix.Translation(-p))
    for m in mats:
        me.materials.append(m)
    if mat_idx:
        for poly in me.polygons:
            poly.material_index = mat_idx(poly)
    me.shade_smooth()
    if SHARP[style] is not None:
        me.set_sharp_from_angle(angle=math.radians(SHARP[style]))
    box_uv(me)
    ob = bpy.data.objects.new(name, me)
    ob.location = p
    col(kind).objects.link(ob)
    ob.parent = root
    return ob


# ---------------------------------------------------------------- rock generators
def hull_bm(pts, dissolve=4):
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    r = bmesh.ops.convex_hull(bm, input=bm.verts)
    junk = list({g for g in r["geom_interior"] + r["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
    bmesh.ops.delete(bm, geom=junk, context="VERTS")
    cleanup(bm, dissolve)
    return bm


def chunk_pts(x0, x1, y0, y1, z0, z1, taper=0.32, lean=(0, 0), slope=None, yaw=0, k=0.28, extra=6, jit=0.05, seed=0, back=0.2):
    rnd = random.Random(seed)
    taper, k = max(taper, 0.3), max(k, 0.24)  # top ~65% of the base: no chunk stands as a straight-walled box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if slope is None:  # top plane falls away from the mountain's core (8-15 deg), so the chunks read as terraces
        o = Vector((cx - 0.3, cy - 1.0))
        o = o.normalized() if o.length > 1e-3 else Vector((0, -1))
        s = rnd.uniform(0.14, 0.27)
        slope = (-o.x * s + rnd.uniform(-0.04, 0.04), -o.y * s + rnd.uniform(-0.04, 0.04))
    if cy > 1.5:  # back side: slope away like terraces instead of standing as walls, never a row of matching slabs
        taper, back, k = max(taper, 0.35), 0.2, 0.2
        yaw += rnd.uniform(-20, 20)
    a, b, h = (x1 - x0) / 2, (y1 - y0) / 2, z1 - z0
    loc = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            loc.append((sx * a * rnd.uniform(0.85, 1.0), sy * b * rnd.uniform(0.85, 1.0), 0.0))  # flat base, no chamfer
            kk = k * rnd.uniform(0.6, 1.4)
            for p in ((sx * a * (1 - kk), sy * b, h), (sx * a, sy * b * (1 - kk), h), (sx * a, sy * b, h * (1 - kk * 1.3))):
                loc.append(p)
    for i in range(extra):  # bulges split each side face into 2-3 planes
        ang = 2 * math.pi * (i + rnd.uniform(0.2, 0.8)) / extra
        loc.append((math.cos(ang) * a * 1.12, math.sin(ang) * b * 1.12, h * rnd.uniform(0.3, 0.7)))
    for _ in range(2):  # a low ridge breaks the flat top into facets
        loc.append((rnd.uniform(-0.4, 0.4) * a, rnd.uniform(-0.4, 0.4) * b, h * 1.05))
    s = max(a, b, h / 2) * 2
    inward = Vector((0.3 - cx, 1.0 - cy))  # lean every chunk toward the mountain's core, never overhanging outward
    inward = inward.normalized() * back * h if inward.length > 1e-3 else Vector((0, 0))
    pts = []
    cy_, sy_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    for x, y, z in loc:
        t = z / h
        f = 1 - taper * t
        x, y = x * f + (lean[0] + inward.x) * t, y * f + (lean[1] + inward.y) * t
        if t > 0.5:
            z += slope[0] * x + slope[1] * y
        if z > 0:
            x, y, z = (c + rnd.uniform(-jit, jit) * s for c in (x, y, z))
        x, y = x * cy_ - y * sy_, x * sy_ + y * cy_
        pts.append((cx + x, cy + y, z0 + z))
    return pts


def peak_pts(base, rx, ry, apex, rings, seed, ridges=()):
    """rings: (t height fraction, radius scale, n points); ridges: (x, y) base points a crest line runs down to."""
    rnd = random.Random(seed)
    pts = [apex]
    for bx, by in ridges:  # crest lines split a face into big readable planes
        for t in (0.3, 0.55, 0.78):
            p = Vector((bx, by, base[2])).lerp(Vector(apex), t)
            ax = Vector((base[0], base[1], 0)).lerp(Vector((apex[0], apex[1], 0)), t)
            out = Vector((p.x - ax.x, p.y - ax.y, 0)).normalized()
            pts.append(tuple(p + out * (0.35 * (1 - t) + 0.12)))
    for t, sc, n in rings:
        z = apex[2] * t + (1 - t) * base[2]
        c = (base[0] + (apex[0] - base[0]) * t, base[1] + (apex[1] - base[1]) * t)
        off = rnd.uniform(0, 2 * math.pi)
        for i in range(n):
            ang = off + 2 * math.pi * i / n + rnd.uniform(-0.35, 0.35)
            r = sc * rnd.uniform(0.82, 1.1)
            pts.append((c[0] + math.cos(ang) * rx * r, c[1] + math.sin(ang) * ry * r, z + (rnd.uniform(-0.4, 0.4) if t > 0 else 0)))
    return pts


ROCKS = []


def rock(name, pts, dissolve=4):
    ROCKS.append((name, hull_bm(pts, dissolve)))


B0 = -0.15  # rock bases sit slightly below ground so the tunnel keeps a floor
# primary forms
# flank widths measured on the concept: main peak 2.8 m wide at Z 7.9, 4.4 m at Z 6.5; summits sit inside the clouds
# bases kept narrower than the outline so the tier blocks, not the cone, make the stepped lower silhouette
# a slightly bulging mid ring and a back crest break the long cone planes into 6-8 readable facets per side
rock("peak_01", peak_pts((1.4, 1.0, B0), 3.9, 3.6, (1.6, 0.7, 9.0),
                         [(0, 1, 6), (0.34, 0.84, 6), (0.6, 0.66, 5), (0.73, 0.54, 5), (0.88, 0.34, 4)], 11,
                         ridges=[(3.6, -2.4), (-1.0, -2.0), (5.2, 2.6), (1.0, 4.8)]), 3)
rock("peak_02", peak_pts((-2.7, 1.4, B0), 2.7, 2.7, (-2.2, 1.4, 7.6), [(0, 1, 6), (0.36, 0.83, 6), (0.66, 0.6, 5), (0.86, 0.34, 4)], 12,
                         ridges=[(-4.6, -0.8), (-0.6, -0.6), (-3.4, 4.2)]), 3)

# secondary: big chunks (x0,x1,y0,y1,z0,z1, kw)
CH = [
    # left staircase
    ("L1", -4.5, -2.0, -0.4, 2.6, 3.6, 5.15, dict(slope=(-0.1, 0.1), yaw=-8, seed=1, lean=(0, 0.2))),
    ("L2", -5.2, -2.5, -1.4, 1.9, 2.4, 4.25, dict(slope=(-0.1, 0.08), yaw=6, seed=2, taper=0.15, back=0.1)),
    ("L3", -5.55, -2.8, -2.2, 1.5, 1.1, 3.05, dict(slope=(-0.06, 0.1), yaw=-5, seed=3, taper=0.15, back=0.1)),
    ("L4", -5.1, -2.2, -3.2, -0.3, B0, 1.75, dict(slope=(0.05, 0.12), yaw=8, seed=4, taper=0.18, back=0.1)),
    ("L5", -6.1, -4.4, -1.4, 2.2, B0, 3.2, dict(taper=0.15, back=0.1, seed=5)),
    # centre
    ("C1", -3.4, -1.25, -2.9, 0.4, B0, 4.2, dict(taper=0.2, slope=(0.08, 0.1), seed=7, yaw=-4, lean=(0.1, 0.5))),
    ("C2", -2.9, 2.6, -1.4, 1.6, 4.0, 5.8, dict(slope=(0.2, 0.05), taper=0.12, seed=8, yaw=-6, k=0.18, lean=(0, 0.3))),
    ("C3", -3.0, -1.2, -1.6, 0.8, 3.9, 5.3, dict(slope=(-0.05, 0.1), seed=9, yaw=12)),
    ("C4", -1.9, 1.4, -2.7, 1.0, B0, 4.9, dict(taper=0.12, seed=10, yaw=3, lean=(0, 0.4))),
    # right
    ("R1", 1.1, 4.3, -1.2, 2.0, 3.8, 5.75, dict(slope=(-0.25, 0.1), seed=13, yaw=8, lean=(0, 0.3))),
    ("R2", 0.6, 5.1, -2.6, 1.0, B0, 3.85, dict(slope=(-0.05, 0.08), seed=14, yaw=-5, taper=0.15, back=0.1)),
    ("R3", 1.45, 3.1, -3.5, -1.6, B0, 1.65, dict(seed=15, yaw=10, taper=0.25)),
    ("R4", 3.0, 5.6, -3.0, -0.3, B0, 2.0, dict(seed=16, yaw=-8, taper=0.18, back=0.1)),
    ("R5", 4.3, 5.7, -1.2, 1.6, B0, 3.1, dict(taper=0.15, back=0.1, seed=17)),
    ("R6", 3.3, 4.6, -0.6, 2.4, 3.5, 5.3, dict(seed=18, yaw=6, slope=(-0.15, 0), taper=0.15, back=0.1)),
    # back: low wide base ring, a mid ring stepping in, then shoulders; neighbours overlap so no slots show
    ("BK1", -6.0, -2.9, 1.6, 4.6, B0, 2.2, dict(seed=6)),
    ("BK2", -3.9, -0.6, 2.8, 5.4, B0, 1.8, dict(seed=22)),
    ("BK3", -1.3, 2.2, 3.4, 5.8, B0, 2.0, dict(seed=30)),
    ("BK4", 1.5, 4.7, 2.8, 5.4, B0, 2.4, dict(seed=31)),
    ("BK5", 3.6, 6.0, 1.2, 4.4, B0, 2.0, dict(seed=19)),
    ("BM1", -4.9, -1.7, 1.4, 3.8, 1.6, 3.8, dict(seed=23)),
    ("BM2", -2.5, 0.7, 2.0, 4.4, 1.4, 3.4, dict(seed=27)),
    ("BM3", 0.1, 3.3, 2.2, 4.6, 1.6, 3.9, dict(seed=42)),
    ("BM4", 2.7, 5.1, 1.0, 4.2, 1.8, 3.6, dict(seed=43)),
    ("S1", -4.3, -1.9, 1.1, 4.0, 3.2, 5.4, dict(seed=20, yaw=12)),
    ("S2", 2.3, 4.2, 0.7, 2.7, 4.4, 6.3, dict(seed=21, yaw=-12)),
    ("S5", 0.2, 3.2, 1.8, 4.0, 3.2, 5.6, dict(seed=24, yaw=8)),
    ("L7", -4.4, -2.3, 1.2, 4.2, 4.0, 5.6, dict(seed=28, yaw=-10)),
    ("R8", 2.5, 3.9, -0.4, 2.0, 5.2, 6.9, dict(taper=0.4, seed=29, yaw=14)),
    # mid-scale ledge stones and base boulders
    ("M1", -4.4, -3.0, -2.7, -1.4, 1.3, 2.5, dict(taper=0.3, seed=32, yaw=10)),
    ("M2", 2.3, 3.7, -2.1, -0.9, 3.3, 4.4, dict(taper=0.3, seed=33, yaw=-8)),
    ("M3", -5.2, -3.8, 4.2, 5.4, B0, 1.2, dict(taper=0.3, seed=34, yaw=20)),
    ("M4", 0.3, 2.1, 4.9, 6.0, B0, 1.1, dict(taper=0.3, seed=35, yaw=-6)),
    ("M5", -5.9, -4.5, -2.6, -1.2, B0, 1.1, dict(taper=0.3, seed=36, yaw=-12)),
    ("M6", 4.5, 5.9, -2.4, -1.0, B0, 1.0, dict(taper=0.3, seed=37, yaw=14)),
    ("M7", -4.1, -2.8, -1.0, 0.3, 3.9, 4.6, dict(taper=0.3, seed=38, yaw=6)),
    ("M8", 4.4, 5.6, 4.0, 5.2, B0, 1.2, dict(taper=0.3, seed=39, yaw=-10)),
    # small boulders (mid scale)
    ("B1", -2.7, -1.6, -3.5, -2.3, B0, 0.95, dict(taper=0.25, seed=25, yaw=15, k=0.3)),
    ("B2", 2.6, 3.9, -3.5, -2.3, B0, 0.8, dict(taper=0.25, seed=26, yaw=-12, k=0.3)),
]
for i, (nm, x0, x1, y0, y1, z0, z1, kw) in enumerate(CH):
    rock(f"rock_{i + 1:02d}", chunk_pts(x0, x1, y0, y1, z0, z1, **kw))
    print("chunk", nm, "->", f"rock_{i + 1:02d}")


# ---------------------------------------------------------------- tunnel cut
def prism_bm(poly, y0, y1, bm=None):
    """Closed prism from a 2D (x,z) polygon (CCW seen from -Y), spanning y0..y1."""
    bm = bm or bmesh.new()
    f = [bm.verts.new((x, y0, z)) for x, z in poly]
    b = [bm.verts.new((x, y1, z)) for x, z in poly]
    bm.faces.new(f[::-1])
    bm.faces.new(b)
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[i], f[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def arch_poly(xc, w_bot, w_spring, z_spring, z_top, z_bot, n=8):
    pts = [(xc - w_bot / 2, z_bot), (xc + w_bot / 2, z_bot), (xc + w_spring / 2, z_spring)]
    for i in range(1, n):
        a = math.pi * i / n
        pts.append((xc + math.cos(a) * w_spring / 2, z_spring + math.sin(a) * (z_top - z_spring)))
    pts.append((xc - w_spring / 2, z_spring))
    return pts


def bool_cleanup(bm):
    """Weld, drop slivers, then delete the zero-volume fins welding leaves (face pairs on the same verts)."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1), verts=bm.verts, edges=bm.edges)  # re-fan coplanar cut faces cleanly
    for _ in range(2):
        ng = [f for f in bm.faces if len(f.verts) > 4]
        if ng:
            bmesh.ops.triangulate(bm, faces=ng, quad_method="BEAUTY", ngon_method="BEAUTY")
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    seen = {}
    for f in bm.faces:
        seen.setdefault(frozenset(f.verts), []).append(f)
    fins = [f for fs in seen.values() if len(fs) > 1 for f in fs]
    if fins:
        bmesh.ops.delete(bm, geom=fins, context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context="VERTS")
    # crumbs: thin shells a cut leaves between the tunnel wall and the bolt groove; walked over shared edges,
    # so a crumb pinned to the main shell by a single vertex still counts as its own piece
    seen, crumbs = set(), []
    for f0 in bm.faces:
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
        size = [max(c[i] for c in co) - min(c[i] for c in co) for i in range(3)]
        if min(size) < 0.3 and max(size) < 3.5:
            crumbs += isl
    if crumbs:
        bmesh.ops.delete(bm, geom=crumbs, context="FACES_ONLY")
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def world_bvh(ob):
    mw = ob.matrix_world
    return BVHTree.FromPolygons([mw @ v.co for v in ob.data.vertices], [list(p.vertices) for p in ob.data.polygons])


def cut_rocks(label, cut_bm, material):
    """MANIFOLD difference of a closed cutter from every rock it touches; cut faces take `material`."""
    me = bpy.data.meshes.new(label + "_cutter")
    cut_bm.to_mesh(me)
    cut_bm.free()
    me.materials.append(material)
    cutter = bpy.data.objects.new(label + "_cutter", me)
    bpy.context.scene.collection.objects.link(cutter)
    bpy.context.view_layer.update()
    cbvh = world_bvh(cutter)
    for ob in list(rock_objs):
        if not world_bvh(ob).overlap(cbvh):
            continue  # surfaces never cross: nothing to cut
        nv, nf = len(ob.data.vertices), len(ob.data.polygons)
        md = ob.modifiers.new(label, "BOOLEAN")
        md.operation, md.solver, md.object = "DIFFERENCE", "MANIFOLD", cutter
        md.material_mode = "TRANSFER"
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        ob.modifiers.remove(md)
        assert len(new.vertices) > 0, f"{label} swallowed {ob.name}"
        assert (len(new.vertices), len(new.polygons)) != (nv, nf), f"{label}: boolean did nothing on {ob.name}"
        bm = bmesh.new()
        bm.from_mesh(new)
        bool_cleanup(bm)
        old = ob.data
        mats = list(new.materials)
        bm.to_mesh(old)
        bm.free()
        bpy.data.meshes.remove(new)
        old.materials.clear()
        for m in mats:
            old.materials.append(m)
        old.shade_smooth()
        old.set_sharp_from_angle(angle=math.radians(35))
        old.uv_layers.remove(old.uv_layers[0])
        box_uv(old)
        print(label, "cut", ob.name, nv, "->", len(old.vertices))
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(me)
    bpy.context.view_layer.update()


rock_objs = []
for nm, bm in ROCKS:
    rock_objs.append(finish(f"{A}_{nm}", bm, "rock", "hard", [M["rock"]]))
bpy.context.view_layer.update()

def loft_bm(loops):
    """closed solid through (poly, y) sections; polys are (x,z) loops of equal length"""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for x, z in poly] for poly, y in loops]
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    for f, b in zip(rings, rings[1:]):
        for i in range(len(f)):
            j = (i + 1) % len(f)
            bm.faces.new((f[i], f[j], b[j], b[i]))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


TUN_X, MOUTH_Y, FLOOR = -0.12, -1.9, B0 + 0.03  # floor nearly flush with the base: no step at the mouth
mouth = arch_poly(TUN_X, 2.15, 2.0, 1.95, 3.0, FLOOR, 10)


def bore(s, dx, dz):  # narrower, bending right and dipping with depth: reads as a passage, not a lit niche
    return [(TUN_X + dx + (x - TUN_X) * s, FLOOR + dz + (z - FLOOR) * s) for x, z in mouth]


cut_rocks("tunnel", loft_bm([(mouth, MOUTH_Y - 0.2), (bore(0.86, 0.45, -0.5), 0.4), (bore(0.66, 1.3, -1.2), 2.2)]), M["tunnel"])
# in front of the mouth the cut goes through the base: no floor slab sticking out
cut_rocks("tunnel_mouth", prism_bm(arch_poly(TUN_X, 2.15, 2.0, 1.95, 3.0, B0 - 0.1, 10), -6.0, MOUTH_Y), M["tunnel"])


def rock_bvh():
    verts, polys = [], []
    for o in rock_objs:
        mw, off = o.matrix_world, len(verts)
        verts += [mw @ v.co for v in o.data.vertices]
        polys += [[off + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


BVH = rock_bvh()


def hit_front(x, z):
    loc, nrm, _, _ = BVH.ray_cast(Vector((x, -30, z)), Vector((0, 1, 0)))
    return loc, nrm


# ---------------------------------------------------------------- clouds
def bool_apply(ob, other, op):
    md = ob.modifiers.new("b", "BOOLEAN")
    md.operation, md.solver, md.object = op, "MANIFOLD", other
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    ob.modifiers.remove(md)
    assert len(new.vertices) != len(ob.data.vertices), f"{op} did nothing on {ob.name}"
    old, ob.data = ob.data, new
    bpy.data.meshes.remove(old)


def drop(ob):
    me = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)


def temp_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def cloud(name, puffs, box, seed, tris=440):
    """puffs: (x, y, z, r) in unit space. One watertight union of low-poly puffs (80-tri spheres, jittered),
    flat underside cut off, fitted to the measured box."""
    rnd = random.Random(seed)
    objs = []
    for i, (x, y, z, r) in enumerate(puffs):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r * 1.12)  # oversized puffs overlap deeply and fuse into one mass
        for v in bm.verts:
            v.co += Vector([rnd.uniform(-0.05, 0.05) * r for _ in range(3)])  # planes vary in size
        bm.transform(Matrix.Translation((x, y, z)) @ Matrix.Diagonal((1.0, 1.1, 0.9)).to_4x4())
        objs.append(temp_obj(f"{name}_puff{i}", bm))
    base = objs[0]
    for o in objs[1:]:
        bool_apply(base, o, "UNION")
        drop(o)
    zs = [v.co.z for v in base.data.vertices]
    zcut = min(zs) + 0.22 * (max(zs) - min(zs))  # flat underside
    floor = temp_obj(f"{name}_floor", hull_bm([(x, y, z) for x in (-50, 50) for y in (-50, 50) for z in (zcut - 50, zcut)], 0))
    bool_apply(base, floor, "DIFFERENCE")
    drop(floor)
    n = sum(len(p.vertices) - 2 for p in base.data.polygons)
    if n > tris:  # gentle collapse on the clean union keeps the planes even
        base.modifiers.new("dec", "DECIMATE").ratio = tris / n
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(base.evaluated_get(dg), depsgraph=dg)
        base.modifiers.clear()
        old, base.data = base.data, new
        bpy.data.meshes.remove(old)
    bm = bmesh.new()
    bm.from_mesh(base.data)
    drop(base)
    bool_cleanup(bm)
    # soften the V-creases where puffs meet so the lobes merge instead of reading as separate balls
    crease = {v for e in bm.edges if len(e.link_faces) == 2 and not e.is_convex for v in e.verts if v.co.z > zcut + 1e-3}
    for _ in range(5):
        bmesh.ops.smooth_vert(bm, verts=list(crease), factor=0.6, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    co = [v.co for v in bm.verts]
    lo = Vector([min(c[i] for c in co) for i in range(3)])
    hi = Vector([max(c[i] for c in co) for i in range(3)])
    s = (box[1] - box[0]) / (hi.x - lo.x)  # uniform scale to the measured width; height follows the puffs
    off = Vector(((box[0] + box[1]) / 2, (box[2] + box[3]) / 2, box[4])) - Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)) * s
    for v in bm.verts:
        v.co = v.co * s + off
    print(name, "height", round((hi.z - lo.z) * s, 2), "target", box[5] - box[4], "tris", sum(len(f.verts) - 2 for f in bm.faces))
    return finish(name, bm, "cloud", "round", [M["cloud"]])


# unit-space puffs (x, y, z, r): a row of top puffs with front/back fillers
cloud(f"{A}_cloud_01", [(-1.8, 0, 0, 0.8), (-0.9, 0.1, 0.45, 1.0), (0.2, -0.1, 0.85, 1.2), (1.3, 0.1, 0.45, 1.0), (2.15, 0, -0.05, 0.75),
                        (-0.4, -0.55, -0.1, 0.9), (0.8, -0.55, -0.05, 0.9), (0.3, 0.65, 0.0, 0.95)],
      (-1.0, 3.75, -0.9, 2.2, 7.85, 10.0), 1, 340)
cloud(f"{A}_cloud_02", [(-2.0, 0, -0.15, 0.55), (-1.25, 0, 0, 0.7), (-0.35, 0.1, 0.3, 0.9), (0.65, -0.1, 0.2, 0.85), (1.45, 0, -0.05, 0.65),
                        (0.1, -0.5, -0.05, 0.75)],
      (-4.6, -1.0, -0.3, 2.3, 6.6, 8.1), 2, 280)
cloud(f"{A}_cloud_03", [(-0.75, 0, 0, 0.6), (0, 0, 0.25, 0.8), (0.75, 0, 0.05, 0.6)],
      (2.1, 4.6, -0.6, 1.0, 6.5, 7.4), 3, 200)

def merge(dst, src, mi=0):
    vm = {v: dst.verts.new(v.co) for v in src.verts}
    for f in src.faces:
        dst.faces.new([vm[v] for v in f.verts]).material_index = mi
    src.free()
    return dst


def box_pts(x0, x1, y0, y1, z0, z1, ch=0.0):
    if not ch:
        return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    pts = []
    for x, sx in ((x0, 1), (x1, -1)):
        for y, sy in ((y0, 1), (y1, -1)):
            for z, sz in ((z0, 1), (z1, -1)):
                pts += [(x + sx * ch, y, z), (x, y + sy * ch, z), (x, y, z + sz * ch)]
    return pts


def ring_pts(cx, cy, z0, z1, r0, r1=None, n=6, rot=0.0):
    r1 = r0 if r1 is None else r1
    pts = []
    for z, r in ((z0, r0), (z1, r1)):
        if r < 1e-4:
            pts.append((cx, cy, z))
            continue
        pts += [(cx + math.cos(rot + 2 * math.pi * i / n) * r, cy + math.sin(rot + 2 * math.pi * i / n) * r, z) for i in range(n)]
    return pts


def ycyl_pts(cx, cz, y0, y1, r, n=6):
    """cylinder along Y (rivets, pegs)"""
    return [(cx + math.cos(2 * math.pi * i / n) * r, y, cz + math.sin(2 * math.pi * i / n) * r) for y in (y0, y1) for i in range(n)]


def strip_bm(name, rows, top_h, top_s, bot_h, bot_s):
    """Closed strip following the rock front. rows: [L, M, R] (x,z) cross-sections.
    Top layer sits top_h along the surface normal at width top_s; bottom layer bot_h below the surface at width bot_s."""
    bm = bmesh.new()
    T, Bt = [], []

    def proj(x, z, mx, mz):
        for t in (1.0, 0.85, 0.7, 0.55):  # a widened edge past the rock outline slides back toward the centreline
            loc, n = hit_front(mx + (x - mx) * t, mz + (z - mz) * t)
            if loc is not None:
                return loc, (n - Vector((0, n.y + 1, 0)) * 0.5).normalized()  # bias toward the viewer so steep facets keep the strip visible
        raise AssertionError(f"{name}: no rock under ({x:.2f},{z:.2f})")

    def widen(row, s):
        (lx, lz), (mx, mz), (rx, rz) = row
        return [(mx + (lx - mx) * s, mz + (lz - mz) * s), (mx, mz), (mx + (rx - mx) * s, mz + (rz - mz) * s)]

    tops = top_h if isinstance(top_h, tuple) else (top_h,) * 3
    for row in rows:
        tr, br = [], []
        mx, mz = row[1]
        for (x, z), (bx, bz), th in zip(widen(row, top_s), widen(row, bot_s), tops):
            loc, n = proj(x, z, mx, mz)
            tr.append(bm.verts.new(loc + n * th))
            loc, n = proj(bx, bz, mx, mz)
            br.append(bm.verts.new(loc - n * bot_h))
        T.append(tr)
        Bt.append(br)
    m, k = len(rows[0]), len(rows)
    for i in range(k - 1):
        for j in range(m - 1):
            bm.faces.new((T[i][j], T[i][j + 1], T[i + 1][j + 1], T[i + 1][j]))
            bm.faces.new((Bt[i][j], Bt[i + 1][j], Bt[i + 1][j + 1], Bt[i][j + 1]))
        bm.faces.new((T[i][0], T[i + 1][0], Bt[i + 1][0], Bt[i][0]))
        bm.faces.new((T[i][m - 1], Bt[i][m - 1], Bt[i + 1][m - 1], T[i + 1][m - 1]))
    for i in (0, k - 1):
        for j in range(m - 1):
            bm.faces.new((T[i][j], Bt[i][j], Bt[i][j + 1], T[i][j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def lerp_rows(sections, step=0.3):
    """sections: [(L(x,z), R(x,z))]; returns rows [L, mid, R] resampled every ~step metres."""
    rows = []
    for (l0, r0), (l1, r1) in zip(sections, sections[1:]):
        c0 = ((l0[0] + r0[0]) / 2, (l0[1] + r0[1]) / 2)
        c1 = ((l1[0] + r1[0]) / 2, (l1[1] + r1[1]) / 2)
        n = max(2, math.ceil(math.dist(c0, c1) / step))
        for s in range(n):
            t = s / n
            l = (l0[0] + (l1[0] - l0[0]) * t, l0[1] + (l1[1] - l0[1]) * t)
            r = (r0[0] + (r1[0] - r0[0]) * t, r0[1] + (r1[1] - r0[1]) * t)
            rows.append([l, ((l[0] + r[0]) / 2, (l[1] + r[1]) / 2), r])
    l, r = sections[-1]
    rows.append([l, ((l[0] + r[0]) / 2, (l[1] + r[1]) / 2), r])
    return rows


def polyline_sections(pts, ws):
    """centreline (x,z) points -> mitred (L, R) sections, width ws[i] at point i"""
    out = []
    for i, p in enumerate(pts):
        a = Vector((pts[1][0] - p[0], pts[1][1] - p[1])) if i == 0 else Vector((p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]))
        b = Vector((pts[i + 1][0] - p[0], pts[i + 1][1] - p[1])) if i < len(pts) - 1 else a
        a.normalize()
        b.normalize()
        t = (a + b).normalized()
        nrm = Vector((-t.y, t.x))
        off = ws[i] / 2 / max(0.5, nrm.dot(Vector((-a.y, a.x))))
        out.append(((p[0] - nrm.x * off, p[1] - nrm.y * off), (p[0] + nrm.x * off, p[1] + nrm.y * off)))
    return out


if not BLOCKOUT:
    # ---- lightning bolt: measured outline, 3 bands + 2 steps, summit (under the cloud) to behind the sign
    # carved channel (bevelled orange walls) with a glowing core set inside it, like the concept
    # edges traced row by row on the concept's glow mask (scratch notes): upper band, step, curved middle band, spur
    BOLT = [((872, 188), (921, 188)), ((800, 283), (893, 250)), ((868, 298), (962, 265)), ((829, 360), (899, 360)),
            ((655, 462), (784, 456)), ((905, 548), (918, 540))]
    strokes = [lerp_rows([(P(*l), P(*r)) for l, r in BOLT])]
    # ---- glowing brackets framing the tunnel (the bolt continues below the sign), centrelines + widths from the mask
    for line, ws in (([(656, 652), (601, 738), (645, 900)], (0.5, 0.55, 0.3)), ([(863, 652), (922, 735), (878, 900)], (0.48, 0.55, 0.3))):
        strokes.append(lerp_rows(polyline_sections([P(*q) for q in line], ws), 0.35))
    # recessed channel: flat core floor inset 0.1 below the surface, framed by the darker 45-degree walls
    cores = [strip_bm(f"bolt_{i}", rows, -0.1, 0.95, 0.5, 1.0) for i, rows in enumerate(strokes)]
    groove = bmesh.new()
    for i, rows in enumerate(strokes):
        # floor 0.22 deep at the traced width, ~1.8x at the surface: 45-degree walls that catch a light/shadow edge
        merge(groove, strip_bm(f"groove_{i}", rows, 0.3, 1.95, 0.22, 1.0))
    cut_rocks("bolt", groove, M["rim"])
    for i, bm in enumerate(cores):
        finish(f"{A}_bolt_{i + 1:02d}", bm, "bolt", "hard", [M["glow"]])

    # ---- sign: local frame (y=0 = back plane), tilted to the rock face it hangs on
    SX = -0.17
    # stand in front of the most forward rock across the sign's width (the flanking blocks), not inside them
    yb = min(hit_front(SX + dx, 3.3)[0].y for dx in (-1.3, -0.6, 0.0, 0.6, 1.2))
    yt = min(hit_front(SX + dx, 4.6)[0].y for dx in (-1.1, -0.5, 0.0, 0.5, 1.0))
    tilt = -min(math.atan2(yt - yb, 1.5), math.radians(8))  # follow the face's lean, but a sign hangs nearly upright
    ZP = 3.0
    TM = Matrix.Translation((0, yb - 0.02, ZP)) @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Translation((0, 0, -ZP))

    def gable(x0, x1, z0, ze, zr):
        return [(x0, z0), (x1, z0), (x1, ze), ((x0 + x1) / 2, zr), (x0, ze)]

    sb = bmesh.new()
    def bar(p0, p1, w, y0, y1):
        d = Vector((p1[0] - p0[0], p1[1] - p0[1])).normalized()
        n = Vector((-d.y, d.x)) * w / 2
        return hull_bm([(p[0] + s * n.x, y, p[1] + s * n.y) for p in (p0, p1) for s in (-1, 1) for y in (y0, y1)], 1)

    # boards, with frame bars standing 10 cm proud of them
    merge(sb, hull_bm(box_pts(-1.5, 1.16, -0.24, 0.0, 3.08, 3.96, 0.03), 1), 1)  # plank board
    for z0_ in (3.06, 3.84):
        merge(sb, hull_bm(box_pts(-1.5, 1.16, -0.34, -0.18, z0_, z0_ + 0.14, 0.03), 1), 0)  # plank rails
    for px_ in (-1.58, 1.24):
        merge(sb, hull_bm(box_pts(px_ - 0.12, px_ + 0.12, -0.44, 0.7, 2.98, 4.08, 0.05), 1), 0)  # end posts, run back into the rock
    x0_, x1_, xm_ = -1.35, 1.02, (-1.35 + 1.02) / 2
    merge(sb, prism_bm(gable(x0_, x1_, 3.9, 4.55, 4.92), -0.2, 0.0), 1)  # gable board
    for p0, p1 in (((x0_ - 0.04, 4.52), (xm_, 4.94)), ((xm_, 4.94), (x1_ + 0.04, 4.52)), ((x0_, 3.92), (x0_, 4.6)), ((x1_, 3.92), (x1_, 4.6))):
        merge(sb, bar(p0, p1, 0.13, -0.3, -0.14), 0)  # gable frame bars
    for cx_, cz_ in ((-1.4, 3.13), (1.06, 3.13), (-1.4, 3.91), (1.06, 3.91), (x0_, 4.48), (x1_, 4.48), (xm_, 4.86)):
        merge(sb, hull_bm(ycyl_pts(cx_, cz_, -0.4, -0.3, 0.06), 1), 2)  # rivets
    sb.transform(TM)
    sign = finish(f"{A}_sign_01", sb, "sign", "hard", [M["wood_dark"], M["wood"], M["metal"]])

    ib = bmesh.new()
    cap = [(SX + math.cos(a) * 0.29, 4.27 + math.sin(a) * 0.27) for a in [math.pi * i / 8 for i in range(9)]]
    merge(ib, prism_bm(cap, -0.32, -0.16))
    merge(ib, prism_bm([(SX - 0.07, 4.0), (SX + 0.07, 4.0), (SX + 0.09, 4.29), (SX - 0.09, 4.29)], -0.3, -0.16))
    ib.transform(TM)
    finish(f"{A}_signicon_01", ib, "sign", "hard", [M["icon"]])
    gb = bmesh.new()
    hx, hz = -0.98, 3.52
    merge(gb, prism_bm([(hx - 0.15, hz - 0.2), (hx + 0.15, hz - 0.2), (hx + 0.03, hz), (hx + 0.15, hz + 0.2), (hx - 0.15, hz + 0.2), (hx - 0.03, hz)], -0.34, -0.2))
    for dx in (-0.62, -0.28, 0.06, 0.4):
        merge(gb, hull_bm(box_pts(dx, dx + 0.2, -0.32, -0.2, 3.49, 3.56), 1))
    gb.transform(TM)
    finish(f"{A}_signicon_02", gb, "sign", "hard", [M["glow"]])

    # ---- lanterns, hanging under the plank
    for i, lx in enumerate((-0.99, 0.6)):
        hp = TM @ Vector((lx, -0.17, 3.06))
        x, y, z = hp
        lb = bmesh.new()
        merge(lb, hull_bm(box_pts(x - 0.025, x + 0.025, y - 0.025, y + 0.025, z - 0.2, z + 0.03), 1), 0)  # hanger
        merge(lb, hull_bm(ring_pts(x, y, z - 0.33, z - 0.15, 0.25, 0.0, rot=0.3), 1), 0)  # roof
        merge(lb, hull_bm(ring_pts(x, y, z - 0.38, z - 0.32, 0.2, rot=0.3), 1), 0)  # top plate
        merge(lb, hull_bm(ring_pts(x, y, z - 0.8, z - 0.37, 0.155, rot=0.3), 1), 1)  # glass
        merge(lb, hull_bm(ring_pts(x, y, z - 0.86, z - 0.79, 0.2, rot=0.3), 1), 0)  # base plate
        merge(lb, hull_bm(ring_pts(x, y, z - 0.98, z - 0.86, 0.0, 0.12, rot=0.3), 1), 0)  # finial
        for k in range(0, 6, 2):
            a = 0.3 + 2 * math.pi * k / 6
            px_, py_ = x + math.cos(a) * 0.165, y + math.sin(a) * 0.165
            merge(lb, hull_bm(box_pts(px_ - 0.02, px_ + 0.02, py_ - 0.02, py_ + 0.02, z - 0.8, z - 0.37), 1), 0)  # frame bars
        finish(f"{A}_lantern_{i + 1:02d}", lb, "lantern", "hard", [M["metal"], M["lamp"]], pivot=hp)

    # ---- grass tufts on ledges and at the foot
    def ground_point(x, z):
        f = hit_front(x, max(z - 0.15, 0.05))[0]
        if z < 0.4:
            return Vector((x, f.y - 0.25, 0.0))
        loc = BVH.ray_cast(Vector((x, f.y + 0.3, z + 0.9)), Vector((0, 0, -1)))[0]
        return loc if loc is not None and abs(loc.z - z) < 0.9 else Vector((x, f.y, z))

    def blade(bm, base, yaw, lean, L, w, rnd):
        out = Vector((math.sin(yaw), -math.cos(yaw), 0))
        side = Vector((math.cos(yaw), math.sin(yaw), 0))
        th = lean
        p = base - Vector((0, 0, 0.06))
        secs = []
        for s in range(3):
            ww = w * (1 - 0.3 * s)
            up = Vector((0, 0, 1)) * math.cos(th) + out * math.sin(th)
            nrm = up.cross(side).normalized()
            secs.append([bm.verts.new(p - side * ww / 2), bm.verts.new(p + side * ww / 2), bm.verts.new(p + nrm * 0.12)])
            p = p + up * (L / 3 + (0.06 if s == 0 else 0))
            th += 0.18 + rnd.uniform(0, 0.1)
        tip = bm.verts.new(p)
        bm.faces.new(secs[0][::-1])
        for a, b in zip(secs, secs[1:]):
            for j in range(3):
                bm.faces.new((a[j], a[(j + 1) % 3], b[(j + 1) % 3], b[j]))
        for j in range(3):
            bm.faces.new((secs[-1][j], secs[-1][(j + 1) % 3], tip))

    GRASS = [(640, 395), (415, 470), (420, 655), (505, 905), (960, 910), (1040, 560), (1160, 745)]
    for i, (gx, gy) in enumerate(GRASS):
        x, z = P(gx, gy)
        base = ground_point(x, z)
        rnd = random.Random(100 + i)
        gb = bmesh.new()
        for k in range(5):
            yaw = math.radians(-70 + 35 * k + rnd.uniform(-10, 10))
            off = Vector((rnd.uniform(-0.06, 0.06), rnd.uniform(-0.06, 0.06), 0))
            blade(gb, base + off, yaw, math.radians(8 + abs(k - 2) * 12), rnd.uniform(0.75, 1.0), 0.42, rnd)
        bmesh.ops.recalc_face_normals(gb, faces=gb.faces)
        finish(f"{A}_grass_{i + 1:02d}", gb, "grass", "round", [M["grass"]], pivot=base)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
print("SAVED", len(bpy.data.objects))
