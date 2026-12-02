"""Verify the matched native renders and measure the local reflection control."""
import hashlib
import json
from pathlib import Path
from PIL import Image
import numpy as np

HERE=Path(__file__).resolve().parent
def pixel(path):
    with Image.open(path) as im:return np.asarray(im.convert('RGB'),dtype=np.int16)
def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def main():
    checks=[]
    for street in ('A_salt','B_lantern','C_glass'):
        folder=HERE/street
        report=json.loads((folder/'check.json').read_bytes())
        assert digest(HERE.parent/street/'street.blend')==report['original_sha256']
        assert report['original_objects']==report['retained_objects'] and report['packed_images']>=9
        assert len(report['refinements']['working_stores'])==4
        geometry=report['refinements']['geometry']
        assert geometry['raw_faces_after']>geometry['raw_faces_before']>0
        assert report['signal']['minimum_footing_embed_m']>.02
        w,h=report['resolution'];pairs={}
        for i,frame in enumerate([1,25,49,73],1):
            name=f'{i:02d}.png';final=folder/name;old=folder/'previous'/name
            assert report['frames'][str(frame)]==digest(final)
            a,b=pixel(old),pixel(final);assert a.shape==b.shape==(h,w,3)
            absdiff=abs(a-b).max(axis=2)
            change=float((absdiff>8).mean())
            if change<.018:raise ValueError((street,name,'nearly identical to previous',change))
            pairs[name]={'previous_sha256':digest(old),'current_sha256':digest(final),'fraction_changed_gt_8_of_255':round(change,5)}
        assert not np.array_equal(pixel(folder/'previous'/'detail.png'),pixel(folder/'detail.png'))
        assert len({v['current_sha256'] for v in pairs.values()})==4
        a=pixel(folder/'04.png');b=pixel(folder/'04_present.png');diff=abs(a-b).max(axis=2)
        xmin,ymin,xmax,ymax=report['signal']['camera_bounds_uv_bottom_left']
        x0=max(0,int(w*xmin)-4);x1=min(w,int(w*xmax)+5);y0=max(0,int(h*(1-ymax))-4);y1=min(h,int(h*(1-ymin))+5)
        if x1<=x0 or y1<=y0:raise ValueError((street,'reflection outside camera framing'))
        mask=np.zeros((h,w),dtype=bool);mask[y0:y1,x0:x1]=True
        memory={'projected_box_px':[x0,y0,x1,y1],'inside_pixels_gt_20':int((diff[mask]>20).sum()),
                'outside_pixels_gt_20':int((diff[~mask]>20).sum()),'mean_abs_max_rgb_inside':round(float(diff[mask].mean()),3),
                'mean_abs_max_rgb_outside':round(float(diff[~mask].mean()),3)}
        if memory['inside_pixels_gt_20']<10:raise ValueError((street,'unreadable memory signal',memory))
        checks.append({'street':street,'camera':report['original_camera']['name'],'frame_pixel_size':[w,h],
                       'matched_wide_views':pairs,'detail_frame':report['detail_frame'],'reflection_control':memory})
    (HERE/'verification.json').write_text(json.dumps({'status':'passed','streets':checks},ensure_ascii=False,indent=2),'utf8')
    print('Matched 12 wide pairs and 3 detail pairs',flush=True)
if __name__=='__main__':main()
