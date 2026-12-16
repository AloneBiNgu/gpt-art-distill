import json
import sys

a = json.load(open(sys.argv[1]))
tot = 0
bad = []
print(f"{'object':28s} tris  tri/quad/ngon isl bnd nmE nmV zero uv")
for m in a["meshes"]:
    tot += m["tris_equiv"]
    print(f"{m['name']:28s} {m['tris_equiv']:5d} {m['tri']}/{m['quad']}/{m['ngon']} {m['islands']:3d} {m['boundary_edges']:3d} "
          f"{m['non_manifold_edges']:3d} {m['non_manifold_verts']:3d} {m['zero_area_faces']:3d} {len(m['uv_layers'])}")
    if m["ngon"] or m["non_manifold_edges"] or m["non_manifold_verts"] or m["zero_area_faces"] or m["boundary_edges"] or not m["uv_layers"]:
        bad.append(m["name"])
print("TOTAL tris", tot, "objects", len(a["meshes"]), "GATE FAIL" if bad else "GATES OK", bad)
print({k: v for k, v in a.items() if k not in ("meshes", "collections", "non_mesh", "file")})
