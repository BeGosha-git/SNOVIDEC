import math, json, csv, random, zipfile, shutil
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
from scipy.interpolate import PchipInterpolator, RBFInterpolator
from shapely.geometry import Polygon, Point, LineString, box, mapping, MultiPolygon
from shapely.ops import unary_union, nearest_points
from shapely.affinity import rotate, translate
from shapely.prepared import prep
from PIL import Image, ImageDraw
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection, LineCollection
from matplotlib.patches import Polygon as MPoly
from matplotlib.colors import LightSource, LinearSegmentedColormap
from matplotlib import patheffects
rng=np.random.default_rng(913); random.seed(913)
O=Path('/mnt/data/meridian_atlas'); (O/'maps').mkdir(exist_ok=True); (O/'data').mkdir(exist_ok=True); (O/'chunks').mkdir(exist_ok=True)
N=1024; S=2/7; ox,oy=400,580
T=lambda p:(ox+(p[0]-90)*S,oy+(p[1]-88)*S)
Tline=lambda p:[T(q) for q in p]
# Top-down coordinate convention: meters east and south. Approximate digitization of canonical source.
core=Polygon(Tline([(118,88),(590,88),(579,190),(601,324),(565,463),(548,590),(563,720),(91,720),(93,619),(80,510),(108,390),(121,250)]))
core_area=core.buffer(7)
canon_water=Polygon(Tline([(324,70),(322,155),(312,213),(325,305),(330,333),(291,455),(285,505),(301,620),(302,724),(295,785),(370,785),(359,724),(356,625),(347,516),(357,461),(390,330),(396,306),(369,220),(378,150),(386,70)]))
# variable, winding waterway and a natural harbor
north_river=LineString([(355,0),(365,54),(350,95),(380,140),(414,177),(394,222),(418,268),(455,310),(429,360),(449,407),(472,450),(459,505),(470,550),T((355,88))])
south_river=LineString([T((330,720)),(470,780),(480,810),(474,840),(488,876),(501,930),(510,1024)])
coast_x=np.array([0,70,145,218,284,330,390,440,480,520,575,650,715,780,835,915,1024]); coast_y=np.array([848,818,860,832,870,820,840,835,836,846,832,858,810,853,882,840,875]); coast_curve=PchipInterpolator(coast_x,coast_y)
coast=[(float(x),float(coast_curve(x))) for x in np.linspace(0,N,180)]
land=Polygon([(0,0),(N,0),(N,coast[-1][1])]+coast[::-1]+[(0,0)]).buffer(0)
sea=box(0,0,N,N).difference(land)
canal=unary_union([north_river.buffer(10,join_style=1),canon_water,south_river.buffer(12,join_style=1),Point(362,66).buffer(39).intersection(land)]).buffer(0).intersection(land)
water=unary_union([sea,canal]); dry=land.difference(canal)
# District design (all outside source core is proposed)
urban=Polygon([(80,310),(172,250),(260,235),(360,205),(430,245),(495,170),(610,125),(716,164),(805,240),(880,325),(941,450),(932,580),(964,720),(921,827),(100,830),(63,718),(91,590),(52,454)]).intersection(dry)
palace=Polygon([(619,154),(652,137),(696,142),(717,166),(711,204),(680,216),(636,207),(611,181)])
terrace=palace.buffer(20).intersection(dry)
plazas=[('P01','Дворцовая терраса',(670,235),15),('P02','Рынок плотников',(273,640),20),('P03','Площадь верхнего рынка',(569,345),18),('P04','Рыбный рынок',(695,790),16),('P05','Площадь водомерной башни',(198,455),14),('P06','Двор ткачей',(763,525),13)]
plazageom=unary_union([Point(*p).buffer(r, resolution=6) for _,_,p,r in plazas])
roads=[]; bridges=[]; landmarks=[]; bld=[]; drains=[]; pipes=[]
def road(id,pts,w,kind='street',source='proposal',clip=True):
 g=LineString(pts)
 if clip:g=g.intersection(dry)
 parts=[g] if g.geom_type=='LineString' else [q for q in getattr(g,'geoms',[]) if q.geom_type=='LineString']
 for i,p in enumerate(parts):
  if p.length>2:roads.append(dict(id=id+(f'_{i}' if len(parts)>1 else ''),geometry=p,width=w,kind=kind,source=source))
def bridge(id,p,q,w,source='proposal'):
 g=LineString([p,q]); bridges.append(dict(id=id,geometry=g,width=w,kind='bridge',source=source))
