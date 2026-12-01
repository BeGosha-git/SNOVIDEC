"""Reopen each BLEND, import each GLB into an empty scene, and check the handoff."""
import collections
import hashlib
import json
import math
import struct
from pathlib import Path

import bpy
from mathutils import Vector


HERE=Path(__file__).resolve().parent
checks=[]


def require(label,condition):
    if not condition:
        raise ValueError(label)
    checks.append(label)


def file_hash(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def verify(bid):
    folder=HERE/"examples"/bid
    manifest=json.loads((folder/"manifest.json").read_bytes())
    expected=json.loads((folder/"placements.json").read_bytes())
    blend=folder/(bid+".blend")
    glb=folder/(bid+".glb")
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    root=bpy.data.objects[bid]
    require(bid+" root identity",all(abs(root.matrix_world[i][j]-(1 if i==j else 0))<.00001 for i in range(4) for j in range(4)))
    require(bid+" packed textures",all(im.packed_file for im in bpy.data.images if im.source=="FILE"))
    sizes=[]
    for lod in ("LOD0","LOD1","LOD2"):
        coll=bpy.data.collections[bid+"_"+lod]
        tris=sum(len(poly.vertices)-2 for ob in coll.objects for poly in ob.data.polygons)
        require(bid+" "+lod+" triangle count",tris==manifest["lod_triangles"][lod])
        sizes.append(tris)
    require(bid+" decreasing LOD",sizes[0]>sizes[1]>sizes[2]>0)
    require(bid+" collision",len(bpy.data.collections["Collision"].objects)==1)
    base=bpy.data.collections[bid+"_LOD0"].objects
    require(bid+" rubble",len([ob for ob in base if ob.get("category")=="rubble"])==len(expected["rubble"]))
    pipes=sorted([ob for ob in base if ob.get("category")=="circuit"],key=lambda ob:ob.name)
    require(bid+" circuit count",len(pipes)==len(expected["pipes"]))
    anchor=Vector(manifest["anchor_xyz"])
    for pipe,design in zip(pipes,expected["pipes"]):
        label=pipe.name
        edge_uses=collections.Counter(k for face in pipe.data.polygons for k in face.edge_keys)
        require(label+" closed surface",all(v==2 for v in edge_uses.values()))
        require(label+" closed circuit",design["line_xyz"][0]==design["line_xyz"][-1] and design["closed"] and not pipe["operating"])
        require(label+" pipe radius",abs(pipe["radius_m"]-design["radius_m"])<1e-6)
        points=design["line_xyz"][:-1]
        require(label+" sampled route and supports",len(points)*18*2==len(pipe.data.vertices) and len(design["support_xyz"])==3)
        for i,point in enumerate(points):
            ring=[pipe.data.vertices[18*i+j].co for j in range(18)]
            center=sum(ring,Vector((0,0,0)))/18
            if (center+anchor-Vector(point)).length>.0005:
                raise ValueError(label+" wrong centreline")
    if bid=="B00002":
        require(bid+" correct radii",[p["radius_m"] for p in expected["pipes"]]==[.09,.118,.146,.09,.118,.146])
        require(bid+" correct alloys",[p["material_id"] for p in expected["pipes"]]==["MAT_IRON","MAT_COPPER","MAT_COPPER","MAT_IRON","MAT_COPPER","MAT_COPPER"])
        require(bid+" 28 fragments, three F01 patches",len(expected["rubble"])==28 and len(expected["floor_fragments"])==3)
        require(bid+" no upper storeys, roof or stairs",not any("Roof" in o.name or "Stair" in o.name for o in base))
        require(bid+" two physical staples",sum(o.get("category")=="staple" for o in base)==2)
        sink=bpy.data.objects[bid+"_P00002_AS_SINK"]
        original=Vector((618.6214,184.1877,8.3223))
        xaxis=Vector((math.cos(math.radians(65.4931)),math.sin(math.radians(65.4931)),0))
        yaxis=Vector((-xaxis.y,xaxis.x,0))
        local=[v.co+anchor-original for v in sink.data.vertices]
        dims=[max(p.dot(ax) for p in local)-min(p.dot(ax) for p in local) for ax in (xaxis,yaxis,Vector((0,0,1)))]
        require(bid+" basin dimensions",all(abs(got-want)<.001 for got,want in zip(dims,(.70,.50,.85))))
        for pipe in pipes:
            for v in pipe.data.vertices:
                q=v.co+anchor-original
                if abs(q.dot(xaxis))<.35 and abs(q.dot(yaxis))<.25 and 0<q.z<.85:
                    raise ValueError("pipe overlaps retained sink")
        require(bid+" five rendered images",len(list(folder.glob("*.png")))>=5)
        for f in sorted(folder.glob("*.png")):
            header=f.read_bytes()[:24]
            require(f.name+" render dimensions",header.startswith(b"\x89PNG") and struct.unpack(">II",header[16:24])==(960,640))
    raw=glb.read_bytes()
    n=struct.unpack_from("<I",raw,12)[0]
    doc=json.loads(raw[20:20+n])
    require(bid+" GLB under 25 MiB",len(raw)<25*1024*1024)
    require(bid+" images embedded",all("bufferView" in im and "uri" not in im for im in doc["images"]))
    require(bid+" PBR channels",all("normalTexture" in mat and "occlusionTexture" in mat and
            "baseColorTexture" in mat["pbrMetallicRoughness"] and "metallicRoughnessTexture" in mat["pbrMetallicRoughness"]
            for mat in doc["materials"]))
    require(bid+" no studio or duplicate LOD in payload",not any("Studio" in node.get("name","") or "LOD1" in node.get("name","") for node in doc["nodes"]))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    require(bid+" GLB imported",len(meshes)==len(doc["meshes"]))
    require(bid+" UVs after GLB import",all(len(o.data.uv_layers)>=1 for o in meshes))
    require(bid+" import triangles",sum(len(f.vertices)-2 for o in meshes for f in o.data.polygons)==sizes[0])
    output={f.name:{"bytes":f.stat().st_size,"sha256":file_hash(f)} for f in [blend,glb,*sorted(folder.glob("*.png"))]}
    return {"files":output,"lod_triangles":dict(zip(("LOD0","LOD1","LOD2"),sizes)),
            "glb_meshes":len(meshes),"glb_materials":len(doc["materials"]),"glb_images":len(doc["images"])}


summary={b:verify(b) for b in ("B00001","B00002","B00003")}
report={"blender":bpy.app.version_string,"checks_passed":len(checks),"checks":checks,"examples":summary}
(HERE/"verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
print("MERIDIAN_BLENDER_VERIFIED",len(checks))
