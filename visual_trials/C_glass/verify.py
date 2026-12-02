"""Inspect a reopened native file: playable cross-section, glass, evaluated polygon budget."""
import bpy,json
from mathutils import Vector
from pathlib import Path
ROOT=Path(bpy.data.filepath).parent
s=bpy.context.scene;dg=bpy.context.evaluated_depsgraph_get()
def ray(c,px,py):
    size=(1504,940)
    f=c.data.view_frame(scene=s);u=px/size[0];v=1-py/size[1]
    # corners in Blender order: right-top, right-bottom, left-bottom, left-top.
    q=f[2]+(f[1]-f[2])*u+(f[3]-f[2])*v
    direction=(c.matrix_world.to_quaternion() @ q).normalized()
    hit,p,n,ix,o,m=s.ray_cast(dg,c.location,direction)
    return (o.name,tuple(round(x,3) for x in p),tuple(round(x,3) for x in n)) if hit else None
for key,points in [('01 / STREET',[(94,580),(491,193),(36,600),(111,360)]),('02 / COPPER',[(1429,511),(1373,560),(1411,848)])]:
    c=next(x for x in s.objects if x.type=='CAMERA' and x.name.startswith(key))
    print('CAMERA RAW RAYS',[(p,ray(c,*p)) for p in points])
def center(y):
    import math
    return .95*math.sin(y*.121-.6)+.032*y
def hit(origin,dir,maxd):
    ok,p,n,i,obj,m=s.ray_cast(dg,Vector(origin),Vector(dir),distance=maxd)
    return (p,obj.name) if ok else (None,None)
observations=[]
for i in range(59):
    y=-7+i*.50;x=center(y)
    floor,_=hit((x,y,3.95),(0,0,-1),8)
    assert floor
    for dx in [-1,0,1]:
        for z in [.38,1.65,2.04]:
            p,n=hit((x+dx,y,floor.z+z),(0,1,0),.35)
            assert not p,(i,dx,z,n)
    clear,n=hit((x,y,floor.z+.04),(0,0,1),10)
    assert clear is None or clear.z-floor.z>2.05
    observations.append((y,round(floor.z,3),round(clear.z-floor.z,3) if clear else None))
counts={}
for o in [q for q in s.objects if q.type=='MESH']:
    ev=o.evaluated_get(dg);m=ev.to_mesh();m.calc_loop_triangles();counts[o.name]=len(m.loop_triangles);ev.to_mesh_clear()
stats=json.loads((ROOT/'metrics.json').read_text('utf8'))
stats.update({'evaluated_render_triangles':sum(counts.values()),'mesh_objects':len(counts),'ray_walk_stations':len(observations),'walker_clearance_probes':len(observations)*9,'probe_cross_section_m':2.0,'head_clearance_min_m':min(r[2] for r in observations if r[2] is not None),'external_libraries':len(bpy.data.libraries),'texture_files':[im.filepath for im in bpy.data.images if im.filepath],'walk_probes_sample':observations[::10]})
(ROOT/'metrics.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
print('VALIDATED',len(observations),stats['evaluated_render_triangles'])
# Survey an uncluttered wall patch. The nine probes cover a 32 x 16 cm plaque.
fixings={'valve_center_m':[-2.0376,8.5337,3.3933],'gauge_center_m':[-2.2271,7.9237,4.1933],'face_normal':[1,0,0],'up':[0,0,1]}
for yy in [9.25,8.89,9.48,9.85,10.09,10.32,7.36,6.77,6.4,5.83]:
    for zz in [3.36,4.37,3.96,2.28,1.73,2.83,3.05,4.56]:
        samples=[]
        for dy in [-.16,0,.16]:
            for dz in [-.08,0,.08]:
                p,n=hit((0,yy+dy,zz+dz),(-1,0,0),7)
                if p is not None and n.startswith('10 West / 3') and any(m in n for m in ['Lime /','Blackberry','limestone','kiln brick','Installation seat']):
                    samples.append(p.x)
        if len(samples)==9 and max(samples)-min(samples)<.025:
            fixings['plaque_front_m']=[round(max(samples)+.005,4),yy,zz];fixings['plaque_footprint_m']=[.32,.16];break
    if 'plaque_front_m' in fixings:break
pond=next(o for o in s.objects if o.type=='MESH' and 'Standing rainwater' in o.name)
best=min((p.center for p in pond.data.polygons if p.center.x<0 and p.center.y>1.8),key=lambda p:abs(p.y-3.7))
fixings['visible_puddle_center_m']=[round(q,4) for q in best]
(ROOT/'shader_mounts.json').write_text(json.dumps(fixings,indent=1),'utf8')
print('SURVEY',fixings)

