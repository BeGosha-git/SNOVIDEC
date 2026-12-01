#!/usr/bin/env python3
"""Check delivered links, current jobs, tested script bytes and generated sample bytes."""
from pathlib import Path
from html.parser import HTMLParser
import ast,hashlib,json,re,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
errors=[];checks={}
def check(k,ok,detail=None):
    checks[k]={'passed':bool(ok),'detail':detail}
    if not ok:errors.append(k)
class Links(HTMLParser):
    def __init__(self):super().__init__();self.items=[]
    def handle_starttag(self,tag,attrs):
        for k,v in attrs:
            if k in ['href','src'] and v and not v.startswith(('#','http','data:')) and '${' not in v:self.items.append(v.split('#')[0])
page=(ROOT/'START_HERE.html').read_text();parser=Links();parser.feed(page);missing=[p for p in parser.items if not (ROOT/p).is_file()];check('offline_static_links_exist',not missing,missing)
js='\n'.join(re.findall(r'<script>(.*?)</script>',page,re.S));tmp=ROOT/'12_VALIDATION/navigator_syntax_check.js';tmp.write_text(js,encoding='utf8');r=subprocess.run(['node','--check',str(tmp)],capture_output=True,text=True);check('navigator_javascript_parses',r.returncode==0,r.stderr);tmp.unlink()
jobs=read('11_GENERATION_PROMPTS/complete_jobs/index.json');check('complete_jobs_count',jobs['count']==2238 and jobs['counts_by_kind']=={'building':1111,'asset':114,'npc':960,'street':53});check('all_complete_jobs_exist',all((ROOT/j['path']).is_file() and (ROOT/j['path']).stat().st_size==j['bytes'] for j in jobs['jobs']))
syntax=[]
for p in ROOT.rglob('*.py'):
    try:ast.parse(p.read_text(encoding='utf8'))
    except Exception as e:syntax.append(str(p.relative_to(ROOT))+':'+str(e))
check('all_python_sources_parse',not syntax,syntax)
engine=read('10_GODOT/crowd_v2/godot_engine_test_report.json');check('real_godot_1500_checks_passed',engine['passed'] and engine['exit_code']==0 and engine['checks']>=1500)
changed=[]
for rel,digest in engine['script_sha256'].items():
    p=ROOT/'10_GODOT/crowd_v2'/rel
    if not p.exists() or sha(p)!=digest:changed.append(rel)
check('tested_gdscript_bytes_match_delivery',not changed,changed)
glb=read('09_BLENDER/verified_ruin_examples/GLB_VERIFICATION.json');check('three_actual_glbs_verified',glb['passed'] and len(glb['exports'])==3)
bad=[]
for e in glb['exports']:
    p=ROOT/'09_BLENDER/verified_ruin_examples'/(e['building_id']+'_v2.glb');s=ROOT/'03_BUILDINGS/states_v2'/(e['building_id']+'.json')
    if not p.exists() or sha(p)!=e['sha256'] or sha(s)!=e['state_sha256']:bad.append(e['building_id'])
check('verified_sample_bytes_match_delivery',not bad,bad)
check('integrated_v2_passes',read('12_VALIDATION/integrated_v2_report.json')['passed'])
result={'passed':not errors,'errors':errors,'checks':checks,'scope':'Delivery integrity and existing meaningful checks, not whole-game completion'}
(ROOT/'12_VALIDATION/delivery_report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=False));sys.exit(0 if result['passed'] else 1)

