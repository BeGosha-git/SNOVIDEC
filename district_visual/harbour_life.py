"""Modelled harbour trades, eroded strand and native scan instances on real ground."""
import math
import random
from pathlib import Path
import bpy
from mathutils import Matrix,Vector,kdtree,noise
from coastal_ground import UP,DOWN,terrain_bvh,floor_at
from dressing import material
from quarter import _Batch,_right
from pinewood import pine

HERE=Path(__file__).resolve().parent

def import_scan(key):
    old=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(HERE/'coastal_scans'/(key+'.glb')))
    made=set(bpy.data.objects)-old;variants=[]
    for obj in sorted(made,key=lambda ob:ob.name):
        if obj.type!='MESH':continue
        m=obj.matrix_world.copy();points=[m@v.co for v in obj.data.vertices]
        low=min(p.z for p in points);high=max(p.z for p in points);feet=[p for p in points if p.z<low+max(.04,(high-low)*.035)]
        base=sum(feet,Vector((0,0,0)))/len(feet);base.z=low
        if key=='coast_rocks_02':
            base.x=(min(p.x for p in points)+max(p.x for p in points))/2;base.y=(min(p.y for p in points)+max(p.y for p in points))/2
        c=bpy.data.collections.new('Скан · '+obj.name);copy=bpy.data.objects.new(obj.name+' · оригинал',obj.data)
        c.objects.link(copy);copy.matrix_world=Matrix.Translation(-base)@m
        variants.append((c,high-low))
    for obj in made:bpy.data.objects.remove(obj,do_unlink=True)
    return variants

def locate(name,group,template,xyz,angle,scale):
    ob=bpy.data.objects.new(name,None);group.objects.link(ob);ob.instance_type='COLLECTION'
    ob.instance_collection=template;ob.location=xyz;ob.rotation_euler.z=angle;ob.scale=(scale,)*3;ob.empty_display_size=.18
    return ob

