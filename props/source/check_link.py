"""Test as a consumer city in a clean Blender process."""
from pathlib import Path
import bpy

library = Path(__file__).resolve().parents[1] / 'Meridian_Props.blend'
names = ['AS_QUAY_CRANE', 'AS_BOLLARD', 'AS_STREET_LAMP', 'AS_RAILING']
with bpy.data.libraries.load(str(library), link=True, assets_only=True) as (available, selected):
    assert len([name for name in available.collections if name.startswith('AS_')]) == 114
    selected.collections = names
for index, collection in enumerate(selected.collections):
    assert tuple(collection.instance_offset) == (0, 0, 0)
    assert collection.preview and tuple(collection.preview.image_size) == (200, 200)
    obj = bpy.data.objects.new(collection.name + '_street', None)
    bpy.context.scene.collection.objects.link(obj)
    obj.instance_type = 'COLLECTION'
    obj.instance_collection = collection
    obj.location = (index * 5, 2, 1)
bpy.context.view_layer.update()
members = [i for i in bpy.context.evaluated_depsgraph_get().object_instances if i.is_instance and i.object.type == 'MESH']
assert len(members) >= len(names)
print('LINK_AND_PREVIEWS_OK', len(members))
