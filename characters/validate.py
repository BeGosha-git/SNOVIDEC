"""Run in a fresh Blender process against Meridian_Cast.blend. No file gets resaved."""
from pathlib import Path
import json
import math
import bpy

HERE=Path(__file__).resolve().parent
scene=bpy.context.scene
api=bpy.data.texts['apply_profile.py'].as_module()
bank=json.loads(bpy.data.texts['motions.json'].as_string())
profiles=api.read_profiles()
COUNT=0

def check(value,message):
    global COUNT
    COUNT+=1
    if not value:raise AssertionError(message)

def main():
    check(Path(bpy.data.filepath).name=='Meridian_Cast.blend','open native library')
    check(not bpy.data.libraries,'external libraries')
    check(not [im.name for im in bpy.data.images if im.source=='FILE' and not im.packed_file],'external images')
    check(len(profiles)==968 and len(bank['dreams'])==100 and len(bank['campaign_events'])==36,'story coverage')
    for name in ('cast.json','motions.json','apply_profile.py','README.md'):
        check(bpy.data.texts[name].as_string().strip()==(HERE/name).read_text(encoding='utf8').strip(),'embedded file '+name)
    for key in ('adult_m','adult_f','elder','youth','child','infant'):
        arm=bpy.data.objects['RIG.'+key];check(arm.type=='ARMATURE' and len(arm.data.bones)==42,key+' deform bones')
        items=[o for o in arm.children if o.get('part')=='body'];check(len(items)==1,key+' skinned body');o=items[0]
        check(o.modifiers[0].object==arm and len(o.vertex_groups)==42,key+' armature link')
        check(len(o.data.shape_keys.key_blocks)==5 and len(o.data.uv_layers)==1,key+' sculpt controls and UV')
        for v in o.data.vertices:check(0<len(v.groups)<=4 and abs(sum(g.weight for g in v.groups)-1)<1e-4,key+' normalized weights')
        check(arm.data.bones['FootL'].head_local.x<0<arm.data.bones['FootR'].head_local.x,key+' anatomical sides')
    native={a['clip_id']:a for a in bpy.data.actions if a.name.startswith('ACT.')}
    check(set(bank['clips'])==set(native) and len(native)==66,'native actions')
    playable=next(o for o in scene.objects if o.get('profile_id')=='Ignat')
    for key,a in native.items():
        spec=bank['clips'][key]
        check(a.asset_data is not None and len(a.slots)==1 and a.layers[0].strips[0].type=='KEYFRAME',key+' native asset')
        bag=a.layers[0].strips[0].channelbag(a.slots[0]);check(len(bag.fcurves)==42*4+3,key+' rotations and pelvis')
        check(all(c.keyframe_points for c in bag.fcurves),key+' nonempty curves')
        check({m.name:m.frame for m in a.pose_markers}=={e['id']:round(1+e['s']*30) for e in spec['events']},key+' event timing')
        check(abs(a.frame_end-(1+spec['duration_s']*30))<.001,key+' duration')
        api.use_action(playable,key);scene.frame_set(round(a.frame_end*.5))
        check(playable.animation_data.action==a and playable.animation_data.action_slot==a.slots[0],key+' pose evaluation')
    api.use_action(playable,'walk',1);start=playable.pose.bones['ThighL'].matrix.copy()
    scene.frame_set(17);finish=playable.pose.bones['ThighL'].matrix.copy()
    check(start.to_quaternion().rotation_difference(finish.to_quaternion()).angle>.28,'walk thigh really moves')
    for n in ['City.Nina','City.Dasha','City.Yur']+['Base.'+v for v in ('adult_m','adult_f','elder','youth','child','infant')]:
        c=bpy.data.collections[n]
        check(c.asset_data is not None and (c.instance_offset.length<1e-6),'linkable asset '+n)
        check(sum(o.type=='ARMATURE' for o in c.all_objects)==1 and all(o.type in ('ARMATURE','MESH') for o in c.all_objects),'single actor '+n)
        rig=next(o for o in c.all_objects if o.type=='ARMATURE')
        check(abs(rig.location.z+rig['sole_offset_m']*rig.scale.z)<1e-4,'sole origin '+n)
    active=next(o for o in scene.objects if o.get('profile_id')=='Vera')
    check(next(c for c in active.children if c.get('part')=='gear_vera').visible_get()==False or bpy.data.collections['Костюмерная · Ещё пять'].hide_viewport,'five actors stored separately')
    check(not next(c for c in active.children if c.get('part')=='gear_vera').hide_render and next(c for c in active.children if c.get('part')=='gear_high_cuff').hide_render,'Vera wears patched left boot')
    for d in bank['dreams'].values():check(d['actor'] in profiles and d['player_clip'] in native and d['witness_clip'] in native,'dream runtime links')
    check(all(clip in native for c in bank['campaign_events'].values() for clip in c),'campaign runtime links')
    scratch=bpy.data.collections.new('Validation scratch');scratch.use_fake_user=True
    for i,(key,p) in enumerate(profiles.items()):
        obj=api.spawn_profile(key,collection=scratch,play=False)
        check(obj['profile_id']==key and obj['wardrobe']==p['wardrobe'],key+' wardrobe')
        check(abs(obj['bind_height_m']*obj.scale.z-p['height_m'])<1e-5,key+' height')
        body=next(o for o in obj.children if o.get('part')=='body')
        for k,v in p['face'].items():check(abs(body.data.shape_keys.key_blocks[k].value-v)<.001,key+' '+k)
        check(all(m.type!='ARMATURE' or m.object==obj for c in obj.children for m in c.modifiers),key+' independent skin')
        check(p['hero_clip'] in native,key+' signature exists')
        for c in list(obj.children):bpy.data.objects.remove(c,do_unlink=True)
        bpy.data.objects.remove(obj,do_unlink=True)
        if (i+1)%24==0:bpy.data.orphans_purge(do_recursive=True)
    report={'blender_version':bpy.app.version_string,'checks_passed':COUNT,'profiles_spawned':968,'actions_evaluated':66,'editable_base_armatures':6,'standalone_actor_collections':9,'external_libraries':len(bpy.data.libraries)}
    (HERE/'verification.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print('BLENDER CHARACTER QA PASSED',COUNT,'checks; 968 spawned profiles, 66 evaluated actions, 6 skeletons, 9 linkable character collections')
if __name__=='__main__':main()