core_roads=[[(198,88),(202,131),(194,211),(198,287),(186,337),(150,392),(151,447),(169,498),(169,554),(160,622),(154,720)],[(270,88),(274,112),(302,164),(295,225),(284,281),(281,328),(269,387),(277,414),(260,454),(249,493),(251,553),(253,611),(260,672),(271,720)],[(440,88),(422,119),(399,155),(399,192),(422,244),(435,292),(440,329),(423,369),(393,411),(375,455),(375,495),(394,545),(414,594),(412,631),(394,669),(385,720)],[(508,88),(506,131),(514,180),(519,230),(536,286),(532,340),(509,393),(478,431),(459,478),(460,527),(488,584),(497,638),(496,720)]]
for i,l in enumerate(core_roads):road(f'LR_ST_{i+1}',Tline(l),2.6 if i in (1,2) else 2.2,'street','atlas_digitized',False)
for i,(p,q) in enumerate([((308,167),(405,158)),((281,308),(438,301)),((274,465),(375,454)),((254,633),(411,617))]):bridge(f'LR_BR_{i+1}',T(p),T(q),2.4,'atlas_digitized')
# old wall follows source, with explicit gates near four streets at north and south; proposed connective alleys inside
wall=core.boundary
# local orthographic source uses 20 m / 70 px; source anchor is approximate.
names=['Будка смотрительницы','Двор подвесных простынь','Контора и двор прошений','Архив смены и шкаф 07','Кухни у горячей стены','Кабинет Веры Даль','Ночлег под водоводом','Распределительная','Пост двух флажков','Нижний шлюз и машинный зал','Галерея возвратных труб','Верхний водовод','Релейная мастерская','Лестница ладоней','Колокольня Саввы','Сервисный люк и ниша Льва']
px=[(242,675),(236,572),(241,468),(249,432),(152,568),(141,481),(146,380),(184,291),(381,657),(401,623),(365,525),(420,296),(447,531),(522,380),(526,341),(515,297)]
known_h={1:2,2:0,3:4,9:2,13:4,15:9}
for i,(nm,p) in enumerate(zip(names,px),1):landmarks.append(dict(id=f'LR{i:02d}',name=nm,x=T(p)[0],y=T(p)[1],source='atlas_digitized',height_anchor_m=known_h.get(i)))
# sea walk source, scale 10m/76px; shared fork and destination, approximate digitization.
A=T((270,720)); Q=(A[0]-8,835)
cart=[A,(A[0]+1,A[1]+9),(A[0]-1,A[1]+17),(A[0]+3,A[1]+29),(A[0]+4,A[1]+40),(A[0]+1,A[1]+52),(A[0]+6,A[1]+65),(Q[0]+7,Q[1]-1),Q]
yard=[A,(A[0]+1,A[1]+9),(A[0]-1,A[1]+17),(A[0]-5,A[1]+24),(A[0]-6,A[1]+36),(A[0]-11,A[1]+48),(A[0]-13,A[1]+58),(A[0]-21,A[1]+67),(A[0]-22,Q[1]-1),Q]
road('SEA_CART',cart,3.2,'cart','atlas_digitized',False);road('SEA_YARD',yard,1.8,'stair','atlas_digitized',False)
for id,nm,p in [('SEA01','Дом с боковой лестницей',(A[0]+10,A[1]+26)),('SEA02','Прачечная',(A[0]-13,A[1]+34)),('SEA03','Портовый склад',(A[0]-15,A[1]+64)),('SEA04','Морская набережная',Q)]:landmarks.append(dict(id=id,name=nm,x=p[0],y=p[1],source='atlas_digitized'))
# city main streets, irregular grid of nodes with selected wider axes and curving lanes
xs=[75,121,173,221,264,308,353,400,444,493,541,589,632,676,722,770,819,865,917,963]; ys=[190,238,285,331,379,425,470,516,562,607,653,700,744,788,832]
nodes={}
for j,y in enumerate(ys):
 for i,x in enumerate(xs):nodes[i,j]=(x+float(rng.uniform(-14,14))+9*math.sin(j*.7+i*.3),y+float(rng.uniform(-14,14))+7*math.cos(i*.8+j*.4))
exclude=unary_union([core_area,terrace,LineString(cart).buffer(8),LineString(yard).buffer(8)])
city_street_area=urban.difference(exclude)
for j in range(len(ys)):
 for i in range(len(xs)):
  for di,dj in [(1,0),(0,1)]:
   if (i+di,j+dj) not in nodes:continue
   p=nodes[i,j];q=nodes[i+di,j+dj]; m=((p[0]+q[0])/2+float(rng.uniform(-4,4)),(p[1]+q[1])/2+float(rng.uniform(-4,4)))
   if rng.random()<.065:continue
   g=LineString([p,m,q]).intersection(city_street_area)
   parts=[g] if g.geom_type=='LineString' else [k for k in getattr(g,'geoms',[]) if k.geom_type=='LineString']
   for k,part in enumerate(parts):
    if part.length>6:road(f'CITY_{i:02}_{j:02}_{di}{dj}_{k}',list(part.coords),5.5 if (di==1 and j in [5,10]) or (dj==1 and i in [4,12,16]) else float(rng.uniform(2.4,3.8)),'avenue' if (j in [5,10] and di==1) else 'street',clip=False)
