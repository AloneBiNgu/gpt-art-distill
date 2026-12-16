"""Build the mushroom-house landmark from an empty scene.
blender -b --factory-startup --python build_mushroom.py -- <out.blend>
"""
import math
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = sys.argv[sys.argv.index("--") + 1]
A = "mushroom"
TAU = math.tau

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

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
    "cap": mat("cap_red", (0.62, 0.08, 0.05)),
    "cream": mat("cream", (0.90, 0.80, 0.60)),
    "wood": mat("trunk_wood", (0.85, 0.66, 0.40)),
    "dark": mat("tunnel_dark", (0.06, 0.03, 0.02)),
    "plank": mat("wood_dark", (0.17, 0.09, 0.05)),
    "frame": mat("wood_light", (0.38, 0.20, 0.09)),
    "metal": mat("metal", (0.10, 0.09, 0.08)),
    "glow": mat("glow", (1.0, 0.62, 0.18), emit=4.0),
    "gold": mat("icon_gold", (0.95, 0.70, 0.15)),
    "rock": mat("rock", (0.60, 0.58, 0.52)),
    "leaf": mat("leaf", (0.36, 0.50, 0.15)),
}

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


def make(name, bm, mats, group, pivot, style):
    """bm in world coords; mats: list of materials (face.material_index refers to it)."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    me = bpy.data.meshes.new(f"{A}_{name}")
    bm.transform(Matrix.Translation(-Vector(pivot)))
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(f"{A}_{name}", me)
    ob.location = pivot
    coll(group).objects.link(ob)
    ob.parent = root
    me.shade_smooth()
    if style == "hard":
        me.set_sharp_from_angle(angle=math.radians(35))
    elif style == "lowpoly":
        me.set_sharp_from_angle(angle=math.radians(20))
    return ob


def lerp_profile(prof, r):
    """prof: [(r, z)] with r monotonically increasing -> z at r."""
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        if r0 <= r <= r1:
            t = (r - r0) / (r1 - r0) if r1 > r0 else 0
            return z0 + t * (z1 - z0)
    return prof[-1][1] if r > prof[-1][0] else prof[0][1]


def revolve(bm, prof, n, warp, mat_of_seg=None):
    """prof: [(r, z)] top->bottom; r==0 at ends makes poles. warp(theta, r, z, i) -> Vector.
    Returns rings (list of vert lists)."""
    rings = []
    for i, (r, z) in enumerate(prof):
        if r == 0:
            rings.append([bm.verts.new(warp(0.0, 0.0, z, i))])
        else:
            rings.append([bm.verts.new(warp(TAU * k / n, r, z, i)) for k in range(n)])
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        mi = mat_of_seg(i) if mat_of_seg else 0
        if len(a) == 1:
            fs = [bm.faces.new((a[0], b[(k + 1) % n], b[k])) for k in range(n)]
        elif len(b) == 1:
            fs = [bm.faces.new((a[k], a[(k + 1) % n], b[0])) for k in range(n)]
        else:
            fs = [bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])) for k in range(n)]
        for f in fs:
            f.material_index = mi
    return rings


def loft(bm, rings, cap_start=True, cap_end=True, mi=0):
    """rings: list of lists of Vectors (same count); closed with triangle fans at ends."""
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for a, b in zip(vr, vr[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])).material_index = mi
    for ring, flip, on in ((vr[0], True, cap_start), (vr[-1], False, cap_end)):
        if not on:
            continue
        if n <= 6:  # small caps: one face, triangulated (n-2 tris) in make()
            bm.faces.new(ring[::-1] if flip else ring).material_index = mi
            continue
        c = bm.verts.new(sum((v.co for v in ring), Vector()) / n)
        for k in range(n):
            vs = (ring[k], ring[(k + 1) % n], c)
            bm.faces.new(vs[::-1] if flip else vs).material_index = mi
    return vr


def frame_from(p, d):
    """Orthonormal frame with d as forward axis."""
    d = d.normalized()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    x = up.cross(d).normalized()
    return x, d.cross(x).normalized(), d


# ---------------------------------------------------------------- main cap
CAP_PIV = Vector((0.0, 0.1, 6.27))
CAP_R = 6.4
# loops only where the curvature turns: the measured (near-conical, ~30 deg) dome, then one thick lip rolled under
# the gills
cap_top = [(0, 4.53), (1.4, 4.41), (2.6, 3.75), (3.6, 3.1), (4.5, 2.5), (5.3, 1.94), (5.9, 1.5), (6.35, 1.12),
           (6.6, 0.7), (6.63, 0.32), (6.45, 0.04), (6.12, -0.06), (5.7, -0.02)]
# underside: a shallow bowl over the gills
cap_under = [(5.25, 0.04), (4.3, -0.05), (3.2, -0.15), (2.2, -0.25), (1.4, -0.3), (0, -0.35)]
UNDER = sorted(cap_under)  # r ascending for lookup


def cap_plan(t):
    return 1 + 0.035 * math.sin(t + 0.7) + 0.022 * math.sin(2 * t + 1.9) + 0.014 * math.sin(3 * t + 0.4)


rng = random.Random(7)
DROOP = 0.8  # left brim droops, right brim lifts (concept: left rim 0.9-1.3 m lower)
WAVE = 0.28  # low-frequency undulation of the brim
PEAK_SHIFT = 1.2  # dome peak right of centre


def cap_warp_factory(R, plan, yscale, droop, peak, rng, jit, droop_dir=(1.0, 0.0), wave=0.0, tjit=0.0):
    def warp(t, r, z, i):
        if r == 0:
            x = y = 0.0
        else:
            jr = 1 + rng.uniform(-jit, jit)
            t += rng.uniform(-tjit, tjit)  # irregular facets instead of meridian strips
            x = r * plan(t) * math.cos(t) * jr
            y = r * plan(t) * math.sin(t) * yscale * jr
        u = r / R
        x += peak * max(0.0, 1 - u) ** 1.2
        z += droop * (x * droop_dir[0] + y * droop_dir[1]) / R * u ** 1.3
        z += wave * math.sin(3 * t) * min(u, 1.0) ** 2  # broad brim undulation, level at left/right
        z += rng.uniform(-jit, jit) * 1.6 * (1 if r else 0)
        return Vector((x, y, z))
    return warp


bm = bmesh.new()
prof = cap_top + cap_under
# round low-poly: 20 segments with jittered verts so medium planes vary in size, as painted
revolve(bm, prof, 20, cap_warp_factory(CAP_R, cap_plan, 0.94, DROOP, PEAK_SHIFT, rng, 0.014, (0.94, -0.34), WAVE,
                                       0.12 * TAU / 20),
        mat_of_seg=lambda i: 0 if i < len(cap_top) - 1 else 1)
bm.transform(Matrix.Translation(CAP_PIV))
cap_bvh = BVHTree.FromBMesh(bm)
cap_ob = make("cap_01", bm, [M["cap"], M["cream"]], "cap", CAP_PIV, "lowpoly")


def soften_rim(ob, r_min):
    """Rolled lip: no sharp edges where both verts lie beyond r_min from the object's vertical axis."""
    me = ob.data
    sharp = me.attributes.get("sharp_edge")
    if sharp is None:
        return
    for e in me.edges:
        if all(Vector(me.vertices[v].co.xy).length > r_min for v in e.vertices):
            sharp.data[e.index].value = False


