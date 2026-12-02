"""Calibrated surface and light states for the three original Meridian sets."""
from pathlib import Path
import bpy
import numpy as np

FRAMES=(1,25,49,73)
TITLES=('Патина памяти','Уголь и латунь','Эмалевый город','Стеклянная минута')
SOURCES=Path(__file__).resolve().parents[2]/'shader_study'/'sources'

def keys(owner,attribute,values):
    for frame,value in zip(FRAMES,values):
        setattr(owner,attribute,value)
        owner.keyframe_insert(data_path=attribute,frame=frame)

def family(name):
    n=name.casefold()
    sets={
        'road':('rainstone','известняк дорожный','sett'),
        'stone':('04 · тёсаный','05 · солнечный','worn limestone','installation seat','field-cut','old kiln','brick','stonecut','stonearch'),
        'wall':('известковое молоко','охра и розовая','смытая морская','lime /','plaster','slateplaster','mortar'),
        'wood':('каштан','blackberry','cedar','wetwood','edgewood','endgrain'),
        'paint':('ставни','cast vertebrae','folded green roof','ink','painted'),
        'iron':('кованое','cast-iron','iron','oxide','lead'),
        'copper':('медь ·','drawn copper','copper'),
        'gold':('фланец ·','burnished brass','bronze'),
    }
    for key,terms in sets.items():
        if any(term in n for term in terms):return key
    return None

# Surface colour in scene-linear space. A painted part receives its own finish;
# absorption, normal and existing erosion remain spatially varying in every frame.
COLORS={
    'stone':[(.45,.43,.32),(.49,.45,.36),(.70,.50,.29),(.41,.49,.55)],
    'wall':[(.53,.51,.38),(.48,.45,.37),(.79,.48,.245),(.44,.53,.58)],
    'road':[(.23,.25,.205),(.32,.29,.24),(.40,.33,.25),(.255,.32,.38)],
    'wood':[(.19,.107,.061),(.19,.165,.12),(.32,.16,.071),(.19,.19,.185)],
    'paint':[(.078,.177,.125),(.20,.185,.14),(.032,.40,.34),(.11,.205,.235)],
    'copper':[(.085,.225,.15),(.41,.245,.074),(.06,.38,.31),(.12,.21,.229)],
    'iron':[(.092,.111,.095),(.14,.136,.11),(.035,.28,.255),(.14,.19,.22)],
    'gold':[(.52,.29,.091),(.69,.40,.105),(.57,.31,.11),(.39,.32,.216)],
}
SCAN={'road':('castle_brick_02_white',3.9),'stone':('castle_brick_02_white',3.7),'wall':('plaster_stone_wall_02',3.25),
      'wood':('weathered_planks',2.15),'paint':('rusty_metal_03',1.24),'iron':('rusty_metal_03',1.35),
      'copper':('rusty_metal_03',1.52),'gold':('rusty_metal_03',1.7)}

def apply_finish(mat,kind):
    t=mat.node_tree;n=t.nodes;l=t.links;bs=n.get('Principled BSDF')
    if not bs:return
    def node(id,label,x,y):
        a=n.new(id);a.label=label;a.location=(x,y);return a
    xyz=node('ShaderNodeNewGeometry','Метровая проекция скана',0,-650)
    sc=node('ShaderNodeVectorMath','Период, м',210,-650);sc.operation='SCALE'
    asset,period=SCAN[kind];sc.inputs['Scale'].default_value=1/period;l.new(xyz.outputs['Position'],sc.inputs[0])
    tex={}
    for j,key in enumerate(('color','rough')):
        p=next((SOURCES/asset).glob(key+'.*'));im=bpy.data.images.load(str(p),check_existing=True)
        if key=='rough':im.colorspace_settings.name='Non-Color'
        if not im.packed_file:im.pack()
        a=node('ShaderNodeTexImage',asset+' · '+key,415,-620-j*225);a.image=im;a.projection='BOX';a.projection_blend=.18
        l.new(sc.outputs[0],a.inputs[0]);tex[key]=a.outputs[0]
    # Turn scan values into a modulation of the four local finishes. The
    # original authored erosion remains an independent input at the final mix.
    bw=node('ShaderNodeRGBToBW','Зерно материала',680,-550);l.new(tex['color'],bw.inputs[0])
    patch=node('ShaderNodeMapRange','Светлый срез и поры',850,-560);patch.clamp=True
    for k,v in [('From Min',.025),('From Max',.64),('To Min',.24),('To Max',1.28)]:patch.inputs[k].default_value=v
    l.new(bw.outputs[0],patch.inputs[0])
    tinted=node('ShaderNodeMixRGB','Состояния корпуса',1050,-550);tinted.blend_type='MULTIPLY';tinted.inputs[0].default_value=1
    keys(tinted.inputs[1],'default_value',[(*c,1) for c in COLORS[kind]]);l.new(patch.outputs[0],tinted.inputs[2])
    orig=bs.inputs['Base Color'];old=orig.links[0].from_socket if orig.is_linked else None
    blend=node('ShaderNodeMixRGB','Показать исходный износ',1280,-500)
    strengths=[.58,.67,.83,.78] if kind in ('paint','wall','copper','iron') else [.52,.59,.68,.70]
    keys(blend.inputs[0],'default_value',strengths)
    if old:l.new(old,blend.inputs[1])
    else:blend.inputs[1].default_value=orig.default_value
    l.new(tinted.outputs[0],blend.inputs[2]);l.new(blend.outputs[0],orig)
    rough=bs.inputs['Roughness'];prior=rough.links[0].from_socket if rough.is_linked else None
    wet=node('ShaderNodeMath','Влага на поверхности',863,-870);wet.operation='MULTIPLY';l.new(tex['rough'],wet.inputs[0])
    wet_values=([.48,.80,.42,.31] if kind=='road' else [.52,.78,.29,.47] if kind in ('paint','gold','iron','copper') else [.83,.97,.75,.85])
    keys(wet.inputs[1],'default_value',wet_values)
    rr=node('ShaderNodeMixRGB','Шероховатость по слою',1250,-835);rr.inputs[0].default_value=.70
    if prior:l.new(prior,rr.inputs[1])
    else:rr.inputs[1].default_value=(rough.default_value,)*3+(1,)
    l.new(wet.outputs[0],rr.inputs[2]);l.new(rr.outputs[0],rough)
    normal=bs.inputs['Normal'];prior=normal.links[0].from_socket if normal.is_linked else None
    bump=node('ShaderNodeBump','Микрорельеф скана',1100,-1050)
    bump.inputs['Strength'].default_value=.21;bump.inputs['Distance'].default_value=.008 if kind in ('stone','wall','road') else .0014
    if prior:l.new(prior,bump.inputs['Normal'])
    l.new(tex['color'],bump.inputs['Height']);l.new(bump.outputs[0],normal)
    mat['study_surface_family']=kind

