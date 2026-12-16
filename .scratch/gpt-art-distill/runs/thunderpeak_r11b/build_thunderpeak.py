"""thunderpeak build: rebuilds the whole asset from an empty scene and saves thunderpeak.blend next to this file.
Run: blender -b --factory-startup --python build_thunderpeak.py
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

A = "thunderpeak"
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
root = bpy.data.objects.new(f"{A}_root", None)
sc.collection.objects.link(root)
COLS = {}


def col(kind):
    if kind not in COLS:
        c = bpy.data.collections.new(f"{A}_{kind}")
        sc.collection.children.link(c)
        COLS[kind] = c
    return COLS[kind]


def material(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{A}_{name}")
    m.diffuse_color = (*rgb, 1)
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = 0.8
    if emit:
        p.inputs["Emission Color"].default_value = (*rgb, 1)
        p.inputs["Emission Strength"].default_value = emit
    return m


MAT = {
    "rock": material("rock", (0.30, 0.24, 0.62)),
    "cloud": material("cloud", (0.90, 0.88, 0.96)),
    "glow": material("glow", (1.0, 0.78, 0.12), 4.0),
    "wood": material("wood", (0.42, 0.23, 0.11)),
    "wood_dark": material("wood_dark", (0.26, 0.13, 0.06)),
    "metal": material("metal", (0.18, 0.12, 0.08)),
    "cream": material("cream", (0.95, 0.86, 0.68)),
    "lamp": material("lamp", (1.0, 0.72, 0.30), 3.0),
    "grass": material("grass", (0.92, 0.72, 0.08)),
    "tunnel": material("tunnel", (0.05, 0.03, 0.02)),
}

SHARP = {"rock": 30, "cloud": 22, "grass": 22, "glow": 35, "wood": 35, "wood_dark": 35, "metal": 35, "cream": 35, "lamp": 35}
OBJS = []


def finish_bm(bm, merge=True):
    if merge:  # multi-part props skip this: separate closed parts that touch must not weld into bow-ties
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def make_obj(name, bm, kind, mat, origin=(0, 0, 0), mats=None, merge=True):
    """bm is in world space; object origin is placed at `origin` (contact/pivot point)."""
    finish_bm(bm, merge)
    o = Vector(origin)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-o)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats or [mat]:
        me.materials.append(MAT[m])
    ob = bpy.data.objects.new(name, me)
    ob.location = o
    col(kind).objects.link(ob)
    ob.parent = root
    ob["sharp"] = SHARP.get(mat, 35)
    OBJS.append(ob)
    return ob


# ---------------------------------------------------------------- primitives
def hull_bm(points, dissolve_deg=6):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in points]
    res = bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(dissolve_deg), verts=bm.verts, edges=bm.edges)
    return bm


MOUNT_C = Vector((0.3, 0.6, 0))


def rock_points(c, size, rng, yaw=0, taper=0.66, lean=(0, 0), tilt=(0, 0), jit=0.05, inward=0.22, slope=0.28):
    """Cut, faceted block: 5-6 corner directions shared by every ring, so the sides are a few big planes.
    Rings: base, straight lower wall, chamfer shoulder, top. The top plane tilts 10-15 deg away from the mountain
    and leans `inward` (fraction of height) toward its centre, plus `lean`. c = base centre."""
    sx, sy, sz = size
    sy *= 1.1  # extra depth sinks each chunk further into the body behind it: no slits between masses
    c = Vector(c)
    out = Vector((c.x, c.y, 0)) - MOUNT_C
    out = out.normalized() if out.length > 1e-6 else Vector((0, -1, 0))
    lean_v = Vector((lean[0], lean[1], 0)) - out * inward
    R = Matrix.Rotation(math.radians(yaw), 3, "Z")
    pts = []

    n = rng.randint(6, 7)
    off = rng.uniform(0, math.tau)
    corners = [(off + math.tau * (i + rng.uniform(-0.25, 0.25)) / n, rng.uniform(0.85, 1.08)) for i in range(n)]

    def ring(scale, zf, lf, zj):
        for a, r0 in corners:
            r = scale * r0 * rng.uniform(0.96, 1.04)
            p = R @ Vector((math.cos(a) * sx / 2 * r, math.sin(a) * sy / 2 * r, 0))
            z = zf * sz + (tilt[0] * p.x + tilt[1] * p.y - slope * p.dot(out)) * zf + rng.uniform(-zj, zj) * sz
            pts.append(c + p + lean_v * lf * sz + Vector((0, 0, z)))

    ring(1.0, 0.0, 0.0, 0.0)
    ring(rng.uniform(0.84, 0.9), rng.uniform(0.5, 0.65), 0.5, jit)  # sloped walls: terraces, not upright columns
    ring(taper + rng.uniform(0.03, 0.13), rng.uniform(0.86, 0.94), 0.9, jit * 0.5)  # lip bevel, varied per block
    ring(taper, 1.0, 1.0, jit * 0.3)
    return pts


def rock(name, c, size, seed, **kw):
    rng = random.Random(seed)
    bm = hull_bm(rock_points(c, size, rng, **kw))
    return make_obj(f"{A}_{name}", bm, "rocks", "rock", origin=c)


def peak(name, rings, tip, seed, kind="peaks"):
    """rings: (z, cx, cy, rx, ry, n); tip: xyz."""
    rng = random.Random(seed)
    pts = [Vector(tip)]  # a real point, hidden inside the cloud
    off = rng.uniform(0, math.tau)
    for z, cx, cy, rx, ry, n in rings:
        off += math.pi / n  # twist each ring half a step: facets become staggered triangles with crisp breaks
        for i in range(n):
            a = off + math.tau * i / n + rng.uniform(-0.3, 0.3) * math.tau / n
            r = rng.uniform(0.72, 1.15)
            pts.append(Vector((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a), z + rng.uniform(-0.35, 0.35))))
    bm = hull_bm(pts, 3)
    base = rings[0]
    return make_obj(f"{A}_{name}", bm, kind, "rock", origin=(base[1], base[2], 0))


def box_bm(bm, lo, hi, bevel=0.0, mat=0):
    """Axis-aligned box (optionally chamfered) appended to bm."""
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0)
    for v in tmp.verts:
        v.co = Vector(((lo[i] + hi[i]) / 2 + v.co[i] * (hi[i] - lo[i]) for i in range(3)))
    if bevel:
        bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=bevel, segments=1, affect="EDGES", profile=0.5)
    for f in tmp.faces:
        f.material_index = mat
    append_bm(bm, tmp)


def append_bm(bm, other, matrix=None):
    me = bpy.data.meshes.new("_tmp")
    if matrix is not None:
        other.transform(matrix)
    other.to_mesh(me)
    other.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)


def prism_bm(bm, outline, y0, y1, mat=0):
    """Closed prism: outline in (x,z), extruded y0..y1."""
    tmp = bmesh.new()
    a = [tmp.verts.new((x, y0, z)) for x, z in outline]
    b = [tmp.verts.new((x, y1, z)) for x, z in outline]
    n = len(outline)
    tmp.faces.new(a[::-1])
    tmp.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        tmp.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    ng = [f for f in tmp.faces if len(f.verts) > 4]
    bmesh.ops.triangulate(tmp, faces=ng)
    for f in tmp.faces:
        f.material_index = mat
    append_bm(bm, tmp)


def offset_poly(pts, d):
    """Miter offset of a CCW polygon in 2D (positive d = outward)."""
    n, out = len(pts), []
    for i in range(n):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        e0, e1 = (p1 - p0).normalized(), (p2 - p1).normalized()
        n0, n1 = Vector((e0.y, -e0.x)), Vector((e1.y, -e1.x))
        m = (n0 + n1).normalized()
        out.append(tuple(p1 + m * d / max(m.dot(n0), 0.3)))
    return out


def ring_prism_bm(bm, outer, inner, y0, y1, mat=0):
    tmp = bmesh.new()
    n = len(outer)
    oa = [tmp.verts.new((x, y0, z)) for x, z in outer]
    ob = [tmp.verts.new((x, y1, z)) for x, z in outer]
    ia = [tmp.verts.new((x, y0, z)) for x, z in inner]
    ib = [tmp.verts.new((x, y1, z)) for x, z in inner]
    for i in range(n):
        j = (i + 1) % n
        tmp.faces.new((oa[i], oa[j], ia[j], ia[i]))
        tmp.faces.new((ob[i], ib[i], ib[j], ob[j]))
        tmp.faces.new((oa[i], ob[i], ob[j], oa[j]))
        tmp.faces.new((ia[i], ia[j], ib[j], ib[i]))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    for f in tmp.faces:
        f.material_index = mat
    append_bm(bm, tmp)


def cyl_bm(bm, c, r, h, n=6, axis="Y", mat=0, r2=None):
    """Low cylinder/cone along axis, from c to c + h*axis."""
    tmp = bmesh.new()
    r2 = r if r2 is None else r2
    a = [tmp.verts.new((r * math.cos(math.tau * i / n), r * math.sin(math.tau * i / n), 0)) for i in range(n)]
    b = [tmp.verts.new((r2 * math.cos(math.tau * i / n), r2 * math.sin(math.tau * i / n), h)) for i in range(n)]
    tmp.faces.new(a[::-1])
    tmp.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        tmp.faces.new((a[i], a[j], b[j], b[i]))
    ng = [f for f in tmp.faces if len(f.verts) > 4]
    bmesh.ops.triangulate(tmp, faces=ng)
    for f in tmp.faces:
        f.material_index = mat
    rot = {"Z": Matrix.Identity(4), "Y": Matrix.Rotation(math.radians(-90), 4, "X"), "-Y": Matrix.Rotation(math.radians(90), 4, "X")}[axis]
    append_bm(bm, tmp, Matrix.Translation(c) @ rot)


# ---------------------------------------------------------------- primary: peaks
# measured widths: main peak 3.4 m at z 5.05, 2.0 m at the cloud base (z 6.26); left peak 1.65 m at z 5.07
peak("peak_01", [(-0.2, 0.8, 0.6, 3.4, 3.0, 8), (1.8, 0.85, 0.5, 2.9, 2.6, 7), (3.6, 0.95, 0.4, 2.2, 1.95, 7),
                 (5.1, 1.05, 0.3, 1.7, 1.5, 6), (6.3, 1.15, 0.3, 1.05, 1.15, 6)],
     (1.25, 0.2, 7.2), 11)
peak("peak_02", [(-0.2, -2.0, 1.3, 2.6, 2.4, 7), (2.0, -2.0, 1.2, 2.1, 1.9, 7), (3.8, -1.95, 1.1, 1.5, 1.3, 6),
                 (5.0, -1.9, 1.0, 0.95, 0.8, 6)],
     (-1.84, 1.0, 6.1), 12)

# ---------------------------------------------------------------- secondary: rock chunks
# (name, base centre, size, seed, kwargs); three size tiers, tops slope outward, everything leans into the mountain
CHUNKS = [
    # front, left side
    ("rock_01", (-2.8, -2.1, -0.15), (3.2, 2.6, 1.8), 101, dict(yaw=8, slope=0.15)),                     # bottom-left boulder
    ("rock_02", (-3.8, -0.6, -0.15), (2.0, 3.2, 2.3), 102, dict(yaw=-10, inward=0.38)),                  # left outer column
    ("rock_03", (-3.35, -1.3, 0.8), (2.8, 2.7, 1.8), 103, dict(yaw=12, slope=0.15)),                    # left mid ledge
    ("rock_04", (-2.8, -0.5, 2.1), (2.9, 3.0, 2.1), 104, dict(yaw=-6, slope=0.15)),                     # left upper ledge
    ("rock_05", (-1.85, -2.0, -0.15), (1.8, 2.6, 3.4), 105, dict(yaw=5, inward=0.15, slope=0.2)),      # left of tunnel
    ("rock_06", (-1.0, -1.0, 2.6), (3.3, 2.8, 2.0), 106, dict(yaw=-14, tilt=(0.1, 0.0))),             # slab under the bolt
    ("rock_07", (-0.1, -1.3, -0.15), (3.2, 2.8, 3.7), 107, dict(taper=0.8, inward=0.05, slope=0.05)),  # portal block
    ("rock_08", (1.7, -2.0, -0.15), (1.7, 2.6, 3.2), 108, dict(yaw=-6, slope=0.2)),                    # right of tunnel
    ("rock_09", (2.1, -0.9, 2.5), (3.3, 3.0, 2.0), 109, dict(yaw=10, tilt=(-0.18, 0.0))),              # right shoulder (right of bolt)
    ("rock_10", (2.8, -1.5, 0.7), (3.1, 2.7, 2.3), 110, dict(yaw=-8, slope=0.15)),                      # right mid ledge
    ("rock_11", (3.75, -0.3, -0.15), (2.9, 3.4, 2.5), 111, dict(yaw=6, taper=0.6, inward=0.35)),        # right outer tier
    ("rock_12", (4.0, -1.4, -0.15), (2.0, 2.8, 1.9), 112, dict(yaw=-12, inward=0.3)),                              # right outer lower
    ("rock_13", (3.3, -2.2, -0.15), (3.0, 2.4, 1.8), 113, dict(yaw=10, slope=0.15)),                    # right bottom boulder
    ("rock_14", (2.0, -2.9, -0.15), (1.5, 1.4, 1.15), 114, dict(yaw=20)),                              # small front right
    ("rock_15", (2.7, -3.05, -0.12), (1.1, 1.0, 0.65), 115, dict(yaw=-15)),                            # pebble right
    ("rock_16", (-1.9, -3.0, -0.1), (1.25, 1.0, 0.66), 116, dict(yaw=25)),                              # pebble left of tunnel
    ("rock_17", (-4.15, -2.0, -0.15), (1.6, 1.7, 1.45), 117, dict(yaw=30)),                            # far left front
    # back and sides: broken ring, one big shoulder mass on the back right
    ("rock_18", (-3.4, 1.8, -0.15), (3.0, 2.8, 2.2), 118, dict(yaw=20, inward=0.2)),
    ("rock_19", (-1.1, 3.0, -0.15), (3.1, 2.2, 1.3), 119, dict(yaw=-8, inward=0.2)),
    ("rock_40", (-0.4, 2.55, 0.9), (2.4, 1.8, 1.2), 140, dict(yaw=14, inward=0.2)),               # back ledge on the low slab
    ("rock_20", (2.0, 2.8, -0.15), (4.2, 3.0, 2.1), 120, dict(yaw=12, inward=0.25, slope=0.12)),
    ("rock_45", (1.5, 2.3, 1.5), (2.8, 2.0, 1.6), 145, dict(yaw=-8, inward=0.2)),                 # back ledge stepping in
    ("rock_21", (3.8, 1.6, -0.15), (2.5, 3.0, 2.1), 121, dict(yaw=-15, inward=0.2)),
    ("rock_22", (2.5, 1.4, 2.3), (2.8, 2.4, 1.6), 122, dict(yaw=25, inward=0.2)),
    ("rock_23", (-2.5, 1.7, 1.3), (2.9, 2.4, 1.9), 123, dict(yaw=-20, inward=0.2)),
    ("rock_36", (-0.5, 1.7, 2.1), (3.4, 2.6, 2.6), 136, dict(yaw=8, inward=0.2)),                     # back saddle: joins the peaks
    ("rock_24", (-3.8, 0.6, 1.3), (1.7, 2.9, 1.7), 124, dict(yaw=5, inward=0.2)),
    ("rock_25", (3.6, 0.5, 2.3), (2.2, 2.8, 1.25), 125, dict(yaw=-5, inward=0.2)),
    ("rock_26", (0.0, 2.6, 1.6), (2.0, 1.6, 1.6), 126, dict(yaw=10, inward=0.2)),
    ("rock_27", (-0.2, 3.55, -0.2), (1.5, 1.2, 0.8), 127, dict(yaw=40)),
    ("rock_28", (3.9, 3.0, -0.2), (1.4, 1.2, 0.9), 128, dict(yaw=-30)),
    ("rock_29", (-3.9, 3.0, -0.2), (1.3, 1.3, 0.8), 129, dict(yaw=15)),
    ("rock_32", (-2.0, 2.6, -0.15), (1.8, 1.6, 1.2), 132, dict(yaw=-25)),
    # third tier around the back, stepping in toward the peaks
    ("rock_37", (1.7, 1.8, 3.3), (2.9, 2.0, 1.2), 137, dict(yaw=-12, inward=0.25)),
    ("rock_38", (-2.1, 1.9, 2.8), (2.3, 1.8, 1.2), 138, dict(yaw=18, inward=0.25)),
    # stepped ledges flanking the sign above the tunnel shoulders, uneven left to right
    ("rock_41", (-1.75, -1.8, 2.6), (2.1, 1.6, 1.1), 141, dict(yaw=12, slope=0.2)),
    ("rock_43", (2.3, -1.85, 2.75), (2.2, 2.0, 1.1), 143, dict(yaw=-10, slope=0.2)),
    ("rock_39", (3.0, 0.9, 3.2), (2.0, 1.8, 1.0), 139, dict(yaw=30, inward=0.3)),
    ("rock_46", (1.1, 1.45, 4.0), (2.2, 1.7, 1.3), 146, dict(yaw=20, inward=0.25)),                # ledge breaking the main peak back plane
]
for name, c, size, seed, kw in CHUNKS:
    rock(name, c, size, seed, **kw)

bpy.context.view_layer.update()


# ---------------------------------------------------------------- booleans (MANIFOLD)
def world_bvh(objs):
    verts, polys = [], []
    for o in objs:
        base = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def solid_from_rows(rows, side_mats=None):
    """Closed tube through rows of points (same count per row), capped at both ends; side_mats[i] = material
    index of the strip between cross-section points i and i+1."""
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in r] for r in rows]
    k = len(rows[0])
    for a, b in zip(vr, vr[1:]):
        for i in range(k):
            f = bm.faces.new((a[i], a[(i + 1) % k], b[(i + 1) % k], b[i]))
            f.material_index = side_mats[i] if side_mats else 0
    bm.faces.new(vr[0][::-1])
    bm.faces.new(vr[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    return bm


def drop_shards(bm, keep=0.5):
    """Delete loose shards a cut leaves behind: islands whose bbox diagonal is under `keep` x the largest one's."""
    seen, islands = set(), []
    for f0 in bm.faces:
        if f0 in seen:
            continue
        grp, stack = [], [f0]
        seen.add(f0)
        while stack:
            f = stack.pop()
            grp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        stack.append(g)
        co = [v.co for f in grp for v in f.verts]
        diag = (Vector([max(c[i] for c in co) for i in range(3)]) - Vector([min(c[i] for c in co) for i in range(3)])).length
        islands.append((diag, grp))
    big = max(d for d, _ in islands)
    dead = {f for d, grp in islands if d < keep * big for f in grp}
    if dead:
        bmesh.ops.delete(bm, geom=list(dead), context="FACES")