soften_rim(cap_ob, 5.2)  # shoulder ledge and lip roll shade as one rounded rim


def gill_skirt(bm, warp, r_in, r_out, under, bottom, depth, ribs, spr, S):
    """One closed, fluted gill mass under a cap: rounded radial ribs fused at the stem and running out to the lip.
    bottom(r) = rib-crest z, depth(r) = groove height above the crest (cap-local); the top sits inside the cap.
    Cross-section rings: top_in, bottom stations r_in..r_out, top_out, closed back to top_in."""
    M = ribs * spr
    ts = [TAU * j / M for j in range(M)]
    rings = [[warp(t, r_in, lerp_profile(under, r_in) + 0.2) for t in ts]]
    for i in range(S + 1):
        r = r_in + (r_out - r_in) * i / S
        zu = lerp_profile(under, r)
        ring = []
        for j, t in enumerate(ts):
            f = ((1 + math.cos(TAU * j / spr)) / 2) ** 0.5  # rounded rib crest, narrow groove
            ring.append(warp(t, r, min(bottom(r) + depth(r) * (1 - f), zu - 0.04)))
        rings.append(ring)
    rings.append([warp(t, r_out, lerp_profile(under, r_out) + 0.2) for t in ts])
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    for a, b in zip(vr, vr[1:] + vr[:1]):
        for k in range(M):
            bm.faces.new((a[k], a[(k + 1) % M], b[(k + 1) % M], b[k]))


def world_cap_warp(R, plan, yscale, droop, peak, piv, droop_dir, wave=0.0, rot=Matrix()):
    w0 = cap_warp_factory(R, plan, yscale, droop, peak, random.Random(0), 0.0, droop_dir, wave)

    def warp(t, r, z):
        return piv + rot @ w0(t, r, z, 0)
    return warp


