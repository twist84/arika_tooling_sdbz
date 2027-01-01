"""Which release of the game an archive is from, by what its files are like.

The program is not in the archive, but these files differ between all that were
compared: the EU beta, and the final versions for Europe, the USA and Japan.
"""
BETA, EUROPE, USA, JAPAN = 'EU beta', 'Europe', 'USA', 'Japan'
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


def build_of(files):
    """One of the four; the beta when nothing tells another."""
    sizes = {name.replace('\\', '/').lower().lstrip('/'): len(data)
             for name, data in files.items()}
    if DISPLAY_MODE in sizes:
        return USA if sizes.get(GOKU_SPEAKS) == ENGLISH_SIZE else EUROPE
    return BETA if LEFTOVER in sizes or GOKU_SPEAKS not in sizes else JAPAN
