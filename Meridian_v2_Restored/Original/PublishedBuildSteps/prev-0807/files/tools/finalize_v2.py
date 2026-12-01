#!/usr/bin/env python3
"""Generate v2 delivery documentation, cross-linked offline navigator and activity chart."""
from pathlib import Path
import collections, html, json
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
def write(p,s):q=ROOT/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_text(s,encoding='utf8')
def main():
    census=read('06_RESIDENTS/census_summary.json');res=read('06_RESIDENTS/residents.json')['residents'];world=read('02_WORLD/data/world.json');bs=read('02_WORLD/data/buildings_seed.json');graph=read('02_WORLD/data/street_graph.json');si=read('03_BUILDINGS/states_v2/index.json');sc=si['counts'];smap={x['building_id']:x for x in si['buildings']};cap=read('07_ROUTES/outdoor_cap_validation.json');housing=read('06_RESIDENTS/active_housing_v2.json')['counts'];jobs=read('11_GENERATION_PROMPTS/complete_jobs/index.json');crowd=read('10_GODOT/crowd_v2/validation_report.json');rules=read('00_START/V2_RULES.json')
    summary={'version':'2.0','census':census,'building_states':sc,'active_housing':housing,'character_limits':rules,'continuous_outdoor_validation':cap,'complete_jobs':jobs['counts_by_kind'],'map_registration_completed':False}
    write('00_START/PROJECT_SUMMARY.json',json.dumps(summary,ensure_ascii=False,indent=2))
    examples=si['examples'];districts={d['id']:d['name_ru'] for d in world['districts']};dr='\n'.join(f"| {districts[k]} | {v} |" for k,v in census['district_population'].items())
    readme=f'''# Меридиан v2 — уцелевшие кварталы, руины, трубы и аномалии

**Текущая перепись: {len(res)} жителей. Жёсткий предел:1000. Снаружи: максимум500 персонажей во всём мире.**

Откройте `START_HERE.html` после распаковки. Каталог ищет здания поID, состоянию и аномалии, жителей по имени/занятию и открывает поэтажные схемы, индивидуальные паспорта и полные задания.

## Статус карты

В предыдущем пакете обнаружено расхождение:1111 технических корпусов не были поштучно сопоставлены домам выбранной картинки. **V2 не объявляет это исправленным.** Координаты остаются временной параметрической основой. В этой версии обновлены население, состояния каждого корпуса, подробные задания разрушений и труб, расписания и диспетчер наружного присутствия. Перед окончательным строительством утверждённого города нужна регистрация картинки, описанная в `00_START/MAP_REGISTRATION_STATUS_RU.md`.

## Состав города

| Показатель | Значение |
|---|---:|
| Нынешние жители, включая Нину, Дашу и Юра | {len(res)} |
| Фоновые жители | {census['background_residents']} |
| Домохозяйства | {census['households']} |
| Заселённые дома | {sc['inhabited']} |
| Корпуса без постоянных жильцов | {sc['nonhome']} |
| Руины | {sc['structural_ruin']} |
| Дома в трубах | {sc['pipe_engulfed']} |
| Руины, захваченные трубами | {sc['ruin_pipe_hybrid']} |
| Корпуса с определённой аномалией | {sc['anomalies']} |
| Доля аномальных среди корпусов без жильцов | {sc['anomalies']/sc['nonhome']:.1%} |
| Действующие жилые единицы | {housing['habitable_units']} |
| Заселённые / свободные пригодные единицы | {housing['occupied_units']} / {housing['habitable_unassigned_units']} |
| Пригодные спальные места / занятые | {housing['habitable_beds']} / {housing['occupied_beds']} |
| Сохранённые маршруты | {census['unique_routes']} |
| Индивидуальные полные задания | {jobs['count']} |
| Физически удаляемые прежние крыши | {sc['destroyed_roofs']} |
| Дополнительные маршруты труб захвата | {sc['pipe_routes']} |
| Заданные статические фрагменты мусора | {sc['rubble_pieces']} |

40 мест до1000 остаются незанятым резервом будущих жителей. Пустые кровати не создают автоматического права спавнить людей. Старые квартиры в руинах не являются свободным пригодным жильём. Корпуса действующих служб без постоянных жильцов имеют трубное состояние с защищёнными рабочими помещениями. Канонические сюжетные места также сохраняют необходимые внутренние помещения.

### Население районов

| Район | Жителей |
|---|---:|
{dr}

## Лимит500 для всех персонажей

Общий диспетчер использует440 мест для жителей переписи и60 для игрока/прочих персонажей. Именованный нынешний житель уже находится в переписи и не добавляется второй раз. Дети, посетители, актёры катсцен, человекоподобные аномалии, будущие животные и автоматы также учитываются. Статический насос и мусор персонажами не являются.

Слот резервируется ДО выхода, спавна или телепорта. Резервирование уже занимает место. При отказе персонаж ждёт внутри; видимых людей не удаляют ради нового появления. Выгрузка меша не освобождает логическое присутствие человека на улице. Чанки используют общий реестрID. Проверка загрузки сохранения атомарна и не допускает старую перепись4918.

Точная проверка всей непрерывной недели: пик **{cap['peak_week_outdoor_residents']} жителей снаружи**, {cap['peak_weekday']} {cap['peak_local_time']}. Проверено {cap['weekly_event_boundaries_checked']} границ событий. Консервативная огибающая произвольного сочетания рабочих и выходных шаблонов: **{cap['arbitrary_work_rest_template_mix_peak']}**. Даже эта огибающая вместе с60 специальными местами ниже500. Это проверка данных; отклонения игрового процесса всё равно проходят диспетчер.

Рабочие профили видимой толпы120/220/320 — цели для измерения, а не обещаниеFPS. 500 — потолок, не постоянная целевая численность.

## Что описано для каждого повреждённого здания

Исходная конструкция хранится в `03_BUILDINGS/specs`, обязательное текущее состояние — в `03_BUILDINGS/states_v2`:

- сохраняемые/удаляемые участки каждого этажа, чердака, стен, кровли, лестниц и проёмов;
- явные полигоны оставшихся перекрытий и закрытые геометрические срезы стен;
- судьба каждого исходного предмета: сохранить, удалить или заменить;
- численные оси трубXYZ, радиусы, материалы, фланцы, соединения, опоры и самостоятельные рамы;
- конкретные статические обломки с размерами, поворотами и seed;
- protected volumes для улицы, действующих помещений и доступа;
- тип и точный объём аномалии, визуальный признак, параметры, активация, звук и ограничения;
- материалы/PBR-текстуры, UV-масштаб,LOD, простая коллизия, локальный якорь и экспорт.

Для всех1111 корпусов есть отдельныеJSON, русское описание иSVG всех этажей. Старые поэтажныеSVG в `03_BUILDINGS/plans` показывают базовую конструкцию; текущее повреждение — в `03_BUILDINGS/states_v2/plans`. Нельзя экспортировать целую базовую крышу поверх разрушения.

## Материалы и аномалии

Используются общие22PBR-материала окружения и89PNG512², четыре семействаNPC-материалов и16PNG256². Нет уникального тяжёлого набора текстур для каждого обломка. Основной стиль01, локальная удержанная минута04 и работа механизмов05 сохранены.

Каталог `04_ASSETS/ruin_anomaly_catalog.json` описывает10 разных проявлений. Их неподвижные приспособления создаются в Blender; временное поведение, отражения, звук и частицы требуют интеграцииGodot. Вдали большинство аномалий остаётся спокойной геометрией. Реализованные приспособления не спавнят дополнительных людей. Фоновые проявления не добавляют ложные сюжетные улики и новых свидетелей.

## Генерация Blender

Пример руины: `{examples['structural_ruin']}`; смешанного состояния: `{examples['ruin_pipe_hybrid']}`; дома в трубах: `{examples['pipe_engulfed']}`; жилого дома: `{examples['maintained']}`.

```bash
blender --background --factory-startup --python 09_BLENDER/build_ruined_building.py -- --building {examples['structural_ruin']} --output output/v2 --save-blend --render-preview
```

Запускать из корня пакета. Полное самостоятельное задание: `11_GENERATION_PROMPTS/complete_jobs/building/{examples['structural_ruin']}_complete.txt`. Для другой сущности:

```bash
python3 11_GENERATION_PROMPTS/prepare_job.py --kind building --id {examples['pipe_engulfed']}
python3 11_GENERATION_PROMPTS/prepare_job.py --kind npc --id {res[0]['id']}
```

`09_BLENDER/verified_ruin_examples` содержит реально выполненные примеры и отчёты. Базовый `build_from_specs.py` используется v2генератором как библиотека; его прямойCLI заблокирован, чтобы случайно не собрать целый дом вместо руины. Последовательный запуск по зданиям/чанкам: `09_BLENDER/build_city_v2_batch.py`.

У отдельногоGLB вершины локальны относительно `anchor_xyz`; размещениеGodot `(anchor.x,anchor.z,-anchor.y)`. Перевод осейglTF выполняется один раз. Не накладывать на модель вторую целую оболочку.

## Навигация по пакету

| Папка | Содержимое |
|---|---|
|00_START|Правила1000/500, статус точности, порядок запуска|
|01_CANON|Сохранившийся город среди руин; стиль01/04/05 и канон|
|02_WORLD|Временная геометрия, карта состояний, районы, улицы, трубы и чанки|
|03_BUILDINGS|Базовые конструкции, состоянияv2, поэтажные планы, заселение|
|04_ASSETS|Модульные предметы и10типов аномалий|
|05_MATERIALS|ОбщиеPBR-текстуры|
|06_RESIDENTS|960карточек, семьи, внешность, активное жильё, миграцияID|
|07_ROUTES|Маршруты, шаблоны дней, непрерывная неделя и проверка пиков|
|08_GAMEPLAY|История, главы, свидетельства, сохранения и лимит персонажей|
|09_BLENDER|Генераторы и проверенные примеры разрушенных моделей|
|10_GODOT|Шейдерный стенд, глобальный диспетчер и его проверки|
|11_GENERATION_PROMPTS|Полные задания текущей версии|
|12_VALIDATION|Общие и независимые проверки|
|13_PRODUCTION|Этапы, оптимизация, местная генерация8/16ГБ и выпуск|
|14_ART|Исходные изображения и отмеченные пользователем области|

## Статус готовности

Это производственная спецификация, численные данные, код и проверенные примеры. Состояния всех корпусов описаны, но полный город из всех подробных повреждённыхGLB ещё не собран. Полный игровой путь, NavMesh, персонажные риги/анимации, все аномальные эффекты иFPS не объявляются проверенными. Точный статус запускаGodotдиспетчера приведён в `10_GODOT/crowd_v2/validation_report.json` и дополнительных отчётах рядом.

Перед окончательным художественным производством закрыть соответствие выбранной карте. При переселении или переносе зданий заново проверить всю неделю, protected volumes и лимит500. Оригинальныйv1 сохранён отдельно; текущие записи3958 исключённых жителей не должны появляться в игре.
'''
    write('README_RU.md',readme)
    # Draw an exact weekly event sweep; this is data visualization, not image generation.
    events=collections.Counter();week=read('07_ROUTES/weekly_schedules.json')
    for schedule in week['schedules']:
        for seg in schedule['segments']:
            if seg.get('space')=='outdoor':events[seg['start_s']]+=1;events[seg['end_s']]-=1
    times=[];counts=[];count=0
    for t,delta in sorted(events.items()):count+=delta;times.append(t/3600);counts.append(count)
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams['font.family']='DejaVu Sans'
    fig,ax=plt.subplots(figsize=(15,5),dpi=160);fig.patch.set_facecolor('#f1eddf');ax.set_facecolor('#faf8f0')
    ax.step(times,counts,where='post',color='#316f69',lw=1.4,label=f'Жители на улице: пик{max(counts)}')
    ax.fill_between(times,counts,[v+60 for v in counts],step='post',color='#d8b66e',alpha=.3,label='Дополнительно до60 специальных мест')
    ax.axhline(440,color='#b7783c',ls='--',lw=1,label='Предел пула жителей440');ax.axhline(500,color='#963f42',lw=1.5,label='Общий предел500')
    ax.set_xlim(0,168);ax.set_ylim(0,520);ax.set_xticks([12+24*i for i in range(7)],['Пн','Вт','Ср','Чт','Пт','Сб','Вс']);ax.set_ylabel('Персонажей снаружи');ax.set_title('Меридиан v2 · точный подсчёт по всем границам непрерывного недельного расписания')
    ax.legend(loc='upper right',fontsize=8);ax.grid(alpha=.2);fig.tight_layout();fig.savefig(ROOT/'02_WORLD/maps/v2_outdoor_week.png');plt.close(fig)
    homes=collections.Counter(n['home']['building_id'] for n in res)
    buildings=[{'id':b['id'],'name':b['name_ru'],'address':b['address'],'district':b['district_id'],'points':b['footprint_xy'],'state':smap[b['id']]['state'],'anomaly':smap[b['id']].get('anomaly_type'),'residents':homes[b['id']]} for b in bs]
    people=[{'id':n['id'],'name':n['name_ru'],'age':n['age'],'occupation':n.get('occupation',''),'building':n['home']['building_id'],'address':n['home'].get('address',next(b['address'] for b in bs if b['id']==n['home']['building_id']))} for n in res]
    data={'buildings':buildings,'people':people,'streets':[e['polyline_xyz'] for e in graph['edges']]}
    example_html=''
    for state,bid in examples.items():
        paths=list((ROOT/'09_BLENDER/verified_ruin_examples').rglob(bid+'_v2_preview.png'))
        if paths:
            path=paths[0];rel=str(path.relative_to(ROOT));parent=path.parent
            glbs=list(parent.glob(bid+'_v2.glb'));glb=str(glbs[0].relative_to(ROOT)) if glbs else ''
            example_html+=f'<article><h3>{bid} · {state}</h3><img src="{rel}" alt="Реальный Blender-рендер {bid}"><p><a href="{glb}">GLB</a> · <a href="03_BUILDINGS/states_v2/cards/{bid}.md">Подробное описание</a></p></article>'
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Меридианv2 · уцелевшие кварталы</title><style>
:root{--bg:#112728;--panel:#1b3636;--ink:#eee8d6;--gold:#d4bc83}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}header,main{padding:28px 5vw}h1{font:44px Georgia;color:var(--gold)}h2,h3{color:var(--gold)}a{color:#e4ce98}nav{display:flex;gap:18px;flex-wrap:wrap}.notice{padding:18px;border-left:4px solid #d29b71;background:#3b3430}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0}.stats div,.panel,article{background:var(--panel);padding:18px}.stats b{display:block;font-size:30px}.columns,.examples{display:grid;grid-template-columns:1fr 1fr;gap:20px}canvas,img{max-width:100%;height:auto}canvas{width:100%;background:#b7b39f}section{margin:24px 0}input,select{background:#102627;color:#f3e7cb;border:1px solid #789185;padding:12px;font:inherit;max-width:100%}input{width:100%;margin-bottom:10px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:9px;text-align:left;border-bottom:1px solid #49605b}.scroll{overflow:auto;max-height:480px}.hint{font-size:14px;color:#becdc2}button{cursor:pointer} @media(max-width:800px){.columns,.examples{grid-template-columns:1fr}.stats{grid-template-columns:1fr 1fr}h1{font-size:32px}}</style>
<header><h1>Меридианv2 · уцелевшие кварталы</h1><p>960жителей · руины, трубы и удержанная минута · Blender → Godot</p><nav><a href="README_RU.md">Руководство</a><a href="#city">Корпуса</a><a href="#people">Жители</a><a href="#crowd">Лимит500</a><a href="#models">Blender-примеры</a><a href="12_VALIDATION/integrated_v2_report.json">Проверкиv2</a></nav><p class="notice"><b>Статус карты:</b> координаты временные. Поштучное соответствие домам выбранного изображения ещё не выполнено. Эта версия обновляет состав населения, все состояния корпусов и правила оптимизации. <a href="00_START/MAP_REGISTRATION_STATUS_RU.md">Подробности</a></p><div class="stats"><div><b>960</b>постоянных жителей</div><div><b>165</b>заселённых домов</div><div><b>805</b>аномальных корпусов</div><div><b>500</b>общий наружный предел</div></div></header>
<main><section id="city" class="panel"><h2>Состояние каждого корпуса</h2><p>Светлый — жилой; серый — руина; бирюзовый — трубы; охра — смешанное состояние. Розовая точка — аномалия. Нажмите корпус для паспорта.</p><div class="columns"><canvas id="map" width="1200" height="1200"></canvas><div><input id="bq" placeholder="ID, адрес, название"><select id="filter"><option value="all">Все состояния</option><option value="maintained">Жилые</option><option value="structural_ruin">Руины</option><option value="pipe_engulfed">Трубы</option><option value="ruin_pipe_hybrid">Руины и трубы</option><option value="anomaly">С аномалией</option></select><div id="detail" class="panel">Выберите здание.</div><div class="scroll"><table><thead><tr><th>Корпус</th><th>Состояние</th><th>Жителей</th></tr></thead><tbody id="brows"></tbody></table></div></div></div><p><a href="02_WORLD/maps/01_city_master_plan.png">Большая карта состояний</a> · <a href="02_WORLD/maps/city_exact_vector.svg">SVG</a> · <a href="03_BUILDINGS/states_v2/index.json">Реестр состояний</a></p></section>
<section id="people" class="panel"><h2>Все960жителей</h2><input id="pq" placeholder="Имя, NPC-ID, занятие, адрес"><div class="scroll"><table><thead><tr><th>Житель</th><th>Возраст/занятие</th><th>Дом</th><th>Полное задание</th></tr></thead><tbody id="prows"></tbody></table></div><p class="hint">Первые100совпадений; поиск выполняется по всей новой переписи. Удалённые из старой переписи записи не спавнятся.</p></section>
<section id="crowd" class="panel"><h2>Единый предел500</h2><p>440мест жителей +60мест игрока и остальных персонажей. Резервирование входит в предел. Выгрузка меша не освобождает логическое наружное место. В текущей неделе пик190жителей.</p><img src="02_WORLD/maps/v2_outdoor_week.png" alt="Точная недельная численность на улице"><p><a href="07_ROUTES/outdoor_cap_validation.json">Проверка всех интервалов</a> · <a href="13_PRODUCTION/CROWD_BUDGET_V2_RU.md">Контракт движка</a> · <a href="10_GODOT/crowd_v2/validation_report.json">Проверки диспетчера</a></p></section>
<section id="models"><h2>Реальные проверенные Blender-примеры</h2><div class="examples">EXAMPLES</div><p class="hint">Статическая геометрия. Поведение аномалий, полныйNavMesh и художественный проход требуют дальнейшей интеграции.</p></section><section class="panel"><h2>Порядок работы</h2><p><a href="00_START/RUN_ORDER_RU.md">Порядок пересборки</a> · <a href="11_GENERATION_PROMPTS/01_MASTER_CODEX_PROMPT_RU.md">Master prompt</a> · <a href="13_PRODUCTION/RUIN_CITY_BUDGET_RU.md">Производительность</a> · <a href="06_RESIDENTS/active_housing_v2.json">Пригодное жильё</a></p></section></main>
<script>const DATA=PAYLOAD;const $=id=>document.getElementById(id);const esc=s=>{const d=document.createElement('div');d.textContent=String(s??'');return d.innerHTML};const colors={maintained:'#d8c38a',structural_ruin:'#655952',pipe_engulfed:'#598f8e',ruin_pipe_hybrid:'#a66c48'},labels={maintained:'жилой',structural_ruin:'руина',pipe_engulfed:'трубы',ruin_pipe_hybrid:'руина+трубы'};let selected=null;const canvas=$('map'),ctx=canvas.getContext('2d');const tr=p=>[p[0]/2048*1200,1200-p[1]/2048*1200];function draw(){ctx.fillStyle='#b8b59f';ctx.fillRect(0,0,1200,1200);ctx.lineWidth=2;ctx.strokeStyle='#e9dfc5';DATA.streets.forEach(s=>{ctx.beginPath();s.forEach((p,i)=>{let a=tr(p);i?ctx.lineTo(...a):ctx.moveTo(...a)});ctx.stroke()});DATA.buildings.forEach(b=>{ctx.beginPath();b.points.forEach((p,i)=>{let a=tr(p);i?ctx.lineTo(...a):ctx.moveTo(...a)});ctx.closePath();ctx.fillStyle=colors[b.state];ctx.fill();ctx.strokeStyle=b.id===selected?'#fff076':'#263c35';ctx.lineWidth=b.id===selected?3:.4;ctx.stroke();if(b.anomaly){let x=b.points.reduce((a,p)=>a+p[0],0)/b.points.length,y=b.points.reduce((a,p)=>a+p[1],0)/b.points.length;ctx.fillStyle='#efb2d4';ctx.beginPath();ctx.arc(...tr([x,y]),1.1,0,7);ctx.fill()}})}function select(id){selected=id;const b=DATA.buildings.find(b=>b.id===id);$('detail').innerHTML=`<h3>${b.id} · ${labels[b.state]}</h3><p>${esc(b.name)}<br>${esc(b.address)}<br>Жильцов:${b.residents} · Аномалия:${esc(b.anomaly||'нет')}</p><p><a href="03_BUILDINGS/states_v2/cards/${id}.md">Полное описание состояния</a><br><a href="03_BUILDINGS/states_v2/plans/${id}.svg">Все этажи с повреждениями</a><br><a href="03_BUILDINGS/states_v2/${id}.json">Численные повреждения/трубы</a><br><a href="03_BUILDINGS/occupancy/${id}.json">Жители и работа</a><br><a href="11_GENERATION_PROMPTS/complete_jobs/building/${id}_complete.txt">Полное заданиеGPT/Blender</a></p>`;draw()}function bf(){let q=$('bq').value.toLowerCase(),f=$('filter').value;let a=DATA.buildings.filter(b=>(b.id+' '+b.name+' '+b.address).toLowerCase().includes(q)&&(f==='all'||f===b.state||f==='anomaly'&&b.anomaly)).slice(0,100);$('brows').innerHTML=a.map(b=>`<tr><td><a href="#city" data-id="${b.id}">${b.id}</a><br>${esc(b.address)}</td><td>${labels[b.state]}${b.anomaly?' · '+b.anomaly:''}</td><td>${b.residents}</td></tr>`).join('');$('brows').querySelectorAll('a').forEach(a=>a.onclick=()=>select(a.dataset.id))}function pf(){let q=$('pq').value.toLowerCase();$('prows').innerHTML=DATA.people.filter(n=>(n.id+' '+n.name+' '+n.occupation+' '+n.address).toLowerCase().includes(q)).slice(0,100).map(n=>`<tr><td><a href="06_RESIDENTS/cards/${n.id}.md">${n.id}<br>${esc(n.name)}</a></td><td>${n.age}<br>${esc(n.occupation)}</td><td>${n.building}<br>${esc(n.address)}</td><td><a href="11_GENERATION_PROMPTS/complete_jobs/npc/${n.id}_complete.txt">Задание</a></td></tr>`).join('')}function inside(p,poly){let v=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){let a=poly[i],b=poly[j];if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])v=!v}return v}canvas.onclick=e=>{let r=canvas.getBoundingClientRect(),p=[(e.clientX-r.left)/r.width*2048,2048-(e.clientY-r.top)/r.height*2048],b=DATA.buildings.find(b=>inside(p,b.points));if(b)select(b.id)};$('bq').oninput=bf;$('filter').onchange=bf;$('pq').oninput=pf;draw();bf();pf();</script></html>'''
    page=page.replace('EXAMPLES',example_html).replace('PAYLOAD',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
    write('START_HERE.html',page)
    print('V2 documentation and navigator generated')
if __name__=='__main__':main()

