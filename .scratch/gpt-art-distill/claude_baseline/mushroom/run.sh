#!/usr/bin/env bash
# usage: run.sh <iteration_dir>   (build, then render the 5 views into <iteration_dir>, then a 3x2 contact sheet)
set -e
cd "$(dirname "$0")"
B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
timeout 300 "$B" -b --factory-startup --python build_mushroom.py 2>&1 | grep -E "tris=|TOTAL|miss|Error|Traceback|line [0-9]" || true
timeout 300 "$B" -b mushroom.blend --python D:/VNG/team_art/tools/render_views.py -- mushroom "$1" 640 2>&1 | grep -E "Error|Traceback" || true
python - "$1" <<'EOF'
import sys
from PIL import Image
d = sys.argv[1]
names = ["front", "side", "back", "34", "34_wire"]
ims = [Image.open(f"{d}/mushroom_{n}.png") for n in names]
sheet = Image.new("RGB", (640 * 3, 640 * 2), (30, 30, 30))
for i, im in enumerate(ims):
    sheet.paste(im, ((i % 3) * 640, (i // 3) * 640))
sheet.save(f"{d}/sheet.png")
EOF
