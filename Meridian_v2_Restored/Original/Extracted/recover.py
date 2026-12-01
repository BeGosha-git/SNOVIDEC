"""Recover the city records from the surviving UTF-8 production files. Python 3.9+."""

import hashlib
import json
import math
import re
from collections import Counter
from html import escape
from pathlib import Path


OUT = Path(__file__).resolve().parent
SOURCE = OUT.parent / "Project"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes())


def save_json(path, data):
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def verify_sources():
    blobs = load(SOURCE.parent / "git-blobs.json")
    checked = 0
    for name, expected in blobs.items():
        path = SOURCE / name
        raw = path.read_bytes()
        header = ("blob %d\0" % len(raw)).encode("ascii")
        require(hashlib.sha1(header + raw).hexdigest() == expected, name + " differs from Git")
        checked += 1
    return checked


def fields(pattern, text):
    match = re.search(pattern, text, re.M)
    if not match:
        raise ValueError("Missing field: " + pattern + " in " + text[:130])
    return match.groups()


def parse_objects(text):
    return [json.loads(line.removeprefix("- ")) for line in text.splitlines() if line.strip()]


def read_sections(text):
    parts = re.split(r"^## (.+)\n", text, flags=re.M)
    return dict(zip(parts[1::2], (value.strip() for value in parts[2::2])))


def parse_floors(text):
    floors = []
    blocks = re.split(r"^### (\w+) — (\w+); пол z=([\d.-]+)м; высота=([\d.]+)м\n", text, flags=re.M)
    for pos in range(1, len(blocks), 5):
        fid, kind, z, height, body = blocks[pos:pos + 5]
        holes, = fields(r"^Отверстия в перекрытии: (.+)$", body)
        floor = dict(id=fid, kind=kind, z_m=float(z), height_m=float(height),
                     slab_holes=json.loads(holes), rooms=[])
        chunks = re.split(r"^#### (\w+) — (.+)\n", body, flags=re.M)
        for idx in range(1, len(chunks), 3):
            rid, name, info = chunks[idx:idx + 3]
            rect, corners, area, clear = fields(
                r"^Границы в локальном плане (.+?)м; мировые углы (.+?)м?; площадь ([\d.]+)м²; чистая высота ([\d.]+)м\.", info)
            floor_mat, wall_mat, ceil_mat, look = fields(r"^Пол (\w+), стены (\w+), потолок (\w+)\. (.*)$", info)
            opens, = fields(r"^Проёмы: (.*?)\. Все вещи:", info)
            props = []
            for line in info.splitlines():
                if line.startswith("- "):
                    pid, asset, xyz, rot, dims, mat, parent = fields(
                        r"^- (\w+) / (\w+): низ в (.+?), поворот Z=([\d.-]+)°, габариты=(.+?)м, материалы=(.+?), parent=(.+?)\.$", line)
                    props.append(dict(id=pid, asset_id=asset, bottom_xyz=json.loads(xyz), rotation_z_deg=float(rot),
                                      dimensions_m=json.loads(dims), materials=mat.split(","), parent=parent))
            floor["rooms"].append(dict(id=rid, name_ru=name, local_rect_m=json.loads(rect), corners_xyz=json.loads(corners),
                                       area_m2=float(area), clear_height_m=float(clear), floor_material=floor_mat,
                                       wall_material=wall_mat, ceiling_material=ceil_mat, look_ru=look,
                                       opening_ids=re.findall(r"B\d+_O\d+", opens), props=props))
        floors.append(floor)
    return floors


