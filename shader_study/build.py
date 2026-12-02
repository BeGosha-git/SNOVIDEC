"""Rebuild the four looks on a single port staircase, with a genuinely rendered memory reflection."""
from collections import defaultdict
import json
import math
from pathlib import Path
import random
import sys
import bpy
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from surfaces import FRAMES,animate,engraving,history_surface,make

R=random.Random(40943060)
S=bpy.context.scene
STONES={}
PI=math.pi
def col(name):
    c=bpy.data.collections.new(name);S.collection.children.link(c);return c

class Workshop:
    def __init__(self,name):
        self.group=col(name);self.batches=defaultdict(lambda:[[],[]])
    def poly(self,mat,vs,faces):
        points,polys=self.batches[mat];i=len(points);points.extend(vs);polys.extend([tuple(i+k for k in f) for f in faces])
    def box(self,mat,p,size,yaw=0):
        x,y,z=p;sx,sy,sz=[v*.5 for v in size];cs,sn=math.cos(yaw),math.sin(yaw)
        self.poly(mat,[(x+u*cs-v*sn,y+u*sn+v*cs,z+w) for w in (-sz,sz) for u,v in [(-sx,-sy),(sx,-sy),(sx,sy),(-sx,sy)]],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    def beam(self,mat,a,b,radius,sides=16):
        self.tube(mat,[a,b],radius,sides)
    def tube(self,mat,path,radius,sides=18,closed=False):
        path=[Vector(p) for p in path];verts=[];faces=[];axis=None
        for i,p in enumerate(path):
            a=path[i-1] if i or closed else p;b=path[(i+1)%len(path)] if i+1<len(path) or closed else p
            tangent=(b-a).normalized()
            if axis is None or abs(tangent.dot(axis))>.97:axis=tangent.cross(Vector((0,0,1)) if abs(tangent.z)<.9 else Vector((1,0,0))).normalized()
            axis=(axis-tangent*axis.dot(tangent)).normalized();other=tangent.cross(axis)
            for j in range(sides):
                v=2*PI*j/sides;verts.append(tuple(p+radius*(axis*math.cos(v)+other*math.sin(v))))
        for i in range(len(path) if closed else len(path)-1):
            for j in range(sides):
                b=(i+1)%len(path);q=(j+1)%sides;faces.append((i*sides+j,i*sides+q,b*sides+q,b*sides+j))
        if not closed:faces.extend([tuple(range(sides-1,-1,-1)),tuple((len(path)-1)*sides+j for j in range(sides))])
        self.poly(mat+'|round',verts,faces)
    def finish(self):
        for key,(vs,faces) in self.batches.items():
            if not vs:continue
            mat=key.split('|')[0];mesh=bpy.data.meshes.new(self.group.name+' · '+key);mesh.from_pydata(vs,[],faces);mesh.update();mesh.materials.append(STONES[mat])
            uv=mesh.uv_layers.new(name='Текстура в метрах')
            for poly in mesh.polygons:
                axis=max(range(3),key=lambda i:abs(poly.normal[i]))
                poly.use_smooth='|round' in key
                for li in poly.loop_indices:
                    x,y,z=vs[mesh.loops[li].vertex_index];uv.data[li].uv=(y if axis==0 else x,y if axis==2 else z)
            o=bpy.data.objects.new(mesh.name,mesh);self.group.objects.link(o)
            if '|round' not in key and mat not in ('memory','canal','glass','cloth'):
                bevel=o.modifiers.new('Рабочий радиус кромки','BEVEL');bevel.width=.022 if mat in ('stone','wall','road') else .009
                bevel.segments=3;bevel.harden_normals=True
                o.modifiers.new('Нормали больших плоскостей','WEIGHTED_NORMAL')
        return self.group

def sector(work,mat,point,r0,r1,start,end,depth,segments=8):
    verts=[]
    for d in (0,depth):
        for r in (r0,r1):
            for k in range(segments+1):
                a=start+(end-start)*k/segments;verts.append(point(math.cos(a)*r,math.sin(a)*r,d))
    n=segments+1;faces=[]
    for k in range(segments):
        for a,b in [(0,n),(n,3*n),(3*n,2*n),(2*n,0)]:faces.append((a+k,a+k+1,b+k+1,b+k))
    faces.extend([(0,n,3*n,2*n),(n-1,3*n-1,4*n-1,2*n-1)])
    work.poly(mat,verts,faces)

def arch(work,mat,point,r,thick,depth):
    number=13 if r>.8 else 9
    for i in range(number):
        sector(work,mat,point,r,r+thick*(1+.07*math.sin(i*1.9)),i*PI/number+.004,(i+1)*PI/number-.004,depth,6)

def lane_z(y):return -.02 if y<4.5 else max(0,min(5.18,math.floor((y-4.5)/.69+1)*.185))

def build_stairs():
    w=Workshop('01 · Улица, ступени и канал')
    w.box('road',(-.65,-3.8,-.18),(6.0,16.8,.32))
    for i in range(28):
        y=4.5+i*.69;z=(i+1)*.185;x=-.62+.24*math.sin(i*.11)
        w.box('stone',(x,y+.342,z/2-.027),(4.65,.692,z+.055))
        widths=[.72+R.random()*.75 for _ in range(4)];current=x-2.39
        for n in widths:
            width=4.78*n/sum(widths)
            w.box('stone',(current+width/2,y+.34,z+.015),(width-.009,.705,.075));current+=width
        if i%5==0:
            for side in (-1,1):
                xx=x+side*2.48;w.box('stone',(xx,y+.15,z+.56),(.34,.39,1.13));w.box('stone',(xx,y+.15,z+1.16),(.42,.48,.14))
    for side in (-1,1):
        pts=[]
        for i in range(29):
            y=4.65+i*.69;p=(-.62+.24*math.sin(i*.11)+side*2.48,y,.185*(i+1)+1.26);pts.append(p)
            if i%2==0:w.beam('lead',(p[0],p[1],p[2]-.99),p,.023)
        w.tube('bronze',pts,.041,24)
    for i in range(28):
        y=-7+i*.48;w.box('stone',(2.30,y,.058),(.41,.471,.24))
    w.box('stone',(2.39,-.35,-.48),(.28,13.5,.96));w.box('stone',(3.54,-.35,-.50),(.29,13.5,.92))
    w.box('canal',(2.99,-.35,-.27),(1.15,13.5,.045))
    w.finish()
    pond=Workshop('02 · Единственная лужа минуты');cx,cy=.62,-1.52
    rim=[]
    for k in range(128):
        a=k*2*PI/128;noise=1+.06*math.sin(a*3+.9)+.07*math.cos(a*5)+.027*math.sin(a*11)
        rim.append((cx+1.23*math.cos(a)*noise,cy+.59*math.sin(a)*noise,-.011))
    pond.poly('memory',rim,[tuple(range(len(rim)))]);pond.finish()

def building(id,x,y,width,base,height,sign,door=False):
    w=Workshop(id);depth=2.6+R.random()*1.2;front=x;back=x+sign*depth
    def p(u,z,off=0):return (front-sign*off,y+u,base+z)
    def box(mat,u,z,ww,hh,thick=.23,off=0):w.box(mat,p(u,z,off),(thick,ww,hh))
    levels=max(2,round(height/2.8));story=height/levels
    nwin=max(1,round(width/2.25));bay=width/nwin
    for floor in range(levels):
        z0=floor*story
        for k in range(nwin):
            mid=-width/2+(k+.5)*bay
            gap=1.05 if floor else min(1.44,bay-.42)
            low=z0+(.67 if floor else .04);high=z0+(2.02 if floor else 2.11)
            half=(bay-gap)/2
            for side in (-1,1):box('wall',mid+side*(gap/2+half/2),z0+story/2,half+.004,story+.006,.34,-.17)
            if low-z0>.03:box('wall',mid,(z0+low)/2,gap,low-z0,.34,-.17)
            box('wall',mid,(z0+story+high)/2,gap,z0+story-high,.34,-.17)
            if not floor and door and k==0:
                box('dark',mid,(low+high)/2,gap,high-low,.045,-.22)
                for plank in range(9):box('wood',mid-gap/2+(plank+.5)*gap/9,(low+high)/2,gap/9-.004,high-low-.03,.055,-.18)
                for zz in (.31,1.10,1.78):box('lead',mid,zz,gap*.89,.08,.055,-.14)
                box('bronze',mid+.28,1.07,.16,.045,.10,-.06)
            else:
                box('dark',mid,(low+high)/2,gap,high-low,.03,-.245)
                for side in (-1,1):
                    box('wood',mid+side*(gap/2-.035),(low+high)/2,.09,high-low,.11,-.065)
                for zz in (low+.045,high-.045,low+(high-low)*.61):box('wood',mid,zz,gap,.072,.095,-.07)
                box('wood',mid,(low+high)/2,.05,high-low,.08,-.065)
                for leaf in (-1,1):box('glass' if (k+floor)%3 else 'lit',mid+leaf*gap*.25,(low+high)*.5,gap*.46,high-low-.11,.018,-.12)
                if floor and (floor+k)%3==0:
                    u=mid-gap*.79;box('enamel',u,(low+high)*.5,gap*.45,high-low,.08,.075)
                    for j in range(10):box('wood',u,low+.12+(high-low-.22)*j/9,gap*.42,.039,.11,.105)
            box('stone',mid,low-.04,gap+.22,.11,.30,.065)
            box('stone',mid,high+.04,gap+.18,.11,.29,.035)
        box('stone',0,z0+.04,width+.1,.12,.32,-.015)
    for u in (-width/2,width/2):
        w.box('wall',((front+back)/2,y+u,base+height/2),(depth,.26,height))
        for i in range(int(height/.39)):
            box('stone',u, .19+i*.39,.30 if i%2 else .46,.375,.32, .015)
    eave=base+height;ridge=eave+min(2.1,depth*.48)
    vs=[(front-sign*.22,y-width/2-.2,eave),(front-sign*.22,y+width/2+.2,eave),((front+back)/2,y+width/2+.2,ridge),((front+back)/2,y-width/2-.2,ridge),(back+sign*.2,y-width/2-.2,eave),(back+sign*.2,y+width/2+.2,eave)]
    w.poly('slate',vs,[(0,1,2,3),(3,2,5,4)])
    box('wood',0,height-.06,width+.46,.19,.56,.03)
    for t in (.20,.53,.81):
        w.box('wall',((front+back)/2,y-width/2+width*t,ridge+.37),(.39,.52,.92))
        w.box('lead',((front+back)/2,y-width/2+width*t,ridge+.87),(.47,.61,.13))
    drain=[p(width*.43,.22,.19),p(width*.43,.39,.10),p(width*.43,height-.25,.10),p(width*.43,height+.02,.20)]
    w.tube('rust',drain,.055,24)
    for gz in range(1,int(height),2):box('lead',width*.43,gz,.145,.045,.19,.04)
    w.finish()

def foreground():
    w=Workshop('04 · Арочное крыльцо у двери')
    # Thin wing walls recede into a true recess. The central opening stays empty.
    x,y,z=-2.32,-1.42,0;angle=.08;front=lambda u,hh,d:(x+u*.64-d*.77,y+u*.77+d*.64,z+hh)
    def piece(u,h,d,ww,hh,depth,mat):
        w.box(mat,front(u,h,d),(ww,depth,hh),.88)
    for i in range(16):
        for s in (-1,1):
            u=s*(1.33+.12*math.sin(i*3.0));piece(u,.16+.32*i,-.13,.77+.10*(i%2),.307,.55,'stone')
    arch(w,'stone',lambda u,h,d:front(u,2.12+h,-.23+d),.93,.38,.55)
    for j in range(5):
        for k in range(5):piece((k-2)*.63+(.14 if j%2 else 0),3.57+.38*j,-.13,.62,.365,.53,'stone')
    for s in (-1,1):
        piece(s*1.16,1.07,-.12,.39,2.13,.5,'stone')
        for i in range(6):piece(s*1.15,.19+i*.35,-.20,.48,.31,.48,'stone')
    piece(0,.09,.12,2.28,.18,.76,'stone')
    # Missing notice has left two fixing holes and a sheltered patch beside the entrance.
    piece(1.43,1.65,-.40,.40,.52,.018,'scar')
    for u in (1.30,1.55):w.beam('dark',front(u,1.82,-.418),front(u,1.82,-.429),.021,20)
    w.finish()
    return front

def glazing():
    w=Workshop('05 · Павильон ремонтной смены');x0,x1=2.25,5.45;y0,y1=2.25,7.88;z0=.18;top=3.14
    w.box('stone',((x0+x1)/2,(y0+y1)/2,.07),(x1-x0+.15,y1-y0+.25,.29))
    def wall(a,b,n):
        a,b=Vector(a),Vector(b)
        for j in range(n):
            p=a.lerp(b,j/n);q=a.lerp(b,(j+1)/n);delta=(q-p).normalized();p+=delta*.045;q-=delta*.045
            def point(v,z):return (v.x,v.y,z)
            for low,high in ((.53,2.18),(2.26,3.06)):
                w.poly('glass',[point(p,low),point(q,low),point(q,high),point(p,high)],[(0,1,2,3)])
            w.beam('enamel',point(p-.045*delta,.22),point(p-.045*delta,top),.052,18)
            w.beam('enamel',point(p,2.22),point(q,2.22),.044,16)
            # Curved brass spandrel strips arch above each clear pane.
            span=(p-q).length/2;mid=(p+q)*.5
            curve=[point(mid+delta*(span*math.cos(i*PI/24)),2.33+span*.75*math.sin(i*PI/24)) for i in range(25)]
            w.tube('bronze',curve,.022,12)
        w.beam('enamel',(b.x,b.y,.22),(b.x,b.y,top),.061,18)
    wall((x0,y0,0),(x1,y0,0),4);wall((x0,y0,0),(x0,y1,0),7)
    for x in (x0,x1):
        for y in (y0,y1):w.beam('enamel',(x,y,.21),(x,y,top+.05),.079,24)
    for i in range(10):
        y=y0+(y1-y0)*i/9
        curve=[(x0+(x1-x0)*j/26,y,top+.91*math.sin(PI*j/26)) for j in range(27)]
        w.tube('enamel',curve,.042,16)
        if i<9:
            for j in range(16):
                a=j/16;b=(j+1)/16;dy=(y1-y0)/9
                w.poly('glass',[(x0+(x1-x0)*a,y,top+.91*math.sin(PI*a)),(x0+(x1-x0)*b,y,top+.91*math.sin(PI*b)),(x0+(x1-x0)*b,y+dy,top+.91*math.sin(PI*b)),(x0+(x1-x0)*a,y+dy,top+.91*math.sin(PI*a))],[(0,1,2,3)])
    for h in (.38,3.13):
        w.box('enamel',((x0+x1)/2,y0,h),(x1-x0+.12,.13,.17));w.box('enamel',(x0,(y0+y1)/2,h),(.13,y1-y0+.08,.17))
    w.box('wood',(4.45,4.45,.87),(1.65,.69,.12))
    for a in (-.7,.7):
        for b in (-.23,.23):w.box('wood',(4.45+a,4.45+b,.48),(.10,.10,.85))
    for k in range(6):w.box('bronze',(3.96+.15*k,4.44,1.02),(.08,.09,.21))
    w.finish()

def valve():
    w=Workshop('06 · Выпускная труба и болты')
    x,y=1.72,.42;rr=.255
    arc=[(x+.47*(1-math.cos(t*PI/2/32)),y,1.08+.47*math.sin(t*PI/2/32)) for t in range(33)]
    line=[(x,y,-.18),(x,y,.05),(x,y,.77)]+arc+[(2.58,y,1.55),(3.10,y,1.55)]
    w.tube('rust',line,rr,64)
    for center,axis in [((x,y,.34),'z'),((x,y,1.02),'z'),((2.57,y,1.55),'x'),((2.96,y,1.55),'x')]:
        c=Vector(center);d=Vector((0,0,1) if axis=='z' else (1,0,0));u=Vector((0,1,0));v=d.cross(u)
        for f in (-.034,.034):w.beam('bronze',c+d*(f-.026),c+d*(f+.026),.326,64)
        for k in range(10):
            pp=c+.294*(u*math.cos(k*PI/5)+v*math.sin(k*PI/5))
            w.beam('lead',pp-d*.084,pp+d*.088,.033,6)
    w.beam('bronze',(x,y,.79),(x,y-.37,.79),.115,40)
    for h in (.08,.5):
        w.box('stone',(x,y,h/2-.12),(.70,.72,h))
    w.finish()
    wheel=Workshop('07 · Маховик со светлой меткой');radius=.349
    wheel.tube('bronze',[(radius*math.cos(k*2*PI/96),0,radius*math.sin(k*2*PI/96)) for k in range(96)],.041,20,True)
    for k in range(5):
        th=k*2*PI/5
        wheel.tube('bronze',[(r*math.cos(th+.20*(1-r/radius)),-.03*math.sin(PI*r/radius),r*math.sin(th+.20*(1-r/radius))) for r in [radius*i/12 for i in range(13)]],.027,16)
    wheel.beam('bronze',(0,-.06,0),(0,.04,0),.081,40)
    wheel.beam('ivory',(.30,-.19,0),(.30,-.035,0),.039,36)
    group=wheel.finish();group.instance_offset=(0,0,0);S.collection.children.unlink(group)
    o=bpy.data.objects.new('Положение маховика',None);S.collection.objects.link(o);o.instance_type='COLLECTION';o.instance_collection=group
    o.location=(x,y-.39,.79);o.rotation_euler.y=-.43
    return o

def landmarks():
    w=Workshop('08 · Колокольня и верхняя терраса');cx,cy=-1.85,22.3;z=lane_z(cy);half=1.30
    # Open, four-pier belfry. The silhouette remains legible through its opening.
    w.box('stone',(cx,cy,z+2.12),(2.60,2.60,4.24));w.box('stone',(cx,cy,z+4.23),(2.85,2.85,.20))
    for x in (-1,1):
        for y in (-1,1):w.box('stone',(cx+x*1.09,cy+y*1.09,z+5.37),(.44,.44,2.20))
    for sign in (-1,1):
        arch(w,'stone',lambda u,h,d:(cx+u,cy+sign*(1.34-d),z+5.50+h),.90,.37,.38)
        arch(w,'stone',lambda u,h,d:(cx+sign*(1.34-d),cy+u,z+5.50+h),.90,.37,.38)
    w.box('stone',(cx,cy,z+6.85),(2.96,2.96,.22))
    w.poly('slate',[(cx+u,cy+v,z+7.02) for u,v in [(-1.54,-1.54),(1.54,-1.54),(1.54,1.54),(-1.54,1.54)]]+[(cx,cy,z+8.40)],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)])
    w.beam('bronze',(cx,cy,z+8.22),(cx,cy,z+9.05),.036);w.beam('bronze',(cx-.24,cy,z+8.81),(cx+.24,cy,z+8.81),.033)
    w.beam('lead',(cx,cy,z+4.65),(cx,cy,z+5.5),.24,40)
    w.box('stone',(7.8,29,4),(15.3,7,8))
    for i in range(17):w.box('wall',(.45+i*.92,25.54,7.96),(.87,.43,.46))
    w.finish()
    building('09 · Верхний корпус дворца',3.6,31.8,13.1,8.05,7.7,1)
    for x,y in ((4.2,26.2),(7.4,36.9)):
        t=Workshop('Дворцовый купол');t.beam('stone',(x,y,14.0),(x,y,16.65),.68,32)
        rings=[(.76,16.50),(.85,16.86),(.72,17.25),(.37,17.73),(.15,17.99),(.045,18.35)]
        vs=[(x+r*math.cos(i*PI/20),y+r*math.sin(i*PI/20),h) for r,h in rings for i in range(40)]
        t.poly('enamel',vs,[(j*40+i,j*40+(i+1)%40,(j+1)*40+(i+1)%40,(j+1)*40+i) for j in range(len(rings)-1) for i in range(40)]);t.finish()

