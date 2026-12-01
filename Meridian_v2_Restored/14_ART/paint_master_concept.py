"""Procedural nadir painting for published art brief 481. No input image pixels."""

import json
import math
import random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFilter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
N=3072
R=random.Random(48101)
NR=np.random.default_rng(48101)
nodes=json.loads((ROOT/"Original/Extracted/граф.json").read_bytes())["nodes"]
TAU=math.tau


def proj(p):
    x,y=p[:2]
    # Local broadening and bends are for the art plate only.
    X=x+(x-y)*.30+44+23*math.sin(y/132)+14*math.cos((x+y)/107)
    Y=y+(y-x)*.30+136+19*math.sin(x/122)+12*math.cos((x+y)/150)
    return (N*X/1740,N*(1-Y/1790))


def node(k):return proj(nodes[k]["xyz"])


def lerp(a,b,t):return tuple(x+(y-x)*t for x,y in zip(a,b))
def add(a,b):return a[0]+b[0],a[1]+b[1]
def mul(a,t):return a[0]*t,a[1]*t
def jitter(x,a):return x+R.uniform(-a,a)
def mid(a,b):return lerp(a,b,.5)
def center(poly):return tuple(sum(p[i] for p in poly)/len(poly) for i in (0,1))
def tone(color,amount):return tuple(max(0,min(255,round(v+amount))) for v in color)
def length(a,b):return math.dist(a,b)
def unit(a,b):
    m=max(.01,length(a,b))
    return ((b[0]-a[0])/m,(b[1]-a[1])/m)
def uvpoly(p,u,v):return lerp(lerp(p[0],p[1],u),lerp(p[3],p[2],u),v)
def patch(p,l,t,r,b):return [uvpoly(p,u,v) for u,v in ((l,t),(r,t),(r,b),(l,b))]
def inside(p,t):return [lerp(v,center(p),t) for v in p]


def field(n,k):
    return cv2.resize(NR.uniform(-1,1,(k,k)).astype("f"),(n,n),interpolation=cv2.INTER_CUBIC)


def terrain():
    n=1536
    y,x=np.mgrid[0:n,0:n].astype("f")/n
    s=x+1-y;t=(1-y)-x
    quay=sorted([((1-p[1]/N)-p[0]/N,(1-p[1]/N)+p[0]/N) for p in [node(f"Q{i}") for i in range(5)]])
    cx=np.array([q[0] for q in quay]);cy=np.array([q[1] for q in quay])
    coast=np.interp(t,cx,cy).astype("f")
    out=np.maximum(np.maximum(cx[0]-t,t-cx[-1]),0)
    coast+=np.minimum(out, .35)*(.65*np.sin(t*18)+.34*np.cos(t*37))+.0035*np.cos(t*47)
    dist=s-coast
    wave=field(n,28);wide=field(n,9);rock=field(n,66);small=field(n,195);micro=field(n,460)
    ridges=14*np.abs(np.sin((x*1.2+y*.68)*96+rock*1.7+wide*5))
    mass=np.maximum(0,dist)*90+45*np.maximum(0,s-1.17)**1.5
    scarp=np.clip((s-.39)*2.1,0,1)*np.clip((np.abs(t+.015)-.15)*3+.32,0,1)
    terrace_phase=(mass+18*wide+7*wave)/4.5
    benches=(terrace_phase+.37*np.sin(6.283*terrace_phase))*4.5
    z=(mass*.48+benches*.52+(18*wide+7*wave+ridges+3.4*rock+small*1.9)*scarp)
    gy,gx=np.gradient(z)
    shade=np.clip(-gx*13-gy*21,-55,39)
    outcrop=np.clip(.12+np.abs(gy+gx*.65)*.48+rock*.20+wave*.16,0,1)
    green=np.stack((90+wide*14+15*small,95+wide*13+14*small,64+wide*9+9*small),axis=-1)
    stone=np.stack((139+wave*16+small*10,126+wave*13+small*8,99+wave*10+small*7),axis=-1)
    land=green*(1-outcrop[...,None])+stone*outcrop[...,None]
    land+= (shade+rock*6+micro*5)[...,None]
    sh=np.clip(1+dist*8,0,1);ripple=np.cos((y*1.2+x*.17)*1510+small*2.1+wave*5)
    water=np.stack((29+sh*10+wave*3,60+sh*20+wave*4,59+sh*14+wave*3),axis=-1)
    water+=(small*1.8+micro*.85+np.maximum(0,ripple)**5*(sh*3.5+2))[...,None]
    foam=np.exp(-np.abs(dist+.003)*440)*(8+7*small)+np.exp(-np.abs(dist+.010)*500)*5
    water+=foam[...,None]
    rgba=np.where((dist>=0)[...,None],land,water)
    return Image.fromarray(cv2.resize(np.uint8(np.clip(rgba,0,255)),(N,N),interpolation=cv2.INTER_CUBIC)),dist


