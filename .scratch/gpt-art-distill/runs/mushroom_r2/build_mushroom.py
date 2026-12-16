"""Mushroom house: rebuilds mushroom.blend from an empty scene.
blender -b --factory-startup --python build_mushroom.py
"""
import math
import os
import random
from math import cos, pi, radians, sin, tan

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
A = "mushroom"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
V = lambda *a: Vector(a)
rng = random.Random(11)


# ---------------------------------------------------------------- helpers
def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    if m.node_tree is None:
        m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*rgb, 1)
    return m


M = dict(
    cap=mat("cap_red", (0.62, 0.07, 0.04)),
    spot=mat("spot_cream", (0.88, 0.78, 0.58)),
    gill=mat("gill_cream", (0.85, 0.6, 0.3)),
    wood=mat("trunk_wood", (0.8, 0.56, 0.28)),
    dark=mat("tunnel_dark", (0.05, 0.025, 0.01)),
    floor=mat("tunnel_floor", (0.55, 0.38, 0.2)),
    board=mat("sign_board", (0.08, 0.04, 0.02)),
    frame=mat("sign_frame", (0.25, 0.12, 0.05)),
    metal=mat("metal", (0.05, 0.05, 0.06)),
    glow=mat("lantern_glow", (1.0, 0.55, 0.15), 4.0),
    gold=mat("sign_glow", (1.0, 0.72, 0.12), 2.0),
    rock=mat("rock", (0.45, 0.43, 0.38)),
    leaf=mat("leaf", (0.25, 0.38, 0.08)),
)

root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLL, OBJS = {}, []


def coll(n):
    if n not in COLL:
        COLL[n] = bpy.data.collections.new(f"{A}_{n}")
        sc.collection.children.link(COLL[n])
    return COLL[n]


class Geo:
    """Accumulates verts/faces (+ material index) for one object, possibly several islands."""

    def __init__(s):
        s.v, s.f = [], []

    def add(s, verts, faces, mi=0):
        o = len(s.v)
        s.v += [Vector(v) for v in verts]
        mis = mi if isinstance(mi, list) else [mi] * len(faces)
        s.f += [(tuple(i + o for i in f), m) for f, m in zip(faces, mis)]
        return s

    def add_bm(s, bm, mi=0):
        bm.verts.index_update()
        s.add([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces],
              [f.material_index if mi is None else mi for f in bm.faces])
        bm.free()
        return s

    def bm(s):
        bm = bmesh.new()
        vs = [bm.verts.new(v) for v in s.v]
        for f, m in s.f:
            bm.faces.new([vs[i] for i in f]).material_index = m
        return bm

    def bvh(s):
        return BVHTree.FromPolygons(s.v, [f for f, _ in s.f])


def clean(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def finish(name, geo, mats, cname, pivot, sharp=35):
    bm = geo.bm() if isinstance(geo, Geo) else geo
    clean(bm)
    pivot = Vector(pivot)
    bm.transform(Matrix.Translation(-pivot))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(M[m])
    ob = bpy.data.objects.new(name, me)
    coll(cname).objects.link(ob)
    ob.location = pivot
    ob.parent = root
    me.shade_smooth()
    me.set_sharp_from_angle(angle=radians(sharp))
    OBJS.append(ob)
    return ob


def loft(rings, cap0=None, cap1=None):
    """Quad bands between closed rings; caps: a Vector (fan) or 'ngon'."""
    n = len(rings[0])
    verts = [p for r in rings for p in r]
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
             for j in range(len(rings) - 1) for i in range(n)]
    # winding consistent with the bands, so the raw mesh is already a valid manifold (boolean operands need it)
    for cap, base, flip in ((cap0, 0, True), (cap1, (len(rings) - 1) * n, False)):
        if cap is None:
            continue
        if isinstance(cap, str):
            f = tuple(base + i for i in range(n))
            faces.append(f[::-1] if flip else f)
        else:
            c = len(verts)
            verts.append(Vector(cap))
            faces += [(c, base + (i + 1) % n, base + i) if flip else (c, base + i, base + (i + 1) % n)
                      for i in range(n)]
    return verts, faces


