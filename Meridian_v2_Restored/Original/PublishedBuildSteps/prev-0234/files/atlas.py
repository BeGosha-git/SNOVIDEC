import math, json, csv, random
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter, distance_transform_edt
from scipy.interpolate import PchipInterpolator, RBFInterpolator
from shapely.geometry import Polygon, Point, LineString, box, mapping, shape
from shapely.ops import unary_union, nearest_points
from shapely.affinity import rotate, translate
from shapely.prepared import prep
from PIL import Image, ImageDraw
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, LinearSegmentedColormap
from matplotlib import patheffects
R=np.random.default_rng(913); random.seed(913); N=1024; P=2; O=Path('/mnt/data/meridian_atlas'); S=2/7
T=lambda p:(400+(p[0]-90)*S,580+(p[1]-88)*S)
L=lambda pts:[T(p) for p in pts]
core=Polygon(L([(118,88),(590,88),(579,190),(601,324),(565,463),(548,590),(563,720),(91,720),(93,619),(80,510),(108,390),(121,250)]))
cn=Polygon(L([(324,70),(322,155),(312,213),(325,305),(330,333),(291,455),(285,505),(301,620),(302,724),(295,785),(370,785),(359,724),(356,625),(347,516),(357,461),(390,330),(396,306),(369,220),(378,150),(386,70)]))
coastf=PchipInterpolator([0,70,145,218,284,330,390,440,480,520,575,650,715,780,835,915,1024],[848,818,860,832,870,820,840,835,836,846,832,858,810,853,882,840,875]); coast=[(float(x),float(coastf(x))) for x in np.linspace(0,N,180)]
land=Polygon([(0,0),(N,0)]+coast[::-1]).buffer(0); sea=box(0,0,N,N).difference(land)
canal=unary_union([LineString([(355,0),(365,54),(350,95),(380,140),(414,177),(394,222),(418,268),(455,310),(429,360),(449,407),(472,450),(459,505),(470,550),T((355,88))]).buffer(10),cn,LineString([T((330,720)),(470,780),(480,810),(474,840),(488,876)]).buffer(12),Point(362,66).buffer(38)]).intersection(land)
water=unary_union([sea,canal]);dry=land.difference(canal);urban=Polygon([(80,310),(172,250),(260,235),(360,205),(430,245),(495,170),(610,125),(716,164),(805,240),(880,325),(941,450),(932,580),(964,720),(921,827),(100,830),(63,718),(91,590),(52,454)]).intersection(dry)
palace=Polygon([(619,154),(652,137),(696,142),(717,166),(711,204),(680,216),(636,207),(611,181)])
plazas=[('P01','Дворцовая терраса',(670,235),15),('P02','Рынок плотников',(273,640),20),('P03','Верхний рынок',(569,345),18),('P04','Рыбный рынок',(695,790),16),('P05','Водомерная площадь',(198,455),14),('P06','Двор ткачей',(763,525),13)]
pz=unary_union([Point(p).buffer(r,quad_segs=8) for _,_,p,r in plazas]); roads=[]; bridges=[]; buildings=[]; points=[]; pipes=[]; drains=[]; parks=[]; docks=[]
def parts(g,typ):return [g] if g.geom_type==typ else [p for p in getattr(g,'geoms',[]) if p.geom_type==typ]
def road(id,pts,w,kind='street',source='proposal',region=None):
 g=LineString(pts); g=g if region is False else g.intersection(dry if region is None else region)
 for j,p in enumerate(parts(g,'LineString')):
  if p.length>1:roads.append(dict(id=id+(':'+str(j) if j else ''),geometry=p,width_m=w,kind=kind,source=source))
