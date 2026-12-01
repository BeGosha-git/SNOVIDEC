extends SceneTree

var passed := 0
var failed := 0


func check(ok: bool, description: String) -> void:
	if ok:
		passed += 1
	else:
		failed += 1
		printerr("FAIL ", description)


func _initialize() -> void:
	call_deferred("run")


func run() -> void:
	var scene = load("res://city.tscn").instantiate()
	root.add_child(scene)
	await physics_frame
	if not scene.walker.is_inside_tree():
		printerr("World unavailable.")
		quit(1)
		return
	check(scene.counts.buildings==1111 and scene.counts.source_cards==81,"building sources")
	check(scene.counts.streets==53 and scene.counts.segments==1220,"street counts")
	check(scene.counts.terrain_points>1000,"terrain samples")
	check(scene.counts.exterior_markers==4174,"surviving exterior opening positions")
	check(scene.admission.counts().special==1,"player counts outdoors")
	check(scene.admission.snapshot().census.size()==960,"actual census IDs bound")
	check(scene.walker.camera.current and scene.walker.camera.position.y>1.5,"first-person eye")
	check(scene.entry_points.has("S001") and scene.entry_points.has("S009"),"harbour and hill entries")
	var space = scene.get_world_3d().direct_space_state
	for id in scene.entry_points:
		var p: Vector3 = scene.entry_points[id][0]
		var query := PhysicsRayQueryParameters3D.create(p+Vector3.UP,p-Vector3.UP*0.5)
		var hit: Dictionary = space.intersect_ray(query)
		check(not hit.is_empty() and absf(hit.position.y-p.y)<0.10, "source street surface "+id)
	check(scene.get_node("ExteriorShells") is StaticBody3D,"building collision")
	for i in range(60):
		await physics_frame
	check(scene.walker.is_on_floor(),"capsule stands on spawn street")
	var start: Vector3 = scene.walker.global_position
	var key := InputEventKey.new()
	key.physical_keycode=KEY_W
	key.keycode=KEY_W
	key.pressed=true
	Input.parse_input_event(key)
	for i in range(65):
		await physics_frame
	key.pressed=false
	Input.parse_input_event(key)
	check(scene.walker.global_position.distance_to(start)>3.0 and scene.walker.is_on_floor(),"walk forward on quay")
	var travel := InputEventKey.new()
	travel.pressed=true
	travel.physical_keycode=KEY_2
	scene._unhandled_key_input(travel)
	for i in range(40):
		await physics_frame
	check(scene.walker.is_on_floor() and scene.admission.location("player").street=="S009","hill spawn")
	check(scene.admission.counts().total==1,"move without duplicate admission")
	check(scene.pump_material.shader!=null and scene.pane_material.shader!=null,"both sample shaders")
	travel.physical_keycode=KEY_M
	scene._unhandled_key_input(travel)
	check(scene.pane_material.get_shader_parameter("held")==true,"freeze sample in authored location")
	print("WORLD passed=%d failed=%d geometry=%s"%[passed,failed,scene.counts])
	quit(0 if failed==0 else 1)
