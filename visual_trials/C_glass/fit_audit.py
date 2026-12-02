"""Ray measurements on the opened native scene. Run with -- before|after."""
import bpy,math,json,sys
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parent
TAG='before' if 'before' in sys.argv else 'after'
v=Vector
def center(y):return .95*math.sin(y*.121-.6)+.032*y
def height(x,y):return .093*y+.13*math.sin(y*.15)+.036*(min(4,abs(x-center(y)))/4)**2
def cast(origin,vec,selector,maxd=8):
    hits=[]
    for o in bpy.context.scene.objects:
        if o.type!='MESH' or not selector(o):continue
        ok,pos,n,idx=o.ray_cast(v(origin),v(vec),distance=maxd)
        if ok:hits.append(((pos-v(origin)).length,o.name,tuple(pos)))
    assert hits,(origin,vec)
    return min(hits)
def stone(o):return any(x in o.active_material.name for x in ('limestone','Limestone','Lime /','Old kiln brick','Installation seat','Blackberry'))
result={}
# Deck top is taken from the deck surface itself; lower bearing carrier is measured along gravity.
for num,(yy,zz,g) in enumerate([(12.8,4.50,.115),(22.4,4.98,-.083)]):
    for side in [-1,1]:
        t=side*3.48;x=center(yy)+t;y=yy-.37+.13*t
        z=height(center(yy),yy)+zz+g*t+.4
        top=cast((x,y,z),(0,0,-1),lambda o:o.name.startswith('30 Bridges') and 'Blackberry' in o.active_material.name)[2][2]
        try:
            dist,source,hit=cast((x,y,top-.13),(0,0,-1),lambda o:(stone(o) and not o.name.startswith('30 Bridges')) or 'Bearing plate' in o.active_material.name or o.name.startswith('00 Landscape'))
        except AssertionError:continue
        result['Bridge%d_%s_deck_to_seat'%(num+1,'west' if side<0 else 'east')]={'gap_mm':round((top-.18-hit[2])*1000,1),'receiver':source,'point':[round(k,4) for k in (x,y,top)]}
# Recover workshop coordinates from the real porcelain gauge centre.
go=next(o for o in bpy.context.scene.objects if o.type=='MESH' and o.name.startswith('10 West / 3') and 'instrument porcelain' in o.active_material.name)
verts=[p.co for p in go.data.vertices];avg=lambda i:sum(t[i] for t in verts)/len(verts)
uc,gh=-.17,3.44;yc=avg(1)-uc;fac=avg(0)-.727+.045*uc;z0=avg(2)-gh
for k in [0,1,2,3]:
    w=6.05;u=w*.40-.18*(k%3);zz=1.03+.63*k+.29;rad=.048 if k%2 else .077;u_probe=u+.87*rad
    yy=yc+u_probe;z=z0+zz
    # Sleeve rear face q=-.04. The core of the pipe is excluded by addressing only wall solids.
    xx=fac-(-.04+.045*u_probe)
    dist,s,_=cast((xx+.005,yy,z),(-1,0,0),lambda o:o.name.startswith('10 West / 3') and stone(o))
    result['Flange%d_to_masonry'%(k+1)]={'gap_mm':round((dist-.005)*1000,1),'receiver':s,'point':[round(t,4) for t in (xx,yy,z)]}
# Measure tread top directly below entrance threshold at y=23.60. Under-door clearance target 3–10 mm.
x,y=2.18,23.60
hit=cast((x,y,4.2),(0,0,-1),lambda o:o.name.startswith('40 Winter conservatory') and 'limestone' in o.active_material.name.lower())[2]
door_z=height(x,23.67)+.19
result['Vestibule_threshold_to_top_tread']={'gap_mm':round((door_z-hit[2])*1000,1),'point':[x,y,round(door_z,4)]}
if any(o.type=='MESH' and o.active_material.name.startswith('Oriel sole') for o in bpy.context.scene.objects):
    u=.15*6.05+.39;x=fac-(-.31+.045*u);y=yc+u;z=z0+2.88
    sole=cast((x,y,z-.31),(0,0,1),lambda o:o.name.startswith('10 West / 3') and o.active_material.name.startswith('Oriel sole'))[2]
    support=cast((x,y,z+.30),(0,0,-1),lambda o:o.name.startswith('10 West / 3') and o.active_material.name.startswith('Bearing plate'))[2]
    result['Oriel_sole_to_console']={'gap_mm':round((sole[2]-support[2])*1000,1),'point':[round(k,4) for k in sole]}
else:
    result['Oriel_sole_to_console']={'gap_mm':None,'status':'open unclosed outline in the earlier mesh'}
cam=bpy.data.objects['01 / STREET · 1.65m'];cp=cam.location
_,_,cg=cast(cp,(0,0,-1),lambda o:o.name.startswith('00 Landscape'))
result['Eye_to_actual_walking_surface']={'gap_mm':round((cp.z-cg[2])*1000,1),'point':[round(x,4) for x in cp]}
(ROOT/('joints_'+TAG+'.json')).write_text(json.dumps(result,indent=1),encoding='utf8')
print({key:val['gap_mm'] for key,val in result.items()})

