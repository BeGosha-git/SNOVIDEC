"""View-dependent mesh detail selection at build time; no scripts run during playback."""
import math
import bmesh
import bpy
from mathutils import Vector
from finishes import keys

def near_camera(obj,camera):
    pts=[obj.matrix_world@Vector(c) for c in obj.bound_box]
    eye=camera.matrix_world.translation
    low=[min(p[i] for p in pts) for i in range(3)]
    high=[max(p[i] for p in pts) for i in range(3)]
    return math.sqrt(sum(max(a-e,0,e-b)**2 for a,b,e in zip(low,high,eye)))

def rounded(data,scene,kind):
    """Preserve machined ends and plate bearings while subdividing curved profiles."""
    working=data.copy();b=bmesh.new();b.from_mesh(working);b.normal_update()
    crease=b.edges.layers.float.get('crease_edge') or b.edges.layers.float.new('crease_edge')
    for e in b.edges:
        angle=e.calc_face_angle(0.) if e.is_manifold else math.pi
        if angle>math.radians(50):
            # Disconnected component boundaries and machined caps are part of
            # the installation dimensions. Rolled attachment shoulders stay hard.
            e[crease]=1.0 if not e.is_manifold or angle>math.radians(77) else .79
    b.to_mesh(working);b.free()
    temp=bpy.data.objects.new('Расчёт сглаженного профиля',working);scene.collection.objects.link(temp)
    sub=temp.modifiers.new('Кривизна силуэта','SUBSURF');sub.levels=1;sub.render_levels=1;sub.uv_smooth='PRESERVE_CORNERS'
    graph=bpy.context.evaluated_depsgraph_get();out=bpy.data.meshes.new_from_object(temp.evaluated_get(graph),depsgraph=graph,preserve_all_data_layers=True)
    out.name=data.name+' · литой профиль'
    bpy.data.objects.remove(temp,do_unlink=True);bpy.data.meshes.remove(working)
    return out

def refine_geometry(scene,street):
    total=0;cache={};counts={};welded=0;baseline=0;result=0
    for obj in list(scene.objects):
        if obj.type!='MESH' or not obj.data.materials or obj.hide_render:continue
        data=obj.data;mat=data.materials[0]
        if not mat:continue
        m=mat.name.casefold();d=near_camera(obj,scene.camera)
        if d>14:continue
        item=''
        if m in ('tile0','tile1','tile2') and data.name.startswith('Глиняная черепица') and d<9:item='керамический край'
        elif m=='paper' and 'бумага' in obj.name.casefold():item='ребристая оболочка фонаря'
        elif any(k in m for k in ('drawn copper','cast vertebrae','burnished brass','cast-iron','кованое железо','медь ·','фланец ·')) or m in ('copper','oxide','bronze','iron','lead'):item='литой металл'
        elif street=='C_glass' and m.startswith(('ripple glass','blown vessel')) and d<12 and len(data.polygons)>18:item='гнутое стекло'
        if item and 8<len(data.polygons)<75000:
            key=(data.as_pointer(),item)
            if key not in cache and total+len(data.polygons)<260000:
                cache[key]=rounded(data,scene,item);total+=len(data.polygons)
                baseline+=len(data.polygons);result+=len(cache[key].polygons)
            if key in cache:
                obj.data=cache[key];counts[item]=counts.get(item,0)+1
        elif d<10 and (m in ('cedar','edgewood','wetwood','brick0','brick1','brick2') or
                        m.startswith(('lime /','old kiln','worn limestone','blackberry','field-cut'))):
            # A millimetre-scale return gives the corners a highlight at eye
            # distance, while the original planer faces retain their normals.
            if not any(x.type=='BEVEL' for x in obj.modifiers):
                mod=obj.modifiers.new('Износ торца · 4 мм','BEVEL');mod.width=.0048 if 'wood' not in m else .0035
                mod.segments=3;mod.limit_method='ANGLE';mod.angle_limit=.58;mod.harden_normals=True
                weighted=obj.modifiers.new('Плоскость после обкатки','WEIGHTED_NORMAL');weighted.keep_sharp=True;welded+=1
    return {'resurfaced_instances':counts,'unique_profiles':len(cache),'raw_faces_before':baseline,'raw_faces_after':result,'bevelled_facade_groups':welded}

