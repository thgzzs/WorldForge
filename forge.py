#!/usr/bin/env python3
"""Build and resume a cloud scene using a versioned JSON recipe."""
import argparse
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent
FILES = ("room.blend","room.glb","room.fbx","summary.json")
BUILTINS = {"desk","chair","shelf","stool","rug","lamp","plant","books"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic_json(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value,indent=2)+"\n")
    temp.replace(path)


def validate(spec):
    if spec.get("version") != 1:
        raise ValueError("Expected scene version 1")
    def numbers(values, count):
        return len(values) == count and all(isinstance(x,(float,int)) and math.isfinite(x) for x in values)
    room = spec["room"]
    dimensions = [room[k] for k in ("width","depth","height")]
    if not numbers(dimensions,3) or not all(2 <= x <= 30 for x in dimensions):
        raise ValueError("Room dimensions must be 2–30 meters")
    seen = {"architecture"}
    for item in spec["items"]:
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}",item["id"]) or item["id"] in seen:
            raise ValueError(f"Invalid or repeated object ID {item['id']}")
        seen.add(item["id"])
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}",item["asset"]):
            raise ValueError(f"Invalid asset name {item['asset']}")
        if not numbers(item["xy"],2) or not numbers([item.get("z",0),item.get("yaw",0)],2):
            raise ValueError(f"Invalid transform {item['id']}")
        if item["asset"] not in BUILTINS and (not numbers([item.get("height")],1) or not 0 < item["height"] < 20):
            raise ValueError(f"External asset {item['asset']} requires height in meters")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--scene",type=Path)
    p.add_argument("--render",action="store_true")
    p.add_argument("--from-blend",type=Path,help="Use an explicitly edited previous revision")
    args = p.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}",args.job):
        p.error("Invalid job name")
    job = ROOT/"runs"/args.job
    job.mkdir(parents=True,exist_ok=True)
    with (job/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        state_path = job/"state.json"
        state = json.loads(state_path.read_text()) if state_path.exists() else {}
        head = state.get("current")
        old = job/head if head else None
        source = args.scene or (old/"scene.json" if old else ROOT/"examples/study.json")
        spec = json.loads(source.read_text())
        validate(spec)
        render = args.render or bool(state.get("render"))
        cache = ROOT/".cache/assets"
        external = sorted({item["asset"] for item in spec["items"]}-BUILTINS)
        signatures = {name:digest((cache/f"{name}.glb").read_bytes()) for name in external}
        code = {f.name:digest(f.read_bytes()) for f in (ROOT/"worldforge"/"build.py",ROOT/"worldforge"/"room.py")}
        recipe = {"spec":spec,"assets":signatures,"code":code,"render":render}
        sig = digest(json.dumps(recipe,sort_keys=True).encode())
        outputs = (*FILES,"preview.png") if render else FILES
        if old and state.get("signature")==sig and not args.from_blend and all((old/x).is_file() for x in outputs):
            print(f"Cached revision {old}")
            return
        revision = f"rev-{state.get('revision',0)+1:04d}"
        out = job/revision
        out.mkdir(exist_ok=True)
        atomic_json(out/"scene.json",spec)
        atomic_json(out/"asset-hashes.json",signatures)
        previous = args.from_blend.resolve() if args.from_blend else old/"room.blend" if old else None
        # Rebuild managed geometry on generator changes. Other edits keep the previous Blender file.
        geometry_code_changed = state.get("room_code") not in (None,code["room.py"])
        if args.from_blend and geometry_code_changed:
            p.error("Apply generator changes in a separate job before importing a hand-edited revision")
        if geometry_code_changed:
            previous = None
        if previous and not previous.is_file():
            previous = None
        with (out/"blender.log").open("w") as log:
            command = [os.environ.get("BLENDER","blender"),"--background","--factory-startup","--disable-autoexec",
                       "--threads",os.environ.get("WORLD_FORGE_THREADS","4"),"--python-exit-code","1",
                       "--python",str(ROOT/"worldforge/build.py"),"--",
                       "--scene",str(out/"scene.json"),"--out",str(out),"--cache",str(cache)]
            if previous:
                command.extend(["--previous",str(previous)])
            if render:
                command.append("--render")
            result = subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
        if result.returncode or any(not (out/x).is_file() or not (out/x).stat().st_size for x in outputs):
            raise SystemExit(f"Blender build failed. Inspect {out/'blender.log'}")
        atomic_json(state_path,{"version":1,"current":revision,"revision":state.get("revision",0)+1,"signature":sig,
                                "room_code":code["room.py"],"assets":signatures,"render":render})
        print(out)


if __name__ == "__main__":
    main()
