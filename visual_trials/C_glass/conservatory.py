"""Native scene continuation: bridges, conservatory, weather, cameras and rendering."""
# Two traversable fretted bridges. Both end in the flanking buildings.
G='30 Bridges'
for bi,(y,z,grade) in enumerate([(12.8,4.50,.115),(22.4,4.98,-.083)]):
    xc=center(y);H=height(xc,y)+z
    def B(t,v,h):return(xc+t,y+v+.13*t,H+grade*t+h)
    for n in range(34):
        a=-4.5+9*n/34;b=-4.5+9*(n+1)/34-.012
        v=[B(a,-.51,0),B(b,-.51,0),B(b,.51,0),B(a,.51,0)]
        skin([[(x,y,z-.18) for x,y,z in v],v],plum,False,True)
    for s in [-1,1]:
        v=s*.535
        for vertical,r,ma in [(0,.075,oxide),(.98,.064,fresh),(.11,.035,oxide)]:
            tube([B(-4.6,v,vertical),B(4.6,v,vertical)],r,ma,12)
        for i in range(16):
            a=-4.48+.56*i; b=a+.56
            tube([B(a,v,0),B(a,v,.98)],.035,oxide,8)
            # Repeating slender split stems flare into leafy arches.
            for direction in [-1,1]:
                pts=[B((a+b)/2+direction*.26*sin(j*pi/24)**1.3,v,.13+.71*j/12) for j in range(13)]
                tube(pts,.019,dark)
        arch=[B(t,v,-.19-.76*(abs(t)/4.5)**2) for t in [-4.5+i*.25 for i in range(37)]]
        tube(arch,.073,oxide,12)
        for i in range(11):
            t=-4.25+i*.82; tube([B(t,v,-.17),B(t+.22,v,-.19-.76*(abs(t+.22)/4.5)**2)],.033,dark)
    # Continuous bearing with anchored stone corbels reaches past the local render layer.
    for side in [-1,1]:
        hspec=min((r for r in house_specs if r[0]==side),key=lambda r:abs(r[1]-y))
        _,hy,hw,hx,hz=hspec
        ty=y+.13*side*3.48
        wall_t=hx+side*.045*(ty-hy)-xc
        t1=side*3.12;t2=wall_t+side*.70
        if side*(t2-t1)<.62:t2=t1+side*.62
        def bearing_strip(start,end,top,thick,span,ma):
            a=[B(start,-span/2,top),B(end,-span/2,top),B(end,span/2,top),B(start,span/2,top)]
            skin([[(x,yy,zz-thick) for x,yy,zz in a],a],ma,False,True)
        bearing_strip(t1,t2,-.180,.075,1.16,bearing)
        for kk in range(3):
            bearing_strip(t1+side*(.04+.13*kk),t2,-.255-.20*kk,.20,1.04-.12*kk,granite[(kk+bi)%4])
        for vv in [-.40,.40]:
            tube(rounded([B(t2,vv,-1.19),B(t1+side*.61,vv,-.64),B(t1+side*.10,vv,-.28)],.15),.086,oxide,16)
