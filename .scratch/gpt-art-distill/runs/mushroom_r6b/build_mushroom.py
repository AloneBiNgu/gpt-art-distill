"""Mushroom house build: rebuilds everything from an empty scene and saves mushroom.blend next to this script.
Run: blender -b --factory-startup --python build_mushroom.py
"""
import math
import os
import random
from math import cos, pi, radians, sin

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

OUT = "D:/VNG/team_art/.scratch/gpt-art-distill/runs/mushroom_r6b/mushroom.blend"
A = "mushroom"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------------------------------------------------------- materials
MAT = {}


def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    MAT[name] = m


for n, c, e in (("cap_red", (0.72, 0.11, 0.07), 0), ("spot_cream", (0.93, 0.85, 0.68), 0), ("gill_cream", (0.88, 0.70, 0.45), 0),
                ("trunk_wood", (0.80, 0.60, 0.34), 0), ("tunnel_dark", (0.10, 0.05, 0.03), 0), ("sign_wood", (0.22, 0.12, 0.06), 0),
                ("sign_frame", (0.42, 0.24, 0.11), 0), ("icon_cream", (0.93, 0.86, 0.70), 0), ("icon_gold", (0.95, 0.70, 0.15), 0),
                ("metal", (0.20, 0.15, 0.12), 0), ("glow", (1.0, 0.72, 0.30), 4.0), ("leaf", (0.36, 0.52, 0.16), 0),
                ("rock", (0.62, 0.60, 0.53), 0)):
    mat(n, c, e)

# ---------------------------------------------------------------- scene structure
root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLL = {}


def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(f"{A}_{name}")
        sc.collection.children.link(c)
        COLL[name] = c
    return COLL[name]


STYLE_ANGLE = {"facet": 35, "lowpoly": 20, "smooth": None}


def make_obj(name, bm, mats, cname, pivot, style):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.transform(Matrix.Translation(-pivot))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(MAT[m])
    ob = bpy.data.objects.new(name, me)
    ob.location = pivot
    coll(cname).objects.link(ob)
    ob.parent = root
    me.shade_smooth()
    if STYLE_ANGLE[style]:
        me.set_sharp_from_angle(angle=radians(STYLE_ANGLE[style]))
    return ob


# ---------------------------------------------------------------- generators
def lathe(bm, prof, segs, fn, loop=False, mi=0):
    """Revolve a (r, z) profile. Open profiles may start/end on the axis (r == 0) -> pole vertex."""
    rings = []
    for i, (r, z) in enumerate(prof):
        if not loop and r == 0 and i in (0, len(prof) - 1):
            rings.append([bm.verts.new(fn(0.0, i, 0.0, z, 0))])
        else:
            rings.append([bm.verts.new(fn(2 * pi * j / segs, i, r, z, j)) for j in range(segs)])
    n = len(rings)
    for a, b in [(k, k + 1) for k in range(n - 1)] + ([(n - 1, 0)] if loop else []):
        P, Q = rings[a], rings[b]
        for j in range(segs):
            k = (j + 1) % segs
            if len(P) == 1:
                f = bm.faces.new((P[0], Q[k], Q[j]))
            elif len(Q) == 1:
                f = bm.faces.new((P[j], P[k], Q[0]))
            else:
                f = bm.faces.new((P[j], P[k], Q[k], Q[j]))
            f.material_index = mi
    return rings


def tube(bm, path, radii, sides, mi=0, caps=True, axis=None, aspect=1.0):
    """Sweep a circle along a path (parallel-transport frames), rounded pole caps at both ends.
    axis/aspect: flatten the section along a fixed direction (a lip lying on a surface)."""
    rings, nref = [], None
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        if axis is not None:
            nref = (axis - t * axis.dot(t)).normalized()
        else:
            nref = t.orthogonal().normalized() if nref is None else (nref - t * nref.dot(t)).normalized()
        b = t.cross(nref)
        rings.append([bm.verts.new(p + (nref * cos(2 * pi * j / sides) * aspect + b * sin(2 * pi * j / sides)) * radii[i]) for j in range(sides)])
    for P, Q in zip(rings, rings[1:]):
        for j in range(sides):
            k = (j + 1) % sides
            bm.faces.new((P[j], P[k], Q[k], Q[j])).material_index = mi
    if caps:
        for ring, p, q, r in ((rings[0], path[0], path[1], radii[0]), (rings[-1], path[-1], path[-2], radii[-1])):
            c = bm.verts.new(p + (p - q).normalized() * r * 0.35)
            for j in range(sides):
                bm.faces.new((ring[j], ring[(j + 1) % sides], c)).material_index = mi


