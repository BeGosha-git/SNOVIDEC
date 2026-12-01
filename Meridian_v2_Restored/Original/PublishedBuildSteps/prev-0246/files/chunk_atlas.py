import json, math, shutil, zipfile, csv
from pathlib import Path
from collections import defaultdict
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import shape, box
O=Path('/mnt/data/meridian_atlas');M=O/'maps';D=O/'data';N=1024
raw=json.loads((D/'city_local.geojson').read_text());F=defaultdict(list)
for f in raw['features']:
 p=f['properties'];p['geometry']=shape(f['geometry']);F[p['category']].append(p)
H=np.load(D/'height_m.npy');zmin,zmax=float(H.min()),float(H.max());pts=F['landmark'];roads=F['road'];buildings=F['building'];bridges=F['bridge'];master=Image.open(M/'00_master_orthographic.png').convert('RGB');assert master.size==(4096,4096)
chunks=[]; geom_index=[(b['id'],b['geometry']) for b in buildings]
for r in range(8):
 for c in range(8):
  id=f'{chr(65+r)}{c+1:02d}';bounds=[c*128,r*128,(c+1)*128,(r+1)*128];x0,y0,x1,y1=bounds;tile=master.crop((x0*4,y0*4,x1*4,y1*4));tile.save(O/'chunks'/f'{id}.png');ch=box(*bounds);center=H[y0:y1+1,x0:x1+1];chunks.append(dict(id=id,bounds_m=bounds,origin_m=[x0,y0],height_min_m=round(float(center.min()),2),height_max_m=round(float(center.max()),2),building_ids=[i for i,g in geom_index if g.intersects(ch)],poi_ids=[p['id'] for p in pts if x0<=p['x']<x1 and y0<=p['y']<y1],neighbors={k:f'{chr(65+rr)}{cc+1:02d}' for k,rr,cc in [('N',r-1,c),('S',r+1,c),('W',r,c-1),('E',r,c+1)] if 0<=rr<8 and 0<=cc<8},height_slice=[y0,y1+1,x0,x1+1],semantic_slice=[y0,y1,x0,x1],preview=f'chunks/{id}.png'))
(D/'chunks.json').write_text(json.dumps(chunks,ensure_ascii=False,indent=2),encoding='utf-8')
canvas=Image.new('RGB',(2860,2470),'#f6f1e6');draw=ImageDraw.Draw(canvas);font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';font=Path(font);bold=Path(bold)
if not font.exists():font=Path('/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf');bold=Path('/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf')
def ft(n,b=False):return ImageFont.truetype(str(bold if b else font),n)
draw.text((75,48),'МЕРИДИАН / АТЛАС ИГРОВОГО МИРА',font=ft(30,True),fill='#63766a');draw.text((75,100),'08 / Матрица чанков 8 × 8',font=ft(50,True),fill='#223b39');draw.text((75,167),'64 согласованных фрагмента • 128 × 128 м / 512 × 512 px',font=ft(27),fill='#5c6258');s=2240;x0=75;y0=218;canvas.paste(master.resize((s,s),Image.Resampling.LANCZOS),(x0,y0));d=ImageDraw.Draw(canvas)
for i in range(9):
 q=i*s//8;d.line((x0+q,y0,x0+q,y0+s),fill='#f7eddb',width=3);d.line((x0,y0+q,x0+s,y0+q),fill='#f7eddb',width=3)
for ch in chunks:
 x,y=ch['origin_m'];x=x0+round(x*s/N)+8;y=y0+round(y*s/N)+8;d.rectangle((x,y,x+86,y+39),fill='#243c3c');d.text((x+8,y+4),ch['id'],font=ft(25,True),fill='#fff9ed')
for i,(title,lines) in enumerate([('СЕТКА',['A–H: север → юг','01–08: запад → восток','128 × 128 м','512 × 512 px']),('ДАННЫЕ',['ID и соседи','Списки зданий / POI','129 × 129 вершин','128 × 128 ячеек']),('СТЫКОВКА',['Обрезки одного master','Общие граничные вершины','Общие ID объектов']),('СТАТУС',['Проектный blockout','Не проверен в Unreal'])]):
 y=270+i*405;d.text((2370,y),title,font=ft(27,True),fill='#29453f');
 for j,line in enumerate(lines):d.text((2370,y+58+j*53),line,font=ft(23),fill='#3e4740')
canvas.save(M/'08_chunk_matrix.png',optimize=True)
meta={'world':'Меридиан','status':'research blockout draft, not surveyed or playable verified','size_m':[1024,1024],'origin':'NW, x east, y south, z up relative to laundry deck','unreal_transform_cm':'X=100*x, Y=-100*y, Z=100*z (local convention; verify orientation in project)','height_shape':[1025,1025],'height_min_m':zmin,'height_max_m':zmax,'height_uint16_decode':'zmin + u16/65535*(zmax-zmin)','cell_shape':[1024,1024],'master_px':[4096,4096],'chunks':[8,8],'chunk_size_m':128,'semantic_ids':{'1':'open terrain','2':'water','3':'urban ground','4':'road','5':'building','6':'bridge','7':'plaza','8':'wall'},'activity':'0–255 represents relative activity 0–1, proposal not measured; streets/bridges/plazas only','flow_d8':{'0':'E','1':'SE','2':'S','3':'SW','4':'W','5':'NW','6':'N','7':'NE','255':'water or no descending neighbor'},'source':'Атлас Меридиана - Copy (1).zip: index.html, water.html, lower-ring.webp, sea-routes.webp, campaign.html. Local approximate digitization; all proposed extension tagged proposal.','counts':{'buildings':len(buildings),'road_segments':len(roads),'bridges':len(bridges),'storm_lateral_candidates':len(F['storm_lateral']),'landmarks':len(pts)}}
(D/'world_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
# actual test tile pixel match and height seams
for ch in chunks:
 x0,y0,x1,y1=ch['bounds_m'];t=np.array(Image.open(O/ch['preview']));a=np.array(master.crop((x0*4,y0*4,x1*4,y1*4)));assert np.array_equal(t,a)
 for k,neighbor in ch['neighbors'].items():assert neighbor in [p['id'] for p in chunks]
assert H.shape==(1025,1025)
print('64 exact tile crops verified; height grid',H.shape)

