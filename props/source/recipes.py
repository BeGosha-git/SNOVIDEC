"""Construction patterns use centimetre-like ratios; export fits the recorded dimensions."""
from math import sin, cos, pi
from mesh import Model

WOOD='MAT_WOOD_DARK'; PAINT='MAT_WOOD_PAINTED'; IRON='MAT_IRON'; BRASS='MAT_BRASS'
GLASS='MAT_GLASS'; PAPER='MAT_PAPER'; LINEN='MAT_LINEN'; ROPE='MAT_ROPE'; COPPER='MAT_COPPER'
STONE='MAT_STONE_LIMESTONE'; CERAMIC='MAT_CERAMIC'; LEATHER='MAT_LEATHER'
def construct(key,lod=False):
    m=Model();m.coarse=lod
    box=m.box; rod=m.rod; lathe=m.profile; ring=m.ring; path=m.path;sphere=m.sphere
    def slab(z,x=1,y=.8,h=.07,mat=WOOD):box((0,0,z),(x,y,h),mat)
    def legs(top=.8,x=.42,y=.32,r=.07,mat=WOOD):
        for a in (-x,x):
            for b in (-y,y):box((a,b,top/2),(r,r,top),mat)
    def frame(top=1,x=.45,y=.35,mat=WOOD):
        legs(top,x,y,.075,mat)
        for z in (.075,top):
            for b in (-y,y):box((0,b,z),(2*x,.065,.065),mat)
            for a in (-x,x):box((a,0,z),(.065,2*y,.065),mat)
    def wheel(p=(0,0,.5),r=.4,plane='xz',mat=IRON):
        ring(p,r,r,.045,mat,plane)
        for j in range(8):
            a=r*cos(j*pi/4);b=r*sin(j*pi/4);v={'xz':(a,0,b),'yz':(0,a,b),'xy':(a,b,0)}[plane]
            rod(p,tuple(p[i]+v[i] for i in range(3)),.018,mat)
    def panel(x,z,w,h,mat=WOOD,y=-.4):
        box((x,y,z),(w,.05,h),mat)
        for side in (-1,1):
            box((x+side*w*.44,y-.04,z),(.04,.04,h),mat)
            box((x,y-.04,z+side*h*.43),(w,.04,.04),mat)
    def rim_tray(z=.16,mat=WOOD):
        slab(.025,1,.70,.05,mat)
        for s in (-1,1):
            box((s*.475,0,z/2),(.05,.70,z),mat);box((0,s*.325,z/2),(1,.05,z),mat)
    def dish(r=.48,z=.43,mat=CERAMIC,p=(0,0,0)):
        lathe([(0,.04),(.18,.04),(r*.62,z*.25),(r,z*.92),(r,z),(r-.03,z),(r*.55,z*.26),(0,z*.24)],mat,p)
        ring((p[0],p[1],p[2]+.04),r*.39,r*.39,.018,mat)
    def vertical_tank(mat=IRON):
        lathe([(0,.12),(.34,.12),(.44,.22),(.44,.82),(.35,.95),(0,.96)],mat)
        for z in (.25,.77):ring((0,0,z),.44,.44,.022,IRON)
    def cloth(axis='horizontal',mat=LINEN,waves=4):
        nx=10 if lod else 22;ny=5 if lod else 10
        rows=[]
        for j in range(ny+1):
            v=j/ny;row=[]
            for i in range(nx+1):
                u=i/nx
                ripple=.035*sin(2*pi*waves*u+.7*v)
                pt=(u-.5,(v-.5)*.8,.12+ripple+.13*u**5*v**5) if axis=='horizontal' else (u-.5,ripple*(.4+v)+.04*sin(pi*u),1-v+.035*v*sin(2*pi*waves*u))
                row.append(pt)
            rows.append(row)
        for j in range(ny):
            for i in range(nx):m.face([rows[j][i],rows[j][i+1],rows[j+1][i+1],rows[j+1][i]],mat)
        path(rows[-1],.009,mat)
    def shell(radius=.43,height=.75,mat=WOOD):
        lathe([(0,0),(radius*.85,0),(radius,height*.48),(radius*.91,height),(radius*.84,height),(radius*.8,.05),(0,.05)],mat)
    if key in ('BED_DOUBLE','BED_SINGLE','MEDICAL_BED'):
        metal=key=='MEDICAL_BED';material=IRON if metal else WOOD
        frame(.35,.43,.44,material);slab(.42,.97,.95,.13,LINEN)
        for y,h in ((-.44,.62),(.44,.93)):
            for x in (-.44,.44):rod((x,y,.04),(x,y,h),.035,material)
            if metal:path([(-.44,y,h-.16),(-.37,y,h),(.37,y,h),(.44,y,h-.16)],.03,material)
            else:
                for k in range(5 if key=='BED_DOUBLE' else 3):
                    x=(k/(4 if key=='BED_DOUBLE' else 2)-.5)*.83
                    box((x,y,(h+.35)/2),(.095,.035,h-.35),material)
                box((0,y,h),(.94,.075,.08),material)
        for x in ((-.23,.23) if key=='BED_DOUBLE' else (0,)):sphere((x,.27,.54),(.40,.24,.13),LINEN)
    elif key in ('BENCH','CHAIR','SCHOOL_BENCH','TABLE_DINING','TABLE_KITCHEN','DESK','WORKBENCH'):
        top=.44 if key in ('CHAIR','BENCH') else .81
        legs(top,r=.105 if key=='WORKBENCH' else .062)
        n={'TABLE_DINING':5,'TABLE_KITCHEN':4,'WORKBENCH':3,'BENCH':4}.get(key,2)
        for i in range(n):box((0,(i+.5)/n*.8-.4,top),(1,.8/n-.009,.095 if key=='WORKBENCH' else .059),WOOD)
        for y in (-.32,.32):box((0,y,top-.085),(.9,.05,.13),WOOD)
        if key in ('BENCH','CHAIR'):
            for x in (-.42,.42):box((x,.33,.65),(.06,.065,.55),WOOD)
            for z in (.71,.85):box((0,.34,z),(.88,.06,.10),WOOD)
        if key=='TABLE_KITCHEN':slab(.25,.9,.7,.04);box((0,.37,.9),(1,.05,.14),WOOD)
        if key=='DESK':
            box((.28,0,.57),(.36,.70,.37),WOOD)
            for z in (.49,.67):panel(.27,z,.33,.14);sphere((.28,-.46,z),(.055,.05,.05),BRASS)
        if key=='WORKBENCH':
            for x in (-.34,-.14,.06,.26):ring((x,-.28,.86),.018,.018,.006,IRON)
            for x in (-.4,.4):rod((x,-.33,.20),(x,.33,.65),.04,WOOD)
        if key=='SCHOOL_BENCH':
            box((0,-.56,.40),(.96,.26,.07),WOOD)
            for x in (-.39,.39):box((x,-.27,.09),(.07,.85,.09),IRON);rod((x,-.58,.09),(x,-.58,.40),.035,IRON)
            rod((-.36,-.28,.85),(.36,-.28,.85),.012,IRON)
    elif key=='STOOL':
        lathe([(0,.68),(.43,.68),(.48,.74),(.44,.8),(0,.8)],WOOD)
        for j in range(3):
            t=2*pi*j/3;rod((.43*cos(t),.43*sin(t),.01),(.30*cos(t),.30*sin(t),.71),.045,WOOD)
        ring((0,0,.27),.36,.36,.025,WOOD)
    elif key in ('CUPBOARD','WARDROBE','BOOKCASE','MEDICINE_CABINET'):
        frame(1);box((0,.35,.51),(.92,.045,.96),PAINT)
        for z in ((.10,.52,.95) if key=='WARDROBE' else (.1,.36,.63,.91)):slab(z,.94,.7,.04,WOOD)
        if key!='BOOKCASE':
            for s in (-1,1):
                m.hinge('Door_L' if s==-1 else 'Door_R',(s*.46,-.39,.49))
                h=.56 if key=='CUPBOARD' else .88
                panel(s*.23,h/2+.09,.44,h,GLASS if key=='MEDICINE_CABINET' else PAINT)
                sphere((s*.066,-.48,.46),(.05,.05,.05),BRASS)
            m.group='Body'
        if key=='CUPBOARD':slab(.69,1,.87,.065)
        if key=='WARDROBE':rod((-.4,.03,.85),(.4,.03,.85),.025,IRON)
        if key=='MEDICINE_CABINET':
            for z in (.37,.64):box((0,-.31,z),(.87,.035,.04),BRASS)
    elif key in ('BLACKBOARD','NOTICEBOARD','PICTURE','WALL_MIRROR','SHUTTER','WINDOW_FRAME'):
        for x in (-.47,.47):box((x,0,.5),(.065,.10,1),WOOD)
        for z in (.035,.965):box((0,0,z),(.94,.10,.07),WOOD)
        if key=='SHUTTER':
            for i in range(10):box((0,-.025,.11+i*.086),(.89,.105,.047),PAINT)
            for z in (.17,.81):box((-.36,-.09,z),(.24,.05,.04),IRON)
        else:
            mat={'BLACKBOARD':'MAT_SLATE','NOTICEBOARD':WOOD,'PICTURE':LINEN,'WALL_MIRROR':GLASS,'WINDOW_FRAME':GLASS}[key]
            box((0,.02,.50),(.91,.03,.91),mat)
        if key=='WINDOW_FRAME':
            for x in (-.156,.156):box((x,-.04,.5),(.035,.04,.92),PAINT)
            box((0,-.04,.52),(.95,.05,.045),PAINT);box((0,-.055,.018),(1.08,.25,.045),STONE)
        if key=='NOTICEBOARD':
            box((0,0,1.02),(1.16,.30,.065),PAINT)
            for x,z in ((-.19,.65),(.19,.47),(-.18,.26)):box((x,-.035,z),(.29,.013,.24),PAPER)
        if key=='BLACKBOARD':box((0,-.07,.045),(.89,.16,.045),WOOD);rod((-.22,-.09,.085),(.03,-.09,.085),.014,CERAMIC)
        if key in ('PICTURE','WALL_MIRROR'):
            for x in (-.415,.415):box((x,-.049,.5),(.022,.016,.86),BRASS)
            for z in (.088,.912):box((0,-.049,z),(.85,.016,.022),BRASS)
            path([(-.32,.08,.72),(0,.09,.93),(.32,.08,.72)],.009,ROPE)
    elif key in ('CASHBOX','CHEST','CRATE','BREAD_TRAY','FISH_TRAY'):
        h={'CASHBOX':.4,'CHEST':.61,'CRATE':.71,'BREAD_TRAY':.17,'FISH_TRAY':.22}[key]
        rim_tray(h if key!='CRATE' else .08,IRON if key=='CASHBOX' else WOOD)
        if key=='CRATE':
            legs(h,.47,.32,.055)
            for z in (.16,.36,.56):
                for s in (-1,1):box((0,s*.33,z),(1,.045,.14),WOOD);box((s*.48,0,z),(.04,.65,.14),WOOD)
        if key in ('CASHBOX','CHEST'):
            m.hinge('Lid',(0,.31,h));slab(h,1,.72,.06,IRON if key=='CASHBOX' else WOOD)
            for x in (-.3,.3):box((x,0,h+.035),(.05,.73,.03),IRON)
            m.group='Body';box((0,-.36,h-.12),(.12,.045,.18),BRASS);ring((0,-.398,h-.095),.025,.025,.009,IRON,'xz')
            if key=='CASHBOX':
                for x in (-.25,0,.25):box((x,0,h*.44),(.015,.62,h*.7),IRON)
        if key in ('BREAD_TRAY','FISH_TRAY'):
            for x in (-.26,0,.26):box((x,0,.062),(.09,.61,.028),WOOD)
            for x in (-.49,.49):ring((x,0,h),.11,.045,.018,ROPE,'yz')
    elif key in ('BARREL','BASKET','JAR','BOTTLE','INKPOT'):
        if key=='BARREL':
            shell();lathe([(0,.735),(.385,.735),(.385,.75),(0,.75)],WOOD)
            for z,r in ((.1,.389),(.28,.421),(.54,.419),(.69,.396)):ring((0,0,z),r,r,.023,IRON)
            for i in range(14):
                a=2*pi*i/14;path([(r*cos(a),r*sin(a),z) for r,z in ((.365,.03),(.432,.36),(.39,.73))],.005,WOOD)
            rod((.13,0,.74),(.13,0,.79),.043,WOOD)
        elif key=='BASKET':
            n=14 if lod else 26
            for j in range(n):
                t=j*2*pi/n;rod((.27*cos(t),.21*sin(t),.02),(.44*cos(t),.32*sin(t),.57),.013,WOOD)
            for j in range(11):ring((0,0,.02+j*.053),.27+j*.017,.21+j*.011,.014,ROPE)
            for s in (-1,1):path([(s*.40,.13*cos(i*pi/12),.56+.16*sin(i*pi/12)) for i in range(13)],.022,ROPE)
            slab(.022,.49,.36,.035,WOOD)
        else:
            prof={'JAR':[(.34,.02),(.39,.1),(.39,.70),(.28,.79),(.27,.9),(.30,.91)],'BOTTLE':[(.26,.02),(.32,.12),(.32,.58),(.15,.73),(.12,.77),(.12,.94),(.16,.96)],'INKPOT':[(.4,.02),(.43,.14),(.37,.39),(.22,.48),(.21,.59),(.26,.60)]}[key]
            r,z=prof[-1];lathe([(0,.02)]+prof+[(r,z+.035),(r-.038,z+.035),(r-.038,z-.08)],GLASS)
            if key=='JAR':ring((0,0,.85),.29,.29,.013,IRON)
    elif key in ('BOWL','PLATE','CUP','SINK','WASHBASIN','LATRINE'):
        if key=='CUP':
            lathe([(0,0),(.29,0),(.39,.06),(.40,.66),(.39,.70),(.35,.69),(.34,.09),(0,.08)],CERAMIC)
            path([(.36,0,.57),(.54,0,.60),(.64,0,.51),(.64,0,.29),(.52,0,.19),(.35,0,.22)],.055,CERAMIC)
        elif key=='PLATE':dish(.49,.105)
        elif key=='BOWL':dish()
        elif key=='WASHBASIN':dish(.47,.30,PAINT);ring((0,0,.285),.46,.46,.025,IRON)
        elif key=='SINK':
            dish(.46,.30,STONE,(0,0,.60));rod((0,0,.07),(0,0,.68),.12,CERAMIC);ring((0,0,.68),.06,.06,.013,IRON)
            path([(.30,.22,.58),(.30,.22,.98),(.16,.18,1.0),(.16,.18,.93)],.025,BRASS)
        else:
            lathe([(0,0),(.29,0),(.25,.13),(.16,.26),(.36,.45),(.43,.57),(.38,.59),(.19,.37),(0,.31)],CERAMIC,scale=(1,1.16))
            ring((0,0,.60),.42,.49,.048,WOOD);rod((0,.34,.1),(0,.34,.53),.06,COPPER)
    elif key in ('BOOK','LEDGER','PAPER_STACK','MATCHBOX','PARCEL','LINEN_BUNDLE','PLANK_STACK'):
        if key in ('BOOK','LEDGER','PAPER_STACK','LINEN_BUNDLE','PLANK_STACK'):
            n={'BOOK':7,'LEDGER':10,'PAPER_STACK':14,'LINEN_BUNDLE':6,'PLANK_STACK':8}[key];mat={'PLANK_STACK':WOOD,'LINEN_BUNDLE':LINEN}.get(key,PAPER)
            for i in range(n):
                dx=.024*sin(i*3.4) if key not in ('BOOK','LEDGER') else 0
                box((dx,0,.025+i*.043),(.84+dx,.58+.018*cos(i),.034),mat)
            if key in ('BOOK','LEDGER'):
                for z in (.003,.046+(n-1)*.043):box((0,0,z),(.90,.65,.025),LEATHER)
                box((-.425,0,n*.021),(.045,.64,n*.043),LEATHER)
                if key=='LEDGER':box((.2,-.32,.13),(.055,.19,.012),LINEN)
            if key in ('LINEN_BUNDLE','PLANK_STACK'):
                for x in (-.25,.25):box((x,0,n*.043),(.045,.67,.025),ROPE if key=='LINEN_BUNDLE' else WOOD)
        elif key=='MATCHBOX':
            box((0,0,.08),(.77,.48,.15),PAPER);box((-.17,0,.09),(.7,.51,.18),PAPER)
            for i in range(9):rod((-.49+i*.07,-.263,.035),(-.46+i*.07,-.263,.14),.008,'MAT_SOOT')
        else:
            box((0,0,.23),(.86,.64,.46),PAPER)
            for s in (-1,1):
                path([(s*.43,-.32,0),(s*.43,0,.21),(s*.43,.32,0)],.013,PAPER)
            for x in (-.22,.22):path([(x,-.325,.01),(x,-.325,.47),(x,.32,.47),(x,.32,.01)],.015,ROPE)
            box((.20,-.12,.48),(.20,.12,.015),PAPER)
    elif key in ('BLANKET','CURTAIN','TOWEL','RUG','AWNING','SIGNAL_FLAG'):
        vertical=key in ('CURTAIN','TOWEL','SIGNAL_FLAG');cloth('vertical' if vertical else 'horizontal',waves={'CURTAIN':6,'TOWEL':3,'RUG':1,'AWNING':2,'BLANKET':4,'SIGNAL_FLAG':2}[key])
        if key=='CURTAIN':
            for x in (-.45,-.22,0,.22,.45):ring((x,0,1.05),.03,.055,.008,BRASS,'xz')
        if key=='TOWEL':ring((0,0,1.05),.055,.08,.012,LINEN,'xz')
        if key=='RUG':
            for s in (-1,1):
                for i in range(16):rod((-.48+i*.063,s*.4,.10),(-.47+i*.063,s*.48,.08),.009,LINEN)
        if key=='AWNING':
            for x in (-.49,.49):rod((x,.4,-.12),(x,-.40,.12),.025,IRON)
        if key=='SIGNAL_FLAG':rod((-.51,0,-.43),(-.51,0,1.07),.025,WOOD);ring((-.50,0,.99),.035,.035,.008,BRASS,'xz')
    elif key in ('PILLOW','MATTRESS','FLOUR_SACK','SOAP'):
        if key in ('MATTRESS','PILLOW'):
            if key=='MATTRESS':box((0,0,.105),(.9,.75,.18),LINEN)
            sphere((0,0,.14),(1,.82,.23),LINEN)
            ring((0,0,.15),.49,.40,.011,LINEN)
            if key=='MATTRESS':
                for x in (-.2,0,.2):
                    for y in (-.15,.15):sphere((x,y,.245),(.025,.025,.012),LEATHER)
        elif key=='FLOUR_SACK':
            lathe([(0,0),(.35,0),(.46,.17),(.43,.53),(.29,.70),(.12,.76),(.17,.83),(.10,.85)],LINEN,scale=(1,.77))
            ring((0,0,.76),.13,.1,.012,ROPE)
        else:
            lathe([(0,.01),(.34,.01),(.47,.05),(.49,.17),(.40,.23),(0,.235)],'MAT_TERRACOTTA',scale=(1,.69))
    elif key in ('DOOR_MAIN','DOOR_IRON','DOOR_INTERIOR','ROOF_HATCH','LOCK_GATE'):
        metal=key in ('DOOR_IRON','LOCK_GATE','ROOF_HATCH');mat=IRON if metal else PAINT
        m.hinge('Leaf',(-.48,0,0) if key!='ROOF_HATCH' else (0,.43,.5))
        if key=='ROOF_HATCH':
            slab(.1,1,.87,.15,IRON);path([(-.13,-.2,.17),(-.13,-.2,.26),(.13,-.2,.26),(.13,-.2,.17)],.023,BRASS)
        else:
            box((0,0,.5),(.94,.09,1),mat)
            for z in (.26,.72):panel(0,z,.75,.37,mat,-.045)
            for z in (.16,.82):box((-.34,-.10,z),(.24,.03,.034),IRON)
            rod((.31,-.08,.49),(.31,-.16,.49),.028,BRASS);rod((.31,-.16,.49),(.20,-.16,.49),.021,BRASS)
            if key=='DOOR_MAIN':box((0,-.07,.067),(.94,.08,.07),COPPER)
            if key=='LOCK_GATE':
                rod((-.43,.075,.13),(.43,.075,.89),.043,IRON);rod((0,0,.95),(0,0,1.23),.032,BRASS)
            if key=='DOOR_IRON':
                for x in (-.38,.38):
                    for j in range(5):sphere((x,-.105,.1+j*.19),(.038,.025,.038),IRON)
    else:return mechanical(key,m)
    return m

from machines import mechanical