# major connecting routes, bend through neighborhoods and palace, distinct from canal
arteries=[('PALACE_ASCENT',[(665,229),(635,257),(650,280),(601,300),(611,334),(573,368),(588,403),(555,443),(573,495),(540,540),T((508,88))],5,'stair_road'),('WEST_TRAM',[(155,282),(175,338),(149,397),(194,457),(207,514),(250,552),(294,580),(317,630),(300,690),(338,752),(351,811)],6,'avenue'),('EAST_MARKET',[(796,265),(768,324),(800,382),(754,439),(775,504),(719,553),(740,614),(698,672),(732,724),(699,789)],6,'avenue'),('PALACE_WEST',[(665,229),(621,230),(582,205),(534,239),(503,269),(469,288)],4,'stair_road')]
for id,pts,w,k in arteries:road(id,pts,w,k)
# gate connectors, avoiding new connections across canon water; connect nearest external street
outside=list(roads)
for i,l in enumerate(core_roads):
 for j,pix in enumerate([l[0],l[-1]]):
  p=T(pix); d=[r for r in outside if r['source']=='proposal' and r['geometry'].distance(Point(p))<70]
  if d:
   near=min(d,key=lambda r:r['geometry'].distance(Point(p))); q=nearest_points(Point(p),near['geometry'])[1];road(f'GATE_{i}_{j}',[p,(q.x,q.y)],2.8,'street')
# additional bridges outside source; select across actual channel perpendicular to local segment
for idx,y in enumerate([180,300,420,535,795]):
 cut=canal.intersection(LineString([(0,y),(N,y)]));
 if cut.is_empty:continue
 p,q=(cut.bounds[0]-4,y),(cut.bounds[2]+4,y)
 if q[0]-p[0]<75:
  bridge('EXT_BR_'+str(idx+1),p,q,4.5)
  for k,v in enumerate([p,q]):
   cand=[r for r in roads if r['source']=='proposal' and r['geometry'].distance(Point(v))<85];
   if cand:
    near=min(cand,key=lambda r:r['geometry'].distance(Point(v))); t=nearest_points(Point(v),near['geometry'])[1];road(f'BR_LINK_{idx}_{k}',[v,(t.x,t.y)],3.5)
# palace terrace access and inland hillside paths
for i,pts in enumerate([[(670,235),(670,220),(670,205)],[(611,181),(583,173),(553,140),(532,103),(494,81)],[(717,166),(755,151),(784,102),(830,78)],[(355,100),(309,137),(260,168),(216,227)],[(752,220),(827,218),(873,264)]]):road(f'HILL_{i}',pts,2.8,'stair_road')
# quay along the coast, outside core source routes
road('QUAY_W',[ (float(x),float(coast_curve(x)-4)) for x in np.linspace(120,455,45)],5,'quay');road('QUAY_E',[(float(x),float(coast_curve(x)-4)) for x in np.linspace(515,890,45)],5,'quay')
# proposal landmarks
for id,nm,x,y in [('EXT01','Горный дворец',670,171),('EXT02','Верхний резервуар',362,66),('EXT03','Красная насосная',266,373),('EXT04','Водомерная башня',198,455),('EXT05','Рынок плотников',273,640),('EXT06','Верхний рынок',569,345),('EXT07','Ткацкие дворы',763,525),('EXT08','Рыбный рынок',695,790),('EXT09','Верфи и ремонтный док',781,812),('EXT10','Садовые террасы',834,265),('EXT11','Улица печатников',324,496),('EXT12','Восточный дозор',895,615),('EXT13','Западная цистерна',142,719),('EXT14','Грязевой отстойник',361,814),('EXT15','Латунный акведук',504,228)]:landmarks.append(dict(id=id,name=nm,x=x,y=y,source='proposal'))
# relief continuous grid, canonical anchor blend
xx,yy=np.meshgrid(np.arange(N+1,dtype=np.float32),np.arange(N+1,dtype=np.float32)); coastheight=coast_curve(xx); base=np.maximum(0,(coastheight-yy))*0.052+2
h=base+112*np.exp(-((xx-669)**2/(180**2)+(yy-84)**2/(148**2)))+99*np.exp(-((xx-130)**2/(130**2)+(yy-38)**2/(120**2)))+71*np.exp(-((xx-972)**2/(130**2)+(yy-185)**2/(190**2)))
noise=gaussian_filter(rng.normal(size=h.shape),15);noise=noise/noise.std();h+=noise*2.3+2.2*np.sin(xx/58+yy/71)
# canon elevations relative to laundry; control points interpolate local relief
anchors=[(p['x'],p['y'],p['height_anchor_m']) for p in landmarks if p.get('height_anchor_m') is not None]; anchors+=[(*T((352,164)),6),(*T((430,300)),5),(*T((300,460)),3),(*T((332,627)),1),(*T((198,720)),1),(*T((508,88)),7),(A[0]-13,A[1]+34,0),(Q[0],Q[1],-1)]
ax=np.array([[x,y] for x,y,z in anchors]);az=np.array([z for x,y,z in anchors]);rb=RBFInterpolator(ax,az,kernel='thin_plate_spline',smoothing=0.0);sub=(xx>345)&(xx<595)&(yy>515)&(yy<855); pts=np.stack([xx[sub],yy[sub]],axis=1); d=np.min(np.linalg.norm(pts[:,None,:]-ax[None,:,:],axis=2),axis=1); weight=np.clip((65-d)/35,0,1);h[sub]=h[sub]*(1-weight)+rb(pts)*weight
# palace terrace graded (proposed)
mask=(xx-668)**2/55**2+(yy-177)**2/47**2<1; ww=np.clip(1-(((xx-668)/69)**2+((yy-177)/64)**2),0,1); h=h*(1-ww*.94)+92*ww*.94
# convert geometry to shared raster; row south, cols east

