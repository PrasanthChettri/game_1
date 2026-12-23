extends Control
## One line in every bundled font. The Indian scripts must join up, not fall apart into separate letters.

const LINES := [["Anton-Regular", "INTERVAL  DISHKYAOUN!  0123"], ["Oswald", "HOT P  BUDGET REMAINING: \u20b912"],
	["LibreBaskerville", "Gravity asked my permission today."], ["LibreBaskerville-Italic", "She had not already ate."],
	["NotoSansTamil", "\u0b87\u0b9f\u0bc8\u0bb5\u0bc7\u0bb3\u0bc8"], ["NotoSansTelugu", "\u0c35\u0c3f\u0c30\u0c3e\u0c2e\u0c02"],
	["NotoSansMalayalam", "\u0d07\u0d1f\u0d35\u0d47\u0d33"], ["NotoSansKannada", "\u0cae\u0ca7\u0ccd\u0caf\u0c82\u0ca4\u0cb0"]]

var _fonts := LINES.map(func(line): return load("res://assets/fonts/%s.ttf" % line[0]))      # drawn letters vanish with their font


func _draw() -> void:
	for i in LINES.size():
		var font: Font = _fonts[i]
		for c: String in LINES[i][1]:
			if not font.has_char(c.unicode_at(0)):
				printerr("ERROR: %s has no %s" % [LINES[i][0], c])
		draw_string(font, Vector2(60, 80 + i * 82), LINES[i][1], HORIZONTAL_ALIGNMENT_LEFT, -1, 52)
