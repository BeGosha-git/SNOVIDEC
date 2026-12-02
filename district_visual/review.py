"""Build local embedded gallery data and print-size boards from final D01 camera frames."""
import json
import math
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT=Path(__file__).resolve().parent
DARK='#15201c'
TEXT='#efe6d5'
ACCENT='#ddb98b'


def font(size,serif=False):
    choices=('georgia.ttf','LiberationSerif-Regular.ttf','DejaVuSerif.ttf') if serif else ('segoeui.ttf','LiberationSans-Regular.ttf','DejaVuSans.ttf')
    for candidate in choices:
        try:return ImageFont.truetype(candidate,size)
        except OSError:continue
    raise RuntimeError('Нужен локальный шрифт Georgia, Segoe UI, Liberation или DejaVu.')


def title(camera,i):
    value=next((camera.get(k) for k in ('title_ru','label_ru','name_ru','label','name') if camera.get(k)),None)
    if not value:return 'Ракурс '+str(i)
    value=str(value).strip()
    if re.search(r'[А-Яа-яЁё]',value):
        match=re.search(r'[А-Яа-яЁё].*',value)
        return match[0]
    name=value.lower()
    canonical={'street':'Портовая улица','overview':'Панорама района','quay':'У причала','market':'Крытый рынок','promenade':'Морская набережная'}
    if name in canonical:return canonical[name]
    for words,caption in [(('harbo','coast','panoram','overview','aerial','bird','district'),'Панорама порта'),(('quay','berth','waterfront'),'Набережная'),(('stair','steps','landing'),'Портовая лестница'),(('market','workshop'),'Мастерские'),(('street','walk','lane'),'Улица у причала')]:
        if any(key in name for key in words):return caption
    return value


def basename(value):
    name=Path(value)
    if name.name!=value or name.suffix.lower() not in ('.jpg','.jpeg','.png'):raise ValueError('Ожидалось локальное имя изображения: '+str(value))
    return name.name


def cameras(report):
    result=[]
    for i,c in enumerate(report['cameras'],1):
        filename=basename(c.get('file') or f'view-{i:02}.jpg')
        path=ROOT/filename
        if not path.is_file():raise FileNotFoundError(path)
        with Image.open(path) as im:
            size=im.size;im.verify()
        before=f'before-{i:02}.jpg'
        if (ROOT/before).is_file():
            with Image.open(ROOT/before) as im:
                if abs(im.width/im.height-size[0]/size[1])>.002:raise ValueError('Кадры имеют разные пропорции: '+before)
                im.verify()
        else:before=None
        result.append({'title':title(c,i),'name':c.get('name'),'file':filename,'before':before,'width':size[0],'height':size[1],'lens':c.get('lens',c.get('lens_mm'))})
    if not result:raise ValueError('В district.json нет камер')
    return result


def save_atomic(canvas,name):
    target=ROOT/name;temp=target.with_suffix('.part')
    canvas.save(temp,format='JPEG',quality=94,optimize=True,subsampling=0)
    temp.replace(target)


def draw_board(entries,compare=False):
    if compare:entries=[c for c in entries if c['before'] and c['name'] in ('street','overview')]
    if not entries:return
    cols=2 if len(entries)>1 or compare else 1
    w=960 if compare else 880
    h=round(w*max(c['height']/c['width'] for c in entries));g=16;pad=38
    rows=len(entries) if compare else math.ceil(len(entries)/cols)
    room=55;title_top=105
    sheet=Image.new('RGB',(2*pad+cols*w+(cols-1)*g,title_top+rows*(h+room+g)+pad),DARK);draw=ImageDraw.Draw(sheet)
    draw.text((pad,15),'СНОВИДЕЦ    /    МЕРИДИАН    /    D01',font=font(17),fill=ACCENT)
    draw.text((pad,44),'Портовый район · до и после' if compare else 'Портовый район',font=font(39,True),fill=TEXT)
    for idx,c in enumerate(entries):
        row,col=(idx,0) if compare else divmod(idx,cols)
        paths=[c['before'],c['file']] if compare else [c['file']]
        for j,name in enumerate(paths):
            x=pad+(col+j)*(w+g);y=title_top+row*(h+room+g)
            with Image.open(ROOT/name) as im:
                photo=ImageOps.contain(im.convert('RGB'),(w,h),Image.Resampling.LANCZOS)
            sheet.paste(photo,(x+(w-photo.width)//2,y+(h-photo.height)//2))
            caption=c['title']+(' · '+('до правки' if j==0 else 'после правки') if compare else '')
            draw.text((x,y+h+8),caption,font=font(22),fill=TEXT)
    save_atomic(sheet,'hero-compare.jpg' if compare else 'contact.jpg')


def get_count(report):
    stats=report.get('stats',{})
    for key in ('address_count','building_count','buildings','addresses','district_buildings'):
        value=stats.get(key,report.get(key))
        if isinstance(value,(list,dict)):return len(value)
        if type(value) is int:return value
    return None


def main():
    report=json.loads((ROOT/'district.json').read_text('utf-8-sig'))
    entries=cameras(report)
    draw_board(entries);draw_board(entries,True)
    page=ROOT/'index.html';template=page.read_text('utf-8-sig')
    payload=json.dumps({'cameras':entries,'address_count':get_count(report)},ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    tag='<script id="gallery-data" type="application/json">'
    result,n=re.subn(re.escape(tag)+r'.*?</script>',lambda match:tag+payload+'</script>',template,count=1,flags=re.S)
    if n!=1:raise RuntimeError('Контейнер gallery-data отсутствует')
    temp=page.with_suffix('.part');temp.write_text(result,'utf8');temp.replace(page)
    print('D01 gallery:',len(entries),'views,',sum(bool(c['before']) for c in entries),'paired views')


if __name__=='__main__':main()