def cell_point(r,c):
    ri=max(0,min(7,math.floor(r)));ci=max(0,min(4,math.floor(c)))
    u=c-ci;v=r-ri
    corners=[nodes[f"N{rr:02}_{cc:02}"]["xyz"] for rr,cc in [(ri,ci),(ri,ci+1),(ri+1,ci+1),(ri+1,ci)]]
    p=uvpoly(corners,u,v)
    # Warp the long runs between junctions, continuous across adjoining plots.
    p=(p[0]+12*math.sin(c*math.pi)*math.sin(.55*r+ci*.71)+8*math.sin(r*math.pi)*math.cos(c+.5*ri),
       p[1]+11*math.sin(r*math.pi)*math.sin(.8*c+ri*.88)+7*math.sin(c*math.pi)*math.cos(r+ci))
    return proj(p)


def curved_edge(start,end,segments=24):
    return [cell_point(*lerp(start,end,j/segments)) for j in range(segments+1)]


def outline(r,c,pad=.04):
    a=(r+pad,c+pad);b=(r+pad,c+1-pad);e=(r+1-pad,c+pad);f=(r+1-pad,c+1-pad)
    return curved_edge(a,b)+curved_edge(b,f)+curved_edge(f,e)+curved_edge(e,a)


def tree(d,x,y,r,seed):
    g=random.Random(seed);r=float(r)
    def oval(px,py,w,h,color):d.ellipse((px-w,py-h,px+w,py+h),fill=color)
    oval(x+r*.25,y+r*.44,r*1.05,r*.86,(55,61,45))
    base=(g.randrange(68,93),g.randrange(77,96),g.randrange(50,65))
    for j in range(max(10,int(r*1.8))):
        az=g.random()*TAU;rr=r*math.sqrt(g.random())*.76
        px=x+rr*math.cos(az);py=y+rr*math.sin(az)
        size=r*g.uniform(.22,.47);light=(-.6*(px-x)-.9*(py-y))/r*18+g.uniform(-8,9)
        oval(px,py,size,size*.88,tone(base,light))
    for j in range(int(r*1.7)):
        az=g.random()*TAU;rr=r*math.sqrt(g.random())*.86
        px=x+rr*math.cos(az);py=y+rr*math.sin(az)
        if px-x+(py-y)*1.4<r*.5:oval(px,py,.8,.7,tone(base,g.uniform(9,23)))


ROOFS=[(89,94,90),(104,106,96),(110,107,99),(101,97,92),(122,103,83),(119,97,83),(100,101,99),(109,114,110),(94,97,92),(106,85,71),(111,119,104),(85,94,89)]


