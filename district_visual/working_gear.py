"""Castings and light fixtures fastened to existing street walls and jetty timbers."""
import math
import bpy
from mathutils import Vector
from dressing import shell, line

UP=Vector((0,0,1))
TAU=math.tau

def turning(col,name,origin,axis,profile,mat,steps=48):
    axis=axis.normalized();a=axis.orthogonal().normalized();b=axis.cross(a)
    points=[origin+axis*z+(a*math.cos(TAU*i/steps)+b*math.sin(TAU*i/steps))*r
            for z,r in profile for i in range(steps)]
    faces=[]
    for row in range(len(profile)-1):
        for i in range(steps):
            j=row*steps+i;k=row*steps+(i+1)%steps
            faces.append((j,k,k+steps,j+steps))
    faces.extend([tuple(reversed(range(steps))),tuple(range(len(points)-steps,len(points)))])
    return shell(col,name,points,faces,mat)

def ring(col,name,c,axis,rad,thick,mat):
    axis=axis.normalized();a=axis.orthogonal().normalized();b=axis.cross(a)
    line(col,name,[[c+rad*(a*math.cos(TAU*i/72)+b*math.sin(TAU*i/72)) for i in range(73)]],mat,thick)

def add_sconce(col,wall,n):
    tangent=n.cross(UP).normalized()
    turning(col,'Розетка настенного крюка',wall,n,[(0,.098),(.015,.105),(.033,.084)],'iron')
    arm=[wall+n*(.02+.49*t)+UP*(.18*math.sin(t*math.pi)-.04*t) for t in (j/24 for j in range(25))]
    line(col,'Кованая консоль', [arm], 'iron',.021)
    line(col,'Раскос консоли',[[wall-UP*.18,wall+n*.10-UP*.155,wall+n*.27+UP*.094]],'iron',.014)
    tip=arm[-1];ring(col,'Звено подвеса',tip-UP*.043,tangent,.05,.01,'brass')
    top=tip-UP*.095
    turning(col,'Медный козырёк',top,UP,[(-.094,.183),(-.083,.186),(-.052,.115),(-.01,.066),(0,.03)],'patina')
    glass=top-UP*.22
    turning(col,'Выдутое стекло под козырьком',glass,UP,[(-.124,.051),(-.107,.089),(-.066,.112),(.031,.118),(.11,.094),(.132,.078)],'lamp_opal')
    turning(col,'Поддон фонаря',glass,UP,[(-.153,.034),(-.14,.086),(-.125,.12),(-.109,.115)],'brass')
    for i in range(5):
        a=i*TAU/5;rad=n*math.cos(a)+tangent*math.sin(a)
        line(col,'Прут защитной клетки',[[glass+rad*r+UP*z for r,z in ((.077,.13),(.12,.055),(.127,-.048),(.093,-.128))]],'iron',.0065)
    for h,r in ((-.069,.122),(.043,.125)):ring(col,'Обод клетки',glass+UP*h,UP,r,.004,'iron')
    bulb=bpy.data.lights.new('Свет под козырьком','POINT');bulb.energy=38;bulb.color=(1,.48,.22);bulb.shadow_soft_size=.11
    obj=bpy.data.objects.new(bulb.name,bulb);col.objects.link(obj);obj.location=glass+n*.15
    return list(glass)

def add_stopcock(col,wall,n,ground):
    axis_point=Vector((wall.x,wall.y,ground)) + n*.24
    y=n.cross(UP).normalized()
    turning(col,'Корпус запорного вентиля',axis_point,UP,[(0,.14),(.052,.14),(.073,.087),(.43,.086),(.45,.128),(.51,.128),(.55,.085),
            (.68,.096),(.74,.149),(.86,.158),(.95,.118),(1.,.089),(1.14,.084),(1.19,.126),(1.25,.126),(1.28,.087)],'patina')
    start=axis_point+UP*1.28
    bend=[start+UP*(.235*math.sin(a))-n*(.235*(1-math.cos(a))) for a in (math.pi*j/48 for j in range(25))]
    line(col,'Колено водопровода',[bend+[bend[-1]-n*.036]],'patina',.083)
    for h in (.47,1.22):
        for j in range(6):
            a=TAU*j/6;q=axis_point+UP*(h+.038)+.11*(n*math.cos(a)+y*math.sin(a))
            turning(col,'Гайка фланца',q,UP,[(-.015,.018),(.009,.018)],'iron',6)
    axis=axis_point+UP*.816
    turning(col,'Сальник и шток',axis,n,[(.09,.072),(.14,.087),(.175,.078),(.19,.036),(.29,.031),(.31,.047)],'brass')
    center=axis+n*.32
    ring(col,'Маховик с протёртым ободом',center,n,.222,.021,'brass')
    for i in range(5):
        a=TAU*i/5
        arc=[center+(.025+.184*t)*(UP*math.sin(a+t*.26)+y*math.cos(a+t*.26))-n*math.sin(t*math.pi)*.024 for t in (j/9 for j in range(10))]
        line(col,'Спица маховика',[arc],'patina',.012)
    turning(col,'Осевая гайка',center,n,[(-.018,.044),(.027,.044),(.038,.034)],'brass',6)
    return list(axis_point)

