"""Reimport smoke-test exports in an empty Blender scene."""
import argparse
from pathlib import Path
import sys

import bpy

p=argparse.ArgumentParser()
p.add_argument("files",type=Path,nargs="+")
p.add_argument("--meshes",type=int,required=True)
p.add_argument("--texture-size",type=int)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
for file in a.files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if file.suffix.lower()==".glb":
        bpy.ops.import_scene.gltf(filepath=str(file.resolve()))
    elif file.suffix.lower()==".fbx":
        bpy.ops.import_scene.fbx(filepath=str(file.resolve()))
    else:
        raise ValueError(file)
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    assert len(meshes)==a.meshes and any(o.data.uv_layers for o in meshes),(file,len(meshes))
    if a.texture_size:
        relevant = [node.image for mesh in meshes for mat in mesh.data.materials if mat and mat.use_nodes
                    for node in mat.node_tree.nodes if node.type=="TEX_IMAGE" and node.image]
        assert any(tuple(img.size)==(a.texture_size,a.texture_size) and img.packed_file for img in relevant),file
    print(f"Verified {file.name}: {len(meshes)} mesh(es)")
