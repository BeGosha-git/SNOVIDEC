"""District D01. Metric projections on native meshes and physically separate wet, dry and oxide layers."""
from pathlib import Path
import re
import bpy

HERE=Path(__file__).resolve().parent
LIB=HERE.parent/'shader_study'/'sources'
# The period describes the visible area of the scan, not the size of one stone.
FINISH={
    'yard_gravel':('coast_sand_rocks_02',2.9,(.22,.18,.13),.78,0),
    'yard_rut':('brown_mud_rocks_01',2.8,(.135,.091,.063),.57,0),
    'roof_tin':('rusty_painted_metal',2.7,(.155,.164,.154),.59,.38),
    'painted_roof':('rusty_painted_metal',2.7,(.16,.267,.234),.52,.46),
    'stone':('rock_face_03',2.30,(.48,.48,.39),.65,.0),
    'limestone':('rock_face_03',2.65,(.67,.59,.43),.71,.0),
    'plaster':('worn_cracked_plaster',3.75,(.57,.57,.49),.79,0),
    'plaster_ochre':('worn_cracked_plaster',3.35,(.52,.409,.286),.78,0),
    'plaster_sage':('blue_plaster_weathered',4.4,(.32,.42,.36),.76,0),
    'slate':('roof_slates_02',5.4,(.17,.21,.215),.63,.0),
    'terra':('rusty_painted_metal',3.1,(.34,.18,.091),.74,0),
    'brick':('castle_brick_02_white',5.8,(.42,.24,.145),.78,0),
    'timber':('weathered_planks',2.3,(.24,.148,.092),.67,0),
    'painted_timber':('weathered_planks',2.3,(.145,.25,.218),.57,0),
    'brass':('rusty_metal_03',1.8,(.55,.37,.15),.34,.82),
    'patina':('rusty_painted_metal',1.45,(.119,.235,.175),.50,.57),
    'enamel':('rusty_painted_metal',2.4,(.085,.262,.239),.43,.36),
    'iron':('rusty_metal_03',1.8,(.105,.108,.093),.53,.72),
    'cobble':('cobblestone_floor_08',6.1,(.33,.33,.28),.60,0),
    'sett_light':('rock_face_03',1.7,(.42,.39,.32),.57,0),
    'sett_dark':('rock_3',1.45,(.23,.27,.25),.54,0),
    'terrain':('rock_3',3.1,(.29,.275,.192),.81,0),
    'mortar':('rock_3',1.65,(.21,.22,.177),.86,0),
    'steps':('rock_face_03',2.4,(.45,.445,.40),.61,0),
    'quay':('plaster_stone_wall_02',6.5,(.355,.38,.32),.77,0),
    'linen':(None,1,(.44,.39,.29),.91,0),'rope':(None,1,(.255,.197,.116),.94,0),
}
ALIASES={'wood':'timber','curb':'steps','plaza':'cobble','soil':'mortar','earth':'mortar','gravel':'mortar','paver':'stone',
         'foundation':'quay','curbstone':'steps','rock':'stone','bronze':'brass','copper':'patina','leaf':'foliage',
         'black':'interior','glow':'windowlight','cobble_light':'sett_light','cobble_dark':'sett_dark',
         'reed':'foliage','endgrain':'timber','tarnish':'brass','quay_dark':'quay'}

def classify(name):
    key=re.sub(r'\.\d{3}$','',name.lower()).removeprefix('q_')
    if key=='shopglass':return 'glass'
    if key in ALIASES:return ALIASES[key]
    if key in FINISH or key in ('water','windowlight','lamp_opal','foliage','glass','interior'):return key
    return next((k for k in sorted(FINISH,key=len,reverse=True) if key.startswith(k+'_')),None)

