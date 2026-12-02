"""Build a native Blender 5.3 cast and Action asset library. Run with --background --python."""
import bpy
import json
import math
import sys
from pathlib import Path
from mathutils import Euler, Quaternion, Vector, Matrix
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rig_geometry import Body, PALETTE, SIZES
import apply_profile as api

RATE=30
BASIS=Matrix.Rotation(math.pi/2,3,'X')
GEOMETRY={}
CATALOG='65b29182-a51b-4fea-b70b-b5507c305ce9'

def local(point):
    x,y,z=point
    return (x,-z,y)

def group(name,scene):
    col=bpy.data.collections.new(name);scene.collection.children.link(col);return col

def material(name,tone,rough):
    m=bpy.data.materials.new('Mat.'+name);m.use_nodes=True;m['layer']=name
    color=api._colour(tone);m.diffuse_color=color
    nodes=m.node_tree.nodes;links=m.node_tree.links;principled=nodes.get('Principled BSDF')
    base=nodes.new('ShaderNodeRGB');base.name='Material base';base.outputs[0].default_value=color
    links.new(base.outputs[0],principled.inputs['Base Color']);principled.inputs['Roughness'].default_value=rough
    principled.inputs['Metallic'].default_value=.68 if name=='metal' else 0.0
    if name in ('coat','pants','scarf','shirt','apron','trim','boots','patch'):
        uv=nodes.new('ShaderNodeTexCoord')
        wave=nodes.new('ShaderNodeTexWave');wave.wave_type='BANDS';wave.bands_direction='X';wave.inputs['Scale'].default_value=72
        noise=nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=39;noise.inputs['Detail'].default_value=3
        links.new(uv.outputs['UV'],wave.inputs['Vector']);links.new(uv.outputs['UV'],noise.inputs['Vector'])
        mix=nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.18
        links.new(base.outputs[0],mix.inputs[1]);links.new(noise.outputs['Fac'],mix.inputs[2]);links.new(mix.outputs[0],principled.inputs['Base Color'])
        bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.11;bump.inputs['Distance'].default_value=.00025
        links.new(wave.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs[0],principled.inputs['Normal'])
    return m

def build_armature(body,col,reference):
    arm=bpy.data.armatures.new(body.variant+' · Editable')
    rig=bpy.data.objects.new('RIG.'+body.variant,arm);col.objects.link(rig);rig.show_in_front=True
    bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
    for nm in body.joints:
        b=arm.edit_bones.new(nm)
        b.head=Vector(local(body.positions[nm]))
        descendants=[k for k in reference.joints if reference.parents[k]==nm]
        if descendants:
            direction=Vector(local(reference.positions[descendants[0]]))-Vector(local(reference.positions[nm]))
            length=(Vector(body.positions[descendants[0]])-Vector(body.positions[nm])).length
        else:
            par=reference.parents[nm]
            direction=Vector(local(reference.positions[nm]))-Vector(local(reference.positions[par]))
            length=.031 if not nm.startswith('Toe') else .052
        if nm in ('Head','Jaw'):direction=Vector((0,0,1));length=.16 if nm=='Head' else .06
        b.tail=b.head+direction.normalized()*length
        if body.parents[nm]:b.parent=arm.edit_bones[body.parents[nm]]
        b.use_connect=False
    bpy.ops.object.mode_set(mode='OBJECT');rig.select_set(False)
    rig['bind_height_m']=body.point(0,1.747,0)[1]-.020*body.sv;rig['sole_offset_m']=.020*body.sv
    arm.display_type='OCTAHEDRAL'
    return rig

def face_deltas(body,arr,morph):
    deltas=[]
    for x,y,z in arr:
        px=x/body.head;py=(y-1.45*body.sv)/body.head+1.45;pz=z/body.head
        def mask(cx,cy,rx,ry):
            return math.exp(-((abs(px)-cx)/rx)**2-((py-cy)/ry)**2) if py>1.47 and pz<-.032 else 0.
        sign=1 if x>=0 else -1
        if morph=='Nose':w=mask(.008,1.566,.023,.032);v=(sign*.011*w,0,-.009*w)
        elif morph=='Jawline':w=mask(.039,1.525,.037,.028);v=(sign*.013*w,-.005*w,0)
        elif morph=='Cheek':w=mask(.06,1.564,.024,.024);v=(sign*.008*w,.008*w,-.004*w)
        else:w=mask(.041,1.62,.029,.013);v=(0,.008*w,.001*w)
        deltas.append(tuple(a+b*body.head for a,b in zip(local((x,y,z)),local(v))))
    return deltas

