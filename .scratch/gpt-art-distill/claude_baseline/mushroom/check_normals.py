# blender -b mushroom.blend --python check_normals.py
# closed shells: signed volume > 0 means outward winding; trunk (open): share of shell faces facing away from the axis
import bmesh
import bpy
from mathutils import Vector

for ob in bpy.data.objects:
    if ob.type != "MESH":
        continue
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    vol = bm.calc_volume(signed=True)
    nonman = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    print(f"{ob.name:24s} signed_vol={vol:8.3f} non_manifold_edges={nonman}")

me = bpy.data.objects["mushroom_trunk"].data
shell = [p for p in me.polygons if p.material_index == 0 and p.center.z > 1.6]
out = sum(1 for p in shell if p.normal.dot(Vector((p.center.x, p.center.y, 0))) > 0)
print(f"trunk shell above door: {out}/{len(shell)} outward")
