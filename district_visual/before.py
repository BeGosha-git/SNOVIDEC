"""Capture the archived city from the same eyes and lenses, without editing its original file."""
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from build import camera,device

doc=json.loads((HERE/'district.json').read_bytes())
bpy.ops.wm.open_mainfile(filepath=str(HERE.parent/'Meridian.blend'),use_scripts=False)
s=next((scene for scene in bpy.data.scenes if scene.get('building_ids')==1111),bpy.context.scene)
bpy.context.window.scene=s
# Keep the original city material and daylight. All source streets, props and shoreline stay in world space.
s.render.resolution_x=1440;s.render.resolution_y=900;s.render.resolution_percentage=100;s.cycles.samples=24;s.cycles.use_denoising=True;device(s)
s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=95
delta=Vector(doc['origin_survey_m'])
for i,r in enumerate(doc['cameras'][:2],1):
    s.camera=camera(s,'Контроль · '+r['name'],Vector(r['eye'])+delta,Vector(r['target'])+delta,r.get('lens',r.get('lens_mm',30)))
    path=HERE/f'before-{i:02d}.jpg';s.render.filepath=str(path)
    bpy.ops.render.render(write_still=True,scene=s.name);print('MATCHED ARCHIVED CITY',path,flush=True)
