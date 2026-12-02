"""Open the delivered library, validate geometry and packed data, render production views and asset previews."""
from pathlib import Path
import json,sys,math
import bpy,numpy as np
from mathutils import Vector,Matrix
root=Path(bpy.data.filepath).parent
data=json.loads((root/'catalog.json').read_text('utf8'))['items'];dst=root/'renders';dst.mkdir(exist_ok=True)
assert len(data)==114
assert len([c for c in bpy.data.collections if c.asset_data and c.name.startswith('AS_')])==114
assert all(o.library is None for o in bpy.data.objects)
assert not bpy.data.libraries
for row in data:
    c=bpy.data.collections[row['id']]
    assert c.asset_data and c.instance_offset.length<1e-7
    pts=[o.matrix_local @ Vector(v) for o in c.objects for v in o.bound_box]
    # Unlinked collection evaluated by referencing its objects' explicitly stored local transforms.
    pts=[Vector(v.co)+o.location for o in c.objects for v in o.data.vertices]
    low=Vector([min(p[i] for p in pts) for i in range(3)]);high=Vector([max(p[i] for p in pts) for i in range(3)])
    assert (high-low-Vector(row['dimensions_m'])).length<1e-4 and abs(low.z)<1e-5,row['id']
    assert all(o.data.uv_layers.get('UV_m') and o.data.color_attributes.get('WearMasks') for o in c.objects)
    if row['lod1']:assert bpy.data.collections.get(row['lod1']) and row['lod1_triangles']<row['triangles_base']
    for k in row['moving_parts']:assert c.objects.get(row['id']+'__'+k)
assert all(img.packed_file for img in bpy.data.images if img.name.startswith('MAT_'))
tested={'blender':bpy.app.version_string,'asset_collections':len(data),'far_collections':sum(bool(r['lod1']) for r in data),'base_triangles':sum(r['triangles_base'] for r in data),'packed_local_pbr':sum(1 for i in bpy.data.images if i.name.startswith('MAT_') and i.packed_file),'file_libraries':len(bpy.data.libraries),'shader_groups':[g.name for g in bpy.data.node_groups if g.name[:2] in ('01','04','05')],'failures':[]}
try:
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX';pref.refresh_devices()
    gpus=[d for d in pref.devices if d.type=='OPTIX']
    if gpus:
        for d in pref.devices:d.use=d.type=='OPTIX'
        for scene in bpy.data.scenes:scene.cycles.device='GPU'
        tested['render_device']=gpus[0].name
except Exception as e:print('Cycles CPU fallback:',e)
def render(scene,filename):
    scene.render.filepath=str(dst/filename);bpy.ops.render.render(scene=scene.name,write_still=True)
main=bpy.data.scenes['Порт · проверка предметов'];lab=bpy.data.scenes['Материаловедческая проба · 01 04 05']
for name,file in [('Камера · улица','01_port.png'),('Камера · верстак','02_workbench.png')]:
    main.camera=bpy.data.objects[name];render(main,file)
main.camera=bpy.data.objects['Камера · улица']
render(lab,'03_materials.png')
print('CYCLES_FRAMES_COMPLETE',flush=True)

