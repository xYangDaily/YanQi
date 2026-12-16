extends Control

var dictionary: Dictionary = {}
var current_character := ""
var current_is_black := true
var layout_update_pending := false
var explanation_scroll_target := 0.0
var explanation_scroll_active := false
const EXPLANATION_SCROLL_SPEED := 1.5
const TRACKPAD_SCROLL_SPEED := 4.0
const SCROLL_SMOOTHING := 24.0

@onready var board: BoardControl = $Layout/Board
@onready var layout: HBoxContainer = $Layout
@onready var pad: VBoxContainer = $Layout/Pad
@onready var bottom_margin: Control = $Layout/Pad/BottomMargin
@onready var bucket_label: Label = $Layout/Pad/Bucket/Frame/StoneOutline/BucketLabel
@onready var bucket: Panel = $Layout/Pad/Bucket
@onready var bucket_frame: Panel = $Layout/Pad/Bucket/Frame
@onready var stone_outline: Panel = $Layout/Pad/Bucket/Frame/StoneOutline
@onready var undo_button: Button = $Layout/Pad/UndoButton
@onready var random_button: Button = $Layout/Pad/RandomButton
@onready var reset_button: Button = $Layout/Pad/ResetButton
@onready var preview: Panel = $Layout/Preview
@onready var preview_title: Label = $Layout/Preview/PreviewContent/Title
@onready var explanation_frame: Panel = $Layout/Preview/PreviewContent/ExplanationFrame
@onready var explanation: RichTextLabel = $Layout/Preview/PreviewContent/ExplanationFrame/Explanation


func _ready() -> void:
	set_process(false)
	_load_dictionary()
	board.character_changed.connect(_on_character_changed)
	board.hover_changed.connect(_on_hover_changed)
	board.turn_changed.connect(_on_turn_changed)
	undo_button.pressed.connect(board.undo)
	random_button.pressed.connect(board.replace_next_character)
	reset_button.pressed.connect(board.reset)
	board.explanation_scroll_requested.connect(_on_explanation_scroll)
	board.explanation_pan_requested.connect(_on_explanation_pan)
	bucket.mouse_entered.connect(_on_bucket_mouse_entered)
	bucket.mouse_exited.connect(_on_hover_empty)
	layout.resized.connect(_schedule_board_fit)
	board.resized.connect(_schedule_board_fit)
	pad.resized.connect(_schedule_board_fit)
	_style_controls()
	_update_bucket_style()
	_schedule_board_fit()


func _schedule_board_fit() -> void:
	if layout_update_pending:
		return
	layout_update_pending = true
	call_deferred("_fit_board_to_layout")


func _fit_board_to_layout() -> void:
	await get_tree().process_frame
	var spacing: float = layout.get_theme_constant("separation")
	var fixed_width := pad.custom_minimum_size.x + preview.custom_minimum_size.x \
		+ spacing * (layout.get_child_count() - 1)
	var target_width := maxf(0.0, minf(layout.size.y, layout.size.x - fixed_width))
	if not is_equal_approx(board.custom_minimum_size.x, target_width):
		board.custom_minimum_size.x = target_width
		await get_tree().process_frame
	_align_pad_bottom()
	layout_update_pending = false


func _schedule_pad_alignment() -> void:
	_schedule_board_fit()


func _align_pad_bottom() -> void:
	var board_side := minf(board.size.x, board.size.y)
	var board_bottom := board.position.y + board.board_top() \
		+ board_side - BoardControl.MARGIN * 2.0 + 14.0
	var target_margin := maxf(
		0.0,
		pad.position.y + pad.size.y - board_bottom - pad.get_theme_constant("separation")
	)
	if not is_equal_approx(bottom_margin.custom_minimum_size.y, target_margin):
		bottom_margin.custom_minimum_size.y = target_margin


