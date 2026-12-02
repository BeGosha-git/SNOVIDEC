"""Run with Blender --background --factory-startup --python source/build_library.py."""
import sys,json,math,uuid,os
from collections import defaultdict
from pathlib import Path
import bpy
from mathutils import Vector
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(HERE));sys.dont_write_bytecode=True
from recipes import construct
from materials import build_groups,build_material,special
from mesh import cross,sub,unit
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene;scene.name="Порт · проверка предметов"
scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1
groups=build_groups()
source=json.loads((HERE/'asset_catalog.json').read_text('utf-8-sig'))['assets']
pbr=json.loads((HERE/'material_catalog.json').read_text('utf-8-sig'))['materials']
mats={r['id']:build_material(r['id'],ROOT/'textures',groups[0]) for r in pbr}
tiles={r['id']:r['repeat_m'] for r in pbr}
minute=special(mats['MAT_COPPER'],groups[1],'04')
engine=special(mats['MAT_IRON'],groups[2],'05')
notes={k:(w,p) for k,w,p in (l.split('\t') for l in (HERE/'surface_notes.tsv').read_text('utf-8-sig').splitlines() if l.strip())}
categories={'Слесарная':['ANVIL','WORKBENCH','VISE','PUMP','PIPE','VALVE','PRESSURE','RELAY','WAX','BOILER','TANK','SAW','SHEARS','SEWING','LOOM','BINDING','MANGLE'],
'Причал':['QUAY','MOORING','BOLLARD','ROPE','HANDCART','BARREL','CRATE','LOCK_GATE','SCALES','FISH','LAUNDRY_LINE','PLANK','MARKET'],
'Улица и фасад':['AWNING','FINIAL','CHIMNEY','GUTTER','DOWNPIPE','DRAIN','WATER_SPOUT','STONE_STEP','STREET','WALL_LAMP','DOOR','ROOF','SHUTTER','WINDOW','SIGN','RAILING','TREE','BELL','NOTICEBOARD'],
'Дом и работа':[]}
catalog_ids={k:str(uuid.uuid5(uuid.NAMESPACE_URL,'meridian/props/'+k)) for k in categories}
(ROOT/'blender_assets.cats.txt').write_text('VERSION 1\n'+'\n'.join(f'{val}:Меридиан/{key}:{key}' for key,val in catalog_ids.items())+'\n','utf8')
def category(k):return next((name for name,prefs in categories.items() if any(v in k for v in prefs)),'Дом и работа')
def shape(row,coarse):
    ident=row['id'];key=ident[3:];dims=row['dimensions_m'];m=construct(key,coarse);raw=[v for _,_,poly in m.faces for v in poly]
    lo=[min(v[i] for v in raw) for i in range(3)];hi=[max(v[i] for v in raw) for i in range(3)]
    origin=[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2]]
    def fit(pt):return tuple((pt[i]-origin[i])*dims[i]/(hi[i]-lo[i]) for i in range(3))
    col=bpy.data.collections.new(ident+('__LOD1' if coarse else ''));col.use_fake_user=True;col.instance_offset=(0,0,0)
    polygons=defaultdict(list);pivots={};materials=set();triangles=0
    for group,material,points in m.faces:polygons[group].append((material,points))
    for group,faces in polygons.items():
        pivot=fit(m.pivots[group]) if group in m.pivots else (0,0,0)
        verts=[];lookup={};polys=[];slots=[];inds=[]
        for mat,polygon in faces:
            f=[]
            for val in polygon:
                point=tuple(round(c,7) for c in sub(fit(val),pivot))
                if point not in lookup:lookup[point]=len(verts);verts.append(point)
                idx=lookup[point]
                if idx not in f:f.append(idx)
            if len(f)<3:continue
            if unit(cross(sub(verts[f[1]],verts[f[0]]),sub(verts[f[2]],verts[f[0]])))==(0,0,0):continue
            if mat not in slots:slots.append(mat)
            polys.append(f);inds.append(slots.index(mat))
        name=col.name+'__'+group
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],polys);mesh.update(calc_edges=True)
        obj=bpy.data.objects.new(name,mesh);col.objects.link(obj);obj.location=pivot
        for mat in slots:
            active=engine if key in ('PUMP','VALVE','LAUNDRY_MANGLE') and mat=='MAT_IRON' else mats[mat]
            mesh.materials.append(active);materials.add(active.name)
        uv=mesh.uv_layers.new(name='UV_m');wear=mesh.color_attributes.new(name='WearMasks',type='FLOAT_COLOR',domain='POINT')
        for i,v in enumerate(verts):
            x,y,z=[v[j]+pivot[j] for j in range(3)];h=z/dims[2];front=.5-y/dims[1]
            touch=max(0.,1-abs(h-.66)*2.9)*min(1.,front*1.2)
            bottom=max(0.,1-h*3.2)
            radial=math.hypot(x/dims[0],(z/dims[2]-.47))
            seal=max(0.,1-radial*2.7) if key in ('PUMP','VALVE','LAUNDRY_MANGLE') else max(0.,1-abs(h-.56)*2)
            wear.data[i].color=(touch,bottom,seal,1)
        for i,f in enumerate(mesh.polygons):
            f.material_index=inds[i];mat=slots[inds[i]]
            axis=max(range(3),key=lambda j:abs(f.normal[j]));a,b=((1,2),(0,2),(0,1))[axis]
            for li in f.loop_indices:
                v=verts[mesh.loops[li].vertex_index]
                uv.data[li].uv=((v[a]+pivot[a])/tiles[mat],(v[b]+pivot[b])/tiles[mat])
        mesh.calc_loop_triangles();triangles+=len(mesh.loop_triangles)
        if not coarse and key not in ('FABRIC','BLANKET','CURTAIN','TOWEL','RUG','SIGNAL_FLAG','ROPE_COIL','TREE','LAUNDRY_LINE'):
            bevel=obj.modifiers.new('Обработанные кромки','BEVEL');bevel.width=min(.004,min(dims)*.006);bevel.segments=2;bevel.limit_method='ANGLE';bevel.angle_limit=.70
            bevel.harden_normals=True
            wn=obj.modifiers.new('Нормали плоскостей','WEIGHTED_NORMAL');wn.keep_sharp=True
        if group in m.pivots:pivots[group]=list(pivot);obj['moving_part']=group
    col['asset_id']=ident;col['dimensions_m']=dims;col['source_triangles']=triangles;col['pivot']='Z=0; centered XY';col['lod']=1 if coarse else 0
    return col,triangles,pivots,sorted(materials)
