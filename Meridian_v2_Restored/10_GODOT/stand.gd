extends MarginContainer

const Admission = preload("res://outdoor_admission.gd")
var gate := Admission.new()
var detail := Label.new()
var stage := 0
var ticket := 1
var actions := ["Зарезервировать два места у двери", "Выйти вдвоём на Морскую набережную",
	"Перейти взрослому на Дворцовую дорогу", "Войти взрослому в дом", "Войти ребёнку в дом"]


func _ready() -> void:
	gate.configure_census(["взрослый", "ребёнок"])
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 14)
	add_child(box)
	var title := Label.new()
	title.text = "Меридиан · двое выходят из дома"
	title.add_theme_font_size_override("font_size", 26)
	box.add_child(title)
	box.add_child(detail)
	var next := Button.new()
	next.text = actions[0]
	next.pressed.connect(func(): _advance(next))
	box.add_child(next)
	var back := Button.new()
	back.text = "Вернуться в город"
	back.pressed.connect(func(): get_tree().change_scene_to_file("res://city.tscn"))
	box.add_child(back)
	_refresh()


func _advance(button: Button) -> void:
	var token := str(ticket)
	match stage:
		0: gate.reserve_group(token, ["взрослый", "ребёнок"], "S001")
		1: gate.commit_exit(token)
		2: gate.move_to_street("взрослый", token, "S009")
		3: gate.arrive_indoors("взрослый", token)
		4: gate.arrive_indoors("ребёнок", token)
	stage = (stage + 1) % actions.size()
	if stage == 0:
		ticket += 1
	button.text = actions[stage]
	_refresh()


func _refresh() -> void:
	var value := gate.counts()
	var rows := PackedStringArray(["Жители %d / 440     Остальные %d / 60     Всего %d / 500" % [value.residents, value.special, value.total],
		"Из них ожидают у двери: %d" % value.pending, ""])
	for id in ["взрослый", "ребёнок"]:
		var place := gate.location(id)
		var status := "дома"
		if not place.is_empty():
			status = "ожидает у двери" if place.state == Admission.RESERVED else str({"S001":"Морская набережная", "S009":"Дворцовая дорога"}[place.street])
		rows.append("%s — %s" % [id.capitalize(), status])
	detail.text = "\n".join(rows)
