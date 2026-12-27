extends Node3D
## A creature snapped together from parts of different animals, animated as a flip book.
##
##     animal.build({"head": "chicken", "neck": "corgi", "body": "corgi",
##             "front_legs": "corgi", "back_legs": "corgi", "tail": "chicken"})
##
## front_legs "chicken" is a wing; "chicken:back_legs" puts chicken legs at the front.
## A second argument dresses it: {"item": "hoodie", "style": "up", "look": "shell"}. The look "painted" lays the cloth
## over the skin's paint; "shell" wears it as a layer of its own.
##
## Shapes and numbers come from blender_wip/flipbook_kit (export_godot.py). This mirrors build() in mix.py.

const SLOTS: Array[String] = ["head", "neck", "body", "front_legs", "back_legs", "tail"]
const PARTS := "res://entities/animals/parts/"
const SHEETS := "res://blender_wip/flipbook_kit/"
const FABRICS := "res://blender_wip/clothing_test/"
const OVERLAY := preload("res://common/shaders/texture_overlay.gdshader")
const GAME_SCALE := 0.5 ## The same scale the player scene uses for the pug.
const MAX_TILT := deg_to_rad(25.0)
const STAND := -1

@export var fps := 6.0
@export var walking := true:
	set(value):
		walking = value
		_time = 0.0
		if not _frames.is_empty():
			_show(0 if walking else STAND)

## How far the ground passes per flip-book frame, in metres.
var stride := 0.0

static var _data: Dictionary
static var _meshes: Dictionary = {}
static var _materials: Dictionary = {}
static var _clothes: Dictionary
static var _shells: Dictionary = {} # "hoodie_up/corgi/neck_thrust" -> Mesh

var _pieces: Dictionary = {} # label -> MeshInstance3D
var _frames: Dictionary = {} # frame -> {label: [mesh, transform]}
var _time := 0.0
var _shell := "" # "hoodie_up" while wearing a shell


static func data() -> Dictionary:
	if _data.is_empty():
		_data = (load(PARTS + "animals.json") as JSON).data
		for animal: String in _data.animals:
			var scene: Node = (load(PARTS + animal + ".glb") as PackedScene).instantiate()
			for node: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
				_meshes[animal + "/" + node.name] = node.mesh
			scene.free()
			_materials[animal] = _material(load(SHEETS + animal + "_sheet.png"))
		_load_clothes()
	return _data


static func _material(sheet: Texture2D) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_texture = sheet
	material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	material.cull_mode = BaseMaterial3D.CULL_DISABLED # wings, ears and tails are flat cards
	material.roughness = 1.0
	material.metallic_specular = 0.0
	return material


## The clothes there are: {item: {styles, fit: {animal: ...}, ...}}.
static func clothes() -> Dictionary:
	data()
	return _clothes


static func _load_clothes() -> void:
	_clothes = (load(PARTS + "clothes.json") as JSON).data
	for item: String in _clothes:
		var cloth: Texture2D = load(FABRICS + item + "_fabric.png")
		var cloth_material := _material(cloth)
		for style: String in _clothes[item].styles:
			var outfit := item + "_" + style
			var mask: Texture2D = load(FABRICS + item + "_mask_" + style + ".png")
			for animal: String in _clothes[item].fit:
				_materials[animal + "/" + outfit] = _painted_material(animal, _clothes[item], cloth, mask)
			var scene: Node = (load(PARTS + outfit + ".glb") as PackedScene).instantiate()
			for node: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
				var bits := node.name.split("__") # animal, shape
				for i in node.mesh.get_surface_count():
					var is_cloth := node.mesh.surface_get_material(i).resource_name == "cloth"
					node.mesh.surface_set_material(i, cloth_material if is_cloth else _materials[bits[0]])
				_shells[outfit + "/" + bits[0] + "/" + bits[1]] = node.mesh
			scene.free()


## The animal's own sheet with cloth showing wherever the mask is white. Blended as it is drawn, so no new texture is made.
static func _painted_material(animal: String, item: Dictionary, cloth: Texture2D, mask: Texture2D) -> ShaderMaterial:
	var fit: Dictionary = item.fit[animal]
	var sheet: Texture2D = _materials[animal].albedo_texture
	var to_uv := func(area: String) -> Vector4:
		var rect: Array = item.areas[area]
		return Vector4(rect[0], rect[1], rect[2], rect[3]) / sheet.get_width()
	var skip := [Vector4(), Vector4(), Vector4(), Vector4()]
	for i in fit.skip.size():
		skip[i] = to_uv.call(fit.skip[i])
	var material := ShaderMaterial.new()
	material.shader = OVERLAY
	material.set_shader_parameter("base_texture", sheet)
	material.set_shader_parameter("overlay_texture", cloth)
	material.set_shader_parameter("overlay_mask", mask)
	material.set_shader_parameter("stretch_area", to_uv.call("body")) # slides the hem to this animal's waist
	material.set_shader_parameter("stretch_from", fit.waist)
	material.set_shader_parameter("stretch_to", item.hem)
	material.set_shader_parameter("skip_areas", skip)
	return material


