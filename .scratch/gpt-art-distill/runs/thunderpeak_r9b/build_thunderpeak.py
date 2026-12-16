"""Thunderpeak: rebuilds the whole asset from an empty scene.

Usage: blender -b --factory-startup --python build_thunderpeak.py -- <out_dir>
Units: 1 = 1 m, ground z = 0, front faces -Y. Concept mapping: x = (px - 763)/100, z = (905 - py)/100.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
P = "thunderpeak"
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

root = bpy.data.objects.new(f"{P}_root", None)
sc.collection.objects.link(root)
COLLS, STYLE, COUNT = {}, {}, {}
SHARP = {"hard": 30, "lowpoly": 20, "smooth": None}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(f"{P}_{name}")
        sc.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


def mat(name, rgb, emit=0.0):
    m = bpy.data.materials.new(f"{P}_{name}")
    m.diffuse_color = (*rgb, 1.0)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.8
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


M = {
    "rock": mat("rock", (0.40, 0.33, 0.72)),
    "cloud": mat("cloud", (0.93, 0.91, 0.98)),
    "glow": mat("glow", (1.0, 0.80, 0.15), emit=4.0),
    "wood": mat("wood", (0.47, 0.27, 0.13)),
    "wood_dark": mat("wood_dark", (0.30, 0.16, 0.08)),
    "metal": mat("metal", (0.55, 0.38, 0.22)),
    "cream": mat("cream", (0.97, 0.88, 0.72)),
    "grass": mat("grass", (0.90, 0.75, 0.12)),
    "tunnel": mat("tunnel", (0.06, 0.03, 0.02)),
}


def tri_ngons(bm):
    ng = [f for f in bm.faces if len(f.verts) > 4]
    if ng:
        bmesh.ops.triangulate(bm, faces=ng, quad_method="BEAUTY", ngon_method="BEAUTY")


def merged(*bms):
    out = bmesh.new()
    for b in bms:
        me = bpy.data.meshes.new("tmp")
        b.to_mesh(me)
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
        b.free()
    return out


def cleanup(bm, dist=1e-4):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=dist)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=dist)
    tri_ngons(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def make_obj(component, bm, material, cname, style, origin=None):
    COUNT[component] = COUNT.get(component, 0) + 1
    name = f"{P}_{component}_{COUNT[component]:02d}"
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if origin is None:  # base centre = contact point
        co = [v.co for v in me.vertices]
        origin = Vector(((min(c.x for c in co) + max(c.x for c in co)) / 2,
                         (min(c.y for c in co) + max(c.y for c in co)) / 2, min(c.z for c in co)))
    me.transform(Matrix.Translation(-Vector(origin)))
    ob = bpy.data.objects.new(name, me)
    ob.location = origin
    coll(cname).objects.link(ob)
    ob.parent = root
    for m in (material if isinstance(material, (list, tuple)) else [material]):
        me.materials.append(m)
    STYLE[name] = style
    return ob


def hull_bm(pts, dissolve_deg=7):
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    junk = list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
    bmesh.ops.delete(bm, geom=junk, context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(dissolve_deg), verts=bm.verts[:], edges=bm.edges[:])
    cleanup(bm)
    return bm


# ---------------------------------------------------------------- rock
def block_pts(cx, cy, w, d, h, z0=-0.2, taper=0.86, bevel=0.8, lean=(0.0, 0.0), yaw=0.0, rx=0.0, ry=0.0,
              jit=0.06, ch=0.24, seed=0, front_flat=False):
    """Chamfered, tapered block: 3 rings (base, shoulder, top bevel) of 8 jittered corner points: large flat side
    planes, a chamfer band and one big flat top.
    rx < 0 leans the top back (+Y) so the top slopes down toward the viewer; ry > 0 leans the top to +X."""
    r = random.Random(seed)
    pts = []
    for zf, s in ((0.0, 1.0), (0.64 + r.uniform(-0.08, 0.06), taper), (1.0, taper * bevel)):
        hw, hd = w / 2 * s, d / 2 * s
        c = ch * min(w, d) * s
        jz = (lambda: 0.0) if zf == 0.0 else (lambda: r.uniform(-jit, jit) * h)
        ring = []
        for x, y in ((hw, hd), (-hw, hd), (-hw, -hd), (hw, -hd)):
            sx, sy = math.copysign(1, x), math.copysign(1, y)
            for px, py in ((x - sx * c * r.uniform(0.5, 1.5), y), (x, y - sy * c * r.uniform(0.5, 1.5))):
                jy = 0.0 if (front_flat and sy < 0) else r.uniform(-jit, jit) * d
                ring.append((px + r.uniform(-jit, jit) * w, py + jy))
        pts += [Vector((px + lean[0] * zf, py + lean[1] * zf, zf * h + jz())) for px, py in ring]
    rot = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(ry, 3, "Y") @ Matrix.Rotation(rx, 3, "X")
    return [Vector((cx, cy, z0)) + rot @ p for p in pts]


ROCKS = []


def rock(pts, cname="rocks", component="rock", dissolve_deg=7, clip_ground=True):
    bm = hull_bm(pts, dissolve_deg)
    if clip_ground:  # nothing below the ground plane
        for v in bm.verts:
            v.co.z = max(v.co.z, 0.0)
        cleanup(bm)
    ROCKS.append(make_obj(component, bm, M["rock"], cname, "hard"))
    return ROCKS[-1]


def peak_pts(rings, apex, seed):
    r = random.Random(seed)
    pts = [Vector(apex)]
    for z, cx, cy, rx, ry, n in rings:
        a0 = r.uniform(0, math.tau)
        for i in range(n):
            a = a0 + math.tau * (i + r.uniform(-0.22, 0.22)) / n
            k = r.uniform(0.8, 1.08)
            pts.append(Vector((cx + math.cos(a) * rx * k, cy + math.sin(a) * ry * k, z + (r.uniform(-0.15, 0.15) if z > 0 else 0))))
    return pts


# primary: peaks, few points per ring so the cones break into large facets with hard ridges
# ring centres drift back as they go down, so the back slope is gentler than the front (no symmetric cone in profile)
rock(peak_pts([(0.0, 1.05, 1.1, 4.5, 3.7, 8), (2.4, 1.15, 0.9, 3.7, 2.9, 7), (4.6, 1.25, 0.6, 2.7, 2.0, 6),
               (6.1, 1.4, 0.5, 1.8, 1.3, 5), (7.1, 1.45, 0.45, 0.6, 0.5, 3)], (1.5, 0.45, 7.8), 11),
     cname="peaks", component="peak")
rock(peak_pts([(0.0, -2.45, 1.1, 2.85, 3.1, 8), (2.5, -2.4, 0.9, 2.4, 2.6, 7), (4.7, -2.15, 0.7, 1.6, 1.6, 6),
               (5.8, -1.98, 0.6, 0.9, 0.8, 3)], (-1.95, 0.6, 6.6), 12),
     cname="peaks", component="peak")

# secondary: rock blocks (cx, cy, w, d, h, z0, kwargs)
BLOCKS = [
    # portal mass the tunnel is cut into (flat front, leaning back)
    dict(cx=0.15, cy=-1.4, w=3.9, d=3.0, h=4.8, taper=0.72, bevel=0.75, jit=0.03, front_flat=True, rx=-0.3, seed=1),
    # left side
    dict(cx=-4.35, cy=-0.5, w=1.9, d=3.0, h=3.0, rx=-0.1, ry=0.18, yaw=0.1, seed=2),           # far-left flank
    dict(cx=-3.2, cy=-2.2, w=2.6, d=2.4, h=1.6, taper=0.9, rx=-0.25, yaw=-0.15, seed=3),        # front-left low block
    dict(cx=-3.5, cy=-1.1, w=2.4, d=2.6, h=3.0, rx=-0.15, ry=0.12, yaw=0.08, seed=4),           # mid-left block
    dict(cx=-3.1, cy=-0.2, w=2.6, d=2.8, h=2.5, z0=2.1, rx=-0.2, ry=0.2, yaw=-0.06, seed=5),    # left upper ledge
    dict(cx=-2.15, cy=-1.9, w=2.1, d=2.4, h=2.3, rx=-0.2, ry=0.1, yaw=0.15, seed=6),             # near-tunnel left, low tier
    dict(cx=-2.0, cy=-1.3, w=1.9, d=2.4, h=1.7, z0=2.0, taper=0.8, rx=-0.25, ry=0.12, yaw=0.1, seed=23),  # its upper tier
    dict(cx=-1.3, cy=0.0, w=3.2, d=3.0, h=2.4, z0=2.6, taper=0.75, rx=-0.2, ry=-0.12, yaw=0.1, seed=7),  # ramp up to bolt
    dict(cx=-1.95, cy=-3.0, w=1.3, d=1.1, h=0.8, taper=0.85, rx=-0.2, yaw=0.3, seed=8),          # tunnel-foot boulder L
    dict(cx=-4.3, cy=-2.3, w=1.5, d=1.4, h=1.0, rx=-0.25, yaw=0.4, seed=24),                     # front-left foot stone
    # right side
    dict(cx=2.8, cy=-1.4, w=3.3, d=2.8, h=2.5, taper=0.9, rx=-0.15, ry=0.06, yaw=-0.08, seed=9),   # right shoulder, low step
    dict(cx=2.5, cy=-0.9, w=2.8, d=2.6, h=1.1, z0=2.2, taper=0.85, rx=-0.15, ry=0.1, yaw=0.05, seed=27),  # its upper step
    dict(cx=2.6, cy=0.0, w=3.4, d=3.0, h=2.6, z0=2.3, taper=0.75, rx=-0.25, ry=0.1, yaw=-0.1, seed=10),  # right upper ledge
    dict(cx=4.3, cy=-0.3, w=2.6, d=3.2, h=2.2, rx=-0.1, ry=-0.2, seed=11),                      # right flank, low tier
    dict(cx=3.6, cy=0.2, w=2.3, d=2.8, h=1.9, z0=2.3, taper=0.78, rx=-0.15, ry=-0.3, seed=25),  # right flank, upper tier
    dict(cx=4.4, cy=-1.6, w=1.9, d=2.0, h=2.2, rx=-0.2, ry=-0.15, yaw=0.12, seed=12),           # right mid block
    dict(cx=3.9, cy=-2.3, w=2.3, d=2.1, h=1.8, taper=0.9, rx=-0.25, yaw=0.1, seed=13),          # low right block
    dict(cx=2.15, cy=-2.85, w=1.2, d=1.2, h=1.3, rx=-0.2, yaw=-0.2, seed=14),                   # tunnel-foot boulder R
    dict(cx=2.85, cy=-3.0, w=1.3, d=1.1, h=0.8, rx=-0.2, yaw=0.25, seed=15),                    # small boulder R
]
# sides and back: the front's terracing carried round as 3 tiers of deep, flat-topped ledges, each tier about 70% the
# height of the one below and set on the peaks' surface (found by raycast toward the mountain centre), so every ledge
# grows out of the slope by the same share of its depth. Tops tilt 5-15 degrees down the slope.
bpy.context.view_layer.update()
PEAK_BVH = BVHTree.FromPolygons([o.matrix_world @ v.co for o in ROCKS for v in o.data.vertices],
                                [[i + sum(len(q.data.vertices) for q in ROCKS[:k]) for i in p.vertices]
                                 for k, o in enumerate(ROCKS) for p in o.data.polygons])
# tier: (z0, height, width, depth, protrusion share, angles in degrees around the centre (0.2, 0.9); 90 = straight back)
TIERS = [(-0.2, 2.3, 4.2, 3.6, 0.34, (40, 72, 105, 138)),
         (1.6, 1.6, 3.2, 3.2, 0.34, (32, 62, 92, 122, 150)),
         (3.0, 1.15, 2.3, 2.7, 0.34, (45, 80, 115, 145)),
         (4.2, 0.85, 1.7, 2.1, 0.34, (60, 100, 135))]
for k, (z0, h, w, d, out, angles) in enumerate(TIERS):
    for i, deg in enumerate(angles):
        r = random.Random(400 + 10 * k + i)
        a = math.radians(deg + r.uniform(-6, 6))
        u = Vector((math.cos(a), math.sin(a), 0))
        zc = z0 + h * 0.5
        hit = PEAK_BVH.ray_cast(Vector((0.2, 0.9, zc)) + u * 14, -u)[0]
        assert hit is not None, f"tier {k} ray at {deg} deg missed the peaks"
        c = hit + u * d * (out - 0.5)
        BLOCKS.append(dict(cx=c.x, cy=c.y, w=w * r.uniform(0.95, 1.2), d=d, h=h * r.uniform(0.85, 1.15), z0=z0 + r.uniform(-0.15, 0.15),
                           taper=r.uniform(0.7, 0.8), bevel=0.82, ch=r.uniform(0.2, 0.3), jit=0.12,
                           rx=r.uniform(-0.26, -0.09), ry=r.uniform(-0.12, 0.12),
                           yaw=a + math.pi / 2 + r.uniform(-0.25, 0.25), seed=400 + 10 * k + i))
for cx, cy, w, h in ((-2.6, 4.1, 1.5, 0.9), (2.9, 4.0, 1.4, 0.8)):  # small boulders only at the foot
    BLOCKS.append(dict(cx=cx, cy=cy, w=w, d=w * 0.85, h=h, z0=-0.1, rx=-0.2, yaw=math.atan2(cy - 0.9, cx - 0.2) + math.pi / 2,
                       seed=int(50 + cx * 10)))
for b in BLOCKS:
    rock(block_pts(**b))

bpy.context.view_layer.update()


# ---------------------------------------------------------------- clouds (round low-poly)
def cloud(lobes, x0, x1, z0, z1, cy, depth, seed, tris=320, grow=1.3):
    """Metaball lobes -> one mesh -> decimate -> flat underside -> fit to concept bbox -> jitter."""
    mb = bpy.data.metaballs.new(f"mb{seed}")
    mb.resolution = mb.render_resolution = 0.08
    mbo = bpy.data.objects.new(f"mb{seed}", mb)
    sc.collection.objects.link(mbo)
    for x, y, z, rad in lobes:
        e = mb.elements.new()
        e.co, e.radius = (x, y, z), rad * grow  # metaball surface sits at ~0.67 radius; overlap so lobes merge
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mbo.evaluated_get(dg))
    bpy.data.objects.remove(mbo)
    tmp = bpy.data.objects.new("tmp_cloud", me)
    sc.collection.objects.link(tmp)
    dec = tmp.modifiers.new("dec", "DECIMATE")
    dec.ratio = min(1.0, tris / max(1, sum(len(p.vertices) - 2 for p in me.polygons)))
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.meshes.remove(me)
    bm = bmesh.new()
    bm.from_mesh(me2)
    bpy.data.meshes.remove(me2)
    zs = [v.co.z for v in bm.verts]
    zf = min(zs) + 0.3 * (max(zs) - min(zs))
    for v in bm.verts:
        v.co.z = max(v.co.z, zf)
    lo = [min(v.co[i] for v in bm.verts) for i in range(3)]
    hi = [max(v.co[i] for v in bm.verts) for i in range(3)]
    r = random.Random(seed)
    for v in bm.verts:
        t = [(v.co[i] - lo[i]) / (hi[i] - lo[i]) for i in range(3)]
        j = 0.035 if t[2] > 0.02 else 0.0
        v.co = Vector((x0 + t[0] * (x1 - x0) + r.uniform(-j, j), cy + (t[1] - 0.5) * depth + r.uniform(-j, j),
                       z0 + t[2] * (z1 - z0) + r.uniform(-j, j) * (1 if t[2] > 0.02 else 0)))
    cleanup(bm, 1e-3)
    return make_obj("cloud", bm, M["cloud"], "clouds", "lowpoly")


# lobe layouts: a big crown lobe, side lobes stepping down, front/back lobes, all on one flat base
# main cloud: off-centre crown puff, smaller puffs stepping down both sides and draping over the slopes
cloud([(0.2, 0, 0.15, 1.0), (-0.8, 0.1, -0.2, 0.72), (-1.6, 0, -0.65, 0.5), (1.45, 0, 0.0, 0.85),
       (2.1, 0.1, -0.45, 0.55), (-0.2, -0.6, -0.4, 0.68), (0.9, -0.65, -0.35, 0.62), (0.3, 0.7, -0.35, 0.66),
       (-1.15, -0.4, -0.75, 0.45), (1.8, -0.4, -0.6, 0.5), (0, 0, -0.75, 0.9), (1.1, 0, -0.7, 0.85)],
      -0.78, 3.49, 6.75, 8.70, 0.4, 2.8, 31, tris=280, grow=1.45)
cloud([(0.1, 0, 0.05, 0.75), (-0.75, 0, -0.25, 0.6), (0.85, 0.1, -0.3, 0.55), (0.1, 0.5, -0.2, 0.55),
       (-0.2, -0.45, -0.3, 0.5), (0.5, -0.4, -0.35, 0.45), (0, 0, -0.6, 0.7)],
      -3.63, -0.75, 5.45, 7.10, 0.6, 2.6, 32, tris=260)
cloud([(0.05, 0, 0, 0.55), (-0.6, 0, -0.15, 0.42), (0.6, 0, -0.18, 0.42), (0.1, 0.3, -0.1, 0.4), (0, -0.2, -0.3, 0.5)],
      1.95, 3.6, 5.3, 6.1, 0.4, 1.5, 33, tris=180)


# ---------------------------------------------------------------- tunnel (MANIFOLD boolean, dark recessed interior)
# concept opening: ~2.1 m wide, 2.55 m tall, straight jambs that kink outward at 1.6 m, slanted shoulders, round top
MOUTH = [(-0.98, 0.04), (0.93, 0.04), (1.1, 1.6), (0.78, 2.3), (0.3, 2.55), (-0.38, 2.55), (-0.85, 2.3), (-1.15, 1.6)]


def world_bbox(ob):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def drop_fragments(bm, keep=1.0, thin=0.5):
    """Delete loose slivers a cut leaves behind: every island but the main one that is shorter than keep or thinner
    than thin (m) - thin wall shards between the tunnel and a neighbouring cut read as debris."""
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
        islands.append(grp)
    if len(islands) < 2:
        return
    islands.sort(key=len, reverse=True)
    for grp in islands[1:]:
        co = [v.co for f in grp for v in f.verts]
        dims = [max(c[i] for c in co) - min(c[i] for c in co) for i in range(3)]
        if max(dims) < keep or min(dims) < thin:
            bmesh.ops.delete(bm, geom=grp, context="FACES")  # faces only: a fragment may share a vertex with the body


def boolean_cut(bm, tag, dark=False):
    """MANIFOLD difference of a closed cutter from every rock it touches; dark=True gives the cut faces the tunnel material."""
    cme = bpy.data.meshes.new("tmp_cutter")
    bm.to_mesh(cme)
    bm.free()
    cutter = bpy.data.objects.new("tmp_cutter", cme)
    sc.collection.objects.link(cutter)
    bpy.context.view_layer.update()
    bvh = BVHTree.FromPolygons([v.co for v in cme.vertices], [p.vertices[:] for p in cme.polygons])
    clo, chi = world_bbox(cutter)
    cut = []
    for ob in ROCKS:
        lo, hi = world_bbox(ob)
        if any(hi[i] < clo[i] or lo[i] > chi[i] for i in range(3)):
            continue
        mw = ob.matrix_world
        obvh = BVHTree.FromPolygons([mw @ v.co for v in ob.data.vertices], [p.vertices[:] for p in ob.data.polygons])
        if not obvh.overlap(bvh):  # bbox overlap only, surfaces never meet: nothing to cut
            continue
        n0 = len(ob.data.vertices)
        mod = ob.modifiers.new(tag, "BOOLEAN")
        mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cutter
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        ob.modifiers.remove(mod)
        old, ob.data = ob.data, me
        me.name = old.name
        bpy.data.meshes.remove(old)
        assert len(me.vertices) != n0, f"{tag}: boolean did nothing on {ob.name}"
        if dark and len(me.materials) < 2:
            me.materials.append(M["tunnel"])
        bm = bmesh.new()
        bm.from_mesh(me)
        # MANIFOLD output is welded and closed; merge/dissolve here pinched thin channel walls into bowties, and
        # triangulating its ngons can rebuild an edge that already exists, so try that and fall back to poking (a fan
        # around a new centre vertex never duplicates an edge). Zero-area slivers are removed once, in finalize().
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        tri = bm.copy()
        tri_ngons(tri)
        if all(e.is_manifold for e in tri.edges):
            bm.free()
            bm = tri
        else:
            tri.free()
            bmesh.ops.poke(bm, faces=ngons)
        drop_fragments(bm)
        assert all(e.is_manifold for e in bm.edges), f"{tag}: non-manifold result on {ob.name}"
        if dark:
            mw = ob.matrix_world
            for f in bm.faces:
                f.material_index = 1 if bvh.find_nearest(mw @ f.calc_center_median())[3] < 2e-3 else 0
        bm.to_mesh(me)
        bm.free()
        cut.append(ob.name)
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(cme)
    assert cut, f"{tag}: cutter touched no rock"
    print("CUT", tag, cut)
    bpy.context.view_layer.update()


def rock_bvh():
    verts, polys = [], []
    for ob in ROCKS:
        mw, off = ob.matrix_world, len(verts)
        verts += [mw @ v.co for v in ob.data.vertices]
        polys += [[off + i for i in p.vertices] for p in ob.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


PRE_TUNNEL_BVH = rock_bvh()
# opening -> narrower, lower back wall ~4 m in; ceiling and floor slope down and away so the tunnel reads deep in gray
rings = []
# full-size section straight through the leaning portal face, then tapering into the dark
for y, sx, sz, dz in ((-4.2, 1.15, 1.06, 0.0), (-1.8, 1.15, 1.06, 0.0), (1.2, 0.8, 0.6, -2.0)):
    rings += [Vector((-0.02 + (x + 0.02) * sx, y, 0.04 + dz + (z - 0.04) * sz)) for x, z in MOUTH]
boolean_cut(hull_bm(rings, 1), "tunnel", dark=True)
BVH = rock_bvh()


def hit_front(x, z, required=True):
    loc, nrm, _, _ = BVH.ray_cast(Vector((x, -30.0, z)), Vector((0, 1, 0)))
    assert loc is not None or not required, f"no rock at x={x} z={z}"
    return loc, nrm


# ---------------------------------------------------------------- glow channels projected onto the rock
def perp(d):
    return Vector((-d.y, d.x))


def strip_rows(path, width, per_m=3.0, miter_cap=1.8):
    """Mitered 2D ribbon (x, z) sampled along the path and raycast from the front.
    Returns rows [(left hit, right hit, normal)] and the first row index of each path segment."""
    p = [Vector(q) for q in path]
    offs = []
    for i in range(len(p)):
        if i == 0:
            n = perp((p[1] - p[0]).normalized())
            offs.append(n * width / 2)
        elif i == len(p) - 1:
            offs.append(perp((p[i] - p[i - 1]).normalized()) * width / 2)
        else:
            n0, n1 = perp((p[i] - p[i - 1]).normalized()), perp((p[i + 1] - p[i]).normalized())
            m = (n0 + n1).normalized()
            offs.append(m * min(miter_cap, 1 / max(1e-3, m.dot(n0))) * width / 2)
    rows, starts = [], []
    for i in range(len(p) - 1):
        starts.append(len(rows))
        n = max(1, round((p[i + 1] - p[i]).length * per_m))
        for k in range(n + (1 if i == len(p) - 2 else 0)):
            t = k / n
            rows.append(((p[i] + offs[i]).lerp(p[i + 1] + offs[i + 1], t), (p[i] - offs[i]).lerp(p[i + 1] - offs[i + 1], t)))
    out = []
    for a, b in rows:
        m = (a + b) / 2
        for s in (1.0, 0.85, 0.7, 0.55, 0.4):  # near the summit the peak is narrower than the bolt: narrow the row onto the rock
            (ha, na), (hb, nb) = hit_front(*m.lerp(a, s), required=False), hit_front(*m.lerp(b, s), required=False)
            if ha is not None and hb is not None:
                break
        assert ha is not None and hb is not None, f"row at {m} is off the rock"
        nrm = (na + nb).normalized()
        if nrm.y > -0.2:  # grazing facet: tilt toward the viewer so the channel stays visible from the front
            nrm = (nrm + Vector((0, -1, 0))).normalized()
        out.append((ha, hb, nrm))
    return out, starts


def section_pts(rows, off, scale):
    return [(ha + hb) / 2 + (ha - hb) / 2 * s * scale + nrm * off for ha, hb, nrm in rows for s in (1, -1)]


def section_tube(rows, top_off, top_scale, bot_off, bot_scale):
    """Closed tube along the rows; trapezoid section scaled about the ribbon centre line."""
    bm = bmesh.new()
    ring = []
    for ha, hb, nrm in rows:
        mid, hv = (ha + hb) / 2, (ha - hb) / 2
        ring.append([bm.verts.new(mid + hv * top_scale + nrm * top_off), bm.verts.new(mid - hv * top_scale + nrm * top_off),
                     bm.verts.new(mid - hv * bot_scale + nrm * bot_off), bm.verts.new(mid + hv * bot_scale + nrm * bot_off)])
    for r0, r1 in zip(ring, ring[1:]):
        for j in range(4):
            bm.faces.new((r0[j], r0[(j + 1) % 4], r1[(j + 1) % 4], r1[j]))
    bm.faces.new(ring[0][::-1])
    bm.faces.new(ring[-1])
    cleanup(bm, 1e-4)
    return bm


# the bolt: summit -> sign as an inset channel (flat floor, steep ~20-degree chamfered walls that hold shadow) filled by a glowing floor plate
BOLT = [(1.02, 6.72), (0.73, 6.37), (1.62, 6.33), (0.92, 5.27), (-0.73, 4.50), (0.27, 4.27), (1.22, 3.75), (1.22, 3.30)]
BOLT_W, DEPTH, SLOPE = 1.15, 0.45, 0.35
ROWS = [("bolt", *strip_rows(BOLT, BOLT_W), BOLT_W)]
# one convex hull per straight segment (a single swept tube folds on itself at the sharp zigzag corners), each pushed
# 6 cm past its joints so neighbours overlap solidly, MANIFOLD-unioned into one cutter, then cut once: sequential cuts
# left sub-millimetre slivers where they met.
for comp, rows, starts, w in ROWS:
    hulls = []
    for i, s0 in enumerate(starts):
        seg = rows[s0:(starts[i + 1] + 1 if i + 1 < len(starts) else len(rows))]
        pts = section_pts(seg, 0.15, (w / 2 + 0.15 * SLOPE) / (w / 2)) + section_pts(seg, -DEPTH, (w / 2 - DEPTH * SLOPE) / (w / 2))
        run = ((seg[-1][0] + seg[-1][1]) - (seg[0][0] + seg[0][1])).normalized() * 0.06
        n = len(pts) // 2  # first half: top section, second half: floor section, both in row order (2 points per row)
        ends = set(range(2)) | set(range(n - 2, n))
        pts = [q - run if (j % n) in {0, 1} else q + run if (j % n) in ends else q for j, q in enumerate(pts)]
        me = bpy.data.meshes.new(f"tmp_hull{i}")
        hb = hull_bm(pts, 1)
        hb.to_mesh(me)
        hb.free()
        hulls.append(bpy.data.objects.new(f"tmp_hull{i}", me))
        sc.collection.objects.link(hulls[-1])
    for h in hulls[1:]:
        mod = hulls[0].modifiers.new("u", "BOOLEAN")
        mod.operation, mod.solver, mod.object = "UNION", "MANIFOLD", h
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ume = bpy.data.meshes.new_from_object(hulls[0].evaluated_get(dg), depsgraph=dg)
    for h in hulls:
        m = h.data
        bpy.data.objects.remove(h)
        bpy.data.meshes.remove(m)
    ub = bmesh.new()
    ub.from_mesh(ume)
    bpy.data.meshes.remove(ume)
    assert all(e.is_manifold for e in ub.edges) and len(ub.faces) > 8 * len(starts), f"{comp} cutter union failed"
    boolean_cut(ub, comp)
for comp, rows, starts, w in ROWS:
    k = (w / 2 - DEPTH * SLOPE) / (w / 2)
    make_obj(comp, section_tube(rows, -DEPTH + 0.04, k * 0.98, -0.6, k * 0.98), M["glow"], "glow", "hard")
BVH = rock_bvh()
# below the sign the bolt splits into two legs: raised, bevelled glow bands from the sign corners down to the ground,
# hugging both sides of the opening (cutting them in left thin rock shards between leg and tunnel). They are projected
# onto the portal face as it was before the tunnel cut: rays at the rim otherwise fall into the tunnel and twist the band.
# Each row is then flattened to face the viewer at its frontmost hit (min over 3 neighbouring rows), so the band reads as
# one clean frame over the jagged blocks; its back runs 1 m into the rock so it never floats over a gap.
BVH = PRE_TUNNEL_BVH
for path in ([(-1.05, 2.66), (-1.72, 1.65), (-1.42, 0.06)], [(1.0, 2.66), (1.67, 1.65), (1.37, 0.06)]):
    rows = strip_rows(path, 0.7)[0]
    ys = [min(a.y, b.y) for a, b, _ in rows]
    ys = [min(ys[max(i - 1, 0):i + 2]) for i in range(len(ys))]
    rows = [(Vector((a.x, y, a.z)), Vector((b.x, y, b.z)), Vector((0, -1, 0))) for (a, b, _), y in zip(rows, ys)]
    make_obj("tunnel_frame", section_tube(rows, 0.22, 0.68, -1.0, 1.0), M["glow"], "glow", "hard")
BVH = rock_bvh()


# ---------------------------------------------------------------- sign (wood, mounted flush on the portal face)
def prism(poly, y0, y1, bevel=0.0, mat_index=0):
    bm = bmesh.new()
    f0 = bm.faces.new([bm.verts.new((x, y0, z)) for x, z in poly])
    ext = bmesh.ops.extrude_face_region(bm, geom=[f0])
    for v in [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co.y = y1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)
    for f in bm.faces:
        f.material_index = mat_index
    cleanup(bm, 1e-5)
    return bm


def scale_poly(poly, s):
    cx = sum(x for x, _ in poly) / len(poly)
    cz = sum(z for _, z in poly) / len(poly)
    return [(cx + (x - cx) * s, cz + (z - cz) * s) for x, z in poly]


# face plane behind the sign from raycasts: back of the sign sits on the frontmost hits
yb = min(hit_front(x, 2.75)[0].y for x in (-1.15, 0.0, 1.1))
yt = min(hit_front(x, 4.15)[0].y for x in (-1.15, 0.0, 1.1))
SIGN_TILT = math.atan2(yt - yb, 1.4)  # lean back to match the face
SIGN_M = Matrix.Translation((0, yb + 0.04, 2.75)) @ Matrix.Rotation(-SIGN_TILT, 4, "X") @ Matrix.Translation((0, 0, -2.75))


def sign_part(component, bm, material, origin=None):
    bm.transform(SIGN_M)
    return make_obj(component, bm, material, "sign", "hard", origin)


# two stacked boards, each a thick dark frame with a raised lighter panel; the lower board is wider than the tunnel
UPPER = [(-1.13, 3.36), (1.07, 3.36), (1.07, 3.95), (-0.03, 4.25), (-1.13, 3.95)]
LOWER = [(-1.33, 2.62), (1.22, 2.62), (1.22, 3.36), (-1.33, 3.36)]
sign_part("sign_board", merged(prism(UPPER, 0.0, -0.22, 0.04, 1), prism(scale_poly(UPPER, 0.84), -0.21, -0.29, 0.02, 0)),
          [M["wood"], M["wood_dark"]])
sign_part("sign_board", merged(prism(LOWER, -0.04, -0.3, 0.04, 1), prism(scale_poly(LOWER, 0.88), -0.29, -0.37, 0.02, 0)),
          [M["wood"], M["wood_dark"]])
for x in (-1.36, 1.25):  # end posts clamping the lower board
    sign_part("sign_post", prism([(x - 0.12, 2.5), (x + 0.12, 2.5), (x + 0.12, 3.48), (x - 0.12, 3.48)], 0.0, -0.4, 0.035),
              M["wood_dark"])
MUSH = [(-0.42, 3.70), (-0.36, 3.82), (-0.24, 3.92), (-0.12, 3.95), (0.0, 3.92), (0.12, 3.82), (0.18, 3.70),
        (-0.04, 3.70), (-0.01, 3.44), (-0.23, 3.44), (-0.20, 3.70)]
sign_part("sign_icon", prism(MUSH, -0.27, -0.39, 0.02), M["cream"])
HOURGLASS = [(-0.87, 3.15), (-0.59, 3.15), (-0.59, 3.10), (-0.70, 2.96), (-0.59, 2.82), (-0.59, 2.77), (-0.87, 2.77),
             (-0.87, 2.82), (-0.76, 2.96), (-0.87, 3.10)]
sign_part("sign_hourglass", prism(HOURGLASS, -0.35, -0.43), M["glow"])
sign_part("sign_dashes", merged(*[prism([(x, 2.93), (x + 0.18, 2.93), (x + 0.18, 3.0), (x, 3.0)], -0.35, -0.42)
                                  for x in (-0.45, -0.17, 0.11, 0.39)]), M["glow"])


def stud(x, z, y0, y1, r=0.055):
    return prism([(x + r * math.cos(a), z + r * math.sin(a)) for a in (math.tau * k / 6 for k in range(6))], y0, y1)


sign_part("sign_rivets", merged(*[stud(x, z, -0.21, -0.29) for x, z in ((-1.02, 3.45), (0.96, 3.45), (-1.02, 3.86), (0.96, 3.86))],
                                *[stud(x, z, -0.39, -0.46) for x, z in ((-1.36, 2.62), (1.25, 2.62), (-1.36, 3.36), (1.25, 3.36))]),
          M["metal"])


# ---------------------------------------------------------------- lanterns (hung from the lower board)
def cyl(n, r0, r1, z0, z1, rot=0.0, mat_index=0):
    bm = bmesh.new()
    a = [rot + math.tau * k / n for k in range(n)]
    lo = [bm.verts.new((r0 * math.cos(t), r0 * math.sin(t), z0)) for t in a]
    hi = [bm.verts.new((r1 * math.cos(t), r1 * math.sin(t), z1)) for t in a]
    for i in range(n):
        bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
    bm.faces.new(lo[::-1])
    bm.faces.new(hi)
    for f in bm.faces:
        f.material_index = mat_index
    cleanup(bm, 1e-5)
    return bm


def lantern(x, z_hang):
    hang = SIGN_M @ Vector((x, -0.17, z_hang))
    bm = merged(cyl(4, 0.03, 0.03, -0.18, 0.0, math.pi / 4),             # hook
                cyl(6, 0.27, 0.08, -0.34, -0.16),                         # roof
                cyl(6, 0.2, 0.2, -0.80, -0.34, mat_index=1),              # glowing glass
                cyl(6, 0.24, 0.22, -0.86, -0.76),                         # lower rim
                cyl(6, 0.24, 0.24, -0.39, -0.31))                         # upper rim
    bm.transform(Matrix.Translation(hang))
    return make_obj("lantern", bm, [M["metal"], M["glow"]], "lanterns", "hard", origin=hang)


lantern(-0.80, 2.62)
lantern(0.70, 2.62)


# ---------------------------------------------------------------- grass tufts (closed thin blades)
def blade(base, ang, h, w, lean):
    """Diamond cross-section blade (watertight), curving out along ang."""
    bm = bmesh.new()
    d = Vector((math.cos(ang), math.sin(ang), 0))
    side = Vector((-d.y, d.x, 0))
    rings = []
    for k in range(4):
        t = k / 4
        c = base + d * (lean * t * t) + Vector((0, 0, h * t))
        ww, th = w * 0.5 * (0.7 + 0.6 * t - t * t), 0.06 * (1 - t)  # leaf profile: broad belly, pointed tip, thick
        rings.append([bm.verts.new(c + side * ww), bm.verts.new(c + d * th), bm.verts.new(c - side * ww), bm.verts.new(c - d * th)])
    tip = bm.verts.new(base + d * lean * 1.1 + Vector((0, 0, h * 1.02)))
    for r0, r1 in zip(rings, rings[1:]):
        for j in range(4):
            bm.faces.new((r0[j], r0[(j + 1) % 4], r1[(j + 1) % 4], r1[j]))
    for j in range(4):
        bm.faces.new((rings[-1][j], rings[-1][(j + 1) % 4], tip))
    bm.faces.new(rings[0][::-1])
    cleanup(bm, 1e-5)
    return bm


def tuft(pos, seed, size=2.0):
    r = random.Random(seed)
    blades = []
    for i in range(4):  # a few short, broad, thick blades curling outward
        a = math.tau * i / 4 + r.uniform(-0.35, 0.35)
        off = Vector((math.cos(a), math.sin(a), 0)) * 0.08 * size
        blades.append(blade(pos + off - Vector((0, 0, 0.05)), a, r.uniform(0.24, 0.36) * size, 0.3 * size, r.uniform(0.16, 0.24) * size))
    return make_obj("grass", merged(*blades), M["grass"], "grass", "lowpoly", origin=pos)


def ledge_point(x, z):
    """Frontmost near-flat ledge top behind the concept point (x, z): tufts sit on shelves, never on cliff faces."""
    hf, _ = hit_front(x, z - 0.2)
    for dx in (0.0, -0.3, 0.3, -0.6, 0.6):
        for k in range(16):
            loc, nrm, _, _ = BVH.ray_cast(Vector((x + dx, hf.y + 0.1 + 0.15 * k, z + 1.0)), Vector((0, 0, -1)))
            if loc is not None and nrm.z > 0.8 and abs(loc.z - z) < 1.2:
                return loc
    raise AssertionError(f"no flat ledge near {x},{z}")


for i, (x, z) in enumerate([(-3.48, 4.55), (-1.28, 5.2), (-3.43, 2.75), (2.77, 3.6), (3.97, 1.75)]):
    tuft(ledge_point(x, z), 60 + i)
for i, x in enumerate((-2.55, 1.95)):  # ground tufts against the foot of the front rocks
    tuft(Vector((x, hit_front(x, 0.15)[0].y - 0.1, 0.0)), 70 + i)


# ---------------------------------------------------------------- finalize
def fix_slivers(me, collapse):
    """Remove zero-area faces left where cuts meet; returns (bmesh, ok) with ok = manifold and sliver-free."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    if collapse:  # sub-millimetre clusters where sequential channel cuts meet: collapse each to a point
        tiny = list({e for f in bm.faces if f.calc_area() < 1e-8 for e in f.edges if e.calc_length() < 3e-3})
        if tiny:
            bmesh.ops.collapse(bm, edges=tiny)
    for _ in range(200):  # needle triangles (a vertex on the opposite edge): merge with the face across the long edge, re-split
        f = next((f for f in bm.faces if f.calc_area() < 1e-8), None)
        if f is None:
            break
        e = max(f.edges, key=lambda e: e.calc_length())
        other = next((g for g in e.link_faces if g is not f), None)
        j = bmesh.utils.face_join([f, other]) if other else None
        if j is None:
            break
        bmesh.ops.triangulate(bm, faces=[j], quad_method="BEAUTY", ngon_method="BEAUTY")
    manifold = all(e.is_manifold for e in bm.edges) and all(v.is_manifold for v in bm.verts)
    return bm, manifold and not any(f.calc_area() < 1e-10 for f in bm.faces)


def finalize():
    bpy.context.view_layer.update()
    for ob in [o for o in sc.objects if o.type == "MESH"]:
        me = ob.data
        if ob.name in {r.name for r in ROCKS}:
            for collapse in (True, False):
                bm, ok = fix_slivers(me, collapse)
                if ok:
                    bm.to_mesh(me)
                    bm.free()
                    break
                bm.free()
            else:
                print("SLIVERS_LEFT", ob.name)  # the audit reports them; mesh left as the boolean made it
        me.shade_smooth()
        a = SHARP[STYLE[ob.name]]
        if a is not None:
            me.set_sharp_from_angle(angle=math.radians(a))
    meshes = [o for o in sc.objects if o.type == "MESH"]
    for o in sc.objects:
        o.select_set(o in meshes)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{P}.blend"))
    tot = 0
    for o in meshes:
        t = sum(len(p.vertices) - 2 for p in o.data.polygons)
        tot += t
        print(f"OBJ {o.name} {t}")
    print("TOTAL_TRIS", tot)


finalize()
