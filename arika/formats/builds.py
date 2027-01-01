"""Which release of the game an archive is from, by what its files are like.

The program is not in the archive, but these files differ between all that were
compared: the EU beta, and the final versions for Europe, the USA and Japan.
"""
from functools import cache

from arika.formats.final_texts import NUMBERED, ROWS, SAME

BETA, EUROPE, USA, JAPAN = 'EU beta', 'Europe', 'USA', 'Japan'
ARCADE = 'Arcade'                       # "DB1 Ver. B", 7 November 2005
ARCADE_EFFECT = 'eff/e00/e00027.eb3'
DISPLAY_MODE = 'dis/d03/d03t1201.pix'   # Europe and the USA have this picture
GOKU_SPEAKS = 'ply/p01/p01.ase'         # shorter in the USA, whose voices differ
ENGLISH_SIZE = 273536
LEFTOVER = 'eff/e00/_e00z.pix'          # only the beta still has it


_USED = [BETA]                          # by the archive that was opened last


def use(files):
    """Play like the release that this archive is from."""
    _USED[0] = build_of(files)


def current():
    return _USED[0]


def _own(build, row):
    """What this version says for a row of the texts, or None."""
    _beta, usa, europe, japan = row
    return {BETA: None, USA: usa, JAPAN: japan, ARCADE: japan,
            EUROPE: usa if europe == SAME else europe}[build]


@cache
def _messages(build):
    return {row[0]: _own(build, row) for row in ROWS if _own(build, row)}


@cache
def _lines(build):
    """Single lines, where a message has as many of them as in the beta."""
    out = {}
    for old, new in _messages(build).items():
        if len(old) == len(new):
            for one, other in zip(old, new):
                if one.strip():
                    out.setdefault(one, other)
    return out


def message(lines, number=None):
    """These lines of the beta as the version in use words them."""
    lines = tuple(lines)
    if number in NUMBERED:
        return _own(current(), NUMBERED[number]) or lines
    return _messages(current()).get(lines, lines)


def line(text):
    """The same for one line that stands alone."""
    return _lines(current()).get(text, text)


def moved(lines, places):
    """Where the lines to choose from are now, which stand at the end."""
    more = len(message(lines)) - len(lines)
    return tuple(place + more for place in places)


def build_of(files):
    """One of the four; the beta when nothing tells another."""
    sizes = {name.replace('\\', '/').lower().lstrip('/'): len(data)
             for name, data in files.items()}
    if ARCADE_EFFECT in sizes:
        return ARCADE
    if DISPLAY_MODE in sizes:
        return USA if sizes.get(GOKU_SPEAKS) == ENGLISH_SIZE else EUROPE
    return BETA if LEFTOVER in sizes or GOKU_SPEAKS not in sizes else JAPAN