bm = bmesh.new()
# rib crests run in a straight line from the trunk neck (z 5.0, concept junction 5.4-5.9) to just inside the
# lip; grooves are shallow at the neck (ribs fuse into the stem) and deepest mid-way
gill_skirt(bm, world_cap_warp(CAP_R, cap_plan, 0.94, DROOP, PEAK_SHIFT, CAP_PIV, (0.94, -0.34), WAVE),
           1.7, 5.4, UNDER,
           # crest hangs lowest mid-way and curls up to tuck under the lip, so each fin ends in a soft round lobe
           lambda r: lerp_profile([(1.7, -1.3), (2.625, -1.3), (3.55, -1.25), (4.475, -1.1), (5.4, -0.62)], r),
           lambda r: lerp_profile([(1.7, 0.1), (2.6, 0.8), (3.55, 1.1), (4.475, 1.0), (5.4, 0.5)], r),
           20, 5, 4)  # 5 verts per fin: round crest, flat-bottomed gap; blunt outer ends hang ~0.55 m below the lip
make("gills_01", bm, [M["cream"]], "cap", CAP_PIV + Vector((0, 0, 0.5)), "hard")  # crisp grooves, round crests

# ---------------------------------------------------------------- spots (raised pads that follow the surface)
SPOT_N = 16  # the two front spots; the rest use fewer


def spot(name, bvh, centre, az, el, rad, thick, aspect=1.0, group="cap", spin=0.0):
    d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)),
                -math.cos(math.radians(az)) * math.cos(math.radians(el)),
                math.sin(math.radians(el))))
    hit, nrm, _, _ = bvh.ray_cast(centre + d * 30, -d)
    assert hit is not None, name
    if nrm.dot(hit - centre) < 0:
        nrm = -nrm
    nrm = (nrm + (hit - centre).normalized()).normalized()
    ax, ay, _ = frame_from(hit, nrm)
    rings_def = [(1.0, -0.10), (0.85, 0.4), (0.55, 0.85), (0.2, 1.0)]  # soft pillow, wide falloff into the cap
    bm = bmesh.new()
    rings = []
    for rf, lift in rings_def:
        ring = []
        for k in range(SPOT_N):
            a = TAU * k / SPOT_N + spin
            p = hit + (ax * math.cos(a) * rad + ay * math.sin(a) * rad * aspect) * rf
            h2, _, _, _ = bvh.ray_cast(p + nrm * 3, -nrm)
            q = h2 if h2 is not None else p
            ring.append(q + nrm * (lift * thick if lift > 0 else lift))
        rings.append(ring)
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    for a, b in zip(vr, vr[1:]):
        for k in range(SPOT_N):
            bm.faces.new((a[k], a[(k + 1) % SPOT_N], b[(k + 1) % SPOT_N], b[k]))
    top = bm.verts.new(hit + nrm * thick)
    bot = bm.verts.new(hit - nrm * 0.12)
    for k in range(SPOT_N):
        bm.faces.new((vr[-1][k], vr[-1][(k + 1) % SPOT_N], top))
        bm.faces.new((vr[0][(k + 1) % SPOT_N], vr[0][k], bot))
    return make(name, bm, [M["cream"]], group, hit, "smooth")


CAP_C = CAP_PIV + Vector((0.4, 0, 1.4))
spot("spot_01", cap_bvh, CAP_C, 14, 38, 1.75, 0.42, 0.88, spin=0.2)    # big front-top spot
spot("spot_02", cap_bvh, CAP_C, -52, 20, 0.92, 0.3, 0.92, spin=0.5)    # left spot
SPOT_N = 12
# the concept's visible (front) side carries only the two spots above; the rest sit on the back half
spot("spot_03", cap_bvh, CAP_C, 105, 26, 1.05, 0.22, 0.85)             # back right, on the outline: keep it low
spot("spot_04", cap_bvh, CAP_C, -125, 42, 1.5, 0.36, 0.9, spin=0.9)    # back left, the large one
spot("spot_05", cap_bvh, CAP_C, 172, 14, 0.9, 0.28)                    # back, low
SPOT_N = 10

