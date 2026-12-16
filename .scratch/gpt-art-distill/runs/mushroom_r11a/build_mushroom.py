"""Mushroom-house build: rebuilds the whole asset from an empty scene.

blender -b --factory-startup --python build_mushroom.py
Scale 1 unit = 1 m, ground z = 0, front faces -Y. Proportions come from concept_notes.md.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

RUN = os.path.dirname(os.path.abspath(__file__))
A = "mushroom"
TAU = 2 * math.pi

bpy.ops.wm.read_factory_settings(use_empty=True)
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
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1.0)
    if m.node_tree:
        p = m.node_tree.nodes.get("Principled BSDF")
        if p:
            p.inputs["Base Color"].default_value = (*rgb, 1.0)
            if emit:
                p.inputs["Emission Color"].default_value = (*rgb, 1.0)
                p.inputs["Emission Strength"].default_value = emit
    MATS[name] = m


for n, c, e in (
    ("cap_red", (0.72, 0.13, 0.08), 0), ("spot_cream", (0.93, 0.85, 0.68), 0), ("gill_tan", (0.88, 0.68, 0.40), 0),
    ("trunk_wood", (0.90, 0.74, 0.46), 0), ("tunnel_frame", (0.80, 0.52, 0.22), 0), ("tunnel_dark", (0.10, 0.05, 0.03), 0),
    ("sign_wood", (0.22, 0.13, 0.08), 0), ("frame_wood", (0.42, 0.25, 0.12), 0), ("metal", (0.22, 0.22, 0.24), 0),
    ("glow", (1.0, 0.72, 0.25), 4.0), ("leaf", (0.42, 0.56, 0.16), 0), ("rock", (0.72, 0.68, 0.60), 0),
):
    mat(n, c, e)

SHARP = {"hard": 35, "lowpoly": 20, "cap": 15, "smooth": None}  # caps: big flat facets read on every cap alike


def mk(name, verts, faces, cname, mats, pivot=(0, 0, 0), style="smooth", face_mat=None):
    """verts are world-space; the object origin goes to `pivot`."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(MATS[m])
    if face_mat:
        for p in me.polygons:
            p.material_index = face_mat(p)
    me.transform(Matrix.Translation(-Vector(pivot)))
    ob = bpy.data.objects.new(name, me)
    ob.location = pivot
    coll(cname).objects.link(ob)
    ob.parent = root
    me.shade_smooth()
    if SHARP[style]:
        me.set_sharp_from_angle(angle=math.radians(SHARP[style]))
    return ob


