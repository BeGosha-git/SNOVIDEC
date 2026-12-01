extends Node3D

const Walker = preload("res://walker.gd")
const Admission = preload("res://outdoor_admission.gd")
const PATINA = preload("res://patina.gdshader")
const MINUTE = preload("res://minute.gdshader")
const PUMP = preload("res://pump.gdshader")
const DAYLIGHT := Color(0.94,0.86,0.68)
var walker = Walker.new()
var admission = Admission.new()
var pump_material := ShaderMaterial.new()
var pane_material := ShaderMaterial.new()
var phase_seconds := 0.0
var sample_held := false
var minute_seconds := 0.0
var entry_points := {}
var counts := {"buildings":0, "streets":0, "segments":0, "source_cards":0, "terrain_points":0, "exterior_markers":0}
var status_label := Label.new()
var exact_ground := {}
var known_outlines := {}


func world(p: Array) -> Vector3:
	return Vector3(p[0],p[2],-p[1])


func surface() -> SurfaceTool:
	var result := SurfaceTool.new()
	result.begin(Mesh.PRIMITIVE_TRIANGLES)
	return result


func triangle(mesh: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, color: Color) -> void:
	var normal := (c-a).cross(b-a)
	if normal.length_squared()<0.00000001:
		return
	normal = normal.normalized()
	for point in [a,b,c]:
		mesh.set_color(color)
		mesh.set_normal(normal)
		mesh.add_vertex(point)


func top(mesh: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, color: Color) -> void:
	if (c-a).cross(b-a).y < 0:
		triangle(mesh,a,c,b,color)
	else:
		triangle(mesh,a,b,c,color)


func finish(mesh: SurfaceTool, title: String, solid: bool = true) -> void:
	var body := StaticBody3D.new()
	body.name = title
	var model := MeshInstance3D.new()
	model.mesh = mesh.commit()
	var shader := ShaderMaterial.new()
	shader.shader = PATINA
	shader.set_shader_parameter("paving",title=="StreetSurfaces")
	model.material_override = shader
	body.add_child(model)
	if solid:
		var collision := CollisionShape3D.new()
		var shape := model.mesh.create_trimesh_shape()
		shape.backface_collision = true
		collision.shape = shape
		body.add_child(collision)
	add_child(body)


func streets_from(rows: Array) -> void:
	var roads := surface()
	for street in rows:
		counts.streets += 1
		for edge in street.segments:
			counts.segments += 1
			var color := Color("#7e8175") if edge.type != "stairs" else Color("#929387")
			for i in range(edge.polyline_xyz.size()-1):
				var a := world(edge.polyline_xyz[i])
				var b := world(edge.polyline_xyz[i+1])
				for v in [a,b]:
					exact_ground[Vector2(v.x,v.z)] = v.y
				if not entry_points.has(street.id):
					entry_points[street.id] = [(a+b)*0.5,b,street.name_ru]
				a.y += 0.035
				b.y += 0.035
				var side := (b-a).cross(Vector3.UP).normalized()*float(edge.width_m)*0.5
				top(roads,a+side,a-side,b-side,color)
				top(roads,b-side,b+side,a+side,color)
	finish(roads,"StreetSurfaces")


func terrain_from_points() -> void:
	var terrain := surface()
	var points := PackedVector2Array(exact_ground.keys())
	var indices := Geometry2D.triangulate_delaunay(points)
	counts.terrain_points = points.size()
	for i in range(0,indices.size(),3):
		var tri := PackedVector3Array()
		for j in range(3):
			var xy := points[indices[i+j]]
			tri.append(Vector3(xy.x,float(exact_ground[xy])-0.12,xy.y))
		top(terrain,tri[0],tri[1],tri[2],Color("#556557"))
	finish(terrain,"TerrainBetweenStreetSamples")


