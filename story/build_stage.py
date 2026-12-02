"""Build the native table and 150 editable cue cards. Blender 5.3, background mode."""
from pathlib import Path
import bpy, math, json, textwrap
from mathutils import Vector
ROOT=Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='00_TABLE'
font=bpy.data.fonts.load(str(ROOT/'font/DejaVuSans.ttf'))
font.pack()
font.filepath='//font/DejaVuSans.ttf'
def coll(s,name):
    c=bpy.data.collections.new(name)
    s.collection.children.link(c)
    return c
def joint(obj,c):
    for old in list(obj.users_collection): old.objects.unlink(obj)
    c.objects.link(obj);return obj
def color(value):
    raw=bytes.fromhex(value)
    return tuple((x/255/12.92 if x/255<=.04045 else ((x/255+.055)/1.055)**2.4) for x in raw)+(1,)
def mat(name,tint,metal=0,rough=.4,grain=0):
    m=bpy.data.materials.new(name);m.diffuse_color=color(tint);m.use_nodes=True
    n=m.node_tree.nodes;bs=n.get('Principled BSDF');bs.inputs['Base Color'].default_value=color(tint)
    bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
    if grain:
        tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=grain;tex.inputs['Detail'].default_value=2.5
        bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.18;bump.inputs['Distance'].default_value=.014
        m.node_tree.links.new(tex.outputs['Fac'],bump.inputs['Height']);m.node_tree.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    return m
wood=mat('Walnut / waxed grain','593d2e',.05,.39,36)
enamel=mat('Enamel / pump green','22483e',.38,.32,55)
brass=mat('Brushed brass','d4a65f',.72,.33,80)
bronze=mat('Red bronze','a76543',.67,.4,45)
shadow=mat('Graphite and rubber','192524',.18,.44,48)
cream=mat('Warm porcelain','e2d7b2',.1,.48,51)
gold=mat('Upper flag / ochre','edb341',.16,.37,20)
jade=mat('Lower flag / aquamarine','58ac99',.28,.37,25)
water=mat('Water in test trough','358086',.5,.2,7)
ink=mat('Screen headings','e4d5b1',0,.8)
def emission(name,tint):
    m=bpy.data.materials.new(name);m.use_nodes=True
    n=m.node_tree.nodes;out=n.get('Material Output');em=n.new('ShaderNodeEmission')
    em.inputs[0].default_value=color(tint);m.node_tree.links.new(em.outputs[0],out.inputs[0]);return m
boardink=emission('Card / pale ink','e9dcbd')
boardaccent=emission('Card / green ink','65b9a0')
def apply(obj,c,name,material):
    obj.name=name;joint(obj,c)
    if material:obj.data.materials.append(material)
    return obj
def bevel(obj,amount):
    mod=obj.modifiers.new('Rounded manufactured edge','BEVEL');mod.width=amount;mod.segments=4
    mod=obj.modifiers.new('Weighted face normals','WEIGHTED_NORMAL');mod.keep_sharp=True
def box(c,name,loc,size,ma,edge=.04):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=apply(bpy.context.object,c,name,ma)
    for v in o.data.vertices:
        for i in range(3):v.co[i]*=size[i]
    if edge:bevel(o,min(edge,min(size)*.42))
    return o
def cyl(c,name,loc,r,depth,ma):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=r,depth=depth,location=loc);o=apply(bpy.context.object,c,name,ma)
    for poly in o.data.polygons:poly.use_smooth=len(poly.vertices)==4
    bevel(o,min(depth*.25,r*.15,.035));return o
def line(c,name,pts,r,ma):
    data=bpy.data.curves.new(name,'CURVE');data.dimensions='3D';data.bevel_depth=r;data.bevel_resolution=3
    s=data.splines.new('POLY');s.points.add(len(pts)-1)
    for p,co in zip(s.points,pts):p.co=(*co,1)
    o=bpy.data.objects.new(name,data);c.objects.link(o);data.materials.append(ma);return o
