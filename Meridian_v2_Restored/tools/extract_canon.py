"""Read only the atlas attached in conversation 01. Produce portable canonical documents."""
from pathlib import Path
from bs4 import BeautifulSoup
from html import escape
import json,zipfile
ROOT=Path(__file__).resolve().parents[1]
dest=ROOT/'01_CANON'
def txt(el):return el.get_text(' ',strip=True)
def block_text(el):
    if el.name=='table':
        rows=[[txt(c).replace('|','\\|') for c in row.select('th,td')] for row in el.select('tr')]
        if not rows:return ''
        return '\n'.join('| '+' | '.join(r)+' |' for r in rows[:1]+[['---']*len(rows[0])]+rows[1:])+'\n\n'
    if el.name in ('a','summary','p','li','h2','h3','h4'):
        s=txt(el)
        if s.startswith('Открыть Markdown'):return ''
        pref={'h2':'# ','h3':'### ','h4':'#### ','summary':'## ','li':'- '}.get(el.name,'')
        return pref+s+'\n\n'
    return ''.join(block_text(c) for c in el.children if getattr(c,'name',None))
def js_write(path,name,obj):
    raw=json.dumps(obj,ensure_ascii=False,separators=(',',':'))
    path.write_text('const '+name+' = '+raw+';\n','utf8')
def build():
    dest.mkdir(exist_ok=True)
    with zipfile.ZipFile(ROOT/'Original/initial-atlas.zip') as z:
        def get(name):return z.read(next(n for n in z.namelist() if n.endswith('/'+name)))
        first=BeautifulSoup(get('index.html'),'html.parser');camp=BeautifulSoup(get('campaign.html'),'html.parser')
    for key,d,file in [('story',camp,'Сюжет.md'),('route',camp,'Расследование.md'),('city',first,'Жизнь города.md'),('combat',first,'Тени.md'),('dreams',first,'Сны.md'),('canon',first,'Мир.md'),('collection',first,'Архивные персонажи и объекты.md'),('assets',first,'Архивный каталог.md')]:
        section=d.select_one('#'+key)
        (dest/file).write_text(block_text(section),'utf8')
    dreams=[]
    for el in first.select('#dreams details.dream'):
        name=txt(el.summary).removeprefix(el['id']).strip()
        parts={}
        for para in el.select('p'):
            if para.strong:parts[txt(para.strong).rstrip('.')]=txt(para).removeprefix(txt(para.strong)).strip()
        dreams.append({'id':el['id'],'name':name,'witness':el['data-witness'],'shadow':el['data-shade'],'fields':parts})
    rows=[]
    for row in camp.select('#route tr'):
        cells=[txt(c) for c in row.select('td')]
        if not cells:continue
        k,requirements,where,action,after=cells;rows.append({'id':k,'requires':[] if requirements=='—' else [x.split('/') for x in requirements.split()],'where':where,'action':action,'after':after})
    assert len(dreams)==100 and len(rows)==36
    labels={'Печать.':'EndSeal','Размыкание.':'EndRelease','Удержание.':'EndHold'}
    epilogues={labels[txt(el)]:txt(el.parent).removeprefix(txt(el)).strip() for el in camp.select('#story strong') if txt(el) in labels}
    assert len(epilogues)==3
    for row in rows:
        if row['id'] in epilogues:row['epilogue']=epilogues[row['id']]
    assert all(i in {r['id'] for r in rows} for r in rows for group in r['requires'] for i in group)
    for file,data in [('dreams.json',dreams),('campaign.json',rows)]:(dest/file).write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
    js_write(dest/'campaign-data.js','events',rows);js_write(dest/'dreams-data.js','dreams',dreams)
if __name__=='__main__':build()

