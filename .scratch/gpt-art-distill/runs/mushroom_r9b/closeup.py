"""Debug close-up: blender -b mushroom.blend --python closeup.py -- out.png x y z tx ty tz [name_prefix]"""
import sys

import bpy
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
out = a[0]
loc, tgt = Vector(map(float, a[1:4])), Vector(map(float, a[4:7]))
sc = bpy.context.scene
if len(a) > 7:
    for o in sc.objects:
        o.hide_render = o.type == "MESH" and not o.name.startswith(a[7])
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = sc.render.resolution_y = 640
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "SINGLE"
sc.display.shading.show_cavity = True
cam = bpy.data.objects.new("dbg", bpy.data.cameras.new("dbg"))
sc.collection.objects.link(cam)
cam.data.lens = 50
cam.location = loc
cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
sc.camera = cam
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
