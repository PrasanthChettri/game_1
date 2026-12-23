"""Title, certificate, entry, talk, interval, retake and pause: every one can be got through, and read."""
import math
import time

import pytest

from mass import audio, script, ui
from mass.actions import NOTHING, Actions
from mass.app import Game
from mass.cast import MUSIC, SOUNDS
from mass.cinema import entry, interval, parts, talk, title
from mass.cinema.entry import Entry
from mass.cinema.interval import Interval, Retake
from mass.cinema.pause import Pause
from mass.cinema.talk import Block, Options, Talk
from mass.cinema.title import Certificate, Title, loading
from mass.scene import DT, SIZE, Hero, Scene


class Behind(Scene):
    """A live scene that a Talk or a Pause covers. It must never be updated by them."""

    def __init__(self):
        self.updates = 0

    def update(self, actions, dt):
        self.updates += 1

    def draw(self, screen):
        screen.fill((90, 120, 100))


END = Behind()
TALKS = {"briefing": script.BRIEFING, "jeeps": script.JEEPS_DONE, "boss": script.BOSS_INTRO, "rage": script.BOSS_RAGE,
         "call": script.INTERVAL_CALL}
SCENES = {
    "title": lambda: Title(lambda: END), "certificate": lambda: Certificate(lambda: END), "entry": lambda: Entry(lambda: END),
    "interval": lambda: Interval(Hero(), lambda: END, lambda: None), "retake": lambda: Retake(3, lambda: END),
    "pause": lambda: Pause(END), **{name: (lambda lines=lines: Talk(lines, Behind(), lambda: END)) for name, lines in TALKS.items()},
}


def press(*names):
    return Actions(frozenset(names), frozenset(names))


def wait(scene, seconds):
    for _ in range(round(seconds * 60)):
        nxt = scene.update(NOTHING, DT)
        if nxt is not None:
            return nxt


def all_lines(items):
    for item in items:
        if isinstance(item, script.Choice):
            for words, answer in item.options:
                yield script.Line("velu", words)
                yield from answer
        else:
            yield item


@pytest.fixture(autouse=True)
def heard(monkeypatch):
    """Everything asked of the sound system must be something the contract has."""
    names = []

    def play(name, volume=1.0, pan=0.0):
        assert name in SOUNDS, name
        names.append(name)

    def music(name, fade_ms=500):
        assert name is None or name in MUSIC, name
    monkeypatch.setattr(audio, "play", play)
    monkeypatch.setattr(audio, "music", music)
    return names


# -- getting through ------------------------------------------------------------------
@pytest.mark.parametrize("name", SCENES)
@pytest.mark.parametrize("gap", (3, 40))
def test_confirm_alone_gets_through(name, gap):
    scene = SCENES[name]()
    scene.enter()
    for tick in range(gap * 200):
        nxt = scene.update(press("confirm") if tick % gap == gap - 1 else NOTHING, DT)
        if nxt is not None:
            break
    assert nxt is END


@pytest.mark.parametrize("name", SCENES)
def test_every_scene_draws_at_every_moment(name, screen):
    scene = SCENES[name]()
    scene.enter()
    scene.draw(screen)                                    # drawn before its first update, as the loop does
    for tick in range(5000):
        nxt = scene.update(press("confirm") if tick % 71 == 70 else NOTHING, DT)
        if nxt is not None:
            return
        if tick % 9 == 0:
            scene.draw(screen)
    pytest.fail("never ended")


def test_certificate_goes_by_itself_and_a_talk_does_not():
    assert wait(Certificate(lambda: END), 12) is END
    assert wait(Talk(script.JEEPS_DONE, Behind(), lambda: END), 60) is None


def test_quit_is_on_every_menu():
    for scene, last in ((Title(None), 2), (Pause(END), 3), (Interval(Hero(), None, None), 2)):
        scene.t = 60.0
        with pytest.raises(SystemExit):
            for _ in range(last):
                scene.update(press("down"), DT)
            assert scene.menu.at == last
            scene.update(press("confirm"), DT)


def test_interval_counts_first_then_offers_both_ways_on():
    for picks, want in ((0, "streets"), (1, "again")):
        scene = Interval(Hero(), lambda: "streets", lambda: "again")
        assert scene.update(press("confirm"), DT) is None and scene.ready
        for _ in range(picks):
            scene.update(press("down"), DT)
        assert scene.update(press("confirm"), DT) == want


def test_controls_pages_open_and_close(screen):
    for scene in (Title(lambda: END), Pause(END)):
        scene.update(press("down"), DT)
        scene.update(press("confirm"), DT)
        scene.draw(screen)
        assert scene.reading is not None and scene.reading is not False
        assert scene.update(press("pause"), DT) is None    # backs out of the page, not of the menu
        assert not scene.reading


# -- the entry ---------------------------------------------------------------------------
def test_entry_waits_for_one_slap_and_nothing_else_starts_it():
    scene = Entry(lambda: END)
    order = []
    for tick in range(60 * 60):
        if not order or order[-1] != scene.at:
            order.append(scene.at)
        if scene.beat.kind == "street":
            break
        assert scene.update(press("light") if tick % 20 == 0 else NOTHING, DT) is None
    assert order == list(range(len(order)))                # no beat was missed
    before = scene.at
    assert wait(scene, 30) is None and scene.at == before
    scene.update(press("light"), DT)
    assert scene.beat.kind == "slap"
    assert wait(scene, 12) is END


