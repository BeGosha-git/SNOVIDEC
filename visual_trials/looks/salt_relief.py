"""Native second-pass relief for the staged Salt Street. No disk writes or rendering."""
from math import cos, sin, pi, atan2, hypot
import random
import bpy
import bmesh
from mathutils import Vector


def _facade(side, y, ruin=False):
    edge = 1.40 * sin((y-5)*.16) + .046*y + side*(3.58 if ruin else 3.8)
    slope = .20*cos((y-5)*.16) + .046
    def point(u, depth, z):
        return Vector((edge+slope*u+side*depth, y+u, 2.85-.145*y+z))
    return point


def _fabric(name, tint):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*tint, 1)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = .88
    shader.inputs['Sheen Weight'].default_value = .18
    coord = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 2.3
    noise.inputs['Detail'].default_value = 4.0
    links.new(coord.outputs['Object'], noise.inputs[0])
    ramp = nodes.new('ShaderNodeValToRGB')
    for stop, factor in zip(ramp.color_ramp.elements, (.62, 1.33)):
        stop.color = (*[min(1, channel*factor) for channel in tint], 1)
    links.new(noise.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], shader.inputs['Base Color'])
    weave = nodes.new('ShaderNodeTexNoise')
    weave.inputs['Scale'].default_value = 260
    weave.inputs['Detail'].default_value = 1.4
    links.new(coord.outputs['Object'], weave.inputs[0])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value = .00043
    bump.inputs['Strength'].default_value = .27
    links.new(weave.outputs[0], bump.inputs['Height'])
    links.new(bump.outputs[0], shader.inputs['Normal'])
    return mat


def _cords(collection, name, lines, radius, material):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.resolution_u = 1
    curve.bevel_depth = radius
    curve.bevel_resolution = 3
    curve.use_fill_caps = True
    for coords in lines:
        spline = curve.splines.new('POLY')
        spline.points.add(len(coords)-1)
        for point, v in zip(spline.points, coords):
            point.co = (*v, 1)
    curve.materials.append(material)
    ob = bpy.data.objects.new(name, curve)
    collection.objects.link(ob)
    return ob


def _awning(index, side, y, height, cloth, binding, thread):
    old = bpy.data.collections['Маркиза '+str(index)]
    # Hide only the old coplanar fabric bands. The real existing iron braces stay visible.
    source = [o for o in old.objects if o.type=='MESH' and 'Кованое железо' not in o.name]
    for o in source:
        o.hide_render = True
        o.hide_viewport = True
    f = _facade(side,y)
    nx, ny = 90, 28
    def pos(t,v):
        u = -1.5+2.9*t
        base = f(u,-.10-1.20*v,height-.55*v)
        sag = .106*sin(pi*t)**1.45*sin(pi*v)+.079*sin(pi*t)*v
        # Along the unsupported span, slack converges toward alternating attachment points.
        fold = (.030*sin(7*pi*t+2.6*v)+.016*sin(13*pi*t-3*v))*sin(pi*v)*(0.2+.8*sin(pi*t))
        base.z += fold-sag
        base.x += side*.022*sin(8*pi*t)*sin(pi*v)
        return base
    verts = [pos(i/nx,j/ny) for j in range(ny+1) for i in range(nx+1)]
    faces = []
    for j in range(ny):
        for i in range(nx):
            k = j*(nx+1)+i
            faces.append((k,k+1,k+nx+2,k+nx+1))
    # Integral hanging valance folds around the front rail.
    lip=len(verts)
    for i in range(nx+1):
        t=i/nx
        p=pos(t,1);p.z-=.076+.038*(.5-.5*cos(10*pi*t));p.x-=side*.011
        verts.append(p)
    faces.extend((ny*(nx+1)+i,ny*(nx+1)+i+1,lip+i+1,lip+i) for i in range(nx))
    mesh = bpy.data.meshes.new('Холст и подгиб '+str(index))
    mesh.from_pydata(verts,[],faces);mesh.materials.append(cloth);mesh.materials.append(binding)
    for face in mesh.polygons:
        face.use_smooth=True
        row,col=divmod(face.index,nx)
        if col in (2,3,nx-4,nx-3) or row==ny:face.material_index=1
    obj=bpy.data.objects.new('Маркиза '+str(index)+' · натянутый холст',mesh);old.objects.link(obj)
    solid=obj.modifiers.new('Двойной подгиб полотна','SOLIDIFY');solid.thickness=.0023
    def offset(p):return p+Vector((0,0,.0026))
    hems=[[offset(pos(i/nx,j)) for i in range(nx+1)] for j in (0,.985)]
    hems.extend([[offset(pos(i,j/ny)) for j in range(ny+1)] for i in (.015,.985)])
    _cords(old,'Холщовый кант '+str(index),hems,.0033,binding)
    stitches=[]
    for i in range(84):
        t=i/84
        stitches.extend([[offset(pos(t,v)),offset(pos(min(1,t+.0066),v))] for v in (.02,.972)])
    _cords(old,'Двойная строчка '+str(index),stitches,.0012,thread)
    metal=bpy.data.materials['Кованое железо']
    _cords(old,'Передняя рейка и пристенный ригель '+str(index),[
        [pos(i/45,v)-Vector((0,0,.021)) for i in range(46)] for v in (0,1)],.024,metal)
    anchors=[]
    for j in range(7):
        t=j/6;p=pos(t,0);wall=f(-1.5+2.9*t,.02,height+.014)
        anchors.append([p,wall])
        anchors.append([p+Vector((.008*side,.014*cos(a*pi/12),.014*sin(a*pi/12))) for a in range(25)])
    _cords(old,'Анкеры в кладке '+str(index),anchors,.0062,metal)
    return len(source),len(faces),len(stitches),7


