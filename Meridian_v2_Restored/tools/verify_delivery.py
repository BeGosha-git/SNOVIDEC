"""Validate the actual handoff, verify all SHA-256 digests when a manifest is present."""
from pathlib import Path, PurePosixPath
from collections import Counter
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
import argparse, hashlib, json, re, struct, sys, zipfile
ROOT=Path(__file__).resolve().parents[1]
def read(rel):return json.loads((ROOT/rel).read_bytes())
def digest(data):return hashlib.sha256(data).hexdigest()
def equal(a,b,where):
    if a!=b:raise ValueError(f'{where}: {a!r} != {b!r}')
def publishable(f):
    rel=f.relative_to(ROOT)
    return f.is_file() and not any(x in ('.git','.godot','__pycache__') for x in rel.parts) and not f.name.endswith(('.pyc','.blend1','.tmp'))
def files():
    return sorted((f for f in ROOT.rglob('*') if publishable(f)),key=lambda f:f.relative_to(ROOT).as_posix())
def check_manifest():
    m=read('MANIFEST_SHA256.json');actual={p.relative_to(ROOT).as_posix():p for p in files() if p.name!='MANIFEST_SHA256.json'}
    expected={e['path'] for e in m['files']}
    if set(actual)!=expected:raise ValueError('Manifest file differences: '+str(sorted(set(actual)^expected)[:20]))
    for e in m['files']:
        p=actual[e['path']];equal(p.stat().st_size,e['bytes'],e['path']);equal(digest(p.read_bytes()),e['sha256'],e['path'])
def write_manifest():
    entries=[{'path':f.relative_to(ROOT).as_posix(),'bytes':f.stat().st_size,'sha256':digest(f.read_bytes())} for f in files() if f.name!='MANIFEST_SHA256.json']
    (ROOT/'MANIFEST_SHA256.json').write_text(json.dumps({'algorithm':'SHA-256','files':entries},ensure_ascii=False,indent=1)+'\n','utf8')
    return len(entries)
class Links(HTMLParser):
    def __init__(self):super().__init__();self.refs=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        for k in ['href','src']:
            if k in a:self.refs.append(a[k])