def weather(scene,street):
    """Hand contact, oxide, damp pores and canvas yarn vary separately."""
    seen=[]
    for m in bpy.data.materials:
        if not m.node_tree:continue
        t=m.node_tree;n=t.nodes;l=t.links;p=n.get('Principled BSDF')
        if not p:continue
        name=m.name.casefold();family=m.get('study_surface_family','')
        cloth=(name in ('paper','silk','ochre','indigo','screen') or 'полотнище' in name)
        cast=family in ('copper','gold','iron')
        matte=family in ('wall','stone','road','wood')
        if not (cloth or cast or matte or name.startswith(('ripple glass','blown vessel','hand formed lamp','фонарь · мутное'))):continue
        seen.append(m.name)
        def noise(source,scale,detail):
            nd=n.new('ShaderNodeTexNoise');nd.inputs['Scale'].default_value=scale;nd.inputs['Detail'].default_value=detail;nd.inputs['Roughness'].default_value=.72;l.new(source,nd.inputs[0]);return nd.outputs[0]
        def mapping(source,mul):
            nd=n.new('ShaderNodeVectorMath');nd.operation='MULTIPLY';nd.inputs[1].default_value=mul;l.new(source,nd.inputs[0]);return nd.outputs[0]
        def remap(source,low,high,vmin,vmax):
            nd=n.new('ShaderNodeMapRange');nd.clamp=True
            for k,v in [('From Min',low),('From Max',high),('To Min',vmin),('To Max',vmax)]:nd.inputs[k].default_value=v
            l.new(source,nd.inputs[0]);return nd.outputs[0]
        def layer(target,second,mix,op):
            prior=target.links[0].from_socket if target.is_linked else None
            nd=n.new('ShaderNodeMixRGB');nd.blend_type=op
            if isinstance(mix,(float,int)):nd.inputs[0].default_value=mix
            else:l.new(mix,nd.inputs[0])
            if prior:l.new(prior,nd.inputs[1])
            else:
                v=target.default_value;nd.inputs[1].default_value=tuple(v) if hasattr(v,'__len__') else (v,v,v,1)
            if isinstance(second,tuple):nd.inputs[2].default_value=(*second,1)
            else:l.new(second,nd.inputs[2])
            l.new(nd.outputs[0],target)
        g=n.new('ShaderNodeNewGeometry');xyz=g.outputs['Position']
        if cloth:
            if name in ('paper','screen'):
                # Fibre causes the flame to resolve as a gradient inside paper,
                # leaving its edges, coarse fibres and hoops several stops darker.
                shell=n.new('ShaderNodeLayerWeight')
                fac=remap(shell.outputs['Facing'],.08,.98,.27,1.02)
                lane=noise(mapping(xyz,(1.1,1.1,3.5)),88,2)
                factor=remap(lane,.24,.78,.55,.98);val=n.new('ShaderNodeMath');val.operation='MULTIPLY'
                l.new(fac,val.inputs[0]);l.new(factor,val.inputs[1]);weight=n.new('ShaderNodeMath');weight.operation='MULTIPLY'
                weight.inputs[1].default_value=1.33 if name=='paper' else .69;l.new(val.outputs[0],weight.inputs[0]);l.new(weight.outputs[0],p.inputs['Emission Strength'])
            weathered=noise(mapping(xyz,(1.2,2.1,4.3)),1.65,5)
            layer(p.inputs['Base Color'],(.38,.33,.235),remap(weathered,.20,.82,.27,.68),'MIX')
            p.inputs['Sheen Weight'].default_value=.22;p.inputs['Sheen Roughness'].default_value=.72
        elif cast:
            # Oxidised surfaces scatter light as dielectric salts. Wear exposes
            # the glossy metal in discontinuous patches along the cast surface.
            wear=noise(mapping(xyz,(2.3,2.3,.75)),4.7,6)
            f=remap(wear,.27,.70,.11,.87);l.new(f,p.inputs['Metallic'])
            rr=remap(wear,.27,.68,.65,.27);layer(p.inputs['Roughness'],rr,.69,'MIX')
            layer(p.inputs['Base Color'],(.235,.170,.100),remap(wear,.25,.72,.03,.29),'MIX')
        elif matte:
            stains=noise(mapping(xyz,(2.8,2.8,.61)),1.65,6)
            layers=remap(stains,.27,.74,.56,1.10);layer(p.inputs['Base Color'],layers,.48 if family=='wall' else .28,'MULTIPLY')
            grain=noise(xyz,83 if family=='wall' else 117,3)
            prior=p.inputs['Normal'].links[0].from_socket if p.inputs['Normal'].is_linked else None
            relief=n.new('ShaderNodeBump');relief.inputs['Distance'].default_value=.0019;relief.inputs['Strength'].default_value=.19
            l.new(grain,relief.inputs['Height'])
            if prior:l.new(prior,relief.inputs['Normal'])
            l.new(relief.outputs[0],p.inputs['Normal'])
            if family=='road':
                pores=remap(noise(xyz,2.5,5),.25,.72,.24,.71);layer(p.inputs['Roughness'],pores,.60,'MIX')
        elif name.startswith(('ripple glass','blown vessel')):
            layer(p.inputs['Base Color'],(.63,.73,.69),.65,'MIX')
            p.inputs['Transmission Weight'].default_value=.92;p.inputs['IOR'].default_value=1.51
    # Colour-correct the sources that painted fake hues onto the original street.
    for light in bpy.data.lights:
        if light.name.startswith('Leaded pane projection'):
            value=light.energy;keys(light,'energy',[value*.20,value*.15,value*.23,value*.12])
    return seen
