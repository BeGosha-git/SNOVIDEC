"""Build the offline lookup, validate local links and package the exact approved file set."""
from pathlib import Path
from html.parser import HTMLParser
import argparse
import hashlib
import json
import re
import tempfile
from urllib.parse import urlsplit,unquote
from zipfile import ZipFile,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_bytes())
def files():
    return sorted(p for p in ROOT.rglob('*') if p.is_file() and not {'.git','__pycache__'}.intersection(p.relative_to(ROOT).parts)
                  and p.suffix.lower() not in ('.pyc','.blend1','.tmp','.part') and p.name!='MANIFEST.json')
def checksum(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def lookup():
    data=[]
    for folder,name in [('addresses','Дом'),('streets','Улица'),('residents','Житель'),('props','Предмет')]:
        for p in sorted((ROOT/'design'/folder).glob('*.json')):
            d=read(p);title=(d['address']+' · '+d['kind'] if name=='Дом' else d['name'] if name=='Улица' else
                d['resident']['name_ru'] if name=='Житель' else d['art']['name_ru'])
            data.append([name,d['id'],title,p.relative_to(ROOT).as_posix()])
    assert len(data)==2238
    (ROOT/'design/index-data.js').write_text('const MERIDIAN='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';\n','utf8')

class Resources(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        self.links.extend(v for k,v in attrs if k in ('src','href') and v)

def validate():
    missing=[]
    for p in files():
        if p.suffix.lower() not in ('.html','.md'):continue
        source=p.read_text('utf-8-sig')
        if p.suffix=='.html':
            parser=Resources();parser.feed(source);refs=parser.links
        else:refs=re.findall(r'\[[^\]]*\]\(([^)]+)\)',source)
        for ref in refs:
            url=urlsplit(ref.strip('<>'))
            if url.scheme=='data' or ref.startswith('#'):continue
            if url.scheme or not (p.parent/unquote(url.path)).exists():missing.append([str(p.relative_to(ROOT)),ref])
    if missing:raise ValueError('Broken references '+repr(missing[:12]))
    for expected in ('validation/world.json','characters/verification.json','props/validation.json','story/verification.json','validation/visual_trials.json','validation/looks_native.json','validation/browser.json','shader_study/verification.json','visual_trials/looks/verification.json'):
        assert (ROOT/expected).is_file(),expected
    trials=read(ROOT/'validation/visual_trials.json');assert len(trials['trials'])==3
    assert len(read(ROOT/'validation/looks_native.json'))==3
    assert len(read(ROOT/'visual_trials/looks/verification.json')['streets'])==3
    assert read(ROOT/'validation/browser.json')['passed'] is True
    district=ROOT/'district_visual'
    evidence=read(district/'verification.json')
    assert evidence['verified_cadastral_ids']==150
    assert evidence['blend_sha256']==checksum(district/'D01.blend')
    assert len(evidence['camera_checks'])==5
    base=read(district/'baseline.json')
    assert len(base['cameras'])==evidence['camera_pairs']==5
    assert base['revision']==evidence['previous_revision']
    for i,view in enumerate(base['cameras'],1):
        assert view['sha256']==checksum(district/f'before-{i:02}.jpg')
    assert evidence['physical_contacts']['buildings']==288
    for view in evidence['camera_checks']:
        assert view['sha256']==checksum(district/view['image'])
    for required in ('before-01.jpg','before-02.jpg','contact.jpg','hero-compare.jpg','STYLE.md'):
        assert (district/required).is_file(),required

def manifest():
    rows=[dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=checksum(p)) for p in files()]
    (ROOT/'MANIFEST.json').write_text(json.dumps(dict(algorithm='sha256',files=rows),ensure_ascii=False,indent=1)+'\n','utf8')
    return rows
def pack(target,review):
    rows=read(ROOT/'MANIFEST.json')['files']
    def in_review(path):
        return path.startswith(('visual_trials/','shader_study/')) or path in ('validation/visual_trials.json','validation/looks_native.json','images/shader-reference-author.png')
    with tempfile.NamedTemporaryFile(dir=target.parent,suffix='.tmp',delete=False) as f:tmp=Path(f.name)
    try:
        with ZipFile(tmp,'w',ZIP_DEFLATED,compresslevel=4) as arc:
            for row in rows:
                rel=row['path']
                if review and not in_review(rel):continue
                arc.write(ROOT/rel,('' if review else 'Meridian_Blender/')+rel)
            if review:
                arc.writestr('index.html','<!doctype html><html lang=ru><meta charset=utf-8><title>Меридиан</title><h1>Визуальные пробы</h1><p><a href="visual_trials/looks/index.html">Три улицы в четырёх вариантах · сравнить до и после</a></p><p><a href="shader_study/index.html">Материалы на контрольной лестнице</a></p><p><a href="visual_trials/index.html">Исходные три улицы</a></p></html>')
            else:arc.write(ROOT/'MANIFEST.json','Meridian_Blender/MANIFEST.json')
        with ZipFile(tmp) as arc:
            for row in rows:
                rel=row['path']
                if review and not in_review(rel):continue
                with arc.open(('' if review else 'Meridian_Blender/')+rel) as source:
                    if hashlib.file_digest(source,'sha256').hexdigest()!=row['sha256']:raise ValueError(rel)
        tmp.replace(target)
    finally:tmp.unlink(missing_ok=True)
    print('ZIP',target,target.stat().st_size,checksum(target),flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--lookup',action='store_true');parser.add_argument('--record',action='store_true')
    parser.add_argument('--archive',type=Path);parser.add_argument('--review-archive',type=Path);args=parser.parse_args()
    if args.lookup or args.record:lookup()
    if args.record:
        validate();print('MANIFEST',len(manifest()))
    if args.archive:pack(args.archive.resolve(),False)
    if args.review_archive:pack(args.review_archive.resolve(),True)
