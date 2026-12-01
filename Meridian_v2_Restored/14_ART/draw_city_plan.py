"""Reproducible orthographic relief plates. Source is the documented metric city, not image tracing."""
from pathlib import Path
import json
import math
import random
import os
from functools import lru_cache
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter

ART=Path(__file__).resolve().parent
CITY=json.loads((ART.parent/'02_WORLD/city.json').read_bytes())
BS=CITY['buildings'];ST=CITY['streets']
S=3530
X0,Y0,SPAN=30,-80,1650
M=S/SPAN
PW,PH=S+1070,S+440
MX,MY=95,230
INK='#263c39';MUT='#53645b';GOLD='#945932';PAPER='#f0e8d6'
def fnt_path(face):
    win=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    linux=Path('/usr/share/fonts/truetype/dejavu')
    matches={'title':('georgia.ttf','DejaVuSerif.ttf'),'body':('corbel.ttf','DejaVuSans.ttf'),
             'bold':('corbelb.ttf','DejaVuSans-Bold.ttf'),'mono':('consola.ttf','DejaVuSansMono.ttf')}
    return next(p for p in (win/matches[face][0],linux/matches[face][1]) if p.is_file())
@lru_cache(None)
def font(kind,n):return ImageFont.truetype(str(fnt_path(kind)),n)
def txt(d,x,y,t,n=32,c=INK,k='body',anchor=None):
    d.text((x,y),t,fill=c,font=font(k,n),anchor=anchor)
def proj(p):return ((p[0]-X0)*M,(Y0+SPAN-p[1])*M)
def mix(a,b,t):return tuple(round(x*(1-t)+y*t) for x,y in zip(a,b))
def tint(rgb,value):return tuple(int(max(0,min(255,x+value))) for x in rgb)
def line(d,p,col,width): d.line(p,fill=col,width=max(1,int(round(width))),joint='curve')
def poly(d,points,col,edge=None,w=1):
    d.polygon(points,fill=col)
    if edge:line(d,list(points)+[points[0]],edge,w)
def para(quad,u,v):
    a,b,c,e=quad
    return tuple((1-v)*((1-u)*a[i]+u*b[i])+v*((1-u)*e[i]+u*c[i]) for i in (0,1))

def field():
    anchors={tuple(p[:2]):p[2] for st in ST for edge in st['segments'] for p in edge['polyline_xyz']}
    anchors.update({tuple(b['entry_xyz'][:2]):b['base_z_m'] for b in BS})
    pos,heights=np.array(list(anchors)),np.array(list(anchors.values()))
    n=840
    axis=np.linspace(0,SPAN,n)
    x,y=np.meshgrid(X0+axis,Y0+SPAN-axis)
    contour=LinearNDInterpolator(pos,heights)(x,y)
    nearest,idx=cKDTree(pos).query(np.c_[x.ravel(),y.ravel()])
    nearest=nearest.reshape(x.shape);idx=idx.reshape(x.shape)
    slope=(x*.73+y*.69)
    along=pos[:,0]*.73+pos[:,1]*.69
    curve=np.poly1d(np.polyfit(along,heights,2))
    extrap=heights[idx]+curve(slope)-curve(along[idx])
    rng=np.random.default_rng(379)
    low=cv2.resize(rng.normal(0,1,(36,36)),(n,n),interpolation=cv2.INTER_CUBIC)
    extrap+=np.minimum(nearest/120,1)*low*3.2
    terrain=np.clip(np.where(np.isnan(contour),extrap,contour),0,270)
    terrain=gaussian_filter(terrain,.8)
    # Local coast is the exact Q0–Q4 seawall; extensions outside the surveyed wall are visual only.
    quay=[e for e in ST[16]['segments'] if e['a'].startswith('Q') and e['b'].startswith('Q')]
    pts=np.array([quay[0]['polyline_xyz'][0]]+[e['polyline_xyz'][-1] for e in quay])
    cw=(x-y)*.7071068; ch=(x+y)*.7071068
    u=(pts[:,0]-pts[:,1])*.7071068;v=(pts[:,0]+pts[:,1])*.7071068
    coast=np.interp(cw,u[::-1],v[::-1])
    offshore=coast-ch
    return terrain,offshore,x,y

