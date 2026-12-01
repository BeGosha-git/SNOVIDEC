"""Five art-direction studies from public image prompt 379. Render one metric street with a CPU rasterizer."""
from pathlib import Path
from functools import lru_cache
import math
import random
import json
import numpy as np
import cv2
from scipy.ndimage import gaussian_filter
from numba import njit
from PIL import Image,ImageDraw
from draw_city_plan import font

ART=Path(__file__).resolve().parent
PROMPT=next(p for p in json.loads((ART/'image-prompts.json').read_bytes()).values() if p['message']==379)
assert 'exactly five scene views' in PROMPT['project_image_prompt'].lower()
W,H=1000,925
random.seed(379);rng=random.Random(379)
names='stone brick lime coping joint cobble darkwood wood patina brass iron glass glow roof soot water puddle cloth plaster clamp inspection'.split()
ID={s:i for i,s in enumerate(names,1)}
tri=[];mats=[];tones=[]
def arr(x): return np.array(x,float)
def norm(x):return x/max(1.e-10,np.linalg.norm(x))
def face(points,mat,offset=0):
    val=rng.uniform(-.026,.026)+offset
    for i in range(1,len(points)-1):
        tri.append([points[0],points[i],points[i+1]]);mats.append(ID[mat]);tones.append(val)
def box(x1,y1,z1,x2,y2,z2,mat,t=0):
    v=[(x,y,z) for z in (z1,z2) for y in (y1,y2) for x in (x1,x2)]
    for idx in ((0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)):
        face([v[i] for i in idx],mat,t)
def pipe(points,r,mat,segments=10):
    pts=list(map(arr,points))
    for a,b in zip(pts,pts[1:]):
        axis=norm(b-a);p=norm(np.cross(axis,[0,0,1] if abs(axis[2])<.9 else [0,1,0]));q=np.cross(axis,p)
        ring=[r*(p*math.cos(i*2*math.pi/segments)+q*math.sin(i*2*math.pi/segments)) for i in range(segments)]
        for i in range(segments):
            j=(i+1)%segments
            face([a+ring[i],a+ring[j],b+ring[j],b+ring[i]],mat)
        face([a+i for i in ring],mat);face([b+i for i in ring],mat)
def ring(center,rad,thickness,mat,plane='xz'):
    x,y,z=center
    pts=[]
    for k in range(41):
        a=k*math.pi/20
        pts.append((x+rad*math.cos(a),y,z+rad*math.sin(a)) if plane=='xz' else (x+rad*math.cos(a),y+rad*math.sin(a),z))
    pipe(pts,thickness,mat,7)
def beam(a,b,width,mat):
    pipe([a,b],width,mat,4)
def archface(x,y,z,r,leg,mat):
    points=[(x-r,y,z),(x+r,y,z),(x+r,y,z+leg)]
    for i in range(1,25):
        a=math.pi*i/24;points.append((x+r*math.cos(a),y,z+leg+r*math.sin(a)))
    face(points,mat)
def sky_mountain():
    for offset in [0,1]:
        y=58+offset*9
        last=(-54,y,-4)
        for i in range(58):
            x=-54+i*2
            top=9+8*math.exp(-((x-7)/12)**2)+3*math.sin(x*.16+offset)+rng.uniform(-.8,.8)+offset*3
            face([last,(x,y,top),(x,y,-4),(last[0],y,-4)],'lime',-.28+offset*.1);last=(x,y,top)
def roof(x1,y1,x2,y2,z,mat='roof',rise=1.15):
    v=[(x1-.18,y1-.16,z),(x2+.18,y1-.16,z),(x2+.18,y2+.16,z),(x1-.18,y2+.16,z)]
    ridge=[((x1+x2)/2,y1+.28,z+rise),((x1+x2)/2,y2-.28,z+rise)]
    for i,j in [(0,1),(1,2),(2,3),(3,0)]:
        face([v[i],v[j]]+([ridge[0]] if i==0 else [ridge[1]] if i==2 else list(reversed(ridge)) if i==1 else ridge),mat)
    box(x1-.19,y1-.17,z-.15,x2+.19,y2+.17,z,'coping')
