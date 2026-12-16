# Rebuild, then silhouette, renders, audit, island stats (one Blender job at a time). Usage: bash check.sh <render_dir_name>
R=.scratch/gpt-art-distill/runs/mushroom_r9b
B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
OUTD=${1:-renders}
(cd $R && "$B" -b --factory-startup --python build_mushroom.py 2>&1 | grep -E "Error|BUILD_OK|Traceback|File \"|Assert" || true)
"$B" -b $R/mushroom.blend --python tools/silhouette.py -- mushroom_ .scratch/gpt-art-distill/concepts/mushroom.png $R/sil 2>&1 | grep -oE '"iou": [0-9.]+, "yaw": -?[0-9]+, "pitch": -?[0-9]+, "iou_front": [0-9.]+' || true
"$B" -b $R/mushroom.blend --python tools/render_views.py -- mushroom_ $R/$OUTD 640 2>&1 | grep -E "Error" || true
"$B" -b $R/mushroom.blend --python tools/mesh_audit.py -- $R/audit.json 2>&1 | grep -E "Error" || true
"$B" -b $R/mushroom.blend --python tools/island_stats.py -- mushroom_ $R/islands.json 2>&1 | grep -E "Error" || true
python $R/audit_summary.py $R/audit.json