def cut(cutter_bm, targets, mark=None):
    """Boolean-difference a closed cutter from every target it overlaps; new faces get material `mark`."""
    cme = bpy.data.meshes.new("cutter")
    cutter_bm.to_mesh(cme)
    cutter_bm.free()
    cme.materials.append(MAT[mark or "rock"])  # faces the cutter leaves behind take its material
    cutter = bpy.data.objects.new("cutter", cme)
    sc.collection.objects.link(cutter)
    bpy.context.view_layer.update()
    tree = world_bvh([cutter])
    hit = []
    for o in targets:
        if not world_bvh([o]).overlap(tree):
            continue
        nv = len(o.data.vertices)
        m = o.modifiers.new("cut", "BOOLEAN")
        m.operation = "DIFFERENCE"
        m.solver = "MANIFOLD"
        m.material_mode = "TRANSFER"
        m.object = cutter
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        o.modifiers.remove(m)
        old = o.data
        o.data = me
        bpy.data.meshes.remove(old)
        assert len(me.vertices) != nv, f"boolean did nothing on {o.name}"
        bm = bmesh.new()
        bm.from_mesh(me)
        drop_shards(bm)
        # re-triangulate the cut's long fans: merge coplanar pieces, then beauty-fill them
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1), verts=bm.verts, edges=bm.edges)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
        finish_bm(bm, merge=False)  # MANIFOLD output is already welded; a distance merge can pinch thin walls
        assert all(me.materials), f"empty material slot on {o.name}"
        bm.to_mesh(me)
        bm.free()
        hit.append(o.name)
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(cme)
    bpy.context.view_layer.update()
    return hit


