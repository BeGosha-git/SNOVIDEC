import json, math, csv, shutil, zipfile
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image, ImageDraw
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection,LineCollection
from matplotlib.patches import Polygon as MP,Rectangle
from matplotlib.colors import LightSource,LinearSegmentedColormap,Normalize,ListedColormap
from matplotlib import patheffects
from shapely.geometry import shape,box,Point,LineString
from shapely.affinity import translate
from shapely.ops import unary_union
from collections import defaultdict
O=Path('/mnt/data/meridian_atlas');M=O/'maps';D=O/'data'; N=1024;R=np.random.default_rng(571)
raw=json.loads((D/'city_local.geojson').read_text());F=defaultdict(list)
for f in raw['features']:
 p=f['properties'];p['geometry']=shape(f['geometry']);F[p['category']].append(p)
H=np.load(D/'height_m.npy');sem=np.array(Image.open(D/'semantic_ids.png'));zmin,zmax=float(H.min()),float(H.max());xx,yy=np.meshgrid(np.arange(1025),np.arange(1025));pts=F['landmark'];roads=F['road'];buildings=F['building'];bridges=F['bridge'];core=F['canonical_extent'][0]['geometry']
plt.rcParams.update({'font.family':'DejaVu Sans','axes.unicode_minus':False,'font.size':10,'savefig.facecolor':'#f6f1e6'});cmap=LinearSegmentedColormap.from_list('terrain',['#cec3a2','#c6c5a2','#a2b28a','#7f947c','#788880','#a3a49a','#e0ddd2']);ls=LightSource(azdeg=320,altdeg=43);hs=ls.shade(H,cmap,vert_exag=2.5,blend_mode='soft',vmin=-1,vmax=max(120,zmax));
roadpoly=unary_union([r['geometry'].buffer(r['width_m']/2,cap_style=2,join_style=1) for r in roads]);bridgepoly=unary_union([r['geometry'].buffer(r['width_m']/2,cap_style=2) for r in bridges]);roofcol={'tile':'#a86b50','copper':'#5d8379','slate':'#747b7c','patchwork':'#b69c75'}
def polygons(g):return [g] if g.geom_type=='Polygon' else [q for q in getattr(g,'geoms',[]) if q.geom_type=='Polygon']
def pg(ax,geoms,color,edge='none',lw=0,alpha=1,z=3):
 arr=[]
 for g in geoms:
  for p in polygons(g):arr.append(MP(np.asarray(p.exterior.coords),closed=True))
 if arr:ax.add_collection(PatchCollection(arr,facecolor=color,edgecolor=edge,linewidth=lw,alpha=alpha,zorder=z))
def ln(ax,objs,color,width=.7,alpha=1,z=6,style='solid'):
 arr=[]
 for o in objs:
  g=o['geometry'] if isinstance(o,dict) else o
  if g.geom_type=='LineString':arr.append(np.asarray(g.coords))
 if arr:ax.add_collection(LineCollection(arr,colors=color,linewidths=width,alpha=alpha,zorder=z,linestyles=style))
def label(ax,x,y,t,fs=8,color='#253b35',align='left',weight='normal',z=15):
 tt=ax.text(x,y,t,ha=align,va='center',fontsize=fs,color=color,weight=weight,zorder=z);tt.set_path_effects([patheffects.withStroke(linewidth=2.7,foreground='#f7f2e7',alpha=.92)]);return tt
# Generate a coherent hillshade atlas with no perspective distortion, shadow is decoration only.
valid=np.isin(sem,[1,3]); coords=R.integers(4,1020,size=(17000,2)); trees=[]
for x,y in coords:
 if not valid[y,x]:continue
 if np.any(~valid[max(0,y-2):y+3,max(0,x-2):x+3]):continue
 if sem[y,x]==3 and R.random()<.84:continue
 trees.append((x,y,R.uniform(1.0,4.1)))
tr=np.asarray(trees); ridges=[]
for b in buildings:
 p=b['geometry'];m=p.minimum_rotated_rectangle;cc=list(m.exterior.coords);v=max([(cc[i+1][0]-cc[i][0],cc[i+1][1]-cc[i][1]) for i in range(4)],key=lambda q:q[0]**2+q[1]**2);c=p.centroid;g=LineString([(c.x-v[0]*.37,c.y-v[1]*.37),(c.x+v[0]*.37,c.y+v[1]*.37)]).intersection(p)
 if g.geom_type=='LineString':ridges.append(g)