def side_window(x,y,z,w,h,facing,lit):
    # Wall facing the lane, shutter, timber mullions and a deep stone reveal.
    f=facing
    box(x-.038,y-w*.55,z-.07,x+.038,y+w*.55,z+h+.08,'coping')
    px=x+.075*f
    box(px-.025,y-w/2,z,px+.025,y+w/2,z+h,'darkwood')
    px+=.045*f
    box(px-.016,y-w*.43,z+.08,px+.016,y+w*.43,z+h-.065,'glow' if lit else 'glass',-.12 if lit else -.05)
    for yy in (y,):
        box(px-.03,yy-.028,z,px+.03,yy+.028,z+h,'wood')
    box(px-.026,y-w*.45,z+h*.52,px+.026,y+w*.45,z+h*.52+.05,'wood')
    box(x-.17,y-w*.62,z-.11,x+.17,y+w*.62,z-.01,'coping')
    if rng.random()<.52:
        box(px-.025,y+w*.57,z,px+.025,y+w*.93,z+h,'wood',.05)
        for t in range(5):box(px-.034,y+w*.58,z+h*t/5,px+.034,y+w*.94,z+h*t/5+.034,'darkwood')
def front_window(x,y,z,w,h,lit=False,steel=False):
    box(x-w*.56,y-.02,z-.12,x+w*.56,y+.04,z+h+.07,'iron' if steel else 'coping')
    box(x-w/2,y-.07,z,x+w/2,y-.025,z+h,'glow' if lit else 'glass')
    for fraction in (0,.5,1):
        xx=x-w/2+fraction*w;box(xx-.035,y-.105,z,xx+.035,y-.07,z+h,'iron' if steel else 'darkwood')
    box(x-w/2,y-.106,z+h*.61,x+w/2,y-.07,z+h*.61+.05,'iron' if steel else 'darkwood')
    box(x-w*.61,y-.2,z-.16,x+w*.61,y+.05,z-.04,'coping')
def house(side,y,length,inner,ground,top,material):
    f=1 if side=='left' else -1
    outer=inner-5.6*f
    x1,x2=sorted([outer,inner])
    box(x1,y,ground-.5,x2,y+length,top,material)
    roof(x1,y,x2,y+length,top,'roof',1.15+rng.random()*.65)
    for level in range(4):
        z=ground+.58+level*(top-ground)/4
        if z+1.58>top:continue
        for yi in np.arange(y+1,y+length-.55,1.8):
            side_window(inner,yi,z,.83,1.38,f,rng.random()<.13)
        if level==0:continue
        for xi in np.arange(x1+.9,x2-.5,1.65):front_window(xi,y,z,.81,1.3,rng.random()<.13)
        if level in (1,3):
            box(inner-.06,y,ground+(top-ground)/4*level-.06,inner+.06,y+length,ground+(top-ground)/4*level+.06,'coping')
    pipe([(inner+.13*f,y+.32,ground+.16),(inner+.13*f,y+.32,top-.3)],.072,'patina')
    pipe([(inner+.2*f,y,top-.21),(inner+.2*f,y+length,top-.21)],.085,'patina')
    cx=(x1+x2)/2;cy=y+length*.7
    box(cx-.25,cy-.23,top+.5,cx+.25,cy+.23,top+2.2,'brick')
    box(cx-.31,cy-.29,top+2.05,cx+.31,cy+.29,top+2.29,'soot')

sky_mountain()
# The foreground landing carries real octagonal stones above dark joints.
box(-8,-5,-.55,8,4,.003,'joint')
for row in range(34):
    y=-5+row*.251
    for col in range(31):
        x=-7.7+col*.49+(row%2)*.242
        if x>2.09 and x<2.69:continue
        ww=.46+rng.uniform(-.015,.015);dd=.225+rng.uniform(-.006,.006);zz=.021+rng.uniform(0,.018)
        pts=[(x+.06,y,zz),(x+ww-.05,y,zz),(x+ww,y+.035,zz),(x+ww-.012,y+dd-.045,zz),
             (x+ww-.066,y+dd,zz),(x+.05,y+dd,zz),(x,y+dd-.05,zz),(x,y+.047,zz)]
        face(pts,'cobble',rng.uniform(-.1,.12))