def parse_card(path, indexed):
    text = path.read_text(encoding="utf-8")
    sections = read_sections(text)
    bid = path.stem
    start_state, = fields(r"^# B\d+ — состояние v2: (.+)$", text)
    pop, anomaly = fields(r"^\*\*Жильцов: (\d+)\. Аномалия: (.+?)\.\*\*", text)
    address, district, block, kind = fields(r"^Адрес: (.+?)\. Район (\w+); квартал (\w+); тип: (.+?)\.$", text)
    footprint, anchor, door, node = fields(
        r"^Место на карте: footprint=(.+?)\. Anchor=(.+?); .+? Вход: (.+?); узел пути (\w+)\.", text)
    facade, depth = fields(r"Размер фасада ([\d.]+)м, средняя глубина ([\d.]+)м", text)
    foundation, roof = parse_objects(sections["Основа и кровля"])
    floors = parse_floors(sections["Полный план этажей"])
    doors = parse_objects(sections["Все двери и окна"])
    stairs = parse_objects(sections["Все лестницы"])
    housing = sections["Жильё и рабочие места"]
    units, end = json.JSONDecoder().raw_decode(housing)
    work = json.loads(housing[end:].strip())
    census = sections["V2 — текущее заселение"]
    residents = []
    for row in re.findall(r"^- NPC.*$", census, re.M):
        pid, name, hid, uid, rid, bed, item = fields(
            r"^- (\w+) — (.+?); домохозяйство (\w+); (\w+); (\w+); кровать (\w+); вещь (\w+)\.", row)
        residents.append(dict(id=pid, name_ru=name, household_id=hid, unit_id=uid, room_id=rid, bed_id=bed,
                              personal_item_id=item, building_id=bid))
    workers = []
    for row in re.findall(r"^- Работает .*?$", census, re.M):
        pid, name, job, room = fields(r"^- Работает (\w+) — (.+?): (.+?); (\w+)\.", row)
        workers.append(dict(id=pid, name_ru=name, job_ru=job, room_id=room, building_id=bid))
    declared_pop, declared_workers = fields(r"^Жильцов: (\d+); назначений работников: (\d+)", census)
    require(int(pop) == int(declared_pop) == len(residents) and int(declared_workers) == len(workers), bid + " census")
    rooms = [r for f in floors for r in f["rooms"]]
    props = [p for r in rooms for p in r["props"]]
    checks = {"floors": len(floors), "rooms": len(rooms), "props": len(props), "openings": len(doors),
              "units": len(units), "beds": sum(len(u["bed_slots"]) for u in units)}
    for key, count in checks.items():
        require(indexed[key] == count, f"{bid} {key}: {count} != {indexed[key]}")
    for items in (floors, rooms, props, doors, stairs):
        require(len({v["id"] for v in items}) == len(items), bid + " repeated ID")
    opening_ids = {o["id"] for o in doors}
    require(all(set(r["opening_ids"]) <= opening_ids for r in rooms), bid + " room/opening reference")
    prop_ids = {p["id"] for p in props}
    require(all(p["parent"] == "room" or p["parent"] in prop_ids for p in props), bid + " parent")
    return dict(id=bid, source=path.relative_to(SOURCE).as_posix(), address=address, district=district,
                block=block, kind_ru=kind, state_v2=start_state, anomaly_id=None if anomaly=="нет" else anomaly,
                footprint_xy=json.loads(footprint), anchor_xyz=json.loads(anchor), entrance_xyz=json.loads(door),
                entrance_node_id=node, facade_m=float(facade), mean_depth_m=float(depth), look_ru=sections["Облик"],
                foundation=foundation, roof=roof, floors=floors, openings=doors, stairs=stairs, housing_units=units,
                workplaces=work, residents_v2=residents, workers_v2=workers,
                story_bindings=json.loads(sections["Привязка к истории"]), blender_brief=sections["Задание для Blender"],
                original_validation=json.loads(sections["Ограничения проверки"]))


def parse_network(street_dir, routes):
    nodes, edges, addresses, streets, differences = {}, {}, {}, {}, {}

    def record_node(nid, xyz, src):
        if nid not in nodes:
            nodes[nid] = {"xyz": xyz, "source": src}
        elif nodes[nid]["xyz"] != xyz:
            key = (nid, tuple(xyz))
            item = differences.setdefault(key, {"id":nid, "xyz_primary": nodes[nid]["xyz"], "alternate_xyz":xyz,
                                               "first_alternate_source":src, "observations":0})
            item["observations"] += 1

    for path in sorted(street_dir.glob("*.json")):
        street = load(path)
        sid = street["id"]
        for edge in street["segments"]:
            eid = edge["id"]
            require(eid not in edges and len(edge["polyline_xyz"]) == 2, eid)
            edges[eid] = {**edge, "evidence":"street_record"}
            for nid, xyz in zip((edge["a"], edge["b"]), edge["polyline_xyz"]):
                record_node(nid, xyz, sid)
        streets[sid] = {"name_ru":street["name_ru"], "design":street["design"], "look_ru":street["look_ru"],
                        "road_mesh":street["road_mesh"], "edge_ids":[e["id"] for e in street["segments"]]}
        rows = path.with_suffix(".md").read_text(encoding="utf-8").split("## Адреса", 1)[1]
        seen = []
        for line in rows.strip().splitlines():
            bid, name, xyz, floors = fields(r"^- (B\d+): (.+?); вход (.+?); (\d+) этажей\.$",line)
            require(bid not in addresses, bid + " has dual primary addresses")
            addresses[bid] = dict(address=name, street_id=sid, entrance_xyz=json.loads(xyz),
                                  floors_without_attic=int(floors))
            seen.append(bid)
        require(sorted(seen) == sorted(street["building_ids"]), sid + " address mismatch")

    route_ids = set()
    for r in routes:
        rid = r["id"]
        ids, coords = r["node_ids"], r["polyline_xyz"]
        require(rid not in route_ids and len(r["edge_ids"]) + 1 == len(ids) == len(coords),rid)
        require(ids[0]==r["start_node_id"] and ids[-1]==r["end_node_id"],rid + " endpoints")
        route_ids.add(rid)
        for nid, xyz in zip(ids, coords):
            record_node(nid, xyz, rid)
        for eid, a, b, start, end in zip(r["edge_ids"], ids, ids[1:], coords, coords[1:]):
            if eid in edges:
                edge = edges[eid]
                require({a,b} == {edge["a"],edge["b"]}, eid + " incompatible observations")
            else:
                edges[eid] = {"id":eid,"a":a,"b":b,"polyline_xyz":[start,end],"evidence":"route_only",
                              "first_route":rid}
    return dict(streets=streets, nodes=nodes, edges=edges, coordinate_alternatives=list(differences.values())), addresses


