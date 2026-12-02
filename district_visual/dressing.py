"""Working harbour and coastal vegetation. Templates are shared by real collection instances."""
import math
import random
from pathlib import Path
import sys
import bpy
from mathutils import Vector,Matrix

TAU=math.tau
def material(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)

def shell(collection,name,points,faces,mat,smooth=True):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(points,[],faces);mesh.update();mesh.materials.append(material(mat))
    if smooth:
        for p in mesh.polygons:p.use_smooth=True
    obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj);return obj

def line(collection,name,paths,mat,radius):
    curve=bpy.data.curves.new(name,'CURVE');curve.dimensions='3D';curve.resolution_u=1;curve.bevel_depth=radius;curve.bevel_resolution=2
    for path in paths:
        s=curve.splines.new('POLY');s.points.add(len(path)-1)
        for p,v in zip(s.points,path):p.co=(*v,1)
    obj=bpy.data.objects.new(name,curve);curve.materials.append(material(mat));collection.objects.link(obj);return obj

def plant(seed):
    rng=random.Random(seed);col=bpy.data.collections.new('Тамариск приморский · '+str(seed))
    verts=[];faces=[];branches=[];tips=[]
    for arm in range(18):
        a=arm*2.39996+rng.uniform(-.25,.25);r=rng.uniform(.22,.61);h=rng.uniform(.36,.90)
        axis=Vector((math.cos(a),math.sin(a),0));side=Vector((-axis.y,axis.x,0))
        def point(t):
            return axis*r*t**1.3+side*(.035*math.sin(4*t+arm)*t)+Vector((.04*t,0,h*(1.28*t-.28*t*t)))
        branches.append([point(i/9) for i in range(10)])
        for j in range(4,11):
            t=j/11;c=point(t);sg=(-1)**j
            end=c+side*sg*rng.uniform(.11,.21)+axis*.08+Vector((0,0,.085))
            tips.append([c,c.lerp(end,.48)+Vector((0,0,.016)),end])
            for k in range(11):
                anchor=c.lerp(end,(k+.3)/11);aa=a+(-1)**k*1.12+rng.uniform(-.4,.4)
                d=Vector((.066*math.cos(aa),.066*math.sin(aa),rng.uniform(.017,.07)));w=Vector((-d.y,d.x,0)).normalized()*rng.uniform(.006,.012)
                mid=anchor+d*.47+Vector((0,0,.007));i=len(verts)
                verts.extend([anchor,mid+w,anchor+d,mid-w,mid+Vector((0,0,.0025))])
                faces.extend([(i,i+1,i+4),(i+1,i+2,i+4),(i+2,i+3,i+4),(i+3,i,i+4)])
    line(col,'Ветви, несущие крону',branches,'timber',.008);line(col,'Молодые веточки',tips,'timber',.0027)
    leaves=shell(col,'Ланцетные листья',verts,faces,'foliage');m=leaves.data
    ns=[]
    for loop in m.loops:
        v=m.vertices[loop.vertex_index].co;out=Vector((v.x,v.y,(v.z-.48)*1.25)).normalized()
        ns.append(m.corner_normals[loop.index].vector.lerp(out,.71).normalized())
    m.normals_split_custom_set(ns)
    return col

def boat(idx):
    col=bpy.data.collections.new('Шлюпка лоцмана · '+str(idx));length=4.5+.35*idx;width=.88+.06*idx
    def pt(t,s,v):
        x=length*(t-.5);span=(.032+.968*math.sin(math.pi*t)**.75)*width
        return Vector((x,s*span*(.31+.69*math.sin(v*1.54)), -.23+.54*v+.19*abs(2*t-1)**2.2))
    vs=[];fs=[]
    for side in [-1,1]:
        for strake in range(6):
            start=len(vs)
            for j in range(39):
                for v in (strake/6,(strake+.992)/6):
                    vs.append(pt(j/38,side,v))
            fs.extend([(start+2*j,start+2*j+1,start+2*j+3,start+2*j+2) for j in range(38)])
        line(col,'Планширь',[[pt(i/45,side,1) for i in range(46)]],'timber',.031)
    hull=shell(col,'Гнутая обшивка клинкерной шлюпки',vs,fs,'painted_timber')
    solid=hull.modifiers.new('Толщина доски','SOLIDIFY');solid.thickness=.018
    for i in range(2,9):
        t=i/10;line(col,'Шпангоут',[[pt(t,-1,1-v/8)*.979 for v in range(9)]+[pt(t,1,v/8)*.979 for v in range(9)]],'timber',.025)
    vs=[];fs=[]
    for t in (.22,.45,.72):
        a=pt(t,-1,.77);b=pt(t,1,.77);i=len(vs)
        vs.extend([a+Vector((-.105,0,0)),a+Vector((.105,0,0)),b+Vector((.105,0,0)),b+Vector((-.105,0,0))]);fs.append(tuple(range(i,i+4)))
    benches=shell(col,'Банки для гребцов',vs,fs,'timber',False);benches.modifiers.new('Толщина банки','SOLIDIFY').thickness=.035
    line(col,'Киль',[[Vector((length*(i/30-.5),0,-.23+.19*abs(2*i/30-1)**2.2)) for i in range(31)]],'timber',.046)
    for side in (-1,1):
        a=Vector((-.98,side*.31,.23));b=Vector((1.24,side*.53,.32))
        line(col,'Весло · веретено',[[a,b]],'timber',.026)
        tip=b+(b-a).normalized()*.51;mid=b.lerp(tip,.6);w=Vector((0,.076,.012))
        blade=shell(col,'Лопасть весла',[b,mid+w,tip+w*.5,tip-w*.5,mid-w],[(0,1,2,3,4)],'timber',False)
        blade.modifiers.new('Толщина лопасти','SOLIDIFY').thickness=.016
    coil=[Vector((-.36+.16*math.cos(t/12),.07+.14*math.sin(t/12),.183+.00010*t)) for t in range(370)]
    line(col,'Бухта пенькового конца',[coil],'rope',.012)
    return col,length