def _arcstones(col):
    f=_facade(1,2.2,True)
    center=f(0,0,1.40)
    slope=.20*cos((2.2-5)*.16)+.046
    def polar(p):
        u=p.y-center.y
        return hypot(u,p.z-center.z),p.x-center.x-slope*u,atan2(p.z-center.z,u)
    fixed=0
    for ob in col.objects:
        if ob.type!='MESH' or not ob.data.materials or ob.data.materials[0].name not in ('04 · Тёсаный известняк','05 · Солнечный мел'):continue
        bm=bmesh.new()
        bm.from_mesh(ob.data)
        seen=set();candidates=[]
        for v in bm.verts:
            if v in seen:continue
            component=[];stack=[v];seen.add(v)
            while stack:
                cur=stack.pop();component.append(cur)
                for e in cur.link_edges:
                    n=e.other_vert(cur)
                    if n not in seen:seen.add(n);stack.append(n)
            if len(component)!=8:continue
            coords=[polar(v.co) for v in component]
            r0=min(r for r,d,a in coords);r1=max(r for r,d,a in coords)
            d0=min(d for r,d,a in coords);d1=max(d for r,d,a in coords)
            row=0 if abs(r0-1.378)<.0004 and abs(d0+.075)<.001 else 1 if abs(r0-1.56)<.0004 and abs(d0+.23)<.001 else None
            if row is None:continue
            angles=[pi if a<-.001 else max(0,a) for _,_,a in coords]
            a0,a1=min(angles),max(angles)
            if a1-a0>.3:continue
            candidates.append((component,(r0,r1,d0,d1,a0,a1,row)))
        for component,(r0,r1,d0,d1,a0,a1,row) in candidates:
            bmesh.ops.delete(bm,geom=component,context='VERTS')
            # The face, inner soffit and exposed outer crown follow concentric arcs.
            # Rounded edges are cut into the original measured extents.
            rng=random.Random(702+int(100*a0)+row*400)
            fillet=rng.uniform(.007,.014)
            profile=[]
            for rr,dd,start in ((r1-fillet,d1-fillet,0),(r0+fillet,d1-fillet,90),
                                (r0+fillet,d0+fillet,180),(r1-fillet,d0+fillet,270)):
                for j in range(5):
                    a=(start+j*22.5)*pi/180
                    profile.append((rr+fillet*cos(a),dd+fillet*sin(a)))
            length=16;stride=len(profile);rings=[]
            for j in range(length+1):
                t=j/length;a=a0+(a1-a0)*t
                rings.append([bm.verts.new(f(rr*cos(a),dd+.0021*sin(3*pi*t+j*.14+row)*sin(pi*t),1.4+rr*sin(a))) for rr,dd in profile])
            for j in range(length):
                for k in range(stride):
                    k1=(k+1)%stride
                    face=bm.faces.new((rings[j][k],rings[j+1][k],rings[j+1][k1],rings[j][k1]));face.smooth=k%5!=4 or k in (4,14)
            bm.faces.new(rings[0]);bm.faces.new(list(reversed(rings[-1])))
            fixed+=1
        if candidates:
            bm.normal_update()
            # Fix the newly generated closed islands and preserve all original objects.
            bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
            bm.to_mesh(ob.data);ob.data.update()
        bm.free()
    if fixed!=36:raise RuntimeError(f'Expected 36 individual arch stones; measured {fixed}.')
    return fixed