def native_mesh(body,name,parts,rig,col,mats):
    coords=[];normal=[];uv=[];faces=[];face_slots=[];joints=[];weights=[];slots=[]
    for slot,(material_name,(verts,n,uvs,js,ws,idx)) in enumerate(parts.items()):
        start=len(coords);coords+=verts;normal+=n;uv+=uvs;slots.append(material_name)
        for pt,jsrc,wsrc in zip(verts,js,ws):
            sy=pt[1]/body.sv
            if material_name in ('coat','apron') and sy<.905 and abs(pt[0])<.22 and name in ('body','gear_longcoat','gear_apron'):
                w=min(.70,max(0,(.905-sy)*4));side='L' if pt[0]<0 else 'R'
                joints.append((body.joints.index('Hips'),body.joints.index('Thigh'+side),0,0));weights.append((1-w,w,0.,0.))
            else:joints.append(jsrc);weights.append(wsrc)
        faces.extend(tuple(start+v for v in idx[i:i+3]) for i in range(0,len(idx),3));face_slots.extend([slot]*(len(idx)//3))
    mesh=bpy.data.meshes.new(body.variant+'.'+name)
    mesh.from_pydata([local(p) for p in coords],[],faces);mesh.update()
    for mat in slots:mesh.materials.append(mats[mat])
    mesh.polygons.foreach_set('material_index',face_slots);mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    mesh.normals_split_custom_set_from_vertices([local(v) for v in normal])
    layer=mesh.uv_layers.new(name='Woven fabric');data=[]
    for loop in mesh.loops:data.extend(uv[loop.vertex_index])
    layer.uv.foreach_set('vector',data)
    obj=bpy.data.objects.new(body.variant+'.'+name,mesh);col.objects.link(obj)
    obj.parent=rig;obj['part']=name
    lookup=[obj.vertex_groups.new(name=k) for k in body.joints]
    for i,(indices,values) in enumerate(zip(joints,weights)):
        for key,w in zip(indices,values):
            if w>0:lookup[key].add([i],w,'REPLACE')
    skin=obj.modifiers.new('Meridian · Skin','ARMATURE');skin.object=rig;skin.use_deform_preserve_volume=True
    if name=='body':
        obj.shape_key_add(name='Basis',from_mix=False)
        for key in ('Nose','Jawline','Cheek','Brow'):
            shape=obj.shape_key_add(name=key,from_mix=False);dest=face_deltas(body,coords,key)
            shape.data.foreach_set('co',[v for p in dest for v in p])
    return obj

def angles(bank,pose,bone,clip):
    p=bank['pose_library']
    values=p[pose].get(bone,[0,0,0])
    if clip=='baby_carry' and pose=='looklow' and bone!='Head':values=p['seatedbaby'].get(bone,[0,0,0])
    if clip=='carry_box' and not bone.startswith(('Thigh','Shin','Foot')):values=p['carry'].get(bone,[0,0,0])
    if clip=='family_follow' and bone in ('ArmL','ForearmL','HandL'):values=p['guide'].get(bone,[0,0,0])
    if clip=='hold_end' and bone in ('ArmL','ForearmL','HandL'):values=p['pressL'].get(bone,[0,0,0])
    r=Vector(values)
    if clip=='brisk':r*=1.18
    if clip in ('upstairs','downstairs') and bone.startswith('Thigh'):r.x+=13 if clip=='upstairs' else 6
    if clip=='downstairs' and bone=='Head':r.x-=9
    return Euler([math.radians(v) for v in r],'YXZ').to_quaternion()

def curves(bag,path,frames,values):
    for i in range(len(values[0])):
        series=[v[i] for v in values];points=list(zip(frames,series))
        if max(series)-min(series)<1e-8:points=points[:1]
        c=bag.fcurves.new(path,index=i);c.keyframe_points.add(len(points))
        c.keyframe_points.foreach_set('co',[v for point in points for v in point])
        for k in c.keyframe_points:k.interpolation='LINEAR'
        c.update()

def build_action(bank,key,spec,rig):
    a=bpy.data.actions.new('ACT.'+key);a.use_fake_user=True
    a.asset_mark();a.asset_data.catalog_id=CATALOG;a.asset_data.author='Сновидец'
    a.asset_data.description=spec['name_ru']+' · '+spec['acting_ru']
    for label in ('Меридиан','Скелет','Цикл' if spec['loop'] else 'Жест'):a.asset_data.tags.new(label)
    a['clip_id']=key;a['description_ru']=spec['name_ru'];a['duration_s']=spec['duration_s']
    a['travel_m_s']=spec['travel_m_s'];a['cues_json']=json.dumps(spec['events'],ensure_ascii=False)
    slot=a.slots.new('OBJECT','Meridian');strip=a.layers.new('Постановка').strips.new(type='KEYFRAME');bag=strip.channelbag(slot,ensure=True)
    frames=[1+RATE*k['s'] for k in spec['pose_keyframes']]
    a.use_frame_range=True;a.frame_start=1;a.frame_end=frames[-1];a.use_cyclic=spec['loop']
    offset={'kneel':-.28,'stoop':-.11,'sit':-.37,'lay':-.79,'passL':.021,'passR':.021}
    c=BASIS.to_quaternion()
    foot_poses={}
    for pb in rig.pose.bones:
        rest=pb.bone.matrix_local.to_quaternion();bind=rest.inverted()@c
        vals=[]
        for f in spec['pose_keyframes']:
            q=bind@angles(bank,f['pose'],pb.name,key)@bind.inverted()
            if vals:q.make_compatible(vals[-1])
            vals.append(q)
        curves(bag,pb.path_from_id('rotation_quaternion'),frames,vals)
        if pb.name=='Hips' or pb.name.startswith(('Thigh','Shin','Foot')):foot_poses[pb.name]=vals
    hip=rig.data.bones['Hips']
    samples=sorted(set(frames)|set(range(1,math.ceil(frames[-1]))));translations=[]
    for f in samples:
        i=next((k for k in range(len(frames)-1) if f<=frames[k+1]),len(frames)-2)
        t=(f-frames[i])/(frames[i+1]-frames[i])
        pose_matrices={}
        for n in foot_poses:
            bone=rig.data.bones[n];r=foot_poses[n][i].slerp(foot_poses[n][i+1],t).to_matrix().to_4x4()
            base=bone.matrix_local if not bone.parent else pose_matrices[bone.parent.name]@bone.parent.matrix_local.inverted()@bone.matrix_local
            pose_matrices[n]=base@r
        lowest=[]
        for side,sg in [('L',-1),('R',1)]:
            n='Foot'+side;skin=pose_matrices[n]@rig.data.bones[n].matrix_local.inverted()
            for toe in (-.19,.055):
                lowest.append((skin@Vector(local((sg*.109,.02,toe)))).z)
        height=.02-min(lowest)
        if key in ('baby_carry','rest'):
            h1=offset.get(spec['pose_keyframes'][i]['pose'],0);h2=offset.get(spec['pose_keyframes'][i+1]['pose'],0);height=h1*(1-t)+h2*t
        translations.append(hip.matrix_local.to_quaternion().inverted()@Vector((0,0,height)))
    curves(bag,rig.pose.bones['Hips'].path_from_id('location'),samples,translations)
    for cue in spec['events']:
        m=a.pose_markers.new(cue['id']);m.frame=round(1+RATE*cue['s'])
    return a

def prop_geometry(col,mats):
    """Bone-local coordinates; handrest points in local +Y, palm faces across local X."""
    def mesh(role,label,bone,verts,faces,mat):
        m=bpy.data.meshes.new('Prop.'+label);m.from_pydata(verts,[],faces);m.materials.append(mats[mat]);m.update()
        obj=bpy.data.objects.new('PROP.'+role+'.'+label,m);col.objects.link(obj);obj['role']=role;obj['label']=label;obj['bone']=bone
        return obj
    def spindle(role,label,bone,rings,mat,seg=24,tilt=0):
        verts=[]
        for y,rx,rz,dx,dz in rings:
            verts.extend((dx+rx*math.cos(2*math.pi*i/seg),y,dz+rz*math.sin(2*math.pi*i/seg)) for i in range(seg))
        faces=[tuple(range(seg-1,-1,-1))]
        for n in range(len(rings)-1):
            for i in range(seg):
                a=n*seg+i;b=n*seg+(i+1)%seg;faces.append((a,b,b+seg,a+seg))
        faces.append(tuple(range((len(rings)-1)*seg,len(rings)*seg)))
        o=mesh(role,label,bone,verts,faces,mat)
        for f in o.data.polygons:f.use_smooth=len(f.vertices)==4
        return o
    sheet=[(-.064,.037,-.017),(.077,.034,-.018),(.074,.042,.176),(-.065,.048,.17),(-.062,.041,-.017),(.078,.038,-.018),(.075,.046,.176),(-.064,.052,.17)]
    quad=[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
    mesh('Ignat','Влажные бланки','HandL',sheet,quad,'paper')
    mesh('Vera','Список','HandR',[(x*.76,y,z*.68) for x,y,z in sheet],quad,'paper')
    spindle('Ada','Крышка маслёнки','HandL',[(.035,.039,.034,0,0),(.040,.040,.035,0,0),(.044,.034,.03,0,0)],'metal')
    spindle('Miron','Обломок мела','HandR',[(.023,.0065,.006,0,0),(.072,.006,.005,0,0),(.079,.003,.005,0,0)],'paper',12)
    v=[(-.08,.04,0),(0,.055,-.033),(.08,.04,0),(0,.055,.035),(0,.09,0),(0,.021,-.003)]
    mesh('Lida','Бумажная лодка','HandL',v,[(0,1,5),(1,2,5),(2,3,5),(3,0,5),(0,4,1),(2,3,4)],'paper')
    spindle('Lev','Восковой валик','HandL',[(.024,.024,.024,0,0),(.032,.027,.027,0,0),(.118,.026,.026,0,0),(.124,.022,.022,0,0)],'wax')
    spindle('Savva','Колокольный шнур','HandR',[(.035,.006,.006,0,0),(.065,.006,.006,0,.006),(.11,.008,.008,0,.018),(.19,.007,.007,0,.032),(.27,.007,.007,.015,.062)],'scarf',12)
    spindle('hero','Домашний ключ','HandR',[(.028,.014,.005,0,0),(.043,.013,.005,0,0),(.047,.004,.004,0,0),(.102,.004,.004,0,0),(.11,.011,.005,0,0)],'metal',16)
    spindle('NPC00399','Рейка','HandL',[(.014,.012,.005,0,0),(.182,.012,.005,0,0)],'wax',8)
    spindle('NPC01321','Испытательная клемма','HandR',[(.025,.015,.008,0,0),(.038,.016,.008,0,0),(.05,.009,.006,0,0)],'metal',8)
    spindle('NPC00976','Плетёная корзина','HandL',[(.044,.046,.039,0,0),(.057,.058,.050,0,0),(.124,.075,.063,0,0),(.131,.077,.064,0,0)],'wax',22)
    def headpiece(role,label,rows,mat):
        variant=api.read_profiles()[role]['model'];b=Body(variant);basis=GEOMETRY[variant].data.bones['Head'].matrix_local.inverted();verts=[];faces=[];seg=24
        for x,y,z,rx,rz in rows:
            for j in range(seg):
                t=2*math.pi*j/seg;verts.append(tuple(basis@Vector(local(b.point(x+rx*math.cos(t),y,z+rz*math.sin(t))))))
        for i in range(len(rows)-1):
            for j in range(seg):
                a=i*seg+j;b=i*seg+(j+1)%seg;faces.append((a,a+seg,b+seg,b))
        o=mesh(role,label,'Head',verts,faces,mat)
        for p in o.data.polygons:p.use_smooth=True
    headpiece('Savva','Подстриженная борода',[(0,1.469,-.032,.016,.033),(0,1.486,-.032,.056,.064),(0,1.512,-.028,.073,.071),(0,1.527,-.021,.074,.074)],'hair')
    for sg in [-1,1]:
        headpiece('Miron','Усы '+str(sg),[(sg*.024,1.538,-.090,.005,.005),(sg*.016,1.545,-.098,.015,.005),(sg*.007,1.551,-.098,.005,.003)],'hair')
        for j in range(5):
            xx=sg*(.079+.003*j);yy=1.57-.029*j;zz=.02+.004*j
            headpiece('Lida','Коса '+str(sg)+'·'+str(j),[(xx,yy-.020,zz,.006,.009),(xx,yy-.008,zz,.015,.018),(xx,yy+.010,zz,.016,.017),(xx,yy+.021,zz,.007,.01)],'hair')
    headpiece('Ada','Рабочая косынка',[(0,1.648,.009,.091,.094),(0,1.670,.012,.095,.099),(0,1.695,.016,.085,.093)],'scarf')

def stage(scene,col):
    def point(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
    def light(pos,energy,size,color):
        l=bpy.data.lights.new('Softbox','AREA');l.energy=energy;l.shape='DISK';l.size=size;l.color=color
        obj=bpy.data.objects.new('Softbox',l);col.objects.link(obj);obj.location=pos;point(obj,(0,0,1))
    bpy.ops.mesh.primitive_plane_add(size=150);ground=bpy.context.object;ground.name='Пол · фотостудия'
    for existing in list(ground.users_collection):existing.objects.unlink(ground)
    col.objects.link(ground);floor=bpy.data.materials.new('Пол · матовый сланец');floor.diffuse_color=api._colour('425452');ground.data.materials.append(floor)
    light((2.4,4.4,5.3),520,5,(1,.87,.72));light((-4,3,2.5),305,4,(.72,.89,1));light((0,-1.5,5),720,4,(.78,.96,1))
    cam=bpy.data.cameras.new('Актёрская проба');obj=bpy.data.objects.new('Актёрская проба',cam);col.objects.link(obj);obj.location=(0,9,2.05);point(obj,(0,0,1.01))
    cam.type='ORTHO';cam.ortho_scale=5.65;scene.camera=obj
    scene.world=bpy.data.worlds.new('Рассеянный свет');scene.world.color=(.24,.29,.29)
    scene.render.engine='CYCLES';scene.cycles.samples=12;scene.render.resolution_x=1280;scene.render.resolution_y=720;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
                area.spaces.active.overlay.show_overlays=False
                area.spaces.active.shading.color_type='MATERIAL'

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;scene.name='Меридиан · Кастинг'
    scene.render.fps=RATE;scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='METERS'
    for name in ('cast.json','motions.json','apply_profile.py','README.md'):
        text=bpy.data.texts.new(name);text.write((HERE/name).read_text(encoding='utf8'))
    bank=json.loads((HERE/'motions.json').read_bytes())
    templates=group('Library · Six skeletons',scene);props=group('Library · Props',scene)
    cast=group('Свидетели · На площадке',scene);reserve=group('Костюмерная · Ещё пять',scene);studio=group('Фотостудия',scene)
    mats={k:material(k,*v) for k,v in {**PALETTE,'paper':('d7ceb1',.88),'wax':('77563a',.48)}.items()}
    reference=Body('adult_m')
    for variant in SIZES:
        body=Body(variant);body.shape();rig=build_armature(body,templates,reference);GEOMETRY[variant]=rig
        for part,components in body.meshes.items():native_mesh(body,part,components,rig,templates,mats)
    for key,spec in bank['clips'].items():build_action(bank,key,spec,GEOMETRY['adult_m'])
    prop_geometry(props,mats);templates.hide_render=True;templates.hide_viewport=True;props.hide_render=True;props.hide_viewport=True
    for i,key in enumerate(('Ignat','Ada','Miron','Lida','Savva','Lev')):
        rig=api.spawn_profile(key,((2.5-i)*.79,0,0),cast)
        rig.rotation_euler.z=math.radians((-13,12,-8,-12,10,14)[i])
    for i,key in enumerate(('hero','Vera','NPC00399','NPC00976','NPC01321')):
        api.spawn_profile(key,((2-i)*.84,0,0),reserve)
    reserve.hide_render=True;reserve.hide_viewport=True
    for suffix,key in [('Nina','NPC00399'),('Dasha','NPC00976'),('Yur','NPC01321')]:
        entry=bpy.data.collections.new('City.'+suffix);entry.use_fake_user=True
        entry.asset_mark();entry.asset_data.description='Один житель. Подошвы в исходной позе на уровне местного Z=0.'
        api.spawn_profile(key,(0,0,0),entry)
    profiles=api.read_profiles()
    for variant in SIZES:
        key=next(k for k,p in profiles.items() if k.startswith('NPC') and p['model']==variant and k not in ('NPC00399','NPC00976','NPC01321'))
        entry=bpy.data.collections.new('Base.'+variant);entry.use_fake_user=True;entry.asset_mark()
        entry.asset_data.description='Архетип '+variant+', одиночная редактируемая фигура для города.'
        sample=api.spawn_profile(key,(0,0,0),entry,play=False)
        api.use_action(sample,'baby_carry' if variant=='infant' else 'walk')
    stage(scene,studio)
    scene['sample_profile']='Vera';scene['sample_action']='family_receive'
    scene.frame_set(16);scene.frame_start=1;scene.frame_end=100
    active=next(o for o in cast.objects if o.get('profile_id')=='Ignat')
    bpy.ops.object.select_all(action='DESELECT');active.select_set(True);bpy.context.view_layer.objects.active=active
    scene.render.filepath='//reference.png';bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'Meridian_Cast.blend'),compress=True)
    bpy.ops.render.render(write_still=True)
    print('MERIDIAN: six skeleton types,',len(bank['clips']),'native actions,',len(api.read_profiles()),'passport IDs')
if __name__=='__main__':main()