def bridge(id,p,q,w,source='proposal'):bridges.append(dict(id=id,geometry=LineString([p,q]),width_m=w,kind='bridge',source=source))
core_roads=[[(198,88),(202,131),(194,211),(198,287),(186,337),(150,392),(151,447),(169,498),(169,554),(160,622),(154,720)],[(270,88),(274,112),(302,164),(295,225),(284,281),(281,328),(269,387),(277,414),(260,454),(249,493),(251,553),(253,611),(260,672),(271,720)],[(440,88),(422,119),(399,155),(399,192),(422,244),(435,292),(440,329),(423,369),(393,411),(375,455),(375,495),(394,545),(414,594),(412,631),(394,669),(385,720)],[(508,88),(506,131),(514,180),(519,230),(536,286),(532,340),(509,393),(478,431),(459,478),(460,527),(488,584),(497,638),(496,720)]]
for i,pts in enumerate(core_roads):road('LR_ST'+str(i+1),L(pts),2.3,'street','atlas_digitized',False)
for i,(p,q) in enumerate([((303,167),(405,158)),((281,308),(438,301)),((274,465),(375,454)),((254,633),(411,617))]):bridge('LR_BR'+str(i+1),T(p),T(q),2.4,'atlas_digitized')
names=['Будка смотрительницы','Двор подвесных простынь','Контора и двор прошений','Архив смены и шкаф 07','Кухни у горячей стены','Кабинет Веры Даль','Ночлег под водоводом','Распределительная','Пост двух флажков','Нижний шлюз и машинный зал','Галерея возвратных труб','Верхний водовод','Релейная мастерская','Лестница ладоней','Колокольня Саввы','Сервисный люк и ниша Льва'];pix=[(242,675),(236,572),(241,468),(249,432),(152,568),(141,481),(146,380),(184,291),(381,657),(401,623),(365,525),(420,296),(447,531),(522,380),(526,341),(515,297)]; known={1:2,2:0,3:4,9:2,13:4,15:9}
for i,(nm,p) in enumerate(zip(names,pix),1):x,y=T(p);points.append(dict(id=f'LR{i:02}',name=nm,x=x,y=y,source='atlas_digitized',height_anchor_m=known.get(i)))
A=T((270,720)); Q=(A[0]-8,835)
cart=[A,(A[0]+1,A[1]+9),(A[0]-1,A[1]+17),(A[0]+3,A[1]+29),(A[0]+4,A[1]+40),(A[0]+1,A[1]+52),(A[0]+6,A[1]+65),(Q[0]+7,Q[1]-1),Q]
yard=[A,(A[0]+1,A[1]+9),(A[0]-1,A[1]+17),(A[0]-5,A[1]+24),(A[0]-6,A[1]+36),(A[0]-11,A[1]+48),(A[0]-13,A[1]+58),(A[0]-21,A[1]+67),(A[0]-22,Q[1]-1),Q]
road('SEA_CART',cart,3.2,'cart','atlas_digitized',False);road('SEA_YARD',yard,1.8,'stair','atlas_digitized',False)
for id,nm,(x,y) in [('SEA01','Дом с боковой лестницей',(A[0]+10,A[1]+26)),('SEA02','Прачечная',(A[0]-13,A[1]+34)),('SEA03','Портовый склад',(A[0]-15,A[1]+64)),('SEA04','Морская набережная',Q)]:points.append(dict(id=id,name=nm,x=x,y=y,source='atlas_digitized'))
for id,nm,x,y in [('EXT01','Горный дворец',670,171),('EXT02','Верхний резервуар',362,66),('EXT03','Красная насосная',266,373),('EXT04','Водомерная башня',198,455),('EXT05','Рынок плотников',273,640),('EXT06','Верхний рынок',569,345),('EXT07','Ткацкие дворы',763,525),('EXT08','Рыбный рынок',695,790),('EXT09','Верфи и ремонтный док',781,812),('EXT10','Садовые террасы',834,265),('EXT11','Улица печатников',324,496),('EXT12','Восточный дозор',895,615),('EXT13','Западная цистерна',142,719),('EXT14','Грязевой отстойник',361,814),('EXT15','Латунный акведук',504,228)]:points.append(dict(id=id,name=nm,x=x,y=y,source='proposal'))
# proposed city roads: variable small blocks and curvilinear thoroughfares
xs=np.arange(80,981,45); ys=np.arange(193,851,45); nodes={(i,j):(x+R.uniform(-14,14)+9*math.sin(j*.7+i*.3),y+R.uniform(-14,14)+7*math.cos(i*.8+j*.4)) for i,x in enumerate(xs) for j,y in enumerate(ys)}
area=urban.difference(unary_union([core.buffer(7),palace.buffer(20),LineString(cart).buffer(8),LineString(yard).buffer(8)]))
for (i,j),p in nodes.items():
 for di,dj in [(1,0),(0,1)]:
  q=nodes.get((i+di,j+dj));
  if q is None or R.random()<.06:continue
  m=((p[0]+q[0])/2+R.uniform(-4,4),(p[1]+q[1])/2+R.uniform(-4,4));w=5.5 if (di and j in [5,10]) or (dj and i in [4,12,16]) else float(R.uniform(2.4,3.8));road(f'C_{i}_{j}_{di}{dj}',[p,m,q],w,'avenue' if w>5 else 'street',region=area)
