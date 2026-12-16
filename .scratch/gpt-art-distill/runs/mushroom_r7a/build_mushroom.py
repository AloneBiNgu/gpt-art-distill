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

OUT = os.path.dirname(os.path.abspath(__file__))
rng = random.Random(7)
PI = math.pi
SMOOTH, ROUND, HARD = "smooth", "round", "hard"

# ---------------------------------------------------------------- scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    for d in list(coll):
        coll.remove(d)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene


def material(name, rgb, emit=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    if m.node_tree is None:
        m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "cap": material("mushroom_cap_red", (0.72, 0.09, 0.05)),
    "spot": material("mushroom_spot_cream", (0.93, 0.85, 0.68)),
    "gill": material("mushroom_gill_cream", (0.90, 0.72, 0.45)),
    "stem": material("mushroom_stem_tan", (0.86, 0.66, 0.40)),
    "dark": material("mushroom_tunnel_dark", (0.06, 0.035, 0.02)),
    "wood_dark": material("mushroom_wood_dark", (0.17, 0.09, 0.05)),
    "wood": material("mushroom_wood_light", (0.42, 0.24, 0.12)),
    "metal": material("mushroom_metal", (0.12, 0.11, 0.10)),
    "glow": material("mushroom_glow", (1.0, 0.68, 0.22), emit=3.0),
    "leaf": material("mushroom_leaf_green", (0.36, 0.48, 0.14)),
    "rock": material("mushroom_rock_gray", (0.62, 0.58, 0.52)),
}

root = bpy.data.objects.new("mushroom_root", None)
scene.collection.objects.link(root)
COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(f"mushroom_{name}")
        scene.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


# ---------------------------------------------------------------- mesh helpers
def skin(bm, rings, close=False):
    """Bridge consecutive vertex rings; a 1-vertex ring is a pole."""
    seq = rings + [rings[0]] if close else rings
    for a, b in zip(seq, seq[1:]):
        n = max(len(a), len(b))
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1:
                bm.faces.new((a[0], b[j], b[i]))
            elif len(b) == 1:
                bm.faces.new((a[i], a[j], b[0]))
            else:
                bm.faces.new((a[i], a[j], b[j], b[i]))


def ring(bm, center, radius_fn, nseg, phase=0.0, xf=None):
    out = []
    for i in range(nseg):
        th = 2 * PI * i / nseg + phase
        r = radius_fn(th)
        p = Vector((center[0] + r * math.cos(th), center[1] + r * math.sin(th), center[2]))
        out.append(bm.verts.new(xf(p) if xf else p))
    return out


def lathe(bm, profile, nseg, rmod=None, xf=None, phase=0.0):
    rings = []
    for r, z in profile:
        if r <= 1e-6:
            p = Vector((0, 0, z))
            rings.append([bm.verts.new(xf(p) if xf else p)])
        else:
            rings.append(ring(bm, (0, 0, z), (lambda th, r=r, z=z: rmod(th, z, r)) if rmod else (lambda th, r=r: r), nseg, phase, xf))
    skin(bm, rings)
    return rings


def tube(bm, pts, radii, nseg):
    n = len(pts)
    t0 = (pts[1] - pts[0]).normalized()
    u = t0.cross(Vector((0, 0, 1)) if abs(t0.z) < 0.9 else Vector((1, 0, 0))).normalized()
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u)
        rings.append([bm.verts.new(p + radii[i] * (math.cos(a) * u + math.sin(a) * v))
                      for a in (2 * PI * k / nseg for k in range(nseg))])
    t1 = (pts[-1] - pts[-2]).normalized()
    skin(bm, [[bm.verts.new(pts[0] - t0 * radii[0] * 0.4)]] + rings + [[bm.verts.new(pts[-1] + t1 * radii[-1] * 0.4)]])