# Conservatory: a crown, attached side pavilions and a real lantern. The dome is formed by
# individually curved, leaded panes seated between meridional cast ribs.
G='40 Winter conservatory'
def dome(cx,cy,base,rx,ry,H,n,bands=11):
    def D(t,a):
        f=max(.018,cos(t*pi/2)**.89)
        return (cx+rx*f*cos(a),cy+ry*f*sin(a),base+H*(.79*sin(t*pi/2)+.21*sin(t*pi/2)**4))
    for i in range(n):
        a=TAU*i/n;an=TAU*(i+1)/n
        for j in range(bands):
            lo=j/bands;hi=(j+1)/bands
            ma=glass[(3*i+j//3+(i%3))%5]
            for k in range(3):
                a0=a+(an-a)*k/3;a1=a+(an-a)*(k+1)/3
                face([D(lo,a0),D(lo,a1),D(hi,a1),D(hi,a0)],ma)
        tube([D(j/36,a) for j in range(37)],.085*rx/7,oxide,10)
    for j in range(bands):
        t=j/bands; tube([D(t,TAU*i/(n*3)) for i in range(n*3+1)],(.056 if j%3 else .093)*rx/7,oxide,10)
    for i in range(n):
        a=TAU*i/n;p=D(0,a);q=D(0,a+TAU/n)
        # Tall conservatory drum with alternating sash lights and ivory piers.
        h=2.45*rx/7
        face([(p[0],p[1],base-h),(q[0],q[1],base-h),q,p],glass[(i+1)%5])
        tube([(p[0],p[1],base-h),p],.12*rx/7,pale,10)
        # Stone drum joins the sloping foundations, behind the entry porch.
        zlo=min(height(p[0],p[1]),height(q[0],q[1]))-.24
        face([(p[0],p[1],zlo),(q[0],q[1],zlo),(q[0],q[1],base-h),(p[0],p[1],base-h)],plaster[0])
        tube([(p[0],p[1],base-h-.19),(q[0],q[1],base-h-.19)],.10*rx/7,pale,10)
        tube([(p[0],p[1],zlo),(p[0],p[1],base-h)],.137*rx/7,oxide,12)
        if i%3==0:
            tube([(cx+(p[0]-cx)*.91,cy+(p[1]-cy)*.91,base-.20),(cx+(p[0]-cx)*.50,cy+(p[1]-cy)*.50,base+.54*H),(cx,cy,base+.73*H)],.055*rx/7,dark,10)
    k=rx/7;lathe(cx,cy,base+H-.1,[(.29*k,0),(.24*k,.33*k),(.32*k,.48*k),(.13*k,.72*k),(.09*k,1.18*k),(.024*k,1.73*k)],fresh,24)
dome(2.18,28.9,9.55,6.95,4.84,8.95,28,14)
dome(-3.56,29,6.24,2.8,2.60,3.78,18,8)
dome(7.21,29.75,6.49,2.95,2.73,3.91,20,9)
# Entry terrace and tall glazed double doors terminating the pedestrian route.
for s in [-1,1]:
    box(2.18+s*1.28,25.7,2.51,.33,.53,3.79,pale)
    for j in range(3):
        box(2.18+s*(.25+.35*j),25.52,2.85,.34,.13,2.68,glass[(j+1)%5])
        tube([(2.18+s*(.25+.35*j),25.39,2.87),(2.18+s*(.25+.35*j),25.39,5.51)],.025,oxide)
for side in [-1,1]:
    for n in range(5):
        xx=2.18+side*(1.65+n*.78);zz=height(xx,24)
        box(xx,24.16,zz,.69,.28,2.27,glass[(n+1)%4])
        tube([(xx-.345,23.96,zz),(xx-.345,23.96,zz+2.31)],.046,oxide,8)
for i in range(2):
    cube_y=24.0;bx=2.18
    pts=[(bx+1.4*cos(pi*j/24),cube_y-.07,5.15+.71*sin(pi*j/24)+i*.13) for j in range(25)]
    tube(pts,.09 if i else .07,pale if i else oxide,12)
threshold_z=height(2.18,23.67)+.19
for j in range(5):
    yy=21.83+j*.42;top=threshold_z-.006-(4-j)*.077
    ground=height(2.18,yy)-.14
    box(2.18,yy,ground,3.24,.432,top-ground,pale,.022)
# Conservatory vestibule projects out of the stone drum towards the approaching visitor.
cx=2.18;vy=23.67;zz=height(cx,vy)+.19
for mode in [-1,1]:
    box(cx+mode*.65,vy,zz,1.27,.13,2.30,plum)
    for jj in range(3):
        xx=cx+mode*(.24+jj*.37);box(xx,vy-.08,zz+.32,.32,.07,1.79,glass[(jj+1)%5])
        if jj<2:
            box(xx,vy-.065,zz+.47,.26,.012,1.42,litinside)
            for h,wid in [(1.55,.18),(.58,.12)]:
                box(xx,vy-.078,zz+h,wid,.010,.17,warm)
        for hh in [.51,1.34,2.03]:box(xx,vy-.13,zz+hh,.34,.03,.035,oxide)
    tube([(cx+mode*.16,vy-.22,zz+1.02),(cx+mode*.16,vy-.22,zz+1.30)],.026,fresh,10)
arch=[(cx+1.42*cos(pi*j/32),vy-.11,zz+2.34+.93*sin(pi*j/32)) for j in range(33)]
face(arch+[(cx-1.42,vy-.11,zz+2.32),(cx+1.42,vy-.11,zz+2.32)],glass[5]);tube(arch,.134,pale,12)
for j in range(9):
    xx,yy,z=arch[4*j];tube([(cx,vy-.17,zz+2.32),(xx,vy-.17,z)],.025,oxide,8)
for j in range(18):
    a=pi*j/18;b=pi*(j+1)/18
    def awning(t,s):return(cx+1.67*cos(t)*s,vy-1.04*sin(t)*s,zz+2.38+.14*(1-s))
    face([awning(a,.12),awning(b,.12),awning(b,1),awning(a,1)],glass[(j//3)%5])
    if j%2==0:tube([awning(a,.12),awning(a,1)],.023,oxide,8)
for mode in [-1,1]:
    for rr in [1.43,1.51]:
        tube([(cx+mode*rr,vy-.09,zz),(cx+mode*rr,vy-.09,zz+2.34)],.055,pale,10)
    for j in range(4):box(cx+mode*1.72,vy+.17,zz+.48*j,.39,.69,.46,plaster[j])
# Vegetation gives the street life at the base of the glass hall. Avoid a garden across the tread.
G='45 Plants and brick ovens'
for i in range(29):
    yy=rng.uniform(2,27);side=rng.choice([-1,1]);x=center(yy)+side*rng.uniform(3.05,3.46);z=height(x,yy)+.12
    for j in range(rng.randint(3,7)):
        d=rng.uniform(.22,.52);ang=rng.random()*TAU
        p=(x,yy,z);end=(x+d*cos(ang),yy+d*sin(ang),z+rng.uniform(.25,.88))
        tube([p,Lerp(p,end,.55),end],.011,leaf,5)
        for k in range(6):
            o=V(Lerp(p,end,.24+.12*k));v=V((cos(ang),sin(ang),.21));u=V((-sin(ang),cos(ang),0))
            for s in [-1,1]:
                tip=o+u*s*(.20-.010*k)+v*.08+V((0,0,.045))
                shape=[]
                for pos in [0,.22,.48,.70,1]:
                    mid=o+(tip-o)*pos+V((0,0,.026*sin(pi*pos)))
                    width=.045*sin(pi*pos)
                    shape.append([mid-v*width,mid+V((0,0,.012*sin(pi*pos))),mid+v*width])
                mesh([a for row in shape for a in row],[(j*3+k,j*3+k+1,(j+1)*3+k+1,(j+1)*3+k) for j in range(4) for k in range(2)],leaf,True)
# A brass crucible and bundles of blowpipes at the workshop door.
for side,yy in [(-1,5.4),(1,9.1),(1,18.5)]:
    x=center(yy)+side*3.04;z=height(x,yy)+.10
    lathe(x,yy,z,[(.13,0),(.18,.03),(.175,.40),(.19,.43),(.16,.435)],bronze if 'bronze' in globals() else copper,28)
    for j in range(7):
        xx=x+rng.uniform(-.11,.11);yv=yy+rng.uniform(-.1,.1)
        tube([(xx,yv,z+.11),(xx+rng.uniform(-.17,.17),yv+rng.uniform(-.16,.14),z+rng.uniform(1,1.64))],rng.uniform(.012,.022),dark if j%2 else fresh,8)
# Distant hills, discreet chimneypots and broken white masonry coping over the roofline.
G='50 Beyond the quarter'
for layer in range(2):
    yy=51+14*layer
    pts=[(-54+i*1.40,yy,4.8+3*layer+2.1*sin(i*.151+layer)+1.4*sin(i*.267-2)+.61*cos(i*.659)) for i in range(78)]
    mesh(pts+[(x,y,-6) for x,y,z in pts],[(i,i+1,79+i,78+i) for i in range(77)],far)
for i in range(14):
    side=(-1)**i;y=1.9+i*2.16;xx=center(y)+side*rng.uniform(5.48,6.3);h=height(xx,y)+rng.uniform(6.7,10.4)
    lathe(xx,y,h,[(.24,0),(.235,.7),(.30,.75),(.31,.86),(.245,.9),(.20,1.02)],brick[i%3],18)
# Flush grouped meshes. Material-local groups make the building and glass panes independently editable.
for (group,material),(vv,ff,ss) in bucket.items():
    if group not in groups:
        groups[group]=bpy.data.collections.new(group);scene.collection.children.link(groups[group])
    name=group+' | '+material.name; data=bpy.data.meshes.new(name);data.from_pydata(vv,[],ff);data.update()
    data.materials.append(material)
    if any(ss):data.polygons.foreach_set('use_smooth',ss)
    o=bpy.data.objects.new(name,data);groups[group].objects.link(o)
    if material in glass:
        mod=o.modifiers.new('Glass thickness / rolled edge','SOLIDIFY');mod.thickness=.010+.002*(glass.index(material)%3);mod.offset=0
    elif material==puddle:
        mod=o.modifiers.new('Shallow water film','SOLIDIFY');mod.thickness=.004
counts={'objects':len(bpy.data.objects),'meshes':len(bpy.data.meshes),'triangles':sum(len(p.vertices)-2 for m in bpy.data.meshes for p in m.polygons),'materials':len(bpy.data.materials),'seed':SEED}
bucket.clear()
G='60 Cameras and light';actors=bpy.data.collections.new(G);scene.collection.children.link(actors)
def aim(obj,pt):obj.rotation_euler=(V(pt)-obj.location).to_track_quat('-Z','Y').to_euler()
def newcam(name,loc,pt,lens):
    d=bpy.data.cameras.new(name);d.lens=lens;d.clip_end=190;o=bpy.data.objects.new(name,d);actors.objects.link(o);o.location=loc;aim(o,pt);return o
eye_y=-.75;eye_x=center(eye_y)+.24
bpy.context.view_layer.update()
tread_z=max(p.z for o in groups['00 Landscape'].objects if (hit:=o.ray_cast(V((eye_x,eye_y,6)),V((0,0,-1)),distance=15))[0] for p in [hit[1]])
cam=newcam('01 / STREET · 1.65m',(eye_x,eye_y,tread_z+1.65),(center(19)+.18,19,6.05),26)
cam['height_over_walk_surface_m']=1.65
detail_y=5.75;detail_x=center(detail_y)+1.6
detail=newcam('02 / COPPER REPAIR',(detail_x,detail_y,height(detail_x,detail_y)+1.85),(-3.18,8.5,3.30),32)
scene.camera=cam
def sun(name,frompt,energy,color,angle):
    d=bpy.data.lights.new(name,'SUN');d.energy=energy;d.angle=angle;d.color=lin(color)[:3];o=bpy.data.objects.new(name,d);actors.objects.link(o);o.location=frompt;aim(o,(0,0,0));return o
def area(name,loc,target,size,energy,tint):
    d=bpy.data.lights.new(name,'AREA');d.shape='DISK';d.size=size;d.energy=energy;d.color=lin(tint)[:3];o=bpy.data.objects.new(name,d);actors.objects.link(o);o.location=loc;aim(o,target)
sun('Low winter sunlight',(7,-12,16),2.9,'fff0d9',.065)
area('Street bounce',(-.6,-4,8.8),(-2,7,2.6),8.0,560,'c6e0f6')
area('Raking light on the repair',(1.02,5.45,6.10),(-3.4,8.1,2.7),1.70,490,'f0dfc5')
for i,loc in enumerate(lights_at):
    lamp=bpy.data.lights.new('Gas flame '+str(i),'POINT');lamp.energy=44;lamp.shadow_soft_size=.085;lamp.color=lin('ffc171')[:3]
    obj=bpy.data.objects.new(lamp.name,lamp);actors.objects.link(obj);obj.location=(loc[0]+.20,loc[1],loc[2]-.09)
def spot(name,loc,target,pow,tint,size):
    d=bpy.data.lights.new(name,'SPOT');d.energy=pow;d.spot_size=size;d.spot_blend=.69;d.shadow_soft_size=.16;d.color=lin(tint)[:3]
    o=bpy.data.objects.new(name,d);actors.objects.link(o);o.location=loc;aim(o,target)
for i,(y,col,off) in enumerate([(2.6,'70e1bb',-.43),(4.1,'ff9a37',-.71),(6.0,'58dcbf',.56),(8.5,'ffc071',1.15),(10.6,'72cea9',-.2)]):
    target=road(y,off,.04)
    spot('Leaded pane projection '+str(i),(center(y)+2.9,y-.7,3.5),target,4400 if i%2 else 1850,col,.42)
world=bpy.data.worlds.new('Pearl winter overcast');world.use_nodes=True;scene.world=world
nodes=world.node_tree.nodes;links=world.node_tree.links;bg=nodes['Background'];bg.inputs[1].default_value=.35
tc=nodes.new('ShaderNodeTexCoord');tx=nodes.new('ShaderNodeTexNoise');tx.inputs['Scale'].default_value=2.2;tx.inputs['Detail'].default_value=3
links.new(tc.outputs['Normal'],tx.inputs[0]);r=nodes.new('ShaderNodeValToRGB');r.color_ramp.elements[0].position=.31;r.color_ramp.elements[1].position=.68;r.color_ramp.elements[0].color=lin('87b1bd');r.color_ramp.elements[1].color=lin('efe9d3');links.new(tx.outputs[0],r.inputs[0]);links.new(r.outputs[0],bg.inputs[0])
lp=nodes.new('ShaderNodeLightPath');bright=nodes.new('ShaderNodeBackground');bright.inputs[1].default_value=.94;links.new(r.outputs[0],bright.inputs[0])
wmix=nodes.new('ShaderNodeMixShader');links.new(lp.outputs['Is Camera Ray'],wmix.inputs[0]);links.new(bg.outputs[0],wmix.inputs[1]);links.new(bright.outputs[0],wmix.inputs[2]);links.new(wmix.outputs[0],nodes['World Output'].inputs[0])
# Distance haze is a native mist pass. The grade derives from depth, irrespective of shading or camera.
world.mist_settings.start=13;world.mist_settings.depth=47;world.mist_settings.falloff='QUADRATIC';scene.view_layers[0].use_pass_mist=True
tree=bpy.data.node_groups.new('Winter air / depth controlled','CompositorNodeTree');scene.compositing_node_group=tree
tree.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
rl=tree.nodes.new('CompositorNodeRLayers');out=tree.nodes.new('NodeGroupOutput');mix=tree.nodes.new('ShaderNodeMixRGB') if hasattr(bpy.types,'ShaderNodeMixRGB') else tree.nodes.new('CompositorNodeMixRGB')
# ShaderNodeMixRGB is available as a legacy compositor node on some versions only.
intensity=tree.nodes.new('ShaderNodeMath');intensity.operation='MULTIPLY';intensity.inputs[1].default_value=.42
mix.inputs[2].default_value=(.43,.57,.55,1);tree.links.new(rl.outputs['Mist'],intensity.inputs[0]);tree.links.new(intensity.outputs[0],mix.inputs[0]);tree.links.new(rl.outputs['Image'],mix.inputs[1]);tree.links.new(mix.outputs[0],out.inputs[0])
scene.render.engine='CYCLES';scene.cycles.samples=40;scene.cycles.use_denoising=True;scene.cycles.adaptive_threshold=.035;scene.cycles.max_bounces=5;scene.cycles.transparent_max_bounces=4;scene.cycles.diffuse_bounces=2
scene.render.resolution_x=1504;scene.render.resolution_y=940;scene.render.image_settings.file_format='PNG';scene.render.resolution_percentage=100;scene.render.film_transparent=False
scene.view_settings.view_transform='AgX';scene.view_settings.exposure=.18
try:scene.view_settings.look='AgX - Medium High Contrast'
except TypeError:pass
scene.render.threads_mode='FIXED';scene.render.threads=6
# Prefer native OptiX when present; the saved scene also renders on CPU machines.
try:
    prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.refresh_devices()
    if any(d.type=='OPTIX' for d in prefs.devices):
        for d in prefs.devices:d.use=d.type=='OPTIX'
        scene.cycles.device='GPU'
except Exception:pass
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':a.spaces.active.region_3d.view_perspective='CAMERA';a.spaces.active.overlay.show_overlays=False;a.spaces.active.shading.color_type='MATERIAL'
preview='--draft' in sys.argv
if not preview:
    bpy.context.preferences.filepaths.save_version=0;scene.render.filepath='//street.png'
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'street.blend'),compress=True)
for name,c in [('street',cam),('detail',detail)]:
    if '--prepare' in sys.argv:break
    scene.camera=c
    if preview:scene.render.resolution_percentage=43;scene.cycles.samples=6
    scene.render.filepath=str(ROOT/(('draft_' if preview else '')+name+'.png'))
    bpy.ops.render.render(write_still=True)
if not preview:
    spine=[V(road(-7+j*.25,0,.045)) for j in range(121)]
    counts.update({'camera_height_m':1.65,'resolution':[1504,940],'cameras':2,'native_pbr':True,'external_images':0,'house_count':14,'bridges':2,'cupolas':3,'nominal_curb_to_curb_m':6.72,'walk_length_m':round(sum((b-a).length for a,b in zip(spine,spine[1:])),2),'sheet_glass_thickness_mm':[10,12,14],'glass_ior':1.515})
    (ROOT/'metrics.json').write_text(json.dumps(counts,ensure_ascii=False,indent=2),'utf8')

