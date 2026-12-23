import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from mass.app import run

if __name__ == "__main__":
    try:
        run()
    except SystemExit:
        pass