def drawgeom(draw,g,fill,scale=1):
 if g.is_empty:return
 if g.geom_type=='Polygon':
  draw.polygon([(round(x*scale),round(y*scale)) for x,y in g.exterior.coords],fill=fill)
  for ring in g.interiors:draw.polygon([(round(x*scale),round(y*scale)) for x,y in ring.coords],fill=0)
 elif hasattr(g,'geoms'):
  for p in g.geoms:drawgeom(draw,p,fill,scale)
def mask_geom(g,n=N):
 im=Image.new('L',(n,n));drawgeom(ImageDraw.Draw(im),g,1,n/N);return np.asarray(im).astype(bool)
wm=mask_geom(water,N+1);sm=mask_geom(sea,N+1); cm=mask_geom(canal,N+1)
# engineered water surface levels / invert, stepped through biefs outside core. no hydraulic sizing.
levels=np.interp(np.arange(N+1),[0,80,180,300,420,535,580,625,685,735,780,835,1024],[83,78,51,31,17,10,6,4.2,2.8,1.0,-.5,-1.5,-1.5]); h[cm]=np.broadcast_to(levels[:,None]-2.0,h.shape)[cm];h[sm]=-4-np.clip((yy[sm]-coastheight[sm])/20,0,6); h=h.astype('float32')
# core footprints manually traced approximate centers and dimensions, angle
footpx=[(185,149,20,32,-8),(219,139,20,27,9),(178,196,21,31,0),(216,186,22,29,6),(181,244,22,38,-8),(218,232,22,38,-8),(210,271,25,38,5),(283,124,25,34,-34),(276,164,28,29,-35),(287,195,17,31,11),(310,232,22,39,20),(282,256,22,31,-10),(314,270,20,29,3),(305,324,24,39,29),(262,327,26,30,31),(248,386,19,27,-6),(288,405,24,39,-14),(133,435,20,36,0),(172,460,20,35,-15),(157,531,18,36,12),(190,554,23,31,0),(147,616,23,29,-10),(141,661,18,32,3),(181,647,20,29,6),(184,589,28,25,10),(231,617,19,30,7),(235,521,20,30,-6),(268,574,21,33,3),(270,643,26,29,-25),(173,327,19,27,35),(204,326,19,32,-35),(182,381,23,33,34),(171,423,20,33,-8),(281,461,20,26,-14),(275,512,25,38,-18),(274,555,22,31,2),(396,138,24,33,37),(435,148,25,33,28),(415,182,22,31,0),(388,205,24,35,-24),(405,252,23,35,-22),(451,268,21,24,-17),(483,151,22,35,0),(522,133,22,33,0),(527,177,24,28,-9),(494,202,18,35,0),(533,223,24,32,-16),(489,249,19,35,6),(546,268,24,35,-23),(468,305,24,33,-21),(434,340,19,27,0),(553,373,18,27,9),(460,376,26,33,34),(412,433,22,39,46),(378,420,22,33,40),(355,481,23,24,0),(450,464,28,27,31),(507,458,24,36,35),(536,425,26,32,42),(484,503,22,36,42),(401,511,20,38,-17),(412,548,27,27,-24),(452,590,24,36,-35),(515,590,22,36,11),(374,582,22,39,-34),(432,652,23,37,32),(522,648,24,37,0),(469,617,22,36,-24)]
def add_b(id,g,kind,source='proposal',floors=None):
 if g.is_empty or g.area<6:return
 c=g.centroid; ix=int(np.clip(round(c.x),0,N));iy=int(np.clip(round(c.y),0,N));
 floors=floors or int(rng.choice([2,3,4,5],p=[.22,.38,.32,.08]));bld.append(dict(id=id,geometry=g,kind=kind,source=source,floors=floors,height_m=round(floors*3.1+float(rng.uniform(.8,2.1)),1),base_z_m=round(float(h[iy,ix]),2),roof=str(rng.choice(['tile','copper','slate','patchwork'],p=[.52,.16,.24,.08]))))
