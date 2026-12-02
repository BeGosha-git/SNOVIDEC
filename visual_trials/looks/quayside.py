"""Place four local CC0 scans by sightline, free-volume and measured support on a loaded street."""
import math
import json
from pathlib import Path
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SOURCES = Path(__file__).resolve().parents[2] / 'shader_study' / 'sources'
IDS = ('wine_barrel_01', 'wooden_crate_01')
PACK = 'Workshops · scanned cargo'
SIGHTLINE_MARGIN = .13

def _intersects(origin,target,lo,hi,keep_silhouette=False):
    """Segment/box test. Critical foreground controls also keep their immediate visual backdrop."""
    start,end=0.0,(200.0 if keep_silhouette else 1.0)
    for i in range(3):
        delta=target[i]-origin[i]
        if abs(delta)<.000001:
            if origin[i]<lo[i] or origin[i]>hi[i]:return False
        else:
            a=(lo[i]-origin[i])/delta;b=(hi[i]-origin[i])/delta
            start=max(start,min(a,b));end=min(end,max(a,b))
            if start>end:return False
    return end>=0

def _sightlines(scene,street,graph):
    # Use the station's own anchor, ground query and reflection construction. Cargo is
    # installed before the station in the caller, so no station object yet exists.
    from station import ANCHOR,surface
    eye=scene.camera.matrix_world.translation.copy();x,y=ANCHOR[street]
    floor=surface(scene,graph,street,x,y);lamp=Vector((x,y,floor+.663))
    ratio=.65
    for _ in range(9):
        c=eye.lerp(lamp,ratio);h=surface(scene,graph,street,c.x,c.y)+.013
        ratio=(eye.z-h)/(eye.z+lamp.z-2*h)
    c=eye.lerp(lamp,ratio);puddle=Vector((c.x,c.y,surface(scene,graph,street,c.x,c.y)+.010))
    root=Path(__file__).resolve().parent.parent
    if street=='A_salt':
        yy=2.2;cx,z=_road(street,yy);slope=.20*math.cos((yy-5)*.16)+.046
        wheel=Vector((cx+3.58-1.91*slope-.75,yy-1.91,z+.91))
        radius=.31;arch=Vector((cx+3.58,yy,z+1.55));aw=.83;ah=.68
    elif street=='B_lantern':
        refs=json.loads((root/street/'study_hooks.json').read_text('utf8'))
        wheel=Vector(refs['handwheel']['world_m']);radius=refs['handwheel']['radius_m']
        cx,z=_road(street,2.98);arch=Vector((cx+3.1,2.98,z+1.54));aw=.60;ah=.63
    else:
        refs=json.loads((root/street/'shader_mounts.json').read_text('utf8'))
        wheel=Vector(refs['valve_center_m']);radius=.275
        arch=Vector((2.18,23.65,4.39));aw=1.08;ah=.92
    right=scene.camera.matrix_world.to_quaternion() @ Vector((1,0,0))
    rays=[]
    def upright(label,mid,halfwidth,halfheight,through):
        for a in (-1,0,1):
            for b in (-1,0,1):
                rays.append((label,eye,mid+right*(a*halfwidth)+Vector((0,0,b*halfheight)),through))
    upright('signal',Vector((x,y,floor+.48)),.19,.43,True)
    upright('handwheel',wheel,radius,radius,True)
    upright('arch',arch,aw,ah,False)
    for a,b in [(0,0),(-.57,0),(.57,0),(0,-.42),(0,.42),(-.37,-.32),(.37,-.32),(-.37,.32),(.37,.32)]:
        water=puddle+Vector((a,b,0))
        rays.append(('reflection',eye,water,True))
        rays.append(('light_to_water',lamp,water,False))
    return rays,lamp,puddle,wheel

def _road(street,y):
    if street == 'A_salt':return 1.40*math.sin((y-5)*.16)+.046*y,2.85-.145*y
    if street == 'B_lantern':return .83*math.sin(.23*y+.18)+.40*math.sin(.40*y-.35)+.038*y,.036*y+.12*math.sin(y*.29)+.045*math.sin(.73*y)
    if street == 'C_glass':return .95*math.sin(y*.121-.6)+.032*y,.093*y+.13*math.sin(y*.15)
    raise ValueError(street)