def rect(x, y, w, h, attrs):
    return f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" {attrs}/>'


def label(x, y, content, size=12, fill="#18383c"):
    return f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size}" fill="{fill}">{escape(str(content))}</text>'


def render_floors(b):
    tiles = len(b["floors"])
    width = 420 * min(tiles,3)
    height = 118 + 330 * math.ceil(tiles/3)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="Arial,sans-serif">',
           f'<title>{escape(b["address"])} · {b["id"]}</title>',rect(0,0,width,height,'fill="#f7f5ee"'),
           label(22,32,b["id"]+" · "+b["address"],22),label(22,55,"Конструктивная основа до повреждений v2. Локальный план в метрах."),
           label(22,76,"Двери — охра, окна — синий, лестничный проём — штрих. Название помещения видно при наведении.")]
    scale = min(360/b["facade_m"],235/b["mean_depth_m"])
    for i, f in enumerate(b["floors"]):
        ox,oy = 24+420*(i%3),140+330*(i//3)
        svg.append(label(ox,oy-22,f'{f["id"]} · пол {f["z_m"]} м · высота {f["height_m"]} м',15))
        for room in f["rooms"]:
            x1,y1,x2,y2=room["local_rect_m"]
            x, y = ox+x1*scale, oy+(b["mean_depth_m"]-y2)*scale
            w, h = (x2-x1)*scale, (y2-y1)*scale
            svg.append("<g><title>"+escape(room["name_ru"]+" · "+room["id"])+"</title>")
            svg.append(rect(x,y,w,h,'fill="#dbe9df" stroke="#476264" stroke-width="1.3"'))
            svg.append(label(x+3,y+13,room["id"].split("_")[-1],10))
            svg.append("</g>")
        for hole in f["slab_holes"]:
            x1,y1,x2,y2=hole["rect_m"]
            svg.append(rect(ox+x1*scale,oy+(b["mean_depth_m"]-y2)*scale,(x2-x1)*scale,(y2-y1)*scale,
                            'fill="none" stroke="#495356" stroke-dasharray="4 2"'))
        for opening in b["openings"]:
            if opening["floor_id"] != f["id"]:
                continue
            x,y = opening["plan_xy_m"]
            x, y = ox+x*scale,oy+(b["mean_depth_m"]-y)*scale
            half=opening["plan_width_m"]*scale/2
            dx,dy = (half,0) if opening["wall_axis"] == "x" else (0,half)
            color = "#b35d20" if opening["kind"]=="door" else "#167f9d"
            svg.append(f'<line x1="{x-dx:.3f}" y1="{y-dy:.3f}" x2="{x+dx:.3f}" y2="{y+dy:.3f}" stroke="{color}" stroke-width="3"><title>{opening["id"]}</title></line>')
        bottom = oy + b["mean_depth_m"]*scale
        svg.append(rect(ox,bottom+10,scale,2,'fill="#18383c"'))
        svg.append(label(ox,bottom+27,"1 м",11))
    svg.append("</svg>")
    return "\n".join(svg)


def render_city(network, addresses, cards):
    all_points=[v["xyz"] for v in network["nodes"].values()]+[a["entrance_xyz"] for a in addresses.values()]
    all_points += [corner for b in cards for corner in b["footprint_xy"]]
    xmin,xmax = min(p[0] for p in all_points), max(p[0] for p in all_points)
    ymin,ymax = min(p[1] for p in all_points), max(p[1] for p in all_points)
    scale=min(1100/(xmax-xmin),840/(ymax-ymin))
    def point(p):
        return (48+(p[0]-xmin)*scale,110+(ymax-p[1])*scale)
    def points(path):
        return " ".join("%.3f,%.3f"%point(p) for p in path)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1010" viewBox="0 0 1200 1010" font-family="Arial,sans-serif">',
         '<title>Улицы и дома Меридиана по сохранившимся координатам</title>',rect(0,0,1200,1010,'fill="#f8f6ed"'),
         label(44,44,"Меридиан · улицы, входы и здания",29),label(44,70,"План по производственным координатам v2. Север вверху. Наведите на знак, чтобы прочитать адрес."),
         label(44,90,"Синие линии — сегменты улиц; пунктир — связи из маршрутов; зелёные точки — входы; охра — сохранился контур здания.")]
    for e in network["edges"].values():
        street=e.get("street_id")
        attrs='stroke="#6c9097"' if street else 'stroke="#adbbba" stroke-dasharray="2 2"'
        sw=max(e.get("width_m",1.25)*scale,0.7)
        title=network["streets"][street]["name_ru"] if street else e["id"]
        svg.append(f'<polyline points="{points(e["polyline_xyz"])}" fill="none" {attrs} stroke-width="{sw:.2f}"><title>{escape(title)}</title></polyline>')
    for b in cards:
        svg.append(f'<a href="планы/{b["id"]}.svg"><polygon points="{points(b["footprint_xy"])}" fill="#d6ad69" stroke="#816b44" stroke-width=".6"><title>{escape(b["address"])}</title></polygon></a>')
    for bid,a in addresses.items():
        x,y=point(a["entrance_xyz"])
        svg.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="1.65" fill="#26544e"><title>{bid} · {escape(a["address"])}</title></circle>')
    svg += [rect(44,964,100*scale,3,'fill="#18383c"'),label(44,988,"100 м"),"</svg>"]
    return "\n".join(svg)


