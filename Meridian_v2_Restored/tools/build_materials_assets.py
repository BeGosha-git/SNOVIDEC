"""Rebuild seamless OpenGL PBR maps and the 114-entry prop catalogue from the handoff."""
from pathlib import Path
from collections import defaultdict, Counter
import hashlib, json, re
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
N=512
def read(path): return json.loads(path.read_bytes())
def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n','utf8')
# Name, family, dry RGB, roughness and metalness. Newly authored response values.
MATERIALS = """
STONE_LIMESTONE masonry 131 123 102 .82 0
STONE_WET masonry 75 83 76 .44 0
BRICK_RED brick 122 66 51 .79 0
COBBLE cobble 89 92 85 .71 0
PLASTER_DAMP render 90 100 82 .69 0
PLASTER_WARM render 171 150 116 .85 0
WOOD_DARK wood 80 57 41 .7 0
WOOD_PAINTED wood 77 98 81 .58 0
WOOD_FLOOR wood 123 86 52 .67 0
SLATE slate 73 82 86 .72 0
TERRACOTTA tile 153 87 60 .8 0
COPPER copper 131 85 57 .48 1
BRASS brass 166 133 71 .44 1
IRON iron 75 76 72 .64 1
GLASS glass 105 146 138 .19 0
LINEN fabric 168 151 121 .95 0
PAPER paper 189 170 128 .91 0
RUBBER rubber 50 48 43 .80 0
LEATHER leather 109 68 44 .62 0
ROPE rope 142 124 83 .93 0
CERAMIC ceramic 163 165 149 .29 0
SOOT deposits 55 54 48 .96 0
""".strip()
def periodic(rng,size):
    cells=rng.normal(size=(size,size))
    ix=np.arange(N)*size/N
    f=ix%1
    f=f*f*(3-2*f)
    q=ix.astype(int)%size
    a=cells[np.ix_(q,q)]*(1-f)+cells[np.ix_(q,(q+1)%size)]*f
    b=cells[np.ix_((q+1)%size,q)]*(1-f)+cells[np.ix_((q+1)%size,(q+1)%size)]*f
    return a*(1-f[:,None])+b*f[:,None]
def build_materials():
    y,x=np.mgrid[0:N,0:N]/N
    result=[]
    for idx,line in enumerate(MATERIALS.splitlines()):
        name,family,r,g,b,rough,metal=line.split()
        mid='MAT_'+name;folder=ROOT/'05_MATERIALS'/mid;folder.mkdir(parents=True,exist_ok=True)
        rng=np.random.default_rng(12012026+idx)
        broad=periodic(rng,4);grain=periodic(rng,56);pits=periodic(rng,128)
        height=.27*grain+.33*broad+.12*pits
        if family in ('brick','cobble','slate','tile','masonry'):
            rows,cols={'brick':(14,7),'cobble':(15,12),'slate':(11,9),'tile':(8,9),'masonry':(5,4)}[family]
            yy=y*rows+.035*grain;xx=x*cols+(np.floor(yy)%2)*.5+.05*grain
            edge=np.minimum(np.minimum(xx%1,1-xx%1),np.minimum(yy%1,1-yy%1))
            height+=np.clip(edge/.06,0,1)*1.2-.65
        elif family=='wood':
            wave=x*9+broad*.08
            height+=.2*np.sin(2*np.pi*(wave*6+grain*.1))-.75*(np.minimum(wave%1,1-wave%1)<.025)
        elif family in ('fabric','rope'):
            height+=.35*np.cos(2*np.pi*(x*64+y*(24 if family=='rope' else 0)))+.22*np.cos(2*np.pi*y*64)
        else:height+=.06*pits
        if family=='glass':height*=.15
        color=np.array([int(r),int(g),int(b)])[None,None,:]+height[:,:,None]*12+broad[:,:,None]*4
        tarnish=np.clip((broad+.4*grain-.22)*.8,0,1)
        if family in ('copper','iron','brass'):
            tarnish_color={'copper':[62,109,90],'iron':[108,69,48],'brass':[88,93,69]}[family]
            color=color*(1-.70*tarnish[:,:,None])+np.array(tarnish_color)*.70*tarnish[:,:,None]
        gx=(np.roll(height,-1,1)-np.roll(height,1,1))*.72
        gy=(np.roll(height,-1,0)-np.roll(height,1,0))*.72
        normal=np.stack((-gx,gy,np.ones_like(gx)),axis=-1)
        normal=normal/np.linalg.norm(normal,axis=-1,keepdims=True)
        ao=np.clip(.94+.08*height,.55,1)
        roughness=np.clip(float(rough)+.055*grain+.04*broad,.08,1)
        metallic=np.ones_like(gx)*float(metal)*(1-tarnish*.78)
        maps={'basecolor':color,'normal':(normal+1)*127.5,'orm':np.stack((ao,roughness,metallic),axis=-1)*255}
        for key,array in maps.items():Image.fromarray(np.uint8(np.clip(array,0,255))).save(folder/(key+'.png'),optimize=True)
        result.append({'id':mid,'family':family,'id_source':'passport' if idx<17 else 'reconstruction','repeat_m':2,'pixels':N,
            'maps':{key:f'05_MATERIALS/{mid}/{key}.png' for key in maps},'basecolor_srgb':True,'normal_convention':'OpenGL','orm_channels':['ambient_occlusion','roughness','metallic']})
    save(ROOT/'05_MATERIALS/material_catalog.json',{'materials':result,'origin':'reconstructed procedural maps; 17 IDs attested, 5 authored replacements'})
