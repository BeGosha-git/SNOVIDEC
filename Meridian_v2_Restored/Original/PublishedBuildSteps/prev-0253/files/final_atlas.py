import json, zipfile, shutil, csv, math
from pathlib import Path
from collections import defaultdict
from shapely.geometry import shape,Point
from shapely.ops import unary_union
from PIL import Image
import numpy as np
O=Path('/mnt/data/meridian_atlas');D=O/'data';M=O/'maps';source=Path('/tmp/meridian_source');(O/'source_reference').mkdir(exist_ok=True);(O/'scripts').mkdir(exist_ok=True)
for n in ['lower-ring.webp','sea-routes.webp']:shutil.copy2(source/n,O/'source_reference'/n)
for src,dst in [('/tmp/atlas.py','build_geometry.py'),('/tmp/render_atlas.py','render_maps.py'),('/tmp/chunk_atlas.py','build_chunks.py')]:
 s=Path(src).read_text().replace("Path('/mnt/data/meridian_atlas')","Path(__file__).resolve().parents[1]")
 if dst=='render_maps.py':s=s.split('# chunk indexing and previews:')[0]
 (O/'scripts'/dst).write_text(s,encoding='utf-8')
F=defaultdict(list);data=json.loads((D/'city_local.geojson').read_text());
for f in data['features']:F[f['properties']['category']].append((f['properties'],shape(f['geometry'])))
H=np.load(D/'height_m.npy');ch=json.loads((D/'chunks.json').read_text());roads=unary_union([g for p,g in F['road']]);water=F['canal'][0][1];bridge_checks=[]
for p,g in F['bridge']:
 ends=[Point(g.coords[0]),Point(g.coords[-1])];ds=[round(roads.distance(v),3) for v in ends];bridge_checks.append(dict(id=p['id'],length_m=round(g.length,2),water_crossing_m=round(g.intersection(water).length,2),endpoints_on_dry_side=[not water.covers(v) for v in ends],distance_to_nearest_road_centerline_m=ds,needs_approach_review=max(ds)>1.5))