def architecture(d,p,material=None,important=False,variant=0):
    a,b,c,e=p;w=length(a,b);depth=length(a,e)
    if w<4 or depth<3:return
    base=material or R.choice(ROOFS);copper=bool(material) or R.random()<.14
    if not material and copper:base=R.choice([(99,132,117),(100,122,108),(121,128,109),(102,115,102)])
    ridge=R.uniform(.43,.57);r0=lerp(a,e,ridge);r1=lerp(b,c,ridge)
    # Small eave projection and a narrow limestone cornice catch the diffuse key.
    d.polygon([add(x,(2.2,3.2)) for x in p],fill=(52,48,40))
    d.polygon(p,fill=(64,61,52));inner=inside(p,.042)
    a,b,c,e=inner;r0=lerp(a,e,ridge);r1=lerp(b,c,ridge)
    up=unit(a,e);illum=(-up[0]*.56-up[1]*.82)*21
    near=tone(base,illum+5);far=tone(base,-illum-4)
    d.polygon([a,b,r1,r0],fill=near);d.polygon([r0,r1,c,e],fill=far)
    for side,aa,bb,cc,ee,col in [(0,a,b,r1,r0,near),(1,c,e,r0,r1,far)]:
        face=[aa,bb,cc,ee]
        courses=max(2,round(length(aa,ee)/(3.4 if copper else 2.6)))
        ntiles=max(2,round(length(aa,bb)/(5.6 if copper else 3.05)))
        if copper:
            for j in range(1,ntiles):
                a1=uvpoly(face,j/ntiles,0);a2=uvpoly(face,j/ntiles,1)
                d.line([a1,a2],fill=tone(col,-13));d.line([add(a1,(.9,0)),add(a2,(.9,0))],fill=tone(col,8))
        for row in range(1,courses+1):
            v=row/courses
            d.line([uvpoly(face,0,v),uvpoly(face,1,v)],fill=tone(col,R.uniform(-13,-6)),width=1)
            if not copper:
                for j in range(ntiles):
                    u=(j+(row%2)*.5+.2)/ntiles
                    if 0<u<1:
                        pt=uvpoly(face,u,v-.5/courses);end=uvpoly(face,u,v)
                        d.line([pt,end],fill=tone(col,R.uniform(-14,6)))
                        if R.random()<.42:d.point(add(pt,(1,0)),fill=tone(col,R.uniform(4,20)))
    if variant%4==0:
        # Hipped end facets share a ridge set back from both party walls.
        s0=lerp(r0,r1,.17);s1=lerp(r1,r0,.17)
        for ss,tri in [(s0,[a,e,s0]),(s1,[b,c,s1])]:
            d.polygon(tri,fill=tone(base,3 if ss==s0 else -10))
            for i in range(1,6):d.line((lerp(tri[0],ss,i/6),lerp(tri[1],ss,i/6)),fill=tone(base,-5))
        r0,r1=s0,s1
    d.line([r0,r1],fill=tone(base,-20),width=3 if important else 2);d.line([add(r0,(-.5,-.8)),add(r1,(-.5,-.8))],fill=tone(base,24))
    d.line([a,b],fill=tone(base,21));d.line([c,e],fill=tone(base,-24))
    for j in range(1 if w<24 else R.randint(1,3)):
        pos=uvpoly(inner,R.uniform(.15,.86),R.choice((.19,.72,.85)));x,y=pos
        size=R.uniform(1.45,2.9)*(1.25 if important else 1)
        d.rectangle((x-size+2,y-size+3,x+size+3,y+size+3),fill=tone(base,-23))
        d.rectangle((x-size,y-size,x+size,y+size*1.28),fill=(82,66,54),outline=(52,52,44))
        d.line([(x-size,y-size),(x+size,y-size)],fill=(177,153,121))
        d.point((x,y),fill=(40,40,35))
    if w>22 and R.random()<.65:
        for u in [.29,.68][:R.randint(1,2)]:
            dorm=patch(inner,u-.07,.05,u+.07,.29)
            d.polygon(dorm,fill=tone(base,-24)); d.line([dorm[0],mid(dorm[2],dorm[3]),dorm[1]],fill=tone(base,23))
    if important:
        for side in range(4):
            p0,p1=inner[side],inner[(side+1)%4]
            for i in range(1,max(2,int(length(p0,p1)/5))):
                pos=lerp(p0,p1,i/max(2,int(length(p0,p1)/5)));d.point(pos,fill=(198,187,159))