def refine(scene,street):
    if street!='A_salt':return {'applied':False}
    if scene.get('salt_relief_v1'):return {'applied':True,'already_applied':True}
    clay=_fabric('Лён солеварни · тусклая охра',(.265,.163,.107))
    sage=_fabric('Лён солеварни · серый шалфей',(.164,.198,.158))
    binding=_fabric('Лён солеварни · льняная тесьма',(.286,.249,.183))
    thread=_fabric('Лён солеварни · игольная нить',(.40,.34,.23))
    totals=[0]*4
    for i,(s,y,h) in enumerate([(-1,2.8,2.83),(1,8.2,3.04),(-1,15.2,2.44)]):
        result=_awning(i,s,y,h,clay if i!=1 else sage,binding,thread)
        totals=[a+b for a,b in zip(totals,result)]
    count=_arcstones(bpy.data.collections['Нижняя руина · затвор соли'])
    bay=_anchorage(scene)
    repairs=_broken_wall_and_wheel()
    scene['salt_relief_v1']=True
    return dict(applied=True,awnings=3,hidden_old_fabric_meshes=totals[0],new_fabric_quads=totals[1],
                individual_stitches=totals[2],masonry_anchors=totals[3],curved_arch_stones=count,arc_intervals_per_stone=16,anchorage=bay,ruin=repairs)