def base(ax,mode='art',bounds=(0,0,1024,1024)):
 ax.imshow(hs,extent=(0,N,N,0),interpolation='bilinear',zorder=0)
 # semantic raster avoids hole-filling issues in compound polygons
 land=sem!=2; ua=np.zeros((N,N,4),float);ua[land]=[.84,.79,.68,.16];ua[sem==3]=[.72,.65,.52,.35];ax.imshow(ua,extent=(0,N,N,0),interpolation='nearest',zorder=1)
 pg(ax,[f['geometry'] for f in F['sea']],'#285b70',z=2);pg(ax,[f['geometry'] for f in F['canal']],'#3e7982','#234c56',.45,z=3)
 if mode=='art':
  # tree crowns and shadows only in non-building/non-road ground
  if len(tr):
   ax.scatter(tr[:,0]+1.2,tr[:,1]+1.1,s=tr[:,2]**1.6*.72,c='#384f40',alpha=.34,linewidths=0,zorder=2)
   ax.scatter(tr[:,0],tr[:,1],s=tr[:,2]**1.6*.68,c=R.choice(['#536d4e','#5d7954','#71845d','#799069'],size=len(tr)),alpha=.82,linewidths=0,zorder=2)
  # draw road network as centerlines with physically scaled linewidth (approx display units); polygon masks render actual widths
  rm=np.zeros((N,N,4),float);rm[sem==4]=[.88,.82,.69,1];rm[sem==7]=[.82,.75,.62,1];rm[sem==8]=[.42,.38,.31,1];rm[sem==6]=[.82,.72,.54,1];ax.imshow(rm,extent=(0,N,N,0),interpolation='nearest',zorder=4)
  pg(ax,[translate(b['geometry'],xoff=1.8,yoff=2.4) for b in buildings],'#4b4337',alpha=.38,z=5)
  for k,c in roofcol.items():pg(ax,[b['geometry'] for b in buildings if b['roof']==k],c,'#4e4437',.28,z=7)
  ln(ax,ridges,'#e7ccb2',.35,.68,8);pg(ax,[p['geometry'] for p in F['pier']],'#ad9070','#584a39',.4,z=8)
  # water hatching restrained, parallel with local shoreline
  for y in [913,944,976,1008]:
   for x in range(22,1024,47):ax.plot([x,x+R.uniform(8,22)],[y+R.uniform(-3,3),y+R.uniform(-3,3)],color='#88b2b7',alpha=.17,lw=.55,zorder=3)
 else:
  rm=np.zeros((N,N,4),float); colors={4:[.94,.91,.83,1],5:[.37,.35,.31,1],6:[.72,.56,.35,1],7:[.88,.78,.57,1],8:[.32,.28,.23,1]}
  for k,c in colors.items():rm[sem==k]=c
  ax.imshow(rm,extent=(0,N,N,0),interpolation='nearest',zorder=4)
 ax.set(xlim=(bounds[0],bounds[2]),ylim=(bounds[3],bounds[1]),aspect='equal');ax.axis('off')
def figure(title,sub,notes=None):
 f=plt.figure(figsize=(15.5,13.1),dpi=170,facecolor='#f6f1e6'); ax=f.add_axes([.045,.055,.735,.87]); f.text(.045,.965,'МЕРИДИАН   /   АТЛАС ИГРОВОГО МИРА',fontsize=11,color='#63766a',weight='bold');f.text(.045,.932,title,fontsize=22,color='#223b39',weight='bold');f.text(.045,.909,sub,fontsize=10.5,color='#5c6258');
 side=f.add_axes([.802,.07,.183,.82]);side.axis('off')
 return f,ax,side
