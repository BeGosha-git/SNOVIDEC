"""Native Blender PBR graphs, with separate surface, held-minute and pump controls."""
import bpy
from pathlib import Path

def layout(tree):
    nodes=list(tree.nodes);depth={}
    def depth_of(n):
        if n in depth:return depth[n]
        links=[l.from_node for s in n.inputs for l in s.links]
        depth[n]=1+max((depth_of(src) for src in links),default=-1);return depth[n]
    columns={}
    for n in nodes:columns.setdefault(depth_of(n),[]).append(n)
    for col,items in columns.items():
        y=0
        for n in items:
            n.location=(col*245,y);n.width=195;y-=max(190,84+len(n.inputs)*20)
def node(tree,typ,label=''):
    n=tree.nodes.new(typ)
    if label:n.label=label
    return n
def put(tree,val,socket):
    if isinstance(val,bpy.types.NodeSocket):tree.links.new(val,socket)
    else:socket.default_value=val
def math_node(tree,op,a,b=None,c=None,label=''):
    n=node(tree,'ShaderNodeMath',label);n.operation=op
    for i,val in enumerate((a,b,c)):
        if val is not None:put(tree,val,n.inputs[i])
    return n.outputs[0]
def mix(tree,fac,a,b,label=''):
    n=node(tree,'ShaderNodeMixRGB',label)
    for i,val in enumerate((fac,a,b)):put(tree,val,n.inputs[i])
    return n.outputs[0]
def tint(tree,color,factor):
    n=node(tree,'ShaderNodeVectorMath','Плотность патины');n.operation='SCALE'
    put(tree,color,n.inputs[0]);put(tree,factor,n.inputs['Scale']);return n.outputs['Vector']
def sock(tree,name,direction,typ,default=None):
    s=tree.interface.new_socket(name=name,in_out=direction,socket_type=typ)
    if default is not None:s.default_value=default
    return s
def group(name,inputs,outputs):
    g=bpy.data.node_groups.new(name,'ShaderNodeTree');g.use_fake_user=True
    for title,typ,value in inputs:sock(g,title,'INPUT',typ,value)
    for title,typ in outputs:sock(g,title,'OUTPUT',typ)
    return g,node(g,'NodeGroupInput').outputs,node(g,'NodeGroupOutput').inputs
def build_groups():
    f='NodeSocketFloat';c='NodeSocketColor'
    g,a,b=group('01 · Патина памяти',[
       ('Цвет',c,(.4,.3,.21,1)),('Шероховатость',f,.65),('Металл',f,0),('AO',f,1),
       ('Контакт',f,.5),('Влага',f,.40),('Патина',f,.40),('Маска рук',f,0),('Маска низа',f,0)],
       [('Цвет',c),('Шероховатость',f),('Металл',f)])
    geo=node(g,'ShaderNodeNewGeometry','Крупное пятно в мировых метрах')
    noise=node(g,'ShaderNodeTexNoise','Неравномерное осаждение');put(g,geo.outputs['Position'],noise.inputs['Vector']);noise.inputs['Scale'].default_value=4.6
    damp=math_node(g,'MULTIPLY',a['Влага'],a['Маска низа'],label='Капиллярная полоса')
    contact=math_node(g,'MULTIPLY',a['Контакт'],a['Маска рук'])
    deposit=math_node(g,'MULTIPLY',math_node(g,'MULTIPLY',noise.outputs['Fac'],a['Патина']),math_node(g,'SUBTRACT',1,contact))
    dark=math_node(g,'SUBTRACT',1,math_node(g,'ADD',math_node(g,'MULTIPLY',deposit,.33),math_node(g,'MULTIPLY',damp,.34)))
    occlude=math_node(g,'MULTIPLY_ADD',a['AO'],.31,.69)
    put(g,tint(g,a['Цвет'],math_node(g,'MULTIPLY',dark,occlude)),b['Цвет'])
    rough=math_node(g,'SUBTRACT',math_node(g,'ADD',a['Шероховатость'],math_node(g,'MULTIPLY',.11,deposit)),math_node(g,'ADD',math_node(g,'MULTIPLY',.45,damp),math_node(g,'MULTIPLY',.18,contact)))
    put(g,math_node(g,'MAXIMUM',.075,rough),b['Шероховатость']);put(g,math_node(g,'MULTIPLY',a['Металл'],math_node(g,'SUBTRACT',1,math_node(g,'MULTIPLY',deposit,.40))),b['Металл']);layout(g)
    minute,a,b=group('04 · Стеклянная минута',[('Цвет',c,(.3,.4,.35,1)),('Шероховатость',f,.4),('Маска якоря',f,0),('Удержание',f,1),('Фаза яви',f,.42),('Сохранённая фаза',f,.14)],[('Цвет',c),('Шероховатость',f)])
    active=math_node(minute,'MULTIPLY',a['Маска якоря'],a['Удержание']);delta=math_node(minute,'ABSOLUTE',math_node(minute,'SUBTRACT',a['Фаза яви'],a['Сохранённая фаза']))
    coords=node(minute,'ShaderNodeTexCoord').outputs['Generated'];sep=node(minute,'ShaderNodeSeparateXYZ');put(minute,coords,sep.inputs[0])
    band=math_node(minute,'SINE',math_node(minute,'ADD',math_node(minute,'MULTIPLY',sep.outputs['X'],25.),math_node(minute,'MULTIPLY',delta,6.283)))
    strength=math_node(minute,'MULTIPLY',active,math_node(minute,'MULTIPLY_ADD',band,.2,.28))
    put(minute,mix(minute,strength,a['Цвет'],(.32,.46,.39,1),'Замершая полоса отражения'),b['Цвет'])
    put(minute,math_node(minute,'MAXIMUM',.065,math_node(minute,'SUBTRACT',a['Шероховатость'],math_node(minute,'MULTIPLY',active,.24))),b['Шероховатость']);layout(minute)
    eng,a,b=group('05 · Живая инженерия',[('Цвет',c,(.35,.28,.21,1)),('Шероховатость',f,.48),('Подключено',f,1),('Секунды цикла',f,45),('Маска сальника',f,0)],[('Цвет',c),('Шероховатость',f)])
    sec=math_node(eng,'MODULO',a['Секунды цикла'],96.)
    ramp=math_node(eng,'MINIMUM',1.,math_node(eng,'DIVIDE',sec,32.))
    drain=math_node(eng,'MAXIMUM',0.,math_node(eng,'MINIMUM',1.,math_node(eng,'DIVIDE',math_node(eng,'SUBTRACT',84.,sec),16.)))
    pressure=math_node(eng,'MULTIPLY',ramp,drain)
    pulse=math_node(eng,'MULTIPLY_ADD',math_node(eng,'SINE',math_node(eng,'MULTIPLY',sec,5.3)),.11,.89)
    film=math_node(eng,'MULTIPLY',math_node(eng,'MULTIPLY',pressure,pulse),math_node(eng,'MULTIPLY',a['Подключено'],a['Маска сальника']))
    put(eng,tint(eng,a['Цвет'],math_node(eng,'SUBTRACT',1.,math_node(eng,'MULTIPLY',film,.31))),b['Цвет'])
    put(eng,math_node(eng,'MAXIMUM',.07,math_node(eng,'SUBTRACT',a['Шероховатость'],math_node(eng,'MULTIPLY',film,.31))),b['Шероховатость']);layout(eng)
    return g,minute,eng