def add_capstan(col,p,f,right):
    profile=[(-.026,.41),(.010,.43),(.044,.43),(.05,.36),(.087,.35),(.12,.29),(.16,.286),(.19,.328),
             (.218,.34),(.252,.32),(.29,.267),(.37,.219),(.46,.193),(.56,.197),(.64,.232),(.70,.296),
             (.737,.34),(.773,.333),(.798,.292),(.824,.269),(.882,.259),(.934,.237),(.956,.181)]
    turning(col,'Шпиль ручной выборки швартова',p,UP,profile,'patina',80)
    for i in range(8):
        a=i*TAU/8;rad=right*math.cos(a)+f*math.sin(a)
        turning(col,'Анкер в настиле',p+rad*.374+UP*.046,UP,[(-.004,.032),(.013,.035),(.03,.028)],'iron',6)
        turning(col,'Гнездо вымбовки',p+rad*.251+UP*.854,rad,[(-.006,.038),(.009,.038),(.014,.03)],'iron')
    stripe=[p+(right*math.cos(t)+f*math.sin(t))*(.254-.046*math.sin(math.pi*i/241))+UP*(.338+i*.00095)
            for i,t in enumerate([i*TAU*3.1/241 for i in range(242)])]
    def lay(name,path):
        strands=[[] for _ in range(3)];distance=0
        for i,v in enumerate(path):
            axis=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
            side=axis.cross(UP).normalized();top=side.cross(axis).normalized()
            if i:distance+=(v-path[i-1]).length
            for j,strand in enumerate(strands):
                angle=distance*TAU/.116+j*TAU/3
                strand.append(v+.011*(side*math.cos(angle)+top*math.sin(angle)))
        line(col,name,strands,'rope',.012)
    lay('Три пряди рабочего швартова',stripe)
    c=p-right*.75+f*.46;coil=[]
    for i in range(411):
        t=i*TAU/65;r=.22+.00039*i
        coil.append(c+right*(r*math.cos(t))+f*(.65*r*math.sin(t))+UP*(.023+.005*math.sin(t+.4)))
    end=stripe[0]
    link=[end.lerp(coil[0],i/30)-UP*(.095*math.sin(math.pi*i/30)) for i in range(31)]
    lay('Свободный ход троса и уложенная бухта',link+coil[1:])
    return list(p)

def seine_rack(scene,graph,col,eye,f,right):
    center=eye+f*10.5-right*3.9
    poles=[]
    for offset in (-1.4,1.4):
        origin=center+f*offset+UP
        hit,p,n,_,obj,_=scene.ray_cast(graph,origin,-UP,distance=4.2)
        if not hit or n.z<.75 or not any(m and m.name=='Q_wood' for m in obj.data.materials):return None
        poles.append(p)
    for q in poles:
        turning(col,'Стойка сушила',q,UP,[(-.08,.074),(.015,.075),(1.85,.060),(2.12,.052)],'timber')
        turning(col,'Крепление стойки',q,UP,[(0,.103),(.045,.103),(.065,.079),(.17,.078)],'iron')
    def node(x,v):
        sag=math.sin(x*math.pi)
        return poles[0].lerp(poles[1],x)+UP*(2.00-.14*sag-(1.11+.29*sag)*v)+right*(.16*sag*v+.027*math.sin(14*x+4*v))
    cord=[node(i/48,0) for i in range(49)]
    line(col,'Тетива сушила',[cord],'rope',.013)
    paths=[]
    for i in range(1,28):
        for j in range(9):
            if (i+j)%2:continue
            for d in (-1,1):paths.append([node(i/28,j/9),node((i+d)/28,(j+1)/9)])
    line(col,'Ромбическая ячея сети',paths,'rope',.0032)
    for i in range(1,12):
        p=node(i/12,0);turning(col,'Пробковый поплавок',p,f,[(-.052,.018),(-.04,.032),(.034,.032),(.052,.018)],'timber',16)
    return [list(q) for q in poles]

def equip(scene,report):
    col=bpy.data.collections.new('Рабочие места на улице и у воды');scene.collection.children.link(col)
    graph=bpy.context.evaluated_depsgraph_get();spots={}
    for rec in report['cameras']:
        name=rec['name']
        if name not in ('street','quay','promenade'):continue
        eye=Vector(rec['eye']);f=Vector(rec['target'])-eye;f.z=0;f.normalize();right=f.cross(UP)
        if name=='quay':
            for distance,side in ((3.8,-1.64),(4.4,-1.3),(4.8,-1.15)):
                p=eye+f*distance+right*side
                ok,q,n,_,obj,_=scene.ray_cast(graph,p+UP*1.1,-UP,distance=4)
                if ok and n.z>.78 and any(m and m.name=='Q_wood' for m in obj.data.materials):
                    spots['capstan']=add_capstan(col,q,f,right);break
            spots['net_rack']=seine_rack(scene,graph,col,eye,f,right)
            continue
        hand=-1 if name=='street' else 1
        for dist in (3.79,4.95,6.13,6.52,7.04,8.3,9.2):
            start=eye+f*dist+UP*.78
            hit,wall,n,_,obj,_=scene.ray_cast(graph,start,right*hand,distance=6.3)
            if not hit or 'Masonry' not in obj.name or abs(n.z)>.16 or n.dot(-right*hand)<.72:continue
            n.z=0;n.normalize()
            # Verify that the selected fixture seats on masonry across the whole mounting plate.
            tangent=n.cross(UP);samples=[scene.ray_cast(graph,wall+n*.12+tangent*w+UP*h,-n,distance=.17) for w,h in ((.1,0),(-.1,0),(0,-.18))]
            if any(not r[0] or (r[1]-wall).dot(n)>.035 for r in samples):continue
            spots[name+'_lamp']=add_sconce(col,wall,n)
            ok,q,_,_,_,_=scene.ray_cast(graph,wall+n*.25+UP*.10,-UP,distance=4.5)
            if ok and .9<wall.z-q.z<3.35:
                spots[name+'_valve']=add_stopcock(col,wall,n,q.z)
            break
    return spots
