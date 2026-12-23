"""The brawl's space, in metres: x along the godown, y in depth (0 back, 1.6 front), z up."""
from mass.scene import SIZE

LENGTH, DEPTH = 16.0, 1.6
EDGE = 0.55                          # how near the end walls a body can get
PPM = 150                            # pixels per metre along x and z
FLOOR, LANE = 470, 130               # screen y of the back of the floor, and pixels per metre of depth
SCROLL = int(LENGTH * PPM) - SIZE[0]
GRAVITY = 8.5                        # films have less of it


def clamp(v, low, high):
    return max(low, min(high, v))


def sign(v):
    return 1 if v >= 0 else -1


def toward(v, goal, step):
    """v moved towards goal by at most step."""
    return min(goal, v + step) if goal > v else max(goal, v - step)
