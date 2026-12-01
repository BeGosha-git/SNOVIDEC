"""Bake the small repeatable support and masonry instances to seekable-by-building JSONL lines."""

import bisect
import gzip
import json
import math
from collections import Counter
from pathlib import Path

HERE=Path(__file__).resolve().parent


def read(p):return json.loads(p.read_bytes())


def interpolate(path,count):
    d=[0.]
    for a,b in zip(path,path[1:]): d.append(d[-1]+math.dist(a,b))
    for i in range(count):
        distance=(i+.5)*d[-1]/count
        j=max(1,bisect.bisect_left(d,distance))
        t=(distance-d[j-1])/(d[j]-d[j-1]) if d[j]>d[j-1] else 0
        yield [round(a+t*(b-a),4) for a,b in zip(path[j-1],path[j])]


def expand(key):
    s=read(HERE/"specs"/(key+".json"));v=read(HERE/"states_v2"/(key+".json"))
    if not v["pipes"] and not v["fragment_groups"]:return None
    w={q["id"]:q for q in s["walls"]};floors={q["id"]:q for q in s["floors"]}
    width,depth=s["facade_m"],s["mean_depth_m"];shape=s["footprint_xy"]
    data={"id":key,"supports":[],"wall_fragments":[]}
    for p in v["pipes"]:
        sup=p["supports"];rows=sup.get("xyz") or interpolate(p["line_xyz"],sup["count"])
        for i,xyz in enumerate(rows,1):
            data["supports"].append([p["id"],i,xyz,p["radius_m"]])
    for g in v["fragment_groups"]:
        wall=w[g["wall_id"]];lo,hi=wall["interval_m"];axis=wall["axis"];fixed=wall["coord_m"]
        floor=floors[wall["floor_id"]];rise=floor["height_m"]-.22
        n=g["count"];length=hi-lo
        lines=max(1,min(n,round(math.sqrt(n*rise/max(.1,length)*2.2))))
        for row in range(lines):
            cols=n//lines+(row<n%lines);z=floor["z_m"]+(row+.5)*rise/lines
            for col in range(cols):
                t=lo+length*(col+.5)/cols
                x,y=(fixed,t) if axis=="x" else (t,fixed)
                u=x/width;fraction=y/depth
                point=[round((1-fraction)*((1-u)*shape[0][i]+u*shape[1][i])+fraction*((1-u)*shape[3][i]+u*shape[2][i]),4) for i in (0,1)]+[round(z,4)]
                data["wall_fragments"].append([wall["id"],row,col,point,[round(length/cols*.93,4),.21,round(rise/lines*.91,4)]])
    return data


def run():
    path=HERE/"instances.jsonl.gz";counts=Counter()
    with path.open("wb") as out,gzip.GzipFile(filename="",mode="wb",fileobj=out,mtime=0,compresslevel=6) as dest:
        for p in sorted((HERE/"specs").glob("B*.json")):
            rec=expand(p.stem)
            if rec is None:continue
            for k in ("supports","wall_fragments"):counts[k]+=len(rec[k])
            dest.write((json.dumps(rec,separators=(",",":"))+"\n").encode())
    assert counts=={"supports":143466,"wall_fragments":278419},counts
    print(path.name,dict(counts),path.stat().st_size)


if __name__=="__main__":run()
