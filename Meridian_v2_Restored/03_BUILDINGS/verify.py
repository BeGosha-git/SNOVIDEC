"""Validate the delivered files against the surviving source, independently of generation."""

import hashlib
import json
import math
from collections import Counter
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
P=ROOT/"Original/Project"
E=ROOT/"Original/Extracted"


def read(path):return json.loads(path.read_bytes())


def run():
    source={b["id"]:b for b in read(P/"03_BUILDINGS/building_index.json")["buildings"]}
    city={b["id"]:b for b in read(ROOT/"02_WORLD/city.json")["buildings"]}
    address=read(E/"адреса.json");units=read(HERE/"active_housing.json")
    people=read(ROOT/"06_RESIDENTS/residents.json")["residents"]
    services={s["building_id"]:s for s in read(ROOT/"06_RESIDENTS/services.json")["services"]}
    assert source.keys()==city.keys()==address.keys()
    used_beds={p["home"]["bed_id"] for p in people};all_beds=set(); totals=Counter()
    for k,b in city.items():
        assert all((HERE/d/(k+x)).is_file() for d,x in [("cards",".md"),("plans",".svg"),("states_v2/plans",".svg")])
        f=HERE/"specs"/(k+".json");s=read(f);v=read(HERE/"states_v2"/(k+".json"));assert v["base_spec_sha256"]==hashlib.sha256(f.read_bytes()).hexdigest()
        assert b["entry_xyz"]==address[k]["entrance_xyz"] and b["address"]==source[k]["address"]
        if b["geometry_source"]=="source_card":
            original=read(E/"дома"/(k+".json"))
            for part in ["footprint_xy","floors","openings","stairs","roof","housing_units","workplaces","residents_v2","workers_v2"]:
                assert original[part]==s[part],(k,part)
            assert b["state"]==original["state_v2"] and b["anomaly_id"]==original["anomaly_id"]
        rooms={r["id"]:r for level in s["floors"] for r in level["rooms"]}
        props={p["id"]:p for r in rooms.values() for p in r["props"]}
        opens={p["id"]:p for p in s["openings"]}
        for field,n in [("rooms",len(rooms)),("props",len(props)),("openings",len(opens)),("floors",len(s["floors"]))]:
            assert source[k][field]==n,(k,field);totals[field]+=n
        assert {q["opening_id"] for q in v["opening_states"]}==opens.keys()
        assert {q["prop_id"] for q in v["prop_states"]}==props.keys()
        assert {q["room_id"] for q in v["room_states"]}==rooms.keys()
        assert {q["wall_id"] for q in v["wall_states"]}=={w["id"] for w in s["walls"]}
        if k in services:assert services[k]["room_id"] in v["protected_room_ids"]
        for u in s["active_housing"]:
            for slot in u["bed_slots"]:
                assert slot["id"] not in all_beds and props[slot["prop_id"]]["asset_id"]=="AS_BED_SINGLE"
                assert slot["room_id"] in rooms and slot["room_id"] in v["protected_room_ids"]
                all_beds.add(slot["id"])
        totals["pipe_routes"]+=len(v["pipes"]);totals["pipe_supports"]+=sum(q["supports"]["count"] for q in v["pipes"])
        totals["wall_fragments"]+=sum(q["count"] for q in v["fragment_groups"]);totals["rubble_pieces"]+=len(v["rubble"])
        totals["destroyed_roofs"]+=v["roof_state"]["action"]=="remove";totals["anomalies"]+=bool(v["anomaly"]);totals[v["state"]]+=1
        if k in ("B00001","B00002","B00003"):
            placement=ROOT/v["placement_binding"]["source"];p=read(placement)
            assert v["placement_binding"]["sha256"]==hashlib.sha256(placement.read_bytes()).hexdigest()
            assert all(a["line_xyz"]==b["line_xyz"] and a["radius_m"]==b["radius_m"] for a,b in zip(p["pipes"],v["pipes"]))
            assert all(a["world_vertices_xyz"]==b["world_vertices_xyz"] for a,b in zip(p["rubble"],v["rubble"]))
        if k=="B00002":
            assert [q["radius_m"] for q in v["pipes"]]==[.09,.118,.146]*2
            assert all(q["line_xyz"][0]==q["line_xyz"][-1] and q["closed"] and not q["operating"] for q in v["pipes"])
            assert [q["material_id"] for q in v["pipes"]]==["MAT_IRON","MAT_COPPER","MAT_COPPER"]*2
            assert len(v["rubble"])==28 and v["floor_states"][0]["top_z_m"]==8.3223 and len(v["floor_states"][1]["fragments"])==3
            assert all(q["action"]=="remove" for q in v["stairs"]+v["floor_states"][2:])
            assert [p["prop_id"] for p in v["prop_states"] if p["action"]=="keep"]==["B00002_P00002"]
            assert v["anomaly"]["anchor_xyz"]==[621.7312,180.9395,8.7723] and v["anomaly"]["physical_staples"]==2
    goal=read(P/"00_START/PROJECT_SUMMARY.json")["building_states"]
    for field in set(totals)&set(goal):assert totals[field]==goal[field],field
    assert len(all_beds)==1416 and len(used_beds)==960 and used_beds<=all_beds
    report={"verified_buildings":len(source),"source_detail_cards":81,"verified_individual_bed_links":len(all_beds),
            "assigned_beds_resolve":len(used_beds),"source_exemplar_B00002":"geometry, props, floors, pipe circuits, anomaly, Blender binding",
            "protected_service_rooms":len(services),"counts":dict(totals)}
    (HERE/"verified_files.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8",newline="\n")
    print("Verified",len(source),"cards,",len(all_beds),"beds,",len(services),"service rooms")


if __name__=="__main__":run()
