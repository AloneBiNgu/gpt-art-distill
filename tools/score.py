"""Combine audit.json, silhouette.json and judge.json of one run into score.json.

Usage: python tools/score.py <run_dir>
run.json: {blend, prefix, concept, min_parts}; min_parts = number of distinct components in the concept
(ThunderPeak: rock body, 3 clouds, lightning bolt, sign, 2 lanterns = 8).
total = 100 * (0.2 G + 0.3 S + 0.5 J); weights fixed by the brief, never tuned.
"""
import json
import os
import sys

TRIS_BUDGET = 8000  # hero building prop

run_dir = sys.argv[1]


def load(name):
    return json.load(open(os.path.join(run_dir, name), encoding="utf-8"))


run, audit, sil, jud = load("run.json"), load("audit.json"), load("silhouette.json"), load("judge.json")
meshes = [m for m in audit["meshes"] if m["name"].startswith(run["prefix"])]
assert meshes, f"no mesh in audit.json starts with {run['prefix']!r}"
total = lambda k: sum(m[k] for m in meshes)  # noqa: E731

gates = {
    "ngon0": total("ngon") == 0,
    "nonmanifold0": total("non_manifold_edges") + total("non_manifold_verts") == 0,
    "zeroarea0": total("zero_area_faces") == 0,
    "tris_budget": total("tris_equiv") <= TRIS_BUDGET,
    "parts_split": len(meshes) >= run["min_parts"],
}
G = sum(gates.values()) / len(gates)
S, J = sil["iou"], jud["J"]
out = {
    "gates": gates,
    "G": G,
    "S": S,
    "J": J,
    "J_judge": jud.get("judge"),
    "J_spread": jud.get("spread"),
    "J_rules": jud["J_rules"],
    "total": round(100 * (0.2 * G + 0.3 * S + 0.5 * J), 2),
}
json.dump(out, open(os.path.join(run_dir, "score.json"), "w", encoding="utf-8"), indent=1)
print(json.dumps({k: out[k] for k in ("gates", "G", "S", "J", "total")}))
