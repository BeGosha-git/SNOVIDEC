"""Rebuild the technical layers with Python 3.9+, using only the delivery inputs."""
import bisect
import collections
import html
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
read=lambda filename:json.loads((ROOT/filename).read_bytes())
city=read("02_WORLD/city.json")
rules=read("Original/Project/00_START/data_contract.json")
streets=city["streets"]
buildings=city["buildings"]
edge={e["id"]:e for s in streets for e in s["segments"]}
roadnames={s["id"]:s["name_ru"] for s in streets}
extent=rules["world_extent_m"]
size=rules["chunk_size_m"]
WEEK=7*86400
DAY=86400
QUARTER=21600
DAYS=["Пн","Вт","Ср","Чт","Пт","Сб","Вс"]
INK="#253a3e"
MUTED="#5b6c6d"
PAPER="#f8f5eb"


def save(name,data):
    (HERE/name).write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n","utf8")


def boxclip(shape,lo,hi,axis):
    for bound,sign in ((lo,1),(hi,-1)):
        if not shape:
            break
        out=[]
        for i,p in enumerate(shape):
            q=shape[(i+1)%len(shape)]
            ip=sign*(p[axis]-bound)>=0
            iq=sign*(q[axis]-bound)>=0
            if ip:out.append(p)
            if ip!=iq:
                u=(bound-p[axis])/(q[axis]-p[axis])
                out.append([p[k]+u*(q[k]-p[k]) for k in range(2)])
        shape=out
    return shape


def polygon_area(poly):
    return abs(sum(p[0]*poly[(i+1)%len(poly)][1]-p[1]*poly[(i+1)%len(poly)][0] for i,p in enumerate(poly)))*.5


def segment_in_rect(a,b,x,y):
    t0,t1=0,1
    for k,c in enumerate((x,y)):
        lo,hi=c*size,(c+1)*size
        d=b[k]-a[k]
        if abs(d)<1e-10:
            if not lo<=a[k]<=hi:return False
        else:
            ta,tb=sorted(((lo-a[k])/d,(hi-a[k])/d))
            t0,t1=max(t0,ta),min(t1,tb)
    return t1-t0>1e-10