for id,pts,w,kind in [('PALACE_ASCENT',[(665,229),(635,257),(650,280),(601,300),(611,334),(573,368),(588,403),(555,443),(573,495),(540,540),T((508,88))],5,'stair_road'),('WEST_AXIS',[(155,282),(175,338),(149,397),(194,457),(207,514),(250,552),(294,580),(317,630),(300,690),(338,752),(351,811)],6,'avenue'),('EAST_AXIS',[(796,265),(768,324),(800,382),(754,439),(775,504),(719,553),(740,614),(698,672),(732,724),(699,789)],6,'avenue'),('PALACE_WEST',[(665,229),(621,230),(582,205),(534,239),(503,269),(469,288)],4,'stair_road'),('HILL1',[(670,235),(670,220),(670,205)],3,'stair_road'),('HILL2',[(611,181),(583,173),(553,140),(532,103),(494,81)],3,'stair_road'),('HILL3',[(717,166),(755,151),(784,102),(830,78)],3,'stair_road'),('HILL4',[(355,100),(309,137),(260,168),(216,227)],3,'stair_road')]:road(id,pts,w,kind)
existing=list(roads)
for i,l in enumerate(core_roads):
 for j,pix in enumerate([l[0],l[-1]]):
  p=T(pix); cand=[r for r in existing if r['source']=='proposal' and r['geometry'].distance(Point(p))<70]
  if cand:
   q=nearest_points(Point(p),min(cand,key=lambda r:r['geometry'].distance(Point(p)))['geometry'])[1];road(f'GATE_{i}_{j}',[p,(q.x,q.y)],2.8)
for i,y in enumerate([180,300,420,535,795]):
 cut=canal.intersection(LineString([(0,y),(N,y)]))
 if cut.is_empty:continue
 p,q=(cut.bounds[0]-4,y),(cut.bounds[2]+4,y)
 if q[0]-p[0]>75:continue
 bridge('EXT_BR'+str(i+1),p,q,4.5)
 for j,v in enumerate([p,q]):
  cand=[r for r in existing if r['source']=='proposal' and r['geometry'].distance(Point(v))<85]
  if cand:
   t=nearest_points(Point(v),min(cand,key=lambda r:r['geometry'].distance(Point(v)))['geometry'])[1];road(f'BRL{i}_{j}',[v,(t.x,t.y)],3.5)
