"""Bring a finished build under its tris budget without touching the silhouette much.

Usage: blender -b <file.blend> --python tools/fit_budget.py -- <name_prefix> <budget> <out.blend>
Decimates (collapse) the mesh with the most tris by just enough to fit, with a 1% margin, and saves to
<out.blend>. Never overwrites the source. Exits 1 if the result has non-manifold or zero-area geometry,
so run tools/mesh_audit.py on <out.blend> afterwards anyway.
"""
import os
import sys

import bmesh
import bpy

prefix, budget, out = sys.argv[sys.argv.index("--") + 1:][:3]
budget = int(budget)
out = os.path.abspath(out)
if os.path.normcase(out) == os.path.normcase(os.path.abspath(bpy.data.filepath)):
    sys.exit("out.blend must not be the source file")
os.makedirs(os.path.dirname(out), exist_ok=True)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.name.startswith(prefix)]
if not meshes:
    sys.exit(f"no mesh starts with {prefix!r}")


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


total = sum(tris(o) for o in meshes)
print(f"FIT total {total} budget {budget}")
if total > budget:
    big = max(meshes, key=tris)
    t = tris(big)
    target = t - (total - int(budget * 0.99))
    if target < t * 0.5:
        sys.exit(f"over budget by {total - budget}; cutting {big.name} below half its tris would change the form, fix it in the build")
    m = big.modifiers.new("fit_budget", "DECIMATE")
    m.decimate_type, m.ratio, m.use_collapse_triangulate = "COLLAPSE", target / t, True
    bpy.context.view_layer.objects.active = big
    for o in bpy.context.selected_objects:
        o.select_set(False)
    big.select_set(True)
    bpy.ops.object.modifier_apply(modifier=m.name)
    bm = bmesh.new()
    bm.from_mesh(big.data)
    bad = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary) + sum(1 for f in bm.faces if f.calc_area() < 1e-8)
    bm.free()
    total = sum(tris(o) for o in meshes)
    print(f"FIT {big.name} {t} -> {tris(big)}; total {total}; bad {bad}")
    if bad:
        sys.exit(f"decimating {big.name} left {bad} non-manifold edges or zero-area faces")
    if total > budget:
        sys.exit(f"decimating {big.name} landed at {total}, still over {budget}")
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
print(f"FIT saved {out}")
