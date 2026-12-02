"""White Salt. A deterministic, self contained, metre-scale Blender street."""
import bpy, math, random, json, sys, os
from pathlib import Path
from collections import defaultdict
from mathutils import Vector
from math import sin, cos, pi, sqrt
D=Path(__file__).resolve().parent
R=random.Random(112903)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.name='Белая соль · старый соляной спуск'
bucket=defaultdict(lambda:[[],[],[]])
zone='Основание'
M={}
def maps(tree, texcoord, path, colourspace):
    image=bpy.data.images.load(str(path),check_existing=True);image.colorspace_settings.name=colourspace
    if not image.packed_file:image.pack()
    it=tree.nodes.new('ShaderNodeTexImage');it.image=image;it.projection='BOX';it.projection_blend=.22
    tree.links.new(texcoord,it.inputs[0]);return it.outputs[0]

def material(name, color, light, rough=.8,metal=0, scale=1.8, normal=None):
    m=bpy.data.materials.new(name);M[name]=m;m.diffuse_color=(*color,1);m.use_nodes=True
    n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF')
    p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    tex=n.new('ShaderNodeTexCoord');noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=scale;noise.inputs['Detail'].default_value=5;noise.inputs['Roughness'].default_value=.72;l.new(tex.outputs['Object'],noise.inputs[0])
    ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.20;ramp.color_ramp.elements[0].color=(*color,1);ramp.color_ramp.elements[1].position=.78;ramp.color_ramp.elements[1].color=(*light,1)
    l.new(noise.outputs[0],ramp.inputs[0]);l.new(ramp.outputs[0],p.inputs['Base Color'])
    bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.24;bump.inputs['Distance'].default_value=.028
    if normal:
        t=m.node_tree;local=tex.outputs['Object']
        base=maps(t,local,D/'textures'/f'{normal}_basecolor.png','sRGB')
        inv=n.new('ShaderNodeRGBToBW');l.new(base,inv.inputs[0])
        grain=n.new('ShaderNodeMapRange');grain.inputs['From Min'].default_value=.035;grain.inputs['From Max'].default_value=.63
        grain.inputs['To Min'].default_value=.51;grain.inputs['To Max'].default_value=1.24;l.new(inv.outputs[0],grain.inputs[0])
        colour=n.new('ShaderNodeMixRGB');colour.blend_type='MULTIPLY';colour.inputs[0].default_value=.87;l.new(ramp.outputs[0],colour.inputs[1]);l.new(grain.outputs[0],colour.inputs[2]);l.new(colour.outputs[0],p.inputs['Base Color'])
        orm=maps(t,local,D/'textures'/f'{normal}_orm.png','Non-Color');channels=n.new('ShaderNodeSeparateColor');l.new(orm,channels.inputs[0])
        wear=n.new('ShaderNodeMapRange');wear.inputs['To Min'].default_value=max(.22,rough-.15);wear.inputs['To Max'].default_value=min(.96,rough+.19);l.new(channels.outputs[1],wear.inputs[0]);l.new(wear.outputs[0],p.inputs['Roughness'])
        if metal:
            oxide=n.new('ShaderNodeMapRange');oxide.inputs['From Min'].default_value=.26;oxide.inputs['From Max'].default_value=.72;oxide.inputs['To Min'].default_value=.13;oxide.inputs['To Max'].default_value=.82
            l.new(noise.outputs[0],oxide.inputs[0]);l.new(oxide.outputs[0],p.inputs['Metallic'])
        # Measured normal slopes in three object-space projections; transform into world-space normal.
        normal_image=bpy.data.images.load(str(D/'textures'/f'{normal}.png'),check_existing=True);normal_image.colorspace_settings.name='Non-Color'
        if not normal_image.packed_file:normal_image.pack()
        geom_node=n.new('ShaderNodeNewGeometry')
        def vector(op,a,b=None):
            node=n.new('ShaderNodeVectorMath');node.operation=op;l.new(a,node.inputs[0])
            if b is not None:
                if hasattr(b,'node'):l.new(b,node.inputs[1])
                else:node.inputs[1].default_value=b
            return node.outputs[0]
        def split(out):
            sep=n.new('ShaderNodeSeparateXYZ');l.new(out,sep.inputs[0]);return list(sep.outputs)
        def join(values):
            j=n.new('ShaderNodeCombineXYZ')
            for k,v in enumerate(values):
                if hasattr(v,'node'):l.new(v,j.inputs[k])
                else:j.inputs[k].default_value=v
            return j.outputs[0]
        pos=split(local);axes=split(vector('ABSOLUTE',geom_node.outputs['Normal']))
        slopes=[]
        for axis,(i,j) in enumerate(((1,2),(0,2),(0,1))):
            it=n.new('ShaderNodeTexImage');it.image=normal_image;l.new(join((pos[i],pos[j],0)),it.inputs[0])
            normalxy=split(vector('SUBTRACT',it.outputs[0],(.5,.5,1)))
            tangent=[0,0,0];tangent[i]=normalxy[0];tangent[j]=normalxy[1]
            slope=n.new('ShaderNodeVectorMath');slope.operation='SCALE';l.new(join(tangent),slope.inputs[0]);l.new(axes[axis],slope.inputs['Scale']);slopes.append(slope.outputs[0])
        summed=vector('ADD',vector('ADD',slopes[0],slopes[1]),slopes[2])
        scaled=vector('MULTIPLY',summed,(.56,.56,.56))
        l.new(vector('NORMALIZE',vector('ADD',geom_node.outputs['Normal'],scaled)),bump.inputs['Normal'])
        micro=n.new('ShaderNodeTexNoise');micro.inputs['Scale'].default_value=78;micro.inputs['Detail'].default_value=2;l.new(local,micro.inputs[0]);l.new(micro.outputs[0],bump.inputs['Height'])
        bump.inputs['Strength'].default_value=.19;bump.inputs['Distance'].default_value=.0009
    else:l.new(noise.outputs[0],bump.inputs['Height'])
    l.new(bump.outputs[0],p.inputs['Normal'])
    return name
