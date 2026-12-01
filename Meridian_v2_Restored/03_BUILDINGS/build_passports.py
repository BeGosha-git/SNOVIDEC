"""Expand the preserved v1 counts and v2 rules into inspectable building passports."""

import hashlib
import html
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROJECT = ROOT / "Original/Project"
EXTRACT = ROOT / "Original/Extracted"
OCCUPIED = "maintained"
RUIN = {"structural_ruin", "ruin_pipe_hybrid"}
PIPE = {"pipe_engulfed", "ruin_pipe_hybrid"}
ROOM_NAMES = ["Входная галерея", "Лестничная клетка", "Кухня", "Умывальная", "Общая комната", "Спальня"]
COLOR = {"maintained":"#507c68","pipe_engulfed":"#549196","ruin_pipe_hybrid":"#925d48","structural_ruin":"#9a8666"}


def read(p): return json.loads(p.read_bytes())


def write(p,value):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,separators=(",",":"),ensure_ascii=False)+"\n",encoding="utf8",newline="\n")


def put(p,s):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(s,encoding="utf8",newline="\n")


def seed(key):
    return int.from_bytes(hashlib.sha256(("12012026/"+key).encode()).digest()[:8],"big")


def rounded(x):return round(x,4)


def share(total, count, index):
    return total//count + (index<total%count)


def world(poly,u,v,z):
    return [rounded((1-v)*((1-u)*poly[0][j]+u*poly[1][j])+v*((1-u)*poly[3][j]+u*poly[2][j])) for j in (0,1)]+[rounded(z)]


def asset_samples(exact):
    assets={}
    for b in exact.values():
        for f in b["floors"]:
            for r in f["rooms"]:
                for p in r["props"]:assets.setdefault(p["asset_id"],[p["dimensions_m"],p["materials"]])
    return assets