rocks = [o for o in OBJS if o.data.materials[0] == MAT["rock"]]

# tunnel: chevron sides and a rounded arch top (8 segments between the shoulders); straight to behind the rock
# face, then narrowing and bending right so the back wall is never seen through the opening
OPEN = [(-0.85, 0.0), (0.78, 0.0), (1.20, 1.67)] + [
    (-0.065 + 1.265 * math.cos(a), 1.67 + 0.65 * math.sin(a)) for a in [math.pi * k / 8 for k in range(1, 8)]] + [(-1.33, 1.67)]


def tunnel_ring(y, s, dx, zs, cx=-0.05, floor=-0.4):
    return [Vector((cx + (x - cx) * s + dx, y, z * zs if z > 0 else floor)) for x, z in OPEN]


ROCK_TREE = world_bvh(rocks)
VIEW = Vector((0, 1, 0))  # projection direction (front view)


def surf(p, c=None):
    """Frontmost rock hit at screen point p=(x,z) and its outward normal. With a stroke centre c, an edge point that
    overhangs a ridge or drops into a hole (> 0.4 m behind the centre hit) is pulled toward c."""
    ref = surf(c) if c is not None else None
    for f in (0, 0.2, 0.4, 0.6, 1.0) if c is not None else (0,):
        q = p.lerp(c, f) if c is not None else p
        loc, n, i, d = ROCK_TREE.ray_cast(Vector((q.x, -20, q.y)), VIEW)
        if loc is not None and (ref is None or loc.y - ref[0].y < 0.4):
            return loc, (n if n.dot(VIEW) < 0 else -n)
    raise AssertionError(f"no rock at {tuple(p)}")


