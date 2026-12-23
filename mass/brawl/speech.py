"""The timing of a punch dialogue: when each word lands, and when the room is flattened."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Word:
    text: str
    at: float                        # seconds from the start
    big: bool                        # written in capitals: slammed


class Speech:
    def __init__(self, line: str):
        self.line, self.t, self.words = line, 0.0, []
        t = 0.6
        for text in line.split():
            letters = [c for c in text if c.isalpha()]
            big = len(letters) > 1 and all(c.isupper() for c in letters)
            t += 0.16 if big else 0.0
            self.words.append(Word(text, t, big))
            t += 0.42 if big else 0.17
            if text[-1] in ".?!":
                t += 0.28
        self.fires = t + 0.35

    def step(self, dt) -> list:
        """Move on; returns the words that landed just now."""
        before, self.t = self.t, self.t + dt
        return [w for w in self.words if before < w.at <= self.t]

    @property
    def over(self) -> bool:
        return self.t >= self.fires
