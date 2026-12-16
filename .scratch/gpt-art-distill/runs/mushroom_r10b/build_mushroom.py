"""Mushroom house: rebuilds the whole asset from an empty scene and saves mushroom.blend.

blender -b --factory-startup --python build_mushroom.py -- <run_dir>
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

V = Vector
A = "mushroom"
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RUN = os.path.abspath(argv[0]) if argv else os.path.dirname(os.path.abspath(__file__))

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 4, axis)


def lerp(a, b, t):
    return a + (b - a) * t


def interp(table, x):
    """Piecewise linear over sorted (x, y) pairs, clamped."""
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return lerp(y0, y1, (x - x0) / (x1 - x0))
    return table[-1][1]


# ---------------------------------------------------------------- materials
MATS = {}


def mat(name, col, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*col, 1)
    nodes = m.node_tree.nodes if m.node_tree else None
    b = nodes.get("Principled BSDF") if nodes else None
    if b:
        b.inputs["Base Color"].default_value = (*col, 1)
        b.inputs["Roughness"].default_value = 0.85
        if emit:
            b.inputs["Emission Color"].default_value = (*col, 1)
            b.inputs["Emission Strength"].default_value = emit
    MATS[name] = m


mat("cap", (0.78, 0.16, 0.11))
mat("cream", (0.93, 0.84, 0.66))
mat("trunk", (0.90, 0.74, 0.48))
mat("tunnel", (0.10, 0.06, 0.03))
mat("board", (0.24, 0.14, 0.08))
mat("wood", (0.45, 0.27, 0.13))
mat("metal", (0.22, 0.22, 0.25))
mat("glow", (1.0, 0.72, 0.28), emit=4.0)
mat("gold", (0.92, 0.70, 0.20))
mat("rock", (0.72, 0.70, 0.64))
mat("leaf", (0.45, 0.58, 0.20))

# ---------------------------------------------------------------- scene structure
ROOT = bpy.data.objects.new(f"{A}_root", None)
bpy.context.scene.collection.objects.link(ROOT)
COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(f"{A}_{name}")
        bpy.context.scene.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


class Geo:
    """Accumulates quads/tris (closed islands) with per-face material index."""

    def __init__(s):
        s.v, s.f, s.m = [], [], []

    def vert(s, p):
        s.v.append(V(p))
        return len(s.v) - 1

    def grid(s, rings, mi=0, pole0=None, pole1=None, wrap=False):
        n = len(rings[0])
        idx = [[s.vert(p) for p in r] for r in rings]
        pairs = list(zip(idx, idx[1:])) + ([(idx[-1], idx[0])] if wrap else [])
        for a, b in pairs:
            for j in range(n):
                s.f.append((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))
                s.m.append(mi)
        if pole0 is not None:
            c = s.vert(pole0)
            for j in range(n):
                s.f.append((c, idx[0][(j + 1) % n], idx[0][j]))
                s.m.append(mi)
        if pole1 is not None:
            c = s.vert(pole1)
            for j in range(n):
                s.f.append((c, idx[-1][j], idx[-1][(j + 1) % n]))
                s.m.append(mi)

    def box(s, corners_fn, mi=0):
        """corners_fn(i, j, k) -> world point for the 8 corners (i,j,k in 0/1)."""
        bot = [corners_fn(0, 0, 0), corners_fn(1, 0, 0), corners_fn(1, 1, 0), corners_fn(0, 1, 0)]
        top = [corners_fn(0, 0, 1), corners_fn(1, 0, 1), corners_fn(1, 1, 1), corners_fn(0, 1, 1)]
        idx = [s.vert(p) for p in bot + top]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            s.f.append(tuple(idx[i] for i in f))
            s.m.append(mi)


def cleanup(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


def make_obj(name, g, mats, shade, pivot, group):
    pivot = V(pivot)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p - pivot) for p in g.v], [], g.f)
    for i, p in enumerate(me.polygons):
        p.material_index = g.m[i]
    for mt in mats:
        me.materials.append(MATS[mt])
    cleanup(me)
    ob = bpy.data.objects.new(name, me)
    coll(group).objects.link(ob)
    ob.location = pivot
    ob.parent = ROOT
    set_shading(me, shade)
    return ob


def set_shading(me, shade):
    me.shade_smooth()
    if shade != "smooth":
        me.set_sharp_from_angle(angle=math.radians(shade))


def world_bvh(ob):
    bpy.context.view_layer.update()
    mw = ob.matrix_world
    return BVHTree.FromPolygons([mw @ v.co for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])


def hit(bvh, origin, direction):
    loc, nrm, _, _ = bvh.ray_cast(V(origin), V(direction).normalized())
    assert loc is not None, f"raycast missed from {origin} dir {direction}"
    return loc, nrm


# ---------------------------------------------------------------- caps and gills
def make_cap_profile(t, H, rim, under):
    """Inner (underside) profile z(rho) used by both the cap shell and its gills."""
    pts = [(r, k * t) for r, k in rim if r < 0.9] + [(r, k * H) for r, k in under]
    return sorted(pts)


def wobble(seed):
    """Radial wobble (factor) and unit rim-height wave, shared by a cap and its gills."""
    rng = random.Random(seed * 7 + 1)
    ph = [rng.uniform(0, 6.28) for _ in range(5)]
    wob = lambda th: 1 + 0.035 * math.sin(2 * th + ph[0]) + 0.025 * math.sin(3 * th + ph[1]) + 0.012 * math.sin(5 * th + ph[2])
    wav = lambda th: 0.6 * math.sin(2 * th + ph[3]) + 0.4 * math.sin(3 * th + ph[4])
    return wob, wav


def cap_geo(g, M, R, H, t, nseg, p_fn, skew, ds, top_rhos, rim, under, seed, jit, wave=0.0, mi=0, offset=True):
    rng = random.Random(seed)
    wob, wav = wobble(seed)

    def pt(rho, z, th):
        r = rho * R * wob(th)
        z += wave * rho ** 1.5 * wav(th)
        p = V((r * math.cos(th) + skew * max(z, 0) / H, r * math.sin(th) * ds, z))
        p += V((rng.uniform(-jit, jit), rng.uniform(-jit, jit), rng.uniform(-jit, jit) * 0.6))
        return M @ p

    ths = [2 * math.pi * j / nseg for j in range(nseg)]
    edge, base = rim[0][0], rim[0][1] * t  # the dome lands on the top of the rim roll
    rings = []
    for k, rho in enumerate(top_rhos):
        sh = math.pi / nseg * (k % 2) * offset  # alternate rings offset half a segment: large irregular facets, not bands
        rings.append([pt(rho, base + (H - base) * (1 - (rho / edge) ** p_fn(th + sh)), th + sh) for th in ths])
    for rho, k in rim:
        rings.append([pt(rho, k * t, th) for th in ths])
    for rho, k in under[:-1]:
        rings.append([pt(rho, k * H, th) for th in ths])
    apex = M @ V((skew, 0, H))
    bottom = M @ V((0, 0, under[-1][1] * H))
    g.grid(rings, mi, pole0=apex, pole1=bottom)


RIB_WIDE = (0.0, 0.7, 1.0, 1.0, 0.7)  # thick blade with a broad rounded crest, narrow gap between blades
RIB_SMALL = (0.0, 0.8, 1.0, 0.8)


def gills_geo(g, M, R, ds, prof, rho_in, z_in, rho_out, z_out, deps, nG, seed, wobs, wave, RIB, mi=0):
    """Closed ribbed annulus: bottom = rounded radial fins (visible), top = buried in the cap underside.
    deps = fin depth at the inner, middle and outer station."""
    rng = random.Random(seed)
    wob, wav = wobs
    eps = (z_out - interp(prof, rho_out)) * -1.0  # how far the valley sits below the cap underside
    n = nG * len(RIB)
    fr = (0.0, 0.5, 1.0) if len(deps) == 3 else (0.0, 0.25, 0.55, 1.0)  # 4 stations: fins stay flat until past the trunk
    loop = [("bot", lerp(rho_in, rho_out, f), f, d) for f, d in zip(fr, deps)]
    loop.append(("top", rho_out, 1.0, 0))
    loop.append(("top", rho_in, 0.0, 0))
    jit = [rng.uniform(0.94, 1.06) for _ in range(nG)]
    rings = []
    for kind, rho, f, dep in loop:
        ring = []
        for j in range(n):
            th = 2 * math.pi * j / n
            gi, ph = divmod(j, len(RIB))
            if kind == "bot":
                z = lerp(z_in, z_out, f) - dep * jit[gi] * RIB[ph] * (1.0 if ph != 2 else 0.97)
            elif f:
                z = interp(prof, rho) + eps * 0.9  # outer top edge buried in the cap
            else:
                z = z_in * 0.6  # inner top edge buried in the trunk/stem: no tall hidden wall up into the cap
            z += wave * rho ** 1.5 * wav(th)
            r = rho * R * wob(th)
            ring.append(M @ V((r * math.cos(th), r * math.sin(th) * ds, z)))
        rings.append(ring)
    # sweep: the profile loop is closed (wrap) and so is the angle; transpose to rings around the axis
    g.grid(rings, mi, wrap=True)


# heavy rolled lip (in units of t): a half-torus around the edge, then curling back up under the cap
# a rounded band, short enough that the cap reads as a dome rather than a pill with a tall vertical side
RIM = [(0.93, 0.36), (0.975, 0.25), (1.0, 0.0), (0.985, -0.25), (0.94, -0.42), (0.885, -0.45), (0.855, -0.3), (0.75, -0.08)]
RIM_SMALL = [(0.97, 0.4), (1.0, 0.0), (0.98, -0.4), (0.93, -0.6), (0.88, -0.45), (0.86, -0.3), (0.75, -0.08)]  # same roll, fewer loops


def mushroom_cap(name, center, tilt, R, H, t, nseg, p_fn, skew, ds, top_rhos, under, seed, jit, gill, wave,
                 rim=RIM, rib=RIB_WIDE, gout=(0.885, -0.5), facets=True):
    M = Matrix.Translation(V(center)) @ tilt
    g = Geo()
    cap_geo(g, M, R, H, t, nseg, p_fn, skew, ds, top_rhos, rim, under, seed, jit, wave, offset=facets)
    # the dome's planes are shallow (large cap, many segments), so they need a low split angle to read as facets
    cap = make_obj(f"{A}_{name}_cap_01", g, ["cap"], 12 if facets else 30, center, "caps")
    # the rolled lip and underside stay smooth: planes read on the dome, the rim reads round
    # vertex order = rings (top, rim, under) then apex, bottom pole; the last two top rings blend into the roll,
    # so no crease runs along the widest line
    first_soft = (len(top_rhos) - 2) * nseg
    apex = (len(top_rhos) + len(rim) + len(under) - 1) * nseg
    assert len(cap.data.vertices) == apex + 2, "cap vertex order changed"
    low = [first_soft <= i != apex for i in range(len(cap.data.vertices))]
    for e in cap.data.edges:
        if low[e.vertices[0]] and low[e.vertices[1]]:
            e.use_edge_sharp = False
    prof = make_cap_profile(t, H, rim, under)
    gg = Geo()
    rho_in, z_in, deps, nG = gill
    # gill outer edge meets the curled-under lip, so lip and fins read as one underside
    gills_geo(gg, M, R, ds, prof, rho_in, z_in, gout[0], gout[1] * t, deps, nG, seed + 1, wobble(seed), wave, rib)
    gl = make_obj(f"{A}_{name}_gills_01", gg, ["cream"], "smooth", center, "gills")
    return cap, gl, M


# ---------------------------------------------------------------- tubes (stems)
def catmull(pts, n):
    out = []
    P = [pts[0] * 2 - pts[1]] + list(pts) + [pts[-1] * 2 - pts[-2]]
    segs = len(pts) - 1
    for i in range(segs * n + 1):
        u = i / n
        k = min(int(u), segs - 1)
        t = u - k
        p0, p1, p2, p3 = P[k], P[k + 1], P[k + 2], P[k + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return out


def tube_geo(g, path, radii, nseg, seed, groove=0.0, mi=0):
    rng = random.Random(seed)
    pts = [V(p) for p in path]
    T = [(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(len(pts))]
    N = T[0].orthogonal().normalized()
    rings = []
    for i, p in enumerate(pts):
        if i:
            N = (N - T[i] * N.dot(T[i])).normalized()
        B = T[i].cross(N)
        ring = []
        for j in range(nseg):
            a = 2 * math.pi * j / nseg
            r = radii[i] * (1 + groove * math.cos(a * 6 + i * 0.4) + rng.uniform(-0.03, 0.03))
            ring.append(p + (N * math.cos(a) + B * math.sin(a)) * r)
        rings.append(ring)
    g.grid(rings, mi, pole0=pts[0] - T[0] * radii[0] * 0.4, pole1=pts[-1] + T[-1] * radii[-1] * 0.3)


# ---------------------------------------------------------------- raised pads (spots)
def pad_geo(g, bvh, origin, direction, R, aspect, h, nseg, spin=0.0, mi=0):
    c, n = hit(bvh, origin, direction)
    u = n.cross(V((0, 0, 1)))
    if u.length < 1e-3:
        u = V((1, 0, 0))
    u = u.normalized()
    u, v = (u * math.cos(spin) + n.cross(u) * math.sin(spin)), (n.cross(u) * math.cos(spin) - u * math.sin(spin))
    # sample the faceted cap under the pad, then fit a smooth quadratic so the pad outline stays clean
    RINGS = ((0.62, 1.0), (1.0, 0.15), (0.96, -1.0))  # domed top, one rounded edge loop sloping into the cap
    xy = [[(math.cos(2 * math.pi * j / nseg) * aspect * R * s, math.sin(2 * math.pi * j / nseg) * R * s) for j in range(nseg)] for s, _ in RINGS]
    samples = [(x, y, (hit(bvh, c + u * x + v * y + n * 3.0, -n)[0] - c).dot(n)) for ring in xy for x, y in ring]
    samples.append((0.0, 0.0, 0.0))
    Amat = np.array([[1, x, y, x * x, x * y, y * y] for x, y, _ in samples])
    coef = np.linalg.lstsq(Amat, np.array([s for _, _, s in samples]), rcond=None)[0]

    def S(x, y):
        return float(coef @ np.array([1, x, y, x * x, x * y, y * y]))

    rim_res = [s - S(x, y) for x, y, s in samples[nseg:2 * nseg]]
    off = max(0.0, max(rim_res))  # lift so no facet pokes through the pad edge
    rings = [[c + u * x + v * y + n * (S(x, y) + (off if k > 0 else 0.0) + k * h) for x, y in ring] for ring, (_, k) in zip(xy, RINGS)]
    g.grid(rings, mi, pole0=c + n * (S(0, 0) + off + h * 1.06), pole1=c + n * (S(0, 0) - h * 1.0))
    return c


# ---------------------------------------------------------------- planar extrusions (sign parts)
class Plane:
    def __init__(s, origin, U, Vv):
        s.O, s.U, s.V = V(origin), V(U).normalized(), V(Vv).normalized()
        s.N = s.U.cross(s.V).normalized()  # front-facing

    def p(s, u, v, n):
        return s.O + s.U * u + s.V * v + s.N * n


def slab(g, P, outline, n0, n1, mi=0, chamfer=0.025):
    """Extrude a star-shaped outline (u, v list) from n0 (back) to n1 (front) with a chamfered front edge."""
    cu = sum(q[0] for q in outline) / len(outline)
    cv = sum(q[1] for q in outline) / len(outline)
    inset = [(lerp(u, cu, chamfer * 2), lerp(v, cv, chamfer * 2)) for u, v in outline]
    rings = [[P.p(u, v, n0) for u, v in outline], [P.p(u, v, n1 - chamfer) for u, v in outline], [P.p(u, v, n1) for u, v in inset]]
    g.grid(rings, mi, pole0=P.p(cu, cv, n0), pole1=P.p(cu, cv, n1))


def rect(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


# ================================================================ TRUNK
TRUNK_C = V((-0.15, 0.0))
TRUNK_DS = 0.94
# S-curve: a rounded convex foot tucking under into the ground, a concave sweep up to the neck (concept half-widths,
# notes section 2), then a collar flaring into the gills; loops denser where it bends most
TRUNK_PROF = [(-0.08, 3.3), (0.12, 3.55), (0.35, 3.55), (0.65, 3.45), (1.0, 3.27), (1.4, 3.04), (1.85, 2.8), (2.35, 2.56),
              (2.9, 2.35), (3.5, 2.17), (4.4, 1.9), (4.95, 2.1), (5.3, 2.6), (5.6, 3.0)]
TRUNK_Z = [z for z, _ in TRUNK_PROF]
TRUNK_SEG = 40
# root buttresses: (centre angle deg, amplitude as a fraction of radius, angular sigma deg); the first two frame the door
LOBES = [(232, 0.45, 19), (308, 0.43, 18), (10, 0.32, 17), (55, 0.26, 14), (98, 0.3, 15), (140, 0.24, 14),
         (184, 0.32, 17)]
GROOVES = (1, 5, 8, 12, 17, 21, 24, 28, 33, 37)  # vertex columns inset into long vertical grooves, uneven spacing


def angdiff(a, b):
    return (a - b + 180) % 360 - 180


def trunk_radius(z, th):
    base = interp(TRUNK_PROF, z)
    fade = max(0.0, 1 - z / 3.2) ** 2.0  # buttresses swell fast near the ground: a concave root flare
    deg = math.degrees(th)
    lobes = sum(a * math.exp(-0.5 * (angdiff(deg, c) / s) ** 2) for c, a, s in LOBES)
    return base * (1 + fade * lobes)


def trunk_geo():
    g = Geo()
    rng = random.Random(11)
    rings = []
    for z in TRUNK_Z:
        ring = []
        for j in range(TRUNK_SEG):
            th = 2 * math.pi * j / TRUNK_SEG
            groove = (0.08 + 0.05 * (j % 3) / 2) * min(1.0, (z + 0.08) / 0.5) * min(1.0, max(0.0, (5.6 - z) / 0.7)) if j in GROOVES else 0.0
            r = trunk_radius(z, th) * (1 - groove + rng.uniform(-0.012, 0.012))
            ring.append(V((TRUNK_C.x + r * math.cos(th), TRUNK_C.y + r * math.sin(th) * TRUNK_DS, z)))
        rings.append(ring)
    g.grid(rings, 0, pole0=V((TRUNK_C.x, TRUNK_C.y, TRUNK_Z[0])), pole1=V((TRUNK_C.x, TRUNK_C.y, 5.75)))
    return g


trunk = make_obj(f"{A}_trunk_01", trunk_geo(), ["trunk", "tunnel"], "smooth", (TRUNK_C.x, TRUNK_C.y, 0), "trunk")
trunk_bvh0 = world_bvh(trunk)

# ---- tunnel: stepped round-arch cutters; each ring's back follows the trunk face at a fixed depth
TUN_X = -0.17
# half-width, top z, depth behind the surface at the crown, back-end taper, floor z: three receding rings, then the tunnel.
# Floors sit at ground level, so the trunk's own base skin is the threshold and tunnel floor.
TUN_STEPS = [(1.7, 2.62, 0.25, 1, 0.0), (1.42, 2.4, 0.52, 1, 0.01), (1.18, 2.2, 0.8, 1, 0.02), (0.98, 2.04, 4.3, 0.5, 0.03)]


def arch_outline(hw, top, floor, n=14, p=2.8):
    """Half-superellipse arch springing from the floor: full round shoulders (not pointed), no straight jambs."""
    pts = []
    for k in range(n + 1):
        c, s = math.cos(math.pi * k / n), math.sin(math.pi * k / n)
        pts.append((TUN_X - hw * math.copysign(abs(c) ** (2 / p), c), floor + (top - floor) * s ** (2 / p)))
    return pts


def cutter(hw, top, depth, taper, floor):
    """Arch prism from far in front to `depth` behind the trunk face; the back end shrinks by `taper` so the tunnel recedes.
    Each ring's back follows the curved trunk surface point by point, so the steps read carved into the bell, not a flat plate."""
    out = arch_outline(hw, top, floor)
    front = [V((x, -9.0, z)) for x, z in out]
    surf = lambda x, z: hit(trunk_bvh0, (x, -12.0, max(z, 0.02)), (0, 1, 0))[0].y
    mid = [V((x, surf(x, z) + 0.05, z)) for x, z in out]
    back = [V((TUN_X + (x - TUN_X) * taper, surf(x, z) + depth, floor + (z - floor) * taper)) for x, z in out]
    g = Geo()
    cz = sum(z for _, z in out) / len(out)
    rings = [front, mid, back] if taper != 1 else [front, back]
    g.grid(rings, 0, pole0=V((TUN_X, -9.0, cz)), pole1=V((TUN_X, sum(p.y for p in back) / len(back), floor + (cz - floor) * taper)))
    me = bpy.data.meshes.new("cutter")
    me.from_pydata([tuple(p) for p in g.v], [], g.f)
    cleanup(me)
    ob = bpy.data.objects.new("cutter", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def boolean_diff(ob, cut):
    bpy.context.view_layer.update()
    n0 = len(ob.data.vertices)
    md = ob.modifiers.new("cut", "BOOLEAN")
    md.operation = "DIFFERENCE"
    md.solver = "MANIFOLD"
    md.object = cut
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(md)
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    assert len(me.vertices) != n0, f"boolean on {ob.name} changed nothing"
    cleanup(me)


cutters = [cutter(*s) for s in TUN_STEPS]
for c in cutters:
    boolean_diff(trunk, c)
inner_bvh = world_bvh(cutters[-1])
me = trunk.data
me.materials.clear()
me.materials.append(MATS["trunk"])
me.materials.append(MATS["tunnel"])
mw = trunk.matrix_world
for p in me.polygons:
    loc, _, _, dist = inner_bvh.find_nearest(mw @ p.center)
    p.material_index = 1 if dist is not None and dist < 0.01 else 0
for c in cutters:
    bpy.data.objects.remove(c, do_unlink=True)
set_shading(me, 45)  # ring steps keep crisp edges; lobes and grooves stay smooth
trunk_bvh = world_bvh(trunk)

# ================================================================ CAPS
cap_main, gills_main, M_main = mushroom_cap(
    "main", (0.0, 0.1, 6.45), rot("Y", -7) @ rot("X", -10), R=6.3, H=3.45, t=1.5, nseg=26,
    p_fn=lambda th: 2.1 + 0.3 * math.cos(th), skew=1.1, ds=0.95,
    top_rhos=[0.12, 0.25, 0.38, 0.5, 0.7, 0.85], under=[(0.45, 0.17), (0.0, 0.28)],
    # 14 broad fins, deepest near the trunk and shallow under the lip, so the side caps clear them
    seed=3, jit=0.05, gill=(0.23, -2.0, (0.45, 0.55, 0.3, 0.1), 14), wave=0.2)

# side caps face out and a little toward the viewer, so their gills show like the main cap's
cap_l, gills_l, M_l = mushroom_cap(
    "sideleft", (-3.66, -0.45, 3.62), rot("Y", -22) @ rot("X", -20), R=1.38, H=1.2, t=0.5, nseg=14,
    p_fn=lambda th: 1.9 + 0.2 * math.cos(th), skew=0.06, ds=0.97,
    top_rhos=[0.35, 0.62, 0.82, 0.94], under=[(0.45, 0.17), (0.0, 0.3)],
    seed=21, jit=0.008, gill=(0.22, -0.4, (0.18, 0.24, 0.12), 11), wave=0.04, rim=RIM_SMALL, rib=RIB_SMALL,
    gout=(0.875, -0.47), facets=False)

cap_r, gills_r, M_r = mushroom_cap(
    "sideright", (3.72, -1.75, 4.33), rot("Y", 18) @ rot("X", -20), R=1.98, H=1.75, t=0.6, nseg=14,
    p_fn=lambda th: 1.9 + 0.25 * math.cos(th + 3.0), skew=-0.08, ds=0.97,
    top_rhos=[0.3, 0.58, 0.8, 0.94], under=[(0.45, 0.17), (0.0, 0.3)],
    seed=31, jit=0.01, gill=(0.22, -0.5, (0.22, 0.3, 0.15), 11), wave=0.05, rim=RIM_SMALL, rib=RIB_SMALL,
    gout=(0.875, -0.47), facets=False)

# ---- stems of the side mushrooms: flare out of the trunk, pinch, then trumpet into the gills
g = Geo()
# the root end starts deep inside the trunk and only reaches full flare at the trunk surface (no end disc pokes out)
tube_geo(g, catmull([V((-1.3, -0.1, 1.7)), V((-2.55, -0.28, 2.35)), V((-3.25, -0.42, 2.95)), V((-3.62, -0.45, 3.6))], 2),
         [0.75, 1.0, 0.7, 0.5, 0.47, 0.55, 0.68], 12, 41, groove=0.04)
make_obj(f"{A}_sideleft_stem_01", g, ["trunk"], "smooth", (-1.3, -0.1, 1.7), "stems")
g = Geo()
tube_geo(g, catmull([V((1.0, -0.2, 1.8)), V((2.3, -0.9, 2.5)), V((3.15, -1.55, 3.35)), V((3.66, -1.75, 4.3))], 2),
         [0.85, 1.1, 0.85, 0.68, 0.65, 0.72, 0.88], 12, 42, groove=0.04)
make_obj(f"{A}_sideright_stem_01", g, ["trunk"], "smooth", (1.0, -0.2, 1.8), "stems")

# ---- spots: raised pads conforming to the caps
bvh_main, bvh_l, bvh_r = world_bvh(cap_main), world_bvh(cap_l), world_bvh(cap_r)
SPOTS = [
    (bvh_main, (1.07, -20, 8.75), (0, 1, 0), 1.45, 1.08, 0.17, 20, 0.1),
    (bvh_main, (-3.0, -7.8, 17.1), (0, 0.5, -0.85), 0.82, 1.1, 0.13, 16, -0.3),
    (bvh_main, (-1.6, 20, 8.6), (0, -1, 0), 1.15, 1.0, 0.14, 16, 0.4),
    (bvh_main, (3.4, 20, 8.1), (0, -1, 0), 0.85, 1.15, 0.12, 16, 0.0),
    (bvh_main, (-4.6, 2.5, 15), (0, 0, -1), 0.7, 1.0, 0.11, 14, 0.0),
    (bvh_r, (4.4, -20, 5.75), (0, 1, 0), 0.52, 1.15, 0.07, 12, 0.0),
    (bvh_l, (-3.92, -20, 4.62), (0, 1, 0), 0.42, 1.15, 0.06, 10, 0.0),
]
for i, (bvh, o, d, R, asp, h, ns, spin) in enumerate(SPOTS):
    g = Geo()
    c = pad_geo(g, bvh, o, d, R, asp, h, ns, spin)
    make_obj(f"{A}_spot_{i + 1:02d}", g, ["cream"], "smooth", c, "spots")

# ================================================================ SIGN
y_lo, _ = hit(trunk_bvh, (-0.2, -12, 2.75), (0, 1, 0))
y_hi, _ = hit(trunk_bvh, (-0.2, -12, 4.5), (0, 1, 0))
lean = V((0, y_hi.y - y_lo.y, 4.5 - 2.75))
# stand the flat boards proud of the round trunk, or their sides sink into it and only the middle reads
SIGN = Plane((-0.2, (y_lo.y + y_hi.y) / 2 - 0.27, 3.63), (1, 0, 0), lean)

g = Geo()
up_outline = [(-1.2, 0.05), (0.82, 0.05), (0.82, 0.8)] + [(lerp(0.82, -1.2, k / 6), 0.8 + 0.19 * math.sin(math.pi * k / 6)) for k in range(1, 6)] + [(-1.2, 0.8)]
slab(g, SIGN, up_outline, 0.0, 0.2)
make_obj(f"{A}_sign_board_01", g, ["board"], 35, SIGN.p(-0.19, 0.05, 0), "sign")
g = Geo()
slab(g, SIGN, rect(-1.4, 1.0, -0.92, -0.04), 0.0, 0.2)
make_obj(f"{A}_sign_board_02", g, ["board"], 35, SIGN.p(-0.2, -0.92, 0), "sign")

g = Geo()
for u0, u1, v0, v1, n1 in ((-1.52, 1.12, -0.11, 0.07, 0.32), (-1.52, 1.12, -1.01, -0.85, 0.32), (-1.56, -1.36, -1.04, 0.1, 0.3),
                           (0.96, 1.16, -1.04, 0.1, 0.3), (-1.31, -1.15, 0.02, 0.9, 0.28), (0.77, 0.93, 0.02, 0.88, 0.28)):
    slab(g, SIGN, rect(u0, u1, v0, v1), 0.02, n1, chamfer=0.025)
for u, v in ((-1.46, -0.02), (1.06, -0.02), (-1.46, -0.93), (1.06, -0.93)):
    slab(g, SIGN, rect(u - 0.12, u + 0.12, v - 0.12, v + 0.12), 0.29, 0.36, mi=1, chamfer=0.015)
make_obj(f"{A}_sign_frame_01", g, ["wood", "metal"], 35, SIGN.p(-0.2, -1.0, 0), "sign")

g = Geo()
for u in (-1.0, 0.62):
    g.box(lambda i, j, k, u=u: SIGN.p(u + (i - 0.5) * 0.16, -0.5 + j * 1.1, 0.02 - k * 0.95), 0)
make_obj(f"{A}_sign_mount_01", g, ["wood"], 35, SIGN.p(-0.19, -0.5, 0), "sign")

g = Geo()  # mushroom icon on the upper board
slab(g, SIGN, [(-0.19 + 0.27 * math.cos(math.pi * k / 6), 0.46 + 0.24 * math.sin(math.pi * k / 6)) for k in range(7)], 0.18, 0.26, chamfer=0.012)
slab(g, SIGN, [(-0.28, 0.2), (-0.1, 0.2), (-0.13, 0.47), (-0.25, 0.47)], 0.18, 0.25, chamfer=0.012)
make_obj(f"{A}_sign_icon_01", g, ["cream"], 35, SIGN.p(-0.19, 0.2, 0.18), "sign")
g = Geo()  # hourglass + dashes on the lower board
hu, hv = -1.0, -0.48
slab(g, SIGN, rect(hu - 0.17, hu + 0.17, hv + 0.2, hv + 0.26), 0.18, 0.26, chamfer=0.01)
slab(g, SIGN, rect(hu - 0.17, hu + 0.17, hv - 0.26, hv - 0.2), 0.18, 0.26, chamfer=0.01)
slab(g, SIGN, [(hu - 0.13, hv + 0.2), (hu + 0.13, hv + 0.2), (hu, hv + 0.01)], 0.18, 0.25, chamfer=0.01)
slab(g, SIGN, [(hu - 0.13, hv - 0.2), (hu, hv - 0.01), (hu + 0.13, hv - 0.2)], 0.18, 0.25, chamfer=0.01)
for k in range(4):
    u0 = -0.62 + k * 0.38
    slab(g, SIGN, rect(u0, u0 + 0.26, hv - 0.035, hv + 0.035), 0.18, 0.24, mi=1, chamfer=0.01)
make_obj(f"{A}_sign_icon_02", g, ["gold", "cream"], 35, SIGN.p(hu, hv, 0.18), "sign")

# ================================================================ LANTERNS
for i, u in enumerate((-1.02, 1.04)):
    top = SIGN.p(u, -1.0, 0.16)
    hx, hy, hz = top.x, top.y - 0.38, top.z
    g = Geo()
    g.box(lambda a, b, c: V((hx + (a - 0.5) * 0.07, lerp(top.y + 0.05, hy - 0.04, b), hz + 0.035 - c * 0.07)), 1)  # bracket arm
    g.box(lambda a, b, c: V((hx + (a - 0.5) * 0.05, hy + (b - 0.5) * 0.05, hz + 0.01 - c * 0.4)), 1)  # chain: the lantern visibly hangs
    hexr = lambda r, z: [V((hx + r * math.cos(k * math.pi / 3), hy + r * math.sin(k * math.pi / 3), z)) for k in range(6)]
    g.grid([hexr(0.31, hz - 0.58), hexr(0.31, hz - 0.63)], 1, pole0=V((hx, hy, hz - 0.37)), pole1=V((hx, hy, hz - 0.635)))  # flared roof
    g.grid([hexr(0.16, hz - 0.61), hexr(0.23, hz - 0.86), hexr(0.16, hz - 1.11)], 2, pole0=V((hx, hy, hz - 0.61)), pole1=V((hx, hy, hz - 1.115)))  # glowing bulb
    g.grid([hexr(0.22, hz - 1.09), hexr(0.22, hz - 1.16)], 1, pole0=V((hx, hy, hz - 1.09)), pole1=V((hx, hy, hz - 1.19)))  # base plate
    make_obj(f"{A}_lantern_{i + 1:02d}", g, ["wood", "metal", "glow"], 35, (hx, top.y, hz), "lanterns")

# ================================================================ MINI MUSHROOMS
def surf_y(x, z):
    """Front surface of the trunk at (x, z): base props are placed against it."""
    return hit(trunk_bvh, (x, -12, z), (0, 1, 0))[0].y


MINIS = [  # x, distance in front of the trunk, cap R, cap top z, rim z, stem r, tilt (axis deg), seed
    (-2.73, 0.5, 0.47, 1.05, 0.66, 0.2, ("X", 6), 51),
    (-3.3, 0.45, 0.3, 0.62, 0.4, 0.13, ("Y", -10), 52),
    (2.73, 0.45, 0.37, 0.86, 0.54, 0.16, ("Y", 8), 53),
]
for i, (x, dy, R, ztop, zrim, sr, (ax, deg), seed) in enumerate(MINIS):
    y = surf_y(x, 0.2) - dy
    g = Geo()
    tilt = rot(ax, deg)
    M = Matrix.Translation(V((x, y, zrim))) @ tilt
    t = R * 0.32
    cap_geo(g, M, R, ztop - zrim, t, 7, lambda th: 2.2, 0.0, 1.0, [0.45, 0.85],
            [(1.0, 0.0), (0.95, -0.6), (0.8, -0.3)], [(0.0, 0.1)], seed, R * 0.02, mi=0)
    stem_top = M @ V((0, 0, 0.05))
    tube_geo(g, [V((x, y, -0.05)), V((x, y, 0.12)), lerp(V((x, y, 0.1)), stem_top, 0.5), stem_top],
             [sr * 1.45, sr * 1.15, sr * 0.95, sr * 0.9], 6, seed, mi=1)
    make_obj(f"{A}_minishroom_{i + 1:02d}", g, ["cap", "cream"], 20, (x, y, 0), "minis")
    bv = world_bvh(bpy.data.objects[f"{A}_minishroom_{i + 1:02d}"])
    g = Geo()
    c = pad_geo(g, bv, (x - R * 0.35, -20, ztop - (ztop - zrim) * 0.3), (0, 1, 0), R * 0.26, 1.1, R * 0.06, 6)
    make_obj(f"{A}_spot_mini_{i + 1:02d}", g, ["cream"], "smooth", c, "spots")

# ================================================================ ROCKS
ROCKS = [(-3.95, 0.3, 0.72, 0.62, 0.8, 61), (-2.2, 0.35, 0.52, 0.46, 0.48, 62), (2.0, 0.4, 0.8, 0.64, 0.62, 63)]  # x, dy in front, w, d, h
for i, (x, dy, w, d, h, seed) in enumerate(ROCKS):
    y = surf_y(x, 0.2) - dy
    rng = random.Random(seed)
    bm = bmesh.new()
    for k in range(18):
        a, b = rng.uniform(0, 2 * math.pi), rng.uniform(-0.2, 1.0)
        rr = math.sqrt(max(0.0, 1 - b * b))
        bm.verts.new((x + w / 2 * rr * math.cos(a) * rng.uniform(0.85, 1.05), y + d / 2 * rr * math.sin(a) * rng.uniform(0.85, 1.05),
                      h * (b + 0.2) / 1.2 - 0.08))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    g = Geo()
    g.v = [v.co.copy() for v in bm.verts]
    lut = {v: k for k, v in enumerate(bm.verts)}
    g.f = [tuple(lut[v] for v in f.verts) for f in bm.faces]
    g.m = [0] * len(g.f)
    bm.free()
    make_obj(f"{A}_rock_{i + 1:02d}", g, ["rock"], 20, (x, y, 0), "rocks")


# ================================================================ LEAF CLUMPS
def blob_geo(elems, res, target):
    """Metaball lobes merged into one closed surface, decimated to about `target` tris.
    elems: (centre, radius, (sx, sy, sz), local X axis); local Z is the flat axis of each lobe."""
    mb = bpy.data.metaballs.new("bushblob")
    mb.resolution = mb.render_resolution = res
    tmp = bpy.data.objects.new("bushblob", mb)
    bpy.context.scene.collection.objects.link(tmp)
    for co, r, size, ax in elems:
        x = V(ax).normalized()
        y = x.cross(V((0, 0, 1)))
        y = y.normalized() if y.length > 1e-3 else V((0, 1, 0))
        el = mb.elements.new(type="ELLIPSOID")
        el.co, el.radius = co, r
        el.size_x, el.size_y, el.size_z = size
        el.rotation = Matrix((x, y, x.cross(y))).transposed().to_quaternion()
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.metaballs.remove(mb)
    ob = bpy.data.objects.new("bushdec", me)
    bpy.context.scene.collection.objects.link(ob)
    dec = ob.modifiers.new("dec", "DECIMATE")
    dec.ratio = min(1.0, target / sum(len(p.vertices) - 2 for p in me.polygons))
    bpy.context.view_layer.update()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    g = Geo()
    g.v = [v.co.copy() for v in me2.vertices]
    g.f = [tuple(p.vertices) for p in me2.polygons]
    g.m = [0] * len(g.f)
    bpy.data.meshes.remove(me2)
    return g


CLUMPS = [  # anchor (x, z), where it grows, leaf count, leaf length
    ((-3.2, 1.6), "left", 5, 1.0),
    ((-3.45, 0.06), "ground", 5, 1.05),
    ((3.15, 1.6), "right", 5, 1.0),
    ((2.85, 0.06), "ground", 6, 1.05),
]
for i, ((ax, az), kind, n, L) in enumerate(CLUMPS):
    rng = random.Random(70 + i)
    if kind == "ground":
        loc, _ = hit(trunk_bvh, (ax, -12, 0.3), (0, 1, 0))
        base, out = V((ax, loc.y - 0.2, az)), V((0, -1, 0))
    else:
        sx = -1 if kind == "left" else 1
        loc, nrm = hit(trunk_bvh, (sx * 12, -1.4, az), (-sx, 0, 0))
        base, out = loc - nrm * 0.1, V((nrm.x, nrm.y, 0)).normalized()
    tang = out.cross(V((0, 0, 1))).normalized()
    core = base + out * 0.45 + V((0, 0, 0.2))
    # a volumetric clump: thick rounded leaf lobes fanning up and out of one core, merged into a single soft mound
    elems = [(core, 0.75 * L, (1.0, 1.0, 0.8), out)]
    for k in range(n):
        a = math.radians(-80 + 160 * (k + rng.uniform(0.2, 0.8)) / n)
        elev = math.radians(rng.uniform(20, 55))
        radial = (out * math.cos(a) + tang * math.sin(a)) * math.cos(elev) + V((0, 0, math.sin(elev)))
        Lk = L * rng.uniform(0.85, 1.1)
        elems.append((core + radial * 0.5 * Lk, 0.85 * Lk, (0.85, 0.8, 0.55), radial))  # broad leaf lobes with soft tips
    make_obj(f"{A}_leaves_{i + 1:02d}", blob_geo(elems, 0.1, 150), ["leaf"], "smooth", base, "leaves")

# ================================================================ UVs + save
bpy.context.view_layer.update()
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for o in bpy.context.view_layer.objects:
    o.select_set(o in meshes)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

total = 0
for o in meshes:
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    total += tris
    print(f"OBJ {o.name:32s} tris {tris}")
print("TOTAL TRIS", total)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RUN, f"{A}.blend"))
