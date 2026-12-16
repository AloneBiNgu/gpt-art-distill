"""Mushroom house build. Run: blender -b --factory-startup --python build_mushroom.py
Z up, front = -Y, ground at z=0, all parts at the origin pivot."""
import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
TAU = math.tau
sin, cos = math.sin, math.cos

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- helpers
def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF") if nt else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        bsdf.inputs["Roughness"].default_value = 0.75
        if emit:
            bsdf.inputs["Emission Color"].default_value = (*rgb, 1)
            bsdf.inputs["Emission Strength"].default_value = emit
    return m


M_RED = mat("cap_red", (0.62, 0.08, 0.05))
M_CREAM = mat("cream", (0.85, 0.72, 0.52))
M_TRUNK = mat("trunk", (0.78, 0.58, 0.32))
M_DARK = mat("tunnel_dark", (0.05, 0.03, 0.02))
M_WOOD = mat("wood_dark", (0.16, 0.08, 0.04))
M_WOODL = mat("wood_light", (0.35, 0.18, 0.08))
M_METAL = mat("metal", (0.25, 0.2, 0.15))
M_GLOW = mat("lantern_glow", (1.0, 0.6, 0.15), emit=3.0)
M_LEAF = mat("leaf", (0.3, 0.45, 0.1))
M_ROCK = mat("rock", (0.55, 0.52, 0.46))


def smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def spline(pts, x):
    """Catmull-Rom through (x, y) knots, clamped at the ends."""
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    i = next(i for i in range(len(pts) - 1) if pts[i][0] <= x <= pts[i + 1][0])
    p0, p1, p2, p3 = (pts[max(i - 1, 0)][1], pts[i][1], pts[i + 1][1], pts[min(i + 2, len(pts) - 1)][1])
    t = (x - pts[i][0]) / (pts[i + 1][0] - pts[i][0])
    return 0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)


class Geo:
    """Accumulates verts/faces (+ per-face material slot) for one object."""

    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add_v(self, p):
        self.v.append(Vector(p))
        return len(self.v) - 1

    def add_f(self, idx, slot=0):
        self.f.append(tuple(idx))
        self.m.append(slot)

    def merge(self, other, mtx=Matrix(), slot_map=None):
        off = len(self.v)
        self.v += [mtx @ p for p in other.v]
        for f, s in zip(other.f, other.m):
            self.add_f([i + off for i in f], slot_map[s] if slot_map else s)


def make_obj(name, g, mats, smooth=True, sharp=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in g.v], [], g.f)
    for m in mats:
        me.materials.append(m)
    for poly, s in zip(me.polygons, g.m):
        poly.material_index = s
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if smooth:
        me.shade_smooth()
        if sharp:
            me.set_sharp_from_angle(angle=math.radians(sharp))
    else:
        me.shade_flat()
    return ob


def ring_grid(g, rings, closed=True, slot=0, skip=lambda i, k: False):
    """rings ordered top->bottom (or along the profile), each CCW seen from +Z; outward normals."""
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        n = len(a)
        for k in range(n if closed else n - 1):
            if skip(i, k):
                continue
            k2 = (k + 1) % n
            g.add_f((a[k], b[k], b[k2], a[k2]), slot)