wall=material('01 · Известковое молоко',(.57,.47,.31),(.98,.86,.62),normal='PLASTER_WARM')
rose=material('02 · Охра и розовая известь',(.49,.23,.145),(.92,.58,.36),normal='PLASTER_WARM')
seafoam=material('03 · Смытая морская краска',(.24,.43,.37),(.68,.78,.59),normal='PLASTER_WARM')
stone=material('04 · Тёсаный известняк',(.38,.30,.19),(.82,.72,.53),normal='STONE_LIMESTONE')
trim=material('05 · Солнечный мел',(.65,.52,.37),(.99,.90,.71),normal='STONE_LIMESTONE')
tile=[material('Черепица '+str(i),a,b,normal='TERRACOTTA') for i,(a,b) in enumerate([((.31,.074,.035),(.68,.24,.085)),((.27,.119,.073),(.53,.30,.175)),((.26,.065,.04),(.61,.20,.095)),((.53,.18,.08),(.83,.42,.22))])]
wood=material('Каштан · старое дерево',(.066,.037,.021),(.23,.13,.06),normal='WOOD_DARK')
teal=material('Ставни · купорос',(.037,.115,.107),(.13,.34,.27),normal='WOOD_DARK')
blue=material('Ставни · индиго',(.044,.086,.119),(.16,.29,.35))
iron=material('Кованое железо',(.035,.048,.048),(.115,.127,.108),.48,.60)
copper=material('Медь · живая патина',(.046,.115,.075),(.34,.149,.068),.52,.78,3.4,'COPPER')
brass=material('Фланец · полированная губа',(.115,.065,.035),(.41,.26,.115),.48,.65)
black=material('Сумрак за стеклом',(.013,.035,.036),(.046,.098,.088),.29,.16)
linen=material('Полотнище · небелёный лён',(.56,.52,.37),(.99,.93,.72))
indigo=material('Полотнище · глиняный киноварный',(.34,.059,.036),(.69,.18,.086))
leaf=material('Олива · листья',(.042,.12,.066),(.20,.36,.15))
bloom=material('Бугенвиллея · прицветники',(.29,.037,.058),(.57,.13,.22))
roadmat=[material('Известняк дорожный '+str(i),(.40+i*.034,.35+i*.029,.26+i*.023),(.7+i*.027,.62+i*.026,.48+i*.023),normal='COBBLE') for i in range(4)]
mortar=material('Шов извести',(.31,.29,.22),(.52,.47,.35))
wet=material('Осадок · малахитовая кромка',(.07,.18,.13),(.19,.32,.22),.28,.16)
water=material('Бухта · бирюза',(.038,.255,.25),(.22,.57,.53),.26,.19,.45)
mist=material('Дальний берег',(.22,.37,.38),(.44,.57,.55))
# Weathered lime recedes to dark capillary masonry at ground level. All masks have real metre scale.
def weather_surface(mat,kind):
    t=M[mat].node_tree;n=t.nodes;l=t.links
    def scalar(operation, left, right=0):
        node=n.new('ShaderNodeMath');node.operation=operation
        for index,value in enumerate((left,right)):
            if hasattr(value,'node'):l.new(value,node.inputs[index])
            else:node.inputs[index].default_value=value
        return node.outputs[0]
    def remap(inp,lo,hi,outlo,outhi):
        node=n.new('ShaderNodeMapRange');node.clamp=True
        for k,val in [('From Min',lo),('From Max',hi),('To Min',outlo),('To Max',outhi)]:node.inputs[k].default_value=val
        l.new(inp,node.inputs[0]);return node.outputs[0]
    p=n.get('Principled BSDF');old=p.inputs['Base Color'].links[0].from_socket
    xyz=n.new('ShaderNodeNewGeometry').outputs['Position'];sep=n.new('ShaderNodeSeparateXYZ');l.new(xyz,sep.inputs[0]);x,y,z=sep.outputs
    def fract(freq,detail=4):
        nd=n.new('ShaderNodeTexNoise');nd.inputs['Scale'].default_value=freq;nd.inputs['Detail'].default_value=detail;nd.inputs['Roughness'].default_value=.77;l.new(xyz,nd.inputs[0]);return nd.outputs[0]
    macro=fract(.72);pits=fract(12.7);fine=fract(51,3)
    rel=scalar('SUBTRACT',scalar('ADD',z,scalar('MULTIPLY',y,.145)),2.85)
    wetlow=remap(scalar('SUBTRACT',rel,scalar('MULTIPLY',macro,.94)),-.10,1.05,1,0)
    stipple=remap(scalar('ADD',scalar('MULTIPLY',macro,.58),scalar('MULTIPLY',pits,.42)),.40,.61,0,1)
    if kind=='street':
        film=remap(scalar('ADD',scalar('MULTIPLY',macro,.75),scalar('MULTIPLY',pits,.25)),.46,.61,0,1)
        factor=scalar('MULTIPLY',film,.88)
        rough=remap(film,0,1,.78,.16);l.new(rough,p.inputs['Roughness'])
        l.new(scalar('MULTIPLY',film,.61),p.inputs['Coat Weight']);p.inputs['Coat Roughness'].default_value=.09
        shade=(.15,.17,.14,1)
    else:
        factor=scalar('MULTIPLY',scalar('ADD',scalar('MULTIPLY',wetlow,.84),.19),stipple)
        shade=(.12,.16,.12,1)
    grunge=n.new('ShaderNodeMixRGB');grunge.blend_type='MULTIPLY';l.new(factor,grunge.inputs[0]);l.new(old,grunge.inputs[1]);grunge.inputs[2].default_value=shade
    pinhole=remap(fine,.65,.73,0,.39)
    grit=n.new('ShaderNodeMixRGB');grit.blend_type='MULTIPLY';l.new(pinhole,grit.inputs[0]);l.new(grunge.outputs[0],grit.inputs[1]);grit.inputs[2].default_value=(.23,.20,.15,1);l.new(grit.outputs[0],p.inputs['Base Color'])
for ma in (stone,wall,trim,rose,seafoam):weather_surface(ma,'wall')
for ma in (*roadmat,mortar):weather_surface(ma,'street')


def geom(mat,vertices,faces,smooth=False):
    vv,ff,ss=bucket[zone,mat];k=len(vv);vv.extend(tuple(v) for v in vertices);ff.extend(tuple(k+i for i in f) for f in faces);ss.extend([smooth]*len(faces))
