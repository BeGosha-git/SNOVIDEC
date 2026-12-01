"""Rebuild a playable, attributed population using only the recovered public sources. Python 3.9+."""
from pathlib import Path
from collections import Counter, defaultdict
from functools import lru_cache
import heapq
import json
import math
import random
import shutil

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'Original' / 'Project'
EXTRACT = ROOT / 'Original' / 'Extracted'
PEOPLE = ROOT / '06_RESIDENTS'
TRAVEL = ROOT / '07_ROUTES'
DAY = 86400
WEEK = 7 * DAY
RNG = random.Random(12012026)


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    with path.open('w', encoding='utf-8', newline='\n') as stream:
        json.dump(data, stream, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        stream.write('\n')


TRAVEL.mkdir(exist_ok=True)
summary = read(SRC / '00_START' / 'PROJECT_SUMMARY.json')
base = summary['census']
catalog = {b['id']: b for b in read(SRC / '03_BUILDINGS' / 'building_index.json')['buildings']}
evidence = read(EXTRACT / 'жители.json')
roads_file = SRC / '07_ROUTES' / 'routes.json'
routes = read(roads_file)['routes']
legs = {r['id']: r for r in routes}
doors = sorted({r['start_node_id'][2:] for r in routes})
assert set(doors) == {r['end_node_id'][2:] for r in routes}
homes = [h for h in doors if catalog[h]['beds']]
assert len(homes) == 165 and len(doors) == 190
# The original retained enclaves have separated ranges of building identifiers.
district_bounds = [110, 235, 290, 417, 516, 671, 727, 912]
district = {h: 'D%02d' % next(i for i, hi in enumerate(district_bounds, 1) if int(h[1:]) <= hi) for h in homes}
targets = base['district_population']
sources = {k:v for k,v in evidence.items() if v.get('name_ru')}
assert len(sources) == 11 and len(evidence) == 960

# Each edge is an original, directed door-to-door route. Intermediate doors join in the street.
network = defaultdict(list)
for r in routes:
    origin, dest = r['start_node_id'][2:], r['end_node_id'][2:]
    if origin != dest:
        network[origin].append((dest, r['effort_distance_m'], r['id']))


@lru_cache(None)
def paths(start):
    dist, trail, queue = {start: 0}, {start: []}, [(0, start)]
    while queue:
        cost, node = heapq.heappop(queue)
        if cost != dist[node]:
            continue
        for dest, effort, route in network[node]:
            candidate = cost + effort
            if candidate < dist.get(dest, math.inf):
                dist[dest], trail[dest] = candidate, trail[node] + [route]
                heapq.heappush(queue, (candidate, dest))
    assert len(dist) == len(doors)
    return dist, trail


def journey(a, b):
    return paths(a)[1][b]


def travel_seconds(a, b, speed):
    return sum(max(1, math.ceil(legs[r]['effort_distance_m'] / speed)) for r in journey(a,b))


# Five service functions are identified by surviving records. Other allocations reproduce
# the counts in the original selection script and remain explicitly provisional.
desired = {'bakery':5,'small_tavern':4,'metalworker_repair':9,'carpenter_workshop':5,'weaver_workshop':5,
           'port_warehouse':4,'boarding_house':2,'rope_sail_workshop':4,'laundry_mangle':3,'school':5,
           'clinic':3,'civic':4,'pump_station':4,'palace':1,'bell_tower':1,'market_hall':3,
           'bookbinder_shop':4,'residential_courtyard':10}
fixed_kind = {'B00050':'market_hall','B00138':'pump_station','B00250':'pump_station','B00479':'pump_station','B00908':'pump_station'}
service_kind = dict(fixed_kind)
service_kind['B00080'] = 'residential_courtyard'  # Original local caretaker, exact room.
service_kind['B00915'] = 'palace'  # Provisional upland palace in the map reconstruction.
raw_services = [b for b in doors if b not in homes and b not in service_kind]
ranking = sorted(h for h in homes if h not in service_kind)
ranking.sort(key=lambda h: (-len(network[h]),h))
# Spread service rooms over the eight enclaves instead of placing 51 shops by the harbour.
extra = []
for i in range(len(homes)):
    for d in targets:
        by_d = [h for h in ranking if district[h] == d]
        if i < len(by_d):
            extra.append(by_d[i])
    if len(extra) >= 50:
        break
available = raw_services + extra[:50]
# Place nearby schools/counters at different ends of the list.
roles = [kind for turn in range(max(desired.values())) for kind,count in desired.items()
         if turn < count - list(service_kind.values()).count(kind)]
assert len(roles) == len(available)
for b, kind in zip(available,roles):
    service_kind[b] = kind
assert Counter(service_kind.values()) == desired
services_by_kind = {k:[b for b,v in service_kind.items() if v == k] for k in desired}

# One named family per occupied unit. Preserve the exact four documented households.
units = {}
for h in homes:
    b = catalog[h]
    for f in range(1,b['units']+1):
        u = f'{h}_F{f:02}_U01'
        rooms = f'{h}_F{f:02}'
        units[u] = dict(id=u, building_id=h, district_id=district[h], room_id=rooms+'_R06',
                        bed_ids=[f'{rooms}_BED{n:02}' for n in range(1,b['beds']//b['units']+1)])
assert len(units)==386 and sum(len(u['bed_ids']) for u in units.values())==1416
fixed_home = {k:v['home'] for k,v in sources.items() if 'home' in v}
fixed_members = defaultdict(list)
for k,v in fixed_home.items():
    fixed_members[v['unit_id']].append(k)
vacancies = [u for u in units if not u.endswith('F01_U01') and u not in fixed_members]
RNG.shuffle(vacancies)
empty = set(vacancies[:31])
occupied = [u for u in units if u not in empty]
size = {u:len(fixed_members.get(u,[])) or 1 for u in occupied}
hhid = {u:fixed_home[m[0]]['household_id'] for u,m in fixed_members.items()}
for i,u in enumerate(occupied,1):
    hhid.setdefault(u,f'RH{i:04}')
for d,target in targets.items():
    pool = [u for u in occupied if units[u]['district_id']==d]
    while sum(size[u] for u in pool) < target:
        eligible = [u for u in pool if u not in fixed_members and size[u]<len(units[u]['bed_ids'])]
        assert eligible, d
        size[RNG.choice(eligible)] += 1
    assert sum(size[u] for u in pool)==target
ids=sorted(evidence)
members,people,households = {},{},[]
for u in occupied:
    members[u] = list(fixed_members.get(u,[]))
for d,target in targets.items():
    district_ids, ids = ids[:target], ids[target:]
    free = iter([n for n in district_ids if n not in fixed_home])
    for u in occupied:
        if units[u]['district_id'] != d:
            continue
        members[u].extend(next(free) for _ in range(size[u]-len(members[u])))
    assert next(free,None) is None
assert not ids
pinned_people = set(sources)
# The same three canonical names occur in v2 but their binding to NPC IDs was lost.
canon = {}
for d,name in [('D01','Нина'),('D02','Даша'),('D03','Юр')]:
    pid = next(m[0] for u,m in members.items() if units[u]['district_id']==d and
               len(m)>1 and m[0] not in pinned_people)
    canon[pid]=name
special = pinned_people | set(canon)
# Assign minors only into households with a designated adult. Household guardians for younger
# pupils and all preschoolers work from home. Older students can travel with siblings.
pool = [u for u,m in members.items() if len(m)>=2 and not (set(m)&special)]
RNG.shuffle(pool)
preschool, students, caregivers, escort = set(),set(),{},{}
def assign_children(total,collect,available,needs_escort):
    remaining=total
    for u in available[:]:
        if not remaining:
            break
        m=members[u]
        selected=m[1:1+min(remaining,len(m)-1)]
        collect.update(selected)
        for child in selected:
            caregivers[child]=m[0]
            if needs_escort:
                escort[child]=m[0]
        remaining-=len(selected)
        available.remove(u)
    assert remaining==0
pool.sort(key=lambda u:-len(members[u]))
assign_children(87,preschool,pool,True)
young_students=set()
assign_children(75,young_students,pool,True)
assign_children(78,students,pool,False)
students |= young_students
home_carers=set(escort.values())
assert len(home_carers)<=base['occupations']['home_outwork']
age={}
for k in sorted(preschool): age[k]=RNG.randint(0,5)
for k in sorted(young_students): age[k]=RNG.randint(6,11)
for k in sorted(students-young_students): age[k]=RNG.randint(12,17)
adults=[n for n in sorted(evidence) if n not in age]; RNG.shuffle(adults)
for p in list(caregivers.values()) + list(canon):
    if p in adults:
        adults.remove(p); adults.append(p)
for i,p in enumerate(adults):
    age[p]=RNG.randint(68,82) if i<21 else RNG.randint(18,39) if i<340 else RNG.randint(40,67)
jobs={k:'school_student' for k in students}
jobs.update(dict.fromkeys(preschool,'preschool_care'))
jobs.update(dict.fromkeys(home_carers,'home_outwork'))
jobs.update({p: {'Нина':'pump_station','Даша':'laundry_mangle','Юр':'metalworker_repair'}[name] for p,name in canon.items()})
jobs.update({'NPC00390':'residential_courtyard','NPC00509':'market_hall','NPC00513':'market_hall'})
elderly=[p for p in adults if age[p]>=68 and p not in jobs]
jobs.update(dict.fromkeys(elderly[:16],'retired'))
assert list(jobs.values()).count('retired')==16
rest=[p for p in adults if p not in jobs]; RNG.shuffle(rest)
for kind,n in base['occupations'].items():
    needed=n-list(jobs.values()).count(kind)
    assert needed>=0
    jobs.update(dict.fromkeys(rest[:needed],kind));rest=rest[needed:]
assert not rest and Counter(jobs.values())==base['occupations']

archetypes = {
 'boarding_house':('ночлежка','дежурный по этажу|смотритель бельевой','бирка от сундука'),
 'metalworker_repair':('ремонтная мастерская','слесарь по замкам|медник|наладчик приводов','стальное колечко с образцами резьбы'),
 'weaver_workshop':('ткацкая мастерская','ткач|навойщик|красильщик пряжи','шпулька с льняной нитью'),
 'carpenter_workshop':('столярная мастерская','столяр по рамам|сборщик ставен','угольник со сбитым углом'),
 'rope_sail_workshop':('канатная мастерская','такелажник|парусный подмастерье','короткая бухта просмоленного шпагата'),
 'bakery':('пекарня','пекарь|дежурный у расстойного шкафа','лопатка для скребка'),
 'civic':('городская служба','учётчик смен|смотритель водомерных реек|распорядитель склада','латунный зажим для ведомостей'),
 'school':('школа','учитель письма|учитель счёта|хранитель учебных досок','пенал с запасным грифелем'),
 'laundry_mangle':('прачечная','валяльщик белья|смотритель катка|приёмщик белья','буковая прищепка с меткой'),
 'small_tavern':('трактир','кухонный помощник|разливщик|заведующий печью','надколотая ложка'),
 'port_warehouse':('портовый склад','кладовщик|проверяющий тары|упаковщик','бирка от бывшего в ремонте ящика'),
 'residential_courtyard':('дворовая служба','хозяйственный мастер|смотритель ворот','складная дверная мерка'),
 'clinic':('амбулатория','фельдшер|смотритель белья|регистратор пациентов','футляр для чистых платков'),
 'bookbinder_shop':('переплётная мастерская','переплётчик|резчик бумаги','костяная гладилка'),
 'market_hall':('крытый рынок','весовщик рынка|торговец рыбой|приёмщик корзин','складная рыночная гирька'),
 'pump_station':('насосная станция','машинист насоса|обходчик сливных клапанов|смотритель водомерного стекла','латунная метка уровня'),
 'bell_tower':('колокольный пост','проверяющий подвес|дежурный звонарь','войлочная накладка молотка'),
 'palace':('дворцовая служба','архивный служитель|хранитель лестничных ключей','ключик от футляра'),
 'retired':('дом','на пенсии','карманная коробка настольных костей'),
 'school_student':('школа','ученик','грифельная доска в чехле'),
 'home_outwork':('домашняя мастерская','надомник по ремонту тары|штопальщик чехлов|надомник по переплёту','деревянный ящик мелкого инструмента'),
 'preschool_care':('дом','дошкольник','деревянная игрушка на шнурке')
}
male='Аркадий Виктор Леонид Тимофей Алексей Назар Егор Семён Глеб Роман Пётр Борис Фёдор Ян Олег Илья Лука Матвей Савелий Георгий'.split()
female='Арина Ульяна Любовь Полина Софья Марина Валерия Анна Злата Ева Тамара Вера Оксана Рита Алёна Варвара Ирина Ольга Инна Таисия'.split()
families='Белов Берегов Булавин Ветров Гвоздев Грачёв Громов Дроздов Жилин Жуков Зимин Зорин Зотов Карпов Киселёв Климов Кожухов Котов Круглов Ларин Лесков Логинов Луговой Мельников Миронов Морозов Мухин Носов Осипов Павлов Петухов Рябов Седов Ситников Соколов Соловьёв Столяров Титов Фомин Хромов Чижов Шаров Шумов Щеглов Юдин Яшин'.split()
fpat='Ильинична Павловна Егоровна Леонидовна Аркадьевна Григорьевна Алексеевна Петровна Мироновна Александровна'.split()
mpat='Ильич Павлович Егорович Леонидович Аркадьевич Григорьевич Алексеевич Петрович Миронович Александрович'.split()
coats=['стёганая куртка','короткий непромокаемый плащ','плотная накидка с капюшоном','льняная безрукавка поверх рубахи','длинное пальто с капюшоном','вощёная куртка с подкладкой','короткий тужурок']
colors=['чернильно-синий','табачный','цвет еловой хвои','выгоревший кирпичный','ржаво-бурый','серо-голубой','угольный','серо-оливковый','тёплый серый']
repairs=['две узкие штопки на рукаве','заплата вровень с нижним краем','заменённая деревянная пуговица','косой ручной шов на кармане','лоснящийся правый манжет','шнурок вместо верхней застёжки','подшитая изнутри пола']
habits=['проверяет ногой первую мокрую ступень','на прощание касается косяка запястьем','проверяет застёжку перед спуском','пропускает встречных у поворота лестницы','берегёт подошвы, спускаясь боком по камню','смотрит на метку воды, проходя мимо ворот','на остановке переносит вес на пятки']
textures=['полированные от воды деревянные кромки','лоск холста на сгибе','потемневшие латунные края','шероховатая набойка','смытая краска у хвата','заштопанный внутренний шов']
marks=['три короткие риски','зелёная тесёмка','кольцо потёртой тесьмы','старое пятно воска','косая зарубка','обмотка из льна','шнур с двумя узлами']
used_names={v['name_ru'] for v in sources.values()}
services={b:{'building_id':b,'function':kind,'label_ru':archetypes[kind][0],
             'room_id':b+'_F00_R05','assignment_origin':'source' if b in fixed_kind else 'reconstruction',
             'home_building':b in homes,'protected_interior':True} for b,kind in service_kind.items()}

def nearest(h,options):
    return min(options,key=lambda b:(paths(h)[0][b]+paths(b)[0][h],b))

def find_service(h,kind):
    return nearest(h,services_by_kind[kind])

items=[]
for u,m in members.items():
    unit=units[u]; h=unit['building_id']
    hh=hhid[u]
    surname=RNG.choice(families)
    kids=[p for p in m if age[p]<18]
    guardian=caregivers[kids[0]] if kids else None
    # An original listed worker in a mixed household keeps the exact room and job.
    for index,pid in enumerate(m):
        source=sources.get(pid,{})
        woman=RNG.choice([True,False])
        if pid in canon: woman=canon[pid]!='Юр'
        if source.get('name_ru'): woman=source['name_ru'].split()[1].endswith(('на','ична'))
        if pid in canon or source.get('name_ru'):
            name=canon.get(pid,source.get('name_ru'))
        else:
            family=(surname[:-2]+'ая' if surname.endswith('ой') else surname+'а') if woman else surname
            for attempt in range(200):
                name=' '.join([RNG.choice(female if woman else male),RNG.choice(fpat if woman else mpat),family])
                if name not in used_names: break
            assert name not in used_names
        used_names.add(name)
        kind=jobs[pid]; is_child=age[pid]<18
        job_name=RNG.choice(archetypes[kind][1].split('|'))
        jb=(source.get('jobs') or [{}])[0]
        work=h if kind in ('home_outwork','preschool_care','retired') else find_service(h,'school' if kind=='school_student' else kind)
        work=jb.get('building_id',work)
        work_room=jb.get('room_id',unit['room_id'].replace('R06','R05') if work==h and kind in ('home_outwork','preschool_care','retired') else work+'_F00_R05')
        work_role=jb.get('job_ru',job_name)
        if pid in canon: work_role={'Нина':'дежурная у водомера','Даша':'работница прачечной','Юр':'мастер релейного щита'}[canon[pid]]
        bed=unit['bed_ids'][index]
        if pid in fixed_home: assert bed==fixed_home[pid]['bed_id']
        item_id=source.get('home',{}).get('personal_item_id',f'OWN_{pid}_01')
        items.append({'id':item_id,'owner_id':pid,'home_room_id':unit['room_id'],'name_ru':archetypes[kind][2],
                      'mark_ru':RNG.choice(marks),'wear_ru':RNG.choice(textures),'origin':'reconstructed_description'})
        growing=[68,79,88,96,103,110,116,122,128,134,139,145,151,157,162,166,168,170]
        height=growing[age[pid]]+RNG.randint(-5,5) if is_child else RNG.randint(150,182) if woman else RNG.randint(157,192)
        garment=RNG.choice(coats)
        if age[pid]<6: garment='короткая куртка с пришитыми рукавицами'
        gesture=RNG.choice(habits) if age[pid]>4 else 'держится за руку взрослого у порога'
        person={'id':pid,'name_ru':name,'narrative_role':'present_canonical' if pid in canon else 'background',
                'sex_presentation':'female' if woman else 'male','age':age[pid],'household_id':hh,
                'district_id':unit['district_id'],'home':{'building_id':h,'address':catalog[h]['address'],'unit_id':u,
                    'room_id':unit['room_id'],'bed_id':bed},'occupation':kind,'job_ru':work_role,
                'work':{'building_id':work,'room_id':work_room},'school_building_id':work if pid in students else None,
                'caregiver_id':caregivers.get(pid),'escorted_to_school_by':escort.get(pid) if pid in students else None,
                'personal_item_id':item_id,'appearance':{'height_cm':height,'outer_garment_ru':garment,'colour_ru':RNG.choice(colors),
                    'wear_detail_ru':RNG.choice(repairs),'gesture_ru':gesture},
                'source_fields':['id']+(['name_ru'] if pid in sources else [])+
                    (['canonical_name_only; id_binding_reconstructed'] if pid in canon else [])+
                    (['home','household_id','personal_item_id'] if pid in fixed_home else [])+
                    (['work','job_ru'] if jb else []),
                'reconstruction_rule':'all_other_individual_fields_are_new'}
        people[pid]=person
    household={'id':hh,'building_id':h,'unit_id':u,'address':catalog[h]['address'],'district_id':unit['district_id'],
               'resident_ids':m,'child_ids':kids,'adult_ids':[p for p in m if age[p]>=18],'guardian_id':guardian,
               'household_description_ru':'Ребёнок живёт вместе со взрослым опекуном; остальные члены делят стол.' if kids else
                       'Один жилец занимает квартиру.' if len(m)==1 else 'Взрослые делят комнаты и по очереди ведут общее хозяйство.',
               'membership_origin':'source' if u in fixed_members else 'reconstruction'}
    households.append(household)

assert len(people)==960 and len(used_names)==960
for u,g in fixed_members.items(): assert set(members[u])==set(g)
assert Counter(p['district_id'] for p in people.values())==targets
assert len({p['home']['bed_id'] for p in people.values()})==960
assert len({p['personal_item_id'] for p in people.values()})==960
assert len(households)==355 and set(h['building_id'] for h in households)==set(homes)
assert all(h['adult_ids'] for h in households)
assert all(age[g]>=18 for g in caregivers.values())
assert len(set(hhid.values()))==355
# The companion city generator uses the same exact IDs for beds and dwelling rooms.
cross=read(ROOT/'03_BUILDINGS'/'active_housing.json')
for house in cross:
    assert house['district_id']==district[house['id']]
    for unit in house['units']:
        assert unit['bed_ids']==units[unit['id']]['bed_ids'] and unit['room_id']==units[unit['id']]['room_id']

write(PEOPLE/'residents.json',{'schema':'restored-v2.1','residents':sorted(people.values(),key=lambda p:p['id'])})
write(PEOPLE/'households.json',{'households':households})
write(PEOPLE/'personal_items.json',{'personal_items':items})
write(PEOPLE/'services.json',{'services':sorted(services.values(),key=lambda row:row['building_id'])})
shutil.copyfile(roads_file,TRAVEL/'routes.json')

# Absolute seconds, half-open intervals on a cyclic week. Door transitions consume time
# on every constituent original route, including multi-leg transfers past an intermediate door.
events={p:[] for p in people}
assignment={p:{'resident_id':p,'home_building_id':v['home']['building_id'],'outings':[]} for p,v in people.items()}
groups=[]
offday={p:5+i%2 for i,hh in enumerate(households) for p in hh['resident_ids']}
open_hours=defaultdict(list)

def segment(p, start, end, mode, **data):
    if end<=start:
        return
    duration=end-start
    assert duration<WEEK and start>=0
    cuts=[start]+([WEEK] if start<WEEK<end else [])+[end]
    for lo,hi in zip(cuts,cuts[1:]):
        row={'start_s':lo%WEEK,'end_s':lo%WEEK+hi-lo,'mode':mode,**data}
        if mode=='walk' and (lo!=start or hi!=end):
            row.update(leg_fraction_start=(lo-start)/duration,leg_fraction_end=(hi-start)/duration)
        events[p].append(row)

def walk(persons,begin,a,b,velocity,purpose,group=None):
    at=begin
    for rid in journey(a,b):
        seconds=max(1,math.ceil(legs[rid]['effort_distance_m']/velocity))
        for p in persons:
            segment(p,at,at+seconds,'walk',route_id=rid,purpose=purpose,group_id=group)
        at+=seconds
    return at

def indoor(persons,begin,end,b,purpose,room=None,group=None):
    for p in persons:
        segment(p,begin,end,'indoors',building_id=b,room_id=room or b+'_F00_R05',purpose=purpose,group_id=group)

def plan_trip(pid,dest,purpose):
    h=people[pid]['home']['building_id']
    entry={'purpose':purpose,'destination':dest,'outbound_route_ids':journey(h,dest),'inbound_route_ids':journey(dest,h)}
    if entry not in assignment[pid]['outings']:
        assignment[pid]['outings'].append(entry)

def family_visit(index,hh):
    m=hh['resident_ids'];h=hh['building_id']
    # The stop is inside a staffed room. Travel plus return uses only extant graph segments.
    options=['bakery','market_hall','civic','residential_courtyard','bookbinder_shop','boarding_house']
    kind=options[index%len(options)]
    motives={'bakery':'забрать хлеб по общей семейной записи','market_hall':'получить недельный заказ в рыночной лавке',
             'civic':'сверить показание домовой рейки с журналом смотрителя','residential_courtyard':'помочь соседям перебрать крепления ставен',
             'bookbinder_shop':'вернуть переплетчику прочитанные листы','boarding_house':'отнести чистую наволочку знакомым постояльцам'}
    day=offday[m[0]]
    gid='FAMILY_'+hh['id'];speed=.87 if hh['child_ids'] else 1.14
    during=RNG.randrange(22,60)*60
    # Match the family to a real duty interval at the destination. All the employees in
    # a small service may share a day off; another staffed counter can receive their order.
    candidates=[]
    for rank,category in enumerate([kind]+[k for k in options if k!=kind]):
        for dest in services_by_kind[category]:
            if h==dest:continue
            travel=travel_seconds(h,dest,speed)
            for opened,closed,worker in open_hours.get((dest,day),[]):
                first=max(day*DAY+10*3600,opened+180-travel)
                latest=min(day*DAY+15*3600,closed-travel-during-180)
                if first<=latest:
                    candidates.append((rank,paths(h)[0][dest],dest,first,latest,worker,category))
        if candidates:break
    assert candidates,hh
    candidates.sort(key=lambda k:k[:3])
    _,_,dest,first,latest,worker,kind=RNG.choice(candidates[:min(3,len(candidates))])
    start=RNG.randint(first,latest)
    arrive=walk(m,start,h,dest,speed,'family_out',gid)
    leave=arrive+during
    indoor(m,arrive,leave,dest,'family_visit',group=gid)
    finish=walk(m,leave,dest,h,speed,'family_return',gid)
    groups.append({'id':gid,'type':'household_visit','members':m,'adult_ids':hh['adult_ids'],'carried_ids':[p for p in m if age[p]<3],
                   'home':h,'destination':dest,'start_s':start,'visit_start_s':arrive,'visit_end_s':leave,
                   'receiving_worker_id':worker,'returned_s':finish,'reason_ru':motives[kind]})
    for p in m:
        plan_trip(p,dest,'family_visit')

def school_day(hh,kids,guardian,day,morning,dismiss):
    h=hh['building_id']; dest=people[kids[0]]['school_building_id']
    assert all(people[k]['school_building_id']==dest for k in kids)
    gid='SCH_'+hh['id']+'_'+str(day+1)
    party=kids+([guardian] if guardian else [])
    rate=.95 if guardian else 1.12
    begin=day*DAY+morning
    arrive=walk(party,begin,h,dest,rate,'school_out',gid)
    pickup=day*DAY+dismiss
    if guardian:
        if h==dest:
            indoor([guardian],arrive,arrive+90,dest,'school_handoff',group=gid)
            indoor([guardian],pickup-90,pickup,dest,'school_pickup',group=gid)
        else:
            indoor([guardian],arrive,arrive+90,dest,'school_handoff',group=gid)
            home_again=walk([guardian],arrive+90,dest,h,1.16,'guardian_return',gid)
            next_start=pickup-90-travel_seconds(h,dest,1.16)
            assert home_again<=next_start
            indoor([guardian],home_again,next_start,h,'home_outwork',people[guardian]['home']['room_id'].replace('R06','R05'))
            reached=walk([guardian],next_start,h,dest,1.16,'guardian_to_school',gid)
            indoor([guardian],reached,pickup,dest,'school_pickup',group=gid)
        plan_trip(guardian,dest,'school_escort')
    indoor(kids,arrive,pickup,dest,'class',group=gid)
    finish=walk(party,pickup,dest,h,rate,'school_return',gid)
    groups.append({'id':gid,'type':'school_party','members':party,'guardian_id':guardian,'child_ids':kids,'home':h,'destination':dest,
                   'start_s':begin,'returned_s':finish,'reason_ru':'Младших передают учителю лично; старшие школьники идут знакомой группой.'})

for index,hh in enumerate(households):
    pupils=[p for p in hh['child_ids'] if p in students]
    if pupils:
        guard=escort.get(pupils[0])
        assert all(escort.get(p)==guard for p in pupils)
        morning=(6*3600+43*60)+RNG.randrange(75*60)
        dismiss=(13*3600)+RNG.randrange(85*60)
        for day in range(5):
            school_day(hh,pupils,guard,day,morning,dismiss)
        for p in pupils:plan_trip(p,people[p]['school_building_id'],'school')

for index,p in enumerate(sorted(people)):
    person=people[p];h=person['home']['building_id']; dest=person['work']['building_id'];kind=person['occupation']
    home_room=person['home']['room_id'];common=home_room.replace('R06','R05')
    if p in students:
        continue
    if kind=='preschool_care':
        for d in range(5):
            indoor([p],d*DAY+9*3600,d*DAY+12*3600,h,'home_play',common)
            indoor([p],d*DAY+13*3600,d*DAY+15*3600,h,'home_nap',home_room)
        continue
    if kind=='home_outwork':
        if p not in {escort[x] for x in young_students}:
            for d in range(5):
                indoor([p],d*DAY+9*3600,d*DAY+12*3600,h,'home_outwork',common)
                indoor([p],d*DAY+14*3600,d*DAY+16*3600,h,'home_outwork',common)
        continue
    if kind=='retired':
        origin=h
        visit=find_service(h,'clinic' if index%2 else 'market_hall')
        start=2*DAY+10*3600+RNG.randrange(3*3600)
        arrive=walk([p],start,origin,visit,.92,'midweek_errand')
        leave=arrive+40*60
        indoor([p],arrive,leave,visit,'appointment' if index%2 else 'market_errand')
        walk([p],leave,visit,origin,.92,'errand_return')
        plan_trip(p,visit,'midweek_errand')
        continue
    night=kind in ('pump_station','clinic','port_warehouse','bell_tower','boarding_house') and index%4==0
    # A Sunday night duty crosses the boundary of the cyclic week.
    if night:
        days=[0,2,3,4,6]  # Daytime free after a night duty.
    elif kind=='school':
        days=list(range(5))
    else:
        days=[d for d in range(7) if d not in (offday[p],index%5)]
    start_time=(21 if night else 5)*3600 + RNG.randrange((2 if night else 4)*3600)
    length=(6 if night else 7)*3600+RNG.randrange(40*60)
    role_speed=.96 if person['age']>=68 else 1.25
    for d in days:
        start=d*DAY+start_time
        arrive=walk([p],start,h,dest,role_speed,'commute_out')
        indoor([p],arrive,arrive+length,dest,'night_shift' if night else 'work',person['work']['room_id'])
        if not night:open_hours[(dest,d)].append((arrive,arrive+length,p))
        walk([p],arrive+length,dest,h,role_speed,'commute_return')
    plan_trip(p,dest,'work')

for index,hh in enumerate(households):
    family_visit(index,hh)

weekly=[]
for p in sorted(people):
    person=people[p];h=person['home']['building_id'];room=person['home']['room_id']
    ordered=sorted(events[p],key=lambda s:s['start_s'])
    filled=[];at=0
    for row in ordered:
        assert row['start_s']>=at,(p,'overlap',filled[-1] if filled else None,row)
        if row['start_s']>at:
            filled.append({'start_s':at,'end_s':row['start_s'],'mode':'indoors','building_id':h,'room_id':room,'purpose':'home'})
        filled.append(row);at=row['end_s']
    if at<WEEK:filled.append({'start_s':at,'end_s':WEEK,'mode':'indoors','building_id':h,'room_id':room,'purpose':'home'})
    weekly.append({'resident_id':p,'intervals':filled})

write(TRAVEL/'weekly_schedules.json',{'week_start':'Monday 00:00','period_s':WEEK,'interval_rule':'start inclusive, end exclusive',
      'boundary':'cyclic; Sunday night duties can continue through Monday 00:00',
      'origin':'new_schedule_on_original_directed_routes','residents':weekly})
write(TRAVEL/'route_assignments.json',{'route_library':'routes.json','assignments':list(assignment.values())})
write(TRAVEL/'group_outings.json',{'groups':groups})
print(f'{len(people)} residents, {len(households)} households, {len(services)} active services, '
      f'{len(routes)} original routes, {sum(len(w["intervals"]) for w in weekly)} continuous weekly intervals')