for side in (2.01,2.71):box(side,-4.5,-.1,side+.11,3.2,.091,'coping')
box(2.12,-4.55,.008,2.70,4.2,.014,'water')
face([(.20,-3.71,.045),(.76,-3.81,.045),(1.28,-3.56,.045),(1.53,-3.08,.045),(1.49,-2.72,.045),
      (1.52,-2.25,.045),(1.16,-2.17,.045),(.71,-2.33,.045),(.34,-2.52,.045),(.03,-2.91,.045)],'puddle')
# Broad, shallow steps turn gently uphill, preserving a walkable centre via the same mesh in all studies.
for n in range(83):
    y=2.7+n*.41;cx=.035*y+.0014*y*y;z=(n+1)*.125
    box(cx-2.52,y,z-.14,cx+2.56,y+.414,z,'stone')
    for j in range(8):
        x=cx-2.55+j*.652+(n%2)*.28
        if x+.04>cx+2.52:continue
        box(x+.012,y-.018,z+.002,min(x+.639,cx+2.54),y+.367,z+.029,'cobble',rng.uniform(-.07,.065))
for i,y in enumerate([-.8,3.8,8.6,13.4,18.2,23.,27.8,32.6]):
    ground=max(0,(y-2.7)*.303);cx=.035*y+.0014*y*y
    left=-2.5+cx-(.25 if i%3==0 else 0)
    house('left',y,4.83,left,ground,ground+(7.5 if i<2 else 7.3+i%3),['stone','brick','plaster','stone'][i%4])
    if i not in (0,1):
        house('right',y+.15,4.84,cx+2.73+.17*(i%3),ground,ground+7.0+(i%3)*.7,['brick','plaster','stone'][i%3])
# The left service door occupies the corner facing the landing.
dx=-2.37;dy=-.89
box(-3.66,dy-.005,-.03,-1.49,dy+1.0,2.48,'stone')
box(-3.75,dy-.13,2.43,-1.43,dy+1.09,2.58,'coping')
roof(-3.70,dy-.02,-1.50,dy+1.02,2.58,'roof',.45)
archface(dx,dy-.048,.035,.79,1.49,'coping');archface(dx,dy-.064,.03,.68,1.47,'darkwood')
for i in range(9):
    off=-.65+i*.147;top=1.47+math.sqrt(max(0,.65**2-(off+.068)**2))
    box(dx+off,dy-.095,.1,dx+off+.135,dy-.068,top,'wood')
for z in (.4,1.05,1.57):
    box(dx-.62,dy-.135,z,dx+.61,dy-.099,z+.075,'iron')
for j in range(2):box(dx+.17+j*.14,dy-.173,.92,dx+.22+j*.14,dy-.136,1.38,'clamp')
box(dx+.02,dy-.19,1.11,dx+.52,dy-.155,1.19,'clamp')
# Workshop, physically distinct glass frames and lit interior.
wx,wy=2.7,3.0
box(wx,wy,-.05,7.0,8.8,3.65,'brick')
roof(wx,wy,7.,8.8,3.7,'patina',1.08)
for i in range(3):front_window(wx+.73+i*1.37,wy-.04,.67,1.16,2.63,True,True)
for yy in np.arange(wy+.64,8.7,1.28):side_window(wx,yy,.7,1.03,2.5,-1,True)
for xx in np.arange(wx,7.01,.68):
    pipe([(xx,wy-.12,3.69),((wx+7)/2,wy+.3,4.78)],.034,'iron',5)
# Lantern and embedded pressure glass beside the foreground water channel.
box(2.41,.15,-.04,2.86,.62,.18,'coping')
pipe([(5.5,.65,.57),(3.40,.65,.57),(3.20,.60,.67),(3.11,.50,.93),(3.06,.34,1.16),(2.85,.25,1.24),(1.96,.25,1.24)],.145,'patina',16)
pipe([(1.96,.25,1.24),(1.83,.23,1.16),(1.80,.21,.90),(1.80,.20,.30)],.14,'patina',16)
pipe([(1.79,.24,1.14),(1.79,-.23,1.14)],.11,'brass',16)
ring((1.79,-.275,1.14),.345,.042,'patina')
for i in range(7):
    a=i*2*math.pi/7
    beam((1.79,-.27,1.14),(1.79+.32*math.cos(a),-.27,1.14+.32*math.sin(a)),.024,'brass')
