"""Rebuild C / The Winter Conservatory. Blender 5.3. Seed 310701."""
import bpy, math, random, json, sys, time
from math import sin,cos,pi,sqrt
from mathutils import Vector
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parent
SEED=310701
rng=random.Random(SEED);V=Vector
TAU=2*pi
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene;scene.name='Зимняя оранжерея'
def lin(h):
    rgb=bytes.fromhex(h)
    return tuple(v/255/12.92 if v/255<.04045 else ((v/255+.055)/1.055)**2.4 for v in rgb)+(1,)
def mat(name,c1,c2,metal=.0,rough=.55,freq=2.2,bump=.045,trans=0,glow=0):
    m=bpy.data.materials.new(name);m.diffuse_color=lin(c1);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF')
    p.inputs['Metallic'].default_value=metal;p.inputs['Transmission Weight'].default_value=trans;p.inputs['IOR'].default_value=1.47
    xyz=n.new('ShaderNodeNewGeometry').outputs['Position']
    noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=freq;noise.inputs['Detail'].default_value=4;noise.inputs['Roughness'].default_value=.65;l.new(xyz,noise.inputs['Vector'])
    rr=n.new('ShaderNodeValToRGB');rr.color_ramp.elements[0].position=.25;rr.color_ramp.elements[0].color=lin(c1);rr.color_ramp.elements[1].position=.73;rr.color_ramp.elements[1].color=lin(c2);l.new(noise.outputs['Fac'],rr.inputs[0]);l.new(rr.outputs[0],p.inputs['Base Color'])
    rm=n.new('ShaderNodeMapRange');rm.inputs['To Min'].default_value=max(.02,rough-.16);rm.inputs['To Max'].default_value=min(.97,rough+.17);l.new(noise.outputs[0],rm.inputs[0]);l.new(rm.outputs[0],p.inputs['Roughness'])
    if bump:
        micro=n.new('ShaderNodeTexNoise');micro.inputs['Scale'].default_value=freq*18;micro.inputs['Detail'].default_value=2;l.new(xyz,micro.inputs[0])
        b=n.new('ShaderNodeBump');b.inputs['Strength'].default_value=.26;b.inputs['Distance'].default_value=bump;l.new(micro.outputs[0],b.inputs['Height']);l.new(b.outputs['Normal'],p.inputs['Normal'])
    if glow:l.new(rr.outputs[0],p.inputs['Emission Color']);p.inputs['Emission Strength'].default_value=glow
    if 'Ripple glass' in name or 'Blown vessel' in name:
        p.inputs['Metallic'].default_value=0;p.inputs['Transmission Weight'].default_value=.84 if 'Ripple' in name else .92
        p.inputs['Emission Strength'].default_value=0;p.inputs['IOR'].default_value=1.515
        rm.inputs['To Min'].default_value=.045;rm.inputs['To Max'].default_value=.23 if 'Ripple' in name else .14
    if name.startswith(('Cast vertebrae','Drawn copper','Burnished brass')):
        mineral=n.new('ShaderNodeTexNoise');mineral.inputs['Scale'].default_value=7.6;mineral.inputs['Detail'].default_value=4.2;l.new(xyz,mineral.inputs[0])
        pat=n.new('ShaderNodeValToRGB');pat.color_ramp.elements[0].position=.43;pat.color_ramp.elements[0].color=(.13,.13,.13,1);pat.color_ramp.elements[1].position=.59;pat.color_ramp.elements[1].color=(.88,.88,.88,1)
        l.new(mineral.outputs[0],pat.inputs[0]);l.new(pat.outputs[0],p.inputs['Metallic'])
        rm.inputs['To Min'].default_value=.23;rm.inputs['To Max'].default_value=.72
    if name.startswith(('Lime /','Worn limestone','Old kiln','Rainstone','Installation seat','Field-cut')):
        ao=n.new('ShaderNodeAmbientOcclusion');ao.samples=4;ao.inputs['Distance'].default_value=.28
        stain=n.new('ShaderNodeMixRGB');stain.blend_type='MULTIPLY';stain.inputs[0].default_value=.46
        l.new(rr.outputs[0],stain.inputs[1]);l.new(ao.outputs['Color'],stain.inputs[2]);l.new(stain.outputs[0],p.inputs['Base Color'])
    if name.startswith(('Lime /','Field-cut','Old kiln')):
        stretch=n.new('ShaderNodeVectorMath');stretch.operation='MULTIPLY';stretch.inputs[1].default_value=(3.6,3.6,.50);l.new(xyz,stretch.inputs[0])
        run=n.new('ShaderNodeTexNoise');run.inputs['Scale'].default_value=1.4;run.inputs['Detail'].default_value=5;l.new(stretch.outputs[0],run.inputs[0])
        grime=n.new('ShaderNodeValToRGB');grime.color_ramp.elements[0].position=.26;grime.color_ramp.elements[0].color=(.23,.27,.22,1);grime.color_ramp.elements[1].position=.61;grime.color_ramp.elements[1].color=(1,1,1,1);l.new(run.outputs[0],grime.inputs[0])
        vary=n.new('ShaderNodeMixRGB');vary.blend_type='MULTIPLY';vary.inputs[0].default_value=.73;l.new(stain.outputs[0],vary.inputs[1]);l.new(grime.outputs[0],vary.inputs[2]);l.new(vary.outputs[0],p.inputs['Base Color'])
    return m
