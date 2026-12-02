"""Compile the offline story atlas and its native Blender shot list."""
import html
import json
from pathlib import Path
from collections import defaultdict
BASE=Path(__file__).resolve().parent
def read(name):
    return json.loads((BASE/name).read_text('utf-8'))
def store(name,data):
    (BASE/name).write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n','utf-8')
def h(value):
    return html.escape(str(value),quote=True)
NAMES={'Ignat':'Игнат','Ada':'Ада','Miron':'Мирон','Lida':'Лида','Savva':'Савва','Lev':'Лев'}
def compile_atlas():
    events=read('events.json')
    dreams=read('dreams.json')['scenes']
    systems=read('mechanics.json')['systems']
    rows=[]
    counts=defaultdict(int)
    for kind, entries in [('event',events),('dream',dreams),('system',systems)]:
        for e in entries:
            key=e['id']
            scene='EVENTS' if kind=='event' else ('DREAM_'+e['witness'] if kind=='dream' else 'SYSTEMS')
            title=e.get('title',e.get('title_ru',key))
            n=counts[scene]; counts[scene]+=1
            first=1+n*96
            beats=[first+i for i in (0,18,32,52,71,95)]
            if kind=='event':
                body=e['action'];proof=e['knowledge_ru'];actor=e['where']
            elif kind=='dream':
                body=e['trigger_details_ru'];proof=e['response_ru'];actor=NAMES[e['witness']]
            else:
                body=e['run'];proof=e['result'];actor=e['title']
            rows.append(dict(kind=kind,id=key,title=title,scene=scene,collection='C.'+key,actor='Board.'+key,action='Read.'+key,frames=beats,body=body,proof=proof,cast=actor))
    store('shot_table.json',rows)
    dep={e['id']:e['requires'] for e in events}
    levels={}
    def level(k):
        if k not in levels:
            levels[k]=max((level(p)+1 for g in dep[k] for p in g),default=0)
        return levels[k]
    ranks=defaultdict(list)
    for e in events:ranks[level(e['id'])].append(e)
    w=244*max(map(len,ranks.values()))+34
    positions={e['id']:((w-244*len(row))/2+i*244+122,n*90+31) for n,row in ranks.items() for i,e in enumerate(row)}
    graph=[]
    for e in events:
        x,y=positions[e['id']]
        for g in e['requires']:
            for p in g:
                a,b=positions[p];mid=(b+y)/2
                graph.append(f'<path data-a="{p}" data-b="{e["id"]}" class="edge {"alt" if len(g)>1 else ""}" d="M{a} {b+17} C{a} {mid} {x} {mid} {x} {y-19}" marker-end="url(#arr)"/>')
    for e in events:
        k=e['id']; x,y=positions[k]
        graph.append(f'<a class="node" data-k="{k}" href="#ev-{k}" transform="translate({x} {y})"><title>{h(e["where"])} · {h(e["action"])}</title><rect x="-114" y="-17" width="228" height="34" rx="5"/><text y="5" text-anchor="middle">{h(e["title"])}</text></a>')
    htmlbits=['''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Сновидец · атлас постановки</title><style>
    *{box-sizing:border-box}body{margin:0;background:#10251f;color:#eee9d5;font:16px/1.52 system-ui}header,main{max-width:1400px;margin:auto;padding:1.3rem clamp(1rem,4vw,4rem)}h1,h2{font-family:Georgia;font-weight:normal}h1{font-size:clamp(2rem,5vw,4rem);margin:.2em 0}h2{font-size:1.8rem}a{color:#ebd095}nav{display:flex;flex-wrap:wrap;gap:.8rem}p{max-width:84ch}button{padding:.5rem;border:1px solid #9baf9b;background:#254638;color:#fff3cb;border-radius:4px;cursor:pointer}button[aria-pressed=true]{background:#dec28a;color:#152c24}.scroll{max-height:65vh;overflow:auto;border:1px solid #6e8c74}.node rect{stroke:#8eae98;fill:#294839}.node text{font:14px system-ui;fill:#fff4cd}.edge{stroke:#9aafa3;fill:none;stroke-width:1.6}.alt{stroke-dasharray:4 3}.dim{opacity:.14}.node:focus rect{stroke:#f6cb6a;stroke-width:3}details{border-top:1px solid #435e50;padding:.6rem}summary{cursor:pointer}small,dt{color:#c9bb93}dd{margin:0 0 .5rem}article{scroll-margin-top:1em;border-top:1px solid #476451;padding:.45rem 0}table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:.4rem;border-bottom:1px solid #435e50;vertical-align:top}code{color:#f8d68e}footer{margin:2rem 0}</style>
    <header>СНОВИДЕЦ / ПОСТАНОВОЧНЫЙ АТЛАС<h1>Когда отпустить дверь?</h1><p>В насосной один человек подал два сигнала. Спустя три века герой учится отличать настоящий ответ с другого берега. Нажмите на узел карты, чтобы узнать, чьими глазами увидеть свидетельство и что с ним делать дальше.</p><nav><a href="#graph">Карта выборов</a><a href="#events">36 событий</a><a href="#dreams">100 снов</a><a href="#systems">14 механик</a><a href="README.md">Стол в Blender</a></nav></header><main>
    <h2 id="graph">Ход расследования</h2><p>Все сплошные входы в узел обязательны. Пунктиром показана замена одного источника другим. К футляру ведут служебный план Ады и наблюдение Саввы. Готовый эпилог фиксируется только последним движением у рабочего щита.</p><div id="controls" hidden>Подсветить путь <button data-end="all">Весь граф</button><button data-end="EndSeal">Печать</button><button data-end="EndRelease">Размыкание</button><button data-end="EndHold">Удержание</button></div>''']
    htmlbits.append(f'<div class="scroll" tabindex="0"><svg width="{w}" height="{90*len(ranks)}" aria-label="Карта связей 36 событий"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0 L10 5 L0 10" fill="#9aafa3"/></marker></defs>'+''.join(graph)+'</svg></div>')
    htmlbits.append('<h2>Один оттиск на двоих</h2><p>После SplitTest существует одна пластинка. Передача Юру открывает козырёк и позднее даёт ответный заусенец сигнальщика. Передача Даше открывает вид под настилом; после прохода семьи видна сухая полоска от детской ладони. До живой панели можно оставить пластинку себе. Помощь службе меняет доступный ракурс и поздний след.</p>')
    htmlbits.append('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:1rem">')
    for img,title in [('preview_table.png','Кадр 27 · один нажим поднял оба флага'),('preview_handoff.png','Кадр 167 · оттиск принят на лестнице'),('preview_release.png','Кадр 310 · лоток после размыкания')]:
        htmlbits.append(f'<figure style="margin:0"><a href="{img}"><img loading="lazy" width="864" height="540" style="width:100%;height:auto" src="{img}" alt="{title}"></a><figcaption>{title}</figcaption></figure>')
    htmlbits.append('</div><h2 id="events">36 событий и три исхода</h2>')
    for e in events:
        k=e['id']
        gate=' и '.join('('+' или '.join(g)+')' for g in e['requires']) or 'С начала игры'
        htmlbits.append(f'<article id="ev-{k}"><h3>{h(e["title"])}</h3><small>{k} · {h(e["where"])} · {h(gate)}</small><p>{h(e["action"])}</p><ol>'+''.join('<li>'+h(m['physical_evidence_ru'])+'</li>' for m in e['marks'])+'</ol><p>'+h(e['knowledge_ru'])+'</p><p>'+h(e['epilogue'])+'</p></article>')
    htmlbits.append('<h2 id="dreams">100 снов</h2>')
    for w,name in NAMES.items():
        htmlbits.append('<h3>'+name+'</h3>')
        for d in [v for v in dreams if v['witness']==w]:
            fields=[('Завязка','onset_ru'),('Действие','trigger_details_ru'),('Что увидит игрок','response_ru'),('Как собрать','implementation_ru'),('Вмешательство','disruption_input_ru'),('Карточка до проверки','archive_initial_ru'),('Проверка времени','temporal_verification_ru'),('Два признака','required_two_signs_ru'),('Свет и Тень','shadow_staging_ru')]
            htmlbits.append('<details><summary>'+h(d['id'])+' · '+h(d['title_ru'])+'</summary><dl>'+''.join('<dt>'+label+'</dt><dd>'+h(d[key])+'</dd>' for label,key in fields)+'</dl></details>')
    htmlbits.append('<h2 id="systems">14 механик</h2>')
    for m in systems:htmlbits.append('<details><summary>'+h(m['title'])+'</summary><dl>'+''.join('<dt>'+ru+'</dt><dd>'+h(m[k])+'</dd>' for k,ru in [('unlock','Первое основание'),('run','Действие'),('result','Результат'),('recovery','Повтор и ошибка')])+'</dl></details>')
    htmlbits.append('<footer><a href="shot_table.json">Таблица всех 150 постановочных дорожек</a> · <a href="#graph">Вернуться к карте</a></footer></main>')
    htmlbits.append('''<script>document.querySelector('#controls').hidden=false;const deps='''+json.dumps(dep)+''';function select(k){const set=new Set();function visit(p){if(set.has(p))return;set.add(p);deps[p].flat().forEach(visit)}if(k!=='all')visit(k);document.querySelectorAll('.node').forEach(n=>n.classList.toggle('dim',k!=='all'&&!set.has(n.dataset.k)));document.querySelectorAll('.edge').forEach(n=>n.classList.toggle('dim',k!=='all'&&!(set.has(n.dataset.a)&&set.has(n.dataset.b))));document.querySelectorAll('[data-end]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.end===k))}document.querySelectorAll('[data-end]').forEach(b=>b.onclick=()=>select(b.dataset.end));select('all')</script></html>''')
    (BASE/'index.html').write_text(''.join(htmlbits),'utf-8')
if __name__=='__main__':
    compile_atlas()

