"""Build the production world from relative Blender libraries and surveyed XYZ positions."""
import bisect
import json
import math
from pathlib import Path
import bpy
from mathutils import Vector, geometry

ROOT=Path(__file__).resolve().parents[1]
WORLD=ROOT/'world'
def read(name):return json.loads((WORLD/'survey'/name).read_bytes())
def group(name):
    c=bpy.data.collections.new(name);bpy.context.scene.collection.children.link(c);return c
def geometry_object(name,points,faces,material,collection,scale=2.,uvs=None):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(points,[],faces);mesh.update()
    if material:mesh.materials.append(material)
    uv=mesh.uv_layers.new(name='Проекция по метру')
    for poly in mesh.polygons:
        n=poly.normal;axis=max(range(3),key=lambda j:abs(n[j]))
        for li in poly.loop_indices:
            vi=mesh.loops[li].vertex_index;x,y,z=points[vi]
            uv.data[li].uv=uvs[vi] if uvs else (y/scale if axis==0 else x/scale,(y if axis==2 else z)/scale)
    ob=bpy.data.objects.new(name,mesh);collection.objects.link(ob);return ob
def link_collections(file,names):
    with bpy.data.libraries.load(str(file),link=True,relative=True) as (src,dst):
        selected=[n for n in src.collections if names(n)];dst.collections=selected
    return {c.name:c for c in dst.collections if c}
def instance(c,point,angle,owner,label):
    ob=bpy.data.objects.new(label,None);ob.instance_type='COLLECTION';ob.instance_collection=c
    ob.empty_display_size=.22;ob.location=point;ob.rotation_euler.z=angle;owner.objects.link(ob);return ob

def ribbon(vertices,faces,a,b,side,w0,w1,z0,z1):
    offset=len(vertices)
    vertices.extend([a+w0*side+Vector((0,0,z0)),b+w0*side+Vector((0,0,z0)),
                     b+w1*side+Vector((0,0,z1)),a+w1*side+Vector((0,0,z1))])
    faces.append((offset,offset+1,offset+2,offset+3))

def clip(poly,n,level):
    if not poly:return []
    output=[];a=poly[-1];da=n.dot(a)-level
    for b in poly:
        db=n.dot(b)-level
        if (da<0)!=(db<0):output.append(a.lerp(b,da/(da-db)))
        if db>=0:output.append(b)
        a,da=b,db
    return output

def streets(city,paints,road_group,earth_group):
    ground={};coast=[];harbour=[];all_edges={}
    for st in city['streets']:
        pts=[];faces=[];kerbs=[];bands=[]
        for e in st['segments']:
            all_edges[e['id']]=st['id'];points=[Vector(p) for p in e['polyline_xyz']]
            for v in points:ground[(v.x,v.y)]=v.z
            for a,b in zip(points,points[1:]):
                d=b-a;side=Vector((-d.y,d.x,0)).normalized();w=e['width_m']*.5
                ribbon(pts,faces,a,b,side,-w,0,.03,.03+w*.012)
                ribbon(pts,faces,a,b,side,0,w,.03+w*.012,.03)
                if e['type'] not in ('pier','stairs') and w>1.25:
                    for sign in (-1,1):
                        ribbon(kerbs,bands,a,b,side,sign*(w-.18),sign*w,.08,.075)
                if e['type'] in ('quay','pier'):
                    harbour.append((a,b,side,w,e['type']))
                    if e['type']=='quay':
                        if not coast:coast.append(a+side*w)
                        coast.append(b+side*w)
        obj=geometry_object(st['id'],pts,faces,paints['MAT_COBBLE'],road_group)
        obj['street_name']=st['name_ru'];obj['passport']='design/streets/'+st['id']+'.json'
        if kerbs:geometry_object(st['id']+' · желоба',kerbs,bands,paints['MAT_STONE_WET'],road_group)
    xy=[Vector(v) for v in ground]
    verts,edges,tris,*_=geometry.delaunay_2d_cdt(xy,[],[],0,.00001)
    lookup={(round(x,3),round(y,3)):z for (x,y),z in ground.items()}
    samples=[Vector((v.x,v.y,lookup[(round(v.x,3),round(v.y,3))]-.15)) for v in verts]
    points=[];faces=[]
    for tri in tris:
        base=[samples[i] for i in tri]
        for i,(a,b) in enumerate(zip(coast,coast[1:])):
            normal=Vector((b.y-a.y,a.x-b.x,0)).normalized()
            piece=base
            if i:piece=clip(piece,Vector((0,1,0)),a.y)
            if i<len(coast)-2:piece=clip(piece,Vector((0,-1,0)),-b.y)
            piece=clip(piece,normal,normal.dot(a))
            if len(piece)>=3:
                offset=len(points);points.extend(piece);faces.append(tuple(range(offset,offset+len(piece))))
    geometry_object('Террасы · 1172 высотные опоры',points,faces,paints['MAT_PLASTER_DAMP'],earth_group,3.6)
    return harbour

