"""D01. Native land, street graph, shore structures and real cadastral addresses. Blender 5.3."""
from pathlib import Path
import json, math, sys, random
from collections import defaultdict, deque, Counter
import bpy
from mathutils import Vector, kdtree

HERE=Path(__file__).resolve().parent
SURVEY=HERE.parent/'world'/'survey'
ORIGIN=(450.0,350.0,0.0)
SEA=0.0
V=Vector

def _local(p):
    return V((p[0]-ORIGIN[0],p[1]-ORIGIN[1],p[2] if len(p)>2 else 0.0))

def _xy(v):
    return V((v.x,v.y,0))

def _right(v):
    return V((v.y,-v.x,0)).normalized()

def _round(v):
    return [round(float(t),5) for t in v]

def _project(p,a,b):
    vec=_xy(b-a);t=max(0,min(1,_xy(p-a).dot(vec)/max(.00001,vec.length_squared)))
    return a.lerp(b,t)

def _inside(p,poly):
    yes=False
    for a,b in zip(poly,poly[1:]+poly[:1]):
        if (a.y>p.y)!=(b.y>p.y) and p.x<(b.x-a.x)*(p.y-a.y)/(b.y-a.y)+a.x:
            yes=not yes
    return yes

def _clearance(p,poly):
    distance=min((_xy(p-_project(p,a,b))).length for a,b in zip(poly,poly[1:]+poly[:1]))
    return -distance if _inside(p,poly) else distance

