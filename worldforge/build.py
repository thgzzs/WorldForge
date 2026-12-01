"""Build one revision using Blender's background Python runtime."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from room import architecture, ASSETS


def point(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z", "Y").to_euler()


def lights(room):
    w,d,h = (room[k] for k in ("width","depth","height"))
    camera_data = bpy.data.cameras.new("Study camera")
    camera = bpy.data.objects.new("Study camera", camera_data)
    bpy.context.scene.collection.objects.link(camera)
    camera.location = (w*1.12,-d*1.32,h*1.76)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = max(w,d)*1.60
    point(camera,(0,0,h*0.39))
    bpy.context.scene.camera = camera
    for name, at, power, size, color in [
        ("Cool window spill",(-w*0.7,-0.5,3.2),750,3.3,(0.78,0.87,1.0)),
        ("Warm ceiling bounce",(0,-d*0.7,4.1),650,4.0,(1.0,0.87,0.7)),
        ("Soft rim",(w*0.5,d*0.32,4.8),820,3.2,(1.0,0.95,0.85)),
    ]:
        data = bpy.data.lights.new(name,"AREA")
        data.energy, data.shape, data.size, data.color = power,"DISK",size,color
        obj = bpy.data.objects.new(name,data)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = at
        point(obj,(0,0,0))


def import_asset(parent, item, filename):
    prior = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(filename))
    objects = set(bpy.data.objects)-prior
    meshes = [obj for obj in objects if obj.type == "MESH"]
    if not meshes:
        raise ValueError(f"{filename} contains no mesh")
    points = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    low, high = (Vector([op(p[axis] for p in points) for axis in range(3)]) for op in (min,max))
    center = Vector(((low.x+high.x)/2,(low.y+high.y)/2,low.z))
    for obj in objects:
        for old in list(obj.users_collection):
            old.objects.unlink(obj)
        parent.users_collection[0].objects.link(obj)
        if obj.parent not in objects:
            obj.parent = parent
            obj.location -= center
    parent.scale = (item["height"]/(high.z-low.z),)*3


def sync_groups(spec, cache, asset_hashes):
    desired = {"architecture": {"room": spec["room"]}}
    desired.update({item["id"]: item for item in spec["items"]})
    def signature(item):
        if item is None:
            return None
        external_hash = asset_hashes.get(item.get("asset"))
        value = {"item":item,"asset_hash":external_hash} if external_hash else item
        return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()

    # Freeze prior group revisions so hand edits in unchanged collections survive.
    for group in list(bpy.data.collections):
        key = group.get("worldforge_id")
        if key is None:
            continue
        sig = signature(desired.get(key))
        if key in desired and sig == group.get("worldforge_signature"):
            del desired[key]
        else:
            for obj in list(group.objects):
                bpy.data.objects.remove(obj,do_unlink=True)
            bpy.data.collections.remove(group)
    for key,item in desired.items():
        group = bpy.data.collections.new(key)
        bpy.context.scene.collection.children.link(group)
        group["worldforge_id"] = key
        group["worldforge_signature"] = signature(item)
        root = bpy.data.objects.new(key,None)
        group.objects.link(root)
        if key == "architecture":
            architecture(root,item["room"])
            continue
        if item["asset"] in ASSETS:
            ASSETS[item["asset"]](root)
        else:
            import_asset(root,item,cache / f"{item['asset']}.glb")
        root.location = (*item["xy"],item.get("z",0))
        root.rotation_euler.z = math.radians(item.get("yaw",0))


def build(args):
    spec = json.loads(args.scene.read_text())
    if args.previous:
        bpy.ops.wm.open_mainfile(filepath=str(args.previous), use_scripts=False)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        lights(spec["room"])
    sync_groups(spec,args.cache,json.loads((args.out/"asset-hashes.json").read_text()))
    scene = bpy.context.scene
    scene.name = "WorldForge Study"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.world = scene.world or bpy.data.worlds.new("Neutral backdrop")
    scene.world.color = (0.18,0.18,0.18)
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 720,600,100
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out/"room.blend"))
    bpy.ops.export_scene.gltf(filepath=str(args.out/"room.glb"), export_format="GLB",
                              export_cameras=False, export_lights=False)
    bpy.ops.export_scene.fbx(filepath=str(args.out/"room.fbx"), object_types={"MESH","EMPTY"},
                             path_mode="COPY", embed_textures=True)
    if args.render:
        scene.render.filepath = str(args.out/"preview.png")
        bpy.ops.render.render(write_still=True)
    meshes = [obj for obj in scene.objects if obj.type == "MESH"]
    if len(meshes) < 1:
        raise RuntimeError("No geometry produced")
    (args.out/"summary.json").write_text(json.dumps({
        "blender": bpy.app.version_string, "background": bpy.app.background,
        "device": scene.cycles.device, "meshes": len(meshes),
        "scene_objects": len(scene.objects), "base_faces": sum(len(obj.data.polygons) for obj in meshes),
    },indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("scene","out","cache"):
        parser.add_argument(f"--{flag}",type=Path,required=True)
    parser.add_argument("--previous",type=Path)
    parser.add_argument("--render",action="store_true")
    build(parser.parse_args(sys.argv[sys.argv.index("--")+1:]))
