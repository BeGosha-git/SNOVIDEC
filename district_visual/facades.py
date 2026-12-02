"""Port architecture for D01. Local X frontage, local -Y street, Z-up, metres."""
import json
import math
import random
import zlib
from functools import lru_cache
from pathlib import Path

import bpy
from mathutils import Vector

PALETTE = {
    'stone': (.30,.275,.229), 'limestone': (.60,.542,.419),
    'plaster': (.66,.588,.466), 'plaster_ochre': (.52,.349,.223), 'plaster_sage': (.37,.458,.394),
    'slate': (.103,.134,.144), 'terra': (.396,.184,.111), 'timber': (.197,.108,.061),
    'painted_timber': (.106,.191,.174), 'brass': (.416,.275,.127), 'patina': (.194,.271,.221),
    'enamel': (.118,.240,.240), 'glass': (.096,.145,.15), 'windowlight': (.673,.439,.215),
    'iron': (.086,.095,.093), 'linen': (.467,.416,.307), 'rope': (.319,.233,.144),
    'interior': (.032,.035,.028), 'foliage': (.129,.185,.103), 'brick': (.301,.156,.102)
}
TAU=math.tau


@lru_cache(maxsize=1)
def _survey():
    source=Path(__file__).resolve().parents[1]/'world'/'survey'/'city.json'
    return {b['id']:b for b in json.loads(source.read_text(encoding='utf-8-sig'))['buildings']}


def _material(key):
    m=bpy.data.materials.get(key)
    if m is not None:return m
    m=bpy.data.materials.new(key);m.diffuse_color=(*PALETTE[key],1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*PALETTE[key],1)
    p.inputs['Roughness'].default_value=.27 if key in ('glass','windowlight') else .5 if key in ('patina','iron','brass','enamel') else .85
    if key in ('patina','iron','brass'):p.inputs['Metallic'].default_value=.64
    if key=='glass':p.inputs['Transmission Weight'].default_value=.93;p.inputs['IOR'].default_value=1.51
    if key=='windowlight':
        p.inputs['Emission Color'].default_value=(.83,.49,.23,1);p.inputs['Emission Strength'].default_value=.72
    return m


@lru_cache(maxsize=48)
def _circle(n):
    return tuple((math.cos(i*TAU/n),math.sin(i*TAU/n)) for i in range(n))


class Batch:
    """One building part, sharing one material slot table across all its elements."""
    def __init__(self):
        self.v=[];self.f=[];self.slots=[];self.smooth=[];self.keys={}

    def add(self,mat,vs,fs,smooth=False):
        idx=self.keys.setdefault(mat,len(self.keys));k=len(self.v);self.v.extend(vs)
        for face in fs:
            self.f.append(tuple(i+k for i in face));self.slots.append(idx);self.smooth.append(smooth)

    def solid(self,mat,pts,delta):
        pts=list(pts);n=len(pts);off=Vector(delta)
        normal=(Vector(pts[1])-Vector(pts[0])).cross(Vector(pts[2])-Vector(pts[0]))
        if normal.dot(off)<0:pts.reverse()
        self.add(mat,pts+[tuple(Vector(p)+off) for p in pts],[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)])

    def block(self,mat,f,u,d,z,w,dep,h):
        if min(w,dep,h)<.001:return
        self.solid(mat,[f(u-w/2,d,z),f(u+w/2,d,z),f(u+w/2,d+dep,z),f(u-w/2,d+dep,z)],(0,0,h))

    def pipe(self,mat,points,r,n=12):
        pts=[Vector(p) for p in points];circle=_circle(n)
        if len(pts)<2 or (pts[0]-pts[1]).length<.0001:return
        axis=None;vs=[];fs=[]
        for k,p in enumerate(pts):
            tangent=(pts[min(k+1,len(pts)-1)]-pts[max(0,k-1)]).normalized()
            if axis is None:axis=tangent.cross(Vector((0,0,1)) if abs(tangent.z)<.9 else Vector((0,1,0)))
            axis=(axis-tangent*tangent.dot(axis)).normalized();axis2=tangent.cross(axis)
            vs.extend(tuple(p+r*(a*axis+b*axis2)) for a,b in circle)
            if k:
                fs.extend(((k-1)*n+j,(k-1)*n+(j+1)%n,k*n+(j+1)%n,k*n+j) for j in range(n))
        fs.extend([tuple(reversed(range(n))),tuple(range((len(pts)-1)*n,len(pts)*n))])
        self.add(mat,vs,fs,True)

    def finish(self,name,col,bevel=0):
        if not self.f:return
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(self.v,[],self.f);mesh.update()
        for mat in self.keys:mesh.materials.append(_material(mat))
        mesh.polygons.foreach_set('material_index',self.slots);mesh.polygons.foreach_set('use_smooth',self.smooth)
        ob=bpy.data.objects.new(name,mesh);col.objects.link(ob)
        if bevel:
            mod=ob.modifiers.new('Worn arrises','BEVEL');mod.width=bevel;mod.segments=4;mod.limit_method='ANGLE';mod.angle_limit=.66;mod.harden_normals=True
            n=ob.modifiers.new('Planar faces','WEIGHTED_NORMAL');n.keep_sharp=True


def _front(u,d,z):return (u,d,z)


def _frame(side,w,d):
    if side==0:return lambda u,n,z:(u,-d/2+n,z)
    if side==1:return lambda u,n,z:(w/2-n,u,z)
    if side==2:return lambda u,n,z:(-u,d/2-n,z)
    return lambda u,n,z:(-w/2+n,-u,z)