# ---------------------------------------------------------------- trunk
# concept widths: 3.35 m at z 5.4, 9.3 m at the ground. S-curve: narrow neck the gill ribs fuse into,
# concave flare at 3-4 m, broad convex base whose root lobes tuck under at the ground (no hem)
# the collar (r 2.05 at z 5.2) runs flush under the gill rib crests
TR_PROF = [(0, 5.9), (1.9, 5.9), (2.05, 5.2), (1.72, 4.85), (1.82, 4.4), (2.15, 3.9), (2.6, 3.45), (3.05, 3.0),
           (3.45, 2.4), (3.72, 1.7), (3.98, 1.0), (4.25, 0.5), (4.32, 0.15), (4.32, 0.0), (0, 0.0)]  # lobes sit flat
FLUTE_K, FLUTE_0 = 6, math.radians(240)  # 6 rounded root lobes; the two at 240/300 deg frame the door
# depth (y) / width (x) ratio by height: the front stays steeper where the sign boards sit (z 2.9-4.8)
DEPTH = [(0.0, 0.88), (1.0, 0.88), (1.7, 0.86), (2.4, 0.82), (3.0, 0.79), (3.45, 0.86), (3.9, 0.97), (4.3, 1.0),
         (4.6, 0.92), (5.6, 0.9)]


def trunk_warp(t, r, z, i):
    tilt_x = -0.05 - 0.17 * (z / 7.0)  # trunk top sits a bit left (concept centre x 0.49)
    if r == 0:
        return Vector((tilt_x, 0.0, z))
    A = 0.065 * math.exp(-z / 0.9) + 0.012  # broad soft root lobes, round toes (no star points)
    vary = 1 + 0.3 * math.sin(3 * t + 1.0)  # uneven lobe sizes
    lobe = 0.5 * math.cos(FLUTE_K * (t - FLUTE_0))  # round lobes, soft valleys (no crease)
    # a narrow groove (3 verts wide) in every lobe valley, running from under the gills down into the root lobes
    groove = 0.07 * ((1 - math.cos(FLUTE_K * (t - FLUTE_0))) / 2) ** 4 * min(1.0, (4.85 - z) / 0.6) if z < 4.85 else 0.0
    rr = r * (1 + 2 * A * vary * lobe - groove)
    return Vector((tilt_x + rr * math.cos(t), rr * math.sin(t) * lerp_profile(DEPTH, z), z))


bm = bmesh.new()
revolve(bm, TR_PROF, 42, trunk_warp)  # 7 segments per root lobe
trunk = make("trunk_01", bm, [M["wood"], M["dark"]], "trunk", (-0.05, 0, 0), "smooth")

# tunnel cutter: arch loft with a flared outer reveal and a deep dark bore
TUN_X = -0.18


FRONT = sorted((z, r) for r, z in TR_PROF[4:-1])  # (z, r) of the lower trunk, z ascending


def front_y(z):
    """Approximate trunk front surface y at height z (radius * depth ratio)."""
    return -lerp_profile(DEPTH, z) * lerp_profile(FRONT, z)


def arch(w, h, off, z0=0.12, n=13):
    """Arch ring whose points sit `off` behind the sloped trunk front (negative = in front)."""
    r = w / 2
    zc = h - r
    xz = [(TUN_X + r, z0)] + [(TUN_X + r * math.cos(math.pi * k / n), zc + r * math.sin(math.pi * k / n))
                              for k in range(n + 1)] + [(TUN_X - r, z0)]
    return [Vector((x, front_y(z) + off, z)) for x, z in xz]


bm = bmesh.new()
# soft chamfer, then three concentric rings stepping back, then the deep bore
loft(bm, [arch(4.4, 3.2, -2.0), arch(3.9, 2.95, -0.12), arch(3.6, 2.78, 0.08), arch(3.3, 2.62, 0.3),
          arch(3.0, 2.46, 0.36), arch(2.7, 2.32, 0.56), arch(2.4, 2.17, 0.62), arch(2.15, 2.05, 0.82),
          arch(2.0, 1.95, 1.8),
          [p + Vector((1.3, 0, 0)) for p in arch(1.6, 1.6, 3.6)]])  # bore bends right so no lit back wall faces the door
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
cut_bvh = BVHTree.FromBMesh(bm)
cme = bpy.data.meshes.new("cutter")
bm.to_mesh(cme)
bm.free()
cutter = bpy.data.objects.new("cutter", cme)
sc.collection.objects.link(cutter)
bpy.context.view_layer.update()


def boolean(ob, cut, op="DIFFERENCE"):
    nv = len(ob.data.vertices)
    mod = ob.modifiers.new("bool", "BOOLEAN")
    mod.operation = op
    mod.solver = "MANIFOLD"
    mod.object = cut
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(mod)
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)
    new.name = ob.name
    assert len(new.vertices) != nv, f"boolean on {ob.name} did nothing"
    bm = bmesh.new()
    bm.from_mesh(new)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(new)
    bm.free()