def inst(collection,position,rotation=0,scale=(1,1,1),dst=None,name=None):
    obj=bpy.data.objects.new(name or collection.name+' · экземпляр',None)
    (dst or scene.collection).objects.link(obj)
    obj.instance_type='COLLECTION';obj.instance_collection=collection;obj.location=position;obj.rotation_euler.z=rotation;obj.scale=scale;obj.empty_display_size=.20
    return obj
library={};index=[]
for row in source:
    id=row['id'];key=id[3:];cat=category(key)
    col,tris,piv,material_ids=shape(row,False);far,nfar,_,_=shape(row,True)
    if nfar>=tris:
        for child in list(far.objects):
            mesh=child.data;bpy.data.objects.remove(child,do_unlink=True);bpy.data.meshes.remove(mesh)
        bpy.data.collections.remove(far);lod_name=None
    else:lod_name=far.name
    wear,placement=notes[key]
    col.asset_mark();col.asset_data.description=row['name_ru'].capitalize()+'. '+row['model_brief_ru'];col.asset_data.catalog_id=catalog_ids[cat]
    for v in ['Меридиан',cat,id]:col.asset_data.tags.new(v)
    col['wear_ru']=wear;col['placement_ru']=placement;col['far_collection']=lod_name or ''
    library[id]=col;index.append(dict(id=id,name_ru=row['name_ru'],collection=col.name,category=cat,lod1=lod_name,triangles_base=tris,lod1_triangles=nfar if lod_name else None,dimensions_m=row['dimensions_m'],pivot_xyz_m=[0,0,0],moving_parts=piv,materials=material_ids))
    dims=' × '.join(str(x) for x in row['dimensions_m'])
    parts='; '.join(f'{id}__{n} ({", ".join(f"{v:.3f}" for v in pos)})' for n,pos in piv.items()) or 'Статичная сборка.'
    lod=f'Коллекция {lod_name}, {nfar} треугольников.' if lod_name else 'Дальнему виду достаточно того же силуэта.'
    place=row.get('example_instance','')+' '+row.get('example_building','')
    (ROOT/'passports'/f'{id}.md').write_text(f"# {id} · {row['name_ru']}\n\n{row['model_brief_ru']}\n\n![Два ракурса](../plates/{id}.webp)\n\n**Монтаж.** Габарит {dims} м, в порядке X, Y, Z. Начало коллекции по центру нижней опоры; смещение экземпляра (0,0,0). {placement} Исходная привязка: {place.strip() or 'уточнить в сцене по функции помещения'}.\n\n**Материалы.** {', '.join(material_ids)}. UV_m в метрическом масштабе основного материала, WearMasks содержит контакт, капиллярную влагу и область инженерной плёнки. {wear}\n\n**Подвижные узлы и оси XYZ, м.** {parts}\n\n**Детализация.** Редактируемая основа {tris} треугольников до фаски. {lod}\n",'utf8')