for i,(x,y,w,d,a) in enumerate(footpx):
 p=T((x,y));g=rotate(box(p[0]-w*S/2,p[1]-d*S/2,p[0]+w*S/2,p[1]+d*S/2),a,origin=p);g=g.intersection(dry).intersection(core);add_b(f'LR_B{i+1:03}',g,'rowhouse','atlas_digitized')
# roads footprint; preserve source geometry; walls gate gaps around canonical street termini
roadpoly=unary_union([r['geometry'].buffer(r['width']/2,cap_style=2,join_style=1) for r in roads]); bridgepoly=unary_union([r['geometry'].buffer(r['width']/2,cap_style=2) for r in bridges]); gates=unary_union([Point(*T(l[k])).buffer(3.0) for l in core_roads for k in [0,-1]])
wallgeom=wall.difference(gates).buffer(.7)
# source landmark locations are approximate points; assign nearest core building, do not invent exact placement.
for lm in landmarks:
 if lm['id'].startswith('LR'):
  near=min([b for b in bld if b['source']=='atlas_digitized'],key=lambda b:b['geometry'].distance(Point(lm['x'],lm['y'])));lm['nearest_footprint_id']=near['id']
# landmark architecture footprints, avoid streets. palace compound bespoke polygon with courtyard wings
palaceparts=[Polygon([(625,160),(640,150),(698,153),(707,166),(702,178),(638,175)]),Polygon([(625,178),(637,178),(639,200),(624,197)]),Polygon([(691,179),(706,179),(705,200),(691,202)]),Point(666,162).buffer(9,resolution=8)]
for i,g in enumerate(palaceparts):add_b(f'PAL_{i+1}',g,'palace',floors=4)
for id,nm,x,y,w,d,a,k in [('EXT03','Красная насосная',266,373,29,22,-14,'pump'),('EXT09','Верфи',781,812,20,15,5,'warehouse'),('EXT13','Цистерна',142,719,17,15,0,'cistern'),('EXT14','Отстойник',361,814,19,12,-8,'waterworks'),('SEA01','Дом с лестницей',A[0]+10,A[1]+26,7,8,-12,'house'),('SEA02','Прачечная',A[0]-13,A[1]+34,8,8,5,'laundry'),('SEA03','Склад',A[0]-15,A[1]+64,8,9,0,'warehouse')]:
 g=rotate(box(x-w/2,y-d/2,x+w/2,y+d/2),a,origin=(x,y)).intersection(dry).difference(roadpoly.buffer(.5));parts=[g] if g.geom_type=='Polygon' else list(getattr(g,'geoms',[]));
 if parts:add_b(id+'_BLD',max(parts,key=lambda q:q.area),k,'atlas_digitized' if id.startswith('SEA') else 'proposal',2 if k in ['laundry','warehouse','cistern'] else 3)
