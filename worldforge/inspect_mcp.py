"""Run upstream MCP for Blender read handlers locally in Blender's main thread."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

import bpy


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--addon",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--object")
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    spec = importlib.util.spec_from_file_location("worldforge_upstream_blender_mcp",a.addon)
    addon = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = addon
    spec.loader.exec_module(addon)
    bridge = addon.BlenderMCPServer()
    # The background adapter needs only the data handlers. It never registers or starts the server.
    info = bridge.get_scene_info()
    if "error" in info or info["object_count"] != len(bpy.context.scene.objects):
        raise RuntimeError(info)
    report = {"source":"MCP for Blender","scene":info}
    if a.object:
        report["object"] = bridge.get_object_info(a.object)
        if "error" in report["object"]:
            raise RuntimeError(report["object"])
    a.output.write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    main()