def test_entry_is_the_right_length():
    fixed = sum(b.seconds for b in entry.BEATS if b.seconds < math.inf)
    assert 30 <= fixed <= 41


def test_one_press_moves_the_entry_on_by_one_beat():
    scene = Entry(lambda: END)
    for want in range(1, len(entry.BEATS)):
        scene.update(press("confirm"), DT)
        assert scene.at == want
        scene.update(NOTHING, DT)


def test_holding_confirm_skips_a_cinematic():
    held = Actions(frozenset({"confirm"}))
    scene = Entry(lambda: END)
    assert all(scene.update(held, DT) is None for _ in range(90))      # held since before it began: not a skip
    scene = Entry(lambda: END)
    scene.update(press("confirm"), DT)
    assert any(scene.update(held, DT) is END for _ in range(62))


# -- talking --------------------------------------------------------------------------------
@pytest.mark.parametrize("name", TALKS)
def test_one_press_never_skips_a_line(name):
    scene = Talk(TALKS[name], Behind(), lambda: END)
    scene.update(NOTHING, DT)
    for _ in range(300):
        at, typing, own = scene.at, scene.typing, scene.at == scene.own
        nxt = scene.update(press("confirm"), DT)
        if nxt is END:
            assert at == len(scene.lines) - 1 and not typing
            return
        if typing:
            assert scene.at == at and not scene.typing     # it only finished the words
        elif scene.options is None and not own and at != scene.own:
            assert scene.at in (at + 1, at)
        assert scene.at <= at + 1
        scene.update(NOTHING, DT)
    pytest.fail("never ended")


@pytest.mark.parametrize("by_number", (False, True))
@pytest.mark.parametrize("i", range(3))
def test_every_answer_in_the_briefing_works(i, by_number):
    scene = Talk(script.BRIEFING, Behind(), lambda: END)
    while scene.options is None:
        scene.update(press("confirm"), DT)
        scene.update(NOTHING, DT)
    choice = scene.item
    if by_number:
        scene.update(press(("one", "two", "three")[i]), DT)
    else:
        for _ in range(i):
            scene.update(press("down"), DT)
        scene.update(press("confirm"), DT)
    words, answer = choice.options[i]
    assert scene.item.text == words and scene.options is None
    assert tuple(scene.lines[scene.at + 1:scene.at + 1 + len(answer)]) == answer
    for _ in range(400):
        nxt = scene.update(press("confirm"), DT) or scene.update(NOTHING, DT)
        if nxt:
            break
    assert nxt is END
    everything = [x for x in scene.lines if isinstance(x, script.Line)]
    assert len(scene.said) == len(everything)              # every line made it into the column


def test_holding_confirm_in_a_talk_stops_at_the_choice():
    scene = Talk(script.BRIEFING, Behind(), lambda: END)
    held = Actions(frozenset({"confirm"}))
    scene.update(press("confirm"), DT)
    for _ in range(200):
        assert scene.update(held, DT) is None
    assert scene.options is not None
    scene.update(press("one"), DT)
    scene.update(press("confirm"), DT)
    assert any(scene.update(held, DT) is END for _ in range(70))


def test_flashback_comes_and_goes_even_when_hurried(screen):
    scene = Talk(script.BRIEFING, Behind(), lambda: END)
    seen = {}
    while scene.update(press("confirm"), DT) is None:
        if isinstance(scene.item, script.Line):
            seen[scene.item.text] = scene.place
        scene.draw(screen)
    where = {line.cue: seen[line.text] for line in script.BRIEFING if isinstance(line, script.Line)}
    assert where["flashback"] == "flashback" and where["back"] is None
    assert seen["She had not already ate."] == "flashback"
    assert "phone" not in where


def test_the_twin_stays_a_secret_until_he_says_so(screen):
    scene = Talk(script.INTERVAL_CALL, Behind(), lambda: END)
    scene.update(NOTHING, DT)
    nxt = None
    while nxt is None:
        faces = [f for f in scene.stage if f]
        if scene.item.who == "unknown":
            assert ("face_twin", "") not in faces
        if scene.item.who == "twin":
            assert faces == [("face_twin", "")] and scene.place == "twin"
        scene.draw(screen)
        nxt = scene.update(press("confirm"), DT)


def test_three_zooms_each_with_thunder(heard):
    scene = Talk((script.Line("velu", "DRY?", cue="zoom"),), Behind(), lambda: END)
    wait(scene, 2)
    assert heard.count("thunder") == 3


def test_what_is_behind_is_drawn_but_never_updated(screen):
    for cover in (lambda b: Talk(script.BOSS_RAGE, b, lambda: b), Pause):
        behind = Behind()
        scene = cover(behind)
        for _ in range(30):
            scene.update(NOTHING, DT)
            scene.draw(screen)
        assert behind.updates == 0