def project(x, z, lift):
    loc, n = surf(Vector((x, z)))
    return loc + n * lift, loc


# ---------------------------------------------------------------- signature: bolt (recessed channel + glow strip)
def stroke_outline(pts, widths, step):
    """Miter-offset left/right edges of a 2D polyline, resampled every `step`."""
    P = [Vector(p) for p in pts]
    L, R = [], []
    for i, p in enumerate(P):
        d0 = (p - P[i - 1]).normalized() if i > 0 else (P[1] - p).normalized()
        d1 = (P[i + 1] - p).normalized() if i < len(P) - 1 else d0
        n0, n1 = Vector((-d0.y, d0.x)), Vector((-d1.y, d1.x))
        m = (n0 + n1).normalized()
        k = widths[i] / 2 / max(m.dot(n0), 0.4)
        L.append(p + m * k)
        R.append(p - m * k)
    outL, outR = [], []
    for i in range(len(P) - 1):
        n = max(1, round((P[i + 1] - P[i]).length / step))
        for t in range(n):
            f = t / n
            outL.append(L[i].lerp(L[i + 1], f))
            outR.append(R[i].lerp(R[i + 1], f))
    outL.append(L[-1])
    outR.append(R[-1])
    return outL, outR


def bolt(name, pts, width, step=0.45, groove=(0.06, 0.06), depth=0.1, sink=0.3):
    """Inlaid bolt: a V-groove (MANIFOLD boolean, chamfered walls) is cut into every rock it crosses, and a glowing
    strip fills its floor, its top 0.06 below the rock. The chamfered lip around the strip gives dark
    concave outlines in plain gray, which a flush channel floor alone does not (tried: the bolt vanished).
    Each row offsets along one normal (the centre hit's, biased to the viewer): flat across the stroke, and on side
    facets the strip lies on the rock instead of standing out as a plate. groove = (left, right) widths."""
    outer = (stroke_outline(pts, [w + 2 * groove[0] for w in width], step)[0],
             stroke_outline(pts, [w + 2 * groove[1] for w in width], step)[1])
    floor = stroke_outline(pts, [w + 0.02 for w in width], step)
    top = stroke_outline(pts, [w - 0.02 for w in width], step)
    edge = stroke_outline(pts, width, step)
    cut_rows, rows = [], []
    mids = [(edge[0][i] + edge[1][i]) / 2 for i in range(len(edge[0]))]
    ns = [surf(c2)[1] * 0.7 - VIEW * 0.3 for c2 in mids]
    for i, c2 in enumerate(mids):
        # normal averaged over neighbouring rows: the strip's depth offsets don't wobble where it crosses a facet crease
        n = sum(ns[max(0, i - 2):i + 3], Vector()).normalized()
        F, D = n * 0.5, -n
        (lo, _), (ro, _) = surf(outer[0][i], c2), surf(outer[1][i], c2)
        (lf, _), (rf, _) = surf(floor[0][i], c2), surf(floor[1][i], c2)
        (lt, _), (rt, _) = surf(top[0][i], c2), surf(top[1][i], c2)
        (le, _), (re, _) = surf(edge[0][i], c2), surf(edge[1][i], c2)
        cut_rows.append([lo + F, lo, lf + D * depth, rf + D * depth, ro, ro + F])
        # strip fills the channel floor, its top 0.06 below the rock: one wide inset band inside a chamfered lip
        rows.append([le + D * 0.08, lt + D * 0.06, rt + D * 0.06, re + D * 0.08, re + D * sink, le + D * sink])
    print("BOLT CUT", name, cut(solid_from_rows(cut_rows), rocks))
    return make_obj(f"{A}_{name}", solid_from_rows(rows), "bolt", "glow", origin=rows[-1][5])


