"""Thunderpeak build: rebuilds the whole asset from an empty scene.

Run: blender -b --factory-startup --python build_thunderpeak.py
Concept measurements live in concept_notes.md (X = (px-766)/89, Z = (915-py)/89, front = -Y).
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = "D:/VNG/team_art/.scratch/gpt-art-distill/runs/thunderpeak_r3"
A = "thunderpeak"
rad = math.radians


def px(x, y):
    return (x - 766) / 89, (915 - y) / 89


# ---------------------------------------------------------------- scene, materials, collections
bpy.ops.wm.read_factory_settings(use_empty=True)
root = bpy.data.objects.new(f"{A}_root", None)
bpy.context.scene.collection.objects.link(root)


def material(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.85
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "rock": material("rock", (0.30, 0.24, 0.62)),
    "dark": material("tunnel_dark", (0.03, 0.015, 0.01)),
    "cloud": material("cloud", (0.90, 0.88, 0.97)),
    "glow": material("glow", (1.0, 0.72, 0.08), 4.0),
    "wood": material("wood", (0.33, 0.16, 0.06)),
    "metal": material("metal", (0.10, 0.08, 0.08)),
    "cream": material("cream", (0.95, 0.86, 0.66)),
    "grass": material("grass", (0.80, 0.64, 0.08)),
}

COLL = {}
for k in ("peaks", "rocks", "clouds", "bolt", "sign", "lanterns", "grass"):
    c = bpy.data.collections.new(f"{A}_{k}")
    bpy.context.scene.collection.children.link(c)
    COLL[k] = c

STYLE = {}  # object -> "faceted" | "soft"


def clean(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng, ngon_method="EAR_CLIP")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def new_obj(name, bm, coll, mats, style, origin=None):
    if origin is None:  # base centre
        lo = [min(v.co[i] for v in bm.verts) for i in range(3)]
        hi = [max(v.co[i] for v in bm.verts) for i in range(3)]
        origin = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
    origin = Vector(origin)
    bm.transform(Matrix.Translation(-origin))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(M[m])
    ob = bpy.data.objects.new(name, me)
    COLL[coll].objects.link(ob)
    ob.location = origin
    ob.parent = root
    STYLE[ob] = style
    return ob


def hull(points, dissolve_deg=4.0):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    if dissolve_deg:
        bmesh.ops.dissolve_limit(bm, angle_limit=rad(dissolve_deg), verts=bm.verts[:], edges=bm.edges[:])
    clean(bm)
    return bm


# ---------------------------------------------------------------- primary: peaks
def peak_points(rings, tip, rng, n=9):
    pts = []
    for z, x0, x1, y0, y1 in rings:
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        ph = rng.random() * math.tau
        for i in range(n):
            a = ph + math.tau * i / n + rng.uniform(-0.2, 0.2)
            r = rng.uniform(0.86, 1.0)
            pts.append((cx + rx * math.cos(a) * r, cy + ry * math.sin(a) * r, z + (rng.uniform(-0.3, 0.3) if z > 0 else 0)))
    tx, ty, tz = tip
    pts += [tip, (tx - 0.35, ty + 0.15, tz - 0.45), (tx + 0.3, ty + 0.3, tz - 0.5)]
    return pts


rng = random.Random(11)
rocks = []
peak_main = new_obj(f"{A}_peak_01", hull(peak_points([
    (0.0, -3.6, 5.4, -2.3, 4.6),
    (1.9, -3.1, 5.2, -2.1, 4.2),
    (3.5, -2.6, 4.9, -1.9, 3.8),
    (4.9, -1.9, 4.2, -1.4, 3.1),
    (6.0, -1.3, 3.6, -0.9, 2.4),
    (7.5, 0.4, 2.7, -0.2, 1.4),
], (1.55, 0.5, 8.75), rng, n=10)), "peaks", ["rock", "dark"], "faceted")
peak_left = new_obj(f"{A}_peak_02", hull(peak_points([
    (0.0, -5.6, -0.2, -1.3, 4.3),
    (2.0, -5.45, -0.4, -1.1, 4.0),
    (3.5, -5.2, -0.6, -0.8, 3.6),
    (5.8, -3.9, -1.0, 0.2, 2.8),
], (-2.45, 1.4, 7.25), rng, n=9)), "peaks", ["rock", "dark"], "faceted")
rocks += [peak_main, peak_left]


# ---------------------------------------------------------------- secondary: rock chunks
MCENTRE = Vector((0.3, 1.2))  # chunks lean and slope up toward the mountain's core


def chunk_points(x0, x1, z0, z1, y0, y1, rng, taper=0.85, cap=0.72, slope=0.45, inward=1.0, tilt=(0.0, 0.0), sq=3.0, jit=0.12):
    cx, cy, rx, ry, h = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, z1 - z0
    d = MCENTRE - Vector((cx, cy))
    d = d.normalized() if d.length > 0.3 else Vector((0, 1))
    rmin = min(rx, ry)
    # (z, ring scale, inward shift as a share of rmin): wide base, chamfer band, small tilted top
    rings = [(z0, 1.0, 0.0), (z0 + 0.48 * h, (1 + taper) / 2 + 0.03, 0.08), (z0 + 0.8 * h, taper, 0.18), (z1, taper * cap, 0.3)]
    pts = []
    for k, (z, s, t) in enumerate(rings):
        n = rng.randint(7, 8)
        ph = rng.random() * math.tau
        for i in range(n):
            a = ph + math.tau * i / n + rng.uniform(-0.22, 0.22)
            c, si = math.cos(a), math.sin(a)
            e = (abs(c) ** sq + abs(si) ** sq) ** (-1 / sq)
            x = cx + d.x * t * rmin * inward + rx * s * c * e * rng.uniform(1 - jit, 1)
            y = cy + d.y * t * rmin * inward + ry * s * si * e * rng.uniform(1 - jit, 1)
            dz = rng.uniform(-0.07, 0.07) * h if k else 0.0
            if k >= 2:  # top rises toward the core, never above z1
                u = ((x - cx) * d.x / rx + (y - cy) * d.y / ry)
                dz += slope * h * 0.25 * (max(-1.0, min(1.0, u)) - 1) + tilt[0] * (x - cx) / rx + tilt[1] * (y - cy) / ry
            pts.append((x, y, min(z + dz, z1) if z0 > 0 or k else z))
    return pts


def chunk(name_list, x0, x1, z0, z1, y0, y1, seed, **kw):
    r = random.Random(seed)
    ob = new_obj(f"{A}_rock_{len(name_list) + 1:02d}", hull(chunk_points(x0, x1, z0, z1, y0, y1, r, **kw)),
                 "rocks", ["rock", "dark"], "faceted")
    name_list.append(ob)
    return ob


chunks = []


def cpx(x0, x1, ytop, ybot):
    """concept px box -> metres (x0, x1, z0, z1)"""
    return (x0 - 766) / 89, (x1 - 766) / 89, (915 - ybot) / 89, (915 - ytop) / 89


# front chunks, measured on the concept (x0, x1, ytop, ybot in px)
def front(box, y0, y1, seed, z0=None, **kw):
    x0, x1, zb, zt = cpx(*box)
    return chunk(chunks, x0, x1, zb if z0 is None else z0, zt, y0, y1, seed, **kw)


# portal block round the tunnel: a lower plane for the jambs, a leaning upper plane that carries the sign,
# chamfered corners so it reads as cut rock, not a box
portal = new_obj(f"{A}_rock_01", hull([
    (-2.0, -3.25, 0.0), (1.9, -3.25, 0.0), (-2.15, -3.1, 2.9), (2.05, -3.1, 2.9),       # lower front plane
    (-1.95, -2.866, 4.85), (1.85, -2.872, 4.8),                                       # upper front plane
    (-2.5, -2.6, 0.0), (-2.6, -2.5, 2.6), (-2.35, -2.4, 4.4),                         # left corner chamfer
    (2.45, -2.55, 0.0), (2.5, -2.6, 2.4), (2.25, -2.35, 4.3),                         # right corner chamfer
    (-1.6, -2.3, 5.1), (1.5, -2.25, 5.0),                                             # top chamfer
    (-2.8, -1.2, 1.8), (2.75, -1.0, 2.0),                                             # side breaks
    (-2.6, 0.3, 0.0), (2.5, 0.4, 0.0), (-2.2, 0.1, 4.5), (2.0, 0.2, 4.4),              # back
]), "rocks", ["rock", "dark"], "faceted")
chunks.append(portal)
EDGE = dict(taper=0.93, cap=0.8, inward=0.4)  # outline chunks: keep the measured width up to the chamfer
front((228, 500, 600, 915), -2.6, 1.8, 3, tilt=(-0.3, 0.0), **EDGE)   # left mid, down to the ground at the far left
front((330, 575, 770, 915), -3.3, -0.1, 2)                            # left lower big
front((265, 630, 440, 680), -2.1, 1.4, 4, z0=1.8, tilt=(-0.35, 0.0), **EDGE)  # left upper, under the left peak
front((470, 655, 600, 915), -3.2, 0.2, 5)                             # left of tunnel
front((520, 1000, 355, 545), -2.5, 1.2, 7, z0=3.4, tilt=(0.25, 0.0))  # wide ledge the bolt crosses
front((895, 1200, 590, 915), -3.1, 0.3, 9, taper=0.82)                # centre-right big
front((1050, 1307, 640, 915), -2.6, 1.8, 12, tilt=(0.2, 0.0), **EDGE)  # right lower, out to the far right
front((900, 1065, 790, 915), -3.5, -1.5, 13)                          # right lower front
front((950, 1170, 365, 640), -1.8, 1.4, 14, z0=2.2, tilt=(-0.45, 0.0))  # right upper block, steps down to the right
front((530, 640, 815, 915), -3.7, -2.4, 6)                            # pebble by the jamb
chunk(chunks, -2.4, 0.8, 3.4, 6.0, 1.4, 4.2, 15)                      # back of the saddle between the peaks
chunk(chunks, 2.8, 5.6, 1.8, 4.3, 0.6, 3.8, 16, tilt=(-0.3, 0.0))     # right flank step under the shoulder
chunk(chunks, -4.7, -3.3, 1.2, 2.3, -2.7, -1.3, 17)                   # ledge rock on the left lower block
chunk(chunks, 3.9, 5.2, 2.5, 3.6, -2.2, -0.9, 18)                     # ledge rock on the right
chunk(chunks, -0.7, 0.8, 2.5, 3.5, 3.5, 4.8, 19)                      # ledge rock on the back

# back and sides: broad low chunks round the base, a second tier lying on the back slopes
rng = random.Random(23)
for ang in (10, 38, 66, 94, 122, 150, 178):
    a = rad(ang + rng.uniform(-5, 5))
    rx, ry = rng.uniform(1.8, 2.4), rng.uniform(1.6, 2.0)
    cx, cy = 0.2 + 4.6 * math.cos(a), 1.3 + 3.2 * math.sin(a)
    cx = max(-5.9 + rx, min(5.9 - rx, cx))
    chunk(chunks, cx - rx, cx + rx, 0.0, rng.uniform(1.9, 2.9), cy - ry, cy + ry, 200 + ang,
          tilt=(rng.uniform(-0.25, 0.25), 0.0))
for ang in (40, 90, 140):
    a = rad(ang + rng.uniform(-6, 6))
    rx, ry = rng.uniform(1.7, 2.1), rng.uniform(1.5, 1.8)
    cx, cy = 0.0 + 3.0 * math.cos(a), 1.4 + 2.4 * math.sin(a)
    z0 = rng.uniform(1.8, 2.4)
    chunk(chunks, cx - rx, cx + rx, z0, z0 + rng.uniform(2.0, 2.6), cy - ry, cy + ry, 300 + ang, slope=0.7)
# mid-size rocks (0.1-0.25 L) round the base, skipping the tunnel front
for ang in (200, 222, 318, 340, 5, 40, 70, 100, 130, 160, 185):
    a = rad(ang + rng.uniform(-6, 6))
    rx, ry = rng.uniform(0.65, 1.1), rng.uniform(0.6, 0.9)
    cx, cy = 0.2 + 5.5 * math.cos(a), 1.0 + 4.4 * math.sin(a)
    cx = max(-5.9 + rx, min(5.9 - rx, cx))
    chunk(chunks, cx - rx, cx + rx, 0.0, rng.uniform(0.8, 1.4), cy - ry, cy + ry, 400 + ang, taper=0.7)
rocks += chunks

# ---------------------------------------------------------------- tunnel: cut into the rock
bpy.context.view_layer.update()
OPEN = [(-1.12, 0.05), (-1.59, 2.08), (-1.06, 2.95), (0.90, 2.95), (1.43, 2.08), (1.0, 0.05)]
Y_FRONT, Y_BACK = -6.0, -0.6
ocx = sum(p[0] for p in OPEN) / len(OPEN)
cbm = bmesh.new()
fv = [cbm.verts.new((x, Y_FRONT, z)) for x, z in OPEN]
bv = [cbm.verts.new((ocx + (x - ocx) * 0.8, Y_BACK, 0.05 + (z - 0.05) * 0.85)) for x, z in OPEN]
cbm.faces.new(fv)
cbm.faces.new(bv[::-1])
for i in range(len(OPEN)):
    j = (i + 1) % len(OPEN)
    cbm.faces.new((fv[i], fv[j], bv[j], bv[i]))
clean(cbm)
for f in cbm.faces:
    f.material_index = 1  # -> slot 1 (tunnel_dark) on the rock
cme = bpy.data.meshes.new("cutter")
cbm.to_mesh(cme)
cbm.free()
cutter = bpy.data.objects.new("cutter", cme)
bpy.context.scene.collection.objects.link(cutter)


def world_bvh(objs):
    verts, polys = [], []
    for o in objs:
        mw, off = o.matrix_world, len(verts)
        verts += [mw @ v.co for v in o.data.vertices]
        polys += [[off + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


bpy.context.view_layer.update()
cut_bvh = world_bvh([cutter])
cut_names = []
for ob in rocks:
    if not world_bvh([ob]).overlap(cut_bvh):
        continue
    n0 = len(ob.data.vertices)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cutter
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    bm = bmesh.new()
    bm.from_object(ob, dg)
    ob.modifiers.remove(mod)
    clean(bm)
    assert len(bm.verts) != n0, f"boolean did nothing on {ob.name}"
    bm.to_mesh(ob.data)
    bm.free()
    cut_names.append(ob.name)
bpy.data.objects.remove(cutter)
bpy.data.meshes.remove(cme)
print("TUNNEL CUT", cut_names)

bpy.context.view_layer.update()
ROCK_BVH = world_bvh(rocks)


def hit_front(x, z, bvh=ROCK_BVH):
    loc, nrm, _, _ = bvh.ray_cast(Vector((x, -40, z)), Vector((0, 1, 0)))
    assert loc is not None, f"front ray missed at {x:.2f},{z:.2f}"
    return loc, (nrm if nrm.y < 0 else -nrm)


# ---------------------------------------------------------------- tertiary: bolt strokes projected onto the rock
def stroke(name, path, width, bvh=ROCK_BVH, step=0.4, out=0.12, inn=0.2, corner_gap=0.45):
    P = [Vector(p) for p in path]
    samples = []
    for i, p in enumerate(P):
        if i == 0 or i == len(P) - 1:
            t = (P[1] - P[0]) if i == 0 else (P[-1] - P[-2])
            t.normalize()
            off = Vector((-t.y, t.x))
        else:
            t1, t2 = (P[i] - P[i - 1]).normalized(), (P[i + 1] - P[i]).normalized()
            n1, n2 = Vector((-t1.y, t1.x)), Vector((-t2.y, t2.x))
            m = (n1 + n2).normalized() if (n1 + n2).length > 1e-6 else n1
            off = m / max(m.dot(n1), 0.35)  # mitred corner, clamped
        samples.append((p, off))
        if i < len(P) - 1:
            seg = P[i + 1] - P[i]
            k = max(1, math.ceil(seg.length / step))
            n = Vector((-seg.y, seg.x)).normalized()
            for j in range(1, k):
                d = seg.length * j / k
                if corner_gap <= d <= seg.length - corner_gap:
                    samples.append((p + seg * (j / k), n))
    bm = bmesh.new()
    rings = []
    for p, off in samples:
        sides = []
        for s in (1, -1):
            q = p + off * (width / 2) * s
            loc, nrm = hit_front(q.x, q.y, bvh)
            sides.append((loc + nrm * out, loc + Vector((0, inn, 0))))
        rings.append([bm.verts.new(sides[0][0]), bm.verts.new(sides[1][0]), bm.verts.new(sides[1][1]), bm.verts.new(sides[0][1])])
    for a, b in zip(rings, rings[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    clean(bm)
    first = samples[0][0]
    return new_obj(name, bm, "bolt", ["glow"], "faceted", origin=hit_front(first.x, first.y, bvh)[0])


BOLT = [px(911, 150), px(838, 252), px(937, 268), px(700, 455), px(830, 492), px(880, 545), (1.15, 3.55)]
BOLT[0] = (BOLT[0][0], 8.5)  # emerges from under the summit cloud
stroke(f"{A}_bolt_01", BOLT, 0.36)
JAMB_BVH = world_bvh([portal, peak_main])
stroke(f"{A}_bolt_02", [(-1.28, 2.92), (-1.81, 2.08), (-1.36, 0.12)], 0.32, JAMB_BVH, step=0.45)
stroke(f"{A}_bolt_03", [(1.12, 2.92), (1.65, 2.08), (1.22, 0.12)], 0.32, JAMB_BVH, step=0.45)


# ---------------------------------------------------------------- sign, emblems, lanterns
def prism(bm, poly, y0, y1, mat=0):
    f = [bm.verts.new((x, y0, z)) for x, z in poly]
    b = [bm.verts.new((x, y1, z)) for x, z in poly]
    faces = [bm.faces.new(f[::-1]), bm.faces.new(b)]
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        faces.append(bm.faces.new((f[i], f[j], b[j], b[i])))
    for fc in faces:
        fc.material_index = mat


def box(bm, x0, x1, y0, y1, z0, z1, mat=0):
    prism(bm, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1, mat)


# the sign leans with the rock face: fit y = a + b (z - Z0) to the face, build flat, then shear
Z0 = 3.9
pts = [(z, hit_front(x, z, world_bvh([portal]))[0].y) for x in (-1.3, 0.0, 1.2) for z in (3.25, 3.9, 4.5)]
zm, ym = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
lean_b = sum((z - zm) * (y - ym) for z, y in pts) / sum((z - zm) ** 2 for z, _ in pts)
lean_a = ym - lean_b * (zm - Z0)
res = [y - lean_a - lean_b * (z - Z0) for z, y in pts]
SB = lean_a + max(res) + 0.06  # back of the sign, sunk into the rock face
SF = lean_a + min(res) - 0.14  # sign front
SHEAR = Matrix(((1, 0, 0, 0), (0, 1, lean_b, -lean_b * Z0), (0, 0, 1, 0), (0, 0, 0, 1)))
print("SIGN lean", round(lean_b, 3), "residual", round(max(res) - min(res), 3))


def lean_y(y, z):
    return y + lean_b * (z - Z0)


bm = bmesh.new()
prism(bm, [(-1.30, 3.84), (1.12, 3.84), (1.16, 4.62), (-0.06, 4.84), (-1.33, 4.60)], SF + 0.04, SB)  # gabled top panel
box(bm, -1.46, 1.30, SF, SB, 3.18, 3.88)  # lower plank, wider, proud of the panel
bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.035, segments=1, affect="EDGES", profile=0.5)  # cut-wood chamfer
for x, z in [(x, z) for x in (-1.40, 1.24) for z in (3.26, 3.80)] + [(-0.1, 3.26), (-0.1, 3.80)]:
    box(bm, x - 0.07, x + 0.07, SF - 0.05, SF + 0.02, z - 0.07, z + 0.07, 1)  # plank rivets
for x, z in ((-1.15, 3.98), (0.95, 3.98), (-1.15, 4.5), (0.97, 4.52)):
    box(bm, x - 0.05, x + 0.05, SF - 0.02, SF + 0.06, z - 0.05, z + 0.05, 1)  # panel rivets
for x in (-1.36, 1.19):
    box(bm, x - 0.09, x + 0.09, SF - 0.03, SF + 0.06, 4.42, 4.68, 1)  # top corner brackets
PANEL = [(-1.30, 3.84), (1.12, 3.84), (1.16, 4.62), (-0.06, 4.84), (-1.33, 4.60)]
for k, p in enumerate(PANEL):  # raised frame bars round the top panel
    q = PANEL[(k + 1) % len(PANEL)]
    t = Vector((q[0] - p[0], q[1] - p[1])).normalized()
    nrm = Vector((-t.y, t.x)) * 0.06
    bar = hull([(p[0] + s * nrm.x, y, p[1] + s * nrm.y) for s in (-1, 1) for y in (SF + 0.01, SF + 0.08)]
               + [(q[0] + s * nrm.x, y, q[1] + s * nrm.y) for s in (-1, 1) for y in (SF + 0.01, SF + 0.08)], 0)
    for f in bar.faces:
        f.material_index = 0
    tmp = bpy.data.meshes.new("tmp")
    bar.to_mesh(tmp)
    bar.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)
clean(bm)
bm.transform(SHEAR)
new_obj(f"{A}_sign_01", bm, "sign", ["wood", "metal"], "faceted", origin=(-0.08, lean_y(SB, 3.18), 3.18))

bm = bmesh.new()  # mushroom emblem: rounded cap + stem
cap = [(-0.07 + 0.30 * math.cos(a), 4.30 + 0.22 * math.sin(a)) for a in (math.pi * i / 8 for i in range(9))]
prism(bm, cap, SF - 0.02, SF + 0.08)
box(bm, -0.16, 0.02, SF - 0.015, SF + 0.07, 3.98, 4.33)
clean(bm)
bm.transform(SHEAR)
new_obj(f"{A}_emblem_01", bm, "sign", ["cream"], "faceted", origin=(-0.07, lean_y(SF + 0.04, 3.98), 3.98))

bm = bmesh.new()  # hourglass + dashed bar on the plank
hx, hz = -1.05, 3.53
prism(bm, [(hx - 0.13, hz - 0.22), (hx + 0.13, hz - 0.22), (hx + 0.03, hz), (hx + 0.13, hz + 0.22), (hx - 0.13, hz + 0.22), (hx - 0.03, hz)],
      SF - 0.06, SF + 0.04)
for i in range(4):
    x = -0.62 + i * 0.42
    box(bm, x, x + 0.26, SF - 0.05, SF + 0.04, hz - 0.035, hz + 0.035)
clean(bm)
bm.transform(SHEAR)
new_obj(f"{A}_emblem_02", bm, "sign", ["glow"], "faceted", origin=(hx, lean_y(SF, hz), hz))


def ring_prism(bm, cx, cy, r, z0, z1, mat, n=8, top_r=None):
    """n-sided vertical prism (optionally tapered), closed."""
    top_r = r if top_r is None else top_r
    bot = [bm.verts.new((cx + r * math.cos(math.tau * (k + 0.5) / n), cy + r * math.sin(math.tau * (k + 0.5) / n), z0)) for k in range(n)]
    top = [bm.verts.new((cx + top_r * math.cos(math.tau * (k + 0.5) / n), cy + top_r * math.sin(math.tau * (k + 0.5) / n), z1)) for k in range(n)]
    faces = [bm.faces.new(bot[::-1]), bm.faces.new(top)]
    faces += [bm.faces.new((bot[k], bot[(k + 1) % n], top[(k + 1) % n], top[k])) for k in range(n)]
    for f in faces:
        f.material_index = mat


for i, lx in enumerate((-0.93, 0.72)):
    ly = lean_y(SF, 3.2) - 0.24
    bm = bmesh.new()
    box(bm, lx - 0.025, lx + 0.025, ly - 0.025, ly + 0.025, 2.95, 3.26, 1)  # hanger
    box(bm, lx - 0.025, lx + 0.025, ly - 0.02, lean_y(SF, 3.23) + 0.06, 3.2, 3.26, 1)  # arm into the plank
    ring_prism(bm, lx, ly, 0.05, 2.93, 3.0, 1)                               # top knob
    ring_prism(bm, lx, ly, 0.24, 2.76, 2.95, 1, top_r=0.07)                  # roof
    ring_prism(bm, lx, ly, 0.16, 2.2, 2.79, 0)                               # glass
    for k in range(4):
        a = math.tau * k / 4 + math.pi / 4
        box(bm, lx + 0.17 * math.cos(a) - 0.03, lx + 0.17 * math.cos(a) + 0.03,
            ly + 0.17 * math.sin(a) - 0.03, ly + 0.17 * math.sin(a) + 0.03, 2.18, 2.8, 1)  # posts
    ring_prism(bm, lx, ly, 0.22, 2.08, 2.21, 1, top_r=0.2)                   # base
    clean(bm)
    new_obj(f"{A}_lantern_{i + 1:02d}", bm, "lanterns", ["glow", "metal"], "faceted", origin=(lx, lean_y(SF, 3.23), 3.23))


# ---------------------------------------------------------------- grass tufts (single-sided cards)
def tuft(name, base, rng):
    bm = bmesh.new()
    nb = 12
    for b in range(nb):
        yaw = math.tau * b / nb + rng.uniform(-0.3, 0.3)
        d = Vector((math.cos(yaw), math.sin(yaw), 0))
        side = Vector((-d.y, d.x, 0))
        h, lean, w = rng.uniform(0.55, 0.9), rng.uniform(0.3, 0.5), rng.uniform(0.08, 0.12)
        root_p = Vector(base) + d * 0.05
        rows = []
        for j in range(4):
            t = j / 4
            c = root_p + d * (lean * t * t * h) + Vector((0, 0, h * t))
            ww = w * (1 - t)
            rows.append((bm.verts.new(c - side * ww), bm.verts.new(c + side * ww)))
        tip = bm.verts.new(root_p + d * (lean * h) + Vector((0, 0, h)))
        for a, bb in zip(rows, rows[1:]):
            bm.faces.new((a[0], a[1], bb[1], bb[0]))
        bm.faces.new((rows[-1][0], rows[-1][1], tip))
    clean(bm)
    return new_obj(name, bm, "grass", ["grass"], "soft", origin=base)


rng = random.Random(5)
for i, (gx, gy) in enumerate([(632, 380), (415, 440), (420, 620), (500, 890), (1040, 545), (1160, 720), (960, 890)]):
    x, z = px(gx, gy)
    loc, _ = hit_front(x, max(z - 0.3, 0.1))  # the face just under the tuft
    base = Vector((x, loc.y - 0.1, 0.0))  # ground tufts stand in front of the face
    down = ROCK_BVH.ray_cast(Vector((x, loc.y + 0.3, z + 3.0)), Vector((0, 0, -1)))
    if z > 0.5 and down[0] is not None:
        base = down[0] - Vector((0, 0, 0.04))  # ledge tufts sit on the ledge top
    tuft(f"{A}_grass_{i + 1:02d}", base, rng)


# ---------------------------------------------------------------- clouds: merged lobes, flat underside
def cloud(name, lobes, zb, voxel, tris, ysc=0.85):
    bm = bmesh.new()
    for x, y, z, r in lobes:
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r,
                                   matrix=Matrix.Translation((x, y, z)) @ Matrix.Diagonal((1, ysc, 1, 1)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    COLL["clouds"].objects.link(ob)
    rm = ob.modifiers.new("remesh", "REMESH")
    rm.mode, rm.voxel_size = "VOXEL", voxel
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    bm = bmesh.new()
    bm.from_object(ob, dg)
    ob.modifiers.remove(rm)
    for _ in range(9):  # blend the creases between lobes into one puffy surface
        bmesh.ops.smooth_vert(bm, verts=bm.verts[:], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zb), plane_no=(0, 0, 1), clear_inner=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    bm.to_mesh(me)
    bm.free()
    dc = ob.modifiers.new("decimate", "DECIMATE")
    dc.ratio = tris / sum(len(p.vertices) - 2 for p in me.polygons)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    bm = bmesh.new()
    bm.from_object(ob, dg)
    ob.modifiers.remove(dc)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    clean(bm)
    return new_obj(name, bm, "clouds", ["cloud"], "soft")


cloud(f"{A}_cloud_01", [(1.5, 0.5, 9.15, 0.9), (0.2, 0.4, 8.75, 0.65), (-0.45, 0.5, 8.45, 0.45), (2.8, 0.5, 8.9, 0.66),
                       (3.4, 0.4, 8.5, 0.55), (2.6, 0.2, 8.4, 0.45), (2.2, -0.2, 8.65, 0.65), (1.0, 1.1, 8.8, 0.7),
                       (1.4, -0.25, 8.5, 0.6), (1.7, -0.75, 8.4, 0.5), (1.9, 1.6, 8.45, 0.55), (0.6, 1.4, 8.45, 0.5)],
      8.0, 0.07, 600)
cloud(f"{A}_cloud_02", [(-2.55, 1.4, 7.55, 0.6), (-1.6, 1.3, 7.25, 0.55), (-3.3, 1.4, 7.2, 0.52), (-1.15, 1.2, 6.95, 0.35),
                       (-3.7, 1.3, 6.95, 0.42), (-2.3, 1.9, 7.35, 0.55), (-2.4, 0.8, 7.1, 0.5)],
      6.55, 0.06, 480)
cloud(f"{A}_cloud_03", [(2.75, 0.3, 6.88, 0.42), (3.35, 0.3, 6.95, 0.48), (3.9, 0.35, 6.8, 0.36), (2.4, 0.4, 6.75, 0.28)],
      6.5, 0.05, 300)

# ---------------------------------------------------------------- shading, UVs, save
for ob, style in STYLE.items():
    ob.data.shade_smooth()
    if style == "faceted":
        ob.data.set_sharp_from_angle(angle=rad(35))

meshes = [o for o in STYLE]
for o in bpy.context.view_layer.objects:
    o.select_set(o in STYLE)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=rad(66), island_margin=0.01)
bpy.ops.object.mode_set(mode="OBJECT")

tris = sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons)
print("OBJECTS", len(meshes), "TRIS", tris)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
