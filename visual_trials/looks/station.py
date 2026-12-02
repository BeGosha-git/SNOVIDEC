"""A cast harbour signal, inlaid service plate and a local remembered reflection."""
import math
import bpy
from mathutils import Vector
from finishes import keys

Z=Vector((0,0,1));TAU=math.tau
ANCHOR={'A_salt':(1.46,.68), 'B_lantern':(2.951,4.0),'C_glass':(-.094,18.0)}
def grade(street,y):
    if street=='A_salt':return 2.85-.145*y
    if street=='B_lantern':return .036*y+.12*math.sin(.29*y)+.045*math.sin(.73*y)
    return .093*y+.13*math.sin(.15*y)

def surface(scene,graph,street,x,y):
    approx=grade(street,y)
    hit,p,_,_,_,_=scene.ray_cast(graph,(x,y,approx+.48),(0,0,-1),distance=1.35)
    if not hit:raise ValueError(('no ground',street,x,y))
    return p.z

def mat(name,color,rough,metal):
    m=bpy.data.materials.new(name);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    return m,p

def mesh(col,name,verts,faces,material,smooth=False):
    data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
    data.materials.append(material);o=bpy.data.objects.new(name,data);col.objects.link(o)
    if smooth:
        for f in data.polygons:f.use_smooth=len(f.vertices)==4
    return o

def turn(col,name,origin,profile,m,segments=64):
    verts=[origin+Vector((r*math.cos(TAU*i/segments),r*math.sin(TAU*i/segments),z))
           for z,r in profile for i in range(segments)]
    faces=[(j*segments+i,j*segments+(i+1)%segments,(j+1)*segments+(i+1)%segments,(j+1)*segments+i)
           for j in range(len(profile)-1) for i in range(segments)]
    faces.extend([tuple(reversed(range(segments))),tuple(range(len(verts)-segments,len(verts)))])
    return mesh(col,name,verts,faces,m,True)