# Workbench renders physically modelled silhouette and materials at repeatable orthographic scale.
gallery=bpy.data.scenes.new('Temporary render rig')
gallery.render.engine='CYCLES'
gallery.render.resolution_x=2400;gallery.render.resolution_y=1600;gallery.render.resolution_percentage=100
gallery.render.engine='BLENDER_WORKBENCH'
sh=gallery.display.shading;sh.light='STUDIO';sh.color_type='MATERIAL';sh.show_shadows=True;sh.show_cavity=True;sh.cavity_type='WORLD';sh.show_specular_highlight=True
sh.background_type='WORLD';gw=bpy.data.worlds.new('Песочная студия');gw.color=(.42,.38,.30);gallery.world=gw
gallery.view_settings.view_transform='Standard'
cd=bpy.data.cameras.new('Orthographic object studio');cam=bpy.data.objects.new('Catalog Camera',cd);gallery.collection.objects.link(cam)
cam.location=(0,-25,9);cam.rotation_euler=(-cam.location).to_track_quat('-Z','Y').to_euler();cd.type='ORTHO';cd.ortho_scale=6.;gallery.camera=cam
q=cam.rotation_euler.to_quaternion();right=q@Vector((1,0,0));up=q@Vector((0,1,0))
collections=[bpy.data.collections[r['id']] for r in data]
plates=[]
for page,start in enumerate(range(0,len(data),24),1):
    count=min(24,len(data)-start);front_file=None
    for angle,name in ((.54,'front'),(-2.12,'back')):
        created=[]
        for offset in range(count):
            r=data[start+offset];col=collections[start+offset];x,y,z=r['dimensions_m'];turn=Matrix.Rotation(angle,4,'Z')
            pts=[turn@Vector((i*x,j*y,k*z)) for i in (-.5,.5) for j in (-.5,.5) for k in (0,1)]
            xr=[p.dot(right) for p in pts];yu=[p.dot(up) for p in pts]
            factor=min(.87/(max(xr)-min(xr)),.87/(max(yu)-min(yu)))
            row,col_index=divmod(offset,6);xx=col_index-2.5;yy=1.5-row
            pos=right*(xx-factor*(max(xr)+min(xr))/2)+up*(yy-factor*(max(yu)+min(yu))/2)
            ob=bpy.data.objects.new('Render '+r['id'],None);gallery.collection.objects.link(ob)
            ob.instance_type='COLLECTION';ob.instance_collection=col;ob.scale=(factor,)*3;ob.rotation_euler.z=angle;ob.location=pos;created.append(ob)
        file=f'catalog_{page:02}_{name}.png';render(gallery,file)
        if name=='front':
            img=bpy.data.images.load(str(dst/file),check_existing=False)
            w,h=img.size;pixels=np.empty(w*h*4,dtype=np.float32);img.pixels.foreach_get(pixels);pixels=pixels.reshape(h,w,4)
            for off in range(count):
                row,cn=divmod(off,6);tile=pixels[(3-row)*400:(4-row)*400,cn*400:(cn+1)*400]
                # Blender custom preview data expects display-referred RGBA bytes.
                tile=tile[np.linspace(0,399,200,dtype=int)[:,None],np.linspace(0,399,200,dtype=int)[None,:]].copy()
                rgb=tile[:,:,:3];tile[:,:,:3]=np.where(rgb<=.0031308,12.92*rgb,1.055*np.maximum(0,rgb)**(1/2.4)-.055)
                rgba=(np.clip(tile,0,1)*255+.5).astype('uint8')
                packed=rgba.view('<u4').reshape(-1).astype(np.int32)
                prev=collections[start+off].preview_ensure();prev.image_size=(200,200);prev.image_pixels=packed.tolist()
            bpy.data.images.remove(img)
        for ob in created:bpy.data.objects.remove(ob,do_unlink=True)
        plates.append(file)
bpy.data.scenes.remove(gallery);bpy.data.objects.remove(cam,do_unlink=True);bpy.data.cameras.remove(cd);bpy.data.worlds.remove(gw)
for sc in (main,lab):sc.render.filepath='//renders/'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Meridian_Props.blend'),compress=True)
tested['renders']=['01_port.png','02_workbench.png','03_materials.png']+plates
tested['embedded_previews']=sum(1 for c in collections if c.preview and c.preview.image_size[0]>0)
assert tested['embedded_previews']==114
(root/'validation.json').write_text(json.dumps(tested,indent=2,ensure_ascii=False),'utf8')
print('NATIVE_LIBRARY_VALIDATION',json.dumps(tested,ensure_ascii=True),flush=True)