# City blocks subtract streets, plazas, core, hills and landmark compounds. Dense street-facing blocks with internal alleys.
reserved=unary_union([core_area,terrace,plazageom,roadpoly.buffer(1.0),canal.buffer(3),land.boundary.buffer(4)]+[b['geometry'].buffer(1.5) for b in bld if b['source']=='proposal' or b['id'].startswith('SEA')]); blocks=urban.difference(reserved).buffer(0)
polys=[blocks] if blocks.geom_type=='Polygon' else [p for p in blocks.geoms if p.geom_type=='Polygon']; blockout=[]
for j,p in enumerate(polys):
 if p.area<30:continue
 blockout.append(dict(id=f'BLOCK{j:04}',geometry=p))
 # pick orientation from minimum rotated rectangle, irregular smaller alleys
 coords=list(p.minimum_rotated_rectangle.exterior.coords); v=max([(coords[k+1][0]-coords[k][0],coords[k+1][1]-coords[k][1]) for k in range(4)],key=lambda v:v[0]**2+v[1]**2);ang=math.degrees(math.atan2(v[1],v[0])); c=p.centroid; local=rotate(p,-ang,origin=c); xmin,ymin,xmax,ymax=local.bounds
 # add through-lanes in deeper blocks, to divide the fabric
 if p.area>800 and ymax-ymin>22 and rng.random()<.79:
  ymid=(ymin+ymax)/2+float(rng.uniform(-3,3));gl=LineString([(xmin-2,ymid),(xmax+2,ymid)]).intersection(local);gs=[gl] if gl.geom_type=='LineString' else list(getattr(gl,'geoms',[]));
  for k,g in enumerate(gs):
   if g.geom_type=='LineString' and g.length>9:
    ga=rotate(g,ang,origin=c);road(f'ALLEY_{j}_{k}',list(ga.coords),1.6,'alley',clip=False)
  local=local.difference(gl.buffer(1.35))
 prep_local=prep(local);dx=float(rng.uniform(7.2,11));dy=float(rng.uniform(8.3,12));k=0
 for x in np.arange(xmin+dx/2,xmax,dx):
  for y in np.arange(ymin+dy/2,ymax,dy):
   xc=x+float(rng.uniform(-.7,.7));yc=y+float(rng.uniform(-.6,.6));w=dx*float(rng.uniform(.72,.93));d=dy*float(rng.uniform(.68,.91));g=box(xc-w/2,yc-d/2,xc+w/2,yc+d/2)
   if not prep_local.covers(g) or rng.random()<.11:continue
   if rng.random()<.20:g=g.difference(box(xc+w*.12,yc+d*.08,xc+w*.6,yc+d*.6))
   g=rotate(g,ang,origin=c);cc=g.centroid; ix=int(cc.x);iy=int(cc.y)
   if not (0<ix<N and 0<iy<N):continue
   if h[iy,ix]>100 and rng.random()<.8:continue
   add_b(f'B{j:04}_{k:03}',g,'workshop' if rng.random()<.17 else 'rowhouse');k+=1
# recompute all roads after alleys
roadpoly=unary_union([r['geometry'].buffer(r['width']/2,cap_style=2,join_style=1) for r in roads]);
# systems: explicit proposed storm drains run downhill between street samples to collectors. Separate networks; endpoints modeled, engineering simulation pending.
def point_z(p):return float(h[int(np.clip(round(p[1]),0,N)),int(np.clip(round(p[0]),0,N))])
for i,r in enumerate(roads):
 if r['kind'] in ('alley','stair','stair_road') or r['geometry'].length<10:continue
 p,q=list(r['geometry'].coords)[0],list(r['geometry'].coords)[-1];
 # use road center as schematic alignment, invert given 1m nominal below surface, signed slope recorded
 if point_z(p)<point_z(q):g=LineString(list(r['geometry'].coords)[::-1]);p,q=q,p
 else:g=r['geometry']
 if abs(point_z(p)-point_z(q))<.3:continue
 drains.append(dict(id=f'DR{i:04}',geometry=g,kind='storm_lateral_candidate',invert_start_m=round(point_z(p)-1,2),invert_end_m=round(point_z(q)-1,2),source='proposal',verified=False))
# primary hydraulic networks are not tied to terrain grade (pressurized supply/return)
for id,kind,pts in [('W_SUP_W','supply',[(362,66),(343,140),(323,220),(283,290),(266,373),(304,480),(385,545),T((184,291)),T((152,568))]),('W_SUP_E','supply',[(362,66),(389,136),(460,205),(504,228),(580,264),(572,345),(549,460),(555,540),T((420,296)),T((447,531))]),('W_RET_W','return', [T((152,568)),T((184,291)),(390,551),(316,495),(266,373)]),('W_RET_E','return',[T((447,531)),T((365,525)),T((401,623)),(527,776),(548,805)]),('W_OVERFLOW','overflow',[(266,373),(323,435),(370,530),(395,618),(380,711),(361,814),(391,838)]),('W_COL_E','storm_collector',[(770,321),(754,439),(739,548),(725,640),(685,727),(645,790),(623,842)]),('W_COL_W','storm_collector',[(175,338),(194,457),(250,552),(282,655),(330,750),(361,814),(391,838)])]:pipes.append(dict(id=id,geometry=LineString(pts),kind=kind,source='proposal',verified=False))
# semantic mask class codes: water, land, roads, buildings, bridges, plaza, wall, vegetation
im=Image.new('L',(N,N),1); dr=ImageDraw.Draw(im);drawgeom(dr,water,2);drawgeom(dr,urban,3);drawgeom(dr,plazageom,7);drawgeom(dr,roadpoly,4);drawgeom(dr,wallgeom,8)
for b in bld:drawgeom(dr,b['geometry'],5)
drawgeom(dr,bridgepoly,6);sem=np.asarray(im); im.save(O/'data'/'semantic_ids.png')
np.save(O/'data'/'height_m.npy',h); zmin=float(h.min());zmax=float(h.max());Image.fromarray(np.round((h-zmin)/(zmax-zmin)*65535).astype(np.uint16)).save(O/'data'/'height_u16.png')
# surface drainage directions D8, steepest descent; no sinks filled, no flow simulation
hc=(h[:-1,:-1]+h[1:,1:]+h[1:,:-1]+h[:-1,1:])/4
best=np.zeros((N,N),np.float32); direction=np.full((N,N),255,np.uint8); offsets=[(0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1),(-1,0),(-1,1)]
for k,(dy,dx) in enumerate(offsets):
 neigh=np.roll(np.roll(hc,-dy,axis=0),-dx,axis=1);s=(hc-neigh)/math.hypot(dx,dy);mask=(s>best)&(sem!=2)
 if dy>0:mask[-dy:]=False
 if dy<0:mask[:-dy]=False
 if dx>0:mask[:,-dx:]=False
 if dx<0:mask[:,:-dx]=False
 best[mask]=s[mask];direction[mask]=k