BOLT = [(1.31, 6.6), (1.25, 6.45), (0.40, 5.70), (1.72, 5.80), (0.80, 4.83), (-0.90, 4.08), (0.05, 3.97), (1.02, 3.42), (1.0, 3.0)]
bolt("bolt_01", BOLT, [0.32, 0.38, 0.46, 0.46, 0.46, 0.48, 0.46, 0.44, 0.44])
# chevron jambs framing the tunnel, same inlay; deep underside so they also line the mouth. They are cut before the
# tunnel, with the tunnel-side groove running on into the future opening, so the tunnel cut removes that side
# cleanly (cutting them after the tunnel left pinched, non-manifold slivers at the mouth corners).
# Strokes run downward, so the left outline is +x: the inner side of the left leg, the outer side of the right one.
bolt("bolt_02", [(-1.08, 2.36), (-1.55, 1.67), (-1.04, 0.1)], [0.34, 0.34, 0.34], step=0.6, sink=0.6, groove=(0.5, 0.06))
bolt("bolt_03", [(0.98, 2.36), (1.43, 1.67), (0.97, 0.1)], [0.34, 0.34, 0.34], step=0.6, sink=0.6, groove=(0.06, 0.5))

# the floor drops away past the mouth, so the inside reads as a dark recess instead of a lit ramp
print("TUNNEL CUT", cut(solid_from_rows([tunnel_ring(-5, 1, 0, 1), tunnel_ring(-2.2, 1, 0, 1), tunnel_ring(-1.0, 0.9, 0.3, 0.95, floor=-0.9),
                                        tunnel_ring(0.2, 0.78, 1.0, 0.88, floor=-1.4), tunnel_ring(1.0, 0.7, 1.7, 0.82, floor=-1.6)]),
                        rocks, "tunnel"))
