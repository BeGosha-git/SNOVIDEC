"""Render an offline atlas from city.json, the surviving roads and the rebuilt census."""

import html
import json
from collections import Counter
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
MAPS=HERE/"maps"
STATE_COLORS={"maintained":"#4e826d","pipe_engulfed":"#548b95","ruin_pipe_hybrid":"#a57755","structural_ruin":"#9a9383"}
LABELS={"maintained":"Обитаемый","pipe_engulfed":"Трубы","ruin_pipe_hybrid":"Руины и трубы","structural_ruin":"Руины"}


def read(path):return json.loads(path.read_bytes())


def pts(points):return " ".join(f"{p[0]:.2f},{-p[1]:.2f}" for p in points)


def height_color(z):
    stops=[(46,115,124),(127,139,107),(181,127,80),(132,74,56)]
    t=max(0,min(2.999,z/194*3));i=int(t)
    return "#"+"".join(f"{round(a+(b-a)*(t-i)):02x}" for a,b in zip(stops[i],stops[i+1]))


def draw(mode,title,buildings,roads,residents):
    start='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="40 -1730 1740 1820" role="img">'
    out=[start,f'<title>{html.escape(title)}</title><rect x="40" y="-1730" width="1740" height="1820" fill="#eee8d9"/>',
         '<g font-family="sans-serif" fill="#233e36"><text x="90" y="-1650" font-size="40">'+title+'</text>',
         '<text x="90" y="-1605" font-size="21">Меридиан · метры · север ↑ · городская схема v2</text></g>']
    for s in roads:
        out.append(f'<g fill="none" stroke-linejoin="round" stroke-linecap="round"><title>{html.escape(s["name_ru"])}</title>')
        for e in s["segments"]:
            z=sum(q[2] for q in e["polyline_xyz"])/len(e["polyline_xyz"])
            col=height_color(z) if mode=="relief" else "#887e69"
            out.append(f'<polyline points="{pts(e["polyline_xyz"])}" stroke="{col}" stroke-width="{e["width_m"]}"/>')
        out.append('</g>')
    for b in buildings:
        k=b["id"];s=b["state"]
        col=STATE_COLORS[s] if mode=="states" else height_color(b["base_z_m"]) if mode=="relief" else ("#44786b" if residents[k] else "#d5cbb7")
        stroke="#2f3d32" if b["geometry_source"]=="source_card" else "#a59882"
        out.append(f'<a href="../../03_BUILDINGS/cards/{k}.md" target="_top"><polygon fill="{col}" stroke="{stroke}" stroke-width=".6" points="{pts(b["footprint_xy"])}"><title>{k} · {html.escape(b["address"])} · {LABELS[s]}, {residents[k]} жителей, Z {b["base_z_m"]:.1f} м</title></polygon></a>')
        if mode=="states" and b["anomaly_id"]:
            x=sum(p[0] for p in b["footprint_xy"])/4;y=-sum(p[1] for p in b["footprint_xy"])/4
            out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.7" fill="#70394f" pointer-events="none"/>')
    legend={"states":"Зелёный — жильё · серый — руина · синий — трубы · охра — смешанный · точка — аномалия",
            "relief":"Сине-зелёный — низкие отметки · охристый — средние · коричневый — верхние · высоты только на корпусах и дорогах",
            "homes":"Зелёный — дом с постоянными жителями · число жителей указано при наведении"}[mode]
    out+=['<g font-family="sans-serif" fill="#263a33"><path d="M100,5h100m-100,-5v10m100,-10v10" fill="none" stroke="#263a33" stroke-width="3"/>',
          '<text x="222" y="10" font-size="20">100 м</text><text x="90" y="55" font-size="19">'+legend+'</text></g></svg>']
    return "".join(out)