for xx in (2.10,2.30,2.58,2.78):pipe([(xx,.25,1.24),(xx+.055,.25,1.24)],.175,'brass',15)
pipe([(2.36,.25,1.24),(2.57,.25,1.24)],.152,'inspection',16)
for xx in (1.58,1.70,1.82,1.94):
    beam((xx,-.16,1.52),(xx+.017,-.16,1.57),.013,'brass')
for side in (-1,1):
    x=side*2.40;y=6.8 if side>0 else 1.8;z=3.24
    beam((x+side*.3,y,z+.75),(x-side*.36,y,z+.79),.045,'iron')
    beam((x-side*.36,y,z+.79),(x-side*.36,y,z+.5),.023,'iron')
    xx=x-side*.36
    box(xx-.16,y-.16,z+.04,xx+.16,y+.16,z+.47,'glow',.15)
    for a in (-.16,.16):
        for b in (-.16,.16):
            beam((xx+a,y+b,z+.02),(xx+a,y+b,z+.5),.024,'iron')
    box(xx-.20,y-.20,z,xx+.20,y+.20,z+.06,'soot')
    box(xx-.23,y-.23,z+.48,xx+.23,y+.23,z+.56,'patina')
for n,(y,z) in enumerate([(5.9,4.8),(11,6.2),(17.6,7.5),(24.,9.0)]):
    cx=.035*y+.0014*y*y
    rope=[(cx-2.55+i*.32,y+.065*i,z-.58*math.sin(i*math.pi/16)) for i in range(17)]
    pipe(rope,.017,'darkwood',4)
    for j in (4,7,11,13):
        a=rope[j];b=rope[j+2]
        face([a,b,(b[0]-.05,b[1]+.12,b[2]-.70-j%2*.11),(a[0]-.08,a[1]+.17,a[2]-.77)],'cloth')
# Cracked arch bell tower and the distant palace share a stable skyline.
tx,ty=3.85,27.5;tz=7.16
box(tx-1.15,ty,tz,tx+1.15,ty+1.75,tz+6.5,'stone')
archface(tx,ty-.04,tz+4.03,.53,1.08,'soot')
beam((tx+.51,ty-.07,tz+5.44),(tx+.75,ty-.07,tz+5.81),.03,'soot')
beam((tx+.75,ty-.07,tz+5.81),(tx+.66,ty-.07,tz+6.18),.022,'soot')
pipe([(tx,ty-.08,tz+4.27),(tx,ty-.08,tz+4.89)],.14,'brass')
roof(tx-1.18,ty,tx+1.18,ty+1.78,tz+6.5,'patina',1.5)
px,py=5.7,41.8
box(px-3.3,py,11.5,px+3.4,py+3.5,15.3,'lime');roof(px-3.3,py,px+3.4,py+3.5,15.3,'patina',2.15)
for x in (px-2.9,px+2.9):
    box(x-.55,py,14.,x+.55,py+1,16.7,'lime');roof(x-.58,py,x+.58,py+1,16.7,'patina',1.06)
for xx in np.arange(px-2.5,px+2.9,.8):front_window(xx,py,13.65,.43,1.02)

# Perspective Z buffer, retaining per-face material and normal for all five renderings.
vertices=np.array(tri,float);mat=np.array(mats,np.int16);tone=np.array(tones,np.float32)
eye=arr((.00,-6.72,1.63));front=norm(arr((.026,1,.035)));right=norm(np.cross(front,[0,0,1]));up=norm(np.cross(right,front))
F=W*.906;cx=W*.5;cy=H*.50
cam=vertices-eye
camdepth=cam@front;screen=np.stack((cx+F*(cam@right)/np.maximum(.03,camdepth),cy-F*(cam@up)/np.maximum(.03,camdepth)),axis=2)
normals=np.cross(vertices[:,1]-vertices[:,0],vertices[:,2]-vertices[:,0]);normals/=np.maximum(1e-6,np.linalg.norm(normals,axis=1))[:,None]
normals*=np.where(np.sum(normals*(eye-vertices.mean(axis=1)),axis=1)<0,-1,1)[:,None]

