#!/usr/bin/env bash
# usage: run.sh <stage> [sil] [render] [audit] [islands]   (from repo root)
cd D:/VNG/team_art
R=.scratch/gpt-art-distill/runs/thunderpeak_r2
B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
stage=$1; shift
timeout 300 "$B" -b --factory-startup --python $R/build_thunderpeak.py -- $stage 2>&1 | grep -E "Error|Traceback|BUILD|line [0-9]+|assert" || true
for step in "$@"; do
  case $step in
    sil) timeout 300 "$B" -b $R/thunderpeak.blend --python tools/silhouette.py -- thunderpeak .scratch/gpt-art-distill/concepts/thunderpeak.png $R/work/sil 2>&1 | grep -E "SILHOUETTE|Error|Traceback" || true ;;
    render) timeout 300 "$B" -b $R/thunderpeak.blend --python tools/render_views.py -- thunderpeak $R 640 2>&1 | grep -E "Error|Traceback" || true ;;
    audit) timeout 300 "$B" -b $R/thunderpeak.blend --python tools/mesh_audit.py -- $R/work/audit.json 2>&1 | grep -E "Error|Traceback" || true ;;
    islands) timeout 300 "$B" -b $R/thunderpeak.blend --python tools/island_stats.py -- thunderpeak $R/work/islands.json 2>&1 | grep -E "islands:|Error|Traceback" || true ;;
  esac
done
