"""Metric scans blended by shore distance, foot traffic, slope and coherent ground patches."""
from pathlib import Path
import bpy

def apply_ground(material):
    sources=Path(__file__).resolve().parent/'sources'
    tree=material.node_tree;nodes=tree.nodes;nodes.clear();link=tree.links.new
    def node(kind,label):
        n=nodes.new(kind);n.label=label;return n
    def set_value(socket,value):
        if hasattr(value,'node'):link(value,socket)
        else:socket.default_value=value
    def blend(a,b,fac):
        n=node('ShaderNodeMixRGB','Переход грунта')
        for s,v in zip(n.inputs,(fac,a,b)):set_value(s,v)
        return n.outputs[0]
    def remap(value,lo,hi,a,b):
        n=node('ShaderNodeMapRange','Граница материала')
        for k,v in enumerate((value,lo,hi,a,b)):set_value(n.inputs[k],v)
        n.clamp=True;return n.outputs[0]
    def mathop(op,a,b):
        n=node('ShaderNodeMath',op);n.operation=op;set_value(n.inputs[0],a);set_value(n.inputs[1],b);return n.outputs[0]
    def attr(name):
        n=node('ShaderNodeAttribute',name);n.attribute_name=name;return n.outputs['Fac']
    geom=node('ShaderNodeNewGeometry','Координаты в метрах');pos=geom.outputs['Position']
    def noise(freq,detail):
        n=node('ShaderNodeTexNoise','Пятна отложений');link(pos,n.inputs[0]);n.inputs['Scale'].default_value=freq;n.inputs['Detail'].default_value=detail;return n.outputs['Fac']
    def scan(name,period,angle):
        r=node('ShaderNodeVectorRotate','Ориентация пласта');r.rotation_type='Z_AXIS';link(pos,r.inputs['Vector']);r.inputs['Angle'].default_value=angle
        n=node('ShaderNodeVectorMath','Метры на повтор');n.operation='SCALE';link(r.outputs[0],n.inputs[0]);n.inputs['Scale'].default_value=1/period
        textures=[]
        for role in ('color','rough','height'):
            tex=node('ShaderNodeTexImage',name+' '+role);img=bpy.data.images.load(str(sources/name/(role+'.jpg')),check_existing=True)
            if role!='color':img.colorspace_settings.name='Non-Color'
            tex.image=img;tex.interpolation='Linear';link(n.outputs[0],tex.inputs['Vector']);textures.append(tex.outputs[0])
        return textures
    shore=scan('coast_sand_rocks_02',3.2,.47);mud=scan('brown_mud_rocks_01',2.8,-.78)
    meadow=scan('aerial_grass_rock',24,.19);rock=scan('rocky_terrain_02',4.2,1.37)
    def stain(color,pigment,strength):
        n=node('ShaderNodeMixRGB','Пигмент влажного покрова');n.blend_type='MULTIPLY'
        n.inputs[0].default_value=strength;link(color,n.inputs[1]);n.inputs[2].default_value=(*pigment,1);return n.outputs[0]
    meadow[0]=stain(meadow[0],(.26,.51,.34),.84)
    rock[0]=stain(rock[0],(.55,.63,.62),.64)
    patch=noise(.063,4);large=noise(.013,3)
    path=attr('worn_path');inland=attr('coast_inland')
    grass=mathop('MULTIPLY',remap(blend(patch,large,.46),.32,.64,.04,.99),mathop('SUBTRACT',1,path))
    slope=node('ShaderNodeSeparateXYZ','Уклон скалы');link(geom.outputs['Normal'],slope.inputs[0])
    exposure=mathop('MAXIMUM',remap(slope.outputs['Z'],.65,.92,.93,.03),mathop('MULTIPLY',attr('high_country'),remap(large,.42,.68,.08,.83)))
    color,rough,height=[blend(shore[i],blend(blend(mud[i],meadow[i],grass),rock[i],exposure),inland) for i in range(3)]
    bs=node('ShaderNodeBsdfPrincipled','Нанос, тропа, дёрн, порода')
    link(color,bs.inputs['Base Color']);link(remap(rough,.0,1,.38,.96),bs.inputs['Roughness'])
    bump=node('ShaderNodeBump','Камешки и рельеф почвы');bump.inputs['Distance'].default_value=.046;bump.inputs['Strength'].default_value=.55
    link(height,bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
    out=node('ShaderNodeOutputMaterial','Поверхность');link(bs.outputs[0],out.inputs[0])
    # Give the editable network a left-to-right layout.
    depth={};cols={}
    def layout(n,d):
        if depth.get(n,-1)>=d:return
        depth[n]=d
        for inp in n.inputs:
            for edge in inp.links:layout(edge.from_node,d+1)
    layout(out,0)
    for n,d in depth.items():
        row=cols.get(d,0);n.location=(-d*235,-row*285);cols[d]=row+1