def washing():
    w=Workshop('10 · Протянутые тросы и бельё')
    for j in range(5):
        a=Vector((-3.15,3.8+j*2.55,6.22+j*.24));b=Vector((3.53,5.1+j*2.56,6.08+j*.24))
        line=lambda t:a.lerp(b,t)-Vector((0,0,.59*4*t*(1-t)))
        w.tube('lead',[line(i/30) for i in range(31)],.012,10)
        if j not in (1,2):continue
        for k in range(5):
            pos=.15+k*.13;vs=[];faces=[];width=.062 if k%2 else .08;drop=.62 if k%2 else .47
            for iy in range(6):
                for ix in range(9):
                    t=pos+ix/8*width;v=iy/5;p=line(t)
                    p.y+=.05*math.sin(ix*1.6+v)+.088*v*v;p.z-=drop*v*(.96+.04*math.sin(ix*.7));vs.append(tuple(p))
            for iy in range(5):
                for ix in range(8):q=iy*9+ix;faces.append((q,q+1,q+10,q+9))
            w.poly('cloth',vs,faces)
    w.finish()

def load_stock(name):
    path=next((HERE/'sources'/name).glob('*.gltf'));before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path));objects=set(bpy.data.objects)-before
    mesh=[o for o in objects if o.type=='MESH'];bounds=[o.matrix_world@Vector(c) for o in mesh for c in o.bound_box]
    lo=Vector([min(p[i] for p in bounds) for i in range(3)]);hi=Vector([max(p[i] for p in bounds) for i in range(3)])
    collection=bpy.data.collections.new('Скан · '+name)
    for o in objects:
        for c in list(o.users_collection):c.objects.unlink(o)
        collection.objects.link(o)
    collection.instance_offset=((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z);return collection,hi-lo

def stock(templates,key,where,width,depth,height,yaw):
    c,extent=templates[key];swap=extent.y>extent.x and key=='large_castle_door'
    obj=bpy.data.objects.new(key,None);S.collection.objects.link(obj);obj.instance_type='COLLECTION';obj.instance_collection=c
    obj.location=where;obj.rotation_euler.z=yaw+(PI/2 if swap else 0)
    obj.scale=((depth if swap else width)/max(.001,extent.x),(width if swap else depth)/max(.001,extent.y),height/max(.001,extent.z))
    return obj

def lamp(label,loc,watts,color,size=.19):
    data=bpy.data.lights.new(label,'POINT');data.energy=watts;data.color=color;data.shadow_soft_size=size
    o=bpy.data.objects.new(label,data);S.collection.objects.link(o);o.location=loc;return o

def setup():
    global S,STONES
    bpy.ops.wm.read_factory_settings(use_empty=True);S=bpy.context.scene;S.name='Меридиан · четыре состояния одной улицы';S.unit_settings.system='METRIC'
    bpy.context.preferences.filepaths.save_version=0;bpy.context.preferences.edit.keyframe_new_interpolation_type='CONSTANT'
    STONES=make();build_stairs()
    for side,edge in ((-1,-3.02),(1,4.24)):
        y=-4.7 if side<0 else 7.9
        for i in range(7):
            width=3.5+R.random()*1.65;base=lane_z(y+width*.5)-.37
            building(('Левый фасад ' if side<0 else 'Правый фасад ')+str(i+1),edge+side*R.uniform(0,.44),y+width*.5,width,base,6.0+R.uniform(0,3.5),side,True)
            y+=width+.015
    front=foreground();glazing();wheel=valve();landmarks();washing()
    stock_items={k:load_stock(k) for k in ('large_castle_door','industrial_wall_sconce','wine_barrel_01','wooden_crate_01')}
    stock(stock_items,'large_castle_door',front(0,.12,-.02),1.76,.21,2.89,.88)
    stock(stock_items,'industrial_wall_sconce',front(1.30,2.37,.18),.42,.40,.72,.88)
    lamp('Тёплый свет у двери',front(1.30,2.65,.40),91,(1,.53,.22),.14)
    for i,(x,y) in enumerate([(-2.16,1.18),(-2.25,2.02),(-2.33,5.05),(3.95,6.36),(3.37,7.71)]):
        stock(stock_items,'wine_barrel_01',(x,y,lane_z(y)+.04),.52,.54,.83,.3*i)
    for i,(x,y) in enumerate([(-1.87,2.8),(-2.24,3.38),(3.35,6.93),(3.68,3.55)]):
        stock(stock_items,'wooden_crate_01',(x,y,lane_z(y)+.02),.65,.4,.44,.13*i)
    lamp('Лампа над верстаком',(3.67,3.29,2.35),190,(1,.55,.24),.29)
    lamp('Дежурная лампа',(4.72,6.82,2.52),105,(1,.48,.19),.23)
    world=bpy.data.worlds.new('Пасмурное небо над проливом');S.world=world;world.use_nodes=True
    t=world.node_tree;nodes=t.nodes;env=nodes.new('ShaderNodeTexEnvironment');env.image=bpy.data.images.load(str(HERE/'sources/kloofendal_overcast/sky.hdr'),check_existing=True)
    t.links.new(env.outputs[0],nodes.get('Background').inputs[0]);nodes.get('Background').inputs['Strength'].default_value=.55
    sunlight=bpy.data.lights.new('Разрыв облаков','SUN');sunlight.energy=1.9;sunlight.angle=math.radians(3);sunlight.color=(1,.855,.69)
    o=bpy.data.objects.new('Разрыв облаков',sunlight);S.collection.objects.link(o);o.rotation_euler=Vector((.71,.45,-.8)).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('28 мм · общая камера');c=bpy.data.objects.new('Камера с порога',cam);S.collection.objects.link(c);S.camera=c
    c.location=(-.04,-5.7,1.64);target=Vector((.02,9.8,3.74));c.rotation_euler=(target-c.location).to_track_quat('-Z','Y').to_euler();cam.lens=27;cam.clip_start=.04;cam.clip_end=500
    S.frame_end=73;S.render.engine='CYCLES';S.cycles.samples=38;S.cycles.use_denoising=True;S.cycles.max_bounces=8;S.cycles.transparent_max_bounces=8
    S.render.resolution_x=S.render.resolution_y=1024;S.render.resolution_percentage=100;S.view_settings.exposure=.05
    try:
        pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.refresh_devices()
        devices=[d for d in pref.devices if d.type=='OPTIX']
        if devices:
            for d in pref.devices:d.use=d in devices
            S.cycles.device='GPU'
    except (RuntimeError,TypeError):pass
    for f,name in zip(FRAMES,['01 Патина памяти','02 Уголь и латунь','03 Эмалевый город','04 Стеклянная минута']):S.timeline_markers.new(name,frame=f)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.overlay.show_overlays=False
    return wheel

def render(out,fmt):
    S.render.image_settings.file_format=fmt;S.render.filepath=str(out);bpy.ops.render.render(write_still=True)

def main():
    wheel=setup();S.frame_set(73);original=wheel.rotation_euler.y;wheel.rotation_euler.y=original+PI*.55
    hist=HERE/'memory.exr';S.render.image_settings.color_depth='16';render(hist,'OPEN_EXR')
    wheel.rotation_euler.y=original;image=bpy.data.images.load(str(hist),check_existing=True);image.pack()
    history_surface(STONES['memory'],image);engraving(S,S.render.resolution_x)
    S.frame_set(1);S.render.image_settings.file_format='PNG';S.render.image_settings.color_mode='RGB';S.render.image_settings.color_depth='8';S.render.filepath='//01.png'
    bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'Meridian_Shader_Study.blend'),compress=True,relative_remap=True)
    for f,name in zip(FRAMES,['01','02','03','04']):
        S.frame_set(f);render(HERE/(name+'.png'),'PNG')
    print('FOUR MATCHED CAMERAS COMPLETE',flush=True)
if __name__=='__main__':main()
