#!/usr/bin/env python3
"""Build self-contained v2 jobs: current state, current census and full weekly schedules."""
from pathlib import Path
import argparse, collections, hashlib, json
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'11_GENERATION_PROMPTS/complete_jobs'
def load(path): return json.loads((ROOT/path).read_text(encoding='utf8'))
def strings(v):
    if isinstance(v,str): yield v
    elif isinstance(v,dict):
        for x in v.values(): yield from strings(x)
    elif isinstance(v,list):
        for x in v: yield from strings(x)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--kind',choices=['building','asset','npc','street']);ap.add_argument('--id');args=ap.parse_args()
    if bool(args.kind)!=bool(args.id): ap.error('--kind and --id must be supplied together')
    assets=load('04_ASSETS/asset_catalog.json')['assets'];materials=load('05_MATERIALS/material_catalog.json')['materials'];contract=load('00_START/data_contract.json');rules=load('00_START/V2_RULES.json');npcm=load('10_GODOT/assets/npc_materials/catalog.json')
    head=(ROOT/'11_GENERATION_PROMPTS/01_MASTER_CODEX_PROMPT_RU.md').read_text();art=(ROOT/'01_CANON/02_ART_BIBLE_RU.md').read_text()
    buildings={q.stem:json.loads(q.read_text()) for q in sorted((ROOT/'03_BUILDINGS/specs').glob('B*.json'))}
    states={q.stem:json.loads(q.read_text()) for q in sorted((ROOT/'03_BUILDINGS/states_v2').glob('B*.json'))}
    if set(buildings)!=set(states): raise SystemExit('All building state overlays must exist before jobs are generated')
    ruin_catalog=load('04_ASSETS/ruin_anomaly_catalog.json')
    res=load('06_RESIDENTS/residents.json')['residents'];households={h['id']:h for h in load('06_RESIDENTS/households.json')['households']};names={n['id']:n['name_ru'] for n in res}
    routes={r['id']:r for r in load('07_ROUTES/routes.json')['routes']};schedules={s['id']:s for s in load('07_ROUTES/schedules.json')['schedules']};weekly={s['npc_id']:s for s in load('07_ROUTES/weekly_schedules.json')['schedules']};owned={n['owner_npc_id']:n for n in load('06_RESIDENTS/personal_items.json')['items']};rows=[]
    def emit(kind,entity,extra=None):
        if args.kind and (kind!=args.kind or entity['id']!=args.id): return
        extra=extra or {};refs=set(strings(entity))|set(strings(extra));aa=[a for a in assets if a['id'] in refs];refs.update(strings(aa));mm=[m for m in materials if m['id'] in refs]
        payload={'package_version':'2.0','entity_kind':kind,'entity_id':entity['id'],'data_contract':contract,'v2_rules':rules,'entity':entity,'required_asset_definitions':aa,'required_environment_materials':mm,**extra}
        canonical=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'));digest=hashlib.sha256(canonical.encode()).hexdigest();path=OUT/kind/(entity['id']+'_complete.txt');path.parent.mkdir(parents=True,exist_ok=True)
        preamble='\n\n# ПОЛНОЕ ЗАДАНИЕ V2 / '+entity['id']+'\n\nПрименять состояние v2 после базовой конструкции. Удалённые части не экспортировать. Перепись960, наружный предел500 для всех персонажей. Координаты временные: соответствие выбранной картинке не подтверждено.\n\nPayload SHA256: '+digest+'\n\n'
        path.write_text(head+'\n\n# ХУДОЖЕСТВЕННАЯ БИБЛИЯ\n\n'+art+preamble+json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf8')
        rows.append({'kind':kind,'id':entity['id'],'path':str(path.relative_to(ROOT)),'payload_sha256':digest,'bytes':path.stat().st_size})
    for b in buildings.values():
        state=states[b['id']]
        emit('building',b,{'building_state_v2':state,'ruin_anomaly_construction_catalog':ruin_catalog,'occupancy_and_personal_items':load('03_BUILDINGS/occupancy/'+b['id']+'.json'),'construction_precedence':['base_structure','state_removals','state_replacements','pipe_and_rubble_instances','anomaly_fixture','protected_volume_check','export_final_state_only']})
    for a in assets: emit('asset',a)
    for n in res:
        b=buildings[n['home']['building_id']];room=n['home']['room_id'];h=households[n['household_id']]
        extra={'npc_shared_material_catalog':npcm,'home_room':[r for r in b['rooms'] if r['id']==room],'home_room_props':[p for p in b['props'] if p['room_id']==room],'home_building_state':states[b['id']]['state'],'owned_personal_item':owned[n['id']],'household':{**h,'cohabitants':[{'id':i,'name_ru':names[i]} for i in h['resident_ids']]},'daily_templates':[schedules[s] for s in n['schedule_ids'].values()],'authoritative_continuous_weekly_schedule':weekly[n['id']],'routes':[routes[r] for r in n['route_ids']],'outdoor_admission_contract':load('08_GAMEPLAY/OUTDOOR_CHARACTER_CONTRACT_V2.json')}
        emit('npc',n,extra)
    for q in sorted((ROOT/'02_WORLD/streets').glob('S*.json')):
        e=json.loads(q.read_text());emit('street',e,{'state_layer_rule':'All adjacent ruins, pipes and anomaly fixtures must preserve this registered street corridor; outside actor limit is global, never per street or chunk.'})
    if args.kind:
        if not rows: raise SystemExit('No current entity: '+args.kind+'/'+args.id)
        print(json.dumps(rows[0],ensure_ascii=False));return
    result={'package_version':'2.0','count':len(rows),'counts_by_kind':dict(collections.Counter(r['kind'] for r in rows)),'jobs':rows}
    (OUT/'index.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'count':len(rows),'bytes':sum(r['bytes'] for r in rows),'counts':result['counts_by_kind']},ensure_ascii=False))
if __name__=='__main__': main()

