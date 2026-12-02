"""Build deterministic, individually extractable glTF exterior meshes in city coordinates."""
import argparse
from array import array
from collections import defaultdict
from contextlib import ExitStack
import hashlib
import json
import math
from pathlib import Path
import struct
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "world/geometry"
PALETTE = {
    "MAT_BRICK_RED": (.46,.27,.20), "MAT_PLASTER_WARM": (.72,.65,.51),
    "MAT_PLASTER_DAMP": (.48,.53,.43), "MAT_STONE_LIMESTONE": (.63,.60,.48),
    "MAT_STONE_WET": (.32,.38,.36), "MAT_WOOD_PAINTED": (.20,.35,.31),
    "MAT_WOOD_DARK": (.24,.17,.12), "MAT_WOOD_FLOOR": (.38,.28,.19),
    "MAT_GLASS": (.13,.23,.24), "MAT_SLATE": (.24,.32,.34),
    "MAT_BRASS": (.62,.46,.22), "MAT_COPPER": (.34,.49,.43), "MAT_IRON": (.21,.24,.23)
}

def read(path):
    return json.loads((ROOT / path).read_bytes())

def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))

def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])

def unit(a):
    m = math.sqrt(sum(v*v for v in a)) or 1
    return tuple(v/m for v in a)

class Hull:
    def __init__(self, origin):
        self.origin = origin
        self.groups = defaultdict(lambda: (array('f'),array('f'),array('f')))

    def face(self, mat, *verts):
        ox,oy,oz = self.origin
        pts = [(x-ox,z-oz,oy-y) for x,y,z in verts]
        # Project world metres to the tangent plane. Coplanar parts meet on the same texel.
        for i in range(1,len(pts)-1):
            tri = [pts[0],pts[i],pts[i+1]]
            n = unit(cross(sub(tri[1],tri[0]),sub(tri[2],tri[0])))
            if n==(0,0,0): continue
            axis = max(range(3),key=lambda j:abs(n[j]))
            pos,norm,uv = self.groups[mat]
            for p in tri:
                pos.extend(p); norm.extend(n)
                uv.extend(((p[2] if axis==0 else p[0])/2,(-p[2] if axis==1 else -p[1])/2))

    def tube(self, mat, path, radius, sides=8):
        for a,b in zip(path,path[1:]):
            tangent = unit(sub(b,a))
            first = unit(cross(tangent,(0,1,0) if abs(tangent[2])>.8 else (0,0,1)))
            second = cross(tangent,first)
            rings = []
            for origin in (a,b):
                rings.append([tuple(origin[j]+radius*(first[j]*math.cos(i*math.tau/sides)+second[j]*math.sin(i*math.tau/sides)) for j in range(3)) for i in range(sides)])
            for i in range(sides):
                k=(i+1)%sides
                self.face(mat,rings[0][i],rings[0][k],rings[1][k],rings[1][i])

    def serialize(self, name):
        data = bytearray(); views=[]; access=[]; mats=[]; prim=[]
        for mat,(pos,norm,uv) in self.groups.items():
            ids=[]
            for values,count in ((pos,3),(norm,3),(uv,2)):
                ids.append(len(access)); offset=len(data); data.extend(values.tobytes())
                row=dict(bufferView=len(views),componentType=5126,count=len(values)//count,type='VEC'+str(count))
                if values is pos:
                    row.update(min=[min(values[j::3]) for j in range(3)],max=[max(values[j::3]) for j in range(3)])
                views.append(dict(buffer=0,byteOffset=offset,byteLength=len(data)-offset,target=34962)); access.append(row)
            color=PALETTE.get(mat,(.45,.46,.39))
            metal=mat in ('MAT_COPPER','MAT_BRASS','MAT_IRON')
            mats.append(dict(name=mat,doubleSided=True,pbrMetallicRoughness=dict(baseColorFactor=[*color,1],metallicFactor=.7 if metal else 0,roughnessFactor=.22 if mat=='MAT_GLASS' else .59 if metal else .83)))
            prim.append(dict(material=len(mats)-1,attributes=dict(zip(('POSITION','NORMAL','TEXCOORD_0'),ids))))
        d=dict(asset=dict(version='2.0',generator='Meridian exterior workshop'),scene=0,scenes=[dict(nodes=[0])],
               nodes=[dict(name=name,mesh=0)],meshes=[dict(name=name,primitives=prim)],materials=mats,
               buffers=[dict(byteLength=len(data))],bufferViews=views,accessors=access)
        info=json.dumps(d,separators=(',',':')).encode();info+=b' '*(-len(info)%4)
        return (struct.pack('<4sII',b'glTF',2,28+len(info)+len(data))+struct.pack('<I4s',len(info),b'JSON')+info+
                struct.pack('<I4s',len(data),b'BIN\0')+data)

def exterior(site,b,s):
    footprint=b['footprint_xy'];base=site['base_z_m'];ox,oy=footprint[0]
    mesh=Hull((ox,oy,base));seed=int(site['id'][1:])
    skin=('MAT_PLASTER_WARM','MAT_STONE_LIMESTONE','MAT_BRICK_RED','MAT_PLASTER_DAMP','MAT_PLASTER_WARM')[seed%5]
    frames=('MAT_WOOD_PAINTED','MAT_WOOD_DARK','MAT_STONE_LIMESTONE')[seed%3]
    states={o['opening_id']:o['action'] for o in s['opening_states']}
    damage={f['floor_id']:f for f in s['floor_states']}
    floor_rows=[f for f in b['floors'] if f['kind'] not in ('basement','attic')]
    opening_by_edge=defaultdict(list)
    for o in b['openings']:
        if o['edge']!='internal': opening_by_edge[(o['floor_id'],o['edge'])].append(o)
    roof=b['roof'];eave=roof['base_z_m'];rise=roof['ridge_z_m']-eave
    intact=s['roof_state']['action']=='keep'
    for idx,(x,y) in enumerate(footprint):
        bx,by=footprint[(idx+1)%len(footprint)];dx,dy=bx-x,by-y;length=math.hypot(dx,dy);ux,uy=dx/length,dy/length
        def at(u,z,offset=0):
            return (x+u*ux+offset*uy,y+u*uy-offset*ux,z)
        def panel(mat,l,r,lo,hi,off=0):
            if r-l>.001 and hi-lo>.001:mesh.face(mat,at(l,lo,off),at(r,lo,off),at(r,hi,off),at(l,hi,off))
        def ledge(mat,l,r,z,d):
            mesh.face(mat,at(l,z),at(l,z,d),at(r,z,d),at(r,z))
            panel(mat,l,r,z-.075,z,d)
        side=('front','right','back','left')[idx]
        panel('MAT_STONE_WET',0,length,base-.48,base)
        for fi,f in enumerate(floor_rows):
            lo=f['z_m'];top=min(lo+f['height_m'],eave)
            if fi==len(floor_rows)-1:
                top=eave if intact else min(top,eave)
            if damage[f['id']]['action']=='remove':continue
            holes=[]
            for o in opening_by_edge[(f['id'],side)]:
                cx,cy,z=o['world_xyz'];u=(cx-x)*ux+(cy-y)*uy
                l=max(.05,u-o['width_m']/2);r=min(length-.05,u+o['width_m']/2)
                if r>l:holes.append((l,r,max(lo,z),min(top,z+o['height_m']),o))
            last=0
            for l,r,low,high,o in sorted(holes,key=lambda h:h[0]):
                if l<last:l=last
                if high<=low or r-l<.04:continue
                panel(skin,last,l,lo,top);panel(skin,l,r,lo,low);panel(skin,l,r,high,top);last=r
                for u in (r,l):
                    mesh.face('MAT_BRICK_RED',at(u,low),at(u,high),at(u,high,-.17),at(u,low,-.17))
                if states.get(o['id']) in ('remove_frame','remove'):continue
                door=o['kind']=='door'
                panel('MAT_WOOD_DARK' if door else 'MAT_GLASS',l,r,low,high,-.16)
                for u in (l,r-.065):panel(frames,u,u+.065,low,high,-.065)
                panel(frames,l,r,high-.08,high,-.065)
                if door:
                    panel('MAT_BRASS',r-.18,r-.09,low+.96,low+1.02,-.08)
                    for z in (.32,1.3):panel(frames,l+.13,r-.13,low+z,low+z+.07,-.09)
                else:
                    center=(l+r)/2
                    panel(frames,center-.027,center+.027,low,high,-.085)
                    panel(frames,l,r,low+(high-low)*.64,low+(high-low)*.64+.045,-.07)
                    ledge('MAT_STONE_LIMESTONE',l-.085,r+.085,low,.135)
            panel(skin,last,length,lo,top)
            ledge('MAT_STONE_WET' if fi==0 else skin,0,length,lo+.1,.035 if fi else .09)
        if intact:
            ledge('MAT_WOOD_DARK',0,length,eave,.19)
            if roof['type'] in ('gable','mansard') and idx in (0,2):
                if roof['type']=='gable':mesh.face(skin,at(0,eave),at(length,eave),at(length/2,eave+rise))
                else:mesh.face(skin,at(0,eave),at(length,eave),at(length*.92,eave+rise*.85),at(length*.5,eave+rise),at(length*.08,eave+rise*.85))
        if idx in (1,3) and intact:
            u=min(.4,length/4)
            mesh.tube('MAT_COPPER',[at(u,eave,.16),at(u,eave-.25,.11),at(u,base+.33,.11),at(u,base+.19,.25)],.065)
            for f in floor_rows:panel('MAT_IRON',u-.10,u+.10,f['z_m']+.65,f['z_m']+.69,.17)
    def interp(a,b,t,z):
        return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,z)
    if intact:
        roofmat=roof.get('material_id','MAT_SLATE' if seed%4 else 'MAT_COPPER')
        if roof['type']=='hip':
            peak=tuple(sum(p[j] for p in footprint)/4 for j in range(2))+(eave+rise,)
            for i,p in enumerate(footprint):mesh.face(roofmat,(*p,eave),(*footprint[(i+1)%4],eave),peak)
        else:
            pattern=[(0,0),(.5,1),(1,0)] if roof['type']=='gable' else [(0,0),(.08,.85),(.5,1),(.92,.85),(1,0)]
            for (u,h),(v,k) in zip(pattern,pattern[1:]):
                mesh.face(roofmat,interp(footprint[0],footprint[1],u,eave+h*rise),interp(footprint[0],footprint[1],v,eave+k*rise),interp(footprint[3],footprint[2],v,eave+k*rise),interp(footprint[3],footprint[2],u,eave+h*rise))
    for f in floor_rows:
        op=damage[f['id']]
        if op['action']=='remove':continue
        # The exposed upper slab loses the authored rear strip.
        ratio=1-op['depth_ratio'] if op['action']=='edge_break' else 1
        pts=[(*footprint[0],f['z_m']),(*footprint[1],f['z_m']),interp(footprint[1],footprint[2],ratio,f['z_m']),interp(footprint[0],footprint[3],ratio,f['z_m'])]
        mesh.face('MAT_WOOD_FLOOR',*pts)
    for p in s['pipes']:mesh.tube(p['material_id'],p['line_xyz'],p['radius_m'])
    for r in s['rubble']:
        vertices=r.get('world_vertices_xyz',[])
        for face in r.get('faces',[]):mesh.face(r['material_id'],*(vertices[i] for i in face))
    return mesh.serialize(site['id'])

