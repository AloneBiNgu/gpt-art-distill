"""Debug closeup: blender -b mushroom.blend --python closeup.py -- out.png x y z yaw pitch dist"""
import math
import sys

import bpy
from mathutils import Vector

out, x, y, z, yaw, pitch, dist = sys.argv[sys.argv.index("--") + 1:][:7]
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = sc.render.resolution_y = 640
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "MATERIAL"
sc.display.shading.show_cavity = True
cam = bpy.data.objects.new("cc", bpy.data.cameras.new("cc"))
sc.collection.objects.link(cam)
sc.camera = cam
t = Vector((float(x), float(y), float(z)))
yaw, pitch, dist = math.radians(float(yaw)), math.radians(float(pitch)), float(dist)
cam.location = t + dist * Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