@njit
def rasterize(uv,depth,w,h,far_allowed):
    out=np.full((h,w),np.float32(1.e9));index=np.full((h,w),-1,np.int32)
    for n in range(len(uv)):
        if min(depth[n])<=.075:continue
        ax,ay=uv[n,0];bx,by=uv[n,1];cx_,cy_=uv[n,2]
        xmin=max(0,int(math.floor(min(ax,bx,cx_))));xmax=min(w-1,int(math.ceil(max(ax,bx,cx_))))
        ymin=max(0,int(math.floor(min(ay,by,cy_))));ymax=min(h-1,int(math.ceil(max(ay,by,cy_))))
        den=(by-cy_)*(ax-cx_)+(cx_-bx)*(ay-cy_)
        if abs(den)<1e-7:continue
        for yy in range(ymin,ymax+1):
            for xx in range(xmin,xmax+1):
                a=((by-cy_)*(xx+.5-cx_)+(cx_-bx)*(yy+.5-cy_))/den
                if a<0:continue
                b=((cy_-ay)*(xx+.5-cx_)+(ax-cx_)*(yy+.5-cy_))/den
                c=1.-a-b
                if b<0 or c<0:continue
                z=1./(a/depth[n,0]+b/depth[n,1]+c/depth[n,2]) if far_allowed else a*depth[n,0]+b*depth[n,1]+c*depth[n,2]
                if z<out[yy,xx]:out[yy,xx]=z;index[yy,xx]=n
    return out,index

def render_data():
    depth,idx=rasterize(screen,camdepth,W,H,True)
    yy,xx=np.indices((H,W),np.float32)
    valid=idx>=0
    depth[~valid]=70
    wp=eye+(front+right*((xx+.5-cx)/F)[:,:,None]+up*((cy-yy-.5)/F)[:,:,None])*depth[:,:,None]
    m=np.where(valid,mat[np.maximum(idx,0)],0);n=normals[np.maximum(idx,0)]
    lamp=norm(arr((-.50,-.38,.78)))
    lforward=-lamp;lr=norm(np.cross(lforward,[0,0,1]));lu=norm(np.cross(lr,lforward));leye=arr((1,13,4))+lamp*105
    delta=vertices-leye;ss=1350
    def light_uv(vector): return np.stack([ss*.5+(vector@lr)*ss/65,ss*.5-(vector@lu)*ss/65],-1)
    shadowdepth,_=rasterize(light_uv(delta),delta@lforward,ss,ss,False)
    plane=light_uv(wp-leye)
    behind=wp-leye
    xi=np.clip(plane[:,:,0].astype(int),0,ss-1);yi=np.clip(plane[:,:,1].astype(int),0,ss-1)
    shade=gaussian_filter((behind@lforward > shadowdepth[yi,xi]+.095).astype(float),1.3)
    return depth,idx,wp,m,n,shade,xx,yy

labels=['01 · ПАТИНА ПАМЯТИ','02 · УГОЛЬ И ЛАТУНЬ','03 · ЭМАЛЕВЫЙ ГОРОД','04 · СТЕКЛЯННАЯ МИНУТА','05 · ЖИВАЯ ИНЖЕНЕРИЯ']
base=['a69d84','795d51','b7b19a','a9a58e','4b514b','8e8b77','4b3c30','6b5038','637e69','bb9860','444c45',
      '82938d','ffd48b','786653','41453f','4c7973','83958b','c4b5a0','aaa58f','a39a69','9cac91']
