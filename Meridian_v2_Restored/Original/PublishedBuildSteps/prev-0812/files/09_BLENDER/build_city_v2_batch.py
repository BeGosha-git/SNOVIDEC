#!/usr/bin/env python3
"""Sequential per-building Blender exports; bounded scene memory and state-aware incremental reuse."""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__);group=ap.add_mutually_exclusive_group(required=True);group.add_argument('--building');group.add_argument('--chunk');group.add_argument('--all',action='store_true');ap.add_argument('--blender',default='blender');ap.add_argument('--output',type=Path,default=ROOT/'output/buildings_v2');ap.add_argument('--save-blend',action='store_true');ap.add_argument('--lod',type=int,choices=[0,1,2],default=0);ap.add_argument('--limit',type=int);ap.add_argument('--force',action='store_true');a=ap.parse_args()
    exe=shutil.which(a.blender)
    if not exe:raise SystemExit('Blender executable unavailable: '+a.blender)
    buildings=read(ROOT/'02_WORLD/data/buildings_seed.json');chosen=[b for b in buildings if a.all or b['id']==a.building or a.chunk and b.get('owner_chunk')==a.chunk]
    if not chosen:raise SystemExit('No matching buildings')
    if a.limit is not None:
        if a.limit<1:raise SystemExit('--limit must be positive')
        chosen=chosen[:a.limit]
    a.output.mkdir(parents=True,exist_ok=True);rows=[];failed=[];generator_hash=sha(ROOT/'09_BLENDER/build_ruined_building.py')
    for b in chosen:
        bid=b['id'];statepath=ROOT/'03_BUILDINGS/states_v2'/(bid+'.json');basepath=ROOT/'03_BUILDINGS/specs'/(bid+'.json');state=read(statepath);out=a.output/bid;out.mkdir(exist_ok=True);receipt=out/'batch_receipt.json';token={'state_sha256':sha(statepath),'base_sha256':sha(basepath),'generator_sha256':generator_hash,'lod':a.lod,'save_blend':a.save_blend};glb=out/(bid+'_v2.glb');report=out/(bid+'_v2_report.json')
        reuse=False
        if not a.force and receipt.exists() and glb.exists() and report.exists():
            previous=read(receipt);reuse=previous.get('inputs')==token and read(report).get('passed') is True and (not a.save_blend or (out/(bid+'_v2.blend')).exists())
        if not reuse:
            cmd=[exe,'--background','--factory-startup','--python',str(ROOT/'09_BLENDER/build_ruined_building.py'),'--','--project-root',str(ROOT),'--building',bid,'--output',str(out),'--lod',str(a.lod)]
            if a.save_blend:cmd.append('--save-blend')
            with (out/'blender_build.log').open('w',encoding='utf8') as log:result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
            if result.returncode!=0 or not report.exists() or not glb.exists() or not read(report).get('passed'):
                failed.append(bid);print('FAILED',bid,flush=True);continue
            receipt.write_text(json.dumps({'building_id':bid,'inputs':token},indent=2),encoding='utf8')
        anchor=state['anchor_xyz'];rows.append({'building_id':bid,'state':state['state'],'owner_chunk':b.get('owner_chunk'),'glb':str(glb.resolve()),'map_anchor_xyz':anchor,'godot_anchor_xyz':[anchor[0],anchor[2],-anchor[1]],'lod':a.lod,'reused':reuse,'collision_ready':False,'source_image_registration_verified':False});print(('REUSED' if reuse else 'EXPORTED'),bid,flush=True)
    manifest={'package_version':'2.0','requested':len(chosen),'exported':len(rows),'failed':failed,'entries':rows,'assembly_rule':'localGLB at translated anchor, no secondaxis rotation, no duplicate pristine shell; load ownerchunk once','limitations':['provisional map registration','static models only','collision/navmesh integration required']}
    (a.output/'v2_export_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8');sys.exit(1 if failed else 0)
if __name__=='__main__':main()