for i,(a,b) in enumerate([(120,455),(515,890)]):road('QUAY'+str(i),[(float(x),float(coastf(x)-4)) for x in np.linspace(a,b,40)],5,'quay')
for j,(x,w,l) in enumerate([(205,8,26),(325,10,20),(560,10,27),(620,7,24),(755,12,28),(810,9,25)]):y=float(coastf(x));docks.append(dict(id='PIER'+str(j+1),geometry=box(x-w/2,y-3,x+w/2,y+l),source='proposal'))
# ground and canal bed sampled on one common 1-m vertex grid
xx,yy=np.meshgrid(np.arange(N+1,dtype=np.float32),np.arange(N+1,dtype=np.float32)); cy=coastf(xx);h=np.maximum(0,cy-yy)*.052+2+112*np.exp(-((xx-669)**2/180**2+(yy-84)**2/148**2))+99*np.exp(-((xx-130)**2/130**2+(yy-38)**2/120**2))+71*np.exp(-((xx-972)**2/130**2+(yy-185)**2/190**2));noise=gaussian_filter(R.normal(size=h.shape),15);h+=noise/noise.std()*2.1+2*np.sin(xx/58+yy/71)
anchors=[(p['x'],p['y'],p['height_anchor_m']) for p in points if p.get('height_anchor_m') is not None]+[(*T((405,158)),6),(*T((430,300)),5),(*T((300,460)),3),(*T((332,627)),1),(*T((198,720)),1),(*T((508,88)),7),(A[0]-13,A[1]+34,0),(Q[0],Q[1],-1)]
ax=np.array([[x,y] for x,y,z in anchors]);az=np.array([z for x,y,z in anchors]);rb=RBFInterpolator(ax,az,kernel='thin_plate_spline');m=(xx>345)&(xx<595)&(yy>515)&(yy<855);pts=np.stack([xx[m],yy[m]],axis=1);dd=np.min(np.linalg.norm(pts[:,None,:]-ax[None,:,:],axis=2),axis=1);ww=np.clip((65-dd)/35,0,1);h[m]=h[m]*(1-ww)+rb(pts)*ww
ww=np.clip(1-(((xx-668)/69)**2+((yy-177)/64)**2),0,1);h=h*(1-ww*.94)+92*ww*.94
# raster functions: same transform for all layers; polygons preserve holes

def draw_geom(d,g,fill,scale=1):
 for p in parts(g,'Polygon'):
  d.polygon([(round(x*scale),round(y*scale)) for x,y in p.exterior.coords],fill=fill)
  # mask holes separately, caller supplies background for complex geometry via mask
  for ring in p.interiors:d.polygon([(round(x*scale),round(y*scale)) for x,y in ring.coords],fill=0)
def mask(g,n):
 im=Image.new('L',(n,n));draw_geom(ImageDraw.Draw(im),g,255,n/N);return np.asarray(im)>0
cm=mask(canal,N+1);sm=mask(sea,N+1);levels=np.interp(np.arange(N+1),[0,80,180,300,420,535,580,625,685,735,780,835,1024],[83,78,51,31,17,10,6,4.2,2.8,1,-.5,-1.5,-1.5]);h[cm]=np.broadcast_to(levels[:,None]-2,h.shape)[cm];h[sm]=-4-np.clip((yy[sm]-cy[sm])/20,0,6);h=h.astype('float32')
def z(p):return float(h[int(np.clip(round(p[1]),0,N)),int(np.clip(round(p[0]),0,N))])
def addb(id,g,kind='rowhouse',source='proposal',floors=None):
 for j,p in enumerate(parts(g,'Polygon')):
  if p.area<5:continue
  c=p.centroid; f=floors or int(R.choice([2,3,4,5],p=[.22,.40,.30,.08]));buildings.append(dict(id=id+(':'+str(j) if j else ''),geometry=p,kind=kind,source=source,floors=f,height_m=round(f*3.1+R.uniform(.8,2.1),1),base_z_m=round(z((c.x,c.y)),2),roof=str(R.choice(['tile','copper','slate','patchwork'],p=[.52,.16,.24,.08]))))
