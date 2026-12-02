"""Render both cameras from the saved, reopened Blender file. No external inputs."""
import bpy,sys
from pathlib import Path
root=Path(bpy.data.filepath).resolve().parent
s=bpy.context.scene
use_gpu=False
if '--cpu' not in sys.argv:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    for backend in ['CUDA','OPTIX']:
        try:
            prefs.compute_device_type=backend
            prefs.refresh_devices()
            if any(d.type==backend for d in prefs.devices):
                for d in prefs.devices:d.use=(d.type==backend)
                use_gpu=True
                break
        except RuntimeError:continue
s.cycles.device='GPU' if use_gpu else 'CPU'
for label,prefix in [('street','01 / STREET'),('detail','02 / COPPER')]:
    s.camera=next(o for o in s.objects if o.type=='CAMERA' and o.name.startswith(prefix))
    draft='--draft' in sys.argv
    s.render.resolution_percentage=43 if draft else 100
    if draft:s.cycles.samples=8
    s.render.filepath=str(root/(('draft_' if draft else '')+label+'.png'))
    bpy.ops.render.render(write_still=True,scene=s.name)
print('RENDERED',s.render.resolution_x,s.render.resolution_y,s.cycles.device)