(ROOT/'catalog.json').write_text(json.dumps({'coordinates':'metres, Z-up, bottom-center; collection instance_offset=(0,0,0)','items':index},ensure_ascii=False,indent=2),'utf8')
# Independent art scene composed exclusively with native objects and collections.
stage=bpy.data.collections.new('Порт · экспозиция');scene.collection.children.link(stage)
with bpy.data.libraries.load(str(HERE/'B00002_source.blend'),link=False) as (avail,used):
    used.collections=['B00002_LOD0']
house=used.collections[0];house.name='Мастерская B00002 · основание';inst(house,(0,0,0),dst=stage)
for obj in house.all_objects:
    if obj.type!='MESH':continue
    for i,slot in enumerate(obj.material_slots):
        if not slot.material:continue
        id=slot.material.name.split('.')[0]
        if id in mats:slot.material=mats[id]
    if 'CopperMirror' in obj.name:
        if obj.data.materials:obj.data.materials[0]=minute
    if 'UV_m' not in obj.data.uv_layers and obj.data.uv_layers:
        obj.data.uv_layers.active.name='UV_m'
    if 'WearMasks' not in obj.data.color_attributes:
        att=obj.data.color_attributes.new(name='WearMasks',type='BYTE_COLOR',domain='POINT')
        for i,v in enumerate(obj.data.vertices):att.data[i].color=(.15,max(0.,1-v.co.z/2),.9,1.)
u=Vector((.41266,.91088,0));out=Vector((.91088,-.41266,0));front=Vector((4.08345,9.01335,0))
def at(x,y,z):return front+u*x+out*y+Vector((0,0,z))
rot=math.atan2(u.y,u.x)
def place(id,x,y,z,turn=0,scale=(1,1,1)):return inst(library['AS_'+id],at(x,y,z),rot+turn,scale,stage)
def cube(name,loc,dimensions,material,angle=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    obj=bpy.context.object;obj.name=name;obj.data.materials.append(material)
    obj.scale=dimensions;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);obj.rotation_euler.z=angle
    if obj.data.uv_layers:obj.data.uv_layers.active.name='UV_m'
    size=tiles.get(material.name,2.)
    for f in obj.data.polygons:
        major=max(range(3),key=lambda j:abs(f.normal[j]));ax,ay=((1,2),(0,2),(0,1))[major]
        for li in f.loop_indices:
            v=obj.data.vertices[obj.data.loops[li].vertex_index].co;obj.data.uv_layers.active.data[li].uv=(v[ax]/size,v[ay]/size)
    return obj