foot=[(185,149,20,32,-8),(219,139,20,27,9),(178,196,21,31,0),(216,186,22,29,6),(181,244,22,38,-8),(218,232,22,38,-8),(210,271,25,38,5),(283,124,25,34,-34),(276,164,28,29,-35),(287,195,17,31,11),(310,232,22,39,20),(282,256,22,31,-10),(314,270,20,29,3),(305,324,24,39,29),(262,327,26,30,31),(248,386,19,27,-6),(288,405,24,39,-14),(133,435,20,36,0),(172,460,20,35,-15),(157,531,18,36,12),(190,554,23,31,0),(147,616,23,29,-10),(141,661,18,32,3),(181,647,20,29,6),(184,589,28,25,10),(231,617,19,30,7),(235,521,20,30,-6),(268,574,21,33,3),(270,643,26,29,-25),(173,327,19,27,35),(204,326,19,32,-35),(182,381,23,33,34),(171,423,20,33,-8),(281,461,20,26,-14),(275,512,25,38,-18),(274,555,22,31,2),(396,138,24,33,37),(435,148,25,33,28),(415,182,22,31,0),(388,205,24,35,-24),(405,252,23,35,-22),(451,268,21,24,-17),(483,151,22,35,0),(522,133,22,33,0),(527,177,24,28,-9),(494,202,18,35,0),(533,223,24,32,-16),(489,249,19,35,0),(546,268,24,35,-23),(468,305,24,33,-21),(434,340,19,27,0),(553,373,18,27,9),(460,376,26,33,34),(412,433,22,39,46),(378,420,22,33,40),(355,481,23,24,0),(450,464,28,27,31),(507,458,24,36,35),(536,425,26,32,42),(484,503,22,36,42),(401,511,20,38,-17),(412,548,27,27,-24),(452,590,24,36,-35),(515,590,22,36,11),(374,582,22,39,-34),(432,652,23,37,32),(522,648,24,37,0),(469,617,22,36,-24)]
for i,(x,y,w,d,a) in enumerate(foot):
 p=T((x,y));g=rotate(box(p[0]-w*S/2,p[1]-d*S/2,p[0]+w*S/2,p[1]+d*S/2),a,origin=p);addb(f'LR_B{i+1:03}',g.intersection(dry).intersection(core),'rowhouse','atlas_digitized')
for i,g in enumerate([Polygon([(625,160),(640,150),(698,153),(707,166),(702,178),(638,175)]),Polygon([(625,178),(637,178),(639,200),(624,197)]),Polygon([(691,179),(706,179),(705,200),(691,202)]),Point(666,162).buffer(9,quad_segs=8)]):addb('PAL'+str(i+1),g,'palace',floors=4)
rp=unary_union([r['geometry'].buffer(r['width_m']/2,cap_style=2) for r in roads]);bp=unary_union([r['geometry'].buffer(r['width_m']/2,cap_style=2) for r in bridges]); gates=unary_union([Point(T(l[k])).buffer(3) for l in core_roads for k in [0,-1]]);wall=core.boundary.difference(gates).buffer(.7)
for id,x,y,w,d,a,k in [('EXT03',266,373,29,22,-14,'pump'),('EXT09',781,812,20,15,5,'warehouse'),('EXT13',142,719,17,15,0,'cistern'),('EXT14',361,814,19,12,-8,'waterworks'),('SEA01',A[0]+10,A[1]+26,7,8,-12,'house'),('SEA02',A[0]-13,A[1]+34,8,8,5,'laundry'),('SEA03',A[0]-15,A[1]+64,8,9,0,'warehouse')]:addb(id+'_BLD',rotate(box(x-w/2,y-d/2,x+w/2,y+d/2),a,origin=(x,y)).intersection(dry).difference(rp.buffer(.5)),k,'atlas_digitized' if id.startswith('SEA') else 'proposal',2 if k in ['laundry','warehouse','cistern'] else 3)
reserved=unary_union([core.buffer(7),palace.buffer(20),pz,rp.buffer(1),canal.buffer(3),land.boundary.buffer(4)]+[b['geometry'].buffer(1.5) for b in buildings if b['source']=='proposal' or b['id'].startswith('SEA')]);blocks=urban.difference(reserved).buffer(0)
for j,p in enumerate(parts(blocks,'Polygon')):
 if p.area<32:continue
 coords=list(p.minimum_rotated_rectangle.exterior.coords);v=max([(coords[k+1][0]-coords[k][0],coords[k+1][1]-coords[k][1]) for k in range(4)],key=lambda v:v[0]**2+v[1]**2);ang=math.degrees(math.atan2(v[1],v[0]));c=p.centroid;local=rotate(p,-ang,origin=c);xmin,ymin,xmax,ymax=local.bounds
 if p.area>850 and ymax-ymin>22 and R.random()<.77:
  ym=(ymin+ymax)/2+R.uniform(-3,3);g=LineString([(xmin-2,ym),(xmax+2,ym)]).intersection(local)
  for k,gg in enumerate(parts(g,'LineString')):
   if gg.length>9:road(f'ALLEY_{j}_{k}',list(rotate(gg,ang,origin=c).coords),1.6,'alley',region=False)
  local=local.difference(g.buffer(1.4))
 if local.is_empty:continue
 pp=prep(local);dx=R.uniform(7.0,10.5);dy=R.uniform(8.0,11.5);k=0
 for x in np.arange(xmin+dx/2,xmax,dx):
  for y in np.arange(ymin+dy/2,ymax,dy):
   x0=x+R.uniform(-.6,.6);y0=y+R.uniform(-.6,.6);w=dx*R.uniform(.72,.95);d=dy*R.uniform(.70,.94);g=box(x0-w/2,y0-d/2,x0+w/2,y0+d/2)
   if not pp.covers(g) or R.random()<.10:continue
   if R.random()<.18:g=g.difference(box(x0+w*.12,y0+d*.08,x0+w*.6,y0+d*.6))
   g=rotate(g,ang,origin=c);cc=g.centroid
   if z((cc.x,cc.y))>100 and R.random()<.8:continue
   addb(f'B{j:04}_{k:03}',g,'workshop' if R.random()<.17 else 'rowhouse');k+=1
