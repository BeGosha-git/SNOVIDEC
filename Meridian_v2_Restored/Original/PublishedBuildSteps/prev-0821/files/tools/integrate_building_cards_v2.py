#!/usr/bin/env python3
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
si=read('03_BUILDINGS/states_v2/index.json');states={r['building_id']:r for r in si['buildings']}
for bid,state in states.items():
    p=ROOT/'03_BUILDINGS/cards'/(bid+'.md');txt=p.read_text();txt=txt.split('\n## Жители, работа и личные вещи')[0];txt=txt.split('\n## V2 — текущее заселение')[0]
    if '<!-- END_V2_HEADER -->' in txt:txt=txt.split('<!-- END_V2_HEADER -->',1)[1].lstrip()
    occ=read('03_BUILDINGS/occupancy/'+bid+'.json')
    header=f'''# {bid} — текущее состояниеv2: {state['state']}

**Постоянных жильцов:{len(occ['residents'])}. Аномалия:{state.get('anomaly_type') or 'нет'}.**

Обязательное текущее описание: `03_BUILDINGS/states_v2/cards/{bid}.md`; поэтажные повреждения:`03_BUILDINGS/states_v2/plans/{bid}.svg`; точные операции:`03_BUILDINGS/states_v2/{bid}.json`. Полное задание:`11_GENERATION_PROMPTS/complete_jobs/building/{bid}_complete.txt`.

Ниже конструктивная основа ДО применения повреждений. Её помещения/крыша/предметы не гарантированно сохраняются в текущем состоянии. Применить всеудаления/заменыv2 перед экспортом. Корпус имеет временные координаты; соответствие дому на выбранной картинке не установлено.

<!-- END_V2_HEADER -->

'''
    lines=['\n## V2 — текущее заселение','',f"Жильцов:{len(occ['residents'])}; работников/назначений:{len(occ['workers'])}. Появление только по новойпереписи/расписанию и общему наружному допуску500.",'']
    for n in occ['residents']:lines.append(f"- {n['id']} — {n['name_ru']}; домохозяйство{n['household_id']}; {n['unit_id']}; {n['room_id']}; кровать{n['bed_id']}; вещь{n['personal_item_id']}.")
    for n in occ['workers']:lines.append(f"- Работает {n['id']} — {n['name_ru']}: {n.get('occupation','')}; {n['work']['room_id']}.")
    if not occ['residents']:lines.append('Постоянных жителей нет. Бывшие места сна и вещи применяются только по операциям текущего состояния; не создавать жильцов из старойвместимости.')
    lines.append('\nПодробности и личные вещи:03_BUILDINGS/occupancy/'+bid+'.json.')
    p.write_text(header+txt+'\n'+'\n'.join(lines)+'\n',encoding='utf8')
p=ROOT/'02_WORLD/data/buildings_index.csv'
with p.open(encoding='utf8',newline='') as f:rr=list(csv.DictReader(f))
for r in rr:
 st=states[r['id']];r['state_v2']=st['state'];r['resident_count_v2']=st['resident_count'];r['anomaly_v2']=st.get('anomaly_type') or '';r['image_registered']='false'
with p.open('w',encoding='utf8',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
print('Updated1111building cards and current state CSV')