def sidebar(side,groups):
 y=.99
 for heading,rows in groups:
  side.text(0,y,heading.upper(),weight='bold',color='#29453f',fontsize=10,va='top',transform=side.transAxes);y-=.052
  for row in rows:
   if isinstance(row,tuple):
    c,t=row;side.add_patch(Rectangle((0,y-.019),.055,.02,facecolor=c,edgecolor='#676459',lw=.35,transform=side.transAxes));side.text(.078,y,t,fontsize=9,color='#3e4740',va='top',wrap=True,transform=side.transAxes);y-=.047
   else:
    side.text(0,y,row,fontsize=9,color='#3e4740',va='top',wrap=True,transform=side.transAxes);y-=.046*(row.count('\n')+1)
  y-=.025
 side.text(0,.006,'СЕВЕР ↑   •   локальные метры\nПроектное расширение, не финальный CAD',fontsize=7.7,color='#6c7167',transform=side.transAxes,va='bottom')
def scale(ax,bounds=(0,0,1024,1024),length=100):
 x0,y0,x1,y1=bounds;w=x1-x0;hh=y1-y0;x=x0+w*.045;y=y1-hh*.045;ax.plot([x,x+length],[y,y],c='#f7f2e7',lw=5,zorder=19);ax.plot([x,x+length],[y,y],c='#293c38',lw=2,zorder=20);ax.plot([x,x],[y-3,y+3],c='#293c38',lw=1.5,zorder=20);ax.plot([x+length,x+length],[y-3,y+3],c='#293c38',lw=1.5,zorder=20);label(ax,x+length/2,y-hh*.015,f'{length} м',8,align='center',z=21)
 label(ax,x1-w*.045,y0+hh*.043,'↑ N',10,align='center',weight='bold',z=21)
def save(f,name):f.savefig(M/name,dpi=170);plt.close(f)
# true orthographic image without labels or grid for tiling. 4096px, 4 pixels / meter.
f=plt.figure(figsize=(16,16),dpi=256);ax=f.add_axes([0,0,1,1]);base(ax,'art');f.savefig(M/'00_master_orthographic.png',dpi=256);plt.close(f)
# overall illustrated map
f,ax,s=figure('01 / Генеральный план','Ортографический вид строго сверху • 1 024 × 1 024 м • север вверху');base(ax);scale(ax)
# district labels placed away from points
for x,y,t in [(109,153,'СЕВЕРНЫЕ СКЛОНЫ'),(671,99,'ГОРНЫЙ ДВОРЕЦ'),(364,46,'РЕЗЕРВУАР'),(165,365,'НАСОСНЫЙ КВАРТАЛ'),(585,315,'ВЕРХНИЙ ГОРОД'),(252,580,'ЗАПАДНЫЕ ДВОРЫ'),(748,495,'ТКАЦКИЕ УЛИЦЫ'),(525,590,'НИЖНЕЕ\nКОЛЬЦО'),(714,757,'ПОРТОВЫЙ КВАРТАЛ'),(516,941,'МОРЕ')]:label(ax,x,y,t,8,align='center',weight='bold')
for p in polygons(core):ax.plot(*p.exterior.xy,c='#e8bd63',lw=2,zorder=11)
sidebar(s,[('Масштаб',['Площадь: 1,049 км²','1 567 контуров зданий','651 сегмент улиц и переулков','9 мостов: 4 канон + 5 проект','64 чанка по 128 × 128 м']),('Материалы',[('#a86b50','Черепица'),('#5d8379','Медь с патиной'),('#747b7c','Сланец'),('#e1d1b0','Мощёные улицы'),('#3e7982','Канал'),('#285b70','Морская акватория')]),('Иерархия',['Горы / дворцовые террасы','Верхний город / ремесло','Нижнее кольцо / сюжет','Набережная / склады и верфи']),('Источник',['Жёлтая граница — оцифровка\nНижнего кольца из атласа.'])]);save(f,'01_city_plan.png')
# terrain hillshade contours
f,ax,s=figure('02 / Рельеф и отметки высот','Высота в метрах от настила прачечной • сетка вершин 1025 × 1025'); im=ax.imshow(ls.shade(H,LinearSegmentedColormap.from_list('h',['#e0d4b3','#9eb38c','#72918b','#b1a792','#eee9df']),vert_exag=2.5,blend_mode='soft',vmin=-1,vmax=zmax),extent=(0,N,N,0)); cs=ax.contour(xx[::4,::4],yy[::4,::4],H[::4,::4],levels=np.arange(0,zmax+1,10),colors='#415b50',linewidths=.6,alpha=.72);ax.clabel(cs,inline=True,fontsize=7,fmt='%d');pg(ax,[p['geometry'] for p in F['sea']],'#285b70',z=3);pg(ax,[p['geometry'] for p in F['canal']],'#4d8990',z=3);ln(ax,roads,'#f3eee1',.5,.8,4)
for p in pts:
 if p['id'] in ['EXT01','EXT02','EXT03','SEA02','SEA04','LR15']:ax.scatter(p['x'],p['y'],s=16,c='#a7583a',zorder=9);label(ax,p['x']+5,p['y']-8,f"{p['name']} / {p['terrain_z_m']:+.1f} м",7)
