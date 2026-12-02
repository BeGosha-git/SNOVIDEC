"""Build D01 natively from the survey and render five fixed review views in Cycles."""
import json
import math
from pathlib import Path
import sys
import time
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from materials import all_materials,LIB
from dressing import dress, line, shell
from groves import plant_groves
from working_gear import equip
from coastal_ground import footings
from harbour_life import dress_coast

def device(scene):
    scene.render.engine='CYCLES';scene.cycles.device='CPU'
    pref=bpy.context.preferences.addons['cycles'].preferences
    for api in ('OPTIX','CUDA','HIP','METAL'):
        try:
            pref.compute_device_type=api;pref.refresh_devices()
            available=[d for d in pref.devices if d.type==api]
            if available:
                for d in pref.devices:d.use=d in available
                scene.cycles.device='GPU';return [d.name for d in available]
        except (RuntimeError,TypeError):continue
    return ['CPU']

def lighting(s,cameras):
    world=bpy.data.worlds.new('Просвет после дождя');s.world=world;world.use_nodes=True;tree=world.node_tree;n=tree.nodes;l=tree.links
    env=n.new('ShaderNodeTexEnvironment');env.image=bpy.data.images.load(str(LIB/'kloofendal_overcast'/'sky.hdr'),check_existing=True)
    source=n.get('Background');l.new(env.outputs[0],source.inputs['Color']);source.inputs['Strength'].default_value=.69
    tex=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');l.new(tex.outputs['Normal'],sep.inputs[0])
    sky=n.new('ShaderNodeValToRGB');r=sky.color_ramp;r.elements[0].position=.012;r.elements[0].color=(.68,.74,.76,1)
    r.elements[1].position=.63;r.elements[1].color=(.18,.295,.43,1);l.new(sep.outputs['Z'],sky.inputs[0])
    no=n.new('ShaderNodeTexNoise');no.inputs['Scale'].default_value=4;no.inputs['Detail'].default_value=5;l.new(tex.outputs['Normal'],no.inputs[0])
    cloud=n.new('ShaderNodeMixRGB');cloud.blend_type='MULTIPLY';cloud.inputs[0].default_value=.42;l.new(sky.outputs[0],cloud.inputs[1]);l.new(no.outputs[0],cloud.inputs[2])
    # Let the real overcast dome supply the cloud detail that is visible between roofs.
    dome=n.new('ShaderNodeMixRGB');dome.inputs[0].default_value=.74;l.new(cloud.outputs[0],dome.inputs[1]);l.new(env.outputs[0],dome.inputs[2])
    visible=n.new('ShaderNodeBackground');l.new(dome.outputs[0],visible.inputs[0]);visible.inputs['Strength'].default_value=.83
    rays=n.new('ShaderNodeLightPath');mix=n.new('ShaderNodeMixShader');l.new(rays.outputs['Is Camera Ray'],mix.inputs[0]);l.new(source.outputs[0],mix.inputs[1]);l.new(visible.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],n.get('World Output').inputs[0])
    rec=next((c for c in cameras if 'street' in c['name'].lower()),cameras[0]);f=Vector(rec['target'])-Vector(rec['eye']);f.z=0;f.normalize()
    # The opening between the two roof lines lets the raking sun reach the stairs.
    side=Vector((-f.y,f.x,0));inc=(side*.55+f*.82+Vector((0,0,-.72))).normalized()
    d=bpy.data.lights.new('Солнце над проливом','SUN');d.energy=2.20;d.angle=math.radians(3.0);d.color=(1,.868,.711)
    ob=bpy.data.objects.new(d.name,d);s.collection.objects.link(ob);ob.rotation_euler=inc.to_track_quat('-Z','Y').to_euler()
    s.view_settings.view_transform='AgX';s.view_settings.look='None';s.view_settings.exposure=.28
    s.view_layers[0].use_pass_mist=True;world.mist_settings.start=26;world.mist_settings.depth=238;world.mist_settings.falloff='QUADRATIC'
    ct=bpy.data.node_groups.new('Морской воздух · только по глубине','CompositorNodeTree');s.compositing_node_group=ct
    ct.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    layers=ct.nodes.new('CompositorNodeRLayers')
    strength=ct.nodes.new('ShaderNodeMath');strength.operation='MULTIPLY';strength.inputs[1].default_value=.085;ct.links.new(layers.outputs['Mist'],strength.inputs[0])
    air=ct.nodes.new('ShaderNodeMixRGB');ct.links.new(strength.outputs[0],air.inputs[0]);ct.links.new(layers.outputs['Image'],air.inputs[1]);air.inputs[2].default_value=(.43,.52,.55,1)
    ct.links.new(air.outputs[0],ct.nodes.new('NodeGroupOutput').inputs[0])

