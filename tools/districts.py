"""Build native, editable Blender districts directly from the bundled glTF facade caches."""
from pathlib import Path
import json
import math
import struct
import sys
from zipfile import ZipFile
import bpy
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
WORLD=ROOT/'world'
def read(p):return json.loads(p.read_bytes())

def materials():
    with bpy.data.libraries.load(str(WORLD/'Materials.blend'),link=True,relative=True) as (src,dst):
        dst.materials=list(src.materials)
    return {m.name:m for m in dst.materials if m}

def exterior(raw,name,paints,occupied):
    n=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+n]);binary=memoryview(raw)[28+n:]
    def take(index,dim):
        ac=doc['accessors'][index];v=doc['bufferViews'][ac['bufferView']]
        return np.frombuffer(binary,dtype='<f4',count=ac['count']*dim,offset=v.get('byteOffset',0)+ac.get('byteOffset',0)).reshape((-1,dim))
    positions=[];uvs=[];face_material=[];slots=[]
    for i,p in enumerate(doc['meshes'][0]['primitives']):
        src=take(p['attributes']['POSITION'],3)
        positions.append(np.column_stack((src[:,0],-src[:,2],src[:,1])))
        uv=take(p['attributes']['TEXCOORD_0'],2).copy();uv[:,1]=1-uv[:,1];uvs.append(uv)
        mat_name=doc['materials'][p['material']]['name']
        slots.append(paints['MAT_GLASS_HABITEE' if occupied and mat_name=='MAT_GLASS' else mat_name])
        face_material.append(np.full(len(src)//3,i,dtype=np.int32))
    pos=np.concatenate(positions);uv=np.concatenate(uvs)
    # Weld coincident positions while retaining UVs per loop for editable architectural edges.
    verts,indices=np.unique(pos,axis=0,return_inverse=True)
    mesh=bpy.data.meshes.new(name+' · фасад')
    mesh.vertices.add(len(verts));mesh.vertices.foreach_set('co',verts.reshape(-1))
    mesh.loops.add(len(pos));mesh.loops.foreach_set('vertex_index',indices.astype(np.int32))
    mesh.polygons.add(len(pos)//3)
    mesh.polygons.foreach_set('loop_start',np.arange(0,len(pos),3,dtype=np.int32))
    for m in slots:mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',np.concatenate(face_material))
    mesh.uv_layers.new(name='Метрическая развёртка').data.foreach_set('uv',uv.reshape(-1))
    mesh.update(calc_edges=True)
    return bpy.data.objects.new(name,mesh)

def foundation(h,points,paints,collection):
    """Retaining masonry follows the perpendicular fall of the streets at each corner."""
    footprint=h['footprint_xy'];floor=h['base_z_m'];bottom=[]
    for x,y in footprint:
        close=np.argpartition((points[:,0]-x)**2+(points[:,1]-y)**2,5)[:5]
        bottom.append(min(floor-1.0,float(points[close,2].min())-1.15))
    verts=[(p[0],p[1],z) for p,z in zip(footprint,bottom)]+[(x,y,floor+.01) for x,y in footprint]
    faces=[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    mesh=bpy.data.meshes.new(h['id']+' · подпорная кладка');mesh.from_pydata(verts,[],faces);mesh.materials.append(paints['MAT_STONE_WET'])
    uv=mesh.uv_layers.new()
    for f in mesh.polygons:
        i=f.index;length=math.dist(footprint[i],footprint[(i+1)%4])
        for pos,li in enumerate(f.loop_indices):
            v=verts[mesh.loops[li].vertex_index];uv.data[li].uv=(.5*length if pos in (1,2) else 0,.5*v[2])
    obj=bpy.data.objects.new(mesh.name,mesh);collection.objects.link(obj)

def chimney(h,site,collection,paints):
    roof=site['spec']['roof']
    if site['damage']['roof_state']['action']!='keep':return
    corner=h['footprint_xy']
    def point(u,v,z):
        return tuple((1-v)*((1-u)*corner[0][j]+u*corner[1][j])+v*((1-u)*corner[3][j]+u*corner[2][j]) for j in range(2))+(z,)
    seed=int(h['id'][1:]); u=.27+.09*(seed%3);v=.26+.14*(seed%4)
    start=roof['base_z_m'];peak=roof['ridge_z_m']
    origin=point(u,v,start);width=.32+.035*(seed%4);height=peak-start+.43+.1*(seed%4)
    a,b=corner[:2];angle=math.atan2(b[1]-a[1],b[0]-a[0]);coords=[];faces=[];indices=[]
    for level,radius in [(0,width),(height-.17,width),(height-.17,width+.065),(height,width+.065),(height,width*.62),(height-.18,width*.62)]:
        for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]:coords.append((x*radius,y*radius*.78,level))
    for layer in range(5):
        for i in range(4):
            j=(i+1)%4;faces.append((layer*4+i,layer*4+j,(layer+1)*4+j,(layer+1)*4+i));indices.append(0 if layer<2 else 1)
    faces.append((20,21,22,23));indices.append(2)
    mesh=bpy.data.meshes.new('Кладка '+h['id']);mesh.from_pydata(coords,[],faces)
    for name in ['MAT_BRICK_RED','MAT_STONE_LIMESTONE','MAT_SOOT']:mesh.materials.append(paints[name])
    uv=mesh.uv_layers.new()
    for face,mat in zip(mesh.polygons,indices):
        face.material_index=mat
        for li in face.loop_indices:
            x,y,z=coords[mesh.loops[li].vertex_index];uv.data[li].uv=((x+y)*.5,z*.5)
    obj=bpy.data.objects.new(h['id']+' · дымоход',mesh);obj.location=origin;obj.rotation_euler.z=angle;collection.objects.link(obj)
    bevel=obj.modifiers.new('Потёртая кромка','BEVEL');bevel.width=.018;bevel.segments=2

def build(only=None):
    registry=read(WORLD/'survey/buildings.json');city=read(WORLD/'survey/city.json')
    sites={h['id']:h for h in city['buildings']}
    survey=np.array([p for st in city['streets'] for e in st['segments'] for p in e['polyline_xyz']])
    occupied={n['home']['building_id'] for n in read(WORLD/'survey/residents.json')['residents']}
    for pack in sorted((WORLD/'geometry').glob('*.zip')):
        if only and pack.stem!=only:continue
        bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.preferences.filepaths.save_version=0
        collection=bpy.data.collections.new(pack.stem);bpy.context.scene.collection.children.link(collection);collection.asset_mark()
        paints=materials()
        with ZipFile(pack) as z:
            for member in z.namelist():
                bid=Path(member).stem;h=sites[bid];entry=registry[bid]
                if entry['kind']=='blender':
                    with bpy.data.libraries.load(str(WORLD/'masters'/(bid+'.blend')),link=False) as (src,dst):
                        lod=next(n for n in src.collections if 'LOD0' in n)
                        dst.collections=[lod]
                    lod=dst.collections[0];lod.name=bid+' · мастер'
                    if bid in bpy.data.objects:bpy.data.objects[bid].name=bid+' · локальный корень'
                    obj=bpy.data.objects.new(bid,None);obj.instance_type='COLLECTION';obj.instance_collection=lod
                    lod.use_fake_user=True
                else:
                    obj=exterior(z.read(member),bid,paints,bid in occupied and int(bid[1:])%3==0)
                    chimney(h,read(ROOT/'design/addresses'/(bid+'.json')),collection,paints)
                obj.location=entry['anchor'];collection.objects.link(obj);obj['address']=h['address'];obj['use']=h['kind_ru'];obj['state']=h['state'];obj['passport']='design/addresses/'+bid+'.json'
                foundation(h,survey,paints,collection)
        scene=bpy.context.scene;scene.unit_settings.system='METRIC'
        bpy.ops.wm.save_as_mainfile(filepath=str(WORLD/'districts'/(pack.stem+'.blend')),compress=True,relative_remap=True)
        print('DISTRICT',pack.stem,len(collection.objects),flush=True)

if __name__=='__main__':build(sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else None)