def generate_base(b,counts,assets,service):
    key=b["id"];poly=b["footprint_xy"];base=b["base_z_m"]
    width=math.dist(poly[0],poly[1]);depth=math.dist(poly[0],poly[3])
    yaw=rounded(math.degrees(math.atan2(poly[1][1]-poly[0][1],poly[1][0]-poly[0][0])))
    randomizer=random.Random(seed(key+"/rooms"))
    hall=min(1.75,width*.23);left=(width-hall)/2;right=left+hall
    rects=[(left,0,right,depth),(0,depth*.64,left,depth),(0,0,left,depth*.32),(0,depth*.32,left,depth*.64),
           (right,0,width,depth*.44),(right,depth*.44,width,depth)]
    above=b["above_ground_floors"];basement=counts["floors"]==above+2
    schedule=([("B01","basement",base-2.6,2.6)] if basement else [])
    schedule += [(f"F{i:02}","occupied",base+(3.5+(i-1)*3.15 if i else 0),3.5 if i==0 else 3.15) for i in range(above)]
    attic_z=base+3.5+(above-1)*3.15
    schedule.append(("A00","attic",attic_z,b["roof_z_m"]-attic_z))
    floors=[];openings=[];stairs=[];prop_index=0
    xyz=lambda x,y,z:world(poly,x/width,y/depth,z)
    # Ground access projects the documented street threshold onto the restored facade.
    dx=poly[1][0]-poly[0][0];dy=poly[1][1]-poly[0][1]; ex,ey=b["entry_xyz"][:2]
    entry_x=min(width-.45,max(.45,((ex-poly[0][0])*dx+(ey-poly[0][1])*dy)/width))
    opening_defs=[]
    for fi,(floor_id,kind,z,height) in enumerate(schedule):
        rooms=[];names=ROOM_NAMES.copy()
        if floor_id=="F00":
            names[2]="Рабочая комната";names[4]=service["label_ru"] if service else "Приёмная";names[5]="Кладовая"
        if kind=="attic":names=["Чердачный проход","Лестничный выход","Сушильня","Осмотровый лаз","Кладовая строп","Вентиляционная камера"]
        if kind=="basement":names=["Нижний проход","Лестничный марш","Топочная","Водосборник","Угольный склад","Ремонтная ниша"]
        floor_prefix=key+"_"+floor_id
        for r,(x1,y1,x2,y2) in enumerate(rects):
            rooms.append({"id":f"{floor_prefix}_R{r+1:02}","name_ru":names[r],
                "local_rect_m":[rounded(x) for x in (x1,y1,x2,y2)],"corners_xyz":[xyz(x,y,z) for x,y in [(x1,y1),(x2,y1),(x2,y2),(x1,y2)]],
                "area_m2":rounded((x2-x1)*(y2-y1)),"clear_height_m":rounded(height-.23),"floor_material":"MAT_STONE_WET" if kind=="basement" or r==3 else "MAT_WOOD_FLOOR",
                "wall_material":"MAT_PLASTER_DAMP" if kind=="basement" or r==3 else "MAT_PLASTER_WARM","ceiling_material":"MAT_PLASTER_WARM","opening_ids":[],"props":[]})
        def opening(kind_name,xy,ra,rb=None,side="internal"):
            oid=f"{key}_O{len(openings)+1:04}"; sill=0 if kind_name=="door" else min(1.08,height*.34)
            aperture=.92 if kind_name=="door" else .72
            op={"id":oid,"kind":kind_name,"floor_id":floor_id,"edge":side,"world_xyz":xyz(*xy,z+sill),"plan_xy_m":list(map(rounded,xy)),
                "room_a":rooms[ra]["id"],"room_b":rooms[rb]["id"] if rb is not None else None,
                "width_m":aperture,"height_m":2.05 if kind_name=="door" else 1.12,"sill_m":rounded(sill)}
            openings.append(op);rooms[ra]["opening_ids"].append(oid)
            if rb is not None:rooms[rb]["opening_ids"].append(oid)
        for ri in range(1,6):
            x1,y1,x2,y2=rects[ri];opening("door",((left if ri<=3 else right),(y1+y2)/2),0,ri)
        ground=(floor_id=="F00")
        if ground:opening("door",(entry_x,0),2 if entry_x<left else 4 if entry_x>right else 0,side="front")
        nw=share(counts["openings"],len(schedule),fi)-5-ground
        sides=[(1,"left"),(2,"left"),(3,"left"),(4,"right"),(5,"right"),(1,"back"),(2,"front"),(4,"front"),(5,"back")]
        for wi in range(nw):
            si=wi%len(sides);ri,side=sides[si];x1,y1,x2,y2=rects[ri]
            per=1+(nw-1-si)//len(sides);f=((wi//len(sides))+.5)/per
            if side in ("left","right"):xy=(x1 if side=="left" else x2,y1+f*(y2-y1))
            else:xy=(x1+f*(x2-x1),y1 if side=="front" else y2)
            opening("window",xy,ri,side=side)
        stair_rect=[.14,depth*.64+.12,max(.3,left-.14),depth-.12]
        hole=[] if fi==len(schedule)-1 else [{"id":floor_prefix+"_STAIR_HOLE","rect_m":list(map(rounded,stair_rect))}]
        if hole:
            stairs.append({"id":floor_prefix+"_STAIR","room_id":rooms[1]["id"],"floor_id":floor_id,"to_floor":schedule[fi+1][0],
                          "rise_m":height,"riser_count":math.ceil(height/.18),"kind":"U_return","plan_rect_m":list(map(rounded,stair_rect))})
        # Keep halls and stairs free. Use source catalogue dimensions and deterministic room-specific placement.
        props_target=share(counts["props"],len(schedule),fi)
        bed_count=counts["beds"]//counts["units"] if counts["units"] and floor_id.startswith("F") and 1<=int(floor_id[1:])<=counts["units"] else 0
        picks=[(5,"AS_BED_SINGLE")]*bed_count
        items={2:["AS_STOVE","AS_TABLE_KITCHEN","AS_KETTLE","AS_BOOK"],3:["AS_SINK","AS_LATRINE","AS_CUP"],
               4:["AS_TABLE_DINING","AS_CHAIR","AS_OIL_LAMP","AS_BOOK"],5:["AS_CHEST","AS_WARDROBE","AS_LINEN_BUNDLE","AS_CUP"]}
        if ground:items[2]=["AS_WORKBENCH","AS_VISE","AS_CRATE","AS_ROPE_COIL"]
        if ground and service:
            landmark={"pump_station":"AS_PUMP","school":"AS_BLACKBOARD","market_hall":"AS_MARKET_STALL","clinic":"AS_MEDICINE_CABINET",
                      "laundry_mangle":"AS_LAUNDRY_MANGLE","metalworker_repair":"AS_ANVIL","weaver_workshop":"AS_LOOM","bakery":"AS_FLOUR_SACK"}
            items[4][0]=landmark.get(service["function"],"AS_DESK")
        if kind!="occupied":items={2:["AS_CRATE","AS_PLANK_STACK"],3:["AS_WASHBASIN","AS_ROPE_COIL"],4:["AS_SHELF","AS_LINEN_BUNDLE"],5:["AS_CHEST","AS_BARREL"]}
        for q in range(props_target-len(picks)):
            ri=2+q%4;picks.append((ri,items[ri][q//4%len(items[ri])]))
        occupied=defaultdict(list);used_beds=[]
        for ri,asset in picks:
            room=rooms[ri];x1,y1,x2,y2=rects[ri];dims,mats=assets[asset];parent="room"
            def placement(size):
                sx,sy,sz=size
                if x2-x1<sx+.12 or y2-y1<sy+.12:return None
                # Prefer outer walls. A fixed 10 cm clearance keeps props in the room.
                for j in range(36):
                    ux=(j%6+.25)/5.5;uy=(j//6+.25)/5.5
                    x=x1+sx/2+.06+ux*(x2-x1-sx-.12)
                    y=y1+sy/2+.06+uy*(y2-y1-sy-.12)
                    if all(abs(x-a)>(sx+c)/2+.025 or abs(y-bb)>(sy+d)/2+.025 for a,bb,c,d in occupied[ri]):
                        return (x,y,z+.04)
                return None
            pos=placement(dims)
            if pos:
                occupied[ri].append((*pos[:2],*dims[:2]))
            elif asset=="AS_BED_SINGLE" and used_beds:
                lower=[q for q in used_beds if q[2]<z+.2]
                under=lower[(len(used_beds)-len(lower))%len(lower)]
                pos=(under[0],under[1],under[2]+.85);parent=under[3]
            else:
                # Wall pockets preserve passage through small reconstructed wings.
                asset="AS_BOOK" if ri!=3 else "AS_CUP";dims,mats=assets[asset]
                j=len(room["props"]);sx,sy,sz=dims
                pos=(min(x2-sx/2,max(x1+sx/2,x1+.25+(j%4)*.31)),y2-sy/2-.035,z+1.0+.26*(j//4));parent="wall_shelf"
            prop_index+=1;pid=f"{key}_P{prop_index:05}"
            room["props"].append({"id":pid,"asset_id":asset,"bottom_xyz":xyz(*pos),"rotation_z_deg":yaw,"dimensions_m":dims,"materials":mats,"parent":parent})
            if asset=="AS_BED_SINGLE":used_beds.append((*pos,pid))
        floors.append({"id":floor_id,"kind":kind,"z_m":rounded(z),"height_m":rounded(height),"slab_holes":hole,"rooms":rooms})
    return {"id":key,"geometry_source":"reconstructed","footprint_xy":poly,"source_entrance_xyz":b["entry_xyz"],"facade_door_xyz":xyz(entry_x,0,base),
            "facade_m":rounded(width),"mean_depth_m":rounded(depth),"roof":{"type":b["roof_type"],"ridge_z_m":b["roof_z_m"],"base_z_m":rounded(b["roof_z_m"]-b["roof_rise_m"])},
            "floors":floors,"openings":openings,"stairs":stairs}


def metric_totals(buildings,goal):
    out={b["id"]:{} for b in buildings}
    controls={"pipe_routes":{"B00002":6,"B00003":8},"pipe_supports":{"B00002":18,"B00003":24},
              "rubble_pieces":{"B00001":31,"B00002":28,"B00003":7}}
    for name,pool in [("pipe_routes",PIPE),("pipe_supports",PIPE),("rubble_pieces",RUIN),("wall_fragments",RUIN)]:
        fixed=controls.get(name,{})
        for k,n in fixed.items():out[k][name]=n
        ids=sorted((b["id"] for b in buildings if b["state"] in pool and b["id"] not in fixed),key=lambda k:seed(k+name))
        for n,k in enumerate(ids):out[k][name]=share(goal[name]-sum(fixed.values()),len(ids),n)
    return out


def wall_segments(base):
    walls=[]
    for floor in base["floors"]:
        # Split collinear room segments at intermediate endpoints before merging.
        records=defaultdict(list)
        for room in floor["rooms"]:
            x1,y1,x2,y2=room["local_rect_m"]
            for axis,line,start,end in [("x",x1,y1,y2),("x",x2,y1,y2),("y",y1,x1,x2),("y",y2,x1,x2)]:
                records[(axis,rounded(line))].append((start,end,room["id"]))
        for (axis,line),rows in sorted(records.items()):
            positions=sorted(set(v for row in rows for v in row[:2]))
            for a,c in zip(positions,positions[1:]):
                m=(a+c)*.5;owners=[room for lo,hi,room in rows if lo<=m<=hi]
                if owners:
                    walls.append({"id":f"{base['id']}_W{len(walls)+1:04}","floor_id":floor["id"],"axis":axis,"coord_m":line,
                                  "interval_m":[rounded(a),rounded(c)],"room_ids":owners})
    return walls


def v2_state(b,base,quota,service):
    k=b["id"];state=b["state"];ruined=state in RUIN;randomizer=random.Random(seed(k+"/changes"))
    rooms=[r for f in base["floors"] for r in f["rooms"]]
    protected={r["id"] for r in rooms if state==OCCUPIED or service and r["id"].endswith(("_F00_R01","_F00_R02"))}
    if service:protected.add(service["room_id"])
    walls=base["walls"]
    change={"building_id":k,"state":state,"assignment_source":b["state_source"],"operation_source":"authored_reconstruction",
            "base_spec_sha256":hashlib.sha256((HERE/"specs"/(k+".json")).read_bytes()).hexdigest(),
            "protected_room_ids":sorted(protected),"roof_state":{"action":"remove" if ruined else "keep","roof_type":b["roof_type"]}}
    exposed_floor=base["floors"][-1]["id"]
    change["room_states"]=[{"room_id":r["id"],"action":"protect" if r["id"] in protected else "debris" if ruined else "inspect"} for r in rooms]
    change["floor_states"]=[{"floor_id":f["id"],"action":"edge_break" if ruined and f["id"]==exposed_floor else "keep",
                             "side":"rear","depth_ratio":.19 if ruined and f["id"]==exposed_floor else 0} for f in base["floors"]]
    broken_wall=[]
    for w in walls:
        action="keep"
        if ruined and not (protected & set(w["room_ids"])) and (w["floor_id"]==exposed_floor or randomizer.random()<.35):
            action="fracture";broken_wall.append(w["id"])
        change.setdefault("wall_states",[]).append({"wall_id":w["id"],"action":action})
    change["opening_states"]=[{"opening_id":o["id"],"action":"remove_frame" if ruined and o["kind"]=="window" and randomizer.random()<.33 else "keep"} for o in base["openings"]]
    change["prop_states"]=[{"prop_id":q["id"],"action":"remove" if ruined and r["id"] not in protected and randomizer.random()<.4 else "keep"}
                           for r in rooms for q in r["props"]]
    shape=b["footprint_xy"];z=b["base_z_m"];height=b["roof_z_m"]-b["roof_rise_m"]-z
    pipes=[]
    for j in range(quota.get("pipe_routes",0)):
        edge=1+j%3;a,c=shape[edge],shape[(edge+1)%4];up=(j+.5)/quota["pipe_routes"]
        nx,ny=c[1]-a[1],a[0]-c[0];norm=max(.01,math.hypot(nx,ny));nx,ny=nx/norm,ny/norm
        radius=rounded(randomizer.uniform(.065,.17));offset=radius+.09
        def pipe_point(t,h):return [rounded(a[0]+t*(c[0]-a[0])+nx*offset),rounded(a[1]+t*(c[1]-a[1])+ny*offset),rounded(z+h)]
        h=height*(.15+.7*up);t1=randomizer.uniform(.06,.22);t2=randomizer.uniform(.72,.94)
        pipes.append({"id":f"{k}_T{j+1:02}","radius_m":radius,"material_id":"MAT_COPPER" if j%3 else "MAT_IRON",
                      "line_xyz":[pipe_point(t1,max(.25,h-1.6)),pipe_point(t1,h),pipe_point(t2,h),pipe_point(t2,min(height-.2,h+1.15))],
                      "supports":{"count":share(quota["pipe_supports"],quota["pipe_routes"],j),"interval":"equal arc length, midcell","stand_off_m":rounded(offset)}})
    change["pipes"]=pipes
    rubble=[]
    for j in range(quota.get("rubble_pieces",0)):
        rubble.append({"id":f"{k}_RUB{j+1:03}","xyz":world(shape,randomizer.uniform(.08,.92),randomizer.uniform(.55,.92),z+.045),
                       "dimensions_m":[rounded(randomizer.uniform(lo,hi)) for lo,hi in [(.09,.43),(.06,.31),(.04,.24)]],
                       "rotation_deg":randomizer.randint(0,359),"material_id":"MAT_STONE_LIMESTONE"})
    change["rubble"]=rubble
    change["fragment_groups"]=[{"wall_id":wid,"count":share(quota["wall_fragments"],len(broken_wall),i),
                                 "pattern":"running_bond","seed":seed(wid)%2147483647} for i,wid in enumerate(broken_wall)] if broken_wall else []
    change["anomaly"]=None if not b["anomaly_id"] else {"id":b["anomaly_id"],"anchor_xyz":world(shape,.74,.91,z+1.2),
                 "activation":"viewer within 7m and pump cycle in [68,80) seconds","layer":"04","plot_clue":False,
                 "space":"rear facade; cosmetic; passages remain open","placement_source":"reconstructed"}
    return change


def bind_beds(base,units):
    rooms={r["id"]:r for f in base["floors"] for r in f["rooms"]}
    for u in units:
        beds=[q for q in rooms[u["room_id"]]["props"] if q["asset_id"]=="AS_BED_SINGLE"]
        assert len(beds)==len(u["bed_ids"])
        original={s["id"]:s for o in base.get("housing_units",[]) for s in o["bed_slots"]}
        u["bed_slots"]=[original.get(k,{"id":k,"room_id":u["room_id"],"prop_id":p["id"],"xyz":p["bottom_xyz"]}) for k,p in zip(u["bed_ids"],beds)]
    base["active_housing"]=units


def source_exemplar(b,base,state):
    if b["id"]!="B00002":return
    state["confirmed_source"]="Original/Project/00_HANDOFF/ASTRA_B00002_START_RU.txt"
    state["protected_room_ids"]=[]
    state["roof_state"]={"action":"remove","gables":"remove","gutters":"disconnected_capped"}
    state["stairs"]=[{"id":s["id"],"action":"remove"} for s in base["stairs"]]
    floor_areas=[(.025,.68,.29,.98),(.69,.57,.98,.98),(.37,.018,.60,.17)]
    shape=b["footprint_xy"]
    state["floor_states"]=[
        {"floor_id":"F00","action":"replace_full_pad","top_z_m":8.3223,"thickness_m":.2,"footprint_xy":shape},
        {"floor_id":"F01","action":"retain_fragments","top_z_m":11.8223,"thickness_m":.2,"fragment_geometry_source":"reconstructed",
         "fragments":[[world(shape,u,v,11.8223) for u,v in [(x,y),(X,y),(X,Y),(x,Y)]] for x,y,X,Y in floor_areas]},
        {"floor_id":"F02","action":"remove"},{"floor_id":"A00","action":"remove"}]
    for item in state["prop_states"]:item["action"]="keep" if item["prop_id"]=="B00002_P00002" else "remove"
    state["sink"]={"prop_id":"B00002_P00002","asset_id":"AS_SINK","room_id":"B00002_F00_R04","pivot_xyz":[618.6214,184.1877,8.3223],
                   "rotation_z_deg":65.4931,"dimensions_m":[.70,.50,.85]}
    walls={w["id"]:w for w in base["walls"]}
    fragment_budget=sum(g["count"] for g in state["fragment_groups"])
    candidates=[]
    for op in state["wall_states"]:
        w=walls[op["wall_id"]]
        op["action"]="fracture" if w["floor_id"] in ("F00","F01") and len(w["room_ids"])==1 else "remove"
        if op["action"]=="fracture":candidates.append(w["id"])
    state["fragment_groups"]=[{"wall_id":wid,"count":share(fragment_budget,len(candidates),i),"pattern":"running_bond",
                               "seed":seed(wid)%2147483647} for i,wid in enumerate(candidates)]
    opening_info={o["id"]:o for o in base["openings"]}
    for op in state["opening_states"]:
        if opening_info[op["opening_id"]]["floor_id"] in ("F02","A00"):op["action"]="remove"
    for op in state["room_states"]:op["action"]="closed_ruin"
    state["frame"]={"self_supporting":True,"foundation_anchor":True,"pressure":False}
    for i,pipe in enumerate(state["pipes"]):
        radius=(.09,.118,.146)[i%3];v=.52+i*.048;top=5.76+radius; low=.32+i*.115
        path=[(.095,v,low),(.095,v,top),(.885,v,top),(.885,v,2.14+i*.23),(.885,v+.12,2.14+i*.23),
              (.885,v+.12,low),(.095,v+.12,low),(.095,v,low)]
        pipe.update({"radius_m":radius,"material_id":"MAT_IRON" if i in (0,3) else "MAT_COPPER",
                     "line_xyz":[world(shape,u,t,b["base_z_m"]+z) for u,t,z in path],
                     "closed":True,"operating":False,"geometry_source":"reconstructed"})
    state["anomaly"]={"id":"AN10","name_ru":"Повтор скобы","anchor_xyz":[621.7312,180.9395,8.7723],
             "dimensions_m":[1.,.12,.7],"rotation_z_deg":65.37,"bottom_z_m":8.4223,"physical_staples":2,"reflections":3,
             "layer":"04","active_if_visible_within_m":12,"max_size_px":128,"update_hz":8,"click_cooldown_s":30,"plot_clue":False,
             "runtime_status":"see Godot validation for dynamic effect; static Blender geometry alone is insufficient"}
    assert len(state["pipes"])==6 and len(state["rubble"])==28


def bind_example_placements(key,state):
    if key not in ("B00001","B00002","B00003"):return
    file=ROOT/"09_BLENDER/examples"/key/"placements.json"
    if not file.exists():return
    spec=read(file)
    assert spec["building_id"]==key and len(spec["pipes"])==len(state["pipes"]) and len(spec["rubble"])==len(state["rubble"])
    state["placement_binding"]={"source":file.relative_to(ROOT).as_posix(),"sha256":hashlib.sha256(file.read_bytes()).hexdigest(),
                                "provenance":"new Blender reconstruction constrained by surviving records"}
    for a,p in zip(state["pipes"],spec["pipes"]):
        a.update({name:p[name] for name in ("radius_m","material_id","line_xyz","control_points_xyz","closed","operating")})
        a["mesh_object_id"]=p["id"]
        a["supports"]={"count":len(p["support_xyz"]),"xyz":p["support_xyz"],"source":"reconstructed_blender_frame"}
    state["rubble"]=[{**r,"mesh_object_id":r["id"],"id":old["id"]} for old,r in zip(state["rubble"],spec["rubble"])]
    if key=="B00002":
        assert all(p["closed"] and p["line_xyz"][0]==p["line_xyz"][-1] for p in state["pipes"])
        assert len(spec["floor_fragments"])==3
        state["floor_states"][1]["fragments"]=[f["polygon_top_xyz"] for f in spec["floor_fragments"]]


def plans(b,base,state):
    width=base["facade_m"];depth=base["mean_depth_m"];scale=min(188/width,170/depth)
    cols=min(3,len(base["floors"])); rows=math.ceil(len(base["floors"])/cols)
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {cols*230} {rows*230+68}" width="{cols*230}" height="{rows*230+68}">',
         '<rect width="100%" height="100%" fill="#eee8db"/>','<g font-family="sans-serif" fill="#263c35">',
         f'<text x="15" y="24" font-size="17">{b["id"]} · {html.escape(b["address"])}</text>',
         '<text x="15" y="46" font-size="10">R — номер помещения · зелёный — защищённый интерьер · контур — строительная основа</text>']
    for j,f in enumerate(base["floors"]):
        x=15+j%cols*230;y=80+j//cols*230
        out.append(f'<text x="{x}" y="{y}" font-size="12">{f["id"]} · {f["z_m"]:.2f} м</text>')
        for r in f["rooms"]:
            x1,y1,x2,y2=r["local_rect_m"];rx=x+x1*scale;ry=y+8+(depth-y2)*scale
            color="#b9d3b9" if r["id"] in state["protected_room_ids"] else "#d7cabc" if b["state"] in RUIN else "#c4d2ce"
            out.append(f'<rect x="{rx:.2f}" y="{ry:.2f}" width="{(x2-x1)*scale:.2f}" height="{(y2-y1)*scale:.2f}" fill="{color}" stroke="#344840" stroke-width=".7"><title>{html.escape(r["name_ru"])}</title></rect>')
            out.append(f'<text x="{rx+1.5:.1f}" y="{ry+8:.1f}" font-size="7">{r["id"][-3:]}</text>')
        for o in base["openings"]:
            if o["floor_id"]==f["id"] and o["kind"]=="door":
                px,py=o["plan_xy_m"]
                out.append(f'<circle cx="{x+px*scale:.1f}" cy="{y+8+(depth-py)*scale:.1f}" r="1.7" fill="#9a471e"/>')
    out.append('</g></svg>')
    return "".join(out)


def remaining_plan(b,state):
    poly=b["footprint_xy"];xs,ys=zip(*poly);pad=16
    x0=min(xs)-pad;y0=-max(ys)-pad;width=max(xs)-min(xs)+pad*2;height=max(ys)-min(ys)+2*pad+4
    points=lambda s:" ".join(f"{p[0]:.4f},{-p[1]:.4f}" for p in s)
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {width} {height}"><rect x="{x0}" y="{y0}" width="{width}" height="{height}" fill="#e9e3d6"/>',
         f'<text x="{x0+2}" y="{y0+4}" font-family="sans-serif" font-size="2.2" fill="#274236">{b["id"]} · состояние v2</text>',
         f'<polygon points="{points(poly)}" fill="#d3c6b2" stroke="#564f44" stroke-width=".16"/>']
    if b["id"]=="B00002":
        for frag in state["floor_states"][1]["fragments"]:out.append(f'<polygon points="{points(frag)}" fill="#88715b" stroke="#453d31" stroke-width=".09"/>')
    for r in state["rubble"]:
        x,y,_=r["xyz"];sx,sy,_=r["dimensions_m"];out.append(f'<rect x="{x-sx/2}" y="{-y-sy/2}" width="{sx}" height="{sy}" fill="#827864"/>')
    for p in state["pipes"]:
        col="#557e72" if "COPPER" in p["material_id"] else "#6b5950"
        out.append(f'<polyline points="{points(p["line_xyz"])}" fill="none" stroke="{col}" stroke-width="{p["radius_m"]*2}"/>')
    if state["anomaly"]:
        x,y,_=state["anomaly"]["anchor_xyz"];out.append(f'<circle cx="{x}" cy="{-y}" r=".43" fill="#97374e"><title>{state["anomaly"]["id"]}</title></circle>')
    x,y,_=b["entry_xyz"];out.append(f'<circle cx="{x}" cy="{-y}" r=".35" fill="#3c7e99"><title>Уличный вход</title></circle>')
    out.append(f'<text x="{x0+2}" y="{y0+height-3}" font-family="sans-serif" font-size="1.4" fill="#274236">Север ↑ · круги — вход и аномалия · полосы — трубы</text></svg>')
    return "".join(out)


def generate():
    city=read(ROOT/"02_WORLD/city.json");buildings=city["buildings"]
    census=read(HERE/"active_housing.json");units={b["id"]:b["units"] for b in census}
    services={s["building_id"]:s for s in read(ROOT/"06_RESIDENTS/services.json")["services"]}
    records={b["id"]:b for b in read(PROJECT/"03_BUILDINGS/building_index.json")["buildings"]}
    exact={p.stem:read(p) for p in sorted((EXTRACT/"дома").glob("*.json"))}
    seeds=asset_samples(exact);goals=read(PROJECT/"00_START/PROJECT_SUMMARY.json")["building_states"]
    groups=metric_totals(buildings,goals); totals=Counter(); failures=[];manifest=[]
    for b in buildings:
        key=b["id"];source=records[key];service=services.get(key)
        base=exact.get(key) or generate_base(b,source,seeds,service)
        base["walls"]=wall_segments(base);bind_beds(base,units.get(key,[]))
        base["input_counts"]=source;base["geometry_source"]=b["geometry_source"]
        write(HERE/"specs"/(key+".json"),base)
        overlay=v2_state(b,base,groups[key],service)
        source_exemplar(b,base,overlay)
        bind_example_placements(key,overlay)
        write(HERE/"states_v2"/(key+".json"),overlay)
        rooms=[r for f in base["floors"] for r in f["rooms"]]
        checks={"floors":len(base["floors"]),"rooms":len(rooms),"props":sum(len(r["props"]) for r in rooms),"openings":len(base["openings"])}
        for field,n in checks.items():
            if source[field]!=n:failures.append([key,field,n,source[field]])
        counts={**checks,"pipe_routes":len(overlay["pipes"]),"pipe_supports":sum(p["supports"]["count"] for p in overlay["pipes"]),
                "wall_fragments":sum(g["count"] for g in overlay["fragment_groups"]),"rubble_pieces":len(overlay["rubble"]),
                "destroyed_roofs":int(overlay["roof_state"]["action"]=="remove"),"anomalies":int(overlay["anomaly"] is not None)}
        totals.update(counts);totals[b["state"]]+=1
        put(HERE/"plans"/(key+".svg"),plans(b,base,overlay))
        put(HERE/"states_v2/plans"/(key+".svg"),remaining_plan(b,overlay))
        provenance="Сохранённая геометрия и поэтажные сведения карточки Git." if key in exact else "Координата входа, адрес и числа помещений — из оригинала. Контур, планировки и размещение вещей реконструированы."
        intro=f'# {key} · {b["address"]}\n\n{b["kind_ru"]}. Квартал {b["block_id"]}, район {b["district_id"]}, улица {b["street_id"]}. {provenance}\n\n'
        actions=f'Состояние `{b["state"]}`. Крыша — `{overlay["roof_state"]["action"]}`. Наружных труб {counts["pipe_routes"]}, креплений {counts["pipe_supports"]}, фрагментов стен {counts["wall_fragments"]}, элементов осыпи {counts["rubble_pieces"]}. Аномалия {b["anomaly_id"] or "отсутствует"}.\n\n'
        if service:actions+=f'Служба — {service["label_ru"]}. Сохранить доступ от улицы к помещению `{service["room_id"]}`.\n\n'
        desc=[intro,actions,f'[План этажей](../plans/{key}.svg) · [План состояния v2](../states_v2/plans/{key}.svg) · [Паспорт с координатами и вещами](../specs/{key}.json) · [Операции повреждения](../states_v2/{key}.json)\n\n',
              f'Уличный вход XYZ {b["entry_xyz"]} м. Отметка основания {b["base_z_m"]:.3f} м, конька {b["roof_z_m"]:.3f} м. Сохранить поэтажный проход к лестнице. До сборки применить `states_v2` к основе.\n\n',
              '| Этаж | Отметка, м | Помещения в порядке R01–R06 | Вещи |\n|---|---:|---|---:|\n']
        for f in base["floors"]:desc.append(f'| {f["id"]} | {f["z_m"]:.2f} | {", ".join(r["name_ru"] for r in f["rooms"])} | {sum(len(r["props"]) for r in f["rooms"])} |\n')
        put(HERE/"cards"/(key+".md"),"".join(desc))
        manifest.append({"id":key,"street_id":b["street_id"],"state":b["state"],"provenance":b["geometry_source"],**counts})
    for k in ["pipe_routes","pipe_supports","rubble_pieces","wall_fragments","destroyed_roofs","anomalies",*COLOR.keys()]:
        if totals[k]!=goals[k]:failures.append(["ALL",k,totals[k],goals[k]])
    write(HERE/"building_index.json",{"buildings":manifest})
    write(HERE/"validation.json",{"counts":dict(totals),"buildings":len(manifest),"source_footprints":len(exact),"regenerated_footprints":len(buildings)-len(exact),
                                  "aggregate_failures":failures,"image_registration_verified":False})
    if failures:raise ValueError(failures[:5])
    print(len(manifest),dict(totals),flush=True)


if __name__=="__main__":generate()
