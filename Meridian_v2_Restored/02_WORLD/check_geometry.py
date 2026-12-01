"""Check the exported street strips and footprints in world metres."""

import json
import math
import sys
from pathlib import Path

sys.dont_write_bytecode=True
from build_city import EXTRACT, WORLD, Obstructions, normalized, outline_at, closest


def run():
    city=json.loads((WORLD/"city.json").read_bytes())
    addresses=json.loads((EXTRACT/"адреса.json").read_bytes())
    blocks=Obstructions()
    for st in city["streets"]:
        for edge in st["segments"]:
            for i,(a,b) in enumerate(zip(edge["polyline_xyz"],edge["polyline_xyz"][1:])):
                length=math.dist(a[:2],b[:2])
                if length>.01:
                    direction=normalized(b[0]-a[0],b[1]-a[1])
                    blocks.add(edge["id"]+"/"+str(i),outline_at(a,direction,edge["width_m"],length))
    buildings=city["buildings"]
    for b in buildings:
        assert addresses[b["id"]]["entrance_xyz"]==b["entry_xyz"]
        if b["geometry_source"]=="source_card":
            source=json.loads((EXTRACT/"дома"/(b["id"]+".json")).read_bytes())
            assert b["footprint_xy"]==source["footprint_xy"]
            blocks.add(b["id"],b["footprint_xy"])
    checked=0;failures=[];recessed=[]
    for b in buildings:
        if b["geometry_source"]=="source_card":continue
        poly=b["footprint_xy"];hits=blocks.test(poly)
        if hits:failures.append([b["id"],hits])
        blocks.add(b["id"],poly);checked+=1
        entry=b["entry_xyz"][:2];nearest=closest(entry,poly[0],poly[1])
        gap=math.dist(entry,nearest)
        if gap>.05:recessed.append([b["id"],round(gap,3)])
    res={"verified_source_doors":len(buildings),"verified_source_contours":len(buildings)-checked,"reconstructed_checked":checked,
         "tolerance_m":.015,"test":"planar footprint vs other footprints and source centreline-width strips; end caps stop at source endpoints",
         "drawing_registration_verified":False,"intersections":failures,"recessed_door_approaches_m":recessed,
         "maximum_door_to_facade_m":max((v[1] for v in recessed),default=0)}
    (WORLD/"verified_geometry.json").write_text(json.dumps(res,ensure_ascii=False,indent=2)+"\n",encoding="utf8",newline="\n")
    print("Checked",checked,"reconstructed,",len(failures),"conflicts,",len(recessed),"recessed thresholds")
    if failures:raise ValueError(failures[:3])


if __name__=="__main__":run()