def prism(mat,poly,offset):
    off=Vector(offset);v=[Vector(p) for p in poly];n=len(v)
    normal=sum(((v[i]-v[0]).cross(v[(i+1)%n]-v[0]) for i in range(1,n-1)),Vector())
    if normal.dot(off)<0:v.reverse()
    geom(mat,v+[p+off for p in v],[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
def box(mat,c,sz):
    x,y,z=c;a,b,h=[n/2 for n in sz];prism(mat,[(x-a,y-b,z-h),(x+a,y-b,z-h),(x+a,y+b,z-h),(x-a,y+b,z-h)],(0,0,2*h))
def sweep(mat,pts,r,n=10):
    if mat in (copper,brass,wet,iron) and r>=.047 and n>7:n=max(n,48)
    p=[Vector(v) for v in pts];rings=[];old=None
    for i,v in enumerate(p):
        direction=(p[min(i+1,len(p)-1)]-p[max(i-1,0)]).normalized()
        if old is None:old=direction.cross(Vector((0,0,1)) if abs(direction.z)<.9 else Vector((0,1,0))).normalized()
        a=(old-direction*old.dot(direction)).normalized();b=direction.cross(a);old=a
        rings.extend(v+r*(cos(2*pi*j/n)*a+sin(2*pi*j/n)*b) for j in range(n))
    faces=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(len(p)-1) for j in range(n)]
    geom(mat,rings,faces+[tuple(reversed(range(n))),tuple(range(n*(len(p)-1),n*len(p)))],True)
def beam(mat,a,b,r,n=10):sweep(mat,[a,b],r,n)
def lathe(mat,c,profile,n=16):
    x,y,z=c;v=[(x+r*cos(2*pi*j/n),y+r*sin(2*pi*j/n),z+h) for r,h in profile for j in range(n)]
    geom(mat,v,[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(len(profile)-1) for j in range(n)],True)
def pot(c,sz):
    x,y,z=c;lathe(tile[1],c,[(r*sz,h*sz) for r,h in [(.15,0),(.22,.05),(.31,.28),(.33,.43),(.25,.58),(.23,.62),(.28,.64),(.28,.69),(.20,.69),(.19,.65)]],24)
def center(y):return 1.40*sin((y-5)*.16)+.046*y
def height(y):return 2.85-.145*y
def local(side,yy,edge=None):
    edge=center(yy)+side*3.8 if edge is None else edge; z=height(yy)
    slope=.20*cos((yy-5)*.16)+.046
    def point(u,d,h):return Vector((edge+slope*u+side*d,yy+u,z+h))
    return point
def slab(f,mat,u,d,z,w,t,h):
    p=[f(u-w/2,d,z),f(u+w/2,d,z),f(u+w/2,d+t,z),f(u-w/2,d+t,z)]
    prism(mat,p,(0,0,h))
def opening(f,mat,u,z,r,spring,top,span,depth,shutter):
    # Full thickness spandrel follows the arch. Recess has physical jambs, soffit, sill and back wall.
    arc=lambda a,rad,d:f(u+rad*cos(a),d,z+spring+rad*sin(a))
    for sign in (-1,1):
        a=u+sign*(r+span/2)
        if not (r>1.3 and sign==-1):slab(f,mat,a,0,z,span,.43,top)
    for j in range(22):
        a,b=j*pi/22,(j+1)*pi/22;p=[arc(a,r,0),arc(b,r,0),f(u+r*cos(b),0,z+top),f(u+r*cos(a),0,z+top)]
        prism(mat,p,f(0,.43,0)-f(0,0,0))
    slab(f,black,u,depth,z,2*(r+span)+.02,.15,top)
    for sg in (-1,1):slab(f,mat,u+sg*(r+.08),.40,z,.16,depth-.39,spring)
    slab(f,stone,u,-.04,z-.06,2*r+.12,depth+.08,.06)
    for j in range(13):
        a,b=(j+.025)*pi/13,(j+.98)*pi/13;outer=r+.115+(.052 if j==6 else 0)
        p=[arc(a,r-.002,-.075),arc(b,r-.002,-.075),arc(b,outer,-.075),arc(a,outer,-.075)]
        prism(trim if j%4 else stone,p,f(0,.105,0)-f(0,0,0))
    for s in (-1,1):
        for j in range(4):slab(f,trim if j%3 else stone,u+s*(r+.058),-.07,z+j*spring/4,.118,.11,spring/4-.012)
    if shutter:
        for s in (-1,1):
            uu=u+s*(r+.36)
            slab(f,shutter,uu,-.10,z+.05,.53,.062,spring-.01)
            for j in range(9):slab(f,shutter,uu,-.16,z+.13+j*(spring-.15)/9,.46,.10,.046)
        for j in (-1,0,1):beam(wood,f(u+j*r*.55,.39,z+.02),f(u+j*r*.55,.39,z+spring+sqrt(max(0,r*r-(j*r*.55)**2))),.025,8)
        beam(wood,f(u-r,.39,z+spring*.76),f(u+r,.39,z+spring*.76),.03,8)
        slab(f,trim,u,-.29,z-.10,r*2+.4,.64,.12)
    else:
        for j in range(11):
            uu=(j-5)*2*r/11
            slab(f,wood,u+uu,depth-.12,z,2*r/11-.014,.07,spring+sqrt(max(0,r*r-uu*uu))-.05)
        for j in (0.3, .88):slab(f,iron,u,depth-.17,z+spring*j,r*1.82,.05,.055)
def festoon(mat,pts,rad):sweep(mat,pts,rad,12)
def greenery(pos,spread=1,flowers=True):
    p=Vector(pos)
    for i in range(int(125*spread)):
        a=R.uniform(0,2*pi);rr=R.random()**.5;v=p+Vector((cos(a)*rr*.58,sin(a)*rr*.88,(1-rr)*.62+R.uniform(-.35,.30)))*spread
        l=R.uniform(.05,.135)*spread;d=Vector((cos(a)*l,sin(a)*l,R.uniform(-.04,.07)));w=Vector((-sin(a)*l*.40,cos(a)*l*.40,.02))
        geom(bloom if flowers and R.random()<.34 else leaf,[v-d,v+w,v+d,v-w,v+Vector((0,0,.018))],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],True)
def pipe(f,u0,u1,d,h,rad):
    beam(copper,f(u0,d,h),f(u1,d,h),rad,20)
    for uu in [u0+.25,(u0+u1)/2,u1-.22]:
        beam(brass,f(uu-.035,d,h),f(uu+.035,d,h),rad*1.36,20)
        for j in range(6):
            a=j*pi/3;k=rad*1.18;beam(iron,f(uu-.05,d+cos(a)*k,h+sin(a)*k),f(uu+.05,d+cos(a)*k,h+sin(a)*k),rad*.13,6)
        beam(iron,f(uu,0,h),f(uu,d,h),rad*.24,8)
def balcon(f,u,h,r=1.3):
    slab(f,trim,u,-.85,h,r*2,.96,.14)
    for s in (-1,1):
        for k in (0,.12):festoon(stone,[f(u+s*(r-.19)+k,-.04-.74*j/10,h-.61+.59*(j/10)**1.6) for j in range(11)],.069)
    for j in range(13):
        uu=u-r+j*r/6;festoon(iron,[f(uu,-.80-.09*sin(pi*k/8),h+.15+.7*k/8) for k in range(9)],.019)
    for zz in (.17,.82,.88):beam(iron,f(u-r,-.82,h+zz),f(u+r,-.82,h+zz),.027)
    for s in (-1,1):beam(iron,f(u+s*r,-.82,h+.87),f(u+s*r,-.02,h+.87),.026)
def roof(f,w,depth,z):
    # Barrel tiles follow two real pitches with overlapping curved ends.
    for near,far in ((-.45,depth*.49),(depth+.42,depth*.49)):
        run=abs(far-near);rise=run*.38
        prism(tile[2],[f(-w/2-.32,near,z),f(w/2+.32,near,z),f(w/2+.32,far,z+rise),f(-w/2-.32,far,z+rise)],(0,0,-.12))
        n=int((w+.64)/.26);cols=8
        for i in range(n):
            u=-w/2-.29+(w+.60)*i/n
            for k in range(cols):
                pts=[];start=k/cols;end=min(1,(k+1.12)/cols)
                for v in (start,end):
                    for a in range(13):
                        t=pi*a/12;pts.append(f(u+.128*cos(t),near+(far-near)*v,z+rise*v-.001+.074*sin(t)))
                geom(tile[R.randrange(4)],pts,[(j,j+1,j+14,j+13) for j in range(12)],True)