def main():
    checked=verify_sources()
    index={b["id"]: b for b in load(SOURCE/"03_BUILDINGS/building_index.json")["buildings"]}
    cards=[parse_card(p,index[p.stem]) for p in sorted((SOURCE/"03_BUILDINGS/cards").glob("*.md"))]
    routes=load(SOURCE/"07_ROUTES/routes.json")["routes"]
    graph,addresses=parse_network(SOURCE/"02_WORLD/streets",routes)
    require(set(addresses)==set(index),"incomplete set of addresses")
    for b in cards:
        require(b["address"] == addresses[b["id"]]["address"],b["id"]+" card/street address")
        require(b["entrance_xyz"] == addresses[b["id"]]["entrance_xyz"],b["id"]+" card/street entrance")
    changed=load(SOURCE/"00_HANDOFF/TRANSFER_VALIDATION.json")["intentional_changed_source_paths"]
    jobs=[p for p in changed if re.fullmatch(r"11_GENERATION_PROMPTS/complete_jobs/npc/NPC\d+_complete\.txt",p)]
    people={Path(p).stem.split("_")[0]:{"source_job_path":p} for p in jobs}
    for b in cards:
        for info in b["residents_v2"]:
            person=people[info["id"]]
            require("home" not in person,info["id"]+" multiple homes")
            person["name_ru"]=info["name_ru"]
            person["home"]=info
        for info in b["workers_v2"]:
            person=people[info["id"]]
            require(person.get("name_ru",info["name_ru"])==info["name_ru"],info["id"]+" name conflict")
            person["name_ru"]=info["name_ru"]
            person.setdefault("jobs",[]).append(info)
    stats=Counter()
    for b in cards:
        stats["floors"]+=len(b["floors"])
        stats["openings"]+=len(b["openings"])
        stats["stairs"]+=len(b["stairs"])
        stats["housing_units_before_v2"]+=len(b["housing_units"])
        stats["workplaces_before_v2"]+=len(b["workplaces"])
        for f in b["floors"]:
            stats["rooms"]+=len(f["rooms"])
            stats["props"]+=sum(len(r["props"]) for r in f["rooms"])
    stats.update(dict(source_files_verified=checked,addresses=len(addresses),detailed_buildings=len(cards),
                      streets=len(graph["streets"]),nodes=len(graph["nodes"]),edges=len(graph["edges"]),
                      street_edges=sum(e["evidence"]=="street_record" for e in graph["edges"].values()),
                      route_only_edges=sum(e["evidence"]=="route_only" for e in graph["edges"].values()),
                      routes_verified=len(routes),distinct_node_coordinate_alternatives=len(graph["coordinate_alternatives"]),
                      npc_ids_from_job_paths=len(people),known_names=sum("name_ru" in p for p in people.values()),
                      known_homes=sum("home" in p for p in people.values()),known_jobs=sum(len(p.get("jobs",[])) for p in people.values())))
    for directory in ("дома","планы"):
        (OUT/directory).mkdir(exist_ok=True)
    for b in cards:
        save_json(OUT/"дома"/(b["id"]+".json"),b)
        (OUT/"планы"/(b["id"]+".svg")).write_bytes(render_floors(b).encode("utf-8"))
    save_json(OUT/"граф.json",graph)
    save_json(OUT/"адреса.json",addresses)
    save_json(OUT/"жители.json",people)
    save_json(OUT/"проверка.json",dict(stats))
    (OUT/"город.svg").write_bytes(render_city(graph,addresses,cards).encode("utf-8"))
    print(json.dumps(stats,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
