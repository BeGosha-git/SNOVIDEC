"""Fittings, machines and street furniture. Moving parts remain separate Blender objects."""
from math import sin,cos,pi
from mesh import add

def mechanical(key,m):
    W='MAT_WOOD_DARK';I='MAT_IRON';B='MAT_BRASS';S='MAT_STONE_LIMESTONE';R='MAT_ROPE';C='MAT_COPPER';F='MAT_LINEN';G='MAT_GLASS'
    box,rod,lathe,ring,path,sp=m.box,m.rod,m.profile,m.ring,m.path,m.sphere
    def block(z,w,d,h,mat):box((0,0,z),(w,d,h),mat)
    def foot():block(.07,.85,.63,.14,I)
    def ax(a,b,r,mat=I):rod(a,b,r,mat)
    def hoop(p,r,plane='xz',mat=B):
        ring(p,r,r,.026,mat,plane)
        for n in range(6):
            s=r*sin(n*pi/3);c=r*cos(n*pi/3);dx,dy,dz={'xz':(c,0,s),'yz':(0,c,s),'xy':(c,s,0)}[plane]
            rod(p,add(p,(dx,dy,dz)),.013,mat)
    def frame(z=1,w=.42,d=.30):
        for x in (-w,w):
            for y in (-d,d):box((x,y,z/2),(.065,.065,z),W)
            box((x,0,z),(.08,2*d+.08,.08),W)
        for y in (-d,d):box((0,y,z),(2*w+.08,.08,.08),W)
    def taper(zs,mat,origin=(0,0,0),scale=(1,1)):
        lathe([(r,z) for z,r in zs],mat,origin,scale)
    def bolts(p,r,plane='xy',count=6):
        for j in range(count):
            a=r*cos(j*2*pi/count);b=r*sin(j*2*pi/count)
            off={'xy':(a,b,0),'xz':(a,0,b),'yz':(0,a,b)}[plane];v=add(p,off)
            axis={'xy':(0,0,.022),'xz':(0,.022,0),'yz':(.022,0,0)}[plane];rod(v,add(v,axis),.022,B,n=6)
    def cloth_sag(from_x,to_x,y,z):
        pts=[(from_x+(to_x-from_x)*j/19,y,z-.13*sin(pi*j/19)) for j in range(20)];path(pts,.012,R);return pts
    if key=='ANVIL':
        taper([(0,.35),(.06,.38),(.11,.28),(.47,.22),(.53,.27)],W,scale=(1,.82))
        block(.56,.66,.48,.09,I);block(.66,.32,.28,.18,I);block(.80,.57,.37,.14,I)
        rod((-.23,0,.8),(-.61,0,.82),.145,I,.012)
        for y in (-.128,.128):box((.34,y,.82),(.24,.11,.13),I)
        box((.44,0,.82),(.055,.23,.13),I)
    elif key in ('BELL','FINIAL','BOLLARD'):
        if key=='BELL':
            taper([(.13,.47),(.17,.48),(.22,.40),(.39,.31),(.70,.24),(.79,.13),(.78,.09),(.68,.19),(.38,.27),(.17,.42),(.13,.47)],B)
            m.hinge('Clapper',(0,0,.70));ax((0,0,.70),(0,0,.09),.026,I);sp((0,0,.1),(.13,.13,.18),I)
            m.group='Body';ring((0,0,.85),.08,.11,.025,B,'xz')
        elif key=='FINIAL':taper([(0,.30),(.1,.31),(.14,.20),(.35,.11),(.53,.22),(.61,.23),(.73,.16),(.95,.014)],C)
        else:
            taper([(0,.37),(.07,.37),(.11,.26),(.18,.19),(.7,.16),(.76,.28),(.84,.28),(.87,.02)],I)
            bolts((0,0,.08),.31)
    elif key in ('BELL_FRAME','QUAY_CRANE'):
        if key=='BELL_FRAME':
            for x in (-.40,.40):box((x,0,.48),(.09,.21,.96),W);ax((x,-.40,.02),(x,0,.69),.045,W);ax((x,.40,.02),(x,0,.69),.045,W)
            block(.96,.95,.20,.12,W);ax((-.41,0,.77),(.41,0,.77),.04,I)
            for x in (-.37,.37):ring((x,0,.77),.055,.055,.012,B,'yz')
        else:
            foot();taper([(.12,.19),(.18,.23),(.23,.15),(.9,.12)],I,(-.23,0,0))
            path([(-.23,0,.82),(.48,0,1.24)],.057,I);path([(-.23,0,1.09),(.48,0,1.24)],.014,R)
            hoop((.48,0,1.24),.08);path([(.53,0,1.23),(.53,0,.57),(.56,0,.50),(.63,0,.52),(.65,0,.59)],.018,I)
    elif key in ('BINDING_PRESS','VISE','SEWING_MACHINE','WAX_RECORDER'):
        foot()
        if key=='BINDING_PRESS':
            for x in (-.33,.33):ax((x,0,.13),(x,0,.91),.046,I)
            block(.91,.78,.18,.10,I);m.hinge('Screw',(0,0,.88))
            ax((0,0,.43),(0,0,1.03),.047,B);ax((-.28,0,1.04),(.28,0,1.04),.034,W);block(.43,.64,.52,.08,W)
        elif key=='VISE':
            block(.27,.7,.28,.18,I);box((-.24,0,.45),(.21,.32,.34),I);box((-.23,0,.64),(.25,.43,.07),I)
            m.hinge('SlidingJaw',(.18,0,.31));box((.20,0,.44),(.16,.30,.36),I);box((.19,0,.64),(.22,.43,.07),I)
            ax((-.18,0,.32),(.49,0,.32),.052,B);ax((.47,-.22,.32),(.47,.22,.32),.02,I)
        elif key=='SEWING_MACHINE':
            taper([(.13,.17),(.24,.20),(.53,.12),(.62,.115)],I,(.20,0,0))
            rod((.20,0,.6),(-.27,0,.6),.093,I,.07);ax((-.27,0,.59),(-.27,0,.20),.019,I)
            box((-.27,-.02,.2),(.12,.09,.022),B);hoop((.33,0,.57),.19,'yz')
        else:
            for x in (-.34,.34):box((x,0,.27),(.06,.32,.36),I)
            m.hinge('WaxCylinder',(0,0,.42));ax((-.4,0,.42),(.44,0,.42),.04,B);ax((-.30,0,.42),(.30,0,.42),.13,W)
            m.group='Body';path([(.12,-.17,.47),(.10,-.24,.67),(.13,-.26,.78)],.038,B)
            rod((.13,-.26,.78),(.14,-.5,1.03),.04,B,.20);path([(.40,0,.42),(.44,0,.26),(.54,0,.26)],.021,I)
    elif key in ('BOILER','TANK','STOVE'):
        if key=='STOVE':
            block(.38,.72,.65,.63,I);block(.72,.80,.73,.08,I)
            box((0,-.345,.44),(.52,.035,.31),I);ax((-.16,-.40,.48),(.14,-.40,.48),.022,B)
            for j in range(5):box((-.20+j*.10,-.35,.17),(.04,.015,.1),'MAT_SOOT')
            ax((.21,.18,.75),(.21,.18,1.08),.1,I)
        else:
            for x in (-.26,.26):box((x,0,.13),(.12,.60,.26),I)
            taper([(.20,0),(.21,.33),(.30,.42),(.84,.42),(.96,.29),(.97,0)],C if key=='BOILER' else I)
            for z in (.31,.79):ring((0,0,z),.425,.425,.016,I)
            ax((0,-.37,.56),(0,-.46,.56),.17,I);bolts((0,-.48,.56),.133,'xz',8)
            path([(.30,0,.31),(.54,0,.31),(.54,0,.17)],.068,C)
            if key=='TANK':ring((0,0,.96),.22,.22,.024,I)
    elif key in ('CEILING_LAMP','STREET_LAMP','WALL_LAMP','OIL_LAMP'):
        if key=='STREET_LAMP':
            taper([(0,.23),(.06,.24),(.09,.14),(.2,.1),(.22,.058),(.81,.045),(.88,.065)],I)
            path([(0,0,.84),(.14,0,.96),(.31,0,.95),(.38,0,.87)],.025,I);p=(.38,0,.60)
        elif key=='CEILING_LAMP':
            taper([(.90,.15),(.98,.17),(1,0)],B);ax((0,0,.60),(0,0,.91),.015,I);p=(0,0,.34)
        elif key=='WALL_LAMP':
            ax((0,.32,.60),(0,.39,.60),.15,I);path([(0,.33,.60),(0,.13,.65),(0,-.09,.62),(0,-.11,.5)],.028,B);p=(0,-.11,.23)
        else:
            taper([(0,.19),(.03,.23),(.09,.24),(.21,.13),(.25,.10)],B);p=(0,0,.25)
            ring((0,.05,.33),.27,.31,.018,I,'xz')
        taper([(0,.08),(.03,.11),(.12,.13),(.23,.07)],G,p);taper([(.21,.16),(.24,.18),(.31,.045),(.31,0)],I,p)
        for s in (-1,1):ax(add(p,(s*.104,0,.02)),add(p,(s*.105,0,.23)),.009,B)
    elif key in ('BOOTS','SHOE_LAST','HAT','COAT'):
        if key=='HAT':
            taper([(0,.47),(.028,.48),(.045,.31),(.26,.28),(.29,.20),(.30,0)],F,scale=(1,.87));ring((0,0,.08),.30,.26,.019,'MAT_LEATHER')
        elif key=='COAT':
            taper([(0,.42),(.28,.38),(.64,.29),(.81,.37),(.92,.17)],F,scale=(1,.4))
            for s in (-1,1):rod((s*.33,0,.78),(s*.45,-.04,.26),.098,F,.055)
            for z in (.33,.45,.57,.69):sp((.02,-.154,z),(.026,.018,.026),B)
            ring((0,0,.95),.063,.08,.015,I,'xz')
        else:
            for s in ((-1,1) if key=='BOOTS' else (0,)):
                x=.22*s;sp((x,-.085,.14),(.35,.68,.21),'MAT_LEATHER' if key=='BOOTS' else W)
                box((x,.11,.06),(.27,.20,.12),W)
                if key=='BOOTS':
                    taper([(.14,.16),(.22,.17),(.32,.13),(.65,.15),(.68,.16),(.68,.135),(.61,.13)],'MAT_LEATHER',(x,.10,0))
                    for z in (.23,.27,.31):ring((x,.09,z),.144,.144,.009,'MAT_LEATHER')
                else:ring((x,.11,.22),.034,.034,.012,I)
    elif key in ('CLOTHESPIN','SHEARS','SAW','QUILL'):
        if key=='CLOTHESPIN':
            for s in (-1,1):rod((s*.11,0,.1),(s*.025,0,.76),.042,W,.027,n=4)
            ring((0,0,.42),.068,.068,.011,I,'xz')
        elif key=='SHEARS':
            for s in (-1,1):
                ring((s*.18,0,.21),.10,.15,.027,I,'xz')
                rod((s*.14,0,.32),(-s*.20,0,.91),.045,I,.003,n=4)
            ax((0,-.045,.53),(0,.045,.53),.035,B)
        elif key=='SAW':
            m.face([(-.40,0,.69),(.47,0,.61),(.40,0,.31),(-.34,0,.46)],I)
            for i in range(17):
                x=-.33+i*.044;z=.46-(x+.33)*.2
                m.face([(x,0,z),(x+.043,0,z-.009),(x+.01,0,z-.058)],I)
            ring((-.43,0,.57),.12,.125,.043,W,'xz')
        else:
            rod((-.35,0,0),(.28,0,.91),.013,'MAT_PAPER',.005)
            for s in (-1,1):
                for i in range(14):
                    u=i/16;x=-.22+.47*u;z=.19+.68*u
                    rod((x,0,z),(x+s*.12*(1-u),0,z+.12),.009,F,.002,n=4)
    elif key in ('GUTTER','PIPE_ELBOW','PIPE_STRAIGHT','DOWNPIPE','WATER_SPOUT','VALVE'):
        if key=='GUTTER':
            for j in range(15):
                a=j*pi/15;b=(j+1)*pi/15
                m.face([(-.5,.23*cos(a),.28-.23*sin(a)),(.5,.23*cos(a),.28-.23*sin(a)),(.5,.23*cos(b),.28-.23*sin(b)),(-.5,.23*cos(b),.28-.23*sin(b))],C)
            for s in (-1,1):ax((-.52,s*.23,.28),(.52,s*.23,.28),.015,C)
        elif key=='PIPE_STRAIGHT':
            taper([(0,.18),(.07,.18),(.07,.13),(.92,.13),(.92,.18),(1,.18),(1,.105),(0,.105),(0,.18)],I)
            bolts((0,0,.93),.151,count=8)
        elif key=='PIPE_ELBOW':
            pts=[(.33*cos(i*pi/32),0,.33*sin(i*pi/32)) for i in range(17)];path(pts,.11,I)
            ax((.33,0,-.045),(.33,0,.025),.16,I);ax((-.03,0,.33),(.02,0,.33),.16,I)
        elif key=='DOWNPIPE':
            path([(0,.16,.98),(0,0,.86),(0,0,.12),(0,-.18,.035)],.055,C)
            for z in (.25,.66):ring((0,0,z),.061,.061,.012,I);box((0,.06,z),(.17,.08,.03),I)
        elif key=='WATER_SPOUT':
            ax((0,.21,.67),(0,-.1,.67),.09,B);path([(0,-.1,.67),(0,-.22,.65),(0,-.24,.54)],.055,C)
            ax((0,-.03,.69),(0,-.03,.82),.026,B);ax((-.12,-.03,.82),(.12,-.03,.82),.02,B)
            for j in range(7):box((-.22+j*.07,-.2,.02),(.03,.39,.04),I)
        else:
            ax((-.41,0,.30),(.41,0,.30),.12,I)
            for x in (-.42,.42):ax((x-.025,0,.30),(x+.025,0,.30),.17,I)
            sp((0,0,.32),(.43,.36,.33),B);ax((0,0,.4),(0,0,.68),.043,B)
            m.hinge('Handwheel',(0,0,.69));hoop((0,0,.69),.25,'xy',I)
    elif key in ('DRAIN_GRATE','ROOF_RIDGE','CHIMNEY','STONE_STEP'):
        if key=='DRAIN_GRATE':
            for s in (-1,1):box((s*.47,0,.05),(.065,.76,.10),I);box((0,s*.35,.05),(.94,.065,.10),I)
            for j in range(8):box((-.37+j*.105,0,.055),(.043,.65,.065),I)
        elif key=='CHIMNEY':
            for j in range(5):
                for s in (-1,1):
                    box((s*.32,0,.105+j*.18),(.14,.68,.17),'MAT_BRICK_RED');box((0,s*.276,.105+j*.18),(.51,.13,.17),'MAT_BRICK_RED')
            for s in (-1,1):box((s*.34,0,.95),(.19,.81,.12),S);box((0,s*.33,.95),(.53,.15,.12),S)
            block(.03,.95,.9,.055,C)
        elif key=='ROOF_RIDGE':
            for j in range(4):
                y=-.48+j*.24
                for s in (-1,1):m.face([(0,y,.35),(s*.29,y,.09),(s*.29,y+.27,.09),(0,y+.27,.35)],C)
                sp((0,y+.04,.35),(.030,.03,.024),B)
        else:
            block(.23,.91,.56,.46,S);block(.46,.98,.63,.06,S)
            box((0,-.315,.447),(.96,.024,.052),'MAT_STONE_WET')
    elif key in ('HOOK_RAIL','RAILING','SHELF','UMBRELLA_STAND','MOORING_RING','SIGNBOARD','LAUNDRY_LINE'):
        if key=='HOOK_RAIL':
            block(.50,.99,.07,.16,W)
            for j in range(4):
                x=-.34+j*.225;path([(x,-.035,.53),(x,-.13,.43),(x,-.21,.44),(x,-.22,.53)],.021,B)
        elif key=='RAILING':
            for x in (-.46,0,.46):ax((x,0,0),(x,0,.93),.029,I);box((x,0,.026),(.12,.13,.052),I)
            for z in (.38,.91):ax((-.50,0,z),(.50,0,z),.036,I)
        elif key=='SHELF':
            block(.69,.98,.43,.06,W)
            for x in (-.33,.33):
                path([(x,.18,.22),(x,.18,.64),(x,-.17,.64),(x,.18,.22)],.022,I)
        elif key=='UMBRELLA_STAND':
            taper([(0,0),(0,.39),(.06,.43),(.09,.43),(.04,.32)],B)
            for j in range(4):
                a=j*pi/2;ax((.35*cos(a),.35*sin(a),.04),(.35*cos(a),.35*sin(a),.77),.019,I)
            ring((0,0,.77),.35,.35,.026,B)
        elif key=='MOORING_RING':
            block(.04,.46,.48,.08,I);ring((0,0,.15),.08,.11,.029,I,'yz');ring((0,0,.39),.25,.27,.045,I,'xz')
        elif key=='SIGNBOARD':
            ax((-.46,0,.94),(.43,0,.94),.025,I);ax((-.43,0,.64),(-.1,0,.94),.02,I)
            for x in (-.25,.25):ring((x,0,.85),.034,.08,.012,I,'xz')
            block(.53,.80,.068,.50,PAINTED)
        else:
            pts=cloth_sag(-.5,.5,0,.73)
            for j in (3,7,10,15):
                x,y,z=pts[j];rod((x-.014,y,z-.10),(x+.014,y,z+.04),.017,W,n=4)
    elif key in ('HANDCART','MARKET_STALL','LOOM','LAUNDRY_MANGLE'):
        if key=='HANDCART':
            block(.46,.72,.73,.07,W)
            for x in (-.34,.34):
                box((x,0,.63),(.055,.75,.32),W);rod((x,.28,.42),(x,-.7,.72),.032,W)
                hoop((x*1.34,.05,.32),.29,'yz',W)
            box((0,.35,.63),(.65,.05,.34),W);ax((-.48,.05,.32),(.48,.05,.32),.035,I)
        elif key=='MARKET_STALL':
            frame(.96);block(.50,.96,.76,.06,W);block(.24,.44,.38,.16,W)
            for i in range(8):
                x=-.49+i*.14
                m.face([(x,-.43,.94),(x+.14,-.43,.94),(x+.14,.40,1.05),(x,.40,1.05)],F if i%2 else PAINTED)
        elif key=='LOOM':
            frame(.87);ax((-.40,-.30,.36),(.40,-.30,.36),.075,W);ax((-.40,.30,.78),(.40,.30,.78),.055,W)
            for i in range(14):
                x=-.36+i*.055;ax((x,-.30,.40),(x,.30,.83),.006,F)
            box((0,0,.65),(.76,.045,.06),W)
        else:
            frame(.66);m.hinge('Rollers',(0,0,.67))
            for z in (.65,.80):ax((-.36,0,z),(.36,0,z),.082,W)
            for x in (-.39,.39):ax((x,0,.61),(x,0,.99),.025,B)
            m.hinge('Crank',(.42,0,.65));hoop((.42,0,.65),.21,'yz',I);ax((.42,.20,.65),(.55,.20,.65),.02,W)
    elif key in ('PUMP','RELAY_PANEL','PRESSURE_GAUGE','WALL_CLOCK'):
        if key=='PUMP':
            foot();ax((0,-.15,.46),(0,.21,.46),.31,I);ax((0,-.37,.46),(0,-.15,.46),.13,I)
            ax((.23,0,.5),(.23,0,.92),.095,C);ax((.23,0,.90),(.23,0,.96),.15,B)
            m.hinge('DriveShaft',(0,.22,.46));ax((0,.18,.46),(0,.44,.46),.065,B);hoop((0,.37,.46),.24)
        elif key=='RELAY_PANEL':
            block(.5,.76,.20,1,I)
            for x in (-.19,.19):
                box((x,-.116,.71),(.23,.035,.18),G);ax((x,-.14,.25),(x,-.19,.25),.045,B)
            m.hinge('Lever',(0,-.12,.4));rod((0,-.12,.4),(.11,-.22,.54),.025,B)
        else:
            ax((0,.10,.52),(0,-.04,.52),.38,I if key=='PRESSURE_GAUGE' else W)
            ax((0,-.04,.52),(0,-.054,.52),.34,'MAT_PAPER');ring((0,-.06,.52),.36,.36,.025,B,'xz')
            for i in range(12):
                a=2*pi*i/12;rod((.27*cos(a),-.061,.52+.27*sin(a)),(.31*cos(a),-.061,.52+.31*sin(a)),.009,I)
            m.hinge('Needle',(0,-.074,.52));ax((0,-.074,.52),(.16,-.074,.72),.012,I)
            if key=='WALL_CLOCK':ax((0,-.08,.52),(-.16,-.08,.57),.019,I)
            else:m.group='Body';ax((0,0,.02),(0,0,.18),.065,B)
    elif key=='ROPE_COIL':
        turns=4;pts=[((.18+.20*i/90)*cos(i*turns*2*pi/90),(.18+.20*i/90)*sin(i*turns*2*pi/90),.059+.015*sin(i*.3)) for i in range(91)]
        pts.extend([(.44,.1,.084),(.49,.24,.053),(.39,.33,.039)]);path(pts,.025,R)
    elif key=='KETTLE':
        taper([(0,.28),(.06,.36),(.37,.39),(.52,.30),(.55,.23)],C)
        taper([(.54,0),(.54,.26),(.57,.28),(.62,.10),(.63,0)],B);sp((0,0,.65),(.08,.08,.07),W)
        m.outlet((.27,0,.20),(.56,0,.53),.10,.047,C)
        path([(.28*cos(i*pi/20),0,.42+.44*sin(i*pi/20)) for i in range(21)],.027,I)
    elif key=='HAT':raise AssertionError(key)
    elif key=='DRAWING_ROLL':
        for j in range(3):
            y=(j-1)*.15;ax((-.43,y,.12),(.43,y,.12),.072,'MAT_PAPER')
            pts=[(.435,y+.069*i/30*cos(i*.55),.12+.069*i/30*sin(i*.55)) for i in range(31)];path(pts,.003,W)
        ring((0,0,.12),.23,.12,.013,R,'yz')
    elif key=='SCALES':
        foot();ax((0,0,.12),(0,0,.77),.035,B);m.hinge('BalanceArm',(0,0,.75));ax((-.37,0,.76),(.37,0,.76),.022,B)
        for x in (-.37,.37):
            for j in range(3):
                a=j*pi*2/3;ax((x,0,.76),(x+.14*cos(a),.14*sin(a),.41),.007,R)
            taper([(.36,0),(.41,.16),(.43,.16),(.38,0)],B,(x,0,0))
    elif key=='TREE':
        rod((0,0,0),(.01,.015,.71),.13,W,.053)
        for j in range(8):
            a=2*pi*j/8;z=.31+.048*j;p=(.25*cos(a),.25*sin(a),z+.22)
            rod((0,.01,z),p,.042,W,.015);sp(p,(.39,.36,.34), 'MAT_WOOD_PAINTED')
        for j in range(5):
            a=j*2*pi/5;rod((0,0,.10),(.26*cos(a),.26*sin(a),.025),.052,W,.011)
    else:raise KeyError(key)
    return m

PAINTED='MAT_WOOD_PAINTED'