def building(side,yy,w,depth,stories,mat):
    global zone
    zone='Дом '+str(side)+' · '+str(yy);f=local(side,yy);rh=2.74;bas=-.54;top=bas+stories*rh
    for k in (-1,1):
        slab(f,mat,k*(w/2-.12),.1,bas,.24,depth,stories*rh)
    slab(f,mat,0,depth-.24,bas,w,.24,stories*rh)
    cols=2 if w<7 else 3
    for floor in range(stories):
        z=bas+rh*floor;bay=w/cols
        for i in range(cols):
            u=-w/2+(i+.50)*bay;r=(.68 if floor else .79);sp=(1.23 if floor else 1.65)
            opening(f,mat,u,z+(.58 if floor else 0),r,sp,rh-(.58 if floor else 0),bay/2-r,.73,(teal if (i+floor)%3 else blue) if floor else None)
            if floor:slab(f,mat,u,0,z,bay,.43,.58)
            if floor and (i+floor+int(yy))%4==0:
                balcon(f,u,z+.46,.99)
                slab(f,tile[1],u+.45,-.67,z+.60,.68,.29,.23)
                slab(f,wood,u+.45,-.66,z+.826,.63,.265,.012)
                for v in (-.16,0,.16):beam(wood,f(u+.45+v,-.54,z+.82),f(u+.51+v,-.57,z+1.00),.012)
                greenery(f(u+.49,-.56,z+.99),.53,True)
        if floor:
            slab(f,stone,0,-.14,z-.07,w+.14,.34,.11)
            slab(f,trim,0,-.11,z+.05,w+.12,.27,.053)
    for step in range(3):slab(f,trim,0,-.08-step*.08,top-.17+step*.075,w+.04+step*.1,.32+step*.08,.085)
    # Side gables close the full wedge to the pitched deck. Eaves bear on the cornice.
    zroof=top+.055
    for sign in (-1,1):
        u=sign*(w/2-.07);prism(mat,[f(u,-.11,top-.03),f(u,depth*.49,zroof+(depth*.49+.45)*.38-.085),f(u,depth+.10,top-.03)],f(u+sign*.12,0,0)-f(u,0,0))
    roof(f,w,depth,zroof)
    # Mounted drain dips to the main, joined quarter bends rather than floating rods.
    uu=w/2-.31
    festoon(copper,[f(uu,-.24,top-.19),f(uu,-.24,.62),f(uu-.03,-.24,.49),f(uu-.12,-.24,.40),f(uu-.27,-.24,.37),f(uu-.49,-.24,.37)],.083)
    for h in (.9,2.7,4.7):
        if h<top-.2:beam(brass,f(uu,-.24,h-.035),f(uu,-.24,h+.035),.103,16)
    pipe(f,-w/2,w/2,-.24,.37,.12)
    previous_pot=None
    for j in range(2):
        u=R.uniform(-w*.4,w*.4)
        if previous_pot is not None and abs(u-previous_pot)<.84:u=previous_pot+(.84 if previous_pot<0 else -.84)
        previous_pot=u;p=f(u,-.50,.08);sz=R.uniform(.6,1)
        hit=ground_tree.ray_cast((p.x,p.y,20),(0,0,-1))[0]
        if hit is None:raise RuntimeError('Pot support outside street')
        # Seat the small circular foot on a level limestone pad whose underside enters the slope.
        lip=.17*sz+.04
        rim=[(p.x+lip*cos(i*pi/6),p.y+lip*sin(i*pi/6)) for i in range(12)]
        contacts=[ground_tree.ray_cast((x,y,20),(0,0,-1))[0].z for x,y in rim]
        pad_height=max(contacts+[hit.z])+.004;p.z=pad_height-.001
        low=min(contacts+[hit.z])-.012
        old_zone=zone;zone='Горшки · клинья под ножками'
        prism(stone,[(x,y,pad_height) for x,y in rim],(0,0,low-pad_height));zone=old_zone
        pot(p,sz)
        lathe(wood,p+Vector((0,0,sz*.64)),[(0,0),(.192*sz,0)],24)
        for angle in (0,2.1,4.2):
            beam(wood,p+Vector((0,0,.61*sz)),p+Vector((.13*cos(angle),.13*sin(angle),.80*sz)),.011,7)
        greenery(p+Vector((0,0,sz*.83)),.50,j%2==0)
    for j in range(R.randint(1,2)):
        p=f(R.uniform(-.32*w,.32*w),depth*.48,top+depth*.17-.03)
        box(mat,p+Vector((0,0,.48)),(.53,.58,.98));lathe(tile[2],p+Vector((0,0,.96)),[(.22,0),(.19,.10),(.17,.40),(.22,.46),(.22,.53),(.14,.55)],18)

# Dimensional street surface and curb. Rows follow the changing crossfall.
def street_point(u,y,dh=0):return Vector((center(y)+u,y,height(y)+.047*(1-(u/4)**2)+dh))
zone='Спуск · притёртые плиты'
for row in range(91):
    y=-9+row*.40
    p=[street_point(u,yy,-.021) for u,yy in [(-4.35,y),(4.35,y),(4.35,y+.4),(-4.35,y+.4)]];prism(mortar,p,(0,0,-.18))
    x=-4.32
    while x<4.29:
        width=min(R.uniform(.56,1.12),4.32-x)
        if width<.036:break
        gap=.013;ch=min(.055,width*.11);left=x+gap;right=x+width-gap;f=y+.008;b=y+.392
        coords=[(left+ch,f),(right-ch,f),(right,f+ch),(right,b-ch),(right-ch,b),(left+ch,b),(left,b-ch),(left,f+ch)]
        top=R.uniform(-.012,.008);prism(R.choice(roadmat),[street_point(u,yy,top) for u,yy in coords],(0,0,-.10));x+=width
for side in (-1,1):
    for j in range(50):
        y=-8+j*.73
        prism(stone,[street_point(u,yy,.115) for u,yy in [(side*3.08,y),(side*4.48,y),(side*4.48,y+.72),(side*3.08,y+.72)]],(0,0,-.28))
from mathutils.bvhtree import BVHTree
gv=[];gf=[]
for (group,ma),(v,faces,_) in bucket.items():
    if group!=zone:continue
    offset=len(gv);gv.extend(v);gf.extend(tuple(offset+i for i in face) for face in faces)
ground_tree=BVHTree.FromPolygons(gv,gf)
for args in [(-1,-3.8,6.8,4.7,3,rose),(-1,3.3,7.,4.7,2,wall),(-1,9.4,4.8,4.2,3,seafoam),(-1,15,6.2,4.8,2,wall),(-1,22.2,6.6,4.1,2,rose),(1,-4.1,6.1,4.8,2,wall),(1,8.5,5.0,5.1,3,rose),(1,14.6,6.1,4.6,2,wall),(1,21.5,6.7,4.1,2,seafoam)]:building(*args)
# Partially collapsed raised passage over the lane, arched all the way through.
zone='Акведук · разорванная галерея'
yy=13.4;cx=center(yy);bz=height(yy);radius=4.42;spring=1.0
def bridge(a,r,y):return Vector((cx+cos(a)*r,y,bz+spring+sin(a)*r))
for j in range(31):
    a=(j+.022)*pi/31;b=(j+.978)*pi/31
    p=[bridge(a,radius,yy),bridge(a,radius+.55,yy),bridge(b,radius+.55,yy),bridge(b,radius,yy)]
    prism(trim if j%5 else stone,p,(0,1.28,0))
    x0=cx+cos(a)*(radius+.56);x1=cx+cos(b)*(radius+.56);end=bz+6.12
    prism(stone,[bridge(a,radius+.56,yy+.08),(x0,yy+.08,end),(x1,yy+.08,end),bridge(b,radius+.56,yy+.08)],(0,1.10,0))
for i in range(17):
    x=cx-4.7+i*.57
    box(trim,(x,yy+.61,bz+6.17),(.55,1.42,.17))
    for y in (yy+.13,yy+1.10):
        h=[.61,.67,.58,.44,.19,0,0,0,.23,.45,.63,.69,.65,.60,.42,.38,.54][i]
        if h:box(stone,(x,y,bz+6.24+h*.5),(.54,.29,h))
sweep(copper,[(cx-4.9,yy-.19,bz+5.70),(cx-4.3,yy-.19,bz+5.86),(cx-3.8,yy-.19,bz+5.94),(cx+4.8,yy-.19,bz+5.94)],.145,24)
for i in range(10):
    x=cx-3.8+i*.88;beam(brass,(x-.046,yy-.19,bz+5.94),(x+.046,yy-.19,bz+5.94),.199,22)
# Hero: a sealed rock-cut saline cistern with radial gate bars, crowned stonework and green drips.
zone='Нижняя руина · затвор соли'
f=local(1,2.2,center(2.2)+3.58);u=0;r=1.38
opening(f,stone,u,-.55,r,1.95,4.75,1.58,.98,None)
for k in (-1,1):
    slab(f,stone,k*2.85,0,-.58,.34,4.8,4.78)
    slab(f,stone,k*(r+.48),-.33,-.55,.43,.61,3.03)
    for j in range(5):slab(f,trim,k*(r+.48),-.36,-.54+j*.57,.46,.47,.10)
    for h,wd in ((2.18,.64),(2.32,.72),(2.44,.80)):slab(f,trim,k*(r+.48),-.42,h,wd,.71,.13)