## Everything that fits in a slot, as {choice: label}.
static func choices(slot: String) -> Dictionary:
	var found := {}
	for animal: String in data().animals:
		var is_wing: bool = slot == "front_legs" and not data().leg.has("front_legs." + animal)
		found[animal] = animal.capitalize() + (" wings" if is_wing else "")
		if is_wing:
			found[animal + ":back_legs"] = animal.capitalize() + " legs"
	return found


func build(pick: Dictionary, outfit := {}) -> void:
	data()
	var worn: String = outfit.item + "_" + outfit.style if outfit else ""
	_shell = worn if outfit and outfit.look == "shell" else ""
	for piece: MeshInstance3D in _pieces.values():
		piece.queue_free()
	_pieces.clear()
	_frames.clear()
	for frame in range(STAND, _data.step_a.size()):
		_frames[frame] = _pose(pick, frame)
	for label: String in _frames[STAND]:
		var piece := MeshInstance3D.new()
		if not _is_shell(_frames[STAND][label][0]): # shells carry their own skin and cloth
			var animal: String = _frames[STAND][label][2]
			piece.material_override = _materials.get(animal + "/" + worn, _materials[animal]) if not _shell else _materials[animal]
		add_child(piece)
		_pieces[label] = piece
	stride = _measure_stride(pick)
	_time = 0.0
	_show(0 if walking else STAND)


func _process(delta: float) -> void:
	if not walking or _frames.is_empty():
		return
	_time += delta
	_show(int(_time * fps) % (_frames.size() - 1))


func _show(frame: int) -> void:
	for label: String in _pieces:
		_pieces[label].mesh = _frames[frame][label][0]
		_pieces[label].transform = _frames[frame][label][1]


## Works out which mesh goes where for one frame: {label: [mesh, transform, animal]}.
func _pose(pick: Dictionary, frame: int) -> Dictionary:
	var out := {}
	var is_walk := frame != STAND
	var is_stride := is_walk and frame % 2 == 0
	var body: String = pick.body
	var sockets: Dictionary = _data.body[body]
	var origin := _vec(_data.origin[body])

	var part := {} # slot -> [animal, source slot]
	for slot: String in pick:
		var bits: PackedStringArray = pick[slot].split(":")
		part[slot] = [bits[0], bits[1] if bits.size() > 1 else slot]
	var legs: Array[String] = []
	for slot: String in ["front_legs", "back_legs"]:
		if part.has(slot) and _data.leg.has(part[slot][1] + "." + part[slot][0]):
			legs.append(slot)

	# Hip position, size and length of each pair of legs
	var hip := {}
	var size := {}
	var length := {}
	for slot in legs:
		var socket: Array = sockets["only" if legs.size() == 1 else slot.get_slice("_", 0)]
		var info: Array = _data.leg[part[slot][1] + "." + part[slot][0]]
		size[slot] = _fit(socket[3], info[0])
		hip[slot] = _vec(socket) - origin - Vector3(0, info[1] * size[slot], 0)
		length[slot] = -_mesh(part[slot]).get_aabb().position.y * size[slot] * (_data.crouch if is_stride else 1.0)

	# Tip the body so front and back feet all reach the ground
	var tilt := 0.0
	if legs.size() == 2:
		var low := -MAX_TILT
		var high := MAX_TILT
		var between: Vector3 = hip.back_legs - hip.front_legs
		for i in 40:
			tilt = (low + high) / 2.0
			if (Basis(Vector3.RIGHT, tilt) * between).y < length.back_legs - length.front_legs:
				low = tilt
			else:
				high = tilt
	var turn := Basis(Vector3.RIGHT, tilt)
	var height := -_mesh(part.body).get_aabb().position.y if legs.is_empty() else -INF
	var standing := height
	for slot in legs:
		var drop: float = (turn * hip[slot]).y
		height = maxf(height, length[slot] - drop)
		standing = maxf(standing, length[slot] / (_data.crouch if is_stride else 1.0) - drop)
	var base := Transform3D(turn, Vector3(0, height, 0))

	# Everything but the legs rocks with the body
	var planted: int = _data.side[frame] if is_walk else 0
	turn = Basis(Vector3.BACK, -deg_to_rad(_data.roll.get(body, 0.0)) * planted) * turn
	var upper := Transform3D(turn, base.origin)

	out.body = [_mesh(part.body), upper, body]
	for slot: String in ["front_legs", "back_legs"]:
		if not part.has(slot):
			continue
		for side: int in [1, -1]:
			var label := slot + ("_l" if side > 0 else "_r")
			if slot in legs:
				var at: Vector3 = hip[slot]
				var tall: float = (base * at).y / length[slot]
				var steps: Array = _data.step_a if (slot == "back_legs") == (side > 0) else _data.step_b
				var pose: String = steps[frame] if is_walk else ""
				out[label] = [_mesh(part[slot], pose), _place(base, at, size[slot], Basis(), side, tall), part[slot][0]]
			else:
				var flap := deg_to_rad(_data.flap[frame]) * side if is_walk else 0.0
				var k := _fit(sockets.wing[3], 0.46)
				out[label] = [_mesh(part[slot]), _place(upper, _vec(sockets.wing) - origin, k, turn * Basis(Vector3.BACK, flap), side), part[slot][0]]
	if part.has("tail"):
		var sway := deg_to_rad(_data.sway[frame]) if is_walk else 0.0
		var root := _vec(sockets.tail) - origin
		var lift := _tail_lift(_mesh(part.tail), standing + (Basis(Vector3.RIGHT, tilt) * root).y, tilt)
		out.tail = [_mesh(part.tail), _place(upper, root, 1.0, turn * Basis(Vector3.RIGHT, lift) * Basis(Vector3.UP, sway)), part.tail[0]]

	# Neck and head. The head's animal decides how they move
	var neck: String = part.neck[0]
	var head: String = part.head[0]
	var neck_size := _fit(sockets.neck[3], _data.body[neck].neck[3])
	var top := _vec(_data.head[neck]) - _vec(_data.body[neck].neck)
	var lean := tilt * 0.4
	var stretch := 1.0
	var neck_pose := ""
	var head_turn := Basis()
	var style: Dictionary = _data.head_style[head]
	if is_walk and style.has("sway"): # a pendulum: highest over the planted foot, dipping through the middle
		if planted == 0:
			stretch -= style.dip / (top.y * neck_size)
		neck_pose = ["right", "", "left"][planted + 1]
		top.x += style.sway * planted
		head_turn = Basis(Vector3.BACK, -deg_to_rad(style.tilt) * planted)
	elif is_walk and style.has("thrust"):
		var thrust: Array = style.thrust
		neck_pose = "thrust" if is_stride else "tuck"
		stretch += (standing - height) / (top.y * neck_size) # cancels the body's bob, so the head stays level
		top.z += thrust[0] if is_stride else -thrust[1]
	elif is_walk:
		lean += deg_to_rad(_data.nod[frame])
	var neck_at := _place(upper, _vec(sockets.neck) - origin, neck_size, Basis(Vector3.RIGHT, lean), 1, stretch)
	out.neck = [_mesh(part.neck, neck_pose), neck_at, neck]
	var head_size := _fit(_data.head[neck][3] * neck_size, _data.head[head][3])
	out.head = [_mesh(part.head), Transform3D(head_turn * Basis.from_scale(Vector3.ONE * head_size), neck_at * top), head]

	for label: String in out:
		out[label][1] = Transform3D(Basis.from_scale(Vector3.ONE * GAME_SCALE), Vector3.ZERO) * out[label][1]
	return out


