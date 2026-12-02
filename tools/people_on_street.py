"""Bake a 20-second slice of the supplied week to editable Actions and NLA strips."""
import bisect
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]

def path_sample(path,t):
    positions,distances,_=path;d=distances[-1]*max(0,min(.999999,t));i=max(0,bisect.bisect_right(distances,d)-1)
    a,b=map(Vector,positions[i:i+2]);f=(d-distances[i])/max(.0001,distances[i+1]-distances[i])
    return a.lerp(b,f),b-a

def populate(collection):
    src=ROOT/'characters/Meridian_Cast.blend'
    with bpy.data.libraries.load(str(src),link=False) as (loaded,dst):
        dst.collections=[c for c in loaded.collections if c in ('Library · Six skeletons','Library · Props')]
        dst.actions=[a for a in loaded.actions if a=='ACT.walk']
    sys.path.insert(0,str(ROOT/'characters'))
    from apply_profile import spawn_profile
    schedule=json.loads((ROOT/'world/survey/commutes.json').read_bytes());start=schedule['start_s'];candidates=[]
    for id,rows in schedule['walks'].items():
        for row in rows:
            if row[0]<=start and start+20<row[1]:
                path=schedule['paths'][row[2]];p,delta=path_sample(path,(start-row[0])/(row[1]-row[0]))
                candidates.append(((p-Vector((600,155,6))).length,id,row))
                break
    candidates.sort()
    placed=[];walk=bpy.data.actions['ACT.walk']
    for _,id,row in candidates[:18]:
        root=bpy.data.objects.new('Траектория · '+id,None);root.empty_display_size=.25;collection.objects.link(root)
        rig=spawn_profile(id,(0,0,0),collection,play=False);rig.parent=root
        animation=rig.animation_data_create();animation.action=None
        track=animation.nla_tracks.new();track.name='Движение стоп';strip=track.strips.new('Шаг',1,walk)
        strip.repeat=math.ceil(481/max(1,walk.frame_range[1]-walk.frame_range[0]));strip.frame_end=481
        root['resident']=id;root['route']=row[2];root['week_start_s']=start
        path=schedule['paths'][row[2]]
        for frame in [*range(1,481,6),480]:
            t=(start+(frame-1)/24-row[0])/(row[1]-row[0]);p,d=path_sample(path,t)
            root.location=p;root.rotation_euler.z=math.atan2(d.x,-d.y)
            root.keyframe_insert(data_path='location',frame=frame,group='Шаг по улице')
            root.keyframe_insert(data_path='rotation_euler',frame=frame,group='Направление')
            if frame==1:placed.append(p.copy())
        root.animation_data.action.name='Маршрут '+id+' · '+row[2]
    if not placed:raise ValueError('Нет действующих жителей в выбранном интервале')
    collection['actors_shown']=len(placed);collection['start_second_of_week']=start
    return placed
