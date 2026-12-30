"""What fighters say when they arrive, and after a match (0x1ECAD0, 0x1EC0E0).

Which line it is depends on the opponent and on luck, and is known as soon as
the match is. A scene waits for its end, also when nobody can hear it.
"""
import random

from arika_audio import ase_samples
from arika_native_speech_data import LINES

ARRIVES, HAS_WON, HAS_LOST = 'arrives', 'has won', 'has lost'
BEGINS = 3                  # the frame of a scene in which it is ready
BLOCK, SAMPLES = 16, 28     # bytes, and what they are


def line_file(number, line):
    """Without the ending (0x4C15F0)."""
    return 'ply/p%02d/voi/%s' % (number, line)


def pick(number, other, lot=random.random):
    """What it says in each case, and the way it cheers."""
    arrives, wins, loses = next(
        lines for others, *lines in LINES[number] if other in others)
    one = lambda lines: lines[min(len(lines) - 1, int(lot() * len(lines)))]
    first, (won, way), lost = one(arrives), one(wins), one(loses)
    return {ARRIVES: first, HAS_WON: won, HAS_LOST: lost}, way


def lasts(files, name):
    """The frames of the picture that a line takes; 0 when it is not there."""
    data = files.get(name + '.ase')
    if data is None:
        return 0
    _index, rate, payload = next(iter(ase_samples(data)))
    return int(60 * len(payload) // BLOCK * SAMPLES / rate) if rate else 0


class c_speech:
    """Somebody who says one line in a scene.

    `m_begins` is its name in the frame in which it begins, else None.
    """

    def __init__(self, files, name):
        self.m_name, self.m_lasts = name, lasts(files, name)
        self.m_age, self.m_begins, self.m_over = 0, None, not self.m_lasts

    def step(self):
        self.m_age += 1
        self.m_begins = self.m_name if (
            self.m_age == BEGINS and not self.m_over) else None

    def speaks(self):
        """0x2FCC00"""
        return not self.m_over and (
            BEGINS <= self.m_age < BEGINS + self.m_lasts)

    def stop(self):
        """Somebody left the scene (0x1F5840)."""
        self.m_over, self.m_begins = True, None