def signal(scene,street,previous=False):
    reference_anchors={'A_salt':(1.46,.68),'B_lantern':(1.46,-.24),'C_glass':(-1.05,4.92)}
    graph=bpy.context.evaluated_depsgraph_get();x,y=(reference_anchors if previous else ANCHOR)[street]
    floor=surface(scene,graph,street,x,y)
    col=bpy.data.collections.new('Пост приливной службы · четыре ремонта');scene.collection.children.link(col)
    iron,p=mat('Пост · чёрный чугун',(.059,.070,.066),.42,.68)
    brass,p=mat('Пост · бронзовый буртик',(.48,.27,.078),.28,.77)
    enamel,p=mat('Пост · старое покрытие',(.15,.23,.16),.42,.35)
    keys(p.inputs['Base Color'],'default_value',[(.042,.18,.108,1),(.145,.13,.10,1),(.036,.38,.29,1),(.096,.16,.19,1)])
    keys(p.inputs['Roughness'],'default_value',[.48,.57,.25,.43])
    glass,p=mat('Пост · линза сигнала',(.31,.14,.036),.16,.12)
    p.inputs['Transmission Weight'].default_value=.39;p.inputs['IOR'].default_value=1.49
    p.inputs['Emission Color'].default_value=(1,.40,.083,1);keys(p.inputs['Emission Strength'],'default_value',[1.9,1.1,1.60,0])
    lampmetal,p=mat('Пост · прорезь крепежа',(.055,.042,.025),.77,.39)
    tile,p=mat('Пост · лазурная глазурь',(.047,.34,.28),.21,.24)
    scar,p=mat('Пост · латунь под снятым указателем',(.42,.30,.136),.54,.52)
    base=Vector((x,y,floor))
    ring=[surface(scene,graph,street,x+.203*math.cos(k*TAU/12),y+.203*math.sin(k*TAU/12)) for k in range(12)]
    # The cast skirt reaches below all twelve supporting stones on a sloped lane.
    bottom=min(ring+[floor])-.030
    turn(col,'Опорное литьё с утопленной юбкой',base,[(bottom-floor,.19),(.022,.207),(.044,.206),(.057,.196),(.071,.18),(.077,.147),(.093,.134),(.118,.132)],iron)
    turn(col,'Ребристая стойка сигнала',base,[(.086,.115),(.118,.122),(.149,.107),(.18,.095),(.203,.092),(.212,.101),(.222,.098),(.246,.082),(.466,.074),(.494,.085),(.51,.099),(.528,.093),(.55,.078)],enamel)
    for k in range(8):
        a=TAU*k/8
        turn(col,'Анкер с шестигранной головкой',base+Vector((.162*math.cos(a),.162*math.sin(a),.057)),[(0,.016),(.010,.016),(.013,.013)],brass,6)
    turn(col,'Обойма линзы',base,[(.51,.091),(.525,.14),(.548,.155),(.569,.152),(.58,.127)],brass)
    turn(col,'Ступенчатая линза',base,[(.56,.117),(.59,.123),(.604,.132),(.614,.119),(.63,.131),(.644,.12),(.66,.134),(.675,.121),(.70,.132),(.73,.123),(.755,.112),(.766,.099)],glass)
    for k in range(6):
        a=TAU*k/6
        turn(col,'Шпилька обоймы',base+Vector((.132*math.cos(a),.132*math.sin(a),0)),[(.551,.009),(.76,.009)],iron,12)
    turn(col,'Козырёк и выпуск',base,[(.748,.118),(.757,.153),(.77,.159),(.782,.154),(.789,.137),(.823,.091),(.831,.055),(.872,.047),(.881,.054),(.897,.049),(.905,.020)],iron)
    # One removable inspection tablet on the camera side of the support.
    normal=scene.camera.matrix_world.translation-base;normal.z=0;normal.normalize()
    right=Z.cross(normal).normalized()
    def plaque(name,cx,cz,w,h,thickness,material,front):
        center=base+right*cx+Z*cz+normal*front;radius=min(.015,w*.12,h*.15);contour=[]
        for sx,sz,angle in [(1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)]:
            for j in range(6):
                a=math.radians(angle+j*18)
                contour.append((sx*(w/2-radius)+radius*math.cos(a),sz*(h/2-radius)+radius*math.sin(a)))
        verts=[center+u*right+v*Z+d*normal for d in (-thickness,0) for u,v in contour];k=len(contour)
        faces=[tuple(range(k-1,-1,-1)),tuple(range(k,2*k))]
        faces += [(i,(i+1)%k,(i+1)%k+k,i+k) for i in range(k)]
        return mesh(col,name,verts,faces,material)
    plaque('Литая площадка прибора',0,.35,.173,.252,.060,iron,.103)
    def only(obj,modes):
        # hide_render is keyed as well as hide_viewport for ordinary Blender scrubbing.
        for prop in ('hide_render','hide_viewport'):keys(obj,prop,[i not in modes for i in range(4)])
    only(plaque('01 · закрытый от окисления след',0,.35,.132,.188,.005,scar,.107),{0})
    for xx in (-.052,.052):
        for zz in (.278,.422):
            plaque('Старое резьбовое гнездо',xx,zz,.014,.014,.003,lampmetal,.109)
    for iz in range(3):
        for ix in range(2):
            obj=plaque('03 · сменная эмалевая плашка',(.061*ix-.0305),.289+iz*.061,.057,.057,.009,tile,.114)
            only(obj,{2})
    for iz in range(6):
        only(plaque('02 · гравированная риска уровня',-.022,.277+iz*.026,.077 if iz%2==0 else .051,.004,.002,brass,.110),{1})
    lamp=base+Z*.663
    light=bpy.data.lights.new('Контрольная лампа · янтарь','POINT');light.color=(1,.40,.12);light.shadow_soft_size=.113
    glow=bpy.data.objects.new(light.name,light);col.objects.link(glow);glow.location=lamp+normal*.035
    keys(light,'energy',[11,7,12,0])
    eye=scene.camera.matrix_world.translation.copy()
    # Match the real lamp to the reflected viewing ray on a level water surface.
    ratio=.65
    for i in range(9):
        center=eye.lerp(lamp,ratio);h=surface(scene,graph,street,center.x,center.y)+.013
        ratio=(eye.z-h)/(eye.z+lamp.z-2*h)
    center=eye.lerp(lamp,ratio);h=surface(scene,graph,street,center.x,center.y)+.010
    water,p=mat('04 · вода под сигнальной стойкой',(.036,.058,.052),.092,.44)
    p.inputs['IOR'].default_value=1.333;p.inputs['Coat Weight'].default_value=.65;p.inputs['Coat Roughness'].default_value=.075
    t=water.node_tree;n=t.nodes;l=t.links
    geo=n.new('ShaderNodeNewGeometry')
    def vec(op,a,b):
        v=n.new('ShaderNodeVectorMath');v.operation=op
        for i,k in enumerate((a,b)):
            if hasattr(k,'node'):l.new(k,v.inputs[i])
            else:v.inputs[i].default_value=k
        return v.outputs['Value'] if op=='DOT_PRODUCT' else v.outputs[0]
    inv=vec('MULTIPLY',geo.outputs['Incoming'],(-1,-1,-1))
    refl=vec('REFLECT',inv,(0,0,1))
    towards=vec('SUBTRACT',tuple(lamp),geo.outputs['Position'])
    unit=n.new('ShaderNodeVectorMath');unit.operation='NORMALIZE';l.new(towards,unit.inputs[0])
    cos=vec('DOT_PRODUCT',refl,unit.outputs[0])
    shape=n.new('ShaderNodeMapRange');shape.clamp=True;shape.interpolation_type='SMOOTHERSTEP'
    shape.inputs['From Min'].default_value=.991;shape.inputs['From Max'].default_value=.9994;l.new(cos,shape.inputs[0])
    # Only this water graph can see the previous luminous state, and only at f73.
    memory=n.new('ShaderNodeValue');memory.name='Сохранённый свет';keys(memory.outputs[0],'default_value',[0,0,0,1])
    gated=n.new('ShaderNodeMath');gated.operation='MULTIPLY';l.new(memory.outputs[0],gated.inputs[0]);l.new(shape.outputs[0],gated.inputs[1])
    ray=n.new('ShaderNodeLightPath');visible=n.new('ShaderNodeMath');visible.operation='MULTIPLY'
    l.new(gated.outputs[0],visible.inputs[0]);l.new(ray.outputs['Is Camera Ray'],visible.inputs[1])
    boosted=n.new('ShaderNodeMath');boosted.operation='MULTIPLY';boosted.inputs[1].default_value=5.3;l.new(visible.outputs[0],boosted.inputs[0])
    p.inputs['Emission Color'].default_value=(1,.405,.105,1);l.new(boosted.outputs[0],p.inputs['Emission Strength'])
    tracks=n.new('ShaderNodeTexNoise');tracks.inputs['Scale'].default_value=13;tracks.inputs['Detail'].default_value=2
    l.new(geo.outputs['Position'],tracks.inputs[0]);bump=n.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.0018;bump.inputs['Strength'].default_value=.22
    l.new(tracks.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs[0],p.inputs['Normal'])
    # A shallow, naturally interrupted film follows actual paver tops. Only polygons
    # within 32 mm of the measured waterline are included, so the downhill end cannot float.
    verts=[];faces=[];segments=80;rings=12
    for j in range(rings+1):
        for i in range(segments):
            a=TAU*i/segments;rad=(j/rings)*(1+.13*math.cos(3*a+.4)+.09*math.sin(5*a))
            px=center.x+.70*rad*math.cos(a);py=center.y+.52*rad*math.sin(a)
            foot=surface(scene,graph,street,px,py)
            verts.append((px,py,foot,min(h,foot+.0065)))
    for j in range(rings):
        for i in range(segments):
            indices=(j*segments+i,(j+1)*segments+i,(j+1)*segments+(i+1)%segments,j*segments+(i+1)%segments)
            if all(h-.032<verts[k][2]<h+.002 for k in indices):faces.append(indices)
    if not faces:raise ValueError('No supported rain film')
    film=mesh(col,'Одна лужа · память дежурного света',[(a,b,z+.0007) for a,b,g,z in verts],faces,water,True)
    film['world_signal_xyz']=tuple(lamp);film['frame_past']=73
    return dict(signal=list(lamp),puddle=[center.x,center.y,h],minimum_footing_embed_m=round(min(ring)-bottom,4),
                puddle_faces=len(faces),puddle_object=film.name,water_material=water.name)