def main():
    im,coast=terrain();d=ImageDraw.Draw(im)
    citymask=Image.new("L",(N,N));maskdraw=ImageDraw.Draw(citymask)
    palace=node("PAL_GATE")
    for rr in range(8):
        for cc in range(5):maskdraw.polygon(outline(rr,cc,-.045),fill=255)
    maskdraw.ellipse((palace[0]-215,palace[1]-300,palace[0]+245,palace[1]+70),fill=255)
    # Stone agricultural terraces and walled hillside gardens outside the outer streets.
    for flank in [-1,1]:
        for k in range(9):
            ec=(-.12-k*.10 if flank<0 else 5.12+k*.10)
            rr=R.uniform(.05,1.05);end=R.uniform(5.85,8.12)
            line=curved_edge((rr,ec),(end,ec),130)
            d.line([add(p,(1,3)) for p in line],fill=(70,70,51),width=3);d.line(line,fill=(149,139,105),width=2)
            for j in range(1,len(line),5):
                if R.random()<.5:d.line([line[j-1],line[j]],fill=(126,118,90))
    for _ in range(100):
        rr=R.uniform(1.1,7.9);cc=R.choice([R.uniform(-.80,-.2),R.uniform(5.2,5.8)])
        q=[cell_point(rr,cc),cell_point(rr+.12,cc),cell_point(rr+.12,cc+.09),cell_point(rr,cc+.09)]
        d.polygon(q,fill=R.choice([(99,99,67),(114,106,75),(111,109,74),(95,99,67)]),outline=(136,129,96))
        for j in range(1,8):d.line([lerp(q[0],q[1],j/8),lerp(q[3],q[2],j/8)],fill=(77,86,58),width=1)
    # Natural clusters follow moist gullies. Tree crowns vary in size and foliage hue.
    mask=np.asarray(citymask)
    clusters=[(R.uniform(0,N),R.uniform(0,N),R.uniform(50,270)) for _ in range(165)]
    forest=[]
    for x,y,r in clusters:
        for _ in range(R.randint(30,75)):
            px=x+R.gauss(0,r*.62);py=y+R.gauss(0,r*.51)
            if 0<=px<N and 0<=py<N and not mask[int(py),int(px)] and coast[int(py/2),int(px/2)]>.018:
                forest.append((px,py,R.uniform(3.0,12.8),R.randrange(1<<31)))
    for x,y,r,sd in sorted(forest,key=lambda q:q[1]):tree(d,x,y,r,sd)
    houses=[];yards=[];streets=[]
    # Attach the frontage of each house to a bowed street run. The deep parcel holds a rear wing or workshop.
    for rr in range(8):
        for cc in range(5):
            bound=outline(rr,cc,.022)
            soil=R.choice([(130,120,96),(133,123,99),(121,112,91),(138,127,102)])
            d.polygon(bound,fill=soil,outline=(90,82,65))
            for _ in range(320):
                px,py=cell_point(rr+R.uniform(.04,.96),cc+R.uniform(.04,.96))
                v=R.uniform(-18,15);d.line([(px,py),(px+R.uniform(.3,2),py)],fill=tone(soil,v))
            for k in range(4):
                def plot(t,inner):
                    u=.035+.93*t
                    # An inset away from each street leaves the stone gutter and foot passage continuous.
                    if k==0:return cell_point(rr+inner,cc+u)
                    if k==1:return cell_point(rr+u,cc+1-inner)
                    if k==2:return cell_point(rr+1-inner,cc+1-u)
                    return cell_point(rr+1-u,cc+inner)
                n=max(3,round(length(plot(.05,.05),plot(.95,.05))/R.uniform(22,29)))
                t0=.09 if k%2 else .015
                tail=.91 if k%2 else .985
                spans=[R.uniform(.65,1.42) for _ in range(n)];scale=(tail-t0)/sum(spans)
                for bi,sw in enumerate(spans):
                    lo=t0;hi=lo+sw*scale;t0=hi
                    # Occasional open masonry passage leads straight into the court.
                    if bi==n//2 and (rr+cc+k)%3==1:lo+=min(.017,(hi-lo)*.26)
                    front=.040+R.uniform(-.005,.006);back=R.uniform(.137,.228)
                    if k%2 and (bi==0 or bi==n-1):back=R.uniform(.105,.148)
                    poly=[plot(lo,front),plot(hi-.001,front),plot(hi-.001,back),plot(lo,back)]
                    houses.append((poly,None,False,R.randrange(10)))
                    if R.random()<.49 and bi not in (0,n-1):
                        ext=R.uniform(.045,.095)
                        poly=[plot(lo+.004,back),plot(lo+(hi-lo)*.49,back),plot(lo+(hi-lo)*.49,back+ext),plot(lo+.004,back+ext)]
                        houses.append((poly,None,False,1))
            for j in range(R.randint(5,11)):
                x=R.uniform(.24,.70);y=R.uniform(.25,.69);qw=R.uniform(.042,.11);qh=R.uniform(.035,.095)
                q=[cell_point(rr+r,cc+c) for r,c in [(x,y),(x,y+qw),(x+qh,y+qw),(x+qh,y)]]
                if j%3:
                    houses.append((q,R.choice([(113,112,94),(118,101,78),(99,106,97)]),False,2))
                else:yards.append(q)
            for j in range(2):yards.append([cell_point(rr+.36+j*.10,cc+.38+j*.11),cell_point(rr+.36+j*.10,cc+.5+j*.11),
                cell_point(rr+.43+j*.10,cc+.5+j*.11),cell_point(rr+.43+j*.10,cc+.38+j*.11)])
    for rr in range(9):streets.append((curved_edge((rr,-.01),(rr,5.01),230),[14,12,13,13,12,12,14,13,15][rr],False))
    for cc in range(6):streets.append((curved_edge((-.01,cc),(8.01,cc),270),7,True))
    for path,w,stairs in streets:
        d.line([add(p,(2,3)) for p in path],fill=(80,75,61),width=w+5,joint="curve")
        d.line(path,fill=(163,150,124),width=w+4,joint="curve")
        d.line(path,fill=(126,120,102),width=w,joint="curve")
        for a,b in zip(path,path[1:]):
            tangent=unit(a,b);lat=(-tangent[1],tangent[0])
            if stairs:
                n=max(1,int(length(a,b)/3))
                for j in range(n):
                    p=lerp(a,b,j/n);d.line([add(p,mul(lat,-w*.42)),add(p,mul(lat,w*.42))],fill=(170,158,132))
            else:
                for j in range(5):
                    p=add(lerp(a,b,R.random()),mul(lat,R.uniform(-w*.4,w*.4)));d.line([p,add(p,mul(tangent,1.6))],fill=R.choice([(151,143,118),(110,108,94),(138,131,109)]))
    # Formal yards with narrow washing lines, masonry borders and fruit trees.
    for q in yards:
        d.polygon(q,fill=(104,107,78),outline=(157,145,119))
        for j in range(1,5):d.line([lerp(q[0],q[1],j/5),lerp(q[3],q[2],j/5)],fill=(120,123,83),width=2)
        for j in range(R.randrange(4)):
            p=uvpoly(q,R.random(),R.random());tree(d,*p,R.uniform(2.4,5.0),R.randrange(1<<31))
        if R.random()<.3:
            a,b=lerp(q[0],q[3],.24),lerp(q[1],q[2],.36);d.line([a,b],fill=(80,75,58))
            for j in range(1,5):
                p=lerp(a,b,j/5);d.rectangle((p[0],p[1],p[0]+2,p[1]+2),fill=(189,178,151))
    # Cast roof mass shadows onto the yards before any roof colour is applied.
    shadows=Image.new("L",(N,N));sd=ImageDraw.Draw(shadows)
    for q,_,_,_ in houses:
        shift=R.uniform(2.5,7.5);sd.polygon([add(x,(shift*.55,shift)) for x in q],fill=105)
    shadows=shadows.filter(ImageFilter.GaussianBlur(2.4)); im=Image.composite(Image.new("RGB",(N,N),(56,55,45)),im,shadows)
    d=ImageDraw.Draw(im)
    for q,mat,imp,var in houses:architecture(d,q,mat,imp,var)
    engineering(d)
    harbour(d)
    citadel(d)
    arr=np.asarray(im).copy().astype(np.float32)
    # Paper-like grain, slate mottling and light pooling are applied after the material pass.
    paper=cv2.resize(field(1024,174),(N,N),interpolation=cv2.INTER_CUBIC)*2.1
    grain=NR.normal(0,1.8,(N,N)).astype("f")+paper
    arr+=grain[...,None];arr=np.clip(arr,0,255).astype("uint8")
    Image.fromarray(arr).save(HERE/"master-concept-reconstructed.png",compress_level=7)
    print("Saved master-concept-reconstructed.png",len(houses),"roof elements",len(forest),"forest trees",flush=True)