anchors=[dict(id=p['id'],source_m=p['height_anchor_m'],sample_m=p['terrain_z_m'],error_m=round(abs(p['height_anchor_m']-p['terrain_z_m']),3)) for p,g in F['landmark'] if p.get('height_anchor_m') is not None]
report={'status':'geometry preview only','validated':{'chunk_preview_exact_pixel_crops':True,'count':len(ch),'height_shape':list(H.shape),'all_bridge_segments_cross_canal':all(v['water_crossing_m']>0 for v in bridge_checks),'all_bridge_endpoints_outside_canal':all(all(v['endpoints_on_dry_side']) for v in bridge_checks),'anchor_max_sample_error_m':max(a['error_m'] for a in anchors)},'height_anchors':anchors,'bridge_checks':bridge_checks,'not_verified':['continuous navigation graph','UE character collision and clearance','road grade, stairs and retaining walls','building access and intersections','hydraulic connectivity and capacity','flooding model','NPC counts and simulation','vertical alignment of bridge decks'],'notes':'LR_BR1 and LR_BR3 approach centerline distances exceed a 1.5 m review threshold. This threshold is a diagnostic, not a collision assertion.'}
(D/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
rules={'canonical_source':{'source':'index.html / Пеший Меридиан; campaign.html; lower-ring.webp; sea-routes.webp','water_chapters':['прибытие и малая вода','проба реле и подъём воды','поиск печатки и частично затопленный низ','открытие бокового выхода и эвакуация'],'pump_cycle_s':96,'pump_phases':[{'id':'supply','start_s':0,'end_s':32},{'id':'work','start_s':32,'end_s':68},{'id':'discharge','start_s':68,'end_s':84},{'id':'quiet','start_s':84,'end_s':96}],'pump_npc_actions':{'Нина':'отметка при сбросе','Даша':'развешивает ткань при работе','Юр':'слушает контакты в тишине'},'pump_resume':'продолжить с сохранённой секунды; длительность прогулки сама по себе не меняет состояние воды','min_walkway_m':1.4,'view_pocket_m':1.8,'sea_walk_roundtrip_m_reported':[166,188],'routes':[{'name':'Круг белья','poi':['LR01','LR02','LR05','LR01'],'duration_min':[3,4]},{'name':'Круг сигнала','poi':['LR09','LR03','LR11','LR09'],'via':'верхний мост; при затоплении сухая лестница','duration_min':[5,6]},{'name':'Круг высокой воды','poi':['LR02','LR09','LR14','LR12','LR02'],'duration_min':[6,8]}]},'proposal':{'npc_day_cycle_independent_from_pump':True,'activity_field':'normalized intensity on road/bridge/plaza cells, not NPC count; gaussian weighted hotspots','daily_periods':[{'time':'06:00','focus':['pump','laundry','port'],'groups':['рабочие','носильщики','прачки']},{'time':'12:00','focus':['market','workshop','port'],'groups':['торговцы','покупатели','ремесленники']},{'time':'18:00','focus':['residential','plaza','stairs'],'groups':['семьи','рабочие после смены']},{'time':'00:00','focus':['watch','pump','sluice'],'groups':['дозор','дежурная смена']}],'implementation':['interpolate between periodic activity rasters','choose only validated reachable navmesh areas','gate paths by chapter water state','spawn outside visible camera; persistence for named NPCs','separate cosmetic population from quest actors; cap density after profiling','do not simulate chapter floods as time of day']}}
(D/'gameplay_rules.json').write_text(json.dumps(rules,ensure_ascii=False,indent=2),encoding='utf-8')
readme='''# Меридиан — ортографический атлас / черновик для 3D blockout

Вариант исследовательского расширения города «Сновидца», не точный экспорт Unreal. Общая площадь 1024 × 1024 м, включая море. Верх карты — север. Проектное решение принято для создания связного пространственного прототипа; дворец, горы, внешние кварталы, морские доки, инженерные сети и расписания вне канона придуманы для этого варианта. Все слои получены из общей геометрии, а не из независимых генераций изображений.

## Как смотреть
Откройте index.html в распакованном архиве. Листы PNG в maps/; 00_master_orthographic.png — чистый план 4096 × 4096 px без сетки, 08_chunk_matrix.png — индекс 64 чанков. В chunks/ каждый фрагмент 512 × 512 px и 128 × 128 м. Изображения — картографический blockout, не фотореалистичные текстуры и не готовые игровые меши.

## Источник и канон
В предоставленном архиве «Атлас Меридиана - Copy (1).zip»: index.html и water.html (Пеший Меридиан, Спуск к морю, география рабочего дня), campaign.html, lower-ring.webp и sea-routes.webp. Два оригинальных плана скопированы в source_reference/ для сравнения. План Нижнего кольца оцифрован вручную приблизительно по масштабу 20 м / 70 пикселей превью. 16 мест, четыре улицы и четыре моста сохранены как идентификаторы и относительное размещение; контуры домов и координаты не являются точной съёмкой. В исходнике четыре главы с устойчивыми состояниями воды, насосный цикл 96 с (0–32 подача, 32–68 работа, 68–84 сброс, 84–96 тишина), высоты относительно прачечной 0/+2/+4/+6/+9 м. В gameplay_rules.json канон отделён от новой суточной модели. Два исходных морских маршрута имеют опубликованную длину туда-обратно 166 и 188 м; оцифрованные здесь линии не претендуют на точное повторение измерения.

## Форматы
- city_local.geojson: векторные данные в локальных метрах, не WGS84. Свойство source=atlas_digitized обозначает приблизительную оцифровку; proposal — новое проектирование; mixed_proposal — сочетание. category и id позволяют импортировать и редактировать слои.
- height_m.npy: float32, 1025 × 1025 вершин. height_u16.png: 16 bit, диапазон и формула декодирования в world_metadata.json. Это поле высот, а не подготовленный к импорту Unreal Landscape asset (размеры компонентов и Z-scale настроить отдельно). Для воды высота относится к дну, поверхность воды строится отдельно. Высоты между опорными местами проектные, местами потребуются террасы.
- semantic_ids.png: 1024 × 1024 ячеек, значения ID, не цветовая картинка. 1 грунт, 2 вода, 3 городской грунт, 4 дорога, 5 здание, 6 мост, 7 площадь, 8 стена. Растровая маска не заменяет геометрию и коллизии, особенно у мостов/узких проходов. Приоритет перекрытия хранится в генераторе.
- surface_flow_d8.png: 8 направлений локального спуска, 255 вода или отсутствие спуска. Это НЕ гидросимуляция: не заполнены ямы, не учтены здания, бордюры, водостоки с кровли, осадки и пропускная способность.
- activity_*.png: 0…255, относительная интенсивность 0…1, четыре времени суток. Сырые поля ограничены кандидатами на пешеходную поверхность; визуальные ореолы на листах сглажены только для читаемости. Интенсивность не равна числу NPC и не является проверенной доступностью.
- chunks.json: границы в метрах, список ID зданий, POI, соседи, срезы высот и масок [y0,y1,x0,x1], правые границы исключающие. Чанки пересекают объекты; при сборке не дублировать экземпляры, использовать глобальный id. Высоты общие, 129×129 на чанк. Срезы масок 128×128.
- landmarks.json: POI, происхождение, координаты и высоты.
- gameplay_rules.json: сценарные правила атласа и предложенная суточная активность.
- validation.json: результаты ограниченных геометрических проверок и известные ограничения.

## Сборка в Unreal
1. Создать проект и импортировать данные в локальной системе. Предложенный переход X=100*x, Y=-100*y, Z=100*z в см, направление и origin сверить с существующей сценой проекта. Не заменять существующий уровень канона без сверки.
2. Создать террейн с общими вершинами или преобразовать heightfield к разрешению Landscape. Отдельно построить берега, поверхности воды и подпорные стены.
3. Векторные контуры превратить в здания, учесть высоту, этажность и двери. Мосты, лестницы и нависающие галереи — отдельные меши. Опорные отметки дворов проверить вручную.
4. Построить NavMesh, проверить физический проход персонажа 1.4 м и обзор 1.8 м, связать подходы к мостам. LR_BR1 и LR_BR3 отмечены как требующие проверки подходов. Схема не гарантирует сплошную связность улиц.
5. Развести подачу под давлением, возврат, аварийный перелив и дождевой сток. Геометрия сетей условна; локальные ветви — кандидаты, а не проверенный связный трубопровод. Нужны узлы, инверты, диаметры, уклон каждого участка, насосные и накопительные ёмкости, а затем симуляция.
6. Реализовать четыре устойчивых состояния воды и отдельный 96-секундный насосный цикл по канону. Суточный цикл NPC независим: использовать относительные поля только после валидации NavMesh, вводить реальные расписания и бюджет населения.
7. После blockout генерировать высокодетализированные художественные виды чанков с зафиксированными масками/высотами и общим стилем. Чистый план — пространственный референс, не albedo. Не переносить перспективные AI-артефакты в геометрию.

## Проверки
64 точных пиксельных обрезки 4K master подтверждены; границы высот общие; 9 мостовых осей пересекают канал, а их конечные точки за пределами канала. Опорные высоты проверены с погрешностью дискретной выборки до 0.05 м. Не проверены физика, навигация, пересечения зданий, инженерная связность, водная симуляция, расписание NPC и производительность движка. Визуальные деревья и тени — художественные обозначения; отдельные геометрические ассеты растительности не созданы.

## Воспроизведение
scripts/build_geometry.py, scripts/render_maps.py, scripts/build_chunks.py. Python 3 + numpy scipy shapely pillow matplotlib. Запускать по порядку, в распакованной папке. Скрипты — экспериментальные, полный повтор после переноса не проверен. Генерация использует фиксированный seed.
'''
(O/'README_RU.md').write_text(readme,encoding='utf-8')
# local viewer for browsing generated maps
names=[('Генеральный план','01_city_plan.png'),('Чистая ортографическая карта 4K','00_master_orthographic.png'),('Рельеф','02_relief.png'),('Гидравлика','03_hydraulics.png'),('Поверхностный сток','04_surface_drainage.png'),('Суточная активность: сравнение','05_activity_comparison.png'),('06:00','05_activity_06_00.png'),('12:00','05_activity_12_00.png'),('18:00','05_activity_18_00.png'),('00:00','05_activity_00_00.png'),('Нижнее кольцо','06_lower_ring_detail.png'),('Маршруты','07_mobility.png'),('Матрица чанков','08_chunk_matrix.png')]
opts=''.join(f'<option value="maps/{file}">{n}</option>' for n,file in names)
html=f'''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Меридиан / Атлас</title><style>body{{margin:0;background:#f6f1e6;color:#223b39;font:16px system-ui}}header{{padding:18px 24px;background:#213c39;color:#fff}}main{{max-width:1600px;margin:auto;padding:20px}}select,button{{font:inherit;padding:10px;background:#fff;border:1px solid #8c9b8b;border-radius:6px}}.view{{overflow:auto;border:1px solid #a8ad9c;background:#e5decf;margin-top:15px;max-height:85vh}}img{{width:100%;display:block}}p{{max-width:100ch}}a{{color:#166b67}}</style><header><b>МЕРИДИАН / ПРОСТРАНСТВЕННЫЙ АТЛАС</b></header><main><h1>Карты игрового города</h1><p>Проектное расширение, общий масштаб 1 024 × 1 024 м. <a href="README_RU.md">Описание и ограничения</a> · <a href="data/world_metadata.json">Метаданные</a> · <a href="data/validation.json">Проверки</a></p><select id="layer">{opts}</select> <button id="zoom">Увеличить</button> <a id="open" href="maps/01_city_plan.png" target="_blank">Открыть изображение</a><div class="view"><img id="map" src="maps/01_city_plan.png"></div><p>Превью 64 чанков: <select id="chunk">{''.join(f'<option>{c["id"]}</option>' for c in ch)}</select> <a id="tile" href="chunks/A01.png" target="_blank">Открыть чанк</a></p></main><script>const layer=document.getElementById('layer'),map=document.getElementById('map'),a=document.getElementById('open'),z=document.getElementById('zoom'),chunk=document.getElementById('chunk'),tile=document.getElementById('tile');let large=false;layer.onchange=()=>{{map.src=layer.value;a.href=layer.value}};z.onclick=()=>{{large=!large;map.style.width=large?'220%':'100%';z.textContent=large?'Уменьшить':'Увеличить'}};chunk.onchange=()=>{{tile.href='chunks/'+chunk.value+'.png'}}</script></html>'''
(O/'index.html').write_text(html,encoding='utf-8')
# pack the complete atlas
out=Path('/mnt/data/meridian_3d_atlas.zip')
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
 for f in sorted(O.rglob('*')):
  if f.is_file():z.write(f,'meridian_atlas/'+str(f.relative_to(O)))
with zipfile.ZipFile(out) as z:assert z.testzip() is None
print('ZIP',out.stat().st_size,'bytes',len(list(O.rglob('*'))),'entries'); print('all images',len(list(M.glob('*.png'))),'chunks',len(list((O/'chunks').glob('*.png'))))