def bezier(p0, p1, p2, n):
    return [(1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2 for t in (i / (n - 1) for i in range(n))]


def box(bm, lo, hi, bevel=0.0):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    size, mid = Vector(hi) - Vector(lo), (Vector(hi) + Vector(lo)) / 2
    for v in vs:
        v.co = Vector((v.co.x * size.x, v.co.y * size.y, v.co.z * size.z)) + mid
    if bevel:
        edges = list({e for v in vs for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=vs + edges, offset=bevel, segments=1, affect="EDGES", profile=0.5)


def extrude_outline(bm, outline_xz, y0, y1):
    """Closed prism from an XZ outline between y0 (front) and y1 (back); caps fan-triangulated."""
    front = [bm.verts.new((x, y0, z)) for x, z in outline_xz]
    back = [bm.verts.new((x, y1, z)) for x, z in outline_xz]
    cx = sum(p[0] for p in outline_xz) / len(outline_xz)
    cz = sum(p[1] for p in outline_xz) / len(outline_xz)
    skin(bm, [[bm.verts.new((cx, y0, cz))], front, back, [bm.verts.new((cx, y1, cz))]])


def jitter(verts, amp, zamp=None):
    for v in verts:
        v.co += Vector((rng.uniform(-amp, amp), rng.uniform(-amp, amp), rng.uniform(-(zamp or amp), zamp or amp)))


def finish_bm(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def cleanup(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


OBJS = []


def make(name, bm, collection, mats, style, pivot="base"):
    finish_bm(bm)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(M[m])
    obj = bpy.data.objects.new(name, me)
    coll(collection).objects.link(obj)
    obj["style"] = style
    obj["pivot"] = pivot
    OBJS.append(obj)
    return obj


def set_pivot(obj, mode):
    me = obj.data
    xs = [v.co for v in me.vertices]
    lo = Vector([min(c[i] for c in xs) for i in range(3)])
    hi = Vector([max(c[i] for c in xs) for i in range(3)])
    p = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z if mode == "top" else lo.z))
    me.transform(Matrix.Translation(-p))
    obj.location = p
    obj.parent = root


def bvh_of(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def boolean_union(obj, other):
    boolean_diff(obj, other, "UNION")


def boolean_diff(obj, cutter, operation="DIFFERENCE"):
    bpy.context.view_layer.update()
    n0 = len(obj.data.vertices)
    mod = obj.modifiers.new("cut", "BOOLEAN")
    mod.operation = operation
    mod.object = cutter
    mod.solver = "MANIFOLD"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    obj.modifiers.remove(mod)
    old = obj.data
    obj.data = me
    bpy.data.meshes.remove(old)
    assert len(me.vertices) != n0, f"boolean on {obj.name} did nothing"
    # the operand brings an empty material slot: its faces take the target's base material, the slot goes
    empty = {i for i, m in enumerate(me.materials) if m is None}
    for p in me.polygons:
        if p.material_index in empty:
            p.material_index = 0
    while me.materials and me.materials[-1] is None:
        me.materials.pop()
    cleanup(me)


def temp_obj(name, bm):
    finish_bm(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


# ---------------------------------------------------------------- mushroom cap + gills
# normalised cap profile (r/R, z/H): apex -> rolled rim -> underside; rim lip bottom at z = 0
# dome: 5 rings of large deliberate planes; rim: rolled lip curling under; underside: few rings, hidden by gills
CAP_PROFILE = [(0, 1.0), (0.2, 0.955), (0.4, 0.845), (0.58, 0.695), (0.74, 0.53), (0.87, 0.385),
               (0.95, 0.32), (1.0, 0.255), (1.02, 0.17), (1.025, 0.085), (1.005, 0.015), (0.965, -0.015),
               (0.925, -0.015), (0.885, 0.02), (0.86, 0.1), (0.55, 0.235), (0, 0.37)]
# side caps: same shape language, fewer rings so they can afford more radial segments
SIDE_PROFILE = [(0, 1.0), (0.35, 0.92), (0.62, 0.74), (0.82, 0.52), (0.95, 0.31), (1.0, 0.2), (1.02, 0.1),
                (1.0, 0.02), (0.95, -0.01), (0.89, 0.03), (0.86, 0.1), (0, 0.37)]


def under_z(t):
    """Normalised underside height at r/R = t."""
    pts = [(0.89, 0.03), (0.86, 0.1), (0.55, 0.235), (0.0, 0.37)]
    for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
        if r1 <= t <= r0:
            return z0 + (z1 - z0) * (r0 - t) / (r0 - r1)
    return 0.035


def cap_xform(R, H, center, shear=0.0, tilt_x=0.0, tilt_y=0.0, depth=1.0):
    rot = Matrix.Rotation(math.radians(tilt_y), 3, "Y") @ Matrix.Rotation(math.radians(tilt_x), 3, "X")
    c = Vector(center)

    def xf(p):
        q = Vector((p.x, p.y * depth, p.z))
        q.x += shear * q.z / H
        return rot @ q + c
    return xf


def build_cap(name, R, H, center, nseg, wave, coll_name, jit, undulate=0.0, profile=CAP_PROFILE, **kw):
    base_xf = cap_xform(R, H, center, **kw)
    ph_u = rng.uniform(0, 2 * PI)

    def xf(p):
        """Uneven rim: lift and drop the outer band in a few broad waves (gills share it, so they stay buried)."""
        r = math.hypot(p.x, p.y)
        w = min(1.0, max(0.0, (r / R - 0.6) / 0.35))
        th = math.atan2(p.y, p.x)
        dz = undulate * R * w * w * (math.sin(3 * th + ph_u) * 0.65 + math.sin(5 * th + 2 * ph_u) * 0.35)
        return base_xf(Vector((p.x, p.y, p.z + dz)))
    bm = bmesh.new()
    rim = bm.verts.layers.int.new("rim")  # rolled lip stays soft: no facet creases there (cleared in shading)
    prof = [(t * R, z * H) for t, z in profile]
    waves = [(rng.uniform(0, 2 * PI), k) for k in (3, 5)]

    def rmod(th, z, r):
        return r * (1 + wave * sum(math.sin(k * th + ph) / k * 2 for ph, k in waves))
    rings = lathe(bm, prof, nseg, rmod, xf, phase=rng.uniform(0, 1))
    jitter(bm.verts, jit)
    for ring_v in rings[next(i for i, (t, _) in enumerate(profile) if t >= 0.94):]:
        for v in ring_v:
            v[rim] = 1
    obj = make(name, bm, coll_name, ["cap"], ROUND)
    return obj, xf


def build_gills(name, R, H, xf, nfin, r_in, d_in, d_out, coll_name, nsec=4, cover=0.72, round_bottom=True, t_out=0.9,
                bottom=None):
    """Separate radial wedge fins with gaps between them, top buried in the concave cap underside. Lower edge is
    d_in*H / d_out*H below the underside at trunk / rim, or, with bottom=(z_collar, z_tip) in local metres, a straight
    line from the trunk collar up to a tip tucked inside the rolled lip. Narrow at the trunk, wide at the rim."""
    bm = bmesh.new()
    t_in = r_in / R
    ph0 = rng.uniform(0, 2 * PI)
    for k in range(nfin):
        th = 2 * PI * k / nfin + ph0 + rng.uniform(-0.2, 0.2) * 2 * PI / nfin
        wv = rng.uniform(0.8, 1.2)  # uneven fan: fin widths vary +-20%
        er, et = Vector((math.cos(th), math.sin(th), 0)), Vector((-math.sin(th), math.cos(th), 0))
        secs = []
        for j in range(nsec):
            s = j / (nsec - 1)
            t = t_in + (t_out - t_in) * s
            r = t * R
            top = (under_z(t) + 0.05) * H
            zb = top - (d_in * (1 - s) + d_out * s) * H if bottom is None else bottom[0] + (bottom[1] - bottom[0]) * s
            hw = 2 * PI * r / nfin * cover / 2 * wv
            d = top - zb
            # U-shaped section: broad rounded blade bottom, not a sawtooth
            sec = ([(-hw, top), (-hw * 0.96, zb + 0.45 * d), (-hw * 0.62, zb + 0.08 * d), (0, zb),
                    (hw * 0.62, zb + 0.08 * d), (hw * 0.96, zb + 0.45 * d), (hw, top)] if round_bottom else
                   [(-hw, top), (-hw * 0.85, zb + 0.15 * d), (0, zb), (hw * 0.85, zb + 0.15 * d), (hw, top)])
            secs.append([bm.verts.new(xf(er * r + et * u + Vector((0, 0, z)))) for u, z in sec])
        # tip sits up in the cap underside: the fin end slants back into the lip as a wedge, not a hanging bead
        tip = bm.verts.new(xf(er * (t_out * R + 0.04 * R) + Vector((0, 0, (under_z(t_out) + 0.05) * H))))
        top_in = (under_z(t_in) + 0.05) * H
        zroot = 0.5 * (top_in + (top_in - d_in * H if bottom is None else bottom[0]))
        root_v = bm.verts.new(xf(er * (t_in * R - 0.08 * R) + Vector((0, 0, zroot))))
        skin(bm, [[root_v]] + secs + [[tip]])
    return make(name, bm, coll_name, ["gill"], SMOOTH)


# pillow edge: the pad rolls down into the cap instead of ending in a vertical wall (which read as a lid ring)
PAD_FULL = ((0.0, 1.0), (0.4, 0.95), (0.68, 0.8), (0.86, 0.56), (0.96, 0.26), (1.0, 0.0), (1.0, -1.0))
PAD_SMALL = ((0.0, 1.0), (0.6, 0.8), (1.0, 0.2), (1.0, -1.0))


def spot(name, target_obj, aim_x, aim_z, a, b, thick, coll_name, pitch=15.0, y_ref=-2.0, nseg=14, spec=PAD_FULL, yaw=0.0):
    """Raised rounded dome pad projected onto target_obj's surface, aimed from camera yaw/pitch (render convention)."""
    bpy.context.view_layer.update()
    tree = bvh_of(target_obj)
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    d = Vector((-math.sin(math.radians(yaw)) * cp, math.cos(math.radians(yaw)) * cp, -sp))
    o = Vector((aim_x, y_ref, aim_z)) - d * 30
    c, n, _, _ = tree.ray_cast(o, d)
    assert c is not None, f"{name}: ray missed"
    u = Vector((0, 0, 1)).cross(n).normalized()
    v = n.cross(u).normalized()
    bm = bmesh.new()
    rings = []
    ph = rng.uniform(0, 2 * PI)
    for s, tk in spec:
        pts = []
        for k in range(1 if s == 0 else nseg):
            phi = 2 * PI * k / nseg
            wob = 1 + 0.05 * math.sin(3 * phi + ph)
            q = c + s * wob * (a * math.cos(phi) * u + b * math.sin(phi) * v)
            h, hn, _, _ = tree.ray_cast(q + n * 2.0, -n)
            if h is None:
                h, hn = q, n
            off = thick * tk if tk > 0 else -0.08
            pts.append(bm.verts.new(h + hn * off))
        rings.append(pts)
    bottom_c = bm.verts.new(c - n * 0.1)
    skin(bm, rings + [[bottom_c]])
    return make(name, bm, coll_name, ["spot"], SMOOTH)


# ---------------------------------------------------------------- main stem (trunk)
# one continuous concave bell (r = 1.35 + 1.85 e^(-z/1.6)) up to the neck, then a trumpet flare into the cap underside
# foot meets the ground with a rounded toe, not a thin flange
STEM_PROFILE = [(0, 0.0), (3.0, 0.0), (3.06, 0.1), (2.97, 0.3), (2.74, 0.65), (2.5, 1.05), (2.25, 1.55), (2.04, 2.1),
                (1.87, 2.65), (1.72, 3.2), (1.62, 3.7), (1.62, 4.2), (1.8, 4.65), (2.1, 5.05), (2.4, 5.45), (0, 5.85)]
STEM_DEPTH = 0.93
# root buttresses all round: (angle deg, strength); front is -90, the two big ones flank the door
ROOTS = [(-134, 0.46), (-46, 0.42), (6, 0.3), (60, 0.34), (114, 0.28), (168, 0.36)]
# vertical grooves between the roots, running up into the gills: (angle deg, depth)
GROOVES = [(-112, 0.15), (-70, 0.13), (-22, 0.18), (34, 0.18), (88, 0.17), (142, 0.18), (-160, 0.18), (-5, 0.09),
           (115, 0.1), (62, 0.1), (-136, 0.1)]


def stem_rmod(th, z, r):
    def bump(lst, width):
        tot = 0.0
        for ang, s in lst:
            dth = (th - math.radians(ang + 6 * z) + PI) % (2 * PI) - PI  # slight twist up the trunk
            tot += s * math.exp(-(dth / width) ** 2)
        return tot
    fall = max(0.0, 1 - z / 2.8) ** 2.0  # buttresses run well up the trunk before dying out
    # grooves fade out at the ground (round foot) and inside the gill fan (no zigzag where the trunk meets the cap)
    groove = 1.6 * bump(GROOVES, 0.24) * min(1.0, z / 0.6, max(0.0, (5.3 - z) / 0.9))
    return r * (1 + bump(ROOTS, 0.4) * fall - groove)  # broad rounded lobes, grooves run up between them


bm = bmesh.new()
lathe(bm, STEM_PROFILE, 36, stem_rmod, xf=lambda p: Vector((p.x, p.y * STEM_DEPTH, p.z)), phase=0.05)
stem = make("mushroom_stem_01", bm, "main", ["stem", "dark"], SMOOTH)

# entrance: a shallow recess the ring frame sits in, then the deep tunnel
FRAME_W, FRAME_ZS = 1.38, 0.8  # outer half width and spring height of the round arch
ARCHES = [  # half width, spring height, arch rise, depth below the trunk surface
    (1.2, FRAME_ZS, 1.2, 0.22),
    (0.84, FRAME_ZS, 0.84, 2.1),
]
TUNNEL = len(ARCHES) - 1
stem_tree0 = bvh_of(stem)


def front0(x, z):
    h = stem_tree0.ray_cast(Vector((x, -10, z)), Vector((0, 1, 0)))[0]
    return h.y if h is not None else -2.4


def arch_outline(w, zs, rise, z0=0.04, n=12):
    pts = [(-w, z0), (w, z0)]
    pts += [(w * math.cos(PI * k / n), zs + rise * math.sin(PI * k / n)) for k in range(n + 1)]
    return pts


for k, (w, zs, rise, depth) in enumerate(ARCHES):
    bm = bmesh.new()
    outline = arch_outline(w, zs, rise)
    front = [bm.verts.new((x, -6.0, z)) for x, z in outline]
    cx, cz = 0.0, zs * 0.8
    backs = []  # step floor follows the trunk curve: concentric shrinking outlines at constant depth
    # tunnel only: the back recedes as a funnel and the floor ramps down, so the inside falls into shade
    extra = {1.0: 0.0, 0.6: 0.7, 0.25: 1.4, 0.0: 1.8} if k == TUNNEL else {1.0: 0, 0.45: 0, 0.0: 0}
    for s in ((1.0, 0.6, 0.25) if k == TUNNEL else (1.0, 0.45)):
        pts = [(cx + (x - cx) * s, cz + (z - cz) * s) for x, z in outline]
        zf = (lambda z: -0.9 if z < 0.1 else z) if k == TUNNEL and s == 1.0 else (lambda z: z)
        backs.append([bm.verts.new((x, front0(x, z) + depth + extra[s], zf(z))) for x, z in pts])
    skin(bm, [[bm.verts.new((cx, -6.0, cz))], front] + backs + [[bm.verts.new((cx, front0(cx, cz) + depth + extra[0.0], cz))]])
    cut = temp_obj(f"cut_{k}", bm)
    boolean_diff(stem, cut)
    bpy.data.objects.remove(cut)

w_in, zs_in, rise_in, y_in = ARCHES[TUNNEL]
for p in stem.data.polygons:
    c = p.center
    inside = abs(c.x) < w_in + 0.02 and c.z < zs_in + rise_in * math.sqrt(max(0, 1 - (c.x / (w_in + 0.02)) ** 2)) + 0.02
    if inside and c.y > front0(c.x, max(c.z, 0.05)) + ARCHES[TUNNEL - 1][3] - 0.01:
        p.material_index = 1

stem_tree = bvh_of(stem)


def stem_front_y(x, z, fallback=-2.5):
    h = stem_tree.ray_cast(Vector((x, -10, z)), Vector((0, 1, 0)))[0]
    return h.y if h is not None else fallback


# door frame: one swept band of two rounded concentric rings, outer edge sunk into the trunk (carved look),
# covering the recess edge and rolling into the tunnel. Section: (offset along the arch normal, depth below surface)
# three rounded rings stepping inward: outer ring barely proud, each next one set deeper toward the tunnel
RING = [(0.14, 0.14), (0.07, 0.0), (0.0, -0.08), (-0.07, -0.06), (-0.12, 0.04), (-0.15, 0.12), (-0.2, 0.06),
        (-0.26, 0.05), (-0.31, 0.14), (-0.34, 0.26), (-0.39, 0.2), (-0.45, 0.2), (-0.5, 0.3), (-0.53, 0.45),
        (-0.53, 0.8), (0.14, 0.8)]
path = [(FRAME_W, -0.08, 1.0, 0.0), (FRAME_W, FRAME_ZS * 0.5, 1.0, 0.0)]
path += [(FRAME_W * math.cos(PI * k / 12), FRAME_ZS + FRAME_W * math.sin(PI * k / 12), math.cos(PI * k / 12), math.sin(PI * k / 12))
         for k in range(13)]
path += [(-FRAME_W, FRAME_ZS * 0.5, -1.0, 0.0), (-FRAME_W, -0.08, -1.0, 0.0)]
bm = bmesh.new()
secs = []
for px, pz, nx, nz in path:
    sec = []
    for o, d in RING:
        x, z = px + o * nx, pz + o * nz
        # legs stay vertical below 0.7 m and sink into the flared foot instead of running out along it as a ramp
        sec.append(bm.verts.new((x, front0(x, max(z, 0.7)) + d, z)))
    secs.append(sec)
ends = [sum((v.co for v in s), Vector()) / len(s) - Vector((0, 0, 0.06)) for s in (secs[0], secs[-1])]
skin(bm, [[bm.verts.new(ends[0])]] + secs + [[bm.verts.new(ends[1])]])
frame_obj = temp_obj("frame_tmp", bm)
boolean_union(stem, frame_obj)  # the rolled ring lip becomes part of the trunk surface: carved, not bolted on
bpy.data.objects.remove(frame_obj)



# ---------------------------------------------------------------- main cap
CAP_R, CAP_H = 4.98, 3.3
cap, cap_xf = build_cap("mushroom_cap_01", CAP_R, CAP_H, (0.08, 0.05, 4.62), 20, 0.03, "main", 0.04,
                        undulate=0.035, shear=0.2, tilt_y=-6.0, tilt_x=-16.0, depth=0.9)  # front rim lifts: the gill fan shows
# broad wedge fins fanning from a collar at the trunk neck out to the rolled lip, their lower edges forming a
# downward cone so they show below the rim from a raised game camera
build_gills("mushroom_gills_01", CAP_R, CAP_H, cap_xf, 24, 1.3, 0, 0, "main", nsec=4, cover=0.55, round_bottom=False, bottom=(-0.35, -0.45))
spot("mushroom_spot_01", cap, 1.0, 7.15, 1.62, 1.12, 0.26, "main", nseg=16)
spot("mushroom_spot_02", cap, -2.55, 6.15, 0.8, 0.62, 0.15, "main", nseg=12)
# spots wrapping round the back and sides so those views read as the same cap
spot("mushroom_spot_03", cap, -1.6, 6.9, 0.85, 0.7, 0.14, "main", y_ref=2.0, yaw=180, nseg=10, spec=PAD_SMALL)
spot("mushroom_spot_04", cap, 3.0, 6.2, 0.6, 0.5, 0.08, "main", y_ref=1.6, yaw=130, nseg=10, spec=PAD_SMALL)
spot("mushroom_spot_05", cap, -3.5, 5.9, 0.55, 0.45, 0.11, "main", y_ref=1.2, yaw=-120, nseg=10, spec=PAD_SMALL)

# ---------------------------------------------------------------- side mushrooms
SIDES = [  # name idx, stem path, stem radii, cap R, cap H, cap centre (rim lip bottom), tilt_y, spot aim
    (1, (Vector((1.5, -0.6, 1.8)), Vector((2.8, -0.8, 2.25)), Vector((3.1, -0.75, 3.85))), (1.0, 0.5, 0.42, 0.4),
     1.6, 1.75, (3.12, -0.75, 2.98), 1.5, (3.75, 4.25), (0.5, 0.33, 0.09)),
    (2, (Vector((-1.45, -0.6, 1.75)), Vector((-2.6, -0.75, 2.1)), Vector((-2.86, -0.7, 3.35))), (0.8, 0.38, 0.32, 0.3),
     1.08, 1.25, (-2.88, -0.7, 2.72), -3.0, (-3.15, 3.8), (0.33, 0.22, 0.07)),
]
for idx, path, radii, R, H, center, tilt, aim, (sa, sb, st) in SIDES:
    pts = bezier(*path, 9)
    # flared base buried in the trunk, tapering fast into an even stalk: reads as a branch, not a pipe
    rr = [radii[-1] + (radii[0] - radii[-1]) * (1 - i / 8) ** 1.4 for i in range(9)]
    bm = bmesh.new()
    tube(bm, pts, rr, 10)
    make(f"mushroom_sidestem_{idx:02d}", bm, "side", ["stem"], SMOOTH)
    scap, sxf = build_cap(f"mushroom_sidecap_{idx:02d}", R, H, center, 20, 0.015, "side", 0.015,
                          profile=SIDE_PROFILE, shear=0.0, tilt_y=tilt, depth=0.95)
    build_gills(f"mushroom_sidegills_{idx:02d}", R, H, sxf, 10, radii[-1], 0, 0, "side", nsec=3, cover=0.55,
                round_bottom=False, bottom=(-0.3 * H, -0.12 * H))
    spot(f"mushroom_sidespot_{idx:02d}", scap, aim[0], aim[1], sa, sb, st, "side", nseg=8)

# ---------------------------------------------------------------- sign
y_sign = stem_front_y(0, 2.6)  # trunk front at the sign
yb = y_sign - 0.06  # board front plane base


def wrap_to_trunk(bm, rc):
    """Bend a flat sign around the trunk (cylinder of radius rc, trunk depth squash) so it seats on the curve."""
    for v in bm.verts:
        v.co.y += STEM_DEPTH * (rc - math.sqrt(max(rc * rc - v.co.x * v.co.x, 0.0)))


bm = bmesh.new()  # lower board: dark plank + beam frame + posts
box(bm, (-1.02, yb - 0.10, 2.22), (1.02, yb + 0.25, 2.84))
box(bm, (-1.16, yb - 0.20, 2.80), (1.16, yb + 0.45, 2.97))
box(bm, (-1.16, yb - 0.20, 2.08), (1.16, yb + 0.45, 2.25))
for sx in (-1, 1):
    box(bm, (sx * 1.02 - 0.08, yb - 0.17, 2.08), (sx * 1.02 + 0.08, yb + 0.35, 2.97))
nb = len(bm.faces)
for sx in (-1, 1):
    for z in (2.165, 2.885):
        box(bm, (sx * 1.04 - 0.09, yb - 0.24, z - 0.085), (sx * 1.04 + 0.09, yb - 0.19, z + 0.085))
bm.faces.ensure_lookup_table()
for i, f in enumerate(bm.faces):
    f.material_index = 2 if i >= nb else (0 if f.calc_center_median().y < yb - 0.095 and abs(f.calc_center_median().x) < 0.94
                                          and 2.25 < f.calc_center_median().z < 2.8 else 1)
wrap_to_trunk(bm, 2.2)
make("mushroom_signboard_01", bm, "sign", ["wood_dark", "wood", "metal"], HARD)

y_up = yb - 0.05  # upper board sits forward of the lower plank, its back slab runs into the trunk
bm = bmesh.new()  # upper board: arched dark plank on a lighter frame, posts down to the lower board
arc = [(-0.93, 2.97), (0.93, 2.97)] + [(0.93 * math.cos(PI * k / 8), 3.3 + 0.2 * math.sin(PI * k / 8)) for k in range(9)]
frame = [(-1.04, 2.95), (1.04, 2.95)] + [(1.04 * math.cos(PI * k / 8), 3.3 + 0.28 * math.sin(PI * k / 8)) for k in range(9)]
extrude_outline(bm, frame, y_up - 0.12, y_up + 0.3)
for sx in (-1, 1):  # posts tie the upper board into the lower board's beam
    box(bm, (sx * 0.98 - 0.07, y_up - 0.16, 2.9), (sx * 0.98 + 0.07, y_up + 0.3, 3.45))
nb = len(bm.faces)
extrude_outline(bm, arc, y_up - 0.19, y_up - 0.08)
bm.faces.ensure_lookup_table()
for i, f in enumerate(bm.faces):
    f.material_index = 0 if i >= nb else 1
wrap_to_trunk(bm, 2.0)
make("mushroom_signboard_02", bm, "sign", ["wood_dark", "wood"], HARD)

bm = bmesh.new()  # sign icons: mushroom glyph, hourglass, dashes (raised strips)
gy = y_up - 0.19
glyph_cap = [(0.0 + 0.24 * math.cos(PI * k / 8), 3.3 + 0.15 * math.sin(PI * k / 8)) for k in range(9)]
extrude_outline(bm, glyph_cap, gy - 0.05, gy + 0.02)
extrude_outline(bm, [(-0.06, 3.06), (0.07, 3.06), (0.055, 3.31), (-0.05, 3.31)], gy - 0.04, gy + 0.02)
hy = yb - 0.10
extrude_outline(bm, [(-0.82, 2.70), (-0.6, 2.70), (-0.69, 2.53), (-0.6, 2.36), (-0.82, 2.36), (-0.73, 2.53)], hy - 0.05, hy + 0.02)
for k in range(4):
    x0 = -0.48 + k * 0.33
    box(bm, (x0, hy - 0.04, 2.505), (x0 + 0.22, hy + 0.02, 2.555))
for v in bm.verts:  # icons follow their board's bend
    rc = 2.0 if v.co.z > 2.97 else 2.2
    v.co.y += STEM_DEPTH * (rc - math.sqrt(max(rc * rc - v.co.x * v.co.x, 0.0)))
make("mushroom_signicons_01", bm, "sign", ["glow"], HARD)

# ---------------------------------------------------------------- lanterns
for idx, lx in ((1, -0.58), (2, 0.6)):  # glass hangs in front of the dark tunnel mouth so it reads against it
    ly = yb - 0.64  # hung forward of the door rings on a bracket, clear of the frame
    bm = bmesh.new()
    box(bm, (lx - 0.035, ly - 0.035, 2.1), (lx + 0.035, yb + STEM_DEPTH * (2.2 - math.sqrt(2.2 ** 2 - lx * lx)), 2.17))  # bracket
    box(bm, (lx - 0.025, ly - 0.025, 1.72), (lx + 0.025, ly + 0.025, 2.12))  # chain rod
    move = (lambda p, lx=lx, ly=ly: p + Vector((lx, ly, 0)))
    lathe(bm, [(0, 1.8), (0.1, 1.76), (0.33, 1.61), (0.3, 1.57), (0, 1.57)], 6, phase=PI / 6, xf=move)  # hex roof
    n_glass = len(bm.faces)
    lathe(bm, [(0, 1.59), (0.21, 1.59), (0.21, 1.06), (0, 1.06)], 6, phase=PI / 6, xf=move)  # glass body
    n_glass_end = len(bm.faces)
    for k in range(6):  # cage bars on the hex corners
        a = PI / 6 + k * PI / 3
        bx, by = lx + 0.22 * math.cos(a), ly + 0.22 * math.sin(a)
        box(bm, (bx - 0.027, by - 0.027, 1.04), (bx + 0.027, by + 0.027, 1.6))
    lathe(bm, [(0, 1.07), (0.27, 1.07), (0.23, 0.96), (0, 0.96)], 6, phase=PI / 6, xf=move)  # base
    bm.faces.ensure_lookup_table()
    for i, f in enumerate(bm.faces):
        f.material_index = 1 if n_glass <= i < n_glass_end else 0
    make(f"mushroom_lantern_{idx:02d}", bm, "lanterns", ["metal", "glow"], HARD, pivot="top")

# ---------------------------------------------------------------- ground decor
def toadstool(idx, x, y, h, R):
    bm = bmesh.new()
    lathe(bm, [(0, 0), (R * 0.42, 0.0), (R * 0.36, h * 0.25), (R * 0.3, h * 0.6), (R * 0.32, h * 0.78), (0, h * 0.8)], 8,
          xf=lambda p: p + Vector((x, y, 0)))
    nb, nv = len(bm.faces), len(bm.verts)
    prof = [(t * R, h * 0.62 + z * h * 0.5) for t, z in TOAD_PROFILE]
    lathe(bm, prof, 10, xf=lambda p: p + Vector((x, y, 0)), phase=0.3)
    bm.verts.ensure_lookup_table()
    jitter(bm.verts[nv:], 0.008)
    bm.faces.ensure_lookup_table()
    for i, f in enumerate(bm.faces):
        f.material_index = 1 if i >= nb else 0
    return make(f"mushroom_toadstool_{idx:02d}", bm, "decor", ["stem", "cap"], ROUND)


TOAD_PROFILE = [(0, 1.0), (0.5, 0.86), (0.82, 0.55), (1.0, 0.12), (0.96, 0.0), (0.8, 0.06), (0.4, 0.22), (0, 0.26)]
TOADS = [(1, -2.15, -2.45, 0.86, 0.38), (2, -2.72, -2.05, 0.53, 0.23), (3, 2.22, -2.35, 0.68, 0.28)]
for idx, x, y, h, R in TOADS:
    t = toadstool(idx, x, y, h, R)
    spot(f"mushroom_toadspot_{idx:02d}", t, x - R * 0.15, h * 0.62 + h * 0.5 * 0.85, R * 0.35, R * 0.25, 0.025, "decor",
         pitch=35, y_ref=y, nseg=8, spec=PAD_SMALL)


def rock(idx, center, size, n=26):
    pts = []
    for _ in range(n):
        th, ph = rng.uniform(0, 2 * PI), math.acos(rng.uniform(-1, 1))
        pts.append(Vector((center[0] + size[0] * math.sin(ph) * math.cos(th) * rng.uniform(0.85, 1.05),
                           center[1] + size[1] * math.sin(ph) * math.sin(th) * rng.uniform(0.85, 1.05),
                           max(-0.05, size[2] * math.cos(ph) * rng.uniform(0.85, 1.05)))))
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    bmesh.ops.convex_hull(bm, input=vs)
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    return make(f"mushroom_rock_{idx:02d}", bm, "decor", ["rock"], ROUND)


ROCKS = [(1, (-3.25, -1.05), (0.45, 0.4, 0.62)), (2, (-1.6, -2.65), (0.32, 0.28, 0.42)),
         (3, (1.62, -2.62), (0.42, 0.33, 0.5))]
for idx, c, s in ROCKS:
    rock(idx, c, s, 26 if s[0] > 0.2 else 12)


def leaf(bm, base, direction, length, width, thick):
    """Broad rounded leaf card: cupped, drooping tip."""
    d = direction.normalized()
    side = d.cross(Vector((0, 0, 1)))
    side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
    up = side.cross(d).normalized()
    if up.z < 0:
        up = -up

    def P(u, v, h):
        return base + d * (u * length) + side * (v * width) + up * (h + 0.35 * abs(v) * width - 0.28 * u * u * length)
    # single-sided card (open boundary by design): rounded outline fanned from a raised mid-rib vertex, 8 tris
    outline = [(0, 0)] + [(u, w / 2) for u, w in ((0.25, 0.8), (0.55, 1.0), (0.82, 0.78))] + [(1, 0)] + \
              [(u, -w / 2) for u, w in ((0.82, 0.78), (0.55, 1.0), (0.25, 0.8))]
    ring_v = [bm.verts.new(P(u, v, 0)) for u, v in outline]
    skin(bm, [[bm.verts.new(P(0.5, 0, thick))], ring_v])


def bush(idx, center, out_dir, n, size, elev):
    """Leaf clump: a low rounded core with leaves radiating from it, biased outward from the trunk."""
    bm = bmesh.new()
    c = Vector(center)
    od = Vector(out_dir).normalized()
    core = []
    for _ in range(11):
        th, ph = rng.uniform(0, 2 * PI), math.acos(rng.uniform(-0.2, 1))
        core.append(bm.verts.new(c + Vector((math.sin(ph) * math.cos(th) * size * 0.55, math.sin(ph) * math.sin(th) * size * 0.55,
                                              max(0.0, math.cos(ph)) * size * 0.5))))
    bmesh.ops.convex_hull(bm, input=core)
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    for k in range(n):
        a = 2 * PI * k / n + rng.uniform(-0.25, 0.25)
        horiz = (Vector((math.cos(a), math.sin(a), 0)) + od * 0.8).normalized()
        e = math.radians(rng.uniform(*elev))
        d = horiz * math.cos(e) + Vector((0, 0, math.sin(e)))
        base = c + Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), rng.uniform(0, 0.1))) * size
        leaf(bm, base, d, size * rng.uniform(0.85, 1.15), size * 0.8, size * 0.07)
    return make(f"mushroom_bush_{idx:02d}", bm, "decor", ["leaf"], SMOOTH)


BUSHES = [  # centre, outward bias, leaves, leaf length, elevation range (deg)
    (1, (-3.3, -0.45, 0.0), (-1, -0.2, 0), 5, 1.45, (50, 78)),
    (2, (3.25, -0.45, 0.0), (1, -0.25, 0), 5, 1.45, (50, 78)),
    (3, (-3.05, -1.95, 0.0), (-0.6, -1, 0), 5, 0.62, (25, 60)),
    (4, (3.2, -1.75, 0.0), (0.7, -1, 0), 5, 0.75, (25, 60)),
]
for idx, c, d, n, s, el in BUSHES:
    bush(idx, c, d, n, s, el)

# ---------------------------------------------------------------- shading, pivots, UVs
for obj in OBJS:
    me = obj.data
    me.shade_smooth()
    style = obj["style"]
    if style == ROUND:
        # caps: 12 deg so the radial planes break into the concept's broad facets
        me.set_sharp_from_angle(angle=math.radians(12 if "cap" in obj.name else 20))
        if "rim" in me.attributes:
            rim = [d.value for d in me.attributes["rim"].data]
            for e in me.edges:
                if rim[e.vertices[0]] and rim[e.vertices[1]]:
                    e.use_edge_sharp = False
            me.attributes.remove(me.attributes["rim"])
    elif style == HARD:
        me.set_sharp_from_angle(angle=math.radians(35))
    elif obj.name.startswith("mushroom_stem"):
        me.set_sharp_from_angle(angle=math.radians(60))  # only the boolean tunnel edges; the trunk stays smooth
    set_pivot(obj, obj["pivot"])
    del obj["style"], obj["pivot"]

bpy.context.view_layer.update()
for obj in OBJS:
    bpy.context.view_layer.objects.active = obj
    for o in OBJS:
        o.select_set(o is obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mushroom.blend"))
print("BUILD OK", len(OBJS), "objects")
