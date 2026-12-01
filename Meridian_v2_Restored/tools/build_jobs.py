"""Emit one independently readable production assignment per ID in the original handoff."""
from pathlib import Path
import json, hashlib,re
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads((ROOT/path).read_bytes())
def keyed(items,k='id'):return {v[k]:v for v in items}
def short(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def generate():
    dest=ROOT/'11_GENERATION_PROMPTS/complete_jobs'
    materials=keyed(read('05_MATERIALS/material_catalog.json')['materials'])
    assets=keyed(read('04_ASSETS/asset_catalog.json')['assets'])
    rules=read('Original/Project/00_START/V2_RULES.json')
    contract=read('Original/Project/00_START/data_contract.json')
    residents=keyed(read('06_RESIDENTS/residents.json')['residents'])
    appearances=read('06_RESIDENTS/appearance.json')
    costume_materials=read('04_ASSETS/npc_materials.json')
    households=keyed(read('06_RESIDENTS/households.json')['households'])
    items=keyed(read('06_RESIDENTS/personal_items.json')['personal_items'])
    schedules=keyed(read('07_ROUTES/weekly_schedules.json')['residents'],'resident_id')
    plans=keyed(read('07_ROUTES/route_assignments.json')['assignments'],'resident_id')
    routes=keyed(read('07_ROUTES/routes.json')['routes'])
    city=keyed(read('02_WORLD/city.json')['buildings'])
    states={};buildings={};index=[]
    common=(
      'Меридиан. Работайте в метрах. Blender Z вверх, Godot получает (X,Z,−Y) один раз. '
      'Художественная основа города — старая кладка и тусклая медь «Патины памяти». '
      'Слой 04 появляется в местах проявления удержанной минуты, 05 показывает работу конкретного механизма. '
      'Проверяйте масштаб при высоте глаз 1,65 м. Положение дома на художественной картине требует отдельной привязки. '
      'В этой поставке сочетание фактов и реконструкции описано в полях происхождения. '
      'Не превращайте фоновую аномалию в сюжетное свидетельство.\\n'
    ).replace('\\n','\n')
    def emit(kind,key,prompt,payload):
        folder=dest/kind;folder.mkdir(parents=True,exist_ok=True)
        blob=short(payload)
        objects={k:assets[k] for k in sorted(set(re.findall(r'\bAS_[A-Z_]+\b',blob))) if k in assets}
        surface_ids=set(re.findall(r'\bMAT_[A-Z_]+\b',blob+short(objects)))
        packet={'entity_id':key,'entity_kind':kind,'data':payload,'v2_rules':rules,'coordinate_contract':contract,
                'referenced_props':objects,'referenced_materials':{k:materials[k] for k in sorted(surface_ids) if k in materials}}
        raw=short(packet);sha=hashlib.sha256(raw.encode()).hexdigest()
        doc=f'# {key}\n\n{prompt}\n\n{common}\nДанные задания (JSON); SHA-256 полезной нагрузки {sha}.\n\n{raw}\n'
        f=folder/(key+'_complete.txt');f.write_bytes(doc.encode())
        index.append({'kind':kind,'id':key,'path':f.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(doc.encode()).hexdigest()})
    for f in sorted((ROOT/'03_BUILDINGS/specs').glob('B*.json')):
        bid=f.stem;b=json.loads(f.read_bytes());state=read('03_BUILDINGS/states_v2/'+bid+'.json')
        buildings[bid]=b;states[bid]=state
        extra={'site':city[bid],'base':b,'damage_overlay':state}
        if bid=='B00002':extra['surviving_director_brief']=(ROOT/'Original/Project/00_HANDOFF/ASTRA_B00002_START_RU.txt').read_text('utf8')
        emit('building',bid,'Построить '+city[bid]['kind_ru']+' по адресу '+city[bid]['address']+'. Сначала восстановить базовые этажи и проёмы, затем применить изменения каждого пола, стены, предмета и трубы. Сохранить защищённые помещения и проход от порога. Сравнить силуэт, дверные проёмы, площадки и крепления с данными. Выдать редактируемую сцену, GLB с метровыми габаритами и снимки фасада, сверху и с уровня глаз.',extra)
    for a in assets.values():
        emit('asset',a['id'],a['name_ru'].capitalize()+'. '+a['model_brief_ru']+' Разместить опорную точку внизу, разделить движущиеся детали и статичную основу. Применять габарит конкретного экземпляра, проверять контакт с поверхностью и положение оси поворота. Сохранить GLB и приложить два ракурса с масштабом.',a)
    for npc in residents.values():
        n=npc['id'];house=households[npc['household_id']];building=buildings[npc['home']['building_id']]
        room=next((rm for f in building['floors'] for rm in f['rooms'] if rm['id']==npc['home']['room_id']),None)
        plan=plans[n];refs=sorted(set(re.findall(r'\bR\d{6}\b',short(plan)+short(schedules[n]))))
        kin=[{'id':k,'name_ru':residents[k]['name_ru']} for k in house['resident_ids']]
        emit('npc',n,npc['name_ru']+', '+npc['job_ru']+'. Собрать персонажа по возрасту, росту, одежде, следам работы и личной вещи. Проверить силуэт и постановку ног на лестнице. Подготовить ходьбу в гору, спуск, остановку у двери, работу руками и жест из паспорта. Выход группы проходит через общую бронь мест. Уход визуальной модели из кадра сохраняет её логическое место на улице.',
             {'resident':npc,'costume_and_face':appearances[n],'costume_materials':costume_materials,'household':house,'members':kin,'home_room':room,'item':items[npc['personal_item_id']],'schedule':schedules[n],'outings':plan,'route_geometry':[routes[k] for k in refs]})
    for f in sorted((ROOT/'Original/Project/02_WORLD/streets').glob('S*.json')):
        st=json.loads(f.read_bytes());emit('street',st['id'],'Собрать улицу «'+st['name_ru']+'». Уложить каждый сегмент в его координатах, проверить ширину, уклон и тип покрытия. Стыковать участки по общему узлу, привязать пороги и освободить служебные проходы от труб. Пройти оба направления, осмотреть стыки у дверей и на спусках и снять участки с максимальным перепадом.',{'street':st,'address_register':f.with_suffix('.md').read_text('utf8')})
    counts=Counter(r['kind'] for r in index)
    assert counts=={'building':1111,'npc':960,'asset':114,'street':53},counts
    (dest/'index.json').write_text(json.dumps({'counts':counts,'jobs':index},ensure_ascii=False,indent=1),'utf8')
    print(dict(counts))
if __name__=='__main__':generate()