ax.set(xlim=(0,N),ylim=(N,0),aspect='equal');ax.axis('off');scale(ax);sidebar(s,[('Данные',[f'Диапазон: {zmin:.1f}…{zmax:.1f} м','Горизонтали: каждые 10 м','В Lower Ring: опорные уровни\n0, +2, +4, +6 и +9 м.']),('Для UE',['height_m.npy: float32','height_u16.png: 16 bit','1 м между вершинами','Преобразование: x → X,\ny → −Y, z → Z; ×100 см.']),('Ограничения',['Дворец и горы — проект.','Высоты между опорными\nточками интерполированы.','Подпорные стены, лестницы,\nуклоны требуют blockout.'])]);save(f,'02_relief.png')
# drainage network and hydraulic types
f,ax,s=figure('03 / Гидравлика и водостоки','Три сети отдельно: рабочая вода, возврат и дождевой сток • инженерная гипотеза');base(ax,'technical')
ln(ax,F['storm_lateral'],'#85b8ba',.65,.68,7); colors={'supply':'#086d9d','return':'#ae6539','overflow':'#834987','storm_collector':'#16786a'}
for k,c in colors.items():
 oo=[p for p in F['hydraulic_network'] if p['kind']==k];ln(ax,oo,'#f8f3e9',3.8,.9,8);ln(ax,oo,c,2.3,.98,9)
 for ob in oo:
  co=list(ob['geometry'].coords)
  for a,b in zip(co[:-1],co[1:]):
   vx=b[0]-a[0];vy=b[1]-a[1];x=a[0]+vx*.62;y=a[1]+vy*.62;ax.annotate('',xy=(x+vx*.045,y+vy*.045),xytext=(x-vx*.045,y-vy*.045),arrowprops=dict(arrowstyle='-|>',color=c,lw=1.15),zorder=10)
for p in pts:
 if p['id'] in ['EXT02','EXT03','EXT13','EXT14','LR08','LR10','LR11','LR12','SEA02']:
  ax.scatter(p['x'],p['y'],s=26,c='#ecf1df',edgecolors='#223d3c',linewidths=1,zorder=11);label(ax,p['x']+8,p['y']-6,p['name'],7)
