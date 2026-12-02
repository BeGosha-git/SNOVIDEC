"""Run in a clean Blender process. Validate three standalone native style trials."""
from pathlib import Path
import hashlib
import json
import math
import shutil
import struct
import tempfile
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
def check(ok,note):
    if not ok:raise ValueError(note)
def image_size(file):
    with file.open('rb') as stream:header=stream.read(24)
    check(header[:8]==b'\x89PNG\r\n\x1a\n',str(file));return struct.unpack('>II',header[16:])

def walk_check(name,scene,graph):
    sin=math.sin
    centers={'A_salt':lambda y:1.4*sin((y-5)*.16)+.046*y,'B_lantern':lambda y:.83*sin(.23*y+.18)+.40*sin(.40*y-.35)+.038*y,
             'C_glass':lambda y:.95*sin(y*.121-.6)+.032*y}
    levels={'A_salt':lambda y:2.85-.145*y,'B_lantern':lambda y:.036*y+.12*sin(y*.29)+.045*sin(.73*y),
            'C_glass':lambda y:.093*y+.13*sin(y*.15)}
    missing=[];blocked=[];samples=0;previous={};max_step=0
    for i in range(37):
        y=i*.5
        for offset in (-.34,0,.34):
            x=centers[name](y)+offset;z=levels[name](y)
            hit,p,_,_,obj,_=scene.ray_cast(graph,Vector((x,y,z+.53)),Vector((0,0,-1)),distance=1.15)
            if not hit:missing.append([round(x,3),round(y,3)]);continue
            if offset in previous:max_step=max(max_step,abs(previous[offset]-p.z))
            previous[offset]=p.z;samples+=1
            if scene.ray_cast(graph,p+Vector((0,0,.06)),Vector((0,0,1)),distance=1.74)[0]:blocked.append([round(x,3),round(y,3)])
    # These are discrete street samples. Keep any exception visible in the recorded report.
    return dict(sample_length_m=18,strip_width_m=.68,supported=samples,expected=111,
                missing_ground=missing,overhead_contacts=blocked,largest_half_metre_height_change_m=round(max_step,3))

def verify(folder):
    all_images={}
    for name in ('street','detail'):
        path=folder/(name+'.png');size=image_size(path)
        check(path.stat().st_size>60_000,folder.name+' '+name);all_images[name]=size
    check(all_images['street'][0]>=1440 and all_images['street'][1]>=900,folder.name+' size')
    for name in ('PROMPT.md','build.py','README.md','street.blend'):check((folder/name).is_file(),folder.name+' '+name)
    # Relocation proves packing and portability independently of the authoring directory.
    with tempfile.TemporaryDirectory() as temporary:
        standalone=Path(temporary)/'street.blend'
        shutil.copyfile(folder/'street.blend',standalone)
        bpy.ops.wm.open_mainfile(filepath=str(standalone),use_scripts=False)
        scene=bpy.context.scene;check(scene.camera is not None,'missing camera '+folder.name)
        check(not bpy.data.libraries,'external .blend in '+folder.name)
        bad=[i.name for i in bpy.data.images if i.source in ('FILE','TILED','SEQUENCE') and not i.packed_file]
        check(not bad,folder.name+' unembedded images '+str(bad))
        fonts=[f.name for f in bpy.data.fonts if f.filepath not in ('','<builtin>') and not f.packed_file]
        check(not fonts,folder.name+' unembedded fonts '+str(fonts))
        cost={};instances=total=0
        graph=bpy.context.evaluated_depsgraph_get()
        street_cam=next(o for o in scene.objects if o.type=='CAMERA' and o.name.startswith('01'))
        eye=street_cam.matrix_world.translation.copy()
        floor=scene.ray_cast(graph,eye,Vector((0,0,-1)),distance=5)
        check(floor[0],folder.name+' missing ground below camera')
        eye_z=round(eye.z-floor[1].z,4)
        check(abs(eye_z-1.65)<.04,folder.name+' eye height')
        corridor=walk_check(folder.name,scene,graph)
        for item in graph.object_instances:
            ob=item.object
            if ob.type not in ('MESH','CURVE','SURFACE','FONT'):continue
            data=ob.data
            key=(data.as_pointer(),ob.type)
            if key not in cost:
                mesh=ob.to_mesh()
                if not mesh:continue
                mesh.calc_loop_triangles();cost[key]=len(mesh.loop_triangles);ob.to_mesh_clear()
            total+=cost[key];instances+=1
        check(total>1000 and len(bpy.data.materials)>4,folder.name+' geometry')
        return dict(blend_sha256=hashlib.sha256(standalone.read_bytes()).hexdigest(),resolution=all_images,materials=len(bpy.data.materials),
                    cameras=len([o for o in scene.objects if o.type=='CAMERA']),evaluated_geometry_instances=instances,
                    unique_evaluated_triangles=sum(cost.values()),visible_evaluated_triangles=total,
                    packed_images=len([i for i in bpy.data.images if i.packed_file]),external_libraries=0,
                    eye_height_above_actual_mesh_m=eye_z,walk_corridor=corridor)

if __name__=='__main__':
    result={p.name:verify(p) for p in sorted((ROOT/'visual_trials').glob('*')) if p.is_dir() and (p/'street.blend').is_file()}
    check(len(result)==3 and len({v['blend_sha256'] for v in result.values()})==3,'three distinct streets')
    (ROOT/'validation/visual_trials.json').write_text(json.dumps({'blender':bpy.app.version_string,'trials':result,'status':'passed'},ensure_ascii=False,indent=2),'utf8')
    print('VERIFIED THREE RELOCATED STREETS',flush=True)