def local(origin,angle):
    co,si=math.cos(angle),math.sin(angle)
    return lambda x,y:(origin[0]+co*x-si*y,origin[1]+si*x+co*y)


def quadr(p,x,y,w,h):return [p(x,y),p(x+w,y),p(x+w,y+h),p(x,y+h)]


def glassroof(d,poly):
    architecture(d,poly,(106,128,115),True,2)
    for i in range(1,14):d.line([uvpoly(poly,i/14,.03),uvpoly(poly,i/14,.97)],fill=(72,79,68),width=2)
    for j in range(1,6):d.line([uvpoly(poly,.01,j/6),uvpoly(poly,.99,j/6)],fill=(170,178,155))
    d.line([uvpoly(poly,0,.5),uvpoly(poly,1,.5)],fill=(190,179,148),width=2)


def engineering(d):
    for rr,cc in [(1,.48),(2.47,1.49),(4.51,2.42),(.47,3.52),(6.52,3.45)]:
        org=cell_point(rr,cc);target=cell_point(rr,cc+.08);ang=math.atan2(target[1]-org[1],target[0]-org[0])
        p=local(org,ang);w=R.uniform(25,45);h=R.uniform(10,19)
        d.polygon(quadr(p,-w-3,-h-3,w*2+6,2*h+6),fill=(150,144,119),outline=(88,84,68))
        for j in range(2):
            q=quadr(p,-w+j*(w+.9),-h,w-2,2*h);d.polygon(q,fill=(65,102,93),outline=(48,76,69))
            for i in range(int(w)):
                u=R.random();v=R.random();d.line([uvpoly(q,u,v),uvpoly(q,min(1,u+R.random()*.23),v)],fill=(83,119,104))
        for j in [-.52,.55]:
            a=p(w*j,-h-4);b=p(w*j,h+4);d.line([a,b],fill=(79,72,56),width=3)
            for i in range(7):d.point(lerp(a,b,i/6),fill=(176,149,100))
        glassroof(d,quadr(p,-w-5,h+6,w*1.5,11))
        pipe=[p(-w-12,h+8),p(-w-7,h+8),p(-w-7,-h-8),p(w+15,-h-8),p(w+15,h+4)]
        d.line([add(q,(1.5,2)) for q in pipe],fill=(75,70,53),width=5,joint="curve")
        d.line(pipe,fill=(113,123,91),width=3,joint="curve")
        for i in range(5):
            a=lerp(pipe[2],pipe[3],(i+.5)/5);d.ellipse((a[0]-1.4,a[1]-1.4,a[0]+1.4,a[1]+1.4),fill=(181,141,86))