Image.fromarray(direction).save(O/'data'/'surface_flow_d8.png')
# activity field modeled as relative density on walkable road and square cells, by time (proposed, not population data).
walkmask=(sem==4)|(sem==6)|(sem==7); row,col=np.meshgrid(np.arange(N),np.arange(N),indexing='ij'); profiles={'06_00':(0.85,0.4,0.6,0.25,0.7),'12_00':(0.65,1.0,0.85,0.7,0.9),'18_00':(0.55,0.8,0.6,1.0,0.55),'00_00':(0.22,0.12,0.2,0.2,0.28)}
hotspots=[(266,373,55,0), (273,640,63,1),(569,345,60,1),(695,790,66,2),(763,525,48,0),(670,235,50,3),(198,455,58,3),(A[0]-13,A[1]+34,38,4),(T((184,291))[0],T((184,291))[1],34,4),(T((401,623))[0],T((401,623))[1],30,4),(400,700,37,3),(830,649,52,3)]
activity={}
for time,weights in profiles.items():
 field=np.zeros((N,N),np.float32)
 for x,y,s,k in hotspots:field+=weights[k]*np.exp(-((col-x)**2+(row-y)**2)/(2*s*s))
 field=np.minimum(field/1.6,1.0)*walkmask;activity[time]=field;Image.fromarray(np.round(field*255).astype(np.uint8)).save(O/'data'/f'activity_{time}.png')
# Output machine-readable geometry (local coordinates NOT lat/lon)
features=[]
def feat(obj,cat):
 props={k:v for k,v in obj.items() if k!='geometry'};props['category']=cat;features.append({'type':'Feature','geometry':mapping(obj['geometry']),'properties':props})
for g,cat in [(land,'land'),(sea,'sea'),(canal,'canal'),(core,'canonical_extent'),(wallgeom,'wall')]:feat(dict(id=cat,geometry=g,source='atlas_digitized' if cat in ['canonical_extent','wall'] else 'mixed_proposal'),cat)
for r in roads:feat(r,'road')
for b in bridges:feat(b,'bridge')
for b in bld:feat(b,'building')
for d in drains:feat(d,'storm_lateral')
for p in pipes:feat(p,'hydraulic_network')
for id,nm,p,r in plazas:feat(dict(id=id,name=nm,geometry=Point(*p).buffer(r,resolution=6),source='proposal'),'plaza')
for lm in landmarks:
 lm['terrain_z_m']=round(point_z((lm['x'],lm['y'])),2);feat(dict(lm,geometry=Point(lm['x'],lm['y'])),'landmark')
# docks / shoreline geometry proposal separate, not walkmask unless validated
for j,(x,w,l) in enumerate([(205,8,26),(325,10,20),(560,10,27),(620,7,24),(755,12,28),(810,9,25)]):
 y=float(coast_curve(x));g=box(x-w/2,y-3,x+w/2,y+l);feat(dict(id=f'PIER{j+1}',geometry=g,source='proposal'),'pier')
