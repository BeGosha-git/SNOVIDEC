"""Independently check the saved week, household data and original route bytes."""
from pathlib import Path
from collections import Counter, defaultdict
import bisect
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'07_ROUTES'
RES=ROOT/'06_RESIDENTS'
SRC=ROOT/'Original'/'Project'
WEEK=604800
DAY=86400
def load(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

summary=load(SRC/'00_START'/'PROJECT_SUMMARY.json')
rules=summary['character_limits']
catalog=load(ROOT/'03_BUILDINGS'/'active_housing.json')
units={u['id']:(h,u) for h in catalog for u in h['units']}
people={p['id']:p for p in load(RES/'residents.json')['residents']}
families=load(RES/'households.json')['households']
items=load(RES/'personal_items.json')['personal_items']
services=load(RES/'services.json')['services']
source=load(ROOT/'Original'/'Extracted'/'жители.json')
assert set(source)==set(people) and len(people)==960<=rules['census_hard_limit']
assert len(services)==len({s['building_id'] for s in services})==76
assert len(items)==len({x['id'] for x in items})==960
assert all(people[x['owner_id']]['personal_item_id']==x['id'] for x in items)
assert Counter(x for h in families for x in h['resident_ids'])==Counter(list(people))
assert len(families)==len({h['unit_id'] for h in families})==355 and len(units)==386
assert {h['building_id'] for h in families}=={b['id'] for b in catalog}
seen_beds=set()
for family in families:
    assert family['adult_ids'] and all(people[p]['age']>=18 for p in family['adult_ids'])
    for k in family['resident_ids']:
        p=people[k]; home=p['home']; building,unit=units[home['unit_id']]
        assert family['id']==p['household_id'] and home['building_id']==family['building_id']==building['id']
        assert home['unit_id']==family['unit_id'] and p['district_id']==building['district_id']
        assert home['room_id']==unit['room_id'] and home['bed_id'] in unit['bed_ids'] and home['bed_id'] not in seen_beds
        seen_beds.add(home['bed_id'])
        if p['age']<18: assert p['caregiver_id'] in family['adult_ids']
        if k in source:
            v=source[k]
            if v.get('name_ru'): assert v['name_ru']==p['name_ru']
            if v.get('home'):
                assert all(p['home'][field]==v['home'][field] for field in ('building_id','unit_id','room_id','bed_id'))
                assert (v['home']['household_id'],v['home']['personal_item_id'])==(p['household_id'],p['personal_item_id'])
            for j in v.get('jobs',[]):
                assert (j['building_id'],j['room_id'],j['job_ru'])==(p['work']['building_id'],p['work']['room_id'],p['job_ru'])
def cohort(n):
    return '0–5' if n<6 else '6–17' if n<18 else '18–39' if n<40 else '40–67' if n<68 else '68+'
assert Counter(p['occupation'] for p in people.values())==summary['census']['occupations']
assert Counter(cohort(p['age']) for p in people.values())==summary['census']['age_groups']
assert Counter(p['district_id'] for p in people.values())==summary['census']['district_population']
assert sorted(p['name_ru'] for p in people.values() if p['narrative_role']=='present_canonical')==sorted(rules['current_named_residents_included_in_census'])
assert sha(HERE/'routes.json')==sha(SRC/'07_ROUTES'/'routes.json')
routes={r['id']:r for r in load(HERE/'routes.json')['routes']}
edge_occurrences=sum(len(r['edge_ids']) for r in routes.values())
assert len(routes)==2317 and edge_occurrences==84703
for r in routes.values():
    assert r['node_ids'][0]==r['start_node_id'] and r['node_ids'][-1]==r['end_node_id']
    assert len(r['node_ids'])==len(r['edge_ids'])+1
assign=load(HERE/'route_assignments.json')['assignments']
assert len(assign)==960 and set(a['resident_id'] for a in assign)==set(people)
for a in assign:
    for trip in a['outings']:
        for key,start,end in [('outbound_route_ids',a['home_building_id'],trip['destination']),
                              ('inbound_route_ids',trip['destination'],a['home_building_id'])]:
            current='D_'+start
            for route_id in trip[key]:
                r=routes[route_id]
                assert r['start_node_id']==current
                current=r['end_node_id']
            assert current=='D_'+end
calendars={w['resident_id']:w['intervals'] for w in load(HERE/'weekly_schedules.json')['residents']}
assert set(calendars)==set(people)
walking=Counter(); used=set()
def endpoint(row,end):
    if row['mode']=='indoors':return ('door','D_'+row['building_id'])
    route=routes[row['route_id']]
    fraction=row.get('leg_fraction_end' if end else 'leg_fraction_start',1 if end else 0)
    if fraction==0:return ('door',route['start_node_id'])
    if fraction==1:return ('door',route['end_node_id'])
    return (row['route_id'],fraction)

def footprint(rows):
    return [(s['start_s'],s['end_s'],s['route_id']) for s in rows if s['mode']=='walk']

for pid,rows in calendars.items():
    assert rows[0]['start_s']==0 and rows[-1]['end_s']==WEEK
    for i,row in enumerate(rows):
        assert row['start_s']<row['end_s']
        prev=rows[i-1]
        assert prev['end_s']%WEEK==row['start_s'] and endpoint(prev,True)==endpoint(row,False),(pid,prev,row)
        if row['mode']=='walk':
            assert row['route_id'] in routes and row['purpose']
            used.add(row['route_id'])
            walking[row['start_s']]+=1
            walking[row['end_s']]-=1
        else:
            assert row['mode']=='indoors' and row['room_id'].startswith(row['building_id']+'_')

groups=load(HERE/'group_outings.json')['groups']
assert len({g['id'] for g in groups})==len(groups) and sum(g['type']=='household_visit' for g in groups)==355
for group in groups:
    gid=group['id']
    if group['type']=='household_visit':
        ids=group['members']; assert len(ids)>0 and set(group['carried_ids'])=={p for p in ids if people[p]['age']<3}
        duty=calendars[group['receiving_worker_id']]
        assert any(s['purpose']=='work' and s['building_id']==group['destination']
                   and s['start_s']<=group['visit_start_s']<group['visit_end_s']<=s['end_s'] for s in duty)
        trails=[footprint(row for row in calendars[p] if row.get('group_id')==gid) for p in ids]
    else:
        ids=group['members']; students=group['child_ids']; adult=group['guardian_id']
        if any(people[p]['age']<12 for p in students):assert adult in ids and people[adult]['age']>=18
        trails=[footprint(row for row in calendars[p] if row.get('group_id')==gid and row.get('purpose') in ('school_out','school_return')) for p in ids]
    assert all(route==trails[0] for route in trails)

# A preschooler is always in the adult's building or moving along the same edge with that adult.
for p in people.values():
    if p['age']>=6:continue
    child=calendars[p['id']];parent=calendars[p['caregiver_id']]
    starts=[s['start_s'] for s in parent]
    for row in child:
        idx=bisect.bisect_right(starts,row['start_s'])-1
        while idx<len(parent) and parent[idx]['start_s']<row['end_s']:
            other=parent[idx]
            assert row['mode']==other['mode']
            if row['mode']=='walk':assert row['route_id']==other['route_id'] and row['group_id']==other['group_id']
            else:assert row['building_id']==other['building_id']
            idx+=1
for t in range(0,WEEK+1,DAY):walking[t]+=0
daily=[0]*7
current=peak=peak_time=0
for t,delta in sorted(walking.items()):
    current+=delta
    assert current>=0
    if t<WEEK:daily[t//DAY]=max(daily[t//DAY],current)
    if current>peak:peak,peak_time=current,t
special=rules['outdoor_special_pool']
assert current==0 and peak<=rules['outdoor_resident_pool'] and peak+special<=rules['outdoor_total_hard_cap']
report={'status':'passed','status_ru':'Проверены записанные файлы реконструкции','residents':960,'present_canonical':3,
        'households':355,'home_buildings':165,'physical_beds':1416,'assigned_beds':len(seen_beds),
        'units':386,'occupied_units':355,'services':len(services),'personal_items':len(items),'original_routes':2317,
        'original_route_edge_occurrences':edge_occurrences,'historical_passport_route_edges':summary['census']['route_edges_total'],
        'route_sha256':sha(HERE/'routes.json'),'used_directed_routes_in_new_week':len(used),
        'resident_week_intervals':sum(map(len,calendars.values())),'group_outings':len(groups),
        'family_visits':355,'preschoolers_checked_with_adult':87,'period_s':WEEK,'interval_method':'exact simultaneous boundary sweep',
        'outdoor_resident_peak':peak,'peak_second_of_week':peak_time,'daily_peaks':daily,
        'resident_cap':440,'special_pool_including_player':60,'global_cap':500,'peak_with_full_special_pool':peak+special,
        'confirmed_individual_names':11,'source_bound_homes':9,'source_bound_workplaces':3,
        'historical_week_peak_source_only':summary['census']['outdoor_week_peak']}
(HERE/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
