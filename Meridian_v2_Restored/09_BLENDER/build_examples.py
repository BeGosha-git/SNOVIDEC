"""Run with Blender --background --python build_examples.py -- [B00001 B00002 B00003]."""
import hashlib
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "examples"
OUT.mkdir(exist_ok=True)
UP = Vector((0, 0, 1))
TAU = math.tau


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def material(key):
    name = "MAT_" + key
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    for kind, channel in [("basecolor","Base Color"), ("normal","Normal"), ("orm","Roughness")]:
        path = ROOT / "05_MATERIALS" / name / (kind + ".png")
        image = bpy.data.images.load(str(path), check_existing=True)
        image.name = name + "_" + kind
        image.colorspace_settings.name = "sRGB" if kind=="basecolor" else "Non-Color"
        image.pack()
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.label = kind
        if kind=="normal":
            normal = nodes.new("ShaderNodeNormalMap")
            normal.inputs["Strength"].default_value = 0.64
            links.new(tex.outputs["Color"],normal.inputs["Color"])
            links.new(normal.outputs["Normal"],bsdf.inputs[channel])
        elif kind=="orm":
            split = nodes.new("ShaderNodeSeparateColor")
            links.new(tex.outputs["Color"], split.inputs[0])
            links.new(split.outputs[1],bsdf.inputs["Roughness"])
            links.new(split.outputs[2],bsdf.inputs["Metallic"])
            group = bpy.data.node_groups.get("glTF Material Output")
            if group is None:
                group = bpy.data.node_groups.new("glTF Material Output","ShaderNodeTree")
                group.interface.new_socket(name="Occlusion",in_out="INPUT",socket_type="NodeSocketFloat")
            gltf = nodes.new("ShaderNodeGroup")
            gltf.node_tree = group
            links.new(split.outputs[0],gltf.inputs["Occlusion"])
        else:
            links.new(tex.outputs["Color"],bsdf.inputs[channel])
    return mat


class Part:
    def __init__(self, name, key, category="structure"):
        self.name, self.key, self.category = name,key,category
        self.v, self.faces = [], []

    def geom(self, points, faces):
        start = len(self.v)
        self.v.extend(tuple(p) for p in points)
        self.faces.extend(tuple(start+i for i in f) for f in faces)

    def prism(self, xy, zbottom, ztop):
        n = len(xy)
        bottom = [Vector((p[0],p[1],zbottom)) for p in xy]
        top = [Vector((p[0],p[1],ztop)) for p in xy]
        if sum(xy[i][0]*xy[(i+1)%n][1]-xy[(i+1)%n][0]*xy[i][1] for i in range(n))<0:
            bottom.reverse()
            top.reverse()
        self.geom(bottom+top,[tuple(reversed(range(n))),tuple(range(n,2*n))]
                  +[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])

    def beam(self, a, b, width, depth):
        a,b=Vector(a),Vector(b)
        along=(b-a).normalized()
        side=along.cross(UP)
        if side.length<0.01:
            side=Vector((1,0,0))
        side.normalize()
        across=along.cross(side).normalized()*depth*0.5
        side*=width*0.5
        self.geom([p+dx*side+dy*across for p in (a,b) for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]],
                  [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])

    def tube(self,points,radius,n=16,inner=0.0,closed=False):
        pts=[Vector(p) for p in points]
        rings=[]
        radial_axis=None
        for i,p in enumerate(pts):
            before=(p-pts[(i-1)%len(pts) if closed else max(0,i-1)]).normalized()
            after=(pts[(i+1)%len(pts) if closed else min(len(pts)-1,i+1)]-p).normalized()
            direction=(before+after).normalized()
            if radial_axis is None:
                radial_axis=direction.cross(UP)
                if radial_axis.length<0.1:
                    radial_axis=direction.cross(Vector((1,0,0)))
            radial_axis=(radial_axis-direction*radial_axis.dot(direction)).normalized()
            tangent=direction.cross(radial_axis).normalized()
            rings.append([radial_axis*math.cos(j*TAU/n)+tangent*math.sin(j*TAU/n) for j in range(n)])
        verts=[p+r*radius for p,ring in zip(pts,rings) for r in ring]
        faces=[(i*n+j,i*n+(j+1)%n,((i+1)%len(pts))*n+(j+1)%n,((i+1)%len(pts))*n+j)
               for i in range(len(pts) if closed else len(pts)-1) for j in range(n)]
        end=(len(pts)-1)*n
        if inner:
            offset=len(verts)
            verts += [p+r*inner for p,ring in zip(pts,rings) for r in ring]
            faces += [tuple(offset+j for j in reversed(f)) for f in faces[:]]
            for ring in (() if closed else (0,end)):
                for j in range(n):
                    v=ring+j
                    w=ring+(j+1)%n
                    faces.append((v,v+offset,w+offset,w) if ring==0 else (v,w,w+offset,v+offset))
        elif not closed:
            faces += [tuple(reversed(range(n))),tuple(end+i for i in range(n))]
        self.geom(verts,faces)

    def make(self, parent, collection, beveled=True):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.faces)
        mesh.update()
        if beveled and self.category != "collision" and ("Masonry" in self.name or "AnchoredPosts" in self.name or "Footplates" in self.name):
            bm=bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.bevel(bm,geom=list(bm.edges),offset=.014,segments=1,affect="EDGES",clamp_overlap=True)
            bm.to_mesh(mesh)
            bm.free()
            mesh.update()
        uv=mesh.uv_layers.new(name="Metric_2m")
        for face in mesh.polygons:
            ax=max(range(3),key=lambda k:abs(face.normal[k]))
            axes=[(1,2),(0,2),(0,1)][ax]
            for li in face.loop_indices:
                p=mesh.vertices[mesh.loops[li].vertex_index].co
                uv.data[li].uv=(p[axes[0]]/2,p[axes[1]]/2)
        obj=bpy.data.objects.new(self.name,mesh)
        collection.objects.link(obj)
        obj.parent=parent
        obj["category"]=self.category
        obj.data.materials.append(material(self.key))
        return obj