rp=unary_union([r['geometry'].buffer(r['width_m']/2,cap_style=2) for r in roads]);
for i,r in enumerate(roads):
 if r['kind'] in ('alley','stair','stair_road') or r['geometry'].length<12:continue
 a,b=list(r['geometry'].coords)[0],list(r['geometry'].coords)[-1];za,zb=z(a),z(b)
 if abs(za-zb)<.35:continue
 if za<zb:a,b=b,a;za,zb=zb,za;g=LineString(list(r['geometry'].coords)[::-1])
 else:g=r['geometry']
 drains.append(dict(id=f'DR{i:04}',geometry=g,kind='storm_lateral_candidate',invert_start_m=round(za-1,2),invert_end_m=round(zb-1,2),source='proposal',verified=False))
for id,kind,pts in [('SUP_W','supply',[(362,66),(343,140),(323,220),(283,290),(266,373),(304,480),(385,545),T((184,291)),T((152,568))]),('SUP_E','supply',[(362,66),(389,136),(460,205),(504,228),(580,264),(572,345),(549,460),(555,540),T((420,296)),T((447,531))]),('RET_W','return',[T((152,568)),T((184,291)),(390,551),(316,495),(266,373)]),('RET_E','return',[T((447,531)),T((365,525)),T((401,623)),(527,776),(548,805)]),('OVERFLOW','overflow',[(266,373),(323,435),(370,530),(395,618),(380,711),(361,814),(391,838)]),('COL_E','storm_collector',[(770,321),(754,439),(739,548),(725,640),(685,727),(645,790),(623,842)]),('COL_W','storm_collector',[(175,338),(194,457),(250,552),(282,655),(330,750),(361,814),(391,838)])]:pipes.append(dict(id=id,geometry=LineString(pts),kind=kind,source='proposal',verified=False))
# semantic data, exact masks generated from shared vector geometry
sem=np.ones((N,N),np.uint8);sem[mask(urban,N)]=3;sem[mask(water,N)]=2;sem[mask(pz,N)]=7;sem[mask(rp,N)]=4;sem[mask(wall,N)]=8
bmask=Image.new('L',(N,N));d=ImageDraw.Draw(bmask)
for b in buildings:draw_geom(d,b['geometry'],255)
sem[np.asarray(bmask)>0]=5;sem[mask(bp,N)]=6;Image.fromarray(sem).save(O/'data'/'semantic_ids.png');np.save(O/'data'/'height_m.npy',h);zmin,zmax=float(h.min()),float(h.max());Image.fromarray(np.round((h-zmin)/(zmax-zmin)*65535).astype(np.uint16)).save(O/'data'/'height_u16.png')
# D8 potential surface flow, no sink filling, structures not included
hc=(h[:-1,:-1]+h[1:,1:]+h[1:,:-1]+h[:-1,1:])/4;best=np.zeros((N,N));flow=np.full((N,N),255,np.uint8);offsets=[(0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1),(-1,0),(-1,1)]
for k,(dy,dx) in enumerate(offsets):
 s=(hc-np.roll(np.roll(hc,-dy,axis=0),-dx,axis=1))/math.hypot(dx,dy);m=(s>best)&(sem!=2)
 if dy>0:m[-dy:]=False
 if dy<0:m[:-dy]=False
 if dx>0:m[:,-dx:]=False
 if dx<0:m[:,-dx:]=False
 best[m]=s[m];flow[m]=k
