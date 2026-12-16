import bpy

o = bpy.data.objects["mushroom_cap_01"]
me = o.data
mw = o.matrix_world
for e in me.edges:
    a, b = (mw @ me.vertices[i].co for i in e.vertices)
    c = (a + b) / 2
    if c.x < -4.0 and e.use_edge_sharp:
        print("SHARP", [round(x, 2) for x in a], [round(x, 2) for x in b])
