"""Make a review sheet of the six actual renders using Blender's image buffers."""
from pathlib import Path
import blf
import imbuf
import numpy as np

HERE=Path(__file__).resolve().parent
WIDTH,HEIGHT=2172,1030
board=imbuf.new((WIDTH,HEIGHT))
with board.with_buffer(write=True) as buffer:np.asarray(buffer)[:]=[25,30,29,255]

def write(text,x,y,size,color):
    with blf.bind_imbuf(0,board):
        blf.size(0,size);blf.color(0,*color,1);blf.position(0,x,y,0);blf.draw_buffer(0,text)

def paste(source,x,top,maxwidth,maxheight):
    image=imbuf.load(str(source));old_w,old_h=image.size;scale=min(maxwidth/old_w,maxheight/old_h)
    w,h=round(old_w*scale),round(old_h*scale);image.resize((w,h))
    with image.with_buffer() as src,board.with_buffer(write=True) as dst:
        np.asarray(dst)[HEIGHT-top-h:HEIGHT-top,x:x+w]=np.asarray(src)
    image.free()

for i,(folder,title) in enumerate((('A_salt','A    БЕЛАЯ СОЛЬ'),('B_lantern','B    ЧЕРНИЛЬНЫЕ ФОНАРИ'),('C_glass','C    ЗИМНЯЯ ОРАНЖЕРЕЯ'))):
    x=24+i*716
    write(title,x,975,29,(.91,.88,.78))
    paste(HERE/folder/'street.png',x,79,692,435)
    write('С УРОВНЯ ГЛАЗ',x,493,17,(.65,.72,.68))
    paste(HERE/folder/'detail.png',x,565,692,413)
    write('ФАКТУРА И ФОРМА',x,28,17,(.65,.72,.68))
board.file_type='JPEG';board.quality=94
imbuf.write(board,filepath=str(HERE/'comparison.jpg'));board.free()
