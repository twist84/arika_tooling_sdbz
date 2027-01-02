"""Reference motion evaluator; not an EE floating-point parity implementation."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class MotionSegment:
    start: int
    end: int
    points: tuple

    def __post_init__(self):
        if self.end <= self.start:
            raise ValueError("segment duration must be positive")
        if len(self.points) != 4 or any(len(p) != 3 for p in self.points):
            raise ValueError("expected four XYZ control vectors")
        if not all(math.isfinite(v) for p in self.points for v in p):
            raise ValueError("nonfinite control vector")

    def evaluate(self, time):
        if not math.isfinite(time):
            raise ValueError("nonfinite time")
        if time <= self.start:
            return tuple(self.points[0])
        if time >= self.end:
            return tuple(self.points[3])
        t = (time - self.start) / (self.end - self.start)
        u = 1 - t
        weights = (u**3, 3*u*u*t, 3*u*t*t, t**3)
        return tuple(sum(w*p[i] for w, p in zip(weights, self.points))
                     for i in range(3))