def boat(d,pos,angle,scale,steam):
    p=local(pos,angle)
    def hull(w,l):
        return [p(x*scale,y*scale) for x,y in [(-l*.49,0),(-l*.38,-w*.32),(-l*.2,-w*.49),(l*.29,-w*.48),(l*.46,-w*.27),(l*.53,0),(l*.41,w*.29),(l*.23,w*.46),(-l*.24,w*.48),(-l*.4,w*.30)]]
    d.polygon([add(q,(2,3)) for q in hull(15,52)],fill=(39,60,55))
    d.polygon(hull(14.5,53),fill=(45,49,44),outline=(114,122,102))
    d.polygon(hull(11.8,48),fill=(141,121,88),outline=(93,82,63))
    for i in range(-14,15,3):d.line([p(i*scale,-4*scale),p(i*scale,4*scale)],fill=(110,96,73))
    if steam:
        q=[p(x*scale,y*scale) for x,y in [(-10,-4),(8,-4),(8,4),(-10,4)]]
        d.polygon(q,fill=(172,166,145),outline=(93,94,80))
        x,y=p(5*scale,0);d.ellipse((x-2*scale,y-2*scale,x+2*scale,y+2*scale),fill=(57,58,51),outline=(130,92,62))
    else:
        d.line([p(-8*scale,-4*scale),p(14*scale,4*scale)],fill=(180,163,128),width=max(1,round(scale)))
        d.line([p(4*scale,0),p(-21*scale,0)],fill=(72,69,53))
    for i in (18,-18):
        x,y=p(i*scale,0);d.ellipse((x-scale,y-scale,x+scale,y+scale),fill=(84,85,68))


