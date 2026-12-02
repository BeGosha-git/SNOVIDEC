"""Author two real-time eye-height camera walks along connected streets of the city plan."""
import heapq
import math
from mathutils import Vector
import bpy

def path_between(streets,start,end):
    graph={};coords={}
    for street in streets:
        for edge in street['segments']:
            if not edge.get('walkable',True):continue
            a,b=edge['a'],edge['b'];coords[a]=Vector(edge['polyline_xyz'][0]);coords[b]=Vector(edge['polyline_xyz'][-1])
            graph.setdefault(a,[]).append((edge['length_m'],b));graph.setdefault(b,[]).append((edge['length_m'],a))
    costs={start:0};parent={};queue=[(0,start)]
    while queue:
        cost,a=heapq.heappop(queue)
        if a==end:break
        if cost!=costs.get(a):continue
        for w,b in graph.get(a,[]):
            if cost+w<costs.get(b,math.inf):
                costs[b]=cost+w;parent[b]=a;heapq.heappush(queue,(cost+w,b))
    if end not in costs:raise ValueError('Нет связного прохода '+start+' '+end)
    chain=[end]
    while chain[-1]!=start:chain.append(parent[chain[-1]])
    return [coords[k] for k in reversed(chain)]

def make_walks(city,cams,master):
    lookup={s['id']:s for s in city['streets']};quay=lookup['S017']['segments'];roads=city['streets']
    routes=[('Прогулка 1 · с высоты к морю',lookup['S009']['segments'][0]['a'],quay[0]['a']),
            ('Прогулка 2 · с причала на пирс',lookup['S001']['segments'][0]['a'],next(e for e in quay if e['type']=='pier')['b'])]
    for name,start,end in routes:
        points=path_between(roads,start,end);steps=[]
        for i,p in enumerate(points):
            if i==0 or i==len(points)-1:steps.append(p);continue
            incoming=(p-points[i-1]);outgoing=(points[i+1]-p)
            if min(incoming.length,outgoing.length)<.005:continue
            cut=min(.65,incoming.length*.18,outgoing.length*.18)
            before=p-incoming.normalized()*cut;after=p+outgoing.normalized()*cut
            steps.extend([before,before*.25+p*.5+after*.25,after])
        scene=bpy.data.scenes.new(name);scene.world=master.world;scene.unit_settings.system='METRIC'
        for collection in master.collection.children:scene.collection.children.link(collection)
        scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True
        scene.render.resolution_x=1200;scene.render.resolution_y=675;scene.render.resolution_percentage=100;scene.render.fps=24
        cam=bpy.data.objects.new(name,bpy.data.cameras.new(name));cams.objects.link(cam);cam.data.lens=24;cam.data.clip_end=4300
        scene.camera=cam;length=0.;prior=None
        for i,point in enumerate(steps):
            if i:length+=(point-steps[i-1]).length
            direction=steps[min(i+1,len(steps)-1)]-steps[max(i-1,0)]
            direction.z=direction.z*.3-.045*max(direction.length,.001)
            if direction.length==0:continue
            rotation=direction.to_track_quat('-Z','Y').to_euler()
            if prior:rotation.make_compatible(prior)
            prior=rotation.copy();cam.location=point+Vector((0,0,1.70));cam.rotation_euler=rotation
            frame=1+round(length/1.5*24);cam.keyframe_insert(data_path='location',frame=frame);cam.keyframe_insert(data_path='rotation_euler',frame=frame)
        action=cam.animation_data.action;action.name=name
        for curve in action.layers[0].strips[0].channelbag(action.slots[0]).fcurves:
            for key in curve.keyframe_points:key.interpolation='LINEAR'
        scene.frame_end=frame;scene['distance_m']=round(length,2);scene['start_node']=start;scene['end_node']=end;scene['speed_m_s']=1.5
        scene.timeline_markers.new('Выход',frame=1);scene.timeline_markers.new('Прибытие',frame=frame);scene.frame_set(1)
