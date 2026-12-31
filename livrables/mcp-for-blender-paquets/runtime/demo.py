import bpy, math
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
def mat(name, rgb):
    m = bpy.data.materials.new(name); m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*rgb, 1)
    return m
bpy.ops.mesh.primitive_plane_add(size=20); bpy.context.object.data.materials.append(mat("sol", (0.6, 0.55, 0.45)))
bpy.ops.mesh.primitive_monkey_add(location=(0, 0, 1)); bpy.context.object.data.materials.append(mat("or", (0.7, 0.45, 0.08)))
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(45), 0, math.radians(30))); bpy.context.object.data.energy = 4
bpy.ops.object.camera_add(location=(0, -6, 2.5), rotation=(math.radians(76), 0, 0)); bpy.context.scene.camera = bpy.context.object
w = bpy.context.scene.world or bpy.data.worlds.new("w"); bpy.context.scene.world = w
print("objets :", len(bpy.context.scene.objects))
