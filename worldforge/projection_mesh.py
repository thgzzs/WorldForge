"""Export a disposable non-overlapping UV mesh for Trompe."""
import argparse
from pathlib import Path
import sys

import bpy

p = argparse.ArgumentParser()
p.add_argument("output",type=Path)
args = p.parse_args(sys.argv[sys.argv.index("--")+1:])
bpy.ops.object.select_all(action="DESELECT")
meshes = [obj for obj in bpy.context.view_layer.objects if obj.type == "MESH" and not obj.hide_render]
if not meshes:
    raise ValueError("No visible meshes to unwrap")
for obj in meshes:
    obj.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.convert(target="MESH")
bpy.ops.object.join()
obj = bpy.context.object
obj.name = "WorldForge projection mesh"
matrix = obj.matrix_world.copy()
obj.parent = None
obj.matrix_world = matrix
while obj.data.uv_layers:
    obj.data.uv_layers.remove(obj.data.uv_layers[0])
obj.data.uv_layers.new(name="Projection UV")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=1.1519,island_margin=0.003,margin_method="FRACTION")
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.export_scene.gltf(filepath=str(args.output.resolve()),export_format="GLB",use_selection=True)
