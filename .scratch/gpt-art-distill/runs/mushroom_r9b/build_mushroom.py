"""Mushroom house: full rebuild from an empty scene.

blender -b --factory-startup --python build_mushroom.py [-- blockout]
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
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BLOCKOUT = "blockout" in ARGS
V = Vector
UP = V((0, 0, 1))
TAU = 2 * math.pi

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------------------------------------------------------- materials
MATS = {}


def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    if m.node_tree:
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*rgb, 1)
            bsdf.inputs["Roughness"].default_value = 0.8
            if emit:
                bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
                bsdf.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m


mat("cap_red", (0.78, 0.17, 0.12))
mat("spot_cream", (0.95, 0.88, 0.72))
mat("gill_cream", (0.93, 0.78, 0.52))
mat("trunk_tan", (0.88, 0.72, 0.47))
mat("tunnel_warm", (0.62, 0.36, 0.14))
mat("tunnel_dark", (0.12, 0.06, 0.03))
mat("wood_dark", (0.27, 0.16, 0.09))
mat("wood_frame", (0.45, 0.27, 0.13))
mat("metal", (0.22, 0.2, 0.18))
mat("glow", (1.0, 0.72, 0.3), emit=4.0)
mat("icon_cream", (0.95, 0.9, 0.78))
mat("icon_gold", (0.95, 0.75, 0.2), emit=1.5)
mat("rock_gray", (0.7, 0.68, 0.62))
mat("leaf_green", (0.48, 0.62, 0.2))

# ---------------------------------------------------------------- collections / root
root = bpy.data.objects.new("mushroom_root", None)
scene.collection.objects.link(root)
COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(f"mushroom_{name}")
        scene.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


# style -> sharp angle (None = smooth, no sharp edges)
STYLE = {"lowpoly": 20, "smooth": None, "hard": 35}
OBJS = []


def make(name, verts, faces, cname, mats, style, mat_idx=None, pivot=None, soft=None):
    """soft(world_co) -> True keeps edges between such verts smooth (rolled rims inside a low-poly cap)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(MATS[m])
    if mat_idx:
        for p in me.polygons:
            p.material_index = mat_idx(p)
    obj = bpy.data.objects.new(name, me)
    coll(cname).objects.link(obj)
    OBJS.append((obj, style, pivot, soft))
    return obj


def bvh_of(verts, faces):
    return BVHTree.FromPolygons([tuple(v) for v in verts], [tuple(f) for f in faces])


# ---------------------------------------------------------------- generators
def lathe(profile, N, rmod=None, jit_r=0.0, jit_z=0.0, ang_jit=0.0, rot0=0.0, seed=0):
    """profile: (r, z) from top pole to bottom pole (r == 0 at both ends). Returns verts, faces, ring_of_face."""
    rnd = random.Random(seed)
    verts, faces, rings = [], [], []
    for (r, z) in profile:
        if r == 0:
            rings.append([len(verts)])
            verts.append(V((0, 0, z)))
            continue
        ring = []
        for j in range(N):
            th = rot0 + TAU * j / N + rnd.uniform(-ang_jit, ang_jit) * TAU / N
            rr = r * (rmod(th, r, z) if rmod else 1) * (1 + rnd.uniform(-jit_r, jit_r))
            ring.append(len(verts))
            verts.append(V((rr * math.cos(th), rr * math.sin(th), z + rnd.uniform(-jit_z, jit_z))))
        rings.append(ring)
    band = []
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        if len(a) == 1:
            faces += [(a[0], b[j], b[(j + 1) % N]) for j in range(N)]
        elif len(b) == 1:
            faces += [(a[j], b[0], a[(j + 1) % N]) for j in range(N)]
        else:
            faces += [(a[j], b[j], b[(j + 1) % N], a[(j + 1) % N]) for j in range(N)]
        band += [i] * N
    return verts, faces, band


def sweep(path, prof, ups, scales=None, caps=True):
    """Closed tube: prof = [(side, up)] around the path; ups = per-point up hint."""
    n, m = len(path), len(prof)
    verts, faces = [], []
    for i, p in enumerate(path):
        t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        u = ups[i] - t * ups[i].dot(t)
        u.normalize()
        s = t.cross(u)
        sc = scales[i] if scales else 1.0
        verts += [p + s * a * sc + u * b * sc for (a, b) in prof]
    for i in range(n - 1):
        for j in range(m):
            a, b = i * m + j, i * m + (j + 1) % m
            faces.append((a, b, b + m, a + m))
    if caps:
        c0 = len(verts)
        verts.append(path[0].copy())
        faces += [(c0, (j + 1) % m, j) for j in range(m)]
        c1 = len(verts)
        verts.append(path[-1].copy())
        base = (n - 1) * m
        faces += [(c1, base + j, base + (j + 1) % m) for j in range(m)]
    return verts, faces


def ellipse(a, b, k, off=0.0):
    return [(a * math.cos(TAU * j / k + off), b * math.sin(TAU * j / k + off)) for j in range(k)]


def prism(outline, y0, y1):
    """Extrude an (x, z) outline between y0 and y1 (ngon caps get triangulated in make)."""
    k = len(outline)
    verts = [V((x, y0, z)) for x, z in outline] + [V((x, y1, z)) for x, z in outline]
    faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))]
    faces += [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)]
    return verts, faces


