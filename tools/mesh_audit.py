"""Mesh quality audit for every mesh object in a .blend.

Usage: blender -b <file.blend> --python tools/mesh_audit.py -- [out.json]
Prints one JSON report (stdout, or out.json when given).
"""
import json
import sys

import bmesh
import bpy


def report(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    sides = [len(f.verts) for f in bm.faces]
    seen, islands = set(), 0
    for v in bm.verts:
        if v.index in seen:
            continue
        islands += 1
        stack = [v]
        seen.add(v.index)
        while stack:
            for e in stack.pop().link_edges:
                for o in e.verts:
                    if o.index not in seen:
                        seen.add(o.index)
                        stack.append(o)
    r = {
        "name": obj.name,
        "parent": obj.parent.name if obj.parent else None,
        "collections": [c.name for c in obj.users_collection],
        "dimensions": [round(d, 4) for d in obj.dimensions],
        "modifiers": [f"{m.type}:{m.node_group.name if m.type == 'NODES' and m.node_group else m.name}" for m in obj.modifiers],
        "verts": len(bm.verts),
        "faces": len(sides),
        "tris_equiv": sum(s - 2 for s in sides),
        "tri": sides.count(3),
        "quad": sides.count(4),
        "ngon": sum(1 for s in sides if s > 4),
        "islands": islands,
        # matches Select Non-Manifold: edges = 3+ faces, wire or flipped normals (boundary counted apart); verts = bowtie/multi-fan
        "non_manifold_edges": sum(1 for e in bm.edges if not e.is_boundary and (not e.is_manifold or not e.is_contiguous)),
        "non_manifold_verts": sum(1 for v in bm.verts if v.link_edges and not v.is_manifold),
        "boundary_edges": sum(1 for e in bm.edges if e.is_boundary),
        "loose_verts": sum(1 for v in bm.verts if not v.link_edges),
        "zero_area_faces": sum(1 for f in bm.faces if f.calc_area() < 1e-10),
        "uv_layers": [u.name for u in obj.data.uv_layers],
        "materials": [m.name if m else None for m in obj.data.materials],
        "sharp_edges": sum(1 for e in obj.data.edges if e.use_edge_sharp),
        "smooth_faces": sum(1 for p in obj.data.polygons if p.use_smooth),
        "custom_normals": obj.data.has_custom_normals,
    }
    bm.free()
    return r


meshes = [report(o) for o in bpy.data.objects if o.type == "MESH"]
out = {
    "file": bpy.data.filepath,
    "collections": {c.name: [o.name for o in c.objects] for c in bpy.data.collections},
    "non_mesh": [(o.name, o.type) for o in bpy.data.objects if o.type != "MESH"],
    "meshes": meshes,
}
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
text = json.dumps(out, indent=1)
if argv:
    open(argv[0], "w", encoding="utf-8").write(text)
else:
    print(text)
