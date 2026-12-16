"""Mushroom house: full rebuild from an empty scene.
Run: blender -b --factory-startup --python build_mushroom.py
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = "D:/VNG/team_art/.scratch/gpt-art-distill/runs/mushroom_r4a"
TAU = 2 * math.pi
rng = random.Random(11)
rad = math.radians

for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
for me in list(bpy.data.meshes):
    bpy.data.meshes.remove(me)

scene = bpy.context.scene
root = bpy.data.objects.new("mushroom_root", None)
scene.collection.objects.link(root)
COLL = {}


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new("mushroom_" + name)
        scene.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


# ---------------------------------------------------------------- materials
MATS = {}


def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new("mushroom_" + name)
    m.diffuse_color = (*rgb, 1)
    if m.node_tree is None:
        m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m


mat("cap", (0.72, 0.09, 0.05))
mat("spot", (0.93, 0.86, 0.68))
mat("gill", (0.90, 0.72, 0.45))
mat("trunk", (0.86, 0.68, 0.42))
mat("tunnel_frame", (0.85, 0.45, 0.12), 0.6)
mat("tunnel_dark", (0.07, 0.035, 0.015))
mat("wood_dark", (0.20, 0.10, 0.05))
mat("wood_light", (0.45, 0.25, 0.11))
mat("metal", (0.12, 0.10, 0.09))
mat("glow", (1.0, 0.62, 0.15), 4.0)
mat("icon", (0.93, 0.86, 0.68))
mat("icon_glow", (1.0, 0.78, 0.2), 2.0)
mat("leaf", (0.42, 0.55, 0.16))
mat("rock", (0.70, 0.67, 0.60))


# ---------------------------------------------------------------- mesh helpers
def add_rings(bm, rings, closed=False, mat_of_band=None):
    """Connect rings of points (a 1-point ring is a pole). Returns the new faces."""
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    faces = []
    pairs = list(zip(range(len(vr) - 1), range(1, len(vr))))
    if closed:
        pairs.append((len(vr) - 1, 0))
    for band, (ia, ib) in enumerate(pairs):
        a, b = vr[ia], vr[ib]
        new = []
        if len(a) == 1:
            n = len(b)
            new = [bm.faces.new((a[0], b[(j + 1) % n], b[j])) for j in range(n)]
        elif len(b) == 1:
            n = len(a)
            new = [bm.faces.new((a[j], a[(j + 1) % n], b[0])) for j in range(n)]
        else:
            n = len(a)
            new = [bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j])) for j in range(n)]
        if mat_of_band:
            for f in new:
                f.material_index = mat_of_band(band)
        faces += new
    return faces


def jitter(rings, amt, keep=()):
    for i, ring in enumerate(rings):
        if len(ring) == 1 or i in keep:
            continue
        for p in ring:
            p += Vector((rng.uniform(-amt, amt), rng.uniform(-amt, amt), rng.uniform(-amt, amt)))


def add_box(bm, corners_fn, mi=0):
    """corners_fn(i,j,k) -> Vector for i,j,k in {0,1}."""
    v = {(i, j, k): bm.verts.new(corners_fn(i, j, k)) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
    quads = [((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
             ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)), ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),
             ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))]
    for q in quads:
        f = bm.faces.new([v[c] for c in q])
        f.material_index = mi


def add_prism(bm, outline, w0, w1, xf, mi=0):
    """Extrude a 2D outline (u,v) from w0 to w1; xf(u,v,w) -> world. Caps are triangle fans."""
    cu = sum(p[0] for p in outline) / len(outline)
    cv = sum(p[1] for p in outline) / len(outline)
    rings = [[xf(cu, cv, w0)], [xf(u, v, w0) for u, v in outline], [xf(u, v, w1) for u, v in outline], [xf(cu, cv, w1)]]
    for f in add_rings(bm, rings):
        f.material_index = mi


def finish(name, bm, mats, group, origin, style):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for v in bm.verts:
        v.co -= origin
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(MATS[m])
    ob = bpy.data.objects.new(name, me)
    ob.location = origin
    coll(group).objects.link(ob)
    ob.parent = root
    shade(me, style)
    return ob


def shade(me, style):
    me.shade_smooth()
    if style == "hard":
        me.set_sharp_from_angle(angle=rad(35))
    elif style == "lowpoly":
        me.set_sharp_from_angle(angle=rad(20))


def world_bvh(ob):
    bpy.context.view_layer.update()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


# ---------------------------------------------------------------- caps and gills
def interp(table, x):
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if (x0 - x) * (x1 - x) <= 0:
            t = 0 if x1 == x0 else (x - x0) / (x1 - x0)
            return y0 + (y1 - y0) * t
    return table[0][1] if abs(x - table[0][0]) < abs(x - table[-1][0]) else table[-1][1]


class CapFrame:
    """Shared local frame of a cap and its gills: elliptic, wobbly plan, sheared peak, tilted."""

    def __init__(self, centre, R, ry, height, shear, tilt_y, tilt_x, wob_seed, droop=(), shoulder=0.0):
        self.c, self.R, self.ry, self.h, self.shear = Vector(centre), R, ry, height, shear
        self.shoulder = shoulder  # +x side swells around mid height (the painted dome peaks right of centre)
        self.droop = droop  # (metres, azimuth deg, width rad): rim waves, fading toward the apex
        self.rot = Matrix.Rotation(rad(tilt_x), 3, "X") @ Matrix.Rotation(rad(tilt_y), 3, "Y")
        r = random.Random(wob_seed)
        self.wob = [(r.uniform(0.015, 0.04) / k, k, r.uniform(0, TAU)) for k in (2, 3, 5)]

    def __call__(self, th, rf, zf):
        m = 1 + sum(a * math.sin(k * th + p) for a, k, p in self.wob)
        m += self.shoulder * math.cos(th) * math.exp(-((zf - 0.55) / 0.25) ** 2)
        z = zf * self.h
        w = min(1.0, max(0.0, (rf - 0.45) / 0.55)) ** 2
        for amp, az, width in self.droop:
            d = (th - rad(az) + math.pi) % TAU - math.pi
            z += w * amp * math.exp(-(d / width) ** 2)
        v = Vector((rf * self.R * m * math.cos(th) + self.shear * z, rf * self.R * self.ry * m * math.sin(th), z))
        return self.rot @ v + self.c


# profile (radius fraction, height fraction); the underside is the tail after the rim lip.
# The underside drops below the rim toward the stem, so the gills hang as a visible cone under the rim (as painted).
CAP_PROFILE = [(0, 1.0), (0.17, 0.96), (0.34, 0.86), (0.52, 0.73), (0.68, 0.6), (0.83, 0.46), (0.94, 0.33),
               (0.99, 0.22), (1.0, 0.12), (0.985, 0.04), (0.94, 0.0), (0.885, 0.035)]
UNDER = [(0.885, 0.04), (0.62, -0.06), (0.36, -0.17), (0.0, -0.2)]


def build_cap(name, fr, segs, jit, prof=CAP_PROFILE):
    red_bands = len(prof) - 1
    prof = prof + UNDER[1:]
    rings = [[fr(0, 0, zf)] if rf == 0 else [fr(TAU * j / segs, rf, zf) for j in range(segs)] for rf, zf in prof]
    jitter(rings, jit)
    bm = bmesh.new()
    add_rings(bm, rings, mat_of_band=lambda b: 0 if b < red_bands else 1)
    return finish(name, bm, ["cap", "gill"], "caps", fr(0, 0, UNDER[-1][1]), "lowpoly")


def build_gills(name, fr, ridges, rows, depth):
    """Closed corrugated ring under the cap: bottom = fins, top = hidden inside the cap."""
    segs = ridges * 4
    shape = [1.0, 0.8, 0.0, 0.8]
    var = [rng.uniform(0.8, 1.15) for _ in range(ridges)]
    rings = []
    for rf, d in zip(rows, depth):
        u = interp(UNDER, rf) - 0.05 * fr.R / 3.55 / fr.h
        rings.append([fr(TAU * j / segs, rf, u - d * shape[j % 4] * var[j // 4] / fr.h) for j in range(segs)])
    for rf in (rows[-1], rows[0]):  # top surface, hidden inside the cap
        u = interp(UNDER, rf) + 0.15 * fr.R / 3.55 / fr.h
        rings.append([fr(TAU * j / segs, rf, u) for j in range(segs)])
    bm = bmesh.new()
    add_rings(bm, rings, closed=True)
    return finish(name, bm, ["gill"], "gills", fr(0, 0, UNDER[-1][1]), "smooth")


# ---------------------------------------------------------------- spots
def build_spot(name, bvh, origin, direction, a, b, H, segs, spin=0.0):
    hit = bvh.ray_cast(origin, direction)
    assert hit[0] is not None, name
    c, n = hit[0], hit[1]
    t1 = n.cross(Vector((0, 0, 1)))
    t1 = t1.normalized() if t1.length > 1e-4 else Vector((1, 0, 0))
    t2 = n.cross(t1)
    t1, t2 = t1 * math.cos(spin) + t2 * math.sin(spin), t2 * math.cos(spin) - t1 * math.sin(spin)

    def onsurf(p):
        h = bvh.ray_cast(p + n * 3, -n)
        return h[0] if h[0] is not None else p

    prof = [(0.45, 0.93), (0.78, 0.72), (0.94, 0.42), (1.0, 0.1)]
    rings = [[c + n * H]]
    for rho, f in prof:
        ring = []
        for j in range(segs):
            ph = TAU * j / segs
            p = c + (t1 * (a * rho * math.cos(ph)) + t2 * (b * rho * math.sin(ph)))
            ring.append(onsurf(p) + n * (H * f))
        rings.append(ring)
    rings.append([onsurf(c + t1 * (a * math.cos(TAU * j / segs)) + t2 * (b * math.sin(TAU * j / segs))) - n * 0.05
                  for j in range(segs)])
    rings.append([c - n * 0.05])
    bm = bmesh.new()
    add_rings(bm, rings)
    return finish(name, bm, ["spot"], "spots", c, "smooth")


# ---------------------------------------------------------------- tubes
def bez(p, t):
    return (p[0] * (1 - t) ** 3 + p[1] * 3 * t * (1 - t) ** 2 + p[2] * 3 * t * t * (1 - t) + p[3] * t ** 3)


def tube_rings(pts, radii, segs, wob=0.06):
    pts = [Vector(p) for p in pts]
    n = len(radii)
    rings = []
    ph = rng.uniform(0, TAU)
    for i, r in enumerate(radii):
        t = i / (n - 1)
        c = bez(pts, t)
        tan = (bez(pts, min(t + 0.01, 1)) - bez(pts, max(t - 0.01, 0))).normalized()
        x = tan.cross(Vector((0, 1, 0))).normalized()
        y = tan.cross(x)
        rings.append([c + (x * math.cos(a) + y * math.sin(a)) * r * (1 + wob * math.sin(3 * a + ph + t * 2))
                      for a in (TAU * j / segs for j in range(segs))])
    rings.insert(0, [bez(pts, 0) - (bez(pts, 0.02) - bez(pts, 0)).normalized() * 0.02])
    rings.append([bez(pts, 1) + (bez(pts, 1) - bez(pts, 0.98)).normalized() * 0.02])
    return rings


# ================================================================= MAIN CAP + GILLS
main_fr = CapFrame((-0.05, 0.05, 3.6), 3.6, 0.88, 2.42, 0.08, -2, 0, 3, droop=((-0.35, 190, 0.6),), shoulder=0.15)
cap_main = build_cap("mushroom_cap_01", main_fr, 20, 0.045)
build_gills("mushroom_gills_01", main_fr, 16, [0.27, 0.48, 0.68, 0.84], [0.05, 0.26, 0.28, 0.12])

# ================================================================= TRUNK
TR = [(0.0, 2.4), (0.12, 2.42), (0.5, 2.35), (1.0, 2.1), (1.5, 1.88), (2.0, 1.5), (2.5, 1.2), (2.9, 1.12),
      (3.3, 1.12), (3.6, 1.25), (3.9, 1.2), (4.2, 0.8)]
TC = Vector((-0.04, 0.05, 0))
TRY = 0.82


def trunk_pt(th, z, R):
    thp = th + 0.12 * math.sin(2 * th) + 0.1 * z
    amp = 0.035 + 0.035 * max(0.0, 1 - abs(z - 0.4) / 1.6)  # root ribs strongest just above the ground
    r = R * (1 + amp * math.cos(8 * thp) + 0.03 * math.sin(th + 1))
    return TC + Vector((r * math.cos(th), r * TRY * math.sin(th), z))


segs_t = 40
rings = [[TC.copy()]] + [[trunk_pt(TAU * j / segs_t, z, R) for j in range(segs_t)] for z, R in TR] + [[TC + Vector((0, 0, 4.3))]]
jitter(rings, 0.015, keep=(1,))
bm = bmesh.new()
add_rings(bm, rings)
trunk = finish("mushroom_trunk_01", bm, ["trunk", "tunnel_frame", "tunnel_dark"], "trunk", TC.copy(), "smooth")

# tunnel cutter: arch rings leaning back with the trunk front (y = y0 + LEAN * z)
LEAN, TX, Z0 = 0.38, -0.11, 0.04


def arch(w, h, y0, n_arc=12):
    spring = h - w / 2
    pts = [(-w / 2, Z0), (-w / 2, Z0 + (spring - Z0) * 0.5)]
    pts += [(-w / 2 * math.cos(math.pi * k / n_arc), spring + w / 2 * math.sin(math.pi * k / n_arc)) for k in range(n_arc + 1)]
    pts += [(w / 2, Z0 + (spring - Z0) * 0.5), (w / 2, Z0), (0, Z0)]
    return [Vector((TX + x, y0 + LEAN * z, z)) for x, z in pts]


ARCH = [(2.4, 1.95, -2.75), (1.95, 1.62, -2.02), (1.6, 1.5, -1.98), (1.4, 1.42, -1.78), (1.08, 1.3, -1.74), (0.98, 1.26, -0.8)]
cut_rings = [arch(*a) for a in ARCH]
cut_rings.insert(0, [Vector((TX, ARCH[0][2] + LEAN * 0.8, 0.8))])
cut_rings.append([Vector((TX, ARCH[-1][2] + LEAN * 0.6, 0.6))])
bm = bmesh.new()
add_rings(bm, cut_rings)
# round window recess on the back, cut along the local trunk normal
hit = world_bvh(trunk).ray_cast(Vector((0.35, 10, 1.9)), Vector((0, -1, 0)))
WIN_P, WIN_N = hit[0], hit[1].normalized()
wx = WIN_N.cross(Vector((0, 0, 1))).normalized()
wy = WIN_N.cross(wx)
add_rings(bm, [[WIN_P - WIN_N * 0.3]] + [[WIN_P + WIN_N * t + (wx * math.cos(TAU * j / 12) + wy * math.sin(TAU * j / 12)) * 0.34
                                         for j in range(12)] for t in (-0.3, 1.0)] + [[WIN_P + WIN_N * 1.0]])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
cme = bpy.data.meshes.new("tunnel_cutter")
bm.to_mesh(cme)
cutter_bvh = BVHTree.FromBMesh(bm)
bm.free()
cutter = bpy.data.objects.new("tunnel_cutter", cme)
scene.collection.objects.link(cutter)

nv = len(trunk.data.vertices)
mod = trunk.modifiers.new("tunnel", "BOOLEAN")
mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, "MANIFOLD"
dg = bpy.context.evaluated_depsgraph_get()
new_me = bpy.data.meshes.new_from_object(trunk.evaluated_get(dg))
trunk.modifiers.remove(mod)
old = trunk.data
trunk.data = new_me
bpy.data.meshes.remove(old)
new_me.name = "mushroom_trunk_01"
bpy.data.objects.remove(cutter)
bpy.data.meshes.remove(cme)
assert len(new_me.vertices) != nv, "tunnel boolean did nothing"

bm = bmesh.new()
bm.from_mesh(new_me)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
ngons = [f for f in bm.faces if len(f.verts) > 4]
if ngons:
    bmesh.ops.triangulate(bm, faces=ngons)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    cw = f.calc_center_median() + trunk.location
    loc, nrm, idx, dist = cutter_bvh.find_nearest(cw)
    if dist is not None and dist < 3e-3:
        f.material_index = 2 if cw.y - LEAN * cw.z > -1.6 else 1
    else:
        f.material_index = 0
bm.to_mesh(new_me)
bm.free()
for m in ("trunk", "tunnel_frame", "tunnel_dark"):
    new_me.materials.append(MATS[m])
shade(new_me, "smooth")

# ================================================================= SIDE MUSHROOMS
side = [
    # name idx, centre of rim plane, R, height, tilt_y, stem bezier, stem radii, ridges
    (2, (-2.07, -0.35, 2.4), 0.9, 0.72, -8, [(-1.95, -0.35, 2.42), (-2.0, -0.35, 1.85), (-1.7, -0.3, 1.4), (-1.3, -0.3, 1.2)],
     [0.36, 0.3, 0.28, 0.32, 0.4, 0.5], 10),
    (3, (1.98, -0.8, 2.6), 1.2, 1.0, 12, [(1.88, -0.77, 2.62), (1.8, -0.72, 2.15), (1.42, -0.65, 1.65), (0.95, -0.55, 1.35)],
     [0.5, 0.42, 0.4, 0.44, 0.5, 0.6], 12),
]
for i, c, R, H, ty, stem_pts, stem_r, ridges in side:
    fr = CapFrame(c, R, 0.92, H, 0.0, ty, 0, 20 + i)
    build_cap(f"mushroom_cap_{i:02d}", fr, 16, 0.02, [p for k, p in enumerate(CAP_PROFILE) if k not in (1, 5)])
    build_gills(f"mushroom_gills_{i:02d}", fr, ridges, [0.3, 0.6, 0.83], [0.03 * R, 0.12 * R, 0.07 * R])
    rings = tube_rings(stem_pts, stem_r, 14)
    bm = bmesh.new()
    add_rings(bm, rings)
    finish(f"mushroom_stem_{i - 1:02d}", bm, ["trunk"], "stems", Vector(stem_pts[-1]), "smooth")

# ================================================================= SPOTS
cap_bvh = world_bvh(cap_main)
fwd = Vector((0, 1, 0))
build_spot("mushroom_spot_01", cap_bvh, Vector((0.64, -10, 5.33)), fwd, 0.98, 0.86, 0.13, 18, 0.1)
build_spot("mushroom_spot_02", cap_bvh, Vector((-2.02, -10, 4.55)), fwd, 0.5, 0.45, 0.09, 14, 0.3)
ctr = Vector((0.2, 0.05, 4.0))
for k, (az, el, a, b) in enumerate([(100, 35, 0.75, 0.65), (25, 28, 0.52, 0.45), (165, 25, 0.58, 0.5)]):
    d = Vector((math.cos(rad(el)) * math.cos(rad(az)), math.cos(rad(el)) * math.sin(rad(az)), math.sin(rad(el))))
    build_spot(f"mushroom_spot_{k + 3:02d}", cap_bvh, ctr + d * 12, -d, a, b, 0.1, 12, k)
build_spot("mushroom_spot_06", world_bvh(bpy.data.objects["mushroom_cap_02"]), Vector((-2.25, -10, 2.77)), fwd, 0.26, 0.2, 0.05, 8)
build_spot("mushroom_spot_07", world_bvh(bpy.data.objects["mushroom_cap_03"]), Vector((2.45, -10, 3.27)), fwd, 0.31, 0.24, 0.06, 8)

# ================================================================= SIGN
trunk_bvh = world_bvh(trunk)


def onto_trunk(p, n, off):
    h = trunk_bvh.ray_cast(p + n * 1.0, -n)
    return (h[0] if h[0] is not None else p) + n * off


# back window frame: ring + cross bars, hugging the trunk around the recess
bm = bmesh.new()
rad_dirs = [wx * math.cos(TAU * j / 14) + wy * math.sin(TAU * j / 14) for j in range(14)]
# surface height just outside the hole, per angle (the hole itself has no surface to project on)
surf = [(onto_trunk(WIN_P + d * 0.44, WIN_N, 0) - WIN_P).dot(WIN_N) for d in rad_dirs]
ring = lambda r, off: [WIN_P + d * r + WIN_N * (s + off) for d, s in zip(rad_dirs, surf)]
add_rings(bm, [ring(0.3, 0.06), ring(0.45, 0.06), ring(0.47, -0.05), ring(0.3, -0.12)], closed=True)
for ax, ay in ((wx, wy), (wy, wx)):
    add_box(bm, lambda i, j, k: WIN_P + ax * (0.36 * (2 * i - 1)) + ay * (0.03 * (2 * j - 1)) + WIN_N * (-0.14, -0.06)[k])
finish("mushroom_window_01", bm, ["wood_light"], "window", WIN_P.copy(), "hard")

SX = -0.12
y_lo = trunk_bvh.ray_cast(Vector((SX, -10, 1.85)), fwd)[0].y
y_hi = trunk_bvh.ray_cast(Vector((SX, -10, 2.7)), fwd)[0].y
slope = (y_hi - y_lo) / 0.85
O = Vector((SX, y_lo - slope * (1.85 - 1.58) + 0.03, 1.58))
V = Vector((0, slope, 1))
Wd = Vector((0, -1, slope)).normalized()
BEND = 0.27


def S(u, v, w):
    return O + Vector((u, 0, 0)) + V * v + Wd * w + Vector((0, BEND * u * u, 0))


def sbox(bm, u0, u1, v0, v1, w0, w1, mi=0):
    add_box(bm, lambda i, j, k: S((u0, u1)[i], (v0, v1)[j], (w0, w1)[k]), mi)


def sub_u(outline, n):
    """Resample straight outline edges into n pieces along u so the bend follows."""
    out = []
    for p, q in zip(outline, outline[1:] + outline[:1]):
        k = max(1, round(abs(q[0] - p[0]) / 0.4 * n))
        out += [(p[0] + (q[0] - p[0]) * t / k, p[1] + (q[1] - p[1]) * t / k) for t in range(k)]
    return out


# lower board + frame
bm = bmesh.new()
add_prism(bm, sub_u([(-0.78, 0.06), (0.78, 0.06), (0.77, 0.56), (-0.79, 0.555)], 1), 0.0, 0.07, S)
finish("mushroom_signboard_02", bm, ["wood_dark"], "sign", S(0, 0.3, 0), "hard")
bm = bmesh.new()
for u0, u1, v0, v1, w1 in [(-0.86, 0.86, -0.03, 0.09, 0.12), (-0.85, 0.85, 0.52, 0.62, 0.11)]:
    add_prism(bm, sub_u([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 1), -0.01, w1, S)
for u0 in (-0.88, 0.75):
    sbox(bm, u0, u0 + 0.13, -0.05, 0.66, -0.01, 0.13)
for u, v in ((-0.815, 0.02), (0.815, 0.02), (-0.815, 0.58), (0.815, 0.58)):
    sbox(bm, u - 0.03, u + 0.03, v - 0.03, v + 0.03, 0.13, 0.16, 1)
finish("mushroom_signframe_02", bm, ["wood_light", "metal"], "sign", S(0, -0.05, 0), "hard")

# upper board (arched top) + frame
up = [(-0.66, 0.64), (0.62, 0.64), (0.64, 1.02), (0.38, 1.12), (-0.02, 1.17), (-0.42, 1.12), (-0.68, 1.02)]
bm = bmesh.new()
add_prism(bm, sub_u(up, 1), 0.0, 0.07, S)
finish("mushroom_signboard_01", bm, ["wood_dark"], "sign", S(0, 0.64, 0), "hard")
bm = bmesh.new()
trim = [(-0.72, 1.0), (-0.43, 1.13), (-0.02, 1.19), (0.39, 1.13), (0.69, 1.0)]
for (u0, v0), (u1, v1) in zip(trim, trim[1:]):
    eu, ev = (u1 - u0) * 0.08, (v1 - v0) * 0.08  # overlap neighbours, never share vertices
    u0, v0, u1, v1 = u0 - eu, v0 - ev, u1 + eu, v1 + ev
    add_prism(bm, [(u0, v0 - 0.05), (u1, v1 - 0.05), (u1, v1 + 0.05), (u0, v0 + 0.05)], -0.01, 0.1, S)
for u0 in (-0.76, 0.6):
    sbox(bm, u0, u0 + 0.13, 0.58, 1.05, -0.01, 0.11)
finish("mushroom_signframe_01", bm, ["wood_light"], "sign", S(0, 0.58, 0), "hard")

# icons
bm = bmesh.new()
capo = [(0.15 * math.cos(math.pi * k / 8), 0.88 + 0.13 * math.sin(math.pi * k / 8)) for k in range(9)]
add_prism(bm, capo, 0.06, 0.1, S)
add_prism(bm, [(-0.05, 0.72), (0.05, 0.72), (0.04, 0.89), (-0.04, 0.89)], 0.06, 0.095, S)
finish("mushroom_signicon_01", bm, ["icon"], "sign", S(0, 0.72, 0.06), "hard")
bm = bmesh.new()
hu = -0.56
add_prism(bm, [(hu - 0.08, 0.44), (hu + 0.08, 0.44), (hu, 0.29)], 0.06, 0.1, S)
add_prism(bm, [(hu - 0.08, 0.18), (hu, 0.33), (hu + 0.08, 0.18)], 0.06, 0.1, S)
for v in (0.155, 0.465):
    sbox(bm, hu - 0.1, hu + 0.1, v - 0.025, v + 0.025, 0.06, 0.105)
for k in range(4):
    u0 = -0.36 + k * 0.27
    sbox(bm, u0, u0 + 0.17, 0.29, 0.33, 0.06, 0.09)
finish("mushroom_signicon_02", bm, ["icon_glow"], "sign", S(0, 0.3, 0.06), "hard")


# ================================================================= LANTERNS
def build_lantern(name, x):
    rail = S(x - SX, -0.03, 0.12)
    o = Vector((x, rail.y - 0.13, rail.z - 0.02))
    yaw = Matrix.Rotation(rad(rng.uniform(-8, 8)), 3, "Z")
    bm = bmesh.new()

    def frust(z0, h0, z1, h1, mi=0):
        def f(i, j, k):
            z, h = ((z0, h0), (z1, h1))[k]
            return o + yaw @ Vector(((2 * i - 1) * h, (2 * j - 1) * h, z))
        add_box(bm, f, mi)

    add_box(bm, lambda i, j, k: o + Vector(((2 * i - 1) * 0.022, (0.0, 0.17)[j], (-0.035, 0.0)[k])))  # arm into rail
    frust(-0.12, 0.012, 0.0, 0.012)       # hook rod
    frust(-0.2, 0.135, -0.11, 0.04)        # roof
    frust(-0.225, 0.145, -0.195, 0.145)    # roof lip
    frust(-0.43, 0.088, -0.22, 0.088, 1)  # glass
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = Vector((sx * 0.095, sy * 0.095, 0))
            add_box(bm, lambda i, j, k: o + yaw @ (c + Vector(((2 * i - 1) * 0.02, (2 * j - 1) * 0.02, (-0.44, -0.21)[k]))))
    frust(-0.49, 0.075, -0.425, 0.125)     # base
    return finish(name, bm, ["metal", "glow"], "lanterns", o, "hard")


build_lantern("mushroom_lantern_01", -0.73)
build_lantern("mushroom_lantern_02", 0.50)


# ================================================================= ROCKS
def build_rock(name, c, sx, sy, sz):
    pts = []
    for _ in range(30):
        th, ph = rng.uniform(0, TAU), math.acos(rng.uniform(-0.6, 1))
        r = rng.uniform(0.85, 1.0)
        pts.append(Vector((c[0] + sx * r * math.sin(ph) * math.cos(th), c[1] + sy * r * math.sin(ph) * math.sin(th),
                           max(-0.05, sz * r * math.cos(ph) * 0.9 + 0.0))))
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    bmesh.ops.convex_hull(bm, input=vs)
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    return finish(name, bm, ["rock"], "rocks", Vector((c[0], c[1], 0)), "lowpoly")


build_rock("mushroom_rock_01", (-2.35, -1.1), 0.24, 0.22, 0.52)
build_rock("mushroom_rock_02", (-1.38, -1.98), 0.17, 0.15, 0.3)
build_rock("mushroom_rock_03", (1.25, -2.02), 0.27, 0.22, 0.36)
build_rock("mushroom_rock_04", (-1.2, 2.15), 0.32, 0.26, 0.4)


# ================================================================= BUSHES (single-sided leaf cards)
def add_leaf(bm, base, d, n, L, W):
    """Cupped leaf card from `base` along d, facing n, tip curling outward."""
    side = n.cross(d).normalized()
    up = d.cross(side)

    def P(x, y, cup):
        return base + d * (x * L) + side * (y * W) + up * (cup * W + 0.12 * L * x * x)

    v = dict(B=P(0, 0, 0), L1=P(0.3, 0.45, 0.08), L2=P(0.7, 0.38, 0.06), T=P(1, 0, 0), R2=P(0.7, -0.38, 0.06),
             R1=P(0.3, -0.45, 0.08), M=P(0.5, 0, -0.02))
    v = {k: bm.verts.new(p) for k, p in v.items()}
    for f in (("B", "M", "L1"), ("L1", "M", "L2"), ("L2", "M", "T"), ("B", "R1", "M"), ("R1", "R2", "M"), ("R2", "T", "M")):
        bm.faces.new([v[k] for k in f])


def build_bush(name, c, n, size, face_az, sx=1.0):
    bm = bmesh.new()
    c = Vector(c)
    # leaves shingle a dome: rows from the ground up, tips pointing down the dome, faces outward
    rows = [(0.15, 0.4), (0.55, 0.3), (0.95, 0.2), (1.35, 0.1)]
    for el0, share in rows:
        k_row = max(2, round(n * share))
        for k in range(k_row):
            az = rad(face_az) + 1.9 * (2 * (k + 0.5) / k_row - 1) + rng.uniform(-0.2, 0.2)
            el = el0 + rng.uniform(-0.12, 0.12)
            nd = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
            down = Vector((math.sin(el) * math.cos(az), math.sin(el) * math.sin(az), -math.cos(el)))
            d = (down * 0.8 + nd * 0.6 + Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0))).normalized()
            L = size * 0.62 * rng.uniform(0.85, 1.1)
            centre = c + Vector((nd.x * sx, nd.y, nd.z)) * (size * 0.5)
            add_leaf(bm, centre - d * (0.35 * L), d, nd, L, L * 0.72)
    return finish(name, bm, ["leaf"], "foliage", Vector((c.x, c.y, 0)) if c.z < 0.4 else c, "smooth")


build_bush("mushroom_bush_01", (-2.25, -0.45, 0.85), 20, 0.7, 195)
build_bush("mushroom_bush_02", (1.95, -0.6, 0.9), 20, 0.7, -15)
build_bush("mushroom_bush_03", (-1.95, -1.4, 0.25), 20, 0.75, -110)
build_bush("mushroom_bush_04", (1.6, -1.55, 0.25), 26, 0.75, -70, 1.7)
build_bush("mushroom_bush_05", (0.9, 1.95, 0.25), 20, 0.7, 70)


# ================================================================= SPROUTS (small ground mushrooms)
def build_sprout(name, x, y, h, capw):
    bm = bmesh.new()
    capR = capw / 2
    caph = capR * 0.8
    fr = CapFrame((x, y, h - caph), capR, 1.0, caph, 0.0, rng.uniform(-10, 10), rng.uniform(-8, 8), rng.randint(0, 99))
    prof = CAP_PROFILE[::2] + UNDER[1:]
    crings = [[fr(0, 0, zf)] if rf == 0 else [fr(TAU * j / 12, rf, zf) for j in range(12)] for rf, zf in prof]
    jitter(crings, capR * 0.03)
    nred = len(CAP_PROFILE[::2]) - 1
    add_rings(bm, crings, mat_of_band=lambda b: 0 if b < nred else 2)
    tmp = bmesh.new()
    add_rings(tmp, crings)
    bvh = BVHTree.FromBMesh(tmp)
    tmp.free()
    sr = capR * 0.32
    srings = [[Vector((x, y, -0.02))]] + [[Vector((x + r * math.cos(TAU * j / 8), y + r * 0.95 * math.sin(TAU * j / 8), z)) for j in range(8)]
                                         for z, r in ((-0.02, sr * 1.25), (h * 0.3, sr), (h - caph * 0.6, sr * 0.85))] + [[Vector((x, y, h - caph * 0.4))]]
    for f in add_rings(bm, srings):
        f.material_index = 1
    for az, el in ((-80, 35), (-140, 25), (-20, 30)):
        d = Vector((math.cos(rad(el)) * math.cos(rad(az)), math.cos(rad(el)) * math.sin(rad(az)), math.sin(rad(el))))
        hit = bvh.ray_cast(Vector((x, y, h - caph * 0.5)) + d * 2, -d)
        if hit[0] is None:
            continue
        c, n = hit[0], hit[1]
        t1 = n.cross(Vector((0, 0, 1))).normalized()
        t2 = n.cross(t1)
        rr = capR * 0.18
        rings = [[c + n * rr * 0.35], [c + (t1 * math.cos(TAU * j / 6) + t2 * math.sin(TAU * j / 6)) * rr + n * rr * 0.12 for j in range(6)],
                 [c + (t1 * math.cos(TAU * j / 6) + t2 * math.sin(TAU * j / 6)) * rr - n * 0.02 for j in range(6)], [c - n * 0.02]]
        for f in add_rings(bm, rings):
            f.material_index = 3
    return finish(name, bm, ["cap", "trunk", "gill", "spot"], "sprouts", Vector((x, y, 0)), "lowpoly")


build_sprout("mushroom_sprout_01", -1.66, -1.95, 0.65, 0.57)
build_sprout("mushroom_sprout_02", -1.98, -1.8, 0.38, 0.36)
build_sprout("mushroom_sprout_03", 1.68, -1.98, 0.51, 0.40)

# ================================================================= UVs + save
meshes = [o for o in scene.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=rad(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

tot = 0
for o in sorted(meshes, key=lambda o: o.name):
    t = sum(len(p.vertices) - 2 for p in o.data.polygons)
    tot += t
    print(f"OBJ {o.name:28s} tris {t}")
print("TOTAL TRIS", tot)
bpy.context.view_layer.update()
pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
xs, zs = [p.x for p in pts], [p.z for p in pts]
print(f"BBOX x {min(xs):.2f}..{max(xs):.2f} z {min(zs):.2f}..{max(zs):.2f} W:H {(max(xs) - min(xs)) / (max(zs) - min(zs)):.3f} (concept 1.194)")
for z0 in (5.5, 5.0, 4.5, 4.0, 3.5, 3.0, 2.5, 2.0, 1.5, 1.0, 0.5):
    band = [p.x for p in pts if abs(p.z - z0) < 0.12]
    print(f"BAND z {z0}: x {min(band):.2f}..{max(band):.2f}")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mushroom.blend"))
