"""Create the two-view passport plates using only the modules shipped with Blender 5.3."""
from pathlib import Path
import json
import blf
import imbuf
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
items=json.loads((ROOT/'catalog.json').read_bytes())['items']
output=ROOT/'plates'
output.mkdir(exist_ok=True)
for start in range(0,len(items),24):
    page=start//24+1
    sheets=[imbuf.load(str(ROOT/'renders'/f'catalog_{page:02}_{name}.png')) for name in ('front','back')]
    for index,item in enumerate(items[start:start+24]):
        row,column=divmod(index,6)
        card=imbuf.new((800,466))
        with card.with_buffer(write=True) as view:
            pixels=np.asarray(view)
            pixels[:]=[32,42,41,255]
            for side,sheet in enumerate(sheets):
                with sheet.with_buffer() as source_view:
                    source=np.asarray(source_view);y=source.shape[0]-(row+1)*400;x=column*400
                    pixels[66:,side*400:(side+1)*400]=source[y:y+400,x:x+400]
        with blf.bind_imbuf(0,card):
            for label,y,size in ((item['name_ru'].capitalize(),39,22),(item['id']+'   '+ ' × '.join(str(x) for x in item['dimensions_m'])+' м',12,15)):
                blf.size(0,size);blf.color(0,.92,.9,.80,1);blf.position(0,18,y,0);blf.draw_buffer(0,label)
        card.file_type='WEBP';card.quality=88
        imbuf.write(card,filepath=str(output/(item['id']+'.webp')));card.free()
    for sheet in sheets:sheet.free()
print('BLENDER PLATES',len(items))