def water_mesh(scene,berths):
    import numpy as np
    water=next((o for o in scene.objects if o.type=='MESH' and any(m and m.name=='Q_water' for m in o.data.materials)),None)
    if not water:return 0
    old=water.data
    # Near the harbour the true surface bends; the far grid opens gradually to the horizon.
    def cuts(axis):
        origin=[b['xyz'][axis] for b in berths] or [0]
        low,high=math.floor(min(origin))-70,math.ceil(max(origin))+70
        return np.unique(np.r_[[-5500.,-1800.,low-480,low-200],np.arange(low-96,low,4.0),
                               np.arange(low,high,1.2),np.arange(high,high+96,4.0),[high+200,high+480,1800.,5500.]])
    cy,cx=cuts(1),cuts(0);yy,xx=np.meshgrid(cy,cx,indexing='ij')
    z=(.052*np.sin(xx*.87+yy*.34+.48*np.sin(yy*.13))+.030*np.sin(-xx*.49+yy*1.38)+.017*np.cos(xx*1.48+yy*.71))
    z*=np.clip((690-np.maximum(np.abs(xx),np.abs(yy)))/210,0,1)
    size=len(cx);rows=np.arange((len(cy)-1)*(size-1),dtype=np.int32);base=rows//(size-1)*size+rows%(size-1)
    mesh=bpy.data.meshes.new('Ветровая рябь гавани');mesh.vertices.add(len(cy)*size)
    mesh.vertices.foreach_set('co',np.stack((xx,yy,z),axis=-1).astype('f').reshape(-1))
    mesh.loops.add(len(base)*4);mesh.polygons.add(len(base))
    mesh.loops.foreach_set('vertex_index',np.stack((base,base+1,base+size+1,base+size),axis=-1).reshape(-1))
    mesh.polygons.foreach_set('loop_start',np.arange(len(base),dtype=np.int32)*4)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(base),dtype=bool));mesh.materials.append(material('Q_water'))
    mesh.update(calc_edges=True);water.data=mesh
    if old.users==0:bpy.data.meshes.remove(old)
    return len(base)

def location(rec):
    return Vector(rec['xyz'] if isinstance(rec,dict) else rec)
def dress(scene,report):
    root=bpy.data.collections.new('У порогов и причалов');scene.collection.children.link(root)
    def instance(name,template,xyz,angle,scale):
        obj=bpy.data.objects.new(name,None);root.objects.link(obj);obj.instance_type='COLLECTION';obj.instance_collection=template
        obj.location=xyz;obj.rotation_euler.z=angle;obj.scale=(scale,)*3;obj.empty_display_size=.15;return obj
    rng=random.Random(2412);plants=[plant(n) for n in (19,21,37)]
    ground=bpy.context.evaluated_depsgraph_get()
    def supported(point):
        for lift in (.91,2.65):
            for x,y in ((0,0),(.18,0),(-.18,0),(0,.18),(0,-.18),(.39,.27),(-.39,-.27)):
                start=point+Vector((x,y,lift))
                hit,surface,normal,_,obj,matrix=scene.ray_cast(ground,start,(0,0,-1),distance=lift+5)
                if hit and abs(normal.z)>.57 and surface.z<point.z+1.35:
                    return surface,obj.name,[list(row) for row in matrix]
        return None
    plants_placed=0
    for i,p in enumerate(report.get('plant_points',[])):
        contact=supported(location(p))
        if contact:
            instance('Куст в защищённом кармане',plants[i%3],contact[0]-Vector((0,0,.024)),rng.random()*TAU,rng.uniform(.52,1.18))
            plants_placed+=1
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'visual_trials'/'looks'))
    from quayside import _prototype
    cargo=[]
    for key in ('wooden_crate_01','wine_barrel_01'):
        parts,lo,hi,_=_prototype(key);c=bpy.data.collections.new('Скан · '+key);mid=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
        for data,m in parts:
            obj=bpy.data.objects.new(key,data);c.objects.link(obj);obj.matrix_world=Matrix.Translation(-mid)@m
        cargo.append((c,hi.z-lo.z))
    contacts=[]
    for i,p in enumerate(report.get('prop_points',[])):
        template,height=cargo[i%2];h=(.38 if i%2==0 else .78)*rng.uniform(.9,1.1)
        contact=supported(location(p))
        if not contact:raise ValueError(('Груз без опоры',p))
        base,support,matrix=contact
        ob=instance('Груз у рабочего входа',template,base-Vector((0,0,.003)),p.get('yaw',0) if isinstance(p,dict) else rng.random()*TAU,h/height)
        contacts.append(dict(object=ob.name,point=list(base),support=support,matrix=matrix))
    for i,p in enumerate(report.get('berth_points',[])):
        c,length=boat(i);o=instance('Шлюпка на швартове',c,location(p),p['yaw'],1)
        bow=location(p)+Vector((math.cos(p['yaw'])*length*.48,math.sin(p['yaw'])*length*.48,.43))
        tie=Vector(p['tie']);line(root,'Швартовный конец',[[bow.lerp(tie,j/16)-Vector((0,0,.18*math.sin(math.pi*j/16))) for j in range(17)]],'rope',.019)
    result={k:len(report.get(k,[])) for k in ('plant_points','prop_points','berth_points')}
    result['cargo_contacts']=contacts;result['plants_placed']=plants_placed
    result['sea_cells']=water_mesh(scene,report.get('berth_points',[]));return result