def _anchorage(scene):
    source=bpy.data.collections['Залив · дальний план']
    # Leave the original lighthouse tower, roof, stanchions, and birds in their collection.
    retiring=('Бухта · бирюза','03 · Смытая морская краска','Дальний берег','Каштан · старое дерево','Полотнище · небелёный лён')
    old=[o for o in source.objects if o.type=='MESH' and o.data.materials[0].name in retiring]
    for ob in old:ob.hide_viewport=True;ob.hide_render=True
    dst=bpy.data.collections.new('Бухта · дальняя натура');scene.collection.children.link(dst)
    def mesh(name,verts,faces,mats,slots=None,smooth=True):
        data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
        for material in mats:data.materials.append(material)
        for face in data.polygons:
            face.use_smooth=smooth
            if slots:face.material_index=slots[face.index]
        obj=bpy.data.objects.new(name,data);dst.objects.link(obj);return obj
    def surface(name,color,rough):
        mat=bpy.data.materials.new(name);mat.use_nodes=True
        mat.diffuse_color=(*color,1);bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=rough
        return mat,bs
    water,p=surface('Бухта · толща солёной воды',(.052,.109,.109),.20)
    p.inputs['IOR'].default_value=1.336;p.inputs['Coat Weight'].default_value=.62;p.inputs['Coat Roughness'].default_value=.16
    tree=water.node_tree;nodes=tree.nodes;links=tree.links
    mapping=nodes.new('ShaderNodeVectorMath');mapping.operation='MULTIPLY'
    links.new(nodes.new('ShaderNodeTexCoord').outputs['Object'],mapping.inputs[0]);mapping.inputs[1].default_value=(1.25,5.1,1)
    noise=nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=2.6;noise.inputs['Detail'].default_value=3
    links.new(mapping.outputs[0],noise.inputs[0])
    bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.20;bump.inputs['Distance'].default_value=.006
    links.new(noise.outputs[0],bump.inputs['Height']);links.new(bump.outputs[0],p.inputs['Normal'])
    sea_z=-1.605;nx,ny=132,124
    # Nonuniform sampling concentrates vertices under the view through the bridge.
    def spacing(t,k):return (1 if t>=0 else -1)*abs(t)**k
    verts=[];faces=[]
    for j in range(ny+1):
        y=19+208*(j/ny)**1.62
        for i in range(nx+1):
            x=2+124*spacing((i-nx/2)/(nx/2),1.66)
            z=sea_z+.025*sin(.85*y+.19*x+.48*sin(.27*x))+.014*cos(1.1*y-.36*x)+.008*sin(.54*x+.86*y)
            verts.append((x,y,z))
    for j in range(ny):
        for i in range(nx):
            k=j*(nx+1)+i;faces.append((k,k+1,k+nx+2,k+nx+1))
    mesh('Пологая зыбь · настоящее волновое поле',verts,faces,[water])
    coast_mats=[]
    for label,c in [('Внутренний мыс',(.168,.219,.204)),('Дальний склон',(.228,.285,.281)),('За проливом',(.291,.346,.345)),('Скальный цоколь',(.165,.161,.126))]:
        mat,bs=surface(label,c,.91);coast_mats.append(mat)
        mt=mat.node_tree;nt=mt.nodes.new('ShaderNodeTexNoise');nt.inputs['Scale'].default_value=.38;nt.inputs['Detail'].default_value=4
        mt.links.new(mt.nodes.new('ShaderNodeTexCoord').outputs['Object'],nt.inputs[0])
        ramp=mt.nodes.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(*[v*.85 for v in c],1);ramp.color_ramp.elements[1].color=(*[v*1.1 for v in c],1)
        mt.links.new(nt.outputs[0],ramp.inputs[0]);mt.links.new(ramp.outputs[0],bs.inputs['Base Color'])
        if label!='Скальный цоколь':
            bs.inputs['Emission Color'].default_value=(*c,1);bs.inputs['Emission Strength'].default_value=.28
    def island(name,x,y,sx,sy,peak,phase,mat,rocks=False):
        n,levels=68,17
        v=[];f=[]
        for i in range(levels):
            t=i/levels;r=1-t
            for k in range(n):
                a=2*pi*k/n
                outline=1+.082*sin(3*a+phase)+.056*cos(5*a-phase*.6)+.025*sin(9*a+.6*phase)
                dx=sx*r*outline*cos(a)+sx*.14*t
                dy=sy*r*outline*sin(a)-sy*.11*t
                hill=(max(0,1-r**1.60)**.90)*(1+.16*r*sin(2*a+phase)+.16*r*cos(3*a-phase))
                z=sea_z-.43+peak*hill
                if rocks:z+=.065*r*sin(a*11+phase)*sin(pi*t)
                v.append((x+dx,y+dy,z))
        for i in range(levels-1):
            for k in range(n):
                k1=(k+1)%n
                f.extend(((i*n+k,i*n+k1,(i+1)*n+k1),(i*n+k,(i+1)*n+k1,(i+1)*n+k)))
        v.append((x+sx*.14,y-sy*.11,sea_z-.43+peak));top=len(v)-1
        f.extend(((levels-1)*n+k,(levels-1)*n+(k+1)%n,top) for k in range(n))
        return mesh(name,v,f,[mat])
    # Three receding bands of coastline. The navigable channel remains clear.
    hills=[(-41,87,32,12,7.3,2.3,0),(45,99,25,13,5.8,4.2,0),
           (-36,121,37,17,11.8,5.1,1),(58,138,37,18,13.4,1.7,1),
           (-75,154,47,19,13.6,.4,2),(69,171,51,24,15.1,3.5,2)]
    for i,(x,y,sx,sy,h,phase,mi) in enumerate(hills):island('Мыс '+str(i+1),x,y,sx,sy,h,phase,coast_mats[mi])
    rock_count,foam_count=_rock_landings(dst,mesh,sea_z,coast_mats[3])

    sail,bs=surface('Парус · просоленная парусина',(.52,.48,.358),.86);bs.inputs['Sheen Weight'].default_value=.17
    wood=bpy.data.materials['Каштан · старое дерево'];iron=bpy.data.materials['Кованое железо']
    keel,bs=surface('Смола · ватерлиния',(.059,.067,.057),.52)
    for j,(x,y,size,ang) in enumerate(((-.2,36.2,.82,.30),(8.15,41.4,.96,-.48),(-3.15,49.8,.69,.82))):
        def boat(u,side,z):return Vector((x+size*(u*cos(ang)-side*sin(ang)),y+size*(u*sin(ang)+side*cos(ang)),sea_z+size*z))
        v=[];f=[];slots=[];stations=31;rows=7
        for i in range(stations):
            t=i/(stations-1);body=sin(pi*t)**.70;u=-1.34+2.68*t
            for k in range(rows):
                q=k/(rows-1)*2-1
                sheer=.22+.17*(abs(t-.5)*2)**2.4
                z=-.22*body+(sheer+.22*body)*(abs(q)**1.66)
                v.append(boat(u,q*(.018+.43*body),z))
        for i in range(stations-1):
            for k in range(rows-1):
                a=i*rows+k;f.append((a,a+rows,a+rows+1,a+1));slots.append(0 if k in (0,rows-2) else 1)
        for i in range(stations-1):
            a=i*rows;f.append((a,a+rows,a+2*rows-1,a+rows-1));slots.append(0)
        mesh('Киленосный корпус '+str(j+1),v,f,[wood,keel],slots)
        mast=boat(-.14,0,2.95);base=boat(-.14,0,.20);bow=boat(1.25,0,.34);stern=boat(-1.29,0,.33)
        _cords(dst,'Рангоут '+str(j),[[base,mast]],.026*size,wood)
        _cords(dst,'Штаги '+str(j),[[bow,mast],[stern,mast]],.007*size,iron)
        # Quadrilateral cloth patch with a tapering head, physically bellied away from its mast.
        v=[];f=[];nr,nc=19,9
        for row in range(nr):
            t=row/(nr-1)
            for col in range(nc):
                q=col/(nc-1);length=1.16*(1-t)+.035
                v.append(boat(-.17-q*length,.19*sin(pi*q)*sin(pi*(.1+.82*t)),.49+2.35*t+.14*q*(1-t)))
        for r in range(nr-1):
            for k in range(nc-1):
                a=r*nc+k;f.append((a,a+1,a+nc+1,a+nc))
        mesh('Парус с пузом '+str(j+1),v,f,[sail])
    return {'replaced_distant_meshes':len(old),'wave_grid_quads':nx*ny,'receding_headlands':len(hills),
            'lighthouse_reef':True,'pilot_tower_foundation':True,'lofted_boat_hulls':3,'curved_sails':3,'individual_boulders':rock_count,'foam_fragments':foam_count}

