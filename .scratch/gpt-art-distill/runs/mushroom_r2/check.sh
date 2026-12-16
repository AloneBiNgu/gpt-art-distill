# build + all self-checks, one Blender job at a time. Usage: bash check.sh <iter_dir_name>
cd D:/VNG/team_art
B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
R=.scratch/gpt-art-distill/runs/mushroom_r2
O=$R/${1:-check}
mkdir -p $O
timeout 300 "$B" -b --factory-startup --python $R/build_mushroom.py 2>&1 | grep -E "BUILD|Error|Traceback|File \"D|assert" || true
timeout 300 "$B" -b $R/mushroom.blend --python tools/silhouette.py -- mushroom_ .scratch/gpt-art-distill/concepts/mushroom.png $O 2>&1 | grep -E "SILHOUETTE|Error" || true
timeout 300 "$B" -b $R/mushroom.blend --python tools/mesh_audit.py -- $O/audit.json 2>&1 | grep -E "Error" || true
timeout 300 "$B" -b $R/mushroom.blend --python tools/island_stats.py -- mushroom_ $O/islands.json 2>&1 | grep -E "islands|Error" || true
timeout 300 "$B" -b $R/mushroom.blend --python tools/render_views.py -- mushroom_ $O 640 2>&1 | grep -E "Error" || true