## How far to raise a tail whose root is this high, so its tip clears the ground.
static func _tail_lift(mesh: Mesh, root: float, tilt: float) -> float:
	var points := mesh.get_faces()
	var clears := func(angle: float) -> bool:
		var turn := Basis(Vector3.RIGHT, angle)
		for v in points:
			if root + (turn * v).y < _data.tail_clearance:
				return false
		return true
	if clears.call(tilt):
		return 0.0
	var low := 0.0
	var high := deg_to_rad(120.0)
	for i in 20:
		var angle := (low + high) / 2.0
		if clears.call(tilt + angle):
			high = angle
		else:
			low = angle
	return high


func _measure_stride(pick: Dictionary) -> float:
	var label := "back_legs_l"
	if not _frames[STAND].has(label) or not _data.leg.has("back_legs." + pick.back_legs):
		return 0.0
	var ahead: Array = _frames[0][label]
	var behind: Array = _frames[2][label]
	return absf(_foot(ahead) - _foot(behind)) / 2.0


func _foot(piece: Array) -> float:
	var total := 0.0
	var count := 0
	var floor_y: float = piece[0].get_aabb().position.y
	for v: Vector3 in piece[0].get_faces():
		if v.y < floor_y + 0.12:
			total += (piece[1] * v).z
			count += 1
	return total / count


static func _place(base: Transform3D, at: Vector3, k: float, turn: Basis, side := 1, tall := 1.0) -> Transform3D:
	at.x *= side
	return Transform3D(turn * Basis.from_scale(Vector3(k * side, k * tall, k)), base * at)


func _mesh(source: Array, pose := "") -> Mesh:
	var shape: String = source[0] + "/" + source[1] + ("_" + pose if pose else "")
	return _shells.get(_shell + "/" + shape, _meshes[shape])


static func _is_shell(mesh: Mesh) -> bool:
	return mesh in _shells.values()


static func _fit(space: float, made_for: float) -> float:
	return clampf(pow(space / made_for, 0.8), 0.75, 1.35)


## Blender (z up, facing -y) to Godot (y up, facing +z, like the pug).
static func _vec(v: Array) -> Vector3:
	return Vector3(v[0], v[2], -v[1])