# ---------------------------------------------------------------- mushroom cap (shared by all caps)
def build_cap(R, H, T, gills, rho_j, seed, wob=0.045, dz_amp=0.07, top_rings=10, ga=0.35, segs_per_gill=3, under=5,
              lite=False):
    """Cap in local space: rim-top level at z=0, apex at z~H, thick rolled lip of thickness T,
    radial gills on the underside running from the lip to the stem junction at rho_j."""
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, TAU) for _ in range(6)]
    N = gills * segs_per_gill
    gamp = [rnd.uniform(0.8, 1.15) for _ in range(gills)]

    def Rth(th):
        return R * (1 + wob * sin(2 * th + ph[0]) + 0.65 * wob * sin(3 * th + ph[1]) + 0.35 * wob * sin(5 * th + ph[2]))

    def dz(th):
        return dz_amp * H * (0.6 * sin(2 * th + ph[3]) + 0.4 * sin(3 * th + ph[4]))

    prof = []  # (rho, h, gill_t or None)
    for i in range(1, top_rings + 1):
        rho = 0.955 * (i / top_rings) ** 0.8
        prof.append((rho, H * (1 - (rho / 0.955) ** 2.4) ** 0.6 * 0.9 + 0.1 * H * (1 - rho), None))
    if lite:  # tiny props: two-ring rounded lip, no band crease
        prof += [(1.0, -0.35 * T, None), (0.95, -1.0 * T, 0.0)]
    else:  # thick rolled rim band: soft crease under the dome, bulge out, roll under
        prof += [(0.985, 0.04 * H, None), (1.01, -0.28 * T, None), (1.013, -0.62 * T, None),
                 (0.995, -0.88 * T, None), (0.962, -1.0 * T, None), (0.93, -0.99 * T, 0.0)]
    for i in range(1, under + 1):
        t = i / under
        rho = 0.93 + (rho_j - 0.93) * t
        prof.append((rho, -1.0 * T + 0.55 * T * t ** 1.3, t))
    prof += [(rho_j * 0.45, 0.2 * T, None)]  # hidden inside the stem: one ring then the pole

    g = Geo()
    top = g.add_v((0, 0, H))
    rings = []
    for rho, h, gt in prof:
        ring = []
        for k in range(N):
            th = TAU * k / N
            r = rho * Rth(th)
            # lip/underside heights are multiples of T: vary the rim band thickness around the cap
            tk = 1 + 0.16 * sin(3 * th + ph[5]) + 0.07 * sin(7 * th + ph[2]) if h < 0 else 1.0
            z = h * tk + dz(th) * min(rho, 1.0)
            if gt is not None and gt > 0:
                c = 0.5 + 0.5 * cos(TAU * k / segs_per_gill)
                d = ga * T * smoothstep(0.0, 0.35, gt) * (1 - 0.35 * gt) * gamp[k // segs_per_gill]
                z -= d * c ** 1.5
            ring.append(g.add_v((r * cos(th), r * sin(th), z)))
        rings.append(ring)
    bot = g.add_v((0, 0, prof[-1][1] + 0.15 * T))
    n = N
    for k in range(n):
        g.add_f((top, rings[0][k], rings[0][(k + 1) % n]))
    ring_grid(g, rings)
    for k in range(n):
        g.add_f((rings[-1][k], bot, rings[-1][(k + 1) % n]))
    return g


def add_spots(g_spots, cap_world_v, cap_world_f, spots, slot=0, segs=16):
    """Raised cream discs that follow the cap surface. spots: (center_dir, radius, height)."""
    bvh = BVHTree.FromPolygons([tuple(v) for v in cap_world_v], cap_world_f)
    for origin, direction, rad, hgt in spots:
        hit, nrm, _, _ = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
        if hit is None:
            print("spot miss", origin)
            continue
        t1 = nrm.orthogonal().normalized()
        t2 = nrm.cross(t1).normalized()
        rad_rings = [0.0, 0.55, 0.88, 1.0, 1.0]
        hts = [1.0, 0.92, 0.66, 0.25, -0.35]
        ring_ids = []
        for ri, (rr, hh) in enumerate(zip(rad_rings, hts)):
            if rr == 0:
                cnt = 1
            else:
                cnt = segs
            ids = []
            for k in range(cnt):
                a = TAU * k / segs
                q = hit + (t1 * cos(a) + t2 * sin(a) * 0.92) * (rr * rad)
                h2, n2, _, _ = bvh.ray_cast(q + nrm * 1.0, -nrm)
                base = h2 if h2 is not None else q
                ids.append(g_spots.add_v(base + nrm * (hh * hgt)))
            ring_ids.append(ids)
        c = ring_ids[0][0]
        r1 = ring_ids[1]
        for k in range(segs):
            g_spots.add_f((c, r1[k], r1[(k + 1) % segs]), slot)
        ring_grid(g_spots, ring_ids[1:], slot=slot)


def tube(g, pts, radii, segs=12, slot=0, twist_noise=0.0, seed=0):
    """Generalized cylinder along polyline pts, open ends, parallel-transport frames."""
    rnd = random.Random(seed)
    rings = []
    tang = [(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(len(pts))]
    nrm = tang[0].orthogonal().normalized()
    for i, (p, r) in enumerate(zip(pts, radii)):
        if i:
            axis = tang[i - 1].cross(tang[i])
            if axis.length > 1e-6:
                ang = tang[i - 1].angle(tang[i])
                nrm = Matrix.Rotation(ang, 3, axis.normalized()) @ nrm
        b = tang[i].cross(nrm)
        ring = []
        for k in range(segs):
            a = TAU * k / segs
            rr = r * (1 + twist_noise * sin(5 * a + i * 0.7 + rnd.uniform(0, 0.3)))
            ring.append(g.add_v(p + (nrm * cos(a) + b * sin(a)) * rr))
        rings.append(ring)
    # rings run base->top along the tube; with CCW order about the tangent this winding faces outward
    for i in range(len(rings) - 1):
        a, c = rings[i], rings[i + 1]
        for k in range(segs):
            k2 = (k + 1) % segs
            g.add_f((a[k], a[k2], c[k2], c[k]), slot)
    return rings


def bez(p0, p1, p2, t):
    return p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t * t


# ---------------------------------------------------------------- trunk with arched door tunnel
TN = 64
DW, DXC, DHT, DHS = 0.92, -0.12, 1.36, 0.62   # door half width, centre x, arch top, spring height
DHALF = 6                                     # door spans columns -6..6
YS = 0.88                                     # trunk depth squash
PROF = [(0, 2.5), (0.2, 2.27), (0.5, 2.08), (0.9, 1.9), (1.35, 1.72), (1.9, 1.45), (2.4, 1.17), (2.8, 1.03),
        (3.05, 1.01), (3.3, 1.08), (3.5, 1.28), (3.72, 1.5)]


def door_mask(x, z):
    return 1 - smoothstep(DW * 0.95, DW * 1.45, abs(x - DXC)) * 1.0 if z < DHT + 0.35 else 1 - smoothstep(DHT + 0.35, DHT + 0.8, z)


def trunk_r(th, z):
    r = spline(PROF, z)
    base = (1 - smoothstep(0.0, 1.9, z)) ** 1.3
    # root buttresses: sharp-crested lobes (|cos| ridge) that twist slightly as they climb
    ridge = 1 - abs(sin(3.5 * th + 0.55 * sin(1.4 * z) + 0.4)) ** 0.7
    buttress = 0.3 * (ridge - 0.45) + 0.05 * cos(3 * th + 1.9) + 0.03 * cos(5 * th + 0.8)
    grain = 0.04 * cos(11 * th + 0.9 * sin(1.1 * z + th)) * (0.5 + 0.5 * smoothstep(0.5, 2.5, z))
    flare = smoothstep(2.9, 3.6, z) * 0.07 * cos(12 * th)
    return r * (1 + buttress * (0.2 + 0.8 * base) + grain + flare)


def trunk_point(th, z, damp=0.0):
    r0 = spline(PROF, z)
    r = r0 + (trunk_r(th, z) - r0) * (1 - damp)
    return Vector((r * sin(th), -r * cos(th) * YS, z))


def build_trunk():
    g = Geo()
    z_low = [0.0, 0.13, 0.26, 0.38, 0.5, DHS]
    rd = len(z_low) - 1
    z_high = [0.95, 1.22, 1.55, 1.9, 2.25, 2.58, 2.86, 3.1, 3.32, 3.55]  # top row ends inside the cap
    g_high = [0.78, 0.45, 0.15]
    blend_high = [0.65, 0.3]
    rise = DHT - DHS

    def arch(x):
        u = (x - DXC) / DW
        return rise * math.sqrt(max(0.0, 1 - u * u))

    rows = []
    zs = z_low + z_high
    for j, zb in enumerate(zs):
        ring = [None] * TN
        r0 = spline(PROF, zb)
        th_r = math.asin(min(0.99, (DXC + DW) / r0))
        th_l = -math.asin(min(0.99, (DW - DXC) / r0))
        bl = 1.0 if j <= rd else (blend_high[j - rd - 1] if j - rd - 1 < len(blend_high) else 0.0)
        gh = 1.0 if j == rd else (g_high[j - rd - 1] if rd < j <= rd + len(g_high) else 0.0)
        for kk in range(TN):
            k = kk if kk <= TN // 2 else kk - TN  # signed column, 0 = front
            th_u = TAU * k / TN
            if -DHALF <= k <= DHALF:
                x = DXC + DW * k / DHALF
                z = zb + (arch(x) if j == rd else 0.0)
                if j > rd:
                    u = (x - DXC) / (DW * 1.25)
                    z = zb + gh * rise * max(0.0, 1 - u * u)
                rr = spline(PROF, z)
                th_x = math.asin(max(-0.99, min(0.99, x / rr)))
                th = th_x * bl + th_u * (1 - bl)
            else:
                # remaining columns spread uniformly between the door edges
                if k > 0:
                    t = (k - DHALF) / (TN // 2 - DHALF)
                    th_d = th_r + (math.pi - th_r) * t
                else:
                    t = (-k - DHALF) / (TN // 2 - DHALF)
                    th_d = th_l - (math.pi + th_l) * t
                th = th_d * bl + th_u * (1 - bl)
                z = zb
                if j > rd and gh > 0:
                    x0 = r0 * sin(th)
                    u = (x0 - DXC) / (DW * 1.25)
                    z = zb + gh * rise * max(0.0, 1 - u * u)
            x_here = spline(PROF, z) * sin(th)
            damp = door_mask(x_here, z)
            p = trunk_point(th, z, damp)
            if -DHALF <= k <= DHALF and j <= rd:
                # door edge columns stay on exact vertical lines
                rr = spline(PROF, z)
                xx = DXC + DW * k / DHALF
                p = Vector((xx, -math.sqrt(max(1e-4, rr * rr - xx * xx)) * YS, z))
            ring[kk] = g.add_v(p)
        rows.append(ring)

    def col(k):
        return k % TN

    # trunk faces: rows bottom->top, CCW columns
    for j in range(len(rows) - 1):
        for kk in range(TN):
            k = kk if kk <= TN // 2 else kk - TN
            if j < rd and -DHALF <= k < DHALF:
                continue
            a, b = rows[j], rows[j + 1]
            k2 = (kk + 1) % TN
            g.add_f((a[kk], a[k2], b[k2], b[kk]), 0)

    # door boundary: left edge up, arch left->right, right edge down
    B = [rows[j][col(-DHALF)] for j in range(rd + 1)]
    B += [rows[rd][col(k)] for k in range(-DHALF + 1, DHALF)]
    B += [rows[j][col(DHALF)] for j in range(rd, -1, -1)]
    bpts = [g.v[i].copy() for i in B]
    yref = trunk_point(0, 0.75, 1.0).y
    steps = [  # (sx, sz, depth, flatten) – three stepped arch rims, then the tunnel
        (0.995, 0.995, -0.08, 0.0), (0.95, 0.965, -0.09, 0.15), (0.9, 0.93, 0.02, 0.35),
        (0.86, 0.9, 0.04, 0.45), (0.82, 0.875, -0.02, 0.55), (0.77, 0.84, 0.0, 0.65),
        (0.72, 0.81, 0.12, 0.75), (0.67, 0.775, 0.1, 0.85), (0.62, 0.745, 0.13, 0.9),
        (0.56, 0.71, 0.3, 1.0), (0.53, 0.69, 0.75, 1.0), (0.5, 0.67, 1.25, 1.0),
    ]
    rings = [B]
    for sx, sz, d, f in steps:
        ring = []
        for p in bpts:
            x = DXC + (p.x - DXC) * sx
            z = p.z * sz
            y = p.y * (1 - f) + yref * f + d
            ring.append(g.add_v((x, y, z)))
        rings.append(ring)
    slots = [0] * 9 + [1] * 3
    for i in range(len(rings) - 1):
        a, c = rings[i], rings[i + 1]
        for k in range(len(a) - 1):
            g.add_f((a[k], c[k], c[k + 1], a[k + 1]), slots[i])
        g.add_f((a[0], a[-1], c[-1], c[0]), slots[i])  # floor
    g.add_f(list(reversed(rings[-1])), 1)  # back wall
    return g


# ---------------------------------------------------------------- assemble
# Main cap: drooping to the left, front edge lifted so the gills read from the front
cap_local = build_cap(R=3.2, H=1.75, T=0.62, gills=24, rho_j=0.36, seed=3, wob=0.045, dz_amp=0.06, top_rings=10)
cap_mtx = Matrix.Translation((0.05, 0.15, 3.55)) @ Euler((math.radians(-5), math.radians(-8), 0.3)).to_matrix().to_4x4()
cap = Geo()
cap.merge(cap_local, cap_mtx)

spots = Geo()
spot_defs = [  # (origin, direction toward cap, radius, height)
    ((0.55, -0.55, 9), (0, 0, -1), 1.0, 0.16),
    ((-1.95, -1.25, 9), (0, 0, -1), 0.55, 0.12),
    ((1.75, 1.55, 9), (0, 0, -1), 0.62, 0.12),
    ((-1.35, 1.95, 9), (0, 0, -1), 0.45, 0.1),
    ((2.45, -0.75, 9), (0, 0, -1), 0.34, 0.08),
    ((-0.55, 0.85, 9), (0, 0, -1), 0.36, 0.08),
]
add_spots(spots, cap.v, cap.f, spot_defs)

trunk = build_trunk()

# Side mushrooms growing out of the trunk
side_caps, side_stems = Geo(), Geo()


def side_mushroom(base, ctrl, top, cap_R, cap_H, cap_T, gills, tilt, seed, r_stem):
    p0, p1, p2 = Vector(base), Vector(ctrl), Vector(top)
    n = 9
    pts = [bez(p0, p1, p2, i / (n - 1)) for i in range(n)]
    radii = [r_stem * (1.0 + 0.9 * (1 - i / (n - 1)) ** 3 + 0.55 * (i / (n - 1)) ** 4) for i in range(n)]
    tube(side_stems, pts, radii, segs=14, twist_noise=0.04, seed=seed)
    gl = build_cap(R=cap_R, H=cap_H, T=cap_T, gills=gills, rho_j=0.33, seed=seed, wob=0.05, dz_amp=0.07, top_rings=6, ga=0.4, under=4)
    up = (p2 - p1).normalized()
    rot = up.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(tilt, 4, "Z")
    side_caps.merge(gl, Matrix.Translation(p2 + up * cap_T * 0.55) @ rot)
    return Matrix.Translation(p2 + up * cap_T * 0.55) @ rot, gl


lm, lgl = side_mushroom((-1.3, -0.1, 1.05), (-1.95, -0.15, 1.2), (-2.25, -0.25, 1.65), 0.76, 0.48, 0.24, 12, 0.4, 11, 0.22)
rm, rgl = side_mushroom((1.25, -0.35, 1.05), (1.9, -0.5, 1.25), (2.15, -0.6, 2.05), 1.1, 0.6, 0.3, 14, 1.1, 12, 0.29)
side_spots = Geo()
lcap_w = Geo(); lcap_w.merge(lgl, lm)
rcap_w = Geo(); rcap_w.merge(rgl, rm)
add_spots(side_spots, lcap_w.v, lcap_w.f, [((-2.5, -0.4, 6), (0, 0, -1), 0.27, 0.07), ((-2.05, 0.2, 6), (0, 0, -1), 0.16, 0.05)],
          segs=12)
add_spots(side_spots, rcap_w.v, rcap_w.f, [((2.55, -0.8, 6), (0, 0, -1), 0.34, 0.08), ((1.75, -0.2, 6), (0, 0, -1), 0.22, 0.06),
                                           ((2.45, 0.05, 6), (0, 0, -1), 0.18, 0.05)], segs=12)

# Tiny mushrooms at the base
minis = Geo()
for (x, y, h, R, seed) in [(-1.55, -2.2, 0.45, 0.28, 21), (-1.95, -1.95, 0.3, 0.17, 22), (1.6, -2.15, 0.36, 0.19, 23)]:
    p0 = Vector((x, y, -0.02))
    p2 = Vector((x + 0.03, y - 0.02, h))
    pts = [p0.lerp(p2, i / 3) for i in range(4)]
    tube(minis, pts, [R * 0.42, R * 0.36, R * 0.33, R * 0.34], segs=8, slot=0, seed=seed)
    mc = build_cap(R=R, H=R * 0.62, T=R * 0.28, gills=6, rho_j=0.4, seed=seed, wob=0.05, dz_amp=0.05, top_rings=3, ga=0.0,
                   segs_per_gill=2, under=1, lite=True)
    minis.merge(mc, Matrix.Translation(p2 + Vector((0, 0, R * 0.2))) @ Matrix.Rotation(0.15, 4, "X"), slot_map={0: 1})
    mw = Geo(); mw.merge(mc, Matrix.Translation(p2 + Vector((0, 0, R * 0.2))) @ Matrix.Rotation(0.15, 4, "X"))
    dots = Geo()
    add_spots(dots, mw.v, mw.f, [((x - R * 0.35, y - R * 0.4, 3), (0, 0, -1), R * 0.28, R * 0.06),
                                 ((x + R * 0.4, y - R * 0.1, 3), (0, 0, -1), R * 0.2, R * 0.05)], segs=8)
    minis.merge(dots, slot_map={0: 0})


# ---------------------------------------------------------------- sign + lanterns (hard surface)
def box(g, c, s, slot=0, bev=0.0, rot=None):
    """Chamfered box: 8 corner verts pulled in by bev on each axis -> 26-face rounded-corner block."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=s, verts=bm.verts)
    if bev > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bev, segments=1, affect="EDGES", profile=0.5)
    m = Matrix.Translation(c) @ (rot or Matrix())
    off = len(g.v)
    g.v += [m @ v.co for v in bm.verts]
    for f in bm.faces:
        g.add_f([v.index + off for v in f.verts], slot)
    bm.free()


def prism(g, outline, y0, depth, slot=0, bev=0.0):
    """Extrude an XZ outline (CCW seen from front) from y0 back to y0+depth, chamfer front edge."""
    n = len(outline)
    cx = sum(p[0] for p in outline) / n
    cz = sum(p[1] for p in outline) / n
    front_in = [g.add_v((cx + (x - cx) * (1 - bev), y0, cz + (z - cz) * (1 - bev))) for x, z in outline]
    front = [g.add_v((x, y0 + bev * 0.6, z)) for x, z in outline]
    back = [g.add_v((x, y0 + depth, z)) for x, z in outline]
    g.add_f(front_in, slot)  # CCW outline seen from the front -> faces -Y
    for k in range(n):
        k2 = (k + 1) % n
        g.add_f((front_in[k], front[k], front[k2], front_in[k2]), slot)
        g.add_f((front[k], back[k], back[k2], front[k2]), slot)


sign = Geo()
SX = -0.12
SY = -1.47   # sign front plane
# lower board: dark planks, light rails, metal corner plates
box(sign, (SX, SY + 0.09, 1.64), (1.42, 0.12, 0.42), slot=0, bev=0.02)
for zc in (1.415, 1.88):
    box(sign, (SX, SY + 0.03, zc), (1.56, 0.14, 0.1), slot=1, bev=0.025)
for xs in (-0.74, 0.74):
    box(sign, (SX + xs, SY + 0.04, 1.65), (0.1, 0.14, 0.56), slot=1, bev=0.025)
for xs in (-0.75, 0.75):
    for zc in (1.415, 1.88):
        box(sign, (SX + xs, SY - 0.04, zc), (0.13, 0.03, 0.13), slot=2, bev=0.01)
# hourglass relief + progress dashes
hx, hz = SX - 0.5, 1.645
prism(sign, [(hx - 0.09, hz - 0.13), (hx + 0.09, hz - 0.13), (hx + 0.09, hz - 0.1), (hx + 0.02, hz),
             (hx + 0.09, hz + 0.1), (hx + 0.09, hz + 0.13), (hx - 0.09, hz + 0.13), (hx - 0.09, hz + 0.1),
             (hx - 0.02, hz), (hx - 0.09, hz - 0.1)], SY - 0.0, 0.05, slot=3, bev=0.0)
for i in range(4):
    box(sign, (SX - 0.22 + i * 0.22, SY + 0.0, 1.645), (0.15, 0.04, 0.035), slot=3, bev=0.008)
# upper arched sign
arch_pts = [(SX - 0.62, 1.93), (SX + 0.62, 1.93)]
for i in range(9):
    t = i / 8
    x = SX + 0.62 - 1.24 * t
    arch_pts.append((x, 2.3 + 0.12 * math.sin(math.pi * t)))
prism(sign, arch_pts, SY + 0.04, 0.1, slot=0, bev=0.02)
frame_pts = [(SX - 0.68, 1.9), (SX + 0.68, 1.9)]
for i in range(9):
    t = i / 8
    x = SX + 0.68 - 1.36 * t
    frame_pts.append((x, 2.36 + 0.13 * math.sin(math.pi * t)))
prism(sign, frame_pts, SY + 0.1, 0.07, slot=1, bev=0.0)
for xs in (-0.66, 0.66):
    box(sign, (SX + xs, SY + 0.07, 2.12), (0.09, 0.12, 0.5), slot=1, bev=0.02)
# mushroom icon
icon = [(SX - 0.03, 2.03), (SX + 0.03, 2.03), (SX + 0.04, 2.15)]
for i in range(9):
    a = math.pi * i / 8
    icon.append((SX + 0.13 * math.cos(a), 2.15 + 0.11 * math.sin(a)))
icon.append((SX - 0.04, 2.15))
prism(sign, icon, SY + 0.0, 0.06, slot=3, bev=0.0)

lanterns = Geo()
for lx in (SX - 0.58, SX + 0.55):
    ly = SY - 0.22
    box(lanterns, (lx, SY - 0.1, 1.355), (0.05, 0.26, 0.04), slot=0)       # arm out of the rail
    box(lanterns, (lx, ly, 1.3), (0.035, 0.035, 0.1), slot=0)              # hook
    lz = 1.0
    # tapered square body with corner posts
    bm_pts = []
    prof = [(1.16, 0.06), (1.13, 0.1), (1.12, 0.07), (0.92, 0.065), (0.9, 0.085), (0.86, 0.06)]
    rings = []
    tip = lanterns.add_v((lx, ly, 1.25))
    for z, hw in prof:
        rings.append([lanterns.add_v((lx + hw * sx, ly + hw * sy, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    # CCW from +Z: (-1,-1)->(1,-1)->(1,1)->(-1,1)
    for k in range(4):
        lanterns.add_f((tip, rings[0][k], rings[0][(k + 1) % 4]), 0)
    for i in range(len(rings) - 1):
        slot = 1 if i == 2 else 0
        for k in range(4):
            k2 = (k + 1) % 4
            lanterns.add_f((rings[i][k], rings[i + 1][k], rings[i + 1][k2], rings[i][k2]), slot)
    lanterns.add_f(list(reversed(rings[-1])), 0)
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        box(lanterns, (lx + sx * 0.068, ly + sy * 0.068, 1.015), (0.022, 0.022, 0.2), slot=0)

# ---------------------------------------------------------------- rocks + foliage
rocks = Geo()
for (x, y, s, sq, seed) in [(-2.15, -0.9, 0.36, 0.7, 31), (-1.15, -1.95, 0.2, 0.75, 32), (1.25, -1.95, 0.27, 0.65, 33),
                            (1.6, -2.15, 0.06, 0.6, 34), (1.7, -2.12, 0.05, 0.6, 35), (2.1, 0.9, 0.3, 0.7, 36)]:
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    off = len(rocks.v)
    ph = [rnd.uniform(0, TAU) for _ in range(3)]
    for v in bm.verts:
        p = v.co
        n = 1 + 0.14 * sin(3 * p.x + ph[0]) * cos(2 * p.y + ph[1]) + 0.1 * sin(4 * p.z + ph[2])
        q = Vector((p.x * s * 1.25 * n, p.y * s * n, max(p.z, -0.25) * s * sq * n))
        rocks.add_v((x + q.x, y + q.y, q.z + 0.25 * s * sq * 0.6))
    for f in bm.faces:
        rocks.add_f([v.index + off for v in f.verts])
    bm.free()

leaves = Geo()


def leaf(c, yaw, pitch, L, W, roll=0.0):
    """Rounded, cupped leaf: midrib b-m1-m2-t plus three edge points per side (10 tris)."""
    def half_w(y):
        return 0.5 * W * math.sin(math.pi * min(y, 0.97)) ** 0.75

    cup = 0.09 * L
    pts = {"b": (0, 0, 0), "m1": (0, 0.32, 0), "m2": (0, 0.6, 0), "t": (0, 1.0, 0.02)}
    for nm, y in (("1", 0.2), ("2", 0.45), ("3", 0.76)):
        pts["L" + nm] = (-half_w(y), y, cup / L)
        pts["R" + nm] = (half_w(y), y, cup / L)
    m = Matrix.Translation(c) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Y")
    ids = {}
    for nm, (x, y, z) in pts.items():
        droop = -0.3 * y * y
        ids[nm] = leaves.add_v(m @ Vector((x, y * L, (z + droop) * L)))
    for f in (("b", "R1", "m1"), ("m1", "R1", "R2"), ("m1", "R2", "m2"), ("m2", "R2", "R3"), ("m2", "R3", "t"),
              ("b", "m1", "L1"), ("m1", "L2", "L1"), ("m1", "m2", "L2"), ("m2", "L3", "L2"), ("m2", "t", "L3")):
        leaves.add_f([ids[k] for k in f])


def clump(c, n, size, seed, face_yaw=None, spread=TAU):
    rnd = random.Random(seed)
    for i in range(n):
        yaw = (face_yaw if face_yaw is not None else 0) + spread * (rnd.random() - 0.5)
        inner = i < n * 0.4  # inner leaves stand up, outer ones splay low and sit further out
        L = size * rnd.uniform(0.75, 1.0 if inner else 1.15)
        pitch = math.radians(rnd.uniform(50, 72) if inner else rnd.uniform(12, 38))
        rad = rnd.uniform(0.0, 0.06) if inner else rnd.uniform(0.08, 0.2)
        # yaw measured from +Y; leaf points outward from the clump centre
        off = Vector((-sin(yaw) * rad, cos(yaw) * rad, rnd.uniform(0.0, 0.08)))
        leaf(Vector(c) + off, yaw, pitch, L, L * 0.75, rnd.uniform(-0.35, 0.35))


clump((-1.85, -2.05, 0.02), 20, 0.52, 41, face_yaw=math.pi, spread=TAU * 0.85)
clump((1.95, -1.95, 0.02), 22, 0.54, 42, face_yaw=math.pi, spread=TAU * 0.85)
clump((-2.7, -0.55, 0.05), 18, 0.58, 43, face_yaw=math.pi * 0.5, spread=TAU * 0.75)
clump((2.7, -0.45, 0.05), 18, 0.58, 44, face_yaw=-math.pi * 0.5, spread=TAU * 0.75)
clump((0.5, 2.45, 0.02), 12, 0.5, 45, face_yaw=0.0, spread=TAU * 0.75)

# ---------------------------------------------------------------- objects
objs = [
    make_obj("mushroom_cap", cap, [M_RED]),
    make_obj("mushroom_cap_spots", spots, [M_CREAM]),
    make_obj("mushroom_trunk", trunk, [M_TRUNK, M_DARK], sharp=70),
    make_obj("mushroom_side_caps", side_caps, [M_RED]),
    make_obj("mushroom_side_spots", side_spots, [M_CREAM]),
    make_obj("mushroom_side_stems", side_stems, [M_TRUNK]),
    make_obj("mushroom_minis", minis, [M_CREAM, M_RED]),
    make_obj("mushroom_sign", sign, [M_WOOD, M_WOODL, M_METAL, M_CREAM], sharp=35),
    make_obj("mushroom_lanterns", lanterns, [M_METAL, M_GLOW], sharp=35),
    make_obj("mushroom_rocks", rocks, [M_ROCK], sharp=60),
    make_obj("mushroom_foliage", leaves, [M_LEAF]),
]

# UVs (smart project) so the asset is texture-ready
for ob in objs:
    bpy.context.view_layer.objects.active = ob
    for o2 in objs:
        o2.select_set(o2 is ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")

tot = 0
for ob in objs:
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    tot += tris
    print(f"{ob.name:24s} verts={len(ob.data.vertices):6d} tris={tris:6d}")
print("TOTAL tris", tot)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mushroom.blend"))