Image.fromarray(flow).save(O/'data'/'surface_flow_d8.png')
# day/evening schedules: relative pressure on potential walking surfaces, not observed counts
row,col=np.meshgrid(np.arange(N),np.arange(N),indexing='ij');walk=np.isin(sem,[4,6,7]);profiles={'06_00':(.85,.4,.6,.25,.7),'12_00':(.65,1,.85,.7,.9),'18_00':(.55,.8,.6,1,.55),'00_00':(.22,.12,.2,.2,.28)}; hot=[(266,373,55,0),(273,640,63,1),(569,345,60,1),(695,790,66,2),(763,525,48,0),(670,235,50,3),(198,455,58,3),(A[0]-13,A[1]+34,38,4),(T((184,291))[0],T((184,291))[1],34,4),(T((401,623))[0],T((401,623))[1],30,4),(400,700,37,3),(830,649,52,3)];act={}
for t,ws in profiles.items():
 f=np.zeros((N,N),np.float32)
 for x,y,s,k in hot:f+=ws[k]*np.exp(-((col-x)**2+(row-y)**2)/(2*s*s))
 f=np.minimum(f/1.6,1)*walk;act[t]=f;Image.fromarray(np.round(f*255).astype(np.uint8)).save(O/'data'/f'activity_{t}.png')
features=[]
def ft(o,cat):features.append(dict(type='Feature',geometry=mapping(o['geometry']),properties=dict({k:v for k,v in o.items() if k!='geometry'},category=cat)))
for g,cat in [(land,'land'),(sea,'sea'),(canal,'canal'),(core,'canonical_extent'),(wall,'wall')]:ft(dict(id=cat,geometry=g,source='atlas_digitized' if cat in ['wall','canonical_extent'] else 'mixed_proposal'),cat)
for objs,cat in [(roads,'road'),(bridges,'bridge'),(buildings,'building'),(pipes,'hydraulic_network'),(drains,'storm_lateral'),(docks,'pier')]:
 for o in objs:ft(o,cat)
for id,nm,p,r in plazas:ft(dict(id=id,name=nm,geometry=Point(p).buffer(r),source='proposal'),'plaza')
for p in points:p['terrain_z_m']=round(z((p['x'],p['y'])),2);ft(dict(p,geometry=Point(p['x'],p['y'])),'landmark')
(O/'data'/'city_local.geojson').write_text(json.dumps(dict(type='FeatureCollection',name='Meridian local meters (not WGS84)',features=features),ensure_ascii=False),encoding='utf-8');(O/'data'/'landmarks.json').write_text(json.dumps(points,ensure_ascii=False,indent=2),encoding='utf-8')
print('DATA OK',len(buildings),len(roads),len(bridges),len(drains),flush=True)