ROCK_TREE = world_bvh(rocks)

# ---------------------------------------------------------------- sign + tunnel frame
def front_y(xs, zs):
    ys = [project(x, z, 0)[1].y for x in xs for z in zs]
    return min(ys), max(ys)


ys_min, ys_max = front_y((-0.9, -0.1, 0.8), (2.5, 3.0, 3.6))
SY = ys_min - 0.1  # sign stands proud of the frontmost rock face; its back is still embedded (SB below)
print("SIGN Y range", ys_min, ys_max)

bm = bmesh.new()
board = [(-1.04, 3.08), (0.93, 3.08), (0.93, 3.58), (-0.055, 3.86), (-1.04, 3.58)]
SB = min(ys_max + 0.05, SY + 0.35)  # sign back face: embedded in the rock, never a deep block
prism_bm(bm, board, SY - 0.16, SB)
ring_prism_bm(bm, offset_poly(board, 0.04), offset_poly(board, -0.08), SY - 0.22, SY - 0.12)
for x, z in [(-1.0, 3.12), (0.89, 3.12), (0.89, 3.56), (-1.0, 3.56), (-0.055, 3.80)]:
    cyl_bm(bm, Vector((x, SY - 0.22, z)), 0.05, -0.05, n=6, axis="Y")
# mushroom icon (cream): cap half-ellipse + stem
prism_bm(bm, [(-0.275, 3.45), (0.165, 3.45)] + [(-0.055 + 0.22 * math.cos(a), 3.45 + 0.17 * math.sin(a)) for a in [math.pi * i / 6 for i in range(1, 6)]], SY - 0.2, SY - 0.1, mat=1)
prism_bm(bm, [(-0.11, 3.2), (0.0, 3.2), (-0.025, 3.46), (-0.085, 3.46)], SY - 0.19, SY - 0.1, mat=1)
make_obj(f"{A}_sign_board_01", bm, "sign", "wood", origin=(-0.055, ys_max, 3.08), mats=["wood", "cream"], merge=False)

bm = bmesh.new()
plank = [(-1.14, 2.37), (1.02, 2.37), (1.02, 3.08), (-1.14, 3.08)]
prism_bm(bm, plank, SY - 0.24, SB)
ring_prism_bm(bm, offset_poly(plank, 0.03), offset_poly(plank, -0.08), SY - 0.3, SY - 0.2)
for x, z in [(-1.09, 2.42), (0.97, 2.42), (0.97, 3.03), (-1.09, 3.03)]:
    cyl_bm(bm, Vector((x, SY - 0.3, z)), 0.05, -0.05, n=6, axis="Y")
# hourglass + dashes (glow)
prism_bm(bm, [(-0.97, 2.88), (-0.73, 2.88), (-0.85, 2.70)][::-1], SY - 0.28, SY - 0.2, mat=1)
prism_bm(bm, [(-0.97, 2.56), (-0.73, 2.56), (-0.85, 2.74)], SY - 0.28, SY - 0.2, mat=1)
for k in range(5):
    x0 = -0.6 + k * 0.3
    box_bm(bm, (x0, SY - 0.27, 2.70), (x0 + 0.17, SY - 0.2, 2.75), mat=1)