def label(c,name,words,loc,scale,ma,align='CENTER'):
    data=bpy.data.curves.new(name,'FONT');data.body=words;data.font=font;data.size=scale;data.align_x=align;data.space_line=1.13
    o=bpy.data.objects.new(name,data);c.objects.link(o);o.location=loc;data.materials.append(ma);return o
def camera(s,c,name,loc,aim,zoom):
    d=bpy.data.cameras.new(name);d.type='ORTHO';d.ortho_scale=zoom
    o=bpy.data.objects.new(name,d);c.objects.link(o);o.location=loc;o.rotation_euler=(Vector(aim)-o.location).to_track_quat('-Z','Y').to_euler();s.camera=o;return o
def light(c,name,loc,aim,power,size,tint):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;d.color=color(tint)[:3]
    o=bpy.data.objects.new(name,d);c.objects.link(o);o.location=loc;o.rotation_euler=(Vector(aim)-o.location).to_track_quat('-Z','Y').to_euler()
def setup(s):
    s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=True
    s.render.resolution_x=1440;s.render.resolution_y=900;s.render.resolution_percentage=100;s.render.fps=24
    w=bpy.data.worlds.new(s.name+'_Ambient');w.color=(.065,.08,.07);s.world=w
scene.frame_end=432
setup(scene)
c_stage=coll(scene,'TABLE / chassis')
c_parts=coll(scene,'TABLE / transmission')
c_trial=coll(scene,'TABLE / outcomes')
c_people=coll(scene,'TABLE / handoff')
c_title=coll(scene,'TABLE / inscriptions')
c_cam=coll(scene,'TABLE / camera and light')
c_ctrl=coll(scene,'TABLE / controls')
camera(scene,c_cam,'Camera.Workshop',(2.4,-9.5,7.9),(0,0,.68),9.6)
light(c_cam,'Lamp.west',(-3,-4,6),(0,0,.5),970,5,'fff0c9')
light(c_cam,'Daylight.quay',(1.8,4.5,5),(0,.5,.6),1300,4,'cee1de')
light(c_cam,'Reflection.edge',(5,-1,4),(0,0,0),490,3.2,'e7cba7')
box(c_stage,'Worktop', (0,0,-.02),(8.4,4.34,.45),wood,.16)
for z,wid in [(.21,8.18),(.26,8.04)]:
    box(c_stage,'Case.flange',(0,0,z),(wid,4.0,.12),bronze if z<.25 else shadow,.12)
box(c_stage,'Cast enamel panel',(0,.02,.36),(7.92,3.86,.21),enamel,.13)
for x in [-3.76,3.76]:
    for y in [-1.69,1.69]:
        cyl(c_stage,'Case.screw',(x,y,.475),.075,.027,brass)
        box(c_stage,'Screw.slot',(x,y,.49),(.081,.012,.005),shadow,.002)
# Two independently lifted semaphores with enamel scales.
for i,(x,tint) in enumerate([(-2.64,gold),(-1.57,jade)]):
    box(c_parts,'Semaphore.base.'+str(i),(x,.63,.50),(.52,.63,.13),shadow)
    cyl(c_parts,'Semaphore.guide.'+str(i),(x,.68,1.12),.045,1.25,brass)
    for j in range(5):
        box(c_parts,'Calibration.'+str(i)+'.'+str(j),(x-.11,.47,.68+j*.17),(.10,.04,.018),cream,.005)
    flag=box(c_parts,'Flag.'+str(i),(x+.16,.66,.77),(.36,.085,.29),tint,.045)
    label(c_title,'CircuitLabel.'+str(i),['I   ВЕРХ','II   НИЗ'][i],(x,.08,.48),.173,cream)
box(c_parts,'Switch base',(-.38,.52,.51),(.68,.66,.13),shadow,.1)
lever=box(c_parts,'Handle',(-.38,.50,.85),(.105,.11,.67),bronze,.045)
handle=box(c_parts,'Handle.grip',(0,0,.31),(.36,.20,.19),shadow,.075);handle.parent=lever
for x in [-1.10,-.54]:
    cyl(c_parts,'Contact terminal',(x,-.47,.53),.091,.12,brass)