def camera(scene,name,eye,target,lens):
    cam=bpy.data.cameras.new(name);cam.lens=lens;cam.clip_start=.07;cam.clip_end=2200
    ob=bpy.data.objects.new(name,cam);scene.collection.objects.link(ob);ob.location=eye
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler();return ob

def practical_lamps(scene,cameras):
    eyes=[Vector(c['eye']) for c in cameras];found=[]
    graph=bpy.context.evaluated_depsgraph_get()
    for item in graph.object_instances:
        ob=item.object
        if ob.type!='MESH' or not any(m and m.name=='windowlight' for m in ob.data.materials):continue
        matrix=item.matrix_world.copy()
        if min((matrix.translation-e).length for e in eyes)>32:continue
        for face in ob.data.polygons:
            m=ob.data.materials[face.material_index]
            if not m or m.name!='windowlight' or not .019<face.area<.049:continue
            normal=(matrix.to_3x3()@face.normal).normalized()
            if abs(normal.z)>.15:continue
            loc=matrix@face.center+normal*.13
            if any((loc-old).length<10 for old in found):continue
            if len(found)<9:found.append(loc)
    for i,loc in enumerate(found):
        bulb=bpy.data.lights.new(f'Рабочий фонарь {i+1:02d}','POINT')
        bulb.energy=62;bulb.color=(1,.56,.28);bulb.shadow_soft_size=.12
        obj=bpy.data.objects.new(bulb.name,bulb);scene.collection.objects.link(obj);obj.location=loc
    return [list(p) for p in found]

def market_lamp(scene,buildings):
    market=next(b for b in buildings if b['id']=='B00050')
    door=Vector(market['door']);inside=Vector(market['center'])-door;inside.z=0;inside.normalize()
    right=inside.cross(Vector((0,0,1)))
    graph=bpy.context.evaluated_depsgraph_get()
    for offset in (.62,-.62,.37,-.37):
        origin=door+inside*.49+right*offset+Vector((0,0,1.7))
        hit,ceiling,_,_,_,_=scene.ray_cast(graph,origin,(0,0,1),distance=3.1)
        if not hit or ceiling.z-origin.z<.61:continue
        center=ceiling-Vector((0,0,.38));rings=[];faces=[]
        for radius,z in ((.025,.12),(.088,.072),(.099,-.018),(.074,-.089),(.023,-.12)):
            for i in range(32):
                theta=i*math.tau/32;rings.append(center+Vector((radius*math.cos(theta),radius*math.sin(theta),z)))
        for i in range(4):
            for j in range(32):
                a=i*32+j;b=i*32+(j+1)%32;faces.append((a,b,b+32,a+32))
        shell(scene.collection,'Молочный плафон у прилавка',rings,faces,'windowlight')
        line(scene.collection,'Подвес к своду рынка',[[ceiling,center+Vector((0,0,.115))]],'iron',.009)
        bulb=bpy.data.lights.new('Свет у прилавка','POINT');bulb.energy=85;bulb.color=(1,.67,.42);bulb.shadow_soft_size=.12
        obj=bpy.data.objects.new(bulb.name,bulb);scene.collection.objects.link(obj)
        obj.location=center-Vector((0,0,.135));return list(obj.location)
    return None