plaster=[mat('Lime / '+str(i),*colors,rough=.79,freq=1.3,bump=.048) for i,colors in enumerate([('b6b5a4','e6dfc8'),('abb9ad','dedccb'),('c6bcad','ebe2c9'),('849d95','cacbbb')])]
plum=mat('Blackberry painted timber','351d31','654651',.08,.45,2.7,.022)
pale=mat('Worn limestone mouldings','979b91','e0d6b7',.03,.66,3.4,.035)
oxide=mat('Cast vertebrae / oxidised copper','356762','a7ae83',.62,.42,3.7,.025)
dark=mat('Cast-iron / graphite','222c30','586568',.63,.39,4,.017)
copper=mat('Drawn copper / patina pockets','34544f','9a6041',.69,.39,2.5,.028)
fresh=mat('Burnished brass flanges','916341','d7aa6c',.67,.32,4,.014)
roofm=mat('Folded green roof','294b48','6a8576',.59,.45,2.0,.022)
brick=[mat('Old kiln brick '+str(i),*pair,rough=.83,freq=4,bump=.043) for i,pair in enumerate([('674c46','987362'),('806458','b0977a'),('565553','82766b')])]
slates=[mat('Rainstone '+str(i),*pair,metal=.11,rough=.25+i*.029,freq=5.1,bump=.029) for i,pair in enumerate([('334449','647579'),('3e4b50','768387'),('48555d','7c848c'),('414746','878375'),('2b393d','606b6f')])]
jointmat=mat('Granite sand / wet joints','28383a','485655',0,.69,3,.033)
glass=[mat('Ripple glass '+str(i),*pair,metal=.26,rough=.20,freq=1.7,bump=.013,trans=.12,glow=.14) for i,pair in enumerate([('285b56','8dbeb1'),('3e7670','abcabd'),('5e9c8a','abd5a9'),('28645f','76a7a2'),('4c7d79','a3d4c8'),('ac8853','e2bc80')])]
bottle=[mat('Blown vessel '+str(i),*pair,metal=.19,rough=.15,freq=4,bump=.006,trans=.45,glow=.08) for i,pair in enumerate([('1a6056','7ebdaf'),('65948f','b4d0bf'),('886031','d4a75f'),('4d3753','92748a')])]
warm=mat('Furnace / hot pane','e7a451','ffcf86',0,.34,3,0,glow=2.4)
puddle=mat('Standing rainwater','b4c1bc','d3d9d0',.0,.095,1.4,.002,trans=.89)
puddle.node_tree.nodes['Principled BSDF'].inputs['IOR'].default_value=1.333
leaf=mat('Hardy leaves','263e39','778569',.05,.62,4,.019)
far=mat('Hills in mist','879d98','97ada8',0,.92,.15,.02)
rust=mat('Oxide tails in porous brick','6f4735','926b53',0,.86,5,.018)
bone_glaze=mat('Glazed instrument porcelain','c6bfa4','e6ddbe',.17,.25,12,.006)
seatmat=mat('Installation seat / recessed dressed stone','585b55','8a857a',.0,.86,5,.046)
bearing=mat('Bearing plate / cast support','303b39','60645b',.68,.51,5,.019)
orielfoot=mat('Oriel sole / bedded bronze','4b5348','81765c',.56,.46,6,.022)
granite=[mat('Field-cut stone '+str(i),*c,rough=.74,freq=3,bump=.061) for i,c in enumerate([('695e57','a29d8f'),('586064','979e98'),('64635b','a0a294'),('786b5a','b1a698')])]
inside=mat('Unlit workshop oak','2d2425','51453b',0,.78,4,.028)
litinside=mat('Amber over kiln lining','7b4e34','c29262',0,.72,3,.034,glow=.25)
lantern=mat('Hand formed lamp flame','ef842d','ffbc69',0,.36,4,.002,glow=2.4)
lights_at=[];house_specs=[]
# Weather strips run down the real slope. Missing outer coats show a different mineral
# substrate with its own mortar width, roughness, warm aggregate and broken boundaries.
def old_wall_coat(m):
    n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF');old=p.inputs['Base Color'].links[0].from_socket
    xyz=n.new('ShaderNodeNewGeometry').outputs['Position'];separate=n.new('ShaderNodeSeparateXYZ');l.new(xyz,separate.inputs[0])
    vec=n.new('ShaderNodeCombineXYZ');l.new(separate.outputs['Y'],vec.inputs[0]);l.new(separate.outputs['Z'],vec.inputs[1])
    bricktex=n.new('ShaderNodeTexBrick');bricktex.inputs['Scale'].default_value=1.18;bricktex.inputs['Mortar Size'].default_value=.011
    bricktex.inputs['Brick Width'].default_value=.61;bricktex.inputs['Row Height'].default_value=.271
    bricktex.inputs['Color1'].default_value=lin('696963');bricktex.inputs['Color2'].default_value=lin('9e9383');bricktex.inputs['Mortar'].default_value=lin('585b53')
    l.new(vec.outputs[0],bricktex.inputs[0])
    macro=n.new('ShaderNodeTexNoise');macro.inputs['Scale'].default_value=.98;macro.inputs['Detail'].default_value=6;macro.inputs['Roughness'].default_value=.78;l.new(xyz,macro.inputs[0])
    bound=n.new('ShaderNodeValToRGB');bound.color_ramp.elements[0].position=.531;bound.color_ramp.elements[0].color=(0,0,0,1)
    bound.color_ramp.elements[1].position=.608;bound.color_ramp.elements[1].color=(.92,.92,.92,1);l.new(macro.outputs[0],bound.inputs[0])
    mix=n.new('ShaderNodeMixRGB');l.new(bound.outputs[0],mix.inputs[0]);l.new(old,mix.inputs[1]);l.new(bricktex.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],p.inputs['Base Color'])
    b=n.new('ShaderNodeBump');b.inputs['Strength'].default_value=.36;b.inputs['Distance'].default_value=.017
    previous=p.inputs['Normal'].links[0].from_socket;l.new(previous,b.inputs['Normal']);l.new(bound.outputs[0],b.inputs['Height']);l.new(b.outputs[0],p.inputs['Normal'])
