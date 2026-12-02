"""Queries the as-built Blender geometry. Run inside street.blend, or import collect() from a local study."""
from pathlib import Path
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import json

def dims(v):return [round(float(c),6) for c in v]
def islands(mesh):
    remaining=set(range(len(mesh.vertices)));adj={i:[] for i in remaining}
    for edge in mesh.edges:
        a,b=edge.vertices;adj[a].append(b);adj[b].append(a)
    while remaining:
        start=remaining.pop();seen=[start];stack=[start]
        while stack:
            for n in adj[stack.pop()]:
                if n in remaining:remaining.remove(n);seen.append(n);stack.append(n)
        yield seen
def collect():
    scene=bpy.context.scene
    plate=next(o for o in scene.objects if o.type=='FONT' and o.data.body=='КАНАТНАЯ' and o.location.x>0)
    basis=plate.matrix_world.to_3x3()
    # The font face sits 7 mm above the board. Origin for a replacement badge is the actual wood face.
    n=(basis@Vector((0,0,1))).normalized()
    p=plate.matrix_world.translation-n*.007
    red=next(o for o in bpy.data.collections['Правая сторона · 10'].objects if o.type=='MESH' and o.data.materials[0].name=='red')
    centres=[red.matrix_world@(sum((red.data.vertices[i].co for i in ids),Vector((0,0,0)))/len(ids)) for ids in islands(red.data)]
    # Nearest service wheel to the approach. Its plane normal points out from the right shop.
    wheel=min(centres,key=lambda p:p.y)
    floor=next(o for o in bpy.data.collections['Мостовая · колотый камень и лотки'].objects if o.type=='MESH' and o.data.materials[0].name=='water')
    camera=scene.objects['01 · Улица · глаза 1,65 м'];pool_candidates=[]
    for poly in floor.data.polygons:
        if len(poly.vertices)!=20:continue
        centre=floor.matrix_world@poly.center;screen=world_to_camera_view(scene,camera,centre)
        if screen.z>0 and 0.04<screen.x<.96 and .03<screen.y<.46:
            pool_candidates.append(((screen.x-.25)**2+(screen.y-.18)**2,centre,poly.normal.copy(),screen))
    _,pool,normal,uv=min(pool_candidates,key=lambda item:item[0])
    if normal.z<0:normal=-normal
    return {
        'space':'Blender world in metres, +Z up; camera UV origin bottom left',
        'plate':{'object':plate.name,'world_m':dims(p),'outward_normal':dims(n),'right':dims((basis@Vector((1,0,0))).normalized()),'vertical':[0,0,1],'usable_width_m':1.38,'usable_height_m':.32,'face_offset_m':.007,'hide_existing_lettering_for_replacement':plate.name},
        'handwheel':{'world_m':dims(wheel),'outward_normal':[-1,0,0],'up':[0,0,1],'axis_tangent':[0,-1,0], 'radius_m':.14,'section_radius_m':.027, 'material':'red','carrier_collection':'Правая сторона · 10'},
        'puddle':{'world_m':dims(pool),'surface_normal':dims(normal),'camera_uv':dims(uv)[:2],'material':'water','carrier_collection':'Мостовая · колотый камень и лотки','offset_for_ripple_m':.0015},
        'materials':{'dry_substrate':['brick0','brick1','brick2','plaster','slateplaster','mortar'],'wet_stone':['sett0','sett1','sett2','sett3','grout'],'workshop':['cedar','edgewood','wetwood','endgrain','rope'],'pipe':['iron','copper','oxide','bronze','red'],'lamp':['paper','bronze'],'roof':['tile0','tile1','tile2','lead']},
        'view':{'camera':camera.name,'world_m':dims(camera.location),'forward':dims(camera.matrix_world.to_quaternion()@Vector((0,0,-1))),'focal_mm':camera.data.lens,'detail_camera':'02 · Вскрытая насосная','color_transform':scene.view_settings.view_transform,'exposure_ev':scene.view_settings.exposure,'fps':scene.render.fps},
        'daylight_note':'Сохранять размер и положение источников исходного B при материальном сравнении. Свет внутри бумаги. Для дневного эксперимента отдельно менять физическое небо и сохранять выбранную экспозицию в метаданных.'}
if __name__=='__main__':
    result=collect();(Path(__file__).resolve().parent/'study_hooks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
    print(json.dumps({k:result[k] for k in ['plate','handwheel','puddle']},ensure_ascii=False))