def bvh_of(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])  # spot pads use the hit face normal as "outward"
    return BVHTree.FromBMesh(bm)


def spot_pad(bm, bvh, origin, direction, a, b, h, segs=12, mi=0, ts=(0.5, 0.82, 1.0), hs=(0.96, 0.78, 0.38)):
    """Raised pillow plate that follows the surface hit by a ray: softly domed top, rounded edge, buried flat bottom."""
    hit, n, _, _ = bvh.ray_cast(origin, direction.normalized())
    assert hit is not None, f"spot ray missed {origin} {direction}"
    t1 = Vector((0, 0, 1)).cross(n)
    t1 = t1.normalized() if t1.length > 1e-4 else Vector((1, 0, 0))
    t2 = n.cross(t1)

    def surf(p):
        q, _, _, _ = bvh.ray_cast(p + n * 1.0, -n)
        return q if q is not None else p

    top = [bm.verts.new(hit + n * h)]
    rings = []
    for t, hh in zip(ts, hs):
        rings.append([bm.verts.new(surf(hit + (t1 * a * cos(2 * pi * j / segs) + t2 * b * sin(2 * pi * j / segs)) * t) + n * h * hh) for j in range(segs)])
    bot_ring = [bm.verts.new(v.co - n * (h * 0.12 + 0.05)) for v in rings[-1]]
    bot = bm.verts.new(hit - n * 0.06)
    for j in range(segs):
        k = (j + 1) % segs
        bm.faces.new((top[0], rings[0][j], rings[0][k])).material_index = mi
        for P, Q in zip(rings, rings[1:]):
            bm.faces.new((P[j], Q[j], Q[k], P[k])).material_index = mi
        bm.faces.new((rings[-1][j], bot_ring[j], bot_ring[k], rings[-1][k])).material_index = mi
        bm.faces.new((bot, bot_ring[k], bot_ring[j])).material_index = mi
    return hit, n


def leaf(bm, base, u, w, L, W, mi=0):
    """Closed thin leaf: broad oval outline with a V fold, top/bottom midrib verts (12 tris)."""
    w = (w - u * w.dot(u)).normalized()
    s = u.cross(w).normalized()
    outline = [(0.0, 0.0, 0.0), (0.3, 1.0, 0.4), (0.72, 0.85, 0.3), (1.0, 0.0, -0.05), (0.72, -0.85, 0.3), (0.3, -1.0, 0.4)]
    ring = [bm.verts.new(base + u * L * a + s * W * 0.5 * b + w * W * 0.25 * c) for a, b, c in outline]
    t = bm.verts.new(base + u * L * 0.45 + w * W * 0.12)
    d = bm.verts.new(base + u * L * 0.45 - w * W * 0.06)
    for j in range(6):
        k = (j + 1) % 6
        bm.faces.new((ring[j], ring[k], t)).material_index = mi
        bm.faces.new((ring[k], ring[j], d)).material_index = mi


def bush(bm, center, radius, n, seed, squash=0.9, mi=0):
    """Leaf rosette: a few broad leaves fanning up and out from one root point, overlapping into one clump."""
    rng = random.Random(seed)
    ga = pi * (3 - math.sqrt(5))
    for i in range(n):
        zf = 1 - (i + 0.5) / n * 0.85
        rr = math.sqrt(1 - zf * zf)
        th = i * ga + rng.uniform(-0.3, 0.3)
        d = Vector((rr * cos(th), rr * sin(th), zf * squash)).normalized()
        t = d.orthogonal().normalized()
        t = (Matrix.Rotation(rng.uniform(0, 2 * pi), 3, d) @ t).normalized()
        t = -t if t.z < 0 else t  # never point a leaf into the ground
        u = (d * 0.4 + t * 0.9).normalized()  # leaves lie out and up like a rosette, faces to the sky
        base = center + d * radius * rng.uniform(0.15, 0.3)
        L = radius * rng.uniform(0.8, 0.95)
        leaf(bm, base, u, d, L, L * rng.uniform(0.95, 1.05), mi)


def rock(bm, center, size, seed, mi=0):
    rng = random.Random(seed)
    pts = []
    for i in range(20):
        v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), abs(rng.gauss(0, 1)) * 0.9)).normalized()
        v = Vector((v.x * size.x, v.y * size.y, v.z * size.z)) * rng.uniform(0.85, 1.0)
        pts.append(center + v)
    for th in range(0, 360, 60):  # flat footprint ring, slightly buried
        a = radians(th + rng.uniform(-15, 15))
        pts.append(center + Vector((cos(a) * size.x * 0.9, sin(a) * size.y * 0.9, -0.05)))
    vs = [bm.verts.new(p) for p in pts]
    res = bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    for f in bm.faces:
        f.material_index = mi