def light_states(scene,street):
    rng={'A_salt':(1.45,2.15,2.95,.89),'C_glass':(1.22,1.88,2.35,.74),'B_lantern':(0,0,0,0)}
    for light in bpy.data.lights:
        power=light.energy;col=tuple(light.color)
        if light.type=='SUN':
            keys(light,'energy',rng[street]);keys(light,'angle',[.085,.047,.058,.12])
            keys(light,'color',[(.99,.88,.69),(.99,.91,.77),(1,.82,.61),(.76,.87,1)])
        elif power>0:
            keys(light,'energy',[power*x for x in (.89,.72,1.08,.69)])
    world=scene.world.node_tree
    output=next(x for x in world.nodes if x.type=='OUTPUT_WORLD');prior=output.inputs[0].links[0].from_socket
    env=world.nodes.new('ShaderNodeTexEnvironment')
    env.image=bpy.data.images.load(str(SOURCES/'kloofendal_overcast'/'sky.hdr'),check_existing=True)
    if not env.image.packed_file:env.image.pack()
    ambient=world.nodes.new('ShaderNodeBackground');world.links.new(env.outputs[0],ambient.inputs[0])
    factor=.12 if street=='B_lantern' else .50
    keys(ambient.inputs[1],'default_value',[factor*x for x in (.91,.78,1.19,1.14)])
    mix=world.nodes.new('ShaderNodeMixShader');mix.label='Отражённое небо пролива'
    keys(mix.inputs[0],'default_value',[.63,.47,.48,.74])
    world.links.new(prior,mix.inputs[1]);world.links.new(ambient.outputs[0],mix.inputs[2]);world.links.new(mix.outputs[0],output.inputs[0])

def engraving(scene):
    """Colour and engraving act on the actual rendered irradiance and visibility."""
    t=bpy.data.node_groups.new('Уголь · полутон и резец','CompositorNodeTree')
    scene.compositing_node_group=t;t.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    n=t.nodes;l=t.links;src=n.new('CompositorNodeRLayers');bw=n.new('CompositorNodeRGBToBW');l.new(src.outputs['Image'],bw.inputs[0])
    ink=n.new('ShaderNodeValToRGB');r=ink.color_ramp
    r.elements[0].position=.014;r.elements[0].color=(.95,.95,.95,1);r.elements[1].position=.37;r.elements[1].color=(.025,.025,.025,1)
    l.new(bw.outputs[0],ink.inputs[0])
    w=scene.render.resolution_x;h=scene.render.resolution_y;y,x=np.mgrid[:h,:w]
    primary=((1+np.cos((x*.81+y*.59)*1.11+1.6*np.sin(y/58+x/79)))*.5)**5
    cross=((1+np.cos((x*.72-y*.68)*1.37+np.sin(x/93)))*.5)**8
    a=(1-.72*primary-.17*cross).astype('f')
    paper=bpy.data.images.new('02 · резец и поперечный штрих',width=w,height=h,alpha=True)
    paper.pixels.foreach_set(np.stack([a,a,a,np.ones_like(a)],axis=-1).reshape(-1));paper.pack()
    tx=n.new('CompositorNodeImage');tx.image=paper
    pigment=n.new('ShaderNodeMixRGB');pigment.blend_type='MULTIPLY';pigment.inputs[0].default_value=1
    l.new(bw.outputs[0],pigment.inputs[1]);pigment.inputs[2].default_value=(1.10,.94,.72,1)
    warm=n.new('ShaderNodeMixRGB');warm.inputs[0].default_value=.15;l.new(pigment.outputs[0],warm.inputs[1]);l.new(src.outputs['Image'],warm.inputs[2])
    hatch=n.new('ShaderNodeMixRGB');hatch.blend_type='MULTIPLY';l.new(ink.outputs[0],hatch.inputs[0]);l.new(warm.outputs[0],hatch.inputs[1]);l.new(tx.outputs[0],hatch.inputs[2])
    choose=n.new('ShaderNodeMixRGB');keys(choose.inputs[0],'default_value',[0,1,0,0]);l.new(src.outputs['Image'],choose.inputs[1]);l.new(hatch.outputs[0],choose.inputs[2])
    out=n.new('NodeGroupOutput');l.new(choose.outputs[0],out.inputs[0])
