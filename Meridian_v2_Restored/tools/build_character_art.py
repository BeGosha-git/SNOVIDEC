"""Regenerate art direction for individual NPCs from their age, work, household and confirmed clothing."""
from pathlib import Path
import hashlib,json,random
ROOT=Path(__file__).resolve().parents[1]
FACES={
 'chin':['округлый','короткий с небольшой ямкой','мягко сужается книзу','широкий со скруглённой линией','с едва заметной асимметрией'],
 'brows':['прямые','дугообразные','густые у переносицы','с плавно опущенным внешним концом'],
 'nose':['с прямой спинкой','короткий с мягким кончиком','широкий у основания','с маленькой горбинкой','тонкий с округлым кончиком'],
 'cheeks':['мягкая линия щёк','выраженные скулы','маленькая ямочка при улыбке','высокие скулы с узким овалом']}
HAIR=['короткие пряди с боковым пробором','волны, убранные за уши','мелкие завитки под лентой','пряди, собранные на затылке','короткая стрижка с открытыми висками','длинная коса с тканевой завязкой']
MATERIALS={'linen':('MAT_LINEN','сырая льняная рубаха','окантовка ворота и манжет'),
'wool':('MAT_LINEN','плотное шерстяное сукно','направленный ворс и мягкий край'),
'leather':('MAT_LEATHER','промасленная кожа','вытертый носок и шов подошвы'),
'canvas':('MAT_LINEN','промасленный холст','заломы у локтя и пояса'),
'brass':('MAT_BRASS','фурнитура','потёртость в месте захвата'),
'iron':('MAT_IRON','тёмный стальной крюк','окисление у заклёпки')}
def write(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=1)+'\n','utf8')
def build():
 residents=json.loads((ROOT/'06_RESIDENTS/residents.json').read_bytes())['residents'];cards={}
 for n in residents:
    k=n['id'];rng=random.Random(int(hashlib.sha256(k.encode()).hexdigest()[:16],16));age=n['age'];a=n['appearance']
    colors=['пепельно-русые','тёмно-каштановые','медные','каштановые','чёрные','светло-русые']
    if age>53:colors+=['серебристые','с проседью у висков','седые']
    wet=any(v in n['occupation'] for v in ('dock','ship','pump','laundry','fish','pipe','water','port'))
    tool=any(v in n['occupation'] for v in ('repair','mechan','metal','workshop','carpent','boiler'))
    under='мягкая рубаха с завязками у горла' if age<12 else 'льняная нательная рубаха с ластовицей для работы руками'
    jacket='короткая пелерина с капюшоном' if age<6 else a['outer_garment_ru']
    accessory='петля на внутреннем кармане для собственной вещи' if age<7 else rng.choice(['заплатка у правого кармана','карман для бирки смены','поясная петля для личной вещи','ремешок у манжеты','пуговица из старой фурнитуры'])
    outfit=[{'part':'inner','shape':under,'swatch':'linen'},{'part':'outer','shape':jacket,'colour':a['colour_ru'],'swatch':'canvas' if wet else 'wool'}, {'part':'footwear','shape':'мягкие башмаки на завязках' if age<6 else ('высокие сапоги с усиленным швом' if wet else 'ботинки с наборной подошвой'),'swatch':'leather'}]
    cards[k]={'id':k,'origin':'new deterministic visual design from reconstructed census; unknown historical face',
       'height_cm':a['height_cm'],'face':{key:rng.choice(choices) for key,choices in FACES.items()},'hair':{'shape':rng.choice(HAIR),'tone':rng.choice(colors)},
       'silhouette':rng.choice(['узкие плечи, лёгкий наклон вперёд','прямая осанка и свободные плечи','мягкая линия плеч, вес на одной ноге','плавный поворот головы перед шагом']),
       'layers':outfit,'accessory':accessory,'wear':a['wear_detail_ru'],'work_prop_interaction':'удержать инструмент второй рукой, затем довести рабочую руку до упора' if tool else ('проверить ладонью мокрый поручень при переходе' if wet else a['gesture_ru']),
       'motion_set':'дошкольник с опекуном' if age<6 else 'школьник' if age<18 else 'взрослый горожанин','gesture':a['gesture_ru'],'personal_item':n['personal_item_id']}
 write(ROOT/'06_RESIDENTS/appearance.json',cards)
 write(ROOT/'04_ASSETS/npc_materials.json',{k:{'surface':v[0],'role_ru':v[1],'wear_ru':v[2],'maps':f'05_MATERIALS/{v[0]}'} for k,v in MATERIALS.items()})
if __name__=='__main__':build()