def dress_harbour(lines,assets,paints,owner):
    def place(name,p,d,angle=0):
        return instance(assets[name],p,math.atan2(d.y,d.x)+angle,owner,name)
    masonry=[];faces=[];top=Vector((0,0,.05))
    for a,b,normal,w,kind in lines:
        d=(b-a).normalized();pier=kind=='pier'
        for side in ((-1,1) if pier else (1,)):
            edge=normal*w*side;s=a+edge;t=b+edge;offset=len(masonry)
            masonry.extend((s,t,Vector((t.x,t.y,-1.7)),Vector((s.x,s.y,-1.7))));faces.append((offset,offset+1,offset+2,offset+3))
            count=math.ceil((t-s).length/1.8)
            for k in range(count):
                p=s.lerp(t,(k+.5)/count)+top
                if not pier and any((other[0]-p).length<w+3 for other in lines if other[4]=='pier'):continue
                place('AS_RAILING',p,d)
            for j in range(max(1,round((b-a).length/12))):
                p=a.lerp(b,(j+.5)/max(1,round((b-a).length/12)))+edge*.89+top
                place('AS_BOLLARD',p,d)
                if j%3==1:place('AS_ROPE_COIL',p-normal*side*.7+d*.32,d)
                if not pier and j%3==0:place('AS_STREET_LAMP',p-normal*side*.38-d*1.18,d)
        if pier:
            for j in range(math.ceil(w*2/1.8)):
                p=b+normal*w*(2*(j+.5)/math.ceil(w*2/1.8)-1)
                place('AS_RAILING',p+top,normal)
            for f in (.12,.64):
                p=a.lerp(b,f)-normal*(w-1.4)+top
                place('AS_QUAY_CRANE',p,d)
                for i,asset in enumerate(('AS_CRATE','AS_BARREL','AS_ROPE_COIL','AS_CRATE','AS_PLANK_STACK')):
                    point=p-d*(3.5+.82*(i%3))+normal*(i//3)*.86
                    place(asset,point,d,(i%3)*.15)
        else:place('AS_BENCH',a.lerp(b,.55)-normal*(w-.85)+top,d)
    wall=geometry_object('Причальная стенка · четыре участка и два пирса',masonry,faces,paints['MAT_STONE_WET'],owner)
    wall['bottom_m']=-1.7

def ocean(owner):
    mat=bpy.data.materials.new('Море · зыбь на боковом свете');mat.use_nodes=True
    tree=mat.node_tree;nodes=tree.nodes;links=tree.links;bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.23;bs.inputs['Metallic'].default_value=.3;bs.inputs['IOR'].default_value=1.333
    geo=nodes.new('ShaderNodeNewGeometry');geo.location=(-830,0)
    noise=nodes.new('ShaderNodeTexNoise');noise.location=(-600,40);noise.noise_dimensions='4D'
    noise.inputs['Scale'].default_value=.72;noise.inputs['Detail'].default_value=3.8
    noise.inputs['W'].keyframe_insert(data_path='default_value',frame=1);noise.inputs['W'].default_value=1.45;noise.inputs['W'].keyframe_insert(data_path='default_value',frame=480)
    links.new(geo.outputs['Position'],noise.inputs['Vector'])
    ramp=nodes.new('ShaderNodeValToRGB');ramp.location=(-280,200)
    ramp.color_ramp.elements[0].color=(.008,.035,.034,1);ramp.color_ramp.elements[1].color=(.07,.19,.155,1)
    links.new(noise.outputs['Fac'],ramp.inputs[0]);links.new(ramp.outputs[0],bs.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump');bump.location=(-120,-80);bump.inputs['Strength'].default_value=.36;bump.inputs['Distance'].default_value=.16
    links.new(noise.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    geometry_object('Морской горизонт',[(x,y,-.6) for x,y in [(-9000,-9000),(7000,-9000),(7000,7000),(-9000,7000)]],[(0,1,2,3)],mat,owner)

def camera(label,eye,target,owner,lens=29):
    data=bpy.data.cameras.new(label);data.lens=lens;data.clip_end=4300;data.clip_start=.05
    c=bpy.data.objects.new(label,data);owner.objects.link(c);c.location=eye
    c.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler();return c

def illumination(scene,lights):
    world=bpy.data.worlds.new('Соль в воздухе');scene.world=world;world.use_nodes=True
    tree=world.node_tree;nodes=tree.nodes;links=tree.links;bg=nodes.get('Background')
    tc=nodes.new('ShaderNodeTexCoord');sep=nodes.new('ShaderNodeSeparateXYZ');ramp=nodes.new('ShaderNodeValToRGB')
    tc.location=(-740,0);sep.location=(-490,0);ramp.location=(-250,0)
    ramp.color_ramp.elements[0].color=(.44,.54,.50,1);ramp.color_ramp.elements[1].color=(.10,.22,.29,1)
    links.new(tc.outputs['Normal'],sep.inputs[0]);links.new(sep.outputs['Z'],ramp.inputs[0]);links.new(ramp.outputs[0],bg.inputs['Color']);bg.inputs['Strength'].default_value=.65
    cloud=nodes.new('ShaderNodeTexNoise');cloud.inputs['Scale'].default_value=3.0;cloud.inputs['Detail'].default_value=4.5
    stretch=nodes.new('ShaderNodeVectorMath');stretch.operation='MULTIPLY';stretch.inputs[1].default_value=(1.7,1.3,5.2)
    links.new(tc.outputs['Normal'],stretch.inputs[0]);links.new(stretch.outputs[0],cloud.inputs['Vector'])
    mask=nodes.new('ShaderNodeValToRGB');mask.color_ramp.elements[0].position=.26;mask.color_ramp.elements[1].position=.77
    mask.color_ramp.elements[0].color=(.24,.34,.36,1);mask.color_ramp.elements[1].color=(.88,.85,.73,1)
    links.new(cloud.outputs['Fac'],mask.inputs[0]);mix=nodes.new('ShaderNodeMixRGB');mix.inputs[0].default_value=.62
    links.new(ramp.outputs[0],mix.inputs[1]);links.new(mask.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],bg.inputs[0])
    bg.inputs['Strength'].default_value=.88
    light=bpy.data.lights.new('Солнце за морской дымкой','SUN');light.energy=2.0;light.angle=math.radians(8);light.color=(1,.82,.62)
    ob=bpy.data.objects.new(light.name,light);lights.objects.link(ob);ob.rotation_euler=(math.radians(59),math.radians(-20),math.radians(-54))

def lookout(scene,city):
    graph=bpy.context.evaluated_depsgraph_get();best=None
    coast=Vector((470,150,3))
    for street in city['streets']:
        if street['id'] not in ('S008','S009','S016','S010','S012','S015'):continue
        for edge in street['segments']:
            a,b=map(Vector,(edge['polyline_xyz'][0],edge['polyline_xyz'][-1]))
            eye=(a+b)*.5+Vector((0,0,1.70))
            if eye.z<75:continue
            home_angle=math.atan2(coast.y-eye.y,coast.x-eye.x)
            for turn in (-45,-20,0,20,45):
                angle=home_angle+math.radians(turn);distances=[]
                for fan in (-21,-10,0,10,21):
                    ray=Vector((math.cos(angle+math.radians(fan)),math.sin(angle+math.radians(fan)),-.105)).normalized()
                    hit,pos,*_=scene.ray_cast(graph,eye,ray,distance=1200);distances.append((pos-eye).length if hit else 1200)
                score=sum(min(v,750) for v in distances)+min(distances)*1.7+min(distances[2],550)*2+eye.z*.5
                if best is None or score>best[0]:best=(score,eye,eye+Vector((math.cos(angle),math.sin(angle),-.115))*130,street['id'])
    return best

def stage_marks(owner):
    events=read('stages.json')
    for id,row in events.items():
        if not row['threshold_xyz']:continue
        obj=bpy.data.objects.new('Событие · '+id,None);obj.empty_display_type='PLAIN_AXES';obj.empty_display_size=.3;owner.objects.link(obj)
        obj.location=row['threshold_xyz'];obj['event']=id;obj['place']=row['place'];obj['building']=row['building'];obj['staging']=row['staging']

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene;scene.name='Меридиан · город у моря';scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='METERS'
    blocks=group('01 · Кварталы');roads=group('02 · 53 улицы');earth=group('03 · Террасы и море');props=group('04 · Уличная жизнь')
    port=group('05 · Порт');actors=group('06 · Жители');marks=group('07 · Пороги сюжета');cams=group('08 · Камеры');lights=group('09 · Свет')
    for path in sorted((WORLD/'districts').glob('*.blend')):
        c=link_collections(path,lambda n:n==path.stem)[path.stem];blocks.children.link(c)
    assert len(blocks.children)==41
    with bpy.data.libraries.load(str(WORLD/'Materials.blend'),link=True,relative=True) as (src,dst):dst.materials=src.materials
    paints={m.name:m for m in dst.materials}
    assets=link_collections(ROOT/'props/Meridian_Props.blend',lambda n:n.startswith('AS_') and '__' not in n)
    assert len(assets)==114,len(assets)
    city=read('city.json');harbour=streets(city,paints,roads,earth);ocean(earth);dress_harbour(harbour,assets,paints,port)
    for row in read('street_life.json'):
        obj=instance(assets[row['asset']],row['xyz'],row['yaw'],props,row['id']+' · '+row['asset'])
        obj.location.z+=.085;obj['street']=row['street'];obj['use']=row['reason']
    stage_marks(marks);illumination(scene,lights)
    sys_path=Path(__file__).resolve().parent
    import sys
    if str(sys_path) not in sys.path:sys.path.insert(0,str(sys_path))
    from people_on_street import populate
    people=populate(actors)
    a,b,side,width,_=next(r for r in harbour if r[4]=='pier')
    start=a.lerp(b,.19)+side*(width-.72);start.z+=1.65
    view=camera('01 · Нижний пирс',start,a.lerp(b,.085)-side*(width*.33)+Vector((0,0,2.2)),cams,26)
    quay=city['streets'][0]['segments'][0]['polyline_xyz'];q0,q1=map(Vector,quay);p=q0.lerp(q1,.3)+Vector((0,0,1.65))
    cam2=camera('02 · Набережная',p,q1+Vector((0,0,1.65)),cams)
    bpy.context.view_layer.update()
    _,eye,aim,street_id=lookout(scene,city)
    hill=camera('03 · С возвышенности',eye,aim,cams,29);hill['street']=street_id
    walk=camera('04 · Смена уходит домой',people[0]+Vector((-3.8,-4.5,1.65)),people[0]+Vector((0,0,1.27)),cams,33)
    lamp_data=bpy.data.lights.new('Свет двери у смены','AREA');lamp_data.energy=210;lamp_data.shape='RECTANGLE';lamp_data.size=1.4;lamp_data.size_y=.75;lamp_data.color=(1,.73,.44)
    lamp=bpy.data.objects.new(lamp_data.name,lamp_data);lights.objects.link(lamp);lamp.location=people[0]+Vector((-2.6,-1.4,2.5));lamp.rotation_euler=(people[0]+Vector((0,0,1))-lamp.location).to_track_quat('-Z','Y').to_euler()
    bird=camera('05 · Пространство города',(112,-1290,1120),(860,830,45),cams,36)
    from walking import make_walks
    make_walks(city,cams,scene)
    scene.camera=view;scene.frame_start=1;scene.frame_end=480;scene.render.fps=24
    scene['story_map']='story/index.html';scene['city_units']='XYZ, метры, Z вверх';scene['districts']=41;scene['building_ids']=1111;scene['street_objects']=701
    for frame,name,cam in [(1,'Нижний пирс',view),(96,'Набережная',cam2),(192,'Возвышенность',hill),(288,'Жилая улица',walk),(396,'План города',bird)]:
        scene.timeline_markers.new(name,frame=frame).camera=cam
    scene.frame_set(1)
    scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True;scene.view_settings.exposure=.45
    scene.render.resolution_x=1200;scene.render.resolution_y=675;scene.render.resolution_percentage=100
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.clip_end=4600;space.clip_start=.06;space.region_3d.view_perspective='CAMERA'
                space.overlay.show_overlays=False;space.shading.color_type='MATERIAL'
    entry=bpy.data.texts.new('ОТКРОЙТЕ МЕНЯ');entry.write('МЕРИДИАН\nКамера 01 смотрит с пирса на причал. Кадры 96, 192, 288 и 396 переключают виды. Для прогулки в 3D View нажмите F3, введите Walk Navigation. WASD и мышь управляют движением, Tab включает гравитацию, ЛКМ завершает прогулку. Для редактирования корпуса откройте его .blend в world/districts и выберите объект B-ID. Полная карта развилок находится в story/index.html.\n')
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Meridian.blend'),compress=True,relative_remap=True)

if __name__=='__main__':build()
