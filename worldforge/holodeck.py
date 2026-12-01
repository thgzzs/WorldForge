"""Ground-plane adaptation of AI2 Holodeck floor object constraints and scene format."""
import argparse
import json
import math
from pathlib import Path

FOOTPRINTS = {"desk": (1.65,0.74), "chair": (0.69,0.68), "shelf": (1.4,0.42), "stool": (0.54,0.54)}


def import_scene(source, assets):
    rooms = source["rooms"]
    if len(rooms) != 1:
        raise ValueError("The adapter currently accepts one rectangular room")
    room = rooms[0]
    polygon = {(float(p["x"]), float(p["z"])) for p in room["floorPolygon"]}
    xs, zs = (sorted({p[axis] for p in polygon}) for axis in (0,1))
    if len(xs) != 2 or len(zs) != 2 or polygon != {(x,z) for x in xs for z in zs}:
        raise ValueError("Expected an axis-aligned rectangular Holodeck floorPolygon")
    cx, cz = sum(xs)/2, sum(zs)/2
    spec = {"version":1, "room":{"width":xs[1]-xs[0],"depth":zs[1]-zs[0],
                                "height":source.get("wallHeight",2.9)}, "items":[]}
    if not isinstance(spec["room"]["height"], (int,float)):
        raise ValueError("wallHeight must be a number")
    if source.get("doors") or source.get("windows"):
        print("Holodeck doors and windows are omitted by the cutaway room adapter.")
    for i, obj in enumerate(source.get("objects", [])):
        entry = assets.get(obj["assetId"])
        if entry is None:
            raise ValueError(f"No licensed local asset mapped for {obj['assetId']}")
        if obj.get("children"):
            raise ValueError("Nested Holodeck object hierarchies require an explicit flat plan")
        p,r = obj["position"],obj.get("rotation",{})
        if r.get("x",0) or r.get("z",0):
            raise ValueError("Only Holodeck yaw is supported")
        spec["items"].append({"id":f"holodeck-{i:02d}", "asset":entry["asset"],
                              "xy":[round(p["x"]-cx,5),round(cz-p["z"],5)],
                              "z":round(p["y"]-entry["origin_to_floor"],5),"yaw":r.get("y",0),
                              **({"height":entry["height"]} if "height" in entry else {})})
    return spec


def overlap(a,b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def solve(plan):
    room = plan["room"]
    w,d = room["width"],room["depth"]
    if not all(isinstance(v,(float,int)) and math.isfinite(v) and 2 <= v <= 12 for v in (w,d)):
        raise ValueError("Solver supports rooms between 2 and 12 meters per side")
    requests = plan["requests"]
    if len(requests) > 12 or len({o["id"] for o in requests}) != len(requests):
        raise ValueError("Use at most 12 distinct floor objects")
    items = []
    used = {}
    blocked = [tuple(a) for a in plan.get("keep_clear", [])]
    for req in requests:
        asset = req["asset"]
        width,depth = FOOTPRINTS[asset]
        anchor = req.get("anchor","middle")
        if anchor not in {"edge","middle"}:
            raise ValueError(f"Unknown placement constraint {anchor}")
        target = used.get(req.get("near"))
        if req.get("near") and not target:
            raise ValueError(f"{req['id']} references an object which must be placed earlier")
        if req.get("face_to") and not target:
            raise ValueError("face_to requires a near target")
        choices = []
        for ix in range(1,round(w/0.15)):
            for iy in range(1,round(d/0.15)):
                x,y = round(-w/2+ix*0.15,4),round(-d/2+iy*0.15,4)
                for yaw in (0,90,180,270):
                    dx,dy = (width/2,depth/2) if yaw%180==0 else (depth/2,width/2)
                    rect = (x-dx-0.06,y-dy-0.06,x+dx+0.06,y+dy+0.06)
                    edge = min(rect[0]+w/2,rect[1]+d/2,w/2-rect[2],d/2-rect[3])
                    if edge < 0 or any(overlap(rect,b) for b in blocked):
                        continue
                    score = edge if anchor=="edge" else math.hypot(x,y)
                    if target:
                        vx,vy = target["xy"][0]-x,target["xy"][1]-y
                        distance = math.hypot(vx,vy)
                        score += 2.5*abs(distance-req.get("distance",0.9))
                        if req.get("face_to") and distance:
                            angle = math.radians(yaw)
                            score += 0.65*(1-(math.sin(angle)*vx-math.cos(angle)*vy)/distance)
                    choices.append((score,x,y,yaw,rect))
        if not choices:
            raise ValueError(f"No collision-free placement found for {req['id']}")
        _,x,y,yaw,rect = min(choices)
        item = {"id":req["id"],"asset":asset,"xy":[x,y],"yaw":yaw}
        items.append(item)
        used[req["id"]] = item
        blocked.append(rect)
    items.extend(plan.get("decor",[]))
    return {"version":1,"room":room,"items":items}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode",choices=["solve","import"])
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--asset-map",type=Path)
    a = p.parse_args()
    source = json.loads(a.source.read_text())
    if a.mode=="import" and not a.asset_map:
        p.error("Import requires --asset-map")
    result = solve(source) if a.mode=="solve" else import_scene(source,json.loads(a.asset_map.read_text()))
    a.output.write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":
    main()