alt=[
 {},
 {'stone':'b0ada2','brick':'8e8e86','lime':'d7d3bd','coping':'bfbbaa','joint':'4e504c','cobble':'a29f94','darkwood':'494944','wood':'66655a',
  'patina':'807b60','brass':'c1a366','iron':'3f4542','glass':'828a7f','glow':'e9c890','roof':'76766b','cloth':'cbc6b3','plaster':'c4bfae'},
 {'stone':'b1aa90','brick':'b68674','lime':'d3bf99','coping':'d1bc93','joint':'586860','cobble':'b8a88d','darkwood':'655045','wood':'a77456',
  'patina':'6a9e90','brass':'e3b078','iron':'41615b','glass':'92b6a6','glow':'ffe1a2','roof':'799083','cloth':'dcbaa5','plaster':'d2ac86'},
 {'stone':'9ca7ae','brick':'818c91','lime':'c1cad0','coping':'bdc9c7','joint':'43515a','cobble':'94a3ab','darkwood':'4b5054','wood':'6d7070',
  'patina':'6f8d88','brass':'c3ad81','iron':'46585a','glass':'90a9b1','glow':'f2c388','roof':'74848a','cloth':'d3d5c8','plaster':'afbbb7'},
 {'stone':'a6a394','brick':'6b5549','lime':'b8ac91','coping':'aea38a','joint':'43473d','cobble':'8f9180','darkwood':'4a4138','wood':'6e503a',
  'patina':'957050','brass':'c39056','iron':'4f5044','glass':'758982','glow':'ffbe68','roof':'806451','cloth':'c9b696','plaster':'ab9a80','inspection':'ffe0a2'}
]
def hexrgb(code):return [int(code[i:i+2],16) for i in (0,2,4)]
def mask(m,*args):return np.isin(m,[ID[n] for n in args])
def project(pos):
    a=arr(pos)-eye;return (cx+F*(a@right)/(a@front),cy-F*(a@up)/(a@front))