def test_pause_returns_to_the_scene_it_covered(screen):
    for leave in ("pause", "confirm"):
        scene = Talk(script.BRIEFING, Behind(), lambda: END)
        game = Game(scene)
        for _ in range(30):
            game.tick(NOTHING)
        at, t = scene.at, scene.t
        game.tick(press("pause"))
        assert isinstance(game.scene, Pause)
        for _ in range(20):
            game.tick(NOTHING)
            game.scene.draw(screen)
        game.tick(press(leave))
        assert game.scene is scene and (scene.at, scene.t) == (at, t)


# -- reading ---------------------------------------------------------------------------------
@pytest.mark.parametrize("name", TALKS)
def test_talk_fits_its_column(name):
    items, high = TALKS[name], talk.FLOOR - talk.TOP
    for line in all_lines(items):
        block = Block(line)
        assert block.size[0] <= talk.TEXT_W, line.text
        assert ui.font("bold", 19).size(script.WHO[line.who].name)[0] <= talk.TEXT_W
        assert block.height <= high / 2, line.text
        assert block.letters(block.length) == len(" ".join(block.rows))
    for before, item in zip(items, items[1:]):
        if isinstance(item, script.Choice):
            options = Options(item)
            assert options.size[0] <= talk.TEXT_W
            assert options.height + Block(before).height <= high


def test_subtitles_captions_and_cards_fit():
    room = SIZE[0] - 80
    for _, words in (*script.ENTRY_BEFORE, *script.ENTRY_WIND, script.ENTRY_AFTER):
        assert ui.font("body", 27).size(words)[0] <= room, words
    assert ui.font("body", 27).get_linesize() + 30 <= entry.BAR + 4
    for _, words in script.ENTRY_REVEAL:
        assert ui.font("caps", 30).size(words)[0] <= room
    star, name, credit = script.ENTRY_CREDIT
    assert parts.headline(name, 230, ui.GOLD, ui.RED, 14).get_width() <= 640
    assert parts.headline(star, 58, ui.CREAM, (240, 190, 120), 5).get_width() <= 640
    assert ui.font("bold", 27).size(credit)[0] <= 600
    for words in script.LOADING:
        assert ui.font("italic", 27).size(words + "...")[0] <= room
    assert ui.font("caps", 17).size(script.BILLING)[0] + 60 <= SIZE[0]


def test_certificate_controls_and_menus_fit():
    faces = (("bold", 30), ("body", 27), ("body", 19), ("italic", 21), ("italic", 21))
    for words, face in zip(script.CERTIFICATE, faces):
        assert ui.font(*face).size(words)[0] <= title.PAPER[0] - 90, words
    for _, words in script.CONTROLS:
        assert ui.font("body", 23).size(words)[0] <= 620, words
    assert 168 + 49 * len(script.CONTROLS) <= 620
    assert parts.Menu(script.MENU, 38, 58).width <= 560
    assert parts.Menu(script.INTERVAL_MENU, 32, 50).width <= 420


def test_interval_and_retake_fit():
    for name, words, form in script.STAT_LINES:
        value = 9999 if name in Hero().stats else None
        assert ui.font("body", 25).size(words)[0] + ui.font("poster", 34).size(form.format(value))[0] <= 440
    f = ui.font("italic", 23)
    rows = [r for words in script.INTERVAL_NOTES for r in ui.wrap(words, f, 500)]
    assert max(f.size(r)[0] for r in rows) <= 500
    assert 292 + 29 * len(rows) + 18 * len(script.INTERVAL_NOTES) <= 512
    signs = [interval._sign(words, language, ui.GOLD) for words, language in script.INTERVAL_WORDS[1:]]
    assert sum(s.get_width() for s in signs if s) + 44 * 3 <= SIZE[0] - 40
    cut, plea, _, number = script.RETAKE
    assert parts.headline(cut, 190, ui.CREAM, ui.RED, 14).get_width() <= SIZE[0]
    assert len(ui.wrap(plea, ui.font("italic", 24), 580)) <= 2
    assert parts.headline(number.format(n=99), 104, ui.CREAM, ui.GOLD, 7).get_width() <= 600


def test_loading_at_any_share(screen):
    for share in (0, 0.01, 0.5, 0.999, 1.0, 1.2):
        loading(screen, share)


# -- speed ------------------------------------------------------------------------------------
def draw_time(make, screen, moments=60, every=36, times=3):
    """Mean processor seconds of draw(), over moments spread through a scene that is being played."""
    spent = 0.0
    for sweep in range(2):                                # the first one only fills the caches
        scene = make()
        scene.enter()
        for tick in range(moments * every):
            if scene.update(press("confirm") if tick % 150 == 149 else NOTHING, DT) is not None:
                scene = make()
            if tick % every == 0:
                began = time.process_time()
                for _ in range(times if sweep else 1):
                    scene.draw(screen)
                spent += (time.process_time() - began) * sweep
    return spent / (moments * times)


@pytest.mark.parametrize("name", SCENES)
def test_draw_is_quick(name, screen):
    took = draw_time(SCENES[name], screen)
    assert took < 0.008, f"{1000 * took:.1f} ms"
