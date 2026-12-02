"""Reopen the world, audit native links and render the author's actual camera views."""
from pathlib import Path
import json
import sys
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
def require(condition,message):
    if not condition:raise ValueError(message)
def nearest_hit(scene,origin):
    return scene.ray_cast(bpy.context.evaluated_depsgraph_get(),Vector(origin),Vector((0,0,-1)),distance=4)

def run():
    result={};master=bpy.data.scenes['Меридиан · город у моря']
    for lib in bpy.data.libraries:
        dest=Path(bpy.path.abspath(lib.filepath,library=lib.parent)).resolve()
        require(dest.is_file() and dest.is_relative_to(ROOT),'Внешняя библиотека '+str(dest))
    missing=[i.name for i in bpy.data.images if i.source=='FILE' and not i.packed_file and not Path(bpy.path.abspath(i.filepath,library=i.library)).is_file()]
    require(not missing,'Отсутствующие изображения '+str(missing))
    require(len(master.collection.children['01 · Кварталы'].children)==41,'Кварталы')
    houses=[o for o in master.objects if o.get('passport','').startswith('design/addresses/')]
    require(len(houses)==1111 and len({o['passport'] for o in houses})==1111,'Дома')
    for ob in houses:
        spec=json.loads((ROOT/ob['passport']).read_bytes());x,y=spec['site']['footprint_xy'][0]
        require(abs(ob.location.x-x)<.002 and abs(ob.location.y-y)<.002,ob.name+' origin')
    result.update(buildings=len(houses),linked_districts=41,roads=sum(o.get('passport','').startswith('design/streets/') for o in master.objects),
        street_props=len(master.collection.children['04 · Уличная жизнь'].objects),
        port_objects=len(master.collection.children['05 · Порт'].objects),
        walking_people=master.collection.children['06 · Жители']['actors_shown'],
        registered_events=len(master.collection.children['07 · Пороги сюжета'].objects),
        packed_or_local_images=len(bpy.data.images),material_libraries=len(bpy.data.libraries))
    require(result['roads']==53 and result['street_props']==701 and result['walking_people']>0,'Состав города')
    routes={}
    for scene in bpy.data.scenes:
        if not scene.name.startswith('Прогулка'):continue
        bpy.context.window.scene=scene;locations=[]
        for f in [1,scene.frame_end//2,scene.frame_end]:
            scene.frame_set(f);eye=scene.camera.matrix_world.translation.copy()
            hit=nearest_hit(scene,eye);locations.append({'frame':f,'eye':list(eye),'surface':hit[4].name if hit[0] else None})
            require(hit[0],scene.name+' нет опоры '+str(f))
        require((Vector(locations[0]['eye'])-Vector(locations[-1]['eye'])).length>30,scene.name+' displacement')
        routes[scene.name]={'metres':scene['distance_m'],'frames':scene.frame_end,'samples':locations}
    require(len(routes)==2,'Две прогулки')
    result['routes']=routes
    if '--render' in sys.argv:
        bpy.context.window.scene=master
        preferences=bpy.context.preferences.addons['cycles'].preferences
        try:
            preferences.compute_device_type='OPTIX';preferences.refresh_devices()
            gpu=[d for d in preferences.devices if d.type=='OPTIX']
            if gpu:
                for device in preferences.devices:device.use=device in gpu
                master.cycles.device='GPU'
        except (TypeError,RuntimeError):pass
        master.render.resolution_x=1120;master.render.resolution_y=630;master.render.resolution_percentage=100
        master.cycles.samples=24;master.cycles.use_denoising=True
        for frame,name in [(1,'pier'),(96,'quay'),(192,'hill'),(288,'street'),(396,'city')]:
            master.frame_set(frame);master.render.filepath=str(ROOT/'images'/(name+'.png'))
            bpy.ops.render.render(write_still=True,scene=master.name)
            require(Path(master.render.filepath).stat().st_size>20000,name)
    bpy.context.window.scene=master;master.frame_set(1)
    result['blender']=bpy.app.version_string;result['status']='passed'
    (ROOT/'validation/world.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    print('MERIDIAN',result['status'],result['buildings'],result['walking_people'],routes.keys(),flush=True)

if __name__=='__main__':run()