def run():
    MAPS.mkdir(exist_ok=True)
    city=read(HERE/"city.json")
    residents=Counter(r["home"]["building_id"] for r in read(ROOT/"06_RESIDENTS/residents.json")["residents"])
    modes={"states":"Состояния домов","relief":"От пирса к вершине","homes":"Жилые кварталы"}
    for mode,title in modes.items():(MAPS/(mode+".svg")).write_text(draw(mode,title,city["buildings"],city["streets"],residents),encoding="utf8")
    opts="".join(f'<option value="{b["id"]}">{b["id"]} · {html.escape(b["address"])}</option>' for b in city["buildings"])
    buttons="".join(f'<button type="button" aria-pressed="{str(i==0).lower()}" data-mode="{m}">{t}</button>' for i,(m,t) in enumerate(modes.items()))
    doc='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Городской атлас · Меридиан</title>
<style>*{box-sizing:border-box}body{margin:0;background:#15342e;color:#f7f3e7;font:16px/1.55 "Segoe UI",sans-serif}main{max-width:1440px;margin:auto;padding:22px 4%}h1,h2{font-family:Georgia,serif;font-weight:400;line-height:1.05}h1{font-size:clamp(34px,5vw,60px);margin:6px 0 20px}h2{font-size:26px;margin:10px 0}a{color:#f1c397}button,select{font:inherit;padding:7px;border-radius:4px}button{background:#274b41;color:#f7f3e7;border:1px solid #89a599;cursor:pointer}button[aria-pressed=true]{background:#ebc599;color:#20362b}.row{display:grid;grid-template-columns:minmax(0,2.3fr) minmax(250px,1fr);gap:24px}nav{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:10px}object{width:100%;height:min(75vh,840px);background:#eee8d9;border-radius:4px}aside img{width:min(100%,300px);border-radius:3px}select{max-width:100%;margin:8px 0}p{margin:8px 0 14px}.sub{color:#c5d4bf}@media(max-width:800px){.row{grid-template-columns:1fr}object{height:65vh}}</style>
<main><span class="sub">Сновидец / Пространственный атлас</span><h1>Меридиан на склоне</h1><div class="row"><section><nav>BUTTONS</nav><object id="plan" data="maps/states.svg" type="image/svg+xml" aria-label="Метрический план города"><a href="maps/states.svg">Открыть план</a></object><p><a id="full" href="maps/states.svg">Открыть карту в полном размере</a></p></section>
<aside><h2>Найти здание</h2><label for="home">Идентификатор или адрес</label><br><select id="home">OPTIONS</select><p><a id="card" href="../03_BUILDINGS/cards/B00001.md">Паспорт</a> · <a id="floors" href="../03_BUILDINGS/plans/B00001.svg">План этажей</a></p>
<h2>Что сохранилось</h2><p>У всех 1111 адресов известны точка входа и улица. У 81 дома сохранились контур и подробные карточки. Для остальных 1030 корпусов построены новые планы с соблюдением исходных количеств этажей и помещений.</p>
<a href="../14_ART/stone-slope-01.png"><img alt="Выбранный эскиз 01: город от каменного берега до дворца на вершине" src="../14_ART/stone-slope-01.png"></a><p><a href="../14_ART/city-options-original.png">Три варианта из переписки</a></p>
<p class="sub">Координатная привязка домов к изображению ожидает поштучной сверки. <a href="README.md">Источники и координаты</a>.</p></aside></div></main>
<script>document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button').forEach(q=>q.setAttribute('aria-pressed',String(q===b)));let p='maps/'+b.dataset.mode+'.svg';document.querySelector('#plan').data=p;document.querySelector('#full').href=p});document.querySelector('#home').onchange=e=>{let id=e.target.value;document.querySelector('#card').href='../03_BUILDINGS/cards/'+id+'.md';document.querySelector('#floors').href='../03_BUILDINGS/plans/'+id+'.svg'}</script></html>'''
    (HERE/"index.html").write_text(doc.replace("BUTTONS",buttons).replace("OPTIONS",opts),encoding="utf8")


if __name__=="__main__":run()
