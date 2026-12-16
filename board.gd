class_name BoardControl
extends Control

signal character_changed(character: String, is_black: bool)
signal hover_changed(character: String, is_black: bool)
signal turn_changed(is_black: bool)
signal explanation_scroll_requested(direction: int)
signal explanation_pan_requested(delta: float)

const BOARD_SIZE := 19
const MARGIN := 30.0
const GRID_LINE_WIDTH := 1.5
const STAR_POINTS := [
	Vector2i(3, 3), Vector2i(3, 9), Vector2i(3, 15),
	Vector2i(9, 3), Vector2i(9, 9), Vector2i(9, 15),
	Vector2i(15, 3), Vector2i(15, 9), Vector2i(15, 15),
]

var cell_size := 0.0
var is_black_turn := true
var next_character := ""
var stones: Dictionary = {}
var history: Array[Vector2i] = []
var hover_position: Vector2i = Vector2i(-1, -1)
var characters: Array[String] = []
var place_sound: AudioStream
var stone_font: FontVariation

@onready var board_texture := load("res://Assets/images/shinkaya3.jpg") as Texture2D


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	var system_font := SystemFont.new()
	system_font.font_names = PackedStringArray([
		"PingFang SC", "Hiragino Sans GB", "Microsoft YaHei UI", "Noto Sans CJK SC",
	])
	system_font.font_weight = 600
	stone_font = FontVariation.new()
	stone_font.base_font = system_font
	stone_font.variation_embolden = 0.4
	_load_characters()
	_load_sound()
	randomize()
	reset()


func _load_characters() -> void:
	var file := FileAccess.open("res://Assets/symbol.txt", FileAccess.READ)
	if file:
		while not file.eof_reached():
			var character := file.get_line().strip_edges()
			if character != "":
				characters.append(character)


func _load_sound() -> void:
	place_sound = load("res://Assets/sounds/place.mp3")


func random_character() -> String:
	if characters.is_empty():
		return "棋"
	return characters[randi() % characters.size()]


func reset() -> void:
	stones.clear()
	history.clear()
	hover_position = Vector2i(-1, -1)
	is_black_turn = true
	next_character = random_character()
	character_changed.emit(next_character, true)
	turn_changed.emit(true)
	queue_redraw()


func undo() -> void:
	if history.is_empty():
		return
	var position: Vector2i = history.pop_back()
	stones.erase(position)
	is_black_turn = not is_black_turn
	next_character = random_character()
	character_changed.emit(next_character, is_black_turn)
	turn_changed.emit(is_black_turn)
	queue_redraw()


func replace_next_character() -> void:
	next_character = random_character()
	character_changed.emit(next_character, is_black_turn)


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		var position := pos_to_rc(event.position)
		if position == hover_position:
			return
		hover_position = position
		if position == Vector2i(-1, -1):
			hover_changed.emit("", true)
		elif stones.has(position):
			var stone: Dictionary = stones[position]
			hover_changed.emit(String(stone.character), bool(stone.is_black))
		else:
			hover_changed.emit("", true)
		queue_redraw()
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP or event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			var position := pos_to_rc(event.position)
			if stones.has(position):
				if position != hover_position:
					hover_position = position
					var stone: Dictionary = stones[position]
					hover_changed.emit(String(stone.character), bool(stone.is_black))
				var direction := -1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1
				explanation_scroll_requested.emit(direction)
				accept_event()
		elif event.button_index == MOUSE_BUTTON_RIGHT:
			undo()
		elif event.button_index == MOUSE_BUTTON_LEFT:
			var position := pos_to_rc(event.position)
			if position == Vector2i(-1, -1) or stones.has(position):
				return
			stones[position] = {"is_black": is_black_turn, "character": next_character}
			history.append(position)
			_play_place_sound()
			is_black_turn = not is_black_turn
			next_character = random_character()
			character_changed.emit(next_character, is_black_turn)
			turn_changed.emit(is_black_turn)
			queue_redraw()
	elif event is InputEventPanGesture:
		var position := pos_to_rc(event.position)
		if stones.has(position) and not is_zero_approx(event.delta.y):
			if position != hover_position:
				hover_position = position
				var stone: Dictionary = stones[position]
				hover_changed.emit(String(stone.character), bool(stone.is_black))
			explanation_pan_requested.emit(event.delta.y)
			accept_event()


func _unhandled_key_input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed:
		return

	var direction := 0
	if event.keycode == KEY_UP:
		direction = -1
	elif event.keycode == KEY_DOWN:
		direction = 1
	if direction == 0:
		return

	var position := pos_to_rc(get_local_mouse_position())
	if not stones.has(position):
		return

	var stone: Dictionary = stones[position]
	hover_position = position
	hover_changed.emit(String(stone.character), bool(stone.is_black))
	explanation_scroll_requested.emit(direction)
	get_viewport().set_input_as_handled()