cube('Плиты портового двора',at(0,1.8,-.15),(32,8,.3),mats['MAT_COBBLE'],rot)
cube('Береговой камень',at(0,5.9,-.44),(32,.38,1.),mats['MAT_STONE_WET'],rot)
cube('Земля под кварталом',at(0,-18,-.93),(68,39,1.5),mats['MAT_STONE_WET'],rot)
water=bpy.data.materials.new('Вода · нижний бьеф');water.diffuse_color=(.028,.082,.076,1);water.use_nodes=True
wp=water.node_tree.nodes.get('Principled BSDF');wp.inputs['Base Color'].default_value=(.025,.076,.069,1);wp.inputs['Roughness'].default_value=.19;wp.inputs['Metallic'].default_value=.36
cube('Вода за причалом',at(0,25,-.87),(160,39,.1),water,rot)
for i in range(-10,11):cube('Парапетный камень',at(i*1.5,5.9,.12),(1.48,.53,.2),mats['MAT_STONE_LIMESTONE'],rot)
for i in (-2,-1,0,1,2):place('BOLLARD',i*5.3,5.42,.001);place('MOORING_RING',i*5.3+.5,5.46,.005)
for data in [('HANDCART',-3.65,2.65,.01,.30),('ROPE_COIL',-4.8,4.8,.015,.2),('BARREL',-1.65,1.1,.01,0),('BARREL',-2.29,1.25,.01,0),('CRATE',-2.04,1.88,.01,0),('BASKET',-2.04,1.88,.43,0),('WORKBENCH',1.6,1.3,.01,0),('VISE',1.98,1.32,.89,0),('WAX_RECORDER',1.05,1.36,.89,.18),('ANVIL',.13,2.13,.01,.15),('PUMP',3.5,1.82,.01,.35),('STREET_LAMP',-6.,3.28,.01,0),('STREET_LAMP',5.67,3.5,.01,0),('QUAY_CRANE',9.2,4.31,.01,-.64),('RAILING',-6.1,5.48,.02,0),('RAILING',-8.0,5.48,.02,0)]:
    place(*data)
# Native decal material plane, four corners with explicit UVs (front side facing the street).
def decal(name,x,y,z,w,h):
    img=bpy.data.images.load(str(ROOT/'decals'/(name+'.png')));img.pack()
    mt=bpy.data.materials.new('Декаль · '+name);mt.use_nodes=True;t=mt.node_tree
    it=t.nodes.new('ShaderNodeTexImage');it.image=img;it.location=(-370,250)
    b=t.nodes.get('Principled BSDF');t.links.new(it.outputs['Color'],b.inputs['Base Color']);t.links.new(it.outputs['Alpha'],b.inputs['Alpha']);b.inputs['Roughness'].default_value=.64
    vertices=[at(x+dx,y,z+dz) for dx,dz in ((-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2))]
    mesh=bpy.data.meshes.new('Накладная печать');mesh.from_pydata(vertices,[],[(0,1,2,3)]);uv=mesh.uv_layers.new(name='Печать')
    for i,k in enumerate(((0,0),(1,0),(1,1),(0,1))):uv.data[i].uv=k
    obj=bpy.data.objects.new(name,mesh);stage.objects.link(obj);obj.data.materials.append(mt)
cube('Кронштейн вывески',at(1.32,.33,2.50),(2.70,.10,.74),mats['MAT_IRON'],rot)
for x in (.12,2.52):cube('Стойка вывески',at(x,.33,1.26),(.075,.075,2.5),mats['MAT_IRON'],rot)
decal('port_sign',1.32,.385,2.50,2.64,.69)
decal('pump_plate',3.45,2.22,.60,.53,.17)
decal('tide_salt',-1.5,6.112,-.30,2.7,.54)
decal('joint_weeping',.43,6.115,-.19,.89,.77)
# Receding street shell distinct from the measured, foreground restored workshop.
for i,(x,y,w,d,h) in enumerate(((-14,-7,8,7,5.3),(16,-7,8,8,7.1),(-6,-24,9,8,8.0),(6,-26,12,9,9.1))):
    cube('Портовой склад',at(x,y,h/2-.1),(w,d,h),mats['MAT_BRICK_RED' if i%2 else 'MAT_PLASTER_DAMP'],rot)
    for sign in (-1,1):
        roof=cube('Скат',at(x,y+sign*d*.25,h+.56),(w+.45,d*.56,.17),mats['MAT_SLATE'],rot);roof.rotation_euler.x=-sign*.30
    place('CHIMNEY',x-w*.28,y,h+1.12,0,(1,1,1.4))
    for j in range(3):
        for st in range(2):place('WINDOW_FRAME',x+(j-1)*2.21,y+d*.50+.03,1.00+2.39*st,0,(.83,.8,.82))
