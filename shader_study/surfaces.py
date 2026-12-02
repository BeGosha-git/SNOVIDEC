"""Four related material treatments, with a single geometry and light rig."""
import math
from pathlib import Path
import bpy
import numpy as np

HERE=Path(__file__).resolve().parent
FRAMES=(1,25,49,73)
def animate(socket,values):
    for frame,value in zip(FRAMES,values):
        socket.default_value=value;socket.keyframe_insert(data_path='default_value',frame=frame)

def simple(name,color,rough=.58,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal;m.diffuse_color=(*color,1)
    return m,bs

def scanned(name,source,tile,tints,roughness,metal=0):
    m,bs=simple(name,tints[0],.6,metal);m['source_asset']=source;m['tile_metres']=tile
    tree=m.node_tree;n=tree.nodes;l=tree.links
    tex=n.new('ShaderNodeTexCoord');tex.location=(-1100,0)
    mapping=n.new('ShaderNodeVectorMath');mapping.operation='SCALE';mapping.inputs['Scale'].default_value=1/tile;mapping.location=(-880,0)
    l.new(tex.outputs['UV'],mapping.inputs[0]);images={}
    for i,key in enumerate(('color','rough','normal')):
        path=next((HERE/'sources'/source).glob(key+'.*'))
        im=bpy.data.images.load(str(path),check_existing=True)
        if key!='color':im.colorspace_settings.name='Non-Color'
        node=n.new('ShaderNodeTexImage');node.image=im;node.label=key;node.location=(-620,320-270*i);l.new(mapping.outputs[0],node.inputs['Vector']);images[key]=node
    tint=n.new('ShaderNodeMixRGB');tint.name='Цвет материала по версии';tint.blend_type='MULTIPLY';tint.location=(-180,330)
    tint.inputs[0].default_value=.79;l.new(images['color'].outputs[0],tint.inputs[1]);animate(tint.inputs[2],[(*x,1) for x in tints]);l.new(tint.outputs[0],bs.inputs['Base Color'])
    rough=n.new('ShaderNodeMath');rough.operation='MULTIPLY';rough.location=(-130,85);l.new(images['rough'].outputs[0],rough.inputs[0])
    animate(rough.inputs[1],roughness);l.new(rough.outputs[0],bs.inputs['Roughness'])
    normal=n.new('ShaderNodeNormalMap');normal.inputs['Strength'].default_value=.60;normal.location=(-150,-150)
    l.new(images['normal'].outputs[0],normal.inputs['Color']);l.new(normal.outputs[0],bs.inputs['Normal'])
    return m

def make():
    colored=lambda a,b,c,d:[a,b,c,d]
    stone=colored((.70,.64,.49),(.66,.59,.45),(.99,.67,.35),(.53,.64,.72))
    wall=colored((.81,.77,.65),(.75,.67,.53),(.99,.73,.46),(.52,.64,.71))
    wet=colored((.54,.58,.50),(.63,.57,.46),(.77,.62,.40),(.53,.65,.77))
    iron=colored((.41,.47,.39),(.41,.39,.29),(.24,.59,.53),(.38,.48,.57))
    wood=colored((.49,.35,.22),(.52,.47,.38),(.57,.33,.17),(.39,.38,.37))
    m={'stone':scanned('01 · мокрый известняк','castle_brick_02_white',3.2,stone,[.77,.92,.58,.77]),
       'wall':scanned('02 · обнажившаяся кладка','plaster_stone_wall_02',2.75,wall,[.87,.96,.83,.84]),
       'road':scanned('03 · притёртая брусчатка','cobblestone_floor_08',2.0,wet,[.60,.89,.48,.51]),
       'rust':scanned('04 · сталь со швами ржавчины','rusty_metal_03',.88,iron,[.78,.92,.59,.79],.62),
       'wood':scanned('05 · волокна двери и ставен','weathered_planks',1.6,wood,[.91,.97,.76,.93])}
    m['bronze'],bs=simple('06 · латунь под окислением',(.36,.21,.07),.36,.77)
    t=m['bronze'].node_tree;n=t.nodes;l=t.links
    g=n.new('ShaderNodeNewGeometry');noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=5.7;noise.inputs['Detail'].default_value=5.2;l.new(g.outputs['Position'],noise.inputs['Vector'])
    ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.30;ramp.color_ramp.elements[0].color=(.13,.062,.025,1);ramp.color_ramp.elements[1].position=.73;ramp.color_ramp.elements[1].color=(.075,.19,.139,1)
    mid=ramp.color_ramp.elements.new(.52);mid.color=(.43,.24,.086,1);l.new(noise.outputs[0],ramp.inputs[0]);l.new(ramp.outputs[0],bs.inputs['Base Color'])
    wear=n.new('ShaderNodeBump');wear.inputs['Distance'].default_value=.002;wear.inputs['Strength'].default_value=.24;l.new(noise.outputs[0],wear.inputs['Height']);l.new(wear.outputs[0],bs.inputs['Normal'])
    m['enamel'],bs=simple('07 · облупившаяся эмаль',(.07,.21,.18),.45,.35)
    t=m['enamel'].node_tree;n=t.nodes;l=t.links
    gn=n.new('ShaderNodeNewGeometry');chips=n.new('ShaderNodeTexNoise');chips.inputs['Scale'].default_value=16;chips.inputs['Detail'].default_value=5;l.new(gn.outputs['Position'],chips.inputs[0])
    cr=n.new('ShaderNodeValToRGB');cr.color_ramp.elements[0].position=.37;cr.color_ramp.elements[0].color=(.22,.101,.04,1);cr.color_ramp.elements[1].position=.42;cr.color_ramp.elements[1].color=(.044,.126,.109,1)
    for frame,c in zip(FRAMES,[(.05,.13,.108,1),(.115,.10,.077,1),(.04,.32,.28,1),(.065,.15,.162,1)]):
        cr.color_ramp.elements[1].color=c;cr.color_ramp.elements[1].keyframe_insert(data_path='color',frame=frame)
    l.new(chips.outputs[0],cr.inputs[0]);l.new(cr.outputs[0],bs.inputs['Base Color']);animate(bs.inputs['Roughness'],[.54,.63,.29,.53])
    for key,color,r,met in [('lead',(.055,.064,.06),.54,.64),('trim',(.17,.112,.058),.42,.63),('slate',(.073,.10,.107),.65,.14),('cloth',(.47,.41,.30),.94,0),('dark',(.033,.031,.024),.93,0),('scar',(.41,.36,.25),.74,0),('ivory',(.68,.58,.37),.47,.15),('moss',(.095,.135,.061),.92,0)]:
        m[key],_=simple(key,color,r,met)
    m['glass'],bs=simple('Стекло павильона',(.62,.74,.65),.12,0);bs.inputs['Transmission Weight'].default_value=.88;bs.inputs['IOR'].default_value=1.51
    m['lit'],bs=simple('Мутное стекло рабочего света',(.69,.42,.15),.28)
    bs.inputs['Emission Color'].default_value=(1,.44,.11,1);bs.inputs['Emission Strength'].default_value=2.5
    m['canal'],bs=simple('Вода канала',(.020,.065,.059),.16,.23)
    m['memory'],bsm=simple('04 · Лужа, удерживающая отражение',(.023,.034,.031),.065,.63)
    for key in ('canal','memory'):
        tree=m[key].node_tree;no=tree.nodes.new('ShaderNodeTexNoise');no.inputs['Scale'].default_value=3 if key=='canal' else 18
        geo=tree.nodes.new('ShaderNodeNewGeometry');tree.links.new(geo.outputs['Position'],no.inputs[0])
        bump=tree.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.19;bump.inputs['Distance'].default_value=.055 if key=='canal' else .0012
        tree.links.new(no.outputs[0],bump.inputs['Height']);tree.links.new(bump.outputs[0],tree.nodes.get('Principled BSDF').inputs['Normal'])
    return m

def history_surface(mat,image):
    t=mat.node_tree;n=t.nodes;l=t.links
    texture=n.new('ShaderNodeTexImage');texture.image=image;texture.name='Прежнее положение вентиля, линейный рендер'
    uv=n.new('ShaderNodeTexCoord');l.new(uv.outputs['Window'],texture.inputs['Vector'])
    em=n.new('ShaderNodeEmission');l.new(texture.outputs[0],em.inputs['Color'])
    mix=n.new('ShaderNodeMixShader');mix.name='Удержание памяти только в этой луже'
    control=n.new('ShaderNodeValue');control.name='Минута';animate(control.outputs[0],[0,0,0,1])
    rays=n.new('ShaderNodeLightPath');multiply=n.new('ShaderNodeMath');multiply.operation='MULTIPLY'
    l.new(control.outputs[0],multiply.inputs[0]);l.new(rays.outputs['Is Camera Ray'],multiply.inputs[1]);l.new(multiply.outputs[0],mix.inputs[0])
    l.new(n.get('Principled BSDF').outputs[0],mix.inputs[1]);l.new(em.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],n.get('Material Output').inputs[0])