func buildings_from(rows: Array) -> void:
	var skin := surface()
	var stone := [Color("#b3a990"),Color("#9b977f"),Color("#aca494"),Color("#999b8b"),Color("#c0af95")]
	var slate := [Color("#536263"),Color("#525e60"),Color("#636752")]
	for house in rows:
		counts.buildings += 1
		if house.geometry_source == "source_card":
			counts.source_cards += 1
			known_outlines[house.id] = house.footprint_xy
		var floor_points := PackedVector3Array()
		var top_points := PackedVector3Array()
		var center := Vector3.ZERO
		var base := float(house.base_z_m)
		var ridge := float(house.roof_z_m)
		var eave := ridge - float(house.roof_rise_m)
		for xy in house.footprint_xy:
			var p := Vector3(xy[0],eave,-xy[1])
			top_points.append(p)
			floor_points.append(Vector3(p.x,base-0.4,p.z))
			center += p
		center /= top_points.size()
		center.y = ridge
		var tint: Color = stone[absi(hash(house.id))%stone.size()]
		var roof: Color = slate[absi(hash(house.id))%slate.size()]
		for i in range(top_points.size()):
			var j := (i+1)%top_points.size()
			var a := top_points[i]
			var b := top_points[j]
			var normal := (floor_points[i]-a).cross(b-a)
			var outside := ((a+b)*0.5-center).dot(normal)>0
			if outside:
				triangle(skin,a,b,floor_points[i],tint)
				triangle(skin,b,floor_points[j],floor_points[i],tint)
			else:
				triangle(skin,a,floor_points[i],b,tint)
				triangle(skin,b,floor_points[i],floor_points[j],tint)
			if top_points.size()==4 and house.roof_type in ["gable","mansard"]:
				var left := (top_points[0]+top_points[1])*0.5
				var right := (top_points[2]+top_points[3])*0.5
				left.y = ridge
				right.y = ridge
				if i == 0:
					triangle(skin,a,b,left,tint)
				elif i == 2:
					triangle(skin,a,b,right,tint)
				else:
					var first := left if i==1 else right
					var second := right if i==1 else left
					top(skin,a,b,second,roof)
					top(skin,second,first,a,roof)
			else:
				top(skin,a,b,center,roof)
	finish(skin,"ExteriorShells")


func facade_patch(mesh: SurfaceTool, origin: Vector3, axis: Vector3, w: float, h: float, tint: Color) -> void:
	var a := origin-axis*w*0.5
	var b := origin+axis*w*0.5
	var lift := Vector3.UP*h
	triangle(mesh,a,b,b+lift,tint)
	triangle(mesh,b+lift,a+lift,a,tint)


func facade_markers(openings: Array) -> void:
	var faces := surface()
	for marker in openings:
		if not known_outlines.has(marker[0]):
			continue
		var xy: Array = known_outlines[marker[0]]
		var xyz := world(marker[2])
		var bottom := Vector2(xyz.x,xyz.z)
		var center := Vector2.ZERO
		var nearest := Vector2.ZERO
		var best_axis := Vector2.ZERO
		var closest := INF
		for i in xy.size():
			var j := (i+1)%xy.size()
			var a := Vector2(xy[i][0],-xy[i][1])
			var b := Vector2(xy[j][0],-xy[j][1])
			center += a
			var snap := Geometry2D.get_closest_point_to_segment(bottom,a,b)
			var dist := bottom.distance_squared_to(snap)
			if dist < closest:
				closest = dist
				nearest = snap
				best_axis = (b-a).normalized()
		center /= xy.size()
		var normal := Vector3(-best_axis.y,0,best_axis.x)
		if normal.dot(Vector3(nearest.x-center.x,0,nearest.y-center.y))<0:
			normal = -normal
		var axis := Vector3(best_axis.x,0,best_axis.y)
		if axis.cross(Vector3.UP).dot(normal)>0:
			axis = -axis
		var origin := Vector3(nearest.x,xyz.y,nearest.y)+normal*0.055
		var w := float(marker[3])
		var h := float(marker[4])
		var is_window: bool = marker[1]=="window"
		var trim := Color("#685c47")
		facade_patch(faces,origin,axis,w+0.12,h+0.13,trim)
		var inset := origin+normal*0.012+Vector3.UP*0.06
		facade_patch(faces,inset,axis,w-0.12,h-0.06,Color("#364847") if is_window else Color("#594c3c"))
		if is_window:
			facade_patch(faces,inset+normal*0.012,axis,0.047,h-0.06,trim)
			facade_patch(faces,inset+normal*0.014+Vector3.UP*h*0.62,axis,w-0.12,0.055,trim)
			facade_patch(faces,origin+normal*0.025-Vector3.UP*0.055,axis,w+0.20,0.09,Color("#b2ab95"))
		counts.exterior_markers+=1
	finish(faces,"RecordedFacadeOpenings",false)


