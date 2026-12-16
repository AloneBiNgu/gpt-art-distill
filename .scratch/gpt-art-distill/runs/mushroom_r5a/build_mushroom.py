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
bpy.ops.wm.read_factory_settings(use_empty=True)
rng = random.Random(11)
TAU = math.pi * 2

# ---------------------------------------------------------------- materials / collections
MATS = {}
for name, col, emit in (
    ("cap_red", (0.72, 0.16, 0.11), 0), ("spot_cream", (0.95, 0.88, 0.72), 0), ("stem_cream", (0.92, 0.76, 0.5), 0),
    ("gill_cream", (0.95, 0.82, 0.58), 0), ("tunnel_dark", (0.07, 0.035, 0.02), 0), ("wood_dark", (0.28, 0.16, 0.09), 0),
    ("wood_light", (0.52, 0.32, 0.16), 0), ("metal", (0.22, 0.2, 0.18), 0), ("glow", (1.0, 0.72, 0.3), 4.0),
    ("leaf", (0.42, 0.58, 0.18), 0), ("rock", (0.68, 0.66, 0.6), 0), ("glyph_gold", (0.95, 0.74, 0.2), 1.0),
):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*col, 1)
    bsdf.inputs["Roughness"].default_value = 0.8
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*col, 1)
        bsdf.inputs["Emission Strength"].default_value = emit
    MATS[name] = m

ROOT = bpy.data.objects.new("mushroom_root", None)
bpy.context.scene.collection.objects.link(ROOT)
COLLS = {}


def coll(name):
    if name not in COLLS:
        c = bpy.data.collections.new(f"mushroom_{name}")
        bpy.context.scene.collection.children.link(c)
        COLLS[name] = c
    return COLLS[name]


# "dome": round low-poly planes on the dome only (sharp edges preset in the bmesh), smooth rolled rim
SHARP = {"lowpoly": 20, "hard": 35, "smooth": None, "dome": None}
TRIS = {}


