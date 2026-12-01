"""Procedural geometry for the sample study, run inside Blender."""
import math

import bpy
from mathutils import Vector

PALETTE = {
    "Oak": (0.35, 0.15, 0.055), "Dark oak": (0.13, 0.047, 0.018),
    "Plaster": (0.62, 0.59, 0.47), "Sage plaster": (0.24, 0.34, 0.29),
    "Ivory trim": (0.78, 0.73, 0.60), "Brass": (0.55, 0.29, 0.06),
    "Olive linen": (0.18, 0.27, 0.12), "Rust linen": (0.44, 0.12, 0.065),
    "Cream wool": (0.62, 0.48, 0.30), "Ink blue": (0.05, 0.15, 0.21),
    "Book paper": (0.7, 0.63, 0.48), "Terracotta": (0.42, 0.12, 0.053),
    "Leaf": (0.12, 0.32, 0.083), "Night glass": (0.16, 0.31, 0.43),
}

def material(name):
    found = bpy.data.materials.get(name)
    if found:
        return found
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*PALETTE[name], 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = 0.7 if name != "Brass" else 0.28
    shader.inputs["Metallic"].default_value = 0.7 if name == "Brass" else 0.0
    return mat

def finish(obj, parent, name, mat, bevel=0):
    obj.name = f"{parent.name} · {name}"
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    parent.users_collection[0].objects.link(obj)
    obj.parent = parent
    obj.data.materials.append(material(mat))
    if bevel:
        modifier = obj.modifiers.new("Rounded edges", "BEVEL")
        modifier.width, modifier.segments = bevel, 3
        obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj

def box(parent, name, at, size, mat, bevel=0.012):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    obj = bpy.context.object
    for vertex in obj.data.vertices:
        for axis in range(3):
            vertex.co[axis] *= size[axis]
    return finish(obj, parent, name, mat, bevel)

def mesh(parent, name, vertices, faces, mat):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    data.uv_layers.new()
    obj = bpy.data.objects.new(name, data)
    return finish(obj, parent, name, mat)

def lathe(parent, name, at, profile, mat, sides=24):
    vertices = [(at[0]+r*math.cos(i*math.tau/sides), at[1]+r*math.sin(i*math.tau/sides), at[2]+z)
                for z, r in profile for i in range(sides)]
    faces = [tuple(reversed(range(sides)))]
    for row in range(len(profile)-1):
        for i in range(sides):
            a, b = row*sides+i, row*sides+(i+1)%sides
            faces.append((a, b, b+sides, a+sides))
    faces.append(tuple(range(len(vertices)-sides, len(vertices))))
    obj = mesh(parent, name, vertices, faces, mat)
    for poly in list(obj.data.polygons)[1:-1]:
        poly.use_smooth = True
    return obj

def rod(parent, name, low, high, r1, r2, mat):
    vector = Vector(high)-Vector(low)
    bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=r1, radius2=r2, depth=vector.length,
                                   location=(Vector(high)+Vector(low))/2)
    obj = finish(bpy.context.object, parent, name, mat, 0.003)
    obj.rotation_euler = vector.to_track_quat("Z", "Y").to_euler()
    return obj

def books(parent, at=(0, 0, 0)):
    x,y,z = at
    for i, (width, color) in enumerate([(0.23, "Ink blue"), (0.19, "Rust linen"), (0.14, "Olive linen")]):
        center = (x + (i-1)*0.026, y, z + i*0.033)
        box(parent, "book paper", (center[0], y, center[2]+0.014), (width-0.009,0.138,0.021), "Book paper", 0.002)
        for layer in (0, 0.027):
            box(parent, "book cover", (center[0],y,center[2]+layer), (width,0.15,0.005), color, 0.002)
        box(parent, "book spine", (center[0],y-0.074,center[2]+0.014), (width,0.009,0.029), color, 0.003)