func daylight_and_sea() -> void:
	var environment := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = Sky.new()
	var sky := ProceduralSkyMaterial.new()
	sky.sky_top_color = Color("#839ea3")
	sky.sky_horizon_color = Color("#cfcec2")
	env.sky.sky_material = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.72
	env.fog_enabled = true
	env.fog_light_color = Color("#a4b7b2")
	env.fog_density = 0.00056
	environment.environment = env
	add_child(environment)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40,-42,0)
	sun.light_color = DAYLIGHT
	sun.light_energy = 1.14
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 170
	add_child(sun)
	var sea := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(9200,9200)
	sea.mesh = plane
	var water := StandardMaterial3D.new()
	water.albedo_color = Color("#45696a")
	water.metallic = 0.22
	water.roughness = 0.36
	sea.material_override = water
	sea.position = Vector3(1024,-0.6,-1024)
	add_child(sea)


func material_samples() -> void:
	# Two labelled engineering samples at the edge of the initial street.
	var start: Vector3 = entry_points["S001"][0]
	var ahead: Vector3 = entry_points["S001"][1]
	var side := (ahead-start).cross(Vector3.UP).normalized()
	var marker := start+side*3.7
	var tube := MeshInstance3D.new()
	var cylinder := CylinderMesh.new()
	cylinder.height = 1.6
	cylinder.top_radius = 0.17
	cylinder.bottom_radius = 0.17
	tube.mesh = cylinder
	pump_material.shader = PUMP
	tube.material_override = pump_material
	tube.position = marker+Vector3.UP*0.8
	add_child(tube)
	var pane := MeshInstance3D.new()
	var glass := BoxMesh.new()
	glass.size = Vector3(0.45,0.65,0.13)
	pane.mesh = glass
	pane_material.shader = MINUTE
	pane_material.set_shader_parameter("held",sample_held)
	pane.material_override = pane_material
	pane.position = marker+side*0.5+Vector3.UP*1.25
	add_child(pane)


func _ready() -> void:
	var f := FileAccess.open("res://city_geometry.json",FileAccess.READ)
	if f==null:
		push_error("Отсутствует city_geometry.json. Запустите prepare.py в папке проекта.")
		return
	var city = JSON.parse_string(f.get_as_text())
	streets_from(city.streets)
	terrain_from_points()
	buildings_from(city.buildings)
	facade_markers(city.openings)
	daylight_and_sea()
	material_samples()
	admission.configure_census(city.census_ids)
	admission.reserve_group("entry",["player"],"S001")
	admission.commit_exit("entry")
	walker.spawn = entry_points["S001"][0]+Vector3.UP*0.25
	walker.look_target = entry_points["S001"][1]
	add_child(walker)
	var overlay := CanvasLayer.new()
	var panel := PanelContainer.new()
	panel.position = Vector2(15,12)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	status_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(status_label)
	overlay.add_child(panel)
	add_child(overlay)
	update_label("S001")


func update_label(id: String) -> void:
	status_label.text = "%s · точка старта\nWASD / стрелки — идти · Shift — бег · щелчок — обзор мышью · Esc — курсор\n1 — набережная · 2 — Дворцовая дорога · M — удержать образец стекла · F2 — стенд допуска" % entry_points[id][2]


func _process(delta: float) -> void:
	phase_seconds = fmod(phase_seconds+delta,96.0)
	minute_seconds += delta
	pane_material.set_shader_parameter("phase_seconds",minute_seconds)
	pump_material.set_shader_parameter("phase_seconds",phase_seconds)


func _unhandled_key_input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed or event.echo or not walker.is_inside_tree():
		return
	match event.physical_keycode:
		KEY_1,KEY_2:
			var id := "S001" if event.physical_keycode==KEY_1 else "S009"
			walker.spawn = entry_points[id][0]+Vector3.UP*0.25
			walker.look_target = entry_points[id][1]
			walker.reset()
			admission.move_to_street("player","entry",id)
			update_label(id)
		KEY_M:
			sample_held = not sample_held
			pane_material.set_shader_parameter("held",sample_held)
			pane_material.set_shader_parameter("frozen_phase",minute_seconds)
		KEY_F2:
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
			get_tree().change_scene_to_file("res://stand.tscn")


func _exit_tree() -> void:
	# Detach procedural meshes before the renderer frees their resources.
	for item in find_children("*","MeshInstance3D",true,false):
		item.mesh = null