for item in plaster+[plum]:old_wall_coat(item)
bucket=defaultdict(lambda:[[],[],[]]);groups={};G='00 Landscape'
def mesh(vertices,faces,ma,smooth=False):
    v,f,s=bucket[(G,ma)];base=len(v);v.extend(tuple(p) for p in vertices)
    for face in faces:f.append(tuple(base+i for i in face));s.append(smooth)
def face(pts,ma):mesh(pts,[range(len(pts))],ma)
def skin(rings,ma,smooth=True,cap=False):
    n=len(rings[0]);fs=[]
    for k in range(len(rings)-1):
        for i in range(n):fs.append((k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i))
    if cap:fs.extend([tuple(range(n-1,-1,-1)),tuple((len(rings)-1)*n+i for i in range(n))])
    mesh([p for r in rings for p in r],fs,ma,smooth)
def tube(points,r,ma,n=8):
    points=[V(p) for p in points];rings=[];old_u=None
    n=max(n,20 if r>.052 else 12 if r>.024 else n)
    for i,p in enumerate(points):
        axis=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        helper=V((0,0,1)) if abs(axis.z)<.89 else V((0,1,0))
        u=axis.cross(helper).normalized() if old_u is None else (old_u-axis*old_u.dot(axis)).normalized()
        if u.length<.9:u=axis.cross(helper).normalized()
        v=axis.cross(u).normalized();old_u=u
        rings.append([p+r*(cos(TAU*j/n)*u+sin(TAU*j/n)*v) for j in range(n)])
    skin(rings,ma,True,True)
def rounded(pts,rad=.16):
    pts=[V(p) for p in pts];out=[pts[0]]
    for i in range(1,len(pts)-1):
        p=pts[i];a=p+(pts[i-1]-p).normalized()*min(rad,(pts[i-1]-p).length*.32);b=p+(pts[i+1]-p).normalized()*min(rad,(pts[i+1]-p).length*.32)
        out.extend([(1-t)**2*a+2*(1-t)*t*p+t*t*b for t in (0,.2,.4,.6,.8,1)])
    return out+[pts[-1]]