def build():
    from quarter import build_quarter
    bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
    bpy.context.preferences.filepaths.save_version=0;s.name='D01 · Морская набережная';s.unit_settings.system='METRIC'
    report=build_quarter(s);recs=report['cameras']
    if isinstance(recs,dict):recs=[dict(v,name=k) for k,v in recs.items()]
    report['cameras']=recs
    report['foundation_rings']=footings(s,report)
    report['dressing']=dress(s,report)
    report['trees']=plant_groves(s,report)
    report['market_lamp_xyz']=market_lamp(s,report['buildings'])
    report['street_works_xyz']=equip(s,report)
    report['coastal_relief']=dress_coast(s,report)
    report['materials']=all_materials()
    from deck_finish import finish
    finish(s,report)
    lighting(s,recs);report['practical_lamps_xyz']=practical_lamps(s,recs)
    for i,rec in enumerate(recs):
        rec['file']=f'view-{i+1:02d}.jpg'
        rec['camera_id']=f'D01-{i+1:02d} '+rec['name']
        ob=camera(s,rec['camera_id'],rec['eye'],rec['target'],rec.get('lens',rec.get('lens_mm',30)))
        marker=s.timeline_markers.new(rec['name'],frame=1+i*24);marker.camera=ob
    s.frame_end=1+(len(recs)-1)*24;s.frame_set(1);s.camera=s.objects[recs[0]['camera_id']]
    s.cycles.samples=64;s.cycles.use_denoising=True;s.cycles.pixel_filter_type='BLACKMAN_HARRIS';s.cycles.filter_width=1.55
    s.cycles.max_bounces=7;s.cycles.diffuse_bounces=3;s.cycles.glossy_bounces=4;s.cycles.transparent_max_bounces=7
    report['renderer']=device(s)
    s.render.resolution_x=1440;s.render.resolution_y=900;s.render.resolution_percentage=100
    s.render.image_settings.file_format='JPEG';s.render.image_settings.color_mode='RGB';s.render.image_settings.quality=95;s.render.filepath='//view-01.jpg'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.overlay.show_overlays=False
    s['district']='D01';s['style']='Память воды · Патина памяти';txt=bpy.data.texts.new('СТИЛЬ И ПРОМПТ');txt.write((HERE/'STYLE.md').read_text('utf8'))
    # Images remain available either inside the native file or at local relative paths.
    bpy.ops.file.pack_all();path=HERE/'D01.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=True)
    if path.stat().st_size>95*1024**2:
        for im in bpy.data.images:
            if im.packed_file and im.filepath and Path(bpy.path.abspath(im.filepath)).is_file():
                im.unpack(method='USE_ORIGINAL');im.filepath=bpy.path.relpath(im.filepath)
        bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=True)
    (HERE/'district.json').write_text(json.dumps(report,ensure_ascii=False,indent=1,default=list),'utf8')
    print('NATIVE D01',path.stat().st_size,'camera count',len(recs),flush=True)

def render(draft=False):
    bpy.ops.wm.open_mainfile(filepath=str(HERE/'D01.blend'),use_scripts=False);s=bpy.context.scene;device(s)
    rep=json.loads((HERE/'district.json').read_bytes());times={}
    for i,r in enumerate(rep['cameras']):
        s.frame_set(1+i*24);s.camera=s.objects[r['camera_id']]
        s.render.resolution_percentage=36 if draft else 100;s.cycles.samples=8 if draft else 64
        out=HERE/r['file']
        if draft:out=Path(bpy.app.tempdir)/('district-preview-'+r['file'])
        s.render.filepath=str(out);t=time.perf_counter();bpy.ops.render.render(write_still=True);times[r['file']]=round(time.perf_counter()-t,2)
        print('DISTRICT VIEW',out,times[r['file']],flush=True)
    if not draft:(HERE/'render-times.json').write_text(json.dumps(times,indent=2))

if __name__=='__main__':
    modes=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if modes[:1]==['portable']:
        target=Path(modes[1]).resolve()
        bpy.ops.wm.open_mainfile(filepath=str(HERE/'D01.blend'),use_scripts=False)
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
        bpy.ops.wm.open_mainfile(filepath=str(target),use_scripts=False)
        images=[im for im in bpy.data.images if im.source=='FILE']
        assert images and all(im.packed_file for im in images) and not bpy.data.libraries
        print('PORTABLE D01',target,target.stat().st_size,len(images),flush=True)
    else:
        if 'render' not in modes and 'preview' not in modes:build()
        if 'build' not in modes:render('preview' in modes)
