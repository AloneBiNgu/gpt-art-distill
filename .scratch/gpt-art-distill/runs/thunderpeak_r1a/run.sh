#!/usr/bin/env bash
# usage: run.sh <stage> [render] [audit]  — one Blender job at a time, from the repo root
cd D:/VNG/team_art || exit 1
R=.scratch/gpt-art-distill/runs/thunderpeak_r1a
B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
"$B" -b --factory-startup --python $R/build_thunderpeak.py -- "$1" 2>&1 | grep -E "^==|Error|Traceback|line [0-9]+" || true
"$B" -b $R/thunderpeak.blend --python tools/silhouette.py -- thunderpeak .scratch/gpt-art-distill/concepts/thunderpeak.png $R/sil 2>&1 | grep -oE '"iou": [0-9.]+, "yaw": -?[0-9]+' || true
python $R/sildiff.py $R/sil
shift
for t in "$@"; do
  case $t in
    render) "$B" -b $R/thunderpeak.blend --python tools/render_views.py -- thunderpeak $R 640 2>&1 | grep -E "Error|Traceback" || true ;;
    audit) "$B" -b $R/thunderpeak.blend --python tools/mesh_audit.py -- $R/audit.json 2>&1 | grep -E "Error|Traceback" || true ;;
  esac
done
