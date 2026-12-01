#!/usr/bin/env python3
"""Independent cross-subsystem v2 requirements validation, separate from generators."""
from pathlib import Path
import collections,hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf8'))
checks={};errors=[]
def check(name,ok,detail=None):
    checks[name]={'passed':bool(ok),'detail':detail}
    if not ok:errors.append(name)
def main():
    rules=read('00_START/V2_RULES.json');bs=read('02_WORLD/data/buildings_seed.json');bid={b['id'] for b in bs};res=read('06_RESIDENTS/residents.json')['residents'];rids={n['id'] for n in res};activation={b['building_id']:b for b in read('06_RESIDENTS/building_activation_v2.json')['buildings']};homes=collections.Counter(n['home']['building_id'] for n in res)
    check('population_target960_and_limit1000',len(res)==960 and len(res)<=rules['census_hard_limit']);check('unique_resident_ids',len(rids)==len(res));check('every_id_current_card',all((ROOT/'06_RESIDENTS/cards'/f'{n}.md').exists() for n in rids));check('no_retired_npc_cards',set(p.stem for p in (ROOT/'06_RESIDENTS/cards').glob('NPC*.md'))==rids)
    check('all_buildings_activation',set(activation)==bid);statespaths={p.stem:p for p in (ROOT/'03_BUILDINGS/states_v2').glob('B*.json')};check('all_buildings_state_overlay',set(statespaths)==bid)
    counters=collections.Counter();bad=[];hashbad=[];coverage=[];workerbad=[];materials={m['id'] for m in read('05_MATERIALS/material_catalog.json')['materials']};missingmats=set();bywork=collections.defaultdict(list)
    for n in res:
        if n.get('work'):bywork[n['work']['building_id']].append(n)
    for b,path in statespaths.items():
        state=json.loads(path.read_text());basepath=ROOT/'03_BUILDINGS/specs'/(b+'.json');base=json.loads(basepath.read_text());act=activation[b];counters[state['state']]+=1;counters['anomalies']+=bool(state.get('anomaly'));counters['pipe_routes']+=len(state.get('pipes',[]));counters['rubble']+=len(state.get('rubble',[]))
        if state['base_spec_sha256']!=hashlib.sha256(basepath.read_bytes()).hexdigest():hashbad.append(b)
        home=bool(homes[b]);protected=state['activation']['protected_room_ids']
        if home != act['residential_occupied'] or (home and state['state']!='maintained') or (not home and state['state'] not in rules['nonhome_building_states']):bad.append(b)
        if set(act['resident_ids'])!={n['id'] for n in res if n['home']['building_id']==b}:bad.append(b+' residents')
        if (not home and (act.get('active_service') or act.get('quest_interior_preserved'))) and state['state']!='pipe_engulfed':bad.append(b+' service')
        for n in bywork[b]:
            if n['work']['room_id'] not in protected:workerbad.append([b,n['id'],n['work']['room_id']])
        pairs=[('floor_states','floor_id','floors'),('wall_states','wall_id','walls'),('opening_states','opening_id','openings'),('prop_states','prop_id','props'),('room_states','room_id','rooms')]
        for sk,ik,bk in pairs:
            if sk not in state or {x[ik] for x in state[sk]}!={x['id'] for x in base[bk]}:coverage.append(b+'/'+sk)
        if state['state'] in ['structural_ruin','ruin_pipe_hybrid'] and state['roof_state']['action']!='remove':coverage.append(b+'/roof')
        for mid in state['textures']['material_ids']:
            if mid not in materials:missingmats.add(mid)
        if not (ROOT/'03_BUILDINGS/states_v2/cards'/(b+'.md')).exists() or not (ROOT/'03_BUILDINGS/states_v2/plans'/(b+'.svg')).exists():coverage.append(b+'/brief')
    nonhome=len(bid)-len(homes);check('homes_safe_all_nonhomes_ruined_or_piped',not bad,bad[:20]);check('base_hashes_match_overlay',not hashbad,hashbad[:20]);check('all_base_components_have_explicit_state',not coverage,coverage[:20]);check('all_worker_rooms_protected',not workerbad,workerbad[:20]);check('state_materials_exist',not missingmats,sorted(missingmats))
    check('majority_anomalies',counters['anomalies']/nonhome>=.8 and counters['anomalies']>len(bid)/2,{'anomalous':counters['anomalies'],'nonhome':nonhome,'all':len(bid)})
    active=read('06_RESIDENTS/active_housing_v2.json');beds={bed['id'] for u in active['units'] for bed in u['bed_slots']};used=[n['home']['bed_id'] for n in res]
    check('every_resident_uses_habitable_unique_bed',len(used)==len(set(used)) and all(b in beds for b in used));check('habitable_homes_match_census',set(active['home_building_ids'])==set(homes))
    weekly=read('07_ROUTES/weekly_schedules.json');events=collections.Counter();timebad=[];nidset=set();inaccessible=[];admissionbad=[];routes={r['id']:r for r in read('07_ROUTES/routes.json')['routes']};routebad=[]
    for row in weekly['schedules']:
        nidset.add(row['npc_id']);segs=row['segments']
        if not segs or segs[0]['start_s']!=0 or segs[-1]['end_s']!=604800 or any(a['end_s']!=b['start_s'] for a,b in zip(segs,segs[1:])):timebad.append(row['npc_id'])
        for seg in segs:
            if seg['start_s']>=seg['end_s'] or seg.get('space') not in ['indoor','outdoor']:timebad.append(row['npc_id'])
            if seg.get('space')=='outdoor':
                events[seg['start_s']]+=1;events[seg['end_s']]-=1
                if not seg.get('budget_required'):admissionbad.append(row['npc_id'])
            if 'route_id' in seg and seg['route_id'] not in routes:routebad.append(seg['route_id'])
            loc=seg.get('location',{})
            if seg.get('space')=='indoor' and loc.get('building_id'):
                a=activation[loc['building_id']]
                if loc.get('room_id') not in a['protected_room_ids']:inaccessible.append([row['npc_id'],loc.get('room_id')])
    count=0;peak=0;peakt=0;negative=False
    for t,delta in sorted(events.items()):
        count+=delta
        if count>peak:peak,peakt=count,t
        if count<0:negative=True
    check('weekly960_unique_complete_schedules',nidset==rids and len(weekly['schedules'])==len(res) and not timebad,timebad[:20]);check('all_outdoor_segments_require_budget',not admissionbad,admissionbad[:20]);check('all_indoor_schedule_rooms_safe',not inaccessible,inaccessible[:20]);check('weekly_route_refs_resolve',not routebad,routebad[:20]);check('exact_week_sweep_under440_plus60_under500',not negative and count==0 and peak<=440 and peak+60<=500,{'peak':peak,'peak_time_s':peakt,'event_boundaries':len(events)})
    cap=read('07_ROUTES/outdoor_cap_validation.json');check('independent_week_peak_matches',cap['passed'] and peak==cap['peak_week_outdoor_residents']);check('work_rest_mix_envelope_under440',cap['arbitrary_work_rest_template_mix_peak']<=440)
    for name,path in [('population_report','06_RESIDENTS/validation_report.json'),('state_report','03_BUILDINGS/states_v2/validation_report.json'),('crowd_report','10_GODOT/crowd_v2/validation_report.json'),('structural_base_report','12_VALIDATION/integrated_report.json')]:check(name,read(path).get('passed') is True)
    check('unregistered_image_not_misrepresented',read('02_WORLD/data/world.json').get('image_coverage_verified') is False and rules['image_coverage_verified'] is False)
    result={'passed':not errors,'errors':errors,'checks':checks,'check_count':len(checks),'counts':{'residents':len(res),'inhabited_buildings':len(homes),'nonhome_buildings':nonhome,**counters,'weekly_peak_outdoor_residents':peak,'special_reserved_capacity':60},'not_verified':['source image house-by-house registration','complete world mesh assembly and navigation','runtime NPC scheduler/player/game integration','final dynamic anomaly effects','hardwareFPS/VRAM'],'scope':'v2 data consistency plus separately reported Blender samples and Godot admission-controller execution'}
    (ROOT/'12_VALIDATION/integrated_v2_report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'passed':result['passed'],'errors':errors,'counts':result['counts']},ensure_ascii=False));sys.exit(0 if result['passed'] else 1)
if __name__=='__main__':main()

