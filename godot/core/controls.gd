extends Node
## Named actions for keyboard, mouse and gamepad, so that every reel asks for "light" and never for a key.
## Names and keys follow the pygame build's mass/actions.py.

const KEYS := {
	"up": [KEY_W, KEY_UP], "down": [KEY_S, KEY_DOWN], "left": [KEY_A], "right": [KEY_D],
	"look_left": [KEY_LEFT], "look_right": [KEY_RIGHT],
	"light": [KEY_J], "heavy": [KEY_K], "launch": [KEY_L], "special": [KEY_I, KEY_F], "dodge": [KEY_SPACE],
	"confirm": [KEY_ENTER, KEY_KP_ENTER], "pause": [KEY_ESCAPE], "full": [KEY_F11],
}
const MOUSE := {"light": MOUSE_BUTTON_LEFT, "heavy": MOUSE_BUTTON_RIGHT, "launch": MOUSE_BUTTON_MIDDLE}
const PAD := {
	"light": JOY_BUTTON_X, "heavy": JOY_BUTTON_Y, "launch": JOY_BUTTON_B, "dodge": JOY_BUTTON_A,
	"special": JOY_BUTTON_RIGHT_SHOULDER, "confirm": JOY_BUTTON_A, "pause": JOY_BUTTON_START,
}
const STICKS := {
	"up": [JOY_AXIS_LEFT_Y, -1.0], "down": [JOY_AXIS_LEFT_Y, 1.0], "left": [JOY_AXIS_LEFT_X, -1.0], "right": [JOY_AXIS_LEFT_X, 1.0],
	"look_left": [JOY_AXIS_RIGHT_X, -1.0], "look_right": [JOY_AXIS_RIGHT_X, 1.0],
}
const PAD_LABEL := {"light": "X", "heavy": "Y", "launch": "B", "dodge": "A", "special": "RB", "confirm": "A", "pause": "START"}

var pad := false                      # whether the last thing touched was a gamepad


func _init() -> void:
	for action: String in KEYS:
		InputMap.add_action(action, 0.2)
		for key: Key in KEYS[action]:
			var e := InputEventKey.new()
			e.physical_keycode = key
			InputMap.action_add_event(action, e)
	for action: String in MOUSE:
		var e := InputEventMouseButton.new()
		e.button_index = MOUSE[action]
		InputMap.action_add_event(action, e)
	for action: String in PAD:
		var e := InputEventJoypadButton.new()
		e.button_index = PAD[action]
		InputMap.action_add_event(action, e)
	for action: String in STICKS:
		var e := InputEventJoypadMotion.new()
		e.axis = STICKS[action][0]
		e.axis_value = STICKS[action][1]
		InputMap.action_add_event(action, e)


func _input(event: InputEvent) -> void:
	if event is InputEventJoypadButton or event is InputEventJoypadMotion and absf(event.axis_value) > 0.4:
		pad = true
	elif event is InputEventKey or event is InputEventMouseButton:
		pad = false
	if event.is_action_pressed("full"):
		var on := get_window().mode == Window.MODE_FULLSCREEN
		get_window().mode = Window.MODE_WINDOWED if on else Window.MODE_FULLSCREEN


## What to print on a prompt for this action, for whatever is in the player's hands.
func label(action: String) -> String:
	return PAD_LABEL[action] if pad else OS.get_keycode_string(KEYS[action][0]).to_upper()


func rumble(strength: float, seconds: float) -> void:
	if pad:
		Input.start_joy_vibration(0, strength * 0.6, strength, seconds)
