"""Local relief, worn stair stones and foundations tied to the evaluated terrain."""
import json
import math
import random
from pathlib import Path
import bpy
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree
from dressing import shell

UP=Vector((0,0,1))
DOWN=-UP

def smoothstep(t):
    t=min(1,max(0,t))
    return t*t*(3-2*t)

def uplands(p,off):
    if off<200:return 0.
    inland=smoothstep((off-200)/290)
    outer=smoothstep((off-370)/480)
    a=p.x*.0042+p.y*.0084
    ridge=62+29*math.sin(a)+19*math.cos(p.x*.012-p.y*.006)
    shelves=21*math.sin(off*.018+1.3*math.sin(a)) + 9*math.cos(off*.038+a)
    b=noise.fractal(Vector((p.x*.014,p.y*.014,4.6)),1.05,2,3)
    return inland*(5*b+outer*(ridge+shelves))+outer*(20+13*b)*math.sin(off*.006)

def tread(batch,group,corners,row,rise,width):
    a,b,c,d=corners
    rng=random.Random(7919*row+round(a.x*31)+round(a.y*13))
    thickness=max(.10,rise+.045)
    batch.prism(group,'Q_mortar',[p-UP*.045 for p in corners],thickness)
    count=max(3,round(width/.79))
    splits=[0]+[(j+rng.uniform(-.24,.24))/count for j in range(1,count)]+[1]
    along=(d-a).length
    for lo,hi in zip(splits,splits[1:]):
        ll=lo+.004/width;rr=hi-.004/width
        left=a.lerp(b,ll);right=a.lerp(b,rr);farleft=d.lerp(c,ll);farright=d.lerp(c,rr)
        nib=rng.uniform(.014,.047);u=nib/max(.25,(right-left).length);v=nib/max(.12,along)
        def pos(x,y):return left.lerp(right,x).lerp(farleft.lerp(farright,x),y)
        outline=[pos(u,.008),pos(1-u,.008),pos(1,v),pos(1,1-v),pos(1-u,.992),pos(u,.992),pos(0,1-v),pos(0,v)]
        if (outline[1]-outline[0]).cross(outline[2]-outline[0]).z<0:outline.reverse()
        mid=sum(outline,Vector((0,0,0)))/8;top=rng.uniform(-.003,.002)
        rings=[]
        for inset,z in ((0,-thickness),(0,-.020),(.005,-.008),(.014,top)):
            rings.extend([p+(mid-p).normalized()*inset+UP*z for p in outline])
        ff=[tuple(reversed(range(8))),tuple(range(24,32))]
        for k in range(3):
            for j in range(8):
                h=k*8+j;i=k*8+(j+1)%8;ff.append((h,i,i+8,h+8))
        batch.mesh(group,rng.choices(['Q_steps','Q_cobble_light','Q_cobble_dark'],[.71,.22,.07])[0],rings,ff)

def terrain_bvh(scene):
    land=next(o for o in scene.objects if o.name.endswith(' / Q_terrain'))
    return BVHTree.FromObject(land,bpy.context.evaluated_depsgraph_get())

def floor_at(tree,p):
    hit=tree.ray_cast(Vector((p.x,p.y,420)),DOWN,680)
    return hit[0]

def footings(scene,report):
    from quarter import _fit
    survey=json.loads((Path(__file__).resolve().parents[1]/'world/survey/city.json').read_bytes())
    sources={r['id']:r for r in survey['buildings']}
    group=bpy.data.collections.new('Каменные основания по рельефу');scene.collection.children.link(group)
    tree=terrain_bvh(scene);verts=[];faces=[];checks=[];skirts=[];skirt_faces=[]
    for ob in scene.objects:
        bid=ob.get('source_id')
        if bid not in sources:continue
        poly,front,x,y,mid,w,d=_fit(sources[bid]);z=mid.z
        corners=[mid+x*dx*(w/2+.055)+y*dy*(d/2+.055) for dx,dy in ((-1,-1),(1,-1),(1,1),(-1,1))]
        perimeter=[]
        for a,b in zip(corners,corners[1:]+corners[:1]):
            n=max(1,math.ceil((a-b).length/1.45))
            perimeter.extend(a.lerp(b,j/n) for j in range(n))
        start=len(verts);zs=[]
        for p in perimeter:
            ground=floor_at(tree,p)
            if ground is None:raise ValueError(('нет грунта под домом',bid))
            zs.append(ground.z)
            verts.extend([(p.x,p.y,min(ground.z-.32,z-.27)),(p.x,p.y,z+.012)])
        cnt=len(perimeter)
        faces.append(tuple(start+2*j+1 for j in range(cnt)))
        for j in range(cnt):
            a=start+2*j;b=start+2*((j+1)%cnt);faces.append((a,b,b+1,a+1))
        checks.append({'id':bid,'base_z':round(z,4),'ring_size':cnt,'first_vertex':start})
        # The historic yard slab also projects beyond the rectangular building.
        # Close its cut face all the way to the actual shelf, including uphill houses.
        outline=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            steps=max(1,math.ceil((a-b).length/1.4))
            outline.extend(a.lerp(b,j/steps) for j in range(steps))
        anchor=len(skirts)
        for p in outline:
            p=p+(mid-p).normalized()*.009
            gz=floor_at(tree,p).z
            skirts.extend([(p.x,p.y,min(z-.39,gz-.29)),(p.x,p.y,z-.045)])
        for j in range(len(outline)):
            a=anchor+2*j;b=anchor+2*((j+1)%len(outline));skirt_faces.append((a,b,b+1,a+1))
    shell(group,'Непрерывная опора кладки',verts,faces,'Q_quay_dark',False)
    for ob in list(scene.objects):
        if ' / 07 Doors / ' not in ob.name:continue
        points=ob.data.vertices
        for start in range(0,len(points)-7,8):
            rect=[v.co.copy() for v in points[start:start+4]]
            center=sum(rect,Vector((0,0,0)))/4;idx=len(skirts)
            for p in rect:
                p=p+(center-p).normalized()*.009;gz=floor_at(tree,p).z
                skirts.extend([(p.x,p.y,min(p.z-.12,gz-.20)),(p.x,p.y,p.z+.015)])
            for j in range(4):
                a=idx+2*j;b=idx+2*((j+1)%4);skirt_faces.append((a,b,b+1,a+1))
    shell(group,'Подпорные стенки дворовых площадок',skirts,skirt_faces,'Q_quay_dark',False)
    return checks