def _prototype(key):
    path=SOURCES/key/(key+'_1k.gltf')
    if not path.is_file():raise FileNotFoundError(path)
    pre_objects=set(bpy.data.objects);pre_images=set(bpy.data.images);pre_cols=set(bpy.data.collections)
    bpy.ops.import_scene.gltf(filepath=str(path))
    made=set(bpy.data.objects)-pre_objects
    parts=[];verts=[];faces=[]
    for obj in sorted(made,key=lambda o:o.name):
        if obj.type!='MESH':continue
        mat=obj.matrix_world.copy();parts.append((obj.data,mat))
        base=len(verts);verts.extend(mat @ p.co for p in obj.data.vertices)
        faces.extend(tuple(base+i for i in p.vertices) for p in obj.data.polygons)
    if not parts:raise ValueError('Scan has no mesh: '+key)
    lo=Vector([min(p[i] for p in verts) for i in range(3)])
    hi=Vector([max(p[i] for p in verts) for i in range(3)])
    bvh=BVHTree.FromPolygons(verts,faces)
    for obj in made:bpy.data.objects.remove(obj,do_unlink=True)
    for c in set(bpy.data.collections)-pre_cols:
        if not c.objects and not c.children:bpy.data.collections.remove(c)
    for img in set(bpy.data.images)-pre_images:
        if img.source=='FILE' and not img.packed_file:img.pack()
        if img.source=='FILE' and not img.packed_file:raise RuntimeError('Missing packed scan image '+img.name)
    return parts,lo,hi,bvh

