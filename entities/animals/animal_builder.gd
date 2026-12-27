extends Node3D
## Test scene: pick a part for each slot and watch the creature walk. Drag to turn, scroll to zoom.

const Animal := preload("res://entities/animals/animal.gd")

@onready var animal: Animal = $Animal
@onready var pivot: Node3D = $Pivot
@onready var camera: Camera3D = $Pivot/Camera
@onready var ground: MeshInstance3D = $Ground
@onready var rows: VBoxContainer = %Rows

var pickers: Dictionary = {}
var outfit_picker: OptionButton
var look_picker: OptionButton
var note := Label.new()
var travelled := 0.0


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	for slot in Animal.SLOTS:
		pickers[slot] = add_picker(slot.capitalize(), Animal.choices(slot))
	var outfits := {"": "None"}
	for item: String in Animal.clothes():
		for style: String in Animal.clothes()[item].styles:
			outfits[item + ":" + style] = "%s, hood %s" % [item.capitalize(), style]
	outfit_picker = add_picker("Clothes", outfits)
	look_picker = add_picker("Made as", {"shell": "Shell", "painted": "Painted"})
	note.add_theme_font_size_override("font_size", 20)
	rows.add_child(note)
	%Random.pressed.connect(randomize_parts)
	%Walk.toggled.connect(func(on: bool) -> void: animal.walking = on)
	rebuild()


func add_picker(title: String, options: Dictionary) -> OptionButton:
	var row := HBoxContainer.new()
	var label := Label.new()
	label.text = title
	label.custom_minimum_size.x = 190
	var picker := OptionButton.new()
	picker.custom_minimum_size.x = 260
	for choice: String in options:
		picker.add_item(options[choice])
		picker.set_item_metadata(-1, choice)
	picker.item_selected.connect(func(_index: int) -> void: rebuild())
	row.add_child(label)
	row.add_child(picker)
	rows.add_child(row)
	return picker


func rebuild() -> void:
	var pick := {}
	for slot: String in pickers:
		pick[slot] = pickers[slot].get_selected_metadata()
	var outfit := {}
	var bare: Array[String] = []
	var choice: String = outfit_picker.get_selected_metadata()
	if choice:
		outfit = {"item": choice.get_slice(":", 0), "style": choice.get_slice(":", 1), "look": look_picker.get_selected_metadata()}
		for source: String in pick.values():
			var from := source.get_slice(":", 0)
			if not fits(from) and not from.capitalize() in bare:
				bare.append(from.capitalize())
	look_picker.disabled = outfit.is_empty()
	note.text = "Not fitted yet: " + ", ".join(bare) if bare else ""
	animal.build(pick, outfit)


## Whether the chosen clothes have been fitted to this animal.
func fits(from: String) -> bool:
	var choice: String = outfit_picker.get_selected_metadata()
	return not choice or Animal.clothes()[choice.get_slice(":", 0)].fit.has(from)


## Shuffles the parts. While dressed, it only uses animals the clothes fit.
func randomize_parts() -> void:
	for picker: OptionButton in pickers.values():
		var options := range(picker.item_count).filter(func(i: int) -> bool: return fits(picker.get_item_metadata(i).get_slice(":", 0)))
		picker.select(options.pick_random())
	rebuild()


func _process(delta: float) -> void:
	if animal.walking:
		travelled += animal.stride * animal.fps * delta
		(ground.material_override as ShaderMaterial).set_shader_parameter("travelled", travelled)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		pivot.rotation.y -= event.relative.x * 0.006
		pivot.rotation.x = clampf(pivot.rotation.x - event.relative.y * 0.004, -1.2, 0.05)
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			camera.position.z = maxf(camera.position.z - 0.2, 1.8)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			camera.position.z = minf(camera.position.z + 0.2, 8.0)