def warehouses(scene,report,ground):
    batch=_Batch(scene);g='Порт / Навесы, верфь и грузовой двор'
    rng=random.Random(4416);arc=[Vector(report['navigation']['nodes']['Q'+str(i)]) for i in range(5)]
    homes=[(Vector(h['center']),min(9,max((Vector(p)-Vector(h['center'][:2])).length for p in h['footprint']))) for h in report['buildings']]
    works=[(Vector(r['xyz']),8) for r in report['foreshore_works'] if r['id'].startswith('PORT')]
    occupied=homes+works;built=[];goods=[]
    def ground_at(x):
        p=floor_at(ground,x)
        if p is None:raise ValueError('Нет поверхности в грузовом дворе')
        return p
    def pad(c,a,n,w,d,z):
        corners=[c+a*x+n*y for x,y in ((-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2))]
        top=[Vector((p.x,p.y,z)) for p in corners]
        batch.between(g,'Q_quay_dark',[ground_at(p)-UP*.26 for p in corners],top)
    def roof(c,a,n,w,d,plinth,variant):
        def p(x,y,z):return Vector((c.x,c.y,plinth))+a*x+n*y+UP*z
        eave=3.2+variant*.36;peak=eave+1.35+variant*.27
        bays=max(3,round(w/4))
        for i in range(bays+1):
            x=-w/2+w*i/bays
            for s in (-1,1):
                foot=p(x,s*d/2,0);head=p(x,s*d/2,eave)
                batch.tube(g,'Q_wood',[foot-UP*.035,head],.135,14)
                batch.tube(g,'Q_iron',[foot+UP*.08,foot+UP*.27],.151,14)
                batch.tube(g,'Q_wood',[head,p(x,0,peak)],.117,14)
                if i<bays:batch.tube(g,'Q_wood',[head-UP*.76,head+a*.81],.079,12)
                if i in (0,bays):batch.tube(g,'Q_wood',[head-UP*.8,head-n*s*.79],.074,12)
            batch.tube(g,'Q_wood',[p(x,-d/2,eave),p(x,d/2,eave)],.112,14)
            batch.tube(g,'Q_wood',[p(x,0,eave),p(x,0,peak)],.087,12)
        for side in (-1,1):
            for t in (0,.35,.68,1):
                y=side*t*d*.53;z=peak+(eave-peak)*t
                batch.tube(g,'Q_wood',[p(-w*.52,y,z),p(w*.52,y,z)],.081,12)
            # Curves in the corrugation cross the roof pitch, where rain runs.
            span=w+1;segments=math.ceil(span/.037);vs=[];fs=[]
            for j in range(segments+1):
                x=-span/2+span*j/segments;h=.05+.034*math.cos(x*math.tau/.157)
                for t in (0,.5,1):
                    vs.append(p(x,side*(d*.5+.48)*t,peak+(eave-.17-peak)*t+h))
                if j:
                    q=j*3;fs.extend([(q-3,q,q+1,q-2),(q-2,q+1,q+2,q-1)])
            batch.mesh(g,'Q_painted_roof' if variant%2==0 else 'Q_roof_tin',vs,fs)
        # A boarded windward wall and transom glazing shelter the work benches.
        strips=math.ceil(w/.24)
        for j in range(strips):
            if variant%3==1 and .30<j/strips<.62:continue
            x=-w*.5+w*(j+.5)/strips;z=eave*(.62 if variant%2 else .78)
            batch.box(g,'Q_wood',p(x,d*.50,z),w/strips-.009,.068,z,a)
        for j in range(bays):
            x=-w/2+w*(j+.5)/bays;panel=w/bays
            batch.box(g,'Q_shopglass',p(x,d*.50,eave-.08),panel-.20,.045,.55,a)
            batch.box(g,'Q_wood',p(x,d*.49,eave-.61),panel,.096,.064,a)
            for i in (-1,0,1):batch.box(g,'Q_wood',p(x+i*panel*.27,d*.485,eave-.08),.05,.075,.55,a)
        for s in (-1,1):
            batch.box(g,'Q_wood',p(s*w*.25,-d*.21,.89),w*.32,1.08,.10,a)
            for k in (-1,1):
                for t in (-1,1):batch.tube(g,'Q_wood',[p(s*w*.25+k*w*.12,-d*.21+t*.40,-.022),p(s*w*.25+k*w*.12,-d*.21+t*.40,.80)],.063,12)
    for m in ('Q_roof_tin','Q_painted_roof','Q_shopglass','Q_yard_gravel','Q_yard_rut'):batch.materials[m]=material(m)
    for j,(left,right) in enumerate(zip(arc,arc[1:])):
        a=right-left;a.z=0;a.normalize();n=_right(a)
        for k,(frac,off,w,d) in enumerate(((.12,36,20,7),(.47,17,16,6),(.78,43,23,9),(.92,19,13,6))):
            if k==0 and j in (1,3):frac=.185;w=13.5;off=40
            c=left.lerp(right,frac)+n*off
            if any(math.hypot(q.x-c.x,q.y-c.y)<w*.47+r for q,r in occupied):continue
            height=ground_at(c).z;pad(c,a,n,w+1.4,d+1.5,height+.11);roof(c,a,n,w,d,height+.11,(j+k)%3)
            occupied.append((c,w*.48));built.append([round(q,3) for q in (c.x,c.y,height)])
            # Cart approach from the working apron to the main quay, with two worn wheel tracks.
            stations=[]
            for q in range(19):
                t=q/18;pt=c-n*(d*.5+.7+(off-d*.5-4)*t)+a*(2.1*math.sin(t*math.pi)+t*2.8)
                stations.append(ground_at(pt))
            for v,b in zip(stations,stations[1:]):
                for dx,hwidth,mat in ((0,2.1,'Q_yard_gravel'),(-.82,.22,'Q_yard_rut'),(.82,.22,'Q_yard_rut')):
                    pts=[ground_at(p+a*(dx+u)) +UP*(.032 if dx else .021) for p,u in ((v,-hwidth),(v,hwidth),(b,hwidth),(b,-hwidth))]
                    batch.face(g,mat,pts)
            for ix in range(7):
                p=c+a*(w*(ix%4-1.5)*.18)+n*(-d*.5-1.8-(ix//4)*1.05)
                goods.append((ground_at(p),rng.random(),rng.uniform(.68,1.02),ix%2))
    batch.flush()
    col=bpy.data.collections.new('Штабели у навесов');scene.collection.children.link(col)
    for p,ang,h,k in goods:
        key=('wooden_crate_01','wine_barrel_01')[k];template=bpy.data.collections.get('Скан · '+key)
        if template:
            z=[(o.matrix_world@Vector(v)).z for o in template.objects for v in o.bound_box]
            locate('Тара на перевалке',col,template,p-UP*.012,ang,h/(max(z)-min(z)))
    return built

def dress_coast(scene,report):
    land=terrain_bvh(scene)
    for name in ('Q_yard_gravel','Q_yard_rut'):material(name)
    sheds=warehouses(scene,report,land)
    models={k:import_scan(k) for k in ('tree_small_02','shrub_02','coast_rocks_02')}
    group=bpy.data.collections.new('Прибрежный склон / деревья, камень, кустарник');scene.collection.children.link(group)
    rng=random.Random(15171);arc=[Vector(report['navigation']['nodes']['Q'+str(i)]) for i in range(5)]
    forest=[pine(i) for i in range(3)]
    dg=bpy.context.evaluated_depsgraph_get();count={'trees':0,'shrubs':0,'outcrops':0,'pines':0}
    def place(key,p,h,label):
        template,height=rng.choice(models[key]);locate(label,group,template,p,rng.random()*math.tau,h/height)
    def clear(p):
        ok,point,n,_,ob,_=scene.ray_cast(dg,p+UP*25,DOWN,distance=26)
        return ok and abs(point.z-p.z)<.15 and '00 Land' in ob.name and n.z>.55
    for left,right in zip(arc,arc[1:]):
        a=right-left;a.z=0;a.normalize();n=_right(a)
        for k in range(1350):
            u=rng.uniform(-.6,1.65);v=rng.uniform(22,860)
            q=left.lerp(right,u)+n*v;p=floor_at(land,q)
            if p is None or p.z<1.5:continue
            field=noise.noise_vector(Vector((p.x*.022,p.y*.022,4))).x
            if field<(-.24 if v>195 else .22):continue
            if not clear(p):continue
            size=rng.uniform(3.8,8.1) if v<185 else rng.uniform(5.3,12.6)
            place('tree_small_02',p-UP*.055,size,'Ветровая роща');count['trees']+=1
        for k in range(740):
            q=left.lerp(right,rng.uniform(-.02,1.02))+n*rng.uniform(8,205);p=floor_at(land,q)
            if p is None or noise.noise_vector(Vector((p.x*.036,p.y*.036,9))).y<.09 or not clear(p):continue
            place('shrub_02',p-UP*.055,rng.uniform(.60,1.85),'Куст в полосе стока');count['shrubs']+=1
        for k in range(18):
            frac=(k+rng.random())/18;q=left.lerp(right,frac)-n*rng.uniform(5.4,8.2)
            if min((q-arc[1]).length,(q-arc[3]).length)<24:continue
            p=Vector((q.x,q.y,-rng.uniform(.34,.87)))
            place('coast_rocks_02',p,rng.uniform(.45,.98),'Каменная отмель у стены');count['outcrops']+=1
    # Cohesive stands follow the broad slopes. Small deciduous trees provide the fringes.
    for left,right in zip(arc,arc[1:]):
        a=right-left;a.z=0;a.normalize();n=_right(a)
        for k in range(121):
            near=k<22;off=rng.uniform(24,163) if near else rng.uniform(165,1390)
            q=left.lerp(right,rng.uniform(-.25,1.23) if near else rng.uniform(-1.6,2.55))+n*off
            radius=rng.uniform(5,14) if near else rng.uniform(11,37)
            for j in range(rng.randrange(5,12) if near else rng.randrange(14,37)):
                ang=rng.random()*math.tau;rad=math.sqrt(rng.random())*radius
                x=q+a*(rad*math.cos(ang))*1.53+n*(rad*math.sin(ang))
                p=floor_at(land,x)
                if p is None or p.z<2 or not clear(p):continue
                if near and any((p-Vector(c['eye'])).length<13 for c in report['cameras']):continue
                t,h=rng.choice(forest);height=rng.uniform(4.2,8.6) if near else rng.uniform(7.6,15.5)
                locate('Сосна на склоне',group,t,p-UP*.075,rng.uniform(-1.,1.),height/h);count['pines']+=1
    return dict(sheds_xyz=sheds,**count)
