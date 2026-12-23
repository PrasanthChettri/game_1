class_name Speech
extends RefCounted
## The timing of a punch dialogue: when each word lands, and when the room is flattened.


class Word:
	var text: String
	var at: float                     # seconds from the start
	var big: bool                     # written in capitals: slammed


var line: String
var t := 0.0
var words: Array[Word] = []
var fires: float


func _init(what: String) -> void:
	line = what
	var at := 0.6
	for text in line.split(" ", false):
		var word := Word.new()
		word.text = text
		word.big = _shouted(text)
		at += 0.16 if word.big else 0.0
		word.at = at
		words.append(word)
		at += 0.42 if word.big else 0.17
		if text[-1] in ".?!":
			at += 0.28
	fires = at + 0.35


static func _shouted(text: String) -> bool:
	var letters := 0
	for c in text:
		if c.to_upper() != c.to_lower():
			letters += 1
	return letters > 1 and text == text.to_upper()


## Move on; returns the words that landed just now.
func step(dt: float) -> Array[Word]:
	var before := t
	t += dt
	return words.filter(func(w): return before < w.at and w.at <= t)


func over() -> bool:
	return t >= fires