scale(ax);sidebar(s,[('Сети',[('#086d9d','Подача (под давлением)'),('#ae6539','Возврат / тёплая труба'),('#834987','Аварийный перелив'),('#16786a','Магистральный сток'),('#85b8ba','Локальный сток-кандидат'),('#3e7982','Открытый канал')]),('Порядок',['Верхний резервуар → подача','Насосная → водоводы','Кухни / прачечная → возврат','Стоки → отстойник / море']),('Не расчёт',['453 участка-кандидата.','Инверты концов сохранены.','Не проверены связность,\nпропускная способность,\nуклоны внутри сегментов.'])]);save(f,'03_hydraulics.png')
# natural drainage: D8 arrows, local steepest descent, visually intelligible
f,ax,s=figure('04 / Поверхностный сток','Направления наибольшего спуска по полю высот • без гидравлической симуляции');base(ax,'technical');flow=np.array(Image.open(D/'surface_flow_d8.png'));ofs=np.array([(0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1),(-1,0),(-1,1)]);ys,xs=np.mgrid[12:N:19,12:N:19];v=flow[ys,xs];m=v<8;dy=ofs[v[m],0];dx=ofs[v[m],1];ax.quiver(xs[m],ys[m],dx,-dy,angles='uv',scale_units='inches',scale=20,width=.0019,color='#1b6e87',alpha=.74,zorder=12);scale(ax);sidebar(s,[('Чтение карты',[('#1b6e87','Стрелки: локальный спуск'),('#3e7982','Открытая вода')]),('Растр',['surface_flow_d8.png','0 E, 1 SE, 2 S, 3 SW,\n4 W, 5 NW, 6 N, 7 NE.','255 — вода или нет спуска.']),('Ограничения',['Пока не учтены бордюры,\nкровли, решётки и ливни.','Локальные впадины могут\nдавать тупиковые потоки.','Нужна отдельная модель\nводосбора и ёмкостей.'])]);save(f,'04_surface_drainage.png')
# activities, shared absolute normalization, display softened ONLY for visual readability.
ac=LinearSegmentedColormap.from_list('act',['#f4e5a8','#e9b54d','#d56736','#9e303e']);times=['06_00','12_00','18_00','00_00'];names=['06:00 / Начало смены','12:00 / Рынки и ремесло','18:00 / Возвращение домой','00:00 / Ночной дозор'];desc=['Насосная, прачечная, причалы','Рынки, мастерские, жилые дворы','Лестницы, площади, жилые улицы','Посты, водомер, дежурная смена']
for t,nm,de in zip(times,names,desc):
 f,ax,s=figure('05 / '+nm,'Относительная проектная активность NPC (0–1) • единая шкала во всех четырёх состояниях');base(ax,'technical');a=np.array(Image.open(D/f'activity_{t}.png'))/255;# normalized display halo near paths
 walk=np.isin(sem,[4,6,7]);soft=gaussian_filter(a,3.3);den=gaussian_filter(walk.astype(float),3.3);val=np.divide(soft,den,out=np.zeros_like(soft),where=den>.014);rgba=ac(np.clip(val,0,1));rgba[:,:,3]=np.clip(den*2.6,0,1)*np.clip(val*1.2,0,.85);ax.imshow(rgba,extent=(0,N,N,0),zorder=10);scale(ax);sidebar(s,[('Где оживлённо',[de]),('Общая шкала',[('#f4e5a8','0–0,25 низкая'),('#e9b54d','0,25–0,50 умеренная'),('#d56736','0,50–0,75 высокая'),('#9e303e','0,75–1,00 пиковая')]),('Данные',['activity_'+t+'.png','0–255 → интенсивность 0–1.','В растре только улицы,\nмосты и площади.','Цветовой ореол на листе\nне является новой геометрией.']),('Статус',['Суточная модель предложена.','Не измеренное число NPC.','Сюжетные состояния воды\nи цикл 96 с — отдельно.'])]);save(f,f'05_activity_{t}.png')
