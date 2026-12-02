"""Native Blender surfaces. Units and node graphs remain editable."""
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[1]
LIB=ROOT/'world/Materials.blend'

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for directory in sorted((ROOT/'world/finishes').glob('MAT_*')):
        mat=bpy.data.materials.new(directory.name)
        mat.use_nodes=True;mat.use_fake_user=True;mat.asset_mark()
        tree=mat.node_tree;nodes=tree.nodes;links=tree.links
        bs=nodes.get('Principled BSDF');bs.location=(420,70)
        nodes.get('Material Output').location=(720,70)
        tex=nodes.new('ShaderNodeTexCoord');tex.location=(-940,190)
        images={}
        for j,name in enumerate(('basecolor','normal','orm')):
            img=bpy.data.images.load(str(directory/(name+'.png')),check_existing=True)
            img.name=directory.name+' '+name
            if name!='basecolor':img.colorspace_settings.name='Non-Color'
            img.pack()
            n=nodes.new('ShaderNodeTexImage');n.location=(-640,370-300*j);n.image=img;n.label=name
            links.new(tex.outputs['UV'],n.inputs['Vector']);images[name]=n
        normal=nodes.new('ShaderNodeNormalMap');normal.location=(80,-170);normal.inputs['Strength'].default_value=.58
        links.new(images['normal'].outputs['Color'],normal.inputs['Color']);links.new(normal.outputs['Normal'],bs.inputs['Normal'])
        orm=nodes.new('ShaderNodeSeparateColor');orm.location=(-230,-420);links.new(images['orm'].outputs['Color'],orm.inputs['Color'])
        links.new(orm.outputs['Green'],bs.inputs['Roughness']);links.new(orm.outputs['Blue'],bs.inputs['Metallic'])
        shade=nodes.new('ShaderNodeMixRGB');shade.blend_type='MULTIPLY';shade.inputs[0].default_value=.26;shade.location=(55,155)
        links.new(images['basecolor'].outputs['Color'],shade.inputs[1]);links.new(orm.outputs['Red'],shade.inputs[2]);links.new(shade.outputs[0],bs.inputs['Base Color'])
        mat['tile_metres']=2.;mat['role']='01 · Патина памяти'
        if directory.name=='MAT_COBBLE':
            warp=nodes.new('ShaderNodeTexNoise');warp.inputs['Scale'].default_value=4.2;warp.inputs['Detail'].default_value=3.
            links.new(tex.outputs['UV'],warp.inputs['Vector'])
            scale=nodes.new('ShaderNodeVectorMath');scale.operation='SCALE';scale.inputs['Scale'].default_value=.035
            links.new(warp.outputs['Color'],scale.inputs[0]);add=nodes.new('ShaderNodeVectorMath');add.operation='ADD'
            links.new(tex.outputs['UV'],add.inputs[0]);links.new(scale.outputs[0],add.inputs[1])
            brick=nodes.new('ShaderNodeTexBrick');brick.label='Брусчатка · смещённые ряды'
            links.new(add.outputs[0],brick.inputs['Vector']);brick.inputs['Scale'].default_value=4.4
            brick.inputs['Brick Width'].default_value=.64;brick.inputs['Row Height'].default_value=.40
            brick.inputs['Mortar Size'].default_value=.021;brick.inputs['Mortar Smooth'].default_value=.9
            brick.inputs['Color1'].default_value=(.22,.255,.235,1);brick.inputs['Color2'].default_value=(.43,.38,.31,1)
            brick.inputs['Mortar'].default_value=(.065,.078,.07,1)
            mix=nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.48
            links.new(brick.outputs['Color'],mix.inputs[1]);links.new(images['basecolor'].outputs['Color'],mix.inputs[2]);links.new(mix.outputs[0],bs.inputs['Base Color'])
            relief=nodes.new('ShaderNodeBump');relief.invert=True;relief.inputs['Distance'].default_value=.025;relief.inputs['Strength'].default_value=.7
            links.new(brick.outputs['Fac'],relief.inputs['Height']);links.new(normal.outputs[0],relief.inputs['Normal']);links.new(relief.outputs[0],bs.inputs['Normal'])
        if directory.name=='MAT_GLASS':
            house_light=mat.copy();house_light.name='MAT_GLASS_HABITEE';house_light.use_fake_user=True
            pane=house_light.node_tree.nodes.get('Principled BSDF');pane.inputs['Emission Color'].default_value=(.85,.46,.16,1);pane.inputs['Emission Strength'].default_value=.55
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(LIB),compress=True)

if __name__=='__main__':build()
