"""Salt-pruned deciduous trees in land pockets surveyed between streets and buildings."""
import json,math,random
from pathlib import Path
import bpy
from mathutils import Vector,kdtree
from dressing import shell,material

def crown(variant):
    rng=random.Random(922+variant);col=bpy.data.collections.new('Приморское дерево '+str(variant+1))
    bark=[];sides=[];leaves=[];blades=[];normals=[]
    def stem(path,radii):
        start=len(bark);n=9;last=None
        for j,p in enumerate(path):
            axis=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
            a=axis.orthogonal().normalized() if last is None else (last-axis*axis.dot(last)).normalized()
            b=axis.cross(a).normalized();last=a
            for k in range(n):bark.append(p+radii[j]*(a*math.cos(k*math.tau/n)+b*math.sin(k*math.tau/n)))
            if j:
                for k in range(n):
                    low=start+(j-1)*n;sides.append((low+k,low+(k+1)%n,low+n+(k+1)%n,low+n+k))
    h=4.9+variant*.52;wind=Vector((.80,.23,0));up=Vector((0,0,1))
    trunk=[Vector((0,0,-.075)),Vector((.08,-.03,.68)),Vector((.22,.04,h*.37)),Vector((.19,.10,h*.61)),Vector((.57,.18,h*.82)),Vector((.65,.24,h*.94))]
    stem(trunk,[.16,.145,.107,.083,.047,.015])
    for j in range(16):
        a=j*2.39996+rng.uniform(-.23,.23);rad=Vector((math.cos(a),math.sin(a),0))
        start=trunk[2].lerp(trunk[4],(j%7)/8);spread=rng.uniform(1.1,2.13)*(1 if variant!=2 else .76)
        tip=start+rad*spread+up*rng.uniform(1.18,2.01)+wind*.51
        mid=start.lerp(tip,.49)+rad*.20-up*.16;stem([start,mid,tip],[.063,.038,.014])
        for t in range(8):
            v=.33+.085*t;c=mid.lerp(tip,v)
            side=rad.cross(up)*((-1)**t)*rng.uniform(.25,.69)
            end=c+side+up*rng.uniform(.22,.69)+wind*.15
            stem([c,c.lerp(end,.59)-up*.066,end],[.017,.011,.003])
            for k in range(31):
                ang=rng.random()*math.tau;u=rng.uniform(-1,1);r=(1-u*u)**.5*rng.random()**.33
                offset=Vector((r*math.cos(ang)*.52,r*math.sin(ang)*.49,u*.41))
                xyz=end+offset;direction=Vector((math.cos(ang+.4),math.sin(ang+.4),rng.uniform(-.58,.30))).normalized()*rng.uniform(.082,.145)
                w=direction.cross(up).normalized()*rng.uniform(.018,.033);p=xyz+direction*.48;idx=len(leaves)
                leaves.extend([xyz,p+w,xyz+direction,p-w,p+up*.009])
                blades.extend([(idx,idx+1,idx+4),(idx+1,idx+2,idx+4),(idx+2,idx+3,idx+4),(idx+3,idx,idx+4)])
                normal=(xyz-Vector((.55,.20,h*.66))).normalized()
                normals.extend([normal]*5)
    shell(col,'Ствол и укороченные ветром ветви',bark,sides,'timber')
    leaf=shell(col,'Листовая крона',leaves,blades,'foliage');mesh=leaf.data
    mesh.normals_split_custom_set([mesh.corner_normals[l.index].vector.lerp(normals[l.vertex_index],.77).normalized() for l in mesh.loops])
    return col

def plant_groves(scene,doc):
    rng=random.Random(81383);templates=[crown(i) for i in range(3)]
    group=bpy.data.collections.new('Дворовые и нагорные рощи');scene.collection.children.link(group)
    source=json.loads((Path(__file__).resolve().parents[1]/'world/survey/city.json').read_bytes())
    shift=Vector(doc['origin_survey_m']);by_id={a['id']:a for a in doc['buildings']}
    roads=[]
    for st in source['streets']:
        for seg in st['segments']:
            pts=[Vector(p)-shift for p in seg['polyline_xyz']]
            for a,b in zip(pts,pts[1:]):
                count=max(1,math.ceil((a-b).length/3))
                for j in range(count):
                    p=a.lerp(b,j/count);roads.append((Vector((p.x,p.y,0)),seg['width_m']/2))
    road_index=kdtree.KDTree(len(roads))
    for i,(pt,width) in enumerate(roads):road_index.insert(pt,i)
    road_index.balance()
    candidates=[]
    for house in source['buildings']:
        district=house['district_id']
        if district not in ('D01','D02','D03','D04'):continue
        xy=house['footprint_xy'];center=Vector((sum(q[0] for q in xy)/len(xy)-shift.x,sum(q[1] for q in xy)/len(xy)-shift.y,0))
        p=Vector(house['entry_xyz'])-shift;away=center-p;away.z=0;away.normalize()
        tries=3 if district=='D01' else 4
        for j in range(tries):
            t=center+away*rng.uniform(7,21)+away.cross(Vector((0,0,1)))*rng.uniform(-11,11)
            candidates.append((district,t))
    graph=bpy.context.evaluated_depsgraph_get();occupied=[];count={}
    for district,pt in candidates:
        _,idx,distance=road_index.find(pt)
        if distance<roads[idx][1]+2:continue
        if any((pt-q).length<5.1 for q in occupied):continue
        if any((pt-Vector((r['eye'][0],r['eye'][1],0))).length<9 for r in doc['cameras']):continue
        hit,point,nor,_,ob,_=scene.ray_cast(graph,Vector((pt.x,pt.y,160)),(0,0,-1),distance=190)
        if not hit or not ob or not any(m and m.name=='Q_terrain' for m in getattr(ob.data,'materials',[])) or nor.z<.77 or point.z<2.0:continue
        scale=rng.uniform(.65,1.23) if district=='D01' else rng.uniform(.86,1.66)
        obj=bpy.data.objects.new('Дворовое дерево' if district=='D01' else 'Дерево дальней рощи',None);group.objects.link(obj)
        obj.instance_type='COLLECTION';obj.instance_collection=templates[rng.randrange(3)];obj.location=point;obj.rotation_euler.z=rng.random()*math.tau
        obj.scale=(scale,)*3;obj.empty_display_size=.2;occupied.append(pt);count[district]=count.get(district,0)+1
        if len(occupied)>=370:break
    return count