def run(recording=False):
    git=read('Original/git-blobs.json')
    equal(len(git),207,'original Git objects')
    for rel,sha in git.items():
        b=(ROOT/'Original/Project'/rel).read_bytes()
        equal(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),sha,rel)
    art=(ROOT/'14_ART/city-options-original.png').read_bytes()
    equal(hashlib.sha1(b'blob '+str(len(art)).encode()+b'\0'+art).hexdigest(),'fd4d98ee26e26b5d2b2df9889dc7375d08cc81e5','approved map')
    with zipfile.ZipFile(ROOT/'Original/initial-atlas.zip') as z:
        equal(z.testzip(),None,'input atlas CRC')
    areas=read('02_WORLD/city.json')['buildings'];equal(len(areas),1111,'city')
    bstats=read('03_BUILDINGS/verified_files.json');equal(bstats['verified_buildings'],len(areas),'building coverage')
    dream=read('01_CANON/dreams.json');equal(len({d['id'] for d in dream}),100,'dreams')
    events=read('01_CANON/campaign.json');known=set()
    for _ in events:
        eligible={e['id'] for e in events if all(any(r in known for r in group) for group in e['requires'])};known.update(eligible)
    equal(len(known),36,'reachable campaign nodes')
    endings=sorted(x for x in known if x.startswith('End'));equal(len(endings),3,'reachable endings')
    equal((ROOT/'07_ROUTES/routes.json').read_bytes(),(ROOT/'Original/Project/07_ROUTES/routes.json').read_bytes(),'original routes')
    week=read('07_ROUTES/validation.json');equal(week['status'],'passed','week')
    equal(week['residents'],960,'residents');equal(week['households'],355,'households')
    mats=read('05_MATERIALS/material_catalog.json')['materials'];equal(len(mats),22,'material count')
    for m in mats:
        equal(set(m['maps']),{'basecolor','normal','orm'},m['id'])
        for path in m['maps'].values():
            with (ROOT/path).open('rb') as f:hdr=f.read(24)
            equal(hdr[:8],b'\x89PNG\r\n\x1a\n',path);equal(struct.unpack('>II',hdr[16:24]),(512,512),path)
    jobs=read('11_GENERATION_PROMPTS/complete_jobs/index.json')['jobs'];jobids=set()
    for item in jobs:
        rel=item['path'];kind=item['kind'];i=item['id'];raw=(ROOT/rel).read_bytes();equal(digest(raw),item['sha256'],rel)
        body,payload=raw.decode().rstrip('\r\n').rsplit('\n\n',1)
        packet=json.loads(payload);equal(packet['entity_id'],i,rel);equal(digest(payload.encode()),re.search(r'нагрузки ([a-f0-9]{64})',body).group(1),rel)
        if kind=='building':
            equal(packet['data']['damage_overlay'],read(f'03_BUILDINGS/states_v2/{i}.json'),rel+' final state')
        if kind=='npc' and not packet['data']['home_room']:raise ValueError(rel+' missing home room')
        jobids.add((kind,i))
    counts=Counter(k for k,_ in jobids);equal(dict(counts),{'building':1111,'asset':114,'npc':960,'street':53},'jobs')
    frontend=Links();frontend.feed((ROOT/'START_HERE.html').read_text('utf8'))
    for u in frontend.refs:
        loc=urlsplit(u)
        if recording and loc.path=='12_VALIDATION/report.json':continue
        if not loc.scheme and loc.path and not (ROOT/unquote(loc.path)).is_file():raise ValueError('missing link '+u)
    for a in areas:
        for rel in ['cards/'+a['id']+'.md','plans/'+a['id']+'.svg']:
            if not (ROOT/'03_BUILDINGS'/rel).is_file():raise ValueError('unavailable address link '+rel)
    blend=read('09_BLENDER/verification.json')
    if blend['checks_passed']<=0:raise ValueError('missing Blender verification')
    browser=read('12_VALIDATION/browser.json')
    equal(browser['passed'],True,'offline navigator')
    for name in ['01_chunks','02_runoff','03_engineering','04_activity','05_week']:
        layer=ROOT/('02_WORLD/layers/'+name+'.svg')
        if not layer.is_file() or layer.stat().st_size<1000:raise ValueError('missing layer '+name)
    with (ROOT/'14_ART/master-concept-reconstructed.png').open('rb') as f:header=f.read(24)
    equal(struct.unpack('>II',header[16:24]),(3072,3072),'new concept plate')
    engine={}
    for name in ['admission','world']:
        t=(ROOT/f'12_VALIDATION/godot-{name}.txt').read_text('utf-8-sig');m=re.search(r'passed=(\d+) failed=(\d+)',t)
        if not m or int(m[2]) or int(m[1])==0:raise ValueError('Godot test '+name)
        engine[name]=int(m[1])
    return {'status':'passed','original_git_blobs':len(git),'original_image_blob':'fd4d98ee26e26b5d2b2df9889dc7375d08cc81e5','buildings':len(areas),
            'building_counts':bstats['counts'],'streets':len(read('02_WORLD/city.json')['streets']),'population':week['residents'],
            'households':week['households'],'week_intervals':week['resident_week_intervals'],'outdoor_peak':week['outdoor_resident_peak'],
            'reference_routes':week['original_routes'],'jobs':dict(sorted(counts.items())),'dreams':len(dream),'reachable_campaign_events':len(known),
            'reachable_endings':endings,'browser_checks':browser['checks'],'technical_layers':5,'reconstructed_master_pixels':[3072,3072],
            'texture_sets':len(mats),'texture_files':len(mats)*3,'blender':blend['blender'],'blender_checks':blend['checks_passed'],'godot_4_3_checks':engine}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--record',action='store_true');args=ap.parse_args()
    report=run(recording=args.record)
    if args.record:
        (ROOT/'12_VALIDATION/report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print('manifest entries',write_manifest())
    check_manifest()
    print(json.dumps(report,ensure_ascii=False))