boolean(trunk, cutter)
bpy.data.objects.remove(cutter)
# deep bore faces -> dark material
mw = trunk.matrix_world
for p in trunk.data.polygons:
    c = mw @ p.center
    if c.y > front_y(c.z) + 0.6 and cut_bvh.find_nearest(c)[3] < 1e-3:  # deep bore faces only
        p.material_index = 1
trunk.data.shade_smooth()
bpy.context.view_layer.update()

# ---------------------------------------------------------------- side mushrooms
def side_mushroom(idx, piv, R, H, tilt_deg, stem_pts, stem_r, spots_def, seed):
    rr = random.Random(seed)
    top = [(0, H), (0.4 * R, 0.95 * H), (0.72 * R, 0.78 * H), (0.92 * R, 0.55 * H), (1.0 * R, 0.43 * H),
           (1.07 * R, 0.26 * H), (1.06 * R, 0.08 * H), (0.97 * R, -0.01 * H), (0.86 * R, 0.0)]  # thick rolled lip
    under = [(0.8 * R, 0.02 * H), (0.55 * R, -0.06 * H), (0.28 * R, -0.13 * H), (0, -0.16 * H)]
    plan = lambda t: 1 + 0.04 * math.sin(t + seed) + 0.025 * math.sin(2 * t + seed * 0.7)
    rot = Matrix.Rotation(math.radians(tilt_deg), 4, "Y")
    w0 = cap_warp_factory(R, plan, 0.95, 0.0, 0.0, rr, 0.025)
    bm = bmesh.new()
    revolve(bm, top + under, 16, lambda t, r, z, i: piv + rot @ w0(t, r, z, i),
            mat_of_seg=lambda i: 0 if i < len(top) - 1 else 1)
    bvh = BVHTree.FromBMesh(bm)
    soften_rim(make(f"sidecap_{idx:02d}", bm, [M["cap"], M["cream"]], "side_mushrooms", piv.copy(), "lowpoly"),
               0.9 * R)
    bm = bmesh.new()
    gill_skirt(bm, world_cap_warp(R, plan, 0.95, 0.0, 0.0, piv, (1, 0), rot=rot), 0.3 * R, 0.86 * R, sorted(under),
               lambda r: -0.42 * H + (r / R - 0.3) / 0.56 * 0.36 * H,
               lambda r: lerp_profile([(0.3 * R, 0.03 * H), (0.58 * R, 0.15 * H), (0.86 * R, 0.1 * H)], r),
               12, 3, 2)
    make(f"sidegills_{idx:02d}", bm, [M["cream"]], "side_mushrooms", piv.copy(), "hard")
    # stem: tapered tube swept along a cubic bezier (S-curve), flared root and flared top
    p0, p1, p2, p3 = stem_pts
    rings = []
    n = 10
    for s in range(9):
        u = s / 8
        v = 1 - u
        c = v ** 3 * p0 + 3 * v * v * u * p1 + 3 * v * u * u * p2 + u ** 3 * p3
        tan = (3 * v * v * (p1 - p0) + 6 * v * u * (p2 - p1) + 3 * u * u * (p3 - p2)).normalized()
        ax, ay, _ = frame_from(c, tan)
        r = stem_r * (0.85 + 0.35 * v ** 2 + 0.2 * u ** 4)  # thick stem, root flare buried in the trunk
        ring = []
        for k in range(n):
            a = TAU * k / n
            rk = r * (1 + 0.06 * math.cos(3 * a + seed))
            ring.append(c + (ax * math.cos(a) + ay * math.sin(a)) * rk)
        rings.append(ring)
    bm = bmesh.new()
    loft(bm, rings)
    make(f"sidestem_{idx:02d}", bm, [M["wood"]], "side_mushrooms", p0, "smooth")
    centre = piv + rot @ Vector((0, 0, 0.35 * H))
    for k, (az, el, rad, th) in enumerate(spots_def):
        spot(f"sidespot_{idx:02d}_{k + 1:02d}", bvh, centre, az, el, rad, th, 0.9, "side_mushrooms")


# stems root just inside the trunk skin so their flare shows as a blend, then S-curve out and up
# domed caps, height:width ~0.5 as measured (left top 5.26 / lip 3.7, right top 6.5 / lip 4.1); one spot each
side_mushroom(1, Vector((-3.85, -1.1, 3.8)), 1.45, 1.45, -5,  # air under the main brim, as in the concept
              (Vector((-2.2, -0.6, 2.25)), Vector((-3.1, -1.0, 2.6)), Vector((-3.5, -1.05, 3.2)),
               Vector((-3.8, -1.1, 3.8))), 0.52,
              [(-20, 42, 0.46, 0.12)], 3)