def desk(p):
    box(p, "solid desktop", (0,0,0.735), (1.65,0.74,0.07), "Oak", 0.023)
    for x in (-0.71,0.71):
        for y in (-0.27,0.27):
            rod(p, "tapered leg", (x*1.04,y*1.08,0), (x,y,0.72), 0.024,0.049,"Dark oak")
    for x in (-0.45,0,0.45):
        box(p, "drawer body", (x,0,0.629), (0.427,0.61,0.125), "Dark oak")
        box(p, "drawer front", (x,-0.316,0.632), (0.42,0.034,0.105), "Oak")
        for off in (-0.05,0.05):
            rod(p,"handle mounts",(x+off,-0.353,0.633),(x+off,-0.329,0.633),0.009,0.009,"Brass")
        rod(p,"drawer pull",(x-0.055,-0.355,0.633),(x+0.055,-0.355,0.633),0.007,0.007,"Brass")

def chair(p):
    box(p,"seat frame",(0,0,0.43),(0.62,0.62,0.09),"Dark oak",0.024)
    box(p,"rounded upholstered cushion",(0,-0.02,0.51),(0.56,0.53,0.11),"Olive linen",0.055)
    for x in (-0.245,0.245):
        for y in (-0.235,0.235):
            rod(p,"splayed leg",(x*1.18,y*1.16,0),(x,y,0.45),0.021,0.035,"Oak")
        rod(p,"back upright",(x,0.235,0.44),(x,0.31,0.99),0.032,0.028,"Oak")
        rod(p,"arm support",(x,-0.23,0.44),(x,-0.195,0.685),0.025,0.024,"Oak")
        box(p,"armrest",(x,0,0.69),(0.07,0.55,0.048),"Oak",0.021)
    pad=box(p,"upholstered back",(0,0.254,0.788),(0.50,0.13,0.41),"Olive linen",0.059)
    pad.rotation_euler.x=-0.13
    for x in (-0.12,0.12):
        rod(p,"upholstery button",(x,0.178,0.79),(x,0.193,0.79),0.016,0.016,"Dark oak")

def shelf(p):
    box(p,"back",(0,0.176,1),(1.38,0.035,1.97),"Dark oak")
    for x in (-0.67,0.67):
        box(p,"case side",(x,0,1),(0.06,0.38,2),"Oak")
    for level in (0.12,0.53,0.94,1.35,1.76,2):
        box(p,"shelf",(0,0,level),(1.37,0.4,0.063),"Oak")
    for j, z in enumerate((0.565,0.975,1.385,1.795)):
        for i in range(5):
            height=0.14 + (i*7+j*3)%9*0.008
            x=-0.57+i*0.075
            box(p,"standing book",(x,-0.03,z+height/2),(0.058,0.22,height),("Rust linen","Ink blue","Olive linen")[(i+2*j)%3],0.004)
            box(p,"book spine stripe",(x,-0.142,z+height*0.75),(0.054,0.003,0.012),"Brass",0.001)
        books(p,(0.32,0.01,z))

def stool(p):
    lathe(p,"side table top",(0,0,0),[(0.49,0.245),(0.51,0.27),(0.55,0.27),(0.56,0.25)],"Oak",36)
    for i in range(3):
        t=i*math.tau/3
        rod(p,"angled leg",(0.20*math.cos(t),0.20*math.sin(t),0),(0.13*math.cos(t),0.13*math.sin(t),0.51),0.022,0.031,"Dark oak")

def lamp(p):
    lathe(p,"cast lamp base",(0,0,0),[(0,0.13),(0.022,0.14),(0.05,0.105),(0.062,0.047)],"Brass")
    rod(p,"lamp stem",(0,0,0.06),(0,0,0.43),0.016,0.014,"Brass")
    lathe(p,"pleated linen shade",(0,0,0),[(0.29,0.20),(0.305,0.197),(0.51,0.105),(0.527,0.103)],"Cream wool",32)
    for i in range(32):
        t=i*math.tau/32
        rod(p,"shade pleat",(0.20*math.cos(t),0.20*math.sin(t),0.30),(0.105*math.cos(t),0.105*math.sin(t),0.518),0.003,0.002,"Ivory trim")

