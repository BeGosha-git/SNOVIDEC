"""Individual longitudinal board grain and clear loading space at the foreshore sheds."""
import math
import random
from pathlib import Path
import bpy
from mathutils import Vector

def finish(scene,report):
    material=bpy.data.materials.get('Настил / торцы и волокна') or bpy.data.materials.new('Настил / торцы и волокна')
    material.use_nodes=True;tree=material.node_tree;nodes=tree.nodes;nodes.clear();wire=tree.links.new
    def node(kind,x,y):
        n=nodes.new(kind);n.location=(x,y);return n
    uv=node('ShaderNodeUVMap',-890,330);uv.uv_map='Раскрой досок'
    folder=Path(__file__).resolve().parents[1]/'shader_study/sources/weathered_planks'
    def scan(key,row):
        img=bpy.data.images.load(str(folder/(key+'.jpg')),check_existing=True)
        if bpy.data.filepath and not img.packed_file:img.filepath=bpy.path.relpath(img.filepath)
        if key!='color':img.colorspace_settings.name='Non-Color'
        n=node('ShaderNodeTexImage',-620,row);n.image=img;wire(uv.outputs[0],n.inputs[0]);return n.outputs[0]
    base=scan('color',520);rough=scan('rough',200);normal=scan('normal',-320)
    geo=node('ShaderNodeNewGeometry',-920,-70);noise=node('ShaderNodeTexNoise',-640,-40);noise.inputs['Scale'].default_value=.83;noise.inputs['Detail'].default_value=4
    wire(geo.outputs['Position'],noise.inputs[0])
    damp=node('ShaderNodeMapRange',-320,-60);wire(noise.outputs['Fac'],damp.inputs[0])
    for k,v in (('From Min',.42),('From Max',.63),('To Min',.03),('To Max',.76)):damp.inputs[k].default_value=v
    hue=node('ShaderNodeHueSaturation',-310,510);hue.inputs['Saturation'].default_value=.76;hue.inputs['Value'].default_value=1.22;wire(base,hue.inputs['Color'])
    soak=node('ShaderNodeMixRGB',-70,470);soak.blend_type='MULTIPLY';wire(damp.outputs[0],soak.inputs[0]);wire(hue.outputs[0],soak.inputs[1]);soak.inputs[2].default_value=(.46,.49,.47,1)
    finish=node('ShaderNodeMixRGB',-40,190);wire(damp.outputs[0],finish.inputs[0]);wire(rough,finish.inputs[1]);finish.inputs[2].default_value=(.16,.16,.16,1)
    bump=node('ShaderNodeNormalMap',-80,-245);bump.uv_map=uv.uv_map;bump.inputs['Strength'].default_value=.73;wire(normal,bump.inputs['Color'])
    bs=node('ShaderNodeBsdfPrincipled',220,450);wire(soak.outputs[0],bs.inputs['Base Color']);wire(finish.outputs[0],bs.inputs['Roughness'])
    wire(damp.outputs[0],bs.inputs['Coat Weight']);bs.inputs['Coat Roughness'].default_value=.14;wire(bump.outputs[0],bs.inputs['Normal'])
    out=node('ShaderNodeOutputMaterial',560,450);wire(bs.outputs[0],out.inputs[0])
    count=0;rng=random.Random(9214)
    for ob in sorted(scene.objects,key=lambda o:o.name):
        if ' / 02 Streets / ' not in ob.name or not ob.name.endswith(' / Q_wood'):continue
        mesh=ob.data
        if len(mesh.vertices)%8 or len(mesh.polygons)*8!=len(mesh.vertices)*6:raise ValueError(('Неожиданное сечение настила',ob.name))
        layer=mesh.uv_layers.get(uv.uv_map) or mesh.uv_layers.new(name=uv.uv_map)
        values=[0.]*(2*len(mesh.loops))
        for block in range(len(mesh.vertices)//8):
            start=block*8;points=[mesh.vertices[start+j].co for j in range(8)]
            edges=[points[5]-points[4],points[7]-points[4]]
            axis=max(edges,key=lambda v:v.length).normalized();across=Vector((-axis.y,axis.x,0))
            center=sum(points[4:],Vector((0,0,0)))/4
            # The source photograph shows nine full planks across the sheet.
            stripe=(rng.randrange(1,8)+rng.uniform(.40,.57))/9;shift=rng.random();sign=rng.choice((-1,1))
            for face in mesh.polygons[block*6:block*6+6]:
                for loop_index in face.loop_indices:
                    d=mesh.vertices[mesh.loops[loop_index].vertex_index].co-center
                    values[2*loop_index]=stripe+(d.dot(across)+d.z*.65)/2.30
                    values[2*loop_index+1]=shift+sign*d.dot(axis)/3.05
            count+=1
        layer.data.foreach_set('uv',values);mesh.materials[0]=material
    assert count>0
    # Leave open working room around warehouse doors, cartways and crane bearings.
    sheds=[Vector(p) for p in report['coastal_relief']['sheds_xyz']]
    sheds.extend(Vector(w['xyz']) for w in report['foreshore_works'] if w['id'].startswith('PORT'))
    removed=0
    for o in list(scene.objects):
        if not o.name.startswith('Сосна на склоне'):continue
        if any(math.hypot(o.location.x-s.x,o.location.y-s.y)<14 for s in sheds):
            bpy.data.objects.remove(o,do_unlink=True);removed+=1
    report['coastal_relief']['pines']-=removed
    report['deck_boards_with_grain']=count
    report['materials'][material.name]='weathered_planks / продольный раскрой'