def world_bvh(ob):
    bpy.context.view_layer.update()
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def lathe(profile, segs, rmod=None, twist=None, jit=0.0, zjit=0.0, ajit=0.0, rng=None):
    """profile: (r, z) list from one pole to the other; r == 0 rows become poles."""
    verts, faces, rings = [], [], []
    for i, (r, z) in enumerate(profile):
        if r <= 1e-9:
            rings.append([len(verts)])
            verts.append(Vector((0, 0, z)))
            continue
        ring = []
        for j in range(segs):
            th = TAU * j / segs + (twist(z) if twist else 0.0)
            if rng and ajit:
                th += rng.uniform(-ajit, ajit) * TAU / segs
            rr = r * (rmod(th, z, j) if rmod else 1.0)
            zz = z
            if rng:
                rr += rng.uniform(-jit, jit)
                zz += rng.uniform(-zjit, zjit)
            ring.append(len(verts))
            verts.append(Vector((rr * math.cos(th), rr * math.sin(th), zz)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1:
            faces += [(a[0], b[j], b[(j + 1) % segs]) for j in range(segs)]
        elif len(b) == 1:
            faces += [(a[j], b[0], a[(j + 1) % segs]) for j in range(segs)]
        else:
            faces += [(a[j], b[j], b[(j + 1) % segs], a[(j + 1) % segs]) for j in range(segs)]
    return verts, faces


def place(verts, rot_deg, loc):
    m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix()
    return [m @ v + Vector(loc) for v in verts]


def tilt(back, roll, yaw=0.0):
    """back: front edge up (deg); roll: left side down (deg)."""
    return (-back, -roll, yaw)


# ---------------------------------------------------------------- caps + gills
class Cap:
    def __init__(self, R, h, rt, rise, plan, shear=0.0, root=0.27, lip=0.87, hx=0.0, lite=False, wamp=0.0):
        self.R, self.h, self.rt, self.rise, self.plan, self.shear, self.hx = R, h, rt, rise, plan, shear, hx
        self.lite = lite  # small caps: fewer profile rows
        self.wamp = wamp  # soft vertical waves in the rim edge
        self.root, self.lip = root, min(lip, 1 - 1.15 * rt / R)  # the underside starts inside the rim roll
        self.zt = 0.55 * rt + rise  # rim outer top (underside root sits at local z 0)

    def under(self, rf):
        """underside height at radius fraction rf (concave: rises from the stem root to the rim)."""
        u_out = self.zt - 0.55 * self.rt
        if rf <= self.root:
            return -0.03 * self.R * (1 - rf / self.root) * 0.3
        return u_out - self.rise + self.rise * ((rf - self.root) / (self.lip - self.root)) ** 1.3

    def profile(self):
        zt, h, rt = self.zt, self.h, self.rt
        R = self.R
        if self.lite:
            top = [(0.0, 1.0), (0.4, 0.88), (0.68, 0.6), (0.84, 0.27)]
            under = (self.lip, self.root)
        else:
            top = [(0.0, 1.0), (0.22, 0.93), (0.55, 0.6), (0.8, 0.25)]  # soft crown, same measured slope
            under = (self.lip, 0.72, 0.57, 0.42, self.root)
        p = [(rf * R, zt + f * h) for rf, f in top]
        self.n_top = len(p)
        # rolled rim: one continuous profile; the dome runs nearly tangent onto a thick lip (radius 0.6 rt)
        # that rolls down and curls under toward the gills (no ledge, no separate brim)
        rho = 0.6 * rt
        p += [(R - rho + rho * math.cos(math.radians(a)), zt - 0.6 * rho + rho * math.sin(math.radians(a)))
              for a in (70, 35, 0, -40, -80, -115, -145)]
        p += [(rf * R, self.under(rf)) for rf in under]
        p += [(0.0, self.under(0.0))]
        return p

    def wave(self, th, rf):
        return self.wamp * (math.cos(3 * th + 0.7) + 0.5 * math.cos(5 * th + 2.0)) * max(0.0, (rf - 0.8) / 0.2) ** 2

    def mesh(self, segs, rng, jit):
        v, f = lathe(self.profile(), segs, rmod=lambda th, z, j: self.plan(th), jit=jit * self.R,
                     zjit=jit * self.R * 0.7, ajit=0.18, rng=rng)
        for q in v:
            th = math.atan2(q.y, q.x)
            rf = math.hypot(q.x, q.y) / (self.R * self.plan(th))
            q.z += self.wave(th, rf)
            if q.z < self.zt - 0.3 * self.rt:  # lip thickness varies ~1.0-1.4x around the cap
                q.z -= 0.4 * self.rt * (0.5 + 0.5 * math.cos(2 * th + 1.3)) * max(0.0, min(1.0, (rf - 0.86) / 0.08))
            if q.z > self.zt:  # crown leans toward +X (concept peak sits right of the trunk axis)
                t = (q.z - self.zt) / self.h
                q.z = self.zt + (q.z - self.zt) * (1 + self.hx * q.x / self.R)
                q.x += self.shear * t ** 1.5
        return v, f

    def gills(self, n, depth, samples=4):
        """closed ring of rounded fins under the underside. The inner ring is a deep collar buried in the stem,
        so the fins run down into the stem as tapering fingers; the top surface stays hidden inside the cap."""
        N = n * samples
        # first ring: a smooth collar just inside the stem, so stem and fins meet on a clean ring, not a sawtooth;
        # the fins end short of the rim lip, leaving a band of plain underside
        # fins are deepest at mid-span and shallow at the root, so they fan out under the cap as radial plates
        # instead of a skirt hanging around the trunk's neck; the collar stays inside the stem
        if self.lite:
            bot_rf, dfrac = (0.18, 0.5, 0.78), (1.0, 1.0, 0)
        else:
            bot_rf, dfrac = (0.3, 0.45, 0.64, 0.78), (0.5, 0.45, 0.6, 0)
        rib = (1.0, 0.9, 0.05, 0.9)  # chunky rounded fins with two shoulder loops, narrow dark gaps
        verts, faces = [], []

        def ring(rf, dz_fn, count=N):
            idx = []
            for k in range(count):
                th = TAU * k / count
                r = rf * self.R * self.plan(th)
                idx.append(len(verts))
                verts.append(Vector((r * math.cos(th), r * math.sin(th),
                                     self.under(rf) + dz_fn(k) + self.wave(th, rf))))
            return idx

        rings = [ring(bot_rf[0], lambda k, d=depth * dfrac[0]: -0.03 - d)]
        for i, (rf, df) in enumerate(zip(bot_rf[1:-1], dfrac[1:-1])):
            # big cap: the fins fade to 70% relief on the ring next to the collar, so they run down into the
            # stem as soft flutes instead of dangling spikes
            m = 0.7 if i == 0 and not self.lite else 1.0
            rings.append(ring(rf, lambda k, d=depth * df, m=m: -0.03 - d * (1 - m + m * rib[k % samples])))
        rings.append(ring(bot_rf[-1], lambda k: 0.08))
        for a, b in zip(rings, rings[1:]):
            faces += [(a[k], b[k], b[(k + 1) % N], a[(k + 1) % N]) for k in range(N)]
        # hidden top inside the cap: one coarse ring (a vertex per fin) bridged with triangles, no wasted quads
        M = n
        top = ring(bot_rf[1], lambda k: 0.15, M)
        for dense in (rings[-1], rings[0]):
            for k in range(M):
                a = [dense[(samples * k + j) % N] for j in range(samples + 1)]
                b0, b1 = top[k], top[(k + 1) % M]
                h = samples // 2
                faces += [(a[j], a[j + 1], b0) for j in range(h)]
                faces.append((a[h], b1, b0))
                faces += [(a[j], a[j + 1], b1) for j in range(h, samples)]
        return verts, faces


def plan_fn(coefs):
    return lambda th: 1.0 + sum(a * math.cos(k * th + p) for k, a, p in coefs)


def build_cap(idx, cap, rot, pivot, segs, gill_n, gill_depth, seed):
    rng = random.Random(seed)
    v, f = cap.mesh(segs, rng, 0.005)  # light jitter: planes vary in size without denting the dome
    ob = mk(f"{A}_cap_{idx:02d}", place(v, rot, pivot), f, "caps", ["cap_red"], pivot, "cap")
    # the rolled rim stays soft: clear sharp edges from the shoulder row down (vertex 0 is the crown pole)
    first = 1 + segs * (cap.n_top - 2)
    sharp = ob.data.attributes.get("sharp_edge")
    if sharp:
        for e in ob.data.edges:
            if min(e.vertices) >= first:
                sharp.data[e.index].value = False
    gv, gf = cap.gills(gill_n, gill_depth)
    mk(f"{A}_gills_{idx:02d}", place(gv, rot, pivot), gf, "gills", ["gill_tan"], pivot, "smooth")
    return ob


# ---------------------------------------------------------------- spots (raised pads that follow the surface)
SPOT_N = [0]


def spot(bvh, X, Z, ru, rv, rot=0.0, th=0.09, segs=16, pitch=0.0, cname="spots",
         rings=((0.4, 1.0), (0.7, 0.9), (0.88, 0.68), (0.97, 0.36), (1.0, 0.08))):
    d = Vector((0, math.cos(math.radians(pitch)), -math.sin(math.radians(pitch))))
    hit, n, _, _ = bvh.ray_cast(Vector((X, 0, Z)) - d * 60, d)
    assert hit is not None, f"spot ray missed at {X},{Z}"
    u = Vector((0, 0, 1)).cross(n)
    u = u.normalized() if u.length > 1e-3 else Vector((1, 0, 0))
    v = n.cross(u).normalized()
    c, s = math.cos(rot), math.sin(rot)
    u, v = u * c + v * s, -u * s + v * c
    verts, faces = [], []

    def surf(q):
        loc, nn, _, _ = bvh.find_nearest(q)
        return loc, nn

    loc, nn = surf(hit)
    verts.append(loc + nn * th)
    ids = []
    for fr, hf in rings:
        ring = []
        for j in range(segs):
            a = TAU * j / segs
            loc, nn = surf(hit + u * ru * fr * math.cos(a) + v * rv * fr * math.sin(a))
            ring.append(len(verts))
            verts.append(loc + nn * th * hf)
        ids.append(ring)
    ring = []
    for j in range(segs):
        a = TAU * j / segs
        loc, nn = surf(hit + u * ru * math.cos(a) + v * rv * math.sin(a))
        ring.append(len(verts))
        verts.append(loc - nn * 0.05)
    ids.append(ring)
    verts.append(hit - n * 0.08)
    bot = len(verts) - 1
    faces += [(0, ids[0][j], ids[0][(j + 1) % segs]) for j in range(segs)]
    for a, b in zip(ids, ids[1:]):
        faces += [(a[j], b[j], b[(j + 1) % segs], a[(j + 1) % segs]) for j in range(segs)]
    faces += [(ids[-1][j], bot, ids[-1][(j + 1) % segs]) for j in range(segs)]
    SPOT_N[0] += 1
    return mk(f"{A}_spot_{SPOT_N[0]:02d}", verts, faces, cname, ["spot_cream"], hit, "smooth")


# ---------------------------------------------------------------- tubes (stems)
def tube(pts, radius, segs, flutes=0, famp=0.0, rng=None):
    """pts: centreline samples; radius(t). Closed with poles at both ends."""
    m = len(pts)
    tans = [(pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(m)]
    nrm = tans[0].cross(Vector((0, 0, 1)) if abs(tans[0].z) < 0.9 else Vector((1, 0, 0))).normalized()
    verts, rings = [], []
    for i, (p, t) in enumerate(zip(pts, tans)):
        nrm = (nrm - t * nrm.dot(t)).normalized()
        bi = t.cross(nrm)
        r = radius(i / (m - 1))
        ring = []
        for j in range(segs):
            a = TAU * j / segs
            rr = r * (1 + famp * math.cos(flutes * a)) + (rng.uniform(-0.01, 0.01) if rng else 0)
            ring.append(len(verts))
            verts.append(p + (nrm * math.cos(a) + bi * math.sin(a)) * rr)
        rings.append(ring)
    faces = []
    for a, b in zip(rings, rings[1:]):
        faces += [(a[j], b[j], b[(j + 1) % segs], a[(j + 1) % segs]) for j in range(segs)]
    s = len(verts)
    verts.append(pts[0] - tans[0] * radius(0) * 0.4)
    e = len(verts)
    verts.append(pts[-1] + tans[-1] * radius(1) * 0.4)
    faces += [(s, rings[0][(j + 1) % segs], rings[0][j]) for j in range(segs)]
    faces += [(e, rings[-1][j], rings[-1][(j + 1) % segs]) for j in range(segs)]
    return verts, faces


def bezier(p0, p1, p2, p3, n):
    p0, p1, p2, p3 = map(Vector, (p0, p1, p2, p3))
    return [p0 * (1 - t) ** 3 + p1 * 3 * t * (1 - t) ** 2 + p2 * 3 * t * t * (1 - t) + p3 * t ** 3
            for t in (i / (n - 1) for i in range(n))]


# ---------------------------------------------------------------- trunk + tunnel
def trunk_targets():
    # (z, half-width from the concept); r0 = target / peak modulation
    # the top fans out into the gill roots (concept gill attach is ~3.4 m wide), no pinched neck
    return [(5.85, 0.0), (5.4, 2.35), (4.8, 2.02), (4.3, 1.96), (3.8, 2.25), (3.1, 2.68),
            (2.45, 3.12), (1.8, 3.62), (1.15, 4.15), (0.7, 4.38), (0.3, 4.5), (0.08, 4.4), (0.0, 4.18), (0.0, 0.0)]


T_SEGS = 56
FLUTE_S = 8  # samples per flute: 7 broad rounded folds with soft valleys (concept), not thin cloth-like pleats
FLUTE_P = (-1.0, -0.45, 0.2, 0.55, 0.65, 0.55, 0.2, -0.45)
rng_t = random.Random(7)
FLUTE_AMP = [rng_t.uniform(0.7, 1.3) for _ in range(T_SEGS // FLUTE_S)]


def A_fl(z):
    return 0.065 + 0.03 * max(0.0, 1 - z / 2.5)


def B_root(z):
    return 0.13 * max(0.0, 1 - z / 2.4) ** 1.5


def front_bulge(th, z):
    return 0.42 * math.exp(-((z - 4.1) / 1.05) ** 2) * max(0.0, -math.sin(th)) ** 2


def trunk_rmod_factory():
    def rmod(th, z, j):
        f = FLUTE_P[j % FLUTE_S] * FLUTE_AMP[j // FLUTE_S]
        # the lobes either side of the door stay smooth (no vertical grooves reading as pillars)
        d = (th + math.pi / 2 + math.pi) % TAU - math.pi
        door = math.exp(-(d / 0.75) ** 4) * max(0.0, min(1.0, (3.6 - z) / 0.8))
        # root lobes flank the tunnel; the front-left and back-right ones are larger (natural asymmetry)
        # peaked lobes (narrow buttress ridges, broad valleys) instead of a soft hexagon of flat facets
        s = ((1 + math.cos(6 * th)) / 2) ** 1.6 * 1.6 - 0.45
        lobe = B_root(z) * s * (1 + 0.35 * math.cos(2 * th + 1.5 * math.pi))
        return 1 + A_fl(z) * f * (1 - door) + lobe
    return rmod


def build_trunk():
    prof = []
    for z, w in trunk_targets():
        r0 = w / (1 + 0.6 * A_fl(z) + B_root(z)) if w else 0.0
        prof.append((r0, z))
    rmod = trunk_rmod_factory()
    v, f = lathe(prof, T_SEGS, rmod=rmod, twist=lambda z: 0.10 * math.sin(z * 0.7), jit=0.004, zjit=0.0,
                 rng=random.Random(11))
    for q in v:
        if q.z > 0.01 and abs(q.x) + abs(q.y) > 0:
            th = math.atan2(q.y, q.x)
            # flutes near the door fan outward toward the ground, so the grooves bend around the arch
            d = (th + math.pi / 2 + math.pi) % TAU - math.pi
            win = math.radians(75)
            if abs(d) < win:
                k = 0.6 * max(0.0, min(1.0, (3.4 - q.z) / 3.4))
                th = -math.pi / 2 + d * (1 + k * (1 - abs(d) / win))
            r = math.hypot(q.x, q.y)
            q.x, q.y = r * math.cos(th), r * math.sin(th)
            b = front_bulge(th, q.z)
            q.x += math.cos(th) * b
            q.y += math.sin(th) * b * 1.0
            q.y *= 0.96  # slightly shallower than wide
    return mk(f"{A}_trunk_01", v, f, "trunk", ["trunk_wood", "tunnel_frame", "tunnel_dark"], (0, 0, 0), "smooth")


def arch(a, h, zb, n=12):
    """round arch: semicircular top on short jambs that bow slightly outward from the floor"""
    zs = h - a
    jamb = [(0.93 * a, zb), (0.99 * a, (zb + zs) / 2), (a, zs)]
    top = [(a * math.cos(math.pi * i / n), zs + a * math.sin(math.pi * i / n)) for i in range(1, n)]
    return jamb + top + [(-x, z) for x, z in reversed(jamb)]


def tunnel_cutter(cx):
    # flared mouth, then three stepped arch rings, then a deep narrow tunnel
    # the outer ring flares steeply so the cut never grazes the trunk surface (tangent cuts leave non-manifold seams)
    # two thick arch rings: each steps in through a 45° chamfer (reads as a rounded ring in clay), then a
    # 0.45 m band; behind them a tunnel ~1.5x the door width deep
    # the arch crown sits just under the sign (concept: arch top Z 2.65 = lower board bottom); the cut runs below
    # the ground all the way, so the tunnel has no lit floor slab and falls into shadow
    secs = ((-5.4, 2.4, 3.45, -0.05), (-2.6, 1.75, 2.6, -0.05), (-2.47, 1.55, 2.4, -0.05), (-2.36, 1.43, 2.28, -0.05),
            (-1.9, 1.41, 2.26, -0.05), (-1.77, 1.22, 2.07, -0.05), (-1.66, 1.1, 1.95, -0.05), (2.6, 0.98, 1.83, -0.05))
    verts, rings = [], []
    for y, a, h, zb in secs:
        ring = []
        for x, z in arch(a, h, zb):
            ring.append(len(verts))
            verts.append(Vector((cx + x, y, z)))
        rings.append(ring)
    m = len(rings[0])
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        faces += [(r0[j], r1[j], r1[(j + 1) % m], r0[(j + 1) % m]) for j in range(m)]
    for ring, (y, a, h, _) in ((rings[0], secs[0]), (rings[-1], secs[-1])):
        c = len(verts)
        verts.append(Vector((cx, y, h * 0.45)))
        faces += [(c, ring[j], ring[(j + 1) % m]) for j in range(m)]
    me = bpy.data.meshes.new("cutter")
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("cutter", me)
    sc.collection.objects.link(ob)
    return ob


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


def boolean_diff(ob, cutter):
    bpy.context.view_layer.update()
    n0 = len(ob.data.vertices)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "MANIFOLD"
    mod.object = cutter
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(mod)
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)
    assert len(new.vertices) != n0, "boolean did nothing"
    for i in reversed(range(len(new.materials))):  # the cutter brings an empty slot
        if new.materials[i] is None:
            new.materials.pop(index=i)
    cleanup(new)
    new.shade_smooth()


# ---------------------------------------------------------------- props
def box_strip(xs, z0, ztop, t):
    """closed board: columns at xs, bottom z0 (number or z0(x)), top ztop(x); back face at y=0, front at y=-t."""
    verts, faces = [], []
    for x in xs:
        zt, zb = ztop(x), (z0(x) if callable(z0) else z0)
        verts += [Vector((x, -t, zb)), Vector((x, -t, zt)), Vector((x, 0, zb)), Vector((x, 0, zt))]
    for i in range(len(xs) - 1):
        fb, ft, bb, bt = 4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3
        nb, nt, mb, mt = fb + 4, ft + 4, bb + 4, bt + 4
        faces += [(fb, nb, nt, ft), (bb, bt, mt, mb), (ft, nt, mt, bt), (fb, bb, mb, nb)]
    last = 4 * (len(xs) - 1)
    faces += [(0, 1, 3, 2), (last, last + 2, last + 3, last + 1)]
    return verts, faces


def lin(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def extrude_poly(poly, t):
    """flat glyph in the XZ plane, extruded from y=0 to y=-t; triangulated caps."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, 0, z)) for x, z in poly]
    face = bm.faces.new(vs)
    r = bmesh.ops.extrude_face_region(bm, geom=[face])
    for e in r["geom"]:
        if isinstance(e, bmesh.types.BMVert):
            e.co.y -= t
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    verts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


class Wrap:
    """places flat sign geometry (x along the board, y=0 at the back) on the trunk front: a slight bend
    (radius `bend`) and a lean that follows the trunk slope; the back centre sits at radius Rs."""

    def __init__(self, Rs, lean, zref, bend=5.0):
        self.Rs, self.k, self.zref, self.B = Rs, math.tan(math.radians(lean)), zref, bend

    def __call__(self, verts, dy=0.0):
        out = []
        for q in verts:
            rad = self.B - (q.y + dy) - self.k * (q.z - self.zref)
            a = q.x / self.B
            out.append(Vector((rad * math.sin(a), -rad * math.cos(a) + self.B - self.Rs, q.z)))
        return out


def surface_radius(bvh, x, z):
    hit, *_ = bvh.ray_cast(Vector((x, -20, z)), Vector((0, 1, 0)))
    return math.hypot(hit.x, hit.y)


def merge(parts):
    verts, faces = [], []
    for v, f in parts:
        o = len(verts)
        verts += v
        faces += [[i + o for i in face] for face in f]
    return verts, faces


def build_sign(trunk_bvh):
    # lower board: X -1.48..1.37, Z 2.65..3.66 ; upper: X -1.30..1.17, Z 3.64..4.64
    out = {}
    for key, (x0, x1, z0, z1) in {"lower": (-1.48, 1.37, 2.65, 3.66), "upper": (-1.30, 1.17, 3.64, 4.64)}.items():
        cx = (x0 + x1) / 2
        rb = surface_radius(trunk_bvh, cx, z0 + 0.12)
        rt = surface_radius(trunk_bvh, cx, z1 - 0.12)
        lean = min(22.0, math.degrees(math.atan2(rb - rt, (z1 - z0) - 0.24)))
        zref = (z0 + z1) / 2
        rm = surface_radius(trunk_bvh, cx, zref)
        out[key] = (Wrap(min(rm, (rb + rt) / 2) - 0.03, lean, zref), x0, x1, z0, z1, cx)

    w, x0, x1, z0, z1, cx = out["lower"]
    xs = lin(x0 + 0.06, x1 - 0.06, 4)
    parts_wood = [box_strip(xs, z0 + 0.12, lambda x: z1 - 0.12, 0.16)]
    xs2 = lin(x0, x1, 4)
    frame = [box_strip(xs2, z1 - 0.18, lambda x: z1, 0.28), box_strip(xs2, z0, lambda x: z0 + 0.18, 0.28),
             box_strip(lin(x0 + 0.02, x0 + 0.16, 1), z0 + 0.18, lambda x: z1 - 0.18, 0.26),
             box_strip(lin(x1 - 0.16, x1 - 0.02, 1), z0 + 0.18, lambda x: z1 - 0.18, 0.26)]
    plates = [bolt(px, pz, 0.065, 0.0, -0.34) for px in (x0 + 0.08, x1 - 0.08) for pz in (z0 + 0.09, z1 - 0.09)]
    v1, f1 = merge(parts_wood)
    v2, f2 = merge(frame)
    v3, f3 = merge(plates)
    v, f = merge([(v1, f1), (v2, f2), (v3, f3)])
    nmat = [0] * len(f1) + [1] * len(f2) + [2] * len(f3)
    lower = mk(f"{A}_signboard_02", w(v), f, "sign", ["sign_wood", "frame_wood", "metal"],
               w([Vector((cx, 0, z0))])[0], "hard", face_mat=lambda p: nmat[p.index])
    # glyphs: hourglass + 4 dashes (glow)
    hg = [(-0.2, 0.22), (0.2, 0.22), (0.2, 0.16), (0.05, 0.0), (0.2, -0.16), (0.2, -0.22), (-0.2, -0.22),
          (-0.2, -0.16), (-0.05, 0.0), (-0.2, 0.16)]
    parts = [extrude_poly([(x - 0.85, z + 3.15) for x, z in hg], 0.14)]
    for a, b in ((-0.54, -0.32), (-0.14, 0.07), (0.19, 0.40), (0.58, 0.79)):
        parts.append(extrude_poly([(a, 3.1), (b, 3.1), (b, 3.16), (a, 3.16)], 0.12))
    v, f = merge(parts)
    mk(f"{A}_signicon_02", w(v, dy=-0.12), f, "sign", ["glow"], w([Vector((cx, -0.14, 3.15))])[0], "hard")
    lower_front = w([Vector((x, -0.42, z0)) for x in (-1.07, 0.98)])

    w, x0, x1, z0, z1, cx = out["upper"]
    xs = lin(x0 + 0.1, x1 - 0.1, 8)
    half = (x1 - x0) / 2 - 0.1

    def arch_top(x):  # clearly curved top edge
        return z1 - 0.04 - 0.38 * ((x - cx) / half) ** 2

    board = box_strip(xs, z0, arch_top, 0.18)
    trim = box_strip(lin(x0 + 0.1, x1 - 0.1, 4), z0 - 0.02, lambda x: z0 + 0.12, 0.27)
    border = box_strip(xs, lambda x: arch_top(x) - 0.11, lambda x: arch_top(x) + 0.03, 0.27)  # arched top rail
    posts = []
    for px in (x0 + 0.07, x1 - 0.07):
        ztop = z0 + 0.62
        pv, pf = box_strip(lin(px - 0.07, px + 0.07, 1), z0 - 0.04, lambda x: ztop, 0.3)
        posts.append((pv, pf))
        knob = [Vector((px - 0.09, -0.32, ztop)), Vector((px + 0.09, -0.32, ztop)),
                Vector((px + 0.09, 0.02, ztop)), Vector((px - 0.09, 0.02, ztop)),
                Vector((px, -0.15, ztop + 0.13))]
        posts.append((knob, [(0, 1, 2, 3), (0, 4, 1), (1, 4, 2), (2, 4, 3), (3, 4, 0)]))
    v1, f1 = board
    v2, f2 = merge([trim, border] + posts)
    v, f = merge([(v1, f1), (v2, f2)])
    nmat = [0] * len(f1) + [1] * len(f2)
    mk(f"{A}_signboard_01", w(v), f, "sign", ["sign_wood", "frame_wood"], w([Vector((cx, 0, z0))])[0], "hard",
       face_mat=lambda p: nmat[p.index])
    # mushroom icon (cream): dome cap + stem
    # domed cap much wider than its short stem, with an overhanging rim, so it reads as a mushroom, not an arrow
    icon = [(0.38 * math.cos(math.pi * i / 10), -0.04 + 0.3 * math.sin(math.pi * i / 10) ** 0.8) for i in range(11)]
    icon += [(-0.36, -0.1), (-0.1, -0.08), (-0.13, -0.38), (0.13, -0.38), (0.1, -0.08), (0.36, -0.1)]
    v, f = extrude_poly([(x - 0.09, z + 4.08) for x, z in icon], 0.14)
    mk(f"{A}_signicon_01", w(v, dy=-0.14), f, "sign", ["spot_cream"], w([Vector((-0.09, -0.16, 4.08))])[0], "hard")
    return lower_front, lower


def prism(n, r0, z0, r1, z1, c=(0.0, 0.0), rot=0.0):
    """n-sided frustum along Z, closed with triangle fans (no ngons)."""
    v = [Vector((c[0] + r * math.cos(rot + TAU * i / n), c[1] + r * math.sin(rot + TAU * i / n), z))
         for r, z in ((r0, z0), (r1, z1)) for i in range(n)]
    f = [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
    if n == 3:  # a triangle needs no fan
        return v, f + [(2, 1, 0), (3, 4, 5)]
    v += [Vector((c[0], c[1], z0)), Vector((c[0], c[1], z1))]
    f += [(2 * n, (i + 1) % n, i) for i in range(n)] + [(2 * n + 1, n + i, n + (i + 1) % n) for i in range(n)]
    return v, f


def bolt(px, pz, r, y0, y1):
    """hex bolt head along -Y (toward the viewer)."""
    v, f = prism(6, r, y0, r * 0.85, y1, rot=math.pi / 6)
    return [Vector((px + q.x, q.z, pz + q.y)) for q in v], f


def lantern(idx, hang):
    """hexagonal cage lantern hanging from a short bracket arm."""
    arm = ([Vector((x, y, z)) for z in (-0.03, 0.05) for x, y in ((-0.035, -0.04), (0.035, -0.04), (0.035, 0.36),
                                                                  (-0.035, 0.36))],
           [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
    bars = [prism(3, 0.022, -0.33, 0.022, -0.79, c=(0.215 * math.cos(TAU * i / 6), 0.215 * math.sin(TAU * i / 6)))
            for i in range(6)]
    metal = merge([arm, prism(4, 0.022, -0.02, 0.022, -0.2), prism(6, 0.07, -0.18, 0.29, -0.34),
                   prism(6, 0.26, -0.78, 0.15, -0.9)] + bars)
    glass = prism(6, 0.19, -0.34, 0.19, -0.78)
    v, f = merge([metal, glass])
    nmat = [0] * len(metal[1]) + [1] * len(glass[1])
    rotm = Euler((0, 0, math.radians(8 if idx == 1 else -6))).to_matrix()
    v = [rotm @ (q * 1.25) + Vector(hang) for q in v]
    return mk(f"{A}_lantern_{idx:02d}", v, f, "lanterns", ["metal", "glow"], hang, "hard",
              face_mat=lambda p: nmat[p.index])


def rock(idx, center, size, seed):
    rng = random.Random(seed)
    bm = bmesh.new()
    for i in range(40):
        z = rng.uniform(-0.2, 1.0)
        a = rng.uniform(0, TAU)
        rr = math.sqrt(max(0.0, 1 - z * z)) * rng.uniform(0.85, 1.05)
        bm.verts.new((center[0] + size[0] * rr * math.cos(a), center[1] + size[1] * rr * math.sin(a),
                      max(-0.05, size[2] * z)))
    hull = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({g for g in hull["geom_interior"] + hull["geom_unused"]
                                    if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.verts.index_update()
    verts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return mk(f"{A}_rock_{idx:02d}", verts, faces, "rocks", ["rock"], (center[0], center[1], 0), "lowpoly")


def leaf(L, W, th=0.05):
    """closed broad oval leaf along +X: a simple card with a soft centre rib and a gentle bend along its length
    (no curled edges: small curled blades read as crumpled noise at game distance)."""
    ts = (0.3, 0.7)
    hw = (0.48, 0.42)
    droop = lambda x: -0.15 * L * (x / L) ** 2
    v = [Vector((0, 0, 0)), Vector((L, 0, droop(L)))]
    for t, h in zip(ts, hw):
        x = t * L
        v += [Vector((x, W * h, droop(x) - 0.02 * W)), Vector((x, -W * h, droop(x) - 0.02 * W)),
              Vector((x, 0, droop(x) + th)), Vector((x, 0, droop(x) - th))]
    # per station k: left 2+4k, right 3+4k, rib top 4+4k, rib bottom 5+4k; base 0, tip 1
    n = len(ts)
    f = []
    for rib in (4, 5):
        for side in (2, 3):
            f.append((0, side, rib))
            f += [(rib + 4 * k, side + 4 * k, side + 4 * (k + 1), rib + 4 * (k + 1)) for k in range(n - 1)]
            f.append((rib + 4 * (n - 1), side + 4 * (n - 1), 1))
    return v, f


def bush(idx, center, r, h, count, L, seed):
    """a leaf clump: a low round mound (the mass that reads in clay) shingled with broad leaves lying on it,
    tips lifted outward. Mound and leaves are separate closed islands in one object."""
    rng = random.Random(seed)
    c = Vector(center)
    mv, mf = lathe([(0, h), (0.5 * r, 0.9 * h), (0.85 * r, 0.55 * h), (r, 0.15 * h), (0.85 * r, -0.05), (0, -0.05)],
                   8, jit=0.04 * r, zjit=0.04 * h, rng=rng)
    parts = [([q + c for q in mv], mf)]
    out = math.atan2(center[1], center[0])  # leaves cover the side away from the trunk
    for i in range(count):
        az = out + 3.6 * (i / (count - 1) - 0.5) + rng.uniform(-0.2, 0.2)
        el = math.radians(rng.uniform(40, 60) if i % 2 else rng.uniform(60, 80))
        nrm = Vector((math.cos(az) * math.cos(el) / r, math.sin(az) * math.cos(el) / r, math.sin(el) / h)).normalized()
        p = c + Vector((math.cos(az) * math.cos(el) * r, math.sin(az) * math.cos(el) * r, math.sin(el) * h))
        side = Vector((-math.sin(az), math.cos(az), 0))
        # leaves hug the mound: from their root high on it they run down its slope, lifted ~15° off the surface,
        # so the clump reads as one rounded leafy mass (no blades sticking out as claws)
        down = Vector((math.cos(az) * math.sin(el) * r, math.sin(az) * math.sin(el) * r, -math.cos(el) * h))
        d = (down.normalized() + nrm * 0.27).normalized()
        side = (side - d * side.dot(d)).normalized()
        m = Matrix((d, side, d.cross(side))).transposed()
        ll = L * rng.uniform(0.85, 1.1)
        v, f = leaf(ll, ll, th=0.06)
        base = p - d * 0.15 * ll - nrm * 0.04
        parts.append(([m @ q + base for q in v], f))
    v, f = merge(parts)
    return mk(f"{A}_bush_{idx:02d}", v, f, "bushes", ["leaf"], (center[0], center[1], max(0.0, center[2] - 0.2)),
              "smooth")


MINI_N = [0]


def mini_mushroom(base, R, top, rot, seed):
    MINI_N[0] += 1
    i = MINI_N[0]
    rng = random.Random(seed)
    h = R * 0.95
    stem_top = top - h * 0.8
    prof = [(0.0, h * 0.8), (0.5 * R, h * 0.68), (0.85 * R, h * 0.4), (R, h * 0.06), (0.9 * R, -0.08 * h),
            (0.55 * R, 0.0), (0.0, 0.04 * h)]
    v, f = lathe(prof, 10, jit=0.015 * R, zjit=0.015 * R, ajit=0.15, rng=rng)
    pivot = Vector((base[0], base[1], stem_top))
    capob = mk(f"{A}_minicap_{i:02d}", place(v, rot, pivot), f, "minis", ["cap_red"], pivot, "lowpoly")
    sr = R * 0.36
    prof = [(0.0, stem_top + 0.05), (sr * 0.85, stem_top + 0.05), (sr * 0.9, stem_top * 0.6), (sr * 1.15, 0.08),
            (sr * 1.05, -0.02), (0.0, -0.02)]
    v, f = lathe(prof, 6, jit=0.004, rng=rng)
    mk(f"{A}_ministem_{i:02d}", [Vector((q.x + base[0], q.y + base[1], q.z)) for q in v], f, "minis",
       ["spot_cream"], (base[0], base[1], 0), "smooth")
    return capob


# ================================================================ build
trunk = build_trunk()
trunk_bvh = world_bvh(trunk)

cutter = tunnel_cutter(-0.04)
cut_bvh = world_bvh(cutter)
boolean_diff(trunk, cutter)
for p in trunk.data.polygons:  # cut faces: warm frame rings at the mouth, dark deeper in
    c = Vector(p.center)
    loc, _, _, d = cut_bvh.find_nearest(c)
    if d is not None and d < 0.02:
        p.material_index = 1 if c.y < -1.95 else 2
bpy.data.objects.remove(cutter)
# hard edges only where the material changes (trunk -> frame -> dark tunnel); the stepped arch rings stay
# smooth-shaded so they read as soft rounded steps, not hard stripes
bm = bmesh.new()
bm.from_mesh(trunk.data)
sharp_ids = [e.index for e in bm.edges if len(e.link_faces) == 2
             and e.link_faces[0].material_index != e.link_faces[1].material_index]
bm.free()
attr = trunk.data.attributes.get("sharp_edge") or trunk.data.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
for i in sharp_ids:
    attr.data[i].value = True

# concept: gills meet the trunk at Z ~5.35 and the front rim's lower edge sits at Z ~6.7, so the underside is a
# deep concave umbrella leaning back 13° to show the gill fan from the front
# lip ~0.8 m thick (concept band ~0.5 m seen from the front), rise/height re-balanced to keep the measured rim line
big = Cap(6.0, 3.0, 0.8, 1.63, plan_fn([(1, 0.03, -0.4), (2, 0.025, 1.2), (3, 0.018, 2.1)]), shear=0.55, wamp=0.22,
          hx=0.25)  # left half of the dome sits lower (concept), the rim keeps its own tilt
cap1 = build_cap(1, big, tilt(13, 5), (0.12, 0.0, 4.95), 20, 20, 0.85, 21)
# side caps: total cap height ~0.57 of width as measured on the concept, rims at the measured heights
capL = Cap(1.4, 0.95, 0.3, 0.5, plan_fn([(2, 0.04, 0.3)]), shear=-0.08, lite=True, wamp=0.05)
cap2 = build_cap(2, capL, tilt(12, 12), (-3.2, -1.5, 3.55), 16, 9, 0.17, 22)
capR = Cap(2.1, 1.45, 0.4, 0.65, plan_fn([(2, 0.035, 1.0), (3, 0.02, 0.2)]), shear=0.1, lite=True, wamp=0.08)
cap3 = build_cap(3, capR, tilt(12, -8), (3.6, -2.5, 3.85), 18, 10, 0.24, 23)

# stems of the side mushrooms rise out of the trunk flanks (mostly upward, so no view sees them end-on)
# they leave the trunk a little below mid height and lean outward to their caps
for idx, ctrl, r_top, r_flare in ((2, ((-1.6, -0.7, 1.8), (-2.75, -1.0, 2.0), (-2.95, -1.5, 3.0), (-3.2, -1.5, 3.85)), 0.46, 0.3),
                                  (3, ((1.6, -1.1, 1.9), (2.75, -1.9, 2.35), (3.45, -2.4, 3.0), (3.6, -2.5, 4.15)), 0.8, 0.35)):
    pts = bezier(*ctrl, 9)
    # tapers from a branch-like root flare at the trunk to a slim neck under the cap
    v, f = tube(pts, lambda t, a=0.72 * r_top, b=r_flare + 0.25: a + b * (1 - t) ** 2.2, 12, rng=random.Random(idx))
    mk(f"{A}_stem_{idx:02d}", v, f, "stems", ["trunk_wood"], tuple(ctrl[0]), "smooth")

# spots (raised pads projected onto the caps)
b1 = world_bvh(cap1)
PAD = ((0.35, 1.0), (0.65, 0.85), (0.85, 0.5), (1.0, 0.0))  # pillowy domes that blend into the cap at the edge
spot(b1, 1.21, 8.87, 1.55, 1.25, rot=0.08, th=0.2, segs=18, rings=PAD)
# left spot sits on the upper dome, about 1 m above the rim (concept), not on the rim edge
spot(b1, -3.2, 7.95, 0.85, 0.72, rot=-0.35, th=0.16, segs=16, rings=PAD)
# the back of the cap carries spots too (reads from every view); pitch 180 casts from behind
spot(b1, -1.4, 8.3, 1.0, 0.85, rot=0.3, th=0.16, segs=16, pitch=180, rings=PAD)
spot(b1, 3.3, 7.2, 0.7, 0.6, rot=-0.2, th=0.14, segs=14, pitch=180, rings=PAD)
spot(world_bvh(cap3), 4.38, 5.54, 0.5, 0.4, rot=-0.2, th=0.16, segs=10, rings=PAD)
spot(world_bvh(cap2), -3.54, 4.85, 0.4, 0.3, rot=0.25, th=0.13, segs=10, rings=PAD)

lantern_hooks, _ = build_sign(trunk_bvh)
for i, p in enumerate(lantern_hooks, 1):
    lantern(i, (p.x, p.y - 0.04, 2.63))

# base dressing
mc = [mini_mushroom((-2.6, -3.62, 0), 0.47, 1.1, (6, -10, 0), 31),
      mini_mushroom((-3.13, -3.2, 0), 0.3, 0.68, (-4, 12, 0), 32),
      mini_mushroom((2.84, -3.45, 0), 0.35, 0.87, (5, -6, 0), 33)]
for ob, pts in zip(mc, (((-2.75, 0.95), (-2.38, 0.82)), (), ())):
    bv = world_bvh(ob)
    for x, z in pts:
        spot(bv, x, z, 0.075, 0.065, th=0.03, segs=6, cname="minis", rings=((0.6, 1.0), (1.0, 0.15)))

for i, (c, s, seed) in enumerate((((-3.95, -2.45, 0), (0.45, 0.4, 0.85), 41), ((-2.05, -4.05, 0), (0.3, 0.28, 0.5), 42),
                                   ((2.2, -3.95, 0), (0.42, 0.36, 0.62), 43)), 1):
    rock(i, c, s, seed)

# broad-leaf clumps: two on the root flare at the silhouette edges (concept Z 1.5-2.0, they break the outline),
# two at the front corners of the door next to the rocks
bush(1, (-3.65, -1.0, 1.4), 0.85, 0.85, 4, 1.1, 51)
bush(2, (-3.0, -3.2, 0.0), 0.75, 0.75, 10, 0.85, 52)
bush(3, (3.7, -1.05, 1.45), 0.85, 0.85, 4, 1.1, 53)
bush(4, (2.7, -3.35, 0.0), 0.8, 0.75, 10, 0.85, 54)

# UVs for every mesh
for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RUN, f"{A}.blend"))
print("BUILD OK", len([o for o in bpy.data.objects if o.type == "MESH"]), "meshes")