def curved(route,trim=0.4,closed=False):
    if closed:
        sequence=[route[-1]]+route+[route[0]]
        return curved(sequence,trim)[1:-1]
    path=[route[0]]
    for a,b,c in zip(route,route[1:],route[2:]):
        r=min(trim,(b-a).length*.30,(c-b).length*.30)
        start=b+(a-b).normalized()*r
        end=b+(c-b).normalized()*r
        for i in range(9):
            t=i/8
            path.append(start*(1-t)**2+b*(2*t*(1-t))+end*t*t)
    path.append(route[-1])
    return path


def build(bid):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    record_path=ROOT/"Original/Extracted/дома"/(bid+".json")
    record=json.loads(record_path.read_bytes())
    anchor=Vector(record["anchor_xyz"])
    footprint=[Vector((xy[0]-anchor.x,xy[1]-anchor.y,0)) for xy in record["footprint_xy"]]
    rng=random.Random(int(bid[1:]))
    parts=[]
    def part(name,material,category="structure"):
        p=Part(bid+"_"+name,material,category)
        parts.append(p)
        return p
    def P(u,v,z=0):
        a,b,c,d=footprint
        p=a*(1-u)*(1-v)+b*u*(1-v)+c*u*v+d*(1-u)*v
        p.z=z
        return p
    def patch(u,v,U,V):
        return [P(u,v),P(U,v),P(U,V),P(u,V)]
    state=record["state_v2"]
    root=bpy.data.objects.new(bid,None)
    scene.collection.objects.link(root)
    root["anchor_xyz"]=list(anchor)
    root["state_v2"]=state
    root["provenance"]="source footprint and card; reconstructed damage positions"
    lod0=bpy.data.collections.new(bid+"_LOD0")
    scene.collection.children.link(lod0)
    low=bpy.data.collections.new(bid+"_LOD1")
    scene.collection.children.link(low)
    far=bpy.data.collections.new(bid+"_LOD2")
    scene.collection.children.link(far)
    collision_collection=bpy.data.collections.new("Collision")
    scene.collection.children.link(collision_collection)
    foundation=part("F00_Court","STONE_WET")
    foundation.prism(footprint,-.2,0.0)
    fragments=part("F01_FloorFragments","WOOD_DARK")
    layouts=[(.013,.68,.29,.995),(.69,.57,.988,.988),(.37,.006,.60,.17)]
    if bid=="B00001":
        layouts=layouts[:2]
    for n,(u,v,U,V) in enumerate(layouts):
        fragments.prism(patch(u,v,U,V),3.3,3.5)
    intact=bid=="B00003"
    if intact:
        for level in record["floors"][1:]:
            z=level["z_m"]-anchor.z
            fragments.prism(patch(.015,.015,.985,.985),z-.18,z)
        roof=part("Roof_Slate","SLATE")
        z=record["roof"]["base_z_m"]-anchor.z
        ridge=record["roof"]["ridge_z_m"]-anchor.z
        roof.geom([P(0,0,z),P(1,0,z),P(1,1,z),P(0,1,z),P(.5,0,ridge),P(.5,1,ridge)],
                  [(0,4,1),(1,4,5,2),(2,5,3),(3,5,4,0)])
    piers=part("Masonry_Limestone","STONE_LIMESTONE")
    bricks=part("Masonry_ExposedBreaks","BRICK_RED")
    dark=part("Masonry_DampCourse","STONE_WET")
    lintels=part("WindowHeadsAndJoistEnds","WOOD_DARK")
    glazing=part("ExistingFrames","WOOD_PAINTED","detail")
    cills=part("LintelAndSillStone","STONE_LIMESTONE","detail")
    plaster=part("Plaster_SurvivingIslands","PLASTER_DAMP","detail")
    center=P(.5,.5)
    wall_profiles=[[3,4.7,2.1,1.15,3.3,4.8],[3.5,5.9,3.8,2.5,2.8,4.2],
                   [5.1,4.4,3.1,5.7,4.0,4.9],[4.1,2.9,5.2,3.7,4.1,2.1]]
    wall_collisions=[]
    for edge in range(4):
        a,b=footprint[edge],footprint[(edge+1)%4]
        length=(b-a).length
        axis=(b-a).normalized()
        inward=Vector((-axis.y,axis.x,0))
        if (center-a).dot(inward)<0:inward.negate()
        def pos(t,y,z):
            return a+axis*t+inward*y+UP*z
        def profile(t):
            if intact:return record["roof"]["base_z_m"]-anchor.z
            hs=wall_profiles[(edge+(1 if bid=="B00001" else 0))%4]
            v=max(0,min(.99999,t/length))*(len(hs)-1)
            return hs[int(v)]*(1-v%1)+hs[int(v)+1]*(v%1)
        openings=[]
        for opening in record["openings"]:
            if opening["edge"] not in ("front","back"):
                continue
            p=Vector(opening["world_xyz"])-anchor
            side=(p-a).dot(inward)
            mid=(p-a).dot(axis)
            if abs(side)<.52 and 0<mid<length:
                low_z=p.z
                high=low_z+opening["height_m"]
                openings.append((mid-opening["width_m"]*.5,mid+opening["width_m"]*.5,low_z,high,opening["kind"]))
                if intact or (low_z<1 and profile(mid-opening["width_m"]*.5)>high+.10 and profile(mid+opening["width_m"]*.5)>high+.10):
                    lintels.beam(pos(mid-opening["width_m"]*.60,.19,high+.08),pos(mid+opening["width_m"]*.60,.19,high+.08),.30,.16)
                    if opening["kind"]=="window":
                        cills.beam(pos(mid-opening["width_m"]*.57,.10,low_z),pos(mid+opening["width_m"]*.57,.10,low_z),.26,.08)
                        if intact:
                            glazing.beam(pos(mid,.12,low_z),pos(mid,.12,high),.065,.08)
                            glazing.beam(pos(mid-opening["width_m"]*.50,.12,low_z+.60),
                                         pos(mid+opening["width_m"]*.50,.12,low_z+.60),.065,.08)
        course=.34
        for row in range(math.ceil(max(profile(i*length/30) for i in range(31))/course)):
            z=row*course
            cursor=0.012
            while cursor<length-.055:
                width=min(length-.014-cursor, rng.uniform(.42,.92)*(0.70 if row%2 and cursor<.02 else 1))
                if width<=.025:break
                end=cursor+width
                mid=(cursor+end)/2
                if z<profile(mid):
                    segments=[(cursor,end)]
                    for lo,hi,bot,top,_kind in openings:
                        if z+.13>bot and z+.13<top:
                            segments=[(x,y) for l,h in segments for x,y in [(l,min(h,lo)),(max(l,hi),h)] if y-x>.04]
                    for l,h in segments:
                        block=dark if row<2 and rng.random()<.56 else piers
                        if row*course>profile(mid)-.66 and not intact and rng.random()<.36:block=bricks
                        depth=rng.uniform(.32,.43)
                        setback=rng.uniform(.012,.045)
                        block.prism([pos(l,setback,0),pos(h,setback,0),pos(h,depth,0),pos(l,depth,0)],
                                    z+.008,z+course-.010)
                        skin_condition=math.sin((l/length+.16*edge)*8.3)*.78+math.cos(z*.92-.35*edge)*.52
                        if skin_condition>.53 and h-l>.19 and z+.42<profile(mid):
                            lo=z+.009
                            hi=z+course-.009
                            pts=[pos(l+.016,setback-.002,lo+.035),pos(l+.045,setback-.002,lo),
                                 pos(h-.025,setback-.002,lo+.014),pos(h-.012,setback-.002,hi-.06),
                                 pos(h-.044,setback-.002,hi),pos(l+.08,setback-.002,hi-.012),pos(l+.016,setback-.002,hi-.056)]
                            plaster.geom(pts,[tuple(range(len(pts)))])
                cursor=end+.012
        for i in range(6):
            left,right=length*i/6,length*(i+1)/6
            h=min(profile((left+right)*.5),record["roof"]["base_z_m"]-anchor.z)
            wall_collisions.append(([pos(left,.08,0),pos(right,.08,0),pos(right,.31,0),pos(left,.31,0)],0,h))
    for i,(u,v,U,V) in enumerate(layouts):
        for j in range(3):
            s=u+(U-u)*(j+.5)/3
            lintels.beam(P(s,v,3.27),P(s,V,3.27),.16,.23)
    rubble_count=28 if bid=="B00002" else (31 if bid=="B00001" else 7)
    for i in range(rubble_count):
        u=rng.uniform(.06,.94)
        v=rng.choice((rng.uniform(.06,.24),rng.uniform(.73,.93)))
        w=rng.uniform(.12,.43)
        d=rng.uniform(.10,.31)
        z=rng.uniform(.09,.38)
        p=P(u,v)
        rock=part("Rubble_%02d"%(i+1),rng.choice(["STONE_LIMESTONE","STONE_WET","BRICK_RED","WOOD_DARK"]),"rubble")
        if rock.key=="WOOD_DARK":
            delta=Vector((w*1.75,d,0))
            rock.beam(p-delta+UP*z*.6,p+delta+UP*z*.6,d*.85,z)
        else:
            angles=[TAU*(j+rng.uniform(-.10,.10))/7 for j in range(7)]
            bottom=[p+Vector((w*math.cos(a),d*math.sin(a),.008)) for a in angles]
            upper=[p+Vector((w*math.cos(a)*.78,d*math.sin(a)*.73,z*rng.uniform(.59,1))) for a in angles]
            rock.geom(bottom+upper,[tuple(reversed(range(7))),tuple(range(7,14))]+[(j,(j+1)%7,(j+1)%7+7,j+7) for j in range(7)])
    circuit_rows=[]
    if state!="structural_ruin":
        rack=part("Frame_AnchoredPosts","IRON")
        shoes=part("Frame_Footplates","IRON","detail")
        bands=part("Frame_FlangesAndClamps","IRON","fitting")
        bolts=part("Frame_Fasteners","BRASS","detail")
        left_end=.21 if bid=="B00002" else .095
        left_support=.25 if bid=="B00002" else .16
        for u in [left_support,.50,.84]:
            for v in [.49,.90]:
                p=P(u,v)
                shoes.prism([p+Vector((x,y,0)) for x,y in [(-.24,-.24),(.24,-.24),(.24,.24),(-.24,.24)]],0,.13)
                rack.beam(p+UP*.12,p+UP*5.64,.19,.19)
            rack.beam(P(u,.49,5.5),P(u,.90,5.5),.21,.23)
            rack.beam(P(u,.49,4.91),P(u,.56,5.5),.085,.085)
            rack.beam(P(u,.90,4.91),P(u,.83,5.5),.085,.085)
        for v in [.49,.90]:
            rack.beam(P(left_support,v,5.5),P(.84,v,5.5),.19,.21)
        for k in range(6 if bid=="B00002" else 8):
            radius=(.090,.118,.146)[k%3]
            key="IRON" if k%3==0 else "COPPER"
            circuit=part("Circuit_%02d"%(k+1),key,"circuit")
            v=.52+k*.048
            h=5.76+radius
            bottom=.34+k*.115
            route=[P(left_end,v,bottom),P(left_end,v,h),P(.885,v,h),P(.885,v,bottom)]
            rounded=curved(route,.42,closed=True)
            circuit.tube(rounded,radius,n=18,inner=radius*.81,closed=True)
            def world_points(seq):
                return [[round(c,5) for c in p+anchor] for p in seq]
            circuit_rows.append(dict(id=bid+"_T%02d"%(k+1),radius_m=radius,material_id="MAT_"+key,
                line_xyz=world_points(rounded+[rounded[0]]),control_points_xyz=world_points(route+[route[0]]),
                support_xyz=world_points([P(u,v,h) for u in (left_support,.50,.84)]),
                closed=True,operating=False,wall_thickness_m=round(radius*.19,5),elbow_trim_m=.42))
            for u in [left_support,.50,.84]:
                joint=P(u,v,h)
                tangent=(P(.8,v,h)-P(.2,v,h)).normalized()
                bands.tube([joint-tangent*.045,joint+tangent*.045],radius*1.37,n=16,inner=radius*.97)
                for zsign in [-1,1]:
                    off=UP*zsign*radius*1.18
                    bolts.tube([joint+off-tangent*.060,joint+off+tangent*.060],.023,n=6)
                bands.beam(joint-UP*radius,P(u,v,5.49),.073,.085)
            circuit.operating=False
            circuit.radius=radius
    if bid=="B00002":
        basin=part("P00002_AS_SINK","STONE_LIMESTONE","sink")
        p=Vector((618.6214,184.1877,8.3223))-anchor
        angle=math.radians(65.4931)
        ex=Vector((math.cos(angle),math.sin(angle),0))
        ey=Vector((-math.sin(angle),math.cos(angle),0))
        def sinkp(x,y,z):
            return p+ex*x+ey*y+UP*z
        basin.prism([sinkp(x,y,0) for x,y in [(-.25,-.18),(.25,-.18),(.25,.18),(-.25,.18)]],0,.62)
        rings=[]
        for w,d,z in [(.23,.17,.58),(.35,.25,.85),(.30,.2,.85),(.17,.11,.67),(.031,.031,.656),(.031,.031,.60)]:
            rings.append([sinkp(math.copysign(abs(math.cos(j*TAU/32))**.45,math.cos(j*TAU/32))*w,
                                math.copysign(abs(math.sin(j*TAU/32))**.45,math.sin(j*TAU/32))*d,z) for j in range(32)])
        basin.geom(sum(rings,[]),[(i*32+j,i*32+(j+1)%32,(i+1)*32+(j+1)%32,(i+1)*32+j) for i in range(5) for j in range(32)])
        tray=part("AN10_CopperMirror","COPPER","anomaly")
        mid=Vector((621.7312,180.9395,8.7723))-anchor
        theta=math.radians(65.37)
        tangent=Vector((math.cos(theta),math.sin(theta),0))
        normal=Vector((-math.sin(theta),math.cos(theta),0))
        tray.prism([mid+tangent*x+normal*y for x,y in [(-.5,-.030),(.5,-.030),(.5,.030),(-.5,.030)]],mid.z-.35,mid.z+.35)
        for i,x in enumerate((-.26,.20)):
            staple=part("AN10_PhysicalStaple_%d"%(i+1),"BRASS","staple")
            m=mid+tangent*x
            staple.tube(curved([m+normal*.030-UP*.085,m+normal*.075-UP*.085,m+normal*.075+UP*.085,m+normal*.030+UP*.085],.013),.014,n=12)
    objects=[]
    for builder in parts:
        if not builder.faces:continue
        obj=builder.make(root,lod0)
        if hasattr(builder,"radius"):
            obj["radius_m"]=builder.radius
            obj["operating"]=False
            obj["route_provenance"]="reconstructed control points"
        if builder.category=="rubble":
            obj["pose_provenance"]="reconstructed"
        objects.append(obj)
    def duplicate_lod(collection,exclude):
        copies=[]
        for o in objects:
            if o["category"] in exclude:continue
            if "Masonry" in o.name:
                if collection==far:
                    continue
                builder=next(p for p in parts if p.name==o.name)
                dupe=builder.make(root,collection,beveled=False)
            else:
                dupe=o.copy()
                dupe.data=o.data
                collection.objects.link(dupe)
            dupe.name=o.name+"_"+collection.name[-4:]
            copies.append(dupe)
        return copies
    lod1=duplicate_lod(low,{"detail"})
    lod2=duplicate_lod(far,{"detail","rubble","fitting"})
    far_walls=Part(bid+"_RuinedSilhouette_LOD2","STONE_LIMESTONE")
    for xy,z,h in wall_collisions:
        far_walls.prism(xy,z,h)
    lod2.append(far_walls.make(root,far))
    low.hide_render=True
    low.hide_viewport=True
    far.hide_render=True
    far.hide_viewport=True
    col=Part(bid+"_COLLISION","STONE_WET","collision")
    col.prism(footprint,-.25,0)
    for xy,z,h in wall_collisions:
        col.prism(xy,z,h)
    collider=col.make(root,collision_collection)
    collider.display_type="WIRE"
    collision_collection.hide_render=True
    collision_collection.hide_viewport=True
    for o in objects:
        o.select_set(True)
    root.select_set(True)
    bpy.context.view_layer.objects.active=root
    output=OUT/bid
    output.mkdir(exist_ok=True)
    rubble_rows=[]
    for p in parts:
        if p.category!="rubble":continue
        coords=[Vector(v)+anchor for v in p.v]
        lo=[min(v[i] for v in coords) for i in range(3)]
        hi=[max(v[i] for v in coords) for i in range(3)]
        rubble_rows.append(dict(id=bid+"_RUB%03d"%(len(rubble_rows)+1),
            xyz=[round((a+b)/2,5) for a,b in zip(lo,hi)],dimensions_m=[round(b-a,5) for a,b in zip(lo,hi)],
            rotation_deg=0.0,material_id="MAT_"+p.key,world_vertices_xyz=[[round(x,5) for x in v] for v in coords],
            faces=p.faces,geometry_basis="world vertices; xyz is world AABB centre"))
    fragments_data=[dict(id=bid+"_F01_FRAG%02d"%(i+1),floor_id="F01",thickness_m=.20,
                         polygon_top_xyz=[[round(c,5) for c in p+anchor+UP*3.5] for p in patch(*dims)])
                    for i,dims in enumerate(layouts)]
    placement=dict(building_id=bid,coordinate_system="world X east Y north Z up, metres",
        provenance="New reconstructed placement under surviving card constraints",
        pipes=circuit_rows,rubble=rubble_rows,floor_fragments=fragments_data)
    if bid=="B00002":
        placement["anomaly"]=dict(id="AN10",anchor_xyz=[621.7312,180.9395,8.7723],dimensions_m=[1,.12,.7],
            rotation_deg=65.37,physical_staples=2,source="original Astra handoff")
    (output/"placements.json").write_text(json.dumps(placement,ensure_ascii=False,indent=2),"utf8")
    if "--placements-only" in sys.argv:
        return
    bpy.ops.export_scene.gltf(filepath=str(output/(bid+".glb")),export_format="GLB",use_selection=True,
                              export_cameras=False,export_lights=False,export_extras=True)
    # Presentation rig is editable in the blend and excluded from exported GLB.
    lighting=bpy.data.collections.new("Studio")
    scene.collection.children.link(lighting)
    def area(name,power,size,where,target,color):
        lamp=bpy.data.lights.new(name,"AREA")
        lamp.energy=power
        lamp.shape="DISK"
        lamp.size=size
        lamp.color=color
        ob=bpy.data.objects.new(name,lamp)
        lighting.objects.link(ob)
        ob.location=where
        ob.rotation_euler=(target-ob.location).to_track_quat("-Z","Y").to_euler()
    c=P(.5,.5,1.8)
    area("Softbox_Cloud",18000,16,c+Vector((-7,-11,20)),c,(1.0,.90,.77))
    area("Softbox_Sky",12500,14,c+Vector((10,9,15)),c,(.72,.82,1.0))
    scene.world=bpy.data.worlds.new("Overcast")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.45,.50,.55,1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.45
    backdrop=Part("Studio_Ground","STONE_WET")
    backdrop.prism([(-150,-150),(150,-150),(150,150),(-150,150)],-.34,-.27)
    bg=backdrop.make(None,lighting)
    bg.data.materials.clear()
    neutral=bpy.data.materials.new("Studio_ground")
    neutral.diffuse_color=(.12,.13,.115,1)
    bg.data.materials.append(neutral)
    cam_data=bpy.data.cameras.new("Camera")
    camera=bpy.data.objects.new("Camera",cam_data)
    lighting.objects.link(camera)
    scene.camera=camera
    forward=(P(.8,.5)-P(.2,.5)).normalized()
    side=(P(.5,.8)-P(.5,.2)).normalized()
    def view(where,target,lens,ortho=0):
        camera.location=where
        camera.rotation_euler=(target-camera.location).to_track_quat("-Z","Y").to_euler()
        camera.data.type="ORTHO" if ortho else "PERSP"
        camera.data.lens=lens
        if ortho:camera.data.ortho_scale=ortho
    view(c-forward*21-side*23+UP*14,c,46)
    scene.render.engine="CYCLES"
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.render.resolution_x=960
    scene.render.resolution_y=640
    scene.render.resolution_percentage=100
    try:
        prefs=bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type="OPTIX"
        prefs.get_devices()
        enabled=False
        for dev in prefs.devices:
            dev.use=dev.type=="OPTIX"
            enabled |= dev.use
        if enabled:scene.cycles.device="GPU"
    except Exception:pass
    def tri_count(items):
        return sum(sum(len(f.vertices)-2 for f in o.data.polygons) for o in items)
    meta=dict(id=bid,state=state,anchor_xyz=list(anchor),source_card_sha256=digest(ROOT/"Original/Project"/record["source"]),
              source_handoff_sha256=digest(ROOT/"Original/Project/00_HANDOFF/ASTRA_B00002_START_RU.txt"),
              footprints_world_xy=record["footprint_xy"],source_unit="metre; identity local root",
              lod_triangles={k:tri_count(g) for k,g in [("LOD0",objects),("LOD1",lod1),("LOD2",lod2)]},
              surfaces=sorted({o.data.materials[0].name for o in objects}),packed_images=sum(1 for img in bpy.data.images if img.packed_file),
              rubble=rubble_count,collision="foundation and 24 wall proxies; no per-fragment rigid bodies",
              profiles_and_floor_fragment_bounds="new deterministic construction inside confirmed footprint",
              circuit_centerlines_and_rubble_poses="new synthesis; original v2 operation coordinates unavailable",
              authored_shader_effect_AN10="static two physical staples only; dynamic third reflection not implemented")
    with (output/"manifest.json").open("w",encoding="utf8") as f:json.dump(meta,f,ensure_ascii=False,indent=2)
    bpy.ops.wm.save_as_mainfile(filepath=str(output/(bid+".blend")),compress=True)
    if bid=="B00002":
        # Straight pavement is outside building extents; the viewing rig is not an asset.
        details=Vector((618.6214,184.1877,8.3223))-anchor
        plan=P(.5,.5)
        rim=P(.51,.63,5.8)
        shots=[("01_overview",c-forward*26-side*27+UP*17,c+UP*.5,43,0),
               ("02_plan",plan+Vector((0,-.0001,48)),plan,50,55),
               ("03_street",P(.40,-.33,1.65),P(.58,.58,3.4),24,0),
               ("04_sink",details+Vector((.60,-.30,1.95)),details+UP*.51,32,0),
               ("05_frame",rim-forward*2.9-side*2.4+UP*1.8,rim,38,0)]
        for name,eye,target,lens,scale in shots:
            view(eye,target,lens,scale)
            scene.render.filepath=str(output/(name+".png"))
            bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    args=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    bids=[v for v in args if v in ("B00001","B00002","B00003")] or ["B00001","B00002","B00003"]
    for name in bids:
        build(name)
