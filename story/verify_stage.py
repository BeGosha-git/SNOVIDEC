"""Open a saved, untrusted-autoexec-disabled file, resolve every shot and render witness frames."""
import bpy,json, random
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
def load(n): return json.loads((ROOT/n).read_text('utf8'))
events={e['id']:e for e in load('events.json')}
dreams=load('dreams.json')['scenes']
rules=load('mechanics.json')
rows=load('shot_table.json')
assert len(events)==36 and len(dreams)==100 and len(rules['systems'])==14
assert len(set(d['trigger_details_ru'] for d in dreams))==100
assert Counter(d['temporal_author_only'] for d in dreams)=={'прошлое':76,'настоящее':12,'возможное будущее':12}
assert Counter(d['shadow_mode'] for d in dreams)=={'none':76,'watch':18,'threshold':6}
assert len(rows)==150
for row in rows:
    s=bpy.data.scenes[row['scene']]
    bpy.context.window.scene=s
    c=s.collection.children[row['collection']]
    o=c.objects[row['actor']]
    assert o.animation_data.action.name==row['action']
    assert o['source_id']==row['id'] and list(o['phase_frames'])==row['frames']
    assert s.frame_start<=row['frames'][0] and s.frame_end>=row['frames'][-1]
    assert any(m.frame==row['frames'][0] for m in s.timeline_markers)
    f=row['frames']
    for fr,expected in [(f[0]-1,30),(f[0],-4.45),(f[-1],-4.45),(f[-1]+1,30)]:
        s.frame_set(fr)
        assert abs(o.location.x-expected)<.001,(row['id'],fr,o.location.x)
scene=bpy.data.scenes['00_TABLE']
bpy.context.window.scene=scene
def val(obj,axis):return bpy.data.objects[obj].location[axis]
def near(v,t):assert abs(v-t)<.02,(v,t)
checks={}
for fr in [27,84,119,167,220,240,285,310,345,394,410]:
    scene.frame_set(fr)
    checks[fr]=dict(upper=val('Flag.0',2),lower=val('Flag.1',2),plate=val('Single countermark',0),clock=bpy.data.objects['Clock minute hand'].rotation_euler.z,water=bpy.data.objects['Flood extent'].scale.y,passenger=val('Passenger.5',0),operator=val('External.operator',2),gate=val('Gate leaf',2))
near(checks[27]['upper'],1.44);near(checks[27]['lower'],1.44)
near(checks[84]['upper'],1.44);near(checks[84]['lower'],.77)
near(checks[119]['plate'],-2.42);near(checks[167]['plate'],2.42)
near(checks[220]['clock'],checks[240]['clock']);near(checks[220]['gate'],.69)
assert checks[310]['water']>checks[285]['water']>.19
assert checks[394]['passenger']>checks[310]['passenger']
near(checks[345]['operator'],.73);near(checks[410]['operator'],.91)
drivers=[f.driver for o in scene.objects if o.animation_data for f in o.animation_data.drivers]
assert drivers and all(d.is_valid and d.is_simple_expression for d in drivers)
assert not any(t.use_module for t in bpy.data.texts)
assert all(f.filepath=='<builtin>' or f.packed_file for f in bpy.data.fonts)
assert not bpy.data.libraries
wins=Counter()
for seed in range(1000):
    rng=random.Random(seed);goal=('EndSeal','EndRelease','EndHold')[seed%3];needs=set()
    def require(k):
        if k in needs:return
        needs.add(k)
        for options in events[k]['requires']:require(rng.choice(options))
    require(goal);seen=set()
    while seen!=needs:
        ready=[k for k in sorted(needs-seen) if all(any(r in seen for r in g) for g in events[k]['requires'])]
        assert ready;seen.add(rng.choice(ready))
    assert len(seen.intersection(('EndSeal','EndRelease','EndHold')))==1
    wins[goal]+=1
for fr,name in [(27,'preview_table'),(167,'preview_handoff'),(310,'preview_release')]:
    scene.frame_set(fr);scene.render.resolution_percentage=60;scene.cycles.samples=8
    scene.render.filepath=str(ROOT/(name+'.png'));bpy.ops.render.render(write_still=True, scene=scene.name)
cut=bpy.data.scenes['DREAM_Ada'];bpy.context.window.scene=cut;cut.frame_set(96*9+32)
active_cards=[o['source_id'] for o in cut.objects if 'source_id' in o and abs(o.location.x+4.45)<.001]
assert active_cards==['Ada_10'],active_cards
cut.render.resolution_percentage=85;cut.cycles.samples=12;cut.cycles.use_denoising=False
cut.render.filepath=str(ROOT/'preview_dream_card.png');bpy.ops.render.render(write_still=True,scene=cut.name)
report={'version':bpy.app.version_string,'file':Path(bpy.data.filepath).name,'autoexec_preference':bpy.context.preferences.filepaths.use_scripts_auto_execute,'native_scenes':list(bpy.data.scenes.keys()),'story_rows_resolved':len(rows),'unique_dream_actions':len(set(d['trigger_details_ru'] for d in dreams)),'verified_card_positions':4*len(rows),'simple_native_drivers':len(drivers),'graph_runs':dict(wins),'frames_measured':checks,'packed_fonts':[f.name for f in bpy.data.fonts if f.packed_file],'external_libraries':len(bpy.data.libraries),'rendered_frames':[27,167,310],'dream_card_render':'DREAM_Ada / Ada_10','errors':0}
(ROOT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=1),'utf8')
print('STORY VERIFIED',len(rows),len(drivers),dict(wins))