def box(x,y,z,w,d,h,ma,edge=.04):
    e=min(edge,w*.2,d*.2,h*.26);rings=[]
    for dz,s in [(0,e),(e,0),(h-e,0),(h,e)]:
        a=w/2-s;b=d/2-s;k=min(e,a*.4,b*.4)
        rings.append([(x+i,y+j,z+dz) for i,j in [(a-k,b),(-a+k,b),(-a,b-k),(-a,-b+k),(-a+k,-b),(a-k,-b),(a,-b+k),(a,b-k)]])
    skin(rings,ma,False,True)
def lathe(x,y,z,profile,ma,n=24,ys=1):
    skin([[(x+r*cos(TAU*i/n),y+r*ys*sin(TAU*i/n),z+h) for i in range(n)] for r,h in profile],ma,True,True)
def center(y):return .95*sin(y*.121-.6)+.032*y
def height(x,y):return .093*y+.13*sin(y*.15)+.036*(min(4,abs(x-center(y)))/4)**2
def road(y,off,z=0):
    x=center(y)+off;return (x,y,height(x,y)+z)
def Lerp(a,b,t):return tuple((1-t)*x+t*y for x,y in zip(a,b))
# Ground and tightly jointed basalt course. Large mesh batches keep the editable file light.
for y in range(-15,42):
    for a,b in [(-16,-3.6),(-3.6,3.6),(3.6,16)]:face([road(y,a,-.027),road(y,b,-.027),road(y+1,b,-.027),road(y+1,a,-.027)],jointmat)
y=-11
while y<40:
    dy=rng.uniform(.215,.36);x=-4.0+rng.uniform(-.22,0)
    while x<4:
        dx=rng.uniform(.31,.66);w=dx-.023;d=dy-.022;k=rng.uniform(.035,.071);j=rng.uniform(-.009,.011);drift=rng.uniform(-.03,.03)
        outline=[]
        for cx,cy,start in [(w-k,k,-pi/2),(w-k,d-k,0),(k,d-k,pi/2),(k,k,pi)]:
            for seg in range(4):
                angle=start+seg*pi/6;outline.append((cx+k*cos(angle),cy+k*sin(angle)))
        rings=[]
        for zz,shrink in [(-.012,-.004),(.024+j,0),(.045+j,.026)]:
            ring=[]
            for a,b in outline:
                a=(a-w/2)*(1-shrink/w)+w/2;b=(b-d/2)*(1-shrink/d)+d/2
                xx=x+a+sin(y*.14+x*.15)*.038+drift*b/d;yy=y+b+.037*cos(x*.7)
                ring.append(road(yy,xx,zz))
            rings.append(ring)
        stone=rng.choice(slates)
        skin(rings,stone,True,False)
        face(rings[-1],stone);x+=dx
    y+=dy
for side in [-1,1]:
    for i in range(-12,40):
        a=side*3.36;b=side*3.60
        shape=[road(i+.02,a,.125),road(i+.02,b,.125),road(i+.98,b,.125),road(i+.98,a,.125)]
        skin([[(x,y,z-.13) for x,y,z in shape],shape],pale,False,True)
    for i in range(50):
        y=rng.uniform(-5,32);x=side*rng.uniform(1.9,3.17);n=18;rr=rng.uniform(.11,.53)
        face([road(y+rr*1.48*sin(t*TAU/n),x+rr*.57*cos(t*TAU/n)*rng.uniform(.84,1.08),.051) for t in range(n)],puddle)
