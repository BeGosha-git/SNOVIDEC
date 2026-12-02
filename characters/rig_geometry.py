"""Parametric mesh and skin design for native Blender character datablocks."""
import math
from collections import defaultdict

SIZES={'adult_m':(1,1.02,1,1), 'adult_f':(1,.91,1.04,1), 'elder':(.99,.96,1.01,1),
       'youth':(.95,.86,.94,1.12), 'child':(.89,.78,.87,1.30), 'infant':(.72,.79,.98,1.7)}
PALETTE={'skin':('b88a70',.66),'blush':('9e675b',.72),'sclera':('d4c9af',.44),'iris':('4b5145',.36),'pupil':('251f1b',.30),
         'hair':('483c33',.85),'coat':('536554',.83),'shirt':('bab29a',.91),'trim':('434c44',.88),'metal':('886f50',.42),
         'boots':('43392e',.65),'pants':('555452',.92),'apron':('8f8269',.94),'patch':('9b7861',.90),'scarf':('8c584e',.93)}
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,v):return tuple(x*v for x in a)
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(a):return mul(a,1/(sum(x*x for x in a)**.5 or 1))
def srgb(v):return ((v+.055)/1.055)**2.4 if v>.04045 else v/12.92
def rgbhex(color):return [srgb(int(color[i:i+2],16)/255) for i in (0,2,4)]+[1]
class Body:
    def __init__(self,variant):
        self.variant=variant;self.sv,self.shoulder,self.hip,self.head=SIZES[variant]
        self.joints=[];self.positions={};self.parents={};self.meshes=defaultdict(lambda:defaultdict(lambda:[[],[],[],[],[],[]]))
        self.skeleton()
    def point(self,x,y,z):
        if y>=1.45:
            return (x*self.head,1.45*self.sv+(y-1.45)*self.head, z*self.head+(0.035 if self.variant=='elder' else 0)*(1.45-y))
        blend=max(0,min(1,(y-.86)/.29))
        width=self.hip+(self.shoulder-self.hip)*blend
        return (x*width,y*self.sv,z*(.93+.07*width))
    def bone(self,name,parent,p):
        self.joints.append(name);self.positions[name]=self.point(*p);self.parents[name]=parent
    def skeleton(self):
        for name,parent,y,z in [('Hips',None,.9,0),('Spine','Hips',1.,0),('Chest','Spine',1.22,0),('Neck','Chest',1.43,0),('Head','Neck',1.49,-.012),('Jaw','Head',1.56,-.035)]:
            self.bone(name,parent,(0,y,z))
        for side,sg in [('L',-1),('R',1)]:
            arm=[('Clavicle','Chest',.05,1.38,.0),('Arm','Clavicle',.195,1.36,0),('Forearm','Arm',.257,1.072,-.015),('Hand','Forearm',.28,.83,-.022)]
            leg=[('Thigh','Hips',.092,.88,.005),('Shin','Thigh',.104,.473,-.018),('Foot','Shin',.109,.089,.005),('Toe','Foot',.108,.061,-.126)]
            for part,parent,x,y,z in arm+leg:self.bone(part+side,parent if parent in ('Hips','Chest') else parent+side,(sg*x,y,z))
            for digit,dx,length in [('Thumb',-.027,.048),('Index',-.018,.077),('Middle',.002,.085),('Ring',.020,.077),('Pinky',.037,.059)]:
                x=.274+dx; y=.779 if digit=='Thumb' else .751; z=-.055 if digit=='Thumb' else -.03
                self.bone(digit+'1'+side,'Hand'+side,(sg*x,y,z));self.bone(digit+'2'+side,digit+'1'+side,(sg*x,y-length*.52,z-.008))
    def tube(self,group,mat,rows,segments=24,angular=2*math.pi,start=0,warp=None):
        verts,normals,uv,js,ws,tris=self.meshes[group][mat];base=len(verts)
        for rid,(x,y,z,rx,rz,weights) in enumerate(rows):
            for j in range(segments+1):
                t=start+angular*j/segments
                xp,yp,zp=x+rx*math.cos(t),y,z+rz*math.sin(t)
                if warp:xp,yp,zp=warp(xp,yp,zp,t,rid)
                verts.append(self.point(xp,yp,zp));normals.append([0.,0.,0.]);uv.append((j/segments*2,(rows[-1][1]-y)*9))
                wt=weights if isinstance(weights,dict) else {weights:1.}
                pairs=sorted(wt.items(),key=lambda q:-q[1])[:4];den=sum(w for k,w in pairs)
                js.append(tuple(([self.joints.index(k) for k,w in pairs]+[0]*4)[:4]));ws.append(tuple(([w/den for _,w in pairs]+[0.]*4)[:4]))
        def tri(a,b,c):
            face=cross(sub(verts[b],verts[a]),sub(verts[c],verts[a]))
            if sum(v*v for v in face)<1e-15:return
            tris.extend((a,b,c))
            for i in [a,b,c]:
                for axis in range(3):normals[i][axis]+=face[axis]
        for rid in range(len(rows)-1):
            for j in range(segments):
                a=base+rid*(segments+1)+j; b=a+segments+1
                tri(a,b,a+1);tri(a+1,b,b+1)
        for rid,invert in [(0,True),(len(rows)-1,False)]:
            anchor=base+rid*(segments+1)
            for j in range(1,segments-1):
                if invert:tri(anchor,anchor+j,anchor+j+1)
                else:tri(anchor,anchor+j+1,anchor+j)
        if angular==2*math.pi:
            for rid in range(len(rows)):
                a=base+rid*(segments+1);b=a+segments
                normals[a]=normals[b]=list(add(normals[a],normals[b]))
        for idx in range(base,len(verts)):normals[idx]=norm(normals[idx])
    def oval(self,g,m,center,r,w,seg=20,levels=10):
        rows=[]
        for k in range(levels+1):
            t=-math.pi/2+math.pi*k/levels;rad=max(.015,math.cos(t))
            rows.append((center[0],center[1]+r[1]*math.sin(t),center[2],r[0]*rad,r[2]*rad,w))
        self.tube(g,m,rows,seg)
    def shape(self):
        g='body';cp='Head'
        self.tube(g,'coat',[(0,y,z,x,r,b) for y,z,x,r,b in [
         (.816,.004,.179,.124,'Hips'),(.868,.004,.175,.123,'Hips'),(.96,0,.147,.108,{'Hips':.6,'Spine':.4}),
         (1.045,.002,.141,.095,'Spine'),(1.15,-.001,.155,.113,{'Spine':.5,'Chest':.5}),(1.26,-.004,.176,.119,'Chest'),
         (1.335,.004,.19,.098,'Chest'),(1.37,.006,.172,.082,'Chest'),(1.409,-.001,.087,.069,'Chest')]],40)
        self.tube(g,'skin',[(0,y,z,rx,rz,b) for y,z,rx,rz,b in [(1.382,.008,.058,.055,'Chest'),(1.44,.003,.048,.052,'Neck'),(1.505,.001,.051,.049,'Neck'),(1.54,0,.060,.055,cp)]],24)
        # Sculpted skull. Brow, convex cheeks and mandibular taper change along the profile.
        self.tube(g,'skin',[(0,y,z,rx,rz,cp) for y,z,rx,rz in [
         (1.477,-.034,.030,.044),(1.494,-.025,.058,.065),(1.525,-.014,.074,.078),(1.559,-.007,.082,.092),
         (1.598,-.001,.089,.096),(1.634,.005,.087,.093),(1.67,.008,.084,.087),(1.70,.012,.076,.075),(1.725,.014,.054,.053),(1.74,.014,.017,.023)]],40)
        for s,sign in [('L',1),('R',-1)]:
            self.oval(g,'skin',(sign*.085,1.582,.005),(.017,.033,.012),cp)
            self.oval(g,'skin',(sign*.036,1.605,-.086),(.024,.011,.009),cp)
            self.oval(g,'sclera',(sign*.036,1.601,-.091),(.018,.0073,.006),cp)
            self.oval(g,'iris',(sign*.035,1.602,-.097),(.0062,.0064,.0026),cp,16)
            self.oval(g,'pupil',(sign*.035,1.602,-.099),(.0028,.004,.0015),cp,12)
            self.oval(g,'hair',(sign*.038,1.622,-.082),(.024,.004,.006),cp,16)
            self.oval(g,'skin',(sign*.014,1.562,-.097),(.011,.009,.011),cp,16)
        self.tube(g,'skin',[(0,y,z,rx,rz,cp) for y,z,rx,rz in [(1.553,-.099,.013,.012),(1.565,-.110,.018,.019),(1.582,-.098,.011,.014),(1.61,-.088,.009,.009),(1.623,-.084,.006,.006)]],20)
        self.oval(g,'blush',(0,1.536,-.092),(.027,.0036,.005),'Jaw')
        self.oval(g,'blush',(0,1.529,-.092),(.021,.0045,.005),'Jaw')
        self.oval(g,'skin',(0,1.506,-.083),(.036,.014,.011),'Jaw')
        hairrows=[(0,y,.011,rx,rz,cp) for y,rx,rz in [(1.633,.089,.096),(1.667,.09,.095),(1.703,.081,.086),(1.732,.060,.061),(1.747,.020,.025)]]
        self.tube(g,'hair',hairrows,36,warp=lambda x,y,z,t,i:(x,y+(.045*min(0,math.sin(t))*(-1)-.054*max(0,math.sin(t)))*(1-i/4)+.005*math.sin(5*t)*(1-i/4),z))
        self.oval('gear_bun','hair',(0,1.626,.087),(.064,.049,.050),cp,28)
        # Side-parted locks descend to the temples and break the silhouette of the scalp.
        for s in [-1,1]:
            self.tube(g,'hair',[(s*.083,1.584,.002,.009,.010,cp),(s*.086,1.618,-.006,.009,.023,cp),(s*.081,1.651,-.009,.014,.036,cp),(s*.073,1.686,-.003,.015,.030,cp)],20)
        for n in range(9):
            t=n/8;xx=-.061+t*.116
            self.tube(g,'hair',[(xx-.010,1.645+.016*t,-.067-.012*math.sin(t*math.pi),.003,.003,cp),
                                (xx-.005,1.664+.018*t,-.072-.009*math.sin(t*math.pi),.011,.009,cp),
                                (xx+.003,1.688+.014*t,-.058-.013*math.sin(t*math.pi),.013,.010,cp),
                                (xx+.014,1.709+.011*t,-.042,.008,.009,cp)],14)
        self.tube('gear_longcoat','coat',[(0,y,.005,rx,rz,b) for y,rx,rz,b in [(.613,.196,.14,'Hips'),(.716,.18,.13,'Hips'),(.84,.164,.119,'Hips'),(.98,.144,.107,'Spine')]],36,
                  warp=lambda x,y,z,t,i:(x+.006*math.sin(6*t)*(1-i/3),y,z+.005*math.cos(7*t)*(1-i/3)))
        self.tube('gear_apron','apron',[(0,y,-.011,rx,rz,b) for y,rx,rz,b in [(.65,.192,.144,'Hips'),(.83,.191,.141,'Hips'),(.92,.172,.131,'Hips'),(1.0,.153,.124,'Spine'),(1.19,.167,.129,'Chest')]],32,angular=math.pi*.80,start=math.pi*1.10,
            warp=lambda x,y,z,t,i:(x,y+.006*math.cos(t*7)*(1-i/4),z-.004*math.cos(t*9)**2))
        for s in [-1,1]:
            self.tube('gear_apron','apron',[(s*.082,1.18,-.122,.012,.005,'Chest'),(s*.080,1.28,-.118,.012,.005,'Chest'),(s*.082,1.347,-.087,.012,.005,'Chest'),(s*.081,1.391,-.033,.012,.009,'Chest')],12)
            self.tube(g,'shirt',[(s*.063,1.332,-.092,.005,.005,'Chest'),(s*.055,1.355,-.092,.022,.005,'Chest'),(s*.041,1.380,-.086,.024,.005,'Chest'),(s*.037,1.399,-.072,.017,.004,'Chest')],16)
        self.tube('gear_scarf','scarf',[(0,1.385,-.004,.091,.089,'Chest'),(0,1.414,-.006,.078,.084,'Neck'),(0,1.448,.001,.057,.060,'Neck')],28)
        self.tube(g,'trim',[(0,.962,-.001,.144,.109,'Hips'),(0,.986,.0,.144,.106,'Hips')],36)
        self.tube(g,'shirt',[(0,1.378,0,.106,.083,'Chest'),(0,1.414,-.004,.075,.081,'Chest'),(0,1.434,0,.056,.061,'Neck')],32)
        for y,z in [(1.1,-.108),(1.17,-.119),(1.245,-.126),(1.316,-.103)]:self.oval(g,'metal',(0,y,z),(.006,.006,.0035),'Chest' if y>1.15 else 'Spine',12,6)
        for side,sg in [('L',-1),('R',1)]:
            def limb(mat,rows,seg=24):
                self.tube(g,mat,[(sg*x,y,z,rx,rz,{key+side:w for key,w in b.items()} if isinstance(b,dict) else b+side) for x,y,z,rx,rz,b in rows],seg)
            limb('coat',[(.278,.858,-.022,.037,.032,'Forearm'),(.276,.913,-.016,.043,.04,'Forearm'),(.265,1.0,-.008,.049,.049,'Forearm'),(.257,1.07,-.011,.05,.05,{'Forearm':.5,'Arm':.5}),(.24,1.172,.003,.059,.059,'Arm'),(.218,1.266,.005,.065,.066,'Arm'),(.192,1.337,.004,.066,.069,'Arm'),(.178,1.375,0,.037,.041,'Arm')])
            limb('shirt',[(.28,.828,-.023,.029,.026,'Hand'),(.279,.86,-.023,.038,.032,'Forearm'),(.279,.88,-.023,.036,.031,'Forearm')])
            self.oval(g,'skin',(sg*.281,.783,-.030),(.038,.059,.022),'Hand'+side)
            for digit,dx,length in [('Thumb',-.027,.048),('Index',-.018,.077),('Middle',.002,.085),('Ring',.020,.077),('Pinky',.037,.059)]:
                x=.274+dx;y=.779 if digit=='Thumb' else .751;z=-.055 if digit=='Thumb' else -.03
                a=digit+'1'+side;b=digit+'2'+side
                self.tube(g,'skin',[(sg*x,y-length,z-.013,.003,.004,b),(sg*x,y-length*.87,z-.014,.0061,.0067,b),(sg*x,y-length*.53,z-.008,.007,.008,{a:.5,b:.5}),(sg*x,y-.004,z,.009,.0095,a)],12)
            limb('pants',[(.11,.159,.01,.043,.052,'Shin'),(.11,.254,.023,.052,.060,'Shin'),(.105,.355,.023,.061,.072,'Shin'),(.103,.475,-.013,.062,.067,{'Shin':.5,'Thigh':.5}),(.098,.62,.012,.076,.087,'Thigh'),(.086,.77,.008,.088,.096,'Thigh'),(.082,.886,.007,.086,.10,'Thigh')],28)
            top=.213 if side=='L' else .255
            limb('boots',[(.109,.026,-.066,.058,.121,'Foot'),(.109,.051,-.065,.061,.126,'Foot'),(.109,.071,-.066,.058,.12,'Foot'),(.109,.086,-.028,.050,.093,'Foot'),(.109,.126,.01,.046,.066,{'Foot':.5,'Shin':.5}),(.109,.188,.016,.055,.066,'Shin'),(.109,top,.021,.060,.068,'Shin')],30)
            if side=='L':
                self.tube('gear_high_cuff','boots',[(-.109,.21,.021,.0605,.0685,'ShinL'),(-.109,.255,.021,.060,.068,'ShinL')],30)
            limb('trim',[(.109,.02,-.069,.059,.125,'Foot'),(.109,.031,-.069,.061,.126,'Foot')],28)
        for off,y in [(-.012,.166),(.011,.192)]:
            self.tube('gear_vera','patch',[(-.109+off-.005,y-.008,-.051,.011,.002,'ShinL'),(-.109+off+.007,y+.008,-.051,.011,.002,'ShinL')],14)
        for sign in [-1,1]:
            a=math.pi*1.03 if sign<0 else math.pi*1.53
            self.tube('gear_vest','trim',[(0,y,-.002,rx,rz,b) for y,rx,rz,b in [(.918,.17,.121,'Hips'),(.99,.155,.119,'Spine'),(1.12,.168,.130,'Spine'),(1.25,.185,.133,'Chest'),(1.33,.202,.112,'Chest'),(1.365,.172,.095,'Chest')]],20,angular=math.pi*.44,start=a,
                warp=lambda x,y,z,t,i:(x,y+.040*max(0,1-abs(x)/.17)*(1 if i==0 else 0)-max(0,1-abs(x)/.15)*(.15 if i==5 else .035 if i==4 else 0),z))
            self.tube(g,'trim',[(sign*.106,.911,-.098,.029,.003,'Hips'),(sign*.108,.922,-.099,.033,.004,'Hips')],16)
        # Visible bridge of the nose, actual eyes, and clothing layers are weighted to their respective bones.