def box(bm, center, size, mi=0, rot=None):
    m = Matrix.Translation(center) @ (rot.to_4x4() if rot else Matrix()) @ Matrix.Diagonal((*size, 1)) @ Matrix.Scale(0.5, 4)
    r = bmesh.ops.create_cube(bm, size=2.0, matrix=m)
    for v in r["verts"]:
        for f in v.link_faces:
            f.material_index = mi


def cone(bm, center, r1, r2, depth, segs, mi=0, rot_z=0.0):
    m = Matrix.Translation(center) @ Matrix.Rotation(rot_z, 4, "Z")
    r = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=segs > 4, segments=segs, radius1=r1, radius2=r2, depth=depth, matrix=m)
    for v in r["verts"]:
        for f in v.link_faces:
            f.material_index = mi


def cleanup(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-4)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


# ---------------------------------------------------------------- caps
def cap_fn(center, R, tilt, lobes, shift, H, jit, seed, wave=0.0):
    rng = random.Random(seed)
    rot = tilt

    def fn(th, i, r, z, j):
        k = 1 + sum(a * sin(n * th + ph) for a, n, ph in lobes) * min(1.0, r / R)
        v = Vector((r * k * cos(th), r * k * sin(th), z + wave * sin(2 * th + 0.6) * min(1.0, r / R) ** 3))
        v.x += shift * max(0.0, z / H) ** 2
        if r > 0 and jit:
            v += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * jit
        return center + rot @ v
    return fn


def gill_fn(capfn_args, valley_rows, depth, segs_per_gill=3, gap=1):
    """Gill blades: per gill, `gap` of `segs_per_gill` verts are pushed up into the cap, leaving a groove between blades."""
    base = cap_fn(*capfn_args)

    def fn(th, i, r, z, j):
        if i in valley_rows and j % segs_per_gill < gap:
            z += depth[valley_rows.index(i)]
        return base(th, i, r, z, j)
    return fn


# main cap: pivot at underside centre on top of the trunk
MAIN_C = Vector((0.0, 0.0, 5.2))
MAIN_TILT = Matrix.Rotation(radians(-6), 3, "Y")  # +X side up: left rim lower, as in the concept
MAIN_ARGS = (MAIN_C, 4.8, MAIN_TILT, ((0.045, 3, 1.1), (0.03, 4, 0.4)), 0.9, 3.06, 0.0, 1, 0.14)
main_prof = [(0, 0.5), (1.0, 0.45), (2.4, 0.28), (3.6, 0.05), (4.3, -0.24), (4.55, -0.36), (4.8, -0.28), (4.95, -0.08),
             (4.98, 0.12), (4.9, 0.34), (4.7, 0.62), (4.3, 1.05), (3.4, 1.85), (2.5, 2.28), (1.68, 2.65), (0.9, 2.93), (0, 3.06)]
bm = bmesh.new()
lathe(bm, main_prof, 16, cap_fn(*MAIN_ARGS[:6], 0.08, 11, MAIN_ARGS[8]))  # 16 segs: mean facet angle ~15-20°
main_cap_bvh = bvh_of(bm)
make_obj(f"{A}_cap_01", bm, ["cap_red"], "caps", MAIN_C.copy(), "lowpoly")

# gills: a concave cream bowl funnelling down ~21° into the trunk's flared top, with 22 rounded wedge fins hanging
# below it, so they read under the rim from a raised camera
GILL_FN = cap_fn(*MAIN_ARGS[:6], 0.0, 12, MAIN_ARGS[8])
bowl = [(1.7, -1.1), (3.0, -0.6), (4.4, -0.25), (4.5, 0.0), (1.7, 0.5)]
bm = bmesh.new()
lathe(bm, bowl, 40, GILL_FN, loop=True)


def bowl_z(r):
    for (r0, z0), (r1, z1) in zip(bowl[:2], bowl[1:3]):
        if r <= r1:
            return z0 + (z1 - z0) * (r - r0) / (r1 - r0)
    return bowl[2][1]