# combined 2x2 comparison
f=plt.figure(figsize=(13,13),dpi=180,facecolor='#f6f1e6');f.text(.05,.966,'МЕРИДИАН / СУТОЧНАЯ АКТИВНОСТЬ',fontsize=20,weight='bold',color='#223b39');f.text(.05,.94,'Относительная интенсивность, единая шкала 0–1. Сценарные предположения.',fontsize=11,color='#5c6258')
for i,(t,nm) in enumerate(zip(times,names)):
 a=f.add_axes([.052+(i%2)*.467,.085+(1-i//2)*.43,.435,.413]);base(a,'technical');v=np.array(Image.open(D/f'activity_{t}.png'))/255;den=gaussian_filter(np.isin(sem,[4,6,7]).astype(float),3.3);sv=gaussian_filter(v,3.3);vv=np.divide(sv,den,out=np.zeros_like(sv),where=den>.014);rgba=ac(vv);rgba[:,:,3]=np.clip(den*2.6,0,1)*np.clip(vv*1.2,0,.85);a.imshow(rgba,extent=(0,N,N,0),zorder=10);a.set_title(nm,color='#29453f',fontsize=12,loc='left',pad=5)
cax=f.add_axes([.22,.035,.56,.017]);f.colorbar(plt.cm.ScalarMappable(norm=Normalize(0,1),cmap=ac),cax=cax,orientation='horizontal');cax.set_xlabel('Низкая                                     Высокая относительная активность');f.savefig(M/'05_activity_comparison.png');plt.close(f)
# canonical zoom and two sea paths; exact markers listed in sidebar, map orientation same
f,ax,s=figure('06 / Нижнее кольцо и выход к морю','Оцифровка исходного атласа • 16 мест расследования • два пути к морской набережной');bounds=(376,561,567,860);base(ax,'art',bounds);scale(ax,bounds,20)
for p in polygons(core):ax.plot(*p.exterior.xy,c='#dbc286',lw=1.3,zorder=10)
for k,c in [('SEA_CART','#8c5939'),('SEA_YARD','#236b71')]:ln(ax,[o for o in roads if o['id']==k],c,2.1,1,13)
for p in pts:
 if p['id'].startswith('LR'):
  ax.scatter(p['x'],p['y'],s=80,facecolor='#a64e36',edgecolor='#f8eacb',linewidth=1,zorder=14);ax.text(p['x'],p['y'],p['id'][2:],color='white',fontsize=7,ha='center',va='center',zorder=15)
 elif p['id'].startswith('SEA'):
  ax.scatter(p['x'],p['y'],s=42,c='#266c71',edgecolor='white',linewidth=.8,zorder=14);label(ax,p['x']+3,p['y']-3,p['name'],7)
# sidebar 16 entries custom wrap
s.text(0,1,'16 МЕСТ ИССЛЕДОВАНИЯ',weight='bold',fontsize=10,color='#29453f',va='top',transform=s.transAxes);y=.95
for p in pts:
 if p['id'].startswith('LR'):
  import textwrap
  txt=p['id'][2:]+'  '+p['name'];txt='\n'.join(textwrap.wrap(txt,29));s.text(0,y,txt,fontsize=8.5,va='top',color='#3e4740',transform=s.transAxes);y-=.034*(txt.count('\n')+1)
s.text(0,y-.025,'МАРШРУТЫ К МОРЮ',weight='bold',fontsize=10,color='#29453f',transform=s.transAxes,va='top');s.text(0,y-.07,'Коричневый: тележная улица\nБирюзовый: через двор\n\nИсходный атлас: 166 / 188 м\nтуда-обратно. Здесь —\nприблизительная оцифровка.',fontsize=8.5,va='top',transform=s.transAxes);save(f,'06_lower_ring_detail.png')
# gameplay mobility layer
f,ax,s=figure('07 / Маршруты и доступность','Главные улицы, мосты, лестничные пути и узкие переулки • кандидат на навигационную сетку');base(ax,'technical');pal={'avenue':'#d19545','street':'#716f64','alley':'#a58665','stair_road':'#994f65','stair':'#994f65','cart':'#a16a36','quay':'#417c82'}
for k,c in pal.items():ln(ax,[r for r in roads if r['kind']==k],c,1.7 if k in ['avenue','stair_road','stair','quay','cart'] else .55,.95,8)
ln(ax,bridges,'#365d87',2,1,10)
for p in pts:
 if p['id'] in ['EXT01','EXT03','EXT05','EXT06','EXT07','EXT08','EXT09','LR01','LR15','SEA04']:ax.scatter(p['x'],p['y'],s=18,c='#f4e3b4',edgecolor='#293c38',linewidth=.8,zorder=12);label(ax,p['x']+6,p['y']-5,p['name'],7)
scale(ax);sidebar(s,[('Проходы',[('#d19545','Главные улицы 5–6 м'),('#716f64','Улицы 2,2–3,8 м'),('#a58665','Переулки 1,6 м'),('#994f65','Подъёмы / лестницы'),('#365d87','Мостовые переходы'),('#417c82','Набережная')]),('Правила канона',['Минимум прохода: 1,4 м.','Карман обзора: от 1,8 м.','Три прогулочных круга.','Сухой обход при паводке.']),('Важно',['Путь нарисован, но navmesh\nи физический проход ещё\nне проверены.','Лестницы и мосты требуют\nотдельной 3D-геометрии.'])]);save(f,'07_mobility.png')
# chunk indexing and previews: identical cropped pixels, no independent AI generation
master=Image.open(M/'00_master_orthographic.png').convert('RGB');print('master',master.size,flush=True)
assert master.size==(4096,4096)
chunks=[]; geom_index=[(b['id'],b['geometry']) for b in buildings]
for row in range(8):
 for col in range(8):
  id=f'{chr(65+row)}{col+1:02d}';bounds=[col*128,row*128,(col+1)*128,(row+1)*128];x0,y0,x1,y1=bounds;tile=master.crop((x0*4,y0*4,x1*4,y1*4));tile.save(O/'chunks'/f'{id}.png');ch=box(*bounds);center=H[y0:y1+1,x0:x1+1];chunks.append(dict(id=id,bounds_m=bounds,origin_m=[x0,y0],height_min_m=round(float(center.min()),2),height_max_m=round(float(center.max()),2),building_ids=[i for i,g in geom_index if g.intersects(ch)],poi_ids=[p['id'] for p in pts if x0<=p['x']<x1 and y0<=p['y']<y1],neighbors={k:f'{chr(65+r)}{c+1:02d}' for k,r,c in [('N',row-1,col),('S',row+1,col),('W',row,col-1),('E',row,col+1)] if 0<=r<8 and 0<=c<8},height_slice=[y0,y1+1,x0,x1+1],semantic_slice=[y0,y1,x0,x1],preview=f'chunks/{id}.png'))
(D/'chunks.json').write_text(json.dumps(chunks,ensure_ascii=False,indent=2),encoding='utf-8')
f,ax,s=figure('08 / Матрица чанков 8 × 8','64 согласованных фрагмента • каждый 128 × 128 м / 512 × 512 px');ax.imshow(master,extent=(0,N,N,0));ax.set(xlim=(0,N),ylim=(N,0),aspect='equal');ax.axis('off')
for i in range(9):ax.axvline(i*128,c='#f7eddb',lw=.8,zorder=11);ax.axhline(i*128,c='#f7eddb',lw=.8,zorder=11)
for ch in chunks:
 x,y=ch['origin_m'];ax.text(x+8,y+12,ch['id'],fontsize=9,color='#fff9ed',weight='bold',va='top',bbox=dict(facecolor='#243c3c',alpha=.88,edgecolor='none',pad=2),zorder=12)
sidebar(s,[('Сетка',['A–H: север → юг','01–08: запад → восток','128 м × 128 м на чанк','512 px × 512 px превью','129 × 129 вершин высот','128 × 128 ячеек масок']),('Данные чанков',['ID, границы, соседи','Список зданий и POI','Диапазон высот','Срезы общих растров']),('Стыковка',['Все изображения — обрезки\nединого master.','Граничные вершины общие.','Пересекающие границу\nобъекты сохраняют свой ID.'])]);save(f,'08_chunk_matrix.png')
# add metadata + manifest
meta={'world':'Меридиан','status':'research blockout draft, not surveyed or playable verified','size_m':[1024,1024],'origin':'NW, x east, y south, z up relative to laundry deck','unreal_transform_cm':'X=100*x, Y=-100*y, Z=100*z (local convention; verify orientation in project)','height_shape':[1025,1025],'height_min_m':zmin,'height_max_m':zmax,'height_uint16_decode':'zmin + u16/65535*(zmax-zmin)','cell_shape':[1024,1024],'master_px':[4096,4096],'chunks':[8,8],'chunk_size_m':128,'semantic_ids':{'1':'open terrain','2':'water','3':'urban ground','4':'road','5':'building','6':'bridge','7':'plaza','8':'wall'},'activity':'0–255 represents relative activity 0–1, proposal not measured; streets/bridges/plazas only','flow_d8':{'0':'E','1':'SE','2':'S','3':'SW','4':'W','5':'NW','6':'N','7':'NE','255':'water or no descending neighbor'},'source':'Атлас Меридиана - Copy (1).zip: index.html, water.html, lower-ring.webp, sea-routes.webp, campaign.html. Local approximate digitization; all proposed extension tagged proposal.','counts':{'buildings':len(buildings),'road_segments':len(roads),'bridges':len(bridges),'storm_lateral_candidates':len(F['storm_lateral']),'landmarks':len(pts)}}
(D/'world_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
print('RENDER OK',len(list(M.glob('*.png'))),len(chunks),flush=True)