def master_bytes(bid):
    import bpy
    from tempfile import TemporaryDirectory
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'world/masters'/(bid+'.blend')))
    bpy.ops.object.select_all(action='DESELECT')
    lod=next(c for c in bpy.data.collections if 'LOD0' in c.name)
    for obj in lod.all_objects:
        if obj.type=='MESH':obj.select_set(True)
    with TemporaryDirectory() as folder:
        target=Path(folder)/(bid+'.glb')
        bpy.ops.export_scene.gltf(filepath=str(target),export_format='GLB',use_selection=True,export_yup=True,export_apply=True)
        return target.read_bytes()

def build():
    """Rebuild exterior GLB interchange caches. Native master buildings stay in their .blend files."""
    table=read('world/survey/buildings.json')
    for bundle in sorted({v['bundle'] for v in table.values()}):
        output=LIB/bundle
        old={}
        if output.exists():
            with ZipFile(output) as current:
                for bid,row in table.items():
                    if row['bundle']==bundle and row['kind']=='blender' and row['member'] in current.namelist():
                        old[bid]=current.read(row['member'])
        temp=output.with_suffix('.part')
        with ZipFile(temp,'w') as destination:
            for bid,row in table.items():
                if row['bundle']!=bundle:continue
                if row['kind']=='blender':
                    raw=old[bid] if bid in old else master_bytes(bid)
                else:
                    dossier=read('design/addresses/'+bid+'.json')
                    raw=exterior(dossier['site'],dossier['spec'],dossier['damage'])
                entry=ZipInfo(row['member']);entry.compress_type=ZIP_DEFLATED
                destination.writestr(entry,raw)
                row['sha256']=hashlib.sha256(raw).hexdigest();row['size']=len(raw)
                path=ROOT/'design/addresses'/(bid+'.json')
                card=json.loads(path.read_bytes())
                card['glb_source']={k:row[k] for k in ('member','bundle','size','sha256')}
                path.write_text(json.dumps(card,ensure_ascii=False,separators=(',',':')),'utf8')
        temp.replace(output)
    (ROOT/'world/survey/buildings.json').write_text(json.dumps(table,ensure_ascii=False,separators=(',',':')),'utf8')

if __name__=='__main__':build()