FINS, FIN_R, FIN_BOT = 22, (1.75, 3.2, 4.4), (-1.5, -0.92, -0.48)
for f in range(FINS):
    th0, hh = 2 * pi * (f + 0.5) / FINS, 0.78 * pi / FINS  # fins fill 78% of the pitch, widening toward the rim
    rings = []
    for r, zb in zip(FIN_R, FIN_BOT):
        zt = bowl_z(r) + 0.1  # buried in the bowl
        sec = ((-hh, zt), (-hh, zb + 0.14), (-0.55 * hh, zb), (0.55 * hh, zb), (hh, zb + 0.14), (hh, zt))
        rings.append([bm.verts.new(GILL_FN(th0 + a, 0, r, z, 0)) for a, z in sec])
    for P, Q in zip(rings, rings[1:]):
        for j in range(6):
            bm.faces.new((P[j], P[(j + 1) % 6], Q[(j + 1) % 6], Q[j]))
    for ring in (rings[0], rings[-1]):
        bmesh.ops.triangulate(bm, faces=[bm.faces.new(ring)])
make_obj(f"{A}_gills_01", bm, ["gill_cream"], "caps", MAIN_C.copy(), "smooth")

# flatter domes with a flared, rolled rim; gills funnel down to the stem so they read from the front
side_prof = [(0, 0.3), (0.5, 0.26), (0.8, 0.14), (0.94, 0.04), (1.04, 0.0), (1.14, 0.08), (1.12, 0.18), (1.0, 0.38),
             (0.8, 0.6), (0.48, 0.76), (0, 0.82)]
