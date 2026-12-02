"""Open the saved native scene and compare only the puddle region on frame 73."""
import hashlib
import json
from pathlib import Path
import struct
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

HERE=Path(__file__).resolve().parent
S=bpy.context.scene
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def png_size(path):return list(struct.unpack('>2I',path.read_bytes()[16:24]))
def position(obj):
    return [[round(value,7) for value in row] for row in obj.matrix_world]
def pixels(path):
    img=bpy.data.images.load(str(path),check_existing=False)
    arr=np.empty(len(img.pixels),dtype=np.float32);img.pixels.foreach_get(arr);w,h=img.size
    bpy.data.images.remove(img);return arr.reshape(h,w,4)[:,:,:3]
def main():
    assert Path(bpy.data.filepath).name=='Meridian_Shader_Study.blend'
    report={'blender':bpy.app.version_string,'scene':S.name,'camera':S.camera.name,'lens_mm':S.camera.data.lens,'blend_sha256':sha(HERE/'Meridian_Shader_Study.blend')}
    file_images=[im for im in bpy.data.images if im.source=='FILE']
    unpacked=[im.name for im in file_images if not im.packed_file]
    report.update(file_images=len(file_images),packed_images=sum(im.packed_file is not None for im in file_images),unpacked_images=unpacked,external_blend_libraries=[lib.name for lib in bpy.data.libraries])
    assert not unpacked and not bpy.data.libraries
    users=[(o,o.active_material) for o in S.objects if o.active_material and 'Лужа, удерживающая отражение' in o.active_material.name]
    assert len(users)==1
    pond,mat=users[0];tree=mat.node_tree;ctrl=tree.nodes['Минута'];mix=next(n for n in tree.nodes if n.type=='MIX_SHADER');photo=next(n.image for n in tree.nodes if n.type=='TEX_IMAGE')
    assert photo.packed_file and hashlib.sha256(bytes(photo.packed_file.data)).hexdigest()==sha(HERE/'memory.exr')
    assert mix.inputs[0].links[0].from_node.operation=='MULTIPLY'
    gates=mix.inputs[0].links[0].from_node.inputs
    assert gates[1].links[0].from_socket.name=='Is Camera Ray'
    report['memory']={'surface':pond.name,'material':mat.name,'image_packed':True,'exr_sha256':sha(HERE/'memory.exr'),'wheel_history_angle_degrees':99,'node_projection':'Window','ray_mask':'Is Camera Ray','marker_count':len(S.timeline_markers)}
    views=[];track=[];fixed=[];wheels=[]
    for i,f in enumerate([1,25,49,73],1):
        S.frame_set(f);p=HERE/('%02d.png'%i);views.append({'frame':f,'file':p.name,'pixels':png_size(p),'sha256':sha(p)})
        fixed.append(position(S.camera));wheels.append(position(S.objects['Положение маховика']));track.append(ctrl.outputs[0].default_value)
    assert len({v['sha256'] for v in views})==4 and all(v['pixels']==[1024,1024] for v in views)
    assert track==[0,0,0,1] and all(c==fixed[0] for c in fixed) and all(c==wheels[0] for c in wheels)
    report.update(frames=views,memory_factors=track,camera_identical_at_all_four_frames=True,live_wheel_identical_at_all_four_frames=True)
    S.frame_set(73);W,H=1024,1024
    # Pixel box in the camera frame, bottom-left origin. Includes surrounding stone as a control.
    x0,y0,x1,y1=660,8,906,127
    S.render.use_border=True;S.render.use_crop_to_border=True
    S.render.border_min_x=x0/W;S.render.border_max_x=x1/W;S.render.border_min_y=y0/H;S.render.border_max_y=y1/H
    S.render.threads_mode='FIXED';S.render.threads=3;S.cycles.device='CPU';S.cycles.samples=64;S.cycles.use_adaptive_sampling=False;S.cycles.use_denoising=False
    S.cycles.seed=73;S.cycles.use_animated_seed=False;S.cycles.use_light_tree=False
    mat.cycles.emission_sampling='NONE'
    S.render.image_settings.file_format='PNG';S.render.image_settings.color_mode='RGB';S.render.image_settings.color_depth='8'
    allowed_link=gates[0].links[0];tree.links.remove(allowed_link)
    for state,name in [(0,'puddle_current.png'),(1,'puddle_memory.png')]:
        gates[0].default_value=state;S.render.filepath=str(HERE/name);bpy.ops.render.render(write_still=True)
    a=pixels(HERE/'puddle_current.png');b=pixels(HERE/'puddle_memory.png');assert a.shape==b.shape
    poly=pond.data.polygons[0];points=[]
    for idx in poly.vertices:
        pt=world_to_camera_view(S,S.camera,pond.matrix_world@pond.data.vertices[idx].co);points.append((pt.x*W,pt.y*H))
    yy,xx=np.mgrid[y0:y0+a.shape[0],x0:x0+a.shape[1]];xx=xx+.5;yy=yy+.5
    mask=np.zeros(xx.shape,dtype=bool)
    for i,p in enumerate(points):
        q=points[i-1]
        if abs(p[1]-q[1])<1e-8:continue
        mask^=((p[1]>yy)!=(q[1]>yy)) & (xx<(q[0]-p[0])*(yy-p[1])/(q[1]-p[1])+p[0])
    # A two-pixel rim is excluded to account for pixel-filter coverage along the irregular edge.
    inside=np.logical_and.reduce([np.roll(np.roll(mask,dx,axis=1),dy,axis=0) for dx in (-2,0,2) for dy in (-2,0,2)])
    outside=np.logical_and.reduce([~np.roll(np.roll(mask,dx,axis=1),dy,axis=0) for dx in (-2,0,2) for dy in (-2,0,2)])
    diff=np.max(np.abs(a-b),axis=2);changed=diff>.012
    report['roi']={'xyxy_bottom_left':[x0,y0,x1,y1],'pixels':list(a.shape[1::-1]),'device':'CPU','samples':64,'frame':73,'common_random_seed':73,'light_tree':False,'camera_emitter_sampling':'NONE in both ROI renders','loaded_png_channel_delta_threshold':.012,'inside_tested':int(inside.sum()),'outside_tested':int(outside.sum()),'inside_changed':int((inside&changed).sum()),'outside_changed':int((outside&changed).sum()),'outside_max_delta':float(np.max(diff[outside])),'inside_peak_delta':float(np.max(diff[inside])),'current':'puddle_current.png','held':'puddle_memory.png'}
    (HERE/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    assert report['roi']['inside_changed']>80 and report['roi']['outside_changed']==0,report['roi']
    print('STAIRCASE VERIFIED',report['roi'])
if __name__=='__main__':main()