def background(z,ocean):
    # Earth colours follow height, ridge light follows the measured variation of the height field.
    stops=np.array([0,8,26,62,110,168,225,270]);palette=np.array([
       [174,164,129],[186,178,142],[193,181,145],[184,176,139],
       [170,165,131],[179,166,139],[167,158,138],[174,161,142]])
    land=np.stack([np.interp(z,stops,palette[:,c]) for c in range(3)],-1)
    dy,dx=np.gradient(z,SPAN/(z.shape[0]-1));shade=np.clip(24*(dx-dy),-17,19)
    land+=shade[...,None]
    depth=np.clip(ocean/280,0,1)
    sea=np.stack([77-42*depth,121-37*depth,113-34*depth],-1)
    inside=ocean>0
    relief=np.where(inside[:,:,None],sea,land)
    # Isolines at 5 m. A measured street high point remains exact in the source file.
    for field,step,color,mask,w in ((z,5,[113,111,89],~inside,1),(z,25,[94,100,82],~inside,1),
                                    (ocean,23,[105,145,125],inside,1)):
        contour_layer=np.zeros(z.shape,np.uint8)
        for alt in range(step,int(np.max(field))+1,step):
            contours,_=cv2.findContours(np.uint8(field>=alt),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(contour_layer,contours,-1,255,w,cv2.LINE_AA)
        alpha=contour_layer[:,:,None].astype(float)/255*mask[:,:,None]*(.38 if step==5 else .65)
        relief=relief*(1-alpha)+np.array(color)*alpha
    return Image.fromarray(np.uint8(np.clip(relief,0,255))).resize((S,S),Image.Resampling.BICUBIC)

def draw_map(z,sea):
    img=background(z,sea)
    d=ImageDraw.Draw(img)
    rnd=random.Random(1271)
    # Copperplate hachures follow the local downhill vector on open hillsides. Decorative
    # strokes stop clear of street observations and must not be interpreted as surveyed trees.
    pts=[p[:2] for street in ST for edge in street['segments'] for p in edge['polyline_xyz']]
    pts.extend(b['entry_xyz'][:2] for b in BS)
    rnd_points=np.random.default_rng(149).uniform(0,S,(68000,2))
    gap=cKDTree(pts).query(np.c_[X0+rnd_points[:,0]/M,Y0+SPAN-rnd_points[:,1]/M])[0]
    dy,dx=np.gradient(gaussian_filter(z,2))
    for (px,py),clear in zip(rnd_points,gap):
        iy,ix=int(py*len(z)/S),int(px*len(z)/S)
        if sea[iy,ix]>-4 or clear<25:continue
        if math.sin(px*.0017+py*.0007)+math.cos(py*.0022) < -.3 and rnd.random()<.78:continue
        vx,vy=dx[iy,ix],dy[iy,ix];length=math.hypot(vx,vy)
        if length<.025:continue
        reach=rnd.uniform(2,7)*M
        c=img.getpixel((int(px),int(py)))
        line(d,[(px,py),(px-vx/length*reach,py-vy/length*reach)],tint(c,-rnd.randrange(5,15)),1)
    # Wave marks follow the decorative off-shore plate. They are not depth soundings.
    for _ in range(1800):
        x,y=rnd.randrange(S),rnd.randrange(S)
        if sea[y*len(sea)//S,x*len(sea)//S]<6:continue
        w=rnd.randrange(3,15)
        line(d,[(x,y),(x+w*.4,y-1),(x+w,y)],(97,137,123),1)
    # Street profiles, in original road widths. The outer stroke is stone coping.
    for st in ST:
        for e in st['segments']:
            pts=[proj(p) for p in e['polyline_xyz']]
            is_quay=e['type']=='quay';steps=e['type']=='stairs'
            width=e['width_m']*M
            line(d,pts,'#5b6554',width+3)
            line(d,pts,'#cec3a3' if not is_quay else '#baab88',width)
            for a,b in zip(pts,pts[1:]):
                dx,dy=b[0]-a[0],b[1]-a[1];dist=math.hypot(dx,dy)
                if dist<1:continue
                dx/=dist;dy/=dist
                interval=3.1*M if steps else 2.1*M if is_quay else 6.8*M
                for i in range(1,math.ceil(dist/interval)):
                    t=i*interval
                    if t>dist-1:break
                    x=a[0]+t*dx;y=a[1]+t*dy
                    half=width*(.43 if steps or is_quay else .2)
                    line(d,[(x+dy*half,y-dx*half),(x-dy*half,y+dx*half)],'#8d8e73' if steps else '#acaa88',1)
                if e['b'].startswith('PIER'):
                    # The two recorded 12 m piers retain their true width and length.
                    for s in (1,-1):
                        h=width*.42*s
                        line(d,[(a[0]+dy*h,a[1]-dx*h),(b[0]+dy*h,b[1]-dx*h)],'#71684e',2.3)
    rail=['#ac7351','#aa775b','#a37e63','#92755d','#8a725e','#a97852','#b88762']
    roofcolors=[tuple(bytes.fromhex(c[1:])) for c in rail]
    state_sources=0
    # Keep the entire footprint legible even when the v2 shell is damaged.
    for b in BS:
        q=[proj(p) for p in b['footprint_xy']]
        if len(q)!=4:raise ValueError('unsupported roof '+b['id'])
        displaced=[(x+2.8,y+3.5) for x,y in q]
        poly(d,displaced,'#686c56')
    for b in BS:
        q=[proj(p) for p in b['footprint_xy']];rng=random.Random(int(b['id'][1:])*137)
        if math.dist(q[0],q[1])<math.dist(q[1],q[2]):q=[q[1],q[2],q[3],q[0]]
        at=lambda u,v:para(q,u,v)
        col=rng.choice(roofcolors);kind=b['roof_type'];state=b['state']
        if b['kind_ru']=='дворцовый корпус' or kind=='industrial_glass':col=(106,142,121)
        if state=='maintained':col=tint(col,11)
        if state in ('structural_ruin','ruin_pipe_hybrid'):col=mix(col,(138,132,108),.4)
        if kind=='mansard':ridge=[at(.15,.36),at(.85,.36),at(.85,.65),at(.15,.65)]
        else:ridge=[at(.14 if kind=='hip' else 0,.5),at(.86 if kind=='hip' else 1,.5)]
        if len(ridge)==2:
            u,v=ridge
            for face,vv in (([q[0],q[1],v,u],18),([q[3],q[2],v,u],-10),([q[0],q[3],u],-18),([q[1],q[2],v],3)):
                poly(d,face,tint(col,vv))
            line(d,ridge,tint(col,39),1.7)
        else:
            for i,vv in enumerate((18,3,-16,-9)):
                poly(d,[q[i],q[(i+1)%4],ridge[(i+1)%4],ridge[i]],tint(col,vv))
            poly(d,ridge,tint(col,8),tint(col,-10),1)
        # Draw slate courses across the slopes, or glazing bars on industrial roof lights.
        courses=max(2,round(math.dist(q[0],q[3])/(M*2.0)))
        for j in range(1,courses):
            v=j/courses
            line(d,[at(.07,v),at(.93,v)],tint(col,5 if v<.5 else -14),1)
        for j in range(1, min(14,max(2,round(math.dist(q[0],q[1])/(M*2.9))))):
            u=j/max(2,round(math.dist(q[0],q[1])/(M*2.9)))
            if kind=='industrial_glass':line(d,[at(u,.04),at(u,.96)],'#436766',2)
            elif j%2:line(d,[at(u,.15),at(u,.42)],tint(col,6),1)
        if state in ('structural_ruin','ruin_pipe_hybrid'):
            u,v=rng.uniform(.23,.72),rng.uniform(.26,.67)
            hole=[at(u-.12,v),at(u-.05,v-.13),at(u+.08,v-.1),at(u+.11,v+.04),at(u+.01,v+.19)]
            poly(d,hole,'#625e50',tint(col,13),1)
            line(d,[at(u-.1,v+.05),at(u+.08,v-.08)],'#a08d6d',1)
        if state in ('pipe_engulfed','ruin_pipe_hybrid'):
            path=[at(.07,.82),at(.47,.82),at(.47,.68),at(.9,.68)]
            line(d,path,'#4e655a',2.6);line(d,path,'#9ea68a',1)
        pc=at(rng.uniform(.25,.75),.27)
        d.rectangle([pc,(pc[0]+M*1.25,pc[1]+M*1.65)],fill='#675e4d',outline='#b2a17c')
        line(d,q+[q[0]],'#625e50',1)
        state_sources+=b['geometry_source']=='source_card'
    assert state_sources==81
    return img

def scale(d,x,y,meters=100):
    length=int(meters*M);txt(d,x,y-48,'0',23,k='mono');txt(d,x+length,y-48,f'{meters} м',23,k='mono',anchor='rt')
    d.rectangle((x,y,x+length,y+9),fill=INK);d.rectangle((x+length//2,y+1,x+length-1,y+8),fill=PAPER)
def marker(d,world,key):
    x,y=proj(world);r=19
    d.ellipse((x-r,y-r,x+r,y+r),fill='#efe7cb',outline='#4e5949',width=3)
    txt(d,x,y,key,24,'#334c43','bold','mm')
def shared_header(page,title,subtitle):
    d=ImageDraw.Draw(page)
    txt(d,94,40,'М Е Р И Д И А Н    /    А Т Л А С   Г О Р О Д А',32,GOLD,'bold')
    txt(d,88,85,title,88,INK,'title')
    txt(d,PW-98,116,subtitle,31,MUT,'mono','ra')
    line(d,[(94,199),(PW-94,199)],'#6c7664',3)
    return d

def main_plate():
    z,sea,*_=field();im=draw_map(z,sea);md=ImageDraw.Draw(im)
    anchors=[('A','B00915','Дворцовый корпус'),('Б','B00050','Крытый рынок'),('В','B00138','Насосная'),
             ('Г','PIER0','Южный пирс'),('Д','PIER1','Западный пирс')]
    for key,id,label in anchors:
        row=next((b for b in BS if b['id']==id),None)
        p=row['entry_xyz'] if row else next(e['polyline_xyz'][-1] for e in ST[16]['segments'] if e['b']==id)
        marker(md,p,key)
    for st in [ST[i] for i in (0,1,4,6,8,11,15,16)]:
        segs=st['segments'];e=segs[len(segs)//2 if st['id']!='S017' else 1]
        px,py=proj(e['polyline_xyz'][0]);cx,cy=px-46,py-29
        line(md,[(cx+28,cy+11),(px,py)],'#4f5c51',1.8)
        md.rounded_rectangle((cx-33,cy-14,cx+33,cy+14),radius=4,fill='#e8dec0',outline='#7a7f68')
        txt(md,cx,cy,st['id'],20,'#605349','mono','mm')
    page=Image.new('RGB',(PW,PH),PAPER);d=shared_header(page,'Каменный склон','ТЕХНИЧЕСКАЯ РЕКОНСТРУКЦИЯ  /  I')
    page.paste(im,(MX,MY));d.rectangle((MX,MY,MX+S,MY+S),outline=INK,width=3)
    # The source coordinate system reports north along positive Y.
    for n in range(200,1601,200):
        x=MX+proj((n,0))[0];y=MY+proj((0,n))[1]
        if MY<y<MY+S:
            line(d,[(MX-8,y),(MX+7,y)],INK,2);txt(d,MX-13,y,str(n),18,MUT,'mono','rm')
        if MX<x<MX+S:line(d,[(x,MY+S-7),(x,MY+S+7)],INK,2);txt(d,x,MY+S+14,str(n),20,MUT,'mono','mt')
    ax=MX+S+65
    txt(d,ax,MY+26,'От моря',64,INK,'title');txt(d,ax,MY+104,'к дворцу',64,INK,'title')
    txt(d,ax,MY+240,'ВИД СТРОГО СВЕРХУ',30,GOLD,'bold')
    for i,t in enumerate(('Внизу склон упирается в гавань.','Две деревянные пристани выходят','за каменную причальную стенку.','Выше на склоне лестницы','пересекают торговые улицы','и ведут к дворцовой дороге.')):
        txt(d,ax,MY+307+50*i,t,36)
    line(d,[(ax,MY+675),(PW-95,MY+675)],'#9c9e87',2)
    txt(d,ax,MY+722,'Ориентиры',56,INK,'title')
    for i,(key,id,label) in enumerate(anchors):
        yy=MY+846+i*107
        d.ellipse((ax,yy-5,ax+44,yy+39),outline=INK,width=2);txt(d,ax+22,yy+18,key,29,INK,'bold','mm')
        txt(d,ax+67,yy-8,label,39);txt(d,ax+69,yy+40,id,23,MUT,'mono')
    line(d,[(ax,MY+1447),(PW-95,MY+1447)],'#9c9e87',2)
    txt(d,ax,MY+1501,'Уличный слой',50,INK,'title')
    rows=[('S001','Морская набережная'),('S002','Улица Нижнего шлюза'),('S005','Медная улица'),('S007','Верхняя Торговая'),
          ('S009','Дворцовая дорога'),('S012','Лестница Мастеровых'),('S016','Обходная возовая дорога'),('S017','Нижняя причальная')]
    for i,(code,name) in enumerate(rows):
        y=MY+1610+i*73;txt(d,ax,y,code,27,GOLD,'mono');txt(d,ax+131,y-6,name,33)
    line(d,[(ax,MY+2260),(PW-95,MY+2260)],'#9c9e87',2)
    txt(d,ax,MY+2320,'Что уцелело',52,INK,'title')
    for i,t in enumerate(('1 111 контуров в реестре v2.','У 81 корпуса уцелела исходная','геометрия. Ещё 1 030 контуров','восстановлены по исходным','адресам и метрической схеме.','Высоты сняты с точек улиц.','Детали кровель и продолжение','берега за пределами набережной','нарисованы для этого листа.')):
        txt(d,ax,MY+2420+i*51,t,34)
    compass_y=MY+3120
    line(d,[(ax+54,compass_y+187),(ax+54,compass_y+28)],INK,4)
    poly(d,[(ax+54,compass_y+13),(ax+30,compass_y+85),(ax+54,compass_y+66)],INK)
    poly(d,[(ax+54,compass_y+13),(ax+78,compass_y+85),(ax+54,compass_y+66)],'#a59a7b',INK,1)
    txt(d,ax+54,compass_y-9,'С',32,INK,'bold','mb');scale(d,ax+172,compass_y+139)
    txt(d,94,PH-105,'Метрическая модель v2  /  X — восток, Y — север  /  метры',28,MUT,'mono')
    txt(d,PW-94,PH-105,'ГОРОД И ГАВАНЬ   ·   ЛИСТ 01',27,GOLD,'bold','ra')
    page.save(ART/'stone-slope-metric-plan.png',dpi=(300,300),optimize=False)
    return z,sea

def profile(st):
    # Recover the ordered S012 street centreline from connectivity, including split segments.
    adj={}; pos={}
    for e in st['segments']:
        a=e['a'];b=e['b'];adj.setdefault(a,[]).append((b,e));adj.setdefault(b,[]).append((a,e))
        pos[a]=e['polyline_xyz'][0];pos[b]=e['polyline_xyz'][-1]
    ends=[n for n,v in adj.items() if len(v)==1]
    assert len(ends)==2
    node=min(ends,key=lambda n:pos[n][2]);last=None;pts=[pos[node]]
    while True:
        nxt=[(v,e) for v,e in adj[node] if v!=last]
        if not nxt: break
        assert len(nxt)==1
        v,e=nxt[0];p=e['polyline_xyz'];pts.extend((p if e['a']==node else list(reversed(p)))[1:])
        last,node=node,v
    d=[0.]
    for a,b in zip(pts,pts[1:]):d.append(d[-1]+math.dist(a,b))
    return np.array(d),np.array(pts)[:,2]

def supplement(z,sea):
    page=Image.new('RGB',(3200,2340),PAPER);d=ImageDraw.Draw(page)
    txt(d,90,70,'М Е Р И Д И А Н    /    П Р И Л О Ж Е Н И Е   К   П Л А Н У',28,GOLD,'bold')
    txt(d,85,130,'Как читать склон',90,INK,'title');txt(d,3110,171,'ТЕХНИЧЕСКАЯ РЕКОНСТРУКЦИЯ  /  II',28,MUT,'mono','ra')
    line(d,[(90,280),(3110,280)],INK,3)
    x0,y0,w,h=165,480,1850,700
    dist,height=profile(ST[11])
    txt(d,90,335,'Лестница Мастеровых · S012',54,INK,'title')
    coords=lambda a,b:(x0+a/dist[-1]*w,y0+h-b/180*h)
    for alt in (0,30,60,90,120,150,180):
        y=coords(0,alt)[1];line(d,[(x0,y),(x0+w,y)],'#aba98f',2);txt(d,x0-13,y,f'{alt}',26,MUT,'mono','rm')
    out=[coords(a,b) for a,b in zip(dist,height)]
    poly(d,[(x0,y0+h)]+out+[(x0+w,y0+h)],'#a6b19c');line(d,out,'#3f685b',6)
    for meters in range(0,int(dist[-1])+1,200):
        x=coords(meters,0)[0];line(d,[(x,y0+h),(x,y0+h+10)],INK,2);txt(d,x,y0+h+17,str(meters),23,MUT,'mono','mt')
    begin=f'{height[0]:.1f}'.replace('.',',');end=f'{height[-1]:.1f}'.replace('.',',')
    txt(d,x0,1275,f'Расстояние по линии подъёма {dist[-1]:.0f} м. Начало {begin} м, конец {end} м.',32)
    txt(d,x0,1344,'Вертикальный масштаб увеличен для чтения переломов рельефа.',29,MUT)
    txt(d,2170,336,'Высоты, м',54,INK,'title')
    for i,value in enumerate((0,25,50,75,100,125,150,175,200)):
        color=mix((192,179,143),(147,143,119),i/8)
        y=449+i*58;d.rectangle((2175,y,2298,y+41),fill=color);txt(d,2323,y-1,str(value),31)
    txt(d,2170,1045,'Тонкая горизонталь — 5 м.',30);txt(d,2170,1098,'Усиленная — 25 м.',30)
    txt(d,2170,1184,'Узлы улиц измерены в v2.',30);txt(d,2170,1237,'Участки между ними',30);txt(d,2170,1290,'получены интерполяцией.',30)
    line(d,[(90,1470),(3110,1470)],'#9c9e87',2);txt(d,90,1520,'Условные обозначения',55,INK,'title')
    for i,(asset,color,notes) in enumerate([
      ('Жилой корпус','#ba8a61','Светлый скат и полоса конька.'),('Нарушенная кровля','#786e56','Пролом открывает стропила.'),
      ('Трубный контур','#708775','Ломаная линия проходит по скату.'),('Гидротехника','#548478','Вода, медь и портовые сооружения.')]):
        x=95+(i%2)*1530;y=1645+(i//2)*178
        d.rectangle((x,y,x+110,y+70),fill=color,outline=INK,width=2)
        if i==0:line(d,[(x+8,y+45),(x+102,y+23)],'#ead0a4',3)
        if i==1:poly(d,[(x+20,y+44),(x+48,y+18),(x+80,y+30),(x+60,y+53)],'#474c44')
        if i==2:line(d,[(x+7,y+48),(x+50,y+48),(x+50,y+29),(x+103,y+29)],'#c5bea0',4)
        if i==3:
            for v in (14,30,46):line(d,[(x+8,y+v),(x+44,y+v-3),(x+85,y+v+2)],'#a6bd9f',2)
        txt(d,x+145,y-7,asset,38,k='bold');txt(d,x+145,y+54,notes,31,MUT)
    txt(d,90,2100,'Координаты двух пирсов и их ширина 12 м сохранились в рёбрах E02022 и E02023 улицы S017.',31)
    txt(d,90,2162,'Перенос контуров с иллюстрации на метрическую основу остаётся отдельной задачей регистрации.',31,MUT)
    page.save(ART/'stone-slope-relief-key.png',dpi=(300,300))

if __name__=='__main__':
    supplement(*main_plate())