(O/'data'/'city_local.geojson').write_text(json.dumps({'type':'FeatureCollection','name':'Meridian local metres, NOT WGS84','features':features},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
(O/'data'/'landmarks.json').write_text(json.dumps(landmarks,ensure_ascii=False,indent=2),encoding='utf-8')
# rendering helpers
plt.rcParams.update({'font.family':'DejaVu Sans','axes.unicode_minus':False,'font.size':10,'savefig.facecolor':'#f5f0e4'})
def polygons(g):
 if g.geom_type=='Polygon':return [g]
 return [q for q in getattr(g,'geoms',[]) if q.geom_type=='Polygon']
def patches(ax,geoms,color,edge='none',lw=.0,alpha=1,z=3):
 arr=[]
 for g in geoms:
  for p in polygons(g):arr.append(MPoly(np.asarray(p.exterior.coords),closed=True))
 if arr:ax.add_collection(PatchCollection(arr,facecolor=color,edgecolor=edge,linewidth=lw,alpha=alpha,zorder=z))
def lines(ax,objs,color,width=.7,alpha=1,z=5,style='solid'):
 arr=[np.asarray(o['geometry'].coords) if isinstance(o,dict) else np.asarray(o.coords) for o in objs if (o['geometry'] if isinstance(o,dict) else o).geom_type=='LineString'];
 if arr:ax.add_collection(LineCollection(arr,colors=color,linewidths=width,alpha=alpha,zorder=z,linestyles=style))
ls=LightSource(azdeg=320,altdeg=42);terrain_cmap=LinearSegmentedColormap.from_list('relief',['#d4cda4','#b4bc8a','#789071','#657a6c','#8d918a','#bbb9b0','#f2efe4']);hs=ls.shade(h,cmap=terrain_cmap,vert_exag=2.3,blend_mode='soft',vmin=-1,vmax=max(115,zmax));watercolor='#3a7380'; roofcol={'tile':'#a36449','copper':'#537e75','slate':'#777b78','patchwork':'#b49369'}
# exact top-down raw plan 4096 square, no labels or grid; coherent shapes, shadows follow same geometry.
def basemap(ax,variant='art',bounds=(0,0,N,N)):
 ax.imshow(hs,extent=(0,N,N,0),interpolation='bilinear',zorder=0)
 patches(ax,[land], '#d7cead',alpha=.20,z=1);patches(ax,[urban], '#c5b598',alpha=.36,z=1)
 patches(ax,[sea], '#285b70',z=2); patches(ax,[canal],watercolor,edge='#234b55',lw=.45,z=3)
 if variant=='art':
  # fine contour geometry and water edges
  ax.contour(xx[::6,::6],yy[::6,::6],h[::6,::6],levels=np.arange(0,201,10),colors='#5e6755',linewidths=.28,alpha=.35,zorder=1)
  patches(ax,[roadpoly],'#e1d4b7','#9d8d70',.19,z=4);patches(ax,[plazageom],'#d4c2a0','#a18e73',.2,z=4);patches(ax,[wallgeom],'#786b56','#534b3f',.35,z=6);patches(ax,[bridgepoly],'#d4bc99','#4a544d',.4,z=6)
  patches(ax,[translate(b['geometry'],xoff=1.7,yoff=2.1) for b in bld],'#48473d',alpha=.40,z=5)
  for key,color in roofcol.items():patches(ax,[b['geometry'] for b in bld if b['roof']==key],color,'#4e4a40',.24,z=7)
  # ridge lines approximate shape, footprint true top-down
  ridge=[]
  for b in bld:
   p=b['geometry'];m=p.minimum_rotated_rectangle;cc=list(m.exterior.coords);v=max([(cc[i+1][0]-cc[i][0],cc[i+1][1]-cc[i][1]) for i in range(4)],key=lambda q:q[0]**2+q[1]**2); c=p.centroid;g=LineString([(c.x-v[0]*.37,c.y-v[1]*.37),(c.x+v[0]*.37,c.y+v[1]*.37)]).intersection(p)
   if g.geom_type=='LineString':ridge.append(g)
  lines(ax,ridge,'#dfc3a3',.22,.55,8)
  for f in features:
   if f['properties']['category']=='pier':
    from shapely.geometry import shape
    patches(ax,[shape(f['geometry'])],'#a99475','#554b3e',.35,z=8)
 else:
  patches(ax,[roadpoly],'#e5dfce','#877d69',.2,z=4);patches(ax,[bridgepoly],'#c7a46a','#695638',.35,z=6);patches(ax,[plazageom],'#e3c999',z=4);patches(ax,[wallgeom],'#594d40',z=6);patches(ax,[b['geometry'] for b in bld],'#655f54','#453c30',.15,z=5)
 ax.set(xlim=(bounds[0],bounds[2]),ylim=(bounds[3],bounds[1]),aspect='equal');ax.axis('off')
# plan raw 4096 px (all layers share 1024m extent)
fig=plt.figure(figsize=(16,16),dpi=256);ax=fig.add_axes([0,0,1,1]);basemap(ax);fig.savefig(O/'maps'/'00_master_orthographic.png',dpi=256);plt.close(fig)
print('geometry complete',len(bld),'buildings',len(roads),'roads',flush=True)

