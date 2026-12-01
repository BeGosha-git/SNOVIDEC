extends CharacterBody3D

const WALK := 4.5
const RUN := 8.0
var camera := Camera3D.new()
var spawn := Vector3.ZERO
var look_target := Vector3.FORWARD


func _ready() -> void:
	var collision := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.30
	capsule.height = 1.76
	collision.shape = capsule
	collision.position.y = 0.88
	add_child(collision)
	camera.position.y = 1.61
	camera.far = 1850.0
	add_child(camera)
	camera.current = true
	floor_snap_length = 0.25
	floor_max_angle = deg_to_rad(58)
	reset()


func reset() -> void:
	global_position = spawn
	velocity = Vector3.ZERO
	if look_target.distance_squared_to(spawn)>0.01:
		look_at(Vector3(look_target.x,spawn.y,look_target.z))
	camera.rotation.x = 0


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		rotate_y(-event.relative.x * 0.0022)
		camera.rotation.x = clampf(camera.rotation.x-event.relative.y*0.0022, -1.42, 1.40)


func _physics_process(delta: float) -> void:
	var movement := Vector2(
		float(Input.is_physical_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT)) - float(Input.is_physical_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT)),
		float(Input.is_physical_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN)) - float(Input.is_physical_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP)))
	var heading := (global_transform.basis * Vector3(movement.x,0,movement.y)).normalized()
	var speed := RUN if Input.is_key_pressed(KEY_SHIFT) else WALK
	velocity.x = heading.x*speed
	velocity.z = heading.z*speed
	if not is_on_floor():
		velocity.y -= 14.0 * delta
	elif Input.is_key_pressed(KEY_SPACE):
		velocity.y = 4.2
	move_and_slide()
	if global_position.y < -25:
		reset()