def prism(pts, ext):
    """Extrude a closed outline (3D points) along vector ext; ngon caps (triangulated later)."""
    ext = Vector(ext)
    return loft([[Vector(p) for p in pts], [Vector(p) + ext for p in pts]], "ngon", "ngon")


def box(x0, x1, y0, y1, z0, z1):
    return prism([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, z1 - z0))


def xz(outline, y):
    return [(x, y, z) for x, z in outline]


def ring(c, r, n, z, rot=0.0, ry=None):
    return [V(c[0] + r * cos(rot + 2 * pi * i / n), c[1] + (ry or r) * sin(rot + 2 * pi * i / n), z) for i in range(n)]


def hull(points, dissolve=None):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in points]
    r = bmesh.ops.convex_hull(bm, input=vs, use_existing_faces=False)
    drop = list({g for g in r["geom_interior"] + r["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
    if dissolve:
        bmesh.ops.dissolve_limit(bm, angle_limit=radians(dissolve), verts=list(bm.verts), edges=list(bm.edges))
    return bm


def ray(bvh, o, d):
    loc, nrm, _, _ = bvh.ray_cast(Vector(o), Vector(d).normalized())
    assert loc is not None, f"ray miss {o} {d}"
    return loc, nrm.normalized()


def tube(path, radii, n, jr=0.06):
    path = [Vector(p) for p in path]
    rings = []
    for k, p in enumerate(path):
        t = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
        u = t.cross(V(0, 1, 0))
        if u.length < 1e-3:
            u = t.cross(V(1, 0, 0))
        u.normalize()
        w = t.cross(u)
        rings.append([p + (u * cos(2 * pi * i / n) + w * sin(2 * pi * i / n)) * radii[k] * (1 + rng.uniform(-jr, jr))
                      for i in range(n)])
    return loft(rings, path[0], path[-1])


# ---------------------------------------------------------------- caps, gills, spots
class Cap:
    def __init__(s, c, Rx, Ry, z0, kx, ky, peak, H, prof, rim_th, n, prof_r=None):
        """prof: (t, h/H) rows from the peak to the brim; prof_r: h/H on the +X side (blended by cos of the angle)."""
        s.c, s.Rx, s.Ry, s.z0, s.kx, s.ky = c, Rx, Ry, z0, kx, ky
        plane = s.plane
        a0 = rng.random() * 2 * pi
        pts = [V(peak[0], peak[1], plane(*peak) + H)]
        prof_r = prof_r or [hf for _, hf in prof]
        rows = [(t, hf * H, hr * H, 0.5 * (k % 2), 0.04 * H) for k, ((t, hf), hr) in enumerate(zip(prof, prof_r))]
        rr = [1 + rng.uniform(-0.035, 0.035) for _ in range(n)]
        for t, h, hr, off, jz in rows + [(1.0, rim_th, rim_th, 0, 0), (1.0, 0.0, 0.0, 0, 0), (0.8, 0.0, 0.0, 0.5, 0)]:
            for i in range(n):
                th = a0 + 2 * pi * (i + off + (rng.uniform(-0.12, 0.12) if jz else 0)) / n
                rim = V(c[0] + Rx * rr[i] * cos(th), c[1] + Ry * rr[i] * sin(th), 0)
                x = peak[0] + t * (rim.x - peak[0])
                y = peak[1] + t * (rim.y - peak[1])
                w = (1 + cos(th)) / 2
                pts.append(V(x, y, plane(x, y) + h * (1 - w) + hr * w + rng.uniform(-jz, jz)))
        s.bm = hull(pts, dissolve=3)

    def plane(s, x, y):
        return s.z0 + s.kx * (x - s.c[0]) + s.ky * (y - s.c[1])

    def gills(s, nrib, ic, irx, iry, z_in, rib, lift=0.15, t_out=0.88):
        c, Rx, Ry, plane = s.c, s.Rx, s.Ry, s.plane
        rings = [[], [], [], []]
        for i in range(2 * nrib):
            th = pi * i / nrib
            ridge = i % 2 == 0
            ox, oy = c[0] + Rx * t_out * cos(th), c[1] + Ry * t_out * sin(th)
            f = 1.0 if ridge else 0.86
            ix, iy = ic[0] + irx * f * cos(th), ic[1] + iry * f * sin(th)
            r0x, r0y = c[0] + Rx * (t_out - 0.04) * cos(th), c[1] + Ry * (t_out - 0.04) * sin(th)
            rings[0].append(V(r0x, r0y, plane(r0x, r0y) + 0.1))
            rings[1].append(V(ox, oy, plane(ox, oy) - (rib * 0.25 if ridge else -0.03)))  # lip stays behind the rim
            rings[2].append(V((ox + ix) / 2, (oy + iy) / 2, (plane(ox, oy) + z_in) / 2 + lift - (rib if ridge else 0)))
            rings[3].append(V(ix, iy, z_in - (rib * 0.5 if ridge else 0)))
        return loft(rings, V(c[0], c[1], plane(*c) + 0.1), V(ic[0], ic[1], z_in + 0.05))


def spot(bvh, o, d, a, b, rot=0.0, n=12):
    loc, N = ray(bvh, o, d)
    T1 = N.cross(V(0, 0, 1))
    if T1.length < 1e-3:
        T1 = N.cross(V(1, 0, 0))
    T1.normalize()
    T2 = N.cross(T1)
    k = max(0.3, min(1.0, a / 0.6))
    jit = [1 + rng.uniform(-0.05, 0.05) for _ in range(n)]

    def ring_at(sc_, h):
        out = []
        for i in range(n):
            ang = rot + 2 * pi * i / n
            p = loc + (T1 * cos(ang) * a + T2 * sin(ang) * b) * sc_ * jit[i]
            hit = bvh.ray_cast(p + N * 1.0, -N)[0]
            out.append((hit if hit is not None else p) + N * h)
        return out

    rings = [ring_at(1.0, -0.08 * k), ring_at(1.0, 0.05 * k), ring_at(0.7, 0.1 * k), ring_at(0.35, 0.12 * k)]
    return loft(rings, loc - N * 0.08 * k, loc + N * 0.13 * k), loc


SPOTS = []


def add_spot(bvh, o, d, a, b, rot=0.0, n=12):
    (v, f), loc = spot(bvh, o, d, a, b, rot, n)
    SPOTS.append((Geo().add(v, f), loc))


def front_ray(x, z, pitch=15, y0=0.0):
    return (x, y0 - 25, z + 25 * tan(radians(pitch))), (0, cos(radians(pitch)), -sin(radians(pitch)))


def back_ray(x, z, pitch=15):
    return (x, 25, z + 25 * tan(radians(pitch))), (0, -cos(radians(pitch)), -sin(radians(pitch)))


# ---------------------------------------------------------------- trunk (primary)
TR = [(0.0, -0.05, 3.2), (0.35, -0.05, 2.95), (0.9, -0.06, 2.55), (1.6, -0.08, 2.15), (2.4, -0.12, 1.82),
      (3.2, -0.16, 1.62), (4.0, -0.18, 1.5), (4.7, -0.15, 1.45), (5.3, -0.1, 1.52), (5.9, -0.06, 1.62)]
NT = 40
se = lambda v, pe: math.copysign(abs(v) ** (2 / pe), v)
rings = []
for z, cx, rx in TR:
    pe = 2.5 + 0.9 * max(0.0, 1 - z / 2.5)  # squarer, broader-fronted base; rounder stem higher up
    amp = 0.13 * max(0.0, 1 - z / 2.4) ** 1.5 + 0.045
    ry = rx * (0.85 + 0.1 * z / 5.9)
    rw = []
    for i in range(NT):
        th = 2 * pi * i / NT
        lobe = 0.65 * cos(5 * th + 0.7 + 0.15 * z) + 0.35 * cos(9 * th + 2.1 - 0.1 * z)
        s = (1 + amp * lobe) * (1 + rng.uniform(-0.015, 0.015))
        rw.append(V(cx + rx * s * se(cos(th), pe), ry * s * se(sin(th), pe), z))
    rings.append(rw)
trunk = Geo().add(*loft(rings, V(-0.05, 0, 0), V(-0.06, 0, 5.9)))
tbvh = trunk.bvh()


def front_y(x, z):
    loc = tbvh.ray_cast(V(x, -30, max(z, 0.02)), V(0, 1, 0))[0]
    return loc.y if loc is not None else tbvh.find_nearest(V(x, 0, max(z, 0.02)))[0].y  # beside the trunk


def side_hit(z, ang_deg, cx=-0.08):
    a = radians(ang_deg)
    o = V(cx + 10 * cos(a), 10 * sin(a), z)
    return ray(tbvh, o, V(cx, 0, z) - o)


# tunnel bore: boolean (MANIFOLD) through the trunk
XT, AT, ZS = -0.16, 0.93, 0.82
YF = front_y(XT, 1.0)
YB = YF + 2.1


def arch(xc, a, zs, zb, nseg=12):
    pts = [(xc - a, zb), (xc - a, zs)]
    pts += [(xc + a * cos(pi - pi * k / nseg), zs + a * sin(pi - pi * k / nseg)) for k in range(1, nseg)]
    return pts + [(xc + a, zs), (xc + a, zb)]


tme = bpy.data.meshes.new("tmp_trunk")
tme.from_pydata(trunk.v, [], [f for f, _ in trunk.f])
tob = bpy.data.objects.new("tmp_trunk", tme)
sc.collection.objects.link(tob)
cv, cf = prism(xz(arch(XT, AT, ZS, -0.3), -30), (0, YB + 30, 0))
cme = bpy.data.meshes.new("tmp_cut")
cme.from_pydata(cv, [], cf)
cob = bpy.data.objects.new("tmp_cut", cme)
sc.collection.objects.link(cob)
mod = tob.modifiers.new("cut", "BOOLEAN")
mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cob
bm = bmesh.new()
bm.from_object(tob, bpy.context.evaluated_depsgraph_get())
assert len(bm.faces) != len(trunk.f), "tunnel boolean did nothing"
for o, me in ((tob, tme), (cob, cme)):
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
clean(bm)
for f in bm.faces:
    c = f.calc_center_median()
    dx = abs(c.x - XT)
    f.material_index = int(dx <= AT + 0.02 and c.z <= ZS + math.sqrt(max(0.0, (AT + 0.02) ** 2 - dx * dx)) + 0.02
                           and c.y <= YB + 0.02 and c.y > YF - 0.8)
finish(f"{A}_trunk_01", bm, ["wood", "dark"], "structure", (-0.05, 0, 0))

# tunnel frame: stepped, flared rings that follow the trunk surface into the bore
FP = [(0.90, 1.25), (0.90, 0.34), (0.97, 0.30), (1.03, 0.12), (1.13, 0.09), (1.19, -0.06), (1.30, -0.10),
      (1.38, 0.0), (1.40, 0.4), (1.05, 1.25)]


def arch_path(r, nseg=12):
    pts = [(XT - r, -0.05), (XT - r, 0.4), (XT - r, ZS)]
    pts += [(XT + r * cos(pi - pi * k / nseg), ZS + r * sin(pi - pi * k / nseg)) for k in range(1, nseg)]
    return pts + [(XT + r, ZS), (XT + r, 0.4), (XT + r, -0.05)]


paths = [arch_path(r) for r, _ in FP]
frings = [[V(paths[j][k][0], front_y(paths[j][k][0], paths[j][k][1]) + FP[j][1], paths[j][k][1])
           for j in range(len(FP))] for k in range(len(paths[0]))]
fv, ff = loft(frings, "ngon", "ngon")
nF = len(FP)
fmi = [1 if (i < (len(frings) - 1) * nF and i % nF == 0) else 0 for i in range(len(ff))]
finish(f"{A}_tunnelframe_01", Geo().add(fv, ff, fmi), ["wood", "dark"], "structure", (XT, YF, 0))

yfl = front_y(XT, 0.05)
finish(f"{A}_tunnelfloor_01", Geo().add(*prism(
    [(XT - AT, YB, -0.05), (XT + AT, YB, -0.05), (XT + 1.12, yfl - 0.12, -0.05), (XT + 0.4, yfl - 0.22, -0.05),
     (XT - 0.5, yfl - 0.2, -0.05), (XT - 1.12, yfl - 0.1, -0.05)], (0, 0, 0.09))),
    ["floor"], "structure", (XT, yfl, 0))

# ---------------------------------------------------------------- main cap + gills (primary/secondary)
main = Cap(c=(0.05, 0.1), Rx=4.98, Ry=4.4, z0=4.85, kx=0.12, ky=0.03, peak=(0.3, 0.15), H=3.1,
           prof=[(0.15, 0.98), (0.3, 0.93), (0.45, 0.84), (0.6, 0.73), (0.73, 0.61), (0.84, 0.5), (0.93, 0.4),
                 (0.98, 0.3)],
           prof_r=[0.97, 0.88, 0.76, 0.63, 0.52, 0.45, 0.38, 0.28], rim_th=0.55, n=16)
capg = Geo().add_bm(main.bm, 0)
cbvh = capg.bvh()
finish(f"{A}_cap_01", capg, ["cap"], "structure", (0.01, 0.1, 4.85), sharp=30)
finish(f"{A}_gills_01", Geo().add(*main.gills(22, (-0.07, 0.0), 1.3, 1.2, 4.3, 0.12)), ["gill"], "structure",
       (-0.07, 0.0, 4.3))
add_spot(cbvh, *front_ray(0.85, 7.11, 0), 1.3, 1.05, 0.2, n=14)
add_spot(cbvh, *front_ray(-2.33, 6.1, 0), 0.68, 0.6, 0.5)
add_spot(cbvh, *back_ray(-1.2, 6.9), 0.9, 0.8, 1.0)
add_spot(cbvh, *back_ray(2.3, 6.5), 0.6, 0.55, 0.3)


# ---------------------------------------------------------------- side mushrooms (secondary)
def side_mushroom(nn, c, R, rim_z, kx, H, stem_path, stem_r, nrib, spot_xz, spot_ab):
    cap = Cap(c=c, Rx=R, Ry=R * 0.94, z0=rim_z, kx=kx, ky=0.0, peak=(c[0] + 0.05 * R, c[1]), H=H,
              prof=[(0.35, 0.93), (0.6, 0.78), (0.8, 0.58), (0.93, 0.38)], rim_th=0.22 * H, n=11)
    g = Geo().add_bm(cap.bm, 0)
    bvh = g.bvh()
    finish(f"{A}_cap_{nn}", g, ["cap"], "side_mushrooms", (c[0], c[1], rim_z), sharp=30)
    top = Vector(stem_path[0])
    finish(f"{A}_gills_{nn}", Geo().add(*cap.gills(nrib, (top.x, top.y), stem_r[0] * 0.92, stem_r[0] * 0.92,
                                                    rim_z - 0.25 * H, 0.06 * H, lift=0.08 * H)),
           ["gill"], "side_mushrooms", (top.x, top.y, rim_z - 0.25 * H))
    finish(f"{A}_stem_{nn}", Geo().add(*tube(stem_path, stem_r, 12)), ["wood"], "side_mushrooms", stem_path[-1])
    add_spot(bvh, *front_ray(*spot_xz), *spot_ab, 0.4, n=10)


side_mushroom("03", (2.9, -0.2), 1.7, 3.0, -0.05, 1.9,
              [(2.75, -0.2, 3.4), (2.68, -0.2, 2.7), (2.4, -0.15, 2.3), (1.95, -0.1, 2.05), (1.5, -0.05, 1.95)],
              [0.5, 0.52, 0.56, 0.62, 0.66], 14, (3.6, 4.3), (0.48, 0.38))
side_mushroom("02", (-3.0, -0.3), 1.12, 2.65, 0.15, 1.2,
              [(-2.8, -0.3, 3.0), (-2.75, -0.3, 2.4), (-2.55, -0.25, 2.05), (-2.25, -0.2, 1.85), (-1.9, -0.15, 1.75)],
              [0.36, 0.37, 0.4, 0.46, 0.5], 11, (-3.3, 3.55), (0.4, 0.3))


# ---------------------------------------------------------------- minis, rocks, bushes (tertiary)
def mini(nn, x, R, top, back_off, lean=0.04, ang=None):
    if ang is None:
        y = front_y(x, 0.2) - back_off
    else:  # around the back: stand just off the trunk surface hit at this angle
        p, nrm = side_hit(0.2, ang)
        x, y = p.x + nrm.x * back_off, p.y + nrm.y * back_off
    rim = top * 0.66
    cx = x + lean
    cap = Cap(c=(cx, y), Rx=R, Ry=R * 0.95, z0=rim, kx=0.08, ky=0.0, peak=(cx, y), H=top - rim,
              prof=[(0.4, 0.9), (0.75, 0.6)], rim_th=0.25 * (top - rim), n=8)
    for f in cap.bm.faces:
        f.material_index = int(f.normal.z < -0.7)
    g = Geo().add_bm(cap.bm, None)
    bvh = g.bvh()
    finish(f"{A}_minicap_{nn}", g, ["cap", "gill"], "props", (cx, y, rim), sharp=30)
    finish(f"{A}_ministem_{nn}", Geo().add(*tube([(x, y, -0.05), (x + lean * 0.3, y, rim * 0.5), (cx, y, rim + 0.05)],
                                                 [R * 0.42, R * 0.36, R * 0.33], 8, jr=0.03)),
           ["wood"], "props", (x, y, 0))
    return bvh, y


b, y = mini("01", -2.18, 0.37, 0.91, 0.25)
add_spot(b, *front_ray(-2.22, 0.86, 30, y), 0.1, 0.08, n=8)
add_spot(b, *front_ray(-2.02, 0.74, 30, y), 0.07, 0.06, n=8)
b, y = mini("02", -2.62, 0.24, 0.56, 0.18, lean=-0.03)
add_spot(b, *front_ray(-2.6, 0.52, 30, y), 0.06, 0.05, n=8)
mini("04", 0, 0.32, 0.8, 0.3, lean=-0.04, ang=125)
b, y = mini("03", 2.18, 0.28, 0.72, 0.25, lean=0.03)
add_spot(b, *front_ray(2.22, 0.66, 30, y), 0.08, 0.06, n=8)


def rock(nn, x, w, h, d, back_off, ang=None):
    if ang is None:
        y = front_y(x, 0.2) - back_off
    else:  # around the back: sit on the trunk surface hit at this angle
        p, nrm = side_hit(0.2, ang)
        x, y = p.x + nrm.x * back_off, p.y + nrm.y * back_off
    pts = []
    for i in range(16):
        u, v = rng.uniform(0, 2 * pi), rng.uniform(-1, 1)
        r = math.sqrt(1 - v * v)
        pts.append(V(x + w / 2 * r * cos(u) * rng.uniform(0.8, 1.0), y + d / 2 * r * sin(u) * rng.uniform(0.8, 1.0),
                     h / 2 - 0.08 + h / 2 * v * (0.75 if v > 0 else 1.0)))
    finish(f"{A}_rock_{nn}", hull(pts, dissolve=12), ["rock"], "props", (x, y, 0), sharp=35)


rock("01", -3.3, 0.7, 0.8, 0.6, 0.05)
rock("02", -1.82, 0.45, 0.4, 0.4, 0.3)
rock("03", 1.68, 0.55, 0.5, 0.5, 0.2)
rock("04", 2.02, 0.16, 0.12, 0.14, 0.45)
rock("05", 1.9, 0.12, 0.1, 0.12, 0.55)
rock("06", 0, 0.7, 0.6, 0.6, 0.1, ang=115)
rock("07", 0, 0.4, 0.35, 0.4, 0.2, ang=40)


def leaf(geo, base, d, L, up=V(0, 0, 1)):
    d = d.normalized()
    side = d.cross(up)
    if side.length < 1e-3:
        side = V(1, 0, 0)
    side.normalize()
    nrm = side.cross(d).normalized()
    if nrm.z < 0:
        nrm = -nrm
    tip = base + d * L - nrm * L * 0.15
    mid = base + d * L * 0.45
    W, T = L * 0.5, L * 0.2
    geo.add([base, mid + side * W, tip, mid - side * W, mid + nrm * T, mid - nrm * T],
            [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)])


def bush(nn, loc, out, n, L):
    """Rounded leafy clump: a faceted core tucked into the trunk, leaves radiating from its outer half."""
    g = Geo()
    out = Vector(out).normalized()
    r = L * 0.55
    core = Vector(loc) + out * r * 0.6
    pts = []
    for _ in range(14):
        u, v = rng.uniform(0, 2 * pi), rng.uniform(-1, 1)
        s = math.sqrt(1 - v * v)
        pts.append(core + V(s * cos(u) * r, s * sin(u) * r, v * r * 0.75) * rng.uniform(0.85, 1.0))
    g.add_bm(hull(pts, dissolve=10), 0)
    for _ in range(n):
        d = (out + V(rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8), rng.uniform(0.0, 0.8))).normalized()
        leaf(g, core + d * r * 0.4, d, L * rng.uniform(0.8, 1.15))
    finish(f"{A}_bush_{nn}", g, ["leaf"], "foliage", loc, sharp=40)


# (name, z, angle of the trunk hit, leaves, leaf length, outward bias): concept puts them at the base corners and mid-sides
for nn, z, ang, n, L, out in (("01", 0.45, -128, 16, 0.6, (-0.8, -0.7, 0.3)), ("02", 1.35, -168, 16, 0.8, (-1, -0.3, 0.3)),
                              ("03", 1.4, -15, 16, 0.8, (1, -0.3, 0.3)), ("04", 0.4, -55, 16, 0.6, (0.6, -0.8, 0.3)),
                              ("05", 0.12, -108, 8, 0.4, (-0.3, -1, 0.4)), ("06", 0.35, 70, 12, 0.55, None),
                              ("07", 0.35, 160, 12, 0.55, None), ("08", 0.3, -38, 12, 0.55, (1, -0.5, 0.3))):
    p, nrm = side_hit(z, ang)
    nrm.z = max(nrm.z, 0.1)
    bush(nn, p, out or nrm, n, L)

for i, (g, loc) in enumerate(SPOTS, 1):
    finish(f"{A}_spot_{i:02d}", g, ["spot"], "spots", loc, sharp=40)

# ---------------------------------------------------------------- sign (tertiary)
ys = [front_y(-1.32 + 2.33 * i / 7, 2.13 + 1.62 * j / 5) for i in range(8) for j in range(6)]
SB, SF = max(ys) + 0.03, min(ys) - 0.1  # back (buried) and front of the boards
up_arc = [(0.78 - 1.88 * k / 6, 3.55 + 0.17 * (1 - ((0.78 - 1.88 * k / 6 + 0.16) / 0.94) ** 2)) for k in range(7)]
finish(f"{A}_signboard_01", Geo().add(*prism(xz([(-1.10, 2.98), (0.78, 2.98)] + up_arc, SB), (0, SF - SB, 0))),
       ["board"], "sign", (-0.16, SB, 2.98))
finish(f"{A}_signboard_02", Geo().add(*box(-1.27, 0.96, SF, SB, 2.18, 2.95)), ["board"], "sign", (-0.16, SB, 2.18))
fr = Geo()
fr.add(*box(-1.17, -1.05, SF - 0.05, SB, 2.92, 3.62))
fr.add(*box(0.73, 0.85, SF - 0.05, SB, 2.92, 3.62))
band = [(x, z + 0.07) for x, z in up_arc] + [(x, z - 0.05) for x, z in reversed(up_arc)]
fr.add(*prism(xz(band, SB), (0, SF - 0.05 - SB, 0)))
finish(f"{A}_signframe_01", fr, ["frame"], "sign", (-0.16, SB, 2.92))
fr = Geo()
fr.add(*box(-1.33, 1.02, SF - 0.05, SB, 2.88, 3.0))
fr.add(*box(-1.33, 1.02, SF - 0.2, SB, 2.12, 2.25))
fr.add(*box(-1.33, -1.21, SF - 0.05, SB, 2.14, 2.98))
fr.add(*box(0.90, 1.02, SF - 0.05, SB, 2.14, 2.98))
finish(f"{A}_signframe_02", fr, ["frame"], "sign", (-0.16, SB, 2.12))
for i, (x, z) in enumerate([(-1.27, 2.185), (0.96, 2.185), (-1.27, 2.94), (0.96, 2.94), (-1.11, 3.0), (0.79, 3.0)], 1):
    yb = SF - (0.2 if z < 2.5 else 0.05)
    finish(f"{A}_signbolt_{i:02d}", Geo().add(*prism([(x + 0.045 * cos(a), yb + 0.01, z + 0.045 * sin(a))
                                                      for a in (2 * pi * k / 6 for k in range(6))], (0, -0.05, 0))),
           ["metal"], "sign", (x, yb, z))
icon = [(-0.13 + 0.2 * cos(pi * k / 8), 3.27 + 0.2 * sin(pi * k / 8)) for k in range(9)]
icon += [(-0.20, 3.27), (-0.21, 3.06), (-0.05, 3.06), (-0.06, 3.27)]
finish(f"{A}_signicon_01", Geo().add(*prism(xz(icon, SF + 0.01), (0, -0.05, 0))), ["spot"], "sign", (-0.13, SF, 3.06))
hg = [(-0.91, 2.76), (-0.63, 2.76), (-0.63, 2.72), (-0.68, 2.72), (-0.75, 2.58), (-0.68, 2.42), (-0.63, 2.42),
      (-0.63, 2.38), (-0.91, 2.38), (-0.91, 2.42), (-0.86, 2.42), (-0.79, 2.58), (-0.86, 2.72), (-0.91, 2.72)]
finish(f"{A}_signicon_02", Geo().add(*prism(xz(hg, SF + 0.01), (0, -0.05, 0))), ["gold"], "sign", (-0.77, SF, 2.38))
for i, x in enumerate((-0.48, -0.22, 0.04, 0.30), 1):
    finish(f"{A}_signdash_{i:02d}", Geo().add(*box(x - 0.09, x + 0.09, SF - 0.04, SF + 0.01, 2.53, 2.59)),
           ["gold"], "sign", (x, SF, 2.53))

# ---------------------------------------------------------------- lanterns (tertiary)
for i, xl in enumerate((XT - 0.81, XT + 0.83), 1):
    yl = SF - 0.14
    g = Geo()
    g.add(*box(xl - 0.025, xl + 0.025, yl - 0.025, yl + 0.025, 1.98, 2.15))   # hanger rod (into the rail)
    g.add(*loft([ring((xl, yl), 0.2, 6, 1.89, pi / 6), ring((xl, yl), 0.2, 6, 1.93, pi / 6),
                 ring((xl, yl), 0.07, 6, 2.03, pi / 6)], "ngon", "ngon"))     # roof
    g.add(*loft([ring((xl, yl), 0.1, 6, 1.38, pi / 6), ring((xl, yl), 0.19, 6, 1.46, pi / 6),
                 ring((xl, yl), 0.19, 6, 1.52, pi / 6)], "ngon", "ngon"))     # base
    for p in ring((xl, yl), 0.155, 6, 0, pi / 6):
        g.add(*box(p.x - 0.018, p.x + 0.018, p.y - 0.018, p.y + 0.018, 1.5, 1.91))  # posts
    finish(f"{A}_lantern_{i:02d}", g, ["metal"], "lanterns", (xl, yl, 2.15), sharp=40)
    finish(f"{A}_lanternglass_{i:02d}", Geo().add(*loft([ring((xl, yl), 0.14, 6, 1.5, pi / 6),
                                                         ring((xl, yl), 0.15, 6, 1.7, pi / 6),
                                                         ring((xl, yl), 0.14, 6, 1.91, pi / 6)], "ngon", "ngon")),
           ["glow"], "lanterns", (xl, yl, 1.5), sharp=40)

# ---------------------------------------------------------------- UVs, save
for o in OBJS:
    o.select_set(True)
bpy.context.view_layer.objects.active = OBJS[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in OBJS)
print(f"BUILD objects={len(OBJS)} tris={tris}")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