for j in range(23):
    a,b=(j+.015)*pi/23,(j+.985)*pi/23
    def band(t,rad,d):return f(cos(t)*rad,d,1.40+sin(t)*rad)
    poly=[band(a,r+.18,-.23),band(b,r+.18,-.23),band(b,r+.42,-.23),band(a,r+.42,-.23)]
    prism(trim if j%4 else stone,poly,f(0,.22,0)-f(0,0,0))
for j in range(-6,7):
    x=j*.202;beam(iron,f(x,.31,-.40),f(x,.31,1.40+sqrt(r*r-x*x)),.036,12)
for h in (.38,1.23):beam(iron,f(-1.36,.27,h),f(1.36,.27,h),.055,14)
for j in range(9):
    a=pi*j/8;beam(iron,f(0,.26,1.40),f(r*cos(a),.26,1.40+r*sin(a)),.022)
slab(f,trim,.77,-.24,3.95,4.49,.77,.19)
for j in range(-4,8):
    u=j*.37;h=max(.12,.68+.38*cos(j*.86)+R.uniform(-.17,.17));slab(f,stone,u,.09,4.12,.355,.68,h)
for j in range(5):
    y=-2.1+j*.43;slab(f,wet,y,-.052,.0,.11,.05,.78+.3*sin(j))
pipe(f,-3.06,3.05,-.45,.70,.18)
# Valve handwheel with spokes faces the camera through a foreshortened profile.
vc=f(-1.91,-.75,.91)
beam(brass,f(-1.91,-.43,.91),vc,.085,20)
ring=[f(-1.91+.31*cos(j*pi/24),-.75,.91+.31*sin(j*pi/24)) for j in range(49)];sweep(indigo,ring,.038,12)
for j in range(5):
    a=2*pi*j/5;beam(brass,vc,f(-1.91+.30*cos(a),-.75,.91+.30*sin(a)),.027)
for j in range(5):greenery(f(-2.1+j*.23,-.11,4.59+R.uniform(-.10,.12)),.57,False)
# Enamel date plates with raised type, an individually written local inscription.
def plaque(f,u,z,w,h,txt):
    slab(f,teal,u,-.35,z,w,.08,h)
    for j in (-1,1):
        for t in (.06,h-.06):
            p=f(u+j*(w/2-.075),-.359,z+t);beam(brass,p,f(u+j*(w/2-.075),-.383,z+t),.020,10)
    p=f(u,-.36,z+h*.50);cu=bpy.data.curves.new('Литьё '+txt,'FONT');cu.body=txt;cu.align_x='CENTER';cu.align_y='CENTER';cu.size=min(h*.74,w/(max(1,len(txt))*.66));cu.extrude=.002
    ob=bpy.data.objects.new(txt,cu);scene.collection.objects.link(ob);ob.location=p
    from mathutils import Matrix
    right=(f(1,0,0)-f(0,0,0)).normalized()
    normal=right.cross(Vector((0,0,1)))
    if normal.dot(f(0,-1,0)-f(0,0,0))<0: right=-right;normal=-normal
    ob.rotation_euler=Matrix((right,Vector((0,0,1)),normal)).transposed().to_euler();cu.materials.append(M[linen])
