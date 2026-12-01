"""Embed the single Kenney atlas in the original binary glTF."""
import json
from pathlib import Path
import struct
import sys

source, atlas, output = map(Path,sys.argv[1:])
data = source.read_bytes()
magic, version, whole, length, kind = struct.unpack_from("<4sIII4s",data)
assert (magic,version,whole,kind)==(b"glTF",2,len(data),b"JSON")
doc=json.loads(data[20:20+length])
binary_type, = struct.unpack_from("<4s",data,24+length)
assert binary_type==b"BIN\0"
binary=data[28+length:]
texture=atlas.read_bytes()
image,=doc["images"]
assert image.pop("uri")=="Textures/colormap.png"
image.update({"mimeType":"image/png","bufferView":len(doc["bufferViews"])})
doc["bufferViews"].append({"buffer":0,"byteOffset":len(binary),"byteLength":len(texture)})
binary+=texture
doc["buffers"][0]["byteLength"]=len(binary)
binary+=b"\0"*(-len(binary)%4)
text=json.dumps(doc,separators=(",",":")).encode()
text+=b" "*(-len(text)%4)
output.write_bytes(struct.pack("<4sIII4s",b"glTF",2,28+len(text)+len(binary),len(text),b"JSON")
                   +text+struct.pack("<I4s",len(binary),b"BIN\0")+binary)
