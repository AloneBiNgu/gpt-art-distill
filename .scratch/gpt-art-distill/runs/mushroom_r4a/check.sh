#!/usr/bin/env bash
# Rebuild + all self-checks, one Blender job at a time. Run from the repo root.
B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
O=.scratch/gpt-art-distill/runs/mushroom_r4a
timeout 600 "$B" -b --factory-startup --python $O/build_mushroom.py 2>&1 | grep -E "TOTAL|Error|Traceback|line [0-9]+|Saved" || true
timeout 600 "$B" -b $O/mushroom.blend --python tools/silhouette.py -- mushroom .scratch/gpt-art-distill/concepts/mushroom.png $O/check 2>&1 | grep -E "SILHOUETTE|Error|Traceback" || true
timeout 600 "$B" -b $O/mushroom.blend --python tools/render_views.py -- mushroom $O 640 2>&1 | grep -E "Error|Traceback" || true
timeout 600 "$B" -b $O/mushroom.blend --python tools/mesh_audit.py -- $O/check/audit.json 2>&1 | grep -E "Error|Traceback" || true
timeout 600 "$B" -b $O/mushroom.blend --python tools/island_stats.py -- mushroom $O/check/islands.json 2>&1 | grep -E "Error|Traceback" || true