make_obj(f"{A}_sign_plank_01", bm, "sign", "wood", origin=(-0.06, ys_max, 2.37), mats=["wood", "glow"], merge=False)

bm = bmesh.new()
box_bm(bm, (-1.3, SY - 0.2, 2.22), (1.2, SB, 2.42), bevel=0.03)
for x in (-0.72, 0.59):  # lantern brackets
    box_bm(bm, (x - 0.03, SY - 0.42, 2.27), (x + 0.03, SY - 0.15, 2.33))
# wooden supports lining the inside of the mouth, following the chevron walls, plus an inner cap beam
for side in ([(-0.82, 2.2), (-1.2, 1.67), (-0.76, -0.05)], [(0.72, 2.2), (1.09, 1.67), (0.68, -0.05)]):
    Ls, Rs = stroke_outline(side, [0.18] * 3, 99)
    prism_bm(bm, [tuple(p) for p in Ls + Rs[::-1]], -3.05, -1.85)  # from the mouth, right behind the bolt jambs
box_bm(bm, (-0.95, -2.3, 2.08), (0.85, -1.85, 2.3), bevel=0.02)
make_obj(f"{A}_tunnel_frame_01", bm, "tunnel", "wood_dark", origin=(-0.05, ys_max, 2.22), merge=False)


# ---------------------------------------------------------------- lanterns
def lantern(name, x, y, ztop):
    bm = bmesh.new()
    box_bm(bm, (x - 0.015, y - 0.015, ztop - 0.12), (x + 0.015, y + 0.015, ztop + 0.03))           # hanger
    cyl_bm(bm, Vector((x, y, ztop - 0.30)), 0.2, 0.18, n=4, axis="Z", r2=0.05)                    # cap
    cyl_bm(bm, Vector((x, y, ztop - 0.33)), 0.17, 0.05, n=4, axis="Z")                            # top plate
    box_bm(bm, (x - 0.11, y - 0.11, ztop - 0.66), (x + 0.11, y + 0.11, ztop - 0.32), mat=1)       # glass
    for sx in (-1, 1):
        for sy_ in (-1, 1):
            box_bm(bm, (x + sx * 0.13 - 0.025, y + sy_ * 0.13 - 0.025, ztop - 0.68), (x + sx * 0.13 + 0.025, y + sy_ * 0.13 + 0.025, ztop - 0.31))
    cyl_bm(bm, Vector((x, y, ztop - 0.73)), 0.16, 0.06, n=4, axis="Z", r2=0.13)                    # base
    return make_obj(f"{A}_{name}", bm, "lanterns", "metal", origin=(x, y, ztop), mats=["metal", "lamp"], merge=False)


lantern("lantern_01", -0.72, SY - 0.32, 2.27)
lantern("lantern_02", 0.59, SY - 0.30, 2.27)


# ---------------------------------------------------------------- clouds (merged metaball lobes -> decimated round low-poly)
MB_SURF = 0.574  # surface radius of one metaball element at threshold 0.6 (measured)


def metaball_mesh(lobes, yc, res):
    mb = bpy.data.metaballs.new("_mb")
    mb.resolution = mb.render_resolution = res
    mb.threshold = 0.6
    for x, y, z, r in lobes:
        e = mb.elements.new()
        e.co = (x, yc + y, z)
        e.radius = r / MB_SURF
    mo = bpy.data.objects.new("_mb", mb)
    sc.collection.objects.link(mo)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mo.evaluated_get(dg))
    bpy.data.objects.remove(mo)
    bpy.data.metaballs.remove(mb)
    return me


def cloud(name, lobes, yc, seed, tris=380):
    """lobes: (x, dy, z, surface radius) in world metres (dy relative to yc), merged into one surface.
    Fine metaball -> relaxed -> collapse-decimated to `tris`: medium planes of even size (round low-poly)."""
    me = metaball_mesh(lobes, yc, 0.1)
    tob = bpy.data.objects.new("_c", me)
    sc.collection.objects.link(tob)
    sm = tob.modifiers.new("relax", "SMOOTH")
    sm.factor, sm.iterations = 0.5, 4
    dec = tob.modifiers.new("dec", "DECIMATE")
    dec.ratio = tris / sum(len(p.vertices) - 2 for p in me.polygons)
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(tob.evaluated_get(dg))
    bpy.data.objects.remove(tob)
    bpy.data.meshes.remove(me)
    bm = bmesh.new()
    bm.from_mesh(out)
    bpy.data.meshes.remove(out)
    rng = random.Random(seed)
    for v in bm.verts:
        v.co += Vector((rng.uniform(-1, 1) for _ in range(3))) * 0.02
    zs = [v.co.z for v in bm.verts]
    xs = [v.co.x for v in bm.verts]
    return make_obj(f"{A}_{name}", bm, "clouds", "cloud", origin=((min(xs) + max(xs)) / 2, yc, min(zs)))