def finish(name, bm, collection, origin, mats, style):
    """Clean the bmesh, move its origin to `origin` (world), link as a child of the root."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    origin = Vector(origin)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-origin)
    sharp = [not e.smooth for e in bm.edges]  # shade_smooth() below clears sharp edges; restore them after
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(MATS[m])
    ob = bpy.data.objects.new(name, me)
    ob.location = origin
    coll(collection).objects.link(ob)
    ob.parent = ROOT
    me.shade_smooth()
    if SHARP[style]:
        me.set_sharp_from_angle(angle=math.radians(SHARP[style]))
    elif style == "dome" and any(sharp):
        me.attributes.new("sharp_edge", "BOOLEAN", "EDGE").data.foreach_set("value", sharp)
    TRIS[name] = sum(len(p.vertices) - 2 for p in me.polygons)
    return ob


def rings(rows, bm=None, mi=0, cyclic=False):
    """Skin consecutive rows of points (a 1-point row is a pole); cyclic joins the last row back to the first."""
    bm = bm or bmesh.new()
    vr = [[bm.verts.new(p) for p in row] for row in rows]
    pairs = list(zip(vr, vr[1:])) + ([(vr[-1], vr[0])] if cyclic else [])
    new = []
    for a, b in pairs:
        if len(a) == 1:
            n = len(b)
            new += [bm.faces.new((a[0], b[(k + 1) % n], b[k])) for k in range(n)]
        elif len(b) == 1:
            n = len(a)
            new += [bm.faces.new((a[k], a[(k + 1) % n], b[0])) for k in range(n)]
        else:
            n = len(a)
            new += [bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])) for k in range(n)]
    for f in new:
        f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=new)
    return bm


def prism(bm, outline, y0, y1, mi, xf):
    """Extrude a convex XZ outline along local Y; xf maps local -> world."""
    front = [bm.verts.new(xf(Vector((x, y0, z)))) for x, z in outline]
    back = [bm.verts.new(xf(Vector((x, y1, z)))) for x, z in outline]
    n = len(outline)
    fs = [bm.faces.new(front), bm.faces.new(back[::-1])]
    fs += [bm.faces.new((front[k], back[k], back[(k + 1) % n], front[(k + 1) % n])) for k in range(n)]
    for f in fs:
        f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def box(bm, lo, hi, mi, xf):
    prism(bm, [(lo[0], lo[2]), (hi[0], lo[2]), (hi[0], hi[2]), (lo[0], hi[2])], lo[1], hi[1], mi, xf)


def frustum(bm, pts, n, mi, xf, phase=0.0):
    """pts: (r, z) from bottom to top; r == 0 is a pole."""
    rows = []
    for r, z in pts:
        if r == 0:
            rows.append([xf(Vector((0, 0, z)))])
        else:
            rows.append([xf(Vector((r * math.cos(TAU * k / n + phase), r * math.sin(TAU * k / n + phase), z))) for k in range(n)])
    rings(rows, bm, mi)


# ---------------------------------------------------------------- caps (round low-poly) + gills (smooth)
# (rho, z above lip in main-cap metres, saddle weight, gets the peak shift)
# rows 0-6: puffy dome with round shoulders (used by Cap.point); then a thick rolled lip that curls down and in
# under the gills; then the hollow underside bowl the gills tuck into
CAP_PROF = [(0, 2.25, 0, 1), (0.22, 2.17, 0, 1), (0.42, 1.98, 0.1, 1), (0.6, 1.74, 0.3, 1), (0.75, 1.46, 0.5, 1),
         (0.87, 1.16, 0.75, 1), (0.95, 0.9, 0.92, 1), (0.985, 0.72, 1, 0), (1.0, 0.54, 1, 0), (1.0, 0.32, 1, 0),
            (0.985, 0.14, 1, 0), (0.95, 0.02, 1, 0), (0.9, 0.0, 1, 0), (0.86, 0.1, 1, 0), (0.84, 0.24, 1, 0),
            (0.6, 0.42, 0.5, 0), (0.3, 0.48, 0, 0), (0, 0.48, 0, 0)]
GILL_IN, GILL_OUT = 0.15, 0.85  # hub stays inside the trunk even with the cap's off-centre roll


class Cap:
    def __init__(self, center, R, D, roll, tilt=0.0, shift=(0.0, 0.0), saddle=0.0, wave=0.0, dip=(0.0, 0.0), n=20, seed=0):
        self.c, self.R, self.sz, self.shift, self.saddle, self.n = Vector(center), R, D / 2.5, shift, saddle, n
        self.wave, self.dip = wave, dip  # dip: (depth, angle deg) of one low spot in the rim
        self.M = Matrix.Rotation(math.radians(roll), 3, "Y") @ Matrix.Rotation(math.radians(tilt), 3, "X")
        r = random.Random(seed)
        self.ph = (r.uniform(0, TAU), r.uniform(0, TAU))

    def local(self, rho, z, w, sh, th):
        Rt = self.R * (1 + 0.035 * math.sin(2 * th + self.ph[0]) + 0.02 * math.sin(3 * th + self.ph[1])
                       + 0.4 * self.dip[0] * max(0.0, math.cos(th - math.radians(self.dip[1]))) ** 2)  # dip side reaches out
        x, y = rho * Rt * math.cos(th), rho * Rt * math.sin(th)
        if sh:  # off-centre peak
            x += self.shift[0] * (1 - rho) ** 1.5
            y += self.shift[1] * (1 - rho) ** 1.5
        # wavy, uneven rim: saddle + 3 lobes + one dip
        dz = (-self.saddle * math.cos(2 * th) + self.wave * math.sin(3 * th + self.ph[1])
              - self.dip[0] * max(0.0, math.cos(th - math.radians(self.dip[1]))) ** 2)
        return Vector((x, y, z * self.sz + w * dz))

    def world(self, v):
        return self.c + self.M @ v

    def mesh(self, jitter):
        rows = []
        for i, (rho, z, w, sh) in enumerate(CAP_PROF):
            if rho == 0:
                rows.append([self.world(self.local(0, z, w, sh, 0))])
                continue
            row = []
            for k in range(self.n):
                th = TAU * (k + rng.uniform(-0.06, 0.06)) / self.n  # slight jitter so the planes vary in size
                v = self.local(rho, z, w, sh, th)
                j = 1 + rng.uniform(-jitter, jitter)
                v.x *= j
                v.y *= j
                v.z += rng.uniform(-jitter, jitter) * self.R * 0.3
                row.append(self.world(v))
            rows.append(row)
        bm = rings(rows)
        # low-poly planes: crease the dome (rows 0-7) at 20 deg; the rolled rim stays smooth (no stair-step bands)
        dome = sum(len(r) for r in rows[:8])
        bm.verts.index_update()
        for e in bm.edges:
            e.smooth = not (e.verts[0].index < dome and e.verts[1].index < dome and e.calc_face_angle(0) > math.radians(20))
        return bm

    def gills(self, pleats):
        """Radial gill fins: top tucked just inside the cap's hollow underside, bottom a straight ~28 deg cone
        from inside the trunk neck out to the lip, so the fan faces a front camera and shows below the rim."""
        ns = pleats * 4
        us = (0.0, 0.5, 0.68, 0.84, 1.0) if pleats > 12 else (0.0, 0.35, 0.7, 1.0)

        def at(u, th, z0, z1, lift):
            rho = GILL_IN + (GILL_OUT - GILL_IN) * u
            v = self.local(rho, z0 + (z1 - z0) * u, u, 0, th)
            v.z += lift
            return v

        def top(u, th):
            rho = GILL_IN + (GILL_OUT - GILL_IN) * u
            # cap underside rows (0.3, 0.48) (0.6, 0.42) (0.85, 0.24), raised 0.05 into the cap
            z = 0.48 if rho <= 0.3 else (0.48 - 0.06 * (rho - 0.3) / 0.3 if rho <= 0.6 else 0.42 - 0.18 * (rho - 0.6) / 0.25)
            return at(u, th, z + 0.05, z + 0.05, 0.0)

        def bottom(u, th):
            return at(u, th, -1.35, 0.02, 0.0)

        # per pleat: groove, blade side, blade centre, blade side -> a rounded blade; widths vary a little
        offs = [rng.uniform(-0.1, 0.1) for _ in range(pleats)]
        # narrow groove, broad blade with a rounded bottom: V cross-sections read as teeth from the back
        ths = [TAU * (k // 4 + offs[k // 4] + (0, 0.18, 0.5, 0.82)[k % 4]) / pleats for k in range(ns)]
        rows = []
        for u in us:
            # grooves shut inside the trunk flare (u < 0.5), open beyond it: open earlier, the tall inner fins read as teeth
            # deep grooves: tall blade walls catch side light and the grooves take cavity shadow, so blades read in clay
            ramp = min(1.0, max(0.0, u - 0.5) / 0.18)
            depth = (1.0 - 0.75 * ramp, 1.0 - 0.2 * ramp, 1.0, 1.0 - 0.2 * ramp)
            row = []
            for k, th in enumerate(ths):
                row.append(self.world(top(u, th).lerp(bottom(u, th), depth[k % 4])))
            rows.append(row)
        rows.append([self.world(top(1.0, th)) for th in ths])
        rows.append([self.world(top(0.0, th)) for th in ths])
        return rings(rows, cyclic=True)

    def point(self, th, rho):
        """Approximate cap-surface point (world) at angle th, radius fraction rho on the dome."""
        for (r0, z0, w0, s0), (r1, z1, w1, s1) in zip(CAP_PROF, CAP_PROF[1:7]):
            if r0 <= rho <= r1:
                t = (rho - r0) / (r1 - r0)
                return self.world(self.local(rho, z0 + (z1 - z0) * t, w0 + (w1 - w0) * t, 1, th))
        raise ValueError(rho)


def spots(cap_bvh, cap, specs, hmax):
    """Raised rounded pads that follow the cap surface. specs: (theta_deg, rho, a, b)."""
    out = []
    for th, rho, a, b in specs:
        p = cap.point(math.radians(th), rho)
        loc, nrm, _, _ = cap_bvh.find_nearest(p)
        t1 = nrm.cross(Vector((0, 0, 1)))
        t1 = t1.normalized() if t1.length > 1e-4 else Vector((1, 0, 0))
        t2 = nrm.cross(t1)
        n = 12 if a > 0.3 else 10
        rows = []
        h = hmax * min(a, b) / 0.6

        def surf(f, k):
            ang = TAU * k / n
            q = loc + t1 * (a * f * math.cos(ang)) + t2 * (b * f * math.sin(ang))
            hit = cap_bvh.ray_cast(q + nrm * 1.0, -nrm, 3.0)
            return hit[0] if hit[0] is not None else q

        rows.append([loc + nrm * h])
        # plump dome that flares out flush into the cap (a soft bevel, no vertical wall)
        for f, hf in ((0.5, 0.94), (0.8, 0.7), (0.97, 0.3), (1.1, 0.02)):
            rows.append([surf(f, k) + nrm * (h * hf) for k in range(n)])
        rows.append([surf(1.1, k) - nrm * 0.06 for k in range(n)])
        rows.append([loc - nrm * 0.08])
        out.append((rings(rows), loc))
    return out


# main cap: centre x from concept fx 0.50, rolled down-left, peak shifted right, saddle rim (front/back higher)
# saddle lifts the front lip (as in the concept, fz 0.66 at the centre) so the gill fan shows
# lip raised and dome lowered: the cap overhangs as a broad, lower dome and the trunk shows ~55% of the height
main = Cap((0.22, 0.0, 3.95), 4.0, 2.55, roll=-9, shift=(0.9, 0.3), saddle=0.32, wave=0.06, n=20, seed=1)
# side mushrooms: left ~60% of the right one and lower; right larger and higher; both lean outward;
# domes about 0.45x their diameter, as in the concept
left = Cap((-2.4, -0.5, 2.0), 0.82, 0.74, roll=-16, saddle=0.04, n=16, seed=2)
right = Cap((2.8, -1.3, 2.4), 1.36, 1.2, roll=8, saddle=0.05, n=16, seed=3)

caps = []
# spots: one dominant (~1/3 of the cap width) top-right, one medium on the left, one medium on the back; one per side cap
for i, (cap, jit, pleats, sp, hmax) in enumerate((
    (main, 0.012, 18, [(-70, 0.5, 1.25, 0.95), (-135, 0.78, 0.7, 0.6), (75, 0.5, 0.8, 0.68)], 0.15),
    (left, 0.015, 8, [(-125, 0.55, 0.26, 0.22)], 0.08),
    (right, 0.015, 9, [(-35, 0.55, 0.36, 0.3)], 0.08),
), start=1):
    bm = cap.mesh(jit)
    bvh = BVHTree.FromBMesh(bm)
    pivot = cap.world(Vector((0, 0, -0.95 * cap.sz)))
    finish(f"mushroom_cap_{i:02d}", bm, "caps", pivot, ["cap_red"], "dome")
    finish(f"mushroom_gills_{i:02d}", cap.gills(pleats), "gills", pivot, ["gill_cream"], "smooth")
    caps.append((cap, bvh, sp, hmax))
si = 1
for cap, bvh, sp, hmax in caps:
    for sbm, loc in spots(bvh, cap, sp, hmax):
        finish(f"mushroom_spot_{si:02d}", sbm, "spots", loc, ["spot_cream"], "smooth")
        si += 1

# ---------------------------------------------------------------- trunk (smooth, concave neck, root buttresses)
# flared base, thick neck (~31% of cap width, as in the concept); the top flares (~1.6x the mid diameter) up into
# the gill fan and ends inside the solid gill hub, so no ledge shows under the tilted cap
TRUNK = [(0, 0.0), (2.62, 0.0), (2.52, 0.3), (2.34, 0.58), (2.1, 0.88), (1.86, 1.18), (1.64, 1.48),
         (1.48, 1.78), (1.37, 2.08), (1.3, 2.45), (1.38, 2.85), (1.62, 3.17), (1.95, 3.39), (1.6, 3.97), (0, 4.02)]
# root ridges: (angle deg, amplitude, angular width rad); each runs the full column from the gills down into a
# flared foot (strongest at the ground), so the flare is made of roots; the two biggest frame the door at -90
# uneven: wide lobes at the front corners, narrower ones at the back
BUTT = [(-130, 0.36, 0.3), (-50, 0.36, 0.28), (-170, 0.3, 0.24), (140, 0.3, 0.16), (95, 0.26, 0.2),
        (50, 0.32, 0.15), (10, 0.27, 0.22), (-15, 0.16, 0.18)]


def trunk_r(z):
    for (r0, z0), (r1, z1) in zip(TRUNK[1:], TRUNK[2:]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return TRUNK[1][0]


NT = 44
rows = []
for r, z in TRUNK:
    if r == 0:
        rows.append([Vector((0, 0, z))])
        continue
    row = []
    fade = min(1.0, max(0.0, (3.39 - z) / 0.6))  # ridges ease out into the smooth flare under the gills
    toe = 1 + 0.8 * max(0.0, 1 - z / 1.2)  # ridges widen into rounded toes at the ground, not star points
    for k in range(NT):
        th = TAU * k / NT
        g = -0.06 * max(0.0, 1 - z / 2.0)  # valleys between the roots sit lower than the ridges
        for ang, amp, wid in BUTT:
            d = (th - math.radians(ang) + math.pi) % TAU - math.pi
            g += amp * math.exp(-(d / (wid * toe)) ** 2) * (0.6 + 0.4 * max(0.0, 1 - z / 2.6) ** 1.3) * fade
        g += 0.05 * math.cos(9 * th + 0.4 * z + 0.5 * math.sin(2 * th)) * fade  # flowing vertical grooves
        rr = r * (1 + g + 0.025 * math.sin(th + 0.5))
        row.append(Vector((rr * math.cos(th), rr * math.sin(th), z)))
    rows.append(row)
tbm = rings(rows)
trunk = finish("mushroom_trunk_01", tbm, "trunk", (0, 0, 0), ["stem_cream"], "smooth")


def arch_cutter(name, hw, top, depth, floor, mat, slant=0.0):
    """slant > 0 pushes the top of the back wall deeper, so the wall faces down and stays dark in clay."""
    spring = top - hw
    outline = [(-hw, floor), (hw, floor)] + [(hw * math.cos(math.pi * i / 16), spring + hw * math.sin(math.pi * i / 16)) for i in range(17)]
    bm = bmesh.new()
    front = [bm.verts.new((x, -4.0, z)) for x, z in outline]
    back = [bm.verts.new((x, -trunk_r(max(z, 0)) + depth + slant * z, z)) for x, z in outline]
    n = len(outline)
    bm.faces.new(front)
    bm.faces.new(back[::-1])
    for k in range(n):
        bm.faces.new((front[k], back[k], back[(k + 1) % n], front[(k + 1) % n]))
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MATS[mat])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


bpy.context.view_layer.update()
# stepped concentric rings narrowing into the dark tunnel; floors step by only 5 mm (rings, no staircase)
for i, (hw, top, depth, floor, mat, slant) in enumerate((
    (1.03, 1.66, 0.25, 0.03, "stem_cream", 0), (0.86, 1.5, 0.55, 0.035, "stem_cream", 0), (0.7, 1.33, 0.9, 0.04, "tunnel_dark", 0),
    (0.56, 1.18, 2.1, 0.045, "tunnel_dark", 0.4),
)):
    cut = arch_cutter(f"cutter_{i}", hw, top, depth, floor, mat, slant)
    bpy.context.view_layer.update()
    before = len(trunk.data.vertices)
    mod = trunk.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", cut
    mod.material_mode = "TRANSFER"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(trunk.evaluated_get(dg))
    trunk.modifiers.remove(mod)
    old = trunk.data
    trunk.data = me
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cut)
    assert len(me.vertices) != before, f"boolean {i} did nothing"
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
me = trunk.data
me.shade_smooth()
TRIS[trunk.name] = sum(len(p.vertices) - 2 for p in me.polygons)


# ---------------------------------------------------------------- side stems (smooth, curved, flared both ends)
def bez(p0, p1, p2, t):
    return p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t * t


def stem(p0, p1, p2, radii, n=12):
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    m = len(radii)
    rows = [[p0 - (bez(p0, p1, p2, 0.05) - p0).normalized() * 0.05]]
    ref = Vector((0, 1, 0))
    for i, r in enumerate(radii):
        t = i / (m - 1)
        c = bez(p0, p1, p2, t)
        tan = (bez(p0, p1, p2, min(1, t + 0.02)) - bez(p0, p1, p2, max(0, t - 0.02))).normalized()
        u = tan.cross(ref).normalized()
        v = tan.cross(u)
        row = []
        for k in range(n):
            a = TAU * k / n
            rr = r * (1 + 0.05 * math.cos(5 * a + i))  # shallow flutes like the main trunk
            row.append(c + (u * math.cos(a) + v * math.sin(a)) * rr)
        rows.append(row)
    rows.append([p2 + (p2 - bez(p0, p1, p2, 0.95)).normalized() * 0.05])
    return rings(rows)


for i, (cap, p0, p1, rad) in enumerate((
    # thick stalks (~40% of cap diameter) leaving the trunk low and sweeping up into the cap
    (left, (-1.0, -0.3, 1.2), (-2.0, -0.45, 1.45), (0.9, 0.62, 0.45, 0.36, 0.32, 0.3, 0.3, 0.33, 0.4)),
    (right, (1.0, -0.5, 1.3), (2.3, -1.05, 1.6), (1.1, 0.8, 0.6, 0.48, 0.42, 0.4, 0.4, 0.45, 0.55)),
), start=1):
    top = cap.world(Vector((0, 0, 0.0)))
    finish(f"mushroom_sidestem_{i:02d}", stem(p0, p1, top, rad), "stems", Vector(p0), ["stem_cream"], "smooth")

# ---------------------------------------------------------------- sign (hard), icons, lanterns
SIGN_O = Vector((0, -1.55, 1.74))
SIGN_M = Matrix.Rotation(math.radians(-18), 3, "X")  # leans back against the sloping trunk


def brackets(bm, zs):
    """Hidden blocks behind a board that bridge the gap to the curved trunk."""
    for sx in (-0.5, 0.5):
        for z0, z1 in zs:
            box(bm, (sx - 0.08, -0.02, z0), (sx + 0.08, 0.45, z1), 1, sxf)


def sxf(v):
    return SIGN_O + SIGN_M @ v


# solid planks (0.16 thick), arched top board with short frame posts, lower board between two thick rails
bm = bmesh.new()
prism(bm, [(-0.72, 0.6), (0.72, 0.6), (0.75, 1.04), (0.45, 1.15), (0.0, 1.2), (-0.45, 1.15), (-0.75, 1.04)], -0.16, 0.0, 0, sxf)
for sx in (-1, 1):
    box(bm, (sx * 0.78 - 0.07, -0.2, 0.56), (sx * 0.78 + 0.07, 0.0, 1.1), 1, sxf)
brackets(bm, ((0.7, 0.95),))
finish("mushroom_sign_01", bm, "sign", SIGN_O, ["wood_dark", "wood_light"], "hard")

bm = bmesh.new()
box(bm, (-0.84, -0.16, 0.0), (0.84, 0.0, 0.56), 0, sxf)
for z0 in (-0.05, 0.47):
    box(bm, (-0.92, -0.24, z0), (0.92, -0.02, z0 + 0.13), 1, sxf)
    for sx in (-1, 1):
        box(bm, (sx * 0.86 - 0.045, -0.28, z0 + 0.02), (sx * 0.86 + 0.045, -0.2, z0 + 0.11), 2, sxf)
brackets(bm, ((0.15, 0.42),))
finish("mushroom_sign_02", bm, "sign", SIGN_O, ["wood_dark", "wood_light", "metal"], "hard")

bm = bmesh.new()
prism(bm, [(-0.17, 0.86), (0.17, 0.86), (0.15, 0.93), (0.09, 0.99), (0.0, 1.01), (-0.09, 0.99), (-0.15, 0.93)], -0.21, -0.14, 0, sxf)
prism(bm, [(-0.05, 0.7), (0.05, 0.7), (0.04, 0.87), (-0.04, 0.87)], -0.2, -0.14, 0, sxf)
finish("mushroom_signicon_01", bm, "sign", sxf(Vector((0, -0.16, 0.7))), ["spot_cream"], "hard")

bm = bmesh.new()
for zb in (0.12, 0.42):
    box(bm, (-0.66, -0.21, zb - 0.02), (-0.5, -0.15, zb + 0.02), 0, sxf)
prism(bm, [(-0.64, 0.4), (-0.52, 0.4), (-0.575, 0.28)], -0.2, -0.15, 0, sxf)
prism(bm, [(-0.575, 0.26), (-0.52, 0.14), (-0.64, 0.14)], -0.2, -0.15, 0, sxf)
for k in range(4):
    x0 = -0.38 + k * 0.28
    box(bm, (x0, -0.2, 0.255), (x0 + 0.18, -0.15, 0.295), 0, sxf)
finish("mushroom_signglyph_01", bm, "sign", sxf(Vector((0, -0.16, 0.12))), ["glyph_gold"], "hard")

LS = 1.3  # lantern scale
for i, sx in enumerate((-0.6, 0.6), start=1):
    hang = sxf(Vector((sx, -0.12, -0.05)))

    def lxf(v, hang=hang):
        return hang + v * LS

    bm = bmesh.new()
    box(bm, (-0.015, -0.015, -0.12), (0.015, 0.015, 0.0), 1, lxf)
    frustum(bm, [(0, -0.23), (0.15, -0.225), (0.05, -0.13), (0, -0.11)], 6, 1, lxf)  # parts overlap, never share a vertex
    frustum(bm, [(0, -0.47), (0.115, -0.47), (0.115, -0.22), (0, -0.22)], 6, 0, lxf)
    frustum(bm, [(0, -0.53), (0.08, -0.53), (0.14, -0.47), (0, -0.46)], 6, 1, lxf)
    for k in range(6):  # corner bars of the frame
        a = TAU * k / 6
        c = Vector((0.11 * math.cos(a), 0.11 * math.sin(a), 0))
        frustum(bm, [(0, -0.47), (0.02, -0.47), (0.02, -0.22), (0, -0.22)], 3, 1, lambda v, c=c: lxf(v + c))
    finish(f"mushroom_lantern_{i:02d}", bm, "lanterns", hang, ["glow", "metal"], "hard")


# ---------------------------------------------------------------- bushes (closed leaves), rocks, tiny mushrooms
def leaf(bm, base, d, up, L, w, th):
    s = d.cross(up).normalized()
    n = s.cross(d).normalized()
    # rounded leaf outline (fraction along, fraction of half-width), tip droops
    side = ((0.35, 1.0), (0.72, 0.75))  # 12-tri leaf
    # folded along the midrib: the edges curl up (+n), the tip droops a little
    pts = [base] + [base + d * (f * L) + s * (q * w) + n * (0.22 * w * q - 0.1 * L * f * f) for f, q in side]
    pts += [base + d * L - n * 0.1 * L] + [base + d * (f * L) - s * (q * w) + n * (0.22 * w * q - 0.1 * L * f * f) for f, q in side[::-1]]
    vs = [bm.verts.new(p) for p in pts]
    t = bm.verts.new(base + d * 0.45 * L + n * th * 0.4)  # centre sits below the curled edges: a cup
    b = bm.verts.new(base + d * 0.45 * L - n * th * 0.5)
    fs = []
    m = len(vs)
    for k in range(m):
        fs.append(bm.faces.new((vs[k], vs[(k + 1) % m], t)))
        fs.append(bm.faces.new((vs[(k + 1) % m], vs[k], b)))
    bmesh.ops.recalc_face_normals(bm, faces=fs)


for i, (c, rb, nl, face) in enumerate((
    # all sit just outside the root toes (inside them only the leaf tips poked out, as flat shards)
    ((-2.8, -0.6, 0.3), 0.62, 7, -150), ((-2.3, -2.55, 0.12), 0.7, 7, -110),
    ((2.8, -0.3, 0.3), 0.62, 7, -30), ((2.3, -2.5, 0.12), 0.75, 7, -70),
), start=1):
    c = Vector(c)
    bm = bmesh.new()
    # round low-poly leafy core: the leaves grow out of a mass, so the clump reads as a bush, not as loose shards
    core = []
    for k in range(20):
        a, e = k * 2.39996, math.asin(-0.4 + 1.4 * (k + 0.5) / 20) * rng.uniform(0.9, 1.0)
        core.append(bm.verts.new(c + rb * Vector((0.75 * math.cos(a) * math.cos(e), 0.75 * math.sin(a) * math.cos(e), 0.7 * math.sin(e) + 0.1))))
    bmesh.ops.convex_hull(bm, input=core)
    for k in range(nl):
        # fan the leaves over the open (away-from-trunk) side, low ring first, then an upper ring
        n0 = int(nl * 0.6)
        upper = k >= n0
        f = (k - n0) / max(1, nl - n0 - 1) if upper else k / max(1, n0 - 1)
        az = math.radians(face) + (f * 2 - 1) * (1.0 if upper else 1.5) + rng.uniform(-0.2, 0.2)
        el = math.radians(rng.uniform(55, 75) if upper else rng.uniform(25, 40))  # rounded mound, not flat cards
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        base = c + Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rb * (0.35 if upper else 0.05)))
        L = rb * rng.uniform(0.95, 1.1)
        # broad, cupped, smooth-shaded leaves: in gray clay they read as a leafy clump, not as shards
        leaf(bm, base, d, Vector((0, 0, 1)), L, L * 0.62, L * 0.14)
    finish(f"mushroom_bush_{i:02d}", bm, "bushes", Vector((c.x, c.y, 0.0 if c.z < 0.5 else c.z)), ["leaf"], "smooth")

for i, (c, sz) in enumerate((((-2.5, -2.25), (0.48, 0.42, 0.42)), ((-1.1, -3.2), (0.3, 0.26, 0.28)),
                             ((1.35, -3.15), (0.5, 0.42, 0.36))), start=1):
    bm = bmesh.new()
    for k in range(22):  # golden-spiral points: an even, rounded pebble instead of a boxy chunk
        a, e = k * 2.39996 + rng.uniform(-0.2, 0.2), math.asin(-0.6 + 1.6 * (k + 0.5) / 22)
        bm.verts.new((c[0] + sz[0] * math.cos(a) * math.cos(e) * rng.uniform(0.85, 1.05),
                      c[1] + sz[1] * math.sin(a) * math.cos(e) * rng.uniform(0.85, 1.05),
                      sz[2] * (0.35 + math.sin(e) * rng.uniform(0.85, 1.0))))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    finish(f"mushroom_rock_{i:02d}", bm, "rocks", (c[0], c[1], 0), ["rock"], "lowpoly")

for i, (x, y, R, top, lean) in enumerate(((-1.9, -2.95, 0.2, 0.48, -12), (-1.45, -3.15, 0.34, 0.78, 8),
                                          (1.9, -3.05, 0.29, 0.64, 10)), start=1):
    base = Vector((x, y, -0.03))
    M = Matrix.Rotation(math.radians(lean), 3, "Y")

    def txf(v, base=base, M=M):
        return base + M @ v

    bm = bmesh.new()
    hs = top - R * 0.75
    frustum(bm, [(0, 0), (R * 0.42, 0), (R * 0.32, hs * 0.5), (R * 0.3, hs), (0, hs + 0.02)], 6, 1, txf)
    frustum(bm, [(0, hs - 0.02), (R * 0.5, hs - 0.03), (R * 0.95, hs + R * 0.05), (R, hs + R * 0.2),
                 (R * 0.85, hs + R * 0.5), (R * 0.45, hs + R * 0.72), (0, top)], 8, 0, txf, phase=0.2)
    finish(f"mushroom_tinyshroom_{i:02d}", bm, "tinyshrooms", base, ["cap_red", "stem_cream"], "lowpoly")

# ---------------------------------------------------------------- UVs, save
bpy.context.view_layer.update()
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
bpy.ops.object.mode_set(mode="OBJECT")

print("TRIS", sum(TRIS.values()), sorted(TRIS.items()))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mushroom.blend"))