def makehouse(side,y,w,floors,idx,damage=False):
    global G
    G=('10 West' if side<0 else '20 East')+' / '+str(idx+1)
    setback=rng.uniform(3.44,3.94);fac=center(y)+side*setback
    z0=height(fac,y)-.15
    house_specs.append((side,y,w,fac,z0))
    def P(u,q,z):return (fac+side*(q+.045*u),y+u,z0+z)
    def Q(pts,ma):face([P(*p) for p in pts],ma)
    def line(pts,r,ma,n=8):tube([P(*p) for p in pts],r,ma,n)
    def band(a,b,q,z,h,depth,ma):
        # Fascias, plinth, piers and trim have separate returning faces. Stagger the
        # ends by their actual projection, including the lower and roof courses.
        lip=.0017+.0043*min(1,abs(q))+.0009*min(1,depth)+.0004*abs(sin(z*1.17))
        if abs(a+w/2)<.00001:a-=lip
        if abs(b-w/2)<.00001:b+=lip
        rr=[P(a,q,z),P(b,q,z),P(b,q+depth,z),P(a,q+depth,z)]
        skin([rr,[(x,y,z+h) for x,y,z in rr]],ma,False,True)
    ma=plaster[idx%4] if (idx+int(side>0))%4!=2 else plum
    H=floors*2.79+.16;D=4.75; floorh=2.79
    Q([(-w/2,D,0),(w/2,D,0),(w/2,D,H),(-w/2,D,H)],ma)
    for sideu in [-1,1]:
        u=sideu*w/2
        # The 14 mm end coating returns from pavement to eave. It sits outboard
        # of the several bearing and trim layers, preventing coplanar end faces.
        eu=u+sideu*.014
        end=[(eu,-.014,-.52),(eu,D,-.52),(eu,D,H),(eu,-.014,H)]
        Q(end[::-1] if sideu*side>0 else end,ma)
        line([(u,-.13,.18),(u,-.13,H+.12)],.092,pale if ma==plum else oxide,10)
    band(-w/2,w/2,-.16,-.48,1.03,.82,brick[idx%3])
    band(-w/2,w/2,-.23,.46,.17,.48,pale)
    nb=3 if w>5.7 else 2; bw=w/nb
    for story in range(floors):
        bottom=.18+story*floorh
        for bay in range(nb):
            u=-w/2+bw*(bay+.5);winw=bw*rng.uniform(.60,.74);rad=winw/2
            door=story==0 and bay==(idx+int(side>0))%nb; sill=bottom+(.08 if door else .58);shoulder=bottom+1.84; rise=rng.uniform(.40,.68)
            left=u-bw/2;right=u+bw/2;top=bottom+floorh+.01
            if damage and bay==1 and story<2:
                band(left,right, .42,bottom,floorh,.32,brick[2])
                # Exposed brick backs and an irregular scalloped area of surviving plaster.
                local_rng=random.Random(SEED+story*31)
                for r in range(13):
                    b=left-.29*(r%2)
                    for j in range(6):
                        b2=min(right,b+local_rng.uniform(.37,.57));a=max(left,b)
                        if b2>a+.035:
                            lo=bottom+r*.214; hh=.191+local_rng.uniform(-.015,.01)
                            offset=local_rng.uniform(.13,.29);k=min(.045,(b2-a)*.16)
                            poly=[(a+.012,lo+.023),(a+k,lo+.003),(b2-k*.6,lo+.008),(b2-.009,lo+k),(b2-k,lo+hh),(a+k,lo+hh+.007),(a+.01,lo+hh-k)]
                            rr=[P(i,offset,v) for i,v in poly];ss=[P(i,.43,v) for i,v in poly];skin([rr,ss],brick[(r+j)%3],False,True)
                        b=b2
                for sgn,edge_u in [(1,left),(-1,right)]:
                    last_u=edge_u
                    for j in range(13):
                        lo=bottom+j*floorh/13;hi=lo+floorh/13
                        now=edge_u+sgn*(.10+.11*sin(j*1.71+story*3)+.09*cos(j*.46))
                        Q([(edge_u,0,lo),(last_u,-.008,lo),(now,-.008,hi),(edge_u,0,hi)],ma)
                        Q([(last_u,-.008,lo),(last_u+sgn*.042,.07,lo),(now+sgn*.038,.07,hi),(now,-.008,hi)],pale)
                        Q([(last_u+sgn*.042,.07,lo),(last_u+sgn*.05,.16,lo),(now+sgn*.05,.16,hi),(now+sgn*.038,.07,hi)],brick[0])
                        last_u=now
                continue
            # The arch is an actual aperture with reveal all the way to the recessed glazing.
            for a,b in [(left,u-rad),(u+rad,right)]:band(a,b,0,bottom,top-bottom,.36,ma)
            if sill>bottom:band(u-rad,u+rad,0,bottom,sill-bottom,.34,ma)
            path=[(u-rad*cos(pi*j/14),shoulder+rise*sin(pi*j/14)) for j in range(15)]
            for (a,za),(b,zb) in zip(path,path[1:]):
                Q([(a,0,za),(b,0,zb),(b,0,top),(a,0,top)],ma)
                Q([(a,0,za),(a,.28,za),(b,.28,zb),(b,0,zb)],pale)
            for a in [u-rad,u+rad]:
                Q([(a,0,sill),(a,.28,sill),(a,.28,shoulder),(a,0,shoulder)],pale)
            perimeter=[(u-rad,sill)]+path+[(u+rad,sill)]
            warm_window=(story==0 and (bay+idx*2+int(side>0))%5==3)
            Q([(v,.26,z) for v,z in perimeter],inside if door else glass[(idx+bay+story)%5])
            if not door:
                Q([(v,.78,z) for v,z in perimeter],litinside if warm_window else inside)
                if warm_window:
                    for ll in [-.46,.39]:
                        line([(u+ll*rad,.63,sill+.28),(u+ll*rad,.63,shoulder+.09)],.022,dark)
                    Q([(u-rad*.8,.70,sill+.18),(u+rad*.8,.70,sill+.18),(u+rad*.8,.70,sill+.28),(u-rad*.8,.70,sill+.28)],warm)
            # Archivolts are separately bedded stones with small joints and individual cut faces.
            if story==0 or (idx+bay)%3==0:
                for j in range(11):
                    a=(j+.045)*pi/11;b=(j+.955)*pi/11;outer=.118 if story==0 else .083
                    coords=[(u-rad*cos(a),shoulder+rise*sin(a)),(u-rad*cos(b),shoulder+rise*sin(b)),(u-(rad+outer)*cos(b),shoulder+(rise+outer*1.3)*sin(b)),(u-(rad+outer)*cos(a),shoulder+(rise+outer*1.3)*sin(a))]
                    skin([[P(v,q,z) for v,z in coords] for q in (-.071,-.008)],granite[(j+idx)%4],False,True)
                for sgn in [-1,1]:
                    for n in range(5):
                        hh=(shoulder-sill)/5
                        a=u+sgn*rad;b=a+sgn*.13
                        band(min(a,b),max(a,b),-.063,sill+hh*n+.005,hh-.015,.10,granite[(n+idx+bay)%4])
            line([(v,-.046,z) for v,z in perimeter],.077 if story==0 else .057,oxide if ma!=plum else pale,10)
            line([(v,.203,z) for v,z in perimeter],.029,fresh,8)
            for offs in [-.42,.0,.42]:
                xx=u+rad*offs;upper=shoulder+rise*sqrt(1-offs*offs)
                line([(xx,.205,sill),(xx,.205,upper)],.027,plum,8)
            line([(u-rad,.205,shoulder-.10),(u+rad,.205,shoulder-.10)],.04,plum,8)
            if door:
                for n in range(4):
                    band(u-rad+.04,u+rad-.04,.17,sill+.22+n*.24,.044,.075,oxide)
                line([(u+.18,.05,sill+.76),(u+.18,.05,sill+1.03)],.036,fresh)
                band(u-rad-.11,u+rad+.11,-.33,sill-.12,.12,.65,pale)
            else:
                band(u-rad-.11,u+rad+.11,-.17,sill-.085,.12,.48,pale)
            if story==0 and idx%2==0 and not door:
                for a in [-1,1]:
                    line([(u+a*.26,-.10,sill-.33),(u+a*.26,-.34,sill-.12),(u+a*.26,-.10,sill-.05)],.03,dark)
        band(-w/2,w/2,-.13,bottom+floorh-.075,.12,.48,pale if ma==plum else oxide)
    # A folded, raised, asymmetrical metal roof with standing seams.
    prof=[(-.30,H+.10),(-.14,H+.28),(.16,H+.30),(1.16,H+1.31),(2.19,H+1.89+.15*sin(idx)),(2.65,H+1.81),(D+.27,H+.13)]
    for (a,h),(b,k) in zip(prof,prof[1:]):
        Q([(-w/2-.15,a,h),(w/2+.15,a,h),(w/2+.15,b,k),(-w/2-.15,b,k)],roofm)
    for uu in [-w/2,w/2]:
        Q([(uu,q,z) for q,z in prof]+[(uu,D+.27,H-.025),(uu,-.30,H-.025)],plum if ma==plum else plaster[(idx+1)%4])
        line([(uu,q,h+.028) for q,h in prof],.055,oxide,8)
    for j in range(10):
        u=-w/2+w*j/9;line([(u,q,z+.023) for q,z in prof],.024,oxide,6)
    line([(-w/2-.20,-.28,H+.12),(w/2+.20,-.28,H+.12)],.12,oxide,12)
    for uu in [-w*.40,-w*.20,0,w*.20,w*.40]:
        line([(uu,-.025,H-.44),(uu,-.16,H-.31),(uu,-.26,H-.08),(uu,-.28,H+.08)],.047,oxide,9)
        line([(uu+.07,-.025,H-.38),(uu+.07,-.095,H-.24),(uu+.07,-.17,H-.19),(uu+.07,-.24,H-.17)],.023,fresh,7)
    # Bulged bay, ribbed shell and a projecting copper scupper.
    if idx%4!=3:
        u=(-.20 if idx%2 else .15)*w;oz=2.88 if floors>=2 else 1.2; rr=min(.95,bw*.50)
        def ring(a,r,zz):return P(u+r*cos(a),-.03-r*.79*sin(a),oz+zz)
        prof=[(.73,0),(.96,.17),(1,.37),(1.10,.90),(1.05,1.62),(.90,1.88),(.72,2.06),(.0,2.40)]
        for i in range(14):
            a=pi*i/14;b=pi*(i+1)/14
            for j,((r,h),(r2,h2)) in enumerate(zip(prof,prof[1:])):
                face([ring(a,r*rr,h),ring(b,r*rr,h),ring(b,r2*rr,h2),ring(a,r2*rr,h2)],oxide if j<2 or j>=5 else glass[(idx+i//3)%5])
            if i%2==0:tube([ring(a,r*rr,h) for r,h in prof],.038,oxide)
        for rad,h in [prof[1],prof[2],prof[4],prof[5]]:
            tube([ring(pi*i/24,rad*rr,h) for i in range(25)],.049,fresh if h<.3 else oxide,10)
        # The original shell started with an open outline. A cast half-round sole closes
        # the bottom and beds on two piers at the same survey datum.
        foot0=[ring(pi*i/36,rr*.75,-.04) for i in range(37)]
        foot1=[ring(pi*i/36,rr*.78,.024) for i in range(37)]
        skin([foot0,foot1],orielfoot,False,True)
        for du in [-.39,.39]:
            line([(u+du,.11,oz-.62),(u+du,-.40,oz-.22),(u+du,-.48,oz-.121)],.079,oxide,14)
            band(u+du-.155,u+du+.155,-.57,oz-.12,.080,.79,bearing)
    if damage:
        # Live mains anchored across the exposed brick bay; alternating patinated sections.
        for k in range(11):
            off=-1.6+k*.31;radius=[.068,.045,.105,.038,.075,.13,.048,.082,.045,.066,.041][k];q=-.19-(k%3)*.11
            low=.39+(k%4)*.16; run=1.06+(k%5)*.38; upper=4.6+(k%4)*.26
            path=[(off,q,low),(off,q,run),(off+(.28 if k%2 else -.24),q,run+.28),(off+(.28 if k%2 else -.24),q,upper),(off+.13,q,upper+.31),(off+.13,.35,upper+.31)]
            pts=rounded([P(*p) for p in path],.21);tube(pts,radius,copper if k%3 else oxide,12)
            for zz in [run*.73,upper-.41]:
                uu=off if zz<run else path[2][0]
                line([(uu,q,zz-.052),(uu,q,zz+.052)],radius*1.40,fresh if k%3 else dark,12)
                line([(uu-.12,.06,zz),(uu-.12,q-.025,zz),(uu+.12,q-.025,zz),(uu+.12,.06,zz)],.021,dark)
        for k in range(4):
            zz=1.03+.63*k
            rad=.048 if k%2 else .077; start=-w*.42+.12*(k%2); end=w*.40-.18*(k%3)
            path=[(start,.18,zz),(start,-.67,zz),(-.42,-.67,zz),(.15,-.67,zz+.29),(end,-.67,zz+.29),(end,.16,zz+.29)]
            tube(rounded([P(*p) for p in path],.22),rad,oxide if k%2 else copper,12)
            for uu,hh in [(start,zz),(end,zz+.29)]:
                band(uu-rad*2.26,uu+rad*2.26,-.04,hh-rad*2.26,rad*4.52,.67,seatmat)
                line([(uu,-.11,hh),(uu,-.04,hh)],rad*2.2,dark,20)
                for bolt in range(6):
                    a=TAU*bolt/6
                    line([(uu+rad*1.76*cos(a),-.143,hh+rad*1.76*sin(a)),(uu+rad*1.76*cos(a),-.097,hh+rad*1.76*sin(a))],.023,fresh,6)
                Q([(uu-.083,-.021,hh-.07),(uu+.094,-.021,hh-.07),(uu+.028,-.021,hh-.39),(uu+.019,-.021,hh-.63),(uu-.017,-.021,hh-.38)],rust)
        # Handwheel, capillary to a porcelain pressure gauge and four flange studs.
        u=.44;hh=2.64
        line([(u,-.33,hh),(u,-.86,hh)],.112,copper,16)
        line([(u,-.79,hh),(u,-.88,hh)],.20,dark,24)
        wheel=[P(u+.275*cos(TAU*j/48),-.95,hh+.275*sin(TAU*j/48)) for j in range(49)]
        tube(wheel,.043,oxide,10)
        for j in range(6):
            a=TAU*j/6
            line([(u,-.90,hh),(u+.13*cos(a+.3),-.94,hh+.13*sin(a+.3)),(u+.25*cos(a),-.95,hh+.25*sin(a))],.025,fresh,8)
        line([(u,-.86,hh),(u,-.97,hh)],.075,fresh,12)
        gu=-.17; gh=3.44
        tube(rounded([P(u,-.66,hh+.14),P(u,-.55,gh-.29),P(gu,-.55,gh-.20)],.08),.033,copper,8)
        line([(gu,-.46,gh),(gu,-.72,gh)],.239,fresh,36)
        line([(gu,-.721,gh),(gu,-.733,gh)],.203,bone_glaze,36)
        for j in range(12):
            a=pi*(.79+j*.132)
            line([(gu+.147*cos(a),-.744,gh+.147*sin(a)),(gu+.181*cos(a),-.744,gh+.181*sin(a))],.008,plum,6)
        line([(gu+.061,-.753,gh-.036),(gu-.131,-.753,gh+.095)],.014,plum,6)
        for n in range(4):band(-w/2,w/2,-.09,.3+.88*n,.065,.30,dark)
    # Bottles above the sill, a practical token of the local trade.
    if not damage:
        uu=.20*w if idx%2 else -.20*w
        band(uu-.50,uu+.50,-.45,.83,.10,.59,plum)
        for n in range(4):
            x,yy,z=P(uu-.32+.19*n,-.31,.94);s=rng.uniform(.76,1.21)
            lathe(x,yy,z,[(r*s,h*s) for r,h in [(.063,0),(.092,.08),(.091,.19),(.045,.24),(.038,.32),(.048,.34)]],bottle[(n+idx)%4],18)
    # Hand-built metal drain and a swept projecting shop sign.
    u=w/2-.19;line([(u,-.21,H),(u,-.30,H-.15),(u,-.30,.69),(u+.1,-.38,.45),(u+.1,-.62,.32)],.061,oxide,10)
    if idx%2==0:
        u=-w*.28; line([(u,0,2.62),(u,-.98,2.62),(u,-1.1,2.73)],.03,dark)
        line([(u,0,2.29),(u,-.84,2.62)],.033,dark)
        for q in [-.75,-.98]:line([(u,q,2.61),(u,q,2.44)],.014,fresh)
        track=[P(u,-.86+.25*cos(TAU*n/32),2.20+.26*sin(TAU*n/32)) for n in range(33)];tube(track,.038,oxide,8)
        line([(u,-.86,2.40),(u,-.90,2.24),(u,-.99,2.12),(u,-.86,2.04),(u,-.73,2.12),(u,-.82,2.24),(u,-.86,2.40)],.023,fresh)
    if idx in [1,2,4] and ((side<0 and idx!=1) or side>0):
        u=-w*.34; arm=[(u,.13,2.89),(u,-.26,3.02),(u,-.53,3.24),(u,-.70,3.22),(u,-.74,3.04)]
        tube(rounded([P(*p) for p in arm],.14),.043,dark,12)
        x,yy,z=P(u,-.74,2.59)
        lathe(x,yy,z,[(.08,0),(.14,.07),(.16,.22),(.11,.345)],lantern,32)
        lathe(x,yy,z+.324,[(.20,0),(.18,.058),(.095,.11),(.06,.16)],oxide,32)
        lathe(x,yy,z-.045,[(.06,0),(.14,.035),(.162,.086)],dark,28)
        for n in range(6):
            ang=TAU*n/6
            tube([(x+r*cos(ang),yy+r*sin(ang),z+t) for r,t in [(.13,.02),(.166,.12),(.166,.24),(.14,.33)]],.012,dark,10)
        for h in [.10,.25]:
            tube([(x+.165*cos(TAU*j/32),yy+.165*sin(TAU*j/32),z+h) for j in range(33)],.013,dark,8)
        lights_at.append((x,yy,z+.15))
for side in [-1,1]:
    y=-7.9
    for idx in range(7):
        w=[5.8,6.35,6.05,5.8,6.2,6.85,5.4][idx]+(.29 if side>0 and idx%2 else 0)
        yc=y+w/2
        makehouse(side,yc,w,[2,3,2,3,2,3,2][(idx+(side>0))%7],idx,side==-1 and idx==2)
        y+=w+.24+rng.uniform(0,.43)
exec(compile((ROOT/'conservatory.py').read_text('utf8'),str(ROOT/'conservatory.py'),'exec'))