func _notification(what: int) -> void:
	if what == NOTIFICATION_MOUSE_EXIT:
		hover_position = Vector2i(-1, -1)
		hover_changed.emit("", true)
		queue_redraw()


func pos_to_rc(position: Vector2) -> Vector2i:
	var board_size: float = min(self.size.x, self.size.y) - MARGIN * 2.0
	cell_size = board_size / float(BOARD_SIZE - 1)
	var left := board_left()
	var top := board_top()
	var grid_size := (BOARD_SIZE - 1) * cell_size
	if position.x < left - cell_size * 0.5 or position.x > left + grid_size + cell_size * 0.5:
		return Vector2i(-1, -1)
	if position.y < top - cell_size * 0.5 or position.y > top + grid_size + cell_size * 0.5:
		return Vector2i(-1, -1)
	var column := roundi((position.x - left) / cell_size)
	var row := roundi((position.y - top) / cell_size)
	if row < 0 or row >= BOARD_SIZE or column < 0 or column >= BOARD_SIZE:
		return Vector2i(-1, -1)
	var px := left + column * cell_size
	var py := top + row * cell_size
	if abs(position.x - px) > cell_size * 0.45 or abs(position.y - py) > cell_size * 0.45:
		return Vector2i(-1, -1)
	return Vector2i(row, column)


func rc_to_position(row: int, column: int) -> Vector2:
	return Vector2(
		roundf(board_left() + column * cell_size),
		roundf(board_top() + row * cell_size)
	)


func board_left() -> float:
	return MARGIN


func board_top() -> float:
	var board_side := minf(size.x, size.y)
	return MARGIN + maxf(0.0, (size.y - board_side) * 0.5)


func _draw() -> void:
	var board_width: float = min(size.x, size.y) - MARGIN * 2.0
	cell_size = board_width / float(BOARD_SIZE - 1)
	var left := board_left()
	var top := board_top()
	var right := left + (BOARD_SIZE - 1) * cell_size
	var bottom := top + (BOARD_SIZE - 1) * cell_size

	var board_rect := Rect2(left - 14.0, top - 14.0,
		(BOARD_SIZE - 1) * cell_size + 28.0,
		(BOARD_SIZE - 1) * cell_size + 28.0)
	if board_texture:
		draw_texture_rect(board_texture, board_rect, false, Color(1.15, 0.94, 0.62))
	draw_rect(board_rect, Color(0.48, 0.36, 0.11, 0.0))
	draw_rect(board_rect, Color("#7b5b1c"), false, 10.0)

	var grid_color := Color("#2e2e2e")
	for i in BOARD_SIZE:
		var y := roundf(top + i * cell_size)
		draw_line(Vector2(left, y), Vector2(right, y), grid_color,
			GRID_LINE_WIDTH, true)
	for i in BOARD_SIZE:
		var x := roundf(left + i * cell_size)
		draw_line(Vector2(x, top), Vector2(x, bottom), grid_color,
			GRID_LINE_WIDTH, true)

	for point in STAR_POINTS:
		var star_position := rc_to_position(point.x, point.y)
		draw_circle(star_position, 3.8, Color("#444444"))

	for position in stones:
		var stone: Dictionary = stones[position]
		_draw_stone(position.x, position.y, bool(stone.is_black), String(stone.character))

func _draw_stone(row: int, column: int, is_black: bool, character: String) -> void:
	var position := rc_to_position(row, column)
	var radius := cell_size * 0.44

	draw_circle(position + Vector2(1.8, 2.6), radius * 1.015,
		Color(0, 0, 0, 0.10))
	draw_circle(position + Vector2(2.4, 3.4), radius,
		Color(0, 0, 0, 0.24))

	var stone_color := Color("#303030") if is_black else Color("#ff0000")
	var edge_color := Color("#090909") if is_black else Color("#a90020")
	draw_circle(position, radius, edge_color)
	draw_circle(position - Vector2(0.15, 0.15), radius - 0.8, stone_color)

	if character != "":
		var font := stone_font
		var font_size := maxi(10, int(radius))
		var text_width := font.get_string_size(character, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
		var baseline := position.y + (font.get_ascent(font_size) - font.get_descent(font_size)) * 0.5
		var text_position := Vector2(position.x - text_width * 0.5, baseline)
		var text_color := Color("#ffffff")
		var outline_color := Color("#090909", 0.72) if is_black else Color("#9e001f", 0.65)
		draw_string_outline(font, text_position, character,
			HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, 1,
			outline_color)
		draw_string(font, text_position, character,
			HORIZONTAL_ALIGNMENT_LEFT, -1, font_size,
			text_color)


func _play_place_sound() -> void:
	if place_sound == null:
		return
	var player := AudioStreamPlayer.new()
	player.stream = place_sound
	add_child(player)
	player.finished.connect(player.queue_free)
	player.play()
