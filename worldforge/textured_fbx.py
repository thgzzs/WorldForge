"""Convert the joined textured game mesh to FBX with the albedo image embedded."""
import argparse
from pathlib import Path
import sys

import bpy

p=argparse.ArgumentParser()
p.add_argument("source",type=Path)
p.add_argument("output",type=Path)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(a.source.resolve()))
assert any(obj.type=="MESH" and obj.data.uv_layers for obj in bpy.context.scene.objects)
assert any(img.size[0] and img.size[1] for img in bpy.data.images)
bpy.ops.file.pack_all()
bpy.ops.export_scene.fbx(filepath=str(a.output.resolve()),object_types={"MESH","EMPTY"},
                         path_mode="COPY",embed_textures=True)
