"""Render the two approval frames from the saved native project, without regenerating geometry."""
from pathlib import Path
import bpy
p=Path(bpy.data.filepath).resolve();assert p.name=='street.blend'
s=bpy.context.scene
assert s.cycles.samples==96 and len(bpy.data.cameras)==2
assert not bpy.data.libraries
assert all(i.packed_file for i in bpy.data.images if i.type=='IMAGE')
try:
    pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX';pref.refresh_devices()
    for device in pref.devices:device.use=device.type=='OPTIX'
    s.cycles.device='GPU' if any(d.use for d in pref.devices) else 'CPU'
except Exception:s.cycles.device='CPU'
for objname,out in [('01 · Высота глаз 1,65 м','street.png'),('02 · Затвор нижней солеварни','detail.png')]:
    s.camera=bpy.data.objects[objname];s.render.filepath=str(p.parent/out);bpy.ops.render.render(write_still=True)
print('REOPENED_RENDER_VERIFIED',[(i.name,bool(i.packed_file)) for i in bpy.data.images if i.type=='IMAGE'])

