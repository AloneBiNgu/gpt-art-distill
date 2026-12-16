#!/usr/bin/env bash
# build -> renders -> silhouette -> audit -> island stats, one Blender job at a time
cd D:/VNG/team_art
R=.scratch/gpt-art-distill/runs/mushroom_r3b
B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
timeout 300 "$B" -b --factory-startup --python $R/build_mushroom.py 2>&1 | grep -E "TOTAL|SAVED|Error|Traceback|line [0-9]+|assert" || true
timeout 300 "$B" -b $R/mushroom.blend --python tools/render_views.py -- mushroom $R 640 2>&1 | grep -E "Error|Traceback" || true
timeout 300 "$B" -b $R/mushroom.blend --python tools/silhouette.py -- mushroom .scratch/gpt-art-distill/concepts/mushroom.png $R/sil 2>&1 | grep -oE '"iou": [0-9.]+, "yaw": -?[0-9]+' || true
if [ "$1" = full ]; then
  timeout 300 "$B" -b $R/mushroom.blend --python tools/mesh_audit.py -- $R/sil/audit.json 2>&1 | grep -E "Error|Traceback" || true
  timeout 300 "$B" -b $R/mushroom.blend --python tools/island_stats.py -- mushroom $R/sil/islands.json 2>&1 | grep -E "Error|Traceback" || true
fi
