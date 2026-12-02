"""Maritime pine with layered needle-bearing boughs for mid-distance and ridge silhouettes."""
import math
import random
import bpy
from mathutils import Vector,noise
from dressing import shell,line

UP=Vector((0,0,1))
TAU=math.tau

def pine(variant):
    rng=random.Random(9629+variant);col=bpy.data.collections.new('Сосна приморская '+str(variant+1))
    h=9.2+variant*.48;wind=Vector((.61,.24,0))
    def trunk(z):return wind*(z/h)**1.8+Vector((.11*math.sin(z*.56),.07*math.sin(z*.89),z))
    verts=[];faces=[]
    for row in range(23):
        z=(row/22)*h;stem=trunk(z);radius=.025+.235*(1-row/22)**1.14
        for j in range(20):
            a=j*TAU/20;r=radius*(1+.047*math.sin(5*a+z*.6))
            verts.append(stem+Vector((r*math.cos(a),r*math.sin(a),0)))
        if row:
            for j in range(20):
                a=(row-1)*20+j;b=(row-1)*20+(j+1)%20;faces.append((a,b,b+20,a+20))
    shell(col,'Ствол сосны',verts,faces,'timber')
    leaves=[([],[]) for _ in range(3)];branches=[];tips=[]
    def spray(center,along,width,length,depth,layer):
        vs,fs=leaves[layer];start=len(vs);tangent=Vector((-along.y,along.x,0));phase=rng.uniform(-6,6)
        vs.append(center-UP*depth*.67)
        n=27;rings=6
        for row in range(rings):
            lat=-1.12+row*2.24/(rings-1);rad=math.cos(lat)
            for j in range(n):
                a=TAU*j/n;lobes=.92+.145*math.cos(a*5+phase)+.087*math.sin(a*8+lat*1.8+phase)
                x=rad*math.cos(a)*length*lobes;y=rad*math.sin(a)*width*lobes
                p=center+along*x+tangent*y
                p.z+=math.sin(lat)*depth+.19*math.cos(a+phase)*rad+.08*math.sin(4*a+phase)*rad
                p+=UP*(.14*noise.noise_vector(p*3.3).z)
                vs.append(p)
        top=len(vs);vs.append(center+UP*depth)
        for j in range(n):
            fs.append((start,start+1+(j+1)%n,start+1+j))
            for r in range(rings-1):
                a=start+1+r*n+j;b=start+1+r*n+(j+1)%n;fs.append((a,b,b+n,a+n))
            a=start+1+(rings-1)*n+j;b=start+1+(rings-1)*n+(j+1)%n;fs.append((a,b,top))
    for i in range(39):
        t=i/39;z=h*(.40+.59*t);ang=i*2.39996+rng.uniform(-.35,.35)
        along=Vector((math.cos(ang),math.sin(ang),0));side=along.cross(UP)
        length=(.56+2.5*(1-t)**.62)*rng.uniform(.76,1.19);base=trunk(z)
        end=base+along*length+wind*.48+UP*(.36+.24*t)
        bend=base.lerp(end,.43)-UP*.24;branches.append([base,bend,end])
        for j in (-1,0,1):
            q=base.lerp(end,.78+.11*(j==0))+side*j*length*.19+UP*rng.uniform(-.13,.16)
            tips.append([bend,q]);spray(q,along,.29+length*.19,.38+length*.27,.20+length*.095,(i+abs(j))%3)
    line(col,'Несущие ветви сосны',branches,'timber',.066);line(col,'Разветвления',tips,'timber',.036)
    for i,(vs,fs) in enumerate(leaves):shell(col,'Ярусы хвои',vs,fs,('needles_shade','needles_green','needles_wind')[i])
    return col,h

def pine_material(mat,kind):
    mat.use_nodes=True;nodes=mat.node_tree.nodes;links=mat.node_tree.links
    bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    a,b={'needles_shade':((.013,.033,.021),(.083,.128,.056)),
         'needles_green':((.024,.051,.029),(.117,.165,.068)),
         'needles_wind':((.031,.053,.030),(.134,.161,.073))}[kind]
    nt=nodes.new('ShaderNodeTexNoise');nt.inputs['Scale'].default_value=19;nt.inputs['Detail'].default_value=3.8
    geo=nodes.new('ShaderNodeNewGeometry');links.new(geo.outputs['Position'],nt.inputs[0])
    ramp=nodes.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.27;ramp.color_ramp.elements[0].color=(*a,1)
    ramp.color_ramp.elements[1].position=.70;ramp.color_ramp.elements[1].color=(*b,1);links.new(nt.outputs['Fac'],ramp.inputs[0])
    links.new(ramp.outputs[0],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=.90;bs.inputs['Specular IOR Level'].default_value=.17
    bm=nodes.new('ShaderNodeBump');bm.inputs['Strength'].default_value=.31;bm.inputs['Distance'].default_value=.032
    links.new(nt.outputs['Fac'],bm.inputs['Height']);links.new(bm.outputs[0],bs.inputs['Normal'])