def _rock_landings(dst,mesh,sea_z,rock_material):
    rng=random.Random(551077)
    foam=_fabric('Прибой · распавшаяся пена',(.42,.47,.416))
    wet_rock=_fabric('Ватерлиния · мокрая слюда',(.088,.095,.082))
    foam.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.32
    wet_rock.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.41
    verts=[];faces=[];slots=[];wash=[];count=0
    def boulder(x,y,sx,sy,emerge,phase):
        nonlocal count
        count+=1
        n,latitudes=22,11
        a0=len(verts);bottom=sea_z-.71
        top=sea_z+emerge
        half=(top-bottom)*.5
        for j in range(latitudes+1):
            lat=-pi/2+pi*(.018+.964*j/latitudes)
            for k in range(n):
                ang=phase+2*pi*k/n
                cr=cos(lat)
                lobes=1+.115*sin(3*ang+phase)+.072*cos(5*ang-2*lat+phase)+.032*sin(7*ang+4*lat)
                xx=x+sx*lobes*cr*cos(ang)+.24*sx*sin(lat)
                yy=y+sy*lobes*cr*sin(ang)-.18*sy*sin(lat)
                z=bottom+half+half*sin(lat)+cr*(.074*cos(2*ang+phase)+.047*sin(4*ang+lat))
                verts.append((xx,yy,z))
        for j in range(latitudes):
            for k in range(n):
                a=a0+j*n+k;b=a0+j*n+(k+1)%n;faces.append((a,b,b+n,a+n))
                slots.append(1 if (verts[a][2]+verts[b+n][2])*.5<sea_z+.09+.046*sin(k*.83+phase) else 0)
        faces.append(tuple(a0+latitudes*n+k for k in range(n)));slots.append(0)
        # Only interrupted glints on the seaward cheek of some rocks.
        if emerge>.10 and count%4==1:
            base=phase*.67
            wash.append([(x+1.01*sx*cos(base+i*.045),y+1.02*sy*sin(base+i*.045),sea_z+.027+.008*sin(i*.62)) for i in range(13)])
    for index,(x,y,size) in enumerate(((4.,54.,1.),(-1.72,27.5,.74))):
        # Three overlapping rock heads carry the tower. The alignment of blocks extends off-centre as a mole.
        for dx,dy,sx,sy,up in [(-.66,-.49,1.49,1.13,.72),(.72,.34,1.29,1.61,.93),(-.18,.79,1.53,1.05,.71)]:
            boulder(x+dx*size,y+dy*size,sx*size,sy*size,up*size,rng.uniform(0,5))
        for j in range(27):
            u=rng.uniform(-1.2,1.45);t=(j/26)
            xx=x-7.65*size*t+size*(.24+u*.41)*sin(t*2.6)
            yy=y+size*(1.6*t+.66*sin(t*2.8)+u*.62)
            width=size*rng.uniform(.43,.94)*(1-.29*t)
            boulder(xx,yy,width,size*rng.uniform(.37,.94),size*(.12+.64*(1-t))*rng.uniform(.45,1.25),rng.uniform(0,6))
        for j in range(13):
            t=rng.uniform(-.8,2.1);xx=x+size*(1.15+t*.44);yy=y+size*(t-1.1)
            boulder(xx,yy,size*rng.uniform(.32,.73),size*rng.uniform(.29,.69),size*rng.uniform(-.08,.28),rng.uniform(0,6))
    mesh('Молы маяков · отдельные гнейсовые валуны',verts,faces,[rock_material,wet_rock],slots)
    _cords(dst,'Прибой · разорванные полоски над рифом',wash,.019,foam)
    return count,len(wash)