def build_material(id,src,group01):
    mat=bpy.data.materials.new(id);mat.use_nodes=True
    t=mat.node_tree;t.nodes.clear()
    ub=node(t,'ShaderNodeUVMap','Метрический UV0');ub.uv_map='UV_m'
    imgs=[]
    for channel in ('basecolor','normal','orm'):
        img=bpy.data.images.load(str(src/id/(channel+'.png')),check_existing=True)
        img.name=id+'_'+channel
        if channel!='basecolor':img.colorspace_settings.name='Non-Color'
        if not img.packed_file:img.pack()
        it=node(t,'ShaderNodeTexImage',channel);it.image=img;put(t,ub.outputs[0],it.inputs[0]);imgs.append(it)
    split=node(t,'ShaderNodeSeparateColor','R: AO  G: rough  B: metal');put(t,imgs[2].outputs['Color'],split.inputs[0])
    normal=node(t,'ShaderNodeNormalMap','OpenGL / tangent');normal.uv_map='UV_m';normal.inputs['Strength'].default_value=.65;put(t,imgs[1].outputs[0],normal.inputs['Color'])
    masks=node(t,'ShaderNodeVertexColor','R: контакт  G: низ  B: узел');masks.layer_name='WearMasks'
    msep=node(t,'ShaderNodeSeparateColor');put(t,masks.outputs['Color'],msep.inputs[0])
    pat=node(t,'ShaderNodeGroup','01 · поверхность');pat.node_tree=group01
    for value,dest in [(imgs[0].outputs[0],'Цвет'),(split.outputs['Green'],'Шероховатость'),(split.outputs['Blue'],'Металл'),(split.outputs['Red'],'AO'),(msep.outputs['Red'],'Маска рук'),(msep.outputs['Green'],'Маска низа')]:
        put(t,value,pat.inputs[dest])
    bs=node(t,'ShaderNodeBsdfPrincipled');bs.name='PBR'
    for source,dest in [('Цвет','Base Color'),('Шероховатость','Roughness'),('Металл','Metallic')]:put(t,pat.outputs[source],bs.inputs[dest])
    put(t,normal.outputs['Normal'],bs.inputs['Normal'])
    out=node(t,'ShaderNodeOutputMaterial');put(t,bs.outputs[0],out.inputs['Surface']);layout(t)
    # Material-preview swatch uses the average of the actual local base colour map.
    pixels=imgs[0].image.pixels;step=max(4,len(pixels)//240//4*4);inds=range(0,len(pixels)-3,step)
    mat.diffuse_color=tuple(sum(pixels[i+c] for i in inds)/len(inds) for c in range(3))+(1.,)
    mat.use_fake_user=True;return mat
def special(base,group,idx):
    mat=base.copy();mat.name=base.name+'__'+idx;t=mat.node_tree
    bs=t.nodes['PBR'];pat=next(n for n in t.nodes if n.type=='GROUP')
    mask=next(n for n in t.nodes if n.type=='SEPARATE_COLOR' and n.inputs[0].links[0].from_node.type=='VERTEX_COLOR')
    n=node(t,'ShaderNodeGroup',group.name);n.node_tree=group
    for k,socket in [('Цвет','Base Color'),('Шероховатость','Roughness')]:
        put(t,pat.outputs[k],n.inputs[k]);put(t,n.outputs[k],bs.inputs[socket])
    if idx=='05':
        put(t,mask.outputs['Blue'],n.inputs['Маска сальника'])
        drv=n.inputs['Секунды цикла'].driver_add('default_value').driver;drv.expression='(frame / 24) % 96'
    else:
        put(t,mask.outputs['Blue'],n.inputs['Маска якоря'])
        drv=n.inputs['Фаза яви'].driver_add('default_value').driver;drv.expression='(frame / 168) % 1'
    layout(t);return mat