def _role(s):
    s=s.casefold()
    for term,kind in [('насос','pump'),('аптек','apothecary'),('пекар','bake'),('прач','wash'),('красиль','dye'),
        ('парус','rope'),('канат','rope'),('ткац','weave'),('слесар','metal'),('медниц','copper'),('столяр','joiner'),
        ('перепл','bindery'),('тракт','inn'),('школ','school'),('рынок','market'),('склад','store'),('служеб','office')]:
        if term in s:return kind
    return 'home'


def _arch(f,u,base,spring,rx,rz,t,d):
    return f(u+rx*math.cos(t),d,base+spring+rz*math.sin(t))


def _opening(sh,wood,detail,f,wall,u,base,story,bay,ground,door,shape,lit,ruined,depth,rng,market=False):
    lod={'near':2,'mid':1,'far':0}[detail]
    rw=min(bay*(.32 if ground else .266),1.35 if door else 1.03)
    sill=0.04 if door else min(story*.21,.86)
    if ground and not door:sill=min(.74,story*.19)
    if market and not door:sill=min(.53,story*.15)
    z=base+sill;height=story-sill
    rz=rw*(1 if shape==0 else .53 if shape==1 else .24)
    spring=min(height-rz-.22,(height-rz)*(.82 if door else .76))
    spring=max(.32,spring)
    if ruined:spring=min(spring,height-.30)
    if not door:sh.block(wall,f,u,0,base,bay,.32,sill)
    shoulder=bay/2-rw
    for sign in (-1,1):sh.block(wall,f,u+sign*(rw+shoulder/2),0,z,shoulder,.32,height)
    # Continuous upper wall strip, open to the recessed arch, with real inner soffit.
    seg=(38 if lod==2 else 22 if lod==1 else 12)
    vs=[];fs=[]
    for k in range(seg+1):
        t=math.pi*k/seg;a=_arch(f,u,z,spring,rw,rz,t,0);b=_arch(f,u,z,spring,rw,rz,t,depth)
        cap=(min(z+height,z+spring+rz+.15+.18*(k%3)) if ruined else z+height)
        vs.extend([a,b,f(u+rw*math.cos(t),0,cap),f(u+rw*math.cos(t),depth,cap)])
        if k:
            j=k*4;fs.extend([(j-4,j,j+2,j-2),(j-3,j-1,j+3,j+1),(j-4,j-3,j+1,j),(j-2,j+2,j+3,j-1)])
    sh.add(wall,vs,fs)
    for sign in (-1,1):sh.block('stone',f,u+sign*(rw+.038),.29,z,.076,max(.035,depth-.26),spring)
    wood.block('timber' if door else 'stone',f,u,.025,z-.014,2*rw+.09,depth+.09,.066)
    if not door and lod:sh.block('limestone',f,u,-.15,z-.065,2*rw+.29,.53,.09)
    # A deep, dark reveal surrounds each real back plane. Windows share narrow mullions.
    if door and market:
        # The two folded leaves are inside the portal, nearly edge-on from the street.
        wood.block('interior',f,u,depth+.84,z,2*rw+.15,.07,spring+rz+.05)
        for side in (-1,1):
            points=[f(u+side*(rw-.045),.22,z),f(u+side*(rw-.22),depth+.65,z),
                    f(u+side*(rw-.22),depth+.65,z+spring*.96),f(u+side*(rw-.045),.22,z+spring*.96)]
            wood.solid('timber',points,Vector(f(.054,0,0))-Vector(f(0,0,0)))
        wood.block('stone',f,u,.02,z-.015,2*rw+.12,depth+1,.069)
    elif door or ruined:
        wood.block('timber',f,u,depth,z+.015,2*rw+.025,.085,spring+rz-.028)
    else:
        _window_well(wood,f,u,z,rw,spring,rz,depth,lit,profile=detail,shop=market)
        if market:_market_counter(wood,f,u,z,rw,depth,int(abs(u)*5))
    if ruined:
        for k in range(3 if lod else 2):
            t=(k-1)*.26
            a=f(u-rw*.85,depth-.075,z+spring*(.22+k*.18));b=f(u+rw*.83,depth-.075,z+spring*(.53+k*.16)+t)
            wood.pipe('timber',[a,b],.058,5)
    elif door:
        if lod and not market:
            for k in range(1,7):
                x=(k/7*2-1)*rw
                wood.block('iron' if k==3 else 'painted_timber',f,u+x,depth-.03,z+.03,.018,.035,spring+rz*math.sqrt(max(0,1-(x/rw)**2))-.05)
            for v in (.21,.67):wood.block('iron',f,u,depth-.06,z+spring*v,rw*1.75,.045,.047)
            wood.pipe('brass',[f(u+.43*rw,depth-.085,z+spring*.53),f(u+.60*rw,depth-.085,z+spring*.53)],.023,10)
    elif not market:
        for k in (0,) if lod!=2 else (-.49,0,.49):
            wood.block('painted_timber',f,u+k*rw,depth-.06,z+.044,.049,.094,spring+rz*math.sqrt(1-k*k)-.05)
        wood.block('painted_timber',f,u,depth-.065,z+spring*.77,2*rw,.105,.059)
        if lod==2 and rw>.42:
            wood.block('timber',f,u,depth-.054,z+spring+.015,2*rw,.078,.048)
    if lod:
        count=11 if door else 7
        for k in range(count):
            aa=math.pi*(k+.035)/count;bb=math.pi*(k+.967)/count
            width=(.18 if door else .108)*(1.3 if k==count//2 else 1)
            backing=-.078-(.036 if door and k==count//2 else 0)
            vv=[];ff=[]
            for j in range(4 if lod==2 else 2):
                t=aa+(bb-aa)*j/(3 if lod==2 else 1)
                vv.extend([_arch(f,u,z,spring,rw,rz,t,backing),_arch(f,u,z,spring,rw+width,rz+width,t,backing),_arch(f,u,z,spring,rw,rz,t,.015),_arch(f,u,z,spring,rw+width,rz+width,t,.015)])
                if j:
                    q=j*4;ff.extend([(q-4,q-3,q+1,q),(q-2,q,q-4),(q-2,q+2,q),(q-3,q-1,q+3,q+1)])
            n=len(vv);ff.extend([(0,2,3,1),(n-4,n-3,n-1,n-2)])
            sh.add('limestone' if k%4 else 'stone',vv,ff)
        for sign in (-1,1):
            if door:
                for j in range(4):sh.block('stone' if j%3 else 'limestone',f,u+sign*(rw+.074),-.075,z+j*spring/4,.148,.19,spring/4-.012)
            else:sh.block('limestone',f,u+sign*(rw+.036),-.046,z,.072,.11,spring)


def _roof(sh,trim,w,d,eave,h,roof,ruin,lod,rng):
    rise=h-eave;ext=.17;w2=w/2+ext;d2=d/2+ext
    levels=((-d2,eave),(-d*.31,eave+rise*.66),(0,h),(d*.31,eave+rise*.66),(d2,eave)) if roof=='mansard' else ((-d2,eave),(0,h),(d2,eave))
    n=8 if lod=='far' else 16
    def pt(t,q):
        y,z=levels[q];hip=roof=='hip'
        length=w2-(min(w,d)*.23 if hip else 0)*(1-abs(y/d2))
        return (-length+2*length*t,y,z)
    surface='slate' if roof in ('mansard','industrial_glass') or rng.random()<.51 else 'terra'
    for i in range(n):
        for j in range(len(levels)-1):
            damaged=ruin and .68<i/n<.92 and j==0
            a,b,c,dd=pt(i/n,j),pt((i+1)/n,j),pt((i+1)/n,j+1),pt(i/n,j+1)
            if damaged:
                if lod!='far':trim.pipe('timber',[a,dd],.052,6)
                continue
            mat='glass' if roof=='industrial_glass' and 0<i<n-1 and i%4 else surface
            sh.solid(mat,[a,b,c,dd],(0,0,-.10))
            if roof=='industrial_glass' or (lod=='near' and i%2==0):
                trim.pipe('iron' if roof=='industrial_glass' else surface,[a,dd],.031,8)
    for sign in (-1,1):
        outline=[pt(0 if sign==-1 else 1,k) for k in range(len(levels))]
        if roof=='hip':
            sh.solid(surface,[outline[0],outline[1],outline[-1]],(0,0,-.09))
        else:
            sh.solid('plaster',outline+[(sign*(w/2+ext),d2,eave-.10),(sign*(w/2+ext),-d2,eave-.10)],(-sign*.12,0,0))
    if lod!='far':
        top=len(levels)//2
        trim.pipe(surface,[pt(0,top),pt(1,top)],.085,14)
        # Courses follow the real pitches, with a break over an open rafter bay.
        for j in range(len(levels)-1):
            a,b,c,e=Vector(pt(0,j)),Vector(pt(0,j+1)),Vector(pt(1,j)),Vector(pt(1,j+1))
            steps=min(14,max(3,int((a-b).length/.43)))
            for row in range(1,steps):
                t=row/steps;l=a.lerp(b,t);r=c.lerp(e,t)
                if ruin and j==0:
                    for p,q in ((l,l.lerp(r,.68)),(l.lerp(r,.94),r)):trim.pipe(surface,[p,q],.017,7)
                else:trim.pipe(surface,[l,r],.017,7)


def _service(items,f,u,z,span,role,level,rng):
    """Street evidence belongs to the trade conducted behind this particular entrance."""
    if role in ('metal','copper','pump'):
        h=z+.94;rad=.12 if role=='pump' else .075
        pts=[f(u-span/2,-.16,h),f(u+span*.17,-.16,h),f(u+span*.25,-.16,h+.07),
             f(u+span*.28,-.16,h+.18),f(u+span*.28,-.16,h+.65),f(u+span*.28,.15,h+.65)]
        items.pipe('patina',pts,rad,20)
        for a in (-.38,-.14,.09):
            uc=u+a*span;items.pipe('brass',[f(uc-.026,-.16,h),f(uc+.026,-.16,h)],rad*1.44,20)
            items.pipe('iron',[f(uc,.05,h-.08),f(uc,-.16,h-.08)],.025,8)
        if level=='near':
            c=u-.21*span
            circ=[f(c+.23*math.cos(j*TAU/32),-.33,h+.23*math.sin(j*TAU/32)) for j in range(33)]
            items.pipe('iron',circ,.028,12)
            for a,b in _circle(5):items.pipe('brass',[f(c,-.33,h),f(c+.22*a,-.33,h+.22*b)],.019,8)
    elif role in ('weave','dye','wash','rope'):
        v=z+2.25
        items.pipe('iron',[f(u-span*.46,-.21,v),f(u+span*.46,-.21,v)],.027,10)
        for j in range(5 if role=='rope' else 3):
            left=u-span*.42+j*span*(.17 if role=='rope' else .29)
            if role=='rope':
                pts=[f(left+.115*math.cos(t*TAU/32),-.22,v-.39+.37*math.sin(t*TAU/32)) for t in range(33)]
                items.pipe('rope',pts,.024,8)
            else:
                vs=[];fs=[];hang=(.59,.82,.71)[j]
                for t in range(13):
                    for k in range(3):
                        frac=k/2
                        vs.append(f(left+span*.21*t/12,-.23-.036*math.sin(t*.89)*frac,v-frac*hang-.045*math.sin(t*math.pi/12)))
                    if t:
                        q=t*3;fs.extend([(q-3,q,q+1,q-2),(q-2,q+1,q+2,q-1)])
                items.add('linen' if role!='dye' or j==1 else 'painted_timber',vs,fs,True)
    elif role in ('apothecary','inn','school','bindery','bake'):
        # Hinged painted trade board, on a physically braced projecting arm.
        c=u;zh=z+2.18
        items.pipe('iron',[f(c,.065,zh+.53),f(c,-.65,zh+.53)],.028,10)
        items.pipe('iron',[f(c,0,zh+.21),f(c,-.46,zh+.53)],.023,10)
        for k in (-.13,.13):items.pipe('iron',[f(c,-.38+k,zh+.51),f(c,-.38+k,zh+.33)],.014,8)
        p=[f(c-.034,-.68,zh+.29),f(c-.034,-.08,zh+.29),f(c-.034,-.08,zh+.045),f(c-.034,-.19,zh-.065),f(c-.034,-.55,zh-.065),f(c-.034,-.68,zh+.045)]
        dx=Vector(f(c+.034,0,0))-Vector(f(c-.034,0,0))
        items.solid('enamel' if role in ('apothecary','school') else 'timber',p,dx)
        if level=='near':
            for sg in (-1,1):
                cc=c+sg*.041
                if role=='apothecary':
                    items.pipe('brass',[f(cc,-.55,zh+.12),f(cc,-.20,zh+.12)],.021,10)
                    items.pipe('brass',[f(cc,-.375,zh-.01),f(cc,-.375,zh+.25)],.021,10)
                else:
                    for i in range(3):items.pipe('brass',[f(cc,-.50+i*.06,zh+.02),f(cc,-.42+i*.06,zh+.21)],.012,8)
    elif role in ('store','market','joiner'):
        h=z+2.45
        for j in (-1,1):
            a=u+j*span*.43;items.pipe('iron',[f(a,.06,h-.44),f(a,-.67,h+.13)],.035)
            items.pipe('timber',[f(a,.04,h+.25),f(a,-.67,h+.13)],.043,8)
        items.block('timber',f,u,-.69,h+.085,span,.71,.088)
        if role=='store':
            items.pipe('iron',[f(u,0,h+.76),f(u,-.75,h+.76)],.063)
            items.pipe('rope',[f(u,-.69,h+.70),f(u,-.69,h+.15)],.022)
    else:
        items.block('stone',f,u,-.25,z+.06,span*.64,.32,.13)
        items.block('painted_timber',f,u,-.28,z+.19,span*.67,.29,.054)


def _balcony(items,f,u,z,half,lod):
    reach=.64 if lod=='near' else .42
    items.block('stone',f,u,-reach,z,half*2,reach+.12,.14)
    for sg in (-1,1):
        c=u+sg*(half-.12)
        items.pipe('limestone',[f(c,-.035-.48*t/7,z-.45+.42*(t/7)**1.55) for t in range(8)],.065,10)
        items.pipe('iron',[f(u+sg*(half-.035),-.03,z+.78),f(u+sg*(half-.035),-reach+.025,z+.78)],.026,10)
    count=11 if lod=='near' else 7
    for j in range(count):
        c=u-half+.04+(2*half-.08)*j/(count-1)
        items.pipe('iron',[f(c,-reach+.03-.054*math.sin(jj*math.pi/6),z+.13+.65*jj/6) for jj in range(7)],.016,8)
    for v in (.21,.77):items.pipe('iron',[f(u-half,-reach+.03,z+v),f(u+half,-reach+.03,z+v)],.025,10)


def _wall_drain(items,f,u,eave,level):
    end=-.015
    nodes=[f(u,-.18,eave-.04),f(u,-.18,end+.25)]
    for k in range(1,12):
        a=k*math.pi/22;nodes.append(f(u-.20*(1-math.cos(a)),-.18,end+.25-.20*math.sin(a)))
    nodes.extend([f(u-.28,-.20,end+.046),f(u-.31,-.28,end+.029)])
    items.pipe('patina',nodes,.078 if level=='near' else .063,32 if level=='near' else 18)
    items.block('stone',f,u-.31,-.30,-.058,.35,.39,.064)
    for j in range(7):items.block('iron',f,u-.445+j*.045,-.32,-.001,.016,.25,.015)
    for i in range(max(1,int(eave/2.65))):
        z=1.09+i*2.6
        if z>=eave-.3:continue
        items.pipe('iron',[f(u,-.18,z-.032),f(u,-.18,z+.032)],.092,12)
        items.pipe('iron',[f(u,.04,z),f(u,-.18,z)],.023,8)


def build_facade(building_id,role,width,depth,height,seed=0,detail='near'):
    """Return an unlinked collection suitable for a Blender collection instance at the lot centre."""
    if detail not in ('near','mid','far'):raise ValueError(f'Unsupported facade detail: {detail}')
    if min(width,depth,height)<=0:raise ValueError(f'Invalid building dimensions for {building_id}')
    seed_int=zlib.crc32((str(building_id)+'|'+str(seed)).encode())
    rng=random.Random(seed_int)
    name='D01_Facade_'+str(building_id)+'_'+detail
    prior=bpy.data.collections.get(name)
    if prior:
        args=(str(role),float(width),float(depth),float(height),str(seed))
        if tuple(prior.get('recipe_arguments',()))==tuple(str(i) for i in args):return prior
        name+='_'+str(seed_int)
    entry=_survey().get(str(building_id),{})
    use=_role(str(role or entry.get('kind_ru','жилой дом')))
    w,d,h=map(float,(width,depth,height));cornice=min(.22,h*.035)
    roof=entry.get('roof_type') or ('hip','gable','mansard')[seed_int%3]
    rise=min(h*.33,max(.45,min(entry.get('roof_rise_m',h*.23),min(w,d)*.59)))
    eave=h-rise
    floor_count=max(1,min(5,int(entry.get('above_ground_floors') or round(eave/3.08))))
    while floor_count>1 and eave/floor_count<2.24:floor_count-=1
    state=entry.get('state','maintained')
    ruin=state in ('structural_ruin','ruin_pipe_hybrid')
    pipework=state in ('pipe_engulfed','ruin_pipe_hybrid')
    wall=rng.choice(('plaster','plaster','plaster_sage','plaster_ochre'))
    col=bpy.data.collections.new(name);col.use_fake_user=True;col.instance_offset=(0,0,0)
    col['address_id']=str(building_id);col['function']=str(role);col['state']=state;col['roof_type']=roof;col['detail']=detail
    col['recipe_arguments']=[str(i) for i in (str(role),w,d,h,str(seed))]
    sh=Batch();join=Batch();items=Batch();step=eave/floor_count
    marker=seed_int%17
    for side in range(4):
        f=_frame(side,w,d);span=d if side in (1,3) else w
        # LOD reduces distant fenestration density and trim, never the basic recess.
        profile=detail
        if side!=0:profile='mid' if detail=='near' and side in (1,3) else 'far'
        cols=max(1,min(7 if side==0 else 5,round(span/(3.02 if side==0 else 3.8))))
        if profile=='far':cols=max(1,min(cols,4))
        b=span/cols;door_idx=(cols//2 if use in ('market','pump','school','office','store') else seed_int%cols)
        for fl in range(floor_count):
            z=step*fl
            for j in range(cols):
                u=-span/2+b*(j+.5)
                door=fl==0 and side==0 and door_idx==j
                shape=(0 if door or use in ('bake','market','school','apothecary') and fl==0 else 1 if (marker+side+fl)%3 else 2)
                is_broken=ruin and ((side==0 and fl==floor_count-1 and j==cols-1) or (side==2 and fl==0 and j==0))
                lit=not is_broken and (seed_int+j*5+side*17+fl*7)%11<3
                dep=min(.72,max(.25,min(w,d)*.08))*(1.08 if door else .88)
                market=use=='market' and side==0 and fl==0
                if market:dep=max(dep,.69)
                _opening(sh,join,profile,f,wall,u,z,step,b,fl==0,door,shape,lit,is_broken,dep,rng,market)
                if profile=='near' and not door and fl and step>2.35 and b>1.55 and (j+fl+marker)%4==0:
                    _balcony(items,f,u,z+min(step*.2,.72)-.21,min(b*.44,1.03),profile)
                if profile=='near' and not door and fl and b>2.1 and (j+marker+fl)%5==0:
                    rw=min(b*.266,1.03);ss=z+min(step*.21,.86)
                    for sign in (-1,1):
                        uu=u+sign*(rw+.25)
                        items.block('painted_timber',f,uu,-.115,ss,.40,.08,step*.48)
                        for k in range(7):items.block('painted_timber',f,uu,-.145,ss+.10+k*step*.052,.34,.10,.039)
                if door and building_id=='B00050' and side==0:
                    plaque,dimensions=_market_letterboard(items,f,u,step,b)
                    col['sign_caption']='КРЫТЫЙ РЫНОК'
                    col['sign_center_local_m']=plaque;col['sign_width_height_m']=dimensions
                if door and profile=='near' and use in ('bake','inn','market','apothecary','bindery') and b>1.55:
                    _shop_canvas(items,f,u,min(b*.89,2.72),min(step*.90,2.88),'linen')
                if is_broken and side==0 and profile!='far':
                    _masonry_breach(sh,items,f,u+b*.29,z+step*.66,min(b*.42,1.35),step*.31)
                if door and profile!='far' and use not in ('market','metal','copper','pump'):
                    _service(items,f,u+(-1 if j==cols-1 else 1)*b*.41,0,min(b*.72,1.44),use,profile,rng)
                if profile!='far' and fl==0 and side==0 and use in ('metal','copper','pump'):
                    if not door and j==(door_idx+1)%cols:
                        _service(items,f,u,0,min(b*.74,1.54),use,profile,rng)
                    elif door and cols==1:
                        outer=b/2-min(b*.32,1.35)-.21
                        if outer>.43:_service(items,f,u+b/2-outer*.5-.04,0,outer*.75,use,profile,rng)
                if fl==0 and not door and profile=='near' and use in ('wash','dye','weave','rope') and j==0:
                    _service(items,f,u,0,min(b*.76,2.5),use,profile,rng)
            if fl and profile!='far':
                sh.block('stone',f,0,-.074,z-.054,span+.035,.20,.095)
        for k in range(2 if profile=='far' else 3):
            dz=eave-cornice+(k/3)*cornice
            sh.block('limestone' if k!=0 else 'stone',f,0,-.066-k*.055,dz,span+.084+k*.062,.27+k*.044,cornice*.42)
        if side==0 and detail!='far':
            _wall_drain(items,f,span/2-.22,eave,detail)
            if pipework:
                _pipe_segments(items,f,span,b,door_idx,min(step*.48,1.32) if use!='market' else .24)
    _roof(sh,items,w,d,eave,h,roof,ruin,detail,rng)
    if ruin:
        # Fragmented covering reveals a structural timber deck rather than a hollow sky wedge.
        sh.block('timber',_front,0,-d/2+.12,eave-.21,w-.16,d-.24,.10)
    if detail!='far':
        # Stack on the lower part of the pitch. Its cap stays within the canonical height.
        cw=min(.76,w*.15);cx=(rng.random()-.5)*w*.62;cy=-d*.30
        z=eave+rise*.19;stack_h=min(rise*.64,max(.48,rise*.37))
        sh.block('brick' if marker%3 else 'stone',_front,cx,cy,z,cw,cw*.83,stack_h)
        for j in range(2):sh.block('stone',_front,cx,cy-.04-j*.015,z+stack_h-.14+j*.085,cw+.09+j*.03,cw*.83+.09+j*.03,.076)
    if use in ('pump','copper','metal','dye','bake') and rise>.9:
        # Industrial vent rises out of the low front pitch. Extend below the roof skin.
        for k in range(2 if use in ('pump','dye') else 1):
            vz=eave+rise*.18
            _industrial_stack(items,_front,w*(.21-.12*k),-d*.34,vz,eave+rise*(.82-.18*k),min(.16,d*.032),'patina' if use=='copper' else 'iron',detail)
    if use in ('pump','copper','market','school') and detail!='far':
        ff=_frame(0,w,d);u=-w*.30;z=eave-.54
        items.pipe('iron',[ff(u,.02,z),ff(u,-.46,z),ff(u,-.53,z-.09)],.025,12)
        items.block('windowlight',ff,u,-.61,z-.38,.16,.17,.22)
        items.block('brass',ff,u,-.65,z-.17,.23,.23,.05)
        items.block('iron',ff,u,-.65,z-.42,.21,.21,.046)
    # Each house has at most three draw-object groups regardless of the number of openings.
    sh.finish(name+'_Masonry',col,.018 if detail=='near' else .009 if detail=='mid' else 0)
    join.finish(name+'_Reveals',col,.006 if detail=='near' else 0)
    items.finish(name+'_Hardware',col)
    col['mesh_objects']=len(col.objects);col['storeys']=floor_count
    col['source_address']=entry.get('address','')
    return col

def _shop_canvas(items,f,u,span,z,tint):
    """Tied sailcloth with under-edge rail, scalloped valance and two cantilever braces."""
    cols,rows=22,8;v=[];faces=[]
    def point(a,b):
        fold=.039*math.sin(math.pi*b)*math.sin(7*math.pi*a+b)
        sag=.082*math.sin(math.pi*a)*(.3+.7*b)
        return f(u+(a-.5)*span,-.065-.70*b,z-.31*b-sag+fold)
    for j in range(rows+1):
        for i in range(cols+1):
            v.append(point(i/cols,j/rows))
            if i and j:
                a=j*(cols+1)+i;faces.append((a-cols-2,a-cols-1,a,a-1))
    lip=len(v)
    for i in range(cols+1):
        p=Vector(point(i/cols,1));p.z-=.095+.027*(.5-.5*math.cos(8*math.pi*i/cols));v.append(tuple(p))
    faces.extend((rows*(cols+1)+i,rows*(cols+1)+i+1,lip+i+1,lip+i) for i in range(cols))
    original=len(v);v.extend(tuple(Vector(p)-Vector((0,0,.006))) for p in v[:original])
    faces+= [tuple(original+k for k in reversed(face)) for face in faces[:]]
    for sidecol in (0,cols):
        for row in range(rows):
            a=row*(cols+1)+sidecol;b=a+cols+1;faces.append((a,b,b+original,a+original))
    items.add(tint,v,faces,True)
    for side_edge in (.015,.985):
        items.pipe('linen',[point(side_edge,j/18) for j in range(19)],.008,9)
    for jj in (.03,.966):
        items.pipe('linen',[point(i/30,jj) for i in range(31)],.005,8)
    for i in range(5):
        t=i/4
        items.pipe('iron',[f(u+(t-.5)*span,.035,z+.020),point(t,0)],.017,9)
    for t in (0,1):
        items.pipe('iron',[point(t,1),f(u+(t-.5)*span,.04,z-.71)],.024,9)
    items.pipe('timber',[point(k/14,1) for k in range(15)],.023,9)
    items.pipe('rope',[point(k/14,.02) for k in range(15)],.013,8)


def _masonry_breach(sh,items,f,u,z,w,h):
    """Lime and brick behind the missing arch crown; bedding continues under broken edges."""
    sh.block('stone',f,u,.26,z,w,.22,h*.73)
    for row in range(6):
        for j in range(4):
            x=u+(j-1.5)*w*.205+(row%2)*w*.072
            top=.47+.39*(j/3)+.08*math.sin(j*7+row*.25)
            rel=row*.136
            if rel>top:continue
            brickspan=w*.20
            sh.block('stone',f,x,.229,z+rel*h,brickspan+.014,.17,.139*h)
            edges=[f(x-brickspan*.49,.203,z+(rel+.012)*h),f(x+brickspan*.46,.203,z+(rel+.010)*h),
                   f(x+brickspan*.50,.203,z+(rel+.091)*h),f(x+brickspan*.35,.203,z+(rel+.119)*h),
                   f(x-brickspan*.45,.203,z+(rel+.12)*h)]
            sh.solid('brick',edges,Vector(f(0,.104,0))-Vector(f(0,0,0)))


def _industrial_stack(items,f,u,d,z,top,r,material,level):
    n=20 if level=='near' else 12
    items.pipe(material,[f(u,d,z),f(u,d,top)],r,n)
    for frac in (.67,.92):
        h=z+(top-z)*frac
        items.pipe('iron',[f(u,d,h),f(u,d,h+.046)],r+.030,n)
    # Rain cap has an overhanging rounded profile and a black, physically recessed mouth.
    items.pipe('iron',[f(u,d,top-.073),f(u,d,top+.016)],r+.040,n)


def _window_well(batch,f,u,z,r,spring,rise,depth,lit,profile,shop):
    # 4 mm crown glass in a timber sash, with an independent interior and real parallax.
    polygon=[f(u-r,depth,z+.04),f(u+r,depth,z+.04)]
    polygon += [f(u+r*math.cos(i*math.pi/18),depth,z+spring+rise*math.sin(i*math.pi/18)) for i in range(19)]
    offset=Vector(f(0,.004,0))-Vector(f(0,0,0))
    if not shop:
        batch.solid('glass',polygon,offset)
    well=.83 if shop else .58 if profile=='near' else .35
    rear=depth+well
    batch.block('interior',f,u,rear,z-.02,r*2+.16,.09,spring+rise+.10)
    for side in (-1,1):
        batch.block('timber' if shop else 'interior',f,u+side*(r+.034),depth,z-.025,.077,well+.04,spring+rise+.06)
    batch.block('timber',f,u,depth,z-.018,r*2+.10,well+.04,.073)
    batch.block('interior',f,u,depth,z+spring+rise,r*2+.10,well+.04,.062)
    if shop or profile=='far' and not lit:return
    # Short curtain on one side; only a small object inside emits light.
    cloth='linen' if lit else 'painted_timber'
    if lit or profile=='near':
        v=[];ff=[];segments=14 if profile=='near' else 7
        curtainw=r*(.49 if lit else .33)
        for i in range(segments+1):
            t=i/segments;dx=u-r+.025+t*curtainw;fold=.036*math.sin(t*6.5*math.pi)
            v.extend([f(dx,depth+.14+fold,z+spring*(.30+.035*math.cos(t*5))),
                      f(dx,depth+.14+fold,z+spring+rise*.56)])
            if i:ff.append((2*i-2,2*i,2*i+1,2*i-1))
        batch.add(cloth,v,ff,True)
    if lit:
        batch.block('timber',f,u+.25*r,rear-.24,z+spring*.35,r*.72,.27,.053)
        batch.block('brass',f,u+.34*r,rear-.19,z+spring*.35+.054,.10,.10,.13)
        batch.block('windowlight',f,u+.34*r,rear-.19,z+spring*.35+.17,.09,.087,.13)
        batch.block('timber',f,u+.34*r,rear-.197,z+spring*.35+.31,.135,.135,.027)


def _lathed(batch,mat,f,u,d,z,h,r,profile,n=14):
    v=[];faces=[]
    for i,(rad,level) in enumerate(profile):
        for cx,cy in _circle(n):v.append(f(u+r*rad*cx,d+r*rad*cy,z+h*level))
        if i:faces.extend(((i-1)*n+j,(i-1)*n+(j+1)%n,i*n+(j+1)%n,i*n+j) for j in range(n))
    faces.append(tuple(range((len(profile)-1)*n,len(profile)*n)))
    batch.add(mat,v,faces,True)


def _market_counter(batch,f,u,z,r,depth,kind):
    # Stall stays strictly inside its own display bay; the neighbouring arch is walkable.
    w=r*1.84;counter=z+.09
    batch.block('timber',f,u,-.28,counter,w,.71,.106)
    batch.block('painted_timber',f,u,-.25,counter-.22,w*.97,.076,.204)
    for s in (-1,1):
        batch.block('timber',f,u+s*w*.39,-.18,.055,.076,.095,max(.02,counter-.055))
        batch.block('timber',f,u+s*w*.39,.28,.055,.076,.095,max(.02,counter-.055))
        batch.pipe('iron',[f(u+s*w*.39,-.21,counter-.16),f(u+s*w*.39,.17,counter-.48)],.016,8)
    # Narrow tidy trays with raised lips, glazed salt jars and folded cloth.
    surface=counter+.107
    for i in range(3):
        uu=u+w*((i-1)*.30);tw=w*.26
        batch.block('timber',f,uu,-.25,surface,tw,.37,.026)
        for edge in (0,1):batch.block('timber',f,uu,-.25+edge*.345,surface+.025,tw,.024,.047)
        for sign in (-1,1):batch.block('timber',f,uu+sign*tw*.47,-.25,surface+.025,.022,.36,.047)
        if (i+kind)%2:
            for j in (-1,1):
                _lathed(batch,'terra' if j<0 else 'enamel',f,uu+j*tw*.21,-.091,surface+.032,.20 if i!=1 else .28,min(.077,tw*.17),[(.60,0),(.83,.05),(1,.43),(.89,.72),(.54,.82),(.56,.96),(.68,1)],16)
        else:
            for j in range(3):
                batch.block('linen' if j!=1 else 'painted_timber',f,uu+.013*(j%2),-.18+j*.011,surface+.032+j*.029,tw*.80,.195,.027)
    # Dark interior shelving leaves clear silhouettes for the merchandise.
    for k in range(2):
        zz=z+.61+k*.39
        batch.block('timber',f,u,depth+.18,zz,w*.93,.37,.047)
        for j in (-1,0,1):
            _lathed(batch,'terra' if j!=0 else 'enamel',f,u+w*j*.28,depth+.31,zz+.047,.18+k*.035,.071,[(.61,0),(.84,.13),(1,.51),(.58,.79),(.57,1)],12)


def _pipe_segments(items,f,span,bay,door_index,service_height):
    centre=-span/2+bay*(door_index+.5)
    half=min(bay*.32,1.35)
    # Side rails turn directly into masonry outside each jamb. The clear zone includes dressings.
    exclusion=half+.23
    ranges=((-span/2+.12,centre-exclusion),(centre+exclusion,span/2-.24))
    for start,end in ranges:
        if end-start<.31:continue
        items.pipe('patina',[f(start,.04,service_height),f(start,-.08,service_height),
                             f(start+.03,-.14,service_height),f(start+.09,-.17,service_height),
                             f(end-.09,-.17,service_height),f(end-.03,-.14,service_height),
                             f(end,-.08,service_height),f(end,.04,service_height)],.079,20)
        count=max(1,int((end-start)/1.42))
        for j in range(count):
            uu=start+(end-start)*(j+.5)/count
            items.pipe('brass',[f(uu-.032,-.17,service_height),f(uu+.032,-.17,service_height)],.10,18)
            items.pipe('iron',[f(uu,.035,service_height),f(uu,-.17,service_height)],.023,9)


def _market_letterboard(batch,f,u,story,bay):
    """Original outlined capital lettering, fully modelled in the facade's coordinate system."""
    text='КРЫТЫЙ РЫНОК'
    rw=min(bay*.32,1.35);rise=rw
    spring=max(.32,min(story-.04-rise-.22,(story-.04-rise)*.82))
    crown=.04+spring+rise
    underside=max(min(story*.90,2.88)+.11,crown+.075)
    board_height=min(.33,max(.25,story-underside-.105))
    board_width=min(2.55,max(1.30,bay*.91))
    y=-.185;half=board_width/2;hh=board_height;cut=.046
    outline=[(-half+cut,0),(half-cut,0),(half,cut),(half,hh-cut),(half-cut,hh),(-half+cut,hh),(-half,hh-cut),(-half,cut)]
    batch.solid('timber',[f(u+x,y,underside+z) for x,z in outline],Vector(f(0,.058,0))-Vector(f(0,0,0)))
    for sign in (-1,1):
        x=u+sign*(half-.073)
        batch.pipe('iron',[f(x,.045,underside+hh/2),f(x,y-.006,underside+hh/2)],.023,12)
        batch.pipe('brass',[f(x,y,underside+hh/2),f(x,y-.012,underside+hh/2)],.034,16)
        batch.pipe('iron',[f(x-.015,y-.013,underside+hh/2-.004),f(x+.015,y-.013,underside+hh/2+.004)],.003,6)
    # Glyph paths are authored for this sign. All strokes become regular closed mesh faces.
    def oval(cx,cz,rx,rz,a,b,n=15):
        return [(cx+rx*math.cos(a+(b-a)*j/n),cz+rz*math.sin(a+(b-a)*j/n)) for j in range(n+1)]
    bowl=[(0,.49),(.35,.49)]+oval(.35,.745,.265,.255,-math.pi/2,math.pi/2,12)[1:]+[(0,1)]
    lower=[(0,0),(.27,0)]+oval(.27,.29,.25,.29,-math.pi/2,math.pi/2,12)[1:]+[(0,.58)]
    paths={'К':[[(0,0),(0,1)],[(.65,1),(.14,.53),(.68,0)]],
           'Р':[[(0,0),(0,1)],bowl], 'Ы':[[(0,1),(0,0)],lower,[(.78,0),(.78,1)]],
           'Т':[[(0,1),(.70,1)],[(.35,1),(.35,0)]],
           'Й':[[(0,1),(0,0),(.68,1),(.68,0)],[(.15,1.20),(.27,1.11),(.44,1.11),(.56,1.20)]],
           'Н':[[(0,0),(0,1)],[(.67,0),(.67,1)],[(0,.50),(.67,.50)]],
           'О':[oval(.35,.50,.34,.50,0,TAU,26)]}
    advances={key:max(x for path in glyph for x,z in path)+.20 for key,glyph in paths.items()};advances[' ']=.43
    natural=sum(advances[c] for c in text)-.20
    scale=min((board_width-.34)/natural,hh*.62)
    x=-natural*scale/2;baseline=underside+(hh-1.20*scale)/2
    front=y-.009
    for c in text:
        for path in paths.get(c,[]):
            radius=.047*scale;near=[]
            for k,(xx,zz) in enumerate(path):
                a=path[max(0,k-1)];b=path[min(len(path)-1,k+1)]
                vx,vy=b[0]-a[0],b[1]-a[1];length=math.hypot(vx,vy)
                if length<1e-6:vx,vy,length=0,1,1
                dx=-vy/length*radius;dz=vx/length*radius
                near.append((u+x+xx*scale,baseline+zz*scale,dx,dz))
            for a,b in zip(near,near[1:]):
                p0,z0,dx0,dz0=a;p1,z1,dx1,dz1=b
                batch.solid('brass',[f(p0+dx0,front,z0+dz0),f(p1+dx1,front,z1+dz1),f(p1-dx1,front,z1-dz1),f(p0-dx0,front,z0-dz0)],Vector(f(0,.006,0))-Vector(f(0,0,0)))
        x+=advances[c]*scale
    return tuple(f(u,front,underside+hh/2)),(board_width,hh)
