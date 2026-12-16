"""Gray-clay turntable views for the self-check loop (Front, Side, Back, 3/4, 3/4 wireframe).

Usage: blender -b <file.blend> --python tools/render_views.py -- <name_prefix> <out_dir> [res]
Renders every mesh object whose name starts with <name_prefix>; other objects are hidden.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

prefix, out_dir, *rest = sys.argv[sys.argv.index("--") + 1:]
res = int(rest[0]) if rest else 640  # the judged renders are 640 px
out_dir = os.path.abspath(out_dir)  # Blender resolves relative render paths against the .blend's drive
os.makedirs(out_dir, exist_ok=True)

sc = bpy.context.scene
targets = [o for o in sc.objects if o.type == "MESH" and o.name.startswith(prefix)]
assert targets, f"no mesh starts with {prefix!r}"
for o in sc.objects:
    o.hide_render = o not in targets

pts = [o.matrix_world @ Vector(c) for o in targets for c in o.bound_box]
lo = Vector(min(p[i] for p in pts) for i in range(3))
hi = Vector(max(p[i] for p in pts) for i in range(3))
center, radius = (lo + hi) / 2, (hi - lo).length / 2

# Force every look setting: a .blend's own world/colour-management (missing world, contrast look) must not change the judge's input.
sc.render.film_transparent = False
sc.world = sc.world or bpy.data.worlds.new("audit_world")
sc.world.color = (0.0509, 0.0509, 0.0509)
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "None"
sc.view_settings.exposure = 0.0
sc.view_settings.gamma = 1.0
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = sc.render.resolution_y = res
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "SINGLE"
sc.display.shading.single_color = (0.7, 0.7, 0.7)
sc.display.shading.show_cavity = True

cam = bpy.data.objects.new("audit_cam", bpy.data.cameras.new("audit_cam"))
sc.collection.objects.link(cam)
cam.data.lens = 50
sc.camera = cam
dist = radius / math.tan(cam.data.angle / 2) * 1.1


def shot(name, yaw_deg, pitch_deg=10):
    yaw, pitch = math.radians(yaw_deg), math.radians(pitch_deg)
    # yaw 0 = looking from -Y (Blender front view)
    cam.location = center + dist * Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(out_dir, f"{prefix}_{name}.png")
    bpy.ops.render.render(write_still=True)


for name, yaw in (("front", 0), ("side", 90), ("back", 180), ("34", 45)):
    shot(name, yaw)

for o in targets:
    w = o.modifiers.new("audit_wire", "WIREFRAME")
    w.thickness = radius * 0.0015 / max(o.matrix_world.to_scale())  # thickness is in local units
    w.use_even_offset = False  # even offset spikes on thin/degenerate triangles
    w.use_replace = True
shot("34_wire", 45)