plaque(f,0,3.48,2.02,.36,'SALINA  •  IV')
# Cloth attached along weighted lines, alternate striped woven canvas and translucent hanging laundry.
def sheet(points, width, length, mat1, striped=False):
    a,b=map(Vector,points);v=[];steps=30
    for j in range(steps):
        t=j/(steps-1);p=a.lerp(b,t);p.z-=.16*sin(pi*t)
        for k in range(6):
            d=k/5;v.append(p+Vector((width*d+.060*sin(t*7*pi+.6*d)*d,.055*cos(t*9*pi)*d,-length*d+.11*sin(3*pi*t)*d)))
    for j in range(steps-1):
        geom(mat1 if not striped or (j//4)%2==0 else linen,v[j*6:(j+2)*6],[(k,k+1,k+7,k+6) for k in range(5)],True)
for i,(side,y,h) in enumerate([(-1,2.8,2.83),(1,8.2,3.04),(-1,15.2,2.44)]):
    zone='Маркиза '+str(i);f=local(side,y);a=f(-1.5,-.10,h);b=f(1.4,-.10,h);sheet((a,b),-side*1.24,.54,indigo if i%2==0 else teal,True)
    for u in (-1.5,1.4):beam(iron,f(u,0,h-.90),f(u,-1.30,h-.55),.03)
for i,y in enumerate((4.4,18.2)):
    zone='Сушильная верёвка '+str(i)
    a=local(-1,y)(0,-.10,5.82);b=local(1,y+1.7)(0,-.14,5.62)
    def sag(t):return a.lerp(b,t)-Vector((0,0,.55*sin(pi*t)))
    sweep(wood,[sag(t/32) for t in range(33)],.016,8)
    for j in range(4):
        t=.12+j*.175;sheet((sag(t),sag(t+.125)),.075,.70+(j%2)*.27,linen if j%3 else seafoam)
# Open water, cove and far skyline at the foot of the slope.
zone='Залив · дальний план';box(water,(2,135,-1.73),(235,246,.23))
for i in range(125):
    x=R.uniform(-42,49);y=R.uniform(27,96);wid=R.uniform(.20,1.20)
    geom(seafoam,[(x,y,-1.601),(x+wid*.56,y+.025,-1.60),(x+wid,y,-1.601),(x+wid*.52,y-.03,-1.60)],[(0,1,2,3)])
for start,end,y in ((-75,-5,88),(17,95,95)):
    coast=[]
    for j in range(100):
        t=j/99;x=start+(end-start)*t;h=.4+8.0*sin(pi*t)**.8+2.5*sin(t*11)**2+R.random()*.50;coast.append((x,y,-1.6+h))
    prism(mist,[(start,y,-1.62)]+coast+[(end,y,-1.62)],(0,12,0))
def lighthouse(x,y,s):
    z=-1.65;lathe(trim,(x,y,z),[(1.28*s,0),(1.33*s,.5*s),(.8*s,5.8*s),(1.03*s,6.0*s),(1.06*s,6.25*s),(.78*s,6.29*s),(.77*s,7.1*s)],32)
    lathe(tile[0],(x,y,z),[(1*s,7.1*s),(1.02*s,7.24*s),(0,7.92*s)],32)
    for j in range(8):
        a=j*pi/4;beam(iron,(x+.78*s*cos(a),y+.78*s*sin(a),z+6.27*s),(x+.78*s*cos(a),y+.78*s*sin(a),z+7.13*s),.039*s)
lighthouse(4.0,54,.95)
for x,y,s in [(0,36,.76),(8,41,1.10),(-3.1,50,.74)]:
    z=-1.49;lathe(wood,(x,y,z),[(.04,0),(.52*s,.22*s),(.56*s,.30*s)],24)
    beam(wood,(x,y,z),(x,y,z+2.9*s),.035)
    geom(linen,[(x-.07,y,z+2.69*s),(x-.16,y,z+.51*s),(x-1.27*s,y+.15,z+.70*s),(x-.67*s,y+.27,z+1.28*s)],[(0,1,3),(1,2,3),(2,0,3)],True)
for i in range(24):
    x=R.uniform(-18,15);y=R.uniform(26,50);z=R.uniform(6,11);s=R.uniform(.2,.41)
    geom(iron,[(x-s,y,z+.15*s),(x-s*.48,y,z+.25*s),(x,y,z),(x+s*.48,y,z+.24*s),(x+s,y,z+.16*s),(x,y+.06,z-.035)],[(0,1,5),(1,2,5),(2,3,5),(3,4,5)])
# The old pilots' bell is an eight-arched, upswept focal silhouette above the sea.
zone='Башня морских мер · открытая звонница'
hx,hy=-1.72,27.5;zz=height(hy)-.23
lathe(trim,(hx,hy,zz),[(1.48,0),(1.51,.30),(1.41,.48),(1.07,6.20),(1.25,6.39),(1.27,6.62),(1.12,6.71)],48)
for j in range(8):
    a=j*pi/4
    tx,ty=hx+.90*cos(a),hy+.90*sin(a)
    lathe(stone,(tx,ty,zz+6.65),[(.19,0),(.20,.11),(.14,.25),(.12,1.26),(.19,1.34),(.20,1.43)],20)
    b=a+pi/4
    aa=Vector((tx,ty,zz+7.85));bb=Vector((hx+.90*cos(b),hy+.90*sin(b),zz+7.85))
    sweep(trim,[aa.lerp(bb,i/20)+Vector((0,0,.28*sin(i*pi/20))) for i in range(21)],.115)
lathe(tile[1],(hx,hy,zz+8.05),[(1.19,0),(1.23,.12),(1.04,.21),(.86,.37),(.74,.64),(.50,.94),(.21,1.17),(.06,1.38)],48)
for j in range(8):
    a=j*pi/4;sweep(brass,[(hx+r*cos(a),hy+r*sin(a),zz+8.05+h) for r,h in [(1.08,.16),(.86,.41),(.72,.67),(.49,.96),(.20,1.19),(.06,1.38)]],.026,8)
beam(iron,(hx,hy,zz+9.40),(hx,hy,zz+10.04),.033)
geom(indigo,[(hx,hy,zz+10.04),(hx-1.15,hy+.07,zz+9.86),(hx,hy,zz+9.66)],[(0,1,2)])
lathe(brass,(hx,hy,zz+6.99),[(.46,0),(.48,.06),(.34,.12),(.25,.41),(.22,.58),(.11,.72)],30)
# A wind-pruned olive leans out of an upper terrace. Leaves use narrow silver-backed lances.
zone='Олива аптекаря · верхний двор'
trunk=Vector((center(-.55)-5.15,-.55,height(-.55)+3.15))
for i in range(14):
    a=i*2.399;end=trunk+Vector((1.25+.79*cos(a),.2+1.23*sin(a),2.0+.29*(i%4)));bend=trunk.lerp(end,.54)+Vector((-.20,.12,.35))
    sweep(wood,[trunk,bend,end],.056 if i else .14,12)
    for side in (-1,1):
        tip=end+Vector((.18+side*.39*cos(a),side*.43*sin(a),.27));beam(wood,end,tip,.028,8);greenery(tip,.82,False)
# Short worn steps bring the gate down below its access sill; engraved rim celebrates the flood line.
zone='Порог соляной цистерны'
f=local(1,2.2,center(2.2)+3.58)
for i in range(3):
    slab(f,stone,0,-.23+i*.29,.15-i*.11,2.52-i*.06,.30,.055)
# Porous salt accretions cling predominantly to the shadow side of joints.
for i in range(135):
    side=R.choice((-1,1));u=side*R.uniform(1.92,2.77);h=R.uniform(.2,2.93)
    if R.random()<.5:h=.28+R.random()*.57
    p=f(u,-.031,h);width=R.uniform(.022,.13);hh=R.uniform(.012,.058)
    geom(stone if i%4 else wet,[p,f(u+width,-.036,h+hh*.2),f(u+width*.74,-.042,h+hh),f(u+width*.13,-.046,h+hh*.88)],[(0,1,2,3)])


# Maintenance near camera. Flange gaskets are compressed, darker than the exposed copper.
zone='Насосная сеть · протечки и обходы'
for side,yy,w in [(1,-4.1,6.1),(1,2.2,6.12),(1,8.5,5.),(-1,3.3,7.),(-1,-3.8,6.8)]:
    f=local(side,yy,center(yy)+3.58 if side==1 and yy==2.2 else None)
    cistern=yy==2.2;h=.70 if cistern else .37;d=-.45 if cistern else -.24
    rad=.18 if cistern else .12
    for u in (-w/2+.25,0,w/2-.22):
        for delta,mat in [(-.065,iron),(-.053,wet),(.050,iron),(.070,wet)]:
            beam(mat,f(u+delta-.009,d,h),f(u+delta+.009,d,h),rad*1.11,28)
        for j in range(8):
            a=j*pi/4;dd=d+rad*1.18*cos(a);hh=h+rad*1.18*sin(a)
            beam(iron,f(u+.033,dd,hh),f(u+.072,dd,hh),.025 if cistern else .017,6)
        for j in range(9):
            a=R.uniform(3.75,5.15);da=R.uniform(.10,.35);u0=u+R.uniform(-.18,.11);end=u0+R.uniform(.04,.22)
            def skin(t,v):return f(v,d+rad*1.008*cos(t),h+rad*1.008*sin(t))
            geom(wet if j%3 else stone,[skin(a,u0),skin(a+.02,end),skin(a+da,end-.015),skin(a+da*.85,u0+.016)],[(0,1,2,3)],True)
        # Black bracket strap bolted to a limestone mounting foot.
        slab(f,stone,u,.02,h-.17,.28,.045,.36)
        for a in (-1,1):
            beam(iron,f(u+a*.09,-.03,h+.12),f(u+a*.09,.045,h+.12),.027,6)
        sweep(iron,[f(u,d+(rad+.014)*cos(t*pi/14),h+(rad+.014)*sin(t*pi/14)) for t in range(29)],.015,8)
    for j in range(30):
        u=R.uniform(-w*.47,w*.47);width=R.uniform(.045,.22);b=R.uniform(.17,.28)
        geom(wet,[f(u,-.009,b),f(u+width*.26,-.013,b+.031),f(u+width*.66,-.011,b+.052),f(u+width,-.009,b+.028),f(u+width,-.009,b-.023),f(u,-.010,b-.023)],[(0,1,2,3,4,5)])
# The two house feeds bridge the settlement joint with offset goosenecks and service unions.
# All lengths follow the two existing endcaps. Keep a tangent at each neck.
def joint(site):
    side,y,u,ruin=site
    f=local(side,y,center(y)+3.58 if ruin else None);p=f(u,-.45 if ruin else -.24,.70 if ruin else .37)
    tangent=(f(u+.01,0,0)-f(u,0,0)).normalized();return p,tangent
for side,sections in (
        (-1,[(-3.8,6.8),(3.3,7.0),(9.4,4.8),(15.0,6.2),(22.2,6.6)]),
        (1,[(-4.1,6.1),(2.2,6.11),(8.5,5.0),(14.6,6.1),(21.5,6.7)])):
    for (ya,wa),(yb,wb) in zip(sections,sections[1:]):
        ca=side==1 and ya==2.2;cb=side==1 and yb==2.2
        a,ta=joint((side,ya,3.05 if ca else wa/2,ca));b,tb=joint((side,yb,-3.06 if cb else -wb/2,cb))
        handle=max(.095,min(.32,(b-a).length*.36));points=[]
        for step in range(25):
            t=step/24;v=1-t;points.append(a*v**3+(a+ta*handle)*3*v*v*t+(b-tb*handle)*3*t*t*v+b*t**3)
        sweep(copper,points,.121,48)
        for p,axis in ((a,ta),(b,tb)):
            beam(brass,p-axis*.030,p+axis*.030,.153,48)
            beam(iron,p-axis*.046,p-axis*.030,.149,48)
# Two square-moulded springing blocks advance from the abutments into the lane.
zone='Акведук · несущие пяты'
for s in (-1,1):
    for j in range(7):
        x=cx+s*(3.94+.10*j);z=bz+.18+j*.32
        if j==0:
            hits=[ground_tree.ray_cast((x+dx,13.99+dy,15),(0,0,-1))[0] for dx in (-.39,.39) for dy in (-.81,.81)]
            low=min([p.z for p in hits if p]+[z-.165])-.08;high=z+.165
            box(stone,(x,13.99,(high+low)/2),(.80,1.65,high-low))
        else:box(stone if j%3 else trim,(x,13.99,z),(.80,1.65,.33))
    for j in range(4):
        x=cx+s*(3.92+.045*j);box(trim,(x,14.02,bz+1.55+j*.09),(.91+j*.12,1.77,.085))
# Baskets and the cork line drying on the left workshop wall.
zone='Мастерская · плетение, поплавки, соль'
f=local(-1,-2.3);p=f(.42,-.70,.20)
for j in range(18):
    a=j*pi/9
    sweep(wood,[(p.x+rad*cos(a),p.y+rad*sin(a),p.z+h) for rad,h in ((.18,.01),(.31,.16),(.34,.36),(.29,.49))],.012,7)
for j in range(13):
    h=.04+j*.034;rad=.19+.14*sin(pi*min(.99,h/.62))
    sweep(wood if j%3 else brass,[(p.x+(rad+.007*((k+j)%2))*cos(2*pi*k/36),p.y+(rad+.007*((k+j)%2))*sin(2*pi*k/36),p.z+h) for k in range(37)],.0125,6)
beam(wood,f(-.6,-.1,1.63),f(.62,-.1,1.63),.029)
for j in range(11):
    u=-.58+.113*j;sweep(wood,[f(u+(.054 if i%2 else 0),-.11,1.60-.069*i-.20*(1-abs(j-5)/5)) for i in range(14)],.007,5)
for j in range(13):sweep(wood,[f(-.58+i*.113+(.054 if j%2 else 0),-.11,1.60-.069*j-.20*(1-abs(i-5)/5)) for i in range(11)],.007,5)
for j in range(5):
    c=f(-.62+j*.31,-.13,1.60-.11*sin(j*pi/4));lathe(tile[1],c,[(.028,-.056),(.055,-.024),(.056,.028),(.027,.061)],12)


# A breach in the cistern wing exposes its second masonry leaf and the salt-return manifold.
zone='Солеварня · обрушенное западное крыло'
f=local(1,2.2,center(2.2)+3.58)
u_start=-2.95;u_end=-1.40
def scar(u):
    t=min(1,max(0,(u-u_start)/(u_end-u_start)))
    return 1.35+2.27*t+.17*sin(t*14)
for j in range(10):
    u=u_start+(j+.5)*(u_end-u_start)/10;ww=(u_end-u_start)/10
    slab(f,stone,u,.0,-.56,ww+.002,.56,scar(u)+.56)
# Brick lining sits behind the torn front, individually mortared with a stagger.
for row in range(16):
    for col in range(6):
        u=-2.90+col*.287+(.134 if row%2 else 0)
        if u> -1.35:continue
        h=1.31+row*.158
        crest=3.35+.26*sin((u+3)*6.1)+.29*sin((u+3)*11.6)+.54*(u+3)
        if h>crest or h<scar(u)-.18:continue
        dep=.29+.035*sin(col*4+row*.75)
        mm=tile[(col+row)%3]
        corners=[(-.136,.015),(-.112,.001),(.117,.007),(.136,.024),(.129,.124),(.098,.145),(-.111,.139),(-.138,.114)]
        prism(mm,[f(u+x,dep,h+z) for x,z in corners],f(0,.54,0)-f(0,0,0))
        slab(f,mortar,u,.45,h-.010,.285,.23,.160)
        if h+.16>crest:slab(f,stone,u+.025,dep-.039,h+.115,.20,.44,.072)
for j in range(10):
    u=-2.89+j*.148;h=scar(u);dd=R.uniform(.08,.22)
    p=[f(u-.08,-.02,h-.08),f(u+.086,-.03,h-.063),f(u+.071,.20,h+dd),f(u-.060,.28,h+dd*.5)]
    prism(trim,p,(0,0,-.12))
for i in range(2):
    beam(iron,f(-2.70+i*.48,.42,3.07+i*.14),f(-2.84+i*.48,.39,3.76+i*.14),.017,8)
# Three return lines of diminishing bore, two tee risers and a capped sampling point.
for i,(u,rr,end) in enumerate(((-2.61,.095,2.55),(-2.32,.073,2.14),(-2.02,.052,1.83))):
    dd=-.55-i*.052;finish=-1.66+i*.03
    line=[f(u,dd,.70),f(u,dd,end-.17)]
    line += [f(u+.17*(1-cos(k*pi/18)),dd,end-.17+.17*sin(k*pi/18)) for k in range(1,10)]
    line.append(f(finish,dd,end));sweep(copper if i!=1 else wet,line,rr,24)
    for h in (1.01,end-.36):
        beam(brass,f(u,dd,h-.039),f(u,dd,h+.039),rr*1.38,18)
        beam(iron,f(u,dd,h+.040),f(u,dd,h+.056),rr*1.22,16)
    beam(brass,f(finish-.047,dd,end),f(finish+.018,dd,end),rr*1.31,20)
    beam(iron,f(finish+.016,dd,end),f(finish+.058,dd,end),rr,16)
    beam(copper,f(u,-.44,.70),f(u,dd,.70),rr*1.3,16)
for hh in (1.12,1.77):
    slab(f,iron,-2.33,-.69,hh,.99,.068,.067)
    for u in (-2.78,-1.89):beam(iron,f(u,-.65,hh),f(u,.03,hh),.033,8)
for j in range(18):
    u=R.uniform(-3.0,-2.46);d=R.uniform(-.82,-.14);ww=R.uniform(.10,.29);h=R.uniform(.072,.16)
    p=f(u,d,.19);prism(tile[j%3] if j%2 else stone,[p,f(u+ww,d,.19),f(u+ww*.66,d+.128,.19),f(u-.02,d+.087,.19)],(0,0,h))


# Thin lenses settle in joints and depressions on the outer edge of the crowned street.
zone='Вода солеварни · следы перелива'
film=bpy.data.materials.new('Лужи · рассол в швах');film.use_nodes=True;film.diffuse_color=(.065,.065,.043,1);M[film.name]=film
fp=film.node_tree.nodes.get('Principled BSDF');fp.inputs['Base Color'].default_value=(.105,.100,.076,1);fp.inputs['Roughness'].default_value=.145;fp.inputs['IOR'].default_value=1.337;fp.inputs['Coat Weight'].default_value=.83;fp.inputs['Coat Roughness'].default_value=.066
prng=random.Random(3401)
for i in range(34):
    y=prng.uniform(-6,11);u=prng.choice((-1,1))*prng.uniform(1.05,3.02);centerp=street_point(u,y)
    halfwidth=prng.uniform(.045,.17);length=prng.uniform(.10,.40)
    if i%4==0:halfwidth*=1.7;length*=1.41
    # On a gradient, a shallow wetted trail follows the exact evaluated slab surface.
    contour=[];mid=ground_tree.ray_cast((centerp.x,y,12),(0,0,-1))[0]
    if not mid:continue
    for k in range(36):
        a=2*pi*k/36;radial=1+.18*sin(3*a+i)+.13*cos(5*a+i*.23)
        p=street_point(u+radial*halfwidth*cos(a),y+radial*length*sin(a));g=ground_tree.ray_cast((p.x,p.y,12),(0,0,-1))[0]
        if g:contour.append(Vector((g.x,g.y,g.z+.001)))
    if len(contour)==36:
        geom(film.name,[mid+Vector((0,0,.0025))]+contour,[(0,j+1,(j+1)%36+1) for j in range(36)],True)


# A service lantern identifies the salt inspector's entrance.
zone='Освещение · фонарь инспектора';f=local(1,2.2,center(2.2)+3.58)
patina_glass=material('Фонарь · мутное стекло',(.12,.080,.031),(.52,.34,.115),.37,.13)
pg=M[patina_glass].node_tree.nodes.get('Principled BSDF');pg.inputs['Emission Color'].default_value=(1,.40,.095,1);pg.inputs['Emission Strength'].default_value=.65
for loc_u in (1.79,):
    arm=[f(loc_u,-d,3.32+.19*sin(k*pi/14)) for k,d in enumerate([.10+i*.043 for i in range(15)])]
    sweep(iron,arm,.033,14);slab(f,iron,loc_u,-.15,3.20,.15,.19,.36)
    tip=arm[-1];c=tip+Vector((0,0,-.56))
    lathe(iron,c,[(.04,0),(.125,.055),(.145,.08),(.163,.13),(.148,.15)],24)
    lathe(patina_glass,c,[(.12,.13),(.172,.38),(.16,.40)],10)
    lathe(copper,c,[(.177,.37),(.20,.41),(.185,.446),(.079,.52),(.035,.58)],24)
    for j in range(6):
        a=j*pi/3;beam(iron,c+Vector((.132*cos(a),.132*sin(a),.11)),c+Vector((.172*cos(a),.172*sin(a),.39)),.011,8)


# Mesh buckets retain yard-level editing and culling; small repeated faces share vertices per section.
for (group,mat),(vertices,faces,smooth) in bucket.items():
    collection=bpy.data.collections.get(group)
    if not collection:collection=bpy.data.collections.new(group);scene.collection.children.link(collection)
    me=bpy.data.meshes.new(group+' · '+mat);me.from_pydata(vertices,[],faces);me.update();me.materials.append(M[mat])
    me.polygons.foreach_set('use_smooth',smooth)
    ob=bpy.data.objects.new(me.name,me);collection.objects.link(ob)
    if mat in (stone,trim,wall,rose,seafoam,*roadmat,*tile,wood,teal,blue,brass) and group!='Залив · дальний план':
        bevel=ob.modifiers.new('Радиус кромки · реальный размер','BEVEL');bevel.width=.004 if mat in roadmat else .003
        bevel.segments=3;bevel.limit_method='ANGLE';bevel.angle_limit=.52;bevel.harden_normals=True
        normals=ob.modifiers.new('Нормали плоскостей','WEIGHTED_NORMAL');normals.keep_sharp=True
# Hand-painted sky gradient: marine haze near horizon, saturated azure overhead.
world=bpy.data.worlds.new('Полуденная лазурь');scene.world=world;world.use_nodes=True;n=world.node_tree.nodes;l=world.node_tree.links
coord=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');l.new(coord.outputs['Normal'],sep.inputs[0])
ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(.46,.76,.93,1);ramp.color_ramp.elements[1].color=(.075,.32,.66,1);ramp.color_ramp.elements[1].position=.42;l.new(sep.outputs['Z'],ramp.inputs[0]);l.new(ramp.outputs[0],n.get('Background').inputs[0]);n.get('Background').inputs[1].default_value=.24
sky=n.new('ShaderNodeTexSky');sky.sky_type='HOSEK_WILKIE';sky.sun_direction=Vector((-11.5,16,18)).normalized();sky.turbidity=3.2;sky.ground_albedo=.28
l.new(sky.outputs[0],n.get('Background').inputs[0]);n.get('Background').inputs[1].default_value=2.0
def lamp(name,kind,loc,target,power,color,size):
    data=bpy.data.lights.new(name,kind);data.energy=power;data.color=color
    if kind=='SUN':data.angle=size
    else:data.shape='DISK';data.size=size
    ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob);ob.location=loc;ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
lamp('Солнце с открытого мола','SUN',(-11.5,16,18),(0,0,0),3.65,(1,.922,.802),math.radians(2.6))
# Sky and physically traced diffuse bounces supply fill in the alley.
def camera(name,loc,target,lens):
    d=bpy.data.cameras.new(name);d.lens=lens;d.clip_end=340
    ob=bpy.data.objects.new(name,d);scene.collection.objects.link(ob);ob.location=loc;ob.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler();return ob
y=-5.6;point=street_point(.18,y)
street=camera('01 · Высота глаз 1,65 м',point+Vector((0,0,1.65)),(center(11)+.18,11,3.65),23)
detail=camera('02 · Затвор нижней солеварни',(center(-.9)-1.39,-.9,height(-.9)+1.65),local(1,2.2)(.20,0,2.0),30)
scene.camera=street;scene.render.engine='CYCLES';scene.cycles.samples=96;scene.cycles.use_denoising=True;scene.cycles.max_bounces=10;scene.cycles.diffuse_bounces=6
try:
    pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.refresh_devices()
    for gpu in pref.devices:gpu.use=gpu.type=='OPTIX'
    if any(d.use and d.type=='OPTIX' for d in pref.devices):scene.cycles.device='GPU'
except Exception:pass
scene.render.resolution_x=1440;scene.render.resolution_y=900;scene.render.resolution_percentage=100;scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium Low Contrast';scene.view_settings.exposure=.12
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
scene['seed']=112903;scene['player_camera_height_m']=1.65
bpy.context.preferences.filepaths.save_version=0
test=os.environ.get('SALT_DRAFT')=='1'
if not test:
    for im in bpy.data.images:
        if im.packed_file:im.filepath='//textures/'+Path(im.filepath).name
    scene.render.filepath='//street.png';bpy.ops.wm.save_as_mainfile(filepath=str(D/'street.blend'),compress=True)
else:scene.render.resolution_percentage=45;scene.cycles.samples=15
for cam,file in (((street,'street'),(detail,'detail')) if test or os.getenv('SALT_BUILD_ONLY')!='1' else ()):
    scene.camera=cam;scene.render.filepath=str(D/(('draft_' if test else '')+file+'.png'));bpy.ops.render.render(write_still=True)
if not test:
    meshes=list(bpy.data.meshes)
    report=dict(seed=112903,blender=bpy.app.version_string,render='Cycles',samples=scene.cycles.samples,resolution=[1440,900],mesh_objects=len(meshes),instanced_objects=sum(o.instance_type!='NONE' for o in scene.objects),vertices=sum(len(m.vertices) for m in meshes),polygons=sum(len(m.polygons) for m in meshes),triangles=sum(sum(len(p.vertices)-2 for p in m.polygons) for m in meshes),collections=len(bpy.data.collections),packed_pbr_images=sum(bool(i.packed_file) for i in bpy.data.images),native_materials=len(M))
    (D/'stats.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')

