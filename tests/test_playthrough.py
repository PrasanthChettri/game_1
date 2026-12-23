"""The one test that proves the game is wired together: a bot plays it from the title to the interval."""
from mass import story
from mass.app import Game
from tools.bot import Bot


def play(limit_seconds, stop, screen, seed=0, draw_every=40):
    game, bot, seen = Game(story.begin()), Bot(seed), []
    for tick in range(int(limit_seconds * 60)):
        name = type(game.scene).__name__
        if not seen or seen[-1] != name:
            seen.append(name)
        if name == stop:
            break
        game.tick(bot(game.scene))
        if tick % draw_every == 0:
            game.scene.draw(screen)
    return game, seen


def test_title_to_interval(screen):
    game, seen = play(900, "Interval", screen)
    assert seen[-1] == "Interval", f"got as far as {seen}"
    for name in ("Title", "Certificate", "Entry", "City", "Talk", "Brawl"):
        assert name in seen
    assert game.scene.hero.mass >= 0 and game.scene.hero.stats["takes"] >= 1