# Each instruction identifies distinct geometry visible on the object at a street or room inspection distance.
DETAILS="""
ANVIL|наковальня|Вытянутый конический рог, плоская закалённая площадка и отверстие в пятке.
AWNING|навес|Натянутое полотно провисает между кронштейнами, кромка перехвачена шнуром.
BARREL|бочка|Выпуклые клёпки скреплены обручами, втопленная крышка с пробкой.
BASKET|корзина|Плетёный рант, две петельные ручки, плотное плетение у основания.
BED_DOUBLE|двуспальная кровать|Две продольные рамы под матрас, изголовье с опорами по углам.
BED_SINGLE|односпальная кровать|Узкая рама, поперечные планки под один матрас, невысокое изножье.
BELL_FRAME|рама колокола|Две стойки соединены верхним ригелем с проушинами оси и раскосами.
BELL|колокол|Расширяющийся полый раструб, утолщённый край, подвес и отдельный язык.
BENCH|скамья|Две боковины с раскосами, доски сиденья сглажены у переднего края.
BINDING_PRESS|переплётный пресс|Нажимная доска, винт с воротком и неподвижная П-образная рама.
BLACKBOARD|классная доска|Матовая плита в раме, в нижнем жёлобе меловая пыль.
BLANKET|одеяло|Одна мягкая поверхность с прострочкой, завернувшимся углом и кромкой.
BOILER|котёл|Цилиндрическая обечайка с днищем, люк на фланце и отвод у основания.
BOLLARD|тумба причала|Литая оголовка с утолщённой шейкой и анкерными болтами.
BOOKCASE|книжный шкаф|Стойки, полки на шипах, утопленная спинка, ножки выше мокрого пола.
BOOK|книга|Блок листов, закруглённый корешок и выступающие углы переплёта.
BOOTS|сапоги|Раздельные левый и правый, загнутый нос, наборный каблук, заломы голенища.
BOTTLE|бутылка|Полое стеклянное тело, плечики, горло меньшего диаметра и венчик.
BOWL|миска|Глубокая чаша на кольцевой опоре с округлым венчиком.
BREAD_TRAY|лоток для хлеба|Мелкий лоток с выемками для рук и потемневшим мучным дном.
CASHBOX|денежная касса|Откидная крышка на петле, врезная скважина, ячейки под монеты.
CEILING_LAMP|потолочная лампа|Потолочная розетка, подвес и раструб плафона вокруг светящегося ядра.
CHAIR|стул|Четыре ножки с проножками, спинка на шипах, покатый передок сиденья.
CHEST|сундук|Крышка на петлях, металлические полосы и петля под замок.
CHIMNEY|дымовая труба|Кладка с уступом, открытое устье и лист примыкания к крыше.
CLOTHESPIN|прищепка|Два скошенных рычага со встречным пазом и пружинным кольцом.
COAT|пальто|Полы, воротник и рукава свисают от отдельной точки подвеса.
CRATE|ящик|Стенки из досок, угловые стойки и открытые зазоры между планками.
CUPBOARD|буфет|Столешница, полки над ней, две створки и латунные ручки.
CUP|кружка|Полый цилиндр с ручкой, выщербленный ободок и маленькое донце.
CURTAIN|занавеска|Вертикальные складки тянутся от отдельных петель к нижнему подгибу.
DESK|письменный стол|Столешница с притуплённым кантом, ниша ног и выдвижной ящик.
DOOR_INTERIOR|межкомнатная дверь|Филёнки, накладные петли, нажимная ручка и зазор у пола.
DOOR_IRON|железная дверь|Сварная коробка, рёбра с тыльной стороны, тяга и упор.
DOOR_MAIN|входная дверь|Наружное полотно с водоотбойником, порогом и усиленной ответной планкой.
DOWNPIPE|водосточная труба|Звенья в раструб, стеновые хомуты и отогнутый нижний слив.
DRAIN_GRATE|решётка стока|Прорезанные щели закреплены в раме с утопленными анкерами.
DRAWING_ROLL|свёрток чертежей|Бумажные цилиндры с различимой спиралью торца и перевязью.
FINIAL|навершие|Основание, точёная шейка, каплевидная вершина со швом.
FISH_TRAY|рыбный лоток|Открытый неглубокий короб, сливной угол и мокрые поперечные планки.
FLOUR_SACK|мешок муки|Складки расходятся от зашитой горловины, низ расплющен на опоре.
GUTTER|желоб|Открытая полукруглая секция с загнутым кантом, выпуск и подвесы.
HANDCART|ручная тележка|Ось двух колёс, наклонный кузов, рукояти и откидной упор.
HAT|шляпа|Тулья с замятием, поля с тонкой кромкой и пришитая лента.
HOOK_RAIL|планка с крючками|Шурупы утоплены у краёв, крючки имеют округлённые загибы.
INKPOT|чернильница|Толстое устойчивое основание, короткая горловина, пятно на венчике.
JAR|банка|Прямые стенки, плечики, резьба или проволочный затвор, след уровня.
KETTLE|чайник|Тело с швом, полый носик, дуга ручки, отдельная крышка.
LATRINE|унитаз|Открытая чаша, сиденье, выпуск в пол и доступный подвод.
LAUNDRY_LINE|бельевая верёвка|Провисание между точками натяжения, концевые узлы и несколько зажимов.
LAUNDRY_MANGLE|бельевые вальцы|Два параллельных вала, прижимные винты и ручной привод сбоку.
LEDGER|учётная книга|Толстый корешок, прошитые тетради и тканевая закладка.
LINEN_BUNDLE|связка белья|Слои ткани с разной толщиной кромок, стянутые двумя тесьмами.
LOCK_GATE|створка шлюза|Силовая рама, осевые шарниры, прижимной уплотнитель и тяга.
LOOM|ткацкий станок|Стойки, навой, ряды основы, ремизная рама и место челнока.
MARKET_STALL|рыночный прилавок|Козлы с рабочим щитом, опоры тента, задний ящик хранения.
MATCHBOX|коробок спичек|Две вложенные оболочки с тёркой и край выдвижного лотка.
MATTRESS|матрас|Стёганое поле, кант и небольшая осадка между пружинами.
MEDICAL_BED|больничная койка|Металлическая рама с дугой у головы и легко моющиеся опоры.
MEDICINE_CABINET|шкаф лекарств|Запираемая стеклянная дверца, полки с бортиками и ярлыки.
MOORING_RING|швартовное кольцо|Цельное кольцо проходит через проушину анкера в кладке.
NOTICEBOARD|доска объявлений|Верхний козырёк, доски с проколами и уголки объявлений.
OIL_LAMP|масляная лампа|Резервуар, горелка с регулировкой, стеклянная колба и ручка.
PAPER_STACK|стопка бумаг|Несколько пачек с открытыми волокнистыми кромками и загнутым листом.
PARCEL|посылка|Крафтовые сгибы на торцах, двойная бечёвка и отдельная бирка.
PICTURE|картина|Профильная рама, холст в углублении и задний подвес.
PILLOW|подушка|Набивка выпирает между мягким кантом, край наволочки подвёрнут.
PIPE_ELBOW|колено трубы|Изогнутая секция круглого сечения, соосные фланцы на обоих торцах.
PIPE_STRAIGHT|звено трубы|Труба с толщиной стенки, торцевые фланцы и отверстия крепежа.
PLANK_STACK|штабель досок|Доски уложены на прокладки, торцы отличаются рисунком волокон.
PLATE|тарелка|Низкое кольцо снизу, плоское зеркало и поднятый край.
PRESSURE_GAUGE|манометр|Круглый корпус, стекло, отдельная стрелка, резьбовой штуцер снизу.
PUMP|насос|Улитка с входом и напором, приводной вал и лапы на станине.
QUAY_CRANE|причальный кран|Поворотная колонна, стрела с расчалкой, шкив, трос и грузовой крюк.
QUILL|перо|Расщеп пера, полая трубка и прореженные бородки у хвата.
RAILING|перило|Стойки с пятами, поручень с гладким хватом и поперечина.
RELAY_PANEL|релейный щит|Рама панели, сервисная дверца, клеммники и раздельные индикаторы.
ROOF_HATCH|кровельный люк|Оклад по скату, верхняя петля, ручка и упор открывания.
ROOF_RIDGE|конёк крыши|Нахлёст коньковых секций, отгибы и крепёж на спинке.
ROPE_COIL|бухта каната|Витки с различимым шагом прядей, свободный конец уложен поверх.
RUG|ковёр|Плоская тканая основа, бордюр и бахрома на коротких краях.
SAW|пила|Тонкое полотно с зубьями по кромке, посадочные заклёпки и рукоять.
SCALES|весы|Опора, коромысло, две подвешенные чаши, различимая ось и стрелка.
SCHOOL_BENCH|парта|Наклонная столешница с канавкой, скамья связана с основанием.
SEWING_MACHINE|швейная машина|Чугунная станина, рукав, маховик, игловодитель и лапка.
SHEARS|ножницы|Два перекрещённых лезвия на оси с кольцевыми ручками.
SHELF|полка|Доска с передней кромкой и два видимых несущих кронштейна.
SHOE_LAST|сапожная колодка|Асимметричная стопа с носком, разъёмной пяткой и посадочным отверстием.
SHUTTER|ставня|Рама с жалюзи, внешние навесы и крючок для фиксации.
SIGNAL_FLAG|сигнальный флаг|Древко с фалом, усиленные углы, ткань натянута у люверсов.
SIGNBOARD|вывеска|Подвесные кольца на выносном кронштейне, вытертая сторона у стены.
SINK|раковина|Полая выемка с кантом, сливное отверстие и след воды у выпуска.
SOAP|мыло|Скруглённый истёртый брусок со следом формы на сухом боку.
STONE_STEP|ступень|Скошенный носик, тёмный шов подступенка и затёртый ход ноги.
STOOL|табурет|Круглое сиденье на расходящихся ножках со связями.
STOVE|печь|Топочная дверца с петлёй, поддувало и выход дымохода.
STREET_LAMP|уличный фонарь|Опорная пята, стойка с сервисным лючком, кронштейн и стеклянная камера.
TABLE_DINING|обеденный стол|Широкая составная крышка, царги и большой свободный просвет ног.
TABLE_KITCHEN|кухонный стол|Рабочая поверхность, нижняя полка и бортик у мокрой стены.
TANK|бак|Обечайка, ревизионная крышка, опоры и нижний отвод с фланцем.
TOWEL|полотенце|Петля подвеса, мягкие складки и простроченный подгиб.
TREE|дерево двора|Расширение корневой шейки, несколько ярусов ветвей и неровная крона.
UMBRELLA_STAND|стойка зонтов|Кольцо держателя, поддон для воды и открытые вертикальные стойки.
VALVE|вентиль|Фланцевый корпус, набивной сальник, шток и маховик со спицами.
VISE|тиски|Неподвижная губка и салазки подвижной, винт с воротком, пята крепления.
WALL_CLOCK|настенные часы|Корпус, циферблат с двумя стрелками, дверца и задний подвес.
WALL_LAMP|бра|Стеновая розетка, изогнутый кронштейн, отражатель и колба.
WALL_MIRROR|зеркало|Тонкая фаска, влажные пятна серебрения у края и настенный крепёж.
WARDROBE|гардероб|Высокий корпус с цоколем, две дверцы, перекладина и верхняя полка.
WASHBASIN|таз|Выбортованный край, глубокая ёмкость и плоское устойчивое дно.
WATER_SPOUT|водоразбор|Кран с рычагом, выпуск над решёткой и ниша в камне.
WAX_RECORDER|восковой регистратор|Валик на оси, каретка иглы, привод, ручка и защитный кожух.
WINDOW_FRAME|оконная рама|Четверти остекления, переплёт и отлив отдельными деталями.
WORKBENCH|верстак|Толстая рабочая плита, отверстия под упоры, тяжёлые ноги с распорками.
""".strip()
SCALE_GUIDE = """
AWNING 2.4 1.25 .70 LINEN IRON
BED_DOUBLE 1.55 2.05 1.05 WOOD_DARK LINEN
BELL_FRAME 1.2 .75 1.65 WOOD_DARK IRON
BELL .58 .58 .65 BRASS IRON
BENCH 1.65 .54 .84 WOOD_DARK IRON
BINDING_PRESS .55 .40 .64 IRON WOOD_DARK
BLANKET 1.35 1.90 .045 LINEN
BOILER 1.5 2.35 2.05 IRON COPPER
BOLLARD .48 .40 .56 IRON
BOOTS .30 .28 .37 LEATHER
BOTTLE .085 .085 .26 GLASS
BOWL .23 .23 .09 CERAMIC
BREAD_TRAY .60 .38 .07 WOOD_DARK
CASHBOX .32 .22 .16 IRON BRASS
CEILING_LAMP .38 .38 .52 IRON GLASS
CHIMNEY .76 .58 1.80 BRICK_RED IRON
CLOTHESPIN .08 .018 .023 WOOD_DARK IRON
COAT .54 .18 1.05 LINEN BRASS
CURTAIN 1.25 .13 1.70 LINEN
DOOR_INTERIOR .90 .045 2.05 WOOD_PAINTED BRASS
DOOR_IRON 1.02 .075 2.10 IRON
DOOR_MAIN 1.06 .07 2.16 WOOD_DARK IRON
DOWNPIPE .14 .14 2.0 COPPER IRON
DRAIN_GRATE .58 .36 .06 IRON
DRAWING_ROLL .70 .14 .14 PAPER ROPE
FINIAL .28 .28 .67 COPPER
FISH_TRAY .62 .38 .11 WOOD_DARK IRON
GUTTER 2.0 .18 .12 COPPER
HAT .35 .30 .16 LINEN
HOOK_RAIL .75 .13 .17 WOOD_DARK IRON
INKPOT .075 .075 .09 GLASS
JAR .13 .13 .20 GLASS IRON
LAUNDRY_LINE 3.4 .035 .18 ROPE
LEDGER .26 .34 .055 PAPER LEATHER
LOCK_GATE 3.4 .48 2.65 WOOD_DARK IRON
MATCHBOX .057 .036 .015 PAPER WOOD_DARK
MATTRESS .85 1.91 .17 LINEN
MEDICAL_BED .90 2.03 .98 IRON LINEN
MOORING_RING .23 .09 .28 IRON
NOTICEBOARD 1.08 .14 .80 WOOD_PAINTED PAPER
PARCEL .31 .21 .14 PAPER ROPE
PICTURE .43 .055 .58 WOOD_DARK LINEN
PILLOW .57 .38 .13 LINEN
PIPE_ELBOW .42 .42 .24 COPPER IRON
PIPE_STRAIGHT 1.5 .24 .24 COPPER IRON
PLATE .25 .25 .035 CERAMIC
QUAY_CRANE 5.5 2.1 5.8 IRON WOOD_DARK
QUILL .24 .035 .035 PAPER
RAILING 1.80 .12 1.05 IRON
ROOF_HATCH .86 .78 .15 IRON WOOD_DARK
ROOF_RIDGE 1.2 .32 .16 COPPER
RUG .82 1.58 .018 LINEN
SAW .58 .035 .19 IRON WOOD_DARK
SEWING_MACHINE .46 .23 .34 IRON WOOD_DARK
SHEARS .24 .09 .02 IRON
SHOE_LAST .27 .10 .12 WOOD_DARK
SHUTTER .48 .055 1.30 WOOD_PAINTED IRON
SIGNAL_FLAG .76 .045 .52 LINEN WOOD_DARK
SIGNBOARD .84 .075 .38 WOOD_PAINTED IRON
SOAP .095 .056 .034 LINEN
STONE_STEP 1.25 .33 .16 STONE_LIMESTONE
STOOL .38 .38 .46 WOOD_DARK
STREET_LAMP .69 .48 3.30 IRON GLASS
TOWEL .47 .04 .73 LINEN
TREE 3.6 3.3 5.8 WOOD_DARK
UMBRELLA_STAND .31 .31 .62 IRON
WALL_CLOCK .34 .11 .42 WOOD_DARK GLASS
WALL_LAMP .24 .39 .47 IRON GLASS
WALL_MIRROR .49 .055 .69 GLASS WOOD_DARK
WATER_SPOUT .22 .37 .28 BRASS
WAX_RECORDER .49 .27 .25 BRASS WOOD_DARK
WINDOW_FRAME 1.03 .13 1.41 WOOD_PAINTED GLASS
""".strip()
def build_assets():
    guides={r[0]:([float(s) for s in r[1:4]],['MAT_'+s for s in r[4:]]) for r in (line.split() for line in SCALE_GUIDE.splitlines())}
    uses=defaultdict(list)
    for p in sorted((ROOT/'Original/Extracted/дома').glob('*.json')):
        b=read(p)
        for f in b['floors']:
            for room in f['rooms']:
                for prop in room['props']: uses[prop['asset_id']].append((prop,p.stem))
    listed=read(ROOT/'Original/Project/00_HANDOFF/TRANSFER_VALIDATION.json')['intentional_changed_source_paths']
    ids={Path(s).name.removesuffix('_complete.txt') for s in listed if '/complete_jobs/asset/' in s}
    catalogue=[]
    for line in DETAILS.splitlines():
        key,label,brief=line.split('|'); aid='AS_'+key
        rows=uses[aid];e={'id':aid,'name_ru':label,'model_brief_ru':brief,'observations_in_81_cards':len(rows),'origin_brief':'authored reconstruction'}
        if rows:
            common=Counter(tuple(p['dimensions_m']) for p,_ in rows).most_common(1)[0][0]
            example,building=next((p,b) for p,b in rows if tuple(p['dimensions_m'])==common)
            e.update(dimensions_m=list(common),materials=example['materials'],example_instance=example['id'],example_building=building,dimensions_source='recorded instance')
        else:
            dims,mats=guides[key]
            e.update(dimensions_m=dims,materials=mats,dimensions_source='authored nominal size; instance and opening dimensions take precedence')
            if key in ('SOAP','TREE','QUILL'):
                e['surface_override_ru']={'SOAP':'Светлый матовый воск. Создать однотонный материал мыла с влажной кромкой.','TREE':'Древесная карта служит стволу. Для листа нужен отдельный двусторонний материал с альфа-маской.','QUILL':'Карта бумаги служит основой кератинового опахала. Сделать маску раздельных бородок.'}[key]
                if key=='SOAP':e['materials']=[]
        catalogue.append(e)
    assert {e['id'] for e in catalogue}==ids and len(ids)==114
    save(ROOT/'04_ASSETS/asset_catalog.json',{'assets':catalogue})
if __name__=='__main__':
    build_materials();build_assets()

