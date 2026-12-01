"""Build the provisional v2 metric layer from Original/Project and Original/Extracted."""

import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORLD = ROOT / "02_WORLD"
HOUSES = ROOT / "03_BUILDINGS"
PROJECT = ROOT / "Original/Project"
EXTRACT = ROOT / "Original/Extracted"


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8", newline="\n")


def rng(key):
    return random.Random(int.from_bytes(hashlib.sha256(("meridian/12012026/" + key).encode()).digest()[:8], "big"))


def ro(x):
    return round(x, 4)


def closest(pt, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = max(0, min(1, ((pt[0]-a[0])*dx + (pt[1]-a[1])*dy)/n)) if n else 0
    return a[0]+t*dx, a[1]+t*dy


def normalized(dx, dy):
    length = math.hypot(dx, dy)
    return (dx / length, dy / length) if length > .001 else (0, 1)


def outline_at(entry, normal, width, depth, half=.5, setback=0):
    nx, ny = normal
    tx, ty = ny, -nx
    return [[ro(entry[0]+u*width*tx+(v*depth+setback)*nx), ro(entry[1]+u*width*ty+(v*depth+setback)*ny)]
            for u,v in [(-half,0),(1-half,0),(1-half,1),(-half,1)]]


def intersect(a,b):
    """Separating axis test. Shared walls are allowed."""
    for shape in (a,b):
        for p,q in zip(shape,shape[1:]+shape[:1]):
            nx,ny=normalized(q[1]-p[1],p[0]-q[0])
            left=[v[0]*nx+v[1]*ny for v in a]
            right=[v[0]*nx+v[1]*ny for v in b]
            if min(max(left),max(right))-max(min(left),min(right))<.015:
                return False
    return True


def cells(poly):
    xs,ys=zip(*poly)
    return [(x,y) for x in range(math.floor(min(xs)/32),math.floor(max(xs)/32)+1)
            for y in range(math.floor(min(ys)/32),math.floor(max(ys)/32)+1)]


class Obstructions:
    def __init__(self):
        self.grid=defaultdict(dict)

    def add(self,key,poly):
        for cell in cells(poly):
            self.grid[cell][key]=poly

    def remove(self,key,poly):
        for cell in cells(poly):
            self.grid[cell].pop(key,None)

    def test(self,poly):
        neighbors={}
        for cell in cells(poly):
            neighbors.update(self.grid.get(cell,{}))
        return [k for k,b in neighbors.items() if intersect(poly,b)]


def read_streets():
    return [{"id":s["id"],"name_ru":s["name_ru"],"design":s["design"],"segments":s["segments"]}
            for path in sorted((PROJECT/"02_WORLD/streets").glob("*.json")) if (s:=read(path))]


def make_layout():
    index=read(PROJECT/"03_BUILDINGS/building_index.json")["buildings"]
    address=read(EXTRACT/"адреса.json")
    graph=read(EXTRACT/"граф.json")
    exact={p.stem:read(p) for p in sorted((EXTRACT/"дома").glob("*.json"))}
    routes=read(PROJECT/"07_ROUTES/routes.json")["routes"]
    bound={r[k][2:] for r in routes for k in ("start_node_id","end_node_id") if r[k].startswith("D_B")}
    maintained={p["id"] for p in index if p["id"] in bound and p["beds"]>0}
    services=bound-maintained
    assert len(maintained)==165 and len(services)==25
    states={k:h["state_v2"] for k,h in exact.items()}
    for key in maintained:
        assert key not in states or states[key]=="maintained"
        states[key]="maintained"
    for key in services:
        assert key not in states or states[key]=="pipe_engulfed"
        states[key]="pipe_engulfed"
    quota=read(PROJECT/"00_START/PROJECT_SUMMARY.json")["building_states"]
    ids=[h["id"] for h in index if h["id"] not in states]
    rng("states").shuffle(ids)
    for state in ("structural_ruin","pipe_engulfed","ruin_pipe_hybrid"):
        n=quota[state]-Counter(states.values())[state]
        for key in ids[:n]: states[key]=state
        del ids[:n]
    assert not ids
    anomalies={k:v["anomaly_id"] for k,v in exact.items()}
    available=[h["id"] for h in index if h["id"] not in exact and h["id"] not in maintained]
    rng("anomalies").shuffle(available)
    for key in available[:quota["anomalies"]-sum(bool(k) for k in anomalies.values())]:
        anomalies[key]=f"AN{rng(key+'anomaly').randint(1,10):02}"
    streets=read_streets()
    roadlines=defaultdict(list)
    blocked=Obstructions()
    for st in streets:
        for e in st["segments"]:
            for j,(a,b) in enumerate(zip(e["polyline_xyz"],e["polyline_xyz"][1:])):
                di=math.dist(a[:2],b[:2])
                if di<.01:continue
                roadlines[st["id"]].append((a,b,e["type"]))
                # Retain the source strip, without widening its authored cross section.
                tangent=normalized(b[0]-a[0],b[1]-a[1])
                strip=outline_at(a,tangent,e["width_m"],di)
                blocked.add(e["id"]+"/"+str(j),strip)
    for key,h in exact.items():
        blocked.add(key,h["footprint_xy"])
    reserved={}
    for key,record in address.items():
        if key in exact:continue
        x,y=record["entrance_xyz"][:2]
        reserved[key]=[[x-2.6,y-2.6],[x+2.6,y-2.6],[x+2.6,y+2.6],[x-2.6,y+2.6]]
        blocked.add("door_"+key,reserved[key])
    nodes=graph["nodes"]
    centers={}
    for row in range(8):
        for col in range(5):
            q=[nodes[f"N{row+dr:02}_{col+dc:02}"]["xyz"] for dr,dc in [(0,0),(0,1),(1,0),(1,1)]]
            centers[5*row+col+1]=[sum(p[i] for p in q)/4 for i in (0,1)]
    out=[];issues=[]
    for bi in index:
        k=bi["id"]; rec=address[k]; street=rec["street_id"]; entry=rec["entrance_xyz"]; randomizer=rng(k+"/geometry")
        if k in exact:
            home=exact[k]; outline=home["footprint_xy"]; block=home["block"]; district=home["district"]
            roof=home["roof"]; rise=ro(roof["ridge_z_m"]-roof["base_z_m"]); top=roof["ridge_z_m"]; roof_type=roof["type"]
            kind=home["kind_ru"]; zbase=home["foundation"]["top_z_m"]; geometry="source_card"
        else:
            blocked.remove("door_"+k,reserved[k])
            lines=roadlines[street]
            a,b,_=min(lines,key=lambda e:math.dist(entry[:2],closest(entry,e[0],e[1])))
            approach=nodes.get("A_"+k,{}).get("xyz") or closest(entry,a,b)
            nx,ny=normalized(entry[0]-approach[0],entry[1]-approach[1])
            if math.dist(entry[:2],approach[:2])<.05:
                nx,ny=normalized(-(b[1]-a[1]),b[0]-a[0])
            rnum=int(k[1:]); courtyard=rnum>=920; palace=915<=rnum<=919
            width=randomizer.uniform(7.2,11.8) if courtyard else randomizer.uniform(11.8,18.0)
            depth=randomizer.uniform(6.5,10.5) if courtyard else randomizer.uniform(10.2,15.8)
            if palace:width,depth=22.,17.
            candidates=[]
            # Try the opposite side only for unregistered inner-court attachment points.
            turns=[0,12,-12] if "A_"+k in nodes else [0,20,-20,90,-90,180]
            for angle in turns:
                ar=math.radians(angle);normal=[nx*math.cos(ar)-ny*math.sin(ar),nx*math.sin(ar)+ny*math.cos(ar)]
                for scale in (1,.88,.76,.64,.53):
                    shape=outline_at(entry,normal,width*scale,depth*scale)
                    hit=blocked.test(shape)
                    candidates.append((len(hit),-scale,abs(angle),shape,hit))
                    if not hit:break
                if not candidates[-1][0] and candidates[-1][1]==-1:break
            _,_,_,outline,hit=min(candidates,key=lambda c:c[:3])
            if hit:
                for shift in (0,.9,1.8,3.1,4.5):
                    for scale in (.85,.68,.51):
                        for angle in (0,-24,24,-45,45,-68,68):
                            ar=math.radians(angle)
                            normal=[nx*math.cos(ar)-ny*math.sin(ar),nx*math.sin(ar)+ny*math.cos(ar)]
                            for half in (.5,.23,.77):
                                alt=outline_at(entry,normal,width*scale,depth*scale,half,shift)
                                if not blocked.test(alt):
                                    outline,hit=alt,[]
                                    break
                            if not hit:break
                        if not hit:break
                    if not hit:break
            if hit:
                for shift in (1.5,4.,6.5,8.):
                    for angle in range(0,360,15):
                        ar=math.radians(angle)
                        normal=[nx*math.cos(ar)-ny*math.sin(ar),nx*math.sin(ar)+ny*math.cos(ar)]
                        for half in (.5,.2,.8):
                            alt=outline_at(entry,normal,max(6.5,width*.62),max(7.,depth*.62),half,shift)
                            if not blocked.test(alt):
                                outline,hit=alt,[]
                                break
                        if not hit:break
                    if not hit:break
            if hit:issues.append({"id":k,"constraint":"fixed source entrance / corridor fit","intersections":hit})
            blocked.add(k,outline)
            match=re.search(r"\bK(\d+)",rec["address"])
            center=[sum(p[i] for p in outline)/4 for i in (0,1)]
            bnum=int(match[1]) if match else min(centers,key=lambda n:math.dist(center,centers[n]))
            block=f"K{bnum:02}"
            district=f"D{(bnum-1)//5+1:02}"
            if k in maintained:
                district=next(f"D{d:02}" for d,(lo,hi) in enumerate([(80,110),(189,235),(245,290),(389,417),(469,516),(608,671),(699,727),(905,912)],1) if lo<=rnum<=hi)
            zbase=entry[2]
            floors=rec["floors_without_attic"]
            roof_type=randomizer.choice(["gable","mansard","hip"])
            rise=ro(randomizer.uniform(1.9,3.1))
            top=ro(zbase+3.5+(floors-1)*3.15+1.8+rise)
            kind=("дворцовый корпус" if palace else "жилой дом" if k in maintained else
                  "служебный корпус" if k in services else randomizer.choice(["переплётная мастерская","медницкая мастерская","тарный склад","красильня","прачечная","столярная мастерская","пекарня","канатная мастерская"]))
            geometry="reconstructed"
        out.append({"id":k,"address":rec["address"],"street_id":street,"district_id":district,"block_id":block,
                    "kind_ru":kind,"footprint_xy":outline,"entry_xyz":entry,"base_z_m":zbase,"roof_z_m":top,
                    "roof_rise_m":rise,"roof_type":roof_type,"state":states[k],"anomaly_id":anomalies.get(k),
                    "geometry_source":geometry,"state_source":"source_card" if k in exact else "route_index_inference" if k in maintained else "reconstructed",
                    "anomaly_source":"source_card" if k in exact else "reconstructed","above_ground_floors":rec["floors_without_attic"],
                    "protected_service":k in services})
    by_id={b["id"]:b for b in out}
    def subsets(poly):
        a,b,c,d=poly
        for front in (0,.18,.33,.46):
            for depth in (1,.8,.62,.52,.43):
                if depth-front<.35:continue
                for left,right in ((0,1),(.16,1),(0,.84),(.16,.84),(.33,1),(0,.67),(.46,1),(0,.54)):
                    pts=[]
                    for u,v in [(left,front),(right,front),(right,depth),(left,depth)]:
                        pts.append([ro((1-v)*((1-u)*a[i]+u*b[i])+v*((1-u)*d[i]+u*c[i])) for i in (0,1)])
                    if math.dist(pts[0],pts[1])>=4.7 and math.dist(pts[0],pts[3])>=4.7:
                        yield ((right-left)*(depth-front),pts)
    pending=[]
    for problem in issues:
        current=by_id[problem["id"]]
        conflicts=[]
        for other_id in problem["intersections"]:
            other=by_id.get(other_id)
            if not other or other["geometry_source"]=="source_card":
                conflicts.append(other_id)
                continue
            if not intersect(current["footprint_xy"],other["footprint_xy"]):continue
            best=None
            first=list(subsets(current["footprint_xy"])); second=list(subsets(other["footprint_xy"]))
            for ar,a in first:
                for br,b in second:
                    score=min(ar,br)+.3*(ar+br)
                    if (best is None or score>best[0]) and not intersect(a,b):best=(score,a,b)
            if best:current["footprint_xy"],other["footprint_xy"]=best[1:]
            else:conflicts.append(other_id)
        if conflicts:pending.append({**problem,"intersections":conflicts})
    issues=pending
    data={"coordinate_system":"X east, Y north, Z up, metres","source_image_registration_verified":False,"buildings":out,"streets":streets}
    save(WORLD/"city.json",data);save(WORLD/"geometry_review.json",issues)
    housing=[]
    for b,bi in zip(out,index):
        if b["id"] not in maintained:continue
        units=[];k=b["id"]
        if k in exact:
            units=[{"id":u["id"],"room_id":u["bed_slots"][0]["room_id"],"bed_ids":[bed["id"] for bed in u["bed_slots"]]} for u in exact[k]["housing_units"]]
        else:
            for i in range(1,bi["units"]+1):
                prefix=f"{k}_F{i:02}"
                units.append({"id":prefix+"_U01","room_id":prefix+"_R06",
                              "bed_ids":[f"{prefix}_BED{j+1:02}" for j in range(bi["beds"]//bi["units"])]})
        housing.append({"id":k,"district_id":b["district_id"],"block_id":b["block_id"],"units":units})
    assert len(housing)==165 and sum(len(h["units"]) for h in housing)==386
    assert sum(len(u["bed_ids"]) for h in housing for u in h["units"])==1416
    save(HOUSES/"active_housing.json",housing)
    print("city",len(out),"fit reviews",len(issues),"streets",len(streets),"homes",len(housing),flush=True)
    return data, index, exact


if __name__=="__main__":
    make_layout()