# upper lobes follow the concept's top outline (lobe x, top height -> centre = top - r); a lower ring of puffs
# hugs the summit on all sides so the cloud wraps the peak instead of sitting on it like a cap
# The drape puffs sit half-sunk on the summit slopes (back, sides, front-right), lumpy in depth too; the front-left
# stays high so the bolt still starts right under the cloud as in the concept.
cloud("cloud_01", [(1.4, 0.05, 7.02, 0.72), (0.45, 0, 6.75, 0.5), (2.25, -0.1, 6.95, 0.5), (-0.25, 0.1, 6.45, 0.36),
                   (2.8, 0, 6.6, 0.36), (0.9, 0.8, 6.65, 0.55), (1.9, 0.85, 6.55, 0.5), (1.65, -0.5, 6.4, 0.36),
                   (1.3, 1.1, 6.45, 0.4), (2.1, -0.55, 6.25, 0.4), (2.3, 0.4, 6.3, 0.36), (0.25, 0.6, 6.35, 0.4)],
      0.3, 201, tris=450)
cloud("cloud_02", [(-1.55, 0, 5.72, 0.56), (-2.25, 0.05, 5.55, 0.46), (-2.85, 0, 5.35, 0.32), (-0.95, -0.05, 5.47, 0.4),
                   (-1.85, 0.65, 5.55, 0.45), (-1.6, -0.6, 5.5, 0.38), (-2.5, 0.45, 5.25, 0.32), (-1.1, 0.45, 5.25, 0.32)],
      1.0, 202, tris=380)
# hugs the main peak's right flank (left puff sunk into the rock), in front of its centre line
cloud("cloud_03", [(1.95, 0.1, 5.45, 0.3), (2.5, 0, 5.52, 0.34), (3.05, -0.05, 5.42, 0.28), (2.45, 0.35, 5.45, 0.3)],
      -0.3, 203, tris=200)


# ---------------------------------------------------------------- grass tufts
def tuft(name, base, seed, n=6, h=0.68):
    """Fan of curved blades spread left-right (as painted in the concept, ~1 m wide, 0.6 m tall), facing the viewer."""
    rng = random.Random(seed)
    bm = bmesh.new()
    for k in range(n):
        t = math.radians(-62 + 124 * k / (n - 1) + rng.uniform(-8, 8))
        hh = h * rng.uniform(0.8, 1.15) * (1.0 - 0.25 * abs(t))
        b0 = Vector(base) + Vector((math.sin(t) * 0.08, rng.uniform(-0.08, 0.08), -0.06))
        w = 0.24
        side = Vector((math.cos(t), 0, -math.sin(t)))
        thick = Vector((0, 0.16, 0))  # chunky enough that the back faces stay lit seen edge-on (side view)
        ring0 = [b0 + side * w, b0 - side * w, b0 + thick]
        tm = t * 0.6  # blades curve outward: steeper at the root, flatter at the tip
        m = b0 + Vector((math.sin(tm), 0, math.cos(tm))) * hh * 0.55
        sm = Vector((math.cos(tm), 0, -math.sin(tm)))
        ring1 = [m + sm * w * 0.75, m - sm * w * 0.75, m + thick * 0.6]
        tip = bm.verts.new(m + Vector((math.sin(t * 1.25), rng.uniform(-0.05, 0.05), math.cos(t * 1.25))) * hh * 0.5)
        r0 = [bm.verts.new(p) for p in ring0]
        r1 = [bm.verts.new(p) for p in ring1]
        bm.faces.new(r0[::-1])
        for i in range(3):
            j = (i + 1) % 3
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            bm.faces.new((r1[i], r1[j], tip))
    return make_obj(f"{A}_{name}", bm, "grass", "grass", origin=base, merge=False)


def ledge_point(x, z):
    """Top surface near the front edge of the ledge at screen (x, z)."""
    while ROCK_TREE.ray_cast(Vector((x, -20, z)), VIEW)[0] is None:
        z -= 0.1  # the screen point sits above the outline: walk down onto the rock
    _, hit = project(x, z, 0)
    loc, n, i, d = ROCK_TREE.ray_cast(Vector((x, hit.y + 0.25, z + 0.6)), Vector((0, 0, -1)))
    return loc if loc is not None else hit


for k, (x, z) in enumerate([(-3.14, 4.2), (-1.17, 4.74), (2.5, 4.1), (-1.95, 3.45), (3.52, 1.70)]):
    tuft(f"grass_{k + 1:02d}", ledge_point(x, z), 300 + k)
tuft("grass_06", (-2.33, -3.0, 0.0), 306)
tuft("grass_07", (1.30, -3.3, 0.0), 307)

# ---------------------------------------------------------------- shading, UVs, save
for o in OBJS:
    me = o.data
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(o["sharp"]))

bpy.context.view_layer.update()
for o in OBJS:
    o.select_set(True)
bpy.context.view_layer.objects.active = OBJS[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
bpy.ops.object.mode_set(mode="OBJECT")

out = os.path.join(HERE, f"{A}.blend")
bpy.ops.wm.save_as_mainfile(filepath=out)
print("SAVED", out, "objects", len(OBJS), "tris", sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in OBJS))
