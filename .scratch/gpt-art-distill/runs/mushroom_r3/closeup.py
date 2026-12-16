"""Close-up clay render: blender -b mushroom.blend --python closeup.py -- out.png x y z yaw pitch dist"""
import math
import sys

import bpy
from mathutils import Vector

out, x, y, z, yaw, pitch, dist = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = sc.render.resolution_y = 640
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "MATERIAL"
sc.display.shading.show_cavity = True
cam = bpy.data.objects.new("cu_cam", bpy.data.cameras.new("cu_cam"))
sc.collection.objects.link(cam)
sc.camera = cam
c = Vector((float(x), float(y), float(z)))
yw, pt, d = math.radians(float(yaw)), math.radians(float(pitch)), float(dist)
cam.location = c + d * Vector((math.sin(yw) * math.cos(pt), -math.cos(yw) * math.cos(pt), math.sin(pt)))
cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