class _Batch:
    def __init__(self,scene):
        self.scene=scene;self.buffers={};self.cols={}
        palette={'Q_cobble':(.16,.18,.18),'Q_curb':(.35,.33,.28),'Q_steps':(.31,.30,.26),'Q_quay':(.29,.28,.23),'Q_quay_dark':(.18,.20,.19),'Q_plaza':(.30,.29,.24),'Q_terrain':(.19,.22,.16),'Q_mortar':(.19,.18,.15),'Q_water':(.035,.16,.16),'Q_iron':(.085,.11,.10),'Q_wood':(.24,.15,.08),'Q_endgrain':(.17,.12,.07),'Q_reed':(.19,.25,.13),'Q_cobble_light':(.26,.25,.21),'Q_cobble_dark':(.11,.13,.13),'Q_tarnish':(.27,.23,.15)}
        self.materials={}
        for key,col in palette.items():
            m=bpy.data.materials.get(key)
            if m is None:
                m=bpy.data.materials.new(key);m.diffuse_color=(*col,1);m.use_nodes=True
                node=m.node_tree.nodes.get('Principled BSDF');node.inputs['Base Color'].default_value=(*col,1)
                node.inputs['Roughness'].default_value=.13 if key=='Q_water' else .55
                if key in ('Q_iron','Q_tarnish'):node.inputs['Metallic'].default_value=.65
            self.materials[key]=m
    def col(self,group):
        if group not in self.cols:
            c=bpy.data.collections.new(group);self.scene.collection.children.link(c);self.cols[group]=c
        return self.cols[group]
    def mesh(self,group,material,verts,faces):
        key=(group,material)
        if key not in self.buffers:self.buffers[key]=([],[])
        vv,ff=self.buffers[key];i=len(vv);vv.extend(tuple(t) for t in verts);ff.extend(tuple(i+k for k in face) for face in faces)
    def face(self,g,m,pts):self.mesh(g,m,pts,[list(range(len(pts)))])
    def prism(self,g,m,pts,depth):
        self.between(g,m,[p-V((0,0,depth)) for p in pts],pts)
    def between(self,g,m,low,high):
        if len(high)>=3 and (high[1]-high[0]).cross(high[2]-high[0]).z<0:
            low=list(reversed(low));high=list(reversed(high))
        n=len(low);self.mesh(g,m,low+high,[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
    def tube(self,g,m,points,r,n=10):
        pts=[V(p) for p in points];rings=[];old=None
        for i,p in enumerate(pts):
            v=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            u=v.orthogonal().normalized() if old is None else (old-v*old.dot(v)).normalized()
            w=v.cross(u).normalized();old=u
            rings.extend([p+r*(u*math.cos(math.tau*j/n)+w*math.sin(math.tau*j/n)) for j in range(n)])
        faces=[tuple(reversed(range(n))),tuple(range((len(pts)-1)*n,len(pts)*n))]
        faces += [(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(len(pts)-1) for j in range(n)]
        self.mesh(g,m,rings,faces)
    def box(self,g,m,center,width,depth,height,along):
        a=_xy(along).normalized();b=_right(a);p=V(center)
        self.prism(g,m,[p+a*u+b*v for u,v in [(-width/2,-depth/2),(width/2,-depth/2),(width/2,depth/2),(-width/2,depth/2)]],height)
    def flush(self):
        for (g,m),(vv,ff) in self.buffers.items():
            if not vv:continue
            name=g+' / '+m;mesh=bpy.data.meshes.new(name);mesh.from_pydata(vv,[],ff);mesh.materials.append(self.materials[m]);mesh.update()
            if m=='Q_terrain':
                for face in mesh.polygons:face.use_smooth=True
            # Metric UVs also cover vertical quay and foundation faces.
            uv=mesh.uv_layers.new(name='Metric metres');coords=[]
            for face in mesh.polygons:
                normal=face.normal;axis=2 if abs(normal.z)>.6 else (0 if abs(normal.x)>abs(normal.y) else 1)
                ai,bi=[(1,2),(0,2),(0,1)][axis]
                for j in face.vertices:
                    p=vv[j];coords.extend((p[ai],p[bi]))
            uv.data.foreach_set('uv',coords)
            obj=bpy.data.objects.new(name,mesh);self.col(g).objects.link(obj)
        self.buffers.clear()

def _edge_set(streets):
    selected=[]
    for st in streets:
        sid=st['id'];n=int(sid[1:])
        if not (n in (1,2) or 10<=n<=22):continue
        for e in st['segments']:
            if n==2 and e['type']=='courtyard_passage':continue
            selected.append({**e,'street_name':st['name_ru'],'walk':st['design'].get('sidewalk_width_m',.5),'points':[_local(p) for p in e['polyline_xyz']]})
            if 10<=n<=15 and e['b']=='N01_%02d'%(n-10):break
            if n==16 and e['b']=='N01_00':break
    return selected

def _sample(points,s):
    if s<=0:return points[0].copy()
    for a,b in zip(points,points[1:]):
        n=_xy(b-a).length
        if s<=n:return a.lerp(b,s/max(n,.00001))
        s-=n
    return points[-1].copy()

def _fit(h):
    poly=[_local((*p,h['base_z_m'])) for p in h['footprint_xy']]
    front=(poly[0]+poly[1])*.5;back=(poly[2]+poly[3])*.5
    along=_xy(poly[1]-poly[0]).normalized()
    inner=V((-along.y,along.x,0))
    if inner.dot(back-front)<0:inner.negate();along.negate()
    # Local X cross local Y = +Z. Measure each sloped party wall in the same basis.
    xs=[(p-front).dot(along) for p in poly];ys=[(p-front).dot(inner) for p in poly]
    near=.06;best=None
    def slice_y(depth):
        cuts=[]
        for i,j in [(0,3),(1,2)]:
            a=(depth-ys[i])/max(.00001,ys[j]-ys[i]);cuts.append(xs[i]+a*(xs[j]-xs[i]))
        return sorted(cuts)
    for fraction in [.50,.57,.64,.71,.78,.85,.92,.97]:
        far=min(ys[2:])*fraction
        if far<=near:continue
        a,b=slice_y(near);c,d=slice_y(far)
        left=max(a,c)+.075;right=min(b,d)-.075
        if right<=left:continue
        area=(right-left)*(far-near)
        if best is None or area>best[0]:best=(area,left,right,far)
    if best is None:raise ValueError(h['id']+' degenerate footprint')
    _,left,right,far=best
    mid=front+along*((left+right)*.5)+inner*((near+far)*.5)
    return poly,front,along,inner,mid,right-left,far-near

def _contacts(edges):
    around=defaultdict(list);nodes={};segments=[];sample=[]
    for e in edges:
        p=e['points'];a=e['a'];b=e['b'];nodes[a]=p[0];nodes[b]=p[-1]
        around[a].append((e,_xy(p[1]-p[0]).normalized()));around[b].append((e,_xy(p[-2]-p[-1]).normalized()))
        for p0,p1 in zip(p,p[1:]):
            index=len(segments);segments.append((e,p0,p1));n=max(1,math.ceil(_xy(p1-p0).length/4))
            for j in range(n+1):
                pp=p0.lerp(p1,j/n);sample.append((pp,index))
    tree=kdtree.KDTree(len(sample))
    for p,i in sample:tree.insert((p.x,p.y,0),i)
    tree.balance()
    def nearest(p):
        seen=set();best=None
        for _,k,_ in tree.find_n((p.x,p.y,0),min(20,len(sample))):
            if k in seen:continue
            seen.add(k);e,a,b=segments[k];pt=_project(p,a,b);dist=_xy(pt-p).length
            if best is None or dist<best[0]:best=(dist,pt,e)
        return best
    return around,nodes,nearest

def _surface(edges,houses):
    # Distances are plan distances, Z is sampled independently from the actual street/parcel survey.
    data=[]
    for e in edges:
        if e['type']=='pier':continue
        for a,b in zip(e['points'],e['points'][1:]):
            n=max(1,math.ceil(_xy(b-a).length/4))
            for j in range(n+1):data.append(a.lerp(b,j/n))
    for h in houses:
        p=_local(h['entry_xyz']);data.append(p)
    tree=kdtree.KDTree(len(data))
    for i,p in enumerate(data):tree.insert((p.x,p.y,0),i)
    tree.balance()
    def z(p):
        total=0;denom=0
        for _,i,d in tree.find_n((p.x,p.y,0),10):
            w=1/(d*d+1.2);denom+=w;total+=data[i].z*w
        return total/denom
    return z

def _roadstrip(batch,e,around,junctions,near_views):
    pp=e['points'];width=e['width_m'];sid=e['street_id'];wide=width*.5;g='D01 / 02 Streets / '+sid;up=V((0,0,1))
    length=sum(_xy(b-a).length for a,b in zip(pp,pp[1:]));kind=e['type'];is_pier=kind=='pier'
    a=e['a'];b=e['b'];trim0=min(junctions.get(a,0),length*.28);trim1=min(junctions.get(b,0),length*.28);begin=trim0;end=length-trim1
    def section(d,endpoint=None):
        p=_sample(pp,d)
        tangent=_xy(_sample(pp,min(length,d+.20))-_sample(pp,max(0,d-.2))).normalized()
        normal=_right(tangent)
        if endpoint and len(around[endpoint])==2 and endpoint not in junctions:
            (e0,v0),(e1,v1)=around[endpoint]
            other=v1 if e0 is e else v0;out=tangent if endpoint==a else -tangent
            bit=out-other
            if bit.length>.1:
                miter=_right(bit.normalized())
                if miter.dot(normal)<0:miter.negate()
                normal=miter / max(.82,miter.dot(normal))
        return p,normal,tangent
    # Every junction belongs to just one connected fan; approaches end at the fan's edge.
    def zsmooth(p,d):
        if a in junctions:p.z=pp[0].z+(p.z-pp[0].z)*min(1,max(0,(d-begin)/1.5))
        if b in junctions:p.z=pp[-1].z+(p.z-pp[-1].z)*min(1,max(0,(end-d)/1.5))
        return p
    stair=kind=='stairs' and abs(pp[-1].z-pp[0].z)>.095
    if stair:n=max(1,round(abs(_sample(pp,end).z-_sample(pp,begin).z)/.146))
    else:n=max(1,math.ceil((end-begin)/(1.4 if is_pier else 2.7)))
    prev=None
    for i in range(n+1):
        d=begin+(end-begin)*i/n
        p,side,along=section(d,a if i==0 and not trim0 else b if i==n and not trim1 else None)
        p=zsmooth(p,d)
        if prev:
            lp,ls,ld=prev
            level0=lp.z+.021;level1=p.z+.021
            if stair:
                top=max(level0,level1);p0=lp.copy();p1=p.copy();p0.z=top;p1.z=top
                corners=[p0-ls*wide,p0+ls*wide,p1+side*wide,p1-side*wide]
                from coastal_ground import tread
                tread(batch,g,corners,i,abs(level1-level0),width)
            elif is_pier:
                ng=max(1,math.ceil(_xy(p-lp).length/.22))
                for j in range(ng):
                    t0=j/ng;t1=(j+.976)/ng;s0=ls.lerp(side,t0);s1=ls.lerp(side,t1)
                    fr=lp.lerp(p,t0)+up*.024;to=lp.lerp(p,t1)+up*.024
                    # Real lengths of yard timber; stagger end joints above the joist grid.
                    cuts=sorted({-wide,wide,*[k*1.70 for k in range(-18,19) if
                                 -wide+.68<k*1.70<wide-.68 and (k+i*ng+j)%3==0]})
                    for left,right in zip(cuts,cuts[1:]):
                        x0=left+.004;x1=right-.004
                        batch.prism(g,'Q_wood',[fr+s0*x0,fr+s0*x1,to+s1*x1,to+s1*x0],.14)
                        if min((_xy(fr-c)).length for c in near_views)<24:
                            for x in (x0+.09,x1-.09):
                                q=fr.lerp(to,.50)+s0.lerp(s1,.50)*x
                                batch.tube(g,'Q_iron',[q+up*.001,q+up*.0035],.012,9)
            else:
                inside='Q_quay' if kind=='quay' else 'Q_plaza' if kind=='courtyard_passage' else 'Q_cobble'
                # Camber drains towards the separate stone gutter instead of tilting the whole block.
                cross=min(.045,wide*.009)
                for sign in [-1,1]:
                    batch.face(g,inside,[lp+up*(.021+cross),lp+ls*sign*wide+up*.021,p+side*sign*wide+up*.021,p+up*(.021+cross)])
                    if kind in ('street','ramp','quay'):
                        gutter=.18;kerb=.15 if kind!='quay' else .30
                        def strip(off0,off1,z0,z1,m):
                            batch.face(g,m,[lp+ls*sign*off0+up*z0,lp+ls*sign*off1+up*z1,p+side*sign*off1+up*z1,p+side*sign*off0+up*z0])
                        strip(wide-gutter,wide-.012,.032,.030,'Q_quay_dark')
                        if kind!='quay':
                            strip(wide,wide+.01,.02,.12,'Q_quay');strip(wide+.01,wide+kerb,.12,.12,'Q_curb')
                            strip(wide+kerb,wide+max(.4,min(.98,e['walk'])),.119,.115,'Q_plaza')
            # Small near-camera repair zone of individually laid stones; larger stretches use metric UVs.
            if not stair and not is_pier and kind!='quay' and any(_xy((lp+p)*.5-v).length<17 for v in near_views):
                rng=random.Random(4107+int(e['id'][1:])*97+i)
                seglen=_xy(p-lp).length
                rows=max(1,round(seglen/.36));cols=max(2,round(width/.58))
                for row in range(rows):
                    t0=(row+.035)/rows;t1=(row+.96)/rows
                    q0=lp.lerp(p,t0);q1=lp.lerp(p,t1);s0=ls.lerp(side,t0);s1=ls.lerp(side,t1)
                    marks=[-wide+.17]+[-wide+.17+(width-.34)*(j+(.43 if row%2 else 0))/cols for j in range(1,cols)]+[wide-.17]
                    for u,v in zip(marks,marks[1:]):
                        q=(u+v)*.5;zz=.031+.046*(1-abs(q)/max(.001,wide))+rng.uniform(0,.007)
                        aa=u+.016;bb=v-.016;k=min(.045,(bb-aa)*.14)
                        batch.face(g,rng.choice(['Q_cobble_light','Q_cobble','Q_cobble_dark','Q_cobble']),[q0+s0*(aa+k)+up*zz,q0+s0*(bb-k)+up*zz,q0.lerp(q1,.12)+s0*bb+up*zz,q1+s1*(bb-k)+up*zz,q1+s1*(aa+k)+up*zz,q0.lerp(q1,.88)+s1*aa+up*zz])
        prev=(p,side,d)
    ends={}
    for node,d in [(a,begin),(b,end)]:
        if node in junctions:
            p,s,_=section(d);p.z=(pp[0] if node==a else pp[-1]).z+.021;ends[node]=[p-s*wide,p+s*wide]
    return ends

def _dockyards(scene,batch,arc,nodes,ground,nearest,near_plot,build_facade):
    """Working foreshore between S017 and S001. The cadastral areas remain untouched."""
    g='D01 / 09 Port works';up=V((0,0,1));cargo=[];green=[];features=[]
    def registration(code,title,p):
        features.append({'id':code,'use':title,'xyz':_round(p),'source':'authored foreshore service'})
    def level(p):
        v=p.copy();v.z=ground(v)-.17;return v
    def post(p,h,r,mat='Q_wood'):
        batch.tube(g,mat,[p-up*.30,p+up*h],r,12)
    def squarepad(p,axis,w,d,h,mat):
        n=_right(axis);pts=[p+axis*x+n*y for x,y in [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]]
        batch.between(g,mat,[level(q)-up*.32 for q in pts],[q+up*h for q in pts])
    def cleat(p,t):
        batch.box(g,'Q_iron',p+up*.067,.53,.31,.08,t)
        for k in [-1,1]:
            batch.tube(g,'Q_iron',[p+t*k*.17+up*.05,p+t*k*.21+up*.35],.07,12)
        batch.tube(g,'Q_iron',[p-t*.34+up*.37,p+t*.34+up*.37],.067,14)
    def crane(p,axis,w,scale=1):
        # Kingpost derrick with operating drum, sheave, loaded stay and hook.
        n=_right(axis);a=axis;f=lambda x,y,z:p+(a*x+n*y+up*z)*scale
        batch.box(g,'Q_quay_dark',f(0,0,.27),2.15*scale,1.88*scale,.58*scale,a)
        batch.tube(g,'Q_iron',[f(0,0,.27),f(0,0,.48)],.5*scale,24)
        batch.tube(g,'Q_wood',[f(0,0,.45),f(0,0,6.06)],.186*scale,18)
        head=f(w,0,5.36);foot=f(0,0,1.28)
        for side in [-1,1]:
            batch.tube(g,'Q_wood',[foot+n*side*.115*scale,head+n*side*.11*scale],.105*scale,14)
            batch.tube(g,'Q_iron',[f(0,side*.13,5.91),head+n*side*.145*scale],.023*scale,8)
            batch.tube(g,'Q_iron',[f(-.61,side*.36,.36),f(0,side*.08,1.49)],.07*scale,10)
        for z in (.65,1.32,3.85,5.86):
            batch.tube(g,'Q_iron',[f(0,0,z),f(0,0,z+.14)],.21*scale,16)
        batch.tube(g,'Q_iron',[f(-.23,-.45,1.52),f(-.23,.45,1.52)],.155*scale,20)
        batch.tube(g,'Q_wood',[f(-.23,-.25,1.52),f(-.23,.25,1.52)],.185*scale,18)
        batch.tube(g,'Q_iron',[head-n*.17*scale,head+n*.17*scale],.15*scale,20)
        batch.tube(g,'Q_iron',[f(-.23,0,1.55),f(0,0,5.95),head,head-up*1.65*scale],.022*scale,8)
        batch.tube(g,'Q_iron',[head-up*1.65*scale,head-up*1.81*scale,head+axis*.11*scale-up*1.85*scale,head+axis*.2*scale-up*1.74*scale],.038*scale,9)
    def float_pontoon(p,a,n):
        p.z=.59
        for j in range(41):
            q=p+a*(j-20)*.223
            batch.box(g,'Q_wood',q,.213,2.08,.14,a)
        for side in (-1,1):
            batch.box(g,'Q_endgrain',p+n*side*.78-up*.12,9.15,.23,.33,a)
            for x in [-3.9,3.9]:
                f=p+a*x+n*side*.89;post(f-up*1.7,2.49,.115)
        cleat(p+a*3.55+n*.62,a)
    def railing(p,q):
        a=_xy(q-p).normalized();dist=_xy(q-p).length;span=max(1,math.ceil(dist/2.25))
        for j in range(span+1):
            c=p.lerp(q,j/span);post(c,1.03,.038,'Q_iron')
            batch.box(g,'Q_iron',c+up*.04,.13,.13,.05,a)
        for z in (.45,.98):batch.tube(g,'Q_iron',[p+up*z,q+up*z],.027 if z<.5 else .036,10)
    # Four different work groups and open service aprons. Breaks preserve the public access road.
    for j,(start,end) in enumerate(zip(arc,arc[1:])):
        a=_xy(end-start).normalized();n=_right(a)
        for ix,(frac,off,w,d,h,role) in enumerate([
            (.26,18.5,13.6,7.2,6.2,'портовый склад'),(.64,29,9,6,7.3,'канатная мастерская')
        ]):
            p=level(start.lerp(end,frac)+n*off);rad=math.hypot(w,d)*.5;dist,_,edge=nearest(p)
            if near_plot(p)<rad+1 or dist<edge['width_m']*.5+rad+1:continue
            code=f'PORT-{j+1}{ix+1}';registration(code,role,p);squarepad(p,a,w+1.5,d+1.3,.12,'Q_quay_dark')
            src=build_facade(code,role,w,d,h,1300+j*17+ix,'near' if j in (0,1) else 'mid')
            obj=bpy.data.objects.new(code+' · '+role,None);obj.instance_type='COLLECTION';obj.instance_collection=src
            obj.location=p+up*.12;u=-a;obj.rotation_euler.z=math.atan2(u.y,u.x);batch.col(g).objects.link(obj)
            # Forecourt and drain stones lead to the public road without blocking it.
            f=p-n*(d*.5+3.55);squarepad(f,a,w+3.4,6.8,.07,'Q_plaza')
            for k in [-1,1]:
                c=f+a*k*(w*.32)-n*.18+up*.072
                cargo.append({'xyz':_round(c),'yaw':math.atan2(a.y,a.x)+.23*k,'kind':'crate','address_id':code})
        # A swale runs along the back of the buildings; low plants break up the long strip.
        center=start.lerp(end,.48);line=[]
        for i in range(44):
            t=(i-22)*1.35;q=level(center+a*t+n*(48.0+4.4*math.sin(t*.069+j)));line.append(q)
        for i,(p,q) in enumerate(zip(line,line[1:])):
            t=_xy(q-p).normalized();right=_right(t);width=.82+.16*math.sin(i*.3)
            if near_plot(p)<2.6 or nearest(p)[0]<4:continue
            batch.face(g,'Q_mortar',[p-right*(width+1.4)+up*.045,p+right*(width+1.6)+up*.047,q+right*(width+1.6)+up*.046,q-right*(width+1.4)+up*.044])
            batch.face(g,'Q_water',[p-right*width+up*.066,p+right*width+up*.066,q+right*width+up*.066,q-right*width+up*.066])
            if i%2==0:
                q=level(p+right*(width+1.22)*(-1 if i%4 else 1));q.z+=.035
                green.append({'xyz':_round(q),'yaw':i*.54,'kind':'plant','address_id':f'SWALE-{j+1}'})
        registration(f'SWALE-{j+1}','дождевой водосбор и низкая прибрежная растительность',line[22])
    for i,root in enumerate(('Q1','Q3')):
        p=nodes[root];direction=_xy(nodes['PIER'+str(i)]-p).normalized();n=_right(direction);a=direction
        # Cranes are founded directly over the edge beam. Both piers keep a through path.
        for idx,(lateral,station,reach) in enumerate([(1,17,3.1),(-1,59,2.45)]):
            q=level(p+a*station+n*lateral*4.5);q.z=p.lerp(nodes['PIER'+str(i)],station/_xy(nodes['PIER'+str(i)]-p).length).z+.024
            crane(q,n*lateral,reach,1.02 if idx==0 else .82)
            registration(root+'-D'+str(idx+1),'поворотная портовая стрела',q)
        # Wave and storm damage is repaired from a low floating landing.
        landing=p+a*10-n*13.2;float_pontoon(landing,a,n)
        for x0,x1,sgn in [(9,23,1),(38,57,1),(5,13,-1),(51,65,-1),(81,100,-1)]:
            lo=p.lerp(nodes['PIER'+str(i)],x0/_xy(nodes['PIER'+str(i)]-p).length)+n*(5.78*sgn)+up*.024
            hi=p.lerp(nodes['PIER'+str(i)],x1/_xy(nodes['PIER'+str(i)]-p).length)+n*(5.78*sgn)+up*.024
            railing(lo,hi)
        for sgn,x in ((-1,23),(1,38),(-1,77)):
            anchor=p+a*x+n*sgn*5.1;anchor.z=p.lerp(nodes['PIER'+str(i)],x/_xy(nodes['PIER'+str(i)]-p).length).z+.024
            cleat(anchor,a)
            cargo.append({'xyz':_round(anchor-a*1.13-n*sgn*.74),'yaw':math.atan2(a.y,a.x)+.24,'kind':'barrel','address_id':root})
        # Companionway reaches the floating landing beside the pier.
        high=p+a*9-n*5.95;high.z=p.z+.06;low=p+a*10-n*12.4;low.z=.62
        tangent=_xy(low-high).normalized();cross=_right(tangent)
        for step in range(15):
            q=high.lerp(low,step/14);batch.box(g,'Q_wood',q,(_xy(low-high).length/14)+.035,1.10,.115,tangent)
        for sign in [-1,1]:
            l=high+cross*sign*.52;r=low+cross*sign*.52
            batch.tube(g,'Q_iron',[l-up*.09,r-up*.09],.065,10)
            for f in (0,.5,1):post(l.lerp(r,f),.82,.031,'Q_iron')
            batch.tube(g,'Q_iron',[l+up*.84,r+up*.84],.035,10)
    return features,cargo,green

def _service_gardens(batch,houses,fits,land_z,nearest,near_plot,door_links,market):
    """Open gates and low masonry behind real parcels; reserve full road and threshold clearances."""
    group='D01 / 10 Enclosed yards';up=V((0,0,1));records=[];boundaries=[];plants=[]
    def level(p):
        q=p.copy();dist,foot,e=nearest(q)
        w=min(1,max(0,(dist-e['width_m']*.5)/12));sample=land_z(q)
        cut=.22+.045*min(6,abs(foot.z-sample))+(.13 if e['type']=='stairs' else 0)
        q.z=(1-w)*foot.z+w*sample-cut+w*.20*math.sin(q.x*.036)*math.sin(q.y*.051)
        return q
    def wall(a,b,h,seed):
        t=_xy(b-a).normalized();s=_right(t);length=_xy(b-a).length
        nn=max(1,round(length/1.35))
        for i in range(nn):
            lo=level(a.lerp(b,i/nn));hi=level(a.lerp(b,(i+1)/nn))
            z=max(lo.z,hi.z)+h
            foot=[lo-s*.19,lo+s*.19,hi+s*.19,hi-s*.19]
            top=[V((p.x,p.y,z-.05)) for p in foot]
            batch.between(group,'Q_quay',[p-up*.39 for p in foot],top)
            mid=(lo+hi)*.5;mid.z=z+.052
            batch.box(group,'Q_curb',mid,(length/nn)-.013,.42,.12,t)
            if (i+seed)%3!=1:continue
            # Occasional exposed voussoir courses, bonded at the upright joints.
            for sy in (-1,1):
                q=mid+s*.194*sy-up*.23
                batch.box(group,'Q_quay_dark',q,.47,.029,.155,t)
                batch.box(group,'Q_quay_dark',q+t*.19-up*.17,.39,.030,.14,t)
    def gate(a,b,hinge_side,index):
        pivot=level(a);far=level(b);v=_xy(far-pivot);width=v.length;t=v.normalized()
        for q in [pivot,far]:
            batch.box(group,'Q_quay_dark',q+up*1.06,.40,.38,1.43,t)
            batch.box(group,'Q_curb',q+up*1.14,.48,.46,.11,t)
        hinge=pivot+t*.20
        angle=math.radians((72+3*(index%5))*hinge_side)
        swing=V((t.x*math.cos(angle)-t.y*math.sin(angle),t.x*math.sin(angle)+t.y*math.cos(angle),0))
        normal=_right(swing);span=width-.41;slots=max(5,round(span/.145))
        for j in range(slots):
            x=span*(j+.5)/slots;peak=.86+.09*math.sin(math.pi*j/(slots-1))
            q=hinge+swing*x+up*peak
            batch.box(group,'Q_wood',q,span/slots-.020,.057,peak-.095,swing)
        for z in (.25,.68):
            batch.box(group,'Q_endgrain',hinge+swing*(span/2)+normal*.041+up*z,span+.04,.06,.072,swing)
            batch.tube(group,'Q_iron',[hinge+up*(z-.07),hinge+up*(z+.07)],.045,10)
        batch.tube(group,'Q_wood',[hinge+swing*.06+up*.26,hinge+swing*(span-.08)+up*.67],.041,6)
    # Door approaches extend beyond some cadastral plots: sample their physical extents as exclusion zones.
    door_segments=[]
    for record in door_links:
        pp=[V(x) for x in record['polyline'][:3]]
        door_segments.extend((a,b) for a,b in zip(pp,pp[1:]) if _xy(a-b).length>.22)
    def valid(pts):
        check=[]
        for a,b in zip(pts,pts[1:]+pts[:1]):
            n=max(1,math.ceil(_xy(a-b).length/1.35))
            check.extend(a.lerp(b,j/n) for j in range(n))
        for p in check:
            if _xy(p-market[0]).length<market[1]+.70 or near_plot(p)<.48:return False
            dist,_,street=nearest(p)
            if dist<street['width_m']*.5+max(.65,min(street['walk'],1.0))+.3:return False
            if any(_clearance(p,other)<.70 for other in boundaries if _xy(p-other[0]).length<24):return False
            if any(_xy(p-_project(p,a,b)).length<1.02 for a,b in door_segments if _xy(p-a).length<18):return False
        # A small new plot could fit entirely around another plot or building without crossing its boundary.
        return not any(_inside(o[0],pts) for o in boundaries) and not any(_inside(fit[4],pts) for fit in fits.values())
    rng=random.Random(25234);ordered=houses.copy();rng.shuffle(ordered)
    count=Counter();attempts=[]
    for h in ordered:
        bid=h['id'];poly,fr,x,inside,mid,w,d=fits[bid]
        rear=(poly[3]+poly[2])*.5;along=_xy(poly[2]-poly[3]).normalized();outward=_right(along)
        if outward.dot(inside)<0:outward.negate()
        attempts.append((h,rear,along,outward,poly))
    for cap in [7,8,9]:
        for h,rear,a,n,poly in attempts:
            block=h['block_id'];bid=h['id']
            if len(records)>=38 or count[block]>=cap or any(v['address_id']==bid for v in records):continue
            variant=int(bid[1:]);created=False
            for scale in [1.,.76,.57]:
                w=min(10,_xy(poly[2]-poly[3]).length*.78)*scale;d=(5.4+variant%7*.59)*scale
                if w<3.8:continue
                for offset in [0,.8,-.8]:
                    center=rear+a*offset+n*.77
                    corners=[center-a*(w*.49),center+a*(w*.5),center+a*(w*(.53 if variant%3 else .42))+n*d,center-a*w*.43+n*(d*(.93 if variant%2 else 1.10))]
                    if not valid(corners):continue
                    sign=1 if int(variant)%2 else -1
                    gateedge=2 if variant%4 else 1
                    for j,(left,right) in enumerate(zip(corners,corners[1:]+corners[:1])):
                        # The back wall has a secondary 1.25 m service opening to the house.
                        t=_xy(right-left).normalized()
                        if j in (0,gateedge):
                            mid=left.lerp(right,.43 if j==0 else .58)
                            gap=1.65 if j==gateedge else 1.35
                            before=mid-t*gap*.5;after=mid+t*gap*.5
                            wall(left,before,.68+variant%4*.08,variant);wall(after,right,.68+variant%4*.08,variant)
                            if j==gateedge:gate(before,after,sign,variant)
                        else:wall(left,right,.71+variant%4*.08,variant)
                    for k in [0,1,2]:
                        pt=corners[0].lerp(corners[1],.22+.09*k).lerp(corners[3].lerp(corners[2],.26+.09*k),.29+.16*k)
                        pt=level(pt);plants.append({'xyz':_round(pt),'yaw':variant%6,'kind':'plant','address_id':bid})
                    records.append({'id':'Y_'+bid,'address_id':bid,'block_id':block,'gate_clear_m':round(1.65-.40-(1.65-.41)*math.cos(math.radians(72+3*(variant%5))),3),'house_aperture_m':1.35,'corners':[_round(level(p)) for p in corners]})
                    boundaries.append(corners);count[block]+=1;created=True;break
                if created:break
    return records,plants

def build_quarter(scene):
    if 'D01 / 00 Land' in scene.collection.children:raise RuntimeError('D01 is already in this scene')
    if str(HERE) not in sys.path:sys.path.insert(0,str(HERE))
    from facades import build_facade
    city=json.loads((SURVEY/'city.json').read_bytes())
    houses=[h for h in city['buildings'] if h['district_id']=='D01']
    edges=_edge_set(city['streets']);around,nodes,nearest=_contacts(edges)
    land_z=_surface(edges,houses);batch=_Batch(scene);up=V((0,0,1))
    fits={h['id']:_fit(h) for h in houses}
    upper=[h for h in city['buildings'] if h['district_id']=='D02' and (h['street_id']=='S002' or int(h['id'][1:])%3!=1) or (h['district_id']=='D03' and int(h['id'][1:])%4==0)]
    shelves=[]
    for h in houses+upper:
        poly,_,_,_,mid,_,_=_fit(h)
        radius=max(_xy(p-mid).length for p in poly)
        shelves.append((mid,radius))
    sites=kdtree.KDTree(len(shelves))
    for idx,(mid,radius) in enumerate(shelves):sites.insert((mid.x,mid.y,0),idx)
    sites.balance()
    sr={i:['D01 / 02 Streets / '+i] for i in sorted({e['street_id'] for e in edges})}
    polylist=[(h['id'],fits[h['id']][0]) for h in houses]
    def near_plot(p,exclude=''):
        return min((_clearance(p,pts) for bid,pts in polylist if bid!=exclude and _xy(p-pts[0]).length<70),default=100)
    def put(eye,target,lens):return {'eye':_round(eye),'target':_round(target),'lens':lens,'lens_mm':lens}
    def bynode(k):return nodes[k].copy()
    # The street-level hero is placed just downhill of the covered market on S012.
    mkt=next(h for h in houses if h['id']=='B00050');market_door=_local(mkt['entry_xyz'])
    c0=bynode('A_B00041').lerp(bynode('A_B00050'),.28);rdir=_xy(bynode('A_B00050')-c0).normalized()
    c0-= _right(rdir)*.22
    street_eye=c0+up*1.761;street_target=c0+rdir*24+up*4.4
    # The lens points toward the actual designed front of the inscribed facade.
    _,_,facex,inside,house_center,fw,fd=fits['B00050']
    realdoor=house_center-inside*(fd/2)
    market_eye=realdoor-inside*3.72-facex*1.15;market_eye.z=nearest(market_eye)[1].z+1.704
    market_target=realdoor+facex*.73+up*2.12
    arc=[bynode('Q'+str(i)) for i in range(5)];pond=nodes['PIER0'];quaydir=_xy(nodes['Q2']-nodes['Q1']).normalized();inland=_right(quaydir)
    deck=bynode('Q1');pier_end=bynode('PIER0');pier_direction=_xy(pier_end-deck).normalized()
    pier_normal=_right(pier_direction)
    quay_eye=deck.lerp(pier_end,.407)-pier_normal*5.45+up*1.674
    quay_target=deck+quaydir*3.9+up*.75
    citycenter=sum((_local(h['entry_xyz']) for h in houses),V((0,0,0)))/len(houses)
    overview_target=citycenter-inland*32
    overview_eye=overview_target-inland*107-quaydir*125+up*55
    cameras=[{'name':name,**put(*args)} for name,args in [('street',(street_eye,street_target,25)),('overview',(overview_eye,overview_target,24)),('quay',(quay_eye,quay_target,21)),('market',(market_eye,market_target,25))]]
    # A fifth shot looks along an address-lined public street, with the whole quarter continuing uphill.
    ca=bynode('N00_02').lerp(bynode('A_B00048'),.22);ca.z+=1.69
    toward=_xy(bynode('N00_03')-bynode('N00_02')).normalized()
    ca=bynode('N00_02')+toward*6+inland*.48+up*1.77
    cameras.append({'name':'promenade',**put(ca,ca+toward*35+inland*2.6+up*1.45,28)})
    near_views=[street_eye,market_eye,quay_eye,ca]
    # The land mesh starts at the real seawall. Longitudinal extensions soften both ends,
    # with relief extrapolated only outside the cadastral strip.
    shore=[arc[0]-_xy(arc[1]-arc[0]).normalized()*440]+arc+[arc[-1]+_xy(arc[-1]-arc[-2]).normalized()*440]
    shore_curve=[]
    for j,(a,b) in enumerate(zip(shore,shore[1:])):
        n=math.ceil(_xy(b-a).length/(9 if j in (0,len(shore)-2) else 3.1))
        shore_curve.extend(a.lerp(b,i/n) for i in range(n))
    shore_curve.append(shore[-1])
    offsets=[-23,-15,-8,-5.8,-4.6,-3.7,-2.7,0,1.6,3,4.6]+list(range(7,265,4))+list(range(269,730,9))+list(range(736,1530,13))
    # Parallel cross-sections cannot cross on the inside of a bend. The distant
    # mountain terraces use elevations from the upper districts of the same survey.
    far_survey=[{**e,'points':[_local(p) for p in e['polyline_xyz']]} for street in city['streets'] for e in street['segments'] if e['type']!='pier']
    uphill_z=_surface(far_survey,city['buildings'])
    land_normal=_right(arc[-1]-arc[0])
    verts=[];ground_masks=[]
    from coastal_ground import uplands, smoothstep
    for i,p in enumerate(shore_curve):
        outside=max(0.,(arc[0]-p).dot(_xy(arc[1]-arc[0]).normalized()),(p-arc[-1]).dot(_xy(arc[-1]-arc[-2]).normalized()))
        wild=min(1.,outside/35.)
        for off in offsets:
            pos=p+land_normal*off
            path_weight=0.
            if off<6:zz=p.z-.22
            else:
                survey=land_z(pos);dist,foot,e=nearest(pos)
                # Terrain sits below the road deck; room for grade transitions and drains.
                cut=.22+.045*min(6,abs(foot.z-survey))+(.13 if e['type']=='stairs' else 0)
                blend=min(1,max(0,(dist-e['width_m']*.5)/12))
                path_weight=1-smoothstep((dist-e['width_m']*.5)/6.)
                zz=(1-blend)*foot.z+blend*survey-cut
                zz+=blend*.20*math.sin(pos.x*.036)*math.sin(pos.y*.051)
                if off>100:
                    w=smoothstep((off-100)/115)*smoothstep(dist/32)
                    zz=(1-w)*zz+w*(uphill_z(pos)-.26)
                zz+=uplands(pos,off)
            if off < -3.69:zz=min(zz,-1.8-(abs(off)-3.69)*.14)
            if wild and off<30:
                tide=max(-1.6,min(2.6,-.30+(off+3)*.117+.13*math.sin(pos.x*.117)+.14*math.sin(pos.y*.056)))
                zz=zz*(1-wild)+tide*wild
            if off>6:
                # Keep the native surveyed floor clear even at the edge of an uphill parcel.
                for _,idx,dd in sites.find_n((pos.x,pos.y,0),4):
                    mid,radius=shelves[idx]
                    if zz>mid.z-.23 and dd<radius+20:
                        w=smoothstep((dd-radius-4)/16)
                        zz=min(zz,(mid.z-.23)*(1-w)+zz*w)
            pos.z=zz;verts.append(pos)
            ground_masks.append((min(1,max(0,(off+3)/15)),path_weight,smoothstep((off-210)/240)))
    nc=len(offsets)
    batch.mesh('D01 / 00 Land','Q_terrain',verts,[(i*nc+j,i*nc+j+1,(i+1)*nc+j+1,(i+1)*nc+j) for i in range(len(shore_curve)-1) for j in range(nc-1)])
    # Water is continuous to the horizon, also below the piers and their piles.
    batch.face('D01 / 01 Sea','Q_water',[V((x,y,SEA)) for x,y in [(-5500,-5500),(5500,-5500),(5500,5500),(-5500,5500)]])
    # Shore retaining wall, coping and occasional ladders. Clear openings at the pier roots.
    for i,(a,b) in enumerate(zip(shore_curve,shore_curve[1:])):
        if ((arc[0]-a).dot(_xy(arc[1]-arc[0]).normalized())>3 or (a-arc[-1]).dot(_xy(arc[-1]-arc[-2]).normalized())>3):continue
        t=_xy(b-a).normalized();n=_right(t);aa=a-n*4.65;bb=b-n*4.65
        outside=min((_xy((a+b)/2-pt)).length for pt in [nodes['Q1'],nodes['Q3']])>7.4
        aa.z=a.z+.14;bb.z=b.z+.14
        batch.between('D01 / 03 Working waterfront','Q_quay',[V((aa.x,aa.y,-1.55)),V((bb.x,bb.y,-1.55)),V((bb.x+n.x*.9,bb.y+n.y*.9,-1.55)),V((aa.x+n.x*.9,aa.y+n.y*.9,-1.55))],[aa,bb,bb+n*.9,aa+n*.9])
        batch.prism('D01 / 03 Working waterfront','Q_curb',[aa-n*.035+up*.035,bb-n*.035+up*.035,bb+n*.57+up*.035,aa+n*.57+up*.035],.17)
        if i%9==0 and outside and _xy((a+b)/2-arc[2]).length<380:
            p=(aa+bb)*.5+n*.58
            for off in [-.24,.24]:batch.tube('D01 / 03 Working waterfront','Q_iron',[p+t*off,p+t*off+up*.29],.092,14)
            batch.tube('D01 / 03 Working waterfront','Q_iron',[p-t*.37+up*.26,p+t*.37+up*.26],.085,14)
        if i%26==0 and outside:
            p=(aa+bb)*.5-n*.12
            for off in [-.22,.22]:
                batch.tube('D01 / 03 Working waterfront','Q_iron',[p+t*off+up*.32,p+t*off-up*3.12],.036,10)
            for j in range(10):
                q=p-up*(j*.30);batch.tube('D01 / 03 Working waterfront','Q_iron',[q-t*.22,q+t*.22],.029,8)
    junctions={}
    for k,v in around.items():
        coupled=len(v)==2 and abs(v[0][0]['width_m']-v[1][0]['width_m'])<.02
        if len(v)>2 or (len(v)==2 and not coupled):junctions[k]=min(6.5,max(e['width_m']*.5+.22 for e,d in v))
    rings=defaultdict(list)
    for e in edges:
        for k,pair in _roadstrip(batch,e,around,junctions,near_views).items():rings[k].extend(pair)
    for k,points in rings.items():
        p=nodes[k];points=sorted(points,key=lambda a:math.atan2(a.y-p.y,a.x-p.x))
        for a,b in zip(points,points[1:]+points[:1]):
            if _xy(a-b).length>.012:batch.face('D01 / 04 Junctions','Q_cobble',[p+up*.021,a,b])
    # Quay works use structural piles beneath the boardwalk; jetties continue exactly to the graph's PIER nodes.
    berth=[]
    for ei,e in enumerate([e for e in edges if e['type']=='pier']):
        a,b=e['points'][0],e['points'][-1];t=_xy(b-a).normalized();n=_right(t);w=e['width_m']*.5;length=_xy(b-a).length
        for d in range(4,int(length),7):
            p=a.lerp(b,d/length)
            for k in [-1,1]:
                q=p+n*k*(w-.45)
                batch.tube('D01 / 03 Working waterfront','Q_wood',[V((q.x,q.y,-2.7)),q-up*.12],.25,10)
                if d%14==4:
                    batch.tube('D01 / 03 Working waterfront','Q_iron',[q+up*.03,q+up*.34],.095,12)
            batch.tube('D01 / 03 Working waterfront','Q_wood',[p-n*w-up*.36,p+n*w-up*.36],.24,10)
        for frac,side in ([(.29,-1),(.72,1)] if ei==0 else [(.54,1)]):
            p=a.lerp(b,frac);q=p+n*side*(w+2.0);q.z=SEA
            berth.append({'xyz':_round(q),'yaw':math.atan2(t.y,t.x),'tie':_round(p+n*side*(w-.47)+t*1.2+up*.23),'edge_id':e['id']})
        # Modest shed at the landward end, outside the walking axis of the pier.
        p=a-inland*(-13)+quaydir*(12 if ei==0 else -15);p.z=land_z(p)-.08
        for uu in [-2.4,2.4]:
            for vv in [-1.60,1.60]:
                q=p+t*uu+n*vv;batch.tube('D01 / 03 Working waterfront','Q_wood',[q-up*.32,q+up*2.93],.105,10)
        for sign in [-1,1]:
            corner=[p-t*2.77+up*3.41,p+t*2.77+up*3.41,p+t*2.77+n*sign*1.96+up*2.82,p-t*2.77+n*sign*1.96+up*2.82]
            batch.prism('D01 / 03 Working waterfront','Q_wood',corner,.12)
    # Retain all cadastral corners. Detailed facades sit rigidly inside the quadrilateral;
    # the remaining triangular back area is a real service yard on the same stone plinth.
    port_features,props,plants=_dockyards(scene,batch,arc,nodes,land_z,nearest,near_plot,build_facade)
    builds=[];door_links=[];detail_count=Counter()
    for h in houses:
        bid=h['id'];poly,front,axis,inner,mid,w,d=fits[bid];z0=h['base_z_m'];roof=h['roof_z_m']-z0
        dist=min(_xy(mid-p).length for p in near_views)
        lod='near' if dist<34 or bid in ('B00008','B00027','B00043','B00050') else 'mid' if dist<100 else 'far'
        detail_count[lod]+=1
        src=build_facade(bid,h['kind_ru'],w,d,roof,int(bid[1:]),lod)
        inst=bpy.data.objects.new(bid+' · '+h['address'],None);inst.instance_type='COLLECTION';inst.instance_collection=src;inst.empty_display_size=.22
        inst.location=mid;inst.rotation_euler.z=math.atan2(axis.y,axis.x)
        inst['source_id']=bid;inst['source_block']=h['block_id'];inst['survey_xy']=json.dumps(h['footprint_xy']);inst['source_kind']=h['kind_ru']
        batch.col('D01 / 05 Addresses / '+h['block_id']).objects.link(inst)
        low=[V((p.x,p.y,min(z0-.38,land_z(p)-.65))) for p in poly]
        top=[V((p.x,p.y,z0-.023)) for p in poly]
        batch.between('D01 / 06 Retaining foundations','Q_quay_dark',low,top)
        # The street-side threshold is connected to the survey access node. Include the
        # actual center door of the inscribed house if its skew parcel shifts the doorway.
        entrance=_local(h['entry_xyz']);actual=mid-inner*d/2
        road_node='A_'+bid
        if road_node in nodes:
            access=nodes[road_node];source_edge=around[road_node][0][0];basis='survey access'
        else:
            local_edges=[edge for edge in edges if edge['street_id']==h['street_id']]
            candidates=[(_xy(q-entrance).length,edge,q) for edge in local_edges for v0,v1 in zip(edge['points'],edge['points'][1:]) for q in [_project(entrance,v0,v1)]]
            _,source_edge,access=min(candidates,key=lambda c:c[0])
            road_node=min([source_edge['a'],source_edge['b']],key=lambda label:_xy(nodes[label]-access).length)
            basis='door joined to surveyed own street'
        width=min(1.38,w*.25)
        tangent=_xy(entrance-access)
        if tangent.length>.035:
            side=_right(tangent)
            batch.prism('D01 / 07 Doors','Q_plaza',[access-side*width*.5+up*.052,access+side*width*.5+up*.052,entrance+side*width*.5+up*.02,entrance-side*width*.5+up*.02],.105)
        if _xy(actual-entrance).length>.30:
            a=entrance-inner*.19;b=actual-inner*.19;s=_right(_xy(b-a))
            batch.prism('D01 / 07 Doors','Q_curb',[a-s*.42+up*.031,a+s*.42+up*.031,b+s*.42+up*.031,b-s*.42+up*.031],.14)
        door_links.append({'from':'D_'+bid,'to':road_node,'via_edge_id':source_edge['id'],'basis':basis,'polyline':[_round(q) for q in [actual,entrance,access,nodes[road_node]]]})
        builds.append({'id':bid,'block_id':h['block_id'],'street_id':h['street_id'],'role':h['kind_ru'],'address':h['address'],'lod':lod,'entry':_round(entrance),'door':_round(actual),'road_node':road_node,'center':_round(mid),'yaw':round(inst.rotation_euler.z,7),'footprint':[_round(p)[:2] for p in poly]})
        # Set dressing goes on the actual top of the cadastral service plinth, away from the front door.
        if int(bid[1:])%3==0 or dist<55:
            options=[]
            for j in range(1,11):
                aa=poly[0].lerp(poly[3],j/11);bb=poly[1].lerp(poly[2],j/11)
                for i in range(1,12):
                    pt=aa.lerp(bb,i/12);off=pt-mid
                    if math.hypot(max(0,abs(off.dot(axis))-w/2),max(0,abs(off.dot(inner))-d/2))<.80:continue
                    if _clearance(pt,poly)>-.63:continue
                    options.append(pt)
            for sign,container,kind in [(-1,plants,'plant'),(1,props,'crate' if int(bid[1:])%2 else 'barrel')]:
                ideal=actual+axis*sign*w*.40
                for pt in sorted(options,key=lambda x:_xy(x-ideal).length):
                    dd,rp,e=nearest(pt)
                    if dd<e['width_m']*.5+.59 or near_plot(pt,bid)<.68:continue
                    pt.z=z0-.023
                    container.append({'xyz':_round(pt),'yaw':round(inst.rotation_euler.z,5),'kind':kind,'address_id':bid})
                    options=[q for q in options if _xy(pt-q).length>1.28]
                    break
    # Use an already serviced court in the market's block, choosing the largest real free
    # circle that touches its access. The square never takes land from a house.
    cy=nodes['CY_K03'];court=next(e for e in edges if e['street_id']=='S020')
    direction=_xy(court['points'][-1]-court['points'][0]).normalized();normal=_right(direction)
    choices=[]
    for di in [-1,1]:
        for uu in [-4,0,4,8,12,16,20,24]:
            for vv in [4,6,8,10,12]:
                pt=cy+direction*uu+di*normal*vv
                rr=min(10.5,near_plot(pt)-.50)
                if rr>=vv-.8:choices.append((rr-.025*abs(uu),rr,pt))
    if not choices:raise ValueError('No space for court in K03')
    _,radius,square=max(choices,key=lambda q:q[0]);sqz=land_z(square);square.z=sqz
    perimeter=[square+V((math.cos(j*math.tau/24),math.sin(j*math.tau/24),0))*radius for j in range(24)]
    for p in perimeter:p.z=land_z(p)-.065
    for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]):
        batch.face('D01 / 08 Market court','Q_plaza',[square-up*.055,a,b])
        batch.face('D01 / 08 Market court','Q_quay_dark',[a,b,b-up*.30,a-up*.30])
    # Edge seats face the free centre; all five courtyard lanes still cross the same source graph.
    for i in (2,8,14):
        p=square.lerp(perimeter[i],.77);p.z=land_z(p);axis=_xy(perimeter[(i+1)%24]-perimeter[(i-1)%24]).normalized()
        batch.box('D01 / 08 Market court','Q_wood',p+up*.39,2.05,.38,.095,axis)
        for off in [-.70,.70]:batch.box('D01 / 08 Market court','Q_quay',p+axis*off+up*.31,.24,.44,.46,axis)
        plants.append({'xyz':_round(p+axis*1.45-up*.060),'yaw':0.,'kind':'plant','address_id':'CY_K03'})
    for zz,i in enumerate((1,3)):
        p=nodes['Q'+str(i)]+quaydir*(10+zz*2)+inland*7.5;p.z=land_z(p)-.19
        props.append({'xyz':_round(p),'yaw':math.atan2(quaydir.y,quaydir.x),'kind':'crate','address_id':'Q'+str(i)})
    gardens,garden_plants=_service_gardens(batch,houses,fits,land_z,nearest,near_plot,door_links,(square,radius))
    plants.extend(garden_plants)
    # Real roof silhouettes beyond the upper edge are selected from D02. Background identity is recorded separately.
    for h in upper:
        poly,front,axis,ins,mid,w,d=_fit(h);src=build_facade(h['id'],h['kind_ru'],w,d,h['roof_z_m']-h['base_z_m'],int(h['id'][1:]),'far')
        ob=bpy.data.objects.new(h['id']+' · нагорная сторона',None);ob.instance_type='COLLECTION';ob.instance_collection=src;ob.location=mid;ob.rotation_euler.z=math.atan2(axis.y,axis.x);ob['source_id']=h['id'];batch.col(h['district_id']+' / uphill background').objects.link(ob)
        batch.between(h['district_id']+' / skyline foundations','Q_quay_dark',[p-up*2.5 for p in poly],[p-up*.03 for p in poly])
    batch.flush()
    land=next(o for o in scene.objects if o.name.endswith(' / Q_terrain'))
    for idx,name in enumerate(('coast_inland','worn_path','high_country')):
        layer=land.data.attributes.new(name,'FLOAT','POINT')
        layer.data.foreach_set('value',[v[idx] for v in ground_masks])
    # Verify reachability using the original node labels and actual retained edge subset.
    seen=set();todo=deque([next(iter(around))])
    while todo:
        k=todo.popleft()
        if k in seen:continue
        seen.add(k)
        todo.extend(e['b'] if e['a']==k else e['a'] for e,v in around[k])
    if len(seen)!=len(nodes):raise AssertionError(('disconnected D01 graph',len(seen),len(nodes),sorted(set(nodes)-seen)[:12]))
    stats={'district_id':'D01','address_count':len(houses),'street_count':len(sr),'block_count':len({h['block_id'] for h in houses}),'source_edge_count':len(edges),'source_node_count':len(nodes),'reachable_nodes':len(seen),'detail_levels':dict(detail_count),'background_D02':len(upper),'berths':len(berth),'street_length_m':round(sum(e['length_m'] for e in edges),2),'height_min_m':round(min(p.z for p in nodes.values()),3),'height_max_m':round(max(p.z for p in nodes.values()),3),'linked_doors':sum(h['road_node'] is not None for h in builds)}
    stats['direct_source_accesses']=sum(item['basis']=='survey access' for item in door_links)
    stats['background_D02']=sum(h['district_id']=='D02' for h in upper)
    stats['background_D03']=sum(h['district_id']=='D03' for h in upper)
    stats['foreshore_works']=len(port_features);stats['enclosed_service_yards']=len(gardens)
    scene['district_visual_id']='D01';scene['survey_origin_xyz']=ORIGIN;scene['water_level_m']=SEA
    return {'district_id':'D01','title':'D01 · Морская набережная','origin_survey_m':list(ORIGIN),'water_level_m':SEA,'cameras':cameras,'cameras_by_name':{c['name']:c for c in cameras},'plant_points':plants,'prop_points':props,'berth_points':berth,'foreshore_works':port_features,'enclosed_yards':gardens,'buildings':builds,'streets':[{'id':sid,'name':next(x['name_ru'] for x in city['streets'] if x['id']==sid),'edges':[e['id'] for e in edges if e['street_id']==sid]} for sid in sr],'navigation':{'nodes':{k:_round(v) for k,v in nodes.items()},'door_links':door_links,'edges':[{'id':e['id'],'a':e['a'],'b':e['b'],'street_id':e['street_id'],'width_m':e['width_m'],'kind':e['type']} for e in edges]},'market_court':{'block_id':'K03','source_access':'CY_K03','market_id':'B00050','center':_round(square),'radius_m':round(radius,2)},'stats':stats}


