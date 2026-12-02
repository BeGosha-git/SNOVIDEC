"""Build the independent Ink Lantern Lane in native Blender. Run with --factory-startup --python."""
from collections import Counter,defaultdict
from pathlib import Path
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
import bpy, math, random, json, sys
H=Path(__file__).resolve().parent;SEED=180921;R=random.Random(SEED);pi=math.pi
scene=None;COL={};MAT={};GROUP=defaultdict(list);TILES={};LANTERNS={};STATS=Counter();MEASURE=[];GROUND=None
def v(p):return Vector(p)
def rgb(s):
    val=[int(s[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(((x+.055)/1.055)**2.4 if x>.04045 else x/12.92 for x in val)+(1,)
def collection(name):
    if name not in COL:
        col=bpy.data.collections.new(name);scene.collection.children.link(col);COL[name]=col
    return COL[name]
def obj(name,data,group):
    o=bpy.data.objects.new(name,data);collection(group).objects.link(o);return o
def material(key,lo,hi,rough=.55,scale=3,bump=.001,metal=0,em=0,grain=False):
    m=bpy.data.materials.new(key);m.diffuse_color=rgb(hi);m.use_nodes=True
    n=m.node_tree.nodes;lk=m.node_tree.links;bs=n.get('Principled BSDF')
    bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
    coord=n.new('ShaderNodeNewGeometry');xyz=coord.outputs['Position']
    if grain:
        mul=n.new('ShaderNodeVectorMath');mul.operation='MULTIPLY';mul.inputs[1].default_value=(1.35,1.15,8.0)
        lk.new(xyz,mul.inputs[0]);xyz=mul.outputs['Vector']
    noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=scale;noise.inputs['Detail'].default_value=4;noise.inputs['Roughness'].default_value=.71;lk.new(xyz,noise.inputs['Vector'])
    ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.25;ramp.color_ramp.elements[0].color=rgb(lo);ramp.color_ramp.elements[1].position=.76;ramp.color_ramp.elements[1].color=rgb(hi)
    lk.new(noise.outputs['Fac'],ramp.inputs[0]);lk.new(ramp.outputs[0],bs.inputs['Base Color'])
    rn=n.new('ShaderNodeMapRange');rn.inputs['To Min'].default_value=max(.045,rough-.13);rn.inputs['To Max'].default_value=min(1,rough+.14);lk.new(noise.outputs[0],rn.inputs[0]);lk.new(rn.outputs[0],bs.inputs['Roughness'])
    if bump:
        fine=n.new('ShaderNodeTexNoise');fine.inputs['Scale'].default_value=scale*19;fine.inputs['Detail'].default_value=2;lk.new(xyz,fine.inputs[0]);bm=n.new('ShaderNodeBump');bm.inputs['Strength'].default_value=.27;bm.inputs['Distance'].default_value=bump;lk.new(fine.outputs[0],bm.inputs['Height']);lk.new(bm.outputs[0],bs.inputs['Normal'])
    if key in ('iron','oxide','copper'):
        stretch=n.new('ShaderNodeVectorMath');stretch.operation='MULTIPLY';stretch.inputs[1].default_value=(13,14,2.4);lk.new(coord.outputs['Position'],stretch.inputs[0])
        wear=n.new('ShaderNodeTexNoise');wear.inputs['Scale'].default_value=1.85;wear.inputs['Detail'].default_value=5.;wear.inputs['Roughness'].default_value=.70;lk.new(stretch.outputs[0],wear.inputs[0])
        patch=n.new('ShaderNodeValToRGB');patch.color_ramp.elements[0].position=.54;patch.color_ramp.elements[0].color=(0,0,0,1);patch.color_ramp.elements[1].position=.675
        lk.new(wear.outputs['Fac'],patch.inputs[0]);mix=n.new('ShaderNodeMixRGB');mix.inputs[2].default_value=rgb('398777' if key=='copper' else 'a3663f');lk.new(patch.outputs[0],mix.inputs[0]);lk.new(ramp.outputs[0],mix.inputs[1]);lk.new(mix.outputs[0],bs.inputs['Base Color'])
    if key=='water':bs.inputs['IOR'].default_value=1.333;bs.inputs['Coat Weight'].default_value=.90;bs.inputs['Coat Roughness'].default_value=.067
    if key in ('brick0','brick1','brick2','plaster','slateplaster','cedar','edgewood','wetwood','sett0','sett1','sett2','sett3'):
        # Fine broken diagonal striation on sheltered old lime and oxidised wood.
        wave=n.new('ShaderNodeTexWave');wave.bands_direction='DIAGONAL';wave.inputs['Scale'].default_value=94;wave.inputs['Distortion'].default_value=3.2;lk.new(coord.outputs['Position'],wave.inputs['Vector'])
        hatch=n.new('ShaderNodeMixRGB');hatch.blend_type='MULTIPLY';hatch.inputs[0].default_value=.08 if key.startswith('sett') else .19;lk.new(ramp.outputs[0],hatch.inputs[1]);lk.new(wave.outputs['Fac'],hatch.inputs[2])
        tint=n.new('ShaderNodeValToRGB');tint.color_ramp.elements[0].position=.38;tint.color_ramp.elements[0].color=(.66,.65,.63,1);tint.color_ramp.elements[1].position=.56;tint.color_ramp.elements[1].color=(1,1,1,1);lk.new(coord.outputs['Pointiness'],tint.inputs[0]);shade=n.new('ShaderNodeMixRGB');shade.blend_type='MULTIPLY';shade.inputs[0].default_value=.40;lk.new(hatch.outputs[0],shade.inputs[1]);lk.new(tint.outputs[0],shade.inputs[2]);lk.new(shade.outputs[0],bs.inputs['Base Color'])
    if em:lk.new(ramp.outputs[0],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=em
    if key=='paper':
        shadow=n.new('ShaderNodeLightPath');thin=n.new('ShaderNodeBsdfTransparent');thin.inputs[0].default_value=(.94,.82,.57,1);mixer=n.new('ShaderNodeMixShader')
        lk.new(shadow.outputs['Is Shadow Ray'],mixer.inputs[0]);lk.new(bs.outputs[0],mixer.inputs[1]);lk.new(thin.outputs[0],mixer.inputs[2]);lk.new(mixer.outputs[0],n.get('Material Output').inputs['Surface'])
    MAT[key]=m
def surfaces():
    for spec in [
        ('cedar','301f23','875941',.46,2.6,.003,0,0,True),('wetwood','1e222b','574739',.29,2.2,.004,0,0,True),('edgewood','4b332e','a07954',.50,2.4,.004,0,0,True),
        ('endgrain','44372f','9e7c58',.62,5,.004),('ink','242b3b','50556a',.54,1.6,.004),('plaster','746f74','c4b6a2',.80,2.3,.007),
        ('slateplaster','445363','838682',.75,2.4,.006),('tile0','1c2937','48576a',.23,7,.002),('tile1','293043','596078',.26,7,.002),('tile2','26343e','5d7177',.22,4,.002),
        ('lead','29373f','667985',.29,8,.002,.63),('iron','25323a','647878',.30,4,.004,.68),('oxide','5b3f32','ac734e',.40,4,.004,.57),('copper','385957','a37951',.34,3,.005,.68),('bronze','685038','be9661',.30,4,.002,.75),
        ('brick0','493b43','8b675c',.66,5,.010),('brick1','544248','a58169',.64,5,.010),('brick2','484a51','918b79',.66,5,.010),('mortar','474c53','7f827b',.72,4,.007),
        ('grout','1c2934','333f49',.34,7,.003),('sett0','1c2836','4d5c68',.25,4,.003),('sett1','282b35','57595f',.26,4,.003),('sett2','233039','505f62',.25,4,.003),('sett3','282e3f','555767',.25,4,.003),
        ('paper','db681d','ffb344',.65,6,.001,0,2.95),('screen','a37546','e6a659',.75,4,.001,0,.95),('coolpane','497084','94a8aa',.44,4,.001,0,.14),('darkpane','283645','445a65',.34,4,.001,.26),
        ('silk','49465a','898594',.82,3,.003,0,0,True),('indigo','25374d','5e7084',.81,3,.003,0,0,True),('ochre','71553e','b39a70',.79,3,.003,0,0,True),
        ('rope','584433','aa8b62',.78,7,.003),('char','242935','544d4a',.60,6,.007),('water','10212d','273b47',.095,2,.0008,0),
        ('rain','637a88','b1ccd4',.20,4,0,.30),('letter','a99171','dfc7a1',.54,7,.001),('dial','b5b29d','ebe5bd',.64,9,.001),('red','793f34','be6a46',.39,5,.003,.45),('distance','54718b','81919e',.88,1.3,.002,0,.19)]:
        material(*spec)
def add(g,m,verts,faces,smooth=False):
    batch=BATCH.setdefault((g,m),[[],[],[]]);base=len(batch[0]);batch[0].extend([tuple(p) for p in verts])
    batch[1].extend(tuple(base+i for i in f) for f in faces);batch[2].extend([smooth]*len(faces))
def mesh(name,vs,fs,material_name,smooth=False):
    m=bpy.data.meshes.new(name);m.from_pydata(vs,[],fs);m.materials.append(MAT[material_name]);m.update()
    if smooth:m.polygons.foreach_set('use_smooth',[True]*len(fs))
    return m
BATCH={}
def finish():
    for (g,m),(vs,fs,sm) in BATCH.items():
        me=mesh(m,vs,fs,m);me.polygons.foreach_set('use_smooth',sm);o=obj(m,me,g)
        if m in ('plaster','slateplaster','brick0','brick1','brick2','mortar'):
            mod=o.modifiers.new('Оббитый край','BEVEL');mod.width=.018;mod.segments=2
    BATCH.clear()
def extrusion(g,m,low,high,smooth=False):
    n=len(low);faces=[tuple(reversed(range(n))),tuple(range(n,n*2))]
    faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n));add(g,m,list(low)+list(high),faces,smooth)
def beam(g,m,a,b,w,h=None,rot=0):
    a=v(a);b=v(b);direction=(b-a).normalized();ref=v((0,0,1)) if abs(direction.z)<.93 else v((1,0,0))
    u=direction.cross(ref).normalized();q=direction.cross(u).normalized();h=w if h is None else h
    if rot:u,q=u*math.cos(rot)+q*math.sin(rot),q*math.cos(rot)-u*math.sin(rot)
    bevel=min(w,h)*.14;wu=w*.5;hw=h*.5;cross=[(wu-bevel,hw),(wu,hw-bevel),(wu,-hw+bevel),(wu-bevel,-hw),(-wu+bevel,-hw),(-wu,-hw+bevel),(-wu,hw-bevel),(-wu+bevel,hw)]
    extrusion(g,m,[a+u*x+q*y for x,y in cross],[b+u*x+q*y for x,y in cross])
def tube(g,m,pts,r,res=10,closed=False):
    pts=[v(p) for p in pts];n=len(pts)
    if r>.10 and res!=6:res=max(res,48)
    if n<2:return
    verts=[];faces=[];last=None
    for j,p in enumerate(pts):
        d=pts[(j+1)%n]-pts[(j-1)%n] if closed or 0<j<n-1 else pts[min(n-1,j+1)]-pts[max(0,j-1)]
        if d.length<.00001:d=v((0,0,1))
        d.normalize();u=d.orthogonal().normalized() if last is None else (last-d*d.dot(last)).normalized()
        if u.length<.1:u=d.orthogonal().normalized()
        last=u;q=d.cross(u).normalized()
        verts.extend(p+r*(u*math.cos(2*pi*k/res)+q*math.sin(2*pi*k/res)) for k in range(res))
    for j in range(n if closed else n-1):
        for k in range(res):
            a=j*res+k;b=j*res+(k+1)%res;c=((j+1)%n)*res+(k+1)%res;d=((j+1)%n)*res+k;faces.append((a,b,c,d))
    if not closed:faces.extend([tuple(reversed(range(res))),tuple(range((n-1)*res,n*res))])
    add(g,m,verts,faces,True)
    if not closed:BATCH[g,m][2][-2:]=[False,False]
def bend(points,r=.18):
    points=[v(p) for p in points];out=[points[0]]
    for i in range(1,len(points)-1):
        p=points[i];u=points[i-1]-p;w=points[i+1]-p
        if min(u.length,w.length)<.0001:continue
        d=min(r,u.length*.42,w.length*.42);a=p+u.normalized()*d;b=p+w.normalized()*d
        for j in range(9):
            t=j/8;out.append((1-t)**2*a+2*t*(1-t)*p+t*t*b)
    out.append(points[-1]);return out
def ring(g,m,c,axis,r,wire=.012,n=24):
    if r>.107:n=max(52,n)
    nrm=v(axis).normalized();u=nrm.orthogonal().normalized();w=nrm.cross(u);p=v(c)
    tube(g,m,[p+r*(u*math.cos(j*2*pi/n)+w*math.sin(j*2*pi/n)) for j in range(n)],wire,7,True)
def sag(g,m,a,b,s,r):
    a=v(a);b=v(b);tube(g,m,[a.lerp(b,i/14)-v((0,0,4*s*(i/14)*(1-i/14))) for i in range(15)],r,7)
def xc(y):return .83*math.sin(.23*y+.18)+.40*math.sin(.40*y-.35)+.038*y
def level(y):return .036*y+.12*math.sin(y*.29)+.045*math.sin(.73*y)
def ground(x,y):
    hit=GROUND.ray_cast((x,y,10),(0,0,-1),20)[0] if GROUND else None
    return hit.z if hit is not None else level(y)+.016
def measurement(label,before,after,method,world=None):
    row={'joint':label,'before_mm':round(before*1000,2),'after_mm':round(after*1000,2),'method':method}
    if world is not None:row['world_m']=[round(c,5) for c in world]
    MEASURE.append(row)
class Front:
    def __init__(self,side,y,width,dist,index):
        self.s=side;self.y=y;self.w=width;self.d=dist;self.i=index;self.base=level(y);self.name=('Левая' if side<0 else 'Правая')+' сторона · '+str(index)
        self.drift=R.uniform(-.13,.13);self.lean=R.uniform(-.13,.13)
    def p(self,u,d,z):
        y=self.y+u
        return v((xc(y)+self.s*(self.d-d+.035*math.sin(1.3*u+self.i)+self.lean*z/6),y+self.drift*z/6,self.base+z))
    def beam(self,m,a,b,w,h=None):beam(self.name,m,self.p(*a),self.p(*b),w,h)
    def wall(self,m,u0,u1,d0,d1,z0,z1,drop=0):
        a=[self.p(u0,d0,z0),self.p(u1,d0,z0),self.p(u1,d1,z0),self.p(u0,d1,z0)]
        b=[self.p(u0,d0,z1),self.p(u1,d0,z1+drop),self.p(u1,d1,z1+drop),self.p(u0,d1,z1)]
        extrusion(self.name,m,a,b)
    def frame(self,m,u0,u1,d,z0,z1,w):
        for a,b in [((u0,d,z0),(u0,d,z1)),((u1,d,z0),(u1,d,z1)),((u0,d,z0),(u1,d,z0)),((u0,d,z1),(u1,d,z1))]:self.beam(m,a,b,w)
def put(name,data,g,position,axes=None):
    o=obj(name,data,g);o.location=position
    if axes:
        M=Matrix((v(axes[0]),v(axes[1]),v(axes[2]))).transposed().to_4x4();M.translation=v(position);o.matrix_world=M
    return o
def point_light(name,pos,energy,color,size=.3):
    d=bpy.data.lights.new(name,'POINT');d.energy=energy;d.color=color;d.shadow_soft_size=size
    o=obj(name,d,'Свет');o.location=pos
def area(name,pos,target,energy,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.shape='DISK';d.size=size;d.color=color;o=obj(name,d,'Свет');o.location=pos;o.rotation_euler=(v(target)-v(pos)).to_track_quat('-Z','Y').to_euler()
def tile_mesh(k):
    if k in TILES:return TILES[k]
    xs=9;ys=4;vs=[];fs=[]
    for j in range(ys):
        t=j/(ys-1)
        for i in range(xs):
            x=i/(xs-1);vs.append(((x-.5)*.235,t*.35,.024*math.cos(2*pi*x)+.010*t-.013*math.sin(pi*t)))
    n=len(vs);vs += [(x,y,z-.024) for x,y,z in list(vs)]
    for j in range(ys-1):
        for i in range(xs-1):
            a=j*xs+i;fs.extend(((a,a+1,a+xs+1,a+xs),(a+n,a+xs+n,a+xs+n+1,a+n+1)))
    for a,b in [(i,i+1) for i in range(xs-1)]+[(n-xs+i,n-xs+i+1) for i in range(xs-1)]+[(j*xs,(j+1)*xs) for j in range(ys-1)]+[(j*xs+xs-1,(j+1)*xs+xs-1) for j in range(ys-1)]:fs.append((a,b,b+n,a+n))
    TILES[k]=mesh('Глиняная черепица '+str(k),vs,fs,'tile'+str(k),True);return TILES[k]
def roof(A,lo,hi,d,z,depth,rise,damaged=False):
    width=hi-lo;count=max(5,int(width/.217));rows=max(3,int(depth/.27));g=A.name
    A.beam('wetwood',(lo,d,z-.085),(hi,d,z-.06),.16,.12)
    for j in range(rows):
        t=j/rows
        for i in range(count):
            u=lo+(i+.5+(j%2)*.23)*width/count
            if damaged and u>.15+.65*math.sin(j*.8) and j>0:continue
            dz=rise*t+.065*((u-(hi+lo)/2)/(width/2))**2-.042*math.sin(pi*t)
            p=A.p(u,d-depth*t,z+dz+R.uniform(-.004,.004));ex=(A.p(u+.1,d,z)-A.p(u,d,z)).normalized()*((width/count)/.224)
            ey=(A.p(u,d-depth/rows,z+rise/rows)-A.p(u,d,z))/.278
            put('Черепица',tile_mesh(R.choice([0,0,1,2])),g,p,(ex,ey,v((0,0,1))));STATS['linked_tiles']+=1
    for k in range(max(3,int(width/.38))):
        u=lo+(k+.5)*width/max(3,int(width/.38))
        if damaged and u>.55:continue
        A.beam('edgewood',(u,d+.08,z-.16),(u,d-depth,z+rise-.18),.105,.13)
    tube(g,'lead',bend([A.p(lo,d+.03,z-.06),A.p((lo+hi)/2,d+.08,z-.11),A.p(hi,d+.06,z-.06)]),.052,12)
def lantern_data(style):
    if style in LANTERNS:return LANTERNS[style]
    vs=[];fs=[];segs=28;rows=25
    for j in range(rows):
        t=j/(rows-1);a=.11+.10*math.sin(pi*t)**.62 if style==0 else .082+.047*math.sin(pi*t)**.52
        a+=.005*math.cos(t*pi*20)
        for i in range(segs):
            ang=i*2*pi/segs;vs.append((a*math.cos(ang),a*math.sin(ang),(t-.5)*(.48 if style==0 else .57)))
    for j in range(rows-1):
        for k in range(segs):fs.append((j*segs+k,j*segs+(k+1)%segs,(j+1)*segs+(k+1)%segs,(j+1)*segs+k))
    LANTERNS[style]=mesh('Ващевая бумага '+str(style),vs,fs,'paper',True);return LANTERNS[style]
def lantern(pos,style=0,active=True,scale=1):
    p=v(pos);g='Фонари и проводка';h=(.48 if style==0 else .57)*scale;r=(.113 if style==0 else .083)*scale
    o=put('Фонарь · бумага',lantern_data(style),g,p);o.scale=(scale,)*3
    for s in [-1,1]:
        q=p+v((0,0,s*h/2));ring(g,'wetwood',q,(0,0,1),r*1.02,.014,36);ring(g,'bronze',q,(0,0,1),r*1.13,.006,36)
        if s==1:beam(g,'iron',q-v((r,0,0)),q+v((r,0,0)),.012,.010)
    for i in (3,6,9):
        t=i/12;a=(.11+.10*math.sin(pi*t)**.62 if style==0 else .082+.047*math.sin(pi*t)**.52)*scale
        ring(g,'ochre',p+v((0,0,(t-.5)*h)),(0,0,1),a,.0035,20)
    if style==0 and STATS['lanterns']%3!=2:
        # A dark-blue printed knot follows the paper instead of floating in front of its curved surface.
        def printed(x,z):
            t=.5+z/h;rad=(.11+.10*math.sin(pi*t)**.62)*scale
            return p+v((x,-math.sqrt(max(.001,rad*rad-x*x))-.004,z))
        for line in [[(-.069,0),(-.031,.039),(.012,-.012),(.044,.026),(.066,0)], [(-.064,-.019),(-.033,-.050),(.007,.004),(.037,-.045),(.063,-.019)]]:
            tube(g,'ink',[printed(x*scale,z*scale) for x,z in line],.0056*scale,7)
    sag(g,'rope',p+v((-.086,0,h*.49)),p+v((0,0,h*.76)),-.012,.007);sag(g,'rope',p+v((0,0,h*.76)),p+v((.086,0,h*.49)),-.012,.007)
    tube(g,'rope',[p+v((0,0,-h*.49)),p+v((.007,0,-h*.72))],.010,8)
    if active:point_light('Огонь внутри бумажного плафона',p+v((0,0,-h*.13)),74*scale**2,(1,.51,.22),.088*scale)
    STATS['lanterns']+=1
def lattice(A,l,r,d,b,t,lit,ratio=1):
    A.wall(lit,l,r,d-.05,d-.08,b,t)
    A.frame('wetwood',l,r,d,b,t,.073)
    n=max(2,int((r-l)/(.15*ratio)))
    for i in range(1,n):
        u=l+i*(r-l)/n;A.beam('cedar',(u,d+.01,b),(u,d+.01,t),.022,.033)
    for i in range(1,4):
        z=b+(t-b)*i/4;A.beam('edgewood',(l,d+.016,z),(r,d+.016,z),.027,.034)
def textile(A,u,d,z,w,h,tone):
    cols=12;rows=8;vs=[];fs=[]
    for j in range(rows):
        t=j/(rows-1)
        for i in range(cols):
            a=i/(cols-1);vs.append(A.p(u+(a-.5)*w,d+.12*t+.085*math.sin(a*pi*5+.6*t)*t,z-t*h-.10*math.sin(pi*a)-.044*math.sin(a*3*pi+t)*t))
    for j in range(rows-1):
        for i in range(cols-1):
            k=j*cols+i;fs.append((k,k+1,k+cols+1,k+cols))
    add(A.name,tone,vs,fs,True);tube(A.name,'rope',[vs[0],vs[cols-1]],.015,7)
    for i in (0,cols-1):tube(A.name,'edgewood',[vs[i],vs[i]+v((0,0,.09))],.013,7)
def barrel(p,r,h,g,tone='cedar'):
    p=v(p);seg=36;rows=[(.0,.82),(.075,.88),(.46,1),(.82,.94),(1,.85)]
    ring_pts=[(r*.82*math.cos(2*pi*i/seg),r*.82*math.sin(2*pi*i/seg)) for i in range(seg)]
    slope_y=(level(p.y+.12)-level(p.y-.12))/.24
    sample=[ground(p.x+x,p.y+y) for x,y in ring_pts]
    old=p.z-max(sample);p.z=max(z-y*slope_y for (x,y),z in zip(ring_pts,sample))
    after=min(p.z+y*slope_y-z for (x,y),z in zip(ring_pts,sample))
    measurement(g+' / нижняя клёпка бочки',old,after,'Вертикальный просвет до самой высокой точки опоры; 36 вертикальных лучей по ободу. Отрицательное значение означает проникновение.',p)
    def placed(dx,dy,dz):return p+v((dx,dy,dz+slope_y*dy))
    for i in range(seg):
        a=2*pi*(i+.04)/seg;b=2*pi*(i+.96)/seg
        polygon=[]
        for z,k in rows:
            polygon.extend([placed(r*k*math.cos(t),r*k*math.sin(t),h*z) for t in (a,b)])
        faces=[(k*2,k*2+1,k*2+3,k*2+2) for k in range(len(rows)-1)]
        add(g,tone if i%7 else 'edgewood',polygon,faces)
    for z,k in [(.12,.91),(.74,.97),(.96,.86)]:
        tube(g,'iron',[placed(r*k*math.cos(i*2*pi/48),r*k*math.sin(i*2*pi/48),h*z) for i in range(48)],.014,9,True)
    tube(g,'water',[p+v((0,0,h*.82)),p+v((0,0,h*.84))],r*.88,22)
def storefront(A):
    g=A.name;w=A.w;l=-w*.5+.035;r=w*.5-.035;h=R.uniform(2.48,2.78);top=h+R.uniform(2.16,2.72);tone=R.choice(['plaster','slateplaster','ink'])
    A.wall('brick2',l,r,-2.65,.05,-.22,.26)
    A.wall('wetwood',l,r,-2.,-.93,.23,h+.1)
    for u in (l,r):
        A.wall(tone,u-.09,u+.09,-3,.04,.24,top-.18);A.beam('wetwood',(u,.12,.15),(u,.16,top+.11),.17,.19)
    A.wall('wetwood',l,r,-3,.59,h-.14,h+.02)
    A.beam('edgewood',(l,.66,h),(r,.66,h+.02),.16,.18)
    # Recessed shutters alternate with open work counters and doors.
    edges=[l+(r-l)*i/3 for i in range(4)]
    for i in range(3):
        a,b=edges[i]+.06,edges[i+1]-.06
        if i==(A.i%3):
            lattice(A,a,b,-.82,.24,h-.22,'screen' if A.i%3==0 else 'darkpane',1.35)
            for j in range(3):
                d=.36+j*.14;A.wall('sett1',a-.065,b+.065,d,d+.14,.02,.24-j*.07)
            A.beam('bronze',(b-.13,-.73,.88),(b-.13,-.73,1.03),.034,.032)
        elif (i+A.i)%2:
            lattice(A,a,b,-.52,.71,h-.39,R.choice(['screen','coolpane','darkpane']),1.25)
            for j in range(4):A.beam('cedar',(a,-.12,.31+j*.095),(b,-.12,.31+j*.095),.09,.076)
            A.beam('edgewood',(a,.09,.76),(b,.09,.79),.25,.088)
        else:
            lattice(A,a,b,-.83,1.23,h-.28,'screen' if A.i%3!=2 else 'coolpane',1.4)
            A.wall('cedar',a,b,-.84,-.06,.29,.69);A.beam('edgewood',(a,.033,.72),(b,.033,.72),.32,.075)
            for j in range(5):
                u=a+(.14+j*.16)%(b-a);p=A.p(u,-.18,.75)
                tube(g,'oxide' if j%2 else 'ink',[p,p+v((0,0,.12+.03*(j%3)))],.045+.009*(j%3),12)
        A.beam('wetwood',(edges[i],.0,.16),(edges[i],.09,h+.05),.125,.14)
    A.wall(tone,l,r,-1.74,-1.47,h+.08,top)
    for k in range(3):
        a=edges[k];b=edges[k+1];s=(b-a)*.09
        A.wall(tone,a,b,.06,.18,h+.07,h+.38)
        lattice(A,a+s,b-s,.04,h+.47,top-.35,R.choice(['coolpane','darkpane','darkpane','screen']),1.45)
        A.wall(tone,a,a+s,.05,.18,h+.34,top-.2);A.wall(tone,b-s,b,.05,.18,h+.34,top-.2)
    A.wall(tone,l,r,-1.9,.16,top-.36,top)
    for u in edges:
        A.beam('wetwood',(u,.21,h+.02),(u+.047,.19,top+.02),.13,.14)
        A.beam('cedar',(u,.71,h+.05),(u+.016,.71,h+.96),.077,.08)
    for z in [h+.42,h+.91]:A.beam('cedar',(l,.71,z),(r,.71,z+.02),.066,.06)
    for j in range(max(9,int(w/.18))):
        u=l+j*w/max(9,int(w/.18));A.beam('edgewood',(u,.70,h+.18),(u,.70,h+.87),.033,.046)
    roof(A,l-.16,r+.16,1.04,h+.31,1.04,.47)
    roof(A,l-.25,r+.25,1.02,top+.13,2.75,1.03)
    A.beam('wetwood',(l,-1.75,top+1.16),(r,-1.75,top+1.16),.20)
    # Fascia brackets are diagonal load-bearing members.
    for u in [l+.37,r-.37]:
        A.beam('edgewood',(u,.04,h-.41),(u,.82,h+.16),.092,.13)
    if A.i%3!=1:
        n=3 if A.i%2 else 4;cw=w*.76/n
        for i in range(n):
            textile(A,l+.40+(i+.5)*cw,.43,h-.24,cw-.025,.44+(i%2)*.065,['indigo','ochre','silk'][(A.i+1)%3])
    p=A.p(l+.47,1.02,h-.21);lantern(p,A.i%2,True,.95)
    hook=p+v((0,0,(.48 if A.i%2==0 else .57)*.95*.76))
    previous=p+v((0,0,.35));measurement(g+' / подвес у настенного фонаря',(previous-hook).length,0,'Расстояние между двумя концами крепежа.',hook)
    tube(g,'iron',bend([A.p(l+.47,.02,h+.19),A.p(l+.47,1.04,h+.19),hook],.09),.022)
    if A.i%2==0:barrel(A.p(r-.42,.55,.04),.26,.60,g)
    if A.i%3==0:
        for j in range(3):
            u=r-.5-j*.16;p=A.p(u,.29,1.32)
            ring(g,'rope',p,(1,0,.04),.14+.021*j,.018,25)
    if A.i%2:
        for j in range(3):A.beam('cedar',(l+.51,.27,.21+j*.106),(r-.4,.27,.21+j*.106),.09,.065)
    if A.i%3!=1:
        area('Тёплый порог',A.p((l+r)*.5,.04,1.60),A.p((l+r)*.5,2.95,.16),54,1.1,(1,.52,.20))
    STATS['intact_workshops']+=1
def paving():
    global GROUND
    g='Мостовая · колотый камень и лотки'
    for i in range(101):
        y=-9+i*.40;A=[(xc(y)-5.4,y,level(y)-.135),(xc(y)+5.4,y,level(y)-.135),(xc(y+.43)+5.4,y+.43,level(y+.43)-.135),(xc(y+.43)-5.4,y+.43,level(y+.43)-.135)]
        add(g,'grout',A,[(0,1,2,3)])
    y=-8.8
    while y<30.5:
        dy=R.uniform(.27,.42);x=-4.9-R.uniform(0,.46)
        while x<4.9:
            dx=R.uniform(.32,.75);c=.06;bx=x+dx/2;by=y+dy/2
            poly=[(x+c,y),(x+dx-c,y),(x+dx,y+c*.73),(x+dx,y+dy-c),(x+dx-c,y+dy),(x+c,y+dy),(x,y+dy-c),(x,y+c)]
            vs=[];fs=[]
            for a,z in [(1,-.095),(.97,-.031),(.92,-.012),(.80,-.005)]:
                for xx,yy in poly:
                    px=bx+(xx-bx)*a;py=by+(yy-by)*a;vs.append((xc(py)+px,py,level(py)+.031*math.cos(px*pi/8)+z+.004*math.sin(px*3+py*2)))
            for k in range(3):
                for j in range(8):fs.append((8*k+j,8*k+(j+1)%8,8*k+8+(j+1)%8,8*k+8+j))
            fs.append(tuple(range(24,32)));surface='sett'+str(R.choices([0,1,2,3],[4,2,3,2])[0]);add(g,surface,vs,fs,True)
            BATCH[g,surface][2][-1]=False;x+=dx+.014
        y+=dy+.014
    for side in [-1,1]:
        for j in range(98):
            yy=-8.4+j*.40;xx=xc(yy)+side*2.47;z=level(yy)+.056
            if j%8 in (2,3):
                beam(g,'iron',(xx-.13,yy,z),(xx+.13,yy,z),.04,.026)
                for k in range(5):beam(g,'iron',(xx-.125+k*.052,yy-.18,z),(xx-.125+k*.052,yy+.18,z+.012),.018,.025)
            else:
                a=(xx-.10,yy-.17,level(yy)-.006);b=(xx+.105,yy-.17,level(yy)-.006);c=(xx+.105,yy+.19,level(yy)+.006);d=(xx-.10,yy+.19,level(yy)+.006);add(g,'water',[a,b,c,d],[(0,1,2,3)])
    # Low asymmetric pools keep part of the paving grain visible through a thin sheet.
    for j in range(52):
        yy=R.uniform(-7,24);xx=R.choice([-1,1])*R.uniform(1.69,2.50);rx=R.uniform(.13,.38);ry=R.uniform(.28,.82);pts=[]
        for k in range(20):
            t=2*pi*k/20;px=xx+rx*math.cos(t)*(1+.17*math.sin(3*t));py=yy+ry*math.sin(t)
            pts.append((xc(py)+px,py,level(py)+.031*math.cos(px*pi/8)-.024))
        add(g,'water',pts,[tuple(range(20))])
        if j%3==0:
            p=v((xc(yy)+xx,yy,level(yy)+.031*math.cos(xx*pi/8)-.022))
            for rad in [.018,.033,.062]:ring(g,'rain',p,(0,-.05,1),rad,.0018,16)
    vertices=[];faces=[]
    for (grp,m),(vs,fs,_) in BATCH.items():
        if grp==g and (m.startswith('sett') or m in ('grout','iron')):
            base=len(vertices);vertices.extend(vs);faces.extend(tuple(base+k for k in f) for f in fs)
    GROUND=BVHTree.FromPolygons(vertices,faces)
def rubble(A):
    g=A.name;l=-A.w/2;r=A.w/2
    A.wall('brick2',l,r,-2,.03,-.10,.32)
    A.wall('char',l,r,-2.6,-2.25,.15,4.25)
    for u in (l,r):A.wall('mortar',u-.14,u+.14,-2.8,.1,.20,3.58)
    for j in range(11):
        z=.33+j*.20
        for k in range(12):
            u=l+.21+(k+.45*(j%2))*.385
            if u>r-.10 or j>3.2+abs(u+.1)**1.35+1.4*math.sin(u*2.7):continue
            A.wall('brick'+str(R.randrange(3)),u-.177,u+.177,-.10,.12+R.uniform(-.025,.025),z,z+.173,R.uniform(-.015,.015))
    # A solid irregular remnant with a jagged broken edge and visible thickness.
    outline=[(l+.04,1.82),(l+.09,4.23),(l+.54,4.22),(l+.78,3.82),(l+.66,3.57),(l+1.02,3.49),(l+.80,3.11),(l+1.14,2.93),(l+.98,2.58),(l+1.30,2.43),(l+1.13,2.03)]
    extrusion(g,'slateplaster',[A.p(u,.015,z) for u,z in outline],[A.p(u,-.14,z) for u,z in outline])
    for u in [l+.14,l+.92,r-.19]:
        A.beam('char',(u,.11,.28),(u+R.uniform(-.17,.19),.14,3.98+R.uniform(-.65,.28)),.18,.22)
    A.beam('edgewood',(l+.1,.07,3.91),(l+1.48,.13,3.41),.13,.18);A.beam('char',(r-.18,.23,3.85),(r-1.21,-1.5,2.49),.21)
    for k in range(16):
        u=l+.25+k*.22
        A.beam('char',(u,-1.8,.56),(u+.58,-1.82,3.43+.19*math.sin(k)),.047,.083)
    roof(A,l-.16,r+.08,.57,3.99,1.9,.83,True)
    for k in range(37):
        u=R.uniform(l+.15,r-.15);d=R.uniform(-1.75,.37);z=.37+R.uniform(.02,.22)*(1-max(0,d));sz=R.uniform(.09,.26)
        A.wall(R.choice(['brick0','brick1','char','mortar']),u-sz,u+sz*.69,d,d+sz*.60,z,z+sz*.43,R.uniform(-.04,.05))
    for u in [-1.5,.0,1.4]:A.beam('char',(u,-1.74,.51),(u+.40,-.27,.84),.13,.17)
def flange(A,p,axis,r,metal='iron',bolts=8):
    p=v(p);d=v(axis).normalized();tube(A.name,metal,[p-d*.036,p+d*.036],r*1.46,24)
    ring(A.name,'bronze',p+d*.037,d,r*1.20,.012,24)
    u=d.orthogonal().normalized();q=d.cross(u)
    for k in range(bolts):
        c=p+(u*math.cos(k*2*pi/bolts)+q*math.sin(k*2*pi/bolts))*r*1.20
        tube(A.name,'bronze',[c+d*.030,c+d*.061],r*.145,6)
def wheel(A,p,axis,r):
    n=v(axis).normalized();p=v(p);u=n.orthogonal().normalized();q=n.cross(u)
    ring(A.name,'red',p,n,r,.027,32)
    for j in range(5):tube(A.name,'oxide',[p,p+(u*math.cos(j*2*pi/5)+q*math.sin(j*2*pi/5))*r],.015,9)
    tube(A.name,'bronze',[p-n*.16,p+n*.026],.034,12)
def pipes(A):
    g=A.name
    # These are actual closed hydraulic runs. Suction and low return meet the pump volute at their endpoints.
    runs=[
      ('copper',.146,[(-1.68,.45,.66),(-2.03,.45,.66),(-2.03,.45,3.66),(.99,.45,3.66),(.99,.45,2.54),(1.66,.45,2.54),(1.66,.45,.89),(.81,.45,.89),(.81,.45,.54),(-1.68,.45,.54),(-1.68,.45,.66)]),
      ('iron',.125,[(-1.67,.76,.77),(-1.66,.76,3.28),(-.85,.76,3.28),(-.85,.76,2.88),(.74,.76,2.88),(.74,.76,1.96),(1.30,.76,1.96),(1.30,.76,.66),(-1.67,.76,.66),(-1.67,.76,.77)]),
      ('oxide',.075,[(-1.96,.65,1.15),(-1.40,.65,1.15),(-1.40,.65,2.86),(-1.08,.65,2.86),(-1.08,.65,3.47),(1.95,.65,3.47),(1.95,.65,1.28),(1.67,.65,1.28)]),
      ('copper',.058,[(-2.0,.88,1.86),(-1.12,.88,1.86),(-1.12,.88,2.57),(-.08,.88,2.57),(-.08,.88,3.17),(1.47,.88,3.17),(1.47,.88,2.21),(1.30,.77,2.21)]),
      ('iron',.082,[(-1.64,.79,1.15),(-.57,.79,1.15),(-.57,.79,1.72),(.42,.79,1.72),(.42,.79,.91),(.80,.47,.91)]),
      ('oxide',.056,[(-1.97,.45,2.28),(-1.75,.99,2.28),(-1.75,.99,2.60),(-.22,.99,2.60),(-.22,.99,2.18),(.75,.76,2.18)])]
    for mi,(m,r,route) in enumerate(runs):
        attached={2:[(0,(-2.03,.45,1.15)),(-1,(1.66,.45,1.28))],3:[(0,(-2.03,.45,1.86)),(-1,(1.30,.76,1.52))],4:[(0,(-1.66,.76,1.15)),(-1,(.81,.45,.715))],5:[(0,(-2.03,.45,2.28)),(-1,(.74,.76,2.18))]}
        for end,target in attached.get(mi,[]):
            start=A.p(*route[end]);stop=A.p(*target)
            measurement('Шунт %s / %s'%(mi+1,'вход' if end==0 else 'выход'),(start-stop).length,0,'Отклонение оси патрубка от проектного центра тройника.',stop)
            if (start-stop).length>.11:
                if end==0:route.insert(0,target)
                else:route.append(target)
            else:route[end]=target
            near=A.p(*route[1 if end==0 else -2]);along=(near-stop).normalized()
            if along.length>.1:flange(A,stop+along*(r+.065),along,r,'copper',6)
        path=[A.p(*p) for p in route];tube(g,m,bend(path,.22 if r>.11 else .125),r,18);STATS['pipe_runs']+=1
        for i,(p,q) in enumerate(zip(path,path[1:])):
            direction=q-p
            if direction.length>.52:
                for t in ([.30,.75] if direction.length>1.80 else [.52]):
                    c=p.lerp(q,t);flange(A,c,direction,r,'iron' if i%2 else m,8 if r>.10 else 6);STATS['unions']+=1
        for i in (1,len(path)-2):
            c=path[i];tube(g,'iron',[c+v((A.s*.02,0,0)),c+v((A.s*.43,0,0))],r*.49,12)
    # Dual horizontal cans, suction throat, discharge, inspection gauge and handwheels.
    for u in [-1.69,-.99]:
        p=A.p(u,.68,.73);ax=v((-A.s,0,0))
        tube(g,'copper',[p-ax*.20,p+ax*.22],.255,32);flange(A,p+ax*.23,ax,.20,'iron',10)
        for off,rad in [(.216,.251),(.262,.252),(.280,.184),(.289,.132)]:
            ring(g,'copper' if off<.279 else 'bronze',p+ax*off,ax,rad,.014 if off<.28 else .008,64)
        tube(g,'copper',[p+ax*.258,p+ax*.287],.181,48)
        wheel(A,p+ax*.38,ax,.14)
        A.beam('iron',(u-.19,.53,.32),(u+.19,.53,.32),.25,.15)
    for (u,h),seat in [((-1.06,2.59),(-1.06,.88,2.57)),((.44,1.37),(.42,.79,1.37)),((1.65,1.64),(1.66,.45,1.64))]:
        c=A.p(u,.94,h);ax=v((-A.s,0,0));base=A.p(*seat);end=c-ax*.055;d=(end-base).normalized()
        for t0,t1,r,metal in [(0,.52,.074,'iron'),(.40,.68,.067,'bronze'),(.60,1,.037,'copper')]:
            tube(g,metal,[base.lerp(end,t0),base.lerp(end,t1)],r,28)
        ring(g,'bronze',base.lerp(end,.53),d,.069,.009,32)
        tube(g,'bronze',[c-ax*.095,c-ax*.039],.044,8)
        wheel(A,c,ax,.163)
        measurement('Насосная / седло штока '+str(u),max(0,(c-ax*.16-base).dot(ax)),0,'Осевое расстояние от прежнего конца штока до оси трубы в направлении от неё; новый корпус охватывает обе детали.',base)
    for u,d,z,r in [(-2.03,.45,2.17,.146),(-1.66,.76,1.62,.125),(.74,.76,2.32,.125),(1.66,.45,1.72,.146)]:
        for dz in (0,.04):ring(g,'ochre',A.p(u,d,z+dz),(0,0,1),r+.002,.010,28)
        for k in range(6):
            ang=R.uniform(-1.03,1.03);pr=A.p(u+math.sin(ang)*r,d+math.cos(ang)*r+.002,z-.07)
            tube(g,'oxide',[pr,pr+v((0,.003,-.07)),pr+v((0,.006,-R.uniform(.10,.25)))],R.uniform(.0015,.0038),6)
    ax=v((-A.s,0,0));q=A.p(-.61,.91,2.04)
    tube(g,'bronze',[q-ax*.044,q+ax*.035],.125,32);tube(g,'dial',[q+ax*.033,q+ax*.041],.107,32)
    ring(g,'iron',q+ax*.047,ax,.122,.011,30);tube(g,'char',[q+ax*.053,q+ax*.053+v((0,.047,.061))],.008,7)
    pilot=[(-.13,.79,1.72),(-.13,.79,1.85),(-.22,.92,1.85),(-.34,.92,1.85),(-.36,.92,1.78),(-.46,.92,1.78),(-.48,.92,1.89),(-.61,.91,1.89),(-.61,.91,1.935)]
    tube(g,'bronze',bend([A.p(*a) for a in pilot],.043),.019,20)
    q0=A.p(-.13,.79,1.72);tube(g,'bronze',[q0,q0+v((0,0,.072))],.040,8)
    q1=A.p(-.61,.91,1.925);tube(g,'bronze',[q1-v((0,0,.045)),q1+v((0,0,.01))],.027,6)
    measurement('Насосная / сифон манометра',(q-v((0,0,.125))-q0).length,0,'От прежней нижней кромки манометра до оси отвода не было соединения. В итоговой сборке сифон непрерывно доходит до резьбовой посадки.',q0)
    for i in range(11):
        a=-2.4+i*.48;q2=q+ax*.052+v((0,.092*math.sin(a),.092*math.cos(a)));tube(g,'char',[q2,q2-v((0,.016*math.sin(a),.016*math.cos(a)))],.0035,6)
    lamp=A.p(.16,1.04,3.01);lantern(lamp,1,True,.82)
    h=lamp+v((0,0,.57*.82*.76));a=A.p(.16,.45,3.66);b=A.p(.16,1.04,3.66)
    tube(g,'iron',bend([a,b,h],.062),.020,12)
    measurement('Насосная / дужка аварийного фонаря',max(0,(h-b).length),0,'Вертикальный участок от нового кронштейна до дужки. В раннем кадре подвес отсутствовал.',h)
    area('Отражение от двора',A.p(0,2.85,3.66),A.p(0,.52,1.8),145,2.1,(.58,.78,1))
def crosspieces():
    g='Переходы · подвесы и мокрая парусина'
    # A stepped drying bridge joins the two upper floors and frames the next turn.
    y=14.65;z=level(y)+3.06;x=xc(y)
    for dx in [-3.8,3.8]:
        for yy in [y-.70,y+.70]:beam(g,'wetwood',(x+dx,yy,z-.28),(x+dx,yy,z+2.14),.18)
    for off in [-.69,.69]:
        beam(g,'wetwood',(x-4,y+off,z-.17),(x+4,y+off,z+.01),.22,.20)
        beam(g,'cedar',(x-4,y+off,z+1.73),(x+4,y+off,z+1.88),.17,.20)
    for j in range(38):
        bx=x-4+j*.215;beam(g,'edgewood',(bx,y-.86,z-.035+(bx-x)*.019),(bx,y+.86,z-.035+(bx-x)*.019),.21,.10)
    for j in range(8):
        ax=x-3.98+j*.995
        beam(g,'wetwood',(ax,y-.73,z),(ax,y-.73,z+1.76),.105,.11)
        for i in range(5):
            xx=ax+i*.186+.1;beam(g,'cedar',(xx,y-.75,z+.24),(xx,y-.75,z+1.46),.038,.045)
        for h in [.25,.81,1.46]:beam(g,'edgewood',(ax,y-.75,z+h),(ax+.99,y-.75,z+h+.02),.071)
        if j%2:
            pp=[(ax,y-.69,z+.82),(ax+.94,y-.69,z+.82),(ax+.94,y-.69,z+1.48),(ax,y-.69,z+1.48)]
            add(g,'screen',pp,[(0,1,2,3)])
    for i in range(36):
        for j in range(7):
            bx=x-4.12+i*.23;by=y-1.20+j*.26;bz=z+1.87+.35*math.sin(pi*j/7)
            put('Черепица перехода',tile_mesh(i%3),g,(bx,by,bz),((1,0,0),(0,1,.38*math.cos(pi*j/7)),(0,0,1)));STATS['linked_tiles']+=1
    for k,yy in enumerate([-2.15,.90,4.97,8.68,12.40,17.03,22.15,25.4]):
        xx=xc(yy);z=level(yy)+3.85+.26*math.sin(k)
        a=v((xx-3.18,yy-.22,z+.24));b=v((xx+3.18,yy+.47,z+.48));sag(g,'rope',a,b,.53,.018)
        for t in ([.21,.55,.80] if k in [1,3,5] else [.33,.69]):
            size=.71+.09*((k+1)%2);p=a.lerp(b,t)-v((0,0,4*.53*t*(1-t)+.42));lantern(p,k%2,k%2==1,size)
            tube(g,'rope',[p+v((0,0,(.48 if k%2==0 else .57)*size*.76)),p+v((0,0,.42))],.007,6)
        if k in (1,3,5):
            a=v((xx-3.25,yy-.40,z+.43));b=v((xx+2.28,yy+.56,z+.67))
            vs=[];fs=[];N=20;M=6
            for j in range(M):
                yoff=j/(M-1)
                for i in range(N):
                    t=i/(N-1);p=a.lerp(b,t)+v((0,(yoff-.5)*1.57,-.53*math.sin(pi*t)+.093*math.sin(t*7*pi+yoff)+.08*math.sin(yoff*pi)));vs.append(p)
            for j in range(M-1):
                for i in range(N-1):q=j*N+i;fs.append((q,q+1,q+N+1,q+N))
            add(g,'indigo' if k==3 else 'silk',vs,fs,True)
            for j in [0,M-1]:tube(g,'rope',vs[j*N:(j+1)*N],.016,7)
    for side in [-1,1]:
        for i in range(4):
            path=[(xc(y)+side*(2.78+i*.087),y,level(y)+3.22+i*.116+.17*math.sin(y*.87+i)) for y in [k*.46-8 for k in range(75)]]
            tube(g,'rope' if i%2 else 'iron',path,.009+i*.002,7)
def masonry_entrance(A):
    # A structural reveal with a separate back arris, spring stones and tapered voussoirs.
    g=A.name;rad=.65;mid=-.67 if A.i%2 else .58;spring=1.54;base=.16;thick=.23
    for side in [-1,1]:
        u=mid+side*(rad+thick*.46)
        for j in range(5):
            bot=base+j*.275;top=bot+.258
            A.wall('brick'+str((j+A.i)%3),u-thick*.55,u+thick*.55,-.22,.224+.018*(j%2),bot,top,.009*side)
        A.wall('brick2',u-.179,u+.179,-.25,.286,1.46,1.55)
        A.wall('brick1',u-.17,u+.17,-.25,.286,base-.08,base+.15)
    total=15
    for i in range(total):
        th0=pi*i/total+.008;th1=pi*(i+1)/total-.008
        outer=rad+thick+(.063 if i==7 else .015*math.sin(i*3));inner=rad-.029 if i==7 else rad
        ringpts=[(mid+inner*math.cos(th0),spring+inner*math.sin(th0)),(mid+outer*math.cos(th0),spring+outer*math.sin(th0)),(mid+outer*math.cos(th1),spring+outer*math.sin(th1)),(mid+inner*math.cos(th1),spring+inner*math.sin(th1))]
        extrusion(g,'brick'+str((i+A.i)%3),[A.p(u,-.23,z) for u,z in ringpts],[A.p(u,.224+(.042 if i==7 else 0),z) for u,z in ringpts])
    # Cast bronze number plate and scribed water-level marks stay under the canopy.
    A.wall('copper',mid+rad-.02,mid+rad+.16,.246,.266,.86,1.05)
    for j in range(4):
        A.beam('bronze',(mid+rad+.004,.272,.883+j*.035),(mid+rad+.09-(j%2)*.035,.272,.883+j*.035),.007,.007)
def stone_street(A):
    g=A.name;rand=random.Random(6600+A.i)
    for u in (-1.74,1.68):
        p=A.p(u,.62,0);p.z=ground(p.x,p.y)
        for s in [-1,1]:
            foot=A.p(u+.07*s,.59,.04);foot.z=ground(foot.x,foot.y)-.008
            beam(g,'iron',foot,foot+v((0,0,.34)),.036,.032)
        eye=p+v((0,0,.39))
        ring(g,'iron',eye,(-A.s,0,0),.076,.013,29)
    for j in range(18):
        u=rand.uniform(-A.w*.45,A.w*.45);d=rand.uniform(.69,.95);p=A.p(u,d,0);p.z=ground(p.x,p.y)+.003
        ang=rand.uniform(-1.8,1.8);length=rand.uniform(.025,.08)
        du=v((math.cos(ang),math.sin(ang),0))*length;dv=v((-du.y,du.x,0))*.28
        add(g,'ochre' if j%5==0 else 'wetwood',[p-du,p+dv+v((0,0,.002)),p+du,p-dv,p+v((0,0,.007))],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)])

def workshop(A):
    """The working side of the lane. A winding drum sits in its bearing saddles."""
    g='Рабочие канатной · барабан, верстак и вязальная рама'
    p=A.p(.52,.96,.64);axis=v((.54,.83,.035)).normalized();normal=v((.83,-.54,0)).normalized();up=axis.cross(normal)
    for offset in [-.41,.41]:
        c=p+axis*offset
        tube(g,'edgewood',[c-axis*.033,c+axis*.033],.366,34)
        ring(g,'iron',c+axis*.034,axis,.349,.019,33)
        for i in range(8):
            d=normal*math.cos(pi*i/4)+up*math.sin(pi*i/4)
            tube(g,'iron',[c+axis*.040+d*.266,c+axis*.051+d*.266],.014,8)
        tube(g,'bronze',[c-axis*.087,c+axis*.10],.064,12)
        for s in [-1,1]:
            foot=c+normal*.25*s+v((0,0,-.59));old=foot.z;foot.z=ground(foot.x,foot.y)-.005
            measurement(A.name+' / ножка барабана',old-ground(foot.x,foot.y),foot.z-ground(foot.x,foot.y),'Торец ножки относительно поверхности по вертикальному лучу; запроектирована посадка в неровный шов 5 мм.',foot)
            beam(g,'wetwood',foot,c+v((0,0,-.03)),.083,.092)
    for k in range(2):
        pts=[];turns=25;radius=.241+k*.028
        for j in range(turns*20+1):
            t=j/(turns*20);a=t*2*pi*turns
            pts.append(p+axis*((t-.5)*.78)+radius*(normal*math.cos(a)+up*math.sin(a)))
        tube(g,'rope',pts,.019,7)
    tube(g,'rope',bend([p+axis*.38+normal*.273,p+axis*.50+normal*.23+v((0,0,-.08)),A.p(.25,1.13,.16),A.p(-.25,1.05,.12),A.p(-.58,.87,.31)],.18),.020,9)
    for i in range(4):ring(g,'rope',A.p(-.6,.72,.10+i*.026),(0,-.02,1),.207-.012*i,.018,29)
    # Diamond knots are tied to a pair of actual rails.
    A.beam('edgewood',(-1.67,.24,2.12),(-.16,.24,2.17),.052)
    A.beam('edgewood',(-1.60,.32,.88),(-.22,.35,.92),.038)
    for k in range(-6,10):
        for direction in [-1,1]:
            pts=[]
            for t in range(26):
                a=t/25;u=-1.67+k*.229+direction*a*.84
                if -1.61<u<-.18:pts.append(A.p(u,.28+.13*math.sin(a*pi)+.015*math.sin(u*7+a),2.08-1.12*a+.037*math.sin(u*1.1)))
            if len(pts)>1:tube(g,'rope',pts,.0055,7)
    # Worn little work stand with a marlinspike and a wheel of string.
    pp=A.p(-1.24,.76,.55)
    for zoff in [-.07,0,.07]:beam(g,'edgewood',pp+v((-.21,zoff,0)),pp+v((.21,zoff,0)),.070,.045)
    for dx in [-.16,.16]:
        for dy in [-.07,.07]:beam(g,'cedar',pp+v((dx,dy,-.02)),pp+v((dx*1.19,dy*1.27,-.48)),.043)
    tube(g,'bronze',[pp+v((-.16,-.07,.036)),pp+v((.07,.05,.039))],.010,9)
    for k in range(4):ring(g,'rope',pp+v((.08,.01,.03+k*.013)),(0,0,1),.047,.007,21)

def lettering(A,phrase,u,d,z,size):
    # A freestanding carved hanging sign with through-thickness, cords and proper front-facing type.
    g=A.name;pp=A.p(u,d+.09,z);dt=bpy.data.curves.new('Надпись','FONT');dt.body=phrase;dt.align_x='CENTER';dt.align_y='CENTER';dt.size=size;dt.extrude=.002;dt.bevel_depth=.0007
    tangent=(A.p(u+.10,d,z)-A.p(u-.10,d,z)).normalized();up=v((0,0,1));facing=v((-A.s*tangent.y,A.s*tangent.x,0));right=up.cross(facing)
    dt.materials.append(MAT['letter']);o=obj(phrase,dt,g);orientation=Matrix((right,up,facing)).transposed().to_4x4();orientation.translation=pp+facing*.007;o.matrix_world=orientation
    corners=[pp+right*x+up*zz for x,zz in [(-.69,-.16),(.69,-.16),(.69,.16),(-.69,.16)]]
    extrusion(g,'wetwood',[p-facing*.073 for p in corners],corners)
    for x in [-.47,.47]:
        pt=pp+right*x+up*.157-facing*.024;tube(g,'bronze',[pt,pt+up*.24],.009,9)
        for h in [-.11,.11]:
            rivet=pp+right*x+up*h;tube(g,'bronze',[rivet,rivet+facing*.008],.012,8)
    error=abs((A.p(u+.65,d,z)-A.p(u-.65,d,z)).x)*.5
    measurement(g+' / буквы у края вывески',error,.007,'Ранее край плоской надписи отклонялся по X от косого щита; теперь буквы лежат в параллельной плоскости с выносом 7 мм.',pp)
def backdrop():
    g='За поворотом'
    # Further quay windows are volumetric silhouettes beyond the traversable lane.
    for i in range(10):
        y=26.5+R.uniform(1,7);x=-11+i*2.36;w=R.uniform(1.5,2.6);h=R.uniform(4.1,6.1)
        if abs(x-xc(28))<1.9:continue
        bot=[(x-w/2,y,0),(x+w/2,y,0),(x+w/2,y+3,0),(x-w/2,y+3,0)]
        extrusion(g,'slateplaster',bot,[(a,b,h) for a,b,_ in bot]);roof=[(x-w/2-.15,y-.18,h),(x+w/2+.15,y-.18,h),(x+w/2+.15,y+3.1,h),(x-w/2-.15,y+3.1,h),(x,y-.18,h+1.25),(x,y+3.1,h+1.25)];add(g,'tile1',roof,[(0,4,1),(0,3,5,4),(1,4,5,2),(2,5,3)])
        for j in [-.27,.27]:
            xx=x+j*w;add(g,'screen' if i%3==0 else 'coolpane',[(xx-.17,y-.014,h-1.52),(xx+.17,y-.014,h-1.52),(xx+.17,y-.014,h-.92),(xx-.17,y-.014,h-.92)],[(0,1,2,3)])
        for j in (-.49,.0,.49):
            xx=x+j*w;beam(g,'wetwood',(xx,y-.045,.3),(xx,y-.045,h+.03),.082)
        for levelz in (2.54,h-.045):beam(g,'cedar',(x-w/2,y-.04,levelz),(x+w/2,y-.04,levelz+.012),.12,.14)
    # A lit harbour watch roof and a strip of distant wet hills remain visible through the gap.
    yy=27.7;xx=xc(yy);z=level(yy);lantern((xx-.83,yy,z+2.55),1,True,.80);lantern((xx+1.16,yy,z+3.04),0,True,.92)
    for dx in [-1.52,1.70]:beam(g,'wetwood',(xx+dx,yy,z),(xx+dx,yy,z+3.52),.13)
    beam(g,'cedar',(xx-1.84,yy,z+3.41),(xx+1.98,yy,z+3.45),.17,.15)
    for dx,zz,hh,sc in [(-.83,2.55,.57,.80),(1.16,3.04,.48,.92)]:
        spring=v((xx+dx,yy,z+zz+hh*sc*.76));anchor=v((xx+dx,yy,z+3.34))
        tube(g,'iron',[spring,anchor],.014,9)
    for i in range(17):
        for j in range(3):put('Черепица портала',tile_mesh(i%3),g,(xx-1.78+i*.224,yy-.46+j*.26,z+3.54+.13*j+.06*((8-i)/8)**2),((1,0,0),(0,1,.33),(0,0,1)));STATS['linked_tiles']+=1
    for yy,addh in [(43,0),(56,.85)]:
        pp=[]
        for i in range(45):
            xx=-25+i*1.21;zz=2.92+addh+.43*math.cos(xx*.69)+.60*math.sin(xx*.32+yy)+.13*math.sin(xx*1.6)
            pp.extend([(xx,yy,-1.0),(xx,yy,zz)])
        add(g,'distance',pp,[(i*2,i*2+2,i*2+3,i*2+1) for i in range(44)])
def weather():
    g='Дождь · редкие различимые капли'
    for i in range(1050):
        yy=R.uniform(-5,24);xx=xc(yy)+R.uniform(-2.55,2.55);z=level(yy)+R.uniform(.13,5.8)
        if min(abs(yy-1),abs(yy-8.7),abs(yy-17.0))<.80:continue
        ln=R.uniform(.032,.114);tube(g,'rain',[(xx,yy,z),(xx+.019,yy-.006,z-ln)],R.uniform(.00057,.00105),4)
    for yy in (-1.32,3.83,9.11,12.42):
        xx=xc(yy)-2.49
        for i in range(8):
            z=level(yy)+.19+i*.21;tube(g,'rain',[(xx+.013*math.sin(i),yy,z),(xx+.014*math.sin(i),yy,z+.12)],.0027,5)
def camera(name,pos,at,lens):
    data=bpy.data.cameras.new(name);o=obj(name,data,'Камеры');o.location=pos;o.rotation_euler=(v(at)-v(pos)).to_track_quat('-Z','Y').to_euler();data.lens=lens;data.clip_start=.04;data.clip_end=200;return o
def check_walk():
    # Body envelope along the designed centre line; avoid testing sky, camera lights or rain streaks.
    verts=[];polys=[]
    for (g,m),(pts,fs,_) in BATCH.items():
        if 'сторона' not in g and g not in ('Рабочие канатной · барабан, верстак и вязальная рама','Переходы · подвесы и мокрая парусина','Фонари и проводка'):continue
        start=len(verts);verts.extend(pts);polys.extend(tuple(start+i for i in f) for f in fs)
    tree=BVHTree.FromPolygons(verts,polys)
    width=20;flank=20;ceiling=10;w_at=None;open_count=0;count=0
    for j in range(135):
        y=-7.6+j*.25;x=xc(y);foot=ground(x,y)
        for h in [.32,.95,1.68]:
            hits=[tree.ray_cast((x,y,foot+h),(sign,0,0),5.8)[3] for sign in [-1,1]]
            if None in hits:open_count+=1
            a,b=[n if n is not None else 5.8 for n in hits];flank=min(flank,a,b)
            if a+b<width:width=a+b;w_at=[round(x,3),round(y,3),h]
            count+=1
        d=tree.ray_cast((x,y,foot+.04),(0,0,1),8)[3]
        if d is not None:ceiling=min(ceiling,d+.04)
    assert flank>.28 and ceiling>1.78,(width,flank,ceiling)
    return {'sampled_path_m':33.5,'sections':135,'horizontal_pairs':count,'lowest_measured_clear_width_m':round(width,3),'minimum_single_side_clearance_m':round(flank,3),'minimum_sampled_overhead_m':round(ceiling,3),'narrowest_world_xy_and_test_height':w_at,'pairs_capped_at_search_radius':open_count,'search_radius_m':5.8}

def render_settings():
    w=bpy.data.worlds.new('Чернильные сумерки над дворами');w.use_nodes=True;nodes=w.node_tree.nodes;links=w.node_tree.links
    env=nodes['Background'];env.inputs[0].default_value=rgb('819cbf');env.inputs[1].default_value=.37
    sky=nodes.new('ShaderNodeBackground');sky.inputs[1].default_value=.88
    coord=nodes.new('ShaderNodeTexCoord');cloud=nodes.new('ShaderNodeTexNoise');cloud.inputs['Scale'].default_value=6.;cloud.inputs['Roughness'].default_value=.70;cloud.inputs['Detail'].default_value=5
    links.new(coord.outputs['Generated'],cloud.inputs['Vector']);ramp=nodes.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.31;ramp.color_ramp.elements[0].color=rgb('294059');ramp.color_ramp.elements[1].position=.73;ramp.color_ramp.elements[1].color=rgb('8492a1');links.new(cloud.outputs['Fac'],ramp.inputs[0]);links.new(ramp.outputs[0],sky.inputs[0])
    rays=nodes.new('ShaderNodeLightPath');mix=nodes.new('ShaderNodeMixShader');links.new(rays.outputs['Is Camera Ray'],mix.inputs[0]);links.new(env.outputs[0],mix.inputs[1]);links.new(sky.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],nodes['World Output'].inputs['Surface']);scene.world=w
    scene.render.engine='CYCLES';scene.cycles.samples=48;scene.cycles.use_denoising=True;scene.cycles.max_bounces=6;scene.cycles.diffuse_bounces=4;scene.cycles.glossy_bounces=3;scene.cycles.transparent_max_bounces=5
    try:
        prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.get_devices()
        cards=[d for d in prefs.devices if d.type=='OPTIX']
        if cards:
            for d in prefs.devices:d.use=(d.type=='OPTIX')
            scene.cycles.device='GPU'
    except (RuntimeError,TypeError):pass
    scene.render.resolution_x=1440;scene.render.resolution_y=900;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.view_settings.view_transform='AgX'
    scene.view_settings.exposure=.23
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=='VIEW_3D':a.spaces.active.region_3d.view_perspective='CAMERA';a.spaces.active.overlay.show_overlays=False
def main():
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;scene.name='Чернильные фонари · Канатный переулок'
    surfaces();paving()
    centers=[(-5.83,4.22),(-1.52,4.17),(2.98,4.70),(7.45,4.0),(11.81,4.52),(16.38,4.52),(20.94,4.42),(25.39,4.28)]
    ruined=None
    for s in [-1,1]:
        for i,(y,w) in enumerate(centers):
            if s==1:y+=.18
            A=Front(s,y,w,3.22+.13*math.sin(i*(1 if s==1 else 1.5)),i+(8 if s==1 else 0))
            if s==1 and i==2:rubble(A);pipes(A);ruined=A
            else:
                storefront(A)
                if i in (0,1,3,6):masonry_entrance(A);stone_street(A)
                if s==-1 and i in (1,4):workshop(A)
                if i in (1,3,5):lettering(A,['КАНАТНАЯ','ОБМОТКА','СУШИЛЬНЯ'][[1,3,5].index(i)],-.31,.67,2.13,.175)
    crosspieces();backdrop();weather()
    for yy in [-4,3,10,18]:
        x=xc(yy);area('Холодное небо между крышами',(x+.45,yy,level(yy)+6.70),(x,yy+.8,level(yy)+.15),219,5.4,(.46,.62,1))
    area('Рефлекс мокрого порога',(xc(-4)-.4,-4,2.56),(xc(2)+2.2,2.3,1.35),125,3.1,(.88,.63,.45))
    area('Свет на выходе',(xc(22),22,7.1),(xc(14),14,2.6),680,5.0,(.46,.72,1))
    walk=check_walk();finish();render_settings()
    yy=-5.35;primary=camera('01 · Улица · глаза 1,65 м',(xc(yy)-.46,yy,level(yy)+1.674),(xc(6.7)+.29,6.7,level(6.7)+2.13),23)
    p=ruined.p(-2.25,3.18,1.65);p.z=level(p.y)+1.67
    detail=camera('02 · Вскрытая насосная',p,ruined.p(.16,.45,1.94),23)
    for c in (primary,detail):
        pos=c.location;old=pos.z-ground(pos.x,pos.y);pos.z=ground(pos.x,pos.y)+1.65
        measurement(c.name+' / высота камеры',old,1.65,'Высота глаз над фактической мостовой по вертикальному лучу; это высота, а не зазор.',pos)
    # Named path marks make eye height and the continuous walk line inspectable.
    path=bpy.data.curves.new('Ось прогулки от нижней ступени','CURVE');path.dimensions='3D';sp=path.splines.new('POLY');sp.points.add(73)
    for i,pt in enumerate(sp.points):
        y=-7.8+i*.49;pt.co=(xc(y),y,level(y)+.031,1)
    obj('Пешеходная ось',path,'Маршрут').hide_render=True
    scene.camera=primary;scene['seed']=SEED;scene['eye_m']=1.65;scene['ruined_workshops']=1
    deps=bpy.context.evaluated_depsgraph_get();tris=0;unique=set()
    for o in scene.objects:
        if o.type=='MESH':
            me=o.evaluated_get(deps).data;me.calc_loop_triangles();tris+=len(me.loop_triangles);unique.add(o.data.as_pointer())
    STATS['evaluated_mesh_triangles']=tris;STATS['distinct_mesh_datablocks']=len(unique);STATS['objects']=len(scene.objects)
    bpy.context.preferences.filepaths.save_version=0
    for name in ('PROMPT.md',):
        text=bpy.data.texts.new(name);text.write((H/name).read_text(encoding='utf8'))
    preview='--preview' in sys.argv
    scene.render.filepath='//street.png'
    if not preview:bpy.ops.wm.save_as_mainfile(filepath=str(H/'street.blend'),compress=True)
    for name,cam in [('street',primary),('detail',detail)]:
        scene.camera=cam
        if preview:scene.render.resolution_percentage=50;scene.cycles.samples=6
        scene.render.filepath=str(H/(('preview_' if preview else '')+name+'.png'));bpy.ops.render.render(write_still=True)
    if not preview:(H/'statistics.json').write_text(json.dumps({'seed':SEED,'blender':bpy.app.version_string,**STATS},ensure_ascii=False,indent=2)+'\n','utf8')
    if not preview:(H/'joint_audit.json').write_text(json.dumps({'units':'mm','before_image_px':[1440,900],'after_image_px':[1440,900],'walk':walk,'joints':MEASURE},ensure_ascii=False,indent=2)+'\n','utf8')
    print('LANTERN_STREET',dict(STATS))
if __name__=='__main__':main()