side_mushroom(2, Vector((3.65, -1.6, 4.25)), 2.1, 2.15, 4,
              (Vector((2.0, -0.7, 2.2)), Vector((3.0, -1.3, 2.7)), Vector((3.2, -1.55, 3.4)),
               Vector((3.4, -1.6, 4.1))), 0.6,
              [(28, 40, 0.55, 0.13)], 5)

# ---------------------------------------------------------------- sign
trunk_bm = bmesh.new()
trunk_bm.from_mesh(trunk.data)
trunk_bm.transform(trunk.matrix_world)
trunk_bvh = BVHTree.FromBMesh(trunk_bm)


def surface_y(x, z):
    hit = trunk_bvh.ray_cast(Vector((x, -20, z)), Vector((0, 1, 0)))[0]
    return hit.y


def box(bm, c, size, mi=0, rot=None):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    for v in vs:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        if rot:
            v.co = rot @ v.co
        v.co += Vector(c)
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mi


def prism(bm, outline_xz, y0, y1, mi=0):
    """Extrude a convex-ish xz outline between y0 (front) and y1 (back); caps triangulated."""
    ring0 = [Vector((x, y0, z)) for x, z in outline_xz]
    ring1 = [Vector((x, y1, z)) for x, z in outline_xz]
    loft(bm, [ring0, ring1], mi=mi)


SX = -0.2
# upper board: arched top, dark planks inside a light frame
ZU = 4.35  # board sits on the lower board and in front of the trunk collar under the gills
DZ = ZU - 4.45
yU = surface_y(SX, 4.6)
bm = bmesh.new()
def arched(w, hb, ht, zc, n=7):
    pts = [(SX - w / 2, zc - hb)]
    for k in range(n + 1):
        u = k / n
        x = SX - w / 2 + w * u
        pts.append((x, zc + ht * 0.6 + ht * 0.4 * math.sin(math.pi * u)))  # arched top edge
    pts.append((SX + w / 2, zc - hb))
    return pts[::-1]
prism(bm, arched(2.75, 0.4, 0.45, ZU), yU - 0.12, yU + 0.55, mi=1)
prism(bm, arched(2.45, 0.3, 0.36, ZU), yU - 0.2, yU - 0.1, mi=0)
for sx in (-1.3, 1.3):  # corner posts
    box(bm, (SX + sx, yU - 0.14, ZU - 0.1), (0.17, 0.22, 0.6), mi=1)
make("signboard_01", bm, [M["plank"], M["frame"]], "sign", (SX, yU, ZU - 0.4), "hard")
# mushroom icon
bm = bmesh.new()
icon_cap = [(-0.3, 4.52), (-0.22, 4.68), (0, 4.75), (0.22, 4.68), (0.3, 4.52)]
prism(bm, [(SX + x, z + DZ) for x, z in icon_cap][::-1], yU - 0.27, yU - 0.18)
prism(bm, [(SX - 0.09, 4.52 + DZ), (SX + 0.09, 4.52 + DZ), (SX + 0.11, 4.2 + DZ), (SX - 0.11, 4.2 + DZ)][::-1],
      yU - 0.25, yU - 0.18)
make("signicon_01", bm, [M["cream"]], "sign", (SX, yU - 0.2, 4.2 + DZ), "hard")

# lower board: dark planks with top and bottom rails, end posts, corner bolts
yL = surface_y(SX, 3.4)
bm = bmesh.new()
box(bm, (SX, yL + 0.2, 3.41), (2.85, 0.75, 0.82), mi=0)
box(bm, (SX, yL - 0.25, 3.88), (3.1, 0.3, 0.17), mi=1)
box(bm, (SX, yL - 0.25, 2.95), (3.1, 0.3, 0.17), mi=1)
for sx in (-1.47, 1.47):
    box(bm, (SX + sx, yL - 0.22, 3.41), (0.17, 0.3, 1.1), mi=1)
    for sz in (3.88, 2.95):
        box(bm, (SX + sx, yL - 0.42, sz), (0.13, 0.08, 0.13), mi=2)
