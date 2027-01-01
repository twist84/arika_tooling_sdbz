"""What fighters say when they arrive, and after a match (0x1ECAD0, 0x1EC0E0).

`c_face` moves the lips with it, and blinks at other times (0x1E6550). In a
fight it also shows when one is hurt or angry.

Which line it is depends on the opponent and on luck, and is known as soon as
the match is. A scene waits for its end, also when nobody can hear it.
"""
import random

from arika.formats.audio import ase_samples
from arika.formats.face_player import c_face_player
from arika.formats.faces import parse_face
from arika.fight.native_speech_data import LINES

ARRIVES, HAS_WON, HAS_LOST = 'arrives', 'has won', 'has lost'
SCENE = 'scene'             # what Cell says in scenes of his own
RESTS, HURTS, ANGRY, TEASES = 1, 2, 4, 16           # faces in a fight
BEGINS = 3                  # the frame of a scene in which it is ready
BLOCK, SAMPLES = 16, 28     # bytes, and what they are


def line_file(number, line):
    """Without the ending (0x4C15F0)."""
    return 'ply/p%02d/voi/%s' % (number, line)


def pick(number, other, lot=random.random):
    """What it says in each case with the program of its lips, and the way it
    cheers."""
    arrives, wins, loses = next(
        lines for others, *lines in LINES[number] if other in others)
    one = lambda lines: lines[min(len(lines) - 1, int(lot() * len(lines)))]
    first, (won, lips, way), lost = one(arrives), one(wins), one(loses)
    return {ARRIVES: first, HAS_WON: (won, lips), HAS_LOST: lost}, way


def lasts(files, name, line=0):
    """The frames of the picture that a line takes; 0 when it is not there."""
    data = files.get(name + '.ase')
    if data is None:
        return 0
    rate, payload = next(((rate, payload) for index, rate, payload in (
        ase_samples(data)) if index == line), (0, b''))
    return int(60 * len(payload) // BLOCK * SAMPLES / rate) if rate else 0


class c_face:
    """The face of a fighter; `m_shows` is what it does in this frame."""

    KINDS = ARRIVES, HAS_WON, HAS_LOST, SCENE   # the groups of a file

    def __init__(self, programs=None, seed=None):
        """`programs` are from `face_programs`; without, it only blinks."""
        self.m_programs = programs or []
        self.m_player = c_face_player(
            seed=random.getrandbits(32) if seed is None else seed)
        self.m_shows = None

    def talk(self, when, lips):
        """0x1E60A0"""
        kind = self.KINDS.index(when)
        if kind < len(self.m_programs) and lips < len(self.m_programs[kind]):
            self.m_player.start_program(self.m_programs[kind][lips])

    def make(self, faces, super_form=False):
        """What a fighter did in this frame, and which form it has."""
        if bool(super_form) != bool(self.m_player.m_super):
            self.m_player.change_form(super_form)
        for face, rise, hold, fall in faces:
            if face == RESTS:
                self.m_player.return_to_neutral(rise)
            else:
                self.m_player.express(face, rise, hold, fall)

    def step(self):
        self.m_shows = self.m_player.tick()


def face_programs(data):
    """The programs of an .ani file by their kind."""
    source = parse_face(data)
    programs = {one['offset']: one['records'] for one in source['programs']}
    return [[programs[offset] for offset in group['program_offsets']]
            for group in source['groups']]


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