bridge=box(c_parts,'Removable bridge',(-.82,-.47,.62),(.69,.13,.08),bronze,.035)
for i in range(2):
    x=-2.64+1.07*i
    line(c_parts,'Copper line.'+str(i),[(x,.45,.50),(x,-.35-.14*i,.50),(-1.1+.56*i,-.35-.14*i,.50)],.019,bronze)
# A pocket dial, trapped queue, gate, manual seventh position and hydraulic trough.
cx,cy=1.1,.95
cyl(c_trial,'Clock bezel',(cx,cy,.5),.64,.115,brass)
cyl(c_trial,'Clock face',(cx,cy,.565),.568,.036,cream)
for i in range(30):
    t=math.tau*i/30
    line(c_trial,'Dial tick',[(cx+.465*math.sin(t),cy+.465*math.cos(t),.589),(cx+.52*math.sin(t),cy+.52*math.cos(t),.589)],.010 if i%5 else .018,shadow)
arm=box(c_trial,'Clock minute hand',(cx,cy,.614),(.037,.43,.023),shadow,.007)
for v in arm.data.vertices:v.co.y+=.19
cyl(c_trial,'Clock cap',(cx,cy,.64),.06,.035,bronze)
box(c_trial,'Trough',(2.57,.85,.54),(1.49,1.04,.17),shadow,.10)
pool=box(c_trial,'Flood extent',(2.57,.85,.642),(1.28,.84,.027),water,.06)
for idx in range(2):
    box(c_trial,'Gauge stop',(1.9+idx*1.35,.85,.67),(.07,1.04,.18),brass)
gate=box(c_trial,'Gate leaf',(2.57,.93,.84),(1.23,.08,.35),bronze,.027)
box(c_trial,'Queue rail', (2.06,-.17,.53),(2.83,.28,.11),shadow,.03)
for i in range(6):
    p=cyl(c_trial,'Passenger.'+str(i),(.90+i*.23,-.17,.65),.069,.14,jade if i==5 else cream)
box(c_trial,'Seventh.socket',(3.23,-.19,.56),(.44,.47,.15),brass)
pin=cyl(c_trial,'External.operator',(3.23,-.19,.91),.11,.32,shadow)
label(c_title,'Trough.label','НИЖНИЙ ПРОЛЁТ',(2.64,.17,.475),.122,cream)
label(c_title,'Handle.label','ПУСК',(-.38,-.03,.482),.14,cream)
# A single strip travels from its dock to either receiver.
for x,t in [(-2.42,'ПОСТ   /   ЮР'),(2.42,'ЛЕСТНИЦА   /   ДАША')]:
    box(c_people,'Receiver '+t,(x,-1.05,.49),(1.53,.57,.10),shadow,.065)
    box(c_people,'Receiver lining '+t,(x,-1.05,.55),(1.34,.41,.025),bronze,.035)
    label(c_title,'Custodian '+t,t,(x,-1.66,.483),.152,cream)
    hood=box(c_people,'Hood.post' if x<0 else 'Shield.stair',(x,-.82,.588),(1.34,.44,.046),enamel if x<0 else cream,.018)
    for vertex in hood.data.vertices:vertex.co.y-=.22
    for side in [-1,1]:
        pin_hinge=cyl(c_people,'Hinge',(x+side*.43,-.82,.59),.040,.19,brass)
        pin_hinge.rotation_euler.y=math.pi/2
    for n in range(3):
        rib=box(c_people,'Shutter rib',((n-1)*.31,-.24,.032),(.035,.33,.014),brass if x<0 else bronze,.004)
        rib.parent=hood
slip=box(c_people,'Single countermark',(0,-1.05,.60),(.89,.33,.055),brass,.045)
for k in range(4):
    arc=line(c_people,'Palm ridge',[(.045*math.cos(a*.13)+.10*k-.18,.085*math.sin(a*.13),.031) for a in range(31)],.0067,shadow);arc.parent=slip