def tiles(shape):
    ranges=[range(max(0,int(min(p[k] for p in shape)//size)), min(extent[k]//size-1,int(max(p[k] for p in shape)//size))+1) for k in (0,1)]
    return [(x,y) for x in ranges[0] for y in ranges[1]]


def chunks():
    cells={(x,y):dict(x=x,y=y,entrance_ids=[],overlapping_buildings=[],edge_ids=[])
           for y in range(extent[1]//size) for x in range(extent[0]//size)}
    for h in buildings:
        xy=h["entry_xyz"]
        cells[(int(xy[0]//size),int(xy[1]//size))]["entrance_ids"].append(h["id"])
        for x,y in tiles(h["footprint_xy"]):
            polygon=boxclip(h["footprint_xy"],x*size,(x+1)*size,0)
            polygon=boxclip(polygon,y*size,(y+1)*size,1)
            if polygon_area(polygon)>1e-7:
                cells[x,y]["overlapping_buildings"].append(h["id"])
    for eid,seg in edge.items():
        points=seg["polyline_xyz"]
        for x,y in tiles(points):
            if any(segment_in_rect(a,b,x,y) for a,b in zip(points,points[1:])):
                cells[x,y]["edge_ids"].append(eid)
    assert sum(len(c["entrance_ids"]) for c in cells.values())==1111
    assert {e for c in cells.values() for e in c["edge_ids"]}==set(edge)
    return list(cells.values())


def drainage():
    drains=[]
    modes=collections.Counter()
    for street in streets:
        design=street["design"]
        rule=design.get("drainage")
        category="none"
        if rule:
            category={"central":"court","paired":"paired","parallel":"steps","uphill":"cut"}[rule.split()[0]]
        modes[category]+=1
        for e in street["segments"]:
            p,q=e["polyline_xyz"][0],e["polyline_xyz"][-1]
            delta=q[2]-p[2]
            start,end=(e["a"],e["b"]) if delta<0 else (e["b"],e["a"])
            drains.append(dict(id=e["id"],street_id=street["id"],rule=category,source_rule=rule,
                crossfall_pct=design.get("crossfall_pct"),elevation_difference_m=round(abs(delta),5),
                higher_node=start if abs(delta)>.0001 else None,lower_node=end if abs(delta)>.0001 else None))
    return drains,dict(modes)


def traffic():
    intervals=[(w["resident_id"],i) for w in read("07_ROUTES/weekly_schedules.json")["residents"] for i in w["intervals"] if i["mode"]=="walk"]
    routes={r["id"]:r for r in read("07_ROUTES/routes.json")["routes"]}
    route_lengths={}
    for r in routes.values():
        lengths=[math.dist(a,b) for a,b in zip(r["polyline_xyz"],r["polyline_xyz"][1:])]
        acc=[0]
        for length in lengths:acc.append(acc[-1]+length)
        route_lengths[r["id"]]=acc
    # Every quarter holds resident-seconds per edge, accumulated over the whole week.
    totals=[collections.defaultdict(float) for _ in range(4)]
    events=collections.Counter()
    for _,i in intervals:
        start,end=i["start_s"],i["end_s"]
        events[start]+=1
        events[end]-=1
        r=routes[i["route_id"]]
        acc=route_lengths[i["route_id"]]
        assert acc[-1]>0
        for n,eid in enumerate(r["edge_ids"]):
            a=start+(end-start)*acc[n]/acc[-1]
            b=start+(end-start)*acc[n+1]/acc[-1]
            while a<b:
                quarter=int(a//QUARTER)
                stop=min(b,(quarter+1)*QUARTER)
                totals[quarter%4][eid]+=stop-a
                a=stop
    assert abs(sum(sum(q.values()) for q in totals)-sum(i["end_s"]-i["start_s"] for _,i in intervals))<.01
    curve=[]
    n=0
    marks=sorted(set(events)|{DAY*i for i in range(8)})
    for a,b in zip(marks,marks[1:]):
        n+=events[a]
        if b>a:curve.append((a,b,n))
    peak=max(n for _,_,n in curve)
    periods=[]
    for a,b,n in curve:
        if n==peak:
            if periods and periods[-1][1]==a:periods[-1][1]=b
            else:periods.append([a,b])
    daily=[max(n for a,b,n in curve if day*DAY<=a<(day+1)*DAY) for day in range(7)]
    assert peak==read("07_ROUTES/validation.json")["outdoor_resident_peak"]
    times=[d*DAY+s*QUARTER for d in range(7) for s in range(4)]
    def sample(time):
        xyzs=[]
        for who,i in intervals:
            if i["start_s"]<=time<i["end_s"]:
                r=routes[i["route_id"]]
                acc=route_lengths[r["id"]]
                distance=acc[-1]*(time-i["start_s"])/(i["end_s"]-i["start_s"])
                k=min(len(acc)-2,bisect.bisect_right(acc,distance)-1)
                ratio=(distance-acc[k])/(acc[k+1]-acc[k])
                a,b=r["polyline_xyz"][k:k+2]
                p=[round(x+ratio*(y-x),4) for x,y in zip(a,b)]
                xyzs.append(dict(id=who,route_id=r["id"],edge_id=r["edge_ids"][k],xyz=p))
        return dict(second=time,count=len(xyzs),people=xyzs)
    snapshots=[sample(t) for t in times]
    peak_points=sample(periods[0][0])
    assert peak_points["count"]==peak
    route_shapes=dict((eid,[r["polyline_xyz"][i],r["polyline_xyz"][i+1]]) for r in routes.values()
                      for i,eid in enumerate(r["edge_ids"]) if eid not in edge)
    return dict(week_seconds=WEEK,walk_intervals=len(intervals),peak=peak,peak_intervals=periods,
                daily_peaks=daily,snapshots=snapshots,first_peak_positions=peak_points,
                windows=[{"from_hour":6*k,"to_hour":6*k+6,"resident_seconds_by_edge":{key:round(x,3) for key,x in sorted(values.items())}}
                         for k,values in enumerate(totals)]),route_shapes,curve


def svg_start(title,w=1120,h=880):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Arial, sans-serif">',
            f'<title>{html.escape(title)}</title>',f'<rect width="100%" height="100%" fill="{PAPER}"/>',text(36,44,title,25)]


def text(x,y,t,size=13,color=INK):
    return f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{color}">{html.escape(str(t))}</text>'


def poly(points,projection,color,width,info=""):
    coords=" ".join("%.2f,%.2f"%projection(p) for p in points)
    return f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="{width:.2f}" stroke-linecap="round"><title>{html.escape(info)}</title></polyline>'


def circle(pos,r,fill,title=""):
    return '<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s"><title>%s</title></circle>'%(*pos,r,fill,html.escape(title))


def note(x,y,n,color,t):
    return circle((x,y-4),4,color)+text(x+12,y,t,n,MUTED)


def write_svg(name,parts):
    (HERE/name).write_text("\n".join(parts+["</svg>"]),"utf8")


def roads(proj):
    return [poly(e["polyline_xyz"],proj,"#ccd0c5",1.4) for e in edge.values()]


def project(x,y,w,h,full=False):
    p=[p for e in edge.values() for p in e["polyline_xyz"]]
    xmin,xmax,ymin,ymax=(0,extent[0],0,extent[1]) if full else (min(t[0] for t in p)-45,max(t[0] for t in p)+45,min(t[1] for t in p)-45,max(t[1] for t in p)+45)
    scale=min(w/(xmax-xmin),h/(ymax-ymin))
    return lambda p: (x+(p[0]-xmin)*scale,y+(ymax-p[1])*scale)


def chunk_map(cells):
    p=project(58,100,698,698,True)
    svg=svg_start("Чанки Меридиана")
    svg+=[text(36,72,"Юго-запад — начало координат. Сторона ячейки 128 м. Номера осей начинаются с нуля.",14,MUTED)]
    for c in cells:
        x,y=c["x"],c["y"]
        left,top=p((x*size,(y+1)*size))
        right,bottom=p(((x+1)*size,y*size))
        n=len(c["entrance_ids"])
        tint="#eae8da" if not n else "#d0dbc8" if n<=8 else "#9dbbaa" if n<=20 else "#64978a"
        svg.append(f'<rect x="{left:.2f}" y="{top:.2f}" width="{right-left:.2f}" height="{bottom-top:.2f}" stroke="#abb7a9" stroke-width=".65" fill="{tint}"><title>({x}, {y}) · входов {n}, пересекающих домов {len(c["overlapping_buildings"])}, рёбер {len(c["edge_ids"])}</title></rect>')
        if x==0:svg.append(text(left-23,(bottom+top)/2+3,y,10))
        if y==0:svg.append(text((left+right)/2-4,bottom+17,x,10))
    svg+=roads(p)
    for b in buildings:
        svg.append(circle(p(b["entry_xyz"]),.65,"#273e39"))
    svg += [text(792,154,"Индекс потоковой загрузки",18),text(792,193,"256 ячеек · 16 × 16"),
            text(792,225,"1 111 первичных входов"),text(792,252,"1 220 участков дорог"),
            text(792,300,"Входы внутри ячейки",16)]
    for n,(col,lab) in enumerate([("#eae8da","0"),("#d0dbc8","1–8"),("#9dbbaa","9–20"),("#64978a","21 и более")]):
        svg.append(note(800,334+n*24,13,col,lab))
    svg+= [text(792,474,"Контур дома может пересечь",13),text(792,495,"несколько чанков. Вход один.",13),
           text(792,535,"Числа под курсором учитывают",13),text(792,555,"обе привязки отдельно.",13)]
    write_svg("01_chunks.svg",svg)


def water_maps(drains,pumps):
    p=project(42,105,735,683)
    colors={"paired":"#226466","court":"#588ba2","steps":"#a26735","cut":"#7b5a83","none":"#a9aca5"}
    svg=svg_start("Поверхностный сток")
    svg.append(text(36,74,"Координаты осей и описания лотков взяты из карточек улиц. Стрелка указывает вниз по разности отметок.",14,MUTED))
    for index,r in enumerate(drains):
        e=edge[r["id"]]
        points=e["polyline_xyz"]
        color=colors[r["rule"]]
        svg.append(poly(points,p,color,1.8,roadnames[r["street_id"]]+" · "+e["id"]+" · Δz "+str(r["elevation_difference_m"])+" м"))
        if index%13==0 and r["higher_node"] and r["rule"]!="none":
            a,b=[p(v) for v in (points if r["higher_node"]==e["a"] else list(reversed(points)))]
            x,y=(a[0]+b[0])/2,(a[1]+b[1])/2
            ang=math.atan2(b[1]-a[1],b[0]-a[0])
            verts=[(x+math.cos(ang+t)*k,y+math.sin(ang+t)*k) for k,t in [(3,0),(3,2.63),(3,-2.63)]]
            svg.append('<polygon points="'+" ".join("%.2f,%.2f"%v for v in verts)+f'" fill="{color}"/>')
    svg.append(text(775,145,"Устройство улицы",19))
    for i,(k,lab) in enumerate([("paired","Парные боковые лотки"),("court","Открытый дворовый канал"),("steps","Лоток вдоль лестницы"),("cut","Нагорная канава"),("none","Тип водостока не указан")]):
        svg.append(note(783,185+27*i,13,colors[k],lab))
    svg += [text(775,355,"У девяти улиц с боковыми лотками",13),text(775,375,"задан поперечный уклон 1,5%.",13),
            text(775,421,"Отметки дна, диаметры коллекторов",13),text(775,441,"и подземные соединения утрачены.",13),
            text(775,484,"Ровный участок сохраняет статус",13),text(775,504,"«направление не определено».",13)]
    write_svg("02_runoff.svg",svg)
    svg=svg_start("Инженерные объекты")
    svg.append(text(36,74,"Местоположение входов известно. Назначения четырёх насосных служб взяты из восстановленного реестра.",14,MUTED))
    svg+=roads(p)
    byid={b["id"]:b for b in buildings}
    for item in pumps:
        bid=item["building_id"]; pos=p(byid[bid]["entry_xyz"])
        svg += [circle(pos,6,"#a25131",bid),text(pos[0]+8,pos[1]-5,bid,12)]
    ruin=p(byid["B00002"]["entry_xyz"]);svg +=[circle(ruin,6,"#317d82","B00002"),text(ruin[0]+8,ruin[1]-4,"B00002",12)]
    svg += [text(775,147,"Насосные службы",19)]
    for i,s in enumerate(pumps):svg.append(text(775,182+i*26,s["building_id"]+"  ·  "+s["room_id"],12))
    svg += [text(775,330,"B00002 · бывшая мастерская",17),text(775,358,"6 замкнутых контуров отключены.",13),
            text(775,380,"Они остаются внутри корпуса.",13),text(775,423,"Связь с городской магистралью",13),
            text(775,443,"требует исходного паспорта сети.",13),text(775,463,"У линий улиц здесь только",13),
            text(775,483,"ориентирующая функция.",13)]
    write_svg("03_engineering.svg",svg)


def time_stamp(t):
    return "%s %02d:%02d:%02d"%(DAYS[t//DAY],(t%DAY)//3600,(t%3600)//60,t%60)


def traffic_maps(week,extra,curve):
    svg=svg_start("Движение жителей по времени суток",1120,980)
    svg.append(text(36,74,"Цвет показывает проведённое на участке время за семь дней. Под заголовком — точный срез в начале интервала с понедельника по воскресенье.",13,MUTED))
    lengths={**{k:v["polyline_xyz"] for k,v in edge.items()},**extra}
    for i,window in enumerate(week["windows"]):
        x=35+(i%2)*550
        y=100+(i//2)*407
        p=project(x+20,y+55,470,320)
        svg+= [text(x,y+18,"%02d:00 – %02d:00"%(window["from_hour"],window["to_hour"]),19),
               text(x,y+39,"На улице в %02d:00    "%(i*6)+" / ".join(str(week["snapshots"][d*4+i]["count"]) for d in range(7)),12)]
        svg+=roads(p)
        for eid,value in sorted(window["resident_seconds_by_edge"].items(),key=lambda item:item[1]):
            if value<=0:continue
            col="#a9c4ae" if value<600 else "#69a299" if value<3600 else "#2a6e78" if value<14400 else "#a5572d"
            width=1.2 if value<600 else 1.7 if value<3600 else 2.3 if value<14400 else 3.1
            svg.append(poly(lengths[eid],p,col,width,eid+" · "+str(round(value/60,1))+" чел·мин"))
    svg += [text(36,937,"На участке за неделю, чел·мин",13)]
    for i,(col,s) in enumerate([("#a9c4ae","до 10"),("#69a299","10–60"),("#2a6e78","60–240"),("#a5572d","240 и более")]):
        svg.append(note(286+i*153,937,13,col,s))
    write_svg("04_activity.svg",svg)
    svg=svg_start("Сколько жителей одновременно на улице",1120,805)
    svg.append(text(36,73,"Почасовые максимумы по всем границам интервалов. Внизу — положения участников первого самого плотного интервала недели.",13,MUTED))
    x,y,w,h=68,118,985,167
    hourly=[]
    for hour in range(168):
        hourly.append(max(n for a,b,n in curve if a<(hour+1)*3600 and b>hour*3600))
    for k in (0,20,40,60):
        yy=y+h-h*k/max(hourly)
        svg+= [poly([(x,yy),(x+w,yy)],lambda z:z,"#d6d7ca",1),text(x-27,yy+5,k,11)]
    svg.append(poly([(x+w*(i+.5)/168,y+h-h*n/max(hourly)) for i,n in enumerate(hourly)],lambda z:z,"#286d72",2.1))
    for i,d in enumerate(DAYS):svg.append(text(x+w*(24*i+11)/168,y+h+23,d+" · "+str(week["daily_peaks"][i]),12))
    p=project(48,350,640,420);svg+=roads(p)
    for item in week["first_peak_positions"]["people"]:
        svg.append(circle(p(item["xyz"]),3,"#a84e29",item["id"]+" · "+item["edge_id"]))
    svg+=[text(715,418,"Пик · "+str(week["peak"])+" жителей",23),text(715,453,time_stamp(week["peak_intervals"][0][0]),16),
          text(715,483,"Число в подписи дня — дневной максимум.",13),text(715,522,"Положение внутри участка рассчитано",13),
          text(715,543,"по длине исходной 3D-полилинии.",13),text(715,582,"Группы могут идти вместе и совпадать",13),
          text(715,603,"на рисунке. Каждый человек учтён.",13)]
    write_svg("05_week.svg",svg)


if __name__=="__main__":
    cells=chunks()
    drains,modes=drainage()
    pumps=[s for s in read("06_RESIDENTS/services.json")["services"] if s["function"]=="pump_station"]
    week,extra,curve=traffic()
    save("chunks.json",dict(extent_m=extent,chunk_size_m=size,cells=cells))
    save("drainage.json",dict(street_design_counts=modes,edges=drains,reconstructed_services=pumps,
         underground_main_connections=None,local_disconnected_circuits="03_BUILDINGS/states_v2/B00002.json"))
    save("activity.json",week)
    chunk_map(cells)
    water_maps(drains,pumps)
    traffic_maps(week,extra,curve)
    print("chunks",len(cells),"drain edges",len(drains),"schedules",week["walk_intervals"],"peak",week["peak"],week["peak_intervals"])