def plant(p):
    lathe(p,"terracotta planter",(0,0,0),[(0,0.078),(0.018,0.085),(0.16,0.116),(0.184,0.123),(0.19,0.110)],"Terracotta")
    lathe(p,"potting soil",(0,0,0),[(0.181,0.103),(0.182,0.103)],"Dark oak")
    for i in range(9):
        t=i*2.39996
        r=0.11+(i%3)*0.027
        end=(r*math.cos(t),r*math.sin(t),0.31+(i%4)*0.04)
        rod(p,"leaf stem",(0,0,0.18),end,0.004,0.002,"Leaf")
        out=Vector((math.cos(t),math.sin(t),0.45))
        side=Vector((-math.sin(t),math.cos(t),0))*0.043
        a=Vector(end)
        mid=a+0.06*out
        leaf=mesh(p,"folded leaf",[a,mid+side,mid+Vector((0,0,0.017)),mid-side,a+0.14*out],[(0,1,2),(0,2,3),(1,4,2),(2,4,3)],"Leaf")
        leaf.modifiers.new("Leaf thickness","SOLIDIFY").thickness=0.002

def rug(p):
    box(p,"woven field",(0,0,0.012),(2.65,1.64,0.022),"Cream wool",0.01)
    for x in (-1.22,1.22):
        box(p,"end stripe",(x,0,0.026),(0.11,1.58,0.006),"Rust linen",0.002)
        for i in range(26):
            box(p,"warp fringe",(math.copysign(1.355,x),-0.75+0.06*i,0.011),(0.11,0.013,0.008),"Cream wool",0.003)
    for y in (-0.73,0.73):
        box(p,"border stripe",(0,y,0.026),(2.38,0.034,0.005),"Ink blue",0.001)

ASSETS = {"desk": desk, "chair": chair, "shelf": shelf, "stool": stool, "lamp": lamp, "plant": plant, "rug": rug, "books": books}
FOOTPRINTS = {"desk": (1.65,0.74), "chair": (0.69,0.68), "shelf": (1.4,0.42), "stool": (0.54,0.54)}

def architecture(p, room):
    w,d,h = (room[key] for key in ("width","depth","height"))
    for i in range(round(w/0.18)):
        x = -w/2+(i+0.5)*w/round(w/0.18)
        for j in range(4):
            y = -d/2+(j+0.5)*d/4
            box(p,"oak floor board",(x,y,-0.055),(w/round(w/0.18)-0.004,d/4-0.003,0.11),
                "Oak" if (i*17+j*3)%7 else "Dark oak",0.004)
    box(p,"north plaster wall",(0,d/2+0.09,h/2),(w,0.18,h),"Sage plaster")
    window_width, low, high = min(1.65,d/2), h*0.36, h*0.79
    span = (d-window_width)/2
    for side in (-1,1):
        box(p,"window side wall",(-w/2-0.09,side*(window_width/2+span/2),h/2),(0.18,span,h),"Plaster")
    box(p,"wall below window",(-w/2-0.09,0,low/2),(0.18,window_width,low),"Plaster")
    box(p,"window header",(-w/2-0.09,0,(h+high)/2),(0.18,window_width,h-high),"Plaster")
    for y in (-window_width/2,0,window_width/2):
        box(p,"window muntin",(-w/2,y,(low+high)/2),(0.11,0.05,high-low),"Ivory trim")
    for z in (low,(high+low)/2,high):
        box(p,"window crossbar",(-w/2,0,z),(0.12,window_width,0.052),"Ivory trim")
    box(p,"deep sill",(-w/2+0.05,0,low),(0.33,window_width+0.14,0.055),"Oak")
    for z in (0.08,0.82):
        box(p,"north wall moulding",(0,d/2-0.015,z),(w,0.06,0.08),"Ivory trim",0.008)
        box(p,"west wall moulding",(-w/2+0.015,0,z),(0.06,d,0.08),"Ivory trim",0.008)
    for x in (-0.55,0.2):
        box(p,"framed print",(x,d/2-0.045,1.85),(0.53,0.05,0.65),"Dark oak")
        box(p,"print mat",(x,d/2-0.074,1.85),(0.45,0.008,0.56),"Book paper",0.004)
        box(p,"abstract print",(x,d/2-0.080,1.86),(0.29,0.004,0.42),"Ink blue",0.002)