func _style_controls() -> void:
	var preview_style := StyleBoxFlat.new()
	preview_style.bg_color = Color("#eeeeee")
	preview.add_theme_stylebox_override("panel", preview_style)
	preview_title.add_theme_font_size_override("font_size", 20)
	preview_title.add_theme_color_override("font_color", Color("#222222"))
	explanation.add_theme_font_size_override("normal_font_size", 14)
	explanation.add_theme_color_override("default_color", Color("#333333"))
	explanation.scroll_active = true
	explanation.mouse_filter = Control.MOUSE_FILTER_STOP
	var scroll_bar := explanation.get_v_scroll_bar()
	var scroll_track := StyleBoxFlat.new()
	scroll_track.bg_color = Color("#b8b8b8")
	scroll_track.set_corner_radius_all(4)
	scroll_track.content_margin_left = 6
	scroll_track.content_margin_right = 6
	scroll_bar.add_theme_stylebox_override("scroll", scroll_track)
	var scroll_thumb := StyleBoxFlat.new()
	scroll_thumb.bg_color = Color("#777777")
	scroll_thumb.set_corner_radius_all(4)
	scroll_thumb.content_margin_left = 6
	scroll_thumb.content_margin_right = 6
	scroll_bar.add_theme_stylebox_override("grabber", scroll_thumb)
	var scroll_thumb_highlight := scroll_thumb.duplicate() as StyleBoxFlat
	scroll_thumb_highlight.bg_color = Color("#666666")
	scroll_bar.add_theme_stylebox_override("grabber_highlight", scroll_thumb_highlight)
	var scroll_thumb_pressed := scroll_thumb.duplicate() as StyleBoxFlat
	scroll_thumb_pressed.bg_color = Color("#555555")
	scroll_bar.add_theme_stylebox_override("grabber_pressed", scroll_thumb_pressed)
	var system_font := SystemFont.new()
	system_font.font_names = PackedStringArray([
		"PingFang SC", "Hiragino Sans GB", "Microsoft YaHei UI", "Noto Sans CJK SC",
	])
	system_font.font_weight = 600
	var stone_font := FontVariation.new()
	stone_font.base_font = system_font
	stone_font.variation_embolden = 0.4
	var normal_font := FontVariation.new()
	normal_font.base_font = system_font
	normal_font.variation_embolden = 0.0
	explanation.add_theme_font_override("normal_font", normal_font)
	preview_title.add_theme_font_override("font", normal_font)
	bucket_label.add_theme_font_override("font", stone_font)

	var explanation_style := StyleBoxFlat.new()
	explanation_style.bg_color = Color("#ffffff")
	explanation_style.border_color = Color("#d0d0d0")
	explanation_style.set_border_width_all(1)
	explanation_frame.add_theme_stylebox_override("panel", explanation_style)

	for button in [undo_button, random_button, reset_button]:
		button.custom_minimum_size = Vector2(66, 32)
		button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		button.add_theme_font_size_override("font_size", 14)
		button.add_theme_font_override("font", normal_font)
		button.add_theme_color_override("font_color", Color("#f8fafc"))
		button.add_theme_color_override("font_hover_color", Color("#f8fafc"))
		button.add_theme_color_override("font_pressed_color", Color("#f8fafc"))
		button.add_theme_stylebox_override("normal", _button_style("#1f2937"))
		button.add_theme_stylebox_override("hover", _button_style("#111827"))
		button.add_theme_stylebox_override("pressed", _button_style("#0b1220"))
		button.add_theme_stylebox_override("focus", StyleBoxEmpty.new())


func _button_style(color: String) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(color)
	style.set_corner_radius_all(10)
	style.content_margin_left = 14
	style.content_margin_right = 14
	style.content_margin_top = 8
	style.content_margin_bottom = 8
	return style


func _load_dictionary() -> void:
	var file := FileAccess.open("res://Assets/dictionary.json", FileAccess.READ)
	if file:
		var json := JSON.new()
		var error := json.parse(file.get_as_text())
		if error == OK:
			var parsed: Variant = json.data
			if parsed is Dictionary:
				dictionary = parsed as Dictionary


func _on_character_changed(character: String, is_black: bool) -> void:
	current_character = character
	current_is_black = is_black
	bucket_label.text = character
	_update_bucket_style()


func _on_turn_changed(is_black: bool) -> void:
	current_is_black = is_black
	_update_bucket_style()


func _on_hover_changed(character: String, _is_black: bool) -> void:
	if character == "":
		explanation.text = "将鼠标移到棋子上看看~"
	else:
		explanation.text = _lookup(character)


func _on_bucket_mouse_entered() -> void:
	if current_character != "":
		explanation.text = _lookup(current_character)


func _on_explanation_scroll(direction: int) -> void:
	_queue_explanation_scroll(direction * 36.0)


func _on_explanation_pan(delta: float) -> void:
	_queue_explanation_scroll(delta * TRACKPAD_SCROLL_SPEED)


func _queue_explanation_scroll(delta: float) -> void:
	var scroll_bar := explanation.get_v_scroll_bar()
	if not explanation_scroll_active:
		explanation_scroll_target = scroll_bar.value
	elif (explanation_scroll_target >= scroll_bar.max_value and delta < 0.0) \
			or (explanation_scroll_target <= scroll_bar.min_value and delta > 0.0):
		explanation_scroll_target = scroll_bar.value
	explanation_scroll_target = clampf(
		explanation_scroll_target + delta * EXPLANATION_SCROLL_SPEED,
		scroll_bar.min_value,
		scroll_bar.max_value
	)
	explanation_scroll_active = true
	set_process(true)


func _process(delta: float) -> void:
	var scroll_bar := explanation.get_v_scroll_bar()
	explanation_scroll_target = clampf(
		explanation_scroll_target,
		scroll_bar.min_value,
		scroll_bar.max_value
	)
	var weight := 1.0 - exp(-SCROLL_SMOOTHING * delta)
	scroll_bar.value = lerpf(scroll_bar.value, explanation_scroll_target, weight)
	if absf(scroll_bar.value - explanation_scroll_target) < 0.5:
		scroll_bar.value = explanation_scroll_target
		explanation_scroll_active = false
		set_process(false)


func _on_hover_empty() -> void:
	explanation.text = "将鼠标移到棋子上看看~"


func _lookup(character: String) -> String:
	var text: String = str(dictionary.get(character, ""))
	if text == "":
		return "未找到：" + character
	return text


func _update_bucket_style() -> void:
	var style := StyleBoxFlat.new()
	style.bg_color = Color("#d9c29c")
	style.border_color = Color("#7b5b1c")
	style.set_border_width_all(4)
	style.set_corner_radius_all(12)
	bucket.add_theme_stylebox_override("panel", StyleBoxEmpty.new())
	bucket_frame.add_theme_stylebox_override("panel", style)
	var stone_style := StyleBoxFlat.new()
	stone_style.bg_color = Color("#303030") if current_is_black else Color("#ff0000")
	stone_style.set_corner_radius_all(29)
	stone_outline.add_theme_stylebox_override("panel", stone_style)
	bucket_label.add_theme_color_override("font_color", Color("#ffffff"))
	bucket_label.add_theme_font_size_override("font_size", 25)