make("signboard_02", bm, [M["plank"], M["frame"], M["metal"]], "sign", (SX, yL, 2.86), "hard")
bm = bmesh.new()
hg = [(-0.2, 3.66), (0.2, 3.66), (0.04, 3.42), (0.2, 3.16), (-0.2, 3.16), (-0.04, 3.42)]
yI = yL - 0.21
prism(bm, [(SX - 0.95 + x, z) for x, z in hg][::-1], yI - 0.06, yI + 0.04)
for k in range(4):
    box(bm, (SX - 0.35 + 0.42 * k, yI - 0.01, 3.42), (0.28, 0.1, 0.07))
make("signicon_02", bm, [M["gold"]], "sign", (SX - 0.95, yI, 3.16), "hard")

# ---------------------------------------------------------------- lanterns
def lantern(idx, x):
    """Hexagonal lantern on a short hanger, held off the board by a bracket arm. Origin = hanging point."""
    y = yL - 0.4  # short bracket: hangs just in front of the lower board, inside the door reveal
    top = 2.86
    bm = bmesh.new()
    box(bm, (x, (y - 0.04 + yL + 0.1) / 2, top - 0.04), (0.08, yL + 0.14 - y, 0.08), mi=0)  # bracket arm
    box(bm, (x, y, top - 0.17), (0.05, 0.05, 0.26), mi=0)  # hanger
    hx = lambda w, z: [Vector((x + w * math.cos(a), y + w * math.sin(a), z)) for a in (TAU * k / 6 + 0.26 for k in range(6))]
    loft(bm, [hx(0.05, top - 0.28), hx(0.3, top - 0.46), hx(0.27, top - 0.5)], mi=0)  # flared roof
    loft(bm, [hx(0.19, top - 0.49), hx(0.22, top - 0.72), hx(0.18, top - 0.93)], mi=1)  # glowing body
    loft(bm, [hx(0.24, top - 0.92), hx(0.22, top - 0.98), hx(0.06, top - 1.08)], mi=0)  # base and finial
    make(f"lantern_{idx:02d}", bm, [M["metal"], M["glow"]], "lanterns", (x, y, top), "hard")


lantern(1, -1.3)
lantern(2, 0.9)


# ---------------------------------------------------------------- ground mushrooms, rocks, leaves
def mini_mushroom(idx, base, R, H, lean, seed):
    rr = random.Random(seed)
    sh = H * 0.55
    tilt = Matrix.Rotation(math.radians(lean), 4, "Y")
    stem = [(0, sh + 0.05), (0.17 * R * 2.2, sh), (0.2 * R * 2.2, sh * 0.5), (0.27 * R * 2.2, 0.06), (0.25 * R * 2.2, -0.05), (0, -0.05)]
    bm = bmesh.new()
    revolve(bm, stem, 6, lambda t, r, z, i: base + tilt @ Vector((r * math.cos(t), r * math.sin(t), z)))
    make(f"ministem_{idx:02d}", bm, [M["cream"]], "ground_mushrooms", base.copy(), "smooth")
    piv = base + tilt @ Vector((0, 0, sh - 0.05))
    capH = H - sh + 0.05
    prof = [(0, capH), (0.45 * R, 0.92 * capH), (0.82 * R, 0.62 * capH), (1.0 * R, 0.28 * capH), (0.95 * R, 0.02),
            (0.75 * R, 0.0), (0.3 * R, 0.12 * capH), (0, 0.15 * capH)]
    w0 = cap_warp_factory(R, lambda t: 1 + 0.04 * math.sin(t + seed), 1.0, 0.0, 0.0, rr, 0.03)
    bm = bmesh.new()
    revolve(bm, prof, 8, lambda t, r, z, i: piv + tilt @ w0(t, r, z, i), mat_of_seg=lambda i: 0 if i < 4 else 1)
    bvh = BVHTree.FromBMesh(bm)
    make(f"minicap_{idx:02d}", bm, [M["cap"], M["cream"]], "ground_mushrooms", piv, "lowpoly")
    global SPOT_N
    SPOT_N = 6
    spot(f"minispot_{idx:02d}", bvh, piv, -15 + seed * 7, 50, 0.32 * R, 0.035, 0.9, "ground_mushrooms")
    SPOT_N = 12


# seated against the front root lobes (trunk front at x 3 is y -2.3), grouped with the rocks and leaf clumps
mini_mushroom(1, Vector((-2.95, -2.75, 0.0)), 0.5, 1.16, -6, 1)
mini_mushroom(2, Vector((-3.55, -2.25, 0.0)), 0.33, 0.7, 9, 2)
mini_mushroom(3, Vector((2.95, -2.75, 0.0)), 0.38, 0.9, 5, 3)


