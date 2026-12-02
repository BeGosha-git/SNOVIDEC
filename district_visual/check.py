"""Reopen the district, test its local dependencies, and benchmark one unchanged view."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from build import device
from before import verify_pairs
from coastal_ground import terrain_bvh, floor_at, UP, DOWN

def contact_checks(scene,doc):
    land=terrain_bvh(scene);mesh=scene.objects['Непрерывная опора кладки'].data
    count=0;highest_intrusion=0.;minimum_embed=float('inf');min_overlap=float('inf');worst=None
    for ring in doc['foundation_rings']:
        start=ring['first_vertex'];n=ring['ring_size']
        for j in range(n):
            lower=mesh.vertices[start+2*j].co;upper=mesh.vertices[start+2*j+1].co
            floor=floor_at(land,upper);assert floor is not None,ring['id']
            minimum_embed=min(minimum_embed,floor.z-lower.z)
            min_overlap=min(min_overlap,upper.z-ring['base_z'])
            intrusion=floor.z-ring['base_z']
            if intrusion>highest_intrusion:highest_intrusion=intrusion;worst=ring['id']
            count+=1
    assert minimum_embed>.28 and min_overlap>.009
    dg=bpy.context.evaluated_depsgraph_get();trees={};residual=[]
    for c in doc['dressing']['cargo_contacts']:
        name=c['support']
        if name not in trees:trees[name]=BVHTree.FromObject(bpy.data.objects[name],dg)
        mat=Matrix(c['matrix']);im=mat.inverted();pt=Vector(c['point']);start=pt+UP*.12
        ground=trees[name].ray_cast(im@start,(im.to_3x3()@DOWN).normalized())[0]
        assert ground is not None,c['object']
        found=mat@ground;placed=scene.objects[c['object']].location
        residual.append(abs(placed.z+.003-found.z))
    assert residual and max(residual)<.012,max(residual)
    return dict(buildings=len(doc['foundation_rings']),perimeter_probes=count,minimum_embed_m=round(minimum_embed,4),
                minimum_masonry_overlap_m=round(min_overlap,4),maximum_terrain_above_floor_m=round(highest_intrusion,4),
                highest_terrain_address=worst,cargo_objects=len(residual),maximum_cargo_contact_error_m=round(max(residual),5))

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pixels(path):
    im=bpy.data.images.load(str(path),check_existing=False)
    width,height=im.size
    a=np.empty(width*height*4,np.float32);im.pixels.foreach_get(a);bpy.data.images.remove(im)
    return a.reshape(height,width,4)[:,:,:3]

def verify():
    doc=json.loads((HERE/'district.json').read_bytes());path=HERE/'D01.blend'
    bpy.ops.wm.open_mainfile(filepath=str(path),use_scripts=False);s=bpy.context.scene;gpu=device(s)
    assert not bpy.data.libraries,'external blends'
    missing=[];packed=0;local=0
    for im in bpy.data.images:
        if im.source!='FILE':continue
        if im.packed_file:packed+=1;continue
        resolved=Path(bpy.path.abspath(im.filepath)).resolve()
        if not resolved.is_file() or not resolved.is_relative_to(HERE.parent):missing.append(im.name)
        local+=1
    assert not missing,missing
    old=verify_pairs()
    contacts=contact_checks(s,doc)
    decks=[o for o in s.objects if ' / 02 Streets / ' in o.name and o.name.endswith(' / Q_wood')]
    assert decks and all(o.data.uv_layers.get('Раскрой досок') is not None for o in decks)
    assert sum(len(o.data.polygons)//6 for o in decks)==doc['deck_boards_with_grain']
    assert s.cycles.pixel_filter_type=='BLACKMAN_HARRIS' and abs(s.cycles.filter_width-1.55)<.001
    for row in json.loads((HERE/'coastal_scans/catalog.json').read_bytes()):
        assert digest(HERE/'coastal_scans'/(row['asset']+'.glb'))==row['sha256']
    manifest=json.loads((HERE.parent/'world/survey/city.json').read_bytes())
    source={row['id'] for row in manifest['buildings'] if row.get('district_id')=='D01'}
    addresses={o.instance_collection.get('address_id') for o in s.objects if o.instance_type=='COLLECTION' and o.instance_collection}
    assert len(source)==150 and source.issubset(addresses),'district address mismatch'
    assert doc['stats']['reachable_nodes']==doc['stats']['source_node_count'] and doc['stats']['street_count']==15
    assert doc['stats']['linked_doors']==len(source) and doc['stats']['enclosed_service_yards']==38
    assert all(doc['street_works_xyz'].get(k) for k in ('street_valve','street_lamp','capstan','net_rack'))
    graph=bpy.context.evaluated_depsgraph_get()
    cameras=[];hashes=set()
    for i,rec in enumerate(doc['cameras']):
        s.frame_set(1+i*24);assert s.camera.name==rec['camera_id']
        pos=s.camera.matrix_world.translation
        assert (pos-Vector(rec['eye'])).length<.005
        floor=s.ray_cast(graph,pos,(0,0,-1),distance=350)
        if rec['name']!='overview':assert floor[0] and abs(pos.z-floor[1].z-1.65)<.015,rec['name']
        view=HERE/rec['file'];a=pixels(view)
        assert a.shape==(900,1440,3) and a.std()>.01
        h=digest(view);hashes.add(h)
        cameras.append({'name':rec['name'],'image':rec['file'],'sha256':h,'eye_to_surface_m':round(pos.z-floor[1].z,3) if floor[0] else None,
            'rgb_white_fraction':round(float(np.all(a>.985,axis=2).mean()),5),'rgb_black_fraction':round(float(np.all(a<.0015,axis=2).mean()),5)})
    assert len(hashes)==len(cameras)
    for i in range(1,len(old['cameras'])+1):
        a=pixels(HERE/f'before-{i:02d}.jpg');assert a.shape==(900,1440,3)
    # Check image input SHA-256 against both source catalogs, including the newly acquired scans.
    for row in json.loads((HERE/'sources/catalog.json').read_bytes()):
        for role,sha in row['sha256'].items():assert digest(HERE/'sources'/row['id']/(role+'.jpg'))==sha
    source_lib=HERE.parent/'shader_study/sources'
    for row in json.loads((source_lib/'catalog.json').read_bytes()):
        for name,sha in row['files'].items():assert digest(source_lib/row['asset']/name)==sha
    s.frame_set(1);s.camera=s.objects[doc['cameras'][0]['camera_id']]
    s.render.resolution_percentage=40;s.render.image_settings.file_format='PNG';s.render.image_settings.color_depth='8'
    bench=[]
    with tempfile.TemporaryDirectory() as scratch:
        for i,count in enumerate((3,12,36,12,36)):
            target=Path(scratch)/f'{i}.png';s.cycles.samples=count;s.render.filepath=str(target)
            start=time.perf_counter();bpy.ops.render.render(write_still=True);duration=time.perf_counter()-start
            if i:bench.append({'samples':count,'seconds':round(duration,3)})
        low,high=pixels(Path(scratch)/'3.png'),pixels(Path(scratch)/'4.png')
        mae=round(float(np.abs(low-high).mean()),6)
    result=dict(blender=bpy.app.version_string,device=gpu,blend_sha256=digest(path),packed_images=packed,local_images=local,
        previous_revision=old['revision'],camera_pairs=len(old['cameras']),physical_contacts=contacts,
        verified_cadastral_ids=len(source),materials_mapped=doc['materials'],camera_checks=cameras,benchmark=dict(resolution=[576,360],warmup_samples=3,
        metric='wall clock per complete offline render in seconds',runs=bench,mean_absolute_display_decoded_linear_rgb=mae))
    (HERE/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    print('VERIFIED D01',packed,local,len(cameras),bench,flush=True)
if __name__=='__main__':verify()
