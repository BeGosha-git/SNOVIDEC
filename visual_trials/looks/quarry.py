"""Photographed flake and pore patterns per stone, without projecting masonry seams."""
import random
import bpy
from finishes import SOURCES
from lantern_paving import PAVING,SETTS

def apply(scene):
    record={}
    for idx,key in enumerate(SETTS):
        obj=next(o for o in bpy.data.collections[PAVING].objects if o.type=='MESH' and o.data.materials[0].name==key)
        mesh=obj.data;mat=mesh.materials[0];tree=mat.node_tree;n=tree.nodes;l=tree.links
        source=('rock_face_03','rock_3')[idx%2];p=next(a for a in n if a.type=='BSDF_PRINCIPLED')
        # Assign a different part of the quarried face to each independent paver.
        attr=mesh.attributes.new('Quarry offset','FLOAT_VECTOR','FACE')
        rng=random.Random(80421+idx);vals=[]
        for _ in range(len(mesh.polygons)//25):
            xyz=(rng.uniform(-21,21),rng.uniform(-21,21),rng.uniform(.0,1.0))
            for face in range(25):vals.extend(xyz)
        attr.data.foreach_set('vector',vals)
        pos=n.new('ShaderNodeNewGeometry');shift=n.new('ShaderNodeAttribute');shift.attribute_name=attr.name
        add=n.new('ShaderNodeVectorMath');add.operation='ADD';l.new(pos.outputs['Position'],add.inputs[0]);l.new(shift.outputs['Vector'],add.inputs[1])
        mapping=n.new('ShaderNodeVectorMath');mapping.operation='SCALE'
        mapping.inputs['Scale'].default_value=1/(1.73 if idx%2==0 else 1.38);l.new(add.outputs[0],mapping.inputs[0])
        textures={}
        for name in ('color','rough','height'):
            path=SOURCES/source/(name+'.jpg');im=bpy.data.images.load(str(path),check_existing=True)
            if name!='color':im.colorspace_settings.name='Non-Color'
            if not im.packed_file:im.pack()
            node=n.new('ShaderNodeTexImage');node.image=im;node.label=source+' · '+name
            node.projection='BOX';node.projection_blend=.17;l.new(mapping.outputs[0],node.inputs[0]);textures[name]=node.outputs[0]
        luminance=n.new('ShaderNodeRGBToBW');l.new(textures['color'],luminance.inputs[0])
        contrast=n.new('ShaderNodeMapRange');contrast.clamp=True
        for field,v in [('From Min',.048),('From Max',.27),('To Min',.27),('To Max',1.49)]:contrast.inputs[field].default_value=v
        l.new(luminance.outputs[0],contrast.inputs[0])
        original=p.inputs['Base Color'].links[0].from_socket
        mod=n.new('ShaderNodeMixRGB');mod.label='Скол и слоистость камня';mod.blend_type='MULTIPLY';mod.inputs[0].default_value=.93
        l.new(original,mod.inputs[1]);l.new(contrast.outputs[0],mod.inputs[2])
        tinted=n.new('ShaderNodeMixRGB');tinted.inputs[0].default_value=.15;l.new(mod.outputs[0],tinted.inputs[1]);l.new(textures['color'],tinted.inputs[2]);l.new(tinted.outputs[0],p.inputs['Base Color'])
        old_normal=p.inputs['Normal'].links[0].from_socket;bump=n.new('ShaderNodeBump');bump.label='Притёртый рельеф раскола'
        bump.inputs['Strength'].default_value=.43;bump.inputs['Distance'].default_value=.009
        l.new(old_normal,bump.inputs['Normal']);l.new(textures['height'],bump.inputs['Height']);l.new(bump.outputs[0],p.inputs['Normal'])
        # Small pockets retain rain; raised, foot-worn stone scatters a broad highlight.
        rough=p.inputs['Roughness'].links[0].from_socket
        grain=n.new('ShaderNodeMixRGB');grain.inputs[0].default_value=.45;l.new(rough,grain.inputs[1]);l.new(textures['rough'],grain.inputs[2])
        wet=n.new('ShaderNodeMapRange');wet.clamp=True
        for field,v in [('From Min',.18),('From Max',.69),('To Min',.28),('To Max',1.05)]:wet.inputs[field].default_value=v
        l.new(textures['height'],wet.inputs[0]);wetness=n.new('ShaderNodeMath');wetness.operation='MULTIPLY'
        l.new(wet.outputs[0],wetness.inputs[0]);l.new(grain.outputs[0],wetness.inputs[1]);l.new(wetness.outputs[0],p.inputs['Roughness'])
        mat['quarry_scan']=source;record[key]={'scan':source,'mapping':'individual stone','blocks':len(mesh.polygons)//25}
    return record
