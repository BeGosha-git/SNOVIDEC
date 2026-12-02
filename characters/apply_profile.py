"""Use in Blender's Text Editor, Python Console, or by importing from build_cast.py."""
import json
import math
from functools import lru_cache
from pathlib import Path
import bpy
from mathutils import Vector

@lru_cache(maxsize=1)
def read_profiles():
    text=bpy.data.texts.get("cast.json")
    if text: return json.loads(text.as_string())['profiles']
    return json.loads((Path(__file__).resolve().parent/'cast.json').read_bytes())['profiles']

def _colour(hexcode):
    vals=[int(hexcode[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(((v+.055)/1.055)**2.4 if v>.04045 else v/12.92 for v in vals)+(1.,)

def _dye(mat,colour):
    m=mat.copy();rgba=_colour(colour);m.diffuse_color=rgba
    m.node_tree.nodes['Material base'].outputs[0].default_value=rgba
    return m

def use_action(rig,clip_id,at=1):
    """Assign a reusable Action slot to a named actor. Frame one is the start."""
    action=bpy.data.actions.get('ACT.'+clip_id)
    if not action: raise KeyError(clip_id)
    anim=rig.animation_data_create();anim.action=action;anim.action_slot=action.slots[0]
    bpy.context.scene.frame_set(round(at))
    return action

def _hand_prop(rig,role):
    templates=bpy.data.collections.get('Library · Props')
    if not templates: return
    for source in templates.objects:
        if source.get('role')!=role:continue
        obj=source.copy();rig.users_collection[0].objects.link(obj)
        obj.name=role+' · '+str(source.get('label','Предмет'))
        obj.parent=rig;obj.parent_type='BONE';obj.parent_bone=source['bone']
        seg=rig.data.bones[source['bone']].length
        obj.location=(0,-seg,0)
        obj['attached_prop']=True

def spawn_profile(profile_id,where=(0,0,0),collection=None,play=True):
    """Make an editable actor. All lookups use the embedded profile data and library objects."""
    profile=read_profiles().get(profile_id)
    if profile is None: raise KeyError('Неизвестный ID '+profile_id)
    template=bpy.data.objects.get('RIG.'+profile['model'])
    if not template: raise ValueError('Откройте Meridian_Cast.blend или добавьте из него коллекции Library.')
    target=collection or bpy.context.scene.collection
    rig=template.copy();rig.data=template.data.copy();rig.data.name=profile_id+' · Skeleton'
    rig.name=profile_id+' · '+profile['name_ru'];target.objects.link(rig)
    rig.animation_data_clear();rig.show_in_front=False;rig.display_type='WIRE'
    rig['profile_id']=profile_id;rig['role']=profile['name_ru'];rig['mark']=profile['mark'];rig['wardrobe']=profile['wardrobe']
    rig['read_height_m']=profile['height_m'];rig['face']=profile['face']
    s=profile['height_m']/template['bind_height_m']
    rig.scale=(s,)*3;rig.location=(where[0],where[1],where[2]-template['sole_offset_m']*s)
    hair=profile['hair']
    tone='908d80' if ('сед' in hair or 'сереб' in hair) else '776b54' if 'рус' in hair else '955f42' if 'мед' in hair else '332e2c' if 'чёр' in hair else '493a33'
    colours={'coat':profile['colour'],'hair':tone,'skin':profile['skin']};mats={}
    for component in template.children:
        if component.type!='MESH':continue
        tag=component['part']
        enabled=tag=='body' or tag=='gear_'+profile['wardrobe'] or tag=='gear_high_cuff' and profile['wardrobe']!='vera' or tag=='gear_bun' and profile['bun']
        piece=component.copy()
        if tag=='body':
            piece.data=component.data.copy()
            for morph,amount in profile['face'].items():piece.data.shape_keys.key_blocks[morph].value=amount
        piece.name=profile_id+'.'+tag;target.objects.link(piece);piece.parent=rig
        piece.hide_viewport=not enabled;piece.hide_render=not enabled
        for mod in piece.modifiers:
            if mod.type=='ARMATURE':mod.object=rig
        for i,slot in enumerate(piece.material_slots):
            mat=slot.material
            if not mat:continue
            key=mat.get('layer','')
            if key not in colours:continue
            if key not in mats:mats[key]=_dye(mat,colours[key])
            slot.link='OBJECT';slot.material=mats[key]
    _hand_prop(rig,profile_id)
    if play:use_action(rig,profile['hero_clip'])
    return rig

def show_action_markers(rig):
    """Copy the active Action's subject markers to the current Timeline for scrubbing."""
    scene=bpy.context.scene;action=rig.animation_data.action
    for marker in list(scene.timeline_markers):
        if marker.name.startswith('CAST · '):scene.timeline_markers.remove(marker)
    for marker in action.pose_markers:scene.timeline_markers.new('CAST · '+marker.name,frame=marker.frame)
    scene.frame_start=1;scene.frame_end=math.ceil(action.frame_end)
    return len(action.pose_markers)

def choose(profile_id='Vera',clip_id=None):
    scene=bpy.context.scene
    previous=scene.objects.get(scene.get('fitting_actor',''))
    rig=spawn_profile(profile_id,(0,-3,0))
    if clip_id:use_action(rig,clip_id)
    if previous and previous.get('fitting_room'):
        for child in list(previous.children):bpy.data.objects.remove(child,do_unlink=True)
        bpy.data.objects.remove(previous,do_unlink=True)
    rig['fitting_room']=True;scene['fitting_actor']=rig.name
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True);bpy.context.view_layer.objects.active=rig;show_action_markers(rig)
    return rig

if __name__=='__main__':
    scene=bpy.context.scene
    choose(scene.get('sample_profile','Vera'),scene.get('sample_action','') or None)

