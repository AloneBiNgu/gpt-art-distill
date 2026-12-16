"""Mushroom house: rebuilds the whole asset from an empty scene and saves mushroom.blend beside this script.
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
A = "mushroom"
rng = random.Random(11)
TAU = 2 * math.pi

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    for d in list(coll):
        coll.remove(d)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
sc = bpy.context.scene

root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)


def material(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = 0.8
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*rgb, 1)
    return m


M = {
    "cap": material("cap_red", (0.72, 0.12, 0.08)),
    "spot": material("spot_cream", (0.93, 0.85, 0.68)),
    "wood": material("stem_wood", (0.88, 0.68, 0.40)),
    "gill": material("gill_cream", (0.92, 0.78, 0.52)),
    "dark": material("tunnel_dark", (0.06, 0.03, 0.015)),
    "board": material("sign_board", (0.20, 0.11, 0.06)),
    "frame": material("sign_frame", (0.38, 0.22, 0.10)),
    "metal": material("metal", (0.12, 0.11, 0.10)),
    "glow": material("glow", (1.0, 0.62, 0.18), emit=4.0),
    "leaf": material("leaf", (0.40, 0.55, 0.16)),
    "rock": material("rock", (0.70, 0.66, 0.58)),
}

COLS = {}


def col(name):
    if name not in COLS:
        c = bpy.data.collections.new(f"{A}_{name}")
        sc.collection.children.link(c)
        COLS[name] = c
    return COLS[name]


def clean(bm, dist=1e-4):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=dist)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def make_obj(name, bm, collection, mats, origin=(0, 0, 0), sharp=None, recalc=True, smooth_where=None):
    """sharp: None = smooth, angle in degrees = smooth + sharp-by-angle.
    smooth_where(world_co) -> bool: edges with both ends inside stay smooth (rolled rims)."""
    origin = Vector(origin)
    if recalc:
        clean(bm)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-origin)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(M[m])
    me.shade_smooth()
    if sharp is not None:
        me.set_sharp_from_angle(angle=math.radians(sharp))
        attr = me.attributes.get("sharp_edge")
        if smooth_where and attr:
            inside = [smooth_where(v.co + origin) for v in me.vertices]
            for e in me.edges:
                if inside[e.vertices[0]] and inside[e.vertices[1]]:
                    attr.data[e.index].value = False
    ob = bpy.data.objects.new(name, me)
    ob.location = origin
    col(collection).objects.link(ob)
    ob.parent = root
    return ob


def world_bvh(bm):
    # outward, up-to-date normals: pads are offset along the hit normal
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    return BVHTree.FromBMesh(bm)


# ---------------------------------------------------------------- generators
def revolve(profile, segs, pos, bm=None, mat=0):
    """profile: [(r, z)] top->bottom, r == 0 makes a pole. pos(theta, r, z, i) -> Vector."""
    bm = bm or bmesh.new()
    rings = []
    for i, (r, z) in enumerate(profile):
        if r == 0:
            rings.append([bm.verts.new(pos(0.0, 0.0, z, i))])
        else:
            rings.append([bm.verts.new(pos(TAU * j / segs, r, z, i)) for j in range(segs)])
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1:
            fs = [bm.faces.new((a[0], b[(j + 1) % segs], b[j])) for j in range(segs)]
        elif len(b) == 1:
            fs = [bm.faces.new((a[j], a[(j + 1) % segs], b[0])) for j in range(segs)]
        else:
            fs = [bm.faces.new((a[j], a[(j + 1) % segs], b[(j + 1) % segs], b[j])) for j in range(segs)]
        for f in fs:
            f.material_index = mat
    return bm


def smooth_path(points, radii, sub=2):
    """Catmull-Rom densify a polyline (end points kept) so swept tubes bend without elbows."""
    P = [Vector(p) for p in points]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    pts, rad = [], []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(sub):
            t = k / sub
            pts.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
            rad.append(radii[i - 1] + (radii[i] - radii[i - 1]) * t)
    return pts + [P[-2]], rad + [radii[-1]]


def tube(points, radii, segs, bm=None, mat=0):
    """Closed tube along a polyline (parallel-transport frames), flat-capped ends."""
    bm = bm or bmesh.new()
    pts = [Vector(p) for p in points]
    tans = []
    for i in range(len(pts)):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        tans.append((b - a).normalized())
    n = tans[0].orthogonal().normalized()
    rings = []
    for i, (p, t) in enumerate(zip(pts, tans)):
        n = (n - t * n.dot(t)).normalized()
        b = t.cross(n)
        r = radii[i]
        rings.append([bm.verts.new(p + r * (math.cos(TAU * j / segs) * n + math.sin(TAU * j / segs) * b)) for j in range(segs)])
    for a, c in zip(rings, rings[1:]):
        for j in range(segs):
            bm.faces.new((a[j], a[(j + 1) % segs], c[(j + 1) % segs], c[j])).material_index = mat
    for ring, p in ((rings[0], pts[0]), (rings[-1], pts[-1])):
        pole = bm.verts.new(p)
        for j in range(segs):
            bm.faces.new((ring[j], ring[(j + 1) % segs], pole)).material_index = mat
    return bm


def cap_mesh(profile, segs, R_mod, jit, xf, bm=None, mat=0, zwave=None, lean=0.0):
    """Round low-poly cap: revolve with lobed radius, rim wave, dome lean (+x per unit height) and jitter, then xf."""
    r_max = max(r for r, _ in profile)

    def pos(th, r, z, i):
        rr = r * R_mod(th)
        if zwave:
            z += zwave(th) * (r / r_max) ** 2
        v = Vector((rr * math.cos(th) + lean * max(z, 0.0), rr * math.sin(th), z))
        if r > 0:
            v += Vector((rng.uniform(-jit, jit), rng.uniform(-jit, jit), rng.uniform(-jit, jit) * 0.7))
        return xf @ v
    return revolve(profile, segs, pos, bm, mat)


def fins_mesh(n, r_hub, r_short, r_rim, z_top, zb_hub, zb_rim, w_hub, w_rim, xf, zwave=None, r_max=1.0, tip=0.3,
              w_short=None):
    """Gill fins: n closed wedges, long and short alternating, round-bottomed and rounded off at the rim.
    Long fins start w_hub wide at the stem so together they hide the stem top; short ones start w_short wide.
    Tops sit hidden inside the cap; bottoms hang below the rim. Cap-local coords, then xf."""
    bm = bmesh.new()
    for i in range(n):
        th = TAU * (i + rng.uniform(-0.1, 0.1)) / n
        rad, lat = Vector((math.cos(th), math.sin(th), 0)), Vector((-math.sin(th), math.cos(th), 0))
        r0, w0 = (r_hub, w_hub) if i % 2 == 0 else (r_short, w_short or w_hub)
        wk = rng.uniform(0.88, 1.08)
        rings = []
        for r in (r0, r_rim - tip, r_rim):  # wedge from the stem to full width, then a rounded-off outer end
            t = (r - r_hub) / (r_rim - r_hub)  # bottom line shared by all fins
            tw = min(1.0, (r - r0) / (r_rim - tip - r0))  # every fin tapers from its own inner end
            w = (w0 + (w_rim - w0) * tw) * wk * (0.65 if r == r_rim else 1.0)
            zb = zb_hub + (zb_rim - zb_hub) * t ** 0.8 + (0.35 * (z_top - zb_rim) if r == r_rim else 0.0)
            zw = zwave(th) * (r / r_max) ** 2 if zwave else 0.0
            h = z_top - zb
            sec = [(-0.5, z_top), (-0.46, zb + 0.4 * h), (-0.28, zb), (0.28, zb),
                   (0.46, zb + 0.4 * h), (0.5, z_top)]  # chunky blade with a broad, rounded lower edge
            rings.append([bm.verts.new(xf @ (rad * r + lat * (l * w) + Vector((0, 0, z + zw)))) for l, z in sec])
        for a, b in zip(rings, rings[1:]):
            for j in range(6):
                k = (j + 1) % 6
                bm.faces.new((a[j], a[k], b[k], b[j]))
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    return bm


def pad(bvh, hit, nrm, tdir, a, b, th, segs, center, bm=None, mat=0):
    """Raised rounded pad that follows the dome under it (spots).
    Every point is projected radially from `center` (the dome's sphere-fit centre) and lifted along that radial
    direction, so the pad hugs a faceted dome smoothly with no ray misses or folds."""
    bm = bm or bmesh.new()
    n = nrm.normalized()
    t1 = (tdir - n * tdir.dot(n)).normalized()
    t2 = n.cross(t1)
    # domed pillow whose edge rolls down and feathers just under the cap surface; sunk base
    prof = [(0.0, 1.0), (0.45, 0.82), (0.72, 0.58), (0.9, 0.32), (1.0, 0.1), (1.03, -0.04), (0.0, -0.9)]

    def on_dome(p, h):
        d = (p - center).normalized()
        loc = bvh.ray_cast(center + d * 30.0, -d)[0]
        return bm.verts.new(loc + d * th * h)

    rings = []
    for t, h in prof:
        if t == 0:
            rings.append([on_dome(hit, h)])
            continue
        rings.append([on_dome(hit + t1 * (a * t * math.cos(TAU * j / segs)) + t2 * (b * t * math.sin(TAU * j / segs)), h)
                      for j in range(segs)])
    for ra, rb in zip(rings, rings[1:]):
        if len(ra) == 1:
            fs = [bm.faces.new((ra[0], rb[(j + 1) % segs], rb[j])) for j in range(segs)]
        elif len(rb) == 1:
            fs = [bm.faces.new((ra[j], ra[(j + 1) % segs], rb[0])) for j in range(segs)]
        else:
            fs = [bm.faces.new((ra[j], ra[(j + 1) % segs], rb[(j + 1) % segs], rb[j])) for j in range(segs)]
        for f in fs:
            f.material_index = mat
    return bm


def box(bm, center, size, bevel=0.0, mat=0, rot=None):
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
    if bevel:
        bmesh.ops.bevel(tmp, geom=list(tmp.verts) + list(tmp.edges), offset=bevel, segments=1, affect="EDGES", profile=0.5)
    if rot is not None:
        bmesh.ops.rotate(tmp, verts=tmp.verts, matrix=rot)
    bmesh.ops.translate(tmp, verts=tmp.verts, vec=Vector(center))
    merge(bm, tmp, mat)


def merge(bm, other, mat=0):
    me = bpy.data.meshes.new("_tmp")
    other.to_mesh(me)
    other.free()
    n0 = len(bm.faces)
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[n0:]:
        f.material_index = mat
    bpy.data.meshes.remove(me)


def prism_xz(bm, outline, y0, y1, mat=0):
    """Closed slab from a 2D outline in XZ, from y0 (front) to y1 (back)."""
    fr = [bm.verts.new((x, y0, z)) for x, z in outline]
    bk = [bm.verts.new((x, y1, z)) for x, z in outline]
    n = len(outline)
    fs = [bm.faces.new(fr), bm.faces.new(bk[::-1])]
    for i in range(n):
        k = (i + 1) % n
        fs.append(bm.faces.new((fr[i], bk[i], bk[k], fr[k])))
    for f in fs:
        f.material_index = mat


def ring_prism(bm, outer, inner, y0, y1, mat=0):
    """Frame band between two matching XZ outlines (closed loops), from y0 to y1."""
    n = len(outer)
    of = [bm.verts.new((x, y0, z)) for x, z in outer]
    ob = [bm.verts.new((x, y1, z)) for x, z in outer]
    inf = [bm.verts.new((x, y0, z)) for x, z in inner]
    ib = [bm.verts.new((x, y1, z)) for x, z in inner]
    for i in range(n):
        k = (i + 1) % n
        for q in ((of[i], of[k], inf[k], inf[i]), (ob[k], ob[i], ib[i], ib[k]), (of[k], of[i], ob[i], ob[k]), (inf[i], inf[k], ib[k], ib[i])):
            bm.faces.new(q).material_index = mat


def hull_rock(center, size, npts, bm=None, mat=0, flat=0.0):
    bm = bm or bmesh.new()
    tmp = bmesh.new()
    for _ in range(npts):
        u, v = rng.uniform(-1, 1), rng.uniform(0, TAU)
        s = math.sqrt(1 - u * u)
        k = rng.uniform(0.88, 1.0)
        z = u * k
        if z < -flat:
            z = -flat - (z + flat) * 0.15
        tmp.verts.new((s * math.cos(v) * k * size[0], s * math.sin(v) * k * size[1], z * size[2]))
    res = bmesh.ops.convex_hull(tmp, input=tmp.verts)
    bmesh.ops.delete(tmp, geom=list(set(res["geom_interior"]) | set(res["geom_unused"])), context="VERTS")
    bmesh.ops.translate(tmp, verts=tmp.verts, vec=Vector(center))
    merge(bm, tmp, mat)
    return bm


def leaf(bm, base, direction, up, length, width, mat=0, fold=0.25):
    """Closed thin ovate leaf, cupped, with a rounded 4-station outline and a raised midrib; 32 tris."""
    d = Vector(direction).normalized()
    u = (Vector(up) - d * Vector(up).dot(d)).normalized()
    s = d.cross(u)
    base = Vector(base)
    th = width * 0.07

    def spine(f):  # the leaf curls back a little toward the tip
        return base + d * length * f - u * length * 0.14 * f * f

    st = ((0.18, 0.3), (0.45, 0.48), (0.72, 0.42), (0.9, 0.22))  # (position along the spine, half width)
    m0, m3 = bm.verts.new(spine(0.0)), bm.verts.new(spine(1.0))
    L = [bm.verts.new(spine(f) - s * width * w + u * width * fold * w) for f, w in st]
    R = [bm.verts.new(spine(f) + s * width * w + u * width * fold * w) for f, w in st]
    for sign in (1, -1):  # top and bottom skins share the outline; normals are made consistent by clean()
        M = [bm.verts.new(spine(f) + u * th * sign * (1 - abs(2 * f - 1) * 0.5)) for f, _ in st]
        fs = [(m0, L[0], M[0]), (m0, M[0], R[0]), (L[-1], m3, M[-1]), (M[-1], m3, R[-1])]
        for i in range(len(st) - 1):
            fs += [(L[i], L[i + 1], M[i + 1], M[i]), (M[i], M[i + 1], R[i + 1], R[i])]
        for f in fs:
            bm.faces.new(f).material_index = mat


def arch_outline(half, zc, z0, n=12):
    pts = [(-half, z0)]
    for i in range(n + 1):
        a = math.pi - math.pi * i / n
        pts.append((half * math.cos(a), zc + half * math.sin(a)))
    pts.append((half, z0))
    return pts[::-1]  # clockwise seen from front is irrelevant: normals recalculated


def raycast_front(bvh, x, z, far=-20.0):
    loc, nrm, _, _ = bvh.ray_cast(Vector((x, far, z)), Vector((0, 1, 0)))
    return loc, nrm


# ================================================================ main cap frame (the trunk top is shaped under its gill fan)
CAP_C = Vector((0.12, 0.25, 5.45))
# tilted back 11 deg (plus the saddle in cap_wave): the front rim rides high and the gill fan faces the viewer
CAP_XF = Matrix.Translation(CAP_C) @ Matrix.Rotation(math.radians(-9), 4, "Y") @ Matrix.Rotation(math.radians(-11), 4, "X")
CAP_INV = CAP_XF.inverted()
# fan sits recessed inside the rim bead, so the rim alone makes the outline and no blade end pokes past it
FIN_HUB, FIN_RIM, FIN_ZB_HUB, FIN_ZB_RIM = 1.1, 4.2, -1.45, -0.85


def cap_wave(th):  # left rim droops, right flares up, front lifts (saddle) so the gill fan opens to the viewer
    return (0.15 * math.cos(th) - 0.3 * math.cos(2 * th) + 0.08 * math.sin(2 * th + 1.1) + 0.05 * math.sin(3 * th + 0.3)
            + 0.07 * math.sin(4 * th + 0.5))


def fin_bottom(r):
    """Cap-local height of the gill fan's lower edge at radius r."""
    return FIN_ZB_HUB + (FIN_ZB_RIM - FIN_ZB_HUB) * max(0.0, (r - FIN_HUB) / (FIN_RIM - FIN_HUB)) ** 0.8


# ================================================================ PRIMARY: trunk
# one S-curve: collar flaring into the gills, narrowest at the upper sign, broad root bell
# radii below the root lobes; with the side lobes the front outline matches the concept's measured half-widths
# runs on up past the cap underside and is clamped flush with it, so the stalk flares straight into the gills
# concave bell: the top flares out into the gill fan, a slim waist to door-top height, a hard flare in the lower third
# the top flare reaches r 2.1 at the height where the stalk is clamped into the gill fan (z ~4.8)
TRUNK_PROF = [(0.0, 5.5), (2.3, 5.4), (2.25, 5.1), (2.1, 4.8), (1.9, 4.45), (1.72, 4.1), (1.62, 3.75),
              (1.64, 3.4), (1.7, 3.1), (1.78, 2.8), (1.92, 2.4), (2.12, 2.0), (2.42, 1.55), (2.75, 1.1), (2.98, 0.7),
              (3.1, 0.35), (3.12, 0.12), (3.02, 0.0), (0.0, 0.0)]
# grain grooves at irregular angles and depths (rad, depth factor)
GROOVES = [(0.1, 1.0), (0.62, 0.7), (1.0, 1.2), (1.55, 0.8), (2.05, 1.1), (2.4, 0.6), (2.9, 1.0), (3.3, 1.25),
           (3.75, 0.9), (4.08, 0.6), (5.3, 0.6), (5.62, 0.85), (5.95, 1.0)]  # the pair beside the door stays shallow
LOBES = [(-math.pi / 2 - 0.68, 1.0), (-math.pi / 2 + 0.70, 1.0), (math.pi, 0.45), (0.05, 0.45),
         (2.2, 1.0), (0.95, 1.0), (math.pi / 2 + 0.1, 0.8), (-2.75, 0.7), (-0.45, 0.55)]


def trunk_pos(th, r, z, i):
    if r == 0:
        return clamp_under_gills(Vector((0, 0, z)))
    root = max(0.0, 1 - z / 3.4) ** 1.3  # buttresses rise about 2 m before melting into the stalk
    lobe = 0.0
    for a, w in LOBES:
        d = math.atan2(math.sin(th - a), math.cos(th - a))
        lobe += w * math.exp(-(d / 0.32) ** 2)
    # grain grooves: deepening toward the roots, fading out under the gills
    groove = 0.0
    for a, w in GROOVES:
        d = math.atan2(math.sin(th - a), math.cos(th - a))
        groove += w * math.exp(-(d / 0.14) ** 2)  # broad U-section grooves, no creases
    # fade out under the gills and in the last 0.3 m so the base meets the ground in a clean round edge
    # flutes run up the stalk and melt out just below the gill roots, so the collar meets the blades smoothly
    flute = -(0.28 + 0.2 * root) * groove * min(1.0, max(0.0, (4.7 - z) / 0.7), z / 0.3)
    rr = r * (1 + 0.35 * root * lobe) + flute
    sy = 0.9 + 0.1 * min(1.0, max(0.0, (z - 3.2) / 1.6))  # a little shallower front-to-back, full root flare in depth too
    return clamp_under_gills(Vector((rr * math.cos(th), rr * math.sin(th) * sy, z)))


def clamp_under_gills(p):
    """The stalk ends just inside the gill fan's lower edge: the blades grow out of it and the gaps stay dark recesses
    (a stalk run up to the cap underside fills the gaps with light trunk wedges)."""
    q = CAP_INV @ p
    lim = fin_bottom(q.xy.length) + 0.3 + cap_wave(math.atan2(q.y, q.x)) * (q.xy.length / 4.8) ** 2
    if q.z <= lim:
        return p
    q.z = lim
    return CAP_XF @ q


trunk_bm = revolve(TRUNK_PROF, 48, trunk_pos)
clean(trunk_bm)
trunk_bvh = world_bvh(trunk_bm)  # pre-cut surface: used to seat the frame, sign and props

# tunnel cutter: tapered arch prism, front well outside the trunk
y_front_c, _ = raycast_front(trunk_bvh, 0.0, 1.0)
cut_bm = bmesh.new()
TUN_F, TUN_B = (1.08, 0.5), (0.95, 0.5)  # (half width, arch centre height) at the mouth and at the far end
# swept arch: straight for 1.4 m past the mouth, then bending 70 deg to the right, so from the front the eye runs
# into a receding side wall instead of a lit back wall: the tunnel reads deep in plain gray
TUN_BEND_Y, TUN_BEND_R = y_front_c.y + 1.4, 1.6
stations = [(Vector((0, -5.0, 0)), 0.0, TUN_F), (Vector((0, TUN_BEND_Y, 0)), 0.0, TUN_F)]
for k in range(1, 5):
    phi = math.radians(70) * k / 4
    hz = tuple(f + (b - f) * k / 4 for f, b in zip(TUN_F, TUN_B))
    stations.append((Vector((TUN_BEND_R * (1 - math.cos(phi)), TUN_BEND_Y + TUN_BEND_R * math.sin(phi), 0)), phi, hz))
rings = []
for P, phi, (half, zc) in stations:
    N = Vector((math.cos(phi), -math.sin(phi), 0))  # arch's horizontal axis, perpendicular to the sweep
    rings.append([cut_bm.verts.new(P + N * x + Vector((0, 0, z))) for x, z in arch_outline(half, zc, 0.12)])
for ra, rb in zip(rings, rings[1:]):
    for i in range(len(ra)):
        k = (i + 1) % len(ra)
        cut_bm.faces.new((ra[i], rb[i], rb[k], ra[k]))
cut_bm.faces.new(rings[0])
cut_bm.faces.new(rings[-1][::-1])
clean(cut_bm)
cut_bvh = world_bvh(cut_bm)

trunk = make_obj(f"{A}_trunk_01", trunk_bm, "trunk", ["wood", "dark"], recalc=False)
cme = bpy.data.meshes.new("cutter")
cut_bm.to_mesh(cme)
cutter = bpy.data.objects.new("cutter", cme)
sc.collection.objects.link(cutter)
bpy.context.view_layer.update()
nv0 = len(trunk.data.vertices)
mod = trunk.modifiers.new("tunnel", "BOOLEAN")
mod.operation = "DIFFERENCE"
mod.solver = "MANIFOLD"
mod.object = cutter
dg = bpy.context.evaluated_depsgraph_get()
new_me = bpy.data.meshes.new_from_object(trunk.evaluated_get(dg))
trunk.modifiers.clear()
assert len(new_me.vertices) != nv0, "tunnel boolean did nothing"
bm = bmesh.new()
bm.from_mesh(new_me)
clean(bm)
# faces lying on the cutter boundary = tunnel interior -> dark
for f in bm.faces:
    c = f.calc_center_median()
    loc, _, _, dist = cut_bvh.find_nearest(c)
    f.material_index = 1 if (dist is not None and dist < 2e-3) else 0
old = trunk.data
bm.to_mesh(old)
bm.free()
bpy.data.meshes.remove(new_me)
old.shade_smooth()
bpy.data.objects.remove(cutter)
bpy.data.meshes.remove(cme)

# ================================================================ PRIMARY: main cap
# one continuous profile: evenly graded dome loops roll into a thick lip that curls under (smooth-shaded below z 0.5)
CAP_PROF = [(0, 2.55), (1.0, 2.46), (1.9, 2.22), (2.7, 1.85), (3.35, 1.42), (3.85, 1.05), (4.25, 0.62), (4.58, 0.3),
            (4.8, 0.08), (4.92, -0.16), (4.9, -0.44), (4.72, -0.68), (4.44, -0.8), (4.15, -0.72), (3.95, -0.52),
            (3.82, -0.3), (1.2, -0.2), (0, -0.2)]


def cap_lobes(th):
    # the left brim reaches further out and lower than the right (concept)
    return 1 - 0.04 * math.cos(th) + 0.035 * math.sin(2 * th + 0.7) + 0.025 * math.sin(3 * th + 2.1) + 0.015 * math.sin(5 * th + 0.4)


cap_bm = cap_mesh(CAP_PROF, 20, cap_lobes, 0.03, CAP_XF, zwave=cap_wave, lean=0.3)
cap_bm_copy = cap_bm.copy()
cap_bvh = world_bvh(cap_bm_copy)
CAP_DOME_C = CAP_XF @ Vector((0.4, 0.0, -2.7))  # sphere-fit centre of the leaned dome (top 2.8, rim radius 4.8)


def in_rim(p, inv=CAP_INV, r_min=4.0, z_max=0.5):
    q = inv @ p
    return q.z < z_max and q.xy.length > r_min


# round low-poly: even soft facets from the 20-segment dome, creased only where the planes turn hard; smooth rolled lip
make_obj(f"{A}_cap_01", cap_bm, "caps", ["cap"], origin=CAP_C + Vector((0, 0, -0.5)), sharp=20, smooth_where=in_rim)

# main gills: 20 blades fanning from the stem (long ones closed up round the stem top) out to the rolled rim
# short blades also start inside the trunk collar, so no fin tip hangs in the air at the stem top
# roots wide enough that neighbouring blades meet at the trunk collar: the gaps open outward as dark recesses
gb = fins_mesh(20, FIN_HUB, 1.6, FIN_RIM, -0.12, FIN_ZB_HUB, FIN_ZB_RIM, 0.85, 1.1, CAP_XF, zwave=cap_wave, r_max=4.8,
               w_short=0.75)
make_obj(f"{A}_gills_01", gb, "caps", ["gill"], origin=CAP_XF @ Vector((0, 0, -0.8)))

# ================================================================ SECONDARY: side mushrooms
# lower dome, fat rolled bead rim, shallow inner lip
SIDE_PROF = [(0, 0.86), (0.42, 0.82), (0.72, 0.69), (0.93, 0.47), (1.0, 0.32), (1.08, 0.16), (1.12, -0.02),
             (1.08, -0.16), (0.97, -0.24), (0.85, -0.2), (0.78, -0.08), (0.3, -0.02), (0, -0.02)]
SIDES = [
    # name, cap centre (rim plane), scale, tilt Y, tilt X, stem path, stem radii
    # stems start as a flared root sunk in the trunk wall, then arc out and up to the cap: a grown branch (concept)
    ("01", Vector((-2.85, -0.8, 2.92)), 1.0, 11, -16,
     [(-1.1, -0.3, 1.45), (-1.8, -0.5, 1.95), (-2.35, -0.68, 2.4), (-2.72, -0.78, 2.8), (-2.85, -0.8, 3.05)],
     [0.66, 0.56, 0.47, 0.41, 0.39], 0.0),
    ("02", Vector((2.86, -0.35, 3.34)), 1.48, -8, -18,
     [(1.3, -0.2, 1.15), (2.0, -0.3, 1.7), (2.5, -0.34, 2.25), (2.8, -0.35, 2.85), (2.9, -0.35, 3.45)],
     [0.88, 0.76, 0.64, 0.57, 0.55], 1.3),
]
side_bvh, side_dome_c = {}, {}
for nm, cc, s, ty, tx, path, radii, ph in SIDES:
    xf = Matrix.Translation(cc) @ Matrix.Rotation(math.radians(-ty), 4, "Y") \
        @ Matrix.Rotation(math.radians(tx), 4, "X") @ Matrix.Scale(s, 4)
    prof = SIDE_PROF

    def lob(th, ph=ph):
        return 1 + 0.05 * math.sin(2 * th + ph) + 0.03 * math.sin(3 * th + 1.3 + ph)

    bmc = cap_mesh(prof, 16, lob, 0.012, xf)
    side_bvh[nm] = world_bvh(bmc.copy())
    side_dome_c[nm] = xf @ Vector((0, 0, -0.3))  # sphere-fit centre (top 0.86, rim radius 1.12)
    # round low-poly like the main cap: the 16 dome planes read, the rolled lip stays smooth
    make_obj(f"{A}_sidecap_{nm}", bmc, "caps", ["cap"], origin=xf @ Vector((0, 0, -0.14)), sharp=20,
             smooth_where=lambda p, inv=xf.inverted(): in_rim(p, inv, 0.95, 0.35))
    g = fins_mesh(12, 0.22, 0.45, 0.76, 0.03, -0.42, -0.22, 0.16, 0.3, xf, tip=0.1, w_short=0.05)  # tucked inside the lip
    make_obj(f"{A}_sidegills_{nm}", g, "caps", ["gill"], origin=xf @ Vector((0, 0, -0.26)))
    st = tube(*smooth_path(path, radii), 12)
    make_obj(f"{A}_sidestem_{nm}", st, "stems", ["wood"], origin=path[0])

# ================================================================ TERTIARY: spots
SPOTS = [  # (bvh key, X, Z, half a, half b, thickness, segs)
    ("main", 0.98, 7.3, 1.45, 1.22, 0.3, 20),
    ("main", -2.1, 6.95, 0.8, 0.72, 0.26, 16),
]
spot_i = 0
for key, x, z, a, b, th, segs in SPOTS:
    hit, nrm = raycast_front(cap_bvh, x, z)
    spot_i += 1
    pb = pad(cap_bvh, hit, nrm, Vector((1, 0, 0)), a, b, th, segs, CAP_DOME_C)
    make_obj(f"{A}_spot_{spot_i:02d}", pb, "spots", ["spot"], origin=hit)
# back spots: cast from behind
for x, z, a, b, th, segs in ((-1.2, 6.9, 0.95, 0.85, 0.22, 16), (2.1, 6.45, 0.7, 0.62, 0.2, 14)):
    loc, nrm, _, _ = cap_bvh.ray_cast(Vector((x, 20, z)), Vector((0, -1, 0)))
    spot_i += 1
    make_obj(f"{A}_spot_{spot_i:02d}", pad(cap_bvh, loc, nrm, Vector((1, 0, 0)), a, b, th, segs, CAP_DOME_C), "spots",
             ["spot"], origin=loc)
for key, x, z, a, b, th, segs in (("02", 3.53, 4.36, 0.44, 0.36, 0.1, 10), ("01", -3.03, 3.66, 0.34, 0.28, 0.08, 8)):
    bv_ = side_bvh[key]
    hit, nrm = raycast_front(bv_, x, z)
    spot_i += 1
    make_obj(f"{A}_spot_{spot_i:02d}", pad(bv_, hit, nrm, Vector((1, 0, 0)), a, b, th, segs, side_dome_c[key]), "spots",
             ["spot"], origin=hit)

# ================================================================ SECONDARY: tunnel frame lip (seated on the trunk surface)
def arch_band(bm, R, zc, rw, rd, y_at, segs, n_arc, mat=0):
    """Closed band with an elliptical section (rw across, rd in depth) along an arch of radius R; legs down to z=0."""
    path = [(-R, 0.0, (-1, 0)), (-R, zc * 0.5, (-1, 0))]
    for i in range(n_arc + 1):
        a = math.pi - math.pi * i / n_arc
        path.append((R * math.cos(a), zc + R * math.sin(a), (math.cos(a), math.sin(a))))
    path += [(R, zc * 0.5, (1, 0)), (R, 0.0, (1, 0))]
    rings = []
    for x, z, (ox, oz) in path:
        yc = y_at(x, z)
        rings.append([bm.verts.new((x + ox * rw * math.cos(TAU * j / segs), yc + rd * math.sin(TAU * j / segs),
                                    max(0.0, z + oz * rw * math.cos(TAU * j / segs)))) for j in range(segs)])
    for ra, rb in zip(rings, rings[1:]):
        for j in range(segs):
            k = (j + 1) % segs
            bm.faces.new((ra[j], ra[k], rb[k], rb[j])).material_index = mat
    for ring in (rings[0], rings[-1]):
        c = bm.verts.new(sum((v.co for v in ring), Vector()) / segs)
        for j in range(segs):
            bm.faces.new((ring[j], ring[(j + 1) % segs], c)).material_index = mat


fb = bmesh.new()
# outer lip: wide, low band sunk almost flush into the trunk surface (carved, not stuck on)
arch_band(fb, 1.38, 0.5, 0.28, 0.1, lambda x, z: raycast_front(trunk_bvh, x, max(z, 0.08))[0].y + 0.05, 8, 12)
# stepped rings receding into the tunnel, half sunk into its wall
for depth, rw in ((0.3, 0.15), (0.95, 0.11)):  # both inside the straight part, where the tunnel keeps its mouth size
    arch_band(fb, TUN_F[0], TUN_F[1], rw, 0.09,
              lambda x, z, d=depth: raycast_front(trunk_bvh, x, max(z, 0.08))[0].y + d, 6, 8)
make_obj(f"{A}_tunnelframe_01", fb, "trunk", ["wood"], origin=(0, y_front_c.y, 0))

# ================================================================ TERTIARY: sign
yt, _ = raycast_front(trunk_bvh, 0.0, 2.55)
SY = yt.y - 0.06  # board back plane
lower = bmesh.new()
box(lower, (-0.04, SY - 0.08, 2.51), (2.18, 0.16, 0.72), 0.0, 0)  # panel
box(lower, (-0.04, SY - 0.13, 2.86), (2.38, 0.22, 0.15), 0.03, 1, rot=Matrix.Rotation(math.radians(0.8), 3, "Y"))
box(lower, (-0.04, SY - 0.13, 2.16), (2.38, 0.22, 0.15), 0.03, 1, rot=Matrix.Rotation(math.radians(-0.6), 3, "Y"))
for x in (-1.16, 1.08):
    box(lower, (x, SY - 0.12, 2.51), (0.15, 0.2, 0.84), 0.0, 1)
    for z in (2.16, 2.86):
        box(lower, (x, SY - 0.25, z), (0.18, 0.04, 0.18), 0.0, 2)
# back posts into the trunk and lantern brackets
for x in (-0.62, 0.58):
    loc, _ = raycast_front(trunk_bvh, x, 2.9)
    d = loc.y + 0.25 - SY
    box(lower, (x, SY + d / 2, 2.95), (0.14, d, 1.2), 0.0, 1)
LANT_Y = []
for x in (-0.83, 0.81):
    loc, _ = raycast_front(trunk_bvh, x, 1.55)
    ly = min(loc.y - 0.48, SY - 0.35)
    LANT_Y.append(ly)
    y0 = SY - 0.1
    box(lower, (x, (y0 + ly) / 2, 2.1), (0.06, y0 - ly + 0.03, 0.06), 0.0, 2)
    box(lower, (x, ly, 2.04), (0.06, 0.06, 0.14), 0.0, 2)
make_obj(f"{A}_sign_board_02", lower, "sign", ["board", "frame", "metal"], origin=(-0.04, SY, 2.09), sharp=35)


def upper_outline(inset):
    xl, xr, zb, zs, bump = -1.02 + inset, 0.93 - inset, 2.88 + inset, 3.48 - inset, 0.2
    xc, hw = (xl + xr) / 2, (xr - xl) / 2 + 0.25
    pts = [(xl, zb), (xr, zb)]
    for i in range(9):
        x = xr - (xr - xl) * i / 8
        pts.append((x, zs + bump * (1 - ((x - xc) / hw) ** 2) - bump * (1 - (((xr - xc) / hw) ** 2))))
    return pts


upper = bmesh.new()
inner = upper_outline(0.1)
prism_xz(upper, upper_outline(0.09), SY - 0.12, SY - 0.015, 0)
ring_prism(upper, upper_outline(0.0)[::-1], inner[::-1], SY - 0.2, SY, 1)
make_obj(f"{A}_sign_board_01", upper, "sign", ["board", "frame"], origin=(-0.04, SY, 2.88), sharp=35)

icon = bmesh.new()
outline = [(0.24 * math.cos(math.pi * i / 8), 3.24 + 0.22 * math.sin(math.pi * i / 8)) for i in range(9)]
outline += [(-0.09, 3.24), (-0.12, 3.0), (0.09, 3.0), (0.06, 3.24)]
prism_xz(icon, [(x - 0.04, z) for x, z in outline], SY - 0.17, SY - 0.11, 0)
make_obj(f"{A}_sign_icon_01", icon, "sign", ["spot"], origin=(-0.04, SY - 0.11, 3.0), sharp=35)

hg = bmesh.new()
hx, hz = -0.68, 2.52
hpts = [(-0.17, 0.19), (0.17, 0.19), (0.17, 0.15), (0.12, 0.15), (0.025, 0.0), (0.12, -0.15), (0.17, -0.15),
        (0.17, -0.19), (-0.17, -0.19), (-0.17, -0.15), (-0.12, -0.15), (-0.025, 0.0), (-0.12, 0.15), (-0.17, 0.15)]
prism_xz(hg, [(hx + x, hz + z) for x, z in hpts[::-1]], SY - 0.2, SY - 0.14, 0)
for i in range(4):
    box(hg, (-0.3 + i * 0.27, SY - 0.17, 2.52), (0.19, 0.06, 0.05), 0.0, 0)
make_obj(f"{A}_sign_icon_02", hg, "sign", ["glow"], origin=(hx, SY - 0.14, hz - 0.19), sharp=35)

# ================================================================ TERTIARY: lanterns (origin = hanging point)
for li, (x, ly) in enumerate(zip((-0.83, 0.81), LANT_Y), 1):
    lb = bmesh.new()
    hang = Vector((x, ly, 1.97))

    def hexr(r, z):
        return [(r * math.cos(TAU * j / 6 + 0.26), r * math.sin(TAU * j / 6 + 0.26), z) for j in range(6)]

    def stack(bm_, rings_, mat):
        tmp = bmesh.new()
        vs = [[tmp.verts.new(Vector(p) + hang) for p in ring] for ring in rings_]
        for a, b in zip(vs, vs[1:]):
            for j in range(6):
                tmp.faces.new((a[j], a[(j + 1) % 6], b[(j + 1) % 6], b[j]))
        tmp.faces.new(vs[0])
        tmp.faces.new(vs[-1][::-1])
        merge(bm_, tmp, mat)

    stack(lb, [hexr(0.025, 0.0), hexr(0.025, -0.1)], 0)  # chain stub
    stack(lb, [hexr(0.06, -0.08), hexr(0.21, -0.2), hexr(0.21, -0.24)], 0)  # roof
    stack(lb, [hexr(0.15, -0.23), hexr(0.16, -0.5), hexr(0.15, -0.54)], 1)  # glass
    stack(lb, [hexr(0.19, -0.53), hexr(0.19, -0.57), hexr(0.08, -0.64)], 0)  # base
    bmesh.ops.scale(lb, vec=(1.2, 1.2, 1.2), space=Matrix.Translation(-hang), verts=lb.verts)
    make_obj(f"{A}_lantern_{li:02d}", lb, "lanterns", ["metal", "glow"], origin=hang, sharp=35)

# ================================================================ TERTIARY: rocks, small mushrooms, foliage


def seat(x, z, off):
    loc, _ = raycast_front(trunk_bvh, x, z)
    return loc.y - off


ROCKS = [(-3.0, 0.35, 0.42, 0.34, 0.4), (-1.72, 0.3, 0.24, 0.22, 0.22), (1.8, 0.35, 0.34, 0.3, 0.3)]
for ri, (x, off, sx, sy_, sz) in enumerate(ROCKS, 1):
    y = seat(x, 0.25, off)
    c = Vector((x, y, sz * 0.82))
    rb = hull_rock((0, 0, 0), (sx, sy_, sz), 22, flat=0.82)
    bmesh.ops.translate(rb, verts=rb.verts, vec=c)
    make_obj(f"{A}_rock_{ri:02d}", rb, "rocks", ["rock"], origin=(x, y, 0))  # soft river pebble, smooth-shaded

SMALL = [(-2.07, 0.55, 0.86, 0.38, 0.21, 6), (-2.5, 0.55, 0.49, 0.25, 0.14, -8), (2.3, 0.5, 0.68, 0.3, 0.18, 7)]
SMALL_PROF = [(0, 1.0), (0.45, 0.94), (0.78, 0.75), (0.98, 0.45), (1.04, 0.18), (0.92, 0.02), (0.55, 0.0), (0, 0.06)]
for si, (x, off, top, rc, rs, tilt) in enumerate(SMALL, 1):
    y = seat(x, 0.25, off)
    sb = bmesh.new()
    hcap = rc * 0.85  # domed, not a flat thumbtack head
    xf = Matrix.Translation((x, y, top - hcap)) @ Matrix.Rotation(math.radians(tilt), 4, "Y") @ Matrix.Scale(rc, 4) \
        @ Matrix.Scale(hcap / rc, 4, Vector((0, 0, 1)))
    cap_mesh(SMALL_PROF, 12, lambda th: 1 + 0.03 * math.sin(2 * th + si), 0.01, xf, sb, 0)
    stem_top = Vector((x, y, top - hcap + 0.05))
    # stout stem: a bulb at the ground tapering under the cap
    tube([(x - 0.01, y, 0.0), (x, y, (top - hcap) * 0.35), (x + 0.01, y, (top - hcap) * 0.7), stem_top],
         [rs * 1.45, rs * 1.3, rs * 1.05, rs * 0.95], 10, sb, 1)
    cbvh = world_bvh(sb.copy())
    for k, (dx, dz, sr) in enumerate(((0.15, 0.85, 0.26),)):
        hit, nrm = raycast_front(cbvh, x + dx * rc, top - hcap + dz * hcap)
        pad(cbvh, hit, nrm, Vector((1, 0, 0)), sr * rc, sr * rc * 0.85, 0.025, 6, xf @ Vector((0, 0, 0)), sb, 2)
    make_obj(f"{A}_smallshroom_{si:02d}", sb, "props", ["cap", "wood", "spot"], origin=(x, y, 0), sharp=22)

BUSHES = [  # azimuth on the trunk (rad, 0 = +X), Z, offset out of the surface, n leaves, leaf length, leaf facing
    (math.pi + 0.05, 0.95, 0.1, 5, 1.0, (-0.35, -1, 0.3)),  # peeks out from behind the trunk edge, faces the viewer
    (math.pi + 0.7, 0.2, 0.25, 8, 0.9, None),
    (-0.05, 1.0, 0.1, 5, 1.0, (0.35, -1, 0.3)),
    (-0.75, 0.2, 0.3, 8, 0.9, None),
]
for bi, (phi, z, off, n, ln, face) in enumerate(BUSHES, 1):
    hd = Vector((math.cos(phi), math.sin(phi), 0.0))
    hit, _, _, _ = trunk_bvh.ray_cast(Vector((0, 0, max(z, 0.3))) + hd * 10, -hd)
    c = Vector((hit.x, hit.y, z)) + hd * off
    x, y = c.x, c.y
    lb = bmesh.new()
    # clump faces out from the trunk, toward the front and up
    out = Vector(face).normalized() if face else (hd + Vector((0, -0.35, 0.35))).normalized()
    s1 = out.cross(Vector((0, 0, 1))).normalized()
    s2 = s1.cross(out)
    bias = 0.0 if s1.dot(hd) > 0 else math.pi  # side clumps fan away from the trunk
    for k in range(n):
        # loose leafy mound: two layers, random fan angles, leaves cupped toward the viewer
        inner = k >= n * 0.6
        a = bias + rng.uniform(-1.7, 1.7)
        if z < 0.5:
            a = 0.1 + (math.pi - 0.2) * rng.random()  # ground clumps: upper fan only
        rad = s1 * math.cos(a) + s2 * math.sin(a)
        d = (rad + out * rng.uniform(0.15, 0.4) * (1.6 if inner else 1.0)).normalized()  # fan mostly in the view plane
        base = c + out * rng.uniform(0.0, 0.1) + rad * rng.uniform(0.0, 0.12)
        base.z = max(base.z, 0.04)
        L = ln * rng.uniform(0.75, 1.1) * (0.8 if inner else 1.0)
        up = (out + Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0.0, 0.5)))).normalized()
        leaf(lb, base, d, up, L, L * 0.72)
    make_obj(f"{A}_bush_{bi:02d}", lb, "foliage", ["leaf"], origin=(x, y, max(0.0, z - 0.1)))

# ================================================================ UVs and save
for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{A}.blend"))
print("BUILD OK", len([o for o in bpy.data.objects if o.type == "MESH"]), "meshes")