def _broken_wall_and_wheel():
    wall=bpy.data.collections['Солеварня · обрушенное западное крыло']
    f=_facade(1,2.2,True)
    rng=random.Random(3346)
    repair=_fabric('Известковое ядро · соляная кладка',(.221,.199,.155))
    claymats=[_fabric('Открытая глина '+str(i),c) for i,c in enumerate(((.229,.125,.073),(.278,.145,.087),(.194,.101,.069)))]
    for mat in claymats:
        # Slow vertical weathering combined with clay grain rather than one uniform red.
        t=mat.node_tree;n=t.nodes;l=t.links;p=n.get('Principled BSDF')
        base=p.inputs['Base Color'].links[0].from_socket
        xyz=n.new('ShaderNodeSeparateXYZ');l.new(n.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
        mr=n.new('ShaderNodeMapRange');mr.inputs['From Min'].default_value=4.30;mr.inputs['From Max'].default_value=6.31;mr.inputs['To Min'].default_value=.64;mr.inputs['To Max'].default_value=1.18;l.new(xyz.outputs[2],mr.inputs[0])
        mix=n.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.94;l.new(base,mix.inputs[1]);l.new(mr.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],p.inputs['Base Color'])
    # Existing individual brick outlines remain. Only their local material and edge finish are changed.
    for ob in wall.objects:
        if ob.type=='MESH' and ob.data.materials and ob.data.materials[0].name in ('Черепица 0','Черепица 1','Черепица 2'):
            idx=int(ob.data.materials[0].name[-1]);ob.data.materials[0]=claymats[idx]
    verts=[];faces=[]
    def solid(poly,depth):
        n=len(poly);base=len(verts);verts.extend(poly);verts.extend([v+Vector((depth,0,0)) for v in poly])
        faces.extend([tuple(base+j for j in range(n)),tuple(base+j+n for j in reversed(range(n)))])
        faces.extend([(base+i,base+(i+1)%n,base+n+(i+1)%n,base+n+i) for i in range(n)])
    rows=[]
    def crest(u):return 3.35+.26*sin((u+3)*6.1)+.29*sin((u+3)*11.6)+.54*(u+3)
    for row in range(16):
        h=1.31+row*.158
        for col in range(6):
            u=-2.90+col*.287+(.134 if row%2 else 0)
            t=min(1,max(0,(u+2.95)/1.55));scar=1.35+2.27*t+.17*sin(t*14)
            if u> -1.35 or h>crest(u) or h<scar-.18:continue
            dep=.29+.035*sin(col*4+row*.75)
            rows.append((u,h,dep))
            # Compressed mortar bed follows the brick joints, 11–23 mm behind front face.
            solid([f(u-.146,dep+.015,h-.010),f(u+.150,dep+.022,h-.009),f(u+.149,dep+.023,h+.151),f(u-.146,dep+.020,h+.154)],.56)
    # Continuous broken core behind the lining; its upper profile stays below surviving brick tops.
    left=min(u-.134 for u,h,d in rows);right=max(u+.133 for u,h,d in rows)
    for i in range(25):
        a=left+(right-left)*i/25;b=left+(right-left)*(i+1)/25
        near=[h for u,h,d in rows if abs(u-(a+b)*.5)<.192]
        if not near:continue
        top=max(near)+.10
        solid([f(a,.50,.72),f(b+.004,.50,.72),f(b+.004,.50,top-.045*rng.random()),f(a,.50,top)],.47)
    data=bpy.data.meshes.new('Известковый тыл разрыва');data.from_pydata(verts,[],faces);data.materials.append(repair)
    ob=bpy.data.objects.new(data.name,data);wall.objects.link(ob)
    # Small fractured clay edges are confined to the exposed scar.
    chips=0
    for i,(u,h,dep) in enumerate(rows):
        if i%3:continue
        pts=[f(u-.061,dep-.004,h+.095),f(u-.013,dep-.008,h+.116),f(u-.038,dep-.012,h+.138),f(u-.067,dep-.003,h+.13)]
        dat=bpy.data.meshes.new('Скол ряда');dat.from_pydata(pts,[],[(0,1,2,3)]);dat.materials.append(claymats[(i+1)%3])
        ob=bpy.data.objects.new('Открытая глина · раковина',dat);wall.objects.link(ob);chips+=1
    group=bpy.data.collections['Нижняя руина · затвор соли']
    old=next(o for o in group.objects if o.type=='MESH' and o.data.materials and o.data.materials[0].name=='Полотнище · глиняный киноварный')
    old.hide_render=True;old.hide_viewport=True
    paint=_fabric('Маховик · тёртый сурик',(.243,.078,.050));t=paint.node_tree;n=t.nodes;l=t.links
    bs=n.get('Principled BSDF');bs.inputs['Sheen Weight'].default_value=0;bs.inputs['Roughness'].default_value=.72
    base=bs.inputs['Base Color'].links[0].from_socket
    mask=n.new('ShaderNodeVertexColor');mask.layer_name='GripWear'
    noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=47;noise.inputs['Detail'].default_value=4;l.new(n.new('ShaderNodeTexCoord').outputs['Object'],noise.inputs[0])
    m=n.new('ShaderNodeMath');m.operation='MULTIPLY_ADD';l.new(noise.outputs[0],m.inputs[0]);m.inputs[1].default_value=.50;l.new(mask.outputs[0],m.inputs[2])
    ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.46;ramp.color_ramp.elements[1].position=.83;l.new(m.outputs[0],ramp.inputs[0])
    mix=n.new('ShaderNodeMixRGB');l.new(ramp.outputs[0],mix.inputs[0]);l.new(base,mix.inputs[1]);mix.inputs[2].default_value=(.133,.116,.083,1);l.new(mix.outputs[0],bs.inputs['Base Color'])
    l.new(ramp.outputs[0],bs.inputs['Metallic'])
    rough=n.new('ShaderNodeMapRange');rough.inputs['To Min'].default_value=.83;rough.inputs['To Max'].default_value=.42;l.new(ramp.outputs[0],rough.inputs[0]);l.new(rough.outputs[0],bs.inputs['Roughness'])
    v=[];fac=[];wear=[];na,nb=144,28
    for a in range(na):
        ang=2*pi*a/na
        handling=max(0,cos(ang-.59))**5+.55*max(0,cos(ang-3.62))**7
        for b in range(nb):
            q=2*pi*b/nb;grip=min(1,handling*(.42+.58*max(0.,-sin(q))))
            rust=max(0.,cos(ang+1.3))*.0013*sin(7*q+13*ang)
            r=.038-.0021*grip+rust
            v.append(f(-1.91+(.31+r*cos(q))*cos(ang),-.75+r*sin(q),.91+(.31+r*cos(q))*sin(ang)))
            wear.append(grip)
        for b in range(nb):
            k=a*nb+b;fac.append((k,((a+1)%na)*nb+b,((a+1)%na)*nb+(b+1)%nb,a*nb+(b+1)%nb))
    dat=bpy.data.meshes.new('Тело литого маховика');dat.from_pydata(v,[],fac);dat.materials.append(paint)
    attr=dat.color_attributes.new(name='GripWear',type='FLOAT_COLOR',domain='POINT')
    for i,g in enumerate(wear):attr.data[i].color=(g,g,g,1)
    for face in dat.polygons:face.use_smooth=True
    ob=bpy.data.objects.new('Маховик · дуга захвата',dat);group.objects.link(ob)
    return {'backed_mortar_beds':len(rows),'continuous_core_sections':25,'clay_edge_chips':chips,'grip_wear_vertices':len(v)}
