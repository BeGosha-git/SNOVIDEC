"""Rebuild the four style studies directly from each original street.blend."""
import hashlib
import json
from pathlib import Path
import sys
import bpy
from bpy_extras.object_utils import world_to_camera_view

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from finishes import FRAMES,TITLES,apply_finish,family,light_states,engraving
from station import signal

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def configure_gpu(scene):
    try:
        pref=bpy.context.preferences.addons['cycles'].preferences
        pref.compute_device_type='OPTIX';pref.refresh_devices()
        found=[d for d in pref.devices if d.type=='OPTIX']
        if found:
            for d in pref.devices:d.use=d in found
            scene.cycles.device='GPU'
    except (TypeError,RuntimeError):pass

def capture(scene,path):
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    if not path.is_file():raise RuntimeError(str(path))

def camera_data(scene):
    c=scene.camera
    return {'name':c.name,'matrix_world':[[round(float(a),8) for a in row] for row in c.matrix_world],
            'lens_mm':c.data.lens,'sensor_width_mm':c.data.sensor_width,'shift':[c.data.shift_x,c.data.shift_y]}

def build(street,refined=True):
    source=HERE.parent/street/'street.blend';folder=HERE/street;folder.mkdir(exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False)
    if not refined:folder=folder/'previous';folder.mkdir(exist_ok=True)
    scene=bpy.context.scene;scene.camera=next(x for x in scene.objects if x.type=='CAMERA' and x.name.startswith('01'))
    bpy.context.preferences.edit.keyframe_new_interpolation_type='CONSTANT'
    bpy.context.preferences.filepaths.save_version=0
    signature=camera_data(scene);old_names=set(o.name for o in scene.objects)
    families={}
    for mat in list(bpy.data.materials):
        kind=family(mat.name)
        if kind and mat.node_tree:
            apply_finish(mat,kind);families.setdefault(kind,[]).append(mat.name)
    light_states(scene,street)
    upgrades={}
    if refined:
        from realism import refine_geometry,weather
        from quayside import dress
        from salt_relief import refine
        upgrades['salt_workshop']=refine(scene,street)
        upgrades['geometry']=refine_geometry(scene,street)
        upgrades['surfaces']=weather(scene,street)
        if street=='B_lantern':
            from lantern_paving import refine as fit_setts
            from quarry import apply as dress_stone
            upgrades['paving']=fit_setts(scene,street)
            upgrades['quarry']=dress_stone(scene)
        upgrades['working_stores']=dress(scene,street)
    station=signal(scene,street,previous=not refined);engraving(scene)
    scene.frame_start=1;scene.frame_end=73
    for f,title in zip(FRAMES,TITLES):scene.timeline_markers.new(title,frame=f)
    scene.render.engine='CYCLES';scene.cycles.use_denoising=True;scene.cycles.samples=64 if refined else 48;scene.cycles.seed=29;scene.cycles.use_animated_seed=False
    configure_gpu(scene)
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB';scene.render.image_settings.color_depth='8'
    scene.render.resolution_percentage=100;scene.render.filepath='//01.png';scene.frame_set(1)
    scene['source_sha256']=digest(source);scene['source_street']=street
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'looks.blend'),compress=True,relative_remap=True)
    original_count=len(old_names);assert old_names.issubset(scene.objects.keys())
    imgs={}
    # Read back the file before rendering so the deliverables match its saved state.
    bpy.ops.wm.open_mainfile(filepath=str(folder/'looks.blend'),use_scripts=False)
    scene=bpy.context.scene;configure_gpu(scene)
    unpacked=[im.name for im in bpy.data.images if im.source in ('FILE','TILED','SEQUENCE') and not im.packed_file]
    assert not unpacked and not bpy.data.libraries,(unpacked,bpy.data.libraries.keys())
    for i,(f,title) in enumerate(zip(FRAMES,TITLES),1):
        scene.frame_set(f);assert signature==camera_data(scene)
        path=folder/f'{i:02d}.png';capture(scene,path);imgs[str(f)]=digest(path)
    assert len(set(imgs.values()))==4
    film=scene.objects[station['puddle_object']]
    used={v for face in film.data.polygons for v in face.vertices}
    uv=[world_to_camera_view(scene,scene.camera,film.matrix_world@film.data.vertices[i].co) for i in used]
    station['camera_bounds_uv_bottom_left']=[min(v.x for v in uv),min(v.y for v in uv),max(v.x for v in uv),max(v.y for v in uv)]
    if refined and not any(.006<v.x<.994 and .006<v.y<.994 for v in uv):
        raise ValueError(street+' · отражение сигнала оказалось вне кадра')
    water=bpy.data.materials[station['water_material']]
    node=water.node_tree.nodes['Сохранённый свет']
    on=[(scene.frame_set(f),node.outputs[0].default_value)[1] for f in FRAMES]
    assert on==[0,0,0,1];station['memory_weights']=on
    # Control image has exactly the same frame, camera, noise seed, material and
    # lighting; only the remembered lamp is disconnected. The saved file stays intact.
    node.outputs[0].default_value=0;node.outputs[0].keyframe_insert(data_path='default_value',frame=73)
    scene.frame_set(73)
    capture(scene,folder/'04_present.png')
    node.outputs[0].default_value=1;node.outputs[0].keyframe_insert(data_path='default_value',frame=73)
    main_cam=scene.camera
    scene.camera=next(x for x in scene.objects if x.type=='CAMERA' and x.name.startswith('02'))
    detail_frame={'A_salt':1,'B_lantern':25,'C_glass':73}[street]
    scene.frame_set(detail_frame);capture(scene,folder/'detail.png');detail_camera=camera_data(scene);scene.camera=main_cam
    (folder/'check.json').write_text(json.dumps(dict(source=street,original_sha256=digest(source),original_objects=original_count,
        retained_objects=original_count,added_objects=len(scene.objects)-original_count,original_camera=signature,
        packed_images=sum(bool(im.packed_file) for im in bpy.data.images),samples=scene.cycles.samples,resolution=[scene.render.resolution_x,scene.render.resolution_y],
        frames=imgs,materials=families,signal=station,refinements=upgrades,detail_camera=detail_camera,detail_frame=detail_frame),ensure_ascii=False,indent=2),'utf8')
    print('COMPLETED STREET',street,flush=True)

if __name__=='__main__':
    streets=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['A_salt','B_lantern','C_glass']
    prior='--previous' in streets
    if prior:streets.remove('--previous')
    for label in streets:build(label,not prior)