def design(mat,kind):
    mat.use_nodes=True;tree=mat.node_tree;nodes=tree.nodes;links=tree.links;nodes.clear()
    def node(type,label,xy):
        a=nodes.new(type);a.label=label;a.location=xy;return a
    def wire(a,b):links.new(a,b)
    def mix(a,b,fac,op,xy):
        m=node('ShaderNodeMixRGB',op,xy);m.blend_type=op
        for v,s in ((fac,m.inputs[0]),(a,m.inputs[1]),(b,m.inputs[2])):
            if hasattr(v,'node'):wire(v,s)
            else:s.default_value=v
        return m.outputs[0]
    def mapval(v,lo,hi,a,b,xy):
        m=node('ShaderNodeMapRange','Диапазон',xy);m.clamp=True
        for k,num in [('From Min',lo),('From Max',hi),('To Min',a),('To Max',b)]:m.inputs[k].default_value=num
        wire(v,m.inputs[0]);return m.outputs[0]
    def noise(v,f,d,xy):
        m=node('ShaderNodeTexNoise','Неровность',xy);m.inputs['Scale'].default_value=f;m.inputs['Detail'].default_value=d
        wire(v,m.inputs['Vector']);return m.outputs['Fac']
    def vec(v,mul,xy):
        m=node('ShaderNodeVectorMath','Метрический масштаб',xy);m.operation='MULTIPLY';m.inputs[1].default_value=mul;wire(v,m.inputs[0]);return m.outputs[0]
    def bump(v,dist,strength,xy,prior=None):
        m=node('ShaderNodeBump','Глубина, м',xy);m.inputs['Distance'].default_value=dist;m.inputs['Strength'].default_value=strength
        wire(v,m.inputs['Height'])
        if prior is not None:wire(prior,m.inputs['Normal'])
        return m.outputs[0]
    out=node('ShaderNodeOutputMaterial','Выход',(1050,260));p=node('ShaderNodeBsdfPrincipled','Слой поверхности',(750,260))
    wire(p.outputs[0],out.inputs[0]);geo=node('ShaderNodeNewGeometry','Мировые координаты',(-1400,180));pos=geo.outputs['Position']
    if kind in ('water','glass','windowlight','lamp_opal','foliage','interior'):
        color={'water':(.022,.082,.074),'glass':(.48,.60,.54),'windowlight':(.77,.49,.25),'lamp_opal':(.81,.57,.31),'foliage':(.111,.157,.073),'interior':(.031,.034,.026)}[kind]
        p.inputs['Base Color'].default_value=(*color,1);p.inputs['Roughness'].default_value={'water':.12,'glass':.115,'windowlight':.36,'lamp_opal':.26,'foliage':.86,'interior':.88}[kind]
        if kind=='lamp_opal':
            p.inputs['Emission Color'].default_value=(1,.46,.128,1);p.inputs['Emission Strength'].default_value=4.8
        if kind=='glass':
            p.inputs['Transmission Weight'].default_value=.83;p.inputs['IOR'].default_value=1.515
            wire(bump(noise(pos,8,4,(-950,80)),.0017,.18,(300,-100)),p.inputs['Normal'])
        if kind=='water':
            p.inputs['IOR'].default_value=1.333;p.inputs['Transmission Weight'].default_value=.30;p.inputs['Coat Weight'].default_value=.35
            sw=noise(vec(pos,(.42,1.25,1),(-1250,120)),1.8,4,(-920,140))
            ripple=noise(vec(pos,(2.,.62,1),(-1250,-130)),7.8,3,(-900,-140))
            wire(mix((.009,.047,.044,1),(.045,.16,.138,1),noise(pos,.14,4,(-870,400)),'MIX',(280,380)),p.inputs['Base Color'])
            wire(bump(ripple,.014,.34,(360,-110),bump(sw,.12,.46,(40,-110))),p.inputs['Normal'])
        if kind=='foliage':
            p.inputs['Specular IOR Level'].default_value=.24
            wire(mix((.045,.088,.035,1),(.22,.27,.118,1),noise(pos,6,4,(-400,50)),'MIX',(200,120)),p.inputs['Base Color'])
        if kind=='windowlight':
            p.inputs['Emission Color'].default_value=(1,.47,.164,1);p.inputs['Emission Strength'].default_value=.86
        mat.diffuse_color=(*color,1);return
    src,period,tint,rough,metal=FINISH[kind];mat.diffuse_color=(*tint,1);p.inputs['Metallic'].default_value=metal
    if not src:
        p.inputs['Base Color'].default_value=(*tint,1);p.inputs['Roughness'].default_value=rough
        wire(bump(noise(pos,160,2,(-400,90)),.0014,.22,(400,-100)),p.inputs['Normal']);return
    folder=HERE/'sources'/src
    if not folder.exists():folder=LIB/src
    uv=vec(pos,(1/period,)*3,(-1200,500))
    def data(key,j):
        path=next(folder.glob(key+'.*'),None)
        if path is None:return None
        im=bpy.data.images.load(str(path),check_existing=True)
        if key!='color':im.colorspace_settings.name='Non-Color'
        tx=node('ShaderNodeTexImage',src+' · '+key,(-910,640-j*270));tx.image=im;tx.projection='BOX';tx.projection_blend=.16
        wire(uv,tx.inputs['Vector']);return tx.outputs[0]
    albedo=data('color',0);rr=data('rough',1);height=data('height',2)
    mono=node('ShaderNodeRGBToBW','Зерно породы',(-620,540));wire(albedo,mono.inputs[0])
    grain=mapval(mono.outputs[0],.035,.49,.18,1.42,(-430,560))
    pigment=mix((*tint,1),grain,.53 if kind.startswith('plaster') else .83,'MULTIPLY',(-210,520))
    surface=mix(pigment,albedo,.29 if kind in ('cobble','brick','slate','quay') else .15,'MIX',(0,520))
    weather=noise(vec(pos,(2.4,2.4,.63),(-1050,-450)),1.6,5,(-760,-430))
    runoff=mapval(weather,.23,.7,.48,1.08,(-490,-430))
    surface=mix(surface,runoff,.43,'MULTIPLY',(270,490))
    if kind=='terrain':
        meadow=noise(pos,.088,5,(-800,-730))
        green=mix((.06,.073,.031,1),(.17,.195,.074,1),meadow,'MIX',(60,760))
        surface=mix(surface,green,mapval(meadow,.25,.70,.24,.88,(-120,720)),'MIX',(360,750))
    variance=mapval(rr,.05,.9,max(.12,rough-.33),min(.94,rough+.20),(-160,170))
    if kind in ('cobble','steps','quay','sett_dark','sett_light','timber'):
        mask=mapval(noise(pos,.74,4,(-920,-690)),.48,.65,.015,.51 if kind=='timber' else .73,(-270,-690))
        surface=mix(surface,(.39,.44,.41,1),mask,'MULTIPLY',(450,540))
        variance=mix(variance,(.125,.125,.125,1),mask,'MIX',(240,180))
        wire(mask,p.inputs['Coat Weight']);p.inputs['Coat Roughness'].default_value=.11
    if kind=='patina':
        oxidized=mapval(weather,.34,.62,.10,.92,(-310,-760))
        worn=mix((.255,.112,.039,1),grain,.68,'MULTIPLY',(80,760))
        surface=mix(worn,surface,oxidized,'MIX',(470,700))
    if kind=='quay':
        elev=node('ShaderNodeSeparateXYZ','Отметка прилива',(-880,-840));wire(pos,elev.inputs[0])
        line=mapval(elev.outputs['Z'],.12,1.28,.88,.0,(-460,-800))
        surface=mix(surface,(.19,.24,.15,1),line,'MULTIPLY',(450,750))
        variance=mix(variance,(.28,.28,.28,1),line,'MIX',(240,-60))
    if kind.startswith('plaster'):
        coord=node('ShaderNodeTexCoord','Высота местной стены',(-1220,-900))
        elev=node('ShaderNodeSeparateXYZ','Цоколь, карниз',(-900,-930));wire(coord.outputs['Generated'],elev.inputs[0])
        low=mapval(elev.outputs['Z'],.02,.28,.82,.01,(-400,-920))
        deposits=mix((.35,.33,.24,1),(.70,.73,.57,1),weather,'MIX',(200,800))
        surface=mix(surface,deposits,low,'MULTIPLY',(510,720))
    wire(surface,p.inputs['Base Color'])
    wire(variance,p.inputs['Roughness'])
    if metal:
        wire(mapval(weather,.27,.71,max(.08,metal-.43),min(.95,metal+.17),(-120,-300)),p.inputs['Metallic'])
    relief=height if height is not None else mono.outputs[0]
    wire(bump(relief,.022 if kind in ('cobble','quay','brick','stone') else .006,.48,(430,-120)),p.inputs['Normal'])
    mat['scan_id']=src;mat['projection_m']=period

def all_materials():
    result={}
    for m in list(bpy.data.materials):
        if m.name.startswith('needles_'):
            from pinewood import pine_material
            pine_material(m,m.name);result[m.name]='морская хвоя';continue
        kind=classify(m.name)
        if kind=='terrain':
            from ground_material import apply_ground
            m.use_nodes=True;apply_ground(m);result[m.name]='coastal strata'
        elif kind:design(m,kind);result[m.name]=kind
    return result
