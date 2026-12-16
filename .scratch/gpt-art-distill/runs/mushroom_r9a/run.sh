#!/usr/bin/env bash
# usage: run.sh [build] [sil] [audit] [render] [islands]  (run from repo root)
B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
D=.scratch/gpt-art-distill/runs/mushroom_r9a
C=.scratch/gpt-art-distill/concepts/mushroom.png
for step in "$@"; do
  case $step in
    build) "$B" -b --factory-startup --python $D/build_mushroom.py -- "$(realpath $D)/mushroom.blend" 2>&1 | grep -E "BUILD_OK|Error|error|Traceback|assert|line [0-9]+" ;;
    sil) "$B" -b $D/mushroom.blend --python tools/silhouette.py -- mushroom_ $C $D/sil 2>&1 | grep -E "SILHOUETTE|Error|Traceback" ;;
    front) "$B" -b $D/mushroom.blend --python $D/sil_front.py -- mushroom_ $C $D/silf 2>&1 | grep -E "SILHOUETTE|Error|Traceback" ;;
    audit) "$B" -b $D/mushroom.blend --python tools/mesh_audit.py -- $D/audit.json 2>&1 | grep -E "Error|Traceback" ; echo audit done ;;
    render) "$B" -b $D/mushroom.blend --python tools/render_views.py -- mushroom_ $D/renders 640 2>&1 | grep -E "Error|Traceback" ; echo render done ;;
    islands) "$B" -b $D/mushroom.blend --python tools/island_stats.py -- mushroom_ $D/islands.json 2>&1 | grep -E "Error|Traceback" ; echo islands done ;;
  esac
done