side_gill = [(0.2, -0.4), (0.5, -0.22), (0.8, -0.04), (0.98, 0.04), (1.0, 0.14), (0.2, 0.45)]
mini_prof = [(0, 0.3), (0.7, 0.18), (1.0, 0.02), (1.08, 0.15), (0.9, 0.5), (0.5, 0.78), (0, 0.85)]
SIDE = [  # name, pivot, R, H, tilt, stem path (base, ctrl1, ctrl2), stem radii, seed
    # caps sit forward of the trunk and below the main gill funnel, with clear air between
    ("01", Vector((-2.87, -1.1, 3.2)), 1.0, 1.18, Matrix.Rotation(radians(-12), 3, "Y"),
     (Vector((-1.7, -0.6, 1.6)), Vector((-2.4, -0.85, 1.9)), Vector((-2.8, -1.05, 2.35))), (0.7, 0.52, 0.42, 0.38, 0.37, 0.37, 0.38), 21),
    ("02", Vector((2.75, -1.5, 3.62)), 1.45, 1.66, Matrix.Rotation(radians(12), 3, "Y"),
     (Vector((1.6, -0.8, 1.7)), Vector((2.3, -1.15, 1.95)), Vector((2.65, -1.45, 2.6))), (0.95, 0.68, 0.54, 0.49, 0.48, 0.49, 0.5), 31),
]
side_bvh = {}
for nm, piv, R, H, tilt, (p0, p1, p1b), radii, seed in SIDE:
    sc_prof = [(r * R, (z - 0.25) * H) for r, z in side_prof]
    args = (piv, R, tilt, ((0.04, 2, seed * 0.3), (0.025, 3, seed * 0.7)), 0.08 * R, 0.75 * H)
    bm = bmesh.new()
    lathe(bm, sc_prof, 16, cap_fn(*args, 0.025 * R, seed, 0.03 * R))
    side_bvh[nm] = bvh_of(bm)
    make_obj(f"{A}_sidecap_{nm}", bm, ["cap_red"], "side_mushrooms", piv.copy(), "lowpoly")
    sg = [(r * R, (z - 0.25) * H) for r, z in side_gill]
    bm = bmesh.new()
    lathe(bm, sg, 33, gill_fn(args + (0.0, seed + 1, 0.03 * R), [1, 2, 3], [0.07 * H, 0.08 * H, 0.04 * H]), loop=True)
    make_obj(f"{A}_sidegills_{nm}", bm, ["gill_cream"], "side_mushrooms", piv.copy(), "smooth")
    p2 = piv + tilt @ Vector((0, 0, 0.15 * H))
    path = [(1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p1b + t ** 3 * p2 for t in (0, 0.12, 0.28, 0.45, 0.62, 0.8, 1.0)]
    bm = bmesh.new()
    tube(bm, path, radii, 12)
    make_obj(f"{A}_sidestem_{nm}", bm, ["trunk_wood"], "side_mushrooms", p0.copy(), "smooth")

# ---------------------------------------------------------------- trunk with stepped tunnel
XC = -0.1
# neck flares into a trumpet at the top so the trunk grows into the gill bowl and fins instead of butting into them
trunk_prof = [(0, 0.0), (3.3, 0.0), (3.46, 0.12), (3.42, 0.35), (3.17, 0.8), (2.9, 1.5), (2.58, 1.95), (2.27, 2.4),
              (2.0, 2.85), (1.8, 3.3), (1.85, 3.55), (2.15, 3.78), (2.35, 3.92), (1.6, 4.4), (1.3, 4.9), (0, 5.4)]


def trunk_R(z):
    """Unmodulated trunk radius at height z (clamped to the base / neck outside the profile)."""
    if z <= trunk_prof[1][1]:
        return trunk_prof[1][0]
    for (r0, z0), (r1, z1) in zip(trunk_prof[1:-1], trunk_prof[2:-1]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return trunk_prof[-2][0]


def trunk_fn(th, i, r, z, j):
    g = (0.5 + 0.5 * cos(8 * th + 0.35 * z)) ** 3 * min(1.0, z / 0.9)  # soft grooves, faded out at the ground
    amp = 0.2 * (1 + 0.45 * sin(3 * th + 1.3))  # uneven root sizes
    root = amp * max(0.0, (2.2 - z) / 2.2) * (0.5 + 0.5 * cos(6 * th + 0.7)) ** 2  # root lobes, deep valleys
    nz = noise.noise(Vector((cos(th) * 1.3, sin(th) * 1.3, z * 0.6))) * 0.025
    k = 1 - 0.11 * g + root + nz
    return Vector((XC + r * k * cos(th), r * k * sin(th), z))


bm = bmesh.new()
lathe(bm, trunk_prof, 40, trunk_fn)
trunk_bvh = bvh_of(bm)  # uncut surface, for the door lip path
trunk = make_obj(f"{A}_trunk_01", bm, ["trunk_wood", "tunnel_dark"], "trunk", Vector((XC, 0, 0)), "smooth")

def surf_back(depth):
    """Step back wall `depth` behind the trunk's front surface, so each ring follows the flared slope (no box notch)."""
    return lambda x, z: -math.sqrt(max(trunk_R(z) ** 2 - (x - XC) ** 2, 0.25)) + depth


Z0 = 0.05  # thin floor slab, kept only inside the tunnel
CUTS = [  # half width, top z, x centre, back y(x, z), floor z; cutters run from y=-7 to the back
    (1.3, 2.03, -0.06, surf_back(0.35), -0.3),  # outer rings cut flush to the ground: no slab sticking out
    (1.0, 1.75, -0.06, surf_back(0.8), -0.3),
    (0.72, 1.45, -0.06, lambda x, z: -1.2, Z0),  # the tunnel proper
]


def arch_outline(hw, top, x0, n=10, z0=Z0):
    spring = top - hw
    pts = [(x0 - hw, z0)] + [(x0 - hw * cos(pi * k / n), spring + hw * sin(pi * k / n)) for k in range(n + 1)] + [(x0 + hw, z0)]
    return pts


def surf_pt(x, z):
    hit, _, _, _ = trunk_bvh.ray_cast(Vector((x, -8.0, z)), Vector((0, 1, 0)))
    assert hit is not None
    return hit + Vector((0, 0.04, 0))


# rounded lip around the outer arch, welded into the trunk (the outer cut trims its inner half to a crisp edge)
hw, top, x0, _, _ = CUTS[0]
# jambs splay outward toward the ground, following the root flare (horseshoe, not straight posts)
path = [surf_pt(x + (0.3 * (1 - z / (top - hw)) * (1 if x > x0 else -1) if z < top - hw else 0.0), z)
        for x, z in arch_outline(hw + 0.12, top + 0.12, x0, n=12, z0=0.16)]
dense = []
for p, q in zip(path, path[1:]):  # densify the straight jambs so the lip follows the flared base
    dense.append(p)
    if (q - p).length > 0.5:
        dense += [surf_pt(p.x + (q.x - p.x) * t, p.z + (q.z - p.z) * t) for t in (0.33, 0.66)]
dense.append(path[-1])
lip = bmesh.new()
tube(lip, dense, [0.25] * len(dense), 8, axis=Vector((0, -1, 0)), aspect=0.7)

OPS = [("UNION", lip)]
for hw, top, x0, yb, floor in CUTS:
    cb = bmesh.new()
    pts = arch_outline(hw, top, x0, z0=floor)
    F = [cb.verts.new((x, -7.0, z)) for x, z in pts]
    B = [cb.verts.new((x, yb(x, z), z)) for x, z in pts]
    cb.faces.new(F)
    cb.faces.new(B[::-1])
    for k in range(len(pts)):
        cb.faces.new((F[k], F[k - 1], B[k - 1], B[k]))
    bmesh.ops.triangulate(cb, faces=cb.faces[:])  # the slanted back is not planar
    OPS.append(("DIFFERENCE", cb))

for op, cb in OPS:
    bmesh.ops.recalc_face_normals(cb, faces=cb.faces[:])
    cme = bpy.data.meshes.new("cutter")
    cb.to_mesh(cme)
    cb.free()
    cutter = bpy.data.objects.new("cutter", cme)
    sc.collection.objects.link(cutter)
    bpy.context.view_layer.update()
    before = len(trunk.data.vertices)
    mod = trunk.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object = op, "MANIFOLD", cutter
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(trunk.evaluated_get(dg))
    trunk.modifiers.remove(mod)
    old = trunk.data
    trunk.data = new
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(cme)
    assert len(trunk.data.vertices) != before, "boolean did nothing"


def in_tunnel(p, e=0.012):
    """Faces of the deep tunnel cut get the dark material; the outer steps stay wood."""
    hw, top, x0, yb, _ = CUTS[-1]
    if p.y > yb(p.x, p.z) + e or p.z < Z0 - e or p.y < -2.0:
        return False
    dx, sp = abs(p.x - x0), top - hw
    return (p.z <= sp and dx <= hw + e) or (p.z > sp and math.hypot(dx, p.z - sp) <= hw + e)


bm = bmesh.new()
bm.from_mesh(trunk.data)
cleanup(bm)
M = trunk.matrix_world
for f in bm.faces:
    c = M @ f.calc_center_median()
    f.material_index = 1 if (in_tunnel(c) and f.normal.z < 0.7) else 0
bm.to_mesh(trunk.data)
bm.free()
while trunk.data.materials[-1] is None:  # the union operand adds an empty slot; no face uses it after reassignment
    trunk.data.materials.pop()
trunk.data.shade_smooth()
trunk.data.set_sharp_from_angle(angle=radians(60))  # only the cut rims; the grooves stay smooth

# ---------------------------------------------------------------- sign (bent onto the trunk)
SX = -0.07  # sign centre relative to trunk axis
SZ = -0.12  # sign drop, keeps the arched top clear of the gill funnel


def sign_map(x, z, d):
    z += SZ
    R0 = trunk_R(z)
    R = R0 + 0.04 + d
    a = (x + SX) / R0
    return Vector((XC + R * sin(a), -R * cos(a), z))


def sign_box(bm, x0, x1, z0, z1, d0, d1, nx, mi, top=None):
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    rings = []
    for x in xs:
        zt = z1 + (top(x) if top else 0.0)
        rings.append([bm.verts.new(sign_map(x, z, d)) for z, d in ((z0, d0), (z0, d1), (zt, d1), (zt, d0))])
    for P, Q in zip(rings, rings[1:]):
        for j in range(4):
            bm.faces.new((P[j], Q[j], Q[(j + 1) % 4], P[(j + 1) % 4])).material_index = mi
    bm.faces.new(rings[0][::-1]).material_index = mi
    bm.faces.new(rings[-1]).material_index = mi


def sign_poly(bm, pts, d0, d1, mi, ox=0.0, oz=0.0):
    F = [bm.verts.new(sign_map(x + ox, z + oz, d1)) for x, z in pts]
    B = [bm.verts.new(sign_map(x + ox, z + oz, d0)) for x, z in pts]
    ff = bm.faces.new(F)
    fb = bm.faces.new(B[::-1])
    ff.material_index = fb.material_index = mi
    for k in range(len(pts)):
        bm.faces.new((F[k - 1], F[k], B[k], B[k - 1])).material_index = mi
    bmesh.ops.triangulate(bm, faces=[ff, fb])


def arc_top(h, hw):
    return lambda x: h * max(0.0, 1 - (x / hw) ** 2)


bm = bmesh.new()  # upper board: dark panel on a lighter backing frame, arched top
sign_box(bm, -0.9, 0.9, 2.9, 3.52, -0.1, 0.12, 8, 1, arc_top(0.28, 0.9))
sign_box(bm, -0.76, 0.76, 3.02, 3.46, -0.05, 0.17, 8, 0, arc_top(0.24, 0.76))
make_obj(f"{A}_sign_board_01", bm, ["sign_wood", "sign_frame"], "sign", sign_map(0, 2.92, -0.1), "facet")

bm = bmesh.new()  # lower board: plank panel, rails and end posts
sign_box(bm, -1.05, 1.05, 2.24, 2.84, -0.1, 0.07, 8, 0)
for hz in (2.13, 2.8):
    sign_box(bm, -1.14, 1.14, hz, hz + 0.16, -0.08, 0.16, 8, 1)
for px in (-1.2, 1.04):
    sign_box(bm, px, px + 0.16, 2.08, 3.0, -0.08, 0.2, 1, 1)
    for cz in (2.1, 2.8):  # corner caps
        sign_box(bm, px - 0.02, px + 0.18, cz, cz + 0.17, 0.0, 0.25, 1, 2)
make_obj(f"{A}_sign_board_02", bm, ["sign_wood", "sign_frame", "metal"], "sign", sign_map(0, 2.11, -0.1), "facet")

bm = bmesh.new()  # mushroom icon on the upper board
icon_cap = [(-0.24, 3.29)] + [(-0.24 * cos(pi * k / 8), 3.29 + 0.22 * sin(pi * k / 8)) for k in range(1, 8)] + [(0.24, 3.29)]
sign_poly(bm, icon_cap, 0.0, 0.1, 0)
sign_poly(bm, [(-0.07, 3.3), (-0.08, 3.12), (-0.11, 3.06), (0.11, 3.06), (0.08, 3.12), (0.07, 3.3)], 0.0, 0.095, 0)
make_obj(f"{A}_sign_icon_01", bm, ["icon_cream"], "sign", sign_map(0, 3.06, 0.0), "facet")

bm = bmesh.new()  # hourglass and dashes on the lower board
hg = [(-0.13, 0.17), (0.13, 0.17), (0.13, 0.12), (0.03, 0.0), (0.13, -0.12), (0.13, -0.17), (-0.13, -0.17), (-0.13, -0.12),
      (-0.03, 0.0), (-0.13, 0.12)]
sign_poly(bm, hg[::-1], 0.0, 0.09, 0, ox=-0.66, oz=2.54)
for k in range(4):
    x = -0.34 + k * 0.27
    sign_poly(bm, [(x, 2.51), (x + 0.17, 2.51), (x + 0.17, 2.56), (x, 2.56)], 0.0, 0.085, 0)
make_obj(f"{A}_sign_icon_02", bm, ["icon_gold"], "sign", sign_map(-0.66, 2.37, 0.0), "facet")

# ---------------------------------------------------------------- lanterns
for k, lx in enumerate((-0.9, 0.86), 1):
    top_pt = sign_map(lx, 2.15, 0.14)
    hang = Vector((top_pt.x, top_pt.y - 0.55, top_pt.z - 0.03))  # hangs in front of the arch lip
    bm = bmesh.new()
    box(bm, (top_pt + hang) / 2, (0.06, (top_pt - hang).length + 0.06, 0.06), 1,
        rot=Matrix.Rotation(math.atan2(hang.x - top_pt.x, top_pt.y - hang.y), 3, "Z"))  # bracket arm
    box(bm, hang - Vector((0, 0, 0.05)), (0.035, 0.035, 0.12), 1)  # hanger
    cone(bm, hang - Vector((0, 0, 0.2)), 0.3, 0.04, 0.22, 8, 1)  # roof
    cone(bm, hang - Vector((0, 0, 0.34)), 0.22, 0.22, 0.07, 8, 1)  # top band
    cone(bm, hang - Vector((0, 0, 0.54)), 0.2, 0.2, 0.34, 8, 0)  # glowing body
    cone(bm, hang - Vector((0, 0, 0.75)), 0.25, 0.2, 0.08, 8, 1)  # base
    make_obj(f"{A}_lantern_{k:02d}", bm, ["glow", "metal"], "lanterns", hang.copy(), "facet")

# ---------------------------------------------------------------- spots
def front_ray(X, Zi, p=radians(3)):
    """Ray through concept point (X, Zi) for an ortho camera pitched p down; image Z 0..8 spans screen v of base front..cap top."""
    top = MAIN_C.z + main_prof[-1][1]
    v = -3.4 * sin(p) + Zi / 8.0 * (top * cos(p) + 3.4 * sin(p))
    d = Vector((0, cos(p), -sin(p)))
    u = Vector((0, sin(p), cos(p)))
    return Vector((X, 0, 0)) + u * v - d * 20, d


SPOTS = [  # bvh, origin, direction, a, b, h
    (main_cap_bvh, *front_ray(0.86, 7.09), 1.4, 1.15, 0.3, 14),
    (main_cap_bvh, *front_ray(-2.67, 6.07), 0.74, 0.66, 0.2, 12),
    (main_cap_bvh, Vector((0.3, 0, 6.2)), Vector((0.9, 0.9, 0.55)), 0.9, 0.75, 0.2, 10),
    (main_cap_bvh, Vector((0.3, 0, 6.2)), Vector((-0.7, 1.0, 0.45)), 0.8, 0.7, 0.18, 10),
    (main_cap_bvh, Vector((0.3, 0, 6.2)), Vector((-0.2, 0.15, 1.0)), 0.6, 0.55, 0.15, 10),
    (main_cap_bvh, Vector((0.3, 0, 6.2)), Vector((1.0, -0.2, 0.35)), 0.55, 0.5, 0.14, 10),
    (side_bvh["02"], *front_ray(3.38, 4.1), 0.42, 0.33, 0.08, 10),
    (side_bvh["02"], Vector((2.75, -1.5, 4.0)), Vector((-0.4, 1.0, 0.6)), 0.3, 0.27, 0.06, 8),
    (side_bvh["01"], *front_ray(-3.1, 3.45), 0.33, 0.24, 0.06, 8),
    (side_bvh["01"], Vector((-2.87, -1.1, 3.4)), Vector((-0.3, 1.0, 0.7)), 0.25, 0.22, 0.05, 8),
]
for k, (bvh, o, d, a, b, h, segs) in enumerate(SPOTS, 1):
    bm = bmesh.new()
    hit, _ = spot_pad(bm, bvh, o, d, a, b, h, segs=segs)
    make_obj(f"{A}_spot_{k:02d}", bm, ["spot_cream"], "spots", hit.copy(), "smooth")

# ---------------------------------------------------------------- foliage, rocks, mini mushrooms
BUSHES = [(Vector((-3.2, 0.2, 1.05)), 0.85, 8, 1), (Vector((3.2, 0.1, 1.05)), 0.85, 8, 2),
          (Vector((-2.8, -2.65, 0.2)), 0.8, 9, 3), (Vector((2.45, -2.75, 0.2)), 0.85, 10, 4)]
for k, (c, r, n, seed) in enumerate(BUSHES, 1):
    bm = bmesh.new()
    bush(bm, c, r, n, seed)
    make_obj(f"{A}_bush_{k:02d}", bm, ["leaf"], "foliage", Vector((c.x, c.y, max(0.0, c.z - r * 0.4))), "smooth")

ROCKS = [(Vector((-3.25, -2.0, 0.0)), Vector((0.42, 0.36, 0.42)), 7), (Vector((-1.65, -3.05, 0.0)), Vector((0.24, 0.21, 0.2)), 8),
         (Vector((1.62, -3.15, 0.0)), Vector((0.42, 0.34, 0.33)), 9)]
for k, (c, s, seed) in enumerate(ROCKS, 1):
    bm = bmesh.new()
    rock(bm, c, s, seed)
    cleanup(bm)
    make_obj(f"{A}_rock_{k:02d}", bm, ["rock"], "rocks", c.copy(), "lowpoly")

MINI = [(Vector((-2.15, -3.05, 0.0)), 0.37, 0.3, 0.55, 41), (Vector((-2.6, -2.75, 0.0)), 0.24, 0.2, 0.32, 42),
        (Vector((2.17, -2.85, 0.0)), 0.27, 0.22, 0.47, 43)]
for k, (c, R, H, sh, seed) in enumerate(MINI, 1):
    bm = bmesh.new()
    lathe(bm, [(0, -0.02), (0.36 * R, -0.02), (0.3 * R, sh * 0.5), (0.32 * R, sh + 0.05), (0, sh + 0.1)], 8,
          lambda th, i, r, z, j: c + Vector((r * cos(th), r * sin(th), z)), mi=1)
    cap_piv = c + Vector((0, 0, sh))
    lathe(bm, [(r * R, (z - 0.25) * H) for r, z in mini_prof], 8, cap_fn(cap_piv, R, Matrix.Rotation(radians(6 * (-1) ** k), 3, "X"),
                                                                         ((0.04, 2, seed),), 0.0, 0.75 * H, 0.01, seed))
    cbvh = bvh_of(bm)  # stem is hidden inside the cap, rays come from above
    for o, d in ((cap_piv + Vector((0, 0, 0.1 * H)), Vector((-0.3, -1, 0.6))), (cap_piv + Vector((0, 0, 0.1 * H)), Vector((0.8, -0.5, 0.7)))):
        spot_pad(bm, cbvh, o + d.normalized() * 3, -d, R * 0.28, R * 0.24, 0.025, segs=8, mi=2, ts=(0.6, 1.0), hs=(0.75, 0.15))
    make_obj(f"{A}_minimush_{k:02d}", bm, ["cap_red", "trunk_wood", "spot_cream"], "mini_mushrooms", c.copy(), "lowpoly")

# ---------------------------------------------------------------- UVs, save
meshes = [o for o in sc.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("BUILD_OK", len(meshes), "meshes", sum(len(o.data.polygons) for o in meshes), "faces")
