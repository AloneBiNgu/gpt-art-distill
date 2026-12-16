"""Per-island shape stats: how a reference model is built out of pieces.

Usage: blender -b <file.blend> --python tools/island_stats.py -- <name_prefix> <out.json>
Splits every mesh whose name starts with <name_prefix> into connected islands and writes, per island:
world bbox size, centre, tris, verts, faces, quad share, and the mean dihedral angle between faces.
"""
import json
import math
import sys

import bmesh
import bpy

prefix, out = sys.argv[sys.argv.index("--") + 1:][:2]
islands = []
for obj in (o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(prefix)):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bm.faces.ensure_lookup_table()
    seen = set()
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        group, stack = [], [f0]
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            group.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        verts = {v for f in group for v in f.verts}
        co = [v.co for v in verts]
        lo = [min(c[i] for c in co) for i in range(3)]
        hi = [max(c[i] for c in co) for i in range(3)]
        edges = {e for f in group for e in f.edges if len(e.link_faces) == 2}
        angles = [math.degrees(e.calc_face_angle(0.0)) for e in edges]
        islands.append({
            "object": obj.name,
            "size": [round(hi[i] - lo[i], 3) for i in range(3)],
            "center": [round((hi[i] + lo[i]) / 2, 3) for i in range(3)],
            "tris": sum(len(f.verts) - 2 for f in group),
            "verts": len(verts),
            "faces": len(group),
            "quad_share": round(sum(1 for f in group if len(f.verts) == 4) / len(group), 3),
            "mean_dihedral": round(sum(angles) / len(angles), 1) if angles else 0,
            "sharp_share_30": round(sum(1 for a in angles if a > 30) / len(angles), 3) if angles else 0,
        })
    bm.free()
islands.sort(key=lambda r: -r["size"][0] * r["size"][1] * r["size"][2])
json.dump(islands, open(out, "w", encoding="utf-8"), indent=1)
print(f"islands: {len(islands)}")
