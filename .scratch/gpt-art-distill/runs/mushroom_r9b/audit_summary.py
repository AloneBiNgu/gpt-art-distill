"""Print a compact table of the mesh_audit.py report and the delivery gates."""
import json
import sys

d = json.load(open(sys.argv[1]))
tot = 0
GATES = ("ngon", "non_manifold_edges", "non_manifold_verts", "boundary_edges", "loose_verts", "zero_area_faces")
fails = 0
for o in d["meshes"]:
    tot += o["tris_equiv"]
    bad = {k: o[k] for k in GATES if o[k]}
    if not o["uv_layers"]:
        bad["no_uv"] = 1
    if o["parent"] != "mushroom_root":
        bad["parent"] = o["parent"]
    fails += bool(bad)
    print(f"{o['name']:28s} tris {o['tris_equiv']:5d} q{o['quad']:4d} t{o['tri']:4d} isl {o['islands']:2d} sharp {o['sharp_edges']:4d} {bad if bad else ''}")
print("TOTAL tris", tot, "objects", len(d["meshes"]), "objects failing gates", fails)