label(c_title,'Title plate','МЕРИДИАН   /   СТОЛ ПЕРЕДАЧИ',(0,-1.82,.481),.123,brass)
box(c_stage,'Concrete floor',(0,0,-.49),(200,200,.35),mat('Workshop stone','242e2b',.05,.85,24),0)
ctrl=bpy.data.objects.new('CTRL / смена',None);c_ctrl.objects.link(ctrl);ctrl.empty_display_type='CIRCLE';ctrl.empty_display_size=.28
def track(name,keys):
    for fr,v in keys:
        ctrl[name]=float(v);ctrl.keyframe_insert(data_path='["'+name+'"]',frame=fr)
    ctrl.id_properties_ui(name).update(description=name,min=min(x[1] for x in keys),max=max(x[1] for x in keys))
def d(obj,prop,axis,key,expr):
    f=obj.driver_add(prop,axis);driver=f.driver;driver.type='SCRIPTED'
    v=driver.variables.new();v.name='value';v.type='SINGLE_PROP';v.targets[0].id=ctrl;v.targets[0].data_path='["'+key+'"]'
    driver.expression=expr
def keys(*entries):return list(entries)
track('upper',keys((1,0),(15,0),(25,1),(48,1),(60,0),(74,0),(84,1),(97,1),(103,0),(432,0)))
track('lower',keys((1,0),(15,0),(27,1),(48,1),(60,0),(432,0)))
track('press',keys((1,0),(15,0),(24,1),(46,1),(58,0),(74,0),(84,1),(94,1),(101,0),(432,0)))
track('unplug',keys((1,0),(48,0),(64,1),(432,1)))
track('receiver',keys((1,0),(104,0),(119,-1),(136,-1),(147,0),(151,0),(167,1),(181,1),(194,0),(432,0)))
track('clock',keys((1,0),(194,0),(220,.52),(244,.52),(254,0),(266,0),(311,1),(321,0),(332,0),(401,1),(432,1)))
track('tide',keys((1,0),(258,0),(281,.1),(310,1),(316,1),(329,0),(432,0)))
track('shut',keys((1,0),(204,0),(219,1),(243,1),(254,0),(261,1),(274,1),(288,0),(323,0),(334,1),(345,1),(356,0),(432,0)))
track('advance',keys((1,0),(266,0),(311,.53),(319,.53),(329,0),(345,0),(394,1),(432,1)))
track('seventh',keys((1,0),(332,0),(345,1),(397,1),(410,0),(432,0)))
d(bpy.data.objects['Flag.0'],'location',2,'upper','.77+.67*value')
d(bpy.data.objects['Flag.1'],'location',2,'lower','.77+.67*value')
d(lever,'rotation_euler',0,'press','-.64*value')
d(bridge,'location',1,'unplug','-.47-.34*value')
d(bridge,'rotation_euler',2,'unplug','.39*value')
d(slip,'location',0,'receiver','2.42*value')
d(bpy.data.objects['Hood.post'],'rotation_euler',0,'receiver','-1.17*max(0,-value)')
d(bpy.data.objects['Shield.stair'],'rotation_euler',0,'receiver','-1.17*max(0,value)')
d(arm,'rotation_euler',2,'clock','-5.65*value')
d(pool,'scale',1,'tide','.18+.82*value')
d(gate,'location',2,'shut','1.06-.37*value')
for i in range(6):d(bpy.data.objects['Passenger.'+str(i)],'location',0,'advance',str(.90+i*.23)+'+.88*value')
d(pin,'location',2,'seventh','.91-.18*value')
for fr,txt in [(1,'01 · один нажим'),(27,'Два флажка'),(52,'02 · снять мостик'),(84,'Один флажок'),(103,'03А · оттиск Юру'),(148,'03Б · оттиск Даше'),(195,'04А · ПЕЧАТЬ'),(220,'Ход остановлен'),(255,'04Б · РАЗМЫКАНИЕ'),(310,'Нижний пролёт залит'),(329,'04В · УДЕРЖАНИЕ'),(394,'Последняя рука перешла'),(410,'Отпустить контакт')]:
    scene.timeline_markers.new(txt,frame=fr)
