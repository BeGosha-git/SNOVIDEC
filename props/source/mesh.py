"""Right-handed Z-up shape construction for editable Blender meshes."""
import json, math, struct
from collections import defaultdict
from math import sin,cos,pi,sqrt

def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(v,t):return tuple(x*t for x in v)
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def unit(v):
    n=sqrt(sum(x*x for x in v));return mul(v,1/n) if n>1e-9 else (0,0,0)


class Model:
    def __init__(self):
        self.faces=[]; self.group='Body';self.pivots={}; self.coarse=False
    def hinge(self,name,at):
        self.group=name;self.pivots[name]=at
    def face(self,points,mat):
        if len(points)>2:self.faces.append((self.group,mat,list(points)))
    def box(self,p,size,mat):
        if min(size)<=0:raise ValueError(size)
        v=[add(p,(i*size[0]/2,j*size[1]/2,k*size[2]/2)) for k in (-1,1) for j in (-1,1) for i in (-1,1)]
        for f in ((0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)):self.face([v[i] for i in f],mat)
    def rod(self,a,b,r,mat,r2=None,n=14):
        axis=unit(sub(b,a))
        if axis==(0,0,0):return
        u=unit(cross(axis,(0,1,0) if abs(axis[1])<.9 else (1,0,0)));v=cross(axis,u)
        if self.coarse:n=min(n,max(5,n//2))
        rings=[[add(p,add(mul(u,radius*cos(2*pi*i/n)),mul(v,radius*sin(2*pi*i/n)))) for i in range(n)] for p,radius in ((a,r),(b,r if r2 is None else r2))]
        lo,hi=rings;self.face(lo[::-1],mat);self.face(hi,mat)
        for i in range(n):self.face([lo[i],lo[(i+1)%n],hi[(i+1)%n],hi[i]],mat)
    def outlet(self,a,b,r1,r2,mat,n=20):
        """Open tapered spout with returned edge and dark physical interior."""
        axis=unit(sub(b,a));x=unit(cross(axis,(0,1,0) if abs(axis[1])<.9 else (1,0,0)));y=cross(axis,x)
        if self.coarse:n=max(8,n//2)
        rings=[]
        for pt,r in ((a,r1),(b,r2),(b,r2*.72),(a,r1*.72)):
            rings.append([add(pt,add(mul(x,r*cos(i*2*pi/n)),mul(y,r*sin(i*2*pi/n)))) for i in range(n)])
        for lo,hi in zip(rings,rings[1:]):
            for i in range(n):self.face([lo[i],lo[(i+1)%n],hi[(i+1)%n],hi[i]],mat)
    def profile(self,points,mat,p=(0,0,0),scale=(1,1),n=28):
        """Cross section (radius,height) follows outside bottom-to-top, then interior down."""
        if self.coarse:n=max(7,n//2)
        rings=[[add(p,(r*scale[0]*cos(i*2*pi/n),r*scale[1]*sin(i*2*pi/n),z)) for i in range(n)] for r,z in points]
        for lo,hi in zip(rings,rings[1:]):
            for i in range(n):self.face([lo[i],lo[(i+1)%n],hi[(i+1)%n],hi[i]],mat)
    def path(self,points,r,mat,n=8):
        # Parallel-transport-like frame for continuous pipe bends and rope.
        if self.coarse:n=max(4,n//2)
        rings=[];prev=None
        for i,p in enumerate(points):
            tangent=unit(sub(points[min(i+1,len(points)-1)],points[max(0,i-1)]))
            if prev is None:prev=(0,1,0) if abs(tangent[1])<.85 else (0,0,1)
            x=unit(cross(tangent,prev));y=cross(tangent,x);prev=mul(y,-1)
            rings.append([add(p,add(mul(x,r*cos(2*pi*j/n)),mul(y,r*sin(2*pi*j/n)))) for j in range(n)])
        for lo,hi in zip(rings,rings[1:]):
            for j in range(n):self.face([lo[j],lo[(j+1)%n],hi[(j+1)%n],hi[j]],mat)
        self.face(rings[0][::-1],mat);self.face(rings[-1],mat)
    def ring(self,p,rx,ry,r,mat,plane='xy',n=32):
        if self.coarse:n=max(8,n//2)
        points=[]
        for i in range(n+1):
            a=rx*cos(i*2*pi/n);b=ry*sin(i*2*pi/n)
            points.append(add(p,{'xy':(a,b,0),'xz':(a,0,b),'yz':(0,a,b)}[plane]))
        self.path(points,r,mat)
    def sphere(self,p,size,mat):
        profile=[(.5*cos(t*pi/12),(.5+.5*sin(t*pi/12))*size[2]) for t in range(-6,7,2 if self.coarse else 1)]
        self.profile(profile,mat,add(p,(0,0,-size[2]/2)),size[:2],20)

