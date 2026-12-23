extends Node
## Every sound goes through here. A missing file is silence, never an error.

const VOICES := 24
const MUSIC_VOLUME := 0.55

var _shorts := {}                     # name -> AudioStream, kept: loading one in the middle of a fight drops a frame
var _voices: Array[AudioStreamPlayer] = []
var _next := 0
var _music: AudioStreamPlayer
var _playing := ""
var _duck := 1.0


func _ready() -> void:
	for sound: String in SpriteAtlas.cast().sounds:
		_shorts[sound] = _stream(sound + ".wav")
	for i in VOICES:
		_voices.append(AudioStreamPlayer.new())
		add_child(_voices[i])
	_music = AudioStreamPlayer.new()
	add_child(_music)


func _stream(file: String) -> AudioStream:
	var path := "res://assets/audio/" + file
	return load(path) if ResourceLoader.exists(path) else null


## One shot. The oldest voice gives way when all are busy.
func play(sound: String, volume := 1.0, pitch := 1.0) -> void:
	var voice := _voices[_next]
	_next = (_next + 1) % VOICES
	if not _shorts.has(sound):
		_shorts[sound] = _stream(sound + ".wav")
	voice.stream = _shorts[sound]
	voice.volume_db = linear_to_db(clampf(volume, 0.0001, 1.0))
	voice.pitch_scale = pitch
	voice.play()


## Stop everything at once, music that is still fading out included.
func hush() -> void:
	_playing = ""
	for voice: AudioStreamPlayer in find_children("*", "AudioStreamPlayer", false, false):
		voice.stop()


## Switch the background track; "" for silence. Asking for the current track does nothing.
func music(track: String, fade := 0.5) -> void:
	if track == _playing:
		return
	_playing = track
	var old := _music
	var out := create_tween()
	out.tween_property(old, "volume_db", -60.0, fade)
	out.tween_callback(old.queue_free)
	_music = AudioStreamPlayer.new()
	add_child(_music)
	if track.is_empty():
		return
	var tune := _stream("music_%s.ogg" % track) as AudioStreamOggVorbis
	if tune:
		tune.loop = true
	_music.stream = tune
	_music.volume_db = linear_to_db(MUSIC_VOLUME * _duck)
	_music.play()


## Music volume 0..1, for dialogue and freeze frames.
func duck(level: float) -> void:
	_duck = level
	_music.volume_db = linear_to_db(maxf(0.0001, MUSIC_VOLUME * level))