def box(c, s, bevel=0.0, jit=0.0, seed=0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = V((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect="EDGES", profile=0.5)
    rnd = random.Random(seed)
    verts = [v.co + V(c) + V((rnd.uniform(-jit, jit), rnd.uniform(-jit, jit), rnd.uniform(-jit, jit))) for v in bm.verts]
    idx = {v: i for i, v in enumerate(bm.verts)}
    faces = [tuple(idx[v] for v in f.verts) for f in bm.faces]
    bm.free()
    return verts, faces


def merge(*parts):
    verts, faces = [], []
    for pv, pf in parts:
        o = len(verts)
        verts += pv
        faces += [tuple(i + o for i in f) for f in pf]
    return verts, faces


def xform(verts, M):
    return [M @ v for v in verts]


def arch_outline(cx, hw, zs, z0, seg=12):
    """Round arch: right jamb up, semicircle over, left jamb down (x, z), counter-clockwise seen from -Y."""
    pts = [(cx + hw, z0), (cx + hw, zs)]
    pts += [(cx + hw * math.cos(math.pi * k / seg), zs + hw * math.sin(math.pi * k / seg)) for k in range(1, seg)]
    pts += [(cx - hw, zs), (cx - hw, z0)]
    return pts


def in_arch(x, z, cx, hw, zs, z0, m):
    if z < z0 - m:
        return False
    if z <= zs:
        return abs(x - cx) <= hw + m
    return (x - cx) ** 2 + (z - zs) ** 2 <= (hw + m) ** 2


# ---------------------------------------------------------------- caps / gills / stems
def cap_mesh(profile, N, M, seed, rmod=None, peak_shift=0.0, R=1.0, wave=0.0, sy=1.0, saddle=0.0, jz=None):
    # jz: vertical jitter on the dome interior only (breaks ring alignment so facets read irregular); the rim stays
    # clean so the silhouette is governed by rmod/wave, not by noise
    verts, faces, band = lathe(profile, N, rmod=rmod, ang_jit=0.12, seed=seed)
    rnd = random.Random(seed + 1000)
    jz = jz if jz is not None else 0.015 * R / 4.8 + 0.006
    out = []
    for v in verts:
        r = math.hypot(v.x, v.y)
        if r < 0.85 * R:
            v = v * (1 + rnd.uniform(-0.01, 0.01)) + V((0, 0, rnd.uniform(-jz, jz)))
        th = math.atan2(v.y, v.x)
        k = max(0.0, 1 - (r / R) ** 2)
        dz = (wave * math.sin(3 * th + 0.5) - saddle * math.cos(2 * th)) * (r / R) ** 3
        ps = peak_shift if isinstance(peak_shift, Vector) else V((peak_shift, 0, 0))
        out.append(V((v.x + ps.x * k, (v.y + ps.y * k) * sy, v.z + dz)))
    return xform(out, M), faces


def gills_mesh(r_in, r_out, z_in, z_out, n, amp_in, amp_out, top_in, top_out, M, rings=4, sy=1.0, amps=None, zpow=1.0):
    """Corrugated underside fins: bottom surface (visible) + hidden top, closed.
    5 samples per fin (narrow groove, broad blade) so each fin reads as a blade, not a sawtooth.
    amps: optional per-ring amplitude (fade the blades out under the rim lip)."""
    FIN = ((1.0, -0.01), (-0.55, 0.0), (-1.0, 0.0), (-1.0, 0.0), (-0.55, 0.0))  # narrow groove, broad flat-bottomed blade
    K = len(FIN) * n
    verts, faces, rows = [], [], []
    for i in range(rings):
        t = i / (rings - 1)
        r = r_in + (r_out - r_in) * t
        z = z_in + (z_out - z_in) * t ** zpow - 0.06 * math.sin(math.pi * t) * (r_out / 4)  # zpow > 1: bell underside
        amp = amps[i] if amps else amp_in + (amp_out - amp_in) * t
        row = []
        for j in range(K):
            th = TAU * j / K
            dz, dr = FIN[j % len(FIN)]
            dz *= amp
            row.append(len(verts))
            verts.append(V(((r + dr) * math.cos(th), (r + dr) * math.sin(th) * sy, z + dz)))
        rows.append(row)
    for (r, z) in (((r_out + r_in) / 2, (top_out + top_in) / 2),):  # one hidden ring closes the shell
        row = []
        for j in range(K):
            th = TAU * j / K
            row.append(len(verts))
            verts.append(V((r * math.cos(th), r * math.sin(th) * sy, z)))
        rows.append(row)
    rows.append(rows[0])  # close back to the inner bottom ring
    for a, b in zip(rows, rows[1:]):
        faces += [(a[j], a[(j + 1) % K], b[(j + 1) % K], b[j]) for j in range(K)]
    return xform(verts, M), faces


def gill_blades(M, n, r_in, r_out, top, bottom, w_in, w_out, sy=1.0, stations=4, seed=0):
    """Discrete radial gill blades (closed, rounded bottom), one island each, with dark gaps between them.
    top(r) / bottom(t, th): blade top (embedded in the cap underside) and blade bottom, in cap space."""
    rnd = random.Random(seed)
    verts, faces = [], []
    for b in range(n):
        th = TAU * (b + rnd.uniform(-0.15, 0.15)) / n
        u, s = V((math.cos(th), math.sin(th), 0)), V((-math.sin(th), math.cos(th), 0))
        wj, bj = rnd.uniform(0.9, 1.1), rnd.uniform(-0.06, 0.06)
        base = len(verts)
        for k in range(stations):
            t = k / (stations - 1)
            r = r_in + (r_out - r_in) * t
            w = (w_in + (w_out - w_in) * t) * wj
            zt, zb = top(r), bottom(t, th) + bj * t
            zm = min(zb + 0.55 * w, zt - 0.02)
            for side, z in ((-w, zt), (-w, zm), (-0.55 * w, zb), (0.55 * w, zb), (w, zm), (w, zt)):
                p = u * r + s * side + V((0, 0, z))
                verts.append(V((p.x, p.y * sy, p.z)))
        for k in range(stations - 1):
            a, c = base + 6 * k, base + 6 * (k + 1)
            faces += [(a + j, a + (j + 1) % 6, c + (j + 1) % 6, c + j) for j in range(6)]
        faces += [tuple(base + j for j in range(6)), tuple(base + 6 * (stations - 1) + j for j in range(5, -1, -1))]
    return xform(verts, M), faces


def bezier(p0, p1, p2, n):
    return [p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t * t for t in (k / (n - 1) for k in range(n))]


def stem_mesh(p0, p1, p2, r0, r1, n=7, k=12):
    path = bezier(p0, p1, p2, n)
    scales = [r1 + (r0 - r1) * (1 - i / (n - 1)) ** 2.2 for i in range(n)]  # root flare at p0
    ups = [V((0, -1, 0))] * n
    return sweep(path, ellipse(1, 1, k), ups, scales)


def spot_pad(bvh, center, origin, direction, a, b, thick, nang=12, seed=0):
    rnd = random.Random(seed)
    hit = bvh.ray_cast(origin, direction.normalized())
    assert hit[0] is not None, f"spot ray missed {origin} {direction}"
    H, n = hit[0], hit[1].normalized()
    if n.dot(H - center) < 0:
        n = -n
    t1 = UP.cross(n)
    t1 = t1.normalized() if t1.length > 1e-4 else V((1, 0, 0))
    t2 = n.cross(t1)

    def surf(x, y):
        q = H + t1 * x + t2 * y
        h = bvh.ray_cast(q + n * 1.0, -n)
        return h[0] if h[0] is not None else q

    fr = (0.5, 0.8, 0.95, 1.0)
    th = (1.0, 0.86, 0.55, 0.15)  # thick pillow whose edge rolls down into the cap (no hard step)
    verts = [H + n * thick]
    rings = []
    angs = [TAU * j / nang + rnd.uniform(-0.05, 0.05) * TAU / nang for j in range(nang)]
    jr = [1 + 0.04 * math.sin(2 * a + seed) for a in angs]  # smooth oval wobble, no per-vertex corners
    # rim height per angle; the interior is a smooth paraboloid through it, so the pad does not copy the cap facets
    rim_d = [(surf(a * jr[j] * math.cos(an), b * jr[j] * math.sin(an)) - H).dot(n) for j, an in enumerate(angs)]
    for _ in range(2):  # smooth around the ring so the outline does not kink where it crosses cap facets
        rim_d = [(rim_d[j - 1] + 2 * rim_d[j] + rim_d[(j + 1) % nang]) / 4 for j in range(nang)]
    edge = []
    for f, tk in zip(fr, th):
        ring = []
        for j, an in enumerate(angs):
            x, y = a * f * jr[j] * math.cos(an), b * f * jr[j] * math.sin(an)
            S = H + t1 * x + t2 * y + n * (rim_d[j] * f * f)
            ring.append(len(verts))
            verts.append(S + n * thick * tk)
            if f == 1.0:
                edge.append(S)
        rings.append(ring)
    bot = []
    for S in edge:
        bot.append(len(verts))
        verts.append(S - n * 0.1)  # skirt sinks into the cap, covering the smoothed rim
    cb = len(verts)
    verts.append(H - n * 0.07)
    faces = [(0, rings[0][j], rings[0][(j + 1) % nang]) for j in range(nang)]
    for ra, rb in zip(rings + [bot], rings[1:] + [bot]):
        if ra is rb:
            continue
        faces += [(ra[j], rb[j], rb[(j + 1) % nang], ra[(j + 1) % nang]) for j in range(nang)]
    faces += [(cb, bot[(j + 1) % nang], bot[j]) for j in range(nang)]
    return verts, faces


def small_cap_profile(R, H):
    norm = [(0, 1.0), (0.4, 0.96), (0.7, 0.84), (0.9, 0.62), (1.0, 0.38), (1.05, 0.18), (1.03, 0.04),
            (0.94, 0.0), (0.84, 0.05), (0.5, 0.22), (0, 0.28)]
    return [(r * R, z * H) for r, z in norm]


# ================================================================= PRIMARY: trunk
TRUNK_C = V((-0.1, 0.0, 0.0))
TRUNK_SY = 0.9
# measured concept trunk outline (tan runs per row, measure_trunk.py): a bell, half-width 3.5 at z 0.34, 3.1 at 1.23,
# 2.47 at 2.13, 1.68 at 2.8, thin neck ~1.3 at z 3.3-3.6, then a flare hidden in the gills
# trumpet: near-straight neck, the flare packed into the bottom third; the front width at the base comes from the
# side roots and the side bushes (the measured concept outline there is roots + bushes, not trunk)
trunk_prof = [(0, 0.0), (3.0, 0.0), (2.94, 0.3), (2.75, 0.7), (2.48, 1.15), (2.2, 1.65), (1.95, 2.2),
              (1.7, 2.75), (1.53, 3.25), (1.38, 3.65), (1.42, 4.1), (1.48, 5.0), (1.38, 5.6), (0.7, 5.75), (0, 5.78)]
# the top domes up to the cap underside, so there is no gap between trunk and cap from any view
ROOT_PHASE = math.radians(-60)  # 6 roots at -60, -120 (framing the door), 0, 180 (sides), 60, 120 (back)
ROOT_W = (1.0, 1.15, 0.7, 0.85, 1.2, 1.1)  # per-root size from -60 counter-clockwise: uneven buttresses


def trunk_mod(th, r, z):
    # 6 root buttresses: bumps that spread onto the ground, then continue as soft flutes up into the gills
    tw = th + 0.08 * math.sin(2 * th + 0.7) - ROOT_PHASE
    k = round(tw * 6 / TAU) % 6  # nearest root; bump is 0 between roots, so the switch is seamless
    root = 0.25 * ROOT_W[k] * max(0.0, 1 - z / 2.8) ** 1.6
    bump = max(0.0, math.cos(6 * tw))  # round-topped lobes over half the circle, plain trunk between them
    # 12 narrow flute grooves between broad ridges (1 of every 4 ring vertices on 48 segs), from the roots up into
    # the gills; faded at the ground so the footprint stays round-lobed, not star-pointed
    fi = round((th - ROOT_PHASE) * 12 / TAU - 0.5)  # flute index: uneven depths so the grooves are not a pleat
    flute = -0.075 * (0.45 + 0.55 * abs(math.sin(2.3 * fi + 0.4))) \
        * max(0.0, math.cos(12 * (th - ROOT_PHASE) + math.pi)) ** 1.5 * min(1.0, 0.25 + z / 1.0)
    return 1 + root * bump + flute + 0.015 * math.sin(3 * th + 1.1)


def waist_y(z):  # pinches the trunk depth at mid height so the side outline is a concave trumpet, not a cone
    return 1 - 0.2 * max(0.0, math.sin(math.pi * min(max((z - 0.2) / 3.5, 0.0), 1.0))) ** 0.8


tv, tf, _ = lathe(trunk_prof[::-1], 48, rmod=trunk_mod, jit_r=0.005, ang_jit=0.03, seed=3)
tv = [V((v.x + TRUNK_C.x, v.y * TRUNK_SY * waist_y(v.z), v.z)) for v in tv]
trunk_bvh = bvh_of(tv, tf)


def trunk_hit(x, z, y0=-9.0):
    h = trunk_bvh.ray_cast(V((x, y0, z)), V((0, 1, 0)))
    assert h[0] is not None, f"trunk ray missed at {x},{z}"
    return h[0], h[1].normalized()


def trunk_side(z, x_hint, y_hint):
    """Surface point on the trunk side: cast inward from outside toward the axis."""
    d = V((x_hint, y_hint, 0)).normalized()
    o = V((TRUNK_C.x, 0, z)) + d * 8
    h = trunk_bvh.ray_cast(o, -d)
    assert h[0] is not None
    return h[0], h[1].normalized()


trunk = make("mushroom_trunk_01", tv, tf, "trunk", ["trunk_tan", "tunnel_warm", "tunnel_dark"], "smooth",
             pivot=V((TRUNK_C.x, 0, 0)))

# ================================================================= PRIMARY: big cap + gills
CAP_TILT = Matrix.Rotation(math.radians(-6.3), 4, "Y") @ Matrix.Rotation(math.radians(-9), 4, "X")
CAP_M = Matrix.Translation(V((0.12, 0.0, 4.65))) @ CAP_TILT
# rounded dome (no plateau) that meets a thick rolled lip at a crease ring (z 1.32), so the lip reads as its own band
cap_prof = [(0, 3.35), (0.95, 3.26), (1.9, 2.93), (2.85, 2.43), (3.7, 1.9), (4.4, 1.36), (4.66, 1.13),
            (4.84, 0.86), (4.92, 0.52), (4.85, 0.22), (4.64, 0.0), (4.38, -0.05), (4.14, 0.1), (3.2, 0.75),
            (1.8, 1.15), (0, 1.25)]  # lip is a C-curve that rolls under
cv, cf = cap_mesh(cap_prof, 20, CAP_M, seed=11, R=4.78, peak_shift=V((0.5, 0.2, 0)), wave=0.2, sy=0.93, jz=0.07,
                  rmod=lambda th, r, z: 0.96 + 0.03 * math.cos(2 * th + 0.7) + 0.03 * math.sin(3 * th + 1.3)
                  + 0.025 * math.cos(5 * th + 2.9))  # uneven broad lobes; odd terms cancel at the left/right tips
cap_bvh = bvh_of(cv, cf)


def rim_soft(M, R, zmax):
    Mi = M.inverted()
    return lambda p: (Mi @ p).z < zmax and math.hypot(*(Mi @ p).xy) > 0.8 * R


make("mushroom_cap_01", cv, cf, "cap", ["cap_red"], "lowpoly", pivot=CAP_M @ V((0, 0, 0)), soft=rim_soft(CAP_M, 4.78, 1.2))


def cap_underside(r):  # cap-space height of the cap underside (from cap_prof), plus an overlap into the cap solid
    pts = [(0, 1.25), (1.8, 1.15), (3.2, 0.75), (4.14, 0.1)]
    for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
        if r <= r1:
            return z0 + (z1 - z0) * (r - r0) / (r1 - r0) + 0.15
    return pts[-1][1] + 0.15


def blade_bottom(t, th):
    # bell-shaped underside rooted on the trunk neck (z ~3.35); lifted at the front so the sign stays clear, as in the concept
    front = max(0.0, -math.sin(th)) ** 3 * (1 - t) ** 1.2
    return -1.3 + 1.3 * t ** 1.5 + 0.65 * front


gv, gf = gill_blades(CAP_M, 20, 1.3, 4.05, cap_underside, blade_bottom, 0.17, 0.54, sy=0.93, seed=5)
make("mushroom_gills_01", gv, gf, "cap", ["gill_cream"], "smooth", pivot=CAP_M @ V((0, 0, -1.3)))

# ================================================================= SECONDARY: side mushrooms
SIDE = [
    # name, rim-bottom centre, R, H, tilt about Y (deg), tilt about X, segs, stem start, stem mid, stem r0, r1, gills
    # caps stand forward of the trunk (air behind them in side view); stems arc out and forward from the trunk
    # stems lean as in the concept: from the trunk (inside it) diagonally out and up to the inner half of the cap
    ("01", V((-2.89, -1.3, 2.68)), 1.03, 1.2, -12, -14, 14, V((-1.35, -0.8, 1.7)), V((-2.35, -1.2, 1.95)), 0.8, 0.34, 6),
    ("02", V((2.72, -1.1, 2.98)), 1.5, 1.84, 9, -13, 16, V((1.15, -0.6, 1.5)), V((2.2, -1.0, 1.95)), 1.0, 0.45, 8),
]
side_bvh = {}
for nn, c, R, H, ty, tx, segs, s0, s1, r0, r1, ng in SIDE:
    M = Matrix.Translation(c) @ Matrix.Rotation(math.radians(ty), 4, "Y") @ Matrix.Rotation(math.radians(tx), 4, "X")
    v, f = cap_mesh(small_cap_profile(R, H), segs, M, seed=20 + int(nn), R=R, wave=0.04 * R,
                    rmod=lambda th, r, z: 1 + 0.03 * math.cos(2 * th + 1.9))
    side_bvh[nn] = (bvh_of(v, f), M @ V((0, 0, 0.5 * H)))
    make(f"mushroom_sidecap_{nn}", v, f, "side_mushrooms", ["cap_red"], "lowpoly", pivot=M @ V((0, 0, 0)),
         soft=rim_soft(M, R, 0.47 * H))
    v, f = gills_mesh(r1 * 0.85, 0.83 * R, -0.2 * H, 0.04 * H, ng, 0.02, 0.08 * R, 0.3 * H, 0.2 * H, M, rings=2)
    make(f"mushroom_sidegills_{nn}", v, f, "side_mushrooms", ["gill_cream"], "smooth", pivot=M @ V((0, 0, -0.2 * H)))
    inner = 0.15 * R if s0.x < 0 else -0.15 * R  # the stem meets the cap on its trunk side, its end hidden in the cap
    v, f = stem_mesh(s0, s1, M @ V((inner, 0, 0.35 * H)), r0, r1, n=7, k=12)
    make(f"mushroom_sidestem_{nn}", v, f, "side_mushrooms", ["trunk_tan"], "smooth", pivot=s0)

if not BLOCKOUT:
    # ============================================================= SECONDARY: tunnel (boolean) + frames
    T_CX = -0.14
    # stepped concentric arches receding inward: (arch, back-wall y); the last one is the dark tunnel
    # measured: outer frame 2.77 m wide (outer edge), dark opening 1.57 m wide
    STEPS = [(dict(cx=T_CX, hw=1.12, zs=0.78, z0=0.03), -1.9),
             (dict(cx=T_CX, hw=0.92, zs=0.68, z0=0.03), -1.3),
             (dict(cx=T_CX, hw=0.74, zs=0.58, z0=0.03), -0.6),
             (dict(cx=T_CX, hw=0.56, zs=0.5, z0=0.03), 1.4)]
    A1 = STEPS[0][0]
    cutters = []
    tmpc = bpy.data.collections.new("tmp_cutters")
    scene.collection.children.link(tmpc)
    for A, yb in STEPS:
        v, f = prism(arch_outline(A["cx"], A["hw"], A["zs"], A["z0"], seg=18), -6.0, yb)
        me = bpy.data.meshes.new("cutter")
        me.from_pydata([tuple(p) for p in v], [], f)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new("cutter", me)
        tmpc.objects.link(o)
        cutters.append(o)
    bpy.context.view_layer.update()
    for cut in cutters:
        n0 = len(trunk.data.vertices)
        md = trunk.modifiers.new("bool", "BOOLEAN")
        md.operation = "DIFFERENCE"
        md.solver = "MANIFOLD"
        md.object = cut
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(trunk.evaluated_get(dg))
        trunk.modifiers.remove(md)
        old = trunk.data
        trunk.data = new
        bpy.data.meshes.remove(old)
        assert len(trunk.data.vertices) != n0, "boolean did nothing"
        bm = bmesh.new()
        bm.from_mesh(trunk.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(trunk.data)
        bm.free()
    for cut in cutters:
        bpy.data.objects.remove(cut)
    bpy.data.collections.remove(tmpc)
    # round the stepped arch rings: bevel the hard corners inside the tunnel mouth (not the floor)
    bm = bmesh.new()
    bm.from_mesh(trunk.data)
    ring_edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle_signed(0) > math.radians(55)
                  and (lambda c: c.z > 0.1 and c.y < STEPS[-2][1] + 0.05 and in_arch(c.x, c.z, m=0.12, **A1))(
                      (e.verts[0].co + e.verts[1].co) / 2)]
    bmesh.ops.bevel(bm, geom=ring_edges, offset=0.06, segments=2, affect="EDGES", profile=0.5, clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(trunk.data)
    bm.free()
    while len(trunk.data.materials) < 3:
        trunk.data.materials.append(MATS[["trunk_tan", "tunnel_warm", "tunnel_dark"][len(trunk.data.materials)]])
    for p in trunk.data.polygons:
        c = p.center
        p.material_index = 0
        for k in range(len(STEPS) - 1, -1, -1):
            A, yb = STEPS[k]
            y_front = STEPS[k - 1][1] - 0.02 if k else -9.0
            if y_front <= c.y <= yb + 0.02 and in_arch(c.x, c.z, m=0.02, **A):
                p.material_index = 2 if k == len(STEPS) - 1 else 1
                break

    # outer arch frame: a flattened rolled band following the trunk surface
    path, ups = [], []
    hw = A1["hw"] + 0.1
    pts = [(T_CX + hw, -0.12), (T_CX + hw, 0.45)] + arch_outline(T_CX, hw, A1["zs"], 0.0, seg=10)[1:-1] + \
          [(T_CX - hw, 0.45), (T_CX - hw, -0.12)]
    hits = [trunk_hit(x, max(z, 0.02)) for x, z in pts]
    for i, (x, z) in enumerate(pts):
        # smooth the surface depth along the path so the flute between the door roots does not kink the arch to a point
        nb = [hits[k][0].y for k in range(max(0, i - 1), min(len(pts), i + 2))]
        path.append(V((x, sum(nb) / len(nb) + 0.03, z)))
        ups.append(hits[i][1])
    v, f = sweep(path, [(0.17 * math.cos(a), 0.1 * math.sin(a)) for a in [TAU * j / 6 for j in range(6)]], ups)
    make("mushroom_tunnelframe_01", v, f, "tunnel", ["trunk_tan"], "smooth", pivot=V((T_CX, path[0].y, 0)))

    # ============================================================= SECONDARY: sign
    SIGN_TILT = Matrix.Rotation(math.radians(-18), 4, "X")
    h, _ = trunk_hit(-0.17, 2.56)
    LB = Matrix.Translation(h + V((0, -0.06, 0))) @ SIGN_TILT
    v, f = box((0, -0.07, 0), (2.0, 0.14, 0.6), bevel=0.015, jit=0.006, seed=1)
    make("mushroom_signboard_01", xform(v, LB), f, "sign", ["wood_dark"], "hard", pivot=LB @ V((0, 0, -0.3)))
    fr = merge(box((0, -0.1, 0.34), (2.3, 0.2, 0.14), 0.025, 0.008, 2), box((0, -0.1, -0.34), (2.3, 0.2, 0.14), 0.025, 0.008, 3),
               box((-1.1, 0.12, 0), (0.15, 0.6, 0.86), 0, 0.006, 4), box((1.1, 0.12, 0), (0.15, 0.6, 0.86), 0, 0.006, 5))
    make("mushroom_signframe_01", xform(fr[0], LB), fr[1], "sign", ["wood_frame"], "hard", pivot=LB @ V((0, 0, -0.41)))
    pl = merge(*[box((sx * 1.1, -0.21, sz * 0.34), (0.17, 0.03, 0.17)) for sx in (-1, 1) for sz in (-1, 1)])
    make("mushroom_signplates_01", xform(pl[0], LB), pl[1], "sign", ["metal"], "hard", pivot=LB @ V((0, -0.21, -0.34)))
    hg = [(-0.15, 0.19), (0.15, 0.19), (0.15, 0.15), (0.035, 0.0), (0.15, -0.15), (0.15, -0.19), (-0.15, -0.19),
          (-0.15, -0.15), (-0.035, 0.0), (-0.15, 0.15)]
    v, f = prism([(x - 0.62, z) for x, z in hg], -0.18, -0.12)
    make("mushroom_signicon_02", xform(v, LB), f, "sign", ["icon_gold"], "hard", pivot=LB @ V((-0.62, -0.12, -0.19)))
    da = merge(*[box((-0.33 + 0.27 * k, -0.155, 0.0), (0.18, 0.05, 0.05)) for k in range(4)])
    make("mushroom_signdashes_01", xform(da[0], LB), da[1], "sign", ["icon_cream"], "hard", pivot=LB @ V((0.07, -0.13, 0)))

    # the upper board stands right above the lower one (same plane), in front of the thin neck, as in the concept
    UB = Matrix.Translation(LB @ V((0.05, 0.0, 0.41))) @ SIGN_TILT
    top = [(0.9 * math.cos(a), 0.5 + 0.15 * math.sin(a)) for a in [math.pi * k / 6 for k in range(7)]]
    v, f = prism([(-0.9, 0.0), (0.9, 0.0)] + top[1:-1] + [(-0.9, 0.5)], -0.14, 0.0)
    make("mushroom_signboard_02", xform(v, UB), f, "sign", ["wood_dark"], "hard", pivot=UB @ V((0, 0, 0)))
    arc = [V((1.0 * math.cos(a), -0.1, 0.52 + 0.17 * math.sin(a))) for a in [math.pi * k / 8 for k in range(9)]]
    av, af = sweep(arc, [(-0.07, -0.1), (0.07, -0.1), (0.07, 0.1), (-0.07, 0.1)], [V((0, -1, 0))] * len(arc))
    fr = merge((av, af), box((-0.98, 0.35, 0.3), (0.14, 1.0, 0.72), 0, 0.006, 6),  # posts reach back into the trunk
               box((0.98, 0.35, 0.3), (0.14, 1.0, 0.72), 0, 0.006, 7))
    make("mushroom_signframe_02", xform(fr[0], UB), fr[1], "sign", ["wood_frame"], "hard", pivot=UB @ V((0, 0, 0)))
    capo = [(0.21 * math.cos(a), 0.26 + 0.18 * math.sin(a)) for a in [math.pi * k / 8 for k in range(9)]]
    ic = merge(prism(capo, -0.26, -0.12), prism([(-0.07, 0.04), (0.07, 0.04), (0.06, 0.3), (-0.06, 0.3)], -0.24, -0.12))
    make("mushroom_signicon_01", xform(ic[0], UB), ic[1], "sign", ["icon_cream"], "hard", pivot=UB @ V((0, -0.12, 0.04)))

    # ============================================================= TERTIARY: lanterns
    lan_prof = [(0, 0.0), (0.035, 0.0), (0.035, -0.08), (0.07, -0.1), (0.21, -0.2), (0.23, -0.24), (0.16, -0.26),
                (0.16, -0.56), (0.2, -0.58), (0.17, -0.65), (0.08, -0.68), (0, -0.68)]
    lan_prof = [(r * 1.35, z * 1.05) for r, z in lan_prof]
    for k, x in ((1, -0.96), (2, 0.67)):
        hook = LB @ V((x + 0.17, -0.2, -0.38))  # front face of the bottom sign beam
        hp = V((x, -2.7, hook.z - 0.14))
        v, f, _ = lathe(lan_prof, 6, rot0=math.pi / 6)
        rod = box((0, 0, 0.07), (0.035, 0.035, 0.15))  # short hanger
        arm = box((0, (hook.y - hp.y) / 2, 0.14), (0.045, hook.y - hp.y + 0.05, 0.045))  # hook bracket into the beam
        vv, ff = merge(([p + hp for p in v], f), ([p + hp for p in rod[0]], rod[1]), ([p + hp for p in arm[0]], arm[1]))
        make(f"mushroom_lantern_0{k}", vv, ff, "lanterns", ["metal", "glow"], "hard", pivot=hp + V((0, 0, 0.13)),
             mat_idx=lambda p, hp=hp: 1 if (abs(p.center.z - (hp.z - 0.43)) < 0.15 and
                                            math.hypot(p.center.x - hp.x, p.center.y - hp.y) > 0.18) else 0)

    # ============================================================= TERTIARY: spots
    cap_c = CAP_M @ V((0, 0, 1.8))
    SPOTS = [  # origin, dir, a, b
        (V((0.88, -10, 7.1)), V((0, 1, 0)), 1.3, 1.15, 20),
        (V((-2.7, -10, 6.08)), V((0, 1, 0)), 0.66, 0.62, 16),
        (cap_c, V((0.35, 1, 0.55)), 0.85, 0.8, 14),
        (cap_c, V((-0.9, 0.7, 0.35)), 0.6, 0.55, 12),
    ]
    for i, (o, d, a, b, na) in enumerate(SPOTS):
        v, f = spot_pad(cap_bvh, cap_c, o, d, a, b, 0.18 * a, nang=na, seed=40 + i)
        make(f"mushroom_spot_{i + 1:02d}", v, f, "spots", ["spot_cream"], "smooth", pivot=sum(v, V()) / len(v))
    for nn, (o, d, a) in (("01", (V((-3.18, -10, 3.62)), V((0, 1, 0)), 0.32)), ("02", (V((3.36, -10, 4.34)), V((0, 1, 0)), 0.4))):
        bvh, cc = side_bvh[nn]
        v, f = spot_pad(bvh, cc, o, d, a, a * 0.85, 0.18 * a, nang=12, seed=60 + int(nn))
        make(f"mushroom_sidespot_{nn}", v, f, "spots", ["spot_cream"], "smooth", pivot=sum(v, V()) / len(v))

    # ============================================================= TERTIARY: tiny mushrooms
    TINY = [(-2.19, 0.37, 0.38, 0.47, 0.12, 0.2), (-2.62, 0.24, 0.24, 0.26, 0.08, -0.15), (2.18, 0.28, 0.28, 0.37, 0.09, 0.1)]
    for k, (x, R, H, zr, sr, tilt) in enumerate(TINY, 1):
        h, _ = trunk_hit(x, 0.3)
        base = V((x, h.y - R - 0.15, 0.0))
        M = Matrix.Translation(base + V((0, 0, zr))) @ Matrix.Rotation(tilt * 0.4, 4, "Y")
        tprof = [(r * R, z * H) for r, z in ((0, 1), (0.5, 0.9), (0.85, 0.62), (1.0, 0.25), (0.95, 0.03), (0.8, 0.05), (0, 0.3))]
        v, f = cap_mesh(tprof, 8, M, seed=70 + k, R=R)
        bvh = bvh_of(v, f)
        make(f"mushroom_tinycap_{k:02d}", v, f, "props", ["cap_red"], "lowpoly", pivot=M @ V((0, 0, 0)))
        v, f = stem_mesh(base, base + V((0.02, 0, zr * 0.5)), M @ V((0, 0, 0.15 * H)), sr * 1.15, sr * 0.85, n=4, k=8)
        make(f"mushroom_tinystem_{k:02d}", v, f, "props", ["spot_cream"], "smooth", pivot=base)
        cc = M @ V((0, 0, 0.5 * H))
        dv = merge(*[spot_pad(bvh, cc, cc, d, R * 0.22, R * 0.2, 0.025, nang=5, seed=80 + k + j)
                     for j, d in enumerate((V((-0.2, -1, 0.7)),))])
        make(f"mushroom_tinyspots_{k:02d}", dv[0], dv[1], "props", ["spot_cream"], "smooth",
             pivot=sum(dv[0], V()) / len(dv[0]))

    # ============================================================= TERTIARY: rocks
    def rock(c, s, seed, n=26):
        rnd = random.Random(seed)
        pts = []
        for i in range(n):
            zz = 1 - 2 * (i + 0.5) / n
            rr = math.sqrt(1 - zz * zz)
            a = i * 2.39996 + rnd.uniform(-0.3, 0.3)
            p = V((rr * math.cos(a) * s[0], rr * math.sin(a) * s[1], zz * s[2])) * (1 + rnd.uniform(-0.08, 0.08))
            p += c
            p.z = max(p.z, 0.0)
            pts.append(p)
        bm = bmesh.new()
        for p in pts:
            bm.verts.new(p)
        bmesh.ops.convex_hull(bm, input=bm.verts[:])
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
        idx = {v: i for i, v in enumerate(bm.verts)}
        out = ([v.co.copy() for v in bm.verts], [tuple(idx[v] for v in f.verts) for f in bm.faces])
        bm.free()
        return out

    ROCKS = [(-3.2, 0.36, 0.32, 0.75, 0.45), (-1.87, 0.25, 0.22, 0.42, 0.2), (1.67, 0.31, 0.26, 0.56, 0.3),
             (0.9, 0.5, 0.42, 0.9, -6.0), (1.75, 0.3, 0.26, 0.5, -5.6)]  # last two: a rock group at the back base
    for k, (x, sx, sy_, sz, push) in enumerate(ROCKS, 1):
        if push < 0:  # back side: place against the trunk from behind
            h = trunk_bvh.ray_cast(V((x, 9.0, 0.2)), V((0, -1, 0)))[0]
            c = V((x, h.y + 0.08, sz * 0.38))  # half-buried in the trunk base
        else:
            h, _ = trunk_hit(x, 0.2)
            c = V((x, h.y - push, sz * 0.38))
        v, f = rock(c, (sx, sy_, sz * 0.66), 90 + k, n=22)
        make(f"mushroom_rock_{k:02d}", v, f, "props", ["rock_gray"], "smooth", pivot=V((c.x, c.y, 0)))  # rounded stones

    # ============================================================= TERTIARY: leaf clumps
    def leaf(base, d, nh, L, W, rnd):
        d = d.normalized()
        s = nh.cross(d).normalized()
        n = d.cross(s).normalized()
        outline = [(0, 0), (-0.4, 0.14), (-0.56, 0.42), (-0.48, 0.72), (-0.22, 0.95), (0.22, 0.95), (0.48, 0.72),
                   (0.56, 0.42), (0.4, 0.14)]  # broad round-tipped leaf
        verts = []
        for w, l in outline:
            cup = 0.18 * W * w * w - 0.12 * L * l * l
            verts.append(base + d * (l * L) + s * (w * W) + n * cup)
        mid = base + d * 0.42 * L + n * (-0.12 * L * 0.18)
        th = 0.035
        verts += [mid + n * th, mid - n * th]
        k = len(outline)
        faces = [(k, j, (j + 1) % k) for j in range(k)] + [(k + 1, (j + 1) % k, j) for j in range(k)]
        return verts, faces

    CLUMPS = [  # anchor fn, count, seed, up bias, leaf size, push out from the trunk
        ("01", lambda: trunk_side(1.1, -0.95, -0.3), 9, 1, 0.45, 1.6, -0.08),  # bushes fanning out of the trunk sides
        ("02", lambda: trunk_side(1.1, 0.94, -0.35), 9, 2, 0.45, 1.6, -0.08),
        ("03", lambda: (trunk_hit(-2.75, 0.25)[0], V((-0.4, -1, 0)).normalized()), 9, 3, 0.8, 1.1, -0.08),
        ("04", lambda: (trunk_hit(2.35, 0.25)[0], V((0.35, -1, 0)).normalized()), 10, 4, 0.8, 1.1, -0.08),
    ]
    for nn, anc, cnt, seed, upb, ls, push in CLUMPS:
        rnd = random.Random(100 + seed)
        a, nrm = anc()
        nrm = V((nrm.x, nrm.y, 0)).normalized()
        side = UP.cross(nrm)
        parts = []
        for i in range(cnt):
            spread = (i / (cnt - 1) - 0.5) * 2.2 + rnd.uniform(-0.2, 0.2)
            d = nrm * rnd.uniform(0.5, 1.0) + side * spread * 0.6 + UP * (upb + rnd.uniform(-0.3, 0.5))
            if d.z < 0.08:
                d.z = 0.08
            b = a + side * spread * 0.3 + UP * rnd.uniform(-0.2, 0.2) + nrm * push * rnd.uniform(0.3, 1.0)
            b.z = max(b.z, 0.03)
            L = rnd.uniform(0.5, 0.7) * ls
            parts.append(leaf(b, d, UP * 0.4 + nrm * 0.6 + V((0, -0.4, 0)), L, L * 0.85, rnd))
        v, f = merge(*parts)
        v = [V((p.x, p.y, max(p.z, 0.0))) for p in v]
        make(f"mushroom_leaves_{nn}", v, f, "foliage", ["leaf_green"], "smooth", pivot=V((a.x, a.y, max(a.z - 0.2, 0))))

# ---------------------------------------------------------------- finish: origins, shading, UVs, parenting
bpy.context.view_layer.update()
for obj, style, pivot, soft in OBJS:
    me = obj.data
    if pivot is None:
        xs = [v.co for v in me.vertices]
        pivot = V((sum(v.x for v in xs) / len(xs), sum(v.y for v in xs) / len(xs), min(v.z for v in xs)))
    me.shade_smooth()
    if STYLE[style] is not None:
        me.set_sharp_from_angle(angle=math.radians(STYLE[style]))
    if soft:
        ok = [soft(v.co) for v in me.vertices]
        for e in me.edges:
            if ok[e.vertices[0]] and ok[e.vertices[1]]:
                e.use_edge_sharp = False
    me.transform(Matrix.Translation(-pivot))
    obj.location = pivot
    obj.parent = root
for obj, *_ in OBJS:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

tris = sum(len(p.vertices) - 2 for o, *_ in OBJS for p in o.data.polygons)
print("BUILD_OK objects", len(OBJS), "tris", tris)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mushroom.blend"))
