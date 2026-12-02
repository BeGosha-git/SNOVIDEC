"""Run in Blender after loading the file to measure native mesh contacts, in metres."""
import bpy, json, math, os
from pathlib import Path
from collections import defaultdict
from mathutils import Vector
from mathutils.bvhtree import BVHTree
D=Path(__file__).resolve().parent
tag=os.getenv('SALT_AUDIT','after')
def center(y):return 1.40*math.sin((y-5)*.16)+.046*y
def height(y):return 2.85-.145*y
def loc(s,y,u,d,h,ruin=False):
    edge=center(y)+s*(3.58 if ruin else 3.8)
    return Vector((edge+(.2*math.cos((y-5)*.16)+.046)*u+s*d,y+u,height(y)+h))
road=bpy.data.collections['Спуск · притёртые плиты']
verts=[];faces=[]
for ob in road.objects:
    start=len(verts);verts.extend([v.co.copy() for v in ob.data.vertices]);faces+=[tuple(start+i for i in f.vertices) for f in ob.data.polygons]
ground=BVHTree.FromPolygons(verts,faces)
pad_collection=bpy.data.collections.get('Горшки · клинья под ножками')
if pad_collection:
    for ob in pad_collection.objects:
        start=len(verts);verts.extend([v.co.copy() for v in ob.data.vertices]);faces+=[tuple(start+i for i in f.vertices) for f in ob.data.polygons]
support=BVHTree.FromPolygons(verts,faces)
def ground_z(p):return ground.ray_cast((p.x,p.y,15),(0,0,-1))[0].z
sites=[(-1,-3.8,6.8),(-1,3.3,7.),(-1,9.4,4.8),(-1,15,6.2),(-1,22.2,6.6),(1,-4.1,6.1),(1,8.5,5.),(1,14.6,6.1),(1,21.5,6.7)]
def islands(me):
    parents=list(range(len(me.vertices)))
    def root(i):
        while parents[i]!=i:
            parents[i]=parents[parents[i]];i=parents[i]
        return i
    for ed in me.edges:
        a,b=ed.vertices;parents[root(a)]=root(b)
    groups=defaultdict(list)
    for v in me.vertices:groups[root(v.index)].append(v.co.copy())
    return groups.values()
pots=[];tiles=[];pot_edges=[]
for s,y,width in sites:
    col=bpy.data.collections['Дом '+str(s)+' · '+str(y)]
    for ob in col.objects:
        if ob.data.materials[0].name!='Черепица 1':continue
        for pts in islands(ob.data):
            if len(pts)!=240:continue
            z=min(p.z for p in pts)
            base=[p for p in pts if abs(p.z-z)<.0001]
            if len(base)!=24:continue
            mid=sum(base,Vector())/len(base);pots.append(round(z-support.ray_cast((mid.x,mid.y,15),(0,0,-1))[0].z,5))
            pot_edges.extend(round(p.z-support.ray_cast((p.x,p.y,15),(0,0,-1))[0].z,5) for p in base)
    rh=2.74;stories=3 if (s,y) in [(-1,-3.8),(-1,9.4),(1,8.5)] else 2
    e=loc(s,y,-width/2-.29+.128,-.45,-.54+stories*rh+.07)
    q=[]
    for ob in col.objects:
        if ob.data.materials[0].name.startswith('Черепица'):
            for v in ob.data.vertices:
                p=v.co
                if abs(p.x-e.x)<.0008 and abs(p.y-e.y)<.0008 and abs(p.z-e.z)<.06:q.append(p.z-e.z)
    deck_reference=loc(s,y,-width/2-.32,-.45,-.54+stories*rh+.07)
    deck_heights=[v.co.z for o in col.objects if o.data.materials[0].name=='Черепица 2' for v in o.data.vertices if abs(v.co.x-deck_reference.x)<.0008 and abs(v.co.y-deck_reference.y)<.0008 and abs(v.co.z-deck_reference.z)<.06]
    if q and deck_heights:tiles.append(round((e.z+max(q))-max(deck_heights),5))
# End-cap centroids measure the physical connection to both house and cistern per transition.
c=bpy.data.collections['Насосная сеть · протечки и обходы']
caps=[]
for o in c.objects:
    if 'Медь ·' not in o.data.materials[0].name:continue
    caps += [sum((o.data.vertices[i].co for i in p.vertices),Vector())/len(p.vertices) for p in o.data.polygons if len(p.vertices)>=12]
joints={}
for key,side,y,u,ruin in [('дом → передний стык',1,-4.1,3.05,False),('передний стык → руина',1,2.2,-3.06,True),('руина → задний стык',1,2.2,3.05,True),('задний стык → дом',1,8.5,-2.50,False)]:
    p=loc(side,y,u,-.45 if ruin else -.24,.70 if ruin else .37,ruin)
    joints[key]=round(min((p-x).length for x in caps),5)
report={'unit':'metre; positive contact displacement means clearance','pot_centers_minus_support':pots,'432_pot_rim_contacts_range':[min(pot_edges),max(pot_edges)],'roof_tile_edge_minus_sheathing':tiles,'distance_pipe_joint_to_transition_endcap':joints}
# Native face centres and corners, before bevel. Covers both abutments and copper collars at the cistern.
piercol=bpy.data.collections['Акведук · несущие пяты']
base_faces=[]
for o in piercol.objects:
    for face in o.data.polygons:
        pts=[o.data.vertices[i].co for i in face.vertices]
        if not pts or len(pts)!=4 or max(p.z for p in pts)-min(p.z for p in pts)>.00001:continue
        mid=sum(pts,Vector())/4
        if abs(mid.y-13.99)<.001 and abs(max(p.y for p in pts)-min(p.y for p in pts)-1.65)<.001:base_faces.append((mid,pts))
for side in (-1,1):
    mid,pts=min(((c,p) for c,p in base_faces if (c.x-center(13.4))*side>0),key=lambda pair:pair[0].z)
    residual=[]
    for pt in pts:
        hit=ground.ray_cast((pt.x,pt.y,15),(0,0,-1))[0]
        if hit:residual.append(round(pt.z-hit.z,5))
    report['bridge_foot_contact_'+str(side)]=residual
c=bpy.data.collections['Нижняя руина · затвор соли']
ob=next(o for o in c.objects if 'Фланец' in o.data.materials[0].name)
rings=[sum((ob.data.vertices[i].co for i in face.vertices),Vector())/len(face.vertices) for face in ob.data.polygons if len(face.vertices)>=12]
p=loc(1,2.2,0,-.45,.70,True);axis=loc(1,2.2,1,-.45,.70,True)-p
report['cistern_three_sleeves_transverse_axis_error_m']=[round(min(((pt-p).cross(axis).length/axis.length) for pt in rings if abs(pt.y-(2.2+u))<.12),5) for u in (-2.81,-.005,2.83)]
(D/('audit_'+tag+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print('AUDIT',report)