def shader(data,mode):
    depth,idx,world,m,n,cast,xx,yy=data
    x,y,z=np.moveaxis(world,-1,0);nx,ny,nz=np.moveaxis(n,-1,0)
    facing_x=np.abs(nx)>np.abs(ny)
    u=np.where(abs(nz)>.7,x,np.where(facing_x,y,x));v=np.where(abs(nz)>.7,y,z)
    freckles=np.sin(x*43.61+y*127.73+z*199.01)*7134.774
    freckles=(freckles-np.floor(freckles))-.5
    mineral=(np.sin(u*34.2+.8*np.sin(v*37))*.37+np.cos(v*23.9-u*10)*.35+freckles*.6)
    patches=(np.sin(u*1.6+.7*np.sin(v*1.9))*.48+np.cos(v*2.5-u*.91)*.26+np.sin(v*5.3+u*1.8)*.22)
    contact=np.maximum.reduce([np.clip((depth-np.roll(depth,shift,axis))*.75,0,.19) for shift,axis in [(3,1),(-4,1),(5,0),(-5,0)]])
    contact=gaussian_filter(contact,.95)
    light=np.maximum(0,n@norm(arr((-.50,-.38,.78))))
    illum=.65+.22*np.maximum(nz,0)+.36*light*(1-cast*.8)-.12*cast-contact*.58
    rough=mask(m,'stone','brick','plaster','coping','lime','roof','cobble')
    stone=mask(m,'stone','brick','lime','coping','plaster')
    brick=m==ID['brick']
    bw=np.where(brick,.39,.84);bh=np.where(brick,.155,.42)
    row=np.floor(v/bh)
    offset=(row%2)*.48
    fracx=(u/bw+offset)%1;fracy=(v/bh)%1
    grout=(np.minimum(np.minimum(fracx,1-fracx)*bw,np.minimum(fracy,1-fracy)*bh)<np.where(brick,.012,.020))
    grout&=stone&(abs(nz)<.7)&(depth<31)
    slates=(np.mod(v*7.2,.96)<.065)&(m==ID['roof'])&(depth<30)
    stonecolor=(np.sin(np.floor(u/bw+offset)*28.3+row*62.9)*.5+.5)*.11-.055
    tone_field=tone[np.maximum(idx,0)]+patches*.055+freckles*.019
    tex=1+tone_field+rough*(mineral*.035+patches*.04)+stone*stonecolor-grout*(.16 if mode!=2 else .09)-slates*.116
    if mode==2:
        illum=np.round(illum*10)/10
        broad=np.sin(u*6+.6*np.sin(v*3))*.5+np.sin(v*3.3)*.26
        tex+=rough*(np.round(broad*4)/4*.08+freckles*.07)
    table=np.zeros((len(names)+1,3),float)
    for i,k in enumerate(names):
        table[i+1]=hexrgb(alt[mode].get(k,base[i]))
    rgb=table[m]*illum[:,:,None]*tex[:,:,None]
    wood=mask(m,'wood','darkwood');grain=np.sin(u*155+8*np.sin(v*1.9+u*5))
    rgb*=1+(wood*(grain*.044+patches*.035))[:,:,None]
    metal=mask(m,'patina','brass','iron','clamp','inspection')
    sight=(eye-world);sight/=np.maximum(.001,np.linalg.norm(sight,axis=2))[:,:,None]
    halfway=sight+norm(arr((-.5,-.38,.78)));halfway/=np.linalg.norm(halfway,axis=2)[:,:,None]
    highlights=np.maximum(0,np.sum(n*halfway,axis=2))**14*(1-cast*.5)
    rgb+=metal[:,:,None]*(highlights*(46 if mode==2 else 83))[:,:,None]*arr((1,.87,.62))
    tarnish=(patches*.52+mineral*.32+freckles*.4)
    patina=(m==ID['patina'])|(m==ID['clamp'])
    rgb+=patina[:,:,None]*tarnish[:,:,None]*arr((-22,24,19))
    # Close to the thumb-worn clamp only, historical clean brass shows through present oxide.
    if mode==0:
        old=np.clip((np.sin(z*15+x*7+np.sin(z*32)*.35)-.0)*1.4,0,1)*(m==ID['clamp'])
        rgb=rgb*(1-old[:,:,None]*.72)+arr((204,165,97))*old[:,:,None]*.72
    if mode==1:
        shadow=np.clip((.85-illum)*4.,0,1)
        etched=((np.sin((u*2.8+v)*170)>.55)*.21+(np.sin((v*2.4-u)*127)>.72)*.17*(shadow>.64))
        rgb*=1-(shadow*etched*rough*(depth<24))[:,:,None]
        edge=np.clip(cv2.Laplacian(depth.astype(np.float32),cv2.CV_32F),0,.7)
        rgb*=1-(edge*.44)[:,:,None]
    water=mask(m,'water','puddle')
    if water.any():
        ref=np.stack([99+18*patches,127+11*patches,116+14*patches],axis=-1)
        if mode==3:ref+=arr((10,14,23))
        ripple=(np.sin(y*62+np.sin(x*17)*.6)+np.sin(x*16+y*25))*.5
        ref+=ripple[:,:,None]*7
        rgb=np.where(water[:,:,None],ref,rgb)
    # Damped cobbles catch glancing sky highlights. Horizontal patches favour depressions.
    wet=(m==ID['cobble'])*np.maximum(0,patches+.15)*(abs(nz)>.7)
    rgb+=wet[:,:,None]*arr((17,23,23))
    windows=mask(m,'glass','glow')
    rgb+=((m==ID['glass'])*(.5+.5*np.sin(x*2+z*2.6)))[:,:,None]*arr((13,23,24))
    glow=(m==ID['glow'])
    lamp_col=np.array(hexrgb(alt[mode].get('glow',base[names.index('glow')])))
    workshop=(glow&(x>2.5)&(y>2.5)&(y<8.8)&(z<3.45))
    cloudy=.5+.5*np.sin(u*13+np.sin(z*2.2)*.5)
    glass_val=.65+patches*.10+mineral*.05+np.maximum(0,np.sin(u*5-z*.8))*.15
    glass_val+=workshop*(cloudy*.13-(.5+.5*np.sin(u*8.+z*.9))**14*.12)
    rgb=np.where(glow[:,:,None],lamp_col*glass_val[:,:,None],rgb)
    if mode==3:
        win=(glow&(x>4.20)&(x<5.4)&(y<3.1))
        delayed=np.zeros(x.shape)
        for shift in (0,.085):
            xr=x-4.58-shift;zr=z-1.81
            ring_edge=np.exp(-((np.hypot(xr,zr)-.225)*85.)**2)
            delayed+=ring_edge*(.73 if shift else 1)
        rgb-=((delayed*win)[:,:,None]*arr((56,45,29)))
        shade=((m==ID['wood'])&(np.abs(x-(dx+.19))<.05)&(abs(z-1.18)<.25))
        rgb=np.where(shade[:,:,None],rgb*.74,rgb)
    if mode==4:
        ticks=(m==ID['inspection'])
        pressure=.45+.55*(np.sin(x*66)>-.08)
        rgb=np.where(ticks[:,:,None],arr((239,174,81))*pressure[:,:,None],rgb)
    # A single overcast late afternoon. Distance reduces contrast naturally in every view.
    mist=np.clip((depth-9)/94,0,.42)
    sky=arr([(166,185,168),(181,185,172),(185,196,174),(173,192,197),(166,172,153)][mode])
    rgb=rgb*(1-mist[:,:,None])+sky*mist[:,:,None]
    skyval=.92+.10*np.cos(xx/W*2)-.04*(yy/H)
    rgb=np.where((m==0)[:,:,None],sky*skyval[:,:,None],rgb)
    # Local lamp response on the masonry, limited by metric distance.
    for lx,ly,lz in [(-2.04,1.8,3.51),(2.04,6.8,3.51),(3.45,2.9,1.65)]:
        dd=(x-lx)**2+(y-ly)**2+(z-lz)**2
        rgb+=(np.exp(-dd*1.4)*(~glow)*(.85 if mode==4 else .46))[:,:,None]*arr((25,14,2))
    frame=np.uint8(np.clip(rgb,0,255))
    # Draw the reflected ring and lamp on the water mask only; panel 04 alone retains a delayed echo.
    reflected=np.zeros((H,W,3),np.uint8)
    for offset,color in [(0,(99,99,68))]+([(.13,(157,158,126))] if mode==3 else []):
        ring_points=[project((1.79+.345*math.cos(a)+offset,-.275,-1.14-.345*math.sin(a))) for a in np.linspace(0,2*np.pi,55)]
        cv2.polylines(reflected,[np.int32(ring_points)],False,color,3,cv2.LINE_AA)
    take=np.any(reflected!=0,axis=2)&water
    frame[take]=np.uint8(frame[take]*.44+reflected[take]*.56)
    if mode==4:
        sx,sy=project((2.45,.24,1.29))
        plume=np.exp(-(((xx-sx)-(sy-yy)*.22-4*np.sin((sy-yy)*.11))**2)/(39+(sy-yy).clip(0,100)*.28)-
                     ((yy-(sy-33))/29)**2)*np.clip((sy-yy)/12,0,1)*.22
        frame=np.uint8(frame*(1-plume[:,:,None])+arr((205,206,180))*plume[:,:,None])
    return Image.fromarray(frame)