for start,end,text in [(1,51,'ИСПЫТАНИЕ   /   ОДИН НАЖИМ, ДВА ФЛАЖКА'),(52,102,'СНЯТ МОСТИК   /   ОДИН ФЛАЖОК'),(103,147,'ОТТИСК ПРИНИМАЕТ   /   ЮР У ПОСТА'),(148,194,'ОТТИСК ПРИНИМАЕТ   /   ДАША У ЛЕСТНИЦЫ'),(195,254,'ПЕЧАТЬ   /   МИНУТА ОСТАЛАСЬ ПОД ЗАМКОМ'),(255,328,'РАЗМЫКАНИЕ   /   ВОДА ПОДНИМАЕТСЯ'),(329,432,'УДЕРЖАНИЕ   /   ДОЖДАТЬСЯ ПОСЛЕДНЕЙ РУКИ')]:
    caption=label(c_title,'Caption.'+str(start),text,(0,1.66,.486),.184,cream)
    for f,hide in [(0,True),(start,False),(end+1,True)]:
        caption.hide_render=hide;caption.keyframe_insert(data_path='hide_render',frame=f)
        caption.hide_viewport=hide;caption.keyframe_insert(data_path='hide_viewport',frame=f)
ctrl.animation_data.action.name='Operate / relay, handoff, outcomes'
scene.frame_set(27)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.shading.color_type='MATERIAL';area.spaces.active.overlay.show_overlays=False
rows=json.loads((ROOT/'shot_table.json').read_text('utf8'))
scenes={}
for row in rows:
    ident=row['scene']
    if ident not in scenes:
        s=bpy.data.scenes.new(ident);scenes[ident]=s;setup(s)
        s.render.resolution_x=1440;s.render.resolution_y=900
        c=coll(s,'CAM.'+ident);camera(s,c,'Camera.'+ident,(0,0,8),(0,0,0),10)
    s=scenes[ident];c=coll(s,row['collection'])
    fr,approach,mark1,act,mark2,last=row['frames'];s.frame_end=last
    s.timeline_markers.new(row['id']+' · '+row['title'],frame=fr)
    # Every card has a real native action, independently selectable and editable.
    a=label(c,row['actor'],row['title'],(-4.4,1.55,0),.35,boardink,'LEFT')
    a['source_id']=row['id'];a['cast']=row['cast'];a['phase_frames']=row['frames']
    head=label(c,'Header.'+row['id'],row['id']+'    /    '+row['cast'][:54],(0,.56,-.003),.15,boardaccent,'LEFT');head.parent=a
    for idx,(words,offset) in enumerate([(row['body'],-.51),(row['proof'],-2.00)]):
        txt=label(c,'Body.'+row['id']+'.'+str(idx),'\n'.join(textwrap.wrap(words,73)),(0,offset,-.003),.222 if idx==0 else .199,boardink if idx==0 else boardaccent,'LEFT');txt.parent=a
    # Move entire card outside camera before/after. The other cards stay in their own collections.
    for f,x in [(fr-1,30),(fr,-4.45),(last,-4.45),(last+1,30)]:
        a.location.x=x;a.keyframe_insert(data_path='location',index=0,frame=f)
    action=a.animation_data.action;action.name=row['action']
    for layer in action.layers:
        for strip in layer.strips:
            bag=strip.channelbag(a.animation_data.action_slot)
            if bag:
                for fc in bag.fcurves:
                    for p in fc.keyframe_points:p.interpolation='CONSTANT'
for s in scenes.values():s.frame_set(1)
readme=bpy.data.texts.new('Открыть первым.txt')
readme.write('Стол передачи: Space для просмотра, HOME для всей длины. 27 — два флажка; 84 — один; 119 и 167 — два возможных получателя; 220, 310, 394 — три отдельных исхода. В Scene выберите EVENTS, SYSTEMS либо одну из шести DREAM. Каждая дорожка содержит нативные редактируемые карточки. Отмеченные кадры и условия воспроизведения перечислены в shot_table.json.')
scene.frame_set(27)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Стол передачи.blend'),compress=True)