def camera(name,pos,target,lens):
    data=bpy.data.cameras.new(name);obj=bpy.data.objects.new(name,data);stage.objects.link(obj);obj.location=pos;obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler();data.lens=lens;data.clip_end=250;return obj
maincam=camera('Камера · улица',at(-10.3,13.5,3.0),at(1.,-1.,2.45),32)
detailcam=camera('Камера · верстак',at(-2.5,5.9,1.87),at(1.72,1.34,.96),38)
labcam=camera('Камера · момент',Vector((1.61,9.06,1.12)),Vector((.73,8.79,.5)),49)
scene.camera=maincam
world=bpy.data.worlds.new('Морской рассвет');scene.world=world;world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.31,.46,.47,1);world.node_tree.nodes['Background'].inputs[1].default_value=.60
def light(name,kind,position,target,energy,color,size):
    l=bpy.data.lights.new(name,kind);l.energy=energy;l.color=color
    if kind=='SUN':l.angle=size
    elif kind=='AREA':l.shape='DISK';l.size=size
    else:l.shadow_soft_size=size
    ob=bpy.data.objects.new(name,l);stage.objects.link(ob);ob.location=position;ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler();return ob
light('Косой рассвет','SUN',at(-15,14,15),at(0,0,0),3.0,(1.,.80,.57),.095)
light('Свет воды','AREA',at(-1,8,5.7),at(1,0,1),1100,(.67,.88,1.),7.)
for x in (-6.,5.67):light('Фонарь порта','POINT',at(x,3.6,2.7),at(x,3,0),90,(1.,.53,.21),.12)
# A close-up still life makes all three material families legible without opening the node editor.
lab=bpy.data.scenes.new('Материаловедческая проба · 01 04 05')
lab.world=world;lab.unit_settings.system='METRIC'
def lab_object(name,mesh,mat,loc,scale):
    ob=bpy.data.objects.new(name,mesh);lab.collection.objects.link(ob);ob.location=loc;ob.scale=scale;mesh.materials.clear();mesh.materials.append(mat);return ob
for i,(id,mt) in enumerate([('AS_BOLLARD',mats['MAT_IRON']),('AS_MOORING_RING',minute),('AS_VALVE',engine)]):
    for src in library[id].objects:
        mesh=src.data.copy()
        ob=lab_object(id,mesh,mt,(i*.67-1+src.location.x,src.location.y,src.location.z),(1,1,1))
        for poly in mesh.polygons:poly.material_index=0
lc=camera('Камера · три образца',(.4,-3.95,1.4),(-.30,0,.35),42)
lab.collection.objects.link(lc);lab.camera=lc
for obj in stage.objects:
    if obj.type=='LIGHT' and obj.data.type=='SUN':lab.collection.objects.link(obj)
for target_scene in (scene,lab):
    target_scene.render.engine='CYCLES';target_scene.cycles.samples=14;target_scene.cycles.use_denoising=True
    target_scene.render.resolution_x=1440;target_scene.render.resolution_y=900;target_scene.render.resolution_percentage=100;target_scene.render.fps=24
    target_scene.view_settings.view_transform='AgX';target_scene.frame_set(984)
    target_scene.render.image_settings.file_format='PNG'
# Save an immediately useful camera view when opened in the normal UI.
for s in bpy.data.screens:
    for area in s.areas:
        if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
bpy.context.preferences.filepaths.save_version=0
for img in bpy.data.images:
    if img.packed_file and img.filepath and img.name not in ('Render Result','Viewer Node'):
        # Packed data always takes precedence; local texture paths also survive a relative unpack.
        if img.name.startswith('MAT_'):
            for r in pbr:
                for chan in ('basecolor','normal','orm'):
                    if img.name==r['id']+'_'+chan:img.filepath='//textures/'+r['id']+'/'+chan+'.png'
        elif (ROOT/'decals'/Path(img.filepath).name).exists():img.filepath='//decals/'+Path(img.filepath).name
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Meridian_Props.blend'),compress=True)
print('NATIVE_LIBRARY_SAVED',len(index),sum(bool(x['lod1']) for x in index),flush=True)