def harbour(d):
    quay=[node(f"Q{i}") for i in range(5)]
    for a,b in zip(quay,quay[1:]):
        direction=unit(a,b);land=(-direction[1],direction[0]);L=length(a,b)
        # Top face of the old quay sits on courses of wet basalt.
        poly=[add(a,mul(land,-7)),add(b,mul(land,-7)),add(b,mul(land,32)),add(a,mul(land,32))]
        d.polygon(poly,fill=(126,118,98),outline=(69,75,63))
        for off in [-6,-3,1,15,31]:
            d.line([add(a,mul(land,off)),add(b,mul(land,off))],fill=(164,151,119) if off>0 else (83,92,78),width=2)
        for i in range(0,int(L),5):
            q=add(a,mul(direction,i));offset=(i%3)*1.3;d.line([add(q,mul(land,-6)),add(q,mul(land,offset))],fill=(63,73,63))
        for i in range(1,round(L/70)):
            q=lerp(a,b,i/round(L/70));p=local(q,math.atan2(direction[1],direction[0]))
            if i%3:
                architecture(d,quadr(p,-17,11,35,16),R.choice([(118,109,90),(99,111,101)]),False,2)
            else:
                for j in range(4):
                    xx=j%2*7;yy=j//2*6;d.polygon(quadr(p,xx,yy+12,6,5),fill=(125,101,69),outline=(86,75,56))
                x,y=p(0,3);d.ellipse((x-3,y-3,x+3,y+3),fill=(67,72,60),outline=(157,145,115))
                d.line([p(0,3),p(-12,-8),p(-1,4)],fill=(133,117,80),width=2)
    for qi,pi in [(1,0),(3,1)]:
        a=quay[qi];b=node(f"PIER{pi}");axis=unit(a,b);side=(-axis[1],axis[0]);L=length(a,b)
        d.line([add(a,(3,2)),add(b,(3,2))],fill=(33,52,48),width=13)
        d.line([a,b],fill=(99,85,64),width=13)
        for k in range(1,int(L),3):
            q=add(a,mul(axis,k));d.line([add(q,mul(side,-6)),add(q,mul(side,6))],fill=R.choice([(131,112,82),(151,129,93),(113,99,75)]))
            if k%4==0:
                for off in [-7,7]:
                    x,y=add(q,mul(side,off));d.ellipse((x-1,y-1,x+1,y+1),fill=(60,64,53))
        for j in range(3):
            q=add(lerp(a,b,.29+.27*j),mul(side,(-1 if j%2 else 1)*17))
            boat(d,q,math.atan2(axis[1],axis[0])+(.04 if j%2 else 3.12),R.uniform(.7,1.05),j%2==0)
    for q,ang,sz in [((N*.21,N*.86),.36,1.05),((N*.14,N*.79),2.38,.76),((N*.28,N*.94),-1.25,1.22)]:
        boat(d,q,ang,sz,sz>.8)


