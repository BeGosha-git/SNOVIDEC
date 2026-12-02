"""Open each final street in isolation, compare cameras and inspect the walkable lane."""
from pathlib import Path
import json
import shutil
import sys
import tempfile
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from check_trials import walk_check
ROOT=HERE.parent;LOOKS=ROOT/'visual_trials'/'looks'

def signature(o):
    return {'matrix_world':[[float(f) for f in row] for row in o.matrix_world],
            'lens':o.data.lens,'shift':[o.data.shift_x,o.data.shift_y]}

def verify(folder):
    stored=json.loads((folder/'check.json').read_bytes())
    bpy.ops.wm.open_mainfile(filepath=str(LOOKS.parent/folder.name/'street.blend'),use_scripts=False)
    source={o.name:signature(o) for o in bpy.context.scene.objects if o.type=='CAMERA'}
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'looks.blend';shutil.copyfile(folder/'looks.blend',path)
        bpy.ops.wm.open_mainfile(filepath=str(path),use_scripts=False)
        sc=bpy.context.scene;assert not bpy.data.libraries
        bad=[i.name for i in bpy.data.images if i.source in ('FILE','TILED','SEQUENCE') and not i.packed_file]
        assert not bad,bad
        assert all(f.filepath in ('','<builtin>') or f.packed_file for f in bpy.data.fonts)
        for frame in (1,25,49,73):
            sc.frame_set(frame)
            assert source=={o.name:signature(o) for o in sc.objects if o.type=='CAMERA'},folder.name
        graph=bpy.context.evaluated_depsgraph_get();eye=sc.camera.matrix_world.translation
        supported,p,_,_,_,_=sc.ray_cast(graph,eye,(0,0,-1),distance=4)
        assert supported and abs(eye.z-p.z-1.65)<.04,folder.name
        corridor=walk_check(folder.name,sc,graph)
        assert not (corridor['missing_ground'] or corridor['overhead_contacts']),corridor
        signal=Vector(stored['signal']['signal']);line=signal-eye
        hit,point,_,_,actor,_=sc.ray_cast(graph,eye,line.normalized(),distance=line.length+.09)
        assert hit and actor and any('Пост приливной службы' in c.name for c in actor.users_collection),(folder.name,actor.name if actor else None)
        return dict(camera_match_all_frames=True,files_packed=True,eye_height_m=round(eye.z-p.z,4),
                    signal_first_visible_object=actor.name,central_walk=corridor,
                    minimum_store_edge_distance_to_axis_m=min(x['nearest_edge_axis_m'] for x in stored['refinements']['working_stores']))

if __name__=='__main__':
    names=('A_salt','B_lantern','C_glass')
    out={k:verify(LOOKS/k) for k in names}
    (ROOT/'validation'/'looks_native.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
    print('VERIFIED 3 RELOCATED LOOK SETS AND 12 CAMERA STATES')