def engraving(scene,size):
    """Dark-tone hatching multiplies the path-traced illumination; retained in native compositor."""
    t=bpy.data.node_groups.new('02 · Гравюра только в тенях','CompositorNodeTree');scene.compositing_node_group=t
    t.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    n=t.nodes;l=t.links;render=n.new('CompositorNodeRLayers');render.location=(-900,180)
    mono=n.new('CompositorNodeRGBToBW');l.new(render.outputs['Image'],mono.inputs[0]);remap=n.new('ShaderNodeValToRGB')
    remap.color_ramp.elements[0].position=.025;remap.color_ramp.elements[0].color=(.87,.87,.87,1);remap.color_ramp.elements[1].position=.32;remap.color_ramp.elements[1].color=(0,0,0,1);l.new(mono.outputs[0],remap.inputs[0])
    lin=np.arange(size,dtype=np.float32);y,x=np.meshgrid(lin,lin,indexing='ij')
    wave=(1+np.cos((x*.84+y*.57+1.8*np.sin(x/57+y/93))*1.55))/2
    secondary=(1+np.cos((x*.72-y*.66+.9*np.sin(y/71))*1.30))/2
    lines=.96-.65*wave**4-.12*secondary**7
    rgba=np.stack([lines,lines*.98,lines*.95,np.ones_like(lines)],axis=-1).astype('f')
    paper=bpy.data.images.new('Медная доска · сетка резца',width=size,height=size,alpha=True);paper.pixels.foreach_set(rgba.reshape(-1));paper.pack()
    hatch=n.new('CompositorNodeImage');hatch.image=paper
    tint=n.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY';l.new(remap.outputs[0],tint.inputs[0]);l.new(render.outputs['Image'],tint.inputs[1]);l.new(hatch.outputs['Image'],tint.inputs[2])
    mix=n.new('ShaderNodeMixRGB');animate(mix.inputs[0],[0,1,0,0]);l.new(render.outputs['Image'],mix.inputs[1]);l.new(tint.outputs[0],mix.inputs[2])
    out=n.new('NodeGroupOutput');l.new(mix.outputs[0],out.inputs[0])