def citadel(d):
    # A single complex with five roofed wings, occupied court and a smaller glasshouse.
    gate=node("PAL_GATE");p=local(add(gate,(68,-132)),math.radians(-23))
    ring=[(-110,-80),(-58,-116),(68,-118),(114,-77),(125,12),(88,100),(-40,115),(-105,64),(-126,-9)]
    def ringpts(f):return [p(x*f,y*f) for x,y in ring]
    for k,col in [(1.38,(89,83,63)),(1.33,(145,132,100)),(1.30,(119,116,87)),(1.18,(160,146,111)),(1.15,(127,127,93)),(1.06,(178,162,130)),(1.03,(125,119,98))]:
        d.polygon(ringpts(k),fill=col)
    for i in range(len(ring)):
        a=ringpts(1.3)[i];b=ringpts(1.3)[(i+1)%len(ring)]
        for j in range(int(length(a,b)/6)):
            xy=lerp(a,b,j/max(1,int(length(a,b)/6)))
            d.line([xy,lerp(xy,p(0,0),.019)],fill=(87,85,64))
    # Arcaded approach and stair flights physically meet the courtyard gate.
    path=[cell_point(7.35,.8),cell_point(7.65,.8),add(gate,(-45,65)),gate,p(62,108),p(61,44),p(49,28)]
    d.line([add(q,(2,4)) for q in path],fill=(93,85,63),width=15,joint="curve")
    d.line(path,fill=(173,155,120),width=12,joint="curve")
    for a,b in zip(path,path[1:]):
        u=unit(a,b);v=(-u[1],u[0]);n=max(1,int(length(a,b)/4))
        for i in range(n):
            q=lerp(a,b,i/n);d.line([add(q,mul(v,-4.6)),add(q,mul(v,4.6))],fill=(133,121,95))
    gardens=[(-98,-68,36,83),(66,-64,32,94),(-51,56,87,26)]
    for x,y,w,h in gardens:
        q=quadr(p,x,y,w,h);d.polygon(q,fill=(105,113,76),outline=(176,158,119))
        for k in range(3):
            u=(k+.5)/3
            for j in range(max(2,int(h/12))):
                pt=uvpoly(q,u,(j+.5)/max(2,int(h/12)));tree(d,*pt,R.uniform(2.5,4.5),R.randrange(1<<31))
    court=quadr(p,-57,-48,114,93);d.polygon(court,fill=(160,149,123),outline=(192,174,142))
    for s in (0,1):
        for i in range(1,13):
            if s:a,b=lerp(court[0],court[1],i/13),lerp(court[3],court[2],i/13)
            else:a,b=lerp(court[0],court[3],i/13),lerp(court[1],court[2],i/13)
            d.line([a,b],fill=(148,139,114))
    wings=[(-77,-70,153,24),(52,-48,25,95),(-75,-47,25,92),(-74,26,105,23),(-25,-100,38,35)]
    for x,y,w,h in wings:
        pl=quadr(p,x-3,y-3,w+6,h+6);d.polygon([add(q,(4,6)) for q in pl],fill=(84,78,61));d.polygon(pl,fill=(188,172,139),outline=(132,121,94))
        pp=quadr(p,x,y,w,h)
        if h>w:pp=pp[1:]+pp[:1]
        architecture(d,pp,R.choice([(107,143,126),(103,134,121),(114,140,123)]),True,4)
    glassroof(d,quadr(p,79,-24,15,50))
    for x,y in [(-63,-57),(64,-57),(-63,36)]:
        pt=p(x,y);s=10
        d.ellipse([pt[0]-s+2,pt[1]-s+3,pt[0]+s+3,pt[1]+s+3],fill=(85,85,68))
        for j in range(11,0,-1):
            cx=pt[0]-(11-j)*.22;cy=pt[1]-(11-j)*.24
            d.ellipse((cx-j,cy-j,cx+j,cy+j),fill=tone((97,127,111),(11-j)*3))
        d.line([pt,add(pt,(-2,-4))],fill=(183,157,111),width=2)
    q=p(0,-1);d.ellipse((q[0]-8,q[1]-8,q[0]+8,q[1]+8),fill=(166,153,122),outline=(110,109,86))
    d.ellipse((q[0]-5,q[1]-5,q[0]+5,q[1]+5),fill=(99,125,111))


if __name__=="__main__":main()
