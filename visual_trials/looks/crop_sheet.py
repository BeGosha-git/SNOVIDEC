"""A labelled 1:1 pixel crop before/after sheet, composed directly inside Blender."""
from pathlib import Path
import blf
import imbuf
import numpy as np

ROOT=Path(__file__).resolve().parent
W,H=1744,806
TILE_X,TILE_Y=560,315
board=imbuf.new((W,H))
with board.with_buffer(write=True) as buf:np.asarray(buf)[:]=[26,31,29,255]
def label(txt,x,top,size):
    with blf.bind_imbuf(0,board):
        blf.size(0,size);blf.color(0,.91,.89,.83,1)
        blf.position(0,x,H-top-size,0);blf.draw_buffer(0,txt)
def crop(path,x,top,cx,cy):
    im=imbuf.load(str(path));w,h=im.size
    x0=max(0,min(w-TILE_X,round(w*cx-TILE_X*.5)))
    y0=max(0,min(h-TILE_Y,round(h*(1-cy)-TILE_Y*.5)))
    with im.with_buffer() as pix,board.with_buffer(write=True) as buf:
        np.asarray(buf)[H-top-TILE_Y:H-top,x:x+TILE_X]=np.asarray(pix)[y0:y0+TILE_Y,x0:x0+TILE_X]
    im.free()
for i,(street,png,x,y,caption) in enumerate([
        ('A_salt','detail.png',.68,.39,'Солеварня · арка и оголённая кладка'),
        ('B_lantern','01.png',.50,.82,'Канатная улица · мостовая'),
        ('C_glass','detail.png',.54,.40,'Оранжерея · медь и стекло')]):
    left=16+i*576
    label(caption,left,12,23);label('ДО',left,52,15)
    crop(ROOT/street/'previous'/png,left,79,x,y)
    label('ПОСЛЕ',left,410,15);crop(ROOT/street/png,left,437,x,y)
label('Фрагменты рендеров Cycles в масштабе 1:1. В каждой паре камера и границы кадрирования совпадают.',16,770,16)
board.file_type='JPEG';board.quality=95
imbuf.write(board,filepath=str(ROOT/'material-comparison.jpg'));board.free()