if __name__=='__main__':
    gb=render_data()
    sheet=Image.new('RGB',(W*3,(H+75)*2),'#182b29');draw=ImageDraw.Draw(sheet)
    for mode,label in enumerate(labels):
        x=(mode%3)*W;y=(mode//3)*(H+75)
        frame=shader(gb,mode)
        sheet.paste(frame,(x,y))
        draw.rectangle((x,y+H,x+W,y+H+74),fill='#20332f')
        draw.text((x+31,y+H+17),label,font=font('bold',35),fill='#eadfc7')
        if mode in (0,3,4):draw.rectangle((x+W-47,y+H+28,x+W-26,y+H+49),fill='#c5a879')
    x=2*W;y=H+75
    draw.rectangle((x,y,x+W,y+H+75),fill='#172e2b')
    draw.text((x+75,y+98),'МЕРИДИАН',font=font('title',83),fill='#efe6d3')
    draw.text((x+80,y+209),'ШЕЙДЕРПАКИ · ПРЕВЬЮ',font=font('bold',34),fill='#ceb78d')
    draw.line((x+80,y+294,x+W-88,y+294),fill='#62736a',width=2)
    for i,(label,col) in enumerate(zip(labels,['779780','bdb69c','c99e79','a3bdc5','bb9261'])):
        sy=y+338+i*86
        draw.rectangle((x+82,sy+8,x+145,sy+36),fill='#'+col)
        draw.text((x+174,sy),label,font=font('body',32),fill='#e2ddc9')
    draw.text((x+80,y+810),'Выбраны 01, 04 и 05',font=font('bold',35),fill='#d9c297')
    draw.text((x+80,y+886),'Реконструкция по заданию № 379',font=font('body',30),fill='#aabaac')
    for xx in (W,2*W):draw.line((xx,0,xx,sheet.height),fill='#172d2b',width=6)
    draw.line((0,H+75,sheet.width,H+75),fill='#172d2b',width=6)
    sheet.save(ART/'shader-379-comparison.png',dpi=(300,300))