def dress(scene,street):
    if PACK in scene.collection.children:raise ValueError('Scan dressing already exists in this scene')
    camera=scene.camera
    scans={i:_prototype(i) for i in IDS}
    col=bpy.data.collections.new(PACK);scene.collection.children.link(col)
    footmat=bpy.data.materials.new('Cargo / aged oak bearing shims');footmat.diffuse_color=(.12,.078,.042,1)
    footmat.use_nodes=True
    bs=footmat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.12,.078,.042,1);bs.inputs['Roughness'].default_value=.82
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    protected,lamp,puddle,wheel=_sightlines(scene,street,dg)
    def ray(p,d,maxd):
        ok,pt,normal,_,obj,_=scene.ray_cast(dg,Vector(p),Vector(d),distance=maxd)
        return (pt,normal,obj.name) if ok else (None,None,None)
    def floor(x,y):
        _,z=_road(street,y)
        hit,normal,name=ray((x,y,z+.46),(0,0,-1),1.25)
        if hit is None or abs(hit.z-z)>.36 or abs(normal.z)<.52:return None
        return hit.z
    report=[];occupied=[]
    # A close pair belongs to the same door, the opposing stock and a far parcel have different silhouettes.
    forward=camera.location.y
    patterns=[(IDS[0],1,6.10,.84,12),(IDS[1],1,7.10,.64,-16),(IDS[1],-1,10.10,.76,23),(IDS[0],-1,15.0,.73,-12)]
    if street=='B_lantern':patterns=[(k,-side,y,h,ang) for k,side,y,h,ang in patterns]
    for idx,(key,prefside,want,h,ang) in enumerate(patterns,1):
        parts,lo,hi,bvh=scans[key];mid=Vector(((lo.x+hi.x)*.5,(lo.y+hi.y)*.5,lo.z))
        # Size refers to height for the cask and longer horizontal dimension for the crate.
        scale=h/(hi.z-lo.z if key==IDS[0] else max(hi.x-lo.x,hi.y-lo.y))
        hh=(hi.z-lo.z)*scale;wx=(hi.x-lo.x)*scale;wy=(hi.y-lo.y)*scale;theta=math.radians(ang);ct=math.cos(theta);st=math.sin(theta)
        ox=(abs(ct)*wx+abs(st)*wy)/2;oy=(abs(st)*wx+abs(ct)*wy)/2
        def rot(x,y):return (ct*x-st*y,st*x+ct*y)
        def under(lx,ly):
            pt,_,_,_=bvh.ray_cast(Vector((mid.x+lx/scale,mid.y+ly/scale,lo.z-.45/scale)),Vector((0,0,1)),(hi.z-lo.z)+.65/scale)
            return None if pt is None else (pt.z-lo.z)*scale
        reasons={}
        def fail(why):
            reasons[why]=reasons.get(why,0)+1
            return None
        def candidate(side,dy,out):
            y=forward+want+dy;x=_road(street,y)[0]+side*out
            if abs(x-_road(street,y)[0])-ox<1.60:return fail("axis")
            if any(abs(x-a)<ox+ex+.12 and abs(y-b)<oy+ey+.14 for a,b,ex,ey in occupied):return fail("occupied")
            f=floor(x,y)
            if f is None:return fail("floor")
            base=f+.32
            footprint_top=f
            for a in (-.77,0,.77):
                for b in (-.77,0,.77):
                    vx,vy=rot(wx*a/2,wy*b/2);g=floor(x+vx,y+vy)
                    if g is None or abs(g-f)>.20:return fail("floor_grid")
                    footprint_top=max(footprint_top,g)
            # Four independent shim centres under the actual scanned underside.
            feet=[]
            for a,b in [(-.29,-.29),(-.29,.29),(.29,-.29),(.29,.29)]:
                lx=wx*a;ly=wy*b;vx,vy=rot(lx,ly);z=floor(x+vx,y+vy);bottom=under(lx,ly)
                if z is None or bottom is None:return fail("support_scan")
                feet.append((x+vx,y+vy,z,bottom))
            sample=[]
            for a,b in [(0,0),(-.43,0),(.43,0),(0,-.43),(0,.43)]+([(-.42,-.42),(-.42,.42),(.42,-.42),(.42,.42)] if key==IDS[1] else []):
                lx=wx*a;ly=wy*b;vx,vy=rot(lx,ly);z=floor(x+vx,y+vy);low=under(lx,ly)
                if z is None:return fail("outline")
                if low is not None:sample.append(z-low)
            base=max([f]+sample+[g-u for _,_,g,u in feet])+.007
            if max(base+u-g for _,_,g,u in feet)>.165:return fail("shim_height")
            margin=SIGHTLINE_MARGIN
            lo_box=(x-ox-margin,y-oy-margin,min(g for _,_,g,_ in feet)-margin)
            hi_box=(x+ox+margin,y+oy+margin,base+hh+margin)
            for label,start,end,through in protected:
                if _intersects(start,end,lo_box,hi_box,through):
                    return fail('protected_'+label)
            # Cross-sections through the whole proposed volume, including both sides.
            for z in [max(base+.042,footprint_top+.075),base+hh*.52,base+hh-.035]:
                for q in [-.40,0,.40]:
                    r=ray((x-ox,y+q*2*oy,z),(1,0,0),2*ox)
                    if r[0] is not None:return fail("occupied_x "+str(r[2]))
                    r=ray((x+q*2*ox,y-oy,z),(0,1,0),2*oy)
                    if r[0] is not None:return fail("occupied_y "+str(r[2]))
            look=Vector((x,y,base+hh*.58));norm=world_to_camera_view(scene,camera,look)
            if not (.055<norm.x<.945 and .055<norm.y<.94 and norm.z>0):return fail("frame")
            vec=look-camera.location
            if ray(camera.location,vec.normalized(),max(.02,vec.length-.12))[0] is not None:return fail("camera_occlusion")
            return x,y,base,feet,norm
        choice=None
        for side in (prefside,-prefside):
            for delta in (0,.46,-.46,.92,-.92,1.38,-1.38,2.10,-2.1,3.1,4.2,5.2):
                for out in (2.61,2.48,2.78,2.32,2.91,2.19,3.04):
                    choice=candidate(side,delta,out)
                    if choice:break
                if choice:break
            if choice:break
        if choice is None:raise ValueError('No visible sound footing for '+street+' '+str(idx)+' '+str(reasons)+' bbox '+str((wx,wy,hh)))
        x,y,base,feet,screen=choice
        root=bpy.data.objects.new('Scanned cargo %02d / %s'%(idx,key),None);col.objects.link(root)
        root.empty_display_size=.09;root.location=(x,y,base);root.rotation_euler.z=theta;root.scale=(scale,scale,scale)
        for j,(data,original) in enumerate(parts):
            o=bpy.data.objects.new(key+' / %02d.%02d'%(idx,j),data);col.objects.link(o);o.parent=root;o.matrix_basis=Matrix.Translation(-mid) @ original
        pads=[]
        for j,(xx,yy,g,u) in enumerate(feet):
            top=base+u;rr=.023;corners=[(xx-rr,yy-rr),(xx+rr,yy-rr),(xx+rr,yy+rr),(xx-rr,yy+rr)]
            floorz=[floor(ax,ay) for ax,ay in corners]
            if any(zz is None for zz in floorz):floorz=[g]*4
            v=[(ax,ay,min(zz,top-.001)) for (ax,ay),zz in zip(corners,floorz)]+[(ax,ay,top) for ax,ay in corners]+[(xx,yy,g),(xx,yy,top)]
            fs=[]
            for t in range(4):
                nxt=(t+1)%4;fs.extend([(8,nxt,t),(9,t+4,nxt+4),(t,nxt,nxt+4,t+4)])
            mesh=bpy.data.meshes.new('Cargo shim');mesh.from_pydata(v,[],fs);mesh.materials.append(footmat)
            pad=bpy.data.objects.new('Bearing shim %02d.%02d'%(idx,j),mesh);col.objects.link(pad)
            pads.append({'xyz_m':[round(xx,4),round(yy,4),round(g,4)],'thickness_mm':round((top-g)*1000,2),'floor_gap_mm':round((v[8][2]-g)*1000,3),'scan_gap_mm':round((base+u-v[9][2])*1000,3)})
        report.append({'model':key,'copyright':'Poly Haven / CC0','position_m':[round(a,4) for a in (x,y,base)],'uniform_scale':round(scale,6),'yaw_deg':ang,'screen_uv':[round(screen.x,3),round(screen.y,3)],'nearest_edge_axis_m':round(abs(x-_road(street,y)[0])-ox,3),'support_contacts':pads})
        report[-1]['protected_rays']={'count':len(protected),'margin_m':SIGHTLINE_MARGIN,'rejected_candidates':{k:v for k,v in reasons.items() if k.startswith('protected_')},'signal_m':list(lamp),'puddle_m':list(puddle),'handwheel_m':list(wheel)}
        occupied.append((x,y,ox,oy))
        bpy.context.view_layer.update()
    return report