def rock(idx, c, size, seed):
    rr = random.Random(seed)
    pts = []
    for k in range(28):
        u, v = rr.uniform(-1, 1), rr.uniform(0, TAU)
        s = math.sqrt(1 - u * u)
        f = rr.uniform(0.85, 1.05)
        pts.append(Vector((s * math.cos(v) * size[0] * f, s * math.sin(v) * size[1] * f, max(u, -0.35) * size[2] * f)))
    bm = bmesh.new()
    vs = [bm.verts.new(c + p) for p in pts]
    bmesh.ops.convex_hull(bm, input=vs)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    make(f"rock_{idx:02d}", bm, [M["rock"]], "rocks", Vector((c.x, c.y, 0)), "smooth")


# rounded pebbles, sunk about a third into the ground
rock(1, Vector((-4.6, -1.9, 0.12)), (0.45, 0.4, 0.5), 1)
rock(2, Vector((-2.35, -3.0, 0.05)), (0.3, 0.27, 0.3), 2)
rock(3, Vector((2.25, -3.0, 0.08)), (0.47, 0.38, 0.42), 3)


def leaf(bm, base, direction, L, W, droop, roll):
    d = direction.normalized()
    side = d.cross(Vector((0, -1, 0.7)))  # blades face front-up, as painted in the concept
    if side.length < 1e-3:
        side = Vector((1, 0, 0))
    side.normalize()
    up = d.cross(side).normalized()
    side = (Matrix.Rotation(roll, 3, d) @ side)
    up = (Matrix.Rotation(roll, 3, d) @ up)

    def P(u, s, lift=0.0):
        cup = 0.3 * W * abs(s)  # edges curl up around a sunken mid-vein
        return base + d * (L * u) + side * (W * s) + up * (cup - droop * u * u * L + lift)
    # closed lens-shaped leaf (watertight, 16 tris): rounded outline shared by a raised top and a lowered
    # underside along the mid-vein, so it has real thickness
    th = 0.07 * L
    o = [bm.verts.new(p) for p in (P(0, 0), P(0.3, 0.5), P(0.72, 0.46), P(1.0, 0), P(0.72, -0.46), P(0.3, -0.5))]
    for sgn in (1, -1):
        t1, t2 = bm.verts.new(P(0.3, 0, sgn * th)), bm.verts.new(P(0.68, 0, sgn * th * 0.7))
        faces = [(o[0], o[1], t1), (o[1], o[2], t2, t1), (o[2], o[3], t2), (o[3], o[4], t2), (o[4], o[5], t1, t2),
                 (o[5], o[0], t1)]
        for f in faces:
            bm.faces.new(f if sgn > 0 else f[::-1])


def clump(idx, base, dirs_deg, seed, L=0.7):
    rr = random.Random(seed)
    bm = bmesh.new()
    for az, el in dirs_deg:
        a, e = math.radians(az + rr.uniform(-10, 10)), math.radians(el + rr.uniform(-8, 8))
        d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        Lk = L * rr.uniform(0.8, 1.15)
        b = base + Vector((rr.uniform(-0.15, 0.15), rr.uniform(-0.15, 0.15), 0))
        leaf(bm, b, d, Lk, Lk * 0.8, 0.18, rr.uniform(-0.4, 0.4))  # broad rounded leaves, as painted
    make(f"leaves_{idx:02d}", bm, [M["leaf"]], "foliage", base, "smooth")


# side bushes: tall clusters grounded on the side root lobes, their tips reaching z ~2 beside the trunk
# (concept leaves at x 3.5-5 m, z 1.4-2.7); base clumps hug the rocks and mini mushrooms
BUSH = [(0, 55), (35, 60), (-35, 62), (15, 72), (-20, 78), (40, 80), (0, 88)]
clump(1, Vector((-3.9, -0.2, 0.65)), [(180 + a, e) for a, e in BUSH], 1, 1.6)
clump(2, Vector((3.9, -0.2, 0.6)), [(-a, e) for a, e in BUSH], 2, 1.6)
clump(3, Vector((-4.1, -1.7, 0.05)), [(200, 25), (240, 35), (270, 20), (300, 30), (170, 40), (220, 55), (250, 65)],
      3, 0.85)
clump(4, Vector((3.65, -2.0, 0.05)), [(340, 25), (300, 35), (270, 20), (240, 30), (10, 40), (320, 55), (290, 65)],
      4, 0.85)

# ---------------------------------------------------------------- UVs, save
bpy.context.view_layer.update()
meshes = [o for o in sc.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")
print("TRIS", sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes), "OBJECTS", len(meshes))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
